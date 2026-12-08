# Chọn ngưỡng tuyệt đối hoặc theo phần trăm

Một panel Grafana hiển thị RAM đang dùng là **8 GiB**. Giá trị đó có nguy hiểm không? Nếu máy có giới hạn 10 GiB thì mức sử dụng là **80%**; nếu máy có giới hạn 64 GiB thì chỉ là **12,5%**. Cả hai con số đều đúng, nhưng chúng trả lời **hai câu hỏi vận hành khác nhau**. Ngưỡng ở mức 8 GiB và ngưỡng ở mức 80% không thể dùng thay nhau cho mọi dịch vụ.

Trong Grafana còn một điểm dễ nhầm hơn: tùy chọn **Thresholds → Mode → Percentage** của một số panel có nghĩa là *đặt vị trí ngưỡng theo tỷ lệ phần trăm của khoảng Min–Max trên trục/field*, **không phải** tự tính phần trăm CPU, RAM hay lỗi từ dữ liệu gốc. Để tạo chỉ số sử dụng RAM theo phần trăm, bạn vẫn phải tính **used / capacity** hoặc lấy metric tỷ lệ đã có.

Bài học thuộc chương **Chỉ số và ngưỡng**, module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; dùng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống. Bài này giúp chọn, cấu hình và kiểm thử ngưỡng đúng với ý nghĩa dữ liệu.

## 1. Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Phân biệt **ngưỡng theo giá trị tuyệt đối**, **ngưỡng theo tỷ lệ của một đại lượng** và **Percentage threshold mode trong Grafana**.
2. Chọn ngưỡng dựa vào câu hỏi vận hành, đơn vị, mẫu số và giới hạn thực của hệ thống.
3. Tính tỷ lệ bằng PromQL khi cần, tránh nhầm dữ liệu trong khoảng **0–1** với dữ liệu trong khoảng **0–100**.
4. Cấu hình ngưỡng và màu cho **Stat, Gauge, Bar gauge, Time series, Table** khi visualization hỗ trợ.
5. Phân biệt **màu/threshold của panel** với **Grafana Alerting, SLO, Prometheus recording/alerting rules**.
6. Kiểm chứng các trường hợp sát biên, thiếu mẫu số, giá trị 0, **No data**, thay đổi variable và thay đổi phạm vi thời gian.
7. Viết tiêu chí nghiệm thu giúp người trực hiểu tại sao panel chuyển màu và phải làm gì tiếp.

## 2. Ba ý nghĩa khác nhau thường bị gọi là “ngưỡng phần trăm”

Trước khi cấu hình, hãy xác nhận nhóm đang nói đến trường hợp nào.

| Khái niệm | Ý nghĩa | Ví dụ | Cần làm ở đâu? |
|---|---|---|---|
| **Ngưỡng tuyệt đối của metric** | So giá trị metric với mốc cố định cùng đơn vị | p95 latency vượt **0,5 giây** | Query trả giây; panel threshold giá trị 0,5 |
| **Ngưỡng của chỉ số tỷ lệ (%)** | So tỷ lệ đã được định nghĩa bằng **tử số/mẫu số** với mốc phần trăm | RAM dùng / RAM giới hạn vượt **80%** | Tính tỷ lệ trong query/metric; so với 80 nếu kết quả là 0–100 |
| **Grafana Percentage threshold mode** | Mốc màu bằng một tỷ lệ của **dải Min–Max** được cấu hình/xác định cho field | Trên thang **0–200 GiB**, mốc **80% của thang** tương ứng **160 GiB** | Thresholds mode Percentage và Min/Max của field |

Công thức khái niệm cho **ngưỡng Percentage mode theo dải**:

\[
T = L + \frac{p}{100}(U-L)
\]

Trong đó:

- \(L\): giá trị **Min** của thang;
- \(U\): giá trị **Max** của thang;
- \(p\): ngưỡng được nhập ở dạng **0–100%**;
- \(T\): giá trị thực của ranh giới trên cùng đơn vị với metric.

Ví dụ, **Min = 20**, **Max = 220** và threshold **80%**:

\[
T = 20 + 0.8(220-20)=180
\]

Ngưỡng này là **180 đơn vị**, không phải số 80 và cũng không phải 80% của một giới hạn tài nguyên bên ngoài nếu giới hạn đó chưa được ánh xạ vào Min/Max.

### 2.1. Ví dụ rất dễ nhầm

Một metric `used_memory_bytes` trả **8.589.934.592 bytes**, tương đương **8 GiB**. Người dùng muốn đỏ khi RAM sử dụng vượt 80% giới hạn.

**Cách đúng về mặt ngữ nghĩa:**

- Lấy giới hạn thực, ví dụ **10 GiB** cho instance ấy.
- Tính `100 × used / limit`, kết quả **80**.
- Cấu hình field unit **Percent (0–100)**, Threshold mode **Absolute** với ranh giới màu theo giá trị **80**.

Nếu thay bằng **Threshold mode Percentage** và một Max được tự chọn là 16 GiB, mức 80% của thang sẽ là **12,8 GiB**, không phải 8 GiB. Màu sẽ phản ánh phần trăm *của thang hiển thị*, không nhất thiết phản ánh *phần trăm RAM đã cấp*.

**Quy tắc quan trọng:** đơn vị hiển thị có chữ “%” và mode threshold “Percentage” là **hai cấu hình độc lập**. Không bật Percentage mode chỉ vì field đang hiển thị tỷ lệ phần trăm.

## 3. Khi nào dùng ngưỡng tuyệt đối?

Ngưỡng tuyệt đối có nghĩa khi **mức giá trị thực tại một đơn vị đo** trực tiếp quyết định hành động. Ví dụ:

- **Độ trễ p95 của API:** vượt 0,3 s hoặc 300 ms theo mục tiêu đã được nhóm thống nhất.
- **Số job nằm trong hàng chờ:** vượt 500 job sẽ cần tăng worker.
- **Dung lượng đĩa còn trống:** dưới 20 GiB sẽ không đủ chỗ cho một batch job dự kiến.
- **Nhiệt độ của thiết bị:** vượt giới hạn an toàn do nhà sản xuất hoặc đội vận hành quy định.
- **Số kết nối đồng thời:** một backend có giới hạn kết nối cố định đã được kiểm chứng.

Ngưỡng tuyệt đối cần **cùng đơn vị** với dữ liệu dùng để so sánh. Nếu Prometheus trả thời lượng bằng **giây**, mốc 300 ms phải được viết là **0,3** trong threshold so giá trị gốc hoặc query phải chuyển sang ms một cách nhất quán.

| Metric/query trả về | Mục tiêu | Giá trị threshold mode Absolute |
|---|---|---:|
| Latency tính bằng giây | Cảnh báo màu khi vượt **300 ms** | **0,3** |
| Latency đã nhân 1.000, tính bằng ms | Mốc **300 ms** | **300** |
| Disk free tính bằng bytes | Mốc **20 GiB** | **21.474.836.480** bytes |
| Queue length tính bằng jobs | Mốc **500 jobs** | **500** |
| Error ratio đã nhân 100 | Mốc **1% lỗi** | **1** |
| Error ratio dạng 0–1 | Mốc **1% lỗi** | **0,01** |

Số và đơn vị trong bảng chỉ minh họa cách đổi. **Không lấy chúng làm ngưỡng sản xuất mặc định**: giá trị chấp nhận phải dựa trên SLO, capacity, tải, chính sách và thử nghiệm thực tế.

### 3.1. Ngưỡng tuyệt đối vẫn cần biết hướng nguy hiểm

Có metric **càng cao càng xấu**, ví dụ latency, error ratio, queue depth. Nhưng cũng có metric **càng thấp càng xấu**, ví dụ disk free bytes, số replica sẵn sàng hoặc số mẫu telemetry còn được thu thập.

Vì vậy cùng một cấu hình ngưỡng “trên 80 chuyển đỏ” **không phù hợp** cho mọi metric. Với dung lượng trống, có thể cần màu đỏ khi **thấp hơn** mức an toàn. Cách đặt các **threshold steps, base color và vùng màu** phải được kiểm tra theo quy tắc màu thực tế của visualization trong phiên bản Grafana đang dùng. Nếu đảo chiều ý nghĩa, có thể dùng biểu thức khác dễ hiểu hơn như **% đã dùng** thay cho **% còn trống** và ghi rõ định nghĩa.

### 3.2. Ngưỡng tuyệt đối có thể không công bằng giữa các đối tượng

Giả sử:

| Instance | RAM đang dùng | RAM giới hạn | Nếu đỏ ở 8 GiB |
|---|---:|---:|---|
| A | 8 GiB | 10 GiB | Chạm ngưỡng ở 80% |
| B | 8 GiB | 64 GiB | Chạm ngưỡng ở 12,5% |
| C | 6 GiB | 6 GiB | Chưa chạm mốc 8 GiB dù đã đạt 100% |

Ngưỡng **8 GiB** là một con số tuyệt đối đúng, nhưng có thể **không phù hợp để đánh giá nguy cơ hết bộ nhớ** giữa các instance có giới hạn khác nhau.

Nếu hành động vận hành phụ thuộc **phần tài nguyên đã sử dụng so với giới hạn**, ưu tiên tính tỷ lệ theo **giới hạn thực của từng đối tượng**.

## 4. Khi nào dùng ngưỡng theo tỷ lệ phần trăm của metric?

Dùng tỷ lệ khi người vận hành cần biết **mức độ sử dụng hoặc phần bị ảnh hưởng so với tổng/giới hạn**:

- **RAM usage ratio:** dung lượng đang dùng / dung lượng được cấp.
- **Disk usage ratio:** dung lượng đã dùng / tổng dung lượng khả dụng của filesystem tương ứng.
- **HTTP error ratio:** số HTTP requests lỗi / tổng HTTP requests theo cùng định nghĩa.
- **CPU utilization:** mức sử dụng so với capacity/quota phù hợp.
- **Tỷ lệ thành công:** requests thành công / tổng requests.
- **Error budget consumed:** phần ngân sách lỗi đã dùng trong một cửa sổ SLO được định nghĩa rõ.

Công thức phổ biến:

\[
\text{Tỷ lệ (\%)}=\frac{\text{Tử số}}{\text{Mẫu số}}\times100
\]

Để đúng, cần kiểm tra **mẫu số là gì**, có cùng thời gian/tập nhãn với tử số không, và trường hợp mẫu số bằng 0 hoặc thiếu dữ liệu được xử lý thế nào.

### 4.1. Ví dụ RAM: tính theo dung lượng được cấp

Giả định ứng dụng xuất hai gauge minh họa:

- `app_memory_used_bytes`: bytes đã dùng.
- `app_memory_limit_bytes`: giới hạn bytes tương ứng.

Nếu mỗi service chỉ có một chuỗi sau khi nhóm nhãn, một cách tính theo **tổng service**:

```promql
100 *
sum by (service) (
  app_memory_used_bytes{environment="production"}
)
/
sum by (service) (
  app_memory_limit_bytes{environment="production"}
)
```

Kết quả trả **0–100** khi dữ liệu và giới hạn tương thích, với các service sử dụng không quá giới hạn. Nếu giá trị vượt giới hạn có thể trả hơn 100%; cần kiểm tra ngữ nghĩa metric. Query trên giả định tất cả series `used` và `limit` đại diện cho **cùng tập workloads**, không bị nhân đôi bởi exporter và không bao gồm limit 0/không xác định.

Dùng **Stat/Gauge/Time series** và cấu hình:

- Unit: **Percent (0–100)**.
- Threshold mode: **Absolute**.
- Ranh giới ví dụ: **70** để chú ý, **85** để nguy cơ; ngưỡng cụ thể do đội xác nhận.
- Min/Max của Gauge: thường cân nhắc **0/100** nếu metric thực là tỷ lệ sử dụng; nếu giá trị vượt 100 là có thể xảy ra, kiểm tra chính sách biểu diễn.

Ở trường hợp cần phát hiện instance có nguy cơ OOM, phép **tổng theo service** có thể che instance đã đầy. Có thể cần tính tỷ lệ **theo pod/instance trước**, sau đó chọn max hoặc hiển thị riêng từng đối tượng.

### 4.2. Ví dụ HTTP error ratio: phần trăm lỗi khác tổng số lỗi

Giả định ứng dụng có counter `http_server_requests_total` với nhãn `service` và `status`.

**Tốc độ HTTP 5xx (requests/s):**

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

Đây là **số lỗi mỗi giây**, không phải tỷ lệ lỗi.

**Tỷ lệ 5xx theo %:**

```promql
100 *
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[$__rate_interval]
  )
)
```

Query này đúng ý định khi:

1. Cả hai vế dùng **cùng cửa sổ rate** và cùng điều kiện môi trường/service.
2. Counter thực sự chứa tập requests và HTTP status được định nghĩa rõ.
3. Dữ liệu 5xx và tổng requests có label matching tương thích sau `sum by (service)`.
4. Có mẫu số hợp lệ và đủ dữ liệu trong cửa sổ query.

Nếu counter lỗi chưa từng phát sinh, **series 5xx có thể vắng mặt**, khác với số 0 được quan sát chắc chắn. Không tự thay kết quả trống bằng 0% nếu chưa chứng minh tổng requests còn được thu thập và chính sách instrumentation cho phép cách diễn giải đó.

### 4.3. Dải 0–1 và 0–100: hai cách biểu diễn cùng một tỷ lệ

| Giá trị gốc | Ý nghĩa nếu dải 0–1 | Ý nghĩa nếu dải 0–100 |
|---:|---|---|
| 0,8 | 80% | 0,8% |
| 0,05 | 5% | 0,05% |
| 1 | 100% | 1% |
| 80 | Không phải 80%, mà là tỷ lệ 80 lần | 80% |

Trong Grafana thường có lựa chọn **Percent (0–1)** và **Percent (0–100)** trong Standard options (tên hiển thị cụ thể tùy phiên bản). Tương ứng:

- Nếu query trả **0,8** để biểu thị 80%, dùng unit **Percent (0–1)** và ngưỡng **0,8** ở mode **Absolute**.
- Nếu query trả **80**, dùng unit **Percent (0–100)** và ngưỡng **80** ở mode **Absolute**.

**Chọn unit Percent chỉ đổi cách hiển thị**, không tự động biến số đo thành một tỷ lệ đúng về mặt toán học. Cần xác nhận công thức từ query trước.

## 5. Percentage mode của Grafana: phần trăm của Min–Max

Trong các visualization hỗ trợ **Thresholds → Mode**, hai lựa chọn hay gặp là **Absolute** và **Percentage**.

### 5.1. Absolute và Percentage tính ranh giới như thế nào?

Giả sử một field số đại diện dung lượng đã dùng (GiB), trục từ Min = 0 đến Max = 200.

| Threshold input | Mode Absolute | Mode Percentage |
|---:|---:|---:|
| 50 | Mốc **50 GiB** | Mốc **100 GiB** (50% của 0–200) |
| 70 | Mốc **70 GiB** | Mốc **140 GiB** |
| 80 | Mốc **80 GiB** | Mốc **160 GiB** |
| 90 | Mốc **90 GiB** | Mốc **180 GiB** |

Nếu đổi Max thành **100 GiB** trong khi vẫn dùng Percentage 80, mốc thực chuyển từ **160 GiB** sang **80 GiB**. Nếu Grafana tự suy ra Min/Max từ dữ liệu, việc thay đổi time range, series hoặc loại panel có thể tác động vị trí ngưỡng. Do đó, với ngưỡng vận hành mang ý nghĩa cố định, **không nên phụ thuộc vào dải dữ liệu tự động mà chưa kiểm thử**.

### 5.2. Ví dụ có Min khác 0

Một gauge thử nghiệm dùng Min = 20 và Max = 220:

```text
Giá trị gốc:     20       60       100      140      180      220
Phần trăm thang:  0%      20%       40%      60%      80%     100%
                                                    ^
                                          Percentage threshold = 80%
```

Ranh giới 80% ở **180**. Nó không nằm ở **176** (80% của 220) vì thang bắt đầu từ 20, không phải 0.

### 5.3. Khi Percentage mode là lựa chọn hợp lý

Có thể dùng Percentage threshold mode khi:

- Người dùng chủ đích muốn mốc nằm tại **một tỷ lệ của dải hiển thị có Min/Max được xác định rõ**.
- Một thang có giới hạn **cố định, có ý nghĩa nghiệp vụ** và phần trăm của thang chính là câu hỏi cần trả lời.
- Cần cùng một quy tắc tô màu theo vị trí trong dải Min–Max nhất quán và đã được kiểm thử với series thực.

Ví dụ: một Gauge có Min = 0, Max = 200 và đội quy định vùng chú ý nằm ở **70% chiều dài dải**, tức 140 đơn vị. Phải nói rõ **đây là phần trăm thang**, không phải 70% RAM limit của từng instance trừ khi Min/Max đã được ánh xạ đúng tới limit ấy.

### 5.4. Khi không nên dùng Percentage mode

- Metric đang là **error ratio (0–100)** và cần threshold 1% dựa trên SLO. Dùng **Absolute = 1**, không mặc định Percentage = 1.
- Dung lượng tối đa khác nhau theo pod nhưng panel có **một Max chung** cho tất cả.
- Min/Max được tự suy ra từ series và có thể đổi theo thời gian, khiến ngưỡng thực không ổn định.
- Thang âm/dương hoặc Min khác 0 làm người đọc nhầm ý nghĩa “% của dung lượng”.
- Người dùng cần một mức giá trị cố định theo đơn vị như 300 ms hoặc 20 GiB.
- Chỉ đổi sang Percentage mode để thấy màu đẹp hơn mà chưa biết công thức và dải áp dụng.

**Khuyến nghị thực hành:** khi ngưỡng biểu thị một tiêu chí vận hành cụ thể, **tính metric có ngữ nghĩa đúng trong query** và sử dụng **Absolute threshold** trên giá trị đó. Chỉ chọn Percentage mode khi thật sự muốn dựa vào dải Min–Max.

## 6. Thiết kế ngưỡng theo hành động, không theo màu yêu thích

Mỗi ngưỡng nên xuất phát từ một **định nghĩa và hành động**. Ví dụ giả định cho dịch vụ checkout:

| Metric | Điều người trực cần biết | Ngưỡng minh họa | Hành động cần cân nhắc |
|---|---|---|---|
| HTTP 5xx ratio (%) | Bao nhiêu request bị lỗi? | Chú ý ≥0,5%; nghiêm trọng ≥2% trong cửa sổ đã chọn | Mở Explore, kiểm tra logs/traces và thay đổi gần đây |
| p95 latency (s) | 95% requests có thời lượng nằm trong mức nào? | Chú ý ≥0,3 s; nghiêm trọng ≥0,5 s | Kiểm tra downstream và span timings |
| RAM used / limit (%) | Còn biên bộ nhớ cho instance không? | Chú ý ≥75%; nghiêm trọng ≥90% | Xem pod/instance, OOM, giới hạn bộ nhớ |
| Queue depth (jobs) | Có backlog cần xử lý? | Chú ý ≥300; nghiêm trọng ≥800 | Xem tốc độ enqueue/dequeue và số worker |
| Disk free (GiB) | Còn chỗ cho batch theo lịch? | Cảnh báo nếu **dưới** 20 GiB | Kiểm tra tốc độ tăng dung lượng, kế hoạch cleanup |

**Các số trong bảng là minh họa, không phải SLO hay chính sách vận hành mặc định của Grafana.** Đội cần xác nhận ngưỡng với owner của dịch vụ, năng lực hệ thống, lịch sử incidents và định nghĩa nghiệp vụ.

### 6.1. Ngưỡng đúng phải gắn với đơn vị và cửa sổ thời gian

Một tỷ lệ HTTP 5xx bằng **2% trong 1 phút** và **2% của cả tháng** không mang cùng ý nghĩa. Tùy query, một điểm trong Time series có thể là giá trị của cửa sổ `rate(...[5m])`, trong khi một Stat có thể chọn **Last**, **Mean** hoặc **Max** từ nhiều điểm.

Khi ghi ngưỡng, cần nói đầy đủ:

> “HTTP 5xx ratio của checkout, tính từ counter theo cửa sổ 5 phút, màu đỏ khi giá trị hiển thị bằng hoặc vượt 2% theo chính sách của nhóm.”

Nếu query đổi cửa sổ thành 1 giờ hoặc panel đổi reduction, **ngưỡng 2 có thể không còn đại diện cùng rủi ro**.

### 6.2. Đừng đặt threshold của một mức tổng cho dữ liệu cá thể

Ví dụ một dashboard cho ba pod:

| Pod | RAM dùng | RAM giới hạn | Tỷ lệ đã dùng |
|---|---:|---:|---:|
| checkout-1 | 5 GiB | 6 GiB | 83,3% |
| checkout-2 | 4 GiB | 12 GiB | 33,3% |
| checkout-3 | 3 GiB | 12 GiB | 25,0% |

Tỷ lệ dùng của **cả service** là:

\[
\frac{5+4+3}{6+12+12}\times100=40\%
\]

Nhưng pod `checkout-1` đã ở **83,3%**. Một Gauge service hiển thị **40% xanh** không có nghĩa tất cả pod đều an toàn. Nếu quyết định vận hành nhằm ngăn OOM theo pod, cần hiển thị **tỷ lệ từng pod** hoặc số lớn nhất của các tỷ lệ pod cùng tập dữ liệu.

**Tỷ lệ của tổng** và **giá trị trung bình của các tỷ lệ con** cũng khác nhau nếu mẫu số khác nhau. Không dùng `avg()` trên mọi tỷ lệ rồi mặc định đó là tỷ lệ toàn dịch vụ.

## 7. Cấu hình Thresholds trong Grafana

Tên menu có thể thay đổi theo **phiên bản, visualization và plugin**. Quy trình cốt lõi trong **Stat, Gauge, Bar gauge, Time series, Table** thường gồm query, field options và threshold steps.

### 7.1. Bắt đầu từ truy vấn được kiểm chứng

1. Trong **Explore**, chọn đúng Prometheus hoặc data source liên quan.
2. Chạy query của metric, chọn time range và variables tương ứng dashboard.
3. Đối chiếu **đơn vị và dải giá trị gốc**: giây/ms; byte/GiB; tỷ lệ 0–1/0–100; absolute count.
4. Ghi lại ý nghĩa của **0**, **null**, không có series và lỗi query.
5. Chỉ khi giá trị có nghĩa mới chuyển sang panel editor để đặt màu/ngưỡng.

Nếu query sai, threshold chỉ tô màu **một con số sai**; không giúp sửa lỗi.

### 7.2. Thiết lập màu theo các vùng

Ví dụ minh họa error ratio của checkout, query đã tính **0–100%**, chọn **Absolute**:

| Vùng giá trị | Màu minh họa | Ý nghĩa |
|---|---|---|
| Dưới 0,5% | Xanh | Trong vùng bình thường theo quy tắc minh họa |
| Từ 0,5% đến dưới 2% | Vàng/cam | Chú ý |
| Từ 2% trở lên | Đỏ | Cần điều tra |

Khi cấu hình threshold steps, đặt **Base** phù hợp cho vùng đầu tiên, sau đó thêm các mốc **0,5** và **2** với màu mong muốn. Kiểm tra hành vi tại **chính mốc bằng ngưỡng**, vì chi tiết hiển thị/kết hợp với mapping có thể cần được thử theo version.

Trong Time series có thể áp màu cho đường/vùng hoặc hiển thị **threshold lines/regions** tùy visualization và cấu hình. Trong Stat/Gauge/Bar gauge, màu có thể được dùng cho text, background hoặc vùng/bar. **Thresholds là logic vùng giá trị, còn Color scheme và Show thresholds quyết định màu được nhìn thấy ở đâu.**

### 7.3. Field overrides khi panel có nhiều metric

Nếu cùng panel có nhiều field với ngưỡng khác nhau, không đặt một bộ threshold mặc định cho tất cả:

- **HTTP error ratio**: unit Percent (0–100); mốc 0,5 và 2.
- **p95 latency**: unit seconds; mốc 0,3 và 0,5.
- **Queue depth**: unit jobs; mốc 300 và 800.

Dùng **Field overrides** phù hợp để nhắm tới đúng series/field. Chỉ dùng một panel chung nếu người dùng vẫn đọc rõ mỗi đại lượng; nhiều trường hợp nên tách panel để tránh hai trục và màu ngưỡng chồng chéo.

Khi đặt overrides theo tên field, kiểm tra việc đổi legend, labels, query Ref ID hoặc transformations có làm override áp nhầm series không. Dùng tên/nhãn bền vững và kiểm tra lại sau provisioning.

### 7.4. Min/Max, thresholds và màu không phải cùng một thứ

Ba cấu hình dễ bị trộn lẫn:

1. **Min/Max:** giới hạn dải biểu diễn của một field/panel, ảnh hưởng vị trí Gauge hoặc trục (và Percentage threshold mode).
2. **Threshold steps:** các ranh giới phân màu theo Absolute hoặc Percentage mode.
3. **Color scheme/Value mappings:** cách chọn màu và biểu diễn giá trị trong panel.

Ví dụ, Gauge error ratio có **Min = 0, Max = 100**, mode **Absolute**, threshold **2**. Việc Gauge chỉ mới có 2% màu đỏ **không sai**; đó là chỉ số có SLO chặt. Nếu đổi mode sang **Percentage** trên dải 0–100 thì tình cờ ranh giới 2 vẫn ở 2, nhưng đây là **trùng hợp do Min = 0, Max = 100**. Với một dải khác, ý nghĩa sẽ thay đổi.

### 7.5. Fragment dashboard JSON minh họa

Đây là **trích đoạn khái niệm fieldConfig** để đọc cấu hình, **không phải một dashboard JSON hoàn chỉnh** để import. Cấu trúc/tùy chọn cụ thể có thể khác theo version và panel:

```json
{
  "fieldConfig": {
    "defaults": {
      "unit": "percent",
      "min": 0,
      "max": 100,
      "thresholds": {
        "mode": "absolute",
        "steps": [
          {"color": "green", "value": null},
          {"color": "orange", "value": 0.5},
          {"color": "red", "value": 2}
        ]
      }
    }
  }
}
```

Ở đây:

- `unit: "percent"` dùng để hiển thị phần trăm theo cách của field option; phải kiểm chứng unit tương ứng với dữ liệu **0–100** trong phiên bản đang dùng.
- `mode: "absolute"` nghĩa là ngưỡng số **0,5** và **2** so với giá trị field gốc.
- `min/max` là dải đã chọn cho visualization; riêng trong mode Absolute chúng không được dùng để nhân ngưỡng thành phần trăm của thang.
- `value: null` ở **Base** biểu thị vùng cơ sở, không phải dữ liệu nguồn bằng null.

Khi dùng provisioning, nên lưu dashboard từ UI sau cấu hình, kiểm tra JSON thực, version control và readback sau triển khai thay vì chép một fragment minh họa thành file production.

## 8. Ví dụ xuyên suốt: chọn threshold cho Checkout Operations

Giả sử nhóm có dashboard phát hiện lỗi thanh toán. Ba câu hỏi cần trả lời:

1. **Bao nhiêu request bị lỗi?**
2. **Các request đang chậm đến mức nào?**
3. **Hệ thống có đang tiến gần giới hạn bộ nhớ không?**

### 8.1. Panel A — HTTP error ratio

PromQL minh họa:

```promql
100 *
sum by (service) (
  rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_server_requests_total{
    service="checkout"
  }[5m])
)
```

**Thiết kế:**

- Data source: Prometheus.
- Visualization: Time series để thấy xu hướng; thêm Stat nếu cần con số hiện tại.
- Query trả tỷ lệ trên dải **0–100**, khi mẫu số có nghĩa.
- Threshold mode: **Absolute**.
- Ngưỡng minh họa: 0,5% (chú ý), 2% (nghiêm trọng).
- Value unit: Percent (0–100).
- Kiểm tra trường hợp không có traffic/không có series lỗi.

**Không được làm:** thấy panel có chữ “%” rồi chọn Percentage threshold mode mà không hiểu Min/Max; hoặc đặt ngưỡng **0,02** trong khi query đang trả **2** cho 2%.

### 8.2. Panel B — p95 latency

Với classic histogram có metric bucket phù hợp:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[5m]
    )
  )
)
```

**Thiết kế:**

- Kết quả từ metric `..._seconds_bucket` mang đơn vị **giây**.
- Threshold mode: **Absolute**.
- Ranh giới minh họa: 0,3 s và 0,5 s.
- Field unit: seconds/duration, để Grafana có thể hiển thị ms khi phù hợp.
- Chỉ dùng query trên khi nguồn dữ liệu là **classic histogram** có bucket `le`; native histogram hoặc một kiểu instrumentation khác cần biểu thức phù hợp.
- Không gộp p95 của nhiều service bằng phép trung bình cộng đơn giản để gọi là p95 toàn hệ thống.

**Không được làm:** nhập threshold **300** khi giá trị gốc từ query là **0,3 giây**, dù panel đang hiển thị “300 ms”. Threshold so với **giá trị gốc**, không so số định dạng sau khi hiển thị.

### 8.3. Panel C — tỷ lệ RAM đã dùng

Giả sử có metrics minh họa cho từng pod:

```promql
100 *
app_memory_used_bytes{
  service="checkout"
}
/
on(service, pod)
app_memory_limit_bytes{
  service="checkout"
}
```

Biểu thức trên chỉ hợp lệ theo đúng ý định nếu **metric/labels có thật**, mỗi pod có ánh xạ **một-một hợp lệ** và các nhãn `service`, `pod` đại diện cùng thực thể ở hai vế. Nếu vector matching nhiều-nhiều, thiếu limit hoặc data source dùng nhãn khác, cần sửa query, không vá màu panel.

**Thiết kế:**

- Hiển thị Bar gauge/Table theo từng pod hoặc một Stat của **max tỷ lệ pod** khi cần phát hiện pod rủi ro.
- Unit: Percent (0–100).
- Threshold mode: **Absolute**, ngưỡng minh họa 75 và 90.
- Nếu muốn hiển thị bytes tuyệt đối, đặt panel riêng với used/limit và đơn vị bytes.
- Không biến một giới hạn tài nguyên động theo pod thành Percentage mode với **một Max tùy ý** cho tất cả pods.

### 8.4. Bảng quyết định

| Panel | Data frame/query trả về | Dạng ngưỡng nên dùng | Lý do |
|---|---|---|---|
| HTTP 5xx ratio | 0–100 (%) | **Absolute** 0,5 và 2 | Ngưỡng của tỷ lệ đã tính, không phải % dải |
| p95 latency | Giây | **Absolute** 0,3 và 0,5 | Mức thời lượng thực quyết định hành động |
| RAM used/limit | 0–100 (%) | **Absolute** 75 và 90 | Giới hạn từng pod đã được tính ở mẫu số |
| Hàng chờ | Số jobs | **Absolute** theo capacity | Số lượng thực |
| Gauge mô phỏng vùng 0–200 với ngưỡng ở 80% chiều dài dải | Đơn vị gốc 0–200 | **Percentage** 80 *nếu đúng mục tiêu* | Phần trăm của dải Min–Max được định nghĩa |
| Disk free bytes | Bytes còn trống | **Absolute** với vùng đỏ ở giá trị thấp | Rủi ro xảy ra khi tiến về mức tối thiểu |

## 9. Thresholds và Alerting: giống ý tưởng ngưỡng, khác trách nhiệm

Màu đỏ trong một Stat/Gauge/Time series là **cách biểu diễn ở panel**. Nó **không tự tạo Grafana Alerting rule**, contact point, notification policy, silence, evaluation group hoặc thông báo cho on-call.

### 9.1. Điểm khác nhau

| Câu hỏi | Threshold trong panel | Alert rule |
|---|---|---|
| Đánh giá lúc nào? | Khi panel có kết quả để hiển thị, theo time range/query/reduction | Theo lịch evaluation và cấu hình của alert evaluator |
| Tác động chính | Tô màu, hiển thị ranh giới, giúp đọc dashboard | Sinh trạng thái alert và có thể gửi thông báo |
| Phụ thuộc browser? | Người dùng phải xem panel để thấy màu | Quy tắc được đánh giá độc lập với việc có mở dashboard hay không |
| Trạng thái thiếu dữ liệu? | Tùy query, panel, mapping và chính sách hiển thị | Có xử lý No Data/Error và evaluation behavior riêng |
| Đối tượng cấu hình | Panel/field options và thresholds | Rule expression, conditions, evaluation, routing và quyền |
| Thay thế SLO được không? | Không | Không tự thay định nghĩa SLO; alert phải dựa vào SLI/SLO phù hợp |

Với SLO thật, màu trên panel và alert nên cùng **định nghĩa metric**, nhưng có thể cần cửa sổ, thời gian duy trì điều kiện hoặc chính sách cảnh báo khác nhau. Một ngưỡng đỏ 2% trên dashboard **không đồng nghĩa** ngay lập tức phải gửi pager mỗi khi có một điểm vượt ngưỡng.

### 9.2. Tránh tình huống “panel đỏ nhưng không ai được báo”

Nếu nhóm yêu cầu on-call chủ động được thông báo, hãy định nghĩa **một yêu cầu alert riêng**: metric và cửa sổ đánh giá, ngưỡng, thời gian duy trì, xử lý No Data/Error, nhãn routing, contact point, người sở hữu và cách thử. Không coi việc Save màu threshold là hoàn thành alert.

Ngược lại, nếu người dùng chỉ cần **quan sát tình trạng** khi mở dashboard, không nhất thiết phải tạo alert cho mọi threshold hiển thị.

## 10. Khi dùng Loki và Tempo, cần xác định metric trước khi tô ngưỡng

### 10.1. Loki: log line khác log count

Truy vấn LogQL đọc dòng log:

```logql
{service_name="checkout"} |= "timeout"
```

Kết quả là các dòng có nội dung, timestamp và labels — **không phải số** để đặt threshold Gauge.

Nếu muốn đếm số log timeout mỗi 5 phút:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [5m]
  )
)
```

Kết quả là **số log lines phù hợp trong cửa sổ 5 phút**. Có thể đặt **ngưỡng tuyệt đối** theo số log/cửa sổ khi có lý do vận hành. Nếu muốn logs/giây, dùng `rate()` LogQL và ngưỡng theo logs/s.

Để có “tỷ lệ log lỗi”, không chỉ lấy số log lỗi chia tùy tiện cho traffic: **một request có thể sinh nhiều log hoặc không sinh log**. Phải định nghĩa chính xác mẫu số và mối quan hệ với sự kiện trước khi gọi đó là phần trăm request lỗi.

### 10.2. Tempo: trace cụ thể không phải chỉ số tỷ lệ

Một trace trong Tempo có danh sách spans, thời lượng và quan hệ cha–con. Bạn có thể dùng trace để điều tra request chậm khi một metric vượt ngưỡng; nhưng **một trace waterfall không phải Time series metric** để áp ngưỡng phần trăm toàn dịch vụ.

Nếu hạ tầng có **span metrics, service graph metrics, TraceQL metrics** hoặc một cơ chế tương thích tạo chuỗi số theo thời gian, mới có thể chọn ngưỡng dựa trên định nghĩa và đơn vị của chuỗi số đó. Khả năng này phụ thuộc phiên bản, backend, instrumentation và pipeline; chỉ kết nối Tempo vào Grafana không tự cung cấp mọi metric mong muốn.

### 10.3. Điều hướng từ threshold sang bằng chứng

Ví dụ panel error ratio đỏ:

1. Giữ **time range và service** tại thời điểm vượt ngưỡng.
2. Mở **Explore** để đối chiếu PromQL.
3. Dùng **data link/dashboard link** để lọc Loki logs cùng service, thời gian.
4. Nếu log có **trace ID** và Tempo còn trace, mở trace để xem spans chậm/lỗi.
5. Quay lại dashboard và ghi nhận kết quả điều tra.

Threshold là **tín hiệu yêu cầu xem xét**, không phải chứng cứ độc lập xác định nguyên nhân. Cần kết hợp logs và traces để tìm nguyên nhân gốc.

## 11. Kiểm chứng ngưỡng với các trường hợp biên

Đây là bước quan trọng nhất trước bàn giao. Không chỉ thử một giá trị lớn làm panel đỏ.

### 11.1. Ma trận thử cho tỷ lệ lỗi 0–100, mode Absolute

Giả sử Base xanh, từ 0,5 cam, từ 2 đỏ:

| Giá trị query | Kỳ vọng hiển thị theo quy tắc mẫu | Điều phải kiểm tra |
|---:|---|---|
| 0 | Xanh | Có phải giá trị 0 thật hay series bị lấp giả? |
| 0,49 | Xanh | Giá trị sát ngay trước mốc |
| 0,5 | Cam theo cách định nghĩa vùng | Hành vi tại **đúng ranh giới** |
| 1,99 | Cam | Vùng giữa |
| 2 | Đỏ theo cách định nghĩa vùng | Hành vi tại ranh giới đỏ |
| 5 | Đỏ | Dải cao |
| null / không có series | **Không được gọi mặc định là xanh** | Empty state, no data handling |
| Lỗi query | Hiển thị/nhận biết lỗi | Data source và quyền |

Các ngưỡng trên chỉ là ví dụ. Trong bản Grafana thực tế, kiểm thử các mốc ranh giới để bảo đảm threshold steps, base color và color scheme đúng như kỳ vọng; đặc biệt nếu panel có value mappings hoặc transformations.

### 11.2. Ma trận thử cho Percentage threshold mode

Cấu hình thử **Min = 20**, **Max = 220**, Percentage threshold = **80**:

| Giá trị gốc | Tỷ lệ vị trí trong dải | Nhận xét |
|---:|---:|---|
| 20 | 0% | Điểm đáy của thang |
| 100 | 40% | Chưa đến mốc 80% |
| 160 | 70% | Chưa đến mốc 80% |
| 179,9 | Gần 80% | Gần ranh giới |
| 180 | 80% | Đúng ranh giới theo công thức |
| 200 | 90% | Đã qua mốc |
| 220 | 100% | Điểm đỉnh |

Nếu môi trường tự tính Min/Max, phải ghi **Min/Max thực tế** tại lần thử. Đừng ghi “Percentage 80 tương đương 180” mà không chỉ rõ hai đầu dải.

### 11.3. Trường hợp khiến panel đánh giá sai

- Query trả **0,8**, đơn vị chọn **Percent (0–100)** và Absolute threshold 80 → thực chất đang so 0,8 với 80, sai 100 lần so với mục tiêu 80%.
- Query trả **80** nhưng đơn vị chọn **Percent (0–1)** → số hiển thị có thể thành 8.000%, trong khi giá trị gốc không đổi.
- Query trả latency bằng **giây**, người dùng nhập threshold 300 vì đọc panel thấy 300 ms → ngưỡng tăng gấp 1.000 lần.
- Query lấy **trung bình** tỷ lệ RAM của mọi pod khi cần tìm pod gần OOM → rủi ro của pod nhỏ bị che.
- Gauge dùng Percentage mode với dải Min/Max tự điều chỉnh theo time range → ranh giới màu thay đổi mà không có thay đổi chính sách vận hành.
- Stat chọn reduction **Mean** thay vì **Last** hoặc **Max** → màu phản ánh câu hỏi thống kê khác.
- Khi *No data*, value mapping hiển thị chữ “Healthy” hoặc dùng fill 0 mặc định → che mất sự cố thu thập telemetry.

## 12. Phân quyền, provisioning và khả năng tái lập ngưỡng

Màu threshold có thể được lưu trong cấu hình dashboard cùng field options/overrides, nhưng vận hành vẫn cần kiểm soát:

| Đối tượng | Việc cần xác nhận |
|---|---|
| **Người xem dashboard** | Có quyền truy cập folder/dashboard và data source; đọc được màu, nhãn, đơn vị |
| **Người sửa panel** | Có quyền chỉnh sửa đúng dashboard; thay đổi được review |
| **Người quản lý data source** | Query metrics/logs/traces đúng tenant và phạm vi |
| **Provisioning/GitOps** | Ngưỡng, Min/Max, unit, overrides, UID và data source mapping có trong nguồn cấu hình chính |
| **Dashboard variables** | Khi chọn environment/service/pod khác, threshold còn có ý nghĩa không? |
| **Alerting** | Có quy tắc alert độc lập nếu thực sự được yêu cầu; không mặc định từ màu panel |
| **Chính sách tài liệu** | Có owner, người duyệt giá trị ngưỡng, ngày/căn cứ điều chỉnh và cách rollback |

Nếu môi trường được quản lý bằng provisioning, chỉnh sửa threshold trong UI có thể bị ghi đè khi triển khai cấu hình từ Git. Vì vậy sau khi thay đổi, cần **Save**, đưa cấu hình về nơi quản lý chính và **readback** lại trên instance đích.

Không đưa thông tin xác thực Prometheus/Loki/Tempo, token hoặc dữ liệu nhạy cảm vào dashboard JSON hay tài liệu hướng dẫn. Ngưỡng và dashboard không thay thế chính sách phân quyền dữ liệu backend.

## 13. Quy trình ra quyết định chọn ngưỡng

```mermaid
flowchart TD
    A["Câu hỏi vận hành và hành động cần hỗ trợ"] --> B{"Metric đã đúng đơn vị và định nghĩa?"}
    B -->|Chưa| C["Sửa query / instrumentation / labels"]
    C --> B
    B -->|Rồi| D{"Rủi ro phụ thuộc mức tuyệt đối hay tỷ lệ với tổng/giới hạn?"}
    D -->|Mức tuyệt đối| E["Dùng metric gốc; Absolute threshold theo cùng đơn vị"]
    D -->|Tỷ lệ| F["Tính tử/mẫu đúng trong query"]
    F --> G["Unit Percent (0–1 hoặc 0–100)"]
    G --> H["Absolute threshold theo giá trị query"]
    D -->|Vị trí trong dải Min–Max| I["Xác định Min/Max cố định có ý nghĩa"]
    I --> J["Cân nhắc Percentage threshold mode"]
    E --> K["Thử ranh giới, zero, null, No data"]
    H --> K
    J --> K
    K --> L{"Panel giúp người trực quyết định đúng?"}
    L -->|Chưa| M["Điều chỉnh metric/threshold/visualization"]
    M --> K
    L -->|Có| N["Save, readback, quyền, provisioning, nghiệm thu"]
```

Sơ đồ nhấn mạnh: **định nghĩa metric đi trước cấu hình màu**. Nếu không biết đại lượng đại diện điều gì, đổi threshold mode chưa thể tạo một ngưỡng đáng tin.

## 14. Bài thực hành: cấu hình và so sánh hai kiểu threshold

### Điều kiện lab

Có Grafana và Prometheus data source hoạt động, quyền sửa một dashboard thử. Loki/Tempo là phần mở rộng nếu hệ thống đã ingest dữ liệu. Các metric như `http_server_requests_total`, `app_memory_used_bytes` chỉ là tên **giả định**; thay bằng metric có thật trong lab.

### Phần A — Thử Absolute threshold cho tỷ lệ lỗi

1. Mở **Explore**, xác định một query trả error ratio hợp lệ trên dải **0–100** (dùng PromQL ví dụ nếu có metric thích hợp).
2. Ghi **time range, service, đơn vị, cửa sổ rate, số series và giá trị mẫu**.
3. Tạo Stat và Time series panel từ query, chọn unit **Percent (0–100)**.
4. Cấu hình **Threshold mode Absolute**; Base xanh, mốc 0,5 cam, 2 đỏ theo ví dụ.
5. Kiểm tra các giá trị trước/trong/sau ngưỡng. Nếu lab không có dữ liệu đúng tại ranh giới, dùng nguồn dữ liệu thử an toàn hoặc trường hợp kiểm thử được tổ chức phê duyệt; **không sửa series sản xuất để tạo màu**.
6. Kiểm tra phản ứng với *No data* bằng cách chọn khoảng không có dữ liệu phù hợp; xác nhận không hiển thị giả thành 0%.

### Phần B — Đổi mode nhưng giữ Min/Max để nhìn sự khác nhau

1. Trên một panel thử độc lập, chọn metric có giá trị số rõ ràng và cấu hình **Min = 20, Max = 220**.
2. Đặt **Absolute threshold 80**, ghi ranh giới thực là 80.
3. Đổi sang **Percentage threshold 80**, ghi ranh giới tương ứng là 180.
4. Dùng Inspect → Data kiểm tra **giá trị query không thay đổi**, chỉ quy tắc phân màu/vị trí thay đổi.
5. Đổi thử Max thành 120; quan sát ranh giới Percentage 80 chuyển thành **100** theo công thức `20 + 0.8×(120-20)`.
6. Khôi phục thiết lập ban đầu và ghi kết luận về khi nào Percentage mode không phù hợp cho ngưỡng cố định.

### Phần C — Ngưỡng của dung lượng tuyệt đối so với phần trăm capacity

1. Tìm một metric dung lượng sử dụng và giới hạn cùng thực thể, hoặc dùng bộ dữ liệu thử được cấp sẵn.
2. Tạo panel **used bytes** với unit bytes, đặt một mốc tuyệt đối minh họa.
3. Tính riêng **100 × used / limit** theo pod hoặc service đúng nghiệp vụ.
4. Tạo Gauge/Bar gauge với **Absolute threshold 80 hoặc 90** trên kết quả 0–100.
5. Nếu có nhiều pod với limit khác nhau, so mức màu của hai cách và giải thích vì sao cách ratio có thể phù hợp hơn cho nguy cơ đầy resource.
6. Thử trường hợp limit thiếu hoặc bằng 0; không tự tạo tỷ lệ an toàn bằng 0.

### Phần D — Xác minh quá trình vận hành

1. Kiểm tra query và data frames bằng **Explore, Query inspector và Inspect → Data**.
2. Chọn service, environment và time range khác nếu dashboard có variables; ngưỡng có còn đúng không?
3. Thêm mô tả panel cho biết **đơn vị, cửa sổ tính và ý nghĩa vùng màu**.
4. Nếu cần một alert, ghi yêu cầu riêng về evaluation, No Data, routing và contact point; không giả định màu đỏ đã tạo cảnh báo.
5. Save dashboard, reload và kiểm tra thresholds/field overrides còn nguyên. Với lab dùng provisioning, kiểm tra lại cấu hình đã triển khai.
6. Nếu có Loki/Tempo, từ một panel vượt ngưỡng mở logs/traces liên quan; phân biệt màu ngưỡng với bằng chứng nguyên nhân.

### Phiếu nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Nêu được ba loại: absolute metric, ratio metric (%) và Percentage mode của thang Min–Max |
| **AC-02** | Giải thích vì sao metric 0,8 khác 80 khi gắn unit phần trăm |
| **AC-03** | Chọn ngưỡng 0,3 cho metric latency tính giây khi chính sách là 300 ms |
| **AC-04** | Tính đúng giá trị threshold Percentage 80 với Min=20, Max=220 là 180 |
| **AC-05** | Biết dùng tỷ lệ used/limit để tránh ngưỡng tuyệt đối không công bằng giữa các pod |
| **AC-06** | Kiểm tra được cách panel hiển thị sát biên, zero, null, No data và query error |
| **AC-07** | Phân biệt threshold đổi màu với Grafana Alerting rule |
| **AC-08** | Lưu và tải lại dashboard, xác nhận unit/field overrides/Min/Max/threshold mode còn đúng |
| **AC-09** | Có mô tả hành động vận hành gắn với vùng màu và nguồn dữ liệu thực |

## 15. Checklist trước khi bàn giao một threshold

- [ ] Người dùng biết **metric đo gì** và giá trị tăng/giảm thế nào thì xấu.
- [ ] Query có **đúng đơn vị** và các labels/service/environment mong muốn.
- [ ] Nếu là tỷ lệ %, đã thống nhất **tử số, mẫu số, cửa sổ thời gian và dải 0–1/0–100**.
- [ ] Đã chọn rõ **Threshold mode Absolute hay Percentage**; không nhầm Percentage mode với việc tính ratio.
- [ ] Nếu dùng Percentage mode, đã có **Min/Max có ý nghĩa và có thể tái hiện**, ghi mốc quy đổi.
- [ ] Nếu dùng ngưỡng tuyệt đối, đã đối chiếu với **đơn vị của giá trị gốc** (giây/ms, byte/GiB).
- [ ] Đã kiểm tra **ngưỡng theo pod/instance** thay vì tổng/average khi rủi ro xảy ra tại cá thể.
- [ ] Đã thử **cận trước/đúng/sau ngưỡng** và xác nhận màu/legend/field overrides.
- [ ] Đã thử **giá trị 0, null, mẫu số 0, không có series và query error**.
- [ ] Đã kiểm tra khi đổi **variables, time range, reduction và transformations**.
- [ ] Đã ghi mô tả **vùng màu ứng với hành động nào**, tránh chỉ dùng màu mà không có nhãn.
- [ ] Đã tách bạch yêu cầu **dashboard threshold** và **alert rule** nếu cần thông báo.
- [ ] Đã Save, reload và kiểm chứng **quyền xem/provisioning**, có owner chịu trách nhiệm ngưỡng.

## 16. Câu hỏi tự kiểm tra

1. Vì sao Threshold mode Percentage không tự tính mức sử dụng RAM so với giới hạn?
2. Với Min = 20 và Max = 220, Percentage threshold 80 tương đương bao nhiêu đơn vị?
3. Một error ratio query trả 0,8 cho 80%. Nên chọn unit và threshold Absolute thế nào?
4. Một query khác trả 80 cho 80%. Vì sao cấu hình của câu 3 không thể giữ nguyên?
5. Nếu p95 latency gốc tính bằng giây, nhập threshold 300 có đại diện cho 300 ms không?
6. Trong trường hợp các pod có memory limit khác nhau, khi nào nên dùng tỷ lệ used/limit?
7. Vì sao lấy trung bình phần trăm sử dụng RAM của các pod có thể che pod nguy hiểm?
8. Khi không có series 5xx nhưng có traffic, có được tự coi error ratio luôn bằng 0% không? Cần chứng minh gì thêm?
9. Nếu Gauge thay màu sau khi đổi time range mà query không đổi, cần kiểm tra Min/Max và threshold mode nào?
10. Màu đỏ trong panel có tự gửi alert cho on-call không?
11. Khi nào nên đặt ngưỡng **dưới** một giá trị chứ không phải trên?
12. Với LogQL, `count_over_time()` và `rate()` có cùng đơn vị không?
13. Vì sao một trace Tempo không đủ để tính tỷ lệ lỗi toàn dịch vụ?
14. Bước kiểm thử nào giúp phát hiện field override đang áp sai threshold cho series?
15. Khi lưu dashboard qua provisioning, làm thế nào xác nhận ngưỡng vẫn đúng trên instance sau triển khai?

## Ghi nhớ

**Ngưỡng tuyệt đối** so với một giá trị cùng đơn vị. **Ngưỡng trên chỉ số tỷ lệ phần trăm** yêu cầu một metric đã được tính đúng *tử số / mẫu số*. Còn **Percentage threshold mode trong Grafana** định vị ngưỡng theo **phần trăm của khoảng Min–Max**, không tự biến byte thành phần trăm dung lượng, request lỗi thành error ratio hay trace thành metric.

Hãy xác định **câu hỏi vận hành → định nghĩa và đơn vị metric → phép tính → ngưỡng → biểu diễn → kiểm chứng**. Một vùng màu đẹp không bù được query sai hoặc thiếu dữ liệu; và threshold panel không thay thế alert. Chỉ khi đơn vị, dải giá trị, ngưỡng và hành động liên quan đều rõ ràng, dashboard mới hỗ trợ quyết định đáng tin trong quá trình phân tích sự cố.
