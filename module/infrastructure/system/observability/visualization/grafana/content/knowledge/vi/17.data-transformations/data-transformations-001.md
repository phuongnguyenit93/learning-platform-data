# Phép biến đổi xử lý dữ liệu trả về để phù hợp với cách hiển thị

Một truy vấn Prometheus trả về ba chuỗi thời gian: số request/giây, số lỗi 5xx/giây và độ trễ p95. Người trực muốn một **Table** gồm mỗi dịch vụ một hàng, với các cột **RPS**, **tỷ lệ lỗi (%)** và **p95 (ms)**. Nhưng dữ liệu từ query có thể đang ở dạng nhiều **data frames**, có nhãn `service`, các timestamps không trùng hoàn toàn và các trường mang đơn vị khác nhau. Chỉ đổi visualization từ **Time series** sang **Table** chưa bảo đảm bảng đúng.

Trong Grafana, **transformations (phép biến đổi dữ liệu)** giúp lọc, tổ chức, chuyển cấu trúc, ghép và tính toán trên **kết quả truy vấn đã trả về**, để tạo data frames phù hợp với panel. Phép biến đổi không tự thay thế nguồn đo: nó chỉ thao tác trên **những mẫu và trường đã có trong kết quả query**.

Bài học thuộc chương **Biến đổi dữ liệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard truy vấn/trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

> **Nguyên tắc:** Hãy xác định câu hỏi vận hành và cấu trúc dữ liệu cần hiển thị **trước**, sau đó thiết kế query và chuỗi transformations tối thiểu. Nếu query sai đơn vị, join nhân bản hàng hoặc telemetry thiếu mẫu, một bảng đẹp vẫn có thể đưa đến kết luận sai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích luồng **data source → query result/data frames → transformations → field options/overrides → visualization**.
2. Nhận diện các thành phần của một **data frame**: fields, field types, values, labels, timestamps và metadata.
3. Chọn phép biến đổi phù hợp với câu hỏi: **lọc, đổi tên, chuyển kiểu, chia/gộp series, tính field, join, group, reduce**.
4. Dự đoán và kiểm thử tác động của **thứ tự transformations**.
5. Phân biệt **aggregation tại backend** (PromQL/LogQL/SQL) với **tính toán ở tầng panel**.
6. Chuẩn bị dữ liệu hợp lệ cho **Time series, Table, Stat/Gauge, Pie, State timeline** và biết giới hạn khi hiển thị logs/traces.
7. Dùng **Explore, Query inspector, Inspect → Data và transformation debugger** để so input/output ở từng bước.
8. Phát hiện lỗi đơn vị, null, timestamps không khớp, join 1-n, missing series, nhãn bị mất, match nhầm field.
9. Đánh giá chi phí, quyền truy cập và khả năng tái lập sau Save/provisioning.

## 2. Data frame là đơn vị dữ liệu mà Grafana biến đổi

Grafana biểu diễn kết quả truy vấn dưới dạng **data frames**. Một frame chứa các **fields**; mỗi field có tên, kiểu dữ liệu và dãy giá trị. Một field số có thể có **labels** và metadata riêng. Một truy vấn có thể trả **một hoặc nhiều frames**, tùy data source, query mode và định dạng kết quả.

Ví dụ một frame Time series đơn giản:

| Time | requests_per_second |
|---|---:|
| 10:00 | 100 |
| 10:01 | 110 |
| 10:02 | 95 |

Một nguồn khác có thể trả nhiều series với label:

```text
series 1: Value {service="checkout", environment="production"}
series 2: Value {service="payment",  environment="production"}
```

Và một query SQL tương thích có thể trả bảng:

| service | requests | errors |
|---|---:|---:|
| checkout | 12000 | 120 |
| payment | 8000 | 40 |

Tất cả đều là dữ liệu hợp lệ, nhưng **cách tổ chức khác nhau**. Không thể giả định một panel sẽ luôn tự hiểu được mỗi loại theo cùng cách.

### 2.1. Các kiểu field quan trọng

| Kiểu field | Ví dụ | Vai trò hiển thị |
|---|---|---|
| **Time** | Timestamp UTC | Trục X của Time series hoặc mốc trên State timeline |
| **Number** | 48,2; 0,05; 1048576 | Biểu đồ số, ngưỡng, phép tính |
| **String** | `checkout`, `ERROR`, `trace_id` | Tên nhóm, trạng thái, ID, nội dung log |
| **Boolean** | `true`, `false` | Trạng thái theo quy tắc |
| **Labels/metadata** | `service=checkout`, `pod=a` | Phân biệt series và group |

Một cột số nhưng lưu dạng **string** có thể làm phép tính thất bại. Ngược lại, một cột `trace_id` gồm ký tự hexadecimal là **ID**, không được ép sang number vì có thể mất định danh.

### 2.2. Wide, long và multiple frames

**Wide:**

| Time | checkout_rps | payment_rps |
|---|---:|---:|
| 10:00 | 100 | 60 |
| 10:01 | 90 | 70 |

**Long:**

| Time | service | rps |
|---|---|---:|
| 10:00 | checkout | 100 |
| 10:00 | payment | 60 |
| 10:01 | checkout | 90 |
| 10:01 | payment | 70 |

**Multiple frames:**

```text
Frame A:
  Time | Value
  ...
  labels: service=checkout

Frame B:
  Time | Value
  ...
  labels: service=payment
```

Ba hình dạng có thể diễn tả cùng khái niệm, nhưng các transformations như **Labels to fields, Partition by values, Prepare time series, Join by field** xử lý chúng theo cách khác nhau. Đừng chọn transformation chỉ vì tên nghe quen; cần xác minh **input shape** trong editor/Inspect.

## 3. Transformations nằm ở đâu trong quy trình?

```mermaid
flowchart LR
    A["Prometheus / Loki / Tempo / SQL"] --> B["Query A, B..."]
    B --> C["Data frames gốc"]
    C --> D1["Transformation 1"]
    D1 --> D2["Transformation 2"]
    D2 --> D3["Transformation N"]
    D3 --> E["Field options / overrides"]
    E --> F["Time series / Table / Stat / Pie..."]
    B --> Q["Query inspector"]
    D1 --> X["Debug input/output"]
    D2 --> X
    D3 --> X
    F --> I["Inspect → Data"]
```

Theo tài liệu Grafana, **transformations được áp dụng theo thứ tự xuất hiện**; kết quả bước trước được truyền sang bước sau. Thứ tự có thể quyết định đúng/sai vì một phép **Reduce** làm mất chiều thời gian sẽ khiến phép Join theo Time ở phía sau không còn cùng dữ liệu đầu vào.

### 3.1. Phân biệt bốn lớp xử lý

| Lớp | Câu hỏi | Ví dụ | Điều không nên lầm tưởng |
|---|---|---|---|
| **Query ở backend** | Muốn lấy/tổng hợp dữ liệu nào? | PromQL `rate()`, LogQL `count_over_time()`, SQL `GROUP BY` | Không phải tất cả phép tính có thể thay bằng transform |
| **Transformation ở Grafana panel** | Cần đổi hình dạng kết quả như thế nào? | Join, Filter fields, Group by, Reduce | Không sinh dữ liệu nguồn đã thiếu |
| **Field options/overrides** | Field được định dạng, tô màu, liên kết ra sao? | Unit, thresholds, value mappings, data links | Đặt unit không sửa ngữ nghĩa số đo |
| **Visualization** | Người dùng xem dữ liệu theo cách nào? | Time series, Stat, Table, Pie | Chọn panel không tự bảo đảm data shape phù hợp |

Ví dụ, chọn unit `milliseconds` cho kết quả `0.3` giây **không tự bảo đảm** truy vấn đã trả 300 ms. Phải dùng đơn vị gốc chính xác và field unit formatter thích hợp, hoặc chủ động chuyển đổi giá trị ở query/transformation có kiểm chứng.

### 3.2. Transformations không thay thế ingest hay quyền truy cập

- Nếu exporter không thu thập được metric, Grafana không thể biến đổi thành mẫu đã mất.
- Nếu Loki không nhận logs do agent bị lỗi, một phép Group by không tạo lại dòng log.
- Nếu Tempo chỉ giữ những traces được sample, biến đổi không thể tái tạo mọi request chưa được ghi.
- Transformations không cho phép vượt qua **quyền data source hoặc tenant**; không dùng Filter fields như một cơ chế bảo mật cho dữ liệu mà người xem không được phép truy vấn.
- Một số công cụ hoặc alerting có **query/expression pipeline riêng**; không mặc định transformations của panel được thực thi trong alert evaluation hoặc ghi trở lại backend.

## 4. Chọn transformation bằng câu hỏi thực tế

| Câu hỏi cần giải quyết | Transformation thường phù hợp | Cần kiểm chứng |
|---|---|---|
| Chỉ hiện vài field có ích | **Filter fields by name** | Có bỏ mất field cần dùng sau này? |
| Chỉ giữ các hàng có giá trị theo điều kiện | **Filter data by values** | Null/khác kiểu có bị loại ngoài ý muốn? |
| Đổi thứ tự, ẩn, đặt tên cột | **Organize fields by name** | Input có một query/frame phù hợp không? |
| Đổi tên field theo pattern | **Rename by regex** | Tên có còn khớp overrides/data links không? |
| Đưa labels của time series thành cột | **Labels to fields** | Có tạo thêm field, trùng timestamps, merge không? |
| Tạo một field số từ hai fields | **Add field from calculation** | Hai giá trị cùng đơn vị và cùng khóa/thời gian? |
| Gom các hàng theo category | **Group by** | Hàm tổng hợp có phù hợp semantics? |
| Gộp kết quả có khóa chung | **Join by field** | Có join 1-n, rơi hàng, lệch timestamp không? |
| Kết quả cùng cấu trúc cần merge | **Merge series/tables** | Ghép dựa trên trường chung có nhân bản/mất hàng? |
| Tóm tắt mỗi series thành một số | **Reduce** | Last, Max, Mean hay Total đúng câu hỏi? |
| Đưa số ở dạng string thành number | **Convert field type** | Parse lỗi, decimal, timezone, null? |
| Tách các trường JSON từ text | **Extract fields** | Schema và field path nhất quán không? |
| Tách mỗi category ra series/khung khác | **Partition by values** | Số series/cardinality và tên field thay đổi? |
| Chọn một số hàng/trường đầu | **Limit / Sort by** | Có che trường hợp quan trọng do Top N? |

Tên transformation và tùy chọn có thể khác theo phiên bản Grafana. Bảng nhằm giúp chọn theo **đầu vào và đầu ra mong muốn**, không bắt buộc áp dụng tất cả.

## 5. Quy trình thao tác trong panel editor

1. Mở dashboard có quyền Edit, chọn panel cần thiết và vào **Edit**.
2. Ở khu vực **Queries**, chạy query đã kiểm chứng trong Explore; ghi data source, labels và time range.
3. Chuyển đến **Transformations**, thêm một phép biến đổi.
4. Xem **preview hoặc Table/Inspect** trước và sau khi áp phép biến đổi.
5. Nếu cần thêm bước, thêm vào chuỗi và **đặt đúng thứ tự**.
6. Dùng khả năng **debug transformation** để xem input/output của từng bước khi UI hỗ trợ.
7. Tạm **disable/enable** từng transformation để tìm bước gây sai lệch; không vội xóa.
8. Sau khi data frame đúng, đặt **Standard options, field overrides, units, thresholds và data links**.
9. Chọn visualization phù hợp; đọc lại giá trị trong tooltip và dữ liệu dạng Table.
10. **Save dashboard**, reload và xác nhận query/transformations/field options vẫn có hiệu lực.

Một số phiên bản còn có chức năng **lọc transformation theo query/ref ID** khi panel có nhiều query. Cần thử xem nó còn có tác dụng sau những transformation đã trộn kết quả của nhiều queries hay không.

### 5.1. Bắt đầu từ một bản sao lab

Nếu dashboard production đang được on-call sử dụng, hãy thử phép biến đổi trên **bản sao hoặc môi trường thử**. Một transformation làm mất field `service` hoặc biến null thành 0 có thể gây báo cáo sai mà không hiện lỗi rõ.

### 5.2. Ghi biến đổi như một chuỗi thay đổi có thể kiểm tra

```text
Input:
  Query A → RPS by service
  Query B → Error RPS by service

1. Chuẩn hóa field names/labels
2. Join theo service và Time khi phù hợp
3. Tính error_pct = 100 * errors_rps / total_rps
4. Lọc/đổi tên/đặt thứ tự cột
5. Unit + threshold + visualization
```

Nếu bước 2 làm sai số hàng, bước 3 vẫn có thể tính ra một con số “đẹp”. Vì vậy ở mỗi bước cần **điều kiện đúng và bảng expected output**.

## 6. Thứ tự transformations quyết định kết quả

Giả sử có ba điểm:

| Time | RPS |
|---|---:|
| 10:00 | 100 |
| 10:01 | 200 |
| 10:02 | 300 |

### 6.1. Reduce trước hay sau khi cần thời gian?

Nếu dùng **Reduce → Mean** trước, ta có một giá trị đại diện là **200 RPS** và thường **không còn field Time** trong đầu ra dạng Reduce. Không thể sau đó chọn một điểm 10:01 bằng filter Time trên chuỗi ban đầu, vì chiều thời gian đã mất.

Nếu **Filter data by values** trước để chỉ giữ hàng 10:01, sau đó Reduce → Mean, kết quả là **200**, nhưng **đại diện duy nhất một thời điểm** chứ không phải trung bình ba điểm.

Nếu lọc hai hàng 10:00 và 10:01 trước Reduce, Mean thành **150**. Cùng transformation nhưng **khác thứ tự/tập dữ liệu đầu vào** sẽ tạo phép đo khác.

### 6.2. Một ví dụ không giao hoán

```text
A: [100, 200, 300]

Filter RPS >= 200 → [200, 300]
Reduce Mean      → 250

Reduce Mean      → 200
Filter RPS >= 200 → 200

250 != 200
```

Hai pipeline không tương đương. Với dữ liệu sản xuất, thứ tự còn có thể đổi **mẫu số, đơn vị, số series, null và labels**.

### 6.3. Khi nào nên dùng Reduce?

Reduce thường hữu ích cho:

- **Stat:** một giá trị hiện tại như Last/Last non-null theo định nghĩa.
- **Gauge/Bar gauge:** một giá trị per service/instance.
- **Table tổng quan:** mỗi series một hàng với Last, Min, Max hoặc Mean.
- **Báo cáo tổng hợp:** cần một số tóm tắt sau khi đã xác nhận quy tắc thống kê.

**Không dùng Reduce tùy tiện trước Time series hoặc State timeline** nếu cần đọc lịch sử theo thời gian.

Lưu ý: **Reduce → Total** cộng các giá trị đầu vào của field; nó **không tự tích phân** request rate theo thời gian để thành tổng requests, và không tự biến trung bình của các percentile thành percentile của tập lớn.

## 7. Lọc và tổ chức fields: ít thao tác nhưng dễ mất ngữ cảnh

### 7.1. Filter fields by name

Ví dụ query SQL trả:

| timestamp | service | rps | error_pct | trace_id | debug_payload |
|---|---|---:|---:|---|---|
| 10:00 | checkout | 100 | 2 | abc123 | ... |
| 10:01 | payment | 70 | 0,5 | def456 | ... |

Table cho on-call chỉ cần `timestamp, service, rps, error_pct`; có thể dùng **Filter fields by name** để giữ bốn fields.

**Rủi ro:** nếu dự định dùng `trace_id` cho data link sang Tempo, loại field này quá sớm có thể làm link không còn giá trị. Tùy loại panel/data link, nên giữ field trong data frame rồi **ẩn hiển thị có kiểm soát** nếu vẫn cần tham chiếu.

### 7.2. Organize fields by name

Transformation này giúp **đổi tên, ẩn/hiện và sắp xếp cột**, hữu ích cho Table. Tài liệu Grafana mô tả **Organize fields by name** dành cho dữ liệu của **một query** trong điều kiện thông dụng; với nhiều queries, cần chuẩn hóa/ghép dữ liệu phù hợp trước hoặc chọn cách khác.

Ví dụ:

```text
rps               → Requests/s
error_pct         → 5xx errors (%)
timestamp         → Time
debug_payload     → hide
```

Đổi tên chỉ làm bảng dễ đọc; **không đổi đơn vị của giá trị**. Sau đổi tên cần xem lại **field overrides** và **data links** nếu chúng khớp theo tên.

### 7.3. Rename by regex

Khi một panel có nhiều fields với prefix lặp, có thể dùng regex rename để giảm nhiễu trong legend:

```text
Trước:
checkout.requests.rate
payment.requests.rate

Sau:
checkout RPS
payment RPS
```

Cần thử regex trên ít nhất một trường hợp **không nên bị đổi tên**. Nếu một pattern quá rộng, có thể đổi nhầm cả error percentage thành RPS. Đừng dùng tên hiển thị như một biện pháp “chuẩn hóa” metric nếu bản thân query vẫn mang đại lượng khác.

### 7.4. Filter data by values

Khác với lọc **cột**, đây là thao tác lọc **hàng** theo giá trị field. Ví dụ chỉ giữ services có error ratio lớn hơn một ngưỡng.

Tuy nhiên:

- Hàng có null có thể bị xử lý khác hàng có 0.
- Một phép lọc theo error ratio có thể bỏ service không có dữ liệu, khiến Table trông như mọi service còn lại đều khỏe.
- Chọn “chỉ lỗi > 5%” phù hợp cho **bảng tập trung điều tra**, nhưng tiêu đề phải ghi “Services có error ratio >5%”, không gọi là danh sách tất cả services.
- Nếu cần cảnh báo, transformation của panel không tự tạo Grafana Alerting rule.

## 8. Labels to fields, Partition by values và việc thay đổi hình dạng

### 8.1. Labels to fields

Giả sử Prometheus trả hai time series:

```text
Time   Value {service="checkout"}
10:00  100
10:01  120

Time   Value {service="payment"}
10:00  60
10:01  75
```

Một cấu hình **Labels to fields** phù hợp có thể tạo:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 100 | 60 |
| 10:01 | 120 | 75 |

Dạng này hữu ích để:

- So các services bằng cột trong Table.
- Tính một field tổng khi **các series cùng đơn vị, cùng population không trùng và cùng time alignment**.
- Dùng field overrides theo tên cuối.

Nhưng **không có bảo đảm mọi series có cùng timestamp**. Output thực có thể chứa null ở những mốc không khớp. Ngoài ra, labels có thể trùng tên sau khi bỏ bớt dimensions; hai series khác `cluster` nhưng cùng `service` không nên bị nhập làm một nếu mục tiêu là xem từng cluster.

### 8.2. Partition by values

Một bảng long:

| Time | service | RPS |
|---|---|---:|
| 10:00 | checkout | 100 |
| 10:00 | payment | 60 |
| 10:01 | checkout | 120 |
| 10:01 | payment | 75 |

Có thể dùng **Partition by values** hoặc một cách chuẩn hóa khác mà data source/plugin hỗ trợ để chia theo `service`, tạo series/frames tương ứng.

Cần xác định:

1. Mỗi hàng thuộc đúng service/nhóm không?
2. Một service có nhiều hàng cùng timestamp không?
3. Tên/labels của output có bền khi thêm service mới không?
4. Sau partition, panel có quá nhiều series gây khó đọc hoặc tăng chi phí render không?

### 8.3. Chuyển đổi dữ liệu phải bảo toàn ngữ nghĩa nhãn

Trong hệ thống đa cluster, chỉ pivot theo `service` có thể gộp:

```text
service=checkout, cluster=a
service=checkout, cluster=b
```

thành một cột `checkout`. Nếu đó là hai workload độc lập, cần giữ khóa `cluster/service` hoặc tổng hợp có chủ đích. Một transformation đổi **hình dạng** có thể vô tình đổi **đơn vị quan sát**.

## 9. Join by field: ghép được dữ liệu không có nghĩa ghép đúng

**Join by field** dùng một trường chung để kết hợp nhiều kết quả. Nó hữu ích khi Table cần metrics từ các queries khác nhau, nhưng có nhiều bẫy.

Giả sử dữ liệu đã được đưa về các bảng có khóa `Time` và một service cố định:

**Query A — traffic:**

| Time | RPS |
|---|---:|
| 10:00 | 100 |
| 10:05 | 80 |
| 10:10 | 0 |

**Query B — lỗi:**

| Time | Errors/s |
|---|---:|
| 10:00 | 2 |
| 10:05 | 4 |
| 10:10 | 0 |

Nếu ghép theo `Time` và kết quả khớp từng mốc, Table sau join:

| Time | RPS | Errors/s |
|---|---:|---:|
| 10:00 | 100 | 2 |
| 10:05 | 80 | 4 |
| 10:10 | 0 | 0 |

Từ bảng này có thể tạo field tỷ lệ lỗi khi mẫu số dương.

### 9.1. Inner vs outer join

Giả sử Query B có timestamps lệch:

| Time | Errors/s |
|---|---:|
| 10:00 | 2 |
| 10:06 | 4 |
| 10:10 | 0 |

Nếu join dựa trên giá trị `Time` cần **khớp chính xác**:

- **Inner join** chỉ giữ những khóa có ở cả hai bên, ví dụ 10:00 và 10:10.
- **Outer join** có thể giữ cả 10:05 và 10:06, tạo null ở phía thiếu.
- Cách thể hiện cụ thể phụ thuộc chế độ join và plugin/phiên bản.

Điều cần hiểu: **10:05 không tự tương đương 10:06**. Không nên sửa bằng cách lấp 0 nếu metric thiếu. Có thể cần chuẩn hóa **query evaluation step, time buckets và time range**, hoặc tính trực tiếp tại backend.

### 9.2. Join 1-n tạo dữ liệu nhân bản

Ví dụ:

**Table A:**

| service | rps |
|---|---:|
| checkout | 100 |

**Table B:**

| service | pod | health |
|---|---|---|
| checkout | pod-a | UP |
| checkout | pod-b | UP |

Join theo `service` có thể tạo **hai hàng** mang RPS=100:

| service | rps | pod |
|---|---:|---|
| checkout | 100 | pod-a |
| checkout | 100 | pod-b |

Nếu sau đó `sum(rps)`, bạn nhận **200** thay vì 100. Đây là lỗi **nhân bản do khóa join không duy nhất**, không phải throughput thật tăng.

Cách khắc phục:

- Chọn khóa đúng cấp độ, ví dụ `service+pod` nếu mỗi metric là theo pod.
- Tổng hợp B thành một hàng per service trước khi join **nếu hợp nghĩa**.
- Giữ A ở cấp service và B ở cấp pod trong **hai panel** nếu chúng không cộng được.
- So **số hàng và tổng số** trước/sau join.

### 9.3. Join từ nhiều data sources cần thêm điều kiện

Có thể muốn ghép Prometheus RPS với Loki logs/s. Hai query có thể có:

- Sampling/collection cadence khác nhau.
- Time buckets hoặc evaluation steps khác nhau.
- Sự kiện đến muộn ở Loki.
- Nhãn `service` ở Prometheus nhưng `service_name` ở Loki.
- Retention/tenant khác nhau.

Một join thành công về kỹ thuật **không chứng minh hai giá trị có cùng ngữ nghĩa**. Đặc biệt, **logs/s không tự tương đương request errors/s**: một request có thể tạo nhiều log hoặc không có log.

## 10. Add field from calculation: tính đúng chỉ khi khóa và đơn vị đúng

Grafana hỗ trợ **Add field from calculation** để tạo field dựa trên các field số. Các chế độ được hỗ trợ có thể gồm **Binary operation, Reduce row, Unary operation, Cumulative functions và Window functions** tùy phiên bản.

Ví dụ bảng đã join:

| Time | RPS | Errors/s |
|---|---:|---:|
| 10:00 | 100 | 2 |
| 10:05 | 80 | 4 |
| 10:10 | 0 | 0 |

Muốn tính tỷ lệ HTTP lỗi phần trăm:

\[
\text{Error ratio (\%)}=100\times\frac{\text{Errors/s}}{\text{RPS}}.
\]

Kỳ vọng:

| Time | RPS | Errors/s | 5xx ratio (%) |
|---|---:|---:|---:|
| 10:00 | 100 | 2 | 2 |
| 10:05 | 80 | 4 | 5 |
| 10:10 | 0 | 0 | **không xác định** |

Đối với dòng 10:10, `0/0` **không bằng 0%**. Cần xác định chính sách No Data/zero-traffic và hiển thị phù hợp.

### 10.1. Pipeline tính toán minh họa

```text
Query A: Request RPS
Query B: HTTP 5xx RPS
       ↓
(Chuẩn hóa time/labels cho cùng service)
       ↓
Join by field (Time)
       ↓
Add field from calculation:
  error_ratio = errors_rps / requests_rps
       ↓
Add field from calculation:
  error_ratio_pct = error_ratio * 100
       ↓
Filter / Organize
       ↓
Unit: Percent (0–100), thresholds đúng SLI
```

Tùy UI, bạn có thể tạo field mới từ hai field theo **Binary operation**, sau đó nhân với 100 trong một phép tính tiếp theo; hoặc tính tỷ lệ tại backend. Đừng giả định editor chấp nhận bất kỳ biểu thức đại số đa tầng trong một ô như SQL.

### 10.2. Tính ở backend thường thích hợp hơn cho SLI có nhiều series

Trong Prometheus, với metric counter và labels phù hợp, có thể tính trực tiếp:

```promql
100 *
sum by (service) (
  rate(http_server_requests_total{
    environment="production",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_server_requests_total{
    environment="production"
  }[5m])
)
```

Ví dụ giả định metric/labels được instrument như trên. Khi cùng định nghĩa numerator/denominator, tính ratio ở backend tránh bước join giữa những kết quả đã bị **resample/transform** khác nhau trong Grafana.

Tuy nhiên:

- Nếu counter 5xx không có series, tử số có thể vắng mặt, không tự là 0.
- Mẫu số 0 hoặc không có dữ liệu tạo kết quả không phù hợp để gọi healthy.
- Tỷ lệ phải giữ cùng cửa sổ/nhãn/phạm vi.
- Tên metric và status label có thể khác giữa ứng dụng.
- Nếu dùng histogram percentiles, không thể lấy trung bình các p95 rồi gọi là p95 của tổng tập request.

### 10.3. Window/cumulative functions khác rate và counter increase

Một transformation **Window function** có thể tính trung bình trượt trên **các điểm đã trả về**. Nó không đồng nghĩa PromQL `rate()` được tính từ **mẫu counter thô ở backend**.

- Window Mean ở panel thường dùng các giá trị đầu vào đã query, theo cấu hình số hàng/điều kiện window.
- PromQL `rate(counter[5m])` xử lý counter resets và thời gian lấy mẫu trong cửa sổ.
- `increase(counter[1h])` ước lượng số tăng của counter theo một cửa sổ.
- Cumulative Total trên dữ liệu rates có thể tạo tổng không cùng đơn vị nếu không xử lý thời gian đúng.

Vì vậy đừng thay `increase()` bằng Reduce Total trên các điểm RPS với kỳ vọng “tổng requests”.

## 11. Group by: gộp hàng cần một đơn vị phân nhóm

Giả sử nguồn SQL hoặc bảng log đã parse trả:

| service | status | requests |
|---|---|---:|
| checkout | 200 | 900 |
| checkout | 500 | 20 |
| payment | 200 | 500 |
| payment | 500 | 10 |

Nếu mục tiêu là tổng số requests theo service, có thể **Group by service** và **Sum requests** (tùy format/aggregation được chọn):

| service | total_requests |
|---|---:|
| checkout | 920 |
| payment | 510 |

Nhưng cần phân biệt:

- **Group by trong Grafana** tổng hợp **các hàng mà panel đã nhận**.
- **`sum by(service)` trong PromQL** tổng hợp các time series ở backend tại mỗi thời điểm đánh giá.
- **SQL `GROUP BY`** thường chạy trước khi Grafana nhận dữ liệu.

Lựa chọn phụ thuộc nguồn dữ liệu, cardinality, độ lớn tập kết quả và phạm vi cần tổng hợp. Với dữ liệu lớn, nên **đẩy phép tổng hợp hợp lý xuống backend** khi có thể để giảm khối lượng truyền/tải render.

### 11.1. Dữ liệu trùng khiến Group by sai

Nếu mỗi request có hai log events và bạn Group by count rows, có thể đếm **hai dòng cho một request**. Nếu một SQL JOIN nhân đôi records, tổng ở Grafana chỉ cộng các hàng đã bị nhân đôi, không sửa được sự sai lệch của nguồn.

Trước khi Group by, cần xác nhận **một hàng/series đại diện cho một đơn vị gì** và cột nào thực sự **cộng được**.

### 11.2. Không Group by ngẫu nhiên các quantiles

Các giá trị p95 latency theo pod không thể cộng/trung bình đơn giản thành p95 của cả service. Cần dữ liệu phân phối/histogram phù hợp tại backend để tính percentile toàn cục.

Tương tự, tỷ lệ lỗi per pod cần được **trọng số theo mẫu số** nếu muốn tỷ lệ của toàn bộ requests, không dùng `avg(error_ratio_pct)` khi pods có traffic khác nhau.

## 12. Extract fields và Convert field type cho logs/JSON

Loki log có cấu trúc:

```json
{
  "timestamp": "2026-12-08T03:10:00Z",
  "service": "checkout",
  "level": "ERROR",
  "latency_ms": "230",
  "trace_id": "9b08a82b7b754b1dbdd0c19ff1d04af2",
  "message": "payment gateway timeout"
}
```

Tùy Loki data source, query parser và panel data frame, các trường có thể xuất hiện dưới dạng **log line text** hoặc đã được parse thành fields/labels.

### 12.1. Parse log trước khi dựng bảng

Trong Loki Explore, ví dụ LogQL:

```logql
{service_name="checkout"} | json | level="ERROR"
```

Query này lọc **log lines**, không tự trả một numeric time series cho Time series/Gauge. Để làm **Table**, có thể dùng các trường đã parse hoặc **Extract fields** tương ứng nếu data frame chứa JSON text phù hợp; phải kiểm tra thực tế vì dữ liệu Logs không giống bảng JSON thông thường ở mọi panel/version.

Bảng mong muốn sau parse:

| Time | service | level | latency_ms | trace_id |
|---|---|---|---:|---|
| 03:10 | checkout | ERROR | 230 | 9b08... |

### 12.2. Convert field type: parse khác đổi unit

Nếu `latency_ms` là string `"230"`, Convert field type → Numeric có thể biến thành số 230. Nhưng:

- Việc chuyển kiểu **không đổi 230 ms thành 0,23 giây**.
- String `"230 ms"` có thể không được parse như số hợp lệ trong mọi định dạng.
- Các giá trị `"N/A"` hoặc null cần chính sách xử lý riêng.
- `trace_id` phải giữ string đầy đủ, tránh mất chữ số/ký tự khi convert.
- Timestamp log có thể mang timezone; parse nhầm timezone gây join sai thời điểm.

Sau conversion, dùng **Unit: milliseconds** cho giá trị 230 ms nếu field mang đại lượng đó. Nếu muốn seconds, hãy chuyển **giá trị thực** bằng chia 1000 và đổi unit/tên field tương ứng.

### 12.3. Khi muốn đếm log lỗi, dùng LogQL metric query

Ví dụ:

```logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout"} | json | level="ERROR" [5m]
  )
)
```

Đây là số **log lines phù hợp trong cửa sổ 5 phút**. Nếu cần logs/giây, dùng `rate()` trong LogQL. Một lần nữa: số log lỗi **không tự** là số request lỗi vì một request có thể phát nhiều/không phát log.

Dùng Grafana Transformations sau query này để **tổ chức series, đặt tên nhóm, chọn giá trị cuối, tạo Table** nếu phù hợp; không đổi semantics count thành request ratio khi chưa có mẫu số thực.

## 13. Tempo và dữ liệu traces: không ép trace thành time series bằng transformation

Tempo lưu **traces và spans**, có cấu trúc quan hệ cha–con, timestamps và attributes. Trace waterfall có thể được hiển thị trong Trace view; nó **không phải** một data frame số thời gian thông thường có thể trực tiếp ghép với RPS rồi vẽ hai đường trên Time series.

### 13.1. Phân biệt ba loại kết quả

| Kết quả | Có thể làm gì trong Grafana? | Không nên suy diễn |
|---|---|---|
| **Trace search results** | Tìm trace, lọc, mở trace cụ thể | Không mặc định là mọi request trong toàn hệ thống |
| **Trace view với spans** | Đọc latency, lỗi và quan hệ parent-child | Không tự là trạng thái health liên tục của dịch vụ |
| **Span/TraceQL metrics khi backend hỗ trợ** | Nếu trả chuỗi số, dùng Time series/Stat/Table sau khi kiểm tra units | Không coi count đã sample là traffic đầy đủ nếu chưa xác minh sampling |

Ví dụ TraceQL truy vấn traces theo service:

```traceql
{ resource.service.name = "checkout" }
```

Truy vấn trên không tự sinh một bảng `requests_per_second`. Nếu muốn metric dựa trên spans, cần query/metrics pipeline được Tempo và phiên bản cho phép; kiểm tra sampling, retention, attributes và units.

### 13.2. Dùng Transformations để làm bảng điều tra trace

Nếu **một nguồn tương thích** đã trả bảng gồm `trace_id`, `service`, `duration_ms`, `error`, ta có thể:

1. Filter fields giữ các cột cần đọc.
2. Convert field type cho duration nếu đang là string hợp lệ.
3. Sort by `duration_ms` để xem requests chậm.
4. Dùng **data link** theo trace_id sang Tempo.
5. Đặt unit đúng và đọc giá trị gốc trong Inspect.

Nhưng nếu bảng chỉ chứa **traces được sample**, đừng đặt tên “Top 100 yêu cầu chậm nhất của production” mà không ghi giới hạn sampling. Một số traces chậm thật có thể không nằm trong tập đã thu thập.

## 14. Chọn visualization theo hình dạng dữ liệu cuối

| Visualization | Dạng dữ liệu mục tiêu | Transformation có thể hữu ích | Cần tránh |
|---|---|---|---|
| **Time series** | Field time + một/nhiều field số theo thời gian | Labels to fields, Prepare time series, filter | Reduce làm mất Time, convert Time thành string |
| **Stat** | Một số đại diện hoặc mỗi series một số có ý nghĩa | Reduce Last/Max/Mean tùy mục đích | Nhầm Last với Max, No data thành 0 |
| **Gauge/Bar gauge** | Giá trị số và dải Min/Max rõ ràng | Reduce, Group by, Organize | Unit/dải 0–1/0–100 không nhất quán |
| **Table** | Các hàng/cột có tên, type và khóa rõ | Join, Group by, Organize, Convert | Join 1-n, lọc mất trường, trùng tên |
| **Pie chart** | Các phần **không chồng lặp** của một tổng dương | Group by theo category, Reduce phù hợp | Dùng Total của nhiều điểm RPS làm tổng requests |
| **State timeline** | Time/state series hoặc intervals start/end | Convert field type, prepare/pivot dữ liệu | Nối null thành UP hoặc kéo dài state vô hạn |
| **Status history** | Các mẫu state riêng theo thời gian | Chuẩn hóa time/state fields | Gộp mẫu làm mất thông tin mật độ lấy mẫu |
| **Logs/Explore** | Dòng log có timestamp, labels và text | Extract/filter với data frames tương thích | Bắt log lines thành metric số không có query đúng |
| **Trace view** | Trace/span structure | Truy vấn/query thích hợp của Tempo | Cắt quan hệ spans để cố vẽ như data frame metric |
| **Node graph** | Edges `id/source/target`, nodes tùy chọn | Join, Rename, Organize đúng schema | Suy edge từ tên service cùng xuất hiện mà không có chứng cứ |

### 14.1. Một bước tính phù hợp không có nghĩa panel cuối phù hợp

Nếu output là một số `0.98`, người dùng cần biết đó là:

- CPU utilization 98% (dữ liệu 0–1).
- Error ratio 0,98%.
- Latency 0,98 giây.
- Availability 98%.
- Một chỉ số không có đơn vị.

**Transformation chỉ tạo field/value**; việc gán **unit và ngữ nghĩa** vẫn phải được kiểm chứng bằng định nghĩa query/metric.

## 15. Debug pipeline một cách có hệ thống

### 15.1. Explore: kiểm tra nguồn trước

Mở **Explore** với data source đúng, chạy query một mình để trả lời:

- Query có lỗi cú pháp, timeout hoặc permission không?
- Time range/tenant/environment có đúng không?
- Data frame có fields gì, labels gì?
- Counter/gauge/rate có đơn vị nào?
- Có series nào biến mất do filters không?

Không bắt đầu bằng cách đổi visualization khi query chưa trả dữ liệu đúng.

### 15.2. Query inspector: xem request thực

Trong panel, mở **Inspect → Query / Query inspector** tùy phiên bản:

- Query text hoặc request đã gửi tới backend.
- Variables được nội suy, nếu UI có thể hiện.
- Instant/Range, time range, interval/step.
- Response error, latency và dữ liệu trả về.
- Ref ID của Query A/B.

**Query inspector** giúp thấy tầng truy vấn, còn **transformations debugger/Inspect Data** giúp thấy tầng biến đổi. Hai công cụ trả lời hai nhóm câu hỏi khác nhau.

### 15.3. Debug từng transformation

Theo tài liệu Grafana, các bước transformation trong panel editor có thể cung cấp **debug input/output** và thao tác **disable** để cô lập lỗi.

Quy trình:

1. Xác nhận output của Query A/B trước transformations.
2. Bật từng transformation theo thứ tự.
3. Với mỗi bước, xem số frames/fields/rows, names/types/labels, sample values.
4. Ghi sự thay đổi so với input.
5. Nếu output sai, vô hiệu bước đó để xem lỗi bắt đầu từ đâu.
6. Đảo thứ tự **chỉ sau khi hiểu** dependency giữa các bước.
7. Sau khi pipeline đúng, kiểm tra overrides và visualization.
8. Save/reload và chạy lại các tình huống biên.

### 15.4. Inspect → Data: xem dữ liệu cuối

**Inspect → Data** thường cho thấy dữ liệu panel sau transformations; field options/overrides **không nhất thiết** được áp trong dạng raw. Với các phiên bản hỗ trợ, có thể chọn cách xem/export được định dạng hoặc không, và chọn result set khi có nhiều queries.

Cần ghi:

| Tiêu chí | Điều xác minh |
|---|---|
| **Frames** | Có bao nhiêu frames sau pipeline? |
| **Fields** | Tên/loại/labels có đúng? |
| **Rows** | Số hàng có đổi bất thường? |
| **Time** | Timestamp type, timezone và alignment |
| **Null** | Có do backend thiếu mẫu hay join/filter tạo ra? |
| **Units** | Giá trị gốc biểu diễn gì? |
| **Group/aggregate** | Tổng có bị nhân, chia hoặc lược bỏ? |
| **Links/overrides** | Matcher/field reference còn áp đúng không? |

Nếu không thể quan sát output trung gian trong phiên bản đang dùng, hãy thử **tắt từng transformation trong bản sao panel** và đọc kết quả lần lượt.

### 15.5. Một sơ đồ chẩn đoán nhanh

```mermaid
flowchart TD
    A["Panel có kết quả sai hoặc No data"] --> B{"Explore/query có dữ liệu đúng?"}
    B -->|Không| C["Sửa query, data source, labels, quyền, time range"]
    B -->|Có| D{"Data frames đầu vào đúng type/shape?"}
    D -->|Không| E["Sửa format query hoặc parse/convert hợp lệ"]
    D -->|Có| F["Debug từng transformation theo thứ tự"]
    F --> G{"Sau bước nào sai rows/fields/values?"}
    G -->|Join| H["Kiểm tra khóa, kiểu join, time alignment, 1-n"]
    G -->|Reduce/Group| I["Kiểm tra phép tổng hợp và đơn vị"]
    G -->|Filter/Rename| J["Kiểm tra field bị bỏ, tên và metadata"]
    G -->|Calculation| K["Kiểm tra mẫu số 0, đơn vị, null"]
    H --> L["Inspect Data cuối"]
    I --> L
    J --> L
    K --> L
    L --> M{"Data đúng, hiển thị vẫn sai?"}
    M -->|Có| N["Kiểm tra panel type, unit, override, threshold, link"]
    M -->|Không| O["Save, reload, nghiệm thu"]
    N --> O
```

## 16. Những lỗi thường gặp và cách phát hiện

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra ưu tiên |
|---|---|---|
| Table tăng gấp đôi số hàng | Join một-nhiều theo khóa không duy nhất | Kiểm tra khóa và số hàng trước/sau |
| Time series bị mất Time | Reduce quá sớm hoặc Convert field type sai | Xem output transformation ngay trước panel |
| Tỷ lệ lỗi trống | Numerator không có series, labels không khớp, mẫu số 0 | So PromQL và bảng nguồn |
| Stat hiện 0% xanh khi không có traffic | Fill null=0, value mapping sai, phép chia 0/0 | Inspect Data thô và policy No data |
| Labels bị mất | Group/Join/Organize bỏ trường định danh | So danh sách labels/fields trước/sau |
| Một service bị cộng chung nhiều cluster | Aggregation chỉ giữ service, bỏ cluster | Giữ khóa environment/cluster/service đúng |
| Pie chart luôn 100% sau Top N | Lọc bỏ nhóm làm đổi mẫu số | So tổng lát với tổng nguồn |
| Giá trị giảm/nhảy bất thường sau Group by | Tổng của rates, percentiles hoặc duplicate rows | Kiểm tra tính cộng được |
| Logs count hiển thị requests/s | Đổi LogQL count→rate hoặc override unit sai | Xem query và đơn vị |
| Tempo link mất trace ID | Filter/Organize/Reduce đã bỏ field | Kiểm tra field reference và URL |
| Một field phần trăm hiển thị bytes | Matcher override theo tên cũ/regex rộng | Kiểm tra fieldConfig và tên cuối |
| Transform không chạy trên Query B | Filter theo query/ref ID, ref ID thay đổi | Xem ref IDs và transformation filter |
| Nút debug thấy input khác kỳ vọng | Bước trước đã đổi kết quả | Kiểm tra thứ tự pipeline |
| Kết quả mỗi lần refresh khác | Time range tương đối, options/labels thay đổi | Cố định absolute range, variables |
| Query chậm khi join nhiều sources | Trả về quá nhiều rows/series rồi mới transform | Đẩy lọc/aggregation xuống backend |
| Dashboard đẹp nhưng người xem khác bị trống | Quyền data source/tenant khác, variable default | Test bằng tài khoản Viewer |

## 17. Bảo toàn tính đúng đắn và hiệu năng

### 17.1. Không dùng transformation để che thiếu dữ liệu

Phân biệt:

- **0**: một giá trị số hợp lệ đã được backend/tính toán xác nhận.
- **null**: field không có giá trị ở hàng/mốc.
- **Không có series**: query không trả series phù hợp.
- **Query error**: dữ liệu không đáng tin để kết luận.
- **Không có sự kiện**: có thể là hành vi bình thường của Loki/tracing, nhưng không tự bằng hệ thống khỏe.

Thay null bằng 0 có thể làm một error-ratio panel trông xanh khi metric pipeline ngừng hoạt động. Chỉ dùng phép fill có **quy tắc nghiệp vụ rõ và kiểm chứng nguồn vẫn thu thập đầy đủ**.

### 17.2. Bảo toàn đơn vị qua pipeline

Một ví dụ có thể đi qua nhiều phép biến đổi:

```text
Prometheus:
  http_request_duration_seconds_bucket
       ↓ rate()/histogram_quantile()
  p95 latency (seconds)
       ↓ Add calculation × 1000
  p95 latency (milliseconds)
       ↓ Unit = milliseconds
  Panel Table / Time series
```

Nếu bỏ bước nhân 1000 mà vẫn đặt tên `latency_ms` và unit milliseconds, biểu đồ sai. Nếu nhân 1000 hai lần, số liệu lớn hơn thực tế 1000 lần.

Ghi rõ đơn vị ở **query, intermediate fields và field options**, nhất là với bytes/MiB/GiB, seconds/ms, ratio 0–1/percent 0–100, count/rate.

### 17.3. Đẩy tính toán xuống backend khi có lý do

Transformation xử lý **dữ liệu đã chuyển về Grafana**, nên nếu một query phải trả hàng triệu dòng raw logs hoặc hàng nghìn series trước khi filter:

- Tốn network và bộ nhớ.
- Có thể vượt giới hạn Max data points/timeouts.
- Khó kiểm soát cardinality hoặc join n-n.
- Dễ tạo output thiếu do backend đã giới hạn kết quả từ trước.

Khi có thể, chọn **query-side filtering/aggregation** (PromQL, LogQL metric query, SQL aggregate) để chỉ trả phần cần thiết. Nhưng không xóa nhãn/khóa cần dùng cho phép join hoặc drill-down.

### 17.4. Panel transform không phải kho dữ liệu chuẩn

Nếu nhiều dashboards và alerts cần **cùng một công thức SLI**, cân nhắc định nghĩa ở backend/recording rule/model chung thay vì lặp công thức thủ công trong nhiều panel transformations. Cần biết:

- Ai sở hữu công thức?
- Nó có được kiểm thử khi labels/time range thay đổi không?
- Alert evaluation có dùng cùng logic không?
- Có theo dõi phiên bản và review thay đổi không?

Một transformation chỉ nằm trong cấu hình panel có thể khó tái sử dụng/đối chiếu với alerting nếu mỗi nơi diễn giải khác nhau.

## 18. Biến dashboard, ref ID và thứ tự phụ thuộc

### 18.1. Variables có thể đổi tập fields

Ví dụ variable `$service` chọn `checkout` thì Labels to fields tạo cột `checkout`. Khi chọn `payment`, cột đó có thể biến mất và cột `payment` xuất hiện.

Một **Filter fields by name** đang giữ cứng `checkout` có thể làm panel trống khi đổi sang payment. Nếu dùng regex dựa trên quy ước tên, cần kiểm tra **cả fields mới và fields không nên match**.

### 18.2. Ref ID có thể thay đổi sau merge/join

Trong các phiên bản Grafana hiện đại, một số transformations có thể sinh **ref ID** từ các queries đầu vào. Ví dụ một merge của queries A và B có thể tạo ID dẫn xuất. Nếu thêm/bỏ query hoặc một query không trả dữ liệu, ID đầu ra có thể thay đổi và một transformation **Filter data by query refId** phía sau không còn chọn đúng nguồn.

Tài liệu Grafana nêu **khả năng đặt ref ID tĩnh** cho một số transformation, ví dụ Merge series/tables, Join by field, Join by labels, Series to rows và một số chế độ Reduce. Chỉ dùng khi UI/phiên bản hỗ trợ và bảo đảm ID **không trùng**, có quy ước bền vững.

### 18.3. Đặt phạm vi transformation cho đúng query

Khi panel có Query A (Prometheus throughput) và Query B (Loki log rate):

- Một phép rename chung có thể áp lên fields cả hai nguồn.
- Một phép lọc theo query có thể bị mất hiệu lực sau bước join đã hợp nhất frames.
- Một phép tính tỷ lệ trên số từ hai nguồn không nên được thực hiện nếu metrics không cùng đối tượng và định nghĩa.
- Data source/tenant và quyền truy cập phải được giữ rõ.

Lưu ý: **chained transformations là một pipeline**, không phải các “script độc lập” có thể hoán đổi tùy ý.

## 19. Provisioning, field overrides và quyền truy cập

Một dashboard Grafana có thể lưu các transformations trong panel JSON, cùng queries và field configuration. Khi quản lý dashboard qua file hoặc GitOps/provisioning, cần coi những thay đổi transformation là thay đổi **logic trình bày và có thể là logic số liệu**.

### 19.1. Cấu hình minh họa ở mức khái niệm

```json
{
  "targets": [
    {"refId": "A"},
    {"refId": "B"}
  ],
  "transformations": [
    {
      "id": "joinByField",
      "options": {
        "byField": "Time",
        "mode": "outer"
      }
    }
  ]
}
```

**Đây là fragment minh họa, không phải panel JSON hoàn chỉnh để import.** Tên và shape thực của `options` có thể khác theo phiên bản Grafana và loại join. Sau khi cấu hình trong UI, hãy dùng **Inspect → JSON / dashboard export** để xem cấu trúc thật được instance của bạn lưu.

### 19.2. Review change theo pipeline

Trước khi merge một thay đổi dashboard JSON, reviewer nên xác nhận:

1. Thứ tự transformations có hợp lý không?
2. Có transformation nào thêm/bỏ rows, fields hoặc labels?
3. Join có khóa và cardinality rõ không?
4. Reduction còn đúng ý định Stat/Gauge/Time series?
5. Field names cuối có làm overrides hoặc data links ngừng khớp không?
6. Thresholds/units còn đúng giá trị sau calculation không?
7. Zero/null/No data có giữ nguyên sự khác biệt?
8. Links sang Loki/Tempo còn context đúng không?
9. Data source UID/tenant/quyền có hoạt động ở môi trường triển khai không?
10. Đã Save/reload và readback trên instance đích chưa?

Không coi dashboard render thành công là bằng chứng duy nhất. Cần ít nhất một **bảng đối chiếu giá trị đầu vào/đầu ra**.

### 19.3. Bảo mật dữ liệu

Transformations **không phải lớp bảo mật** để ẩn trường nhạy cảm đã query về client/panel. Nếu một field chứa secrets hoặc personal data, cần **không truy vấn/không cấp quyền trả field ấy từ đầu** theo chính sách. Ẩn cột trong Table hoặc Filter fields by name không thay thế authorization, access controls và hạn chế dữ liệu phía backend.

## 20. Tình huống điều tra: tỷ lệ lỗi 5xx sau một phép Join tăng gấp đôi

**Bối cảnh:** dashboard `Checkout Operations` lấy RPS và error RPS theo service. Một kỹ sư thêm query bảng pod health và Join theo `service` để hiển thị trong Table. Sau thay đổi, tổng RPS trong bảng tăng gấp đôi, trong khi Prometheus Time series gốc không đổi.

### 20.1. Input minh họa

**RPS từ Prometheus:**

| service | rps |
|---|---:|
| checkout | 100 |
| payment | 60 |

**Pod health:**

| service | pod | healthy |
|---|---|---|
| checkout | checkout-a | true |
| checkout | checkout-b | true |
| payment | payment-a | true |

Nếu Join theo `service`, có thể tạo hai hàng checkout cùng RPS=100. Một bước Group by tiếp theo cộng RPS của checkout thành **200**.

### 20.2. Từng bước xác minh

1. Cố định time range và variables; chụp bảng RPS gốc từ Explore.
2. Kiểm tra Query inspector: các queries dùng đúng datasource và labels?
3. Debug transformation Join: **input rows = 2 + 3**, output có bao nhiêu hàng và key?
4. Ghi nhận `checkout` xuất hiện hai lần.
5. Vô hiệu Group by/Sum để xác định vì sao RPS tăng.
6. Quyết định cấp độ mong muốn: mỗi **service** một hàng hay mỗi **pod** một hàng?
7. Nếu mỗi service một hàng, cần tổng hợp pod health thành **một kết quả per service** trước join, với quy tắc có nghĩa, ví dụ tổng số pod sẵn sàng so với số pod kỳ vọng; không giữ RPS trùng theo pod để cộng.
8. Nếu mục tiêu là mỗi pod, cần metric RPS **theo pod** và khóa join tương ứng, không sao chép RPS cấp service sang từng pod rồi gọi đó là tải pod.
9. Sau sửa, đối chiếu tổng RPS với query gốc: 100+60=160, không phải 260.
10. Save/reload, thử biến chọn nhiều services và điều kiện No data.

**Kết luận:** kỹ thuật Join đã thực hiện phép kết hợp có thể đúng theo khóa `service`, nhưng kết quả **không đúng đơn vị phân tích**. Phải sửa khóa/aggregation, không chỉ đổi đơn vị/màu của Table.

## 21. Bài thực hành: từ truy vấn thô đến panel có data frame phù hợp

### Điều kiện lab

Có Grafana và quyền sửa một dashboard **thử nghiệm**, Prometheus data source được truy cập trong phạm vi được phép. Loki/Tempo là phần mở rộng nếu backend đã thu thập tương ứng. Các tên metric/labels trong ví dụ là giả định; phải xác minh trong Explore.

### Phần A — Nhận diện data frames

1. Mở Explore, chạy một PromQL trả nhiều series theo service, ví dụ `up` hoặc `rate(http_server_requests_total[5m])` nếu metric có thật.
2. Chuyển Table/Time series để xem frames, fields, timestamps và labels.
3. Ghi danh sách field types, units, số series, giá trị đầu/cuối.
4. Tạo Time series panel từ kết quả, chưa thêm transformations.
5. Mở Query inspector để xem query request và time range.
6. Mở Inspect → Data, lưu một bảng “before”.

### Phần B — Lọc, đổi tên và thay đổi shape

1. Thêm **Labels to fields** nếu nguồn nhiều series có labels phù hợp.
2. Kiểm tra fields sau bước này, đặc biệt tên service/cluster và các null.
3. Thử **Filter fields by name** để chỉ giữ các cột cần thiết; giải thích field nào bị loại.
4. Thêm **Organize fields by name** khi input tương thích, đổi tên và sắp xếp cột.
5. Kiểm tra lại field overrides/unit và data links nếu có.
6. Đảo thử thứ tự transformation trong bản lab, ghi rõ điều gì thay đổi; sau đó khôi phục thứ tự đúng.

### Phần C — Join và Calculation

1. Chuẩn bị hai queries có cùng **service và time alignment**, một query RPS và một query errors/s (có metric thật hoặc dữ liệu lab được cung cấp).
2. Ghi expected table có Time, RPS và Errors/s.
3. Thêm **Join by field** theo khóa đúng, kiểm tra Inner/Outer nếu UI hỗ trợ.
4. Dùng **Add field from calculation** tạo ratio rồi ×100, hoặc dùng query backend ratio để đối chiếu.
5. Xác minh 100 RPS và 2 errors/s cho 2%; 80 RPS và 4 errors/s cho 5%.
6. Thử trường hợp RPS=0 và lỗi=0; kết quả phải được coi **không xác định**, không mặc định là 0%.
7. Thử timestamps lệch nhau và ghi null sau join; không lấp 0 mà không có quy tắc.

### Phần D — Reduce, Group và lựa chọn panel

1. Chọn Time series và thử Reduce → Last; xem field Time có còn không.
2. Thử Reduce → Max; so kết quả với Last và giải thích câu hỏi khác nhau.
3. Nếu có bảng category/count hợp lệ, thử Group by category/Sum và tạo Table hoặc Pie chart.
4. Chứng minh các nhóm của Pie không chồng lặp và cộng đúng thành tổng; khi có Top N ghi rõ mẫu số.
5. Thử một State timeline với dữ liệu trạng thái đã có, phân biệt time/state với null.
6. Gỡ những phép biến đổi không có ý nghĩa cho panel cuối.

### Phần E — Loki và Tempo (nếu có dữ liệu)

1. Với Loki, thử LogQL log query để xem raw logs và một metric query `count_over_time()`.
2. Chỉ dùng Table/Time series phù hợp với dạng kết quả, không gọi log lines thô là numeric data frame.
3. Nếu có log JSON, thử Extract fields/Convert field type trên dữ liệu lab tương thích.
4. Giữ trace_id dạng string và kiểm tra data link tới Tempo sau filter/organize.
5. Nếu có span metrics hoặc TraceQL metrics, xác nhận sampling/units trước khi tính tổng hợp.
6. Không biến một trace đơn lẻ thành throughput toàn dịch vụ.

### Phần F — Nghiệm thu & bàn giao

1. Dùng transformation debugger để kiểm tra **input/output từng bước** nếu phiên bản hỗ trợ.
2. Vô hiệu từng bước rồi bật lại; xác định bước đầu tiên thay đổi số rows hoặc values.
3. Thử các biến dashboard multi-select/*All*, time ranges khác nhau, No data và null.
4. So các con số cuối với query gốc hoặc một phép tính độc lập, ghi sai số/chênh lệch.
5. Save dashboard và reload; đọc lại transformations, field options, links.
6. Nếu dùng provisioning, kiểm tra cấu hình đã deploy và người xem mục tiêu có quyền data source.

### Phiếu nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Nêu đúng vai trò của query, data frames, transformations, field options và visualization |
| **AC-02** | Phân biệt wide/long/multiple frames, đúng time/number/string/labels |
| **AC-03** | Chọn được Filter/Organize/Labels to fields cho yêu cầu Table cụ thể |
| **AC-04** | Giải thích bằng ví dụ vì sao thứ tự Filter → Reduce khác Reduce → Filter |
| **AC-05** | Join đúng khóa và phát hiện được join 1-n làm tăng số hàng/tổng |
| **AC-06** | Tính field tỷ lệ lỗi đúng đơn vị và xử lý mẫu số 0/No data minh bạch |
| **AC-07** | Phân biệt Reduce Last, Max, Mean, Total theo câu hỏi vận hành |
| **AC-08** | Không dùng các phép tổng hợp sai ngữ nghĩa cho percentile/rate |
| **AC-09** | Biết khi nào dùng transformations ở panel và khi nào đẩy tính xuống PromQL/LogQL/SQL |
| **AC-10** | Sử dụng Explore, Query inspector, Inspect Data và debug từng transformation |
| **AC-11** | Sau transform, unit/overrides/data links còn trỏ đúng field |
| **AC-12** | Đổi variable/time range không âm thầm làm mất series hoặc đổi mẫu số |
| **AC-13** | Save/reload/provisioning và quyền Viewer được kiểm tra |
| **AC-14** | Với Loki/Tempo, phân biệt log event/trace với chuỗi số được tính hợp lệ |

## 22. Checklist trước khi bàn giao panel có transformations

- [ ] Đã viết rõ **câu hỏi** mà panel cần trả lời.
- [ ] Query gốc trả dữ liệu đúng service, environment, tenant và time range.
- [ ] Đã xác định data frames gốc: **fields/types/labels/rows**.
- [ ] Mỗi transformation có mục đích và **điều kiện đầu vào/đầu ra** rõ.
- [ ] Thứ tự transformations đã được giải thích; không Reduce trước khi cần Time/keys.
- [ ] Filter không loại field cần cho join, links hoặc kiểm chứng.
- [ ] Join có khóa đúng loại/đơn vị quan sát, không nhân bản 1-n ngoài ý muốn.
- [ ] Group by và Reduce dùng hàm tính có **ngữ nghĩa** đúng.
- [ ] Nếu tính phần trăm, numerator/denominator cùng phạm vi/cửa sổ và mẫu số hợp lệ.
- [ ] Không lấp **No data/null** thành 0 nếu chưa có quy tắc và bằng chứng.
- [ ] Conversion không nhầm **giây/ms**, **bytes/GiB**, **0–1/0–100**.
- [ ] Các labels quan trọng như service, cluster, pod không bị gộp sai.
- [ ] Data frame cuối phù hợp visualization đã chọn.
- [ ] Field overrides/thresholds/axis/links vẫn khớp fields sau rename/transform.
- [ ] Đã debug input/output ít nhất các bước Join/Reduce/Calculation.
- [ ] Đã đối chiếu số liệu cuối với query gốc hoặc phép tính độc lập.
- [ ] Đã thử đổi variables, time range, multi-select, *All* và trường hợp thiếu dữ liệu.
- [ ] Số series/rows và chi phí query không vượt nhu cầu vận hành.
- [ ] Dashboard Save/reload đúng; provisioning và quyền truy cập đã được xác minh.
- [ ] Không dùng transformations như cách thay thế phân quyền backend.

## 23. Câu hỏi tự kiểm tra

1. Vì sao cùng kết quả Prometheus có thể cần transformations khác nhau khi chọn Table và Time series?
2. Data frame của Grafana chứa những thành phần nào ngoài values?
3. Sự khác nhau giữa wide, long và multiple frames là gì?
4. Transformation khác field override ở lớp xử lý nào?
5. Vì sao Grafana áp transformations **theo thứ tự** lại quan trọng?
6. Khi Reduce làm mất Time, phép Join theo timestamp sau đó gặp vấn đề gì?
7. Filter fields by name và Filter data by values khác nhau thế nào?
8. Vì sao Organize fields by name không phải cách tổng hợp nhiều queries tùy ý?
9. Labels to fields có thể làm mất/nghép sai thông tin cluster thế nào?
10. Khi join Table A một hàng service với Table B hai hàng pod cùng service, vì sao RPS có thể nhân đôi?
11. Outer join giữ được hàng không khớp nhưng gây rủi ro gì về null?
12. Khi tính error ratio, vì sao 0 errors/s chia 0 RPS không bằng 0%?
13. Add field from calculation có thay thế được PromQL `rate()` đối với raw counter không? Vì sao?
14. Reduce → Total trên các giá trị RPS có tự ra tổng requests trong một giờ không?
15. Vì sao không nên lấy trung bình p95 latency của nhiều pods?
16. Nếu Convert field type chuyển `"230"` thành number, nó có tự đổi ms thành seconds không?
17. Một LogQL query trả log lines có phải numeric time series cho Gauge không?
18. Vì sao một Tempo trace không tự là một chuỗi tổng traffic theo phút?
19. Khi panel thiếu series do variable thay đổi, cần kiểm tra Explore hay Inspect trước?
20. Query inspector và transformation debugger trả lời những câu hỏi khác nhau nào?
21. Vì sao Hide/Filter một field `trace_id` có thể làm data link bị lỗi?
22. Một transformation có thể đúng cú pháp mà sai nghiệp vụ trong tình huống nào?
23. Tại sao nên đẩy một phép aggregate nặng xuống backend khi có thể?
24. Dashboard được Save từ UI có chắc vẫn đúng khi provision lại từ Git không?
25. Vì sao việc ẩn một cột nhạy cảm trong Table không thay thế quyền data source?

## Ghi nhớ

**Transformations xử lý kết quả truy vấn để phù hợp với cách hiển thị, không thay thế việc đo đạc và không tự làm dữ liệu đúng hơn.** Cần hiểu data frame đầu vào, chọn chuỗi phép biến đổi theo thứ tự có chủ đích, kiểm tra khóa join, đơn vị và cách tính, rồi mới cấu hình panel.

Quy trình đáng tin là **query đúng → frame đúng → transformation input/output đúng → field options đúng → visualization đúng → Save/readback**. Với Prometheus, ưu tiên tính rate/ratio từ dữ liệu counter đúng ngữ nghĩa; với Loki, phân biệt log lines và log metrics; với Tempo, giữ nguyên ý nghĩa traces/spans và chỉ dùng numeric metrics khi backend thực sự cung cấp. Một panel có thể hiển thị đẹp và vẫn sai số liệu, vì vậy **kiểm chứng bằng Explore, Query inspector, Inspect Data và kết quả từng bước** là điều bắt buộc.

## Tài liệu tham khảo

- [Grafana Docs — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): chức năng transformations, thứ tự áp dụng, debug input/output, disable và các loại transformation.
- [Grafana Docs — The panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Inspect Data, Query, JSON, data frame và xuất dữ liệu để kiểm tra.
- [Grafana Docs — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/): luồng query, transformations và lựa chọn xử lý trong panel editor.
- [Grafana Learning Path — Plan your transformations](https://grafana.com/docs/learning-paths/data-transformation/plan-transformations/): chọn Group by, Calculation, Join và Organize theo bài toán.

