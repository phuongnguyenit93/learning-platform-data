# Theo dõi lịch sử tài nguyên bằng sysstat

## Mục tiêu và phạm vi

Khi người dùng báo “máy chậm lúc 02 giờ”, chạy `top` lúc 09 giờ chỉ cho biết hiện tại. Bài này thuộc chương **Hiệu năng** của module **OPERATING_SYSTEM_LINUX**, hướng dẫn chuẩn bị dữ liệu lịch sử để điều tra CPU, bộ nhớ, đĩa và mạng trên Ubuntu.

Sau bài học, bạn có thể:

- Bật thu thập định kỳ và chứng minh rằng dữ liệu thực sự được ghi.
- Chọn đúng ngày, múi giờ và cửa sổ cần điều tra.
- Đối chiếu nhiều tài nguyên thay vì kết luận từ một tỷ lệ phần trăm.
- Điều chỉnh chu kỳ, thời gian lưu và xuất dữ liệu phục vụ báo cáo.

Môi trường thực hành: máy Ubuntu LTS có quyền `sudo`, dùng gói APT; các ví dụ hướng tới Ubuntu 24.04 và sysstat 12.x. Kiểm tra phiên bản, unit và trang `man` trên máy trước khi áp dụng cho bản phân phối khác. Đây là thao tác giám sát, không yêu cầu tạo tải nặng hay chỉnh nhân Linux.

## 1. Thành phần nào tạo ra lịch sử?

Sysstat gồm nhiều công cụ. Trong bài này, luồng chính là:

~~~text
timer/cron → sa1 → sadc → tệp dữ liệu nhị phân
                              ├─ sar: đọc báo cáo
                              ├─ sadf: xuất dữ liệu
                              └─ sa2: báo cáo ngày và dọn dữ liệu cũ
~~~

`sa1` gọi bộ thu thập `sadc` và lưu dữ liệu ngày. Trên Ubuntu, thư mục mặc định là `/var/log/sysstat`. Tệp `sa16` hoặc `sa20260616` là dữ liệu nhị phân, không phải log văn bản để đọc bằng `cat`. [Tài liệu sa1 của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/sa1.8.html)

`sa2` tạo báo cáo văn bản như `sar16` và thực hiện công việc lưu giữ, dọn dữ liệu theo cấu hình. Có dữ liệu nhị phân nhưng chưa có báo cáo văn bản không đồng nghĩa việc thu thập bị hỏng. [Tài liệu sa2 của dự án](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/man/sa2.in)

Phân biệt ba tình huống:

| Thao tác | Ý nghĩa |
|---|---|
| `sar -u 2 5` | Theo dõi trực tiếp, không tự tạo lịch sử ngày lâu dài |
| `sar -u -f /đường/dẫn/tệp` | Đọc dữ liệu đã thu trước đó |
| Timer định kỳ gọi `sa1` | Duy trì lịch sử để điều tra về sau |

**Cài sysstat sau sự cố không khôi phục được số liệu của thời gian trước đó.** Lịch sử tổng hợp cũng không phải bản ghi đầy đủ mọi PID và câu lệnh từng chạy. Muốn quy trách nhiệm cho một ứng dụng, cần thêm log ứng dụng hoặc dữ liệu tiến trình được thu từ trước.

### Bộ đếm và ảnh chụp có ý nghĩa khác nhau

Nhiều tốc độ được tính từ chênh lệch bộ đếm giữa hai lần lấy mẫu. Ví dụ tự xây dựng: số yêu cầu tăng từ 3.000 lên 9.000 trong 600 giây, tốc độ trung bình là:

~~~text
(9.000 - 3.000) / 600 = 10 yêu cầu/giây
~~~

Ngược lại, bộ nhớ khả dụng là giá trị tại lần lấy mẫu. Vì vậy, một dòng báo cáo có thể chứa cả tốc độ trong khoảng vừa qua lẫn trạng thái ở mốc cuối khoảng. Không được diễn giải tất cả các cột như giá trị tức thời hoặc tất cả như trung bình.

## 2. Cài đặt và bật thu thập trên Ubuntu

### 2.1. Cài gói, ghi nhận phiên bản và đồng hồ

Thực hiện trên máy thực hành:

~~~bash
sudo apt update
sudo apt install sysstat

sar -V
dpkg-query -W sysstat
date '+%F %T %Z %z'
timedatectl status
~~~

Không dùng số phiên bản trong một bài hướng dẫn làm bằng chứng máy của bạn đang chạy đúng phiên bản đó. Ubuntu cung cấp sysstat qua kho gói; xem phiên bản thực tế bằng APT hoặc `dpkg-query`. [Gói sysstat của Ubuntu 24.04](https://packages.ubuntu.com/en/noble/sysstat)

### 2.2. Bật chức năng thu thập, không chỉ cài chương trình

~~~bash
sudo dpkg-reconfigure sysstat
~~~

Chọn **Yes** cho câu hỏi bật thu thập hoạt động hệ thống. Sau đó kiểm tra:

~~~bash
grep '^ENABLED=' /etc/default/sysstat
systemctl list-unit-files 'sysstat*'
systemctl list-timers --all 'sysstat*'
~~~

Ở cơ chế đóng gói Debian/Ubuntu tương ứng, lựa chọn này quản lý `ENABLED="true"` và các unit liên quan. Trạng thái đã được quản trị viên tùy biến có thể được giữ lại. Vì thế, không coi một dòng `ENABLED` là đủ chứng minh timer đang chạy. [Mã cấu hình gói Debian](https://sources.debian.org/src/sysstat/12.6.1-1/debian/sysstat.postinst/)

Nếu máy dùng systemd và có các unit dưới đây, xem rồi bật chúng:

~~~bash
systemctl cat sysstat.service
systemctl cat sysstat-collect.timer sysstat-collect.service
systemctl cat sysstat-summary.timer sysstat-summary.service

sudo systemctl enable --now   sysstat.service sysstat-collect.timer sysstat-summary.timer

systemctl list-timers --all 'sysstat*'
~~~

`sysstat-collect.service` thường là dịch vụ **oneshot**: chạy xong thì thoát. Thấy nó `inactive (dead)` giữa hai lần chạy chưa phải lỗi. Hãy xem trạng thái timer, kết quả lần chạy và nội dung tệp. Unit thu thập upstream gọi `sa1 1 1`; chu kỳ lặp nằm ở timer, không nằm ở con số `1` của lệnh đó. [Unit thu thập chính thức](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/cron/sysstat-collect.service.in)

Nếu không có timer, kiểm tra cơ chế cron do gói trên máy cung cấp:

~~~bash
cat /etc/cron.d/sysstat
~~~

Không thêm một lịch cron mới chỉ vì hướng dẫn khác có ví dụ crontab. Trước hết xác định lịch nào đang thực sự hoạt động để tránh hai bộ thu thập cùng ghi một tệp.

### 2.3. Xác minh sau khi bật

~~~bash
sudo journalctl -u sysstat-collect.service -n 20 --no-pager
sudo ls -lh /var/log/sysstat/
sar -u
~~~

Đợi ít nhất hai lần thu thập theo lịch rồi kiểm tra các mốc giờ mới. Một tệp mới chỉ có bản ghi ban đầu có thể chưa tạo được dòng tốc độ hữu ích.

Trên máy thực hành, có thể lấy hai mẫu chủ động nếu các unit đã tồn tại:

~~~bash
sudo systemctl start sysstat-collect.service
sleep 60
sudo systemctl start sysstat-collect.service
sar -u
~~~

Hai lần chạy tay chỉ giúp kiểm tra đường ghi dữ liệu; chúng **không chứng minh lịch định kỳ vẫn chạy**. Tiếp tục kiểm tra một lần ghi tự động sau đó. Không đổi quyền thư mục thành `777` để chữa lỗi truy cập.

## 3. Đọc đúng ngày và khung giờ

Các lệnh thường dùng:

~~~bash
# Dữ liệu CPU hôm nay
sar -u

# Dữ liệu CPU hôm qua
sar -u -1

# Chọn tệp thật đã tồn tại, thay ví dụ theo máy của bạn
DATA=/var/log/sysstat/sa16
sadf -H "$DATA"

# Thu hẹp báo cáo lịch sử
LC_ALL=C S_TIME_FORMAT=ISO   sar -u -f "$DATA" -s 01:50:00 -e 02:30:00
~~~

`-f` chọn tệp, `-s` và `-e` giới hạn thời gian; `-P ALL` cho từng CPU. `sa16` chỉ chứa số ngày trong tháng, nên luôn kiểm tra ngày và máy nguồn ở phần đầu báo cáo. Nếu cửa sổ đi qua nửa đêm, đọc cả hai tệp ngày. [Cú pháp sar chính thức](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/man/sar.in)

Trước khi đối chiếu log, ghi rõ:

- Ngày đầy đủ, tên máy, múi giờ và độ lệch UTC.
- Chu kỳ thực tế giữa các bản ghi.
- Có mốc khởi động lại hoặc khoảng trống nào không.
- Tệp được đọc tại máy nguồn hay đã chuyển sang máy khác.

`LC_ALL=C` giúp đầu ra dễ đối chiếu. Định dạng ISO không đồng nghĩa đổi múi giờ sang UTC. Khi đọc tệp chuyển từ máy khác, `sar -t` dùng giờ địa phương gốc của máy tạo tệp. [Tùy chọn thời gian trong sar của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/sar.sysstat.1.html)

Đối với điều tra, nên lấy thêm một ít thời gian trước và sau sự cố. Ví dụ, báo cáo chậm từ 02:05 đến 02:16 thì cửa sổ 01:50–02:30 dễ so sánh với nền bình thường hơn chỉ hai phút ở giữa.

## 4. Đối chiếu CPU, bộ nhớ, đĩa và mạng

Dùng cùng một tệp và cùng cửa sổ khi so sánh:

~~~bash
sar -u -P ALL -f "$DATA" -s 01:50:00 -e 02:30:00
sar -q        -f "$DATA" -s 01:50:00 -e 02:30:00
sar -r        -f "$DATA" -s 01:50:00 -e 02:30:00
sar -S -W     -f "$DATA" -s 01:50:00 -e 02:30:00
sar -d        -f "$DATA" -s 01:50:00 -e 02:30:00
sar -n DEV,EDEV -f "$DATA" -s 01:50:00 -e 02:30:00
~~~

### 4.1. CPU và tác vụ chờ

Với báo cáo CPU cơ bản:

- `%user`, `%system`: thời gian thực thi ở ứng dụng và nhân.
- `%iowait`: thời gian được hạch toán khi CPU nhàn rỗi trong lúc có I/O đang chờ.
- `%steal`: thời gian vCPU bị hypervisor lấy mất cơ hội thực thi.
- `%idle`: thời gian nhàn rỗi còn lại.

Không kết luận “CPU thiếu” chỉ từ tổng tải. So sánh từng CPU và hàng đợi; một luồng có thể bận gần hết một CPU trong khi trung bình toàn máy vẫn thấp. [Định nghĩa các trạng thái CPU của sysstat](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/man/iostat.in)

Ở `sar -q`, chú ý `runq-sz`, `ldavg-1` và `blocked`. Load average không phải phần trăm CPU. Kernel cũng lưu ý giới hạn của việc hạch toán iowait trên hệ đa nhân; đừng dùng nó như phép đo chính xác độ trễ đĩa. [Tài liệu /proc của Linux](https://docs.kernel.org/filesystems/proc.html)

### 4.2. Bộ nhớ và swap

`sar -r` có `kbavail`, `sar -S` cho mức sử dụng swap, còn `sar -W` cho hoạt động swap. `kbavail` là ước lượng bộ nhớ có thể cấp thêm mà chưa cần swap, không chỉ là RAM đang hoàn toàn trống. [Các trường bộ nhớ của sar](https://manpages.ubuntu.com/manpages/jammy/man1/sar.sysstat.1.html)

Khi điều tra, hỏi: bộ nhớ khả dụng có giảm kéo dài cùng lúc swap tăng và ứng dụng chậm không? Việc swap còn chứa dữ liệu, tự nó, chưa chứng minh máy đang liên tục trao đổi trang. Không dùng `drop_caches` hay tắt swap như bước “sửa” mặc định sau khi nhìn một dòng báo cáo.

### 4.3. Đĩa

Trong `sar -d`:

| Trường | Cách đọc |
|---|---|
| `rkB/s`, `wkB/s` | Lưu lượng đọc, ghi |
| `await` | Thời gian trung bình mỗi yêu cầu, gồm chờ và phục vụ, đơn vị ms |
| `aqu-sz` | Độ dài hàng đợi trung bình |
| `%util` | Tỷ lệ thời gian thiết bị có hoạt động I/O |

`%util` gần 100% không phải ngưỡng bão hòa phổ quát cho SSD hoặc RAID xử lý song song. Đọc cùng độ trễ, hàng đợi và mức nền của chính thiết bị. [Định nghĩa chỉ số đĩa trong sar](https://manpages.ubuntu.com/manpages/noble/man1/sar.sysstat.1.html)

Đếm dữ liệu ở tầng block cũng khác yêu cầu ứng dụng: kernel có thể gộp các yêu cầu liền kề. Khi có LVM, device mapper hoặc nhiều tầng lưu trữ, không cộng mọi dòng thiết bị thành tổng vì có thể đếm lại cùng I/O. [Bộ đếm I/O của kernel](https://docs.kernel.org/admin-guide/iostats.html)

### 4.4. Mạng

Dùng `-n DEV` để xem lưu lượng theo giao diện và `-n EDEV` để xem lỗi, gói bị loại. [Các nhóm mạng trong sar](https://manpages.ubuntu.com/manpages/jammy/man1/sar.sysstat.1.html)

Chọn đúng giao diện phục vụ ứng dụng. Lưu lượng thấp không loại trừ DNS chậm hoặc máy đích phản hồi chậm. Gói bị loại cũng cần điều tra nguyên nhân, không tự động đồng nghĩa dây mạng hỏng.

Lưu ý đơn vị: tên cột sysstat có thể ghi `kB`, nhưng dự án dùng bội số 1.024. Khi đối chiếu với tốc độ đường truyền tính bằng bit/giây, phải đổi đơn vị nhất quán. [FAQ về đơn vị của sysstat](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/FAQ.md)

## 5. Ví dụ tập trung: dịch vụ chậm trong giờ sao lưu

### 5.1. Đề bài

**Đây là số liệu giả định để học cách suy luận, không phải kết quả chạy lệnh trong bài.**

Máy `app-lab` chạy Ubuntu, có 4 vCPU, RAM 8 GiB. Dữ liệu ngày **16/06/2026**, múi giờ **Asia/Ho_Chi_Minh (UTC+07:00)**, đã được ghi trước sự cố vào `/var/log/sysstat/sa16`. Mỗi bản ghi cách nhau 10 phút; không có khởi động lại hay mất mẫu trong cửa sổ này.

Người dùng báo ứng dụng chậm từ **02:05 đến 02:16**. Một tác vụ sao lưu được lên lịch lúc 02:00, nhưng chưa kiểm tra log xem nó có chạy hay không.

Bảng CPU dưới đây là báo cáo tổng hợp `all`, các trạng thái đều tính bằng %. Trong cả bốn dòng, `%nice=0` và `%steal=0`.

| Mốc bản ghi | %user | %system | %iowait | %idle | blocked |
|---|---:|---:|---:|---:|---:|
| 02:00 | 12 | 4 | 1 | 83 | 0 |
| 02:10 | 18 | 7 | 25 | 50 | 6 |
| 02:20 | 20 | 8 | 32 | 40 | 8 |
| 02:30 | 12 | 4 | 1 | 83 | 0 |

Cùng thời gian, thiết bị `vda` và bộ nhớ có số liệu:

| Mốc bản ghi | wkB/s | await (ms) | aqu-sz | kbavail | pswpout/s |
|---|---:|---:|---:|---:|---:|
| 02:00 | 4.096 | 2 | 0,05 | 4.194.304 | 0 |
| 02:10 | 65.536 | 34 | 4,2 | 4.100.000 | 0 |
| 02:20 | 69.632 | 46 | 6,1 | 4.050.000 | 0 |
| 02:30 | 4.096 | 2 | 0,05 | 4.180.000 | 0 |

Trong hai bảng học tập, dấu chấm phân nhóm hàng nghìn, dấu phẩy chỉ phần thập phân; đầu ra `LC_ALL=C` thực tế dùng dấu chấm thập phân. `blocked` và `kbavail` là trạng thái tại mẫu; các tốc độ và chỉ số I/O trung bình liên quan đến khoảng giữa hai mẫu.

Hãy trả lời trước khi đọc phần đối chiếu:

1. Những khoảng thu thập nào giao với thời gian người dùng báo chậm?
2. Hướng điều tra đầu tiên là CPU, bộ nhớ hay lưu trữ? Dẫn ít nhất hai bằng chứng.
3. Có đủ bằng chứng để khẳng định tác vụ sao lưu gây sự cố không?
4. Dữ liệu 10 phút có xác định được đỉnh độ trễ chính xác lúc 02:07 không?

### 5.2. Lệnh điều tra

Với tệp mẫu thật có các điều kiện tương ứng:

~~~bash
DATA=/var/log/sysstat/sa16

sar -u -q -f "$DATA" -s 01:50:00 -e 02:30:00
sar -r -W -f "$DATA" -s 01:50:00 -e 02:30:00
sar -d -f "$DATA" -s 01:50:00 -e 02:30:00

sudo journalctl   --since '2026-06-16 01:50:00'   --until '2026-06-16 02:30:00'   --no-pager
~~~

Lệnh journal giả định đang chạy tại máy nguồn với múi giờ nêu trong đề. Tìm tiếp log của tác vụ sao lưu và dịch vụ ứng dụng. Nhật ký chung có thể không chứa log ứng dụng nếu ứng dụng ghi sang nơi khác.

### 5.3. Tự đối chiếu

- Các khoảng **02:00–02:10** và **02:10–02:20** cùng giao với cửa sổ được báo. Không coi dòng 02:10 chỉ mô tả duy nhất giây 02:10.
- Nên ưu tiên điều tra đường lưu trữ: lưu lượng ghi tăng khoảng 16–17 lần mức nền, `await` tăng từ 2 lên 34–46 ms và hàng đợi tăng. Tác vụ bị chặn xuất hiện cùng cửa sổ.
- CPU thực thi `user + system` chỉ ở mức 25–28% toàn máy trong hai dòng bất thường. Chưa có bằng chứng CPU toàn máy bão hòa; vẫn cần báo cáo từng vCPU nếu nghi một luồng bị giới hạn.
- `kbavail` còn xấp xỉ 3,9 GiB, không có swap-out trong các mẫu. Bộ số liệu này chưa ủng hộ giả thuyết thiếu RAM là hướng chính.
- Sao lưu là **giả thuyết cần kiểm tra** vì lịch trùng thời điểm. Muốn kết luận, cần xác nhận lần chạy, dữ liệu ứng dụng và quan hệ lặp lại hoặc kết quả thử nghiệm có kiểm soát.
- Không suy ra được đỉnh lúc 02:07. Dữ liệu tổng hợp đã làm mất chi tiết bên trong khoảng 10 phút.

Một kết luận phù hợp để ghi vào biên bản:

> Trong cửa sổ báo chậm, số liệu cho thấy hoạt động ghi và độ trễ I/O tăng đồng thời. Chưa xác định được tiến trình gây ra. Bước tiếp theo là đối chiếu lần chạy sao lưu với log ứng dụng và thu mẫu dày hơn nếu sự cố tái diễn.

## 6. Thực hành ngắn: ghi tệp riêng và xuất dữ liệu

Không cần thay lịch toàn hệ thống để học định dạng. Chạy trong terminal của tài khoản thực hành:

~~~bash
WORK=$(mktemp -d "$HOME/sysstat-lab.XXXXXX")

# Khoảng một phút, 12 báo cáo cách nhau 5 giây
LC_ALL=C sar -u -o "$WORK/session.sa" 5 12

# Đọc lại, không đo lại hệ thống hiện tại
LC_ALL=C sar -u -f "$WORK/session.sa"
LC_ALL=C sar -r -f "$WORK/session.sa"
LC_ALL=C sar -n DEV -f "$WORK/session.sa"
~~~

`-u` chọn phần hiển thị; với cơ chế ghi `sar -o`, tệp còn lưu các nhóm được bộ thu thập hỗ trợ, không chỉ CPU. Không ghi thử vào tệp ngày đang được timer quản lý. [Cơ chế ghi tệp của sar](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/man/sar.in)

Xuất dữ liệu để mở bằng công cụ khác:

~~~bash
sadf -T -d "$WORK/session.sa" -- -u > "$WORK/cpu.csv"
sadf -T -j "$WORK/session.sa" -- -u -r > "$WORK/session.json"

head -n 5 "$WORK/cpu.csv"
ls -lh "$WORK"
~~~

`-d` dùng dấu chấm phẩy phân cách trường; chọn dấu `;` khi nhập vào bảng tính. `-j` xuất JSON. Dấu `--` tách tùy chọn của `sadf` với nhóm thống kê của `sar`. `-T` xuất giờ địa phương của máy đang đọc; nếu bỏ, timestamp mặc định của `sadf` là UTC. [Tài liệu sadf chính thức](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/man/sadf.in)

**Tiêu chí hoàn thành:** tệp nhị phân không rỗng; đọc lại có các mốc giờ của phiên thực hành; CSV có trường CPU; JSON được tạo; bạn giải thích được vì sao đọc lại không phản ánh tải mới xuất hiện sau phiên ghi.

## 7. Chọn chu kỳ và thời gian lưu

### 7.1. Chu kỳ là quyết định về độ phân giải

Chu kỳ dài thuận tiện cho xu hướng nhiều ngày, nhưng có thể làm mờ một đợt chậm ngắn. Giảm chu kỳ chỉ giúp cho dữ liệu **từ lúc thay đổi trở đi**.

Kiểm tra lịch thực tế:

~~~bash
systemctl cat sysstat-collect.timer
systemctl list-timers --all 'sysstat*'
~~~

Nếu muốn lấy mẫu mỗi phút trong máy lab dùng timer, trước hết lưu lại nội dung cấu hình và các drop-in hiện có, sau đó:

~~~bash
sudo systemctl edit sysstat-collect.timer
~~~

Đặt nội dung drop-in:

~~~ini
[Timer]
OnCalendar=
OnCalendar=*-*-* *:*:00
AccuracySec=1s
~~~

Rồi áp dụng và kiểm tra:

~~~bash
sudo systemctl daemon-reload
sudo systemctl restart sysstat-collect.timer
systemctl list-timers --all 'sysstat*'
~~~

Dòng `OnCalendar=` rỗng xóa danh sách lịch kế thừa trước khi đặt lịch mới. `AccuracySec` kiểm soát cửa sổ trễ cho phép, không bảo đảm thực thi đúng tuyệt đối khi máy quá tải. [Tài liệu timer của systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html)

Sau bài lab, khôi phục đúng drop-in đã lưu; chỉ xóa tệp override nếu chính bạn vừa tạo mới và nó không chứa cấu hình khác. Chạy lại `daemon-reload`, khởi động lại timer và xác nhận lịch cũ. Với máy dùng cron, chỉnh cơ chế cron hiện hữu thay vì tạo thêm timer song song.

### 7.2. Lưu giữ và nhóm dữ liệu

Trên Ubuntu, xem cấu hình:

~~~bash
grep -E '^(HISTORY|COMPRESSAFTER|SA_DIR|SADC_OPTIONS)='   /etc/sysstat/sysstat

sudo du -sh /var/log/sysstat
df -h /var/log/sysstat
~~~

Ví dụ chính sách lab trong `/etc/sysstat/sysstat`:

~~~ini
HISTORY=14
COMPRESSAFTER=7
~~~

`HISTORY` điều khiển thời gian giữ, `COMPRESSAFTER` điều khiển nén. Việc dọn không diễn ra ngay khi sửa tệp, và số tệp không nhất thiết bằng chính xác `HISTORY`. Giữ lâu hơn 28 ngày cần xử lý tên có đủ năm-tháng-ngày để tránh đè dữ liệu tháng trước; kiểm tra cách `sa1` của gói áp dụng `-D`. [Cấu hình sysstat chính thức](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/man/sysstat.in)

Một số nhóm phải được chọn khi tạo tệp. Chẳng hạn dữ liệu đĩa dùng `sadc -S DISK`; nhóm SNMP cần cho một số thống kê giao thức mạng. Nếu bổ sung nhóm, giữ lại các tùy chọn đang cần thay vì ghi đè chúng tùy tiện. Thay `SADC_OPTIONS` không bổ sung dữ liệu thiếu vào tệp hiện hữu; chờ tệp mới hoặc ghi phiên riêng để kiểm tra. [Tùy chọn bộ thu thập sadc](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/man/sadc.in)

Theo dõi dung lượng sau khi giảm chu kỳ hoặc tăng số thiết bị. Đừng giả định máy 4 CPU và máy nhiều trăm CPU tạo lượng dữ liệu như nhau. Giữ bản dữ liệu sự cố cần điều tra ở nơi được quản lý trước khi đến hạn dọn; tệp có thể tiết lộ tên máy và quy luật tải.

## 8. Chẩn đoán lỗi thường gặp

| Biểu hiện | Kiểm tra và xử lý |
|---|---|
| `Cannot open ... No such file or directory` | Kiểm tra đúng ngày, thư mục, quyền đọc và lịch đã bật từ lúc nào |
| Có tệp nhưng không có dòng mới | Xem timer, journal, dung lượng đĩa và kết quả chạy collector |
| `Requested activities not available in file` | Nhóm chưa được thu khi tạo tệp; không thể dựng lại bằng cách đổi cờ đọc |
| `Invalid system activity file` | Xác nhận là tệp nhị phân và phiên bản đọc tương thích, không đưa tệp `sarDD` văn bản vào `sar -f` |
| `LINUX RESTART` hoặc mất mốc | Xem reboot, suspend và log collector; khoảng trống không phải tài nguyên bằng 0 |

Khi nâng cấp sysstat làm tệp cũ không đọc được, giữ bản gốc. `sadf -c` có thể chuyển đổi những định dạng cũ được hỗ trợ, nhưng phải xuất ra **tệp khác**. Không xóa toàn bộ lịch sử như bước khắc phục đầu tiên. [FAQ về lỗi dữ liệu sysstat](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/FAQ.md)

Tệp đã nén cần được giải nén ra bản sao trước khi phân tích. Ví dụ với gzip, dùng thư mục lab đã tạo ở trên:

~~~bash
gzip -dc /var/log/sysstat/sa16.gz > "$WORK/sa16"
sar -u -f "$WORK/sa16"
~~~

Lệnh này không thay thế tệp nén gốc. Nếu quyền đọc bị hạn chế, dùng quyền quản trị phù hợp cho thao tác đọc, không nới quyền toàn thư mục.

## 9. Checklist trước khi kết luận

- [ ] Dữ liệu đã được thu trước và trong sự cố, có kiểm tra lịch tự động.
- [ ] Tệp đúng máy, đúng ngày và đúng múi giờ.
- [ ] Đã xác định khoảng lấy mẫu, reboot và khoảng mất dữ liệu.
- [ ] Đã đối chiếu ít nhất hai nhóm tài nguyên trong cùng cửa sổ.
- [ ] Đã so với mức nền, không chỉ nhìn dòng `Average:` cả ngày.
- [ ] Phân biệt quan sát, giả thuyết và kết luận có bằng chứng.
- [ ] Bản dữ liệu phục vụ điều tra đã được giữ trước hạn dọn.

**Điểm cần nhớ:** giá trị của sysstat nằm ở việc thu thập sớm và đọc đúng ngữ cảnh. Một biểu đồ đẹp không bù được lịch sử chưa từng được ghi.
