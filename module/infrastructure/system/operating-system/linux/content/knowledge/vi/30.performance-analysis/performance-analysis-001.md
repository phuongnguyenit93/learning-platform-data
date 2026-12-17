# Thiết lập đường cơ sở và chỉ số đáp ứng theo khối lượng công việc

## Mục tiêu

Sau bài này, bạn có thể mô tả một khối lượng công việc đủ rõ để đo lại, chọn chỉ số phản ánh trải nghiệm người dùng, thu thập số liệu Linux trong cùng cửa sổ thời gian và nhận biết một thay đổi có làm hiệu năng xấu đi hay không.

Môi trường thực hành là Ubuntu 24.04 LTS. Các số liệu trong ví dụ là **dữ liệu giả lập để học cách phân tích**, không phải kết quả benchmark của Ubuntu hay cam kết hiệu năng cho phần cứng cụ thể. Không cần thay kernel, chỉnh tham số hệ thống hoặc nâng cấp máy để làm bài này.

## 1. Đường cơ sở phải gắn với công việc cụ thể

Đường cơ sở hiệu năng, hay baseline, là tập kết quả tham chiếu được ghi nhận khi hệ thống chạy một công việc xác định trong điều kiện đã biết. Một baseline hữu ích trả lời được:

- Hệ thống đang phục vụ việc gì, bao nhiêu và cho ai?
- Kết quả có đúng không, có hoàn thành đúng hạn không?
- Phân bố thời gian đáp ứng và mức sử dụng tài nguyên ra sao?
- Đo bằng cách nào để lần sau có thể so sánh công bằng?

Câu “CPU thường ở 35%” thiếu thông tin để đánh giá hiệu năng. Nếu hôm qua máy xử lý 40 yêu cầu/giây, hôm nay chỉ xử lý 10 yêu cầu/giây thì CPU giảm chưa chắc là cải thiện. Tương tự, một tác vụ dựng phần mềm dùng gần hết CPU nhưng hoàn thành sớm và không ảnh hưởng công việc khác có thể đang hoạt động tốt.

Cần tách hai loại mốc:

| Mốc | Nội dung | Công dụng |
|---|---|---|
| Đường cơ sở | Hệ thống đã thể hiện như thế nào trong điều kiện đo | Nhận biết thay đổi, lập giả thuyết điều tra |
| Mục tiêu chấp nhận | Người dùng hoặc nghiệp vụ cần kết quả như thế nào | Quyết định đạt hay không đạt |

Hệ thống có thể giống baseline nhưng baseline vốn đã quá chậm. Ngược lại, một bản cập nhật có thể chậm hơn baseline mà vẫn đạt mục tiêu. Vì vậy phải báo cáo cả hai, không tự đổi mục tiêu theo kết quả vừa đo. Cách tách chỉ số quan sát được và mục tiêu dịch vụ được trình bày trong [Google SRE: Implementing SLOs](https://sre.google/workbook/implementing-slos/).

## 2. Viết hồ sơ khối lượng công việc trước khi đo

Khối lượng công việc, hay workload, bao gồm cả loại thao tác và cách chúng đến hệ thống. Hai bài kiểm tra đều gọi là “tải web” vẫn có thể khác nhau hoàn toàn.

| Thành phần cần ghi | Ví dụ cho dịch vụ báo cáo |
|---|---|
| Đơn vị công việc | Một yêu cầu `GET /report` trả về báo cáo đúng |
| Cơ cấu thao tác | Chỉ đọc báo cáo; không trộn đăng nhập hoặc xuất tệp lớn |
| Dữ liệu | Bộ dữ liệu cố định 100.000 bản ghi, ghi mã phiên bản dữ liệu |
| Kích thước kết quả | Khoảng 16 KiB mỗi phản hồi thành công |
| Mức tải | 40 yêu cầu mới/giây, đều theo thời gian |
| Trạng thái ban đầu | Dịch vụ đã khởi động; làm nóng 60 giây, không tính vào cửa sổ đo |
| Cửa sổ đo | 300 giây; theo dõi phần yêu cầu còn lại cho đến kết thúc hoặc timeout |
| Máy gửi tải | Máy riêng, cùng đường mạng ở mọi lần đo |
| Quy tắc thành công | HTTP 200 và vượt qua kiểm tra nội dung báo cáo |
| Timeout và retry | Timeout 2 giây; không tự thử lại trong bài so sánh |

Ngoài ra ghi phiên bản Ubuntu, kernel đang chạy, số CPU logic, RAM, kiểu ổ lưu trữ, giới hạn máy ảo/container, phiên bản ứng dụng và cấu hình dịch vụ. Ghi cả trạng thái cache, mã hóa TLS, tái sử dụng kết nối, tác vụ sao lưu hoặc công việc nền đang diễn ra.

Đối với máy trạm, có thể thay workload trên bằng “mở cùng một dự án sau khi đăng nhập” hoặc “biên dịch cùng một commit với cùng số luồng”. Đơn vị đầu ra khi đó là dự án mở thành công hoặc một lần build đúng, không phải yêu cầu HTTP.

### 2.1. Tải đến và số công việc đồng thời không thay thế cho nhau

- **Mô hình mở:** công việc mới được lên lịch theo tốc độ định trước, không chờ công việc trước hoàn tất. Phải theo dõi xem máy gửi tải có thực sự phát đủ không.
- **Mô hình đóng:** giữ một số người dùng hoặc luồng làm việc; mỗi luồng chờ xong rồi mới gửi tiếp. Khi hệ thống chậm, tốc độ gửi có thể tự giảm.

Vì vậy, “20 người dùng đồng thời” không có nghĩa là “20 yêu cầu/giây”. Một bài thử đóng có thể che khuất ảnh hưởng của tải đến không đổi nếu người đọc chỉ nhìn độ trễ mà bỏ qua tốc độ gửi thực tế. Đây là khác biệt được giải thích trong [tài liệu mô hình tải của Grafana k6](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/).

## 3. Chọn chỉ số theo đầu ra cần đạt

### 3.1. Bộ chỉ số tối thiểu

Một dịch vụ tương tác nên có bốn nhóm: độ trễ, lượng công việc, lỗi và dấu hiệu bão hòa. Chúng giúp nối triệu chứng người dùng thấy với trạng thái bên trong hệ thống. Đây cũng là bốn nhóm tín hiệu được [Google SRE](https://sre.google/sre-book/monitoring-distributed-systems/) đề xuất.

| Nhóm | Chỉ số thực hành | Đơn vị/phạm vi cần công bố |
|---|---|---|
| Thời gian đáp ứng | p50, p95, p99 và số mẫu | ms/yêu cầu; đo tại client hay server |
| Lượng công việc | Tốc độ dự kiến, thực gửi, hoàn tất, hoàn tất đúng | Yêu cầu/giây; cùng định nghĩa cửa sổ |
| Độ đúng và lỗi | Số lỗi HTTP, lỗi nội dung, timeout, lỗi kết nối | Số lượng và tỷ lệ trên mẫu số xác định |
| Bão hòa | Hàng đợi, CPU pressure, memory pressure, I/O pressure | Số công việc chờ hoặc tỷ lệ thời gian bị trì hoãn |

Với tác vụ theo lô, ưu tiên tổng thời gian hoàn thành, số bản ghi xử lý đúng mỗi giây, phần việc tồn đọng và tỷ lệ chạy lại. Với máy trạm, ưu tiên thời gian mở ứng dụng, độ trễ thao tác và số lần đứng giao diện. Không ép mọi workload dùng cùng một chỉ số “CPU trung bình”.

### 3.2. Định nghĩa thời gian đáp ứng

Chọn rõ hai mốc bắt đầu và kết thúc:

```text
Client bắt đầu thao tác
    → kết nối/mạng → hàng đợi → xử lý → truyền kết quả
    → client nhận đủ kết quả
```

Thời gian xử lý nội bộ server chỉ bao phủ một phần đường đi trên. Không so sánh số đo server của lần A với số đo toàn trình tại client của lần B.

Nếu dùng timeout 2 giây, yêu cầu bị timeout phải được tính là thất bại. Ta chỉ biết nó chưa hoàn tất trong hạn đó, không biết thời gian hoàn thành thật sự. Không loại timeout rồi tuyên bố hệ thống nhanh hơn; cũng không tự gán thời gian hoàn thành chính xác bằng 2 giây. Báo cáo phân bố của yêu cầu thành công cùng số lượng, loại lỗi và thời gian quan sát đến khi thất bại.

### 3.3. Đọc phân vị thay vì chỉ nhìn trung bình

Sau khi sắp xếp thời gian đáp ứng tăng dần, p95 là ngưỡng mà khoảng 95% mẫu không vượt quá. Trong bài này dùng quy tắc *nearest rank*: vị trí phân vị `p` là `ceil(p × N)`, đánh số mẫu từ 1. Công cụ khác có thể nội suy nên phải ghi phương pháp.

Ví dụ 20 mẫu, đơn vị ms:

```text
40 42 43 44 45 46 47 48 49 50 51 52 53 54 55 56 57 58 200 900
```

- Trung bình: `1.990 / 20 = 99,5 ms`.
- p50: mẫu thứ `ceil(0,50 × 20) = 10`, bằng `50 ms`.
- p95: mẫu thứ 19, bằng `200 ms`.
- p99: mẫu thứ 20, bằng `900 ms`.

Với chỉ 20 mẫu, p99 gần như chỉ phản ánh mẫu lớn nhất; chưa đủ để mô tả ổn định phần đuôi. Khi xuất p99 phải kèm số mẫu và độ dài cửa sổ.

Không lấy trung bình p95 của các máy hoặc các phút để tạo “p95 toàn dịch vụ”. Muốn có phân vị gộp, cần gộp mẫu gốc hoặc phân bố tương thích rồi tính lại. Histogram có thể hỗ trợ việc gộp phân bố; phân vị tính sẵn từ summary không thể gộp theo cách đó. Xem [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/).

### 3.4. Tốc độ hoàn tất và tỷ lệ lỗi

Đặt `T` là thời gian quan sát, tính bằng giây:

```text
Tốc độ thực gửi             = số yêu cầu thực sự phát / T
Thông lượng hoàn tất        = số yêu cầu có kết quả cuối / T
Thông lượng thành công      = số yêu cầu hoàn tất đúng / T
Tỷ lệ lỗi                   = số yêu cầu thất bại / số yêu cầu trong tập xét × 100%
```

“Có kết quả cuối” gồm cả thành công và thất bại. Nếu đo theo cửa sổ thời gian thực, phân biệt yêu cầu bắt đầu và yêu cầu kết thúc trong cửa sổ. Nếu đo theo một nhóm yêu cầu được phát trong 300 giây, đợi nhóm đó kết thúc và gọi kết quả `số thành công / 300` là thông lượng chuẩn hóa theo cửa sổ phát, không lẫn với số hoàn tất đúng trong 300 giây.

Đếm mỗi yêu cầu thất bại một lần dù có nhiều dấu hiệu lỗi. Nếu có retry, lưu riêng số thao tác gốc và số lần thử, nếu không thông lượng có thể trông cao hơn chỉ vì hệ thống thử lại nhiều hơn.

## 4. Nối chỉ số đáp ứng với tài nguyên Linux

Chỉ số người dùng cho biết **có vấn đề gì**. Chỉ số hệ điều hành giúp tìm **nơi đáng điều tra**, chưa tự chứng minh nguyên nhân.

| Tài nguyên | Chỉ số nên lưu | Cách đọc thận trọng |
|---|---|---|
| CPU | Tỷ lệ theo từng CPU, `r`, `%steal` trên VM | Trung bình toàn máy có thể che một CPU nóng; `r` bao gồm tác vụ đang chạy hoặc chờ CPU |
| Bộ nhớ | `MemAvailable`, RSS theo PID, swap-in/out | `free` thấp không đủ chứng minh thiếu RAM; xem khả năng cấp thêm và trì hoãn thực tế |
| Lưu trữ | IOPS, KiB/s, `r_await`, `w_await`, `aqu-sz` | Cần biết đúng thiết bị chứa dữ liệu và cơ cấu I/O |
| Mạng | Byte/giây, gói lỗi/rơi, đường đi từ client | Lượng byte cao hoặc thấp chưa đủ kết luận đường mạng bão hòa |
| Công việc | Độ dài hàng đợi, yêu cầu đang xử lý | Hàng đợi tăng trong khi đầu ra không tăng là dấu hiệu cần chú ý |

Các trường `r`, `b`, swap và cách lấy mẫu của `vmstat` được định nghĩa trong [manual chính thức của procps-ng](https://gitlab.com/procps-ng/procps/-/raw/v4.0.4/man/vmstat.8). `r` và bộ nhớ là ảnh chụp tại thời điểm lấy mẫu; các trường tốc độ mô tả khoảng lấy mẫu. Không coi mọi cột là trung bình theo giây.

### 4.1. Ba lỗi diễn giải thường gặp

1. **Load average không phải phần trăm CPU.** Linux tính tải từ các tác vụ runnable và tác vụ ngủ không ngắt được, thường liên quan chờ I/O. Vì vậy tải cao có thể xuất hiện khi CPU còn rảnh.
2. **Bộ nhớ trống không bằng bộ nhớ có thể sử dụng.** `MemAvailable` ước lượng lượng bộ nhớ có thể cấp cho ứng dụng mới mà không cần swap.
3. **I/O wait không phải tỷ lệ thời gian mọi yêu cầu chờ đĩa.** Việc hạch toán chỉ số này có giới hạn, nhất là trên máy nhiều CPU. Dùng nó cùng số đo thiết bị và độ trễ ứng dụng, không dùng riêng để kết luận.

Các giao diện `/proc` và giới hạn hạch toán I/O được mô tả trong [tài liệu Linux kernel](https://www.kernel.org/doc/html/v6.8/filesystems/proc.html).

Với `iostat`, `r_await` và `w_await` là thời gian I/O trung bình tính bằng ms, bao gồm chờ và phục vụ. `%util` gần 100% không tự chứng minh SSD/NVMe hoặc RAID đã hết khả năng xử lý song song. Thêm `-y` để bỏ báo cáo đầu tính từ lúc khởi động. Xem [manual iostat của dự án sysstat](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/man/iostat.in).

### 4.2. Pressure Stall Information

Nếu kernel cung cấp PSI, đọc:

```bash
cat /proc/pressure/cpu
cat /proc/pressure/memory
cat /proc/pressure/io
```

Ví dụ minh họa:

```text
some avg10=2.00 avg60=1.50 avg300=0.80 total=1200000
```

`some` biểu thị thời gian có ít nhất một tác vụ bị trì hoãn vì tài nguyên tương ứng. `avg10`, `avg60`, `avg300` là phần trăm theo các khoảng xu hướng; `total` là bộ đếm tích lũy tính bằng microsecond. `cpu some avg10=2.00` không có nghĩa CPU sử dụng 2%.

Với memory/I/O, `full` biểu thị trạng thái mọi tác vụ không nhàn rỗi đều đồng thời bị trì hoãn. Không dùng `cpu full` ở cấp toàn hệ thống như một chỉ số tương đương. Nếu tệp không tồn tại hoặc không đọc được, ghi “không có số liệu PSI”, không ghi giá trị 0. Xem [tài liệu PSI của Linux kernel](https://www.kernel.org/doc/html/v6.8/accounting/psi.html).

## 5. Quy trình thu thập trên Ubuntu

### 5.1. Chuẩn bị và giữ điều kiện đo ổn định

Chỉ thực hành gửi tải trên hệ thống bạn có quyền kiểm tra. Ưu tiên máy lab/staging, dữ liệu thử nghiệm và thao tác đọc không có tác dụng phụ. Với production, ưu tiên quan sát tải thật; chỉ tạo tải khi đã có kế hoạch được phê duyệt, giới hạn và tiêu chí dừng.

Nếu thiếu công cụ, cài một lần **trước** buổi đo:

```bash
sudo apt update
sudo apt install sysstat procps curl
```

Không cài gói hoặc chạy nâng cấp trong cửa sổ benchmark. Không cần bật bộ thu thập lịch sử toàn hệ thống chỉ để chạy các lệnh trực tiếp dưới đây.

Dùng Bash, tạo thư mục kết quả riêng cho mỗi lần đo:

```bash
export LC_ALL=C TZ=UTC
umask 077
RUN="$HOME/linux-baseline/$(date -u +%Y%m%dT%H%M%SZ)-$$"
mkdir -p "$RUN"
printf 'Thu muc ket qua: %s\n' "$RUN"

{
  date -u --iso-8601=seconds
  cat /etc/os-release
  uname -r
  lscpu
  free -h
  lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
  ip -br address
  uptime
  dpkg-query -W sysstat procps curl
} > "$RUN/context.txt" 2>&1
```

Bổ sung thủ công mã bản phát hành, mã dữ liệu, cấu hình workload và lịch công việc nền. Thư mục chứa thông tin máy, địa chỉ mạng và có thể cả dữ liệu vận hành; chỉ chia sẻ phần cần thiết sau khi kiểm tra nội dung.

### 5.2. Thu thập đồng thời trong khoảng năm phút

Khởi động các bộ quan sát trước cửa sổ đo ứng dụng. Lưu mốc bắt đầu/kết thúc ở cả client và server. Các tiến trình dưới đây khởi động gần nhau nhưng không đồng bộ tuyệt đối; khi phân tích phải chọn phần thời gian giao nhau.

```bash
# Chạy trong cùng Bash session đã đặt RUN ở bước trên.
mpstat -P ALL 1 300 > "$RUN/cpu.txt" 2>&1 &
p_cpu=$!
vmstat -w -t -y 1 300 > "$RUN/vm.txt" 2>&1 &
p_vm=$!
iostat -y -t -xz -k 1 300 > "$RUN/io.txt" 2>&1 &
p_io=$!
sar -n DEV,EDEV 1 300 > "$RUN/network.txt" 2>&1 &
p_net=$!

(
  for ((i=0; i<300; i++)); do
    date -u --iso-8601=seconds
    grep -E '^(MemAvailable|SwapFree):' /proc/meminfo
    for resource in cpu memory io; do
      file="/proc/pressure/$resource"
      if [[ -r "$file" ]]; then
        printf '[%s]\n' "$resource"
        cat "$file"
      else
        printf '[%s] unavailable\n' "$resource"
      fi
    done
    sleep 1
  done
) > "$RUN/memory-pressure.txt" 2>&1 &
p_pressure=$!

# Chờ các bộ quan sát; thông báo nếu một bộ bị lỗi.
for job in "$p_cpu" "$p_vm" "$p_io" "$p_net" "$p_pressure"; do
  if ! wait "$job"; then
    printf 'Collector PID %s failed; kiem tra log.\n' "$job" >&2
  fi
done
```

Vòng shell có thêm thời gian thực thi ngoài `sleep 1`, nên không coi 300 vòng là đúng 300,000 giây. Hãy dùng timestamp và cửa sổ đo thực. Không chạy đồng thời nhiều bộ thu thập trùng lặp; nếu máy lab nhỏ, tăng khoảng lấy mẫu và ghi lại thay đổi để giảm ảnh hưởng quan sát.

`mpstat -P ALL` cho phép nhìn từng CPU thay vì chỉ giá trị toàn máy, theo [manual mpstat](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/man/mpstat.1). `sar -n DEV,EDEV` ghi lưu lượng và các trường lỗi theo giao diện; cách lấy mẫu trực tiếp không phụ thuộc việc đã có tệp lịch sử hằng ngày, theo [manual sar](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/man/sar.in).

Nếu cần liên hệ với một tiến trình cụ thể, xác định PID đúng rồi chạy trong terminal khác:

```bash
# Thay 1234 bằng PID thật của tiến trình dịch vụ cần quan sát.
pidstat -u -r -d -p 1234 1 300
```

Đây là thống kê của PID được chọn, không mặc nhiên bao phủ mọi worker của dịch vụ. Nếu dịch vụ có nhiều tiến trình, phải xác định đủ phạm vi hoặc dùng số đo cgroup. Khi không dùng `-I`, `%CPU` của `pidstat` không được chia cho tổng số CPU, nên không so trực tiếp với phần trăm toàn máy. Một tiến trình đa luồng có thể vượt 100%. Xem [manual pidstat](https://raw.githubusercontent.com/sysstat/sysstat/v12.6.1/man/pidstat.1).

Không cộng lượng I/O của các tầng thiết bị logic và vật lý như thể đó là các lần xử lý độc lập. Trước tiên xác định thiết bị liên quan bằng ánh xạ filesystem và block device.

### 5.3. Lấy mẫu thời gian đáp ứng tại client

Nếu đã có log/metrics ứng dụng, ưu tiên dùng chúng để giữ đúng workload. Lệnh sau chỉ dùng để học cách ghi thời gian toàn trình trên một endpoint thử nghiệm đã tồn tại. Thay URL bằng endpoint đọc bạn được phép kiểm tra:

```bash
export LC_ALL=C TZ=UTC
URL='http://127.0.0.1:8080/report'

printf 'seq,start_utc,curl_exit,http_code,total_s\n' > responses.csv
for ((i=1; i<=100; i++)); do
  started=$(date -u --iso-8601=seconds)
  if result=$(curl -sS -o /dev/null \
      --connect-timeout 1 --max-time 2 \
      -w '%{http_code},%{time_total}' "$URL" 2>>curl-errors.log); then
    rc=0
  else
    rc=$?
  fi
  printf '%s,%s,%s,%s\n' "$i" "$started" "$rc" "$result" >> responses.csv
  sleep 0.1
done
```

Trong `curl`, `time_total` tính bằng giây cho toàn bộ thao tác; mã thoát của công cụ và mã HTTP là hai thông tin khác nhau. HTTP 500 vẫn có thể đi cùng mã thoát 0 nếu không bật tùy chọn coi HTTP lỗi là lỗi truyền. Đây là lý do lưu cả hai. Tham khảo [manual curl chính thức](https://curl.se/docs/manpage.html).

Giới hạn của phép thử này:

- Chỉ gửi tuần tự; thời gian mỗi vòng gồm thời gian đáp ứng và `sleep`, **không phải** tải cố định 10 yêu cầu/giây.
- Mỗi vòng là một tiến trình curl mới; không mô phỏng một client dùng kết nối lâu dài.
- URL localhost bỏ qua phần lớn đường mạng. Khi đổi sang máy gửi từ xa, đó là một điều kiện đo khác.
- Bỏ body vào `/dev/null` nên chỉ kiểm tra được truyền và mã HTTP, chưa xác minh đúng nội dung nghiệp vụ.
- Một trăm mẫu chỉ phù hợp làm quen thao tác, chưa đủ làm baseline đuôi độ trễ đáng tin cậy.

Ví dụ tính nearest-rank cho **những mẫu truyền thành công và trả HTTP 200**:

```bash
awk -F, 'NR > 1 && $3 == 0 && $4 == 200 {print $5 * 1000}' responses.csv |
  LC_ALL=C sort -n |
  awk '
    {v[++n]=$1; sum+=$1}
    function rank(p, x) {
      x=p*n
      return int(x)+(x>int(x))
    }
    END {
      if (n==0) {print "Khong co mau HTTP 200 hop le"; exit 1}
      printf "n=%d mean=%.3fms p50=%.3fms p95=%.3fms p99=%.3fms\n",
             n, sum/n, v[rank(0.50)], v[rank(0.95)], v[rank(0.99)]
    }'
```

Tính số lỗi theo cùng tập 100 lần thử:

```bash
awk -F, '
  NR > 1 {total++; if ($3 != 0 || $4 != 200) failed++}
  END {
    if (total==0) {print "Khong co lan thu"; exit 1}
    printf "attempts=%d failed=%d error_rate=%.2f%%\n",
           total, failed, 100*failed/total
  }' responses.csv
```

Đây là định nghĩa thành công hẹp cho bài tập. Nếu hợp đồng endpoint cho phép mã khác hoặc yêu cầu kiểm tra nội dung, phải đổi quy tắc phân loại rồi mới lập baseline.

## 6. Ví dụ xuyên suốt: dịch vụ báo cáo chậm sau thay đổi

### 6.1. Điều kiện và mục tiêu của bài toán

Giả sử dịch vụ báo cáo chạy trên Ubuntu, VM 4 vCPU và RAM 8 GiB. Dùng hồ sơ workload ở mục 2, chạy ba lần tham chiếu A1, A2, A3 trước thay đổi và một lần B sau thay đổi. B không đổi dữ liệu, máy gửi tải, tốc độ gửi, timeout hoặc quy tắc thành công.

Mỗi lần phát đủ 12.000 yêu cầu trong 300 giây. Tập yêu cầu được theo dõi đến khi có kết quả cuối, không retry. Các giá trị thông lượng dưới đây chuẩn hóa theo 300 giây phát tải; không khẳng định mọi kết quả đều đến trước đúng giây 300.

Mục tiêu chấp nhận **do bài tập đặt ra**, áp dụng cho từng lần kiểm tra:

- p95 của yêu cầu thành công không quá 250 ms.
- Tỷ lệ thất bại trên toàn bộ yêu cầu đã phát không quá 0,20%.
- Máy gửi tải phát đủ 40 yêu cầu/giây, không bỏ lịch gửi; hàng đợi không tăng kéo dài.

Mục tiêu năm phút này dùng để so sánh lab, không thay thế SLO vận hành theo nhiều ngày hoặc nhiều tuần.

### 6.2. Bảng kết quả giả lập

| Chỉ số | A1 | A2 | A3 | B |
|---|---:|---:|---:|---:|
| Yêu cầu thực gửi | 12.000 | 12.000 | 12.000 | 12.000 |
| Số thành công | 11.990 | 11.988 | 11.992 | 11.940 |
| Số thất bại, gồm timeout | 10 | 12 | 8 | 60 |
| Riêng số timeout | 0 | 1 | 0 | 30 |
| p50 thành công, ms | 82 | 80 | 84 | 90 |
| p95 thành công, ms | 178 | 180 | 185 | 430 |
| p99 thành công, ms | 360 | 370 | 390 | 1.200 |
| CPU `%usr + %sys`, trung bình toàn máy | 31% | 32% | 33% | 34% |
| `MemAvailable` thấp nhất | 3,2 GiB | 3,1 GiB | 3,2 GiB | 3,0 GiB |
| `r_await` trung bình của thiết bị dữ liệu | 2,1 ms | 2,2 ms | 2,2 ms | 14,0 ms |
| I/O PSI `some avg10` lớn nhất | 0,20% | 0,25% | 0,24% | 8,00% |

Các số liệu hệ điều hành lấy trên phần cửa sổ ổn định chung của client và server. Dòng timeout là **tập con** của thất bại, không cộng thêm một lần nữa.

### 6.3. Tự tính trước khi đọc lời giải

1. Lấy A2 làm mốc minh họa. Tính thông lượng thành công và tỷ lệ lỗi của A2 và B.
2. p95 tăng bao nhiêu phần trăm? So với biến thiên A1–A3, thay đổi này có đáng điều tra không?
3. Có thể kết luận thiếu CPU hoặc chắc chắn hỏng đĩa không?
4. Có nên lấy B làm baseline mới ngay sau khi triển khai không?

### 6.4. Lời giải và quyết định

**Thông lượng và lỗi:**

```text
A2: thành công = 11.988 / 300 = 39,96 yêu cầu/giây
    tỷ lệ lỗi = 12 / 12.000 × 100% = 0,10%

B:  thành công = 11.940 / 300 = 39,80 yêu cầu/giây
    tỷ lệ lỗi = 60 / 12.000 × 100% = 0,50%
```

Thông lượng thành công chỉ giảm khoảng 0,40%, nhưng p95 tăng mạnh và tỷ lệ lỗi vượt mục tiêu. Nhìn riêng yêu cầu/giây sẽ đánh giá thiếu tác động.

**Mức thay đổi của p95:**

```text
(430 - 180) / 180 × 100% ≈ 138,89%
```

B có p95 bằng khoảng 2,39 lần A2. Ba lần tham chiếu có p95 từ 178 đến 185 ms; B ở 430 ms là tín hiệu đáng điều tra. Đây chưa phải kiểm định thống kê hoặc bằng chứng đầy đủ về quan hệ nhân quả, vì sau thay đổi mới có một lần B.

Trung vị của ba giá trị p95 tham chiếu là 180 ms, có thể dùng để mô tả sự ổn định giữa các lần chạy. Nó **không phải** p95 của toàn bộ yêu cầu gộp từ A1, A2, A3.

**Đối chiếu mục tiêu:** A1–A3 đạt hai ngưỡng độ trễ và lỗi đã cho. B không đạt cả hai: `430 > 250 ms`, `0,50% > 0,20%`. Cần kiểm tra thêm biểu đồ hàng đợi và lịch gửi để xác nhận điều kiện tải, không suy ra chúng chỉ từ bảng tổng hợp.

**Hướng điều tra:** CPU trung bình tăng ít không loại trừ một luồng hoặc một CPU bị nghẽn. Tuy nhiên `r_await` và I/O pressure cùng tăng khiến đường I/O là giả thuyết nên kiểm tra trước. Đối chiếu thời điểm đuôi độ trễ xấu với hàng đợi thiết bị, PID phát sinh I/O, log truy vấn và công việc nền. Cũng phải xét cache miss, thay đổi truy vấn, lưu trữ dùng chung hoặc giới hạn tài nguyên của VM; chưa có căn cứ gọi đây là lỗi phần cứng.

Lặp lại B trong điều kiện tương đương. Nếu cần xác nhận tác động của bản thay đổi, có thể so sánh lại với cấu hình A trong môi trường lab và theo kế hoạch thay đổi được phép. Giữ baseline A có phiên bản; không thay nó bằng B để làm mất dấu hồi quy.

## 7. Duy trì baseline dùng được trong vận hành

Một lần chạy lab cho mốc kiểm soát tốt, nhưng không đại diện toàn bộ hoạt động thực tế. Khi chuyển sang vận hành:

1. Thu thập đủ các chu kỳ quan trọng: giờ cao điểm, công việc ban đêm, cuối tuần hoặc thời điểm batch, tùy hệ thống.
2. Tách nhóm workload có ý nghĩa: loại thao tác, kích thước dữ liệu, warm/cold cache, tải thấp/cao. Không chia nhãn theo từng người dùng hoặc từng yêu cầu nếu không cần.
3. Lưu số mẫu, khoảng trống thu thập, thời gian và cách tổng hợp. Mất dữ liệu không tương đương mức sử dụng bằng 0.
4. Đánh dấu triển khai, reboot, thay kernel, gói hệ thống hoặc thay đổi giới hạn tài nguyên. Sau nâng cấp LTS cũng cần kiểm tra lại cùng workload trước khi công nhận mốc mới.
5. Giữ dữ liệu cũ và lý do chấp nhận baseline mới. Một mốc mới chỉ có ý nghĩa khi đã xác nhận đầu ra đúng và mục tiêu còn phù hợp.

Ngưỡng cảnh báo nên dựa vào ảnh hưởng và mức kéo dài, không chỉ một đỉnh CPU hoặc một điểm p99 ít mẫu. Một biến động vượt phạm vi baseline là lời mời điều tra; vi phạm mục tiêu đáp ứng mới cho biết mức chấp nhận của dịch vụ đang bị ảnh hưởng.

## 8. Mẫu hồ sơ bàn giao kết quả

```text
Mã lần đo:
Mốc tham chiếu và mã thay đổi:
Ubuntu / kernel đang chạy / phiên bản dịch vụ:
CPU, RAM, loại lưu trữ và giới hạn tài nguyên:
Mã dữ liệu / cơ cấu thao tác / kích thước kết quả:
Trạng thái cache / thời gian làm nóng:
Client, đường mạng và cách dùng kết nối:
Mô hình tải / tải dự kiến / tải thực gửi / số lịch gửi bị bỏ:
Bắt đầu, kết thúc và múi giờ:
Timeout / retry / quy tắc thành công:
Số mẫu thành công / lỗi / timeout / còn đang xử lý:
p50, p95, p99 / đơn vị / vị trí đo / thuật toán phân vị:
Thông lượng và cách chọn cửa sổ hoặc tập yêu cầu:
Chỉ số Linux tương ứng / phạm vi host, PID hay cgroup:
Mục tiêu chấp nhận / kết quả đạt hoặc không đạt:
Giả thuyết cần kiểm tra / phép đo tiếp theo:
Vị trí dữ liệu thô và người được phép đọc:
```

## Tóm tắt

Baseline đáng tin cậy phải có workload, điều kiện và phương pháp đo tái lập được. Bắt đầu từ đầu ra đúng, thời gian đáp ứng và lỗi; sau đó dùng tài nguyên Linux để tìm hướng giải thích. So sánh cùng điều kiện, giữ phân bố và số mẫu, tách quan sát khỏi mục tiêu, và chỉ công nhận baseline mới sau khi đã hiểu thay đổi.

