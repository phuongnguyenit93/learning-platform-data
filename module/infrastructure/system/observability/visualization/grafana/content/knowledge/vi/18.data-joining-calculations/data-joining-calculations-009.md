# Căn chỉnh thời điểm và đơn vị trước khi thực hiện phép tính

Một panel Grafana báo **HTTP 5xx ratio = 8%** trong khi một panel khác báo **5xx/s = 4** và **requests/s = 100**. Nếu cả ba con số nói về cùng dịch vụ, cùng thời gian và cùng tập sự kiện, tỷ lệ phải là 4/100 = **4%**, không phải 8%. Nhưng nguyên nhân không nhất thiết là lỗi phép chia: panel thứ nhất có thể dùng cửa sổ 1 phút, panel thứ hai dùng 5 phút; một query có thể lọc production còn query kia lọc staging; hoặc giá trị 0,08 đang được định dạng như phần trăm trên thang 0–100 thay vì 0–1.

Trong các phép ghép và tính toán dữ liệu quan sát, **đúng số học chưa đủ**. Các đại lượng phải tương thích về **thời điểm, cửa sổ, phạm vi thực thể, đơn vị và ý nghĩa thống kê** trước khi cộng, trừ, nhân, chia hay so sánh ngưỡng.

Bài học thuộc chương **Ghép và tính toán** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Nội dung ở đây tập trung vào việc **căn chỉnh thời gian và chuẩn hóa đơn vị trước phép tính**, cả khi tính ngay tại nguồn lẫn khi kết hợp các data frames trong Grafana.

Sau bài học, bạn có thể:

- Phân biệt **event time, ingest time, scrape time, evaluation timestamp, dashboard range, query step, calculation window và bucket boundary**.
- Căn chỉnh các chuỗi theo **đúng timestamp và cùng bộ khóa** thay vì ghép nhầm hai mẫu chỉ vì tên service giống nhau.
- Nhận biết khi nào cần query chung tại nguồn, resample/bucket có chủ đích hoặc tránh phép ghép trực tiếp.
- Phân biệt **count**, **counter**, **rate/giây**, **duration giây–mili giây–nano giây**, **bytes–bits** và tỷ lệ **0–1 / 0–100**.
- Kiểm tra ý nghĩa của `rate`, `increase`, `count_over_time`, `histogram_quantile` và các phép toán thống kê khi thay đổi thời gian.
- Giữ rõ khác biệt giữa **số 0 hợp lệ, null, No data, dữ liệu trễ, NaN và mẫu cũ**.
- Xây một pipeline tính tỷ lệ lỗi/độ trễ có kiểm chứng, gắn data links tới Loki/Tempo đúng khoảng thời gian và ghi nhận sai số/giới hạn.

## 1. Điều kiện trước một phép tính là gì?

Mọi giá trị telemetry cần một “hợp đồng đo” gồm ít nhất:

| Thành phần | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Đại lượng** | Số này đo gì? | Tổng requests, requests/s, p95 latency |
| **Đơn vị vật lý** | Giây, milliseconds, bytes, requests hay %? | `0.8 seconds`, `800 ms` |
| **Thang giá trị** | 0–1, 0–100 hay số tuyệt đối? | `0.04` tỷ lệ = 4% |
| **Thực thể/grain** | Một service, một pod, một route hay một request? | `prod/checkout` |
| **Nhóm labels/khóa** | Các chiều lọc có đồng nhất không? | environment + service + region |
| **Mốc thời gian** | Giá trị đại diện cho thời điểm nào? | 10:05:00 UTC |
| **Cửa sổ tính** | Đã tổng hợp từ bao lâu? | `rate(counter[5m])` |
| **Nguồn và độ mới** | Từ datasource nào, ingest/scrape có trễ không? | Prometheus scrape mỗi 30 s |
| **Độ bao phủ** | Toàn bộ hay lấy mẫu? | Traces sampled 10% |

Hai số chỉ nên được ghép hoặc tính cùng nhau khi các chiều cần thiết trong bảng này đã được xác minh. **Grafana không tự suy diễn những điều kiện đó từ Unit, màu hoặc tên panel.**

### 1.1. Một hình dung tổng thể

```mermaid
flowchart TD
    A["Prometheus metrics"] --> D["Xác minh timestamps + labels + units"]
    B["Loki log events"] --> D
    C["Tempo traces/spans"] --> D
    D --> E{"Cùng grain và time semantics?"}
    E -->|Không| F["Chuẩn hóa ở nguồn / bucket / resample / drilldown"]
    E -->|Có| G["Chọn key theo service + Time/ID"]
    F --> G
    G --> H["Kiểm tra số mẫu, null, units, scale"]
    H --> I["Phép tính: rate/ratio/delta/latency"]
    I --> J["Units, thresholds, labels và dashboard"]
```

Ví dụ hai fields đều đặt tên “Latency” nhưng một field có duration `0.9` **giây**, field kia có duration `900` **milliseconds**. Nếu lấy `0.9 / 900` mà không đổi đơn vị, kết quả `0.001` là tỷ số sai về diễn giải so sánh; về thực tế hai duration bằng nhau.

### 1.2. Cùng timestamp chưa chắc cùng ngữ nghĩa

Một điểm ở 10:05 có thể là:

- `rate(...[5m])`: ước lượng tốc độ trong cửa sổ các mẫu gần trước 10:05.
- `increase(...[1h])`: lượng tăng counter trong khoảng khoảng một giờ trước mốc đánh giá.
- `histogram_quantile(0.95, rate(bucket[5m]))`: p95 ước lượng từ phân bố trong cửa sổ khoảng 5 phút.
- Một log line có event time tại 10:05 nhưng được ingest lúc 10:06.
- Một trace bắt đầu 10:05, kết thúc sau đó và chỉ được ghi sau sampling.

Join những giá trị cùng nhãn `Time=10:05` **không chuyển chúng thành cùng phép đo**. Phải giữ cả thông tin **cửa sổ và đơn vị**.

## 2. Bảy khái niệm thời gian cần tách riêng

### 2.1. Dashboard time range (From–To)

Khoảng trên time picker, ví dụ **10:00–10:30 UTC**, là vùng người trực muốn xem. Query range thường đánh giá nhiều điểm trong khoảng này. Nếu dùng relative range như “Last 30 minutes”, mở lại sau một giờ sẽ cho vùng khác; khi chia sẻ sự cố đã qua, nên giữ **From–To tuyệt đối cùng timezone**.

### 2.2. Evaluation timestamp

Là mốc mà biểu thức được đánh giá, ví dụ 10:05:00 UTC. Với Prometheus range query, mỗi điểm có mốc đánh giá tương ứng. `rate(counter[5m])` tại 10:05 dùng những samples phù hợp trong khoảng nhìn lùi trước mốc đó; giá trị kết quả được gắn vào **mốc đánh giá**, không nói rằng mọi request xảy ra chính xác tại giây 10:05:00.

### 2.3. Query step / resolution

**Step** là khoảng cách giữa hai lần đánh giá trong range query, ví dụ 15 s hoặc 1 min. Nó chịu ảnh hưởng của dashboard time range, panel width, Max data points, Min interval/Min step và cấu hình datasource. Khi thay step, Grafana có thể trả nhiều hoặc ít điểm hơn; **step không tự là độ dài cửa sổ rate**.

### 2.4. Scrape interval

Prometheus scrape một target định kỳ, ví dụ **30 s**. Counter rate cần đủ samples để ước lượng tăng theo thời gian. Nếu dùng cửa sổ quá ngắn so với scrape cadence hoặc có missed scrapes, `rate` có thể không đủ mẫu hoặc biến động mạnh.

### 2.5. Calculation window

Là phạm vi lịch sử để tính một số liệu, như `[5m]` trong `rate` hoặc `count_over_time`. Nó **không nhất thiết bằng** dashboard range hoặc step. Ví dụ dashboard xem 24 giờ nhưng phép rate vẫn tính theo mỗi cửa sổ 5 phút tại từng timestamp.

### 2.6. Time bucket

Là khoảng gom sự kiện trong SQL, Loki hoặc nguồn tổng hợp, ví dụ mỗi phút 10:00:00–10:00:59.999... . Hai nguồn có thể định nghĩa khác nhau về **ranh giới bucket**, timezone hoặc “gán timestamp ở đầu/cuối bucket”. Muốn join theo bucket time, phải thống nhất cách định nghĩa.

### 2.7. Event, scrape và ingest times

| Loại thời gian | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện xảy ra hoặc được ứng dụng gắn dấu | Log timeout tại 10:05:02 |
| **Scrape/collection time** | Thời điểm collector đọc metric | Prometheus thu counter tại 10:05:30 |
| **Ingest time** | Khi dữ liệu tới/backend chấp nhận dữ liệu | Loki nhận log lúc 10:06:15 |
| **Evaluation time** | Khi query tính kết quả | PromQL được đánh giá tại 10:07:00 |
| **Display time** | Trục/thời gian GUI trình bày | Dashboard hiển thị theo timezone người dùng |

Nếu log đến trễ, query vào cửa sổ cũ có thể thay đổi sau khi ingest hoàn tất. Đây không tự là “Grafana tính sai”; trước hết phải xác định **query đang dùng event timestamp hay ingest time** và giới hạn của pipeline.

## 3. Ví dụ cụ thể: tại sao ghép chỉ theo Time có thể sai?

Giả sử Query A đo tốc độ request và Query B đo tốc độ 5xx cho các services:

**Query A**

| Time UTC | service | requests/s |
| --- | --- | ---: |
| 10:05:00 | checkout | 120 |
| 10:05:00 | inventory | 80 |
| 10:06:00 | checkout | 100 |
| 10:06:00 | inventory | 90 |

**Query B**

| Time UTC | service | errors/s |
| --- | --- | ---: |
| 10:05:00 | checkout | 6 |
| 10:05:00 | inventory | 2 |
| 10:06:00 | checkout | 3 |
| 10:06:00 | inventory | 9 |

Khóa đúng của mỗi điểm là **`(service, Time)`** trong phạm vi environment/cluster đã được cố định. Nếu Join chỉ theo `Time`, mỗi timestamp có hai hàng ở A và hai hàng ở B; một join quan hệ nhiều–nhiều có thể tạo **2 × 2 = 4 cặp** cho từng mốc, trộn cả checkout–inventory.

| Mốc | service | requests/s | errors/s | Tỷ lệ đúng |
| --- | --- | ---: | ---: | ---: |
| 10:05 | checkout | 120 | 6 | 5% |
| 10:05 | inventory | 80 | 2 | 2,5% |
| 10:06 | checkout | 100 | 3 | 3% |
| 10:06 | inventory | 90 | 9 | 10% |

Vì vậy, “căn đúng Time” là **điều kiện cần nhưng chưa đủ**. Với nhiều series, còn phải đảm bảo **đồng nhất nhãn/khóa thực thể** ở hai phía. Với một bảng hiện tại (một giá trị/service), có thể dùng **Instant queries**, rồi Join theo service sau khi đã cố định phạm vi và thời điểm đánh giá.

## 4. Lệch timestamp: cùng dịch vụ vẫn không ghép được

Giả sử cả hai query đều đo checkout nhưng mốc đánh giá khác nhau.

| Query A — requests/s | Giá trị | Query B — errors/s | Giá trị |
| --- | ---: | --- | ---: |
| 10:00:00 | 100 | 10:00:30 | 5 |
| 10:01:00 | 120 | 10:01:30 | 6 |
| 10:02:00 | 80 | 10:02:30 | 2 |

Nếu Join theo **Time bằng nhau chính xác**, không có cặp mốc nào khớp. Nếu đổi sang Join theo `service` nhưng giữ toàn bộ timestamps, mỗi phía có nhiều hàng cùng service; kết quả có thể bị nhân hàng hoặc ghép điểm của những mốc khác nhau.

### 4.1. Những lựa chọn xử lý

| Cách làm | Khi phù hợp | Rủi ro cần nêu |
| --- | --- | --- |
| Tính A/B chung trong **PromQL** | Hai counter trong cùng Prometheus, cùng evaluation time | Vector matching theo labels phải đúng |
| Cấu hình cùng query range/step | Hai query cùng nguồn và cùng dạng đánh giá | Vẫn có thể thiếu sample ở một series |
| Gom **cùng time bucket** tại nguồn | Logs/SQL events cần kết hợp theo phút | Bucket origin/timezone và chính sách late data |
| **Resample** với chức năng hỗ trợ | Hai series có timestamps khác cần cùng grid | Fill/upsampling có thể tạo giá trị nội suy không thực |
| **Instant** và ghép theo ID/labels | Table trạng thái tại một mốc | Phải kiểm tra freshness của từng metric |
| Không ghép, dùng hai panels và link | Không có cách căn thời gian tin cậy | Không kết luận tỷ lệ từ hai giá trị độc lập |

**Không có một phép “dịch 30 giây” mặc định đúng cho mọi dữ liệu.** Muốn dịch timestamp hoặc nội suy, phải biết sự kiện được ghi ở đầu hay cuối interval, mức trễ và ý nghĩa thống kê. Đặc biệt, đổi nhãn thời gian của một điểm không thể thay thế phép gom dữ liệu vào cửa sổ đúng.

### 4.2. Resampling không tạo telemetry gốc

Một hệ thống có thể dùng **Grafana server-side Expressions Resample** để đưa các chuỗi về những mốc chung khi tính Math/Reduce/Resample được hỗ trợ. Các lựa chọn fill như giữ giá trị gần nhất hoặc nội suy (khi có) có thể hữu ích để so sánh, nhưng:

- Giá trị nội suy **không phải sample nguồn thực tế**.
- Giữ giá trị cũ có thể che mất đoạn collector ngừng hoạt động.
- Nội suy rate qua outage có thể tạo cảm giác traffic liên tục dù không quan sát được.
- Một counter phải được xử lý bằng phép tính hiểu reset/nhịp counter; không lấy nội suy số counter thô làm rate mà không kiểm chứng.

Đối với tỷ lệ lỗi quan trọng, nếu có thể, tính ngay ở **cùng data source/evaluation time** sẽ ít rủi ro căn ghép hơn hai queries độc lập có timestamps khác.

### 4.3. Độ mới của giá trị còn quan trọng hơn timestamp hiển thị

Một Stat dùng **Last not null** có thể chọn sample 10:00 khi time picker đang xem đến 10:15. Tại 10:15, đó là **giá trị cuối có trong vùng**, không nhất thiết là giá trị hiện tại. Đặt bên cạnh một Stat còn sample tại 10:15 rồi lấy hiệu có thể làm người trực hiểu nhầm.

Kiểm tra tuổi sample cuối, trạng thái scrape và freshness trước khi so. Một biến thời gian dashboard hoặc format No value không sửa được việc nguồn đã ngừng ghi dữ liệu.

## 5. Chuẩn hóa đơn vị trước mọi phép toán

Cùng timestamp và service nhưng khác đơn vị thì phép tính vẫn có thể sai. Trong dashboard, cần phân biệt **đơn vị thực ở output query** với **Unit/Decimals chỉ dùng để hiển thị**.

### 5.1. Bảng đối chiếu đơn vị thường gặp

| Giá trị gốc | Đại lượng | Cách quy đổi đúng | Lỗi hay gặp |
| --- | --- | --- | --- |
| `1.2 s` | Duration | `1.2 × 1000 = 1200 ms` | Hiểu 1.2 là milliseconds |
| `750 ms` | Duration | `750 / 1000 = 0.75 s` | So trực tiếp với 1-second threshold mà quên chia |
| `250000000 ns` | Duration | `250000000 / 10^9 = 0.25 s` | Dùng 10^6 khi đổi ns → s |
| `4 req/s` | Rate | Khoảng 5 phút có thể suy ước khoảng 1200 requests **nếu rate trung bình đúng** | Đồng nhất 4 req/s với 4 requests |
| `600 requests / 5m` | Count trong cửa sổ | `600 / 300 = 2 req/s` nếu phép đếm và window thực phù hợp | Chia 600 cho 5 thay vì 300 giây |
| `0.075` | Tỷ lệ 0–1 | `0.075 × 100 = 7.5%` | Hiển thị 0.075% |
| `7.5` | Percent 0–100 | `7.5 / 100 = 0.075` | Coi là 750% khi dùng unit tỷ lệ 0–1 |
| `1024 bytes` | Dung lượng | `1024 × 8 = 8192 bits` | So bytes/s với bits/s trực tiếp |
| `8 MiB` | Dung lượng nhị phân | `8 × 2^20 bytes` | Nhầm MiB với MB (`10^6` bytes) |
| `1,000,000 µs` | Duration | `1,000,000 / 10^6 = 1 s` | Hiểu microseconds là milliseconds |

Các số ở bảng phục vụ luyện tập đơn vị. Trong dữ liệu thực, không suy ra đơn vị từ độ lớn của con số: cần xem **metric name, tài liệu instrumentation, field metadata và query gốc**.

### 5.2. Dimensional analysis: phép toán có ý nghĩa nào?

Một số quy tắc hữu ích:

\[
\frac{\text{errors}/\text{s}}{\text{requests}/\text{s}}
=\frac{\text{errors}}{\text{requests}}
\quad\text{(tỷ lệ, nếu cùng tập sự kiện)}.
\]

\[
\frac{\text{requests}}{\text{s}}\times\text{s}
=\text{requests}
\quad\text{(khi rate đại diện phù hợp cho khoảng)}.
\]

\[
\frac{\text{bytes}}{\text{s}}\times 8
=\frac{\text{bits}}{\text{s}}.
\]

Trong khi đó:

- **p95 milliseconds + requests/s** là phép cộng không có ý nghĩa vận hành thông thường.
- **Lấy trung bình p95 trên các services** không tạo p95 toàn hệ thống.
- **Error ratio tại phút 1 + error ratio tại phút 2** không tự là tỷ lệ trên cả hai phút.
- **Tổng requests/s của các edges** trong service graph không bằng ingress requests/s nếu một yêu cầu có thể sinh nhiều downstream calls.

Thử phép **kiểm tra đơn vị** trước khi thực hiện calculation sẽ bắt được nhiều lỗi mà đồ thị không thể phát hiện.

### 5.3. Unit trong Grafana thường là cách trình bày

Field Standard options có các định dạng như **seconds, milliseconds, bytes, bits, Percent (0.0–1.0), Percent (0–100)**. Chúng giúp render/định dạng giá trị theo quy tắc của loại đơn vị, nhưng không nên dùng việc đổi nhãn Unit để sửa một công thức sai tại nguồn.

Ví dụ:

```text
Query trả 0.08 (ratio 0–1)
→ Chọn Percent (0.0–1.0) để hiển thị 8%
→ Với Gauge ratio: Min = 0, Max = 1
→ Threshold lỗi 5% trên raw scale là 0.05

Query trả 8 (đã nhân 100)
→ Chọn Percent (0–100) để hiển thị 8%
→ Với Gauge percent: Min = 0, Max = 100
→ Threshold lỗi 5% trên raw scale là 5
```

**Không chỉ đổi Unit rồi giữ nguyên Min/Max và thresholds** khi giá trị thực của field đã được nhân/chia. Tùy phiên bản, những unit định dạng có thể được chuyển để hiển thị theo cách chuyên biệt; quan trọng là luôn đối chiếu *giá trị thô trong Inspect Data* với *số được render*, không xem chữ `%` là phép tính.

## 6. Prometheus: căn time bằng cùng query và cùng evaluation

Khi cả tử số lẫn mẫu số ở cùng Prometheus, tính tại nguồn bằng PromQL thường giúp bảo đảm **một bộ mốc evaluation**. Tuy nhiên, vector matching và labels vẫn phải đúng.

Giả sử counter `http_requests_total{environment,service,status}` thực sự tồn tại ở môi trường lab.

### 6.1. Tỷ lệ lỗi tính trong một PromQL expression

```promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
on (environment, service)
sum by (environment, service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

Hai vế được đánh giá tại cùng các mốc của biểu thức, với cùng macro cửa sổ `$__rate_interval`; `on(environment,service)` match đúng nhóm. Kết quả là tỷ lệ **0–1** nếu có cả hai phía và mẫu số dương.

**Các trường hợp cần giữ nguyên sự khác biệt:**

- Một service **không có series 5xx** có thể không tạo output ratio khi vector không match, **không tự là 0**.
- Requests/s = 0 làm tỷ lệ `0/0` không xác định nếu tử cũng bằng 0.
- Counter có nhãn lỗi khác, chẳng hạn `code` thay vì `status`, cần sửa selector theo metric thực tế.
- Nếu một query lọc `route`, query kia không lọc tương đương, phép chia sai tập sự kiện.
- Nếu truy vấn được thực hiện sau một thay đổi sampling/instrumentation, định nghĩa tử/mẫu cần được kiểm tra lại.

### 6.2. Cùng mốc query không sửa được nhãn sai

Một biểu thức với vế A còn `instance` mà vế B chỉ có `service` có thể không match, hoặc cần quy tắc vector matching khác. Cách đáng tin cho tỷ lệ cấp service là tổng hợp về **cùng grain**:

```promql
sum by (service) (
  rate(http_requests_total{environment="lab",status=~"5.."}[5m])
)
/
on (service)
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
```

Vì môi trường đã được cố định ở cả hai vế nên `on(service)` hợp lý trong ví dụ; nếu muốn cùng lúc so lab/prod, phải giữ `environment` trong cả hai `sum by` và match trên cả hai nhãn.

Không thêm `group_left`/`group_right` chỉ để vượt qua lỗi cardinality mà chưa xác định một–một hay một–nhiều: sửa **grain và khóa** trước.

### 6.3. `rate` và `increase`: rate/second không phải số sự kiện

Giả sử cùng counter `http_requests_total`:

```promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
```

trả `requests/giây`, còn:

```promql
sum by (service) (
  increase(http_requests_total{environment="lab"}[5m])
)
```

trả lượng tăng counter **ước lượng trong khoảng 5 phút**. `rate` và `increase` có quan hệ gần nhau trong PromQL khi dùng cùng window, nhưng có thể có extrapolation theo sample interval, reset counter và thiếu mẫu; không nên lấy số rounded từ Gauge rate × 300 để thay phép tăng counter đã tính ở nguồn cho mọi tình huống.

Đặc biệt:

| Câu hỏi | Query/đơn vị thường phù hợp |
| --- | --- |
| Tốc độ HTTP hiện nay bao nhiêu? | `rate(counter[5m])` → requests/s |
| Trong 30 phút có khoảng bao nhiêu requests? | `increase(counter[30m])` → requests trong window |
| Tỷ lệ lỗi cho cả một khoảng? | `increase(errors[range]) / increase(total[range])` với semantics nhất quán |
| Tỷ lệ lỗi tại mỗi mốc trên Time series? | `rate(errors[window]) / rate(total[window])` |

Một tỷ lệ tính từ counter increases trên **30 phút** khác tỷ lệ từ một điểm rate **5 phút** dù đều xuất hiện dưới dạng phần trăm trên dashboard.

### 6.4. Cửa sổ `$__rate_interval` và `$__interval`

Trong Prometheus data source, Grafana cung cấp các built-in variables như:

- `$__interval`: khoảng query interval được xác định dựa trên phạm vi thời gian và độ phân giải/Min interval.
- `$__rate_interval`: cửa sổ rate có tính đến scrape interval và interval theo quy tắc của plugin, được thiết kế giúp `rate` ổn định hơn việc dùng trực tiếp `$__interval`.
- `$__range`, `$__range_s`: độ dài dashboard time range dưới các dạng phù hợp ngữ cảnh.
- `$__from` và `$__to`: các mốc thời gian tuyệt đối của dashboard, với định dạng phụ thuộc cách nội suy.

Không thay `$__rate_interval` bằng `$__interval` trong tất cả rate queries; nếu interval bị co nhỏ khi zoom và không có đủ scrape samples, rate có thể rỗng hoặc nhiễu. Và không đổi tất cả các cửa sổ sang `$__range` nếu mục tiêu là **đường tốc độ trượt theo thời gian**, vì ở mốc 10:05 window có thể kéo dài bằng cả khoảng dashboard và làm mất chi tiết biến động.

### 6.5. Classic histogram: bucket rate và p95 cùng cửa sổ

Ví dụ histogram latency `http_request_duration_seconds_bucket{service,le}`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="lab"
      }[$__rate_interval]
    )
  )
)
```

Nếu metric gốc đo **giây**, kết quả `1.4` là **1,4 s**, tương đương 1400 ms. Muốn đối chiếu với latency threshold 500 ms thì phải chuẩn hóa về **0.5 s** hoặc chuyển giá trị p95 sang ms một cách rõ ràng.

Không trung bình p95 của mỗi pod để tính p95 toàn service. Khi tính classic histograms, phải tổng hợp đúng cumulative buckets theo `le` và labels cần thiết trước khi gọi `histogram_quantile`. Với **native histograms**, định dạng/cú pháp có khác biệt, cần kiểm tra metric và Prometheus/Grafana thực tế.

### 6.6. Ví dụ CPU và network: đơn vị có thể vượt 100%

Một query CPU trên nhiều cores nếu **cộng số core tiêu thụ** có thể trả `2.5` (tương đương 2,5 cores), **không phải 250% utilization của một core** nếu chưa định nghĩa cách chuẩn hóa. Với network metric `rate(node_network_receive_bytes_total[5m])`, kết quả là **bytes/s**; nếu panel đích yêu cầu bits/s, phép đổi là **nhân 8** trước khi so với link capacity tính theo bit/s.

Chỉ số CPU, memory và network giúp nhắc lại: **không sử dụng nhãn phần trăm hoặc bps để đoán thang của một biểu thức chưa kiểm tra**.

## 7. Căn cửa sổ của metrics và logs trong Loki

Loki có **log lines** với timestamps, còn LogQL metric queries có thể tính số log lines hoặc tốc độ log entries theo cửa sổ. Khi so sánh LogQL và PromQL, cần đồng nhất **đơn vị và khoảng tính**, đồng thời nhớ rằng **số logs không tự bằng số requests**.

### 7.1. Count trong một khoảng và rate của log lines

Ví dụ Loki có nhãn `service_name`, `environment`:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [5m]
  )
)
```

Query này mô tả **số dòng log có chữ timeout trong cửa sổ 5 phút**, không phải số requests/s. Một dạng tốc độ log lines:

```logql
sum(
  rate(
    {service_name="checkout", environment="lab"} |= "timeout" [5m]
  )
)
```

Ở ngữ cảnh **LogQL log range aggregation**, `rate` mô tả **log entries/giây** trong cửa sổ. Không nhầm với PromQL `rate` trên **counter samples**; tuy cùng đơn vị mỗi giây, cách dữ liệu sinh ra và độ bao phủ khác nhau.

### 7.2. Số lượng từ `count_over_time` có nghĩa đúng khi nào?

Giả sử trong 5 phút một ứng dụng ghi 50 logs timeout. Con số 50 **không tự là 50 HTTP requests timeout** nếu một request có thể ghi nhiều logs, log sampling, retry hoặc collectors có thể bỏ mất sự kiện.

Khi so 50 log lines/5m với 200 requests/s:

- 50 là **log lines trong cửa sổ**.
- 200 là **requests mỗi giây** trung bình theo calculation window.
- Phép chia `50/200` có đơn vị **giây × log/request**, không phải error ratio.

Chỉ khi có phép ánh xạ 1:1 được chứng minh và cùng cửa sổ, bạn mới được cân nhắc tính tỷ lệ từ các đại lượng phù hợp.

### 7.3. Event timestamp và dữ liệu log đến trễ

Một log xảy ra lúc 10:04:58 nhưng gửi tới Loki lúc 10:07 có thể xuất hiện khi truy vấn lại khoảng thời gian cũ sau đó. Nếu so dashboard ở 10:05 và 10:10, sự khác biệt trong số logs có thể đến từ **late ingestion**, không hẳn số sự kiện thực đã thay đổi.

Hãy ghi chú độ trễ ingest, timestamp nguồn và retention khi làm báo cáo sau sự cố. Không dùng chức năng **Connect null values** hoặc **No value** để thay sự kiện còn chưa đến backend.

## 8. Traces từ Tempo: duration, timestamps và sampling

Traces mang thông tin duration của requests/spans nhưng **một trace là một quan sát cá thể**; nó không tự là tốc độ toàn dịch vụ.

Một TraceQL search minh họa:

```traceql
{ resource.service.name = "checkout" }
```

Nếu tìm thấy một trace có duration 850 ms, hãy xác định metric/panel mà bạn đang so là:

- p95 của **tất cả requests đã được đo** trong 5 phút?
- Duration của **một trace đã được lấy mẫu**?
- Duration của **một span bên trong trace**, không phải end-to-end request?
- Duration tính bằng **ns, µs, ms hay seconds** trong API/result frame?

Hai giá trị có thể đều đúng nhưng **không thể phép trừ trực tiếp để kết luận hệ thống nhanh/chậm hơn** vì khác grain và đơn vị.

### 8.1. Quy đổi duration khi xuất dữ liệu

Giả sử một API trả duration ở **nanoseconds**:

```text
trace duration = 950_000_000 ns
               = 950 ms
               = 0.95 s
```

Không mặc định mọi field `duration` của Tempo đều có cùng unit: UI/plugin có thể đã đổi đơn vị, còn trace/span data sources khác nhau có schema khác. Xem field metadata hoặc tài liệu instrumentation và so với một trace đã biết.

### 8.2. Thời gian bắt đầu, kết thúc và span nesting

Một trace có thể bắt đầu lúc 10:00:00.000 và kết thúc 10:00:01.200. Một span downstream bắt đầu 10:00:00.250 với duration 700 ms. Trừ timestamp bắt đầu span khỏi timestamp bắt đầu trace cho **độ trễ trước khi span bắt đầu**, không phải p95 hoặc latency toàn hệ thống.

Các spans có thể **chồng thời gian** khi hệ thống xử lý song song. Cộng duration của mọi spans có thể lớn hơn end-to-end duration; tính p95 từ những duration đã lấy mẫu cũng khác p95 từ histogram toàn requests.

### 8.3. Mở trace thay vì ép ghép metric vào mỗi span

Một cách làm phù hợp trong Grafana:

1. Quan sát error ratio hoặc p95 Time series bất thường ở khoảng 10:05–10:10.
2. Dùng Explore Loki tìm logs của cùng service/environment/time range.
3. Nếu log có `trace_id` hợp lệ, dùng data link tới Tempo đúng UID/tenant.
4. Xem span duration, status và quan hệ nhân quả giả thuyết trên **trace cụ thể**.
5. Quay lại metrics tổng hợp trước khi kết luận mức độ ảnh hưởng của toàn bộ requests.

Không join một giá trị p95 của service vào mỗi span trong Tempo rồi gọi đó là duration span. Tương quan giữa tín hiệu có thể tốt hơn **qua drilldown đúng ngữ cảnh**.

## 9. Căn time buckets từ SQL và nguồn bảng

SQL có thể trả events ở thời điểm bất kỳ; muốn ghép với metrics theo phút, trước tiên phải xác định **bucket start**, timezone, độ dài bucket và đại lượng đầu ra. Một biến dashboard Time hoặc kiểu timestamp `Time` không tự gom các events thành số đo mỗi phút.

### 9.1. Cùng cửa sổ, khác bucket origin

Giả sử hai hệ thống gom events mỗi phút nhưng khác ranh giới:

| Nguồn A: bucket start UTC | Khoảng bao phủ | Nguồn B: bucket start UTC | Khoảng bao phủ |
| --- | --- | --- | --- |
| 10:00:00 | 10:00:00–10:00:59.999… | 10:00:30 | 10:00:30–10:01:29.999… |
| 10:01:00 | 10:01:00–10:01:59.999… | 10:01:30 | 10:01:30–10:02:29.999… |

Hai series có cùng `interval = 1m`, nhưng **khác bucket origin**; ghép bằng equality trên timestamp sẽ rỗng. Nếu ép làm tròn cùng phút sau khi đã aggregate, bạn có thể ghép **hai cửa sổ thực khác nhau**, không thể khôi phục chính xác dữ liệu đã chia sai ranh giới.

**Cách đúng:** thống nhất origin và timezone **trước khi aggregate** hoặc đọc lại sự kiện gốc để re-bucket.

### 9.2. Ví dụ SQL PostgreSQL với time buckets

Giả sử bảng `request_events` có cột `event_time` kiểu timestamp có timezone và `service`, `http_status`. Để đếm requests/5xx cho mỗi service trong các phút UTC theo origin thống nhất, một ví dụ PostgreSQL (với khả năng `date_bin` của phiên bản được dùng) là:

```sql
SELECT
  date_bin(
    INTERVAL '1 minute',
    event_time,
    TIMESTAMPTZ '1970-01-01 00:00:00+00'
  ) AS bucket_start,
  service,
  COUNT(*) AS requests_in_bucket,
  COUNT(*) FILTER (WHERE http_status BETWEEN 500 AND 599)
    AS errors_in_bucket
FROM request_events
WHERE event_time >= TIMESTAMPTZ '2026-12-01 10:00:00+00'
  AND event_time <  TIMESTAMPTZ '2026-12-01 10:30:00+00'
  AND environment = 'lab'
GROUP BY bucket_start, service
ORDER BY bucket_start, service;
```

Đây là **SQL minh họa**: bảng và trường phải có thật, tính năng `date_bin` phụ thuộc PostgreSQL version, còn database engines khác dùng các hàm tương ứng khác nhau. Khoảng lọc theo dạng **[from, to)** tránh đếm trùng sự kiện tại ranh giới khi ghép những khoảng liên tiếp.

Kết quả `requests_in_bucket` là **requests trong mỗi phút**, không phải requests/s. Muốn đổi thành rate trung bình của bucket có đủ dữ liệu:

\[
\operatorname{requests\_per\_second}
=\frac{\operatorname{requests\_in\_bucket}}{60}.
\]

Với ratio, cách tự nhiên là:

\[
\operatorname{error\_ratio\_bucket}
=\frac{\operatorname{errors\_in\_bucket}}{\operatorname{requests\_in\_bucket}}
\quad\text{nếu mẫu số}>0.
\]

Không cần chia cả hai counts cho 60 trước khi lấy ratio; hai đơn vị giây có thể triệt tiêu nếu cùng bucket. Nhưng nếu đem `requests_in_bucket` của SQL chia cho `requests_per_sec` của Prometheus thì **không** phải tỷ lệ lỗi.

### 9.3. SQL macros trong Grafana không tự sửa timezone/bucket

Một số SQL data source plugins hỗ trợ macro như `$__timeFilter(column)` và `$__timeGroup(column,'1m')` hoặc các biến thể. Những macro này hỗ trợ thay các điều kiện thời gian theo plugin, nhưng:

- Cú pháp và kiểu kết quả **phụ thuộc database/plugin**.
- Cùng tên macro không bảo đảm mọi query sử dụng **cùng bucket origin**.
- Input cột có thể là timestamp, epoch seconds hoặc milliseconds; phải xác minh kiểu dữ liệu.
- Query với `Time` trong Table không đồng nghĩa cột đã được chuẩn hóa về UTC.
- Daylight saving time và offset có thể làm bucket theo “ngày địa phương” khác bucket UTC.

Để tránh lỗi sau provisioning, nên giữ một quy ước timestamp và bucket thống nhất trong nguồn hoặc trong query, rồi kiểm chứng trực tiếp qua data frame cuối.

### 9.4. Cẩn thận với late events và cập nhật bucket

Nếu một log/event 10:03 đến database lúc 10:08, một báo cáo chạy 10:04 sẽ **thiếu sự kiện** dù bucket start đúng. Khi tính tổng theo ngày/giờ cho báo cáo, cần chính sách **late-arrival window** hoặc watermark do pipeline xác định. Một dashboard thời gian thực không nên mô tả các bucket vừa kết thúc là **hoàn chỉnh 100%** khi hệ thống ingest có thể trễ nhiều phút.

## 10. Cách làm trong Grafana: Query → Join → Calculation → Format

Trong Grafana, **Transformations** thao tác trên các data frames đã được query trả về. Chúng có thể tổ chức cột, join, rescale bằng phép tính, Reduce, Sort hoặc Filter. Nhưng một phép Join thành công về mặt kỹ thuật **không chứng minh** rằng hai cột đã cùng mốc và cùng đơn vị.

### 10.1. Bảng sức khỏe service tức thời

Nếu A/B đều là Prometheus Instant queries tại cùng thời điểm và cùng environment:

```text
Query A:
  service, requests_per_sec
Query B:
  service, errors_per_sec
↓
Expose labels as fields (nếu cần)
↓
Join by field: service
↓
Add field from calculation:
  error_ratio = errors_per_sec / requests_per_sec
↓
Organize fields + Unit Percent (0–1)
↓
Table
```

Điều kiện đầu vào:

- Mỗi query đã aggregate về **một value/service**.
- Cùng môi trường/cluster/tenant hoặc khóa logic có đủ chiều.
- Cùng cửa sổ rate và cùng evaluation semantics.
- Cả hai giá trị mang unit **events/s** theo cùng tập dữ liệu.
- Không lấy timestamp Instant của query này làm đảm bảo giá trị nguồn của query kia còn mới khi ingestion/scrape lỗi.

### 10.2. Bảng time-series theo từng phút

Nếu A/B là Range queries, khóa logic thường là **`(service, Time)`**, không chỉ Time. Đừng Join chỉ theo service khi mỗi query có nhiều điểm trên mỗi service; điều đó có thể tạo nhiều cặp hàng không cùng thời điểm.

Một chiến lược:

1. Ở nguồn, aggregate về **service** nhưng vẫn giữ chuỗi thời gian.
2. Căn evaluation times bằng cùng datasource/range/step hoặc resample được định nghĩa rõ.
3. Xác minh mỗi bên có tối đa một điểm cho mỗi `(service, Time)`, hoặc có chính sách hợp lệ cho các mẫu trùng.
4. Chuyển labels thành fields nếu cần và dùng join đúng grain (hoặc tính ở nguồn nếu Grafana Join mode không biểu diễn được khóa phức hợp).
5. Tính tỷ lệ từ hai fields đã match tương ứng.
6. Kiểm tra missing/null ở những khoảng nguồn mất sample, không mặc định điền 0.

Một số phiên bản Grafana **Join by field** hỗ trợ các chế độ Inner/Outer dành cho tabular/time series; khả năng chọn nhiều khóa đồng thời có thể hạn chế. Nếu không thể bảo đảm composite key trên panel, hãy **tính/ghép tại nguồn**, tạo khóa chuẩn hoặc đổi cách visualization.

### 10.3. Field type cũng là điều kiện trước calculation

Một plugin CSV/SQL/JSON có thể trả:

| service | duration_ms | bytes_sent |
| --- | --- | --- |
| checkout | `"800"` | `"1048576"` |

Chữ có dấu ngoặc kép tượng trưng dữ liệu **String**, dù trông giống số. Trước phép chia/delta:

1. Inspect Data để kiểm tra kiểu Number hay String.
2. Dùng **Convert field type** nếu phù hợp và được phiên bản hỗ trợ.
3. Xác nhận giá trị không chuyển được không bị hiểu thành 0.
4. Chuẩn hóa duration về giây hoặc ms **trước** phép cộng/trừ/threshold.
5. Dùng **Organize fields/field options** để đặt nhãn và unit cuối cùng.

Nếu một query trả `0.8 seconds` và query khác trả `800 milliseconds`, phải tạo hai fields cùng đơn vị thực trước khi Calculate. Chỉ đổi Display name từ “seconds” sang “ms” không bảo đảm kết quả đã được nhân 1000.

### 10.4. Server-side expressions và transformations khác nhau

| Tầng | Vai trò | Ví dụ | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Prometheus/SQL/LogQL query** | Tính gần dữ liệu nguồn | `rate`, `increase`, SQL `GROUP BY` | Phải hiểu semantics/units của nguồn |
| **Grafana server-side expression** | Xử lý dữ liệu server-side khi hỗ trợ | Math, Reduce, Resample | Cần matching series/timestamp phù hợp; không sửa dữ liệu nguồn |
| **Panel transformation** | Biến đổi frames cho visualization | Join, Convert type, Add field, Organize | Không tự trở thành logic của alert rule |
| **Field standard options** | Định dạng kết quả | Unit, Min/Max, No value | Không thay phép đo/query upstream |

Từ “Reduce” có thể xuất hiện ở cả expressions và panel transformations nhưng **không đồng nghĩa cùng đường thực thi**. Grafana-managed alerting dùng rule queries/expressions có cấu hình riêng; việc bạn căn milliseconds thành seconds trong panel transformation **không tự cập nhật công thức alert**.

### 10.5. Thứ tự transforms có thể xóa mất thông tin cần thiết

Ví dụ đúng:

```text
Join theo service (cùng timestamp/window)
→ Convert các trường cần tính thành Number
→ Quy đổi đơn vị
→ Add field: error_ratio = errors_per_sec/requests_per_sec
→ Organize field names / Units
→ Sort by error_ratio giảm dần
→ Limit Top N
```

Các lỗi đối lập:

- Đặt **Organize/Filter** bỏ `Time` hoặc `service` trước Join làm mất khóa.
- Đặt **Limit trước Sort** làm bảng Top N bỏ sót đối tượng có lỗi cao.
- Đặt **Mean(error_ratio)** trước khi xác định có cần weighted ratio hay không.
- Đặt **Reduce Last not null** trước khi kiểm tra freshness làm giá trị cũ trông như hiện tại.
- Đặt **No value=0** sau Join có thể che trường hợp query B thiếu dữ liệu.

Thứ tự và lựa chọn bước là **một phần của định nghĩa kết quả**, không chỉ tối ưu giao diện.

## 11. Missing data, NaN và số 0: không được “căn” bằng giả định

Giả sử tại 10:05, requests/s có số đo 120 nhưng query errors/s không có series.

| Trạng thái dữ liệu B | Phép chia/diễn giải đúng | Cách hiển thị cẩn trọng |
| --- | --- | --- |
| `errors/s = 0` được đo hợp lệ | `0/120 = 0%` | 0% lỗi theo window |
| Không có series errors/s | Chưa biết có phải 0 lỗi hay thiếu instrumentation | “Không có dữ liệu lỗi” |
| Field errors/s = null sau outer join | Không có hàng/số đo khớp | “Chưa đủ dữ liệu” |
| `requests/s = 0`, `errors/s = 0` | `0/0` không xác định | “Không xác định” |
| Requests/s là NaN/Inf | Không phải mẫu số số học hữu hạn | Hiển thị trạng thái lỗi/unknown sau kiểm tra |
| Query Prometheus timeout | Không biết giá trị thực tại window | “Query error”, không hiển thị 0% |
| Last value từ 15 phút trước | Có giá trị cũ, chưa có phép đo hiện thời | Hiển thị tuổi dữ liệu/freshness |

### 11.1. Inner join có thể giấu thiếu dữ liệu

Giả sử Table nhận:

**A — requests/s:** checkout 120, inventory 80, catalog 200.

**B — errors/s:** checkout 6, inventory 2, **không có catalog**.

Nếu dùng **inner join** theo service, catalog có thể biến mất. Với **outer join** thích hợp, catalog có thể còn trong bảng với errors/s = null. Điều này tốt cho giám sát **thiếu telemetry**, nhưng một outer join **không** biến null thành 0 và không khôi phục service vắng ở cả hai nguồn.

### 11.2. Đừng lấy “or vector(0)” làm cách sửa chung

Ở PromQL, đôi khi người ta dùng một biểu thức fallback `or vector(0)` khi muốn có số 0 nếu kết quả rỗng. Nhưng nếu áp dụng không hiểu labels và semantics, nó có thể:

- Tạo series 0 **không có đúng nhãn service/environment**.
- Biến trạng thái “không biết” thành “không có lỗi”.
- Làm phép chia sau Join/match sai nhãn.
- Che mất target scrape lỗi hoặc query filters không có kết quả.

Chỉ dùng fallback 0 khi **định nghĩa nghiệp vụ và đặc tính instrumentation** chứng minh vắng series tương đương zero, và có kiểm tra độ bao phủ telemetry độc lập.

### 11.3. Không nối đường qua khoảng thiếu mà gọi là dữ liệu được đo

Time series có các tùy chọn hiển thị như **Connect null values** tùy panel/version. Đường nối qua khoảng trống có thể giúp nhìn xu hướng, nhưng **không thêm sample thật**. Khi tính SLO hoặc phát hiện outage, một đoạn không có telemetry cần được xử lý như **missing data**, không giống giá trị 0.

### 11.4. Tính độ mới để chống dùng sample cũ

Khi cần theo dõi tình trạng hiện tại, có thể bổ sung panel/query kiểm tra:

- Metric `up` hoặc tình trạng target được scrape (nếu có).
- Timestamp của sample gần nhất theo cơ chế datasource hỗ trợ.
- Độ trễ ingest của log/trace pipeline.
- Kết quả Query Inspector và response error.
- Chú thích deploy, restart, instrumentation thay đổi.

Một KPI chỉ được diễn giải là “hiện tại” khi có **bằng chứng dữ liệu còn mới**; `Last not null` không tự bảo đảm điều đó.

## 12. Tính tỷ lệ theo toàn kỳ: đừng lấy trung bình phần trăm sai cách

Phép tính tỷ lệ thường sai **không vì đơn vị giây/ms**, mà vì mức **tổng hợp thời gian**.

Hai phút có lượng traffic rất khác:

| Phút | Requests | 5xx errors | Error ratio |
| --- | ---: | ---: | ---: |
| 10:00–10:01 | 10 | 1 | 10% |
| 10:01–10:02 | 1000 | 20 | 2% |

Trung bình số học của hai tỷ lệ:

\[
\frac{10\%+2\%}{2}=6\%.
\]

Tỷ lệ 5xx **trên toàn bộ requests của cả hai phút**:

\[
\frac{1+20}{10+1000}
=\frac{21}{1010}
\approx 2.08\%.
\]

Hai kết quả trả lời hai câu hỏi **khác nhau**. Nếu dashboard tên “5xx ratio trong 2 phút”, thường cần ratio từ **tổng 5xx / tổng requests** trong cùng window; không dùng Mean của các percentages theo từng phút khi traffic thay đổi lớn.

### 12.1. Ví dụ PromQL cho tỷ lệ trong toàn dashboard range

Một công thức có thể dùng `increase` trên cùng duration dashboard:

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__range]
  )
)
/
on (service)
sum by (service) (
  increase(
    http_requests_total{
      environment="lab"
    }[$__range]
  )
)
```

Khi panel dạng **Stat/Instant** và datasource/macros hỗ trợ, công thức này diễn giải **tỷ lệ tăng counter trên khoảng dashboard** tại mốc đánh giá, không phải tỷ lệ trượt 5 phút ở từng điểm trên Time series.

Nếu chạy **range query** với selector `[$__range]`, mỗi điểm sẽ tính một cửa sổ dài bằng toàn bộ dashboard range lùi từ điểm đó; không nên nhầm nó với “một tỷ lệ duy nhất cho cả dashboard”. Và `increase` có thể extrapolate từ samples, nên kết quả không bắt buộc là số nguyên tuyệt đối khi nhìn trực tiếp.

### 12.2. Phân vị không cộng/trung bình

p95 latency của 10:00–10:01 = 300 ms và 10:01–10:02 = 800 ms **không có nghĩa** p95 toàn hai phút là 550 ms. Muốn tính p95 tổng, cần **phân bố/histogram samples của cả kỳ**, cùng buckets/units, rồi tính quantile từ phân bố tổng phù hợp.

Tương tự, tổng thời lượng spans **không phải end-to-end latency** khi spans chạy song song hoặc chồng nhau. Không cố “căn” bằng cách ép tất cả durations vào cùng đơn vị rồi cộng nếu **ý nghĩa thống kê** vẫn khác.

## 13. Tình huống điều tra: dashboard báo 8% nhưng metrics cho 4%

**Kịch bản giả định:** lúc 10:10 UTC, một dashboard checkout hiển thị:

| Panel | Giá trị | Cách đo thực tế |
| --- | ---: | --- |
| Checkout request rate | 100 req/s | `rate(total[5m])` tại 10:10 |
| Checkout 5xx rate | 4 errors/s | `rate(5xx[5m])` tại 10:10 |
| Checkout error ratio | 8% | Một query ở panel khác dùng `rate(5xx[1m])/rate(total[1m])` |
| Checkout p95 | 900 ms | Một histogram query trả `0.9 seconds` |
| Loki timeout count | 36 | `count_over_time(...[5m])` |

Đây là **số minh họa**, không đại diện dữ liệu thật. Vì 4/100 = 4%, người trực cần xác định liệu dashboard có lỗi hay chỉ đang so **các cửa sổ khác nhau**.

### 13.1. Kiểm tra thời gian

1. Ghi From–To tuyệt đối trên cả ba metrics panels.
2. Dùng Query Inspector xem query nội suy thực tế, `step`, `$__rate_interval` và window hard-code.
3. Xem từng con số đang ở mốc 10:10 hay là **Last not null** từ 10:07.
4. Thống nhất cùng cửa sổ 5 phút nếu mục tiêu là so cùng thời điểm.
5. Kiểm tra deployment/restart/scrape gaps có thay đổi chất lượng samples trong window không.

### 13.2. Kiểm tra phạm vi và labels

Xác minh cả các query đều lọc **`environment="prod"`, `service="checkout"`** và cùng region/route nếu muốn đo cùng tập requests. Một query sử dụng `service=~".*"` có thể tạo total lớn hơn; phép chia khi numerator chỉ thuộc checkout sẽ sai dù cùng timestamp.

### 13.3. Kiểm tra đơn vị

- 100 và 4 đều là `events/s` từ counter rate với cùng cách đếm requests/errors, có thể chia để lấy tỷ lệ nếu cùng tập sự kiện.
- 0.9 seconds được hiển thị thành 900 ms là quy đổi đúng; nếu panel gọi `0.9 ms` chỉ do chọn sai Unit thì cần sửa.
- 36 Loki log lines/5 phút **không bằng 36 errors/s** và không nên đưa trực tiếp vào tử số tỷ lệ HTTP 5xx.

### 13.4. Đối chiếu bằng một query thống nhất

Tính 5xx ratio bằng một PromQL expression có hai vế cùng rate window và vector matching:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[5m]
  )
)
```

Nếu kết quả tại 10:10 là `0.04`, đó là 4% cho cửa sổ 5 phút theo metric. **Không** có nghĩa giá trị 8% trong cửa sổ 1 phút là sai; hai đại lượng có cửa sổ khác. Tên panel, mô tả và phép so phải công khai cửa sổ đang dùng.

### 13.5. Mở logs/traces để kiểm chứng giả thuyết

Từ khoảng tỉ lệ lỗi tăng, mở Loki Explore theo service/environment và khoảng From–To tương ứng. Dùng log `trace_id` hợp lệ để mở Tempo; kiểm tra span duration, retry và status của **request cụ thể**. Một trace 900 ms chưa chứng minh p95 toàn service, nhưng có thể giải thích đường đi của request.

### 13.6. Kết luận có căn cứ

Nhận định hợp lệ: “Tại 10:10, các rates 5 phút cho tỷ lệ 5xx khoảng 4%; panel 8% dùng cửa sổ 1 phút, nên không thể coi đó là mâu thuẫn số học. Cần đối chiếu cùng cửa sổ và môi trường rồi đánh giá diễn biến.”

Nhận định chưa được chứng minh: “Tỷ lệ lỗi vừa giảm từ 8% xuống 4% vì deploy đã sửa sự cố.” Muốn kết luận phải so hai time-series đúng đơn vị/window/grain theo thời gian, cùng thông tin deploy và telemetry đáng tin.

## 14. Checklist chẩn đoán thời gian và đơn vị

| Triệu chứng | Nguyên nhân có thể | Bước xác minh |
| --- | --- | --- |
| Hai queries không Join được theo Time | Step hoặc evaluation timestamps lệch | Inspect timestamp chính xác của hai frames |
| Join trả nhiều hàng hơn dự kiến | Chỉ Time, thiếu service/region; grain 1–n/n–n | Đếm khóa trùng theo `(service,Time)` |
| Giá trị cùng mốc nhưng tỷ lệ sai | Tử/mẫu khác window, status/route/environment | Xem query đã nội suy và labels |
| Ratio trên panel là 0,04% thay vì 4% | Unit/thang ratio sai 0–1 vs 0–100 | Inspect raw value `0.04`, chọn percent unit đúng |
| p95 là 800 nhưng nhìn như 800 s | Field thực là milliseconds nhưng chọn seconds | Kiểm tra metric schema/convert unit |
| p95 0.8 bị đọc thành 0.8 ms | Histogram metric đo seconds | Unit duration và thresholds phải cùng thang |
| Network dường như chậm hơn 8 lần | Bytes/s bị đem so với bits/s | Quy đổi `bits/s = bytes/s × 8` |
| SQL và metric series trông lệch 1 phút | Bucket origin, event vs ingest timestamp khác | So bucket start/end và timezone |
| 5xx ratio đổi sau zoom | Query step hoặc rate window thay đổi | Ghi `$__interval`, `$__rate_interval` và Min step |
| Stat nhìn bình thường khi collector ngừng | Last not null đang giữ sample cũ | Kiểm tra tuổi sample và `up`/ingest lag |
| Một service biến mất sau Join | Inner join hoặc missing series | So hai nguồn và thử outer phù hợp |
| No data tự biến thành 0% | Fill zero, Value mapping hoặc fallback PromQL | Phân biệt 0, null, No data, query error |
| Loki “lỗi/s” cao hơn HTTP error/s | Đang so rate log lines với HTTP requests | Xác minh mapping 1:1 và unit |
| Nhiều traces nhưng RPS thấp | Traces sampled/tìm trong time range khác hoặc retries | Kiểm tra sampling, trace semantics, labels |
| Cộng p95 các pods làm SLO vượt lớn | Percentiles không cộng được | Tổng hợp histogram/số đo phân bố trước |
| Alert khác số trên dashboard | Alert rule dùng window, query hoặc expression khác | Kiểm tra server-side rule riêng |
| Dashboard import sang prod báo số sai | Data source UID, timezone, query macros, field types | So output từng bước sau provisioning |

### Trình tự kiểm tra tối thiểu

1. **Đại lượng:** raw field đo count, rate, gauge, duration, percentile hay ratio?
2. **Đơn vị:** seconds, ms, ns, bytes/s, bits/s, count, requests/s, 0–1 hay 0–100?
3. **Thời gian:** From–To, evaluation timestamp, step, calculation window, bucket origin, event/ingest lag?
4. **Thực thể:** cùng service, environment, region, route, tenant và cùng grain?
5. **Kết quả nguồn:** query trong Explore và dữ liệu trước Transformations có đúng không?
6. **Căn chỉnh:** cùng timestamp/key, hoặc có resample/aggregation có giải thích?
7. **Phép tính:** tử/mẫu cùng loại và mẫu số hợp lệ; có bị nhân hàng do Join không?
8. **Trình bày:** Unit, decimal, thresholds, Min/Max và No value có phù hợp raw value?
9. **Độ mới/quyền:** có dữ liệu thực, không query error, không sample cũ/retention/sampling gây thiếu?
10. **Tái hiện:** ghi queries, Ref IDs, datasource UID và From–To tuyệt đối.

## 15. Hiệu năng và tính tái sử dụng

Căn chỉnh timestamps/units không nên biến thành một chuỗi transformations quá nặng trong mọi panel. Các quyết định hợp lý:

- **Tính gần nguồn** khi có thể: PromQL cho hai counters cùng Prometheus; SQL aggregation cho nhiều events có keys/time bucket rõ.
- **Không kéo raw log hàng triệu dòng** về Grafana chỉ để đếm hoặc bucket; dùng LogQL metric query hoặc aggregation backend phù hợp.
- **Giảm cardinality có chủ đích:** aggregate theo `service` nếu dashboard chỉ cần service, không tự trả mọi pod/route.
- **Giữ raw value và unit trong mô tả** để người dùng có thể kiểm chứng khi đổi field formatter.
- **Ghi phiên bản query/time policy** khi dashboards được provisioning; một thay đổi scrape interval, source unit hoặc histogram schema có thể khiến biểu đồ sai dù JSON vẫn import thành công.
- **Kiểm tra alerts riêng:** panel-only transformation không tự trở thành Grafana-managed alert rule evaluation.
- **Giữ quyền dữ liệu:** không ghép chéo tenants chỉ vì timestamps và service names trùng nhau; quyền truy cập phải được thực thi ở datasource/backend.

Một phép Join trên nhiều series có cùng Time nhưng thiếu khóa service có thể tạo lượng dữ liệu trung gian rất lớn. Khi dashboard chậm sau thay đổi, hãy xem **số frames, số hàng và số khóa trùng** trước khi chỉ tăng timeout hoặc giảm Max data points.

## 16. Bài thực hành: căn thời điểm và chuẩn hóa đơn vị

### Mục tiêu và dữ liệu

Trong Grafana lab, xây một Table hoặc một bộ panels thể hiện **checkout 5xx ratio theo thời gian** và **p95 latency**. Phải chứng minh các trường cùng phạm vi/time semantics và có đơn vị đúng. Không tác động production để tạo sample thiếu. Nếu không có metric ví dụ, dùng dữ liệu mẫu có kiểm soát, ghi rõ `SIMULATED` và không tuyên bố đã kiểm chứng backend thật.

### Phần A — Làm rõ thời gian

1. Trong Explore, kiểm tra metric `http_requests_total` hoặc counter request có thật: labels, kiểu và data source UID.
2. Chọn time range tuyệt đối **10:00–10:30 UTC** của một ngày có dữ liệu phù hợp; ghi lại ngày, không dùng ngày giả định khi không có dữ liệu.
3. Tạo Query A với `rate(total[5m])`, Query B với `rate(5xx[5m])` và cùng selectors service/environment.
4. Ghi **evaluation timestamps**, query step, scrape interval và rate window cho A/B.
5. Thử chuyển Query B sang `[1m]` trong môi trường đủ scrape samples; giải thích vì sao A/B lúc này không cùng cửa sổ.
6. Trả về cùng window `[5m]`; xem biểu thức tỷ lệ tính trực tiếp bằng PromQL tại nguồn.

### Phần B — Thử ghép frames với Time và service

7. Dùng hai series `checkout` và `inventory` có cùng Time; ghi vì sao Join chỉ theo Time không duy nhất.
8. Nếu dùng Grafana Join by field, kiểm tra output từ query format/Labels to fields và khóa logic `(service,Time)`.
9. Thử một Query B có timestamps lệch 30 s bằng dữ liệu giả lập. Quan sát exact Time equality không match.
10. Thực hiện re-bucket/resample được môi trường hỗ trợ, có ghi rõ cách fill/rounding; **không** coi các giá trị nội suy là measurements thật.
11. Khi cần Table một hàng/service hiện tại, thử Instant queries rồi Join theo service sau khi cố định environment; kiểm tra sample freshness.

### Phần C — Thử đơn vị

12. Cho field duration một giá trị `0.95 seconds` và một field khác `950 milliseconds`. Chuẩn hóa cùng unit rồi mới trừ hoặc so sánh.
13. Thử một field ở `950_000_000 ns`; đổi thành 0,95 s và đối chiếu cả ba.
14. Tính tỷ lệ lỗi từ `errors_per_sec=4` và `requests_per_sec=100`: raw ratio là `0.04`, hiển thị 4%.
15. Thử field khác đã nhân 100 trả `4`; cấu hình Unit/Min/Max/thresholds để thấy sự khác nhau giữa thang 0–1 và 0–100.
16. Đổi `1 MiB` sang bytes rồi bits, giải thích khác nhau giữa bytes/s và bits/s khi xét throughput.

### Phần D — Thời gian của Loki/SQL/Tempo

17. Với Loki lab, so `count_over_time(...[5m])` với `rate(...[5m])` trên cùng stream; ghi unit log lines/window và log lines/s.
18. Nếu logs có ingest delay, chọn một event time và thời điểm query; ghi rõ có khả năng late events làm kết quả bucket thay đổi.
19. Với SQL lab nếu có, gom events theo phút với **cùng bucket origin và timezone**; thử một nguồn bị lệch origin 30 s và giải thích sai lệch.
20. Với Tempo nếu có, mở trace thực, xác minh duration unit, start/end time, và so sánh với p95 service mà **không** gọi một trace là p95 tổng.

### Phần E — Null, toàn kỳ và bàn giao

21. Thử trường requests/s = 0, errors/s = 0: kiểm tra `0/0` không bị hiển thị thành 0%.
22. Thử missing series phía errors, outer join và cách No value hiển thị; không tự fill zero.
23. Tính tỷ lệ toàn kỳ bằng increases cùng cửa sổ hoặc sums counts cùng buckets; so với **Mean của các tỷ lệ từng phút** trên dữ liệu 10/1 và 1000/20.
24. Mở Query Inspector, ghi query sau nội suy và Ref IDs; xác minh field Number, Time, Unit và các transforms.
25. Tạo data link tới Explore Loki/Tempo giữ **service, environment, From–To và UID**; không tạo trace ID giả.
26. Lưu/reload dashboard lab và kiểm tra lại kết quả với hai trường hợp có dữ liệu và thiếu dữ liệu.
27. Ghi trạng thái kiểm chứng theo phiếu bên dưới.

### Phiếu kết quả

| Kiểm chứng | Ghi nhận |
| --- | --- |
| Grafana version / Prometheus/Loki/Tempo UIDs | … |
| Ngày, From–To tuyệt đối, timezone | … |
| Grain và bộ labels/khóa thực thể | … |
| Query A/B/C và Ref IDs | … |
| Step, scrape interval, calculation windows | … |
| Evaluation timestamps và time bucket origin | … |
| Event timestamp so với ingest timestamp | … |
| Raw field values, data types và units | … |
| Quy đổi seconds/ms/ns, bytes/bits | … |
| Tỷ lệ 0–1 hoặc 0–100 và thresholds | … |
| Số frames/rows trước và sau Join | … |
| Resampling/fill policy (nếu dùng) | … |
| 0, null, No data, query error được xử lý ra sao | … |
| Tỷ lệ toàn kỳ có dùng weighted counts đúng không | … |
| Data link giữ service/environment/time range | PASS / FAIL / NOT_VERIFIED |
| Kết quả lab | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** người học chỉ ra một phép tính cụ thể có **cùng khóa, evaluation time, calculation window và đơn vị**, tái hiện được raw ratio 0.04 = 4%, giải thích được sự khác nhau giữa `rate` và `increase`, giữa Count của LogQL với rate, và giữa **0, missing và dữ liệu đến trễ**. Họ cũng chứng minh được ít nhất một trường hợp ghép sai do timestamps lệch hoặc đơn vị không tương thích.

## 17. Câu hỏi tự kiểm tra

**1. Hai series có chung timestamp 10:05, có thể Join chỉ theo Time không?**  
Không nếu mỗi phía có nhiều services. Cần cùng service/region/environment hoặc bộ khóa logic khác; timestamp một mình không phân biệt thực thể.

**2. Dashboard xem 24 giờ, query `rate(counter[5m])` có nghĩa số của 24 giờ không?**  
Không. Đây là rate 5 phút tại mỗi evaluation timestamp trong 24 giờ; time range và calculation window khác nhau.

**3. Step = 1 phút có tự khiến rate được tính trên 1 phút không?**  
Không. Step là khoảng giữa các mốc đánh giá; rate window do selector như `[5m]` hoặc `$__rate_interval` quy định.

**4. 0.8 giây và 800 milliseconds có bằng nhau không?**  
Có. Cần quy đổi cùng unit trước khi trừ/so sánh: `0.8 s = 800 ms`.

**5. Error ratio raw = 0.06. Unit hiển thị nào phù hợp?**  
Percent (0.0–1.0) để hiển thị 6%, với Gauge Min=0 Max=1 nếu dùng thang đầy đủ. Threshold 5% trên raw scale là `0.05`.

**6. `count_over_time` trả 60 và `rate` trả 0.2, đều cho cùng logs trong 5 phút; có thể bằng nhau về nghĩa không?**  
Có thể là tương ứng **60 log lines trong 300 s** và **0,2 log lines/s** nếu chúng thực sự dùng cùng tập dữ liệu/cửa sổ. Hai số không cùng unit để cộng trực tiếp.

**7. Một trace có duration 900 ms có chứng minh p95 service là 900 ms?**  
Không. Một trace cụ thể không phải percentile trên phân bố mọi requests, nhất là khi traces sampled.

**8. Cùng bucket size 1 phút có đủ để Join hai nguồn không?**  
Chưa. Phải cùng **bucket origin, timezone, ranh giới**, định nghĩa sự kiện và bộ khóa thực thể.

**9. Tại sao Mean của tỷ lệ 10% và 2% không nhất thiết là tỷ lệ lỗi toàn hai phút?**  
Vì số requests mỗi phút khác nhau; tỷ lệ toàn kỳ phải dựa trên tổng errors/tổng requests khi câu hỏi là tỷ lệ các sự kiện.

**10. Query errors rỗng, requests/s = 100. Có thể trả 0% không?**  
Chưa. Thiếu series có thể do instrumentation/selector/telemetry; phải xác minh trước khi coi là 0.

**11. Last not null dùng sample 10:00 khi dashboard mở tới 10:15. Nó có là số hiện tại?**  
Không nhất thiết. Cần kiểm tra sample age và collector/ingest status.

**12. Nên ghép p95 duration của mọi spans để ra latency end-to-end không?**  
Không. Spans có thể song song/chồng nhau; dùng số đo end-to-end hoặc trace duration thực, và phân bố nếu cần p95.

**13. Chọn Grafana Unit milliseconds có chắc đã chuyển field raw seconds thành số ms cho mọi phép tính sau đó?**  
Không. Unit chủ yếu phục vụ presentation; cần xác minh dữ liệu thô và thực hiện conversion trong query/transform hợp lệ trước khi Calculate.

**14. Query PromQL tính ratio tại một evaluation time nhưng Loki còn log đến trễ. Hai nguồn phải luôn cùng số theo thời gian thực không?**  
Không. Khác nhau về instrumentation và ingest/event semantics, đơn vị và độ bao phủ; cần nêu rõ độ trễ trước khi so.

**15. Panel transformation đổi đơn vị có tự sửa alert rule không?**  
Không. Grafana-managed alerting có queries và server-side expressions riêng; phải kiểm tra đơn vị/time window trong rule.

## Ghi nhớ

**Căn chỉnh trước khi tính** nghĩa là các số phải mô tả **cùng thực thể, đúng mốc đánh giá, cửa sổ tương thích, dữ liệu đủ mới và đơn vị có thể so sánh**. Time range, step, scrape interval, calculation window và time bucket là các khái niệm khác nhau; giống timestamp không bảo đảm giống thời gian đo. Chuẩn hóa **seconds/ms/ns, bytes/bits, rate/count và ratio 0–1/0–100** trước các phép tính, chứ không chỉ đổi nhãn của panel. Khi có missing, NaN, mẫu cũ hoặc late ingest, giữ trạng thái **chưa biết** thay vì ép thành 0. Dùng PromQL/SQL tại nguồn khi có thể định nghĩa phép toán thống nhất, dùng transformations/expressions với input/output được kiểm chứng và dùng Explore–Loki–Tempo để theo dấu sự cố. **Một phép tính đúng chỉ đáng tin khi thời điểm, đơn vị và nguồn của từng số hạng đều rõ ràng.**
