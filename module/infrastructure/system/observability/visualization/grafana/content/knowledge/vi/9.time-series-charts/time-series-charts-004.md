# Phân biệt giới hạn trục cứng với giới hạn trục mềm

## Mục tiêu bài học

Trong dashboard Grafana, một panel **Time series** biểu diễn độ trễ của `checkout-api`. Trục Y ghi từ **0 đến 1.000 ms**, nhưng truy vấn Prometheus có lúc trả về **1.450 ms**. Nếu chọn giới hạn trục không phù hợp, điểm bất thường có thể bị cắt khỏi vùng vẽ, khiến người trực ca nhìn biểu đồ tưởng rằng độ trễ chưa vượt 1 giây.

Hai nhóm tùy chọn dễ nhầm là **giới hạn trục cứng (hard bounds)** và **giới hạn trục mềm (soft bounds)**. Chúng cùng ảnh hưởng đến phạm vi hiển thị trên trục Y, nhưng cách phản ứng khi dữ liệu vượt ngưỡng là khác nhau.

Bài thuộc chương **Biểu đồ thời gian** trong module thiết kế dashboard Grafana dùng để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sẽ áp dụng kiến thức khi thiết kế panels, dùng Explore, variables, transformations và liên kết tín hiệu để điều tra sự cố.

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **Min/Max cố định** và **Soft min/Soft max** khi Grafana tự tính miền giá trị trục Y.
2. Biết lúc nào nên cố định thang đo để so sánh, lúc nào nên giữ khả năng mở rộng khi xuất hiện giá trị bất thường.
3. Nhận diện **clipping**: điểm vẫn có trong kết quả truy vấn nhưng không được thể hiện đầy đủ trên biểu đồ.
4. Cấu hình trục cho error rate, latency, CPU, memory, throughput và các trường khác đơn vị; dùng **Field overrides** nếu cần.
5. Kiểm tra sự nhất quán giữa **raw data, Unit, Min/Max, Soft min/Soft max, thresholds và alert rules**.
6. Thực hành với một dashboard giả định, diễn giải đúng các trường hợp có điểm vượt miền hiển thị.

> **Nguyên tắc:** Cố định giới hạn trục là một quyết định **về cách nhìn dữ liệu**. Nó không thay đổi các mẫu mà Prometheus/Loki/SQL trả về và không có nghĩa là hệ thống đã loại bỏ giá trị vượt giới hạn.

---

## 1. Trục Y biểu diễn điều gì?

Trong một Time series panel, **trục X** thường là thời gian; **trục Y** diễn tả giá trị của đại lượng tại từng mốc: số request/giây, thời lượng (ms hoặc s), tỷ lệ lỗi (%), bộ nhớ (bytes) hay tốc độ mạng (B/s).

Để vẽ biểu đồ, Grafana cần xác định **miền giá trị hiển thị** của trục Y, ví dụ `[0,100]` hoặc `[0,150]`. Miền này khác với **miền giá trị thực được truy vấn**.

Giả sử có dữ liệu:

| Thời gian | p95 latency (ms) |
| --- | ---: |
| 10:00 | 220 |
| 10:01 | 340 |
| 10:02 | 510 |
| 10:03 | 1.450 |
| 10:04 | 430 |

Tập dữ liệu chứa cả **1.450 ms**. Nếu người thiết kế đặt trục Y cứng `0–1.000 ms` thì **điểm 10:03 có thể vượt khỏi vùng vẽ hoặc bị cắt ở biên trên**. Query vẫn có thể trả `1.450`. Nếu dùng miền mềm có `Soft max = 1.000`, Grafana có thể **mở rộng trục** để bao gồm điểm 1.450 ms.

### Sơ đồ hai cách nhìn cùng một tập dữ liệu

```mermaid
flowchart TB
  D["Dữ liệu trả về<br/>220, 340, 510, 1450, 430 ms"]
  D --> H["Trục cứng<br/>Min = 0, Max = 1000"]
  D --> S["Trục mềm<br/>Soft min = 0, Soft max = 1000"]
  H --> HC["Điểm 1450 vượt phạm vi hiển thị<br/>nguy cơ bị cắt (clipping)"]
  S --> SC["Trục tự nới khi dữ liệu vượt 1000<br/>điểm 1450 có thể được thể hiện đầy đủ"]
```

Hình trên minh họa nguyên tắc. Giới hạn được thể hiện cụ thể ra sao còn phụ thuộc phiên bản Grafana, visualization, việc có nhiều axes/fields và các tùy chọn khác; **không nên dựa vào pixel biên trục để xác nhận giá trị chính xác**.

## 2. Giới hạn trục cứng là gì?

**Hard min/hard max** là các giá trị mà người thiết kế chủ động ấn định làm **giới hạn dưới và/hoặc giới hạn trên** của miền hiển thị. Trong giao diện Time series Grafana, người dùng thường gặp các trường **Min** và **Max** thuộc **Standard options** (hoặc khu vực cấu hình field/axis tương ứng tùy phiên bản).

Ví dụ:

- `Min = 0`
- `Max = 100`
- Các điểm thực tế: `10, 35, 70, 120`.

Trục được đặt với miền **0–100**; điểm **120** nằm ngoài miền đó. Grafana có thể cắt phần đường/điểm vượt khỏi vùng vẽ. **Không thể kết luận “giá trị cao nhất chỉ bằng 100” từ hình ảnh này.**

### Ưu điểm của giới hạn cứng

- **So sánh nhất quán:** Hai panel CPU utilization ở hai môi trường cùng `0–100%` không thay đổi tỷ lệ trục theo từng thời điểm.
- **Diễn giải dễ hơn khi miền đo được định nghĩa rõ:** Một đại lượng thực sự bị ràng buộc từ 0 đến 100 có thể dùng cùng trục cho nhiều dashboard.
- **Tránh ảo giác do auto-scale:** Một biến động từ 1% lên 2% sẽ chiếm rất nhiều chiều cao nếu hệ tự thu trục về 1–2%, dù về mặt tuyệt đối nó nhỏ.
- **Đóng khung vùng quan tâm:** Khi cần nhấn mạnh dải vận hành cố định cho một panel chuyên biệt.

### Nhược điểm và rủi ro

- **Clipping:** Giá trị vượt min/max có thể bị ẩn một phần hoặc toàn bộ khỏi vùng vẽ.
- **Che bất thường thật:** Một spike `1450 ms` có thể trông như chạm trần `1000 ms` hoặc không thấy đỉnh.
- **Hiểu sai khi đổi query:** Ban đầu query trả ratio `0–1` nhưng sau đó nhân 100 thành percent `0–100`, trục cứng cũ `0–1` có thể làm panel gần như vô dụng.
- **Gây hiểu lầm khi có dữ liệu sai định nghĩa:** CPU utilization bất thường >100% có thể là lỗi instrumentation hoặc đại lượng đang đo theo nhiều cores; trục cứng 0–100 che mất thông tin cần điều tra.

**Điểm cốt lõi:** Giới hạn cứng là **quy tắc hiển thị**, không phải bộ lọc dữ liệu ở backend và không phải quy tắc alerting.

## 3. Giới hạn trục mềm là gì?

**Soft min/soft max** là các **mức mong muốn** khi Grafana chọn miền giá trị tự động. Chúng giúp có một khung hiển thị ổn định khi dữ liệu **nằm bên trong** các mức đó, đồng thời cho phép **mở rộng** khi dữ liệu vượt ra ngoài.

Ví dụ:

- `Soft min = 0`
- `Soft max = 100`
- Dữ liệu đợt đầu: `15, 35, 65` → trục có thể bao phủ dải gần `0–100`.
- Dữ liệu đợt sau: `15, 35, 125` → auto-scale có thể tăng trần để bao phủ **125**, thay vì tiếp tục khóa ở 100.

Giới hạn mềm **không có nghĩa** Grafana luôn giữ đúng mốc 0 và 100 trong mọi trường hợp; tùy thuật toán, biểu đồ có thể thêm padding, làm tròn vạch trục hoặc chịu ảnh hưởng của nhiều series trên cùng axis.

### Tại sao Soft min = 0 thường hữu ích?

Giả sử panel hiển thị tốc độ request luôn dương, từ `95` đến `105 requests/s`. Auto-scale quá sát có thể vẽ một dao động 10 requests/s thành chuyển động gần như phủ toàn chiều cao trục.

Đặt **Soft min = 0** khuyến khích biểu đồ cho thấy tỷ lệ biến động tương đối với mốc 0, giúp đọc quy mô rõ hơn. Nếu dữ liệu thực xuất hiện giá trị âm do phép tính delta hoặc metric bất thường, soft min vẫn có khả năng cho trục mở xuống để không che giá trị.

**Không dùng Soft min = 0 một cách máy móc** nếu mục tiêu là phát hiện biến động nhỏ quanh baseline hoặc phép đo âm/dương: giá trị nhiệt độ, delta latency hay sai lệch so với ngưỡng có thể cần thang khác.

### So sánh trực tiếp

| Thuộc tính | Giới hạn cứng: Min/Max | Giới hạn mềm: Soft min/Soft max |
| --- | --- | --- |
| Vai trò | Ấn định miền hiển thị | Gợi ý miền hiển thị cho autoscale |
| Khi dữ liệu nằm trong dải | Trục theo giới hạn đã đặt | Trục thường bao phủ dải mềm, có thể điều chỉnh |
| Khi dữ liệu vượt Max | Có nguy cơ **bị cắt khỏi vùng vẽ** | Trục có thể mở rộng để bao phủ giá trị mới |
| Khi dữ liệu thấp hơn Min | Có nguy cơ bị cắt phía dưới | Trục có thể mở rộng xuống dưới |
| Độ ổn định khi so sánh | Rất cao | Có thể thay đổi khi xuất hiện cực trị |
| Phát hiện spike ngoài dải | Cần kiểm tra bằng chỉ báo/bảng khác | Thường dễ thấy hơn |
| Trường hợp phù hợp | Thang cố định có mục đích rõ | Dashboard vận hành phải thể hiện bất thường |
| Rủi ro chính | Che dữ liệu ngoài dải | Spike quá lớn làm các giá trị bình thường bị nén |

Không có loại giới hạn nào luôn tốt nhất. Chọn theo **câu hỏi điều tra** và **đặc điểm đại lượng**.

---

## 4. Các trường hợp số cụ thể

### 4.1. Không có điểm vượt dải

Dữ liệu: `20, 40, 75`.

| Cấu hình | Trục có thể thấy | Ý nghĩa |
| --- | --- | --- |
| Auto không cấu hình | Trục co quanh dải dữ liệu, có padding | Nhấn mạnh khác biệt 20–75 |
| Hard Min=0, Max=100 | 0–100 cố định | Dễ so sánh với mọi phiên bản dashboard |
| Soft min=0, Soft max=100 | Thường có khung bao phủ khoảng 0–100 | Đọc quy mô tốt, vẫn có thể nới khi cần |

### 4.2. Có điểm vượt trần

Dữ liệu: `20, 40, 125`.

| Cấu hình | Hệ quả |
| --- | --- |
| Hard Max=100 | Điểm 125 **vượt miền Y**, dễ bị cắt |
| Soft max=100 | Autoscale có thể **mở đến ≥125** (thường thêm đệm) |
| Không đặt Max | Autoscale theo dữ liệu, thường cũng bao gồm 125 |

### 4.3. Có điểm âm

Dữ liệu: `-8, 12, 20` (giá trị delta/độ lệch là hợp lệ).

| Cấu hình | Hệ quả |
| --- | --- |
| Hard Min=0 | Giá trị -8 có thể bị cắt |
| Soft min=0 | Khi xuất hiện -8, trục có thể mở xuống dưới 0 |
| Không Min | Auto-scale quanh cả vùng âm/dương |

**Đừng gắn Min=0 cho mọi metric** nếu bản thân metric có thể âm. Ví dụ: độ lệch nhiệt độ so với baseline, tốc độ tăng/giảm signed, sai số dự báo hoặc chênh lệch giữa hai vùng.

### 4.4. Cực trị quá lớn

Dữ liệu: `20, 40, 1.000.000`.

Soft max giúp spike không bị cắt, nhưng autoscale tới 1.000.000 có thể ép hai giá trị 20 và 40 thành gần một đường ngang. Khi đó:

- Giữ một panel **toàn cảnh** cho thấy cực trị.
- Thêm một panel **zoom hoặc time-range hẹp** để nhìn hành vi bình thường, ghi rõ phạm vi.
- Cân nhắc **thang logarithmic** nếu dữ liệu luôn dương và câu hỏi phù hợp; log scale không diễn giải giống trục tuyến tính và cần xử lý zero/negative đúng.
- Thêm **Stat/Table** hiển thị giá trị cao nhất hoặc percentile, kèm đơn vị rõ ràng.
- Tránh chọn hard max tùy tiện chỉ để biểu đồ “đẹp”; nếu cần giới hạn có chủ đích, hãy ghi chú và cho người xem đường truy cập dữ liệu đầy đủ.

---

## 5. Thiết lập Min/Max và Soft min/Soft max trong Grafana

Giao diện cụ thể có thể đổi theo phiên bản Grafana, theme, quyền, loại visualization và tùy chọn fields. Quy trình phổ biến đối với **Time series**:

1. Vào dashboard, chọn panel Time series cần chỉnh và mở **Edit**.
2. Xác minh **data source, query, unit** và khoảng thời gian. Trước khi can thiệp trục, hãy biết liệu truy vấn trả về `0.85 s` hay `850 ms`.
3. Trong vùng **Standard options**, tìm **Min** và **Max** để áp dụng giới hạn cứng khi cần.
4. Trong vùng **Axis** hoặc tùy chọn trục tương ứng, tìm **Soft min** và **Soft max**; đặt các giới hạn gợi ý khi muốn trục tự nới nếu dữ liệu vượt ra ngoài.
5. Xem **preview** với khoảng thời gian có cả hoạt động bình thường và spike.
6. Nếu panel có nhiều fields với units/axes khác nhau, mở **Field overrides** và xác minh tùy chọn trục áp dụng cho đúng field/series.
7. Lưu panel, quay lại dashboard tại kích thước và time range thực tế; di chuột hoặc mở **Inspect → Data / Query inspector** để đối chiếu mẫu ngoài dải.

**Đừng đặt đồng thời hard và soft cho cùng một phía trục mà không có chủ đích.** Một hard max thường khiến mục đích “soft max nới theo dữ liệu” không đạt được. Hãy kiểm tra preview và dữ liệu thực tế khi trộn tùy chọn.

### Bảng cấu hình tham khảo

| Tình huống | Unit trong Grafana | Gợi ý giới hạn | Tại sao |
| --- | --- | --- | --- |
| HTTP request rate | requests/s | **Soft min=0**, Max để auto | Không có trần tự nhiên ổn định |
| HTTP error ratio `0–1` | Percent (0.0–1.0) | Soft min=0, Soft max tương ứng 1 nếu field giữ nguyên fraction | Ưu tiên nhìn thấy cả dữ liệu vượt kỳ vọng; kiểm tra unit thực tế |
| HTTP error rate `0–100` | Percent (0–100) | Soft min=0, Soft max=100 | Có dải kỳ vọng nhưng cho phép thấy metric sai/bất thường |
| CPU utilization chuẩn hóa | Percent (0–100) | Soft min=0, Soft max=100 | Nhìn cả trường hợp nguồn báo >100 để kiểm tra |
| CPU usage theo cores | CPU cores | Soft min=0; không hard max=100 | Giá trị 1.8 là 1.8 cores, không phải 1.8% |
| p95 latency | seconds hoặc milliseconds theo query | Soft min=0, để max auto; tùy chọn soft max theo SLO | Spike lớn cần thể hiện đầy đủ |
| Memory used | bytes (SI/IEC) | Soft min=0, max auto | Memory capacity phụ thuộc node/pod |
| Queue depth | items | Soft min=0, max auto | Backlog tăng bất thường không được che |
| Số lượng request lỗi | count hoặc requests/s | Soft min=0, max auto | Dữ liệu có thể tăng vọt |
| Delta/sai lệch so với baseline | Đơn vị của delta | Để Min/Max auto hoặc soft min/max bao phủ cả âm/dương | Không cắt mất phần âm |

Đây là **gợi ý thực hành**, không phải preset bắt buộc. Với một đại lượng vật lý bị chặn tuyệt đối, hard bounds có thể hữu ích. Tuy nhiên, khi nhiệm vụ là giám sát chất lượng dữ liệu hoặc tìm kiếm lỗi instrumentation, việc cho trục tự mở thường cung cấp thêm thông tin.

## 6. Trục cứng không phải bộ lọc hay phép đổi đơn vị

Trước khi sửa axis, cần biết vị trí của giới hạn trong luồng dữ liệu:

```mermaid
flowchart LR
    A["Exporter / ứng dụng"] --> B["Prometheus / Loki / SQL"]
    B --> C["Query<br/>kết quả có thể vượt 100"]
    C --> D["Data frames / transformations"]
    D --> E["Axis domain<br/>Min/Max hoặc Soft min/max"]
    E --> F["Vùng vẽ của Time series"]
    C -.-> G["Inspect / Explore<br/>xem raw values"]
```

Thay đổi **Min, Max, Soft min, Soft max** không phải là:

- **Lọc series** theo điều kiện PromQL/LogQL/SQL.
- **Giới hạn kết quả** từ data source.
- **Chuyển đổi giá trị** như nhân 100 để đổi fraction thành percent.
- **Xóa những điểm** có giá trị vượt ngưỡng trong storage.
- **Cấu hình alert rule** tại Prometheus, Loki hay Grafana Alerting.

Nếu muốn giới hạn dữ liệu trong query, một biểu thức như `clamp_max(metric, 100)` trong PromQL **thật sự biến đổi giá trị kết quả**. Khi đó panel không còn thấy magnitude thật của các điểm lớn hơn 100. Chỉ dùng nếu mục tiêu nghiệp vụ đòi hỏi và mô tả rõ ý nghĩa. Không dùng clamp để che spike khỏi dashboard điều tra.

### Ví dụ: error ratio và phép nhân 100

PromQL trả tỷ lệ lỗi **fraction từ 0 đến 1**:

```promql
sum(rate(http_requests_total{
  service="checkout-api",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout-api"
  }[5m])),
  1e-9
)
```

Giả định `0.08` có nghĩa **8%**.

Có hai cấu hình hợp lệ:

| Truy vấn | Giá trị raw | Unit | Soft max phù hợp với giá trị raw |
| --- | ---: | --- | ---: |
| Giữ fraction | 0.08 | Percent (0.0–1.0) | 1 |
| Nhân 100 trong PromQL | 8 | Percent (0–100) | 100 |

Nếu query đã nhân 100 nhưng hard Max=1, biểu đồ có nguy cơ **cắt gần toàn bộ dữ liệu**. Nếu người thiết kế thấy “trục vượt 100” thì cần xác định query là fraction hay percent, và liệu `status`/mẫu số có thống nhất không; không nên lập tức ép Max=100 mà bỏ qua vấn đề.

### Ví dụ: latency nguồn là giây

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

Đầu ra là **seconds**, vì classic histogram bucket `le` dùng seconds.

- Nếu query trả `1.45`, muốn đọc dưới dạng 1.450 ms có thể giữ **Unit = seconds** để Grafana định dạng phù hợp, và Soft max ví dụ `1` (tương ứng 1 giây).
- Nếu nhân toàn query với `1000` để trả **1450**, thì Unit là **milliseconds** và Soft max tương ứng `1000`.
- Không được dùng Max=1000 với raw `1.45 seconds` rồi nghĩ rằng đã đặt trần 1 giây: `1000` trong trường hợp đó là **1000 giây**.

**Min/Max nhận giá trị theo đơn vị của field sau query/transformation**, không tự suy ra “ms” từ tiêu đề panel.

---

## 7. Chọn trục theo câu hỏi vận hành

### 7.1. Khi ưu tiên so sánh các hệ thống

Giả sử có hai panels tỷ lệ CPU chuẩn hóa theo cùng một định nghĩa:

- Cluster A: 35–55%.
- Cluster B: 80–92%.

Nếu mỗi panel auto-scale sát dữ liệu, đường của A có thể trông biến động mạnh hơn B dù mức sử dụng tuyệt đối thấp hơn. Một thang chung **0–100%** sẽ giúp so sánh mức sử dụng dễ hơn.

Trong tình huống này có hai cách:

1. **Hard 0–100%** cho dashboard trình bày mức sử dụng chuẩn hóa, **nếu** giá trị ngoài dải được xử lý hoặc kiểm tra qua panel bổ trợ.
2. **Soft 0–100%** cho dashboard vận hành, để thấy giá trị bất thường khi nguồn hoặc query trả vượt 100%.

Nếu dùng hard bounds để bảo đảm so sánh, nên có **Stat về giá trị max**, table hoặc tín hiệu cảnh báo cho out-of-range, và mô tả rõ biểu đồ có giới hạn cố định. Nếu không, việc cắt giá trị ngoài dải có thể che lỗi pipeline.

### 7.2. Khi ưu tiên phát hiện sự cố

Độ trễ p95, queue depth, retry rate và error count thường có phân phối dài đuôi. **Hard max** có thể nguy hiểm vì phần người trực ca quan tâm nhất lại chính là spike vượt ngưỡng.

Cấu hình thường phù hợp hơn:

- **Soft min=0** nếu đại lượng không âm.
- **Soft max** gần dải vận hành hoặc SLO nếu cần khung ban đầu.
- Cho phép auto-scale nới trần khi có spike.
- Vẽ thêm **threshold** phản ánh SLO/giới hạn vận hành, nhưng phân biệt threshold với axis bound.
- Dùng **log/trace data links** để điều tra thời điểm peak.

Khi spike cực lớn làm các điểm khác bị nén, tạo panel phụ với time range hẹp hoặc phân bố percentiles; vẫn giữ góc nhìn cho thấy spike.

### 7.3. Khi trục phải thể hiện cả âm và dương

Dữ liệu delta latency giữa hai phiên bản có thể là **-50 ms** hoặc **+100 ms**. Hard min=0 sẽ che các thời điểm cải thiện dưới 0. Hãy cân nhắc auto-scale hoặc soft bounds hai phía, ví dụ soft min=-100, soft max=100, cùng đường tham chiếu `0`.

Không phải metric nào cũng được mặc định “thấp nhất bằng 0”: throughput thường không âm, nhưng **delta, rate of change của gauge, nhiệt độ hoặc sai số** có thể âm.

### 7.4. Nhiều series và nhiều axes

Một Time series panel có thể chứa **request rate (requests/s)** và **error ratio (%)**. Không nên cho cả hai cùng một trục Y không được giải thích; series lớn về magnitude sẽ áp đảo series nhỏ, và một hard max phù hợp với ratio có thể cắt request rate.

Các phương án:

- **Ưu tiên tách panel** nếu hai đại lượng khác đơn vị/câu hỏi.
- Nếu thật sự cần đặt chung, dùng **Field overrides** để gán đơn vị và **axis placement/scale** phù hợp từng field, kèm nhãn trục rõ.
- Kiểm tra hard/soft bounds được áp dụng cho **axis/field nào**; một override dựa trên tên series có thể hỏng sau khi query đổi alias.
- Ghi rõ liệu trục trái/phải có cùng baseline, linear/log scale và đơn vị hay không.

Trường hợp dùng **axis soft bounds** khi có nhiều series cùng axis: miền dữ liệu cần tính cho cả các series đang tham gia hiển thị. Một series có spike 10.000 có thể làm toàn bộ axis mở rộng, kể cả series khác nằm trong dải 0–100.

---

## 8. Những giới hạn hiển thị liên quan nhưng không phải hard/soft bounds

Khi chart không như kỳ vọng, cần phân biệt nhiều tùy chọn khác nhau:

| Tùy chọn | Tác động | Khác Min/Max như thế nào |
| --- | --- | --- |
| **Unit** | Định dạng đơn vị của giá trị | Không tự chuyển số 1.45 giây thành 1450 nếu chỉ gắn Unit = milliseconds |
| **Decimals** | Số chữ số thập phân khi hiển thị | Không đổi dữ liệu và không cắt trục |
| **Thresholds** | Đường/vùng màu cảnh báo giá trị vượt mốc | Không tự đặt cứng trục; có thể nằm ngoài miền hiển thị |
| **Scale distribution** | Linear/logarithmic và cách phân bổ vị trí | Đổi khoảng cách giữa các mốc, không đồng nghĩa Min/Max |
| **Center zero** nếu visualization hỗ trợ | Cân trục quanh 0 | Không thay thế kiểm tra miền âm/dương thực tế |
| **Fill opacity, line width, points** | Kiểu vẽ đường/điểm | Không thay raw query result |
| **Connect null values** | Cách nối qua khoảng không có điểm | Không tạo mẫu thực trong backend |
| **Stacking** | Cộng/chồng nhiều series để hiển thị | Có thể làm giá trị hiển thị tổng vượt dải từng series |
| **Transformations** | Lọc, giảm, nối, tính toán data frames | Có thể thay đổi giá trị được vẽ trước khi áp dụng trục |
| **Time range, step, Max data points** | Chọn mẫu và độ phân giải theo thời gian | Ảnh hưởng tập điểm được trả về/hiển thị, khác clip theo Y |
| **Data source retention** | Quyết định dữ liệu lịch sử còn tồn tại hay không | Không liên quan đến việc đặt soft/hard axis |

Lưu ý riêng **stacking**: nếu hai series mỗi series 70% nhưng cùng được stack thành tổng 140%, trục hard 0–100 có thể cắt phần trên. Ngay cả khi từng series hợp lệ, cách trình bày tổng cũng có thể vượt ngưỡng mong đợi.

---

## 9. Kiểm chứng clipping bằng Explore và Query inspector

Một lỗi rất phổ biến: người dùng xem trục Y tối đa 100 nên cho rằng query chỉ có giá trị tối đa 100. Có thể kiểm tra theo các bước:

1. **Khóa time range** ở khoảng có spike đã biết, ví dụ 10:00–10:15, và ghi lại variables/service/environment.
2. Mở **Inspect → Data** hoặc **Query inspector** cho panel; xem response/data frames theo phiên bản Grafana.
3. Tìm timestamp 10:03 và giá trị raw. Nếu raw là `1450` trong khi trục cứng Max=1000, dữ liệu **đã tới panel** nhưng nằm ngoài miền hiển thị.
4. Mở **Edit panel**, tạm bỏ hard Max hoặc thay bằng Soft max; xem điểm 1450 có xuất hiện đầy đủ không.
5. Kiểm tra **transformations và Field overrides**: có thể một bước Reduce/Filter/Calculation đã làm thay đổi kết quả trước khi axis áp dụng.
6. Nếu không tìm được điểm trong raw data, kiểm tra query/time range, các variables, scrape/step, time shift, retention và nguồn ở **Explore**; chưa đủ cơ sở quy lỗi cho axis.
7. Quay về dashboard ở kích thước panel thực tế để xác nhận; ghi rõ thay đổi và lý do vào description/commit provisioning khi phù hợp.

### Hai câu hỏi chẩn đoán

**Có raw data ngoài miền trục không?**

- **Có:** Khả năng cao vấn đề thuộc lựa chọn axis hoặc transformation/visualization. Sửa Min/Max/Soft min/Soft max, xem lại override và mục tiêu panel.
- **Không:** Axis không thể làm xuất hiện dữ liệu mà backend không trả về. Điều tra query, datasource, sampling, ingestion hoặc thời gian.

**Giá trị ngoài miền có hợp lệ không?**

- **Hợp lệ:** Ví dụ p95 tăng trên 1 giây, queue depth tăng; nên hiển thị rõ.
- **Có thể không hợp lệ:** Ví dụ ratio 120% do lỗi tính mẫu số; vẫn nên **phát hiện và điều tra** thay vì âm thầm cắt.

### Chú ý cách dùng tooltip

Tooltip có thể giúp đọc chính xác giá trị điểm còn được render, nhưng **đừng coi việc không hover được trên phần bị cắt là bằng chứng điểm không tồn tại**. Raw data/Query inspector là nơi ưu tiên kiểm tra giá trị thực; tooltip là một cách hỗ trợ.

---

## 10. Thresholds, alerting và nguy cơ “biểu đồ trông an toàn”

### 10.1. Đường threshold khác giới hạn trục

Giả sử độ trễ mục tiêu là **p95 < 500 ms**. Bạn đặt:

- **Threshold = 500 ms** để tô vùng hoặc đánh dấu khi vượt SLO.
- **Hard Max = 1000 ms** để khóa trục.
- Thực tế p95 có lúc **1450 ms**.

Đường threshold biểu thị **giới hạn chấp nhận được**, còn Hard Max quy định **khung biểu đồ**. Điểm 1450 có thể vượt khỏi vùng vẽ nhưng vẫn là sự cố nghiêm trọng. Không vì đường biểu diễn trông dừng lại ở 1000 mà kết luận “chưa vượt quá 1000”.

Với **Soft max=1000 ms**, điểm 1450 có thể được vẽ đầy đủ, giúp người xem hiểu mức độ vi phạm.

### 10.2. Alert rule hoạt động độc lập với axis

Một rule Grafana Alerting hoặc Prometheus alert rule thường đánh giá **biểu thức truy vấn và điều kiện ngưỡng**; đặt Max trên panel Time series **không có nghĩa** alert evaluator dùng số đã bị clip trên trục.

Ví dụ query PromQL trả **giây**:

```promql
histogram_quantile(
  0.95,
  sum by (le)(
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

Nếu SLO là 500 ms thì ngưỡng truy vấn là **0.5 giây**, không phải 500. Min/Max của chart không chuyển đổi đơn vị hoặc ngưỡng rule.

Khi chart và alert khác nhau:

1. So sánh **query/expressions** có thật sự giống nhau không.
2. Xem time range, window/step, evaluation interval.
3. Xác minh Unit, phép đổi seconds ↔ milliseconds.
4. Kiểm tra thresholds, hard/soft bounds và field overrides.
5. Xem rule alerting tại nơi được thực thi; không suy diễn chỉ từ giao diện panel.

### 10.3. Không dùng hard Max để che tín hiệu cảnh báo

Hard bounds có thể phù hợp cho các bảng điều khiển trình bày có mục tiêu so sánh cố định, nhưng một dashboard **incident response** cần ưu tiên nhìn thấy cực trị. Nếu bắt buộc hard bounds, nên kết hợp panel Stat/Top value hoặc một tín hiệu rõ ràng khi dữ liệu đã vượt phạm vi vẽ.

---

## 11. Thực hành: điều tra spike p95 bằng hai kiểu trục

### Dữ liệu bài tập

Giả định `checkout-api` gửi dữ liệu latency vào Prometheus dưới dạng classic histogram `http_request_duration_seconds_bucket`. Người học cần làm panel p95 để giám sát và điều tra sự cố.

PromQL:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
```

Đầu ra là **seconds**. Đặt **Unit = seconds**, và nếu muốn quan sát dưới ms, hãy biết Grafana có thể chọn format thời gian phù hợp. Nếu chủ động nhân `1000` trong query để có `milliseconds`, phải dùng cùng quy ước xuyên suốt panel.

Dữ liệu minh họa sau chuyển sang ms:

| Thời điểm | p95 (ms) |
| --- | ---: |
| 10:00 | 220 |
| 10:01 | 340 |
| 10:02 | 510 |
| 10:03 | 1.450 |
| 10:04 | 430 |
| 10:05 | 310 |

### Phần A — Trục cứng

1. Tạo panel **Time series** với query phía trên; xác nhận raw result là giây.
2. Cấu hình **Min = 0, Max = 1** nếu query đang trả giây (tương đương 0–1000 ms).
3. Mở khoảng 10:00–10:05 và kiểm tra vùng vẽ tại 10:03.
4. Mở **Inspect → Data** hoặc Query inspector, xác nhận giá trị tại 10:03 khoảng `1.45` giây nếu dataset thực có điểm minh họa.
5. Ghi nhận: điểm vượt hard Max; trong chart có thể bị cắt, dù raw data có giá trị lớn hơn.

### Phần B — Trục mềm

1. Gỡ hard Max khỏi panel; đặt **Soft min = 0, Soft max = 1** theo đơn vị giây.
2. Mở cùng time range và query.
3. Quan sát Grafana nới miền trục để bao phủ điểm `1.45` giây.
4. Kiểm tra ngưỡng SLO ví dụ `0.5` giây được hiển thị đúng vị trí.
5. Ghi nhận trade-off: spike thấy đầy đủ nhưng các điểm 220–510 ms bị nén lại so với khi zoom.

### Phần C — So sánh hai panel

Tạo hai panel cạnh nhau cùng query, cùng unit, cùng time range:

| Panel | Bounds | Câu hỏi | Cần ghi rõ |
| --- | --- | --- | --- |
| **Latency with fixed range** | Hard 0–1 s | So sánh quy mô trong phạm vi chuẩn | Giá trị >1 s có thể bị cắt, phải xem raw/Stat |
| **Latency with flexible range** | Soft 0–1 s | Điều tra mọi spike | Trục tự thay đổi khi có cực trị |

Với dashboard production, chọn panel theo người sử dụng. Nếu người xem là on-call cần phát hiện spike không giới hạn, **soft bounds hoặc auto-scale** thường giúp ích hơn. Nếu người xem đang so sánh nhiều cụm theo một thang cố định, hard bounds có thể phù hợp khi đã **thông báo rõ phần ngoài dải**.

### Phần D — Liên kết logs/traces

Nếu điểm 10:03 tăng lên 1,45 giây:

1. Dùng data link hoặc Explore chọn thời gian quanh 10:03 và `service=checkout-api`.
2. Truy vấn Loki để tìm `timeout`, `retry`, `connection pool` hoặc lỗi tương ứng.
3. Nếu có trace ID hoặc exemplars, mở Tempo để xem span chậm.
4. Không kết luận nguyên nhân chỉ vì chart chạm trần cứng; cần bằng chứng logs/traces, trạng thái dependency và thời điểm triển khai.
5. Lưu panel/axis options qua dashboard provisioning khi tổ chức dùng Git/IaC; ghi rõ đơn vị, mục đích và các rủi ro cắt dữ liệu.

---

## 12. Những lỗi thường gặp khi cấu hình trục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Đường biểu đồ nằm sát trần và mất đỉnh | Hard Max nhỏ hơn giá trị thực | Xem raw data; bỏ Max hoặc đổi sang Soft max |
| Biểu đồ bị cắt phía dưới khi có giá trị âm | Hard Min = 0 | Xem lại định nghĩa metric; để auto/soft min phù hợp |
| Biểu đồ bỗng “phẳng” sau spike | Auto-scale bị cực trị chi phối | Giữ panel overview, thêm panel zoom/bảng max |
| Chọn Soft max=100 nhưng trục vượt 100 | Có dữ liệu thực >100 hoặc nhiều series cùng axis | Đây có thể là hành vi đúng; kiểm tra giá trị raw |
| Chart hiển thị “0–1” thay vì “0–100%” | Query dùng fraction 0–1, Unit/axis không đồng bộ | Chọn Percent (0.0–1.0) và bounds theo raw fraction |
| CPU vượt 100 dù đã đặt Soft max=100 | Query đo CPU cores, multiple cores hoặc dữ liệu sai | Xem unit/query; đừng tự gán phần trăm |
| Threshold 500 “không thấy” | Trục đang 0–1 giây hoặc 0–100 ms | Thống nhất ngưỡng và unit; kiểm tra raw query |
| Một series vẫn bị cắt dù chỉnh soft bounds | Hard override còn áp dụng hoặc trục khác | Xem Standard options, overrides và axis placement |
| Panel dashboard khác panel Edit | Width, time range, variables hoặc Min/Max overrides khác | Kiểm tra preview và dashboard thật, mở Query inspector |
| No data dù đã bỏ Max | Backend/query không trả frame, label/time range sai | Kiểm tra datasource/Explore; axis không tạo dữ liệu |

---

## 13. Checklist thiết kế trục Y cho Time series

Trước khi công bố một dashboard Grafana:

- [ ] Biết **đại lượng, metric type và đơn vị raw** của từng series.
- [ ] Đã xác định câu hỏi: so sánh theo thang cố định hay phát hiện cực trị?
- [ ] Biết **Min/Max (hard)** sẽ giới hạn miền hiển thị và có thể làm clipping.
- [ ] Biết **Soft min/Soft max** là giới hạn gợi ý, cho phép auto-scale vượt dải.
- [ ] Đã xem thử dữ liệu có cả baseline và spike vượt ngưỡng.
- [ ] Không dùng Hard Min=0 cho đại lượng có thể âm nếu cần quan sát phần âm.
- [ ] Không dùng Hard Max=100 cho metric chỉ vì tên “CPU” hoặc “percent” khi chưa rõ phép chuẩn hóa.
- [ ] Unit và bounds dùng **cùng đơn vị số trả về sau query/transformation**.
- [ ] Thresholds và alert rules được so theo đúng unit, kiểm tra độc lập.
- [ ] Nếu nhiều fields/axes, đã kiểm tra override thực sự áp dụng đúng series.
- [ ] Không nhầm clipping với sampling, retention, No data hoặc transform xóa điểm.
- [ ] Có đường kiểm tra **raw data / Query inspector / Explore** và ghi chú khi trục bị giới hạn.
- [ ] Dashboard description/provisioning giải thích lựa chọn trục cho người tiếp nhận.

## 14. Câu hỏi tự kiểm tra

**Câu 1 — Hiểu cơ chế.** Dữ liệu `20, 50, 130`. Nếu đặt Hard Max=100, số 130 có biến mất khỏi kết quả query không? Nếu đặt Soft max=100, Grafana có thể làm gì?

**Câu 2 — Quy tắc hiển thị.** Panel Error rate trả về `0.08` theo fraction 0–1. Người thiết kế đặt Unit **Percent (0–100)** và Soft max=100. Tại sao người xem có thể hiểu sai tỷ lệ lỗi?

**Câu 3 — Phát hiện spike.** p95 latency có các điểm 300, 420, 1450 ms. Một panel Hard 0–1000 ms, một panel Soft 0–1000 ms. Panel nào thường giúp xem đầy đủ spike 1450 ms hơn?

**Câu 4 — So sánh hai clusters.** Cluster A có CPU 45–55%, cluster B có CPU 80–90%, metrics đều là percent 0–100. Khi cần so sánh mức sử dụng tuyệt đối, nên tránh điều gì trong cách đặt axis? Có thể dùng bounds nào?

**Câu 5 — CPU cores.** PromQL `rate(process_cpu_seconds_total[5m])` trả `1.6`. Người học nhận định “CPU chỉ 1,6%, nên đặt Max=100”. Nhận định có gì sai?

**Câu 6 — Âm/dương.** Một panel đo delta latency có `-30`, `+20` và `+50 ms`. Điều gì có thể xảy ra khi Hard Min=0? Soft min=0 khác thế nào?

**Câu 7 — Alerting.** Query latency trả `1.45` giây nhưng trục Hard Max=1. Rule cảnh báo p95 > 0.5 giây có còn có thể kích hoạt không? Vì sao?

**Câu 8 — Phân biệt lỗi.** Panel trống sau khi đặt Max=100. Query inspector cũng cho thấy response không có rows/series. Có đủ chứng cứ nói Max=100 làm query rỗng không?

### Đáp án tham khảo

1. **Không.** Hard Max chủ yếu ảnh hưởng vùng vẽ, nên giá trị 130 vẫn có thể nằm trong raw response. Soft max có thể cho trục mở rộng để hiển thị điểm >100.
2. `0.08` là **8%** nếu nguồn trả fraction; Unit Percent (0–100) có thể khiến người xem thấy khoảng **0,08%**, sai 100 lần. Hãy dùng Percent (0.0–1.0) và bounds theo fraction, hoặc nhân 100 trong query rồi dùng Percent (0–100).
3. **Soft 0–1000 ms** thường phù hợp hơn để thấy trọn spike; Hard Max=1000 có thể cắt phần vượt.
4. Tránh để mỗi panel auto-scale quá sát dữ liệu khiến hai mức sử dụng khó so sánh. Có thể dùng cùng thang **0–100%**; lựa chọn hard hay soft tùy nhu cầu ưu tiên so sánh hay nhìn thấy giá trị ngoài dải.
5. Kết quả `1.6` là khoảng **1,6 CPU cores** tiêu thụ trung bình, không phải 1,6%. Muốn % capacity cần mẫu số/quota/core count đúng, và bounds phải theo đơn vị thực của query.
6. Hard Min=0 có thể cắt phần `-30 ms`. Soft min=0 cho phép trục mở xuống khi dữ liệu âm xuất hiện.
7. **Có.** Alert rule đánh giá query/ngưỡng riêng; hard axis trên panel không ép giá trị query thành 1 giây. Cần kiểm tra rule expression và evaluation logic thực.
8. **Chưa.** Trục không tạo hoặc xóa raw series. Phải kiểm tra data source, query/time range, labels, permission, ingestion và response; nếu raw response rỗng thì lỗi không chỉ đơn thuần là clipping.

---

## 15. Ghi nhớ và tài liệu đọc thêm

**Hard Min/Max cố định miền trục; Soft min/Soft max chỉ gợi ý miền trục và cho phép nới khi dữ liệu vượt phạm vi.** Khi mục tiêu là quan sát biến động nguy hiểm, đừng để giới hạn cứng che mất spike. Khi mục tiêu là so sánh nhiều panel theo cùng chuẩn, giới hạn cứng có thể có ích nhưng phải diễn giải rõ ràng.

Để dùng đúng, hãy luôn kết nối **query trả số gì → đơn vị nào → transformation nào → trục đang vẽ miền gì → threshold/alert nào**. Dùng Query inspector/Explore để xác minh raw values trước khi kết luận dashboard phản ánh đầy đủ sự cố. Khi cần, liên kết sự kiện bất thường sang logs Loki và traces Tempo để có thêm bằng chứng.

Tài liệu chính thức để tra cứu theo phiên bản Grafana:

- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Data sources](https://grafana.com/docs/grafana/latest/datasources/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
