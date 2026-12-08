# Cấu hình trục, đơn vị và khoảng giá trị

## 1. Vì sao trục và đơn vị quyết định cách hiểu biểu đồ?

Một biểu đồ thời gian (*Time series*) trong Grafana không chỉ cần truy vấn đúng. Cùng một chuỗi dữ liệu có thể bị diễn giải sai nếu **trục số không có đơn vị**, **giới hạn trục che bớt biến động** hoặc **hai đại lượng khác nhau dùng chung thang đo**.

Giả sử một dịch vụ checkout trả các giá trị sau:

| Tín hiệu | Giá trị từ truy vấn | Diễn giải đúng |
| --- | ---: | --- |
| Request rate | `120` | Khoảng 120 requests/s |
| HTTP 5xx ratio | `0.035` | Tỷ lệ lỗi 3,5% nếu kết quả ở thang 0–1 |
| p95 latency | `0.8` | 0,8 giây, tương đương 800 ms |
| In-flight requests | `34` | 34 yêu cầu đang được xử lý tại thời điểm đo |

Nếu người thiết kế đặt unit **Percent (0–100)** cho tỷ lệ `0.035`, người xem có thể nhìn thành **0,035%** thay vì **3,5%**. Nếu đặt unit **milliseconds** cho một số `0.8` thực chất tính bằng giây mà không chuyển đổi phù hợp, người xem có thể đánh giá thấp độ trễ. Nếu tự khóa trục Y ở `0–1` cho latency nhưng giá trị đôi lúc lên `2.3 s`, phần vượt khung có thể bị cắt khỏi hình.

Bài học thuộc chương **Biểu đồ thời gian** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module tập trung vào thiết kế dashboard Grafana để truy vấn, trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trong bài này, chúng ta tập trung vào **cách cấu hình trục, đơn vị và khoảng giá trị của Time series panel**, sao cho người trực ca có thể đọc nhanh nhưng không nhầm ý nghĩa.

Sau bài học, bạn có thể:

1. Phân biệt **trục thời gian X**, **trục giá trị Y**, đơn vị nguồn và đơn vị hiển thị.
2. Chọn unit phù hợp cho requests/s, tỷ lệ lỗi, latency và tài nguyên.
3. Sử dụng **Min, Max, Soft min, Soft max**, điểm 0 và các chế độ scale có chủ đích.
4. Cấu hình vị trí trục, nhãn trục, legends và **field overrides** khi có nhiều series.
5. Biết khi nào một biểu đồ dùng **hai trục Y** giúp ích và khi nào nó làm sai lệch trực giác.
6. Kiểm chứng biểu đồ bằng Explore, dữ liệu nguồn và tình huống bất thường.

> **Nguyên tắc:** Cấu hình trục thay đổi **cách người xem nhìn thấy dữ liệu**; nó không sửa tên metric, nhãn, tử số/mẫu số hay phép tính của truy vấn. Muốn sửa phép đo sai, phải quay lại truy vấn và nguồn dữ liệu.

## 2. Mô hình Time series trong Grafana

Một panel Time series nhận những kết quả có thể biểu diễn theo thời gian: ít nhất cần **thời điểm** và **giá trị số** cho các series thích hợp. Labels hoặc fields khác có thể dùng để phân biệt các đối tượng như service, route, instance.

```mermaid
flowchart LR
    A["Prometheus / nguồn tương thích<br/>Metrics theo timestamp"] --> B["Query / data frame<br/>Time · Value · Labels"]
    B --> C["Field configuration<br/>Unit · Min/Max · Scale · Overrides"]
    C --> D["Time series panel<br/>X = thời gian, Y = giá trị"]
    D --> E["Đọc xu hướng và mở Explore<br/>khi có bất thường"]
```

Ví dụ một nguồn trả về các cặp số:

| Thời điểm | Checkout requests/s | Checkout p95 latency (seconds) |
| --- | ---: | ---: |
| 10:00 | 120 | 0.30 |
| 10:01 | 135 | 0.32 |
| 10:02 | 128 | 1.10 |
| 10:03 | 140 | 0.42 |

Nếu vẽ cả hai trên một trục Y `0–150`, đường latency có giá trị khoảng `0–1` sẽ nằm sát đáy và khó nhận ra đỉnh 1,10 giây. Đó là vấn đề **khác đơn vị và khác thang đo**, không phải latency không biến động.

### 2.1. Trục X: mốc thời gian

Ở Time series thông thường, **trục X thể hiện thời gian**, dựa trên timestamps dữ liệu và time range mà Grafana truy vấn. Các thiết lập liên quan gồm:

- **Dashboard time picker**: chọn `Last 15 minutes`, `Last 6 hours` hoặc From/To tuyệt đối.
- **Panel time overrides** nếu cấu hình: Relative time hoặc Time shift có thể làm panel xem khác khoảng chung trong các điều kiện được hỗ trợ.
- **Timezone**: nhãn giờ hiển thị có thể là UTC hoặc timezone theo dashboard/người dùng.
- **Độ phân giải (step/interval)** và **max data points**: ảnh hưởng số điểm lấy và mật độ điểm trên trục thời gian.
- **Khoảng tính trong query** như `[5m]` của PromQL `rate()`: cửa sổ tính toán tại mỗi điểm, không phải chiều dài của toàn biểu đồ.

Không dùng `Min/Max` của trục Y để thay thế điều chỉnh **time range**. Muốn tìm đỉnh lỗi lúc 14:05, cần thu hẹp trục X bằng time picker, zoom hoặc mở Explore đúng mốc thời gian.

### 2.2. Trục Y: giá trị và ngữ nghĩa

Trục Y mô tả **đại lượng số** của mỗi series, chẳng hạn requests/s, phần trăm lỗi hoặc thời lượng. Bốn quyết định chủ yếu là:

1. **Unit**: người xem đọc là requests/s, %, seconds, bytes, v.v.
2. **Range**: trục tự co giãn, cố định Min/Max hay dùng Soft min/Soft max.
3. **Scale**: linear, logarithmic hoặc symlog khi được visualization/phiên bản hỗ trợ.
4. **Placement**: đặt trục bên trái, bên phải hoặc ẩn trục, có dùng trục thứ hai không.

Một biểu đồ dễ đọc thường chỉ đo **một loại đại lượng**. Việc dùng nhiều series cùng một unit là bình thường; việc trộn phần trăm lỗi với dung lượng bộ nhớ trên cùng trục nên được cân nhắc rất kỹ.

## 3. Trước khi cấu hình trục: xác minh dữ liệu nguồn

Đừng chọn đơn vị chỉ dựa vào tên panel. Hãy xác định **metric semantics** và **unit gốc** từ instrumentation.

Ví dụ Prometheus giả định có:

| Metric minh họa | Loại nguồn | Ý nghĩa gốc |
| --- | --- | --- |
| `http_requests_total` | Counter | Tổng số request được đếm |
| `http_request_duration_seconds_bucket` | Classic histogram buckets | Phân bố độ trễ, đơn vị giây |
| `http_requests_in_flight` | Gauge | Số yêu cầu đang xử lý |
| `process_resident_memory_bytes` | Gauge | Kích thước bộ nhớ resident, đơn vị bytes |

Đây là **tên và nhãn giả định**, không tự tồn tại trong mọi môi trường. Trong Explore, kiểm tra metric thực tế và các labels như `service`, `environment`, `route` và `status` trước khi dùng ví dụ.

### 3.1. Request rate là tốc độ, không phải counter tích lũy

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Query trả **requests/s**. Panel nên chọn unit tương ứng. Nếu vẽ trực tiếp `http_requests_total` rồi đặt tên “Requests/s”, trục Y vẫn biểu diễn counter tích lũy, không phải thông lượng.

### 3.2. HTTP 5xx ratio là một tỷ lệ

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Kết quả nằm trên **thang 0–1** khi tử số là tập con đúng của mẫu số và mẫu số hợp lệ. Giá trị `0.035` tương đương `3.5%`.

Nếu muốn query trả thang 0–100, có thể nhân `100`:

```promql
100 *
sum(rate(http_requests_total{
  service="checkout",
  environment="prod",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  environment="prod"
}[5m]))
```

**Hai biến thể phải đi với hai unit khác nhau**. Nếu không có request hoặc series lỗi phù hợp, query có thể trả thiếu dữ liệu/giá trị không xác định. Không mặc định coi `No data` là 0% lỗi.

### 3.3. Latency phải giữ được đơn vị giây

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="prod"
      }[5m]
    )
  )
)
```

Kết quả **p95 latency tính bằng giây**, do metric nguồn là classic histogram tính theo giây. Khi chọn hiển thị theo millisecond, cần xác minh cách Grafana định dạng và chuyển thang trong unit mà bạn sử dụng. Một cách minh bạch là **nhân 1.000 trong query** để trả milliseconds rồi chọn unit milliseconds; nếu dùng unit tự đổi thang trong Grafana, phải thử với giá trị đã biết.

Không tính “p95 toàn dịch vụ” bằng cách lấy trung bình p95 từng instance; khi dùng classic histogram, cần tổng hợp tốc độ bucket theo `le` và phạm vi định nhóm trước khi gọi `histogram_quantile()`.

## 4. Chọn Unit: ý nghĩa quan trọng hơn cách trang trí

Trong Grafana, **Standard options → Unit** hoặc khu vực field configuration tương đương cho phép chọn cách định dạng/hiển thị. Vị trí, tên nhóm menu có thể khác theo phiên bản và visualization.

| Đại lượng | Giá trị query | Unit nên cân nhắc | Cách đọc |
| --- | ---: | --- | --- |
| Request rate | `120` | Requests/s hoặc đơn vị tốc độ phù hợp | 120 requests/s |
| Error ratio (0–1) | `0.035` | **Percent (0.0–1.0)** | 3.5% |
| Error percent (0–100) | `3.5` | **Percent (0–100)** | 3.5% |
| Latency tính bằng giây | `0.8` | Seconds; kiểm tra khả năng tự đổi thang | 0.8 s, có thể được hiển thị thành 800 ms với định dạng thích hợp |
| Latency đã nhân 1.000 | `800` | Milliseconds | 800 ms |
| Bộ nhớ | `1073741824` | Bytes (IEC) nếu muốn GiB | 1 GiB |
| Số connection đang mở | `34` | None hoặc đơn vị count thích hợp | 34 connections |
| Tỷ lệ CPU từ 0–1 | `0.75` | Percent (0.0–1.0) nếu định nghĩa là fraction | 75% |
| Dung lượng mạng | Một giá trị bits/s hoặc bytes/s | Chọn đúng họ đơn vị | Không nhầm b/s với B/s |

### 4.1. Hai unit phần trăm thường gây nhầm

**Percent (0.0–1.0)** dùng khi query trả **phần của một**. Ví dụ `0.035` → `3.5%`.

**Percent (0–100)** dùng khi query trả **giá trị đã là phần trăm**. Ví dụ `3.5` → `3.5%`.

Nếu cùng lúc nhân `100` trong PromQL và dùng unit coi số nguồn ở thang 0–1, hiển thị có thể bị nhân thang lần nữa; nếu bỏ cả hai bước, người xem sẽ thấy tỷ lệ nhỏ sai nghĩa. Quyết định **query trả thang nào** trước khi chọn unit.

### 4.2. Bytes, bits, SI và IEC

Các đơn vị **Bytes (SI)** thường dùng bội số thập phân (kB, MB, GB); **Bytes (IEC)** dùng bội số nhị phân (KiB, MiB, GiB). Ví dụ `1,073,741,824 bytes` đúng bằng `1 GiB`, nhưng không bằng `1 GB` theo cơ số thập phân.

Tương tự, `8 bits` bằng `1 byte`. Nếu nguồn đo **bytes/s**, không đặt trục thành **bits/s** rồi giả định đã chuyển đổi đúng mà không kiểm chứng. Unit formatter có thể hỗ trợ các cách định dạng/thang khác nhau; cách an toàn là so sánh một giá trị thực đã biết trong query với số được hiển thị.

### 4.3. Decimals và độ chính xác

**Decimals** quy định số chữ số sau dấu phẩy hiển thị, không thay đổi dữ liệu gốc. Ví dụ error rate 0.042% có thể bị làm tròn thành **0.0%** khi chỉ hiện một chữ số thập phân. Nếu ngưỡng SLO rất thấp, cần độ chính xác hiển thị phù hợp.

Ngược lại, hiện 10 chữ số thập phân trên panel vận hành thường gây nhiễu. Chọn số chữ số theo độ chính xác phép đo và quyết định cần đưa ra, không chỉ theo sở thích thẩm mỹ.

## 5. Cấu hình vị trí và khả năng đọc trục Y

Trong Time series editor, nhóm cấu hình trục thường cung cấp những tùy chọn như **Placement**, **Label**, **Width**, **Show/Hide** hoặc tùy chọn tương đương, tùy phiên bản và kiểu hiển thị.

### 5.1. Trục trái, trục phải và trục ẩn

- **Left:** cách thông thường khi vẽ một đại lượng, giúp người xem đọc nhanh thang giá trị.
- **Right:** hữu ích nếu cần một trục khác cho đại lượng khác hoặc muốn đổi cách bố cục.
- **Hidden:** có thể phù hợp trong một bố cục rất đặc biệt, nhưng làm khó việc ước lượng giá trị khi không có nhãn/tooltip thay thế.

Nếu cả trục trái và trục phải đều tồn tại, hãy ghi rõ **đường nào thuộc trục nào**. Việc hai trục có thang tự động độc lập dễ khiến hai đường trông đồng biến hoặc nghịch biến chỉ do lựa chọn thang.

### 5.2. Axis label và width

Thay vì để một trục chỉ hiển thị `0, 20, 40`, có thể gắn nhãn như **Requests/s**, **HTTP 5xx (%)** hoặc **Latency (ms)**. Tuy nhiên, nếu Grafana đã hiển thị unit ngay trên ticks và legend, tránh lặp quá nhiều chữ khiến biểu đồ hẹp.

Khi đặt nhiều panel cạnh nhau, độ rộng trục tự động có thể khác vì lượng chữ số và đơn vị khác nhau. Một số phiên bản cho phép điều chỉnh **Axis width** để căn tương đối các vùng vẽ; chỉ dùng tùy chọn đó khi nó thực sự cải thiện so sánh.

### 5.3. Trục không thể sửa một phép đo sai

Nếu kết quả PromQL là p95 `0.8 seconds` nhưng panel đặt tiêu đề “0.8 ms”, việc đổi vị trí trục phải/trái hoặc đường màu không giải quyết vấn đề. Trước hết phải xác định unit nguồn và phép chuyển đổi.

## 6. Min, Max và khoảng giá trị của trục Y

**Khoảng giá trị** quyết định những giá trị nào được đặt từ đáy đến đỉnh vùng vẽ. Khi để **auto**, Grafana thường lựa chọn phạm vi dựa trên dữ liệu hiện có và các lựa chọn của visualization. Trong một số tình huống, cần ràng buộc trục để giữ tính so sánh hoặc ý nghĩa nghiệp vụ.

### 6.1. Min và Max (giới hạn cố định)

Đặt **Min = 0, Max = 100** cho một panel hiển thị tỷ lệ phần trăm trên **thang 0–100** có thể hữu ích vì người xem biết 0% và 100% ở đâu. Với tỷ lệ trên thang 0–1, giới hạn tương ứng phải là **Min = 0, Max = 1**.

| Trường hợp | Giới hạn hợp lý để thử | Điều kiện |
| --- | --- | --- |
| HTTP 5xx (%) query nhân 100 | `0–100` | Tử số là tập con của tổng requests và mẫu số hợp lệ |
| Ratio thang 0–1 | `0–1` | Query chưa nhân 100 |
| CPU utilization theo % | `0–100` | Định nghĩa CPU thực sự bị chặn trong khoảng này |
| Gauge dung lượng đã dùng | `0–capacity` | Capacity biết trước, được cập nhật khi thay đổi |
| Latency p95 | **Không tự cố định max quá thấp** | Độ trễ có thể vượt ngưỡng dự kiến |
| RPS | Thường bắt đầu với autoscale | Traffic có thể tăng ngoài dự tính |

**Rủi ro của Max cố định:** nếu p95 latency tăng lên `2.3 s` nhưng Max = `1 s`, dữ liệu nằm ngoài khung trục có thể bị **cắt về mặt hình ảnh** hoặc khó thấy mức độ vượt giới hạn. Người trực ca cần xem tooltip/Explore và nên điều chỉnh phạm vi để không che phần nguy hiểm.

**Rủi ro của Min lớn hơn 0:** biểu đồ lỗi chuyển từ 1.0% lên 1.2% có thể trông như tăng rất mạnh nếu trục chỉ chạy từ 0.98% tới 1.22%. Điều đó có thể hữu ích khi điều tra một sai lệch nhỏ, nhưng phải có nhãn trục rõ và không được trình bày như tăng từ 0 lên 1.2%.

### 6.2. Soft min và Soft max (giới hạn mềm)

**Soft min/Soft max** đặt mốc tham chiếu mong muốn cho việc tự chia tỷ lệ mà không cố ý cắt dữ liệu vượt khỏi khoảng. Ví dụ:

- Panel latency thường dao động 0–300 ms, đôi lúc lên 1.5 s.
- Đặt **Soft min = 0**, **Soft max = 500 ms** (sau khi bảo đảm query và trục dùng cùng thang).
- Khi dữ liệu tăng trên 500 ms, biểu đồ vẫn có khả năng mở rộng trục để hiển thị đỉnh thay vì ép trục dừng ở 500 ms.

Đây là lựa chọn hữu ích khi muốn trục ổn định lúc hệ thống bình thường nhưng vẫn **nhìn được các outliers**. Hành vi chi tiết phụ thuộc phiên bản/visualization; kiểm tra bằng dữ liệu có đỉnh thật.

| Lựa chọn | Mục đích | Rủi ro khi dùng sai |
| --- | --- | --- |
| **Auto** | Tự tìm khoảng phù hợp với dữ liệu | Hai panel khác thời gian có thang khác nên dễ so nhầm |
| **Min/Max** | Đặt giới hạn cứng trên trục | Có thể làm mất khả năng thấy giá trị vượt mốc |
| **Soft min/max** | Giữ khoảng ưu tiên nhưng vẫn cho trục mở rộng | Không thay thế kiểm tra tooltip/query khi có đỉnh |
| **Centered zero** nếu hỗ trợ | Giữ trục cân quanh 0 cho dữ liệu có cả âm/dương | Thừa khoảng trống với metrics chỉ dương |
| **Field min/max** hoặc tùy chọn tương đương | Dùng phạm vi dữ liệu theo từng field khi phù hợp | Khó so sánh nhiều series trên cùng thang |

### 6.3. Phân biệt giới hạn trục với ngưỡng cảnh báo

Giả sử mục tiêu vận hành là **p95 latency không vượt 800 ms**. Ba ý sau khác nhau:

1. **Threshold = 800 ms**: giúp đánh dấu mức đáng quan tâm trên panel.
2. **Max = 800 ms**: đặt trần trục, có nguy cơ che dữ liệu vượt mức; **không khuyến khích** nếu muốn thấy mức độ sự cố.
3. **Soft max = 800 ms**: khuyến khích trục có vùng tham chiếu 800 ms nhưng vẫn có thể mở rộng khi dữ liệu vượt.

Một threshold trên Time series **không tự tạo alert rule**; Grafana Alerting cần query và điều kiện đánh giá được cấu hình riêng.

## 7. Thang đo tuyến tính, logarithmic và symlog

Nhiều panel dùng thang **linear** vì khoảng cách bằng nhau trên trục Y biểu diễn chênh lệch số bằng nhau. Nhưng khi giá trị trải dài qua nhiều bậc độ lớn, ví dụ từ 1 request/s đến 100.000 requests/s, thang log có thể giúp nhìn được chi tiết ở các series nhỏ hơn.

### 7.1. Linear: lựa chọn mặc định dễ diễn giải

Trên trục tuyến tính từ 0 tới 100, khoảng cách giữa 0–10 bằng khoảng cách giữa 90–100. Hợp lý cho:

- Tỷ lệ lỗi và CPU trên khoảng có ý nghĩa.
- RPS của một dịch vụ khi cần nhận ra chênh lệch tuyệt đối.
- Latency p95 trong phạm vi không có quá nhiều bậc độ lớn.

Nếu người xem muốn biết “tăng thêm bao nhiêu requests/s”, linear thường dễ hiểu hơn log.

### 7.2. Logarithmic: khi độ lớn trải rộng

Thang logarithmic thay đổi cách ánh xạ khoảng cách: các tỷ số như 1→10, 10→100, 100→1.000 có khoảng cách đều nhau trên log base 10.

**Cảnh báo:**

- Thang log chuẩn **không biểu diễn 0 hoặc số âm** giống trục linear; các giá trị này có thể không hiện hoặc được xử lý đặc biệt theo implementation.
- Đường tăng từ 1 lên 10 và 10 lên 100 trông cùng “một bước”, nhưng chênh lệch tuyệt đối lần lượt là 9 và 90.
- Khi nói về phần trăm hoặc lỗi gần 0, dùng log có thể gây khó hiểu; cần giải thích rõ ý đồ.

Trong phiên bản có hỗ trợ **logarithmic scale**, lựa chọn base và các tùy chọn khác có thể thay đổi; kiểm tra ticks và tooltip. Không dùng log chỉ vì nó làm một đường dữ liệu “đẹp hơn”.

### 7.3. Symlog: dữ liệu quanh 0 và cả hai dấu

**Symmetric logarithmic** (*symlog*), khi được Grafana Time series hỗ trợ, có thể hữu ích với chuỗi có cả giá trị âm và dương hoặc cần quan sát dữ liệu gần 0 cùng những giá trị rất lớn. Nó kết hợp vùng gần 0 với cách ánh xạ khác ngoài vùng này theo tham số thang.

Ví dụ dữ liệu **độ lệch giữa hai giá trị** có thể âm/dương, khác với metric `requests_total` vốn không nên âm theo định nghĩa counter. Với biểu đồ sai lệch, cần ghi rõ “giá trị dương nghĩa là tăng, âm nghĩa là giảm” và kiểm chứng hành vi trục.

**Chọn scale theo câu hỏi**, không theo ý thích: tỷ lệ lỗi, latency và RPS thường dùng linear cho dashboard trực ca; log hoặc symlog dành cho trường hợp thật sự cần nhìn nhiều bậc độ lớn hoặc hai phía của 0.

## 8. Hai trục Y trong một panel: có nên dùng?

Đôi khi cần so sánh hai tín hiệu có đơn vị khác nhau tại cùng thời điểm, ví dụ **RPS** và **p95 latency**. Grafana Time series có thể cho phép đặt một series ở trục trái và series khác ở trục phải bằng **field overrides**.

```mermaid
flowchart LR
  A["Query A<br/>Requests/s"] --> L["Trục Y trái<br/>Requests/s"]
  B["Query B<br/>p95 latency"] --> R["Trục Y phải<br/>Seconds hoặc ms"]
  L --> P["Một Time series panel<br/>Trục X dùng chung"]
  R --> P
```

### 8.1. Khi hai trục thực sự có ích

- Người xem cần quan sát **thời điểm** RPS thay đổi có trùng với lúc latency thay đổi không.
- Hai series có timestamps phù hợp.
- Mỗi trục có **tên và đơn vị rõ ràng**.
- Màu hoặc legend cho biết đường nào thuộc trục nào.
- Có giải thích rằng hai đường cùng lên/xuống **không chứng minh nhân quả**.

### 8.2. Những cạm bẫy

Hai trục có thể tự chia thang khác nhau, khiến một đường RPS từ 100 lên 120 và một đường latency từ 200 ms lên 1.000 ms nhìn giống hai biến động cùng biên độ, dù ý nghĩa khác xa.

Vì vậy:

- **Ưu tiên hai panel riêng** cho các SLI quan trọng như RPS và p95 nếu người xem cần đọc chính xác từng mức.
- Chỉ dùng hai trục khi giá trị **so sánh thời điểm** thực sự quan trọng.
- Ghi chú trong panel description để người xem biết phải đọc trục nào.
- Tránh thêm trục thứ ba hoặc vẽ quá nhiều series làm mất khả năng đọc.
- Đối chiếu điểm dữ liệu trong tooltip/Explore trước khi suy ra nguyên nhân.

## 9. Field overrides: gắn đơn vị và trục đúng series

Nếu panel có nhiều series, **Standard options** áp dụng cấu hình chung có thể chưa đủ. **Field overrides** cho phép chọn fields/series theo tên, regex, loại field hoặc tiêu chí được hỗ trợ để cấu hình riêng.

### 9.1. Ví dụ: RPS ở trái và p95 ở phải

Giả sử hai truy vấn trả về:

- **Query A:** `checkout_rps`, giá trị requests/s.
- **Query B:** `checkout_p95_seconds`, giá trị giây.

Các bước trong Time series editor thường tương đương:

1. Chọn visualization **Time series** và xác minh cả A/B trả data frames phù hợp.
2. Đặt tên hiển thị hai series sao cho có thể phân biệt.
3. Trong **Overrides**, tạo rule khớp field `checkout_rps` hoặc query phù hợp; đặt Unit requests/s, trục **Left**.
4. Tạo rule cho `checkout_p95_seconds`; đặt Unit seconds, trục **Right**.
5. Đặt **Axis label** cho hai trục nếu giao diện hỗ trợ; xem preview và tooltip.
6. Thử đổi time range để chắc rằng overrides vẫn khớp field khi labels hoặc chuỗi thay đổi.
7. Save dashboard rồi reload để xác minh cấu hình đã lưu.

Nếu một query trả nhiều series theo `route` hoặc `instance`, matcher theo tên có thể không còn khớp như khi chỉ có một series. Cần kiểm tra các field thực tế, cân nhắc matcher theo regex hoặc query/ref ID nếu khả năng của phiên bản/plugin cho phép.

**Không nên dùng Override để che một query sai đơn vị.** Nếu cùng một numeric field đang chứa dữ liệu đo theo giây nhưng tên field là `latency_ms`, sửa phép tính hoặc metadata trước khi quyết định trục.

### 9.2. Thứ tự áp dụng cấu hình

Một field có thể đồng thời nhận Standard options và một hoặc nhiều overrides. Khi các rule cùng khớp, kết quả phụ thuộc cách Grafana áp dụng các cấu hình trong phiên bản đó. Đọc trực tiếp giá trị **effective** ở panel và kiểm tra dữ liệu mẫu; đừng giả định matcher regex luôn đúng sau một lần thử.

### 9.3. Vì sao cần giữ tên series cùng labels?

Nếu query lấy RPS theo service:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

Grafana có thể hiển thị nhiều series `checkout`, `payment`, `catalog`. Nếu tất cả overrides đặt display name thành “Request rate” mà không giữ nhãn `service`, legend sẽ khó phân biệt đường. Cấu hình trục và unit cần **giữ ngữ cảnh** bằng display name hoặc label phù hợp.

## 10. Các tùy chọn đồ thị hỗ trợ đọc trục: điểm, đường, stacking và missing data

Ngoài trục, Time series thường có các cấu hình về line width, fill opacity, point visibility, draw style, stacking và missing values. Chúng không thay phép đo, nhưng có thể ảnh hưởng cách người xem đánh giá mức độ.

### 10.1. Đường, điểm và fill

- **Line** hữu ích khi dữ liệu diễn biến tương đối liên tục theo thời gian.
- **Points** giúp xác định các mẫu thực tế, nhất là khi dữ liệu thưa hoặc cần thấy khoảng trống giữa các mẫu.
- **Fill** làm nổi bật vùng dưới đường nhưng có thể khiến series lớn che khuất series nhỏ hoặc làm người xem cảm thấy tổng lượng thay vì tốc độ.

Nếu mỗi điểm cách nhau 5 phút mà bạn nối đường liên tục, người xem có thể tưởng có dữ liệu từng giây. Khi chất lượng telemetry quan trọng, kiểm tra **step, scrape interval và điểm thiếu**.

### 10.2. Stacking không phù hợp với mọi đại lượng

**Stacking** cộng chiều cao các series theo cách visualization thực hiện. Có thể hữu ích cho:

- Traffic requests/s theo **status group** hoặc theo dịch vụ khi các nhóm **không trùng nhau**, cùng đơn vị và mỗi request được đếm một lần trong đúng một nhóm.
- Tổng lượng sử dụng tài nguyên của các thành phần **cộng được** khi nhãn phân nhóm phù hợp.

Nhưng stacking **không nên dùng** để cộng các **p95 latency**, **phân vị** hoặc **tỷ lệ phần trăm từ các nhóm có mẫu số khác nhau**: tổng chiều cao có thể không có ý nghĩa vận hành. Để so p95 giữa services, dùng các đường riêng hoặc bảng.

### 10.3. Missing data không đồng nghĩa 0

| Trường hợp | Ý nghĩa |
| --- | --- |
| **0** | Một giá trị số hợp lệ bằng 0 |
| **null / gap** | Không có giá trị tại vị trí đó |
| **No data** | Query không trả series/data frame phù hợp |
| **NaN hoặc Inf** | Giá trị phép tính không xác định hoặc vô hạn |

Nếu tùy chọn nối các điểm qua khoảng trống (*connect null values*) được bật, biểu đồ có thể trông liền mạch dù nguồn telemetry mất mẫu. Chỉ nối gap khi phù hợp với ngữ nghĩa dữ liệu; nếu đang giám sát tính sẵn sàng của telemetry, **hiển thị gap có thể quan trọng hơn một đường đẹp**.

Ngược lại, ép mọi giá trị thiếu thành 0 có thể khiến hệ thống trông như có traffic rơi về 0 hoặc error rate 0%, trong khi thực tế exporter hoặc data source đang không gửi dữ liệu. Hãy xử lý trạng thái thiếu dữ liệu ở lớp thích hợp.

## 11. Thiết lập ba panel quan sát cơ bản cho checkout

Một dashboard vận hành có thể gồm các panel:

| Panel | Query chính | Unit | Range/scale nên bắt đầu với |
| --- | --- | --- | --- |
| **Checkout Requests/s** | `sum(rate(http_requests_total{...}[5m]))` | Requests/s | Linear, **Min = 0** nếu thích hợp, Max auto |
| **Checkout HTTP 5xx (%)** | `100 × rate(5xx)/rate(total)` | Percent (0–100) | Linear, Min 0, Max 100 nếu phép đo bảo đảm ý nghĩa |
| **Checkout p95 Latency** | `histogram_quantile(0.95, ...)` | Seconds hoặc ms sau chuyển đổi có chủ đích | Linear, Soft min 0; Max auto hoặc Soft max gần ngưỡng |
 
### 11.1. Vì sao ba panel riêng thường dễ sử dụng?

Trong một cuộc điều tra, người trực ca cần trả lời lần lượt:

- Traffic đang tăng hay giảm?
- Lỗi 5xx có tăng không?
- Độ trễ ảnh hưởng trải nghiệm người dùng tới mức nào?

Ba panel cùng trục thời gian cho phép so sánh **thời điểm**, nhưng mỗi panel có **một trục Y và unit nhất quán**. Người xem ít phải nhớ đường nào thuộc trục trái/phải hơn so với một panel duy nhất chứa tất cả.

Nếu một chỉ số được dùng để đánh giá SLO, hãy ghi rõ **định nghĩa cửa sổ tính** trong description. Ví dụ “p95 latency, tính theo cửa sổ 5 phút” khác với “p95 của toàn bộ dữ liệu 24 giờ”.

### 11.2. Ví dụ p95 với ngưỡng minh họa

Giả sử nhóm đã thống nhất mục tiêu **p95 ≤ 800 ms**. Có thể:

1. Tính p95 từ histogram nguồn tính theo giây.
2. Giữ unit seconds, threshold **0.8 s**, hoặc chuyển query sang milliseconds rồi đặt threshold **800 ms**.
3. Dùng **Soft max** gần ngưỡng để thấy bối cảnh, nhưng cho trục mở rộng khi có đỉnh > 800 ms.
4. Không đặt **Max cứng = 800 ms** nếu điều tra cần biết đỉnh đạt 1.2 s hay 3 s.
5. Dùng cùng tiêu chí trong chú giải và mô tả, tránh nhầm ngưỡng hiển thị với alert.

Đây là **ngưỡng minh họa để học cách cấu hình**, không phải SLO mặc định của mọi dịch vụ.

## 12. Áp dụng đúng với logs Loki và traces Tempo

Bài học về Time series tập trung vào dữ liệu số theo thời gian, nhưng Grafana còn trực quan hóa logs và traces. **Không phải mọi dữ liệu log/trace đều có ý nghĩa khi ép vào trục Y.**

### 12.1. Loki: từ các dòng log thành time series đếm sự kiện

Một logs panel hữu ích cho đọc **từng sự kiện**, timestamps và message. Nếu muốn hiển thị số log chứa `timeout` theo từng cửa sổ 5 phút, có thể dùng LogQL:

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Kết quả biểu diễn **số dòng log khớp trong mỗi cửa sổ 5 phút** khi query được thực hiện ở các điểm đánh giá. Unit nên ghi rõ **log lines / 5m window** hoặc đơn vị đếm phù hợp, không tùy tiện đặt thành **logs/s**.

Nếu muốn ước lượng **logs/second** thay vì số log trên cửa sổ, cần dùng hàm/tính toán tốc độ được LogQL hỗ trợ với đúng ngữ nghĩa và đánh giá tác động của cửa sổ; không chỉ đổi Unit thành `/s`.

Cùng một request có thể tạo nhiều log và có request không tạo log nào. Vì thế, trục “timeout log count” không tương đương “HTTP 5xx request count”.

### 12.2. Tempo: trace waterfall khác time series

Tempo cho phép khám phá traces/spans theo thời gian và xem **trace waterfall**. Trục trong waterfall mô tả **độ dài và vị trí tương đối của spans trong một trace**, khác với trục Y của Time series mô tả số đo liên tục theo các thời điểm đánh giá.

Nếu muốn biểu đồ time series cho “số lỗi từ traces” hoặc “latency từ spans”, cần nguồn metrics phù hợp, chẳng hạn metrics đã được tạo và lưu vào hệ thống tương thích; không tự coi một truy vấn TraceQL trả traces là chuỗi RPS.

Để điều tra khi Time series p95 tăng, có thể dùng **data links** hoặc Explore để mở Loki logs theo đúng service/time range rồi theo `trace_id` tới Tempo. Kiểm tra liên kết giữ đúng **thời gian dữ liệu**, nhãn và quyền truy cập; việc đặt trục đúng chưa đủ nếu người xem bị dẫn sang log ở sai mốc.

## 13. Bài thực hành: cấu hình trục và giới hạn có thể kiểm chứng

**Tình huống giả định:** lab có dashboard `Checkout Observability` và Prometheus cung cấp `http_requests_total`, `http_request_duration_seconds_bucket` cùng labels tương ứng. Nếu môi trường không có các metrics này, thay bằng metrics thật sau khi xem trong Explore.

### Bước 1 — Ghi nhận baseline

1. Mở dashboard thực hành, chọn một **time range tuyệt đối** có traffic và có độ biến động (nếu có) để dễ so sánh.
2. Trong Explore, kiểm tra các queries requests/s, error ratio và p95 có dữ liệu.
3. Ghi tên data source, time range, timezone và units nguồn.
4. Ghi một vài giá trị đã biết để xác minh unit formatter sau này.

Mục tiêu là có phép đo đầu vào **đáng tin cậy** trước khi chỉnh giao diện.

### Bước 2 — Panel A: Requests/s

Tạo Time series panel với query RPS ở mục 3.1. Cấu hình:

- Title: **Checkout — Requests/s**.
- Unit: requests/s hoặc tương đương thích hợp.
- Axis scale: **Linear**.
- Axis placement: **Left**.
- Min: **0** nếu điều đó phù hợp với phép đo không âm; Max: Auto.
- Display name: giữ `service` nếu query trả nhiều services.

Kiểm tra một giá trị trong tooltip khớp query trong Explore ở cùng timestamp. Đổi time range để xác minh trục Y tự mở rộng nếu traffic tăng.

### Bước 3 — Panel B: HTTP 5xx (%)

Tạo panel dùng **query đã nhân 100** ở mục 3.2. Cấu hình:

- Title: **Checkout — HTTP 5xx (%)**.
- Unit: **Percent (0–100)**.
- Axis scale: **Linear**.
- Min: **0**, Max: **100** nếu định nghĩa tỷ lệ hoàn toàn nằm trong khoảng đó.
- Threshold: chọn một giá trị **minh họa đã ghi rõ**, chẳng hạn 1%, để tập đọc panel.

Thử thay một cấu hình nhầm thành **Percent (0.0–1.0)** và quan sát sự khác biệt, sau đó **khôi phục unit đúng**. Nếu dữ liệu thiếu hoặc không có traffic, ghi `No data`/tình trạng không xác định theo dữ liệu thật; không gọi đó là 0% khỏe mạnh.

### Bước 4 — Panel C: p95 Latency

Tạo panel dùng query histogram ở mục 3.3. Cấu hình:

- Title: **Checkout — p95 latency**.
- Unit: seconds nếu query trả giây; hoặc chuyển sang milliseconds một cách nhất quán.
- Axis scale: **Linear**.
- Soft min: **0**.
- Soft max: thử một giá trị tham chiếu, ví dụ **1 s** với query trả giây.
- Không đặt Max cứng thấp hơn mức đỉnh cần quan sát.
- Nếu có ngưỡng SLO trong lab, vẽ threshold ở cùng đơn vị.

Đối chiếu tooltip khi dữ liệu có spike. Nếu một đỉnh lớn làm trục mở rộng, hãy giải thích vì sao đó là hành vi tốt hơn so với cắt đỉnh.

### Bước 5 — Thử một panel hai trục

Trong một **panel thử nghiệm riêng**, đặt hai query RPS và p95. Dùng overrides để RPS có **trục trái — requests/s**, p95 có **trục phải — seconds**. Đặt legend phân biệt rõ ràng. Quan sát cùng một time range rồi trả lời:

- Hai đường có thực sự tăng cùng thời điểm không?
- Nếu thay khoảng thời gian, trục tự co giãn có làm hình dạng so sánh thay đổi không?
- Có dễ đọc hơn so với hai panel tách riêng không?

Nếu khó đọc, **giữ cách tách panel**. Mục tiêu bài thực hành là biết lựa chọn cách thể hiện hợp lý, không phải bắt buộc dùng hai trục.

### Bước 6 — Thử lỗi hiển thị và khôi phục

| Thử nghiệm | Điều cần quan sát | Hành động đúng |
| --- | --- | --- |
| Đặt Max nhỏ hơn spike latency | Đỉnh bị che/cắt ở vùng vẽ | Bỏ Max cứng, dùng Auto/Soft max |
| Chọn sai percent scale | Tỷ lệ hiển thị lệch 100 lần | Đặt unit theo query thực tế |
| Đặt trục latency chung với RPS | Đường latency sát đáy | Tách panel hoặc gán trục riêng |
| Bật stacking cho các p95 services | Tổng trục không có ngữ nghĩa phân vị | Tắt stacking; dùng đường riêng |
| Nối gap khi mất dữ liệu | Biểu đồ có vẻ liên tục dù thiếu mẫu | Hiển thị gap/kiểm tra nguồn |
| Chọn logarithmic khi có nhiều số 0 | Giá trị 0 không hiện như linear | Xác định có cần log không; thường chuyển linear |
| Tăng độ dài time range | Đường trông ít biến động hơn | Kiểm tra step, aggregation và zoom |
| Tải lại dashboard sau Save | Cấu hình giữ nguyên | Nếu bị reset, kiểm tra quyền/provisioning |

### Bước 7 — Ghi kết quả

Báo cáo ngắn nên gồm:

| Hạng mục | Ghi nhận |
| --- | --- |
| Tên và UID dashboard | … |
| Data source và khoảng thời gian | … |
| Query của từng panel | … |
| Unit nguồn và unit hiển thị | … |
| Linear/log/symlog, placement | … |
| Min/Max hoặc Soft min/Soft max | … |
| Tình trạng spike, missing data, threshold | … |
| Kết quả đối chiếu Explore | … |
| Quyền Save/provisioning và trạng thái sau reload | … |

**Tiêu chí hoàn thành:** ba panel có đúng đơn vị và ngữ nghĩa, không che bất thường quan trọng bằng giới hạn trục, chọn scale thích hợp, thực hành được overrides khi cần và xác minh kết quả ở nguồn.

## 14. Các lỗi cấu hình thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Error ratio `0.035` hiển thị `0.035%` | Dùng Percent (0–100) cho giá trị fraction 0–1 | Đổi sang Percent (0.0–1.0) hoặc nhân 100 đúng chỗ |
| Error rate hiển thị hơn 100% | Nhân 100 hai lần hoặc tử/mẫu không khớp | So sánh query và unit; kiểm tra tập request |
| Latency `0.8 s` bị đọc thành `0.8 ms` | Hiểu sai unit nguồn/chuyển đổi | Dùng seconds, hoặc nhân 1000 rồi hiển thị ms |
| Panel trông bình thường dù latency có spike | Hard Max thấp hơn giá trị thật | Bỏ/cập nhật Max, xem tooltip/Explore |
| Biểu đồ chỉ tăng nhẹ nhưng đường chiếm cả màn hình | Min được đặt sát dữ liệu | Xem lại phạm vi trục; ghi rõ trục không bắt đầu từ 0 |
| Đường nhỏ gần như phẳng | Trộn series có đơn vị/thang lớn khác nhau | Tách panels hoặc dùng overrides và trục riêng |
| Logarithmic làm mất những điểm 0 | Log không xử lý 0 như tuyến tính | Cân nhắc linear hoặc scale phù hợp với 0 |
| Series p95 xếp chồng cho tổng rất lớn | Stacking các phân vị không có nghĩa | Không stack p95; so sánh bằng đường/table |
| Cùng một metric nhưng hai panel có đỉnh khác | Khác time range, step, `rate()` window hoặc data source | Đồng bộ query options và nguồn |
| Tooltip giá trị khác nhãn trục | Formatter/unit/decimals hoặc conversion không thống nhất | Kiểm tra unit và dữ liệu thô |
| Không có dữ liệu nhưng đường về 0 | Xử lý null/No data không phù hợp | Phân biệt thiếu mẫu với 0 thật |
| Override không tác dụng sau thêm service mới | Matcher không còn khớp display name/labels | Kiểm tra field names và rule |
| Viewer không thấy panel như người sửa | Quyền data source/dashboard hoặc organization khác | Kiểm tra quyền trên Grafana và nguồn |
| Sau cập nhật provisioning, cấu hình trục quay lại bản cũ | File dashboard JSON chưa được cập nhật | Sửa nguồn cấu hình được quản lý, rồi xác minh đồng bộ |

## 15. Checklist khi chia sẻ một Time series panel

Trước khi đưa biểu đồ vào dashboard vận hành, hãy kiểm tra:

1. **Nguồn:** Metric/LogQL kết quả có tồn tại thật và đúng service/environment không?
2. **Định nghĩa:** Query trả counter, rate, gauge, ratio hay phân vị?
3. **Unit gốc:** requests/s, seconds, bytes hay phần của 1?
4. **Unit hiển thị:** Có đồng nhất thang đo, đặc biệt Percent 0–1 so với 0–100 và seconds so với milliseconds?
5. **Trục X:** Time range, timezone, step và khoảng tính toán đã ghi rõ?
6. **Trục Y:** Placement, label và scale có phù hợp loại đại lượng?
7. **Range:** Min/Max có che dữ liệu vượt ngưỡng? Soft bounds có tốt hơn không?
8. **Series:** Hai trục Y có thực sự cần, hay nên tách thành các panels?
9. **Missing data:** Null/No data có bị “làm đẹp” thành 0 hoặc đường liền sai nghĩa không?
10. **Transformations/overrides:** Có vô tình đổi nhãn, đơn vị hoặc làm mất series quan trọng không?
11. **Điều tra:** Tooltip, legend và data links có đưa tới đúng Explore/logs/traces theo mốc thời gian không?
12. **Duy trì:** Dashboard đã Save, người xem có quyền và cấu hình provisioning có quản lý đúng bản cần dùng không?

## 16. Tổng kết

Để cấu hình Time series đáng tin cậy, cần đi theo trình tự **hiểu dữ liệu nguồn → chọn đơn vị đúng → xác định phạm vi trục Y → chọn scale và vị trí trục → kiểm chứng kết quả với Explore**. Trục X trả lời “dữ liệu xảy ra khi nào”; trục Y trả lời “đại lượng có giá trị bao nhiêu”. Một panel đẹp nhưng đổi sai đơn vị hoặc cắt mất spike vẫn có thể dẫn người trực ca đến kết luận sai.

Trong Grafana, **Min/Max** là ràng buộc trục cần dùng có chủ đích, **Soft min/Soft max** giúp giữ khung tham chiếu nhưng không chủ ý che đỉnh, **field overrides** giúp các series dùng unit và trục phù hợp, còn **linear/logarithmic/symlog** phục vụ các loại phân bố giá trị khác nhau. Cấu hình tốt phải hỗ trợ hành động vận hành: phát hiện bất thường từ metrics, giữ đúng ngữ cảnh khi đi sang Loki logs và Tempo traces, và khiến người khác có thể hiểu dữ liệu giống như bạn.
