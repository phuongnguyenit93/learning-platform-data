# Chọn cột, thứ tự cột, độ rộng và định dạng từng trường

> **Chương:** Bảng và danh mục  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi học tập:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một biểu đồ Time series trả lời tốt câu hỏi **“lúc nào hệ thống thay đổi?”**, nhưng khi cần biết **“dịch vụ nào có lỗi nhiều nhất, p95 bao nhiêu, bản triển khai nào đang chạy và có thể mở bằng chứng ở đâu?”**, bảng thường dễ đọc hơn. Tuy nhiên, Table panel không tự biết cột nào quan trọng, cột nào chứa dữ liệu nhạy cảm, liệu số `0.02` là 2% hay 0,02%, hoặc có nên đặt mã trace dài ở đầu bảng hay không.

Bài học hướng dẫn thiết kế Table panel của Grafana bằng một quy trình có thể lặp lại: **đọc dữ liệu trả về → chọn các trường cần thiết → sắp thứ tự → đặt độ rộng → định dạng từng trường → kiểm tra khi dữ liệu thay đổi**. Ví dụ xuyên suốt là bảng sức khỏe của các dịch vụ `checkout`, `payment` và `inventory`; các phần mở rộng chỉ ra cách dùng Table để xem logs của Loki, liên kết trace sang Tempo và phối hợp với dashboard quan sát hệ thống.

**Kết quả học tập:** Người học có thể xác định dữ liệu có dạng bảng hay chuỗi thời gian, chọn/ẩn/đổi tên/sắp thứ tự cột bằng transformations, dùng field overrides cho đơn vị và định dạng, chỉnh chiều rộng cột phù hợp màn hình, sắp xếp hàng đúng kiểu dữ liệu, tạo data links an toàn, và chẩn đoán lỗi bảng sai dù query trả thành công.

## 1. Bảng trong Grafana là cách trình bày dữ liệu, không phải một data source

**Table** là một loại **visualization**. Dữ liệu có thể đến từ Prometheus, Loki, Tempo, SQL hoặc nguồn tương thích; Grafana chuyển kết quả thành một hay nhiều **data frames** chứa các **fields** (cột) và **rows** (hàng). Một field có tên, kiểu dữ liệu, các giá trị và tùy chọn hiển thị.

~~~mermaid
flowchart LR
    P["Prometheus / Loki / SQL / ..."] --> Q["Query: chọn dữ liệu"]
    Q --> F["Data frames: fields + rows"]
    F --> T["Transformations: chọn, join, đổi tên, sắp cột"]
    T --> O["Field options / overrides: unit, color, width, link"]
    O --> V["Grafana Table panel"]
~~~

Ví dụ kết quả bảng sức khỏe dịch vụ đã được chuẩn hóa:

| service | request_rate | error_ratio | p95_seconds | last_seen |
|---|---:|---:|---:|---|
| checkout | 125.7 | 0.024 | 0.82 | 10:20:30 |
| payment | 68.2 | 0.004 | 0.24 | 10:20:30 |
| inventory | 41.0 | 0.000 | 0.12 | 10:20:30 |

Những con số trên **chỉ là dữ liệu minh họa**. Đọc đúng ý nghĩa từng cột:

- `service`: khóa định danh dịch vụ, kiểu chuỗi, không phải đại lượng để tính trung bình.
- `request_rate`: giá trị số đo **requests/second**.
- `error_ratio`: tỷ số **0–1**, ví dụ `0.024` là **2,4%**, không phải 0,024%.
- `p95_seconds`: giá trị số đo **giây**, `0.82` tương đương **820 ms**.
- `last_seen`: thời điểm quan sát; cần biết đây là timestamp thật hay chỉ là chuỗi `"10:20:30"` thiếu ngày/múi giờ.

Thay tên hoặc hiển thị đơn vị **không biến dữ liệu gốc thành đại lượng khác**. Nếu query đang đếm request tổng cộng nhưng panel đặt tên là “requests/s”, bảng sẽ sai ngữ nghĩa dù có định dạng đẹp.

## 2. Chọn cột theo câu hỏi vận hành, không theo mọi field có sẵn

Trước khi mở panel editor, viết **mục đích của bảng** và chọn cột giúp người xem thực hiện một hành động:

| Câu hỏi | Cột cần có | Cột nên cân nhắc bỏ khỏi bảng tổng quan |
|---|---|---|
| Service nào đang có rủi ro? | Service, 5xx ratio, p95, requests/s | Instance ID dài, nhãn ít liên quan |
| Lỗi thuộc bản triển khai nào? | Service, environment, version, error count/rate, time | Toàn bộ metadata thô của pod |
| Log nào giúp điều tra? | Timestamp, service, level, message, trace ID | Những field parse không có ích với người đọc |
| Dependency nào phản hồi chậm? | Service/operation, duration, error status, trace link | Nội dung payload nhạy cảm hoặc quá dài |
| Cần liên lạc ai? | Service, team, runbook/link, trạng thái | Các trường kỹ thuật không được sử dụng |

Với bảng tổng quan `Service health`, bố cục gợi ý:

| Thứ tự | Tên cột hiển thị | Kiểu/đơn vị | Lý do đặt ở vị trí đó |
|---:|---|---|---|
| 1 | **Service** | Text | Người xem nhận diện đối tượng trước |
| 2 | **HTTP 5xx** | Percent (0.0–1.0) | Ưu tiên mức lỗi |
| 3 | **p95 latency** | Seconds, tự định dạng ms khi thích hợp | Đánh giá trải nghiệm request |
| 4 | **Requests/s** | requests/second | Cung cấp ngữ cảnh mẫu số/lưu lượng |
| 5 | **Last seen** | Date & time | Phát hiện dữ liệu cũ hoặc trễ |
| 6 | **Investigate** | Data link | Chuyển tới dashboard/Explore chi tiết |

**Thứ tự cột là thứ tự nhận thức:** định danh → mức bất thường → ngữ cảnh → hành động. Với đội vận hành mà lượng traffic quan trọng nhất, có thể ưu tiên Requests/s, nhưng phải giữ một quy tắc nhất quán giữa các bảng tương đương.

### Một bảng không nên ôm mọi tình huống

Nếu phải cuộn ngang qua 30 cột để tìm lỗi, bảng đã mất khả năng hỗ trợ quyết định nhanh. Nên tách **bảng tổng quan ít cột** khỏi **bảng chi tiết** hoặc dùng liên kết tới Explore. Những trường chỉ có ích khi điều tra chuyên sâu có thể được đưa sang dashboard đích, nơi có đủ chỗ hiển thị và quyền truy cập phù hợp.

## 3. Đọc dữ liệu thực trước khi cấu hình Table

Trong Grafana, tạo panel mới hoặc chỉnh panel có sẵn; chọn data source và query đúng. Sau đó:

1. Chạy query trong **Explore** hoặc trong **Queries** của panel.
2. Mở chế độ **Table view** (nếu có) để thấy số dòng, field names, labels và giá trị cụ thể.
3. Với panel đã lưu, sử dụng **Inspect → Data** hoặc **Query inspector** tùy phiên bản để kiểm tra dữ liệu và request.
4. Xác định mỗi row là một **service**, **time point**, **log event** hay **span**; đừng để một service xuất hiện 100 hàng khi bảng được thiết kế cho “một hàng mỗi service”.
5. Kiểm tra type của field và giá trị thiếu trước khi chọn Unit, Sort hoặc Color.

### Phân biệt ba hình dạng dữ liệu

**Một hàng cho mỗi service** là dạng cần có cho bảng `Service health`:

| service | request_rate |
|---|---:|
| checkout | 125.7 |
| payment | 68.2 |

**Nhiều hàng cho mỗi service theo thời gian** là dạng time series dạng dài:

| Time | service | request_rate |
|---|---|---:|
| 10:20:00 | checkout | 120 |
| 10:20:30 | checkout | 126 |
| 10:20:00 | payment | 72 |
| 10:20:30 | payment | 68 |

Muốn một hàng cho mỗi service, cần **query Instant**, phép tổng hợp hoặc transformation thích hợp như **Reduce** rồi đưa dữ liệu về bảng. Không chỉ ẩn cột `Time` và để bốn hàng, vì làm vậy không giải quyết trùng khóa.

**Một hàng cho mỗi log event** có ý nghĩa hoàn toàn khác:

| Time | level | service | message |
|---|---|---|---|
| 10:20:16 | error | checkout | payment timeout |
| 10:20:17 | info | checkout | retry scheduled |

Không được áp dụng phép tổng hợp theo service cho bảng log chi tiết nếu mục tiêu là đọc từng sự kiện; trong trường hợp này, **Time** và **Message** thường quan trọng hơn cột tỷ lệ.

## 4. Lọc và sắp xếp cột bằng transformations

Grafana có nhiều transformations; bài này tập trung vào **Organize fields by name**, **Filter fields by name**, **Join by field**, **Merge series/tables** và **Sort by**. Tên hiển thị chính xác trong editor có thể khác một chút theo phiên bản.

### 4.1. Organize fields by name: thao tác trung tâm

Khi panel đã có dữ liệu dạng bảng phù hợp:

1. Chọn visualization **Table**.
2. Mở tab **Transformations → Add transformation**.
3. Chọn **Organize fields by name** hoặc **Organize fields** theo phiên bản.
4. Trong danh sách fields, dùng điều khiển **Hide/eye** để bỏ những cột không cần trình bày.
5. Dùng thao tác **reorder/drag** để đưa `service` lên đầu, tiếp theo `error_ratio`, `p95_seconds`, `request_rate` và `last_seen`.
6. Dùng **Rename** để đổi nhãn hiển thị (ví dụ `error_ratio` → `HTTP 5xx`).
7. Lưu panel/dashboard rồi tải lại; xác nhận thứ tự và tên cột vẫn như mong muốn.

**Điều kiện quan trọng:** Organize fields by name thường áp dụng khi dữ liệu đến từ **một query/result frame** thích hợp. Nếu có nhiều query A/B/C trả các bảng riêng, trước tiên cần **Join by field** hoặc transformation tổng hợp phù hợp; nếu không, Grafana có thể báo không thể dùng Organize fields với nhiều query. Việc join phải đúng khóa và cardinality, không phải cứ chọn Join là hợp lệ.

### 4.2. Filter fields by name: chọn một tập trường rõ ràng

Nếu kết quả có nhiều field kỹ thuật, thêm **Filter fields by name** để giữ danh sách như:

~~~text
service
error_ratio
p95_seconds
request_rate
last_seen
~~~

Transformation hỗ trợ chọn theo tên và/hoặc regex trong các phiên bản phù hợp. Nó hữu ích cho nhiều định dạng, nhưng phải kiểm tra regex tránh lọc nhầm những trường gần giống, chẳng hạn `service` và `service_id`.

**Không coi “ẩn trường” là xóa trường khỏi dữ liệu được truy vấn.** Transformations được áp dụng sau khi Grafana nhận dữ liệu trong các đường thực thi thông thường. Muốn giảm dữ liệu nhạy cảm hoặc payload, chọn trường ở **nguồn query/backend**, đồng thời áp dụng phân quyền phù hợp.

### 4.3. Sắp cột khác sắp hàng

| Mong muốn | Công cụ | Thao tác |
|---|---|---|
| Đưa Service lên cột đầu | **Organize fields** | Reorder fields |
| Đưa HTTP 5xx sang cột thứ hai | **Organize fields** | Reorder fields |
| Đưa service có HTTP 5xx cao nhất lên hàng đầu | **Sort by** hoặc sort tương tác của Table | Sort `error_ratio` giảm dần |
| Chỉ giữ service có traffic lớn | Filter data by values / query filter | Lọc **rows**, không phải columns |
| Đổi tên `p95_seconds` thành `p95 latency` | Organize fields / Display name | Đổi nhãn hiển thị; không đổi ý nghĩa/đơn vị |

Trong Table, người xem có thể **bấm header để sắp xếp tương tác** tùy phiên bản. Muốn một thứ tự được duy trì trong cấu hình và ổn định sau khi tải, dùng query `ORDER BY` nếu backend hỗ trợ hoặc transformation **Sort by**; kiểm tra thực tế khi reload. Sort ở trình duyệt **không nhất thiết** sắp toàn bộ dữ liệu backend nếu query chỉ trả một phần dữ liệu do limit/pagination.

## 5. Dùng field overrides để định dạng riêng từng trường

**Standard options** có thể áp dụng mặc định cho nhiều fields; **Overrides** gán quy tắc riêng cho field match với tên, regex, loại dữ liệu hoặc điều kiện hỗ trợ. Với Table panel, đây là nơi quản lý hầu hết quyết định như Unit, Decimals, Display name, No value và các tùy chọn cell.

### Các bước tạo một override

1. Vào **Edit panel → Overrides → Add field override**.
2. Chọn **Fields with name** và tìm field thật, ví dụ `error_ratio`; nếu đã rename bằng transformation, kiểm tra tên mà matcher thực nhận diện.
3. Chọn **Add override property** rồi đặt các thuộc tính cần thiết.
4. Lặp lại với `p95_seconds`, `request_rate`, `last_seen` và các trường khác.
5. Xem preview sau mỗi lần thay đổi; kiểm tra **một dòng có dữ liệu thật**, không chỉ dòng trống.

Một số phiên bản cho phép mở menu từ header field hoặc chọn field để tạo override nhanh. Dù đi đường nào, hãy kiểm tra danh sách **Overrides** trước khi lưu để biết quy tắc nào đang áp dụng và có xung đột hay không.

### Bảng định dạng đề xuất

| Field gốc | Display name | Unit | Decimals | Quy tắc đặc biệt |
|---|---|---|---|---|
| `service` | Service | None/Text | Không áp dụng | Giữ chữ và tên dịch vụ nguyên vẹn |
| `error_ratio` | HTTP 5xx | **Percent (0.0–1.0)** | 1–2 | Threshold theo SLO thực tế nếu có |
| `p95_seconds` | p95 latency | **Seconds** | 1–2 tùy cách auto-scale | Định dạng có thể hiện ms tự động |
| `request_rate` | Requests/s | **requests/second** hoặc unit tương ứng | 1 | Có thể dùng number formatting |
| `last_seen` | Last seen | **Date & time** nếu field là timestamp | Tùy dạng thời gian | Cần xác minh múi giờ |
| `trace_id` | Trace | Text | Không áp dụng | Link tới trace chỉ khi URL/nguồn đã cấu hình |

**Vấn đề thường gặp:** `error_ratio = 0.024`. Nếu chọn Percent (0.0–1.0), bảng phải hiển thị khoảng **2,4%**. Nếu query đã nhân 100 và trả `2.4`, cần chọn **Percent (0–100)**. Không “sửa” lỗi đơn vị bằng cách đổi tên cột từ ratio sang percent.

### No value, null, zero và dữ liệu cũ

| Giá trị gốc | Hiển thị nên cân nhắc | Cần tránh |
|---|---|---|
| `0` hợp lệ | `0` hoặc `0%` theo unit | Đổi thành “No data” |
| `null` hoặc không có field | `—` hoặc `Không có dữ liệu` | Ép về 0 khi không có chứng cứ |
| `NaN`, `+Inf`, `-Inf` | Cảnh báo/dấu hiệu cần kiểm tra | Làm tròn thành một số bình thường |
| Timestamp đã cũ | Hiển thị thời điểm thật, có thể kèm thông tin độ trễ | Gọi là “current” nếu nguồn đã ngừng ingest |

Tùy nguồn và bản Grafana, trường **No value** chỉ tác động cách hiển thị giá trị rỗng; nó không biến kết quả query trống thành một hàng có giá trị. Khi query không trả hàng nào, cần kiểm tra data source, time range, label và permissions trong Explore.

## 6. Độ rộng cột: cân bằng khả năng đọc và không gian màn hình

Bảng có thể đúng dữ liệu nhưng vẫn khó dùng khi `Message` dài chiếm gần hết màn hình hoặc `HTTP 5xx` chiếm quá nhiều pixel. Với Table panel, người thiết kế có thể điều chỉnh **Column width** theo field, theo cơ chế của phiên bản đang dùng.

### Quy trình chỉnh chiều rộng

1. Mở **Table panel → Edit**; tìm **Table options** và tùy chọn liên quan kích thước cột.
2. Trong **Overrides**, chọn field cụ thể, chẳng hạn `service`.
3. Thêm thuộc tính **Column width** (nếu phiên bản hỗ trợ trong field overrides) và nhập số pixel phù hợp, ví dụ `180`.
4. Đặt chiều rộng cho `error_ratio` và `p95_seconds` khoảng `120–150` px để vừa header và số.
5. Nếu có cột `message`, cân nhắc từ `320–480` px hoặc bật **Wrap text** khi phù hợp; tránh biến mọi row thành đoạn văn quá cao.
6. Kiểm tra cả dashboard toàn màn hình, màn hình laptop và chiều ngang panel thật. Điều chỉnh dựa trên kết quả.

Các con số sau là **điểm bắt đầu để thử**, không phải kích thước mặc định của Grafana:

| Cột | Width thử nghiệm | Lý do |
|---|---:|---|
| Service | 170 px | Tên ngắn–trung bình |
| HTTP 5xx | 115 px | Giá trị phần trăm ngắn |
| p95 latency | 140 px | Số và đơn vị |
| Requests/s | 130 px | Giá trị có phần thập phân |
| Last seen | 180 px | Ngày và giờ |
| Log message | 380 px | Nội dung dài hơn |
| Trace | 160 px | Link/ID được rút gọn |

### Tự động co giãn hay cố định?

- **Auto/min width:** hữu ích khi danh sách cột thay đổi thường xuyên và màn hình rộng. Tùy phiên bản, Table có các lựa chọn như **Minimum column width** hoặc **Auto size columns**.
- **Fixed column width:** hữu ích với các cột có ý nghĩa/độ dài ổn định; tạo nhịp thị giác nhất quán giữa các panel.
- **Wrap text:** phù hợp cột message có nội dung quan trọng, nhưng tăng chiều cao dòng và có thể làm khó lướt một bảng nhiều sự kiện.
- **Text truncation:** chỉ chấp nhận nếu người đọc vẫn xem được giá trị đầy đủ qua tooltip, cell inspect hoặc liên kết phù hợp.
- **Horizontal scrolling:** không phải lỗi khi bảng chi tiết có nhiều trường; tuy nhiên bảng tổng quan nên giới hạn số cột để không giấu thông tin thiết yếu ngoài màn hình.

Đừng ép một mã `trace_id` dài thành cột cực hẹp rồi làm mất khả năng truy xuất; có thể hiển thị nút/link `Open trace`, đồng thời giữ trace ID thật trong dữ liệu/tooltip chi tiết khi phù hợp.

## 7. Định dạng ô: text, màu, thresholds, gauge và sparkline

Ngoài Unit, Grafana Table có các lựa chọn **Cell type** hoặc tùy chọn hiển thị theo field, thay đổi theo phiên bản. Những loại thường gặp gồm **Auto**, **Colored text**, **Colored background**, **Gauge**, **Sparkline**, **Data links** và một số kiểu hiển thị đặc thù.

| Cell type/cách trình bày | Khi phù hợp | Điều phải kiểm tra |
|---|---|---|
| **Auto** | Cột text/số cơ bản | Unit, decimals và kiểu dữ liệu |
| **Colored text** | Giá trị số cần nhấn mạnh theo threshold | Màu mang nghĩa đã công bố; đủ tương phản |
| **Colored background** | Mức rủi ro muốn nổi bật | Đừng để quá nhiều ô màu lấn át dữ liệu |
| **Gauge** | So sánh giá trị với min/max có nghĩa | Không tự lấy min/max của dữ liệu đang xem làm ngưỡng nghiệp vụ |
| **Sparkline** | Một series nhỏ theo thời gian trong một ô | Cần dữ liệu hình dạng time series/sparkline phù hợp; không tự sinh xu hướng từ một số đơn |
| **Data links** | Cột điều hướng tới dashboard hoặc trace | Link đúng đích, giữ time range/labels và kiểm tra quyền |
| **Kiểu hiển thị JSON/Markdown khác** (nếu phiên bản hỗ trợ) | Trường nội dung phức hợp | Bảo mật, nội dung hiển thị và khả năng đọc |

### Giá trị màu theo threshold khác màu định danh dịch vụ

Với `error_ratio`, có thể thiết kế:

- Mức bình thường: nền trung tính.
- Vượt ngưỡng warning: màu cảnh báo.
- Vượt ngưỡng critical: màu nghiêm trọng.

Nhưng ngưỡng phải đến từ **SLO/quy tắc vận hành thực tế**, không lấy `1%` hay `5%` tùy ý để mọi service đều bị coi là lỗi. Nếu dashboard dùng màu cố định để nhận diện service trong Time series, **cột HTTP 5xx của Table có thể dùng màu ngưỡng**; cần ghi rõ rằng màu của ô là **trạng thái**, không phải mã màu dịch vụ.

### Value mappings

Nếu có cột trạng thái như `health_code`:

| Giá trị gốc | Display text |
|---|---|
| `0` | OK |
| `1` | Warning |
| `2` | Critical |
| `null` | Unknown |

Thiết lập **Value mappings** cho field `health_code` để người đọc hiểu. Cần bảo đảm đây là **mã trạng thái đã được định nghĩa**, không chỉ một giá trị số thông thường tình cờ bằng 1. Value mapping chỉ đổi **cách trình bày**, không thay quyền truy cập hoặc kiểu dữ liệu bên backend.

## 8. Sắp hàng, phân trang và giới hạn kết quả

Sắp xếp hàng thường trả lời câu hỏi “**đối tượng nào cần xem trước?**”. Với bảng service health, có thể chọn **sort giảm dần theo HTTP 5xx**, hoặc dùng **p95 latency** nếu điều tra độ trễ.

### Sort đúng kiểu

| Giá trị | Nếu là number | Nếu bị biến thành string |
|---|---|---|
| 2, 10, 100 | 2 < 10 < 100 | Có thể sắp 10, 100, 2 theo chữ |
| 0.01, 0.2 | 0.01 < 0.2 | Có thể không đúng nếu có dấu phẩy, ký tự % hoặc định dạng trộn |
| Timestamp | Theo thời điểm | Chuỗi ngày định dạng khác nhau có thể sort sai |

**Giữ dữ liệu số ở kiểu number** và đặt Unit để Grafana hiển thị dấu %, ms, byte. Đừng nối chuỗi `"2.4%"` ngay trong SQL/transform nếu còn muốn sort theo giá trị số một cách đáng tin cậy.

### Phân trang và giới hạn

- **Table pagination** (nếu dùng) giúp xem nhiều hàng theo trang ở giao diện; không tự có nghĩa là backend chỉ được truy vấn đúng số hàng trên trang.
- Nếu truy vấn SQL có `LIMIT 100` hay Loki có log line limit, bảng chỉ chứa **phần dữ liệu đã trả về**. Sort trên 100 hàng hiện có không tìm được dòng lớn nhất trong toàn bộ tập chưa truy vấn.
- Nếu cần **Top 10 service** theo mức lỗi, làm aggregation/sort/limit phù hợp **tại nguồn** khi có thể; dùng Table để hiển thị và tương tác kết quả.
- Thời gian query, số rows và payload cần được kiểm tra khi bảng có nhiều nghìn log lines hoặc field có kích thước lớn.

Không dùng ẩn cột, phân trang hoặc màu nền như giải pháp giảm lượng log nhạy cảm mà backend đã gửi. Lọc dữ liệu đúng phạm vi tại nguồn luôn là ưu tiên khi cần giới hạn tải và dữ liệu có thể truy cập.

## 9. Ví dụ đầy đủ với Prometheus: bảng sức khỏe theo service

**Mục tiêu:** Một hàng mỗi service, có requests/s, HTTP 5xx ratio và p95 latency. Ví dụ giả định Prometheus có counter `http_requests_total` với labels `service, env, status` và classic histogram `http_request_duration_seconds_bucket` có labels `service, env, le`. Hãy kiểm chứng metric và nhãn thật trong **Explore** trước khi dùng.

### 9.1. Chuẩn bị các truy vấn

**A — Requests/second:**

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging"}[$__rate_interval])
)
~~~

**B — HTTP 5xx ratio (0–1):**

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging",status=~"5.."}[$__rate_interval])
)
/
sum by (service) (
  rate(http_requests_total{env="staging"}[$__rate_interval])
)
~~~

**C — p95 latency theo seconds:**

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{env="staging"}[$__rate_interval]
    )
  )
)
~~~

Trong panel editor, đặt các query Prometheus ở chế độ **Instant** và **Format = Table** (hoặc tùy chọn tương đương), vì bảng tổng quan cần **một giá trị tại thời điểm đánh giá** cho mỗi service, không phải hàng trăm điểm lịch sử. Điều này khác với panel Time series dùng **Range query**.

### 9.2. Đọc kết quả trước khi ghép

Kết quả mỗi query thường có trường `service`, giá trị số và có thể có `Time` hoặc metadata khác. Tên field thực, ví dụ `Value #A`, `Value #B` hay `Value`, tùy Grafana và định dạng dữ liệu; hãy **xem Inspect → Data**, không giả định tất cả các phiên bản đặt tên giống nhau.

Khi A/B/C được trả về thành những bảng riêng, có thể dùng **Join by field** theo `service` để tạo một hàng cho mỗi service, nhưng phải bảo đảm **mỗi query chỉ có một hàng cho mỗi service** tại cùng thời điểm đánh giá. Nếu còn labels như `instance` hoặc `route`, cần tổng hợp về khóa `service` trước.

**Quan trọng về missing data:** Prometheus có thể **không trả chuỗi 5xx** cho service chưa từng có series status 5xx trong cửa sổ. Khi join các kết quả, kiểu join (inner/outer) có thể làm mất cả service hoặc tạo null ở trường `error_ratio`. Đừng tự gán `null = 0%` chỉ để đủ hàng. Hãy kiểm tra cơ chế lấy dữ liệu/zero fallback theo ngữ nghĩa đã được xác minh trước khi quyết định hiển thị.

### 9.3. Cấu hình transformations

1. Thêm **Join by field**, chọn khóa `service` và kiểu join phù hợp với cách cần giữ service không có dữ liệu ở một query.
2. Kiểm tra sau join: một hàng cho một service, ba cột giá trị số tương ứng A/B/C; nếu bị nhân bản hàng, quay lại xem labels và khóa join.
3. Nếu còn field thời gian/nhãn trùng không cần thiết, dùng **Organize fields by name** để ẩn; giữ `service` cùng các giá trị cần trình bày.
4. Dùng Organize để đổi tên fields A/B/C thành `Requests/s`, `HTTP 5xx`, `p95 latency` theo đúng kết quả, rồi sắp thứ tự **Service → HTTP 5xx → p95 latency → Requests/s**.
5. Dùng Overrides đặt Unit/Decimals tương ứng: percent 0–1, seconds, requests/second.
6. Thử Sort by `HTTP 5xx` giảm dần và kiểm tra số thật đang được dùng, không phải chuỗi đã thêm ký tự %.
7. Lưu dashboard và kiểm tra khi đổi time range, service variable hoặc thiếu dữ liệu một query.

**Cảnh báo về thời gian:** Instant query trả một giá trị tại thời điểm đánh giá, nhưng `rate()` vẫn tính từ một **cửa sổ lịch sử**; vì vậy “current” không có nghĩa một request đơn lẻ tại đúng microsecond đó. Nếu người học cần so sánh lịch sử theo từng giờ, sử dụng Range query và thiết kế lại cách group/reduce, không âm thầm tái sử dụng một bảng Instant.

## 10. Ví dụ với Loki: bảng log sự cố và cột Trace

Bảng logs có mục tiêu khác bảng sức khỏe. Giả sử Loki chứa JSON logs của checkout với nội dung như:

~~~json
{
  "level": "error",
  "service": "checkout",
  "message": "payment timeout",
  "trace_id": "abc123",
  "latency_ms": 950
}
~~~

Đây là **JSON minh họa**, không phải log do hệ thống thật cung cấp. Truy vấn LogQL ví dụ:

~~~logql
{service="checkout",env="staging"} | json | level="error"
~~~

Nếu muốn dựng Table từ logs:

1. Kiểm tra query Loki trả dữ liệu đúng time range và labels. Trong nhiều phiên bản, kết quả ban đầu có dạng logs; có thể cần chế độ **Format Table** hoặc transformation **Extract fields** để tách nội dung JSON thành fields.
2. Đọc trường thật trong **Inspect → Data**: timestamp, message, level, trace_id, latency_ms, các label khác.
3. Chọn cột **Time → Level → Service → Message → Trace**, có thể thêm `Latency (ms)` nếu được định nghĩa đúng.
4. Sắp **hàng theo Time giảm dần** để log mới nhất ở đầu, giữ độ rộng Message tương đối lớn; cân nhắc Wrap text.
5. Với `trace_id`, cấu hình **Data link** tới Tempo/Explore hoặc dashboard điều tra có tham số trace ID nếu hệ thống đã hỗ trợ; thử mở một trace ID **có thật**.
6. Chỉ hiện thông tin cần thiết; không đưa token, session ID, thông tin cá nhân hay toàn bộ payload nhạy cảm lên bảng vận hành.

**Data link không phải một phép join traces**: liên kết mở nơi điều tra khác khi Tempo thực sự lưu trace đó và người dùng có quyền. Một trace ID trong log có thể không tìm thấy do sampling, TTL/retention hoặc chưa ingest vào Tempo.

### Quy tắc an toàn khi dùng liên kết

- Dùng địa chỉ dashboard/Explore đúng tổ chức và **chỉ tham số cần thiết**; tránh chèn secret, raw log message hoặc chuỗi chứa thông tin nhạy cảm vào URL.
- Với liên kết phụ thuộc cột khác, dùng cú pháp **Data links variables** được Grafana hỗ trợ trong phiên bản thực tế; kiểm thử giá trị được nội suy khi field có ký tự đặc biệt.
- Người xem phải có quyền truy cập dashboard và data source đích; **ẩn cột trace ID** không kiểm soát được quyền.
- Nếu nhiều log có trace ID trùng, các hàng vẫn là những sự kiện khác nhau; đừng giảm dữ liệu chỉ theo trace ID nếu mất timestamp/message quan trọng.

## 11. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| Organize fields báo không hỗ trợ | Panel có nhiều query/bảng riêng | Join/merge về dữ liệu phù hợp rồi mới Organize |
| Một service xuất hiện nhiều hàng | Range query trả nhiều mốc hoặc join theo khóa không duy nhất | Đổi Instant hoặc Reduce; kiểm tra labels và khóa join |
| Bảng chỉ còn service có 5xx | Inner join loại service không có series lỗi | Xem outer join/missing data, không ép null thành 0 tùy tiện |
| `0.024` hiển thị `0.024%` | Chọn unit percent thang 0–100 thay cho 0–1 | Chọn đúng unit hoặc sửa query, xác nhận 2,4% |
| p95 hiển thị `0.82 ms` | Query trả giây nhưng field đặt milliseconds | Chọn seconds; không nhân chia 1000 tùy tiện |
| Sort ra 10, 100, 2 | Field là chuỗi chứ không phải số | Giữ kiểu number, định dạng bằng field options |
| Đổi width nhưng cột vẫn quá hẹp | Override không khớp field, auto sizing/viewport can thiệp | Xem field name, Column width, kích thước panel và wrap |
| Cột Time mất khỏi log table | Filter/Organize ẩn nhầm field thời gian | Bật lại Time, kiểm tra timestamp và sort |
| Đổi tên cột rồi màu không còn | Matcher override theo tên cũ | Kiểm tra field name/display name và cập nhật matcher |
| Table trống nhưng Explore có dữ liệu | Khác data source, time range, format query hoặc transformations | So sánh query, tắt transformations từng bước |
| Bảng chậm và cuộn khó | Quá nhiều rows, trường dài, cell rendering nặng | Lọc/aggregate/limit tại nguồn, giảm columns/cell effects |
| Trace link mở sai hoặc không thấy trace | Link chưa nội suy, data source đích sai, sampling/retention | Kiểm tra ID, URL, quyền, dữ liệu Tempo |
| Field bị ẩn nhưng vẫn có thể truy vấn | Transformation/override chỉ đổi hiển thị | Áp dụng phân quyền và filter ngay tại nguồn |
| Bảng hiển thị dữ liệu rất cũ như hiện tại | Query/ingest trễ, thiếu cột thời điểm | Hiển thị Last seen, kiểm tra timestamp thật |

### Trình tự khoanh vùng

**Query gốc → số rows và field types → transformations → thứ tự cột → field overrides → cell type/width → sorting/link → kiểm tra quyền và dữ liệu đích.**

Nếu một cột biến mất, trước tiên tắt lần lượt các transformations/overrides để xác định nơi mất field. Nếu một giá trị trông sai, xem **dữ liệu thô** trong Explore trước khi sửa màu hoặc số chữ số thập phân.

## 12. Thực hành tổng hợp: thiết kế bảng Service Health

**Bối cảnh:** Nhóm SRE muốn có bảng tổng quan trong dashboard Grafana, hiển thị trạng thái HTTP của ba dịch vụ và đường dẫn điều tra khi một dịch vụ bất thường. Bài lab có Prometheus; Loki/Tempo được dùng nếu có dữ liệu.

### Phần A — Tạo dữ liệu bảng

1. Chọn Prometheus data source, xác minh các metric có trong hệ thật. Nếu khác `http_requests_total` hay `http_request_duration_seconds_bucket`, ghi lại tên metric/labels hợp lệ.
2. Tạo query A/B/C như phần 9 bằng **Instant + Table**.
3. Kiểm tra các fields và xem mỗi service có bao nhiêu hàng. Ghi lại một ví dụ giá trị thô của `error_ratio` và `p95_seconds`.
4. Nếu nhiều kết quả, Join by field `service` sau khi xác nhận khóa duy nhất; không tiếp tục nếu dữ liệu bị nhân bản.

### Phần B — Chọn, sắp và đổi độ rộng cột

5. Dùng **Organize fields by name** để giữ `service`, requests/s, HTTP 5xx, p95; nếu có timestamp hữu ích, bổ sung Last seen.
6. Đổi tên để người vận hành hiểu ngay, sắp thứ tự `Service → HTTP 5xx → p95 latency → Requests/s → Last seen`.
7. Cấu hình Column width theo một bảng kích thước thử nghiệm, xem lại trên màn hình laptop và màn hình dashboard toàn trang.
8. Bật sort giảm dần theo HTTP 5xx và xác minh thứ tự với những giá trị số thật; kiểm tra sau khi refresh.

### Phần C — Định dạng và kiểm chứng

9. Override Unit cho ratio (0–1), latency (seconds) và request rate. Cài Decimals phù hợp để người xem phân biệt 0,1% và 1%.
10. Dùng Colored text/background cho HTTP 5xx **chỉ khi** có ngưỡng lab/SLO rõ ràng; mô tả ngưỡng và ý nghĩa.
11. Chọn một hàng không có data 5xx hoặc dùng dữ liệu kiểm thử phù hợp để phân biệt null với 0.
12. Thử đổi time range và biến `service` nếu dashboard có; xác nhận tên cột, width, override và sort không bị mất.
13. Nếu có Loki, tạo Table logs từ một query JSON hợp lệ, đặt cột Message rộng và Time/Level ở đầu.
14. Nếu có trace ID và Tempo, cấu hình một data link hợp lệ, mở thử trace tương ứng; nếu thiếu, ghi rõ pipeline/cấu hình còn thiếu.
15. Lưu dashboard, tải lại và chụp bằng chứng; nếu bảng được quản lý bằng provisioning, lưu cấu hình thay đổi về nguồn quản lý đã thống nhất.

### Bảng bằng chứng cần nộp

| Bằng chứng | Tiêu chí đạt |
|---|---|
| Query và kết quả nguồn | Cột có kiểu và đại lượng đúng; một hàng/service khi cần |
| Danh sách fields trước/sau | Biết trường nào được ẩn, đổi tên, reorder |
| Bảng Service Health | Có Service, HTTP 5xx, p95, Requests/s; bố cục rõ ràng |
| Độ rộng cột | Có thử nghiệm trên khung dashboard thật; không cắt giá trị quan trọng |
| Unit/Decimals | Ratio và latency hiển thị đúng tỉ lệ/đơn vị |
| Sort | Service lỗi cao có thứ tự hợp lý theo giá trị số |
| Missing data | Không nhầm null, 0, query trống |
| Data link (nếu có nguồn) | Mở đúng mục điều tra và được bảo vệ bằng quyền |
| Kiểm tra sau reload | Cột, thứ tự, overrides và widths còn đúng |

### Câu hỏi tự đánh giá

1. Vì sao **đổi thứ tự cột** không tương đương **sắp xếp hàng**?
2. Hai Prometheus queries đều có cột `service` nhưng mỗi query trả hàng riêng. Vì sao Organize fields có thể không dùng được ngay?
3. Điều gì xảy ra khi join hai bảng mà mỗi bảng có nhiều hàng cùng `service`?
4. Nếu query trả `0.024`, phải dùng loại Unit nào để thấy **2,4%**?
5. Field `p95_seconds` trả `0.82`. Cách chọn Unit nào giúp hiển thị đúng ý nghĩa?
6. Vì sao không nên nối ký tự `%` ngay vào giá trị số trước khi sort?
7. Nếu cột `trace_id` bị ẩn qua Organize, liệu dữ liệu có chắc chắn không được truy vấn hoặc lộ qua Inspector không?
8. Bảng chỉ hiển thị 100 rows sau query limit. Có thể khẳng định đó là 100 row lớn nhất toàn hệ thống không?
9. Khi người xem không đọc được Message dài, nên xem xét những tùy chọn width, wrap hoặc drill-through nào?
10. Vì sao dữ liệu `null` của service không có series 5xx chưa đủ để kết luận error ratio bằng 0%?

## 13. Checklist thiết kế Table cho dashboard vận hành

1. **Xác định câu hỏi:** mỗi row và mỗi column đại diện cho thực thể, đại lượng gì?
2. **Kiểm tra data frames:** số hàng, field name, type, timestamp, labels, null và tính duy nhất của khóa.
3. **Chọn cột có ích:** cột định danh trước, sau đó mức bất thường, ngữ cảnh và hành động.
4. **Sắp cột bằng transformation:** dùng Organize fields trên dữ liệu đã hợp nhất đúng cách; phân biệt rõ với sort hàng.
5. **Đặt tên và unit rõ ràng:** số phải còn là number, phần trăm và thời lượng phải đúng thang đo.
6. **Định dạng theo field bằng overrides:** Unit, Decimals, No value, mappings, thresholds và cell type đúng mục tiêu.
7. **Chỉnh width thực tế:** không để thông tin quan trọng bị cắt hoặc bảng tổng quan buộc cuộn ngang quá mức.
8. **Kiểm tra sort, limit và performance:** chỉ kết luận về tập dữ liệu đã được query thực sự.
9. **Giữ liên kết điều tra hợp lệ:** logs/traces/data links cần cùng ngữ cảnh, nguồn dữ liệu và quyền phù hợp.
10. **Thử khi thay đổi:** thay time range, variable, dữ liệu thiếu, kích thước màn hình, bản dashboard/provisioning.

**Nguyên tắc cuối cùng:** Trong Grafana, một bảng tốt không phải bảng có nhiều cột nhất. Đó là bảng **chọn đúng dữ liệu, xếp đúng thứ tự, có chiều rộng vừa đọc, định dạng đúng ngữ nghĩa và giúp người xem đi tới bằng chứng tiếp theo**. Khi bảng chứa Prometheus metrics, Loki logs hoặc liên kết Tempo traces, mỗi quyết định hiển thị cần giữ tính đúng của dữ liệu và không thay thế các cơ chế phân quyền ở nguồn.

### Tài liệu tham khảo chính thức

- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/).
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/).
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
