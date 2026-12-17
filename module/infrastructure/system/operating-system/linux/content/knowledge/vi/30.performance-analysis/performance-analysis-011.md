# Phân biệt vấn đề tài nguyên máy chủ với giới hạn của ứng dụng

## Mục tiêu bài học

Trong chương Hiệu năng của module Linux, bài này hướng dẫn xác định **yêu cầu đang chờ ở đâu** trước khi nâng cấu hình máy hoặc sửa ứng dụng. Môi trường minh họa là Ubuntu Server dùng systemd; các lệnh lấy mẫu không phụ thuộc giao diện đồ họa nên cũng áp dụng được khi chẩn đoán máy trạm.

Sau bài học, bạn có thể:

- Phân biệt thiếu tài nguyên toàn máy, giới hạn do hệ điều hành áp đặt, giới hạn bên trong ứng dụng và sự chậm trễ ở dịch vụ phụ thuộc.
- Ghép số liệu máy chủ với số liệu tiến trình, luồng và yêu cầu trong cùng khoảng thời gian.
- Đưa ra một giả thuyết có thể kiểm chứng, chọn thay đổi nhỏ phù hợp và đánh giá lại bằng kết quả phục vụ người dùng.

> CPU tổng thấp không chứng minh ứng dụng còn khả năng xử lý. CPU tổng cao cũng chưa chứng minh cần mua thêm CPU.

## 1. Đặt đúng câu hỏi: hàng đợi nằm ở lớp nào?

Một yêu cầu HTTP có thể đi qua nhiều điểm chờ:

```text
Máy tạo tải
    → mạng / reverse proxy
    → hàng đợi tiếp nhận
    → worker / event loop
    → khóa / connection pool
    → cơ sở dữ liệu hoặc API khác
    → phản hồi
```

Thời gian nhìn từ phía khách bao gồm thời gian xử lý và thời gian chờ. Một API mất 900 ms không nhất thiết tiêu thụ 900 ms CPU. Nó có thể chạy CPU rất ngắn rồi chờ kết nối cơ sở dữ liệu.

Để tránh quy mọi lỗi vào hai nhãn “máy yếu” và “code chậm”, hãy dùng bốn nhóm chẩn đoán:

| Nhóm | Ý nghĩa | Bằng chứng cần tìm | Hướng xử lý phù hợp |
| --- | --- | --- | --- |
| Tài nguyên toàn máy | Nhiều tác vụ cạnh tranh tài nguyên thực sự đang thiếu | CPU bận trên nhiều lõi, áp lực bộ nhớ hoặc hàng đợi I/O tương ứng với thời điểm chậm | Giảm công việc, cô lập tải cạnh tranh hoặc tăng đúng tài nguyên |
| Chính sách cấp phát | Máy còn dư nhưng dịch vụ bị giới hạn phần được dùng | Quota, CPU affinity, giới hạn bộ nhớ, file descriptor hoặc số task tác động đến dịch vụ | Kiểm tra lý do đặt giới hạn rồi điều chỉnh có kiểm soát |
| Giới hạn ứng dụng | Ứng dụng không sử dụng được phần tài nguyên còn dư | Một worker bận, khóa tuần tự, pool đầy, hàng đợi nội bộ tăng | Sửa cách thực thi, cấu hình mức song song hoặc tối ưu đoạn nóng |
| Dịch vụ phụ thuộc | Thời gian bị mất ngoài tiến trình đang xem | Trace cho thấy chờ DB, DNS, dịch vụ HTTP hoặc lưu trữ từ xa | Điều tra đúng phụ thuộc, truy vấn, timeout và chính sách retry |

Bốn nhóm có thể xuất hiện cùng lúc. Một truy vấn kém hiệu quả có thể khiến máy DB hết CPU; một memory leak có thể đẩy dịch vụ đến giới hạn bộ nhớ. Kết luận tốt cần tách **điểm nghẽn hiện tại** khỏi **nguyên nhân tạo ra nhu cầu tài nguyên**.

Các hướng xử lý trong bảng là giả thuyết thao tác, không phải quy tắc suy ra chỉ từ một chỉ số.

## 2. Bắt đầu từ chất lượng phục vụ, không bắt đầu từ phần trăm CPU

### 2.1. Chốt một cửa sổ quan sát

Trước khi chạy công cụ, ghi lại:

- Máy, phiên bản ứng dụng, cấu hình triển khai và thời gian có múi giờ.
- Endpoint hoặc loại tác vụ bị ảnh hưởng.
- Tốc độ yêu cầu đầu vào, tốc độ hoàn thành và số yêu cầu đang chờ.
- p50, p95, p99 của độ trễ; tỷ lệ lỗi và timeout.
- Thay đổi gần nhất: bản triển khai, lịch chạy batch, lượng dữ liệu, cấu hình pool hoặc hạn mức.
- Phạm vi: chỉ một endpoint, một instance hay nhiều dịch vụ trên cùng máy.

Ví dụ, “p95 tăng từ 80 ms lên 900 ms trong khi đầu vào giữ ở 300 yêu cầu/giây” hữu ích hơn “máy có vẻ chậm”. p95 là giá trị mà khoảng 95% mẫu không vượt quá trong cửa sổ đo; nó không cho biết riêng thời gian thực thi CPU.

Luôn phân biệt **offered load** là tải được gửi vào và **completed throughput** là lượng công việc hoàn thành. Khi hàng đợi tăng, hai con số có thể khác nhau rõ rệt. Nếu chỉ đếm yêu cầu thành công, hệ thống từ chối nhiều yêu cầu có thể trông nhanh hơn một cách giả tạo.

### 2.2. Có một mốc bình thường để so sánh

So cùng loại yêu cầu, kích thước dữ liệu, trạng thái cache và thời lượng đo. Một tỷ lệ CPU giống nhau có thể phục vụ lượng công việc rất khác nhau giữa hai bản ứng dụng.

Không trộn số liệu hôm qua với log hôm nay để kết luận quan hệ nhân quả. Nếu dữ liệu chỉ có độ phân giải một phút, nó có thể che khuất một đợt nghẽn kéo dài vài giây.

## 3. Quan sát từ toàn máy xuống tiến trình

### 3.1. Chuẩn bị công cụ trên Ubuntu

Bài dùng `vmstat`, `free`, `mpstat`, `pidstat` và `iostat`. Ba lệnh sau thuộc gói `sysstat`. Nếu máy thực hành chưa có, có thể cài:

```bash
sudo apt update
sudo apt install sysstat
```

Đây là thao tác thay đổi gói cài đặt, chỉ thực hiện trên máy bạn được phép quản trị. Không cần bật bộ thu thập lịch sử của sysstat chỉ để lấy mẫu trực tiếp bằng các lệnh trong bài.

Các lệnh quan sát dưới đây không sửa cấu hình dịch vụ. Việc đọc tiến trình người khác hoặc kernel journal có thể cần quyền bổ sung. Chỉ cấp quyền đủ dùng; không đưa log chứa token, thông tin khách hàng hoặc tham số bí mật vào báo cáo.

### 3.2. Lấy mẫu trong lúc sự cố diễn ra

Chọn dịch vụ thực tế thay cho tên minh họa:

```bash
UNIT=demo-api.service

date --iso-8601=seconds
systemctl show "$UNIT" -p MainPID -p ControlGroup
PID=$(systemctl show "$UNIT" -p MainPID --value)
printf 'PID=%s\n' "$PID"
```

Chỉ dùng các lệnh có `"$PID"` phía sau khi PID khác 0 và đúng tiến trình cần quan sát. Nếu MainPID là supervisor, phải xác định thêm các worker xử lý yêu cầu, không chỉ đo supervisor.

Mở các terminal riêng để các phép đo sau bao phủ cùng khoảng 30 giây. Chạy tuần tự sẽ tạo các cửa sổ khác nhau:

```bash
# Toàn máy
vmstat 1 31
mpstat -P ALL 1 30
iostat -xz -y 1 30
free -h

# Tiến trình và từng luồng; thay PID nếu worker không phải MainPID
pidstat -t -u -r -d -w -p "$PID" 1 30
```

Với `vmstat`, bỏ báo cáo đầu khi so sánh các tốc độ trong thời gian lấy mẫu vì phần thống kê ban đầu phản ánh từ lúc khởi động. Các dòng sau phản ánh từng khoảng đo. Cột `r` mô tả tác vụ runnable, `b` mô tả tác vụ ngủ không ngắt được; `si/so` giúp quan sát hoạt động swap. Đối chiếu định nghĩa trên máy bằng `man vmstat`. [Ubuntu: vmstat(8)](https://manpages.ubuntu.com/manpages/bionic/man8/vmstat.8.html)

`mpstat -P ALL` cho phép xem từng CPU thay vì chỉ trung bình toàn máy. Với `pidstat`, `-t` mở chi tiết luồng; không dùng `-I` trong bài để tránh chia mức sử dụng CPU của task cho tổng số CPU. Do đó một luồng dùng gần trọn một CPU có thể hiện gần 100% dù máy nhiều CPU. [sysstat: mpstat](https://github.com/sysstat/sysstat/blob/master/man/mpstat.1), [sysstat: pidstat](https://github.com/sysstat/sysstat/blob/master/man/pidstat.1)

Nếu một luồng di chuyển giữa các CPU, không nhất thiết có đúng một CPU luôn đạt 100% ở mọi mẫu. Phải kết hợp quan sát luồng và các CPU, thay vì yêu cầu hai biểu đồ có hình dạng giống nhau.

### 3.3. Đọc số liệu để đặt câu hỏi tiếp theo

| Quan sát đồng thời với độ trễ tăng | Câu hỏi kiểm chứng tiếp theo |
| --- | --- |
| Nhiều CPU bận, hàng đợi runnable duy trì cao | Tiến trình nào tạo công việc? Dịch vụ đang cạnh tranh với batch khác hay bản thân nó có nhu cầu CPU cao? |
| CPU trung bình thấp nhưng một luồng gần trọn một CPU | Có đường xử lý tuần tự, một worker, khóa hoặc affinity đang giới hạn mức song song không? |
| Bộ nhớ khả dụng giảm và hoạt động thu hồi/swap tăng | Áp lực là toàn máy hay chỉ một cgroup? Có tăng bộ nhớ theo số yêu cầu đang chờ không? |
| I/O latency và hàng đợi thiết bị tăng | Dịch vụ có thực sự phát I/O lên thiết bị đó? Có quota I/O hoặc tác vụ khác cạnh tranh không? |
| CPU, RAM và I/O cục bộ chưa có dấu hiệu tương ứng | Thời gian chờ pool, khóa hoặc dịch vụ từ xa nằm ở đâu trong trace? |
| Mạng có lỗi hoặc retransmission tăng | Tác động ở interface, tuyến mạng hay phía đích? Không kết luận bằng số kết nối đơn thuần |

Đây là bảng định hướng điều tra, không có ngưỡng phần trăm dùng chung cho mọi hệ thống.

Với bộ nhớ, cột `available` của `free` hữu ích hơn việc xem riêng `free`: nó ước lượng phần có thể dùng để khởi chạy ứng dụng mới mà không cần swap, có xét phần bộ nhớ có thể thu hồi. Không xóa cache chỉ vì lượng RAM trống nhỏ. [Ubuntu: free(1)](https://manpages.ubuntu.com/manpages/noble/man1/free.1.html)

Với thiết bị khối, `await` gồm thời gian xếp hàng và phục vụ; `aqu-sz` biểu diễn độ dài hàng đợi trung bình. Không xem `%util=100` là bằng chứng tuyệt đối SSD/NVMe đã đạt trần, vì thiết bị phục vụ song song có thể không thể hiện giới hạn theo cách đó. `-y` bỏ báo cáo ban đầu tính từ lúc khởi động. [sysstat: iostat](https://github.com/sysstat/sysstat/blob/master/man/iostat.in)

### 3.4. Dùng PSI làm bằng chứng bổ sung

Nếu kernel cung cấp giao diện PSI:

```bash
cat /proc/pressure/cpu
cat /proc/pressure/memory
cat /proc/pressure/io
```

PSI phản ánh thời gian tác vụ bị trì hoãn bởi thiếu tài nguyên. `some` là lúc có ít nhất một tác vụ bị stall; `full` là lúc mọi tác vụ không idle đều bị stall đồng thời. Các `avg10/60/300` là tỷ lệ theo cửa sổ tương ứng, không phải phần trăm sử dụng tài nguyên. `full` cho CPU ở phạm vi toàn hệ thống không có ý nghĩa như với memory/I/O. [Linux Kernel: PSI](https://docs.kernel.org/accounting/psi.html)

PSI thấp không loại trừ hàng đợi bên trong ứng dụng. Yêu cầu HTTP đang nằm trong queue của một event loop không nhất thiết tương ứng với nhiều task runnable mà kernel có thể đếm.

## 4. Kiểm tra tài nguyên dịch vụ thực sự được phép dùng

### 4.1. Dung lượng toàn máy khác ngân sách của dịch vụ

Một máy có tám CPU không có nghĩa dịch vụ được dùng tám CPU. Trên systemd, `CPUQuota=100%` biểu diễn ngân sách tương đương một CPU, không phải 100% của toàn máy. `AllowedCPUs` giới hạn tập CPU; `EffectiveCPUs` phản ánh tập có hiệu lực sau các ràng buộc cấp cha. [systemd: Resource control](https://www.freedesktop.org/software/systemd/man/255/systemd.resource-control.html)

Xem cấu hình và trạng thái mà không sửa chúng:

```bash
systemctl show "$UNIT" \
  -p ControlGroup -p AllowedCPUs -p EffectiveCPUs \
  -p MemoryHigh -p MemoryMax -p TasksMax -p LimitNOFILE

grep '^Cpus_allowed_list:' "/proc/$PID/status"
cat "/proc/$PID/cgroup"
cat "/proc/$PID/limits"
```

Đọc `/proc/PID/limits` của đúng worker thay vì lấy `ulimit -a` trong shell đăng nhập làm kết luận. `LimitNOFILE` là một giới hạn tài nguyên khi systemd khởi chạy tiến trình; giới hạn mềm/cứng và hành vi ứng dụng phải được xem cùng nhau. [systemd: Execution environment](https://www.freedesktop.org/software/systemd/man/255/systemd.exec.html)

Thông tin trạng thái theo PID có sẵn qua `/proc`. Không đọc hàng loạt `environ` hoặc `cmdline` chỉ để tìm giới hạn, vì chúng có thể chứa bí mật không cần cho chẩn đoán. [Linux Kernel: /proc filesystem](https://docs.kernel.org/filesystems/proc.html)

### 4.2. Đối chiếu cgroup v2 và các cấp cha

Phần này giả định đang ở **host**, cgroup v2 được mount tại `/sys/fs/cgroup`, và dịch vụ không nằm trong một namespace cgroup che khuất cấp cha. Kiểm tra:

```bash
findmnt -t cgroup2
```

Nếu là cgroup v1 hoặc mount khác, không sao chép nguyên đường dẫn dưới đây. Nếu đang ở trong container, cần đối chiếu thêm từ host hoặc công cụ quản trị container được phép dùng.

```bash
CG=$(systemctl show "$UNIT" -p ControlGroup --value)
# Chỉ tiếp tục khi CG không rỗng, là đường dẫn của đúng dịch vụ.
LEAF="/sys/fs/cgroup$CG"

cat "$LEAF/cpu.max"
cat "$LEAF/cpu.stat"
cat "$LEAF/cpuset.cpus.effective"

# Đọc lại cpu.stat sau 30 giây tải để so phần tăng của bộ đếm.
sleep 30
cat "$LEAF/cpu.stat"
```

`cpu.max` có dạng ngân sách/chu kỳ, tính bằng microsecond: `50000 100000` tương đương 0,5 CPU theo thời gian; `max` bỏ trần tại cấp đó. Xem mức tăng `nr_throttled` và `throttled_usec`, đồng thời kiểm tra quota ở các cấp cha. `memory.high` gây reclaim/throttling, khác `memory.max` là giới hạn cứng; xem thêm `memory.events`. [Linux Kernel: Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html)

Có thể đọc các file CPU lên từng cấp cha bằng vòng lặp chỉ đọc:

```bash
D="$LEAF"
while [ "$D" != /sys/fs/cgroup ]; do
  printf '\n[%s]\n' "$D"
  for F in cpu.max cpu.stat cpuset.cpus.effective; do
    if [ -r "$D/$F" ]; then
      printf '%s: ' "$F"
      cat "$D/$F"
    fi
  done
  D=$(dirname "$D")
done
```

Chỉ chạy vòng lặp khi đã xác nhận `LEAF` là đường dẫn cgroup hợp lệ bên dưới mount nêu trên. File không đọc được là thiếu bằng chứng, không phải bằng chứng rằng không có giới hạn. Nếu worker nằm trong cgroup con, phải bắt đầu từ cgroup của worker đó.

Một quota hữu hạn chưa chứng minh nó gây chậm. Cần thấy dịch vụ chạm ngân sách trong lúc độ trễ tăng. Tương tự, một bộ đếm throttling khác 0 có thể là dấu vết cũ; cần so mức tăng giữa hai lần đọc trong cùng cửa sổ.

### 4.3. Không đồng nhất giới hạn vận hành với lỗi code

Nếu host còn dư nhưng dịch vụ bị chặn bởi hạn mức, kết luận trước mắt là **nghẽn ở phần được cấp**. Có thể hạn mức quá thấp, nhưng cũng có thể nhu cầu tăng do bản triển khai mới. Đừng bỏ toàn bộ giới hạn trước khi hiểu lý do bảo vệ các dịch vụ khác.

Nếu CPU, RAM còn dư và không thấy chính sách đang tác động, mới tiếp tục kiểm tra mức song song, hàng đợi và thời gian chờ của ứng dụng. “Chưa tìm thấy bằng chứng” phải được ghi đúng như vậy, không đổi thành “đã chứng minh máy chủ bình thường”.

## 5. Khi nào cần số liệu bên trong ứng dụng?

Công cụ Linux cho biết task được chạy, bị trì hoãn hoặc tạo I/O như thế nào. Nó không biết một request đang đợi slot trong pool nào. Để nối hai phía, cần số liệu có cùng thời gian:

| Chỉ số ứng dụng | Cách dùng trong suy luận |
| --- | --- |
| Số worker đang hoạt động và số worker tối đa | Xác định giới hạn cấu hình có đang bị chạm không |
| Độ dài queue và thời gian chờ trước khi xử lý | Tách chờ tiếp nhận khỏi thời gian thực thi |
| Kết nối pool đang dùng, số lượt đợi và thời gian đợi | Phân biệt pool thiếu slot với truy vấn phía DB chậm |
| Event-loop lag hoặc thời gian pause runtime | Tìm khoảng ngừng xử lý mà CPU tổng có thể không phản ánh rõ |
| Trace của yêu cầu chậm | Chia thời gian giữa xử lý cục bộ, DB, DNS và API phụ thuộc |
| CPU profile hoặc stack theo thời gian | Tìm đoạn nóng, khóa hoặc đường xử lý tuần tự để kiểm chứng |

Không tăng connection pool chỉ vì thấy nó đầy. Nếu DB đã quá tải, nhiều kết nối hơn có thể làm hàng đợi chuyển sang DB và tăng timeout. Cần biết pool đầy vì mức song song quá thấp hay vì mỗi kết nối bị giữ quá lâu.

Tương tự, nhiều thread ở trạng thái ngủ không tự chứng minh deadlock. Cần xem chúng đợi gì và có tiến triển theo thời gian hay không. Việc thu profile hoặc stack trên production phải theo quyền truy cập và ngân sách overhead của hệ thống.

## 6. Ví dụ xuyên suốt: máy tám CPU nhưng API chỉ dùng gần một CPU

### 6.1. Đề bài và dữ kiện

Đây là tình huống giả lập để thực hành đọc bằng chứng, không phải kết quả chạy trên máy của bạn.

Một dịch vụ `demo-api.service` chạy trên Ubuntu Server, có tám CPU logic và 16 GiB RAM. Một worker xử lý endpoint biến đổi dữ liệu. Mục tiêu là p95 không quá 200 ms và lỗi dưới 1% ở 300 yêu cầu/giây.

Máy tạo tải riêng đã được kiểm tra còn dư năng lực. Tập dữ liệu, kích thước request và bản ứng dụng giữ nguyên. Trong cửa sổ một phút:

| Dữ kiện | Kết quả đo giả lập |
| --- | --- |
| Đầu vào | 300 yêu cầu/giây |
| Hoàn thành thành công | Khoảng 245 yêu cầu/giây |
| Hàng đợi | Tăng dần, sau đó bắt đầu timeout |
| p95 đo từ phía khách | 900 ms |
| CPU toàn máy | Khoảng 14% bận, khoảng 86% idle |
| Luồng worker xử lý chính | 98% CPU theo cách hiển thị pidstat không dùng `-I` |
| Bộ nhớ | 10 GiB available; không thấy swap I/O trong cửa sổ |
| I/O khối | Không có thay đổi đáng kể so với mốc bình thường |
| Quota và tập CPU | Không có quota hữu hạn ở dịch vụ và các cấp cha; worker được phép dùng CPU 0–7 |
| Bộ đếm throttling | Không tăng trong cửa sổ đo |
| Trace/profile đã thu với overhead chấp nhận được | Phần nóng nằm trong xử lý CPU của một worker; không thấy DB hay HTTP từ xa chiếm thời gian đáng kể |

Dữ liệu profile ở tải nhẹ cho biết mỗi yêu cầu cần xấp xỉ **4 ms CPU** trên worker đó. Con số này là CPU time, không phải p95 của request.

### 6.2. Tự phân tích trước khi xem lời giải

1. Vì sao CPU toàn máy chỉ khoảng 14% nhưng hàng đợi vẫn tăng?
2. Bằng chứng nào giúp tách giới hạn quota khỏi giới hạn một worker?
3. Thêm tám CPU mà giữ nguyên đường thực thi sẽ giải quyết được gì?
4. Thử nghiệm nhỏ nào đáng làm trước khi quyết định nâng máy?

### 6.3. Đối chiếu lời giải

**Bước 1: tính trần lý tưởng của đường xử lý tuần tự.**

Một worker chỉ chạy trên một CPU tại mỗi thời điểm. Với nhu cầu 4 ms CPU/yêu cầu:

```text
Năng lực lý tưởng ≈ 1.000 ms CPU/giây ÷ 4 ms CPU/yêu cầu
                 ≈ 250 yêu cầu/giây

Nhu cầu CPU ở 300 yêu cầu/giây
                 ≈ 300 × 4 ms
                 ≈ 1.200 ms CPU/giây
                 ≈ 1,2 CPU
```

Đây là ước lượng năng lực, không phải cam kết thông lượng. Overhead và biến động thời gian xử lý có thể làm kết quả thực tế thấp hơn. Nó cũng không đủ để tính chính xác p95 vì chưa biết phân bố thời gian phục vụ và mẫu đến của request.

**Bước 2: đối chiếu với số liệu tiến trình và host.**

Worker tiêu thụ gần một CPU nên lượng bận của riêng worker, tính trên toàn máy, xấp xỉ:

```text
98% ÷ 8 ≈ 12,25% năng lực CPU tổng
```

Cộng hoạt động hệ điều hành và tiến trình khác, mức tổng khoảng 14% là hợp lý. Bảy CPU còn dư không giúp đường xử lý tuần tự tự chạy song song.

Đầu vào 300 nhưng chỉ hoàn thành khoảng 245 yêu cầu/giây, nên hàng đợi có xu hướng tăng. Vì vậy có thể đồng thời thấy máy còn nhiều CPU idle và request bị timeout.

**Bước 3: phân loại bằng chứng.**

- Không có quota hữu hạn hoặc affinity thu hẹp, không tăng throttling: dữ kiện của ca này không ủng hộ giả thuyết “dịch vụ bị quota chặn ở một CPU”.
- Một worker gần trọn một CPU, profile tập trung ở xử lý cục bộ: ủng hộ giả thuyết đường xử lý ứng dụng đang giới hạn mức song song.
- Không thấy áp lực RAM, I/O hay phụ thuộc tương ứng: chưa có lý do chọn nâng RAM hoặc đổi đĩa cho ca này.

Kết luận: **điểm nghẽn nằm ở năng lực xử lý của một worker; chưa có bằng chứng toàn bộ CPU máy chủ đã cạn**. Có sử dụng CPU cao ở một luồng, nhưng điều đó khác với thiếu tổng số CPU.

**Bước 4: chọn một phép thử có khả năng bác bỏ giả thuyết.**

Trên staging, thử cấu hình hai worker nếu ứng dụng hỗ trợ và dữ liệu dùng chung an toàn. Giữ nguyên tài nguyên máy, loại request và đầu vào 300 yêu cầu/giây; kiểm tra lại memory, pool và tải xuống DB vì chúng có thể tăng theo số worker.

Nếu mỗi worker độc lập và phân tải cân bằng, năng lực CPU lý tưởng của hai worker là khoảng 500 yêu cầu/giây. Đây là dự đoán để kiểm chứng, không phải kết quả đảm bảo. Nếu throughput không tăng, cần tìm khóa dùng chung, phân tải lệch hoặc một giới hạn khác.

Một kết quả giả lập phù hợp với giả thuyết là: hoàn thành đủ 300 yêu cầu/giây, hàng đợi không tăng, p95 còn 70 ms, lỗi 0,1%, CPU tổng khoảng 17%, RAM vẫn trong ngân sách. Mức CPU không phải tăng gấp đôi ở cùng tải 300, vì công việc cần hoàn thành vẫn chỉ khoảng 1,2 CPU cộng overhead.

**Bước 5: quyết định sau phép thử.**

Nếu kết quả được lặp lại, ưu tiên mức song song phù hợp hoặc tối ưu phần xử lý tốn CPU trước khi nâng số CPU. Nếu ứng dụng bắt buộc tuần tự, cần đánh giá giảm CPU time mỗi request, CPU có hiệu năng đơn luồng tốt hơn, hoặc tách tải thành các instance độc lập khi nghiệp vụ cho phép.

Không cam kết rằng “hai worker luôn nhanh gấp đôi”. Thử nghiệm này chỉ trả lời giới hạn nào đang tác động trong ca cụ thể.

## 7. Kiểm chứng thay đổi để tránh chữa nhầm

Trước mỗi thử nghiệm, ghi đủ năm nội dung:

1. **Giả thuyết:** tài nguyên hoặc điểm chờ nào đang giới hạn?
2. **Bằng chứng:** chỉ số nào thay đổi cùng độ trễ, tại phạm vi nào?
3. **Thay đổi duy nhất:** tăng worker, tối ưu đoạn nóng hay điều chỉnh hạn mức nào?
4. **Dự đoán:** throughput, queue và p95 phải thay đổi ra sao nếu giả thuyết đúng?
5. **Điều kiện dừng và hoàn tác:** lỗi, timeout, RAM hoặc tải phụ thuộc vượt ngưỡng nào thì quay lại?

So sánh sau giai đoạn khởi động/cache warm-up tương đương. Giữ cách đo lỗi và timeout như cũ. Không đồng thời tăng worker, nới quota và đổi truy vấn rồi quy thành công cho một thay đổi cụ thể.

Trong production, ưu tiên canary hoặc phạm vi nhỏ được phép thực hiện. Không dùng benchmark tải lớn trên máy đang phục vụ khách chỉ để “xem có nghẽn không”. Không vô hiệu hóa OOM protection, xóa cache hoặc nâng mọi hạn mức như một bước chẩn đoán mặc định.

Một thay đổi đạt yêu cầu khi chất lượng phục vụ cải thiện dưới tải mục tiêu mà không đẩy lỗi sang dịch vụ khác. CPU dùng nhiều hơn có thể là kết quả tốt nếu trước đó ứng dụng không khai thác được tài nguyên; CPU dùng ít hơn cũng có thể là kết quả tốt nếu lượng công việc thừa đã được loại bỏ.

## 8. Mẫu kết luận có thể bàn giao

```text
Phạm vi và thời gian:
Triệu chứng người dùng / SLO:
Tải đầu vào và thông lượng hoàn thành:
Điểm chờ hoặc tài nguyên nghi ngờ:
Bằng chứng ở host:
Bằng chứng ở process / thread / cgroup:
Bằng chứng ở ứng dụng / phụ thuộc:
Những giả thuyết chưa loại trừ:
Thay đổi nhỏ đã thử:
Kết quả, điều kiện hoàn tác và bước tiếp theo:
```

Không viết “máy khỏe, lỗi ứng dụng” nếu mới xem một ảnh chụp CPU. Hãy viết cụ thể, chẳng hạn: “Trong cửa sổ đo, một worker dùng gần một CPU, queue tăng, không tăng throttling; phép thử hai worker trên cùng máy cải thiện throughput và p95. Điểm nghẽn hiện tại là mức song song của đường xử lý này.”

## Ghi nhớ

- Tìm nơi thời gian bị mất và hàng đợi tích tụ, không quyết định bằng một phần trăm.
- Luôn tách tài nguyên toàn máy khỏi tài nguyên tiến trình được phép dùng.
- Ghép bằng chứng host, cgroup, luồng và ứng dụng trong cùng thời gian.
- Một phép thử có kiểm soát và kết quả phục vụ đo lại có giá trị hơn việc nâng cấu hình theo phỏng đoán.

