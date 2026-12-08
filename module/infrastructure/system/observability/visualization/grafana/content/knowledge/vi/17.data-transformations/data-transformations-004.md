# Lọc theo trường, giá trị hoặc định danh truy vấn

> **Chương:** Biến đổi dữ liệu  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một panel Grafana có thể nhận nhiều trường dữ liệu, hàng nghìn điểm quan sát hoặc kết quả từ nhiều truy vấn **A, B, C**. Người vận hành thường không cần hiển thị tất cả: bảng sức khỏe dịch vụ chỉ cần một số cột; bảng log chỉ cần sự kiện lỗi; biểu đồ thử nghiệm có thể tạm chỉ dùng query A và C. Nếu áp dụng nhầm cách lọc, người học có thể **ẩn một cột trong khi vẫn giữ các hàng không cần**, **lọc mất dữ liệu trước khi tổng hợp**, hoặc **nghĩ rằng đã ngừng chạy một query trong khi thực tế chỉ ẩn kết quả**.

Bài này tập trung vào ba transformation của Grafana: **Filter fields by name** (lọc trường/cột), **Filter data by values** (lọc hàng hoặc điểm dữ liệu theo điều kiện) và **Filter data by query refId** (lọc các data frames gắn với định danh truy vấn). Người học sẽ hiểu dữ liệu trước/sau từng bước, sắp đúng thứ tự transformation, kiểm tra trong panel editor/Inspect và biết lúc nào nên chuyển phép lọc xuống Prometheus, Loki hoặc backend.

**Kết quả mong đợi:** Phân biệt ba kiểu lọc và phạm vi tác động; chọn đúng include/exclude, Match all/any, regex, null và điều kiện số; dùng refId A/B/C đúng ngữ nghĩa; xây pipeline có thể kiểm chứng; tránh nhầm ẩn dữ liệu với bảo mật hoặc tối ưu tải truy vấn.

## 1. Nắm hình dạng dữ liệu trước khi chọn bộ lọc

Trong Grafana, query trả về một hay nhiều **data frames**. Mỗi frame gồm **fields**; mỗi field có tên, kiểu dữ liệu và một chuỗi giá trị theo các hàng tương ứng. Time series, Table, logs đã parse hoặc dữ liệu traces có thể có cấu trúc khác nhau.

~~~mermaid
flowchart LR
    A["Prometheus, Loki, Tempo, SQL..."] --> Q["Query A / B / C"]
    Q --> F["Data frames"]
    F --> T1["Transform 1"]
    T1 --> T2["Transform 2"]
    T2 --> T3["Transform 3"]
    T3 --> V["Table / Time series / Stat..."]
~~~

Ví dụ data frame kết quả dạng bảng:

| environment | service | request_rate | error_ratio | p95_seconds | owner |
|---|---|---:|---:|---:|---|
| staging | checkout | 125.7 | 0.024 | 0.82 | commerce |
| staging | payment | 68.2 | 0.004 | 0.24 | payments |
| staging | inventory | 41.0 | 0.000 | 0.12 | supply |
| staging | search | 23.5 | *null* | 0.42 | discovery |
| production | checkout | 180.0 | 0.070 | 1.90 | commerce |
| production | payment | 95.0 | 0.013 | 0.75 | payments |

Đây là **dữ liệu giả lập**, không phải kết quả mặc định của Prometheus. `request_rate` tính bằng requests/second; `error_ratio` là tỷ số 0–1; `p95_seconds` là số giây; `null` nghĩa là không có giá trị hợp lệ ở ô đó, **không đồng nghĩa 0% lỗi**.

### Ba chiều của phép lọc

| Cần làm | Đối tượng bị tác động | Transformation tương ứng |
|---|---|---|
| Chỉ hiển thị `service`, `error_ratio`, `p95_seconds` | **Fields / columns** | **Filter fields by name** |
| Chỉ giữ các hàng `environment=staging` và `p95_seconds > 0.2` | **Rows / data points** | **Filter data by values** |
| Chỉ dùng output của query **A** và **C**, bỏ **B** khỏi pipeline hiển thị | **Frames/results theo query refId** | **Filter data by query refId** |

Ba transformation này **không hoán đổi được**. Một field tên `service` không phải một query refId; một query A không phải một hàng; một hàng có `error_ratio=0.024` không phải toàn bộ series có tên checkout.

## 2. Chọn đúng công cụ trước khi lọc

Không phải mọi nhu cầu “bỏ bớt dữ liệu” đều nên dùng transformation. Cần phân biệt:

| Cách xử lý | Ví dụ | Nó thực hiện ở đâu? | Khi nên ưu tiên |
|---|---|---|---|
| **Filter tại nguồn/query** | PromQL label selector, LogQL stream filter, SQL WHERE | Tại data source/backend theo ngữ nghĩa nguồn | Giảm dữ liệu cần truy xuất, giới hạn phạm vi và tiết kiệm tài nguyên khi có thể |
| **Filter fields by name** | Bỏ `owner`, chỉ giữ `service` và hai số đo | Trong pipeline transformations của panel | Chỉ cần một số cột để trình bày |
| **Filter data by values** | Giữ những hàng p95 lớn hơn 0,2 s | Trong pipeline transformations | Lọc kết quả đã trả về theo field có sẵn |
| **Filter data by query refId** | Ẩn kết quả B, giữ A/C | Trong pipeline transformations | Panel có nhiều query cần chọn nguồn hiển thị |
| **Field override / Hide in visualization** | Thay màu/đơn vị hoặc không vẽ một field | Cấu hình hiển thị của visualization | Tùy biến cách trình bày mà không đổi logic lọc trước đó |
| **Ẩn hoặc vô hiệu hóa query trong editor** | Hide/Disable của query B | Hành vi có thể phụ thuộc Grafana và plugin | Khi chủ ý quản lý query, cần kiểm chứng request đã gửi |

**Quy tắc:** Nếu muốn tránh tải hàng triệu log lines, không nên lấy hết rồi mới dùng Filter data by values để giữ 20 hàng. Lọc ở Loki hoặc nguồn trước. Transformation hữu ích để **chuẩn bị hình dạng dữ liệu cho panel**, không phải hàng rào bảo mật hay bảo đảm giảm tải backend.

## 3. Filter fields by name: giữ đúng những trường cần hiển thị

**Filter fields by name** loại bỏ các fields không được chọn khỏi kết quả bước transformation. Trong một bảng, điều này thường tương đương giữ một số **cột**; trong một Time series dạng rộng, có thể tương đương chọn các chuỗi/fields để vẽ.

### 3.1. Thao tác trong panel editor

1. Mở dashboard → chọn **Edit** ở panel cần chỉnh.
2. Kiểm tra query và chọn **Table view** hoặc **Inspect → Data** (tùy phiên bản) để đọc những field hiện có.
3. Chuyển sang **Transformations → Add transformation**.
4. Tìm **Filter fields by name**.
5. Chọn các fields muốn giữ bằng **manual selection**, hoặc dùng **regular expression** cho những tên có quy luật.
6. Quan sát kết quả ngay sau bước transformation và xác nhận những trường cần thiết vẫn có mặt.
7. Nếu muốn đổi tên/sắp cột, thêm **Organize fields by name** ở bước tiếp theo khi đầu ra đáp ứng điều kiện của transformation đó.

Ví dụ giữ `service`, `error_ratio` và `p95_seconds` từ bảng phần 1:

| service | error_ratio | p95_seconds |
|---|---:|---:|
| checkout | 0.024 | 0.82 |
| payment | 0.004 | 0.24 |
| inventory | 0.000 | 0.12 |
| search | *null* | 0.42 |
| checkout | 0.070 | 1.90 |
| payment | 0.013 | 0.75 |

**Kết quả:** Số hàng vẫn là **6**; chỉ số cột giảm từ 6 xuống 3. Việc `environment` bị bỏ khỏi bảng **không làm các hàng production biến mất**. Đây là lỗi quan sát rất thường gặp.

### 3.2. Chọn theo regular expression

Nếu muốn giữ toàn bộ các fields có tên dạng thống kê `p95_...` hoặc một nhóm field có tên xác định, có thể dùng regex. Ví dụ:

~~~regex
^(service|error_ratio|p95_seconds)$
~~~

Chỉ ba tên **khớp chính xác** được giữ. Với các fields theo tiền tố:

~~~regex
^latency_
~~~

Regex thứ hai chỉ giữ tên bắt đầu bằng `latency_`. Hãy kiểm tra việc match với **tên field thực tế tại vị trí transformation**; nhãn hiển thị trong legend có thể khác tên trường sau khi đã merge, rename hoặc chuyển labels thành fields.

**Đừng dùng regex quá rộng** như `.*error.*` mà không kiểm tra, vì nó có thể giữ cả `error_ratio`, `error_message` và `error_budget` dù ba field có ngữ nghĩa/kiểu khác nhau.

### 3.3. Dùng dashboard variable khi tên fields thay đổi

Tài liệu Grafana cho phép **dùng cú pháp dashboard variable trong input dạng text của transformations**, trong đó có Filter fields by name. Ví dụ data frame có nhiều fields được đặt theo tên service, và dashboard có biến `service`:

~~~text
${service}
~~~

Biểu thức trên được Grafana nội suy trước khi áp dụng transformation. **Kiểm tra kết quả thật** khi bật Multi-value/All: cách format biến mặc định có thể khác một regex bạn muốn; nếu dùng biến trong biểu thức regex, cần chọn formatter phù hợp và kiểm tra chuỗi sau nội suy. Không mặc định `All` nghĩa là “giữ mọi field” trong mọi cấu hình.

Nếu dữ liệu Prometheus chứa `service` dưới dạng **label**, nhưng frame chưa có field tên service hoặc chưa tách thành các fields mang tên từng service, Filter fields by name **không tự lọc rows theo giá trị label**. Hãy xem data frame thực và cân nhắc lọc tại query/label selector hoặc chuyển hình dạng dữ liệu đúng trước.

### 3.4. Đừng bỏ trường còn cần cho phép tính hoặc liên kết

Nếu phía sau pipeline có **Filter data by values** dựa trên `environment` nhưng bạn lọc bỏ `environment` ngay từ bước đầu, transformation sau có thể **không còn trường để kiểm tra**. Tương tự, bỏ `Time` trước khi dựng Time series có thể khiến visualization không còn trục thời gian hợp lệ.

Hãy giữ fields làm **khóa join, biến tính toán, timestamp hoặc data link** cho đến khi các bước phụ thuộc đã hoàn thành. Sau đó mới bỏ field chỉ dành cho hậu trường khỏi kết quả trình bày nếu phù hợp.

## 4. Filter data by values: lọc hàng theo điều kiện

**Filter data by values** giữ hoặc bỏ **những hàng/điểm dữ liệu** dựa trên giá trị của một hay nhiều fields. Đây là lựa chọn chính khi cần “chỉ xem các dịch vụ có p95 cao” hay “chỉ giữ log rows có level=error” **trên data frame đã trả về**.

### 4.1. Include và Exclude

| Filter type | Ý nghĩa | Ví dụ |
|---|---|---|
| **Include** | **Giữ** các hàng khớp điều kiện | Giữ `environment=staging` |
| **Exclude** | **Bỏ** các hàng khớp điều kiện | Bỏ những hàng `status="debug"` |

Trong panel editor:

1. Mở **Transformations → Add transformation → Filter data by values**.
2. Chọn **Filter type**: Include hoặc Exclude.
3. Chọn field cần đối chiếu, toán tử điều kiện và giá trị.
4. Nếu thêm nhiều điều kiện, chọn **Match all** (AND) hoặc **Match any** (OR).
5. Quan sát bảng kết quả và đối chiếu số hàng bị loại với dữ liệu thô.

### 4.2. Các điều kiện thường dùng

| Kiểu field | Điều kiện | Dùng để |
|---|---|---|
| Mọi kiểu phù hợp | **Is Null / Is Not Null** | Kiểm tra giá trị rỗng hoặc có dữ liệu |
| Mọi kiểu phù hợp | **Equal / Not Equal** | So bằng/khác một giá trị |
| Mọi kiểu phù hợp | **Regex** | So với biểu thức chính quy |
| Chuỗi | **Contains substring / Does not contain substring** | Tìm một phần thông điệp, thường không phân biệt chữ hoa/thường |
| Số | **Greater / Lower** | Lớn hơn/nhỏ hơn |
| Số | **Greater or equal / Lower or equal** | So với ngưỡng bao gồm giá trị bằng |
| Số | **In between** | Trong đoạn giá trị, hai biên được bao gồm theo tài liệu |
| Thời gian | **In between** | Lọc thời điểm trong một khoảng |

Danh sách cụ thể có thể thay đổi theo bản Grafana. **Điều kiện có cấu hình không hợp lệ hoặc chưa hoàn tất có thể bị bỏ qua**, theo tài liệu; phải đọc đầu ra thực tế, không tin rằng mọi điều kiện đang được thực thi chỉ vì nó hiện trong UI.

### 4.3. Ví dụ Include + Match all

Dùng lại bảng sáu hàng, muốn giữ **staging** và **p95 lớn hơn 0,2 giây**:

~~~text
Filter type: Include
Match: All
Condition 1: environment Equal staging
Condition 2: p95_seconds Greater 0.2
~~~

Kết quả:

| environment | service | request_rate | error_ratio | p95_seconds |
|---|---|---:|---:|---:|
| staging | checkout | 125.7 | 0.024 | 0.82 |
| staging | payment | 68.2 | 0.004 | 0.24 |
| staging | search | 23.5 | *null* | 0.42 |

Chỉ còn **3 hàng**; inventory bị loại vì `0.12 <= 0.2`, hai hàng production bị loại vì sai environment. **Giá trị null của search ở error_ratio vẫn còn**, vì ta chưa đặt điều kiện cho trường đó.

Nếu thêm điều kiện **error_ratio Is Not Null** và vẫn chọn Match all, chỉ còn **checkout và payment**. Điều này có thể hữu ích để tạo bảng “các service có đủ telemetry”, nhưng cũng có thể **giấu mất service search đang thiếu dữ liệu lỗi**. Cần xác định mục tiêu trước khi loại null.

### 4.4. Match any có nghĩa OR, không phải AND

Giữ những hàng **staging** **hoặc** **p95 > 1 giây**:

~~~text
Filter type: Include
Match: Any
Condition 1: environment Equal staging
Condition 2: p95_seconds Greater 1
~~~

Kết quả có **5 hàng**: cả bốn hàng staging **và** checkout production có p95 = 1,90 s. Payment production không khớp. Nếu người học dùng Match any nhưng đang muốn chỉ xem staging chậm, panel đã vô tình **đưa production vào kết quả**.

**Match all** phù hợp điều kiện giao nhau; **Match any** phù hợp phép hợp. Với **Exclude**, phải xem chính xác *những hàng khớp tất cả/bất kỳ điều kiện nào sẽ bị bỏ*, vì đổi Include thành Exclude không chỉ đảo một trường mà đảo hành vi của **tập điều kiện**.

### 4.5. Numeric field phải thật sự là number

Với `p95_seconds`, dùng điều kiện **Greater 0.2** khi dữ liệu chứa `0.82` (giây). Nếu một query trả chuỗi `"820ms"`, nó không tự có nghĩa là number `0.82`. Hãy xử lý tại nguồn hoặc dùng transformation chuyển kiểu/đơn vị phù hợp trước khi lọc. **Đặt Unit = seconds trong field override chỉ đổi cách hiển thị**, không biến chuỗi tùy ý thành number.

Tương tự, `error_ratio=0.024` là **2,4%**. Điều kiện `error_ratio Greater 0.01` là tỷ lệ lỗi lớn hơn 1%; nếu query đã nhân 100 thì ngưỡng phải dùng thang 0–100. Một biểu đồ có màu đẹp nhưng lọc nhầm thang tỷ lệ sẽ dẫn tới sai quyết định vận hành.

## 5. Null, zero, NaN và việc loại điểm dữ liệu

Các trạng thái dữ liệu cần phân biệt:

| Trạng thái | Ví dụ | Có nghĩa |
|---|---|---|
| **0 hợp lệ** | `error_ratio = 0` | Có một số đo bằng 0 theo định nghĩa nguồn |
| **null** | `error_ratio = null` | Không có giá trị trong field tương ứng |
| **NaN / Inf** | Kết quả chia 0 hoặc xử lý sai | Giá trị không hữu hạn, cần kiểm chứng |
| **Không có row/series** | Query không trả đối tượng nào | Không tương đương row có giá trị 0 |
| **Dữ liệu cũ (stale)** | Timestamp rất xa hiện tại | Có thể không mô tả trạng thái hiện thời |

Nếu mục tiêu là phát hiện **mất telemetry**, không nên lọc `Is Null` để xóa các hàng thiếu dữ liệu khỏi bảng tổng quan. Có thể tạo **bảng ngoại lệ** bằng cách *Include Is Null* để làm rõ hệ thống nào thiếu dữ liệu, trong khi bảng KPI chính vẫn phân biệt null/zero.

**Filter data by values không sửa metric ở Prometheus/Loki.** Nó thay tập điểm được đưa vào bước sau của panel. Với Time series, việc loại các điểm thời gian có thể tạo **đường đứt đoạn** hoặc thay cách nối điểm theo visualization; không nên coi đường mất điểm là bằng chứng nguồn không scrape.

## 6. Filter data by query refId: chọn kết quả A/B/C

Trong Grafana, mỗi query trong panel thường có định danh **A, B, C...**, gọi là **refId**. Một số transformation cũng có thể tạo data frame với refId riêng. **Filter data by query refId** cho phép giữ/bỏ **kết quả được gắn với query refId**, không xét giá trị của từng hàng.

### Ví dụ ba query trong cùng panel

| RefId | Query và kết quả | Mục đích |
|---|---|---|
| **A** | Prometheus: HTTP requests/second | Đường lưu lượng |
| **B** | Prometheus: HTTP 5xx/second | Đường số lỗi |
| **C** | Prometheus: p95 duration | Đường độ trễ |

Nếu panel chỉ cần hiển thị **A** và **B**, thêm **Filter data by query refId** rồi bỏ chọn **C**. Theo mô tả UI trong tài liệu Grafana, refId **được chọn/hiện sáng** là dữ liệu sẽ được giữ; refId **bị tắt/tối** là dữ liệu bị loại khỏi kết quả hiển thị. Quan sát lại preview vì cách biểu thị màu/label có thể thay đổi theo theme và phiên bản.

### Thao tác từng bước

1. Xác định panel có từ hai query trở lên và ghi refId **A/B/C**.
2. Mở **Transformations → Add transformation → Filter data by query refId**.
3. Chọn những query refIds muốn giữ.
4. Kiểm tra preview/Inspect để xác nhận kết quả chỉ còn frames từ những refIds được chọn.
5. Tạm bật lại query bị lọc để kiểm tra thay đổi không làm sai query gốc.

**Điểm quan trọng:** Transformation này **không được hỗ trợ với Graphite** theo tài liệu Grafana vì nguồn đó không hỗ trợ liên hệ output trở lại query tương ứng. Với nguồn khác, vẫn nên kiểm tra refId trên frame thực tế.

### Không phải nút “dừng truy vấn”

**Filter data by query refId** hoạt động trên **kết quả đã đến giai đoạn transformation**. Không nên sử dụng nó như cam kết backend sẽ **không thực thi** query B/C. Muốn tối ưu tải, cần xem request thật và cân nhắc chỉnh query, loại bỏ query không cần thiết, giới hạn selector hoặc dùng cơ chế Hide/Disable phù hợp với phiên bản/plugin.

Nó cũng khác việc **ẩn một series bằng legend**: legend thao tác ở mức visualization, trong khi refId filter lựa chọn toàn bộ kết quả liên quan refId.

## 7. RefId sau Merge/Join không nhất thiết còn là A hoặc B

Một vấn đề tinh tế xuất hiện khi pipeline có **Merge series/tables**, **Join by field**, **Join by labels** hoặc transformation khác tạo kết quả kết hợp:

~~~mermaid
flowchart TD
    A["Query A"] --> J["Join / Merge"]
    B["Query B"] --> J
    J --> R["Data frame mới"]
    R --> F["Filter data by query refId"]
    F --> V["Visualization"]
~~~

**Data frame sau Merge/Join có thể có refId được sinh tự động**, chẳng hạn `merge-A-B` thay vì `A` hay `B`. Nếu một query bị đổi tên hoặc không trả dữ liệu, refId sinh tự động có thể thay đổi. Một transformation **Filter data by query refId** đặt phía sau mà chỉ giữ `A` sẽ không còn match như dự tính.

### Hai cách thiết kế pipeline

**Cách A — Lọc theo query trước khi Merge/Join**

~~~text
Query A, B, C
  → Filter data by query refId (giữ A, C)
  → Join / Merge nếu thật sự cần
  → Format / visualization
~~~

Phù hợp khi **đã quyết định không sử dụng B** trong mọi bước sau.

**Cách B — Giữ refId của frame tổng hợp ổn định**

~~~text
Query A + Query B
  → Merge series/tables (đặt static refId = service-health)
  → Filter data by query refId (chọn service-health)
  → Visualization
~~~

Theo tài liệu Grafana, một số transformations tạo **một frame đầu ra** cho phép đặt **static refId** (còn được trình chỉnh sửa gọi là *transformation name*), gồm Merge series/tables, Join by field, Join by labels, Series to rows và một số chế độ Reduce. Điều kiện phải kiểm tra: ID không trùng ID query/transform khác và không chứa variable có thể đổi giá trị. Không phải transformation nào cũng hỗ trợ đặt tên cố định, đặc biệt khi output không phải một frame đơn nhất.

### Đặt static refId trong UI

1. Mở transformation Merge/Join thích hợp.
2. Khi editor phiên bản đang dùng có chức năng **đổi transformation name/refId**, chọn tên hiển thị ở đầu thẻ transformation.
3. Nhập tên cố định như `service-health`, khác các refId đã có.
4. Kiểm tra output frame và transformation lọc phía sau.
5. Thay đổi query A/B trong môi trường lab và xác nhận refId còn ổn định.

**Không đặt tên cố định theo giả định UI luôn có ở mọi phiên bản.** Nếu editor không hỗ trợ, ưu tiên lọc theo query ở **trước** bước Merge/Join và ghi rõ refId thật qua preview/Inspect.

## 8. Ba transformation kết hợp trong một tình huống

**Bối cảnh:** Bảng Service health có sáu hàng như phần 1. Người trực ca chỉ muốn xem **dịch vụ staging có p95 > 0,2 s**, chỉ hiển thị **Service, HTTP 5xx, p95** và không muốn dùng một query thử nghiệm phụ.

### Sơ đồ pipeline gợi ý

~~~mermaid
flowchart TD
    A["Query A: Service health"] --> Q["Filter data by query refId: giữ A"]
    B["Query B: debug/troubleshooting"] --> Q
    Q --> R["Filter data by values:<br/>environment = staging AND p95_seconds > 0.2"]
    R --> C["Filter fields by name:<br/>service, error_ratio, p95_seconds"]
    C --> O["Organize fields: đổi tên/sắp cột"]
    O --> T["Table panel"]
~~~

### Thao tác cụ thể

1. **Kiểm tra dữ liệu A và B:** ghi tên fields, kiểu và số hàng; đảm bảo A đúng dữ liệu bảng và B không phải nguồn bắt buộc cho một biểu thức phụ thuộc.
2. **Filter data by query refId:** chọn giữ **A**. Nếu output hiện trong một frame khác A do transformation trước, xem lại pipeline.
3. **Filter data by values:** Include + Match all, `environment Equal staging` và `p95_seconds Greater 0.2`.
4. **Filter fields by name:** giữ `service`, `error_ratio`, `p95_seconds` sau khi đã sử dụng `environment` để lọc rows.
5. **Organize fields by name:** đổi tên thành **Service**, **HTTP 5xx**, **p95 latency** và sắp thứ tự; bước này chỉ dùng khi shape của input đáp ứng điều kiện single-query/frame.
6. **Field overrides:** chọn unit **Percent (0.0–1.0)** cho error_ratio và **Seconds** cho p95_seconds.
7. **Đọc output:** ba hàng checkout, payment, search. Search có `null` ở error_ratio và **không được ngầm hiểu là 0%**.

Bảng sau khi chuẩn bị:

| Service | HTTP 5xx | p95 latency |
|---|---:|---:|
| checkout | 2,4% | 0,82 s |
| payment | 0,4% | 0,24 s |
| search | *Chưa có dữ liệu* | 0,42 s |

Đây là bảng hiển thị **được định dạng từ dữ liệu giả lập**, không phải kết quả kiểm tra một hệ thống thực tế.

### Vì sao thứ tự transformation quan trọng?

Nếu **Filter fields by name** chạy trước và bỏ `environment`, bước **Filter data by values** phía sau không còn kiểm tra được điều kiện staging. Nếu **Join by field** kết hợp A/B trước khi **Filter data by query refId**, refId có thể đã biến thành tên frame mới. Nếu **Reduce** biến nhiều hàng thành một giá trị trước khi lọc rows, đối tượng cần lọc đã không còn.

**Một transformation nhận output của transformation trước.** Vì thế mỗi bước phải có **input shape** phù hợp. Thay đổi thứ tự không chỉ thay khả năng hiển thị: nó có thể làm thay đổi *đối tượng phân tích*.

## 9. Lọc Time series: giữ đường hay bỏ điểm?

Trong Time series, dữ liệu thường gồm thời gian và nhiều giá trị numeric. Cần làm rõ:

| Nhu cầu | Cách thực hiện phù hợp |
|---|---|
| Chỉ vẽ checkout và payment | Lọc `service` ở PromQL/variable; hoặc Filter fields by name nếu tên series đã thành field đúng |
| Bỏ toàn bộ output của query B | Filter data by query refId |
| Bỏ các điểm có giá trị quá nhỏ | Filter data by values, nhưng phải hiểu tác động lên đường liên tục |
| Xem lỗi HTTP 5xx lớn hơn một ngưỡng theo thời gian | Time series/threshold hoặc dữ liệu phân tích được tính đúng; không cần xóa các điểm bình thường nếu mục tiêu là xem toàn bộ diễn biến |
| Không hiển thị một series trong legend | Cấu hình visualization/legend, **không** coi là thay đổi query nguồn |

### Ví dụ hai PromQL queries

Query A (lưu lượng):

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="staging",
      service=~"checkout|payment"
    }[$__rate_interval]
  )
)
~~~

Query B (5xx/giây):

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="staging",
      service=~"checkout|payment",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

Đây là tên metric/labels giả định. A và B có thể cùng đơn vị **requests/second** nhưng ý nghĩa khác; một panel Time series có thể chỉ cần A, trong khi panel khác dùng B. Nếu gộp cả hai, legend cần **phân biệt loại số đo**, không chỉ hiện `checkout` cho hai đường khác nhau.

Nếu muốn giám sát biến động liên tục của lỗi, **đừng lọc bỏ các điểm thấp hơn ngưỡng** chỉ để tạo “biểu đồ khi có lỗi”; phần thời gian không có điểm sau transformation có thể bị hiểu nhầm là telemetry ngừng. Cân nhắc giữ đường đầy đủ, thêm threshold/annotations hoặc panel điều tra riêng.

## 10. Lọc logs trong Grafana: sau parse hay ngay tại Loki?

LogQL thường có khả năng lọc nguồn rất tốt. Ví dụ muốn xem các logs của checkout liên quan timeout:

~~~logql
{service="checkout",environment="staging"} |= "timeout"
~~~

Nếu logs là JSON và có trường `level`:

~~~logql
{service="checkout",environment="staging"} | json | level="error"
~~~

Những bộ lọc **ở Loki** ưu tiên giới hạn dữ liệu gửi về. **Filter data by values** trong Grafana chỉ hữu ích nếu query đã trả một **data frame có field rõ ràng**, ví dụ cột `level` hoặc `duration_ms` đã được parse/extract và người xem muốn lọc thêm trên kết quả dùng chung.

### Ví dụ log rows đã chuyển thành Table

| Time | service | level | duration_ms | message |
|---|---|---|---:|---|
| 10:20:10 | checkout | info | 82 | request completed |
| 10:20:15 | checkout | error | 950 | payment timeout |
| 10:20:20 | checkout | warn | 420 | slow downstream |
| 10:20:26 | payment | error | 800 | gateway timeout |

Muốn xem các hàng có `service=checkout` **và** `duration_ms > 400`, dùng Include + Match all. Kết quả là **2 hàng**: payment timeout và slow downstream; không bao gồm dòng payment service dù duration 800 ms.

Muốn chỉ xem **error** của checkout, cần đặt thêm `level Equal error`; kết quả còn **1 hàng**. Nếu dùng Match any, có thể vô tình lấy cả log payment có level error.

### Lưu ý về giới hạn nguồn

- Nếu Loki chỉ trả 1.000 log lines gần nhất, transformation không thể tìm sự kiện thứ 1.001 mà backend không gửi.
- Một request có thể sinh nhiều log lines. **Đếm rows sau filter không tự bằng số request lỗi**.
- Nếu field `duration_ms` được parse dưới dạng chuỗi, cần chuyển kiểu trước khi so số.
- Một log line chứa text `"error"` không nhất thiết có field `level="error"`.
- Metadata nhạy cảm có thể vẫn được gửi tới trình duyệt dù bạn ẩn cột bằng transformation.

Nếu cần điều tra trace cụ thể, giữ `trace_id` khi xây data link sang Tempo, rồi chỉ ẩn cách hiển thị khi đã xác định cơ chế link có đủ dữ liệu cần thiết. Việc có trace ID cũng chưa chắc Tempo còn giữ trace do sampling/retention.

## 11. Lọc theo Query refId khi có Expressions và dữ liệu phụ thuộc

Panel Grafana có thể dùng queries A/B và một **Expression** C tính kết quả từ A và B. Ví dụ:

~~~text
Query A: HTTP 5xx per second
Query B: HTTP requests per second
Expression C: A / B
~~~

Nếu chỉ cần hiển thị **C** (tỷ lệ lỗi) và ẩn hai đường dữ liệu nguồn A/B, cần phân biệt:

1. **Ẩn kết quả khỏi visualization**: có thể dùng cơ chế phù hợp sau khi Expression đã tính xong và refId của output được giữ đúng.
2. **Ngừng thực thi A hoặc B**: sẽ khiến C **không có đầu vào** và có thể thất bại.
3. **Lọc data frames A/B trước khi Expression chạy**: thứ tự tính toán của Queries/Expressions và transformations có thể không giống cách sắp trong một sơ đồ đơn giản; phải kiểm tra thật trong panel.

**Không dùng Filter data by query refId như một cách để “vô hiệu hóa query A/B”** khi Expression C còn phụ thuộc chúng. Query dependencies và dữ liệu trình bày là hai vai trò khác nhau.

Nếu mục tiêu chỉ là xem tỷ lệ lỗi ở một panel, có thể tính trọn vẹn bằng một query PromQL đã được kiểm chứng và bớt cần pipeline A/B/C. Nhưng nếu A/B/C được tái sử dụng hoặc cần minh bạch số liệu, phải ghi rõ vai trò query và bảo đảm đầu vào vẫn có.

## 12. Giới hạn của transformation: hiệu năng và bảo mật

### 12.1. Lọc sau truy vấn không đảm bảo giảm tải nguồn

Giả sử nguồn SQL trả **100.000 hàng** và panel chỉ dùng Filter data by values để giữ 100 hàng. Backend và đường truyền vẫn có thể phải phục vụ 100.000 hàng. Có thể dùng:

~~~sql
-- SQL minh họa, không phải schema sẵn có của Grafana.
SELECT service, error_ratio, p95_seconds
FROM service_health
WHERE environment = 'staging'
  AND p95_seconds > 0.2;
~~~

để lấy ít dữ liệu hơn ngay tại nguồn. Với Prometheus dùng label selector/aggregation; với Loki dùng stream selector, pipeline filter; với Tempo dùng truy vấn/attributes phù hợp, không kỳ vọng biến một result set lớn thành nhẹ chỉ bằng ẩn field.

### 12.2. Lọc cột không phải redaction

**Filter fields by name** có thể khiến `user_email` hoặc `access_token` không được vẽ trong Table, nhưng nếu backend đã gửi những trường đó tới Grafana, dữ liệu có thể vẫn xuất hiện ở các đường inspect/log/network hoặc những panel khác được phép truy cập. Không coi transformation là kiểm soát bảo mật.

Muốn giới hạn dữ liệu nhạy cảm, áp dụng **data minimization** ngay ở nguồn, phân quyền data source/backend/tenant, masking/anonymization và quy trình logging thích hợp.

### 12.3. Thay thứ tự transformation có thể đổi semantics

Ví dụ muốn tính **tổng số lỗi** của tất cả service, rồi chỉ hiển thị nhóm có mức lỗi cao. Nếu **lọc bỏ service ít lỗi trước khi Sum**, tổng sẽ thấp hơn tổng hệ thống. Điều này không phải lỗi Grafana mà là khác biệt:

~~~text
Filter rows → Sum
Sum → Filter kết quả tổng hợp
~~~

Hai pipeline trả lời **hai câu hỏi khác nhau**. Cần nêu rõ mẫu số/tập dữ liệu mà phép tính đang sử dụng trước khi đánh giá tỷ lệ hoặc ngưỡng.

## 13. Cách kiểm tra từng bước bằng Inspect và transformation preview

Để chẩn đoán pipeline, dùng một quy trình cố định:

1. **Ghi câu hỏi:** “Giữ các hàng staging có p95 > 0,2 giây và hiển thị ba cột” thay vì “lọc cho gọn”.
2. **Xem raw result:** chạy query trong Explore hoặc mở **Inspect → Data** ở trạng thái trước transformations nếu UI cung cấp; ghi fields, types, số rows/frames, refIds.
3. **Tắt transformations tạm thời:** tài liệu Grafana mô tả biểu tượng **eye** trên transformation card để disable từng transformation. Dùng trong lab để cô lập bước gây thay đổi, rồi bật lại.
4. **Áp dụng một transformation:** quan sát ngay bảng/result sau bước đó. Đừng thêm năm bước rồi mới tìm lỗi.
5. **Kiểm tra điều kiện:** Include/Exclude, Match all/any, dấu so sánh, null, regex, kiểu dữ liệu.
6. **Kiểm tra thứ tự:** có field nào bị bỏ trước khi dùng? refId nào được tạo bởi Merge/Join?
7. **So sánh dữ liệu nguồn:** nếu panel No data, chạy query nguồn với cùng time range và labels để biết thiếu từ đâu.
8. **Kiểm tra output:** panel Table/Time series, legend, unit, links và số lượng hiển thị.
9. **Đo hiệu năng:** query duration/response size và độ trễ panel; không đồng nhất số rows sau lọc với tải backend.
10. **Lưu và reload:** xác nhận transformations/overrides không bị mất, đặc biệt với dashboard được provisioning.

### Apply transformation to: chỉ áp dụng transformation cho một query

Tài liệu Grafana hiện hành mô tả một tùy chọn **Apply transformation to** khi panel có **nhiều queries/sources**: có thể chọn query nào nhận một transformation cụ thể. Đây **không phải** điều tương đương với Filter data by query refId:

- **Filter data by query refId** quyết định **frame nào được giữ trong output**.
- **Apply transformation to** quyết định **transformation cụ thể áp dụng lên nguồn nào** khi UI hỗ trợ.

Tùy chọn “Apply transformation to” có thể bị hạn chế sau các bước Merge/Join vì input lúc đó đã là output của bước trước. Nếu không thấy nó trong UI, kiểm tra phiên bản và hình dạng pipeline thay vì giả định không có cách lọc theo query.

## 14. Những lỗi hay gặp và cách xử lý

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Bỏ cột `environment` nhưng vẫn thấy hàng production | Dùng **Filter fields by name** thay vì lọc rows | Thêm Filter data by values trước bước bỏ cột |
| Bảng trống sau khi lọc staging | Tên field/giá trị sai, sai chữ hoa/thường, regex hoặc nguồn thực sự không có staging | Inspect dữ liệu gốc và kiểm tra từng điều kiện |
| Filter data by values không thấy `p95_seconds` | Field đã bị ẩn/rename/chuyển đổi từ bước trước | Đổi thứ tự transformations, kiểm tra field names |
| Query A/B/C còn chạy dù Filter data by query refId đã ẩn B | Lọc output không tự dừng request | Tối ưu ở query/editor/backend và đo requests |
| Sau Merge, filter chọn A không còn hoạt động | Output refId thành `merge-A-B` hoặc ID khác | Filter trước Merge hoặc đặt static refId khi được hỗ trợ |
| Kết quả khi chọn Match any lẫn cả production | OR thay vì AND | Chọn Match all hoặc thiết kế điều kiện đúng |
| Những hàng null biến mất và người xem tưởng tất cả healthy | Include Is Not Null loại trường thiếu dữ liệu | Giữ null hoặc tạo bảng thiếu telemetry riêng |
| Sort/so sánh số sai | Field là chuỗi `"820ms"` | Chuyển kiểu và đơn vị ở nguồn/trước filter |
| Regex giữ sai cột | Regex không neo hoặc dùng tên field khác mong đợi | Xem names và dùng `^...$` khi cần |
| Chỉ còn một field, Time series không vẽ được | Bỏ field Time hoặc kiểu giá trị không hợp | Giữ timestamp/numeric fields cần thiết |
| Filter không giảm latency của Prometheus | Transform chạy sau khi truy vấn | Đẩy selector/aggregation về PromQL |
| Panel Logs có ít hàng hơn số sự kiện kỳ vọng | Query/limit của Loki đã loại dữ liệu trước khi transform | Kiểm tra query nguồn, time range và limits |
| Một Query variable dùng làm field regex không hoạt động khi All | Interpolation/regex formatter không đúng | Xem giá trị nội suy và cấu hình variable |
| Expression C lỗi sau khi ẩn A/B | Đã disable query đầu vào thay vì chỉ ẩn output | Giữ nguồn cho expression và kiểm tra thứ tự tính |
| Link sang Tempo không mở | Bỏ field trace ID quá sớm, thiếu dữ liệu/permission | Giữ khóa tương quan, kiểm tra data link và nguồn |
| Dữ liệu nhạy cảm vẫn có thể xem | Ẩn field bằng transform không phải quyền | Filter/mask ngay ở nguồn và dùng backend access control |

**Quy tắc gỡ lỗi:** nguồn query → data frames/refIds → transformation đầu tiên → bước lọc fields/rows → Merge/Join/Reduce → visualization/overrides → liên kết/permission. Không sửa màu hoặc layout khi lỗi nằm ở dataset.

## 15. Thực hành: lọc theo ba chiều trong một panel

**Bối cảnh lab:** Grafana có Prometheus data source hoặc một nguồn bảng đã chuẩn bị kết quả như phần 1. Người học cần tạo một panel Table hiển thị những dịch vụ staging có p95 > 0,2 giây, và một panel Time series có hai query để thử refId filter.

### Phần A — Xác minh dữ liệu và fields

1. Xem data frame đầu vào, ghi số hàng **6**, số fields **6**, tên và kiểu từng field.
2. Xác nhận `error_ratio` là tỷ số 0–1; `p95_seconds` là giây, không phải milliseconds.
3. Dự đoán số hàng còn lại sau từng điều kiện trước khi dùng UI.

### Phần B — Lọc giá trị và trường

4. Chọn **Filter data by values**: Include + Match all; `environment Equal staging`, `p95_seconds Greater 0.2`.
5. Xác nhận còn **3 hàng**: checkout, payment và search trong staging.
6. Đổi sang Match any, quan sát vì sao có thể xuất hiện cả checkout production; sau đó đổi về Match all.
7. Thêm **Filter fields by name** để giữ `service`, `error_ratio`, `p95_seconds`.
8. Đổi thứ tự hai transformations trong **bản sao panel lab**; giải thích tại sao loại `environment` trước gây khó cho bước lọc rows.
9. Nếu muốn, dùng Organize fields để đổi tên hiển thị, rồi field overrides để đặt percent và seconds.
10. Thử thêm điều kiện `error_ratio Is Not Null`; giải thích vì sao search biến mất và tại sao điều này không chứng minh search có tỷ lệ lỗi bằng 0.

### Phần C — Lọc query theo refId

11. Tạo hai Prometheus queries A (requests/s) và B (HTTP 5xx/s), hoặc dùng hai kết quả dữ liệu mẫu khác nhau có thể kiểm chứng.
12. Thêm **Filter data by query refId**, chỉ giữ A; xem result và bật B lại.
13. Kiểm tra Query inspector: B có còn bị gửi tới backend không? Ghi kết quả thật thay vì suy đoán.
14. Thử Merge/Join khi có dữ liệu phù hợp và quan sát refId của output. Nếu phiên bản cho phép, đặt static refId rồi kiểm tra filter sau Merge.
15. Nếu có Expressions, thử mô hình A/B → C và xác nhận tắt nguồn đầu vào khác với chỉ ẩn output.

### Phần D — Mở rộng sang logs

16. Nếu có Loki, lấy JSON logs của một service trong môi trường lab, parse thành Table có `level`/`duration_ms`.
17. Lọc bằng Include + Match all, ví dụ `level Equal error` và `duration_ms Greater 400`; đối chiếu với lọc tại LogQL.
18. Kiểm tra giới hạn log lines và time range; ghi rõ số sự kiện được trả về trước khi transform.
19. Nếu có `trace_id`, thử data link sang Tempo (nếu được cấu hình); không xem transform là cách khắc phục sampling/retention.

### Phần E — Bàn giao

20. Lưu, reload và ghi lại pipeline transformation cuối cùng theo thứ tự.
21. Chụp/ghi bằng chứng **raw frame**, **output sau mỗi bước** và bảng cuối, với cùng dữ liệu/time range.
22. Phân biệt rõ những gì được lọc ở backend và những gì chỉ được lọc trong panel.

### Bằng chứng cần nộp

| Bằng chứng | Điều kiện đạt |
|---|---|
| Dữ liệu nguồn | Nêu fields, kiểu, số rows, source/query refIds |
| Filter data by values | Giải thích Include + Match all và ra đúng 3 hàng minh họa |
| Filter fields by name | Giữ đúng ba cột, không hiểu lầm là bỏ hàng |
| So sánh Match any | Nhận ra vì sao production có thể lọt vào |
| Null/zero | Không biến thiếu dữ liệu thành 0 |
| RefId filter | Chỉ giữ output được chọn và biết query vẫn có thể chạy |
| Merge/Join | Giải thích trường hợp refId thay đổi, static refId nếu được hỗ trợ |
| Thứ tự transforms | Biết field cần cho phép tính/lọc không được bỏ quá sớm |
| Loki (nếu có) | Lọc log rows đúng field, có xét line limit |
| Hiệu năng/bảo mật | Phân biệt lọc hiển thị và giảm dữ liệu từ backend |
| Readback sau lưu | Pipeline và output vẫn phù hợp sau reload |

### Câu hỏi tự đánh giá

1. Vì sao bỏ field `environment` khỏi Table không làm các hàng production biến mất?
2. Phân biệt **field**, **row** và **query refId** bằng một ví dụ thực tế.
3. Khi dùng Filter data by values, **Include + Match all** khác **Include + Match any** như thế nào?
4. Trong bảng giả lập, vì sao search được giữ khi lọc p95 > 0,2 nhưng có thể bị loại khi thêm Is Not Null cho error_ratio?
5. Vì sao không nên lọc hết các điểm nhỏ hơn ngưỡng trong Time series khi mục tiêu là xem diễn biến sự cố?
6. Nếu Query B bị Filter data by query refId loại khỏi output, có thể kết luận Prometheus không chạy query B không?
7. Sau khi Join A/B, vì sao một Filter data by query refId chỉ giữ A có thể không hoạt động?
8. Khi nào nên dùng static refId trên một transformation, và điều kiện đặt tên là gì?
9. Biến `service` chứa nhiều lựa chọn dùng trong regex lọc fields cần kiểm tra những gì?
10. Bỏ `Time` quá sớm có thể ảnh hưởng tới Time series thế nào?
11. Cột latency là chuỗi `"820ms"`. Tại sao điều kiện Greater 400 không nên áp trực tiếp mà không chuyển kiểu?
12. Nếu Loki chỉ trả 1.000 dòng, transformation có thể tìm được dòng thứ 1.001 không?
13. Nếu muốn giảm data transfer và bảo vệ trường nhạy cảm, nên lọc ở đâu?
14. Query A/B là đầu vào Expression C: khi muốn chỉ vẽ C, làm sao tránh làm mất dependencies?
15. Vì sao mỗi thay đổi transformation cần được xác minh bằng dữ liệu trước và sau?

## 16. Checklist cho dashboard vận hành

1. **Bắt đầu từ câu hỏi:** cần giảm fields, rows hay query outputs?
2. **Đọc hình dạng nguồn:** names, types, timestamps, labels, refIds và số lượng dữ liệu.
3. **Lọc fields khi muốn giảm cột/series:** Filter fields by name với manual selection hoặc regex đúng.
4. **Lọc rows khi muốn xét giá trị:** Filter data by values với Include/Exclude và Match all/any có chủ đích.
5. **Lọc query outputs theo refId khi cần:** Filter data by query refId, không mặc định query bị dừng thực thi.
6. **Giữ đúng thứ tự:** đừng bỏ field cần cho bước sau hoặc refId trước khi đã tính toán.
7. **Xử lý type/unit trước khi so số:** seconds, milliseconds và tỷ số 0–1 không được trộn.
8. **Bảo toàn ngữ nghĩa null/zero:** thiếu dữ liệu khác 0; filter không tự giải quyết telemetry lỗi.
9. **Xem frame sau Merge/Join:** refId có thể thay đổi; dùng static refId khi phù hợp và được hỗ trợ.
10. **Ưu tiên lọc ở backend để giảm tải:** PromQL/LogQL/SQL lọc từ nguồn, transformation phục vụ chuẩn bị dữ liệu panel.
11. **Không coi ẩn field là bảo mật:** kiểm soát truy cập và hạn chế dữ liệu nhạy cảm từ nguồn.
12. **Kiểm chứng từng bước:** Inspect/preview, số hàng, số fields, query đã nội suy, time range và URL liên kết.
13. **Kiểm thử thay đổi:** dashboard variables, query mới, dữ liệu rỗng, nâng cấp Grafana và provisioning.

**Ghi nhớ:** Ba bộ lọc giải quyết **ba chiều khác nhau** của kết quả query. **Filter fields by name** giữ đúng *trường*; **Filter data by values** giữ đúng *hàng/điểm*; **Filter data by query refId** giữ đúng *đầu ra của truy vấn*. Thiết kế pipeline đúng thứ tự và kiểm chứng bằng dữ liệu thật giúp dashboard dễ đọc mà không làm người vận hành nhầm dữ liệu đã bị ẩn với dữ liệu không tồn tại.

### Tài liệu tham khảo chính thức

- [Grafana — Transform data (Filter fields by name, Filter data by values, Filter data by query refId)](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Query and transform data, định danh A/B/C](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
