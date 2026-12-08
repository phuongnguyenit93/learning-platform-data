# Chọn khóa ghép theo thời gian, định danh hoặc nhãn

Một dashboard Grafana hiển thị **requests/s**, **HTTP 5xx/s** và **p95 latency** của từng dịch vụ. Người tạo dashboard dùng phép **Join by field** để đặt ba chỉ số thành các cột trong một bảng. Kết quả trông đẹp, nhưng hàng “checkout” lại lấy request rate từ production và tỷ lệ lỗi từ staging, hoặc một giá trị của inventory bị ghép vào checkout chỉ vì hai series có cùng timestamp. Đây là lỗi **chọn khóa ghép**: các con số nguồn có thể đều đúng, nhưng quan hệ giữa chúng đã bị mô tả sai.

Bài thuộc chương **Ghép và tính toán** trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong phạm vi module, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Ở đây chúng ta tập trung vào câu hỏi **“điều gì khiến hai bản ghi thực sự thuộc cùng một đối tượng hoặc thời điểm?”**, trước khi chọn trường trong Join, Merge hay phép tính tiếp theo.

Sau bài này, bạn có thể:

- Chọn khóa **Time**, **định danh** hoặc **nhãn**, dựa trên đơn vị quan sát của kết quả.
- Giải thích tại sao “cùng timestamp” chưa chắc là “cùng service”, và “cùng service” chưa chắc là “cùng thời điểm”.
- Kiểm tra tính **duy nhất**, độ đầy đủ và tính ổn định của khóa; nhận diện join 1–1, 1–n và n–n.
- Phân biệt **nhiều labels** với một khóa **kết hợp** có environment/cluster/tenant.
- Xác định khi nào nên **join tại nguồn** (PromQL/SQL), khi nào dùng **Grafana transformations** và khi nào nên liên kết qua Explore thay vì ép ghép dữ liệu.
- Xử lý null, missing series, timestamps lệch, định danh trùng, dữ liệu lấy mẫu và tăng số hàng ngoài ý muốn.
- Thực hiện bài thực hành có bộ dữ liệu đối chứng và kiểm tra được toàn bộ đầu vào/đầu ra.

## 1. Khóa ghép trả lời câu hỏi gì?

**Khóa ghép (join key)** là trường hoặc bộ trường dùng để xác định bản ghi ở phía A tương ứng với bản ghi ở phía B. Việc hai bản ghi cùng có một giá trị không đủ; khóa phải biểu thị **đúng thực thể, đúng phạm vi và đúng đơn vị quan sát**.

Ba nhóm khóa phổ biến trong dashboard quan sát hệ thống:

| Nhóm khóa | Ví dụ | Khi phù hợp | Rủi ro nếu dùng đơn lẻ |
| --- | --- | --- | --- |
| **Thời gian** | `Time = 10:05:00 UTC` | Hai time series cùng đại lượng/phạm vi đang được căn theo mốc đánh giá | Cùng thời điểm nhưng khác service, instance hoặc region |
| **Định danh** | `service_id`, `trace_id`, `span_id`, `deployment_id` | Hai bảng chứa thông tin của **cùng thực thể/sự kiện** | ID có thể chỉ duy nhất trong tenant/cluster hoặc được tái sử dụng |
| **Nhãn (labels)** | `service`, `environment`, `region`, `status` | Metrics/log series đã được nhóm theo cùng một hoặc nhiều chiều | Ghép chỉ theo `service` có thể trộn prod/staging, hoặc nhiều pods |

Một row cuối mang ý nghĩa **“checkout trong prod tại phút 10:05”** thực chất cần ba chiều thông tin: **service + environment + time bucket**. Chọn chỉ `Time` hoặc chỉ `service` đều có thể thiếu khóa.

### 1.1. Xác định grain trước khi xác định key

**Grain** là đơn vị mà mỗi hàng hoặc điểm kết quả đại diện. Ví dụ:

- “Một hàng mỗi **service trong một environment tại thời điểm hiện tại**.”
- “Một hàng mỗi **service và mỗi phút**.”
- “Một hàng mỗi **client → server trong một cửa sổ 5 phút**.”
- “Một hàng mỗi **trace ID**.”
- “Một hàng mỗi **span ID trong một trace**.”
- “Một hàng mỗi **log event**.”

Hai bảng có thể join an toàn khi bạn biết cách một hàng ở A liên hệ với một hoặc nhiều hàng ở B **theo grain vừa định nghĩa**. Nếu A là một hàng/service, B là nhiều hàng/service/route, join chỉ theo service có thể nhân hàng: điều đó có thể là cố ý cho báo cáo chi tiết route, nhưng **không còn** một hàng/service.

### 1.2. Mô hình quan hệ đầu vào và đầu ra

```mermaid
flowchart TD
    Q["Kết quả Query A và B"] --> G{"Hai bảng có grain nào?"}
    G --> T["Cùng chuỗi thời gian và đối tượng"]
    G --> I["Cùng sự kiện/thực thể có ID"]
    G --> L["Cùng nhóm theo labels"]
    T --> TK["Kiểm tra Time + series identity"]
    I --> IK["Kiểm tra ID + phạm vi duy nhất"]
    L --> LK["Kiểm tra bộ labels + cardinality"]
    TK --> V["Xác minh uniqueness, null, timestamps"]
    IK --> V
    LK --> V
    V --> J["Join có kiểm chứng"]
    J --> C["Tính toán / bảng / drilldown"]
```

Đừng chọn Join by field chỉ vì một field tên `Time` hoặc `service` xuất hiện ở cả hai frames. **Tên giống nhau không chứng minh ngữ nghĩa giống nhau**.

## 2. Quy trình quyết định: Time, ID hay labels?

Trước khi chọn trường trong Grafana, trả lời bốn câu hỏi:

1. **Một hàng/điểm ở mỗi phía đại diện cho gì?** Một service, một instance, một trace, một phút, hay một request?
2. **Cặp hàng nào thực sự tương ứng?** Cùng timestamp, cùng trace ID, cùng cặp client–server, hay cùng một bộ label?
3. **Khóa có duy nhất trong phạm vi đó không?** Nếu không, mỗi hàng A sẽ khớp bao nhiêu hàng B?
4. **Có cần nhiều thuộc tính để phân biệt không?** Ví dụ `(environment, cluster, service)` hoặc `(service, Time)`.

### Ma trận lựa chọn nhanh

| Bạn muốn xây gì? | Grain đích | Khóa/điều kiện ghép cần kiểm tra |
| --- | --- | --- |
| Một Time series có request rate và 5xx rate cùng dịch vụ | `service × evaluation time` | **Time** sau khi cố định service; nếu nhiều services cần cả service identity |
| Table RPS/p95 của nhiều services “hiện tại” | `environment × service` | **Labels** environment/service, thường dùng Instant/Reduce về một số mỗi service |
| Bảng so sánh metrics trên nhiều regions | `environment × region × service` | **Bộ labels đầy đủ**, không chỉ service |
| Metadata ownership cho danh sách dịch vụ | `service_id` trong một catalog | **Định danh** ổn định, có phạm vi tenant nếu cần |
| Ghép log sự kiện với thông tin trace | `trace_id` và đôi khi `span_id` | **Định danh sự kiện**; một trace có nhiều logs/spans |
| Bảng service dependency | `client × server × environment` | **Bộ nhãn quan hệ có hướng**; caller khác callee |
| Đếm log lỗi theo từng khoảng thời gian | `service × time bucket` | **Service identity + time bucket** sau khi đã tổng hợp |
| So deployment với biến động p95 | `service × environment × thời gian triển khai` | Thường cần **tương quan theo thời gian**, không ép equality join |

**Gợi ý thực hành:** viết grain và khóa dự kiến ngay trong mô tả panel hoặc tài liệu dashboard. Điều này đặc biệt quan trọng khi người khác thay query, thêm labels hoặc nhập dashboard sang môi trường khác.

## 3. Grafana nhận frames chứ không tự hiểu khóa nghiệp vụ

Grafana xử lý kết quả query thành **data frames**. Mỗi frame có fields, rows, kiểu dữ liệu và có thể có labels gắn vào series/field. **Join by field** là một transformation làm việc trên cấu trúc này; nó không tự hiểu `service="checkout"` là cùng một thực thể với `app_name="checkout-api"`.

| Thành phần | Vai trò | Điểm cần xác minh |
| --- | --- | --- |
| **Ref ID A, B, C** | Định danh query trong panel | Không đồng nghĩa tên field hay join key |
| **Field `Time`** | Timestamp của sample/row | Kiểu Time, múi giờ và độ chính xác |
| **Field `Value`** | Một kết quả số | Metric/đơn vị nào? A và B có thể cùng tên Value |
| **Field `service`** | Khóa nghiệp vụ trong table | Có phải field thật hay chỉ là label metadata? |
| **Labels** | Metadata như service, region, instance | Có cần chuyển sang fields hoặc tổng hợp trước? |
| **Field type** | Number, String, Time, ... | Hai khóa cùng kiểu chưa; các giá trị số có bị trả thành text không? |
| **Transformation output** | Frame(s) sau một bước | Có thay số rows, fields hoặc grain không? |

Ví dụ Prometheus có thể trả các series:

```text
Query A series:
  labels={environment="prod", service="checkout", instance="pod-1"}
  Time=10:05:00
  Value=65

Query A series:
  labels={environment="prod", service="checkout", instance="pod-2"}
  Time=10:05:00
  Value=55
```

Nếu muốn một hàng `checkout` với 120 requests/s, phải **tổng hợp theo service** ở nguồn hoặc qua bước có định nghĩa số học rõ, chứ không chỉ ẩn cột `instance`. Dùng Join theo Time tại 10:05 cũng chưa đưa hai series về cùng service.

### Dòng dữ liệu điển hình cho Table

```text
PromQL A/B (một giá trị/service)
  → xác minh frame/labels/Ref IDs
  → Labels to fields hoặc định dạng bảng nếu cần
  → chuẩn hóa field service và metric aliases
  → Join by field theo service
  → Add field from calculation / Organize fields
  → Table + units/thresholds/data links
```

Thứ tự này là **mẫu khái niệm**. Một số query đã trả field `service` sẵn nên không cần Labels to fields; một số phiên bản/panel yêu cầu bước Merge/chuẩn hóa khác. Quan trọng là **Inspect → Data** cho thấy đầu vào thật của mỗi bước phù hợp.

## 4. Chọn khóa theo thời gian: phải căn được mốc đo

Join theo `Time` phù hợp khi hai time series cần được so sánh ở **cùng thời điểm đánh giá** và đã giữ cùng định danh series. Nhưng hai time series có thể có timestamps khác nhau do scrape cadence, query step, offset, ingest trễ hoặc khác data source.

### 4.1. Cùng service nhưng timestamps không khớp

Query A:

| Time (UTC) | service | requests/s |
| --- | --- | ---: |
| 10:00:00 | checkout | 100 |
| 10:01:00 | checkout | 120 |
| 10:02:00 | checkout | 80 |

Query B:

| Time (UTC) | service | errors/s |
| --- | --- | ---: |
| 10:00:30 | checkout | 5 |
| 10:01:30 | checkout | 6 |
| 10:02:30 | checkout | 2 |

Nếu Join so timestamp theo **equality chính xác**, `10:00:00` không bằng `10:00:30`, nên không có hàng ghép hoàn chỉnh ở mốc đó. Một outer join có thể cho các hàng chỉ có một cột số; inner join có thể rỗng. Đừng tự điền 0 và gọi đó là “không có lỗi”.

### 4.2. Cùng timestamp nhưng khác service

Query A:

| Time | service | requests/s |
| --- | --- | ---: |
| 10:05 | checkout | 120 |
| 10:05 | inventory | 80 |

Query B:

| Time | service | errors/s |
| --- | --- | ---: |
| 10:05 | checkout | 6 |
| 10:05 | inventory | 2 |

Nếu join **chỉ theo Time**, mọi hàng đều mang khóa `10:05`; một phép join nhiều–nhiều theo đúng quan hệ có thể tạo 4 tổ hợp. Một cơ chế gộp frames khác có thể cho bảng khó đoán. **Time không phải khóa duy nhất** khi có nhiều service cùng thời điểm.

Khóa logic đúng trong ví dụ là **`(Time, service)`**, và thêm environment/region nếu nhiều nhóm tồn tại đồng thời.

### 4.3. Step, calculation window và time bucket khác nhau

- **Time range:** toàn khoảng From–To đang xem.
- **Step:** khoảng giữa những điểm đánh giá của range query, ví dụ 1 phút.
- **Rate window:** khoảng lịch sử của `rate(counter[5m])` hoặc `rate(counter[$__rate_interval])`.
- **Scrape interval:** nhịp Prometheus thu mẫu.
- **Time bucket:** khoảng gom sự kiện/giá trị trong nguồn SQL hoặc log metric.

Hai điểm cùng `Time = 10:05` nhưng một giá trị là `rate(...[5m])`, một giá trị là `increase(...[1h])` **không đại diện cho cùng đơn vị hay phạm vi thống kê**. Join cho đúng mốc nhưng phép tính hoặc so sánh tiếp theo vẫn có thể sai.

### 4.4. Khi timestamps lệch, xử lý ở đâu?

| Biện pháp | Khi phù hợp | Cần cảnh giác |
| --- | --- | --- |
| Query cả A/B trong cùng data source, cùng step/range | Hai metrics cùng cadence | Metric vẫn có thể thiếu samples hoặc nhãn khác |
| Tính tỷ lệ ngay trong PromQL cùng evaluation time | Muốn cùng thời điểm, cùng nhãn | PromQL vector matching cần đúng labels |
| **Resample** bằng Grafana server-side expressions khi được hỗ trợ | Hai series có timestamps khác, cần chuẩn hóa nhịp | Quy tắc fill/interpolation đổi ý nghĩa dữ liệu |
| **Time bucketing** tại SQL/LogQL/source | Dữ liệu sự kiện cần gom theo khoảng | Cùng timezone, ranh giới bucket và chính sách late events |
| Dùng **Instant** và join theo service/ID | Muốn Table tình trạng hiện tại | “Instant” không bảo đảm mọi source đều mới; kiểm tra freshness |
| Không join, đặt hai panels cạnh nhau | Khi không thể căn mốc tin cậy | Ghi rõ hai nguồn/timescale khác nhau |

**Đừng “căn” dữ liệu bằng cách bỏ field Time rồi join chỉ theo service** nếu bạn vẫn cần diễn giải thay đổi theo từng phút. Cách ấy có thể làm một giá trị 10:00 đi cùng một giá trị 10:15 mà không ai nhận ra.

### 4.5. Múi giờ và độ chính xác

Hai cột thời gian cùng hiển thị “10:05” có thể khác nhau vì timezone, giây/milliseconds hoặc ranh giới làm tròn. Ví dụ epoch timestamp milliseconds không tương đương số seconds có cùng chữ số. Với SQL, nên dùng timestamp chuẩn và quy tắc time bucket rõ ràng; với dashboard, lưu From–To tuyệt đối khi tái hiện sự cố. **Định dạng hiển thị giống nhau không chứng minh timestamp ở backend bằng nhau.**

## 5. Chọn khóa theo định danh: cùng thực thể hay cùng sự kiện?

Định danh hữu ích khi ta cần join metadata, lookup table, logs hoặc traces vào một bản ghi cụ thể. Tuy nhiên, tên hiển thị không phải lúc nào cũng là ID chuẩn.

### 5.1. Service ID và tên thân thiện

Bảng A (metrics đã chuẩn hóa):

| environment | service_id | requests/s |
| --- | --- | ---: |
| prod | svc-checkout | 120 |
| prod | svc-inventory | 80 |

Bảng B (danh mục):

| environment | service_id | owner_team | display_name |
| --- | --- | --- | --- |
| prod | svc-checkout | orders | Checkout API |
| prod | svc-inventory | stock | Inventory API |

Khóa logic là `(environment, service_id)`; trường `display_name` chỉ là tên người đọc. Nếu một môi trường staging cũng có service ID `svc-checkout`, join chỉ theo `service_id` có thể trộn metadata nếu các ID không duy nhất toàn cục.

### 5.2. Trace ID khác Span ID

Một **trace** chứa nhiều spans; mỗi span có định danh riêng trong trace. Logs của cùng request có thể ghi chung `trace_id` nhưng khác span hoặc event timestamp.

| Thông tin cần nối | Khóa thường phù hợp | Grain hậu join |
| --- | --- | --- |
| Một log chứa Trace ID tới trang trace Tempo | `trace_id`, đúng tenant/data source | **Liên kết tới một trace**, chưa phải một hàng/log |
| Bảng metadata ở cấp trace | `trace_id` với phạm vi tenant | Một hàng/trace nếu metadata duy nhất |
| Thông tin riêng của span | `trace_id + span_id` nếu nguồn cần phân biệt | Một hàng/span |
| Nhiều log events cùng trace | `trace_id` có thể lặp nhiều lần | Có thể một–nhiều, không tự là 1–1 |
| Metadata deployment | `environment + deployment_id` theo hệ thống | Một deployment; có thể nhiều services liên quan |

**Không lấy `service` làm khóa để ghép một metric aggregate với mọi trace của service**, rồi gọi kết quả là latency từng request. Metric tổng hợp và trace cá biệt có grain khác nhau; đa số tình huống nên **data link/drilldown** thay vì join trực tiếp.

### 5.3. ID cần có phạm vi, kiểu và vòng đời rõ ràng

Trước khi join theo ID, kiểm tra:

- ID có **duy nhất toàn cục** hay chỉ duy nhất trong một environment/tenant?
- ID là **string** hay **number**? `"0012"` và `12` có thể đại diện hai khóa khác nhau.
- ID có được **tái sử dụng** theo vòng đời deploy/restart không?
- ID có **null/empty** ở một trong hai phía không?
- ID có đồng nhất chữ hoa/thường và khoảng trắng không?
- Có nhiều bản ghi cùng ID do versioning/updates không? Nếu có, cần thêm **valid_from/effective_time** hoặc quy tắc chọn bản ghi đúng thời điểm.

Một phép join giữa metric hiện tại với **owner metadata của tháng trước** có thể được thực thi thành công nhưng vẫn gán sai nhóm phụ trách. **Khóa định danh phải phù hợp cả về thời hạn hiệu lực.**

## 6. Chọn khóa theo nhãn (labels): đúng bộ nhãn, đúng phạm vi

Metrics của Prometheus thường phân biệt series bằng **tên metric và một tập labels**. Loki cũng có stream labels; Tempo có resource/span attributes nhưng không nhất thiết tương ứng 1–1 với các label metric.

Giả sử hệ thống có hai môi trường, mỗi môi trường đều có service `checkout`:

| environment | service | requests/s |
| --- | --- | ---: |
| lab | checkout | 10 |
| prod | checkout | 120 |

Và một bảng tỷ lệ lỗi:

| environment | service | errors/s |
| --- | --- | ---: |
| lab | checkout | 1 |
| prod | checkout | 6 |

Nếu join chỉ theo `service`, phía A có hai hàng khóa checkout và B cũng có hai; cặp lab–prod có thể bị trộn hoặc nhân hàng. Khóa logic cần là **`(environment, service)`**.

### 6.1. Khi nào chỉ `service` là đủ?

Trong một dashboard đã **lọc environment=prod ở cả hai query**, nếu mỗi query trả **một hàng cho mỗi service** và cùng thời điểm đánh giá, Join theo `service` có thể đủ. Nhưng điều kiện này phải được ghi và kiểm chứng:

1. A và B **cùng lọc production**.
2. Labels bị loại như `instance`, `pod`, `route` đã được tổng hợp đúng.
3. Mỗi service chỉ có **một hàng** trên mỗi phía.
4. Hai query có cùng ngữ nghĩa thời gian và cùng tenant/data source context.

Nếu dashboard cho phép chọn `All environments`, hoặc một query quên lọc environment, **khóa chỉ service không còn đủ**.

### 6.2. Labels là metadata hay cột thật?

Ở một số formats, query Prometheus trả:

```text
Frame series:
  labels: environment="prod", service="checkout"
  field Time
  field Value
```

Trong Table sau một bước **Labels to fields**, nó có thể được biểu diễn thành:

| environment | service | Value |
| --- | --- | ---: |
| prod | checkout | 120 |

Nếu cần Join by field theo `service`, phải xác nhận `service` thực sự là field mà transformation nhìn thấy, không chỉ label metadata trong một series. **Labels to fields** hoặc Query Format có thể giúp chuyển đổi, nhưng hiệu ứng merge/nhiều frames tùy dữ liệu và phiên bản Grafana.

### 6.3. Đừng nhầm Label của dropdown với label backend

Trong Grafana variable:

```text
Name: app
Label: Dịch vụ
Selected Text: Checkout API
Selected Value: checkout
```

Query có thể dùng `service="${app}"` ở Prometheus, `service_name="${app}"` ở Loki và `resource.service.name="checkout"` ở Tempo. Chữ “Dịch vụ” trên dropdown không phải field để join, còn Text “Checkout API” không tự tương đương Value `checkout`.

Khi labels giữa nguồn khác tên hoặc khác hệ mã (`checkout` vs `checkout-api`), cần **bảng ánh xạ có kiểm chứng**. Thay nhãn UI không làm dữ liệu trở nên cùng định danh.

### 6.4. Nhãn nhiều chiều không luôn chỉ là phần trang trí

| Nhãn | Khi nên giữ trong khóa | Khi có thể tổng hợp |
| --- | --- | --- |
| `environment` | Khi so nhiều môi trường | Khi cả hai query đã lọc một environment |
| `cluster` | Khi service trùng tên giữa clusters | Khi mục tiêu là tổng hợp toàn region/cluster set |
| `region` | Khi cần điều tra chậm/lỗi theo địa lý | Khi mục tiêu thực sự là mức toàn service đa region |
| `route` | Khi cần lỗi theo endpoint | Khi muốn toàn service và cách aggregate đúng |
| `status` | Khi phân biệt các nhóm HTTP codes | Sau khi đã chọn đúng numerator/denominator |
| `instance`/`pod` | Khi điều tra một instance | Khi lấy metric cấp service, thường cần sum/aggregate |
| `tenant` | Khi có nhiều tenant, có ràng buộc truy cập | Chỉ được loại khi quyền và ngữ nghĩa cho phép |

**Giữ quá ít nhãn** có thể trộn thực thể; **giữ quá nhiều nhãn** có thể tạo nhiều rows/series không khớp khi join. Quy tắc chọn nhãn bắt đầu từ grain đích, không bắt đầu từ danh sách labels tình cờ có sẵn.

## 7. Khóa kết hợp và chuẩn hóa: một field đơn chưa chắc đủ

Một **composite key** là bộ giá trị cần cùng đúng mới xác định một thực thể/điểm đo, ví dụ:

```text
service-level snapshot: (environment, cluster, service)
time series point:     (environment, service, Time)
service dependency:    (environment, client, server)
span:                  (tenant, trace_id, span_id)
```

Trong SQL, join nhiều cột bằng `ON A.env=B.env AND A.service=B.service` là biểu thức bình thường. Nhưng **Join by field** trong Grafana có giao diện/modes khác nhau theo phiên bản; không nên giả định luôn có khả năng chọn nhiều fields làm composite key trực tiếp.

### 7.1. Ví dụ SQL join theo hai cột

Giả sử hai bảng SQL `service_requests` và `service_errors` đã được tổng hợp cùng cửa sổ:

```sql
SELECT
    a.environment,
    a.service,
    a.requests_per_sec,
    b.errors_per_sec
FROM service_requests AS a
LEFT JOIN service_errors AS b
  ON a.environment = b.environment
 AND a.service = b.service
WHERE a.environment = 'lab';
```

Đây là SQL minh họa: bảng và fields phải tồn tại thực tế, data source/plugin phải hỗ trợ SQL. **LEFT JOIN** giữ các hàng từ A và có thể để `errors_per_sec` là null khi B không có hàng khớp. Nó không có nghĩa null = 0 lỗi.

### 7.2. Nếu Grafana chỉ thuận tiện join bằng một field

Có thể xử lý **tại nguồn** để trả một định danh chuẩn và duy nhất trong phạm vi cần xem, ví dụ:

```text
key = encode(environment, cluster, service)
```

Một cách ghép chuỗi ngây thơ như `env + "/" + service` có thể trùng nếu các thành phần chứa ký tự phân cách. Nếu dùng cách này, cần một quy ước escaping/encoding được kiểm soát, hoặc tận dụng một ID có sẵn do hệ thống danh mục quản lý.

**Không nối các field bằng một string tùy tiện rồi cho rằng đã giải quyết uniqueness.** Trước và sau khi tạo khóa, kiểm tra xem hai bộ tuple khác nhau có cùng key hay không; theo dõi null, khoảng trắng, chữ hoa/thường và phiên bản quy tắc chuẩn hóa.

### 7.3. Normalize trước Join, nhưng không làm mất ý nghĩa

Những sai khác thường gặp:

| Dữ liệu A | Dữ liệu B | Có nên tự coi giống nhau? |
| --- | --- | --- |
| `checkout` | `Checkout` | Chỉ khi hợp đồng định danh xác nhận không phân biệt hoa/thường |
| `checkout ` | `checkout` | Có thể trim khi nguồn khẳng định khoảng trắng không có ý nghĩa |
| `prod` | `production` | Cần mapping chính thức, không suy đoán |
| `01` | `1` | Không tự ép kiểu nếu ID có số 0 ở đầu có ý nghĩa |
| `svc-checkout` | `checkout` | Cần danh mục định danh/alias |
| `1700000000` (seconds) | `1700000000000` (milliseconds) | Phải đổi đúng đơn vị timestamp |

Normalize sai còn nguy hiểm hơn không join được, vì nó có thể gộp **hai thực thể thực tế khác nhau** mà không báo lỗi.

## 8. Kiểm tra cardinality: 1–1, 1–n hay n–n?

Khi Join, số rows đầu ra phụ thuộc số bản ghi có cùng khóa ở mỗi phía.

### 8.1. Một–một (1–1): lý tưởng cho bảng một hàng/service

| A | B | Kết quả mong muốn |
| --- | --- | --- |
| một hàng `checkout` có requests/s | một hàng `checkout` có errors/s | một hàng `checkout` có cả hai số |

Điều kiện là **mỗi key chỉ xuất hiện một lần ở A và một lần ở B** trong phạm vi so sánh.

### 8.2. Một–nhiều (1–n): có thể đúng nhưng đổi grain

A:

| service | requests/s |
| --- | ---: |
| checkout | 120 |

B:

| service | route | errors/s |
| --- | --- | ---: |
| checkout | /orders | 4 |
| checkout | /payments | 2 |

Join chỉ theo `service` trong mô hình quan hệ 1–n sẽ gán requests/s = 120 vào **hai hàng**. Nếu sau đó cộng cột requests/s, kết quả thành 240 req/s dù tổng nguồn là 120. Sai không nằm ở Query A mà ở việc **nhân giá trị tổng cấp service qua các rows cấp route**.

Giải pháp tùy câu hỏi:

- Nếu muốn một hàng/service: **tổng hợp B theo service trước Join**.
- Nếu muốn một hàng/route: cần A cũng có metric theo route hoặc quy tắc phân bổ có cơ sở; không dùng requests/s toàn service làm requests/s của từng route.
- Nếu mục tiêu là tìm route gây lỗi: giữ B theo route trong một bảng riêng và link drilldown.

### 8.3. Nhiều–nhiều (n–n): cảnh báo mạnh

A có 3 rows của checkout (theo pod), B có 4 rows checkout (theo route). Join chỉ theo service theo ngữ nghĩa quan hệ có thể có tới **3 × 4 = 12 tổ hợp** cho cùng một service. Các implementation có thể xử lý/giới hạn trường hợp này khác nhau, nhưng **không còn là bảng một hàng/service**.

Không tự chữa bằng `Distinct`, xóa các rows trùng hoặc Limit đến 1 hàng. Những thao tác đó có thể che việc chọn sai grain và khiến phép tính dựa trên hàng được chọn tùy ý.

### 8.4. Một kiểm tra cụ thể trước Join

| Kiểm tra | Tại sao cần |
| --- | --- |
| Đếm rows tổng và số khóa phân biệt ở A/B | Phát hiện khóa bị lặp |
| Tìm khóa có nhiều hơn một row | Chỉ ra many-to-many/one-to-many |
| Xem khóa có null hay thiếu | Tránh match sai hoặc mất hàng |
| So tổng values trước/sau | Phát hiện nhân đôi tổng do Join |
| Xem ít nhất hai environments/services | Phát hiện trộn phạm vi |
| Ghi grain đầu vào và đầu ra | Không gọi nhầm từng route là từng service |

Nếu một metric có đơn vị `requests/s` trước Join, tổng cột đó **không nhất thiết giữ nguyên** sau Join 1–n. Đừng dùng bản tổng sau Join làm KPI toàn hệ thống mà không kiểm tra nhân bản.

## 9. Inner join, outer join và giá trị thiếu

Kiểu join quyết định những rows **không có khóa tương ứng** được giữ hay bị loại. Trong Grafana, **Join by field** có thể cung cấp các chế độ như Inner và Outer cho time series hoặc tabular data tùy phiên bản. Hãy kiểm tra lựa chọn hiện có và kết quả thực tế.

### 9.1. Ví dụ thiếu dữ liệu một phía

Query A:

| service | requests/s |
| --- | ---: |
| checkout | 120 |
| inventory | 80 |
| catalog | 200 |

Query B:

| service | errors/s |
| --- | ---: |
| checkout | 6 |
| inventory | 2 |

**Inner join** theo service thường chỉ giữ checkout, inventory:

| service | requests/s | errors/s |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| inventory | 80 | 2 |

**Outer join** phù hợp có thể giữ catalog:

| service | requests/s | errors/s |
| --- | ---: | ---: |
| checkout | 120 | 6 |
| inventory | 80 | 2 |
| catalog | 200 | — |

**Không có errors/s cho catalog không tự bằng 0 errors/s.** Nó có thể do counter không được instrument, thiếu series sau filter hoặc sự cố thu thập.

### 9.2. Khi nào dùng inner?

Dùng inner khi câu hỏi thực sự chỉ xét các thực thể có dữ liệu đầy đủ ở **cả hai phía** và việc loại hàng được chấp nhận, ví dụ một phân tích ngoại tuyến đòi hỏi có đầy đủ hai phép đo. Nhưng dashboard sức khỏe hệ thống cần thường xuyên nhìn ra **đối tượng thiếu telemetry**; inner join có thể xóa mất đúng hàng cần cảnh báo.

### 9.3. Khi nào dùng outer?

Dùng outer khi muốn thấy những thực thể có ở một nguồn nhưng không có ở nguồn khác. Sau Join, cần:

- Hiển thị ô null/No data **riêng với số 0**.
- Kiểm tra phép chia/calc khi tử hoặc mẫu vắng mặt.
- Dùng một danh mục dịch vụ độc lập với telemetry nếu cần giữ **mọi service được kỳ vọng**, kể cả khi cả A/B đều thiếu.
- Xác minh một null ở giá trị số có nghĩa gì; có trường hợp null do **không khớp key**, có trường hợp do **query trả sample null**, hai lý do khác nhau.

### 9.4. Outer join không giải quyết duplicate key

Outer có thể giữ thêm các keys không khớp, nhưng không biến một join n–n thành 1–1. Trước khi chọn inner/outer, **đưa hai phía về đúng grain**. Không chọn outer chỉ vì bảng trông đủ hàng hơn.

### 9.5. Missing không đồng nghĩa 0 hay error

| Trạng thái | Diễn giải |
| --- | --- |
| **0 được đo** | Có dữ liệu và giá trị thực bằng 0 theo phép tính |
| **Null trong hàng sau outer join** | Không có giá trị tương ứng ở phía được ghép hoặc dữ liệu gốc null |
| **Query không trả series** | Không có kết quả cho selector/time range; nguyên nhân cần điều tra |
| **Query error/timeout/permission** | Không thể truy vấn được, không đồng nghĩa metric bằng 0 |
| **0/0 trong tỷ lệ** | Phép chia không xác định, không phải tỷ lệ 0% |

Nếu field option `No value` hiện “—”, đó là **chữ hiển thị**. Nó không làm query upstream đúng hơn và không tự sửa điều kiện join. Cần có panel kiểm tra scrape/freshness hoặc logs lỗi truy vấn khi dashboard dùng để trực vận hành.

## 10. Prometheus có vector matching riêng: không nhầm với Join by field

Nhiều phép ghép metrics đơn giản **không cần** kéo hai query độc lập về Grafana rồi Join. PromQL có cơ chế **vector matching** khi thực hiện các toán tử giữa instant vectors: các series được ghép dựa trên bộ labels và các từ khóa như `on(...)`, `ignoring(...)` hoặc các group modifiers phù hợp.

### 10.1. Tỷ lệ 5xx: ghép theo environment và service tại nguồn

Giả sử backend có counter `http_requests_total` với labels `environment`, `service`, `status`. Với SLI cấp service/environment:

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

Ý nghĩa:

- Tử số là **HTTP 5xx responses/s** đã tổng hợp theo environment/service.
- Mẫu số là **tất cả HTTP responses/s** ở cùng nhóm.
- `on(environment, service)` chọn **bộ labels dùng để match**; `status` đã được tổng hợp khỏi cả hai bên.
- Kết quả là tỷ lệ 0–1 khi match được series và mẫu số hợp lệ.

Trước khi dùng thực tế, cần kiểm tra counter/labels có tồn tại và định nghĩa “tất cả request” của mẫu số có giống tập response của tử số không. Nếu không có series tử số cho một service, toán tử vector có thể **không trả series kết quả** cho service ấy: điều đó **không tự là 0%**.

**Lợi ích:** Prometheus tính tỷ lệ theo các series đã được match ở backend, tránh phải Join hai tables rồi chia tại panel. Kết quả có thể được dùng lại ở dashboard/alerting theo kiến trúc được phép.

### 10.2. `on`, `ignoring` và việc mất nhãn

| Cú pháp PromQL | Ý nghĩa khái niệm | Điều cần cảnh giác |
| --- | --- | --- |
| `on(service)` | Chỉ dùng label `service` để match | Sai khi có cùng service ở nhiều environments/regions |
| `on(environment, service)` | Match theo cả môi trường và dịch vụ | Phù hợp khi một series/nhóm ở mỗi phía sau aggregation |
| `ignoring(status)` | Bỏ `status` khỏi bộ labels được xét khi match | Vẫn phải kiểm soát các nhãn khác như instance, region |
| `group_left` / `group_right` | Chỉ định một quan hệ 1–n/n–1 trong những toán tử vector phù hợp | Không phải phép “cho phép join mọi tổ hợp n–n” |

Ví dụ: Query A còn label `instance`, Query B đã tổng hợp chỉ theo `service`. Phép chia trực tiếp có thể không match vì label sets khác, hoặc có nhiều series một phía. Cần xác định grain mong muốn và **aggregate nhất quán**; không thêm `group_left` chỉ để hết lỗi mà chưa hiểu số lượng series.

### 10.3. Many-to-many matching không phải vấn đề trình bày

PromQL thường yêu cầu tính duy nhất phù hợp của các nhóm series trong vector matching; những quan hệ many-to-many không hợp lệ trong các toán tử số học so khớp có thể báo lỗi. Đây là **tín hiệu mô hình dữ liệu không rõ**, không nên lách bằng cách xóa nhãn tùy tiện.

Nếu dữ liệu theo `instance` ở A và theo `route` ở B, trước tiên phải chọn câu hỏi: tỷ lệ lỗi cấp service, cấp instance hay cấp route? Nếu là cấp service, aggregate cả hai phía về `sum by(environment,service)` rồi tính. Nếu là cấp route, cần cùng nhãn route và tập sự kiện tương thích ở cả hai phía.

### 10.4. Khi nào chọn PromQL, khi nào Grafana Join?

| Tình huống | Lựa chọn ưu tiên để cân nhắc |
| --- | --- |
| Tỷ lệ hai counters cùng Prometheus, cùng thời điểm và labels | **PromQL vector matching** tại nguồn |
| Một bảng ghép p95, RPS, metadata owner từ các query khác nhau | **Grafana transformations** hoặc nguồn bảng trung gian |
| SQL tables có khóa liên hợp và điều kiện join phức tạp | **SQL JOIN** tại nguồn |
| Metrics cấp service và logs raw nhiều dòng | **Data link/Explore**, không mặc định join |
| Căn hai series có timestamps lệch | **Resample/normalize time** theo cơ chế phù hợp trước khi tính |
| Cần logic dùng cho alert rule | Định nghĩa từ **data source query/server-side expressions** tương thích alerting, không phụ thuộc panel-only transformation |

Một công thức có thể thực hiện ở nhiều tầng; chọn tầng phù hợp với **ngữ nghĩa, khả năng tái sử dụng, quyền, tải và alerting**, không chỉ với số bước ít nhất trên giao diện.

## 11. Thực hành Join by field trong Grafana: bảng dịch vụ hiện tại

Mục tiêu: một **Table**, mỗi row một service trong `lab`, gồm requests/s, errors/s và tỷ lệ lỗi. Cách ít gây nhầm về thời gian là dùng các **Instant queries** được đánh giá tại cùng thời điểm để lấy một giá trị mỗi service, sau đó Join theo `service`.

### 11.1. Query A: requests/s

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

### 11.2. Query B: HTTP 5xx/s

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="lab",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

Hai truy vấn có **cùng bộ lọc environment** và được aggregate thành **một series/service** theo logic metric. Để minh họa kết quả khi đủ dữ liệu:

| service | A: requests/s | B: errors/s | B/A |
| --- | ---: | ---: | ---: |
| checkout | 120 | 6 | 5% |
| inventory | 80 | 2 | 2,5% |
| payment | 30 | 0,6 | 2% |

Đây là số ví dụ. Muốn tính số liệu thực, phải xác nhận metric và dữ liệu được instrument.

### 11.3. Pipeline có kiểm chứng

```mermaid
flowchart LR
    A["A Instant: rate all requests"] --> L["Expose service as field"]
    B["B Instant: rate 5xx requests"] --> L
    L --> J["Join by field: service"]
    J --> C["Calculate B/A"]
    C --> O["Organize: tên, đơn vị, cột"]
    O --> D["Table + drilldown"]
```

Các bước:

1. Tạo **Table** panel, chọn đúng Prometheus data source UID.
2. Chạy A/B trong **Explore** trước, xác minh các labels `service` và values có nghĩa.
3. Chọn query options phù hợp với **Instant**; kiểm tra panel nhận **một giá trị mỗi service**, không phải hàng trăm timestamps.
4. Dùng **Labels to fields** hoặc query format thích hợp khi cần biến `service` từ series label thành **field**; ghi lại output thực.
5. Phân biệt hai fields giá trị bằng alias/định dạng dữ liệu: `requests_per_sec` và `errors_per_sec`. Tên mặc định có thể là `Value`, `Value #A`... tùy plugin.
6. Chọn **Join by field** theo `service` sau khi xác minh các frames có field này. Chọn inner/outer có chủ đích.
7. Dùng **Add field from calculation** sau Join cho `errors_per_sec / requests_per_sec`, đặt tên `error_ratio`.
8. Dùng **Organize fields** sau khi tính để đổi tên/sắp thứ tự/ẩn những fields không cần trình bày.
9. Đặt units: requests/s, errors/s và **Percent (0.0–1.0)** cho error_ratio.
10. Mở **Inspect → Data** và Query Inspector, xác minh hai services có Values khác nhau và tổng rows không bị nhân.

Đây là **quy trình định hướng**, không cam kết tên trường/mode Join giống nhau ở mọi phiên bản. Nếu một transformation trả số frames/fields không đúng dự kiến, cần xem output của bước đó trước khi tiếp tục.

### 11.4. Khi Join theo Time thay vì service sẽ xảy ra gì?

Nếu A/B đều Instant tại cùng timestamp, mọi service có thể mang **cùng mốc Time**. Join theo Time có thể ghép chéo dịch vụ hoặc gộp series không đúng khóa; kết quả có thể trông như “một hàng có nhiều cột” nhưng không bảo toàn từng service. Với bảng ở mục này, **service** mới là đơn vị tương ứng; Time dùng để chỉ thời điểm đánh giá, không đủ để phân biệt hàng.

### 11.5. Phát hiện một bước làm mất khóa

Giả sử bạn đặt **Organize fields** để ẩn/xóa `service` trước Join. Sau đó Join không còn field khóa. Nếu đặt **Filter fields by name** chỉ giữ `Value` trước phép tính thì hai fields số có thể không còn phân biệt được. Thứ tự tốt là:

```text
Query → normalize/expose keys → Join → Calculation
      → Organize/Filter cuối → Sort/Limit khi cần
```

Nếu cần Top 3 dịch vụ theo error_ratio, **Sort giảm dần trước rồi Limit 3**. Đảo Limit trước Sort có thể loại dịch vụ lỗi cao ngay từ đầu.

### 11.6. Cấp service không phải cấp route

Nếu thay Query B thành `sum by(service,route)` nhưng A vẫn `sum by(service)`, Join chỉ theo service có thể nhân một requests/s toàn service qua nhiều routes. Khi đó B/A **không phải tỷ lệ lỗi của từng route** vì mẫu số chưa theo route. Phải aggregate B về service hoặc thu một denominator đúng cấp route.

## 12. Ghép logs và traces: dùng khóa sự kiện, giữ ngữ cảnh

Prometheus metrics thường tổng hợp một quãng thời gian/nhiều requests. Loki chứa logs, còn Tempo chứa traces/spans. Dữ liệu từ ba nguồn khác grain nên trước khi Join phải hỏi: **người trực cần một bảng chung, hay cần điều hướng đến bằng chứng chi tiết?**

### 12.1. LogQL: có trace ID thì có thể liên kết

Giả sử logs JSON của checkout có các trường `trace_id`, `span_id`, `route`, `status` và `duration_ms`, với nhãn Loki `service_name`:

```logql
{service_name="checkout", environment="lab"}
  | json
  | status >= 500
```

Query là ví dụ; pipeline parsing, trường `status` và phép so sánh phải được kiểm tra trên LogQL/nguồn log thực tế. Một dòng log có `trace_id` hợp lệ có thể đặt **data link sang Tempo** để mở trace đó.

Không nên Join hàng triệu log events với **một hàng request rate** của checkout chỉ theo `service`: phép ghép sẽ sao chép giá trị tổng vào nhiều hàng log, gây hiểu nhầm rằng mỗi log chứa 120 requests/s “của riêng nó”.

### 12.2. Tempo: trace và span có định danh khác nhau

Một truy vấn TraceQL ví dụ trong môi trường được hỗ trợ:

```traceql
{ resource.service.name = "checkout" }
```

Kết quả tìm traces có thể bao gồm Trace IDs và các trường khác tùy data source/version. Để ghép **log cụ thể** với **span cụ thể**, một bộ khóa có thể là `(trace_id, span_id)` nếu các trường đó được cả hai bên ghi đúng; còn muốn mở toàn trace từ log, `trace_id` thường đủ cho **liên kết điều hướng** trong đúng tenant/backend.

Một trace có thể chứa nhiều spans; một span có thể phát nhiều log events; join theo trace_id có thể là 1–n hoặc n–n. **Giá trị thời gian của các spans cũng khác time bucket của metric**, không tự căn bằng equality.

### 12.3. Khi muốn liên kết metrics tới logs theo thời gian

Có hai hướng:

- **Tương quan bằng dashboard:** chọn khoảng Time series error rate tăng, giữ From–To và lọc service/environment ở Loki Explore. Đây thường là cách đơn giản, ít làm sai grain.
- **Tổng hợp logs thành metric trước:** đếm log events theo cùng service/time bucket rồi đặt cạnh metric, nhưng chỉ khi định nghĩa rõ sự kiện, nhãn và cửa sổ, và hiểu rằng **log lines không mặc định bằng requests**.

Ví dụ LogQL metric query đếm các log lines chứa `timeout` trong 5 phút:

```logql
sum by (service_name) (
  count_over_time(
    {environment="lab", service_name="checkout"} |= "timeout" [5m]
  )
)
```

Giá trị là **số dòng log trong cửa sổ 5 phút** (theo semantics của query), không phải calls/s. Nếu muốn so với request rate, phải xử lý **khác biệt đơn vị, thời điểm và cửa sổ**, không đem chia hai đại lượng không tương thích.

### 12.4. Trace sampling và missing data

Traces có thể sampling, context propagation không đầy đủ hoặc retention ngắn; việc không có trace khớp tại thời điểm lỗi **không chứng minh request không tồn tại**. Không dùng số traces tìm được làm denominator của tổng requests nếu chưa xác minh coverage/sampling. Khi cần thống kê toàn traffic, ưu tiên metrics được instrument phù hợp.

### 12.5. Điều kiện tối thiểu của cross-source Join

| Điều kiện | Cần trả lời |
| --- | --- |
| **Cùng thực thể/sự kiện** | Có ID được chuẩn hóa giữa hai nguồn không? |
| **Cùng phạm vi** | Tenant, org, environment và data source có đúng không? |
| **Cùng thời gian hiệu lực** | Event time, ingest time, Time bucket có tương thích không? |
| **Cardinality** | Một trace có mấy logs/spans? Một service có mấy requests? |
| **Độ bao phủ** | Có sampling, missing logs, line limit, retention? |
| **Kiểu và đơn vị** | ID string, duration ns/ms/s, count vs rate? |
| **Mục tiêu** | Cần tính số liệu chung hay chỉ mở drilldown? |

Nếu câu trả lời không rõ, **đừng ép join** chỉ vì có một field tên giống nhau. Một link đúng context thường trung thực hơn một Table ghép sai.

## 13. Sau Join còn phải chọn phép tính theo đúng grain

Một phép Join có đúng khóa nhưng **phép tính tiếp theo sai** vẫn cho bảng sai. Đặc biệt, tỷ lệ, trung bình, percentile và các phép tổng hợp theo thời gian có các quy tắc khác nhau.

### 13.1. Tỷ lệ lỗi: tử và mẫu phải cùng tập sự kiện

Giả sử Table sau Join có:

| service | requests_per_sec | errors_per_sec | error_ratio |
| --- | ---: | ---: | ---: |
| checkout | 120 | 6 | 0.05 |
| inventory | 80 | 2 | 0.025 |

Công thức tính:

\[
\text{error ratio}=
\frac{\text{HTTP 5xx responses/s}}{\text{all HTTP responses/s}}.
\]

Điều kiện để số `0.05` thực sự là **5%**:

- Tử số/mẫu số được đo trong **cùng service, environment, time window**.
- Cùng một định nghĩa sự kiện, ví dụ cùng nhóm HTTP responses.
- Mẫu số dương và đủ dữ liệu.
- Không nhân rows do Join.
- Cả hai fields đều có kiểu Number, không phải strings được định dạng có dấu phần trăm.

**Field options** có thể định dạng `0.05` thành 5% nhưng không sửa được trường hợp tử số đến từ lab còn mẫu số đến từ prod.

### 13.2. Trung bình các tỷ lệ khác tỷ lệ của tổng

Hai khoảng thời gian minh họa:

| Phút | Requests | Errors | Error ratio |
| --- | ---: | ---: | ---: |
| 10:00–10:01 | 10 | 1 | 10% |
| 10:01–10:02 | 1.000 | 20 | 2% |

Lấy **Mean** của hai tỷ lệ:

\[
\frac{10\%+2\%}{2}=6\%.
\]

Tỷ lệ trên toàn bộ requests:

\[
\frac{1+20}{10+1000}
=\frac{21}{1010}\approx2.08\%.
\]

Hai kết quả trả lời **hai câu hỏi khác nhau**. Nếu mục tiêu là tỷ lệ errors trên tất cả requests trong hai phút, phải tính từ **tổng errors / tổng requests** hoặc counter increases phù hợp. Nếu muốn trung bình số học của tỷ lệ theo từng phút, 6% là kết quả của định nghĩa đó. **Không chọn phép Reduce Mean chỉ vì dữ liệu ở bước trước đã ở dạng tỷ lệ.**

### 13.3. P95 không cộng hoặc trung bình đơn giản

Nếu có p95 latency theo từng pod, không thể tính p95 toàn service bằng trung bình các p95. Với classic histogram, cần tổng hợp buckets có label `le` phù hợp, rồi dùng `histogram_quantile` trên phân bố đã tổng hợp. Nếu chưa có dữ liệu phân bố gốc, không thể tái dựng chính xác p95 toàn service chỉ từ các p95 thành phần.

Một bảng Join theo service có thể đặt **p95 và requests/s cạnh nhau** để đọc, nhưng đó không phải tín hiệu rằng có thể lấy hai số đem cộng/chia.

### 13.4. Rate và count có đơn vị khác nhau

Ví dụ:

```promql
rate(http_requests_total{service="checkout"}[5m])
```

trả tốc độ trung bình/giây theo series, còn:

```promql
increase(http_requests_total{service="checkout"}[5m])
```

trả lượng tăng counter **ước lượng trong 5 phút** theo series. Cả hai đều cần xử lý counter reset theo semantics PromQL. Một phép Join ở cùng timestamp không biến rate thành count. Nếu muốn so trong Table, đặt tên/đơn vị riêng hoặc đổi về cùng đại lượng một cách có chủ đích.

### 13.5. Thứ tự Reduce và Join cũng thay đổi ý nghĩa

Với hai range queries A và B:

```text
Phương án A:
  Giảm A và B về một giá trị/service
  → Join theo service
  → Calculate lỗi / tổng

Phương án B:
  Căn service + Time
  → Calculate ratio ở từng timestamp
  → Reduce Mean của ratio
```

Phương án A có thể tính tỷ lệ từ tổng/tốc độ đã được định nghĩa theo window; B có thể tính trung bình tỷ lệ ở từng mốc. Không coi hai pipeline tương đương khi traffic biến động. Bắt đầu bằng yêu cầu thống kê, rồi mới chọn khóa và thứ tự các transformations.

## 14. Kiểm chứng đầu vào/đầu ra của Join trong từng bước

Một bảng sau Join có nhiều cột không đồng nghĩa các cột đã được ghép đúng. Quy trình kiểm tra nên có một **hợp đồng dữ liệu** trước và sau từng bước.

### 14.1. Bảng hợp đồng

| Giai đoạn | Input có thể chứa gì | Output cần đạt | Tiêu chí |
| --- | --- | --- | --- |
| Query A/B | Time, Value, labels `service`, `environment` | Một giá trị cho mỗi service hoặc series theo mốc | Cùng phạm vi/time semantics |
| Normalize | Labels metadata, tên field mặc định | Field `service`, cột rate được đặt tên rõ | Field type và Value đúng |
| Join | A và B đã có key phù hợp | Một hàng/service với cả hai rates | Không mất/nhân hàng ngoài ý định |
| Calculation | `requests_per_sec`, `errors_per_sec` | Field `error_ratio` | Công thức/zero denominator đúng |
| Organize | Bảng đã tính | Cột có tên, thứ tự và unit dễ đọc | Không xóa key còn cần cho link |
| Sort/Limit | Field `error_ratio` kiểu Number | Danh sách ưu tiên theo tỷ lệ | Sort trước Limit |
| Data link | Service ID, environment, Time | URL đến đúng đối tượng | Không lẫn nguồn, tenant hoặc thời điểm |

### 14.2. Cách kiểm tra trên giao diện

1. Mở query A rồi B trong **Explore** để hiểu giá trị gốc và labels.
2. Trong panel, mở **Inspect → Data** hoặc công cụ tương đương để xem frames **trước/sau transformations** nếu phiên bản hỗ trợ.
3. Tạm disable những transformations **sau** bước đang kiểm tra hoặc dùng một bản panel lab, tránh làm gián đoạn dashboard production.
4. Ghi số frames, số rows, kiểu fields, các trường khóa và danh sách keys được trả về.
5. Lấy hai trường hợp cụ thể: `checkout` và `inventory`, đối chiếu giá trị từ từng query với bảng Join.
6. Thử ít nhất một khóa **thiếu ở B** và một khóa **trùng** để xem kết quả có bị mất/nhân.
7. Mở data link ở từng hàng để xác nhận đúng Value service, environment và From–To.

Đừng đoán rằng giao diện tên “Join by field” tự suy tất cả labels thành composite key. Xem cấu trúc frame thực tế và **một bộ dữ liệu có kết quả tính bằng tay**.

### 14.3. Bộ dữ liệu đối chứng tối thiểu

| Tình huống | Vì sao cần kiểm thử |
| --- | --- |
| Hai services khác nhau cùng timestamp | Phát hiện join nhầm chỉ theo Time |
| Một service ở lab và prod | Phát hiện join thiếu environment |
| Một service có nhiều pods | Phát hiện join sai grain/nhân rows |
| Một service có A nhưng không có B | So inner/outer và trạng thái null |
| Hai queries lệch timestamps 30 giây | Kiểm tra time alignment |
| Một hàng mẫu số requests/s = 0 | Kiểm tra tỷ lệ không xác định |
| Một ID có số 0 đầu hoặc viết hoa khác nhau | Kiểm tra normalize/kiểu khóa |
| Log và trace có cùng trace ID nhưng nhiều spans | Phát hiện many-to-one/one-to-many |

Một ví dụ chỉ có hai hàng đầy đủ, khóa duy nhất, timestamps giống nhau sẽ không làm lộ phần lớn các lỗi trên.

## 15. Hiệu năng, quyền và provisioning

### 15.1. Join ở nguồn để giảm dữ liệu khi phù hợp

Nếu SQL có hàng triệu events, một `JOIN` và `GROUP BY` đúng khóa ở backend có thể giảm rất nhiều dữ liệu phải truyền vào Grafana. Nếu cần tỷ lệ hai Prometheus counters, một PromQL expression phù hợp cũng thường hiệu quả và dễ tái sử dụng hơn hai query độc lập cộng nhiều panel transformations.

Tuy nhiên, **không có quy tắc tuyệt đối “join tại nguồn luôn nhanh hơn”**: hiệu năng còn phụ thuộc indexes, cardinality, query planner, dữ liệu cross-source, remote reads và caching. Quan trọng hơn là **không làm sai grain để tối ưu**.

### 15.2. Chọn đúng field khóa tránh nổ số hàng

Với `n_A(k)` rows ở A và `n_B(k)` rows ở B cùng key `k`, một join many-to-many theo ngữ nghĩa quan hệ có thể có tới `n_A(k) × n_B(k)` rows cho key ấy. Một dashboard bị chậm đột ngột sau khi thêm Join có thể là dấu hiệu **cardinality đang nhân lên**, không nhất thiết Prometheus/Loki/Tempo gặp lỗi.

Kiểm tra:

- Query đã aggregate về grain cần dùng trước Join chưa?
- Có khóa nhiều chiều còn thiếu environment/cluster/route không?
- Có quá nhiều series do labels cardinality cao như pod, path có ID hay trace ID không?
- Có cần Table Top N trước khi mở bản chi tiết nhiều rows không?
- Có đang dùng auto-refresh quá nhanh trên một join nặng không?

### 15.3. Khóa nhạy cảm và đa tenant

Một biến dashboard `tenant`, một field `customer_id` hoặc một link mang `trace_id` **không phải ranh giới bảo mật**. Người dùng phải được cấp quyền đúng tại Grafana, data source và backend. Không join hoặc chia sẻ chéo tenant dựa trên ID giống nhau; tenant/environment có thể cần nằm trong khóa và trong policy truy vấn.

Không nhúng token, API keys, credentials hoặc thông tin riêng tư vào các fields/URLs chỉ để tiện Join. Với logs/traces chứa nội dung nhạy cảm, tuân thủ chính sách truy cập và redaction của tổ chức.

### 15.4. Provisioning và tính bền của schema

Khi dashboard được quản lý bằng JSON/provisioning hoặc version control:

- Giữ đúng data source UIDs và quyền truy vấn ở môi trường đích.
- Kiểm tra lại Query Format và cách biểu diễn labels thành fields sau khi import hoặc nâng cấp Grafana/plugin.
- Giữ tên field/alias ổn định nếu Join/Calculation/overrides tham chiếu chúng.
- Nếu key logic được tạo bằng transformation hoặc query, ghi rõ **quy tắc tạo ID** và phiên bản hợp đồng dữ liệu.
- Xác minh các mode Join như Inner/Outer/Time series/Tabular mà instance thực sự hỗ trợ.
- Đọc một bộ kết quả mẫu sau deploy, không chỉ kiểm tra dashboard import thành công.

Một lần import thành công không bảo đảm một phép Join sẽ giữ nguyên số rows, đúng khóa hoặc đúng đơn vị. Một thay đổi tên label từ `service` sang `service_name` đủ làm các bước phụ thuộc field cũ thất bại.

## 16. Kịch bản điều tra: cùng tên dịch vụ giữa lab và production

**Bối cảnh giả định:** dashboard vận hành muốn so request rate và 5xx rate của checkout. Người tạo query A lọc `environment="prod"`, nhưng query B quên bộ lọc environment và giữ cả lab/prod.

### 16.1. Dữ liệu thực tế trong ví dụ

Query A:

| environment | service | requests/s |
| --- | --- | ---: |
| prod | checkout | 120 |

Query B:

| environment | service | errors/s |
| --- | --- | ---: |
| lab | checkout | 1 |
| prod | checkout | 6 |

**Tỷ lệ lỗi của production phải là `6/120 = 5%`**, không phải `1/120 ≈ 0,83%`.

### 16.2. Sai lầm khi chọn key

Nếu join chỉ theo `service`, có thể tồn tại **hai matches** ở B cho hàng A: `checkout/lab` và `checkout/prod`. Một implementation có thể làm số rows nhân lên hoặc chọn/gộp theo cơ chế riêng; trong mọi trường hợp, khóa service **không đủ để bảo đảm chỉ lấy 5xx của prod**. Nếu bảng sau đó áp Reduce/Limit hoặc hiển thị một row “checkout” không rõ environment, người trực có thể vô tình xem một tỷ lệ bị tính từ hai môi trường khác nhau.

### 16.3. Sửa từ câu hỏi nghiệp vụ

Yêu cầu rõ: “Một hàng cho **checkout tại production, trong cùng evaluation window**.”

Có hai cách hợp lý:

**Cách 1 — Lọc cả A và B cùng production**, aggregate theo `service`, rồi Join theo service khi mỗi phía chỉ còn một hàng:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
```

**Cách 2 — Giữ nhiều môi trường**, aggregate và Join theo khóa logic `(environment, service)` thông qua cơ chế hỗ trợ composite key hoặc thực hiện ở nguồn:

```sql
SELECT
  a.environment,
  a.service,
  a.requests_per_sec,
  b.errors_per_sec
FROM service_requests AS a
JOIN service_errors AS b
  ON a.environment = b.environment
 AND a.service = b.service;
```

Hai query/mẫu SQL ở đây chỉ minh họa, không khẳng định metric hoặc bảng SQL tồn tại trong một môi trường cụ thể.

### 16.4. Kiểm chứng sau sửa

1. Xem query nội suy và selectors của A/B.
2. Đối chiếu một hàng `prod/checkout` với dữ liệu độc lập từ Explore.
3. Xác nhận Join không tạo hàng `lab/checkout` trong bảng chỉ dành cho prod.
4. Kiểm tra `requests/s` và `errors/s` cùng rate window và timestamp.
5. Với dữ liệu minh họa, bảng phải thể hiện 120, 6 và 5%.
6. Kiểm tra quyền truy vấn production và URL data link từ hàng checkout.

**Nhận định được chứng minh:** lỗi dashboard đến từ khóa/phạm vi ghép chưa đủ rõ, không phải metric prod ngẫu nhiên đổi. **Nhận định chưa thể chứng minh:** nguyên nhân gốc của HTTP 5xx là một dependency cụ thể; cần logs/traces/time-series tương ứng để điều tra.

## 17. Chẩn đoán lỗi chọn khóa ghép

Khi Table sai, đừng sửa màu hoặc đổi nhãn trước khi kiểm tra quan hệ input/output.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng |
| --- | --- | --- |
| Hai dịch vụ bị ghép chung một hàng theo Time | Chỉ join `Time`, thiếu `service` | Tìm nhiều rows cùng timestamp; xác định composite key |
| Không hàng nào khớp theo Time | Timestamps lệch step, scrape cadence, timezone | Xem timestamp chính xác và query range options |
| Bảng có hai hàng checkout khác nhau | Trộn lab/prod hoặc nhiều instance/route | Xem environment/cluster và grain hai phía |
| Requests/s tăng gấp đôi sau Join | Quan hệ 1–n/n–n đã nhân bản một field tổng | So tổng/row count trước và sau |
| Một service biến mất sau Join | Inner join; phía B không có key | Thử outer join và kiểm tra B độc lập |
| Một service có errors/s null | Query B thiếu series hoặc key không khớp | So ID/labels/typing và datasource |
| Join không nhận field `service` | `service` còn là label metadata | Xem Inspect Data, format hoặc Labels to fields |
| Các field cùng tên `Value` làm calculation chọn nhầm | Chưa đặt alias/field names ổn định | Phân biệt Ref IDs và field names trước Join |
| `trace_id` ghép ra hàng quá nhiều | Một trace có nhiều logs/spans | Xác định grain và cân nhắc link thay Join |
| Ghép metadata thành sai team | ID trùng môi trường hoặc metadata cũ | Dùng phạm vi ID và effective timestamp |
| Giá trị trông đúng nhưng tỷ lệ đổi khi zoom | Rate window, step, time alignment thay đổi | Xem query sau nội suy và evaluation times |
| 0% được hiển thị khi queries rỗng | Fill zero hoặc No value mapping sai | Phân biệt 0, null, No data và query error |
| PromQL báo vector matching errors | Labels/cardinality hai phía không tương thích | Kiểm tra `on/ignoring` và aggregation grain |
| Sort/Limit che một dịch vụ lỗi cao | Limit hoặc Filter đặt quá sớm | Sort trước Limit, xem các bước upstream |
| Data link mở Loki sai service | Text/Value mapping hoặc Name biến đích sai | So URL, nhãn Loki và selected Value |
| Query gốc đúng nhưng Table trống sau import | Schema, UID, alias hay mode Join thay đổi | Inspect Data và kiểm tra provisioning/plugin |
| Panel chậm bất thường | Join nhiều rows hoặc cardinality cao | Đo rows/frames và kiểm tra join keys không duy nhất |

### Trình tự điều tra ngắn

1. **Ghi grain mong muốn**: một hàng/service hay một điểm/(service, Time)?
2. **Đọc dữ liệu hai bên**: fields, labels, types, timestamps, Ref IDs, giá trị mẫu.
3. **Viết khóa logic** theo Time, ID hoặc bộ labels, kèm phạm vi environment/cluster/tenant.
4. **Đếm khóa trùng** ở A/B; kiểm tra 1–1, 1–n hay n–n.
5. **Chọn join mode** theo mục tiêu giữ/bỏ những hàng thiếu.
6. **Kiểm tra output ngay sau Join**, trước khi calculation, filter, sort hay format.
7. **Đối chiếu một phép tính bằng tay** từ nguồn độc lập và kiểm tra giá trị null.
8. **Chia sẻ một link tái hiện** gồm time range tuyệt đối, filters và data source UID.

Không diễn giải dữ liệu cho tới khi bước 6 xác nhận các cột thực sự thuộc cùng thực thể/thời điểm.

## 18. Bài thực hành: so ba cách chọn khóa

### Môi trường và dữ liệu

Dùng Grafana lab với Prometheus hoặc data source dạng bảng được phép. Các ví dụ dữ liệu sau là **giả lập**; nếu hệ thống không có metrics tương ứng, hãy thực hiện phần phân tích khóa trên bảng mẫu và ghi rõ phần dựng panel thực tế **NOT_VERIFIED**. Không gây lỗi thu thập hoặc thay đổi production để tạo bộ dữ liệu thử.

### Phần A — Chọn khóa theo thời gian

Chuẩn bị hai bảng:

**A — requests/s**

| Time UTC | service | requests/s |
| --- | --- | ---: |
| 10:00:00 | checkout | 100 |
| 10:01:00 | checkout | 120 |
| 10:00:00 | inventory | 60 |
| 10:01:00 | inventory | 80 |

**B — errors/s**

| Time UTC | service | errors/s |
| --- | --- | ---: |
| 10:00:00 | checkout | 5 |
| 10:01:00 | checkout | 6 |
| 10:00:00 | inventory | 1 |
| 10:01:00 | inventory | 2 |

1. Ghi grain mục tiêu: **một hàng/(service, Time)**.
2. Đếm số lần timestamp 10:00:00 xuất hiện ở A và B.
3. Phân tích tại sao **chỉ Time** không là khóa duy nhất; nếu backend thực hiện quan hệ n–n, bao nhiêu cặp có thể được tạo riêng cho 10:00?
4. Xác định khóa logic **`(service, Time)`**. Nếu Join by field trong phiên bản không hỗ trợ khóa đôi trực tiếp, thử chuẩn hóa/ghép khóa tại nguồn hoặc dùng một query kết hợp tương thích; ghi rõ phương pháp.
5. Thử thay Time phía B từ 10:00:00 thành 10:00:30. Xác nhận **exact equality join** không còn ghép theo mốc này.
6. Giải thích phải thống nhất step, time bucket hoặc resampling trước khi tính tỷ lệ ở từng phút.

**Kết quả kỳ vọng:** tỷ lệ ở checkout 10:01 là `6/120 = 5%`, inventory 10:01 là `2/80 = 2,5%`; không lấy errors của inventory chia requests của checkout dù cùng Time.

### Phần B — Chọn khóa định danh

Chuẩn bị bảng metadata:

| environment | service_id | owner |
| --- | --- | --- |
| prod | svc-checkout | orders |
| lab | svc-checkout | training |
| prod | svc-inventory | stock |

Và bảng metrics:

| environment | service_id | requests/s |
| --- | --- | ---: |
| prod | svc-checkout | 120 |
| lab | svc-checkout | 10 |
| prod | svc-inventory | 80 |

7. Thử ghép theo `service_id` một mình. Đếm những cặp matches không mong muốn của `svc-checkout`.
8. Chọn khóa **`(environment, service_id)`**; giải thích tại sao checkout prod phải nối owner **orders**, lab phải nối owner **training**.
9. Thử trường ID `0012` và `12`, hoặc chữ hoa/thường khác nhau. Viết quy tắc normalize **chỉ khi có hợp đồng định danh**.
10. Với một log chứa trace ID thật trong lab, giải thích khi nào chỉ cần data link tới Tempo và khi nào muốn Join bảng metadata trace. Không lấy hàng metric tổng làm hàng/span.

### Phần C — Chọn khóa nhãn

11. Trong Explore Prometheus, xác minh metric request thật có những labels nào: service, environment, instance, region...
12. Dùng **Instant query** tổng hợp theo `service` trong một environment cố định để tạo một giá trị/service; ghi số series trả về.
13. Tạo query errors tương ứng. Nếu một phía giữ `instance`, giải thích vì sao cần aggregate về cùng service grain trước Join.
14. Trong Table panel, chuyển labels sang fields nếu cần, đặt alias các Values, Join theo `service` và kiểm tra output.
15. Bổ sung environment lab/prod vào dữ liệu và thử giải thích rủi ro nếu chỉ giữ `service`.
16. Chọn inner và outer mode được phiên bản hỗ trợ; tạo một service thiếu trong query B và ghi hàng bị mất hoặc trường bị null.

### Phần D — Tính tỷ lệ và kiểm tra mất dữ liệu

17. Dùng dữ liệu chung service từ A/B, tính `errors_per_sec / requests_per_sec` sau Join.
18. Xác minh các tỷ lệ bằng tay, gồm checkout = 5%, inventory = 2,5% nếu dùng số mẫu ở đầu bài.
19. Thử requests/s = 0 hoặc errors/s null. Không dùng No value = 0% để che phép chia không xác định.
20. Thử Join khi A theo service còn B theo service + route. Đếm các rows bị nhân; sửa bằng cách tổng hợp B đúng grain.
21. Thêm `p95_latency_seconds` vào Table; ghi rõ đây là một cột số đo **cấp service**, không phải dữ liệu có thể cộng với rate.
22. Sort theo error_ratio giảm dần rồi Limit Top 2; giải thích vì sao Limit trước Sort không bảo đảm Top 2 thật.

### Phần E — Cross-signal và bàn giao

23. Nếu có Loki, mở logs đúng service/environment/time range bằng data link. Nếu log có trace ID hợp lệ và Tempo được cấu hình, mở đúng trace.
24. Ghi rõ logs/traces có sampling, ingest delay, line limits hoặc retention hay không; không dùng thiếu trace làm bằng chứng không có request.
25. Kiểm tra Query Inspector và Inspect Data: các fields, rows, labels, keys sau mỗi bước có đúng như trước không?
26. Nếu dashboard được provisioning, kiểm tra data source UID, query format và schema sau save/reload/import vào lab.
27. Hoàn thành phiếu kiểm chứng bên dưới với trạng thái PASS, FAIL hoặc NOT_VERIFIED.

### Phiếu kiểm chứng

| Mục | Ghi nhận |
| --- | --- |
| Grafana version, data source UID | … |
| Grain mong muốn | … |
| Khóa cho trường hợp Time | … |
| Khóa cho trường hợp ID | … |
| Bộ labels để match | … |
| Khóa có duy nhất ở A/B? | PASS / FAIL |
| Số rows/frames trước và sau Join | … |
| Inner/outer có bỏ hoặc giữ đúng hàng thiếu? | PASS / FAIL |
| Raw key types, nulls, timezone, step | … |
| Một phép tính ratio đối chứng | … |
| Có nhân đôi tổng rate sau Join không? | Có / Không |
| URL drilldown giữ service/environment/From–To? | PASS / FAIL |
| Nguồn thiếu và giới hạn sampling/retention | … |
| Kết quả cuối | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** người học chọn được **khóa Time, ID hoặc labels đúng theo grain** cho ít nhất ba tình huống; chứng minh bằng một bảng dữ liệu đối chứng rằng không trộn lab/prod, không join chéo nhiều service có cùng timestamp, không nhân tổng request rate và không coi null thành 0; đồng thời biết lúc nào cần **link/drilldown thay cho Join trực tiếp**.

## 19. Câu hỏi tự kiểm tra

**1. Hai time series có cùng `Time` nhưng khác service, có join chỉ theo Time được không?**  
Không nếu mục tiêu là ghép theo **từng service**. Cần thêm service identity; thường khóa logic là `(service, Time)` và có thể thêm environment.

**2. Table hiện tại có một giá trị cho mỗi service trong production. Khóa `service` có đủ không?**  
Có thể đủ nếu cả hai query đã **cùng lọc production**, aggregate đúng về một row/service và cùng thời điểm. Phải kiểm tra các điều kiện ấy; không mặc định đủ trong dashboard đa môi trường.

**3. Vì sao `service_id` có thể không đủ làm khóa?**  
ID có thể chỉ duy nhất trong environment hoặc tenant. Khi ID trùng across scopes, cần khóa có thêm phạm vi như `(environment, service_id)`.

**4. Join A một hàng/service với B nhiều hàng/service/route có nguy cơ gì?**  
Quan hệ một–nhiều có thể lặp lại metric tổng cấp service trên từng route. Cộng cột này sau Join dễ đếm trùng.

**5. Một service biến mất sau inner join thì có chắc nó không tồn tại?**  
Không. Một phía có thể thiếu series hoặc key không khớp; cần xem dữ liệu trước Join và cân nhắc outer join nếu muốn phát hiện thiếu telemetry.

**6. Outer join làm xuất hiện null ở errors/s. Có nên tự điền 0 không?**  
Chỉ khi định nghĩa nguồn chứng minh thiếu giá trị đồng nghĩa **0 được đo**. Mặc định cần phân biệt null và 0.

**7. Hai series lệch 30 giây có thể join bằng exact Time equality không?**  
Không tại những timestamps không bằng nhau. Cần căn mốc/query step, time bucket hoặc resample có chủ đích trước khi tính.

**8. Khác biệt giữa PromQL `on(service,environment)` và Grafana Join by field là gì?**  
PromQL match series trong phép toán **tại Prometheus**, còn Join by field biến đổi **data frames đã được panel nhận**. Khả năng, cardinality, cảnh báo và cách định dạng khác nhau.

**9. Có thể dùng `group_left` để bỏ qua lỗi many-to-many không?**  
Không. Group modifiers yêu cầu quan hệ phù hợp và không thay thế việc chọn grain/labels đúng.

**10. Log và trace có chung `trace_id` thì Join chắc chắn 1–1?**  
Không. Một trace có nhiều logs và spans; có thể là một–nhiều hoặc nhiều–nhiều, và còn cần đúng tenant/ID semantics.

**11. Vì sao không lấy số trace tìm được làm tổng request?**  
Traces có thể sampling, thiếu propagation hoặc retention; độ bao phủ không mặc định đại diện mọi request.

**12. Tỷ lệ 5xx từ hai rate values có điều kiện gì?**  
Cùng service/environment/time window, cùng định nghĩa request, numerator/denominator không bị nhân hàng, mẫu số dương và đủ dữ liệu.

**13. Lấy trung bình hai tỷ lệ 10% và 2% có bằng tỷ lệ trên tổng requests không?**  
Không nhất thiết. Với 1/10 và 20/1000, trung bình tỷ lệ = 6%, còn tổng errors/tổng requests ≈ 2,08%.

**14. Khi nào nên dùng data links thay vì Join metrics và raw logs?**  
Khi metrics là tổng hợp cấp service còn logs là sự kiện/request riêng lẻ, không có grain/khóa chung phù hợp để tạo bảng kết quả đáng tin.

**15. Grafana dashboard sau provisioning hiển thị cột đúng tên đã đủ để tin Join chưa?**  
Chưa. Phải kiểm tra key values, types, mode Join, số rows, time alignment, query labels và ít nhất một kết quả đối chứng.

## Ghi nhớ

**Khóa ghép không chỉ là tên trường được chọn trong menu; nó xác định hai bản ghi có thực sự nói về cùng một đối tượng hay không.** Dùng **Time** khi cần căn các điểm đo tại mốc đánh giá tương ứng, **ID** khi nối cùng thực thể/sự kiện có định danh ổn định, và **nhãn** khi ghép các nhóm telemetry được tổng hợp cùng grain. Trong nhiều tình huống, khóa logic phải là **bộ kết hợp** như `(environment, service, Time)`. Trước Join, hãy kiểm tra uniqueness, nulls, cardinality, types, scopes và timestamp; sau Join, xác minh số rows và giá trị bằng tay trước khi tính hoặc tô màu. Với dữ liệu từ Prometheus, Loki và Tempo, **không ép những grain khác nhau vào cùng một bảng**: đôi khi một đường drilldown đúng service, thời gian và Trace ID sẽ đáng tin hơn mọi phép Join. 
