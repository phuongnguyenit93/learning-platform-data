# Phân tích I/O lưu trữ bằng iostat, iotop và vmstat

## Mục tiêu

Sau bài học, bạn có thể:

- Chọn đúng góc quan sát: toàn máy, thiết bị block hay tiến trình.
- Phân biệt lưu lượng, số yêu cầu, độ trễ và hàng đợi I/O.
- Thu thập một cửa sổ dữ liệu có thời gian rõ ràng trên Ubuntu.
- Viết kết luận có bằng chứng thay vì quy lỗi chỉ vì thấy `wa` hoặc `%util` cao.

Bài thuộc chương **Hiệu năng** của module **OPERATING_SYSTEM_LINUX**. Môi trường thực hành là Ubuntu, dùng Bash và tài khoản có quyền `sudo` khi cần quan sát tiến trình khác. Đây là bài chẩn đoán tải đang có, không phải hướng dẫn đo giới hạn phần cứng.

## 1. Ba câu hỏi, ba công cụ

| Câu hỏi | Công cụ chính | Phạm vi |
|---|---|---|
| Máy có dấu hiệu chờ I/O hay hoạt động swap không? | `vmstat` | Toàn hệ thống |
| Thiết bị nào có độ trễ và hàng đợi tăng? | `iostat` | Từng thiết bị block |
| Tiến trình nào đang phát sinh I/O? | `iotop` | Tiến trình hoặc luồng |

Một đường đi đơn giản:

```text
Ứng dụng
   │ đọc/ghi
   ▼
Page cache và hệ thống tệp
   │ yêu cầu block, có thể gộp hoặc ghi xuống sau
   ▼
Thiết bị logic: phân vùng, LVM, RAID, mã hóa...
   ▼
Thiết bị lưu trữ hoặc volume do máy ảo nhìn thấy
```

Kernel cung cấp bộ đếm thiết bị qua `/proc/diskstats` và sysfs; `iostat` biến thay đổi giữa các lần đọc thành số liệu theo khoảng thời gian. Số yêu cầu ở tầng block không nhất thiết bằng số lần ứng dụng gọi đọc/ghi: các yêu cầu liền kề có thể được gộp. Xem [tài liệu bộ đếm I/O của Linux kernel](https://docs.kernel.org/admin-guide/iostats.html).

**Nguyên tắc làm việc:** tìm triệu chứng ở ứng dụng, xác định đường lưu trữ liên quan, rồi đối chiếu ba góc nhìn trong cùng khoảng thời gian.

## 2. Chuẩn bị trên Ubuntu

Trên máy thực hành được phép cài gói:

```bash
sudo apt update
sudo apt install sysstat procps iotop

iostat -V
vmstat -V
iotop --help
```

- `iostat` thuộc `sysstat`; `vmstat` thuộc `procps`.
- Có bản `iotop` viết bằng Python và bản `iotop-c`. Tên chương trình, tùy chọn bổ sung và giao diện có thể khác. Kiểm tra `--help` và man page của bản đã cài.
- Không cần bật thu thập lịch sử của `sysstat` chỉ để chạy `iostat` trực tiếp.

Ubuntu cung cấp [gói iotop](https://packages.ubuntu.com/noble/iotop) và [gói iotop-c](https://packages.ubuntu.com/en/noble/iotop-c). Các lệnh dưới đây dùng những tùy chọn chung; nếu hệ thống dùng binary `iotop-c`, thay tên lệnh tương ứng.

### Xác định đúng thiết bị trước khi đo

Giả sử ứng dụng dùng thư mục `/srv/app-data`, thư mục này phải tồn tại:

```bash
findmnt --target /srv/app-data --output SOURCE,TARGET,FSTYPE
lsblk --output NAME,TYPE,SIZE,ROTA,MOUNTPOINTS
```

`findmnt --target` tìm hệ thống tệp chứa đường dẫn; `lsblk` giúp nối thiết bị logic với thiết bị phía dưới. Xem [findmnt của util-linux](https://man7.org/linux/man-pages/man8/findmnt.8.html) và [lsblk của util-linux](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Chú ý:

- Nếu nguồn là NFS hoặc CIFS, ba công cụ trong bài chưa đủ để đánh giá máy chủ lưu trữ và đường mạng.
- Với LVM/RAID, cùng I/O có thể hiện ở nhiều tầng. Không cộng `dm-0`, các phân vùng và ổ đĩa nền như những tải độc lập.
- Trong máy ảo, tên `sda` hay `vda` chỉ xác định thiết bị mà guest thấy; chưa chỉ ra ổ vật lý của host.
- `ROTA` là thông tin hệ thống báo, không phải kết quả kiểm chứng hiệu năng.

## 3. vmstat: nhìn bối cảnh toàn máy

```bash
LC_ALL=C vmstat -w -t 1 61
```

Lệnh in 61 báo cáo. Bỏ dòng dữ liệu đầu khi phân tích sự cố hiện tại: các trường tốc độ/CPU ở đó phản ánh từ lúc khởi động; các dòng sau phản ánh từng khoảng một giây. Trường tiến trình và bộ nhớ vẫn là ảnh chụp tại thời điểm lấy mẫu.

Các cột cần ưu tiên:

| Cột | Ý nghĩa ngắn |
|---|---|
| `r` | Tác vụ đang chạy hoặc sẵn sàng chạy |
| `b` | Tác vụ bị chặn chờ I/O |
| `swpd` | Dung lượng swap đang dùng |
| `si`, `so` | Tốc độ swap vào, ra |
| `bi`, `bo` | Lưu lượng đọc, ghi block |
| `us`, `sy`, `id` | Thời gian CPU ở user, kernel, rỗi |
| `wa` | Thời gian được hạch toán là I/O wait |
| `st` | Thời gian CPU bị hypervisor lấy đi |

Man page procps hiện nay mô tả `bi/bo` theo KiB/s; đây không phải IOPS. Đổi `-S` không đổi đơn vị `bi/bo`. Kiểm tra bản cục bộ khi dùng Ubuntu cũ. Xem [vmstat của procps-ng](https://man7.org/linux/man-pages/man8/vmstat.8.html).

### Đọc theo tổ hợp dấu hiệu

- `b` tăng cùng độ trễ ứng dụng: chuyển sang kiểm tra thiết bị.
- `si/so` kéo dài: xem thêm áp lực bộ nhớ, đừng mặc định mọi I/O đều do nghiệp vụ.
- `swpd` khác 0 nhưng `si/so` bằng 0: riêng lượng swap đang dùng chưa chứng minh máy đang thrash.
- `r` tăng trong khi CPU bận: giữ cả giả thuyết giới hạn CPU, không chỉ lưu trữ.
- `st` đáng kể trong VM: cần thêm bối cảnh từ host hoặc nhà cung cấp.

`wa` không phải phần trăm ổ đĩa bận, cũng không chỉ ra ổ nào. Kernel lưu ý cách hạch toán iowait có giới hạn, nhất là hệ nhiều CPU. Vì vậy, `wa` thấp không loại trừ việc một ứng dụng đang chờ I/O. Xem [giải thích iowait trong tài liệu /proc](https://docs.kernel.org/filesystems/proc.html#miscellaneous-kernel-statistics-in-proc-stat).

## 4. iostat: khoanh vùng thiết bị

```bash
LC_ALL=C iostat -d -x -k -t -y 1 60
```

- `-d`: báo cáo thiết bị; `-x`: cột mở rộng.
- `-k`: lưu lượng theo KiB/s; `-t`: thời gian.
- `-y`: bỏ báo cáo từ lúc boot.
- `1 60`: khoảng lấy mẫu một giây, 60 báo cáo.

Để xem riêng thiết bị đã xác định:

```bash
LC_ALL=C iostat -d -x -k -t -y sda 1 60
```

Thay `sda` bằng tên thực tế. Có thể thêm `-z` để ẩn thiết bị không hoạt động, nhưng khi lưu bằng chứng ban đầu nên giữ cả những dòng bằng 0. Sysstat giải thích sự khác nhau giữa báo cáo đầu và báo cáo theo khoảng trong [FAQ chính thức](https://sysstat.github.io/faq.html#iostat).

### Các chỉ số cốt lõi

| Cột | Đọc là |
|---|---|
| `r/s`, `w/s` | Yêu cầu đọc, ghi hoàn thành mỗi giây |
| `rkB/s`, `wkB/s` | Lưu lượng đọc, ghi |
| `r_await`, `w_await` | Độ trễ trung bình yêu cầu đọc, ghi, ms; gồm chờ và phục vụ |
| `rareq-sz`, `wareq-sz` | Kích thước yêu cầu trung bình, KiB |
| `aqu-sz` | Số yêu cầu tồn tại trung bình, gồm đang phục vụ |
| `%util` | Tỷ lệ thời gian thiết bị có hoạt động I/O theo bộ đếm |

Tên cột thay đổi theo phiên bản, chẳng hạn `avgqu-sz` là tên cũ của `aqu-sz`. Xem [man page iostat trong dự án sysstat](https://github.com/sysstat/sysstat/blob/master/man/iostat.in).

### Diễn giải theo tải, không theo một ngưỡng cố định

**Lưu lượng và IOPS trả lời hai câu hỏi khác nhau.** Trong một mẫu chỉ gồm đọc/ghi:

```text
IOPS đọc/ghi ≈ r/s + w/s
Kích thước ghi trung bình ≈ wkB/s ÷ w/s
```

Nếu có discard hoặc flush, tổng tất cả loại yêu cầu không chỉ gồm `r/s + w/s`.

**Độ trễ phải so với mốc bình thường và yêu cầu ứng dụng.** Cùng 20 ms có thể không ảnh hưởng một tác vụ chạy nền nhưng làm một chuỗi ghi đồng bộ bị chậm rõ rệt. `await` là trung bình tại tầng thiết bị, không phải p95/p99 và không phải toàn bộ thời gian phản hồi API.

**Hàng đợi tăng cần được đặt cạnh độ trễ.** Khi lưu lượng đi ngang nhưng `aqu-sz` và độ trễ tăng kéo dài, nên điều tra khả năng tải đang vượt khả năng phục vụ của đường lưu trữ. Một ảnh chụp riêng lẻ chưa đủ kết luận.

**Không dùng `%util = 100` làm chứng cứ duy nhất.** Sysstat cảnh báo chỉ số này không phản ánh giới hạn hiệu năng của thiết bị phục vụ song song như RAID và SSD hiện đại. Kernel cũng mô tả cơ chế blk-mq khai thác nhiều hàng đợi và tính song song của thiết bị. Xem [tài liệu blk-mq](https://docs.kernel.org/block/blk-mq.html).

## 5. iotop: tìm bên phát sinh I/O

Quan sát tương tác:

```bash
sudo iotop -o -P -d 1
```

- `-o`: chỉ hiện bên đang có I/O.
- `-P`: gộp theo tiến trình, tránh nhìn từng luồng như các ứng dụng riêng.
- `-d 1`: cập nhật mỗi giây; `q` để thoát.

Thu thập có giới hạn:

```bash
sudo iotop -b -o -P -k -t -d 1 -n 60
```

Đọc `DISK READ/WRITE` theo khoảng đo. Nếu dùng `-a`, số liệu là tích lũy, không so trực tiếp với tốc độ mỗi giây. `IO%` biểu diễn thời gian chờ I/O của tác vụ khi accounting có sẵn, không phải phần trăm công suất ổ đĩa. Xem [man page iotop do Ubuntu cung cấp](https://manpages.ubuntu.com/manpages/focal/man8/iotop.8.html).

PID đứng đầu chỉ là **ứng viên cần kiểm tra**. Tiến trình phát sinh nhiều byte có thể đang làm đúng nhiệm vụ, còn ứng dụng nhạy độ trễ phát sinh ít byte lại chịu ảnh hưởng nặng hơn. Không dừng tiến trình, đổi ưu tiên hay hủy sao lưu chỉ dựa vào một màn hình.

### Nếu thiếu IO% hoặc SWAPIN

Kiểm tra trạng thái trước:

```bash
sysctl kernel.task_delayacct
```

Nếu kernel hỗ trợ nhưng đang tắt, chỉ trên môi trường được phép thay đổi, có thể bật tạm và giữ giá trị cũ:

```bash
old_delayacct=$(sysctl -n kernel.task_delayacct)
sudo sysctl -w kernel.task_delayacct=1

# Thực hiện cửa sổ đo được phép ở đây.

sudo sysctl -w kernel.task_delayacct="$old_delayacct"
```

Bật accounting có chi phí. Kernel lưu ý chỉ tác vụ khởi tạo sau khi bật mới có thông tin delay accounting; đừng tự khởi động lại dịch vụ sản xuất chỉ để lấp cột trống. Nếu không có quyền hoặc kernel thiếu hỗ trợ, ghi nhận giới hạn và tiếp tục với dữ liệu khác. Xem [Delay accounting của Linux kernel](https://docs.kernel.org/accounting/delay-accounting.html).

### Vì sao iotop và iostat không khớp từng giây?

Iotop phân biệt tổng I/O phía tác vụ với I/O hiện tại phía thiết bị; page cache và việc sắp xếp I/O có thể làm hai phía lệch nhau. Xem [man page iotop-c của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/iotop-c.8.html).

Một cách kiểm tra bổ sung cho PID đã xác minh:

```bash
# Thay 4242 bằng PID vừa quan sát; không dùng PID cũ một cách máy móc.
ps -p 4242 -o pid,comm
sudo cat /proc/4242/io
sleep 1
sudo cat /proc/4242/io
```

Đây là bộ đếm tích lũy: phải lấy chênh lệch theo thời gian. `rchar/wchar` và `read_bytes/write_bytes` không cùng ý nghĩa; đọc từ cache vẫn có thể làm `rchar` tăng mà không làm `read_bytes` tăng. PID có thể kết thúc hoặc bị tái sử dụng. Xem [IO accounting của /proc/PID/io](https://docs.kernel.org/filesystems/proc.html#proc-pid-io-display-the-io-accounting-fields).

## 6. Một quy trình thu thập có thể lặp lại

Trước khi đo, ghi: thời gian và múi giờ, triệu chứng, tải ứng dụng, đường dẫn dữ liệu, thiết bị liên quan, phiên bản công cụ. Nếu có mốc bình thường cùng loại tải, giữ lại để đối chiếu.

Mở ba terminal gần như đồng thời, dùng cùng khoảng một giây:

```bash
# Terminal 1
LC_ALL=C vmstat -w -t 1 61

# Terminal 2
LC_ALL=C iostat -d -x -k -t -y 1 60

# Terminal 3
sudo iotop -b -o -P -k -t -d 1 -n 60
```

Bỏ dòng đầu của vmstat. Ghép số liệu theo timestamp, không theo số thứ tự dòng. Các công cụ khởi chạy lệch nhau nên ranh giới cửa sổ có thể không trùng tuyệt đối.

Có thể ghi ra tệp trong thư mục riêng:

```bash
umask 077
logdir=$(mktemp -d "$HOME/io-observe.XXXXXX")
printf 'Thu muc ket qua: %s\n' "$logdir"
date -Is > "$logdir/context.txt"
uname -r >> "$logdir/context.txt"

# Chạy đồng thời trong ba terminal, dùng cùng giá trị logdir:
# ... vmstat ... > "$logdir/vmstat.txt"
# ... iostat ... > "$logdir/iostat.txt"
# sudo iotop ... > "$logdir/iotop.txt"
```

Biến `logdir` không tự truyền sang terminal khác: dùng đường dẫn được in ra. Tránh ghi log lên chính volume đang nghi nghẽn nếu có nơi lưu phù hợp khác. Bảo vệ kết quả vì tên tiến trình, người dùng và tham số lệnh có thể chứa thông tin riêng.

Không dùng thao tác xóa cache, ép `sync`, tạo tải `dd/fio` hoặc chỉnh scheduler trong lượt thu thập ban đầu. Các thao tác đó đổi điều kiện đang cần quan sát.

## 7. Ví dụ tập trung: sao lưu trùng lúc API chậm

### Dữ kiện bài tập

Đây là **số liệu mô phỏng để học**, không phải kết quả đã chạy trên một máy thật.

Một VM Ubuntu có 4 vCPU. `/srv/app-data` nằm trên ext4 của `/dev/sda1`, ổ cha là `sda`, không có LVM/RAID. API và một tiến trình sao lưu cùng ghi vào volume này. Lượng yêu cầu API gần như không đổi giữa hai cửa sổ một phút.

| Số liệu | Bình thường | Khi API chậm |
|---|---:|---:|
| API p95 | 80 ms | 900 ms |
| vmstat `b`, mẫu đại diện | 0 | 6 |
| vmstat `si/so` | 0/0 | 0/0 |
| vmstat `wa` | 2% | 35% |
| iostat `r/s` | 80 | 100 |
| iostat `w/s` | 40 | 400 |
| iostat `rkB/s` | 320 | 400 |
| iostat `wkB/s` | 2560 | 25600 |
| iostat `r_await` | 2 ms | 20 ms |
| iostat `w_await` | 3 ms | 40 ms |
| iostat `aqu-sz` | 0,28 | 18 |
| iostat `%util` | 25% | 99% |

Trong cửa sổ lỗi, iotop gộp theo tiến trình cho thấy:

| PID minh họa | Tên | Đọc, KiB/s | Ghi, KiB/s |
|---|---|---:|---:|
| 4242 | backup-agent | 0 | 23552 |
| 2870 | api-service | 400 | 2048 |

Các cột trên được rút gọn; không phải nguyên văn định dạng đầu ra của một phiên bản công cụ.

### Tự phân tích trước khi xem lời giải

1. Tải đọc/ghi đạt bao nhiêu IOPS ở tầng thiết bị?
2. Kích thước yêu cầu ghi trung bình là bao nhiêu?
3. Có thể kết luận máy thiếu RAM hoặc ổ đĩa hỏng không?
4. Bằng chứng nào cần thêm trước khi nói sao lưu gây chậm API?

### Đối chiếu

**1. IOPS đọc/ghi:** `100 + 400 = 500` yêu cầu/s.

**2. Kích thước ghi trung bình:** `25600 / 400 = 64 KiB/yêu cầu`. Đọc trung bình là `400 / 100 = 4 KiB/yêu cầu`. Cùng 500 IOPS nhưng thay đổi kích thước và kiểu truy cập có thể tạo tải khác hẳn.

**3. Chưa đủ để kết luận thiếu RAM hoặc hỏng ổ.** Không thấy swap hoạt động trong cửa sổ này, nhưng đó chưa phải kiểm tra toàn diện bộ nhớ. Độ trễ tăng cũng không tự chứng minh lỗi phần cứng.

**4. Giả thuyết ưu tiên:** cạnh tranh trên volume chung. Trong cùng cửa sổ, ghi tăng, độ trễ đọc/ghi tăng, hàng đợi tăng và API chậm. Sao lưu là bên ghi chính được quan sát. Đây là tương quan có định hướng điều tra, chưa phải chứng minh nhân quả.

Bước tiếp theo là xác nhận đường dữ liệu của sao lưu, lịch chạy và tính tương đương của tải API. Trong một thử nghiệm được chủ dịch vụ cho phép, chuyển lịch sao lưu hoặc giảm tốc bằng cơ chế ứng dụng hỗ trợ, rồi đo lại cùng bộ chỉ số. Không giết PID để “thử nhanh”.

Giả sử sau khi chuyển lịch, ở tải API tương đương, p95 còn 90 ms, `w_await` còn 4 ms và `aqu-sz` còn 0,44. Kết quả này củng cố giả thuyết cạnh tranh I/O. Nên kiểm tra lặp lại trước khi quyết định mua thêm tài nguyên.

Một kết luận phù hợp:

> Trong cửa sổ API chậm, volume sda có độ trễ và hàng đợi cao hơn mốc bình thường; backup-agent chiếm phần lớn lưu lượng ghi quan sát được. Thử chuyển lịch được phép giúp cả API và chỉ số lưu trữ hồi phục. Cạnh tranh I/O với sao lưu là nguyên nhân có bằng chứng hỗ trợ; dữ liệu hiện tại không chứng minh ổ đĩa hỏng.

## 8. Những kết luận dễ sai

| Kết luận vội | Cách sửa |
|---|---|
| “wa cao nên CPU yếu” | Kiểm tra thiết bị và tác vụ; wa không đo năng lực CPU |
| “%util 99 nên phải nâng ổ” | Đối chiếu độ trễ, tải, kiểu thiết bị và yêu cầu ứng dụng |
| “MB/s thấp nên ổ không nghẽn” | Xem IOPS, kích thước yêu cầu và ghi đồng bộ |
| “PID ghi nhiều nhất chắc chắn có lỗi” | Xác minh nhiệm vụ, đường dữ liệu và ảnh hưởng tới dịch vụ |
| “si/so bằng 0 nên RAM chắc chắn đủ” | Chỉ kết luận chưa thấy swap trong cửa sổ đo |
| “await ổn nên p99 API cũng ổn” | Đo phân bố độ trễ ở ứng dụng; trung bình có thể che đỉnh |
| “Cộng dm-0 và sda sẽ ra tổng tải” | Chọn một tầng thống kê, tránh đếm cùng I/O hai lần |

## 9. Checklist hoàn thành

Một báo cáo chẩn đoán ngắn cần đủ:

- [ ] Triệu chứng và thời gian có múi giờ.
- [ ] Đường dẫn dữ liệu đã được nối tới đúng thiết bị.
- [ ] Cửa sổ đo nhiều mẫu, không lẫn trung bình từ lúc boot.
- [ ] Đơn vị, chế độ tích lũy hay tốc độ đã được ghi rõ.
- [ ] Mốc bình thường ở tải có thể so sánh.
- [ ] Dữ liệu toàn máy, thiết bị, tiến trình và ứng dụng được đối chiếu.
- [ ] Giả thuyết tách khỏi điều đã xác nhận.
- [ ] Bước kiểm chứng tiếp theo có phạm vi, quyền thực hiện và cách đo lại.

**Tóm lại:** dùng vmstat để hiểu bối cảnh, iostat để tìm đường lưu trữ có dấu hiệu chậm, iotop để tìm bên phát sinh tải. Chỉ đề xuất thay đổi khi ba góc nhìn khớp với triệu chứng của ứng dụng.

