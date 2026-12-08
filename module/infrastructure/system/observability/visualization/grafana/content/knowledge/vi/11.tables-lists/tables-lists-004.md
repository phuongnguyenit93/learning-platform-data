# Hiển thị liên kết, trạng thái và dữ liệu dài trong ô

## 1. Vì sao bảng quan sát hệ thống cần nhiều hơn những con số?

Một **Table panel** trong Grafana thường là nơi người trực vận hành tìm câu trả lời cụ thể: dịch vụ nào đang lỗi, request nào bị timeout, bản ghi nào đáng chú ý, và từ một dòng có thể mở ngay log hay trace liên quan không.

Một bảng chỉ chứa chuỗi văn bản thô thường buộc người đọc làm quá nhiều việc: nhớ rằng `500` nghĩa là lỗi server, tự sao chép `trace_id` sang Tempo, hoặc mở bản ghi dài bằng cách cuộn ngang nhiều lần. Grafana cho phép **cấu hình cách trình bày từng field**, bao gồm ánh xạ trạng thái, màu sắc, data links và các kiểu cell thích hợp cho văn bản dài.

Tuy nhiên, cấu hình hiển thị tốt phải giữ đúng ngữ nghĩa: **màu đỏ không sửa dữ liệu sai**, liên kết không tự tạo quan hệ giữa các nguồn, và việc cắt bớt đoạn text trên màn hình không có nghĩa nội dung gốc đã được lưu đầy đủ hoặc an toàn.

Bài này thuộc chương **Bảng và danh mục** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module hướng tới thiết kế dashboards truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc các nguồn tương thích, kết hợp **Explore**, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Kết thúc bài, người học có thể:

1. Thiết kế bảng có các cột **đối tượng, trạng thái, số đo, liên kết và thông điệp dài**.
2. Chọn kiểu hiển thị ô (*cell type*) như text, colored text/background, data links hoặc JSON view khi visualization hỗ trợ.
3. Cấu hình **Value mappings**, **Thresholds** và **Field overrides** để trạng thái có ý nghĩa rõ.
4. Tạo data link từ một hàng/field sang dashboard chi tiết hoặc Explore, giữ **service, environment, trace ID, time range**.
5. Hiển thị log message, JSON hoặc stack trace dài mà không làm bảng mất khả năng đọc.
6. Kiểm tra các vấn đề thường gặp: liên kết sai đối tượng, thiếu trường, No data, thông tin nhạy cảm, giới hạn số dòng và cấu hình không được lưu.

> **Quy tắc thiết kế:** Mỗi ô phải cho phép người dùng biết **đây là dữ liệu gì**, **nó có ý nghĩa gì**, và **có thể làm gì tiếp theo**; định dạng không được làm mờ ranh giới giữa dữ liệu quan sát được và giả thuyết vận hành.

## 2. Mô hình dữ liệu cho một bảng điều tra checkout

Giả sử nhóm vận hành có kết quả sự kiện như sau:

| time | service | route | status_code | duration_ms | trace_id | message |
| --- | --- | --- | ---: | ---: | --- | --- |
| 14:05:42 | checkout | POST /checkout | 504 | 1520 | 4bf92f…4736 | payment upstream timeout after retries |
| 14:05:50 | checkout | GET /cart | 200 | 80 | 90f12c…ab10 | request completed |
| 14:06:12 | payment | POST /authorize | 503 | 1030 | 4bf92f…4736 | payment provider unavailable |

Đây là **dữ liệu minh họa**, không phải kết quả thật trong Grafana. Trường `time` cần là timestamp, `status_code` và `duration_ms` là số, còn `service`, `route`, `trace_id` và `message` là chuỗi. Trong dữ liệu thực, `trace_id` có thể không tồn tại hoặc bị giới hạn bởi chính sách ghi log/tracing.

### 2.1. Gắn một nhiệm vụ cho từng cột

| Cột | Tác dụng | Hiển thị nên cân nhắc |
| --- | --- | --- |
| **time** | Đặt bản ghi vào tiến trình sự cố | Định dạng thời gian rõ timezone, cho phép sắp xếp |
| **service** | Xác định dịch vụ liên quan | Text, data link tới dashboard service |
| **route** | Thu hẹp API gặp vấn đề | Text được chuẩn hóa; có thể lọc hoặc drilldown |
| **status_code** | Phân biệt phản hồi thành công/lỗi | Màu/nhãn theo nhóm HTTP, không làm mất giá trị gốc |
| **duration_ms** | Cho biết thời lượng một yêu cầu | Unit milliseconds; ngưỡng nếu có mục tiêu hợp lệ |
| **trace_id** | Tương quan log với trace cụ thể | Data link đến Tempo; tránh làm lộ ID không cần thiết |
| **message** | Giữ nguyên nhân/chứng cứ dạng text | Wrap/truncate hợp lý, mở nội dung đầy đủ khi cần |

Không nên biến mọi cột thành liên kết hoặc tô màu toàn bộ ô. Người xem cần nhìn thấy **thời gian, đối tượng, trạng thái và hành động tiếp theo** mà không phải giải mã một màn hình dày đặc màu sắc.

### 2.2. Nguồn dữ liệu khác nhau tạo bảng khác nhau

- **Prometheus** thường trả metrics số theo thời gian và labels. Khi đưa sang Table, người học có thể cần dạng **Instant query** hoặc transformations để đưa labels thành cột.
- **Loki** trả log streams chứa timestamp, nội dung message và labels. Parser/transformations có thể trích các trường JSON thành cột tùy loại query và phiên bản plugin.
- **Tempo** lưu traces/spans; bảng kết quả tìm kiếm trace và **trace waterfall** không nhất thiết có cùng cấu trúc với bảng log. Link từ `trace_id` sang Tempo cần cấu hình tương quan phù hợp.
- **Nguồn SQL/JSON tương thích** có thể trả dữ liệu dạng record với cột riêng sẵn có; vẫn phải xác minh kiểu dữ liệu và quyền.

Bài thực hành dùng bảng minh họa trước, rồi chỉ rõ cách áp dụng khi dữ liệu thật đến từ Prometheus, Loki hoặc Tempo.

## 3. Từ data frame đến cách hiển thị ô

Grafana nhận kết quả truy vấn thành **data frames**. Một frame gồm các **fields** có tên, kiểu dữ liệu và danh sách giá trị. Bảng hiển thị những fields được chọn dưới dạng cột; **transformations** có thể lọc, đổi tên, sắp thứ tự, chuyển labels thành fields hoặc kết hợp nhiều frames trước khi hiển thị.

```mermaid
flowchart LR
  S["Nguồn dữ liệu<br/>Prometheus / Loki / Tempo"] --> Q["Query<br/>Nguồn + khoảng thời gian + bộ lọc"]
  Q --> F["Data frame<br/>Time · Service · Status · Message · Trace ID"]
  F --> T["Transformations<br/>Organize / Labels to fields / Join"]
  T --> O["Field overrides<br/>Cell type · Unit · Mapping · Link"]
  O --> P["Table panel<br/>Đọc, lọc, sắp xếp, drilldown"]
```

**Field configuration** quyết định ô được trình bày ra sao; nó **không bổ sung field mà query chưa trả về**. Nếu dữ liệu không có `trace_id`, thêm data link với placeholder trace ID không tự tạo được trace ID hợp lệ. Nếu query Prometheus đã dùng `sum` loại bỏ nhãn `instance`, transformation không thể khôi phục giá trị instance ban đầu.

### 3.1. Các kiểu cell có thể gặp

Tên và danh sách **Cell type** có thể khác theo phiên bản Grafana và visualization plugin. Những lựa chọn thường gặp bao gồm:

| Cell type / cách trình bày | Mục đích | Dùng với cột |
| --- | --- | --- |
| **Auto / mặc định** | Hiển thị theo kiểu field, định dạng chung | time, service, route |
| **Colored text** | Tô màu chữ theo value mapping/threshold | status_code, status |
| **Colored background** | Tô nền ô để nổi bật giá trị | severity, error_ratio |
| **Data links** | Hiển thị một hoặc nhiều liên kết theo cấu hình | trace_id, service |
| **JSON view** (khi có) | Xem JSON cấu trúc thay vì chuỗi dàn trải | attributes, payload |
| **Markdown + HTML** (khi có) | Render nội dung có định dạng được hỗ trợ | message đã kiểm soát nguồn |
| **Pill** (khi có) | Hiển thị nhãn trạng thái dưới dạng chip nhỏ | status, severity |
| **Gauge / Sparkline** (khi có) | Tạo dấu hiệu định lượng ngắn trong ô | latency, error trend |

Một số cell types chỉ hữu dụng khi field đúng kiểu dữ liệu, ví dụ Gauge cần số đo; JSON view cần nội dung JSON có thể diễn giải. Không nên sử dụng Markdown/HTML chỉ để “làm đẹp” log chưa đáng tin cậy; cần hiểu cơ chế xử lý nội dung và chính sách bảo mật của Grafana/nguồn dữ liệu đang chạy.

### 3.2. Table panel khác một bảng HTML tĩnh

Table trong Grafana còn chịu tác động của **time picker, variables, quyền truy vấn, dữ liệu đã được lọc và các field configurations**. Việc làm nổi bật trạng thái hoặc thêm link chỉ là lớp hiển thị. Khi export dữ liệu hoặc truy vấn lại trong Explore, kết quả có thể khác về **định dạng**, dù dữ liệu gốc giống nhau.

## 4. Tạo nền bảng dễ đọc trước khi thêm liên kết

Một bảng điều tra nhanh cần được tổ chức để người xem đọc từ trái sang phải theo thứ tự **“khi nào → đối tượng nào → trạng thái nào → bằng chứng gì → đi đâu tiếp”**.

### 4.1. Chọn đúng fields và thứ tự

Trong Table editor, có thể dùng các thao tác tương đương **Organize fields**, **Filter fields by name** hoặc tùy chọn cột được visualization hỗ trợ:

1. Giữ `time`, `service`, `route`, `status_code`, `duration_ms`, `trace_id`, `message`.
2. Đưa `time` và `service` về bên trái để không mất ngữ cảnh khi cuộn ngang.
3. Đặt tên hiển thị dễ hiểu như **Time**, **Service**, **HTTP**, **Latency (ms)**, **Trace**, **Message**.
4. Ẩn field kỹ thuật không phục vụ quyết định trực ca; **không xóa field mà data link hoặc transformation còn cần**.
5. Kiểm tra lại với bản ghi có dữ liệu thiếu, tên service dài và message nhiều dòng.

Nếu có nhiều kết quả truy vấn, nên chọn đúng frame hoặc tổ chức bằng transformation trước khi đổi tên cột. Một số transformations chỉ hoạt động khi tập dữ liệu có dạng phù hợp; không mặc định chúng tự hợp nhất mọi query thành một bảng.

### 4.2. Chiều rộng, chiều cao và mật độ thông tin

Tùy phiên bản, Table cung cấp các cấu hình kiểu **Column width / Min width**, căn lề, **Cell height**, số dòng hiển thị, pagination hoặc wrap text. Nên bắt đầu với:

- **time, status_code, duration_ms:** cột hẹp vì dữ liệu có cấu trúc và kích thước tương đối ổn định.
- **service, route:** cột vừa, đủ để phân biệt đối tượng.
- **trace_id:** cột vừa hoặc hẹp có link; người xem không cần nhìn mọi ký tự hex trong bảng chính.
- **message:** cột rộng hơn, có cơ chế xem nội dung đầy đủ khi cần.
- **Số dòng:** chỉ hiển thị đủ cho tác vụ; tránh đổ hàng chục nghìn log records vào một table panel không có chọn lọc.

**Pagination hoặc Limit của bảng** có thể chỉ ảnh hưởng tới số dòng được render; trong khi **LIMIT ở query** hoặc bộ lọc nguồn có thể thay đổi tập dữ liệu thực sự được tải. Không nhầm hai cơ chế.

### 4.3. Sắp xếp và lọc: nguồn hay giao diện?

Nhấn vào header để sắp xếp hoặc dùng filter tương tác giúp phân tích bảng, nhưng chỉ đang thao tác trên **tập dữ liệu panel đã nhận**. Nếu một query nguồn chỉ trả 200 bản ghi mới nhất thì sắp xếp tăng dần trong panel **không thể tìm được các bản ghi cũ chưa truy vấn**.

Với log nhiều, hãy thu hẹp từ **Loki selector, time range và phép lọc nội dung** trước, sau đó mới sắp xếp trên bảng. Với metrics, xác định trước có muốn nhóm theo service, route hay instance.

## 5. Hiển thị trạng thái: dữ liệu, ánh xạ và màu sắc

Trạng thái thường xuất hiện dưới dạng mã số (`0`, `1`, `200`, `503`), chuỗi (`healthy`, `degraded`, `down`) hoặc một giá trị định lượng cần so với ngưỡng. Mỗi dạng cần phương pháp hiển thị riêng.

### 5.1. Dùng Value mappings cho mã hoặc chuỗi rời rạc

Ví dụ nguồn có field `status` là chuỗi:

| Giá trị nguồn | Nhãn muốn hiển thị | Màu minh họa |
| --- | --- | --- |
| `healthy` | Bình thường | Xanh |
| `degraded` | Suy giảm | Vàng/cam |
| `down` | Gián đoạn | Đỏ |
| `unknown` hoặc thiếu | Chưa xác định | Trung tính |

Trong Table editor, chọn đúng field rồi cấu hình **Value mappings** cho từng giá trị (hoặc kiểu Range/Regex/Special khi phiên bản hỗ trợ), sau đó chọn **Colored text**, **Colored background** hoặc cách biểu diễn tương đương.

**Value mappings chỉ đổi cách hiển thị; không sửa giá trị nguồn.** Ví dụ ánh xạ `down` thành “Gián đoạn” không biến dòng log thành một phép đo tình trạng sức khỏe. Nhãn hiển thị cần phù hợp định nghĩa của trường và được mô tả trong panel.

### 5.2. HTTP status code không phải “health” của service

Một request trả **200** là request đó có phản hồi thành công theo quy ước HTTP; không có nghĩa toàn bộ service khỏe. Một request trả **504** có thể báo upstream timeout nhưng chưa chứng minh tất cả request của service đều thất bại.

Có thể chọn cách trình bày:

| HTTP code | Nhóm gợi ý | Cảnh báo diễn giải |
| --- | --- | --- |
| 2xx | Thành công HTTP | Không chứng minh trải nghiệm người dùng mọi bước thành công |
| 3xx | Chuyển hướng | Có thể hợp lệ trong nghiệp vụ |
| 4xx | Lỗi phía client / yêu cầu | Một số 4xx được kỳ vọng, không tự là sự cố server |
| 5xx | Lỗi phía server/proxy | Cần điều tra phạm vi ảnh hưởng, số lượng và nguyên nhân |
| null / không có | Chưa rõ | Không ánh xạ thành “OK” |

Nếu muốn dùng màu khác nhau theo **nhóm mã** cho một field số, có thể dùng **Range mappings** khi được hỗ trợ, hoặc tạo field phân loại có kiểm soát trong query/transformation. Không nên áp một threshold số duy nhất `>=400` rồi coi mọi 4xx và 5xx là cùng mức nghiêm trọng.

### 5.3. Thresholds cho số đo liên tục

Với `duration_ms`, một hàng 1.520 ms có thể được đánh dấu khi vượt ngưỡng đã thống nhất. Ví dụ:

- **Dưới 500 ms:** bình thường theo tiêu chí của lab.
- **Từ 500 ms đến dưới 1.000 ms:** cần chú ý.
- **Từ 1.000 ms:** có thể là chậm nghiêm trọng với API tương ứng.

Các mốc này chỉ là **ví dụ**, không phải mục tiêu mặc định cho mọi dịch vụ. Dùng **Thresholds** ở chế độ giá trị tuyệt đối cùng thang với field, và chọn **Colored text/background** để dễ quét. Với query trả `duration_seconds` thay vì milliseconds, threshold tương đương phải là `0.5`, `1.0`, không phải 500 và 1.000.

**Khác biệt:** Value mapping dành cho **giá trị rời rạc hoặc dải có nghĩa phân loại**; Thresholds thường phù hợp để tô màu theo **mức độ của một số đo liên tục**. Chúng có thể cùng tồn tại nhưng cần kiểm tra kết quả thực tế khi cấu hình xung đột.

### 5.4. Trường `up` của Prometheus không phải trạng thái ứng dụng

Ví dụ PromQL:

```promql
up{job="checkout"}
```

Thông thường `up=1` nghĩa là **Prometheus scrape target thành công**, còn `up=0` nghĩa là scrape thất bại tại thời điểm đánh giá. Ánh xạ thành “Scrape OK” / “Scrape failed” chính xác hơn “Ứng dụng khỏe” / “Ứng dụng chết”. Ứng dụng có thể trả 500 trong khi Prometheus vẫn scrape thành công; cũng có thể target scrape lỗi do mạng/permission dù ứng dụng phục vụ traffic bình thường.

Nếu dùng Table để hiển thị target status, giữ nhãn `instance` hoặc `job`, kèm tên field rõ ý nghĩa. Không suy từ một metric duy nhất sang nguyên nhân gốc.

## 6. Data links: biến ô dữ liệu thành điểm bắt đầu drilldown

**Data links** cho phép người dùng nhấp từ một field/giá trị tới dashboard khác, URL hay màn hình Explore phù hợp tùy hỗ trợ của Grafana và plugin. Đây là cơ chế giúp bảng không chỉ “thông báo có vấn đề” mà còn dẫn người trực tới dữ liệu chi tiết.

```mermaid
flowchart LR
    A["Bảng checkout<br/>Service / Status / Trace ID"] -->|"Nhấn service"| B["Dashboard dịch vụ<br/>Metrics theo service"]
    A -->|"Nhấn sự kiện"| C["Loki Explore<br/>Log đúng thời gian"]
    C -->|"trace_id"| D["Tempo Explore<br/>Trace waterfall"]
    A -->|"Nhấn trace_id"| D
```

### 6.1. Các loại link nên có

| Field nguồn | Đích | Ngữ cảnh cần mang |
| --- | --- | --- |
| `service` | Dashboard chi tiết dịch vụ | Service, environment, time range |
| `route` | Dashboard/Explore theo API | Service + route chuẩn hóa + thời gian |
| `time` hoặc dòng log | Loki Explore | Data source, selector, thời gian gần sự kiện |
| `trace_id` | Tempo trace | Trace ID chính xác, data source đích |
| `duration_ms` | Dashboard latency | Service, route, khoảng thời gian tương ứng |

Một link hữu dụng cần đảm bảo **bối cảnh đích vẫn khớp với dòng mà người dùng đã chọn**. Nếu nhấn `checkout` trong một hàng `prod` mà dashboard đích mở `staging`, liên kết có URL hợp lệ nhưng sai mục tiêu điều tra.

### 6.2. Tham chiếu field bằng biến của Grafana

Trong cấu hình Data links, Grafana hỗ trợ các biến ngữ cảnh của field/giá trị. Một số cú pháp thường gặp:

- `${__value.raw}`: giá trị thô của ô/field đang được click.
- `${__value.text}`: chuỗi đã được định dạng để hiển thị, có thể khác giá trị thô.
- `${__field.name}`: tên field.
- `${__data.fields["service"]}`: lấy field `service` trong cùng dữ liệu/hàng khi cấu trúc và phiên bản hỗ trợ.
- `${__from}` và `${__to}`: mốc thời gian dashboard đang dùng, thường ở dạng epoch milliseconds.
- `${__url_time_range}`: đoạn tham số thời gian để truyền qua URL, khi khả dụng.

Ví dụ một URL **minh họa** tới dashboard có UID `checkout-detail`:

```text
https://grafana.example/d/checkout-detail?var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
```

**Đây không phải URL dùng được trong mọi hệ thống.** Cần thay domain, UID, tên biến và cú pháp link bằng cấu hình thật. Trong UI, thường nên chọn **internal dashboard link** hoặc các chức năng chọn đích có sẵn thay vì tự ghép URL thủ công, nhất là khi tên service có dấu cách, ký tự đặc biệt hay nhiều giá trị.

### 6.3. Giá trị của ô và field cùng hàng không giống nhau

Nếu người dùng nhấn vào cell `trace_id`:

- `${__value.raw}` thường biểu diễn **trace ID của cell được nhấn**.
- `${__data.fields["service"]}` hướng tới **giá trị service ở cùng hàng** khi Grafana có ngữ cảnh hàng và field tương ứng.

Điều này cho phép liên kết kết hợp nhiều cột mà không phải nhồi service/environment vào chuỗi trace ID. Tuy nhiên, biểu thức tham chiếu **có thể không giải quyết được** nếu dữ liệu đến từ nhiều frames, field bị đổi tên, hoặc transformation đã loại bỏ field. Luôn kiểm tra **URL kết quả thực tế** bằng dữ liệu có ít nhất hai hàng khác nhau.

### 6.4. Nhãn hiển thị không nên làm thay đổi dữ liệu link

Giả sử cột `status_code` được mapping `503` thành “Service Unavailable”. Nếu link cần mã HTTP thật, dùng **raw value** sẽ rõ hơn dùng chuỗi đã trình bày. Ngược lại, link chỉ để hiển thị có thể đặt text là “Mở chi tiết”.

Trong một số phiên bản, kiểu cell **Data links** giúp render một hoặc nhiều liên kết ngay trong ô; ở phiên bản khác, liên kết có thể xuất hiện trong menu khi nhấn ô. Chọn kiểu phù hợp, không mặc định rằng người dùng luôn nhận biết ô có thể click nếu không có chỉ báo trực quan.

## 7. Liên kết đến Tempo bằng trace ID

`trace_id` là khóa tương quan rất hữu ích khi ứng dụng truyền trace context xuyên dịch vụ. Một log checkout timeout có thể chứa:

```json
{
  "timestamp": "2026-12-08T07:05:42.100Z",
  "service": "checkout",
  "environment": "prod",
  "level": "error",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "message": "payment upstream timeout"
}
```

Đây là **log minh họa**, không phải bằng chứng một hệ thống thật đã gặp lỗi.

### 7.1. Những điều phải có để link hoạt động

1. Ứng dụng hoặc log pipeline thật sự ghi `trace_id` đúng định dạng.
2. Trong dữ liệu gửi tới Table, `trace_id` phải còn là một field được truy cập bởi link, không chỉ là một chuỗi bị cắt thành `4bf92f…4736` rồi làm mất phần ID.
3. Grafana cần có data source Tempo và phương pháp mở trace tương ứng (data link, correlation/derived field hoặc tính năng sẵn có của phiên bản).
4. Người xem phải có quyền xem Tempo; trace chưa vượt quá retention và không bị loại khỏi pipeline tracing.
5. Khi mở, **trace ID của đích phải đúng bằng ID gốc**; timestamps của trace và log cần hợp lý.

**Cách thiết kế tốt:** hiển thị văn bản gọn như “Xem trace” hoặc một đoạn ID rút gọn nhưng **link vẫn dùng trace ID đầy đủ từ dữ liệu nguồn**. Rút gọn hiển thị không được làm mất giá trị cần dùng để điều tra.

### 7.2. Khi không tìm thấy trace

Nếu click link trả “trace not found”, cần kiểm tra:

- Nhầm Tempo data source hoặc tenant.
- ID sai, bị cắt hoặc bị URL encode không đúng.
- Trace chưa được gửi hoặc bị sampling loại bỏ.
- Trace đã hết retention.
- Người xem thiếu quyền hoặc có sự cố mạng tới backend.

Không thể kết luận “không có yêu cầu đó” chỉ từ thông báo trace not found. Dòng log có thể tồn tại trong Loki lâu hơn trace trong Tempo.

## 8. Giữ thời gian khi mở bảng → Explore

Liên kết từ một **hàng sự kiện** cần quan tâm tới **timestamp của sự kiện đó**, không chỉ time picker của dashboard.

Ví dụ dashboard đang ở `Last 6h`, nhưng hàng log bạn chọn xảy ra lúc 14:05. Nếu link mở Loki cùng `Last 6h` thì vẫn có thể tìm thấy log nhưng tập dữ liệu quá rộng. Tốt hơn có thể mở khoảng **lân cận 14:05** (ví dụ 5 phút trước và 5 phút sau) nếu cách cấu hình link hoặc workflow cho phép. Điều này đặc biệt cần thiết khi đang xem lịch sử sự cố.

### 8.1. Ba loại mốc phải phân biệt

| Mốc | Ví dụ | Công dụng |
| --- | --- | --- |
| **Dashboard time range** | 08:00–14:00 | Ngữ cảnh chung của dashboard |
| **Effective panel time range** | Một panel Time shift tới tuần trước | Mốc thực mà panel nguồn đã truy vấn |
| **Event timestamp** | 14:05:42.100 từ log | Định vị sự kiện cụ thể, phù hợp mở traces/logs lân cận |

Nếu panel có **Relative time** hoặc **Time shift**, các biến `${__from}`/`${__to}` có thể mang phạm vi dashboard chứ không phải khung dữ liệu đã bị dịch. Phải kiểm tra **mốc tại trang đích**. Với liên kết dựa trên timestamp của event, cần tính From/To hợp lệ theo định dạng mà đích nhận; không tự cộng trừ phút vào một chuỗi thời gian chưa parse.

### 8.2. Kiểm chứng link bằng hai hàng

Chọn hai bản ghi khác service hoặc timestamp:

- Hàng 1: `checkout`, 14:05, trace A.
- Hàng 2: `payment`, 14:06, trace B.

Nhấn link từ mỗi hàng và xác nhận đích thay đổi **service, time range hoặc trace ID tương ứng**. Nếu hai link đều mở cùng một trace hoặc cùng một service, có thể bạn đã hardcode thông tin hoặc tham chiếu sai field.

## 9. Hiển thị nội dung dài: message, JSON và stack trace

Một ô có message dài là bình thường trong quan sát hệ thống: exception, HTTP headers, body được phép ghi, thông báo từ upstream hoặc thuộc tính span. Bảng cần giúp đọc nhanh **điểm chính** nhưng cũng cho phép xem **nội dung đầy đủ** khi cần.

### 9.1. Wrap, truncate và xem chi tiết

Các cách xử lý phụ thuộc phiên bản Grafana:

| Cách trình bày | Khi hữu ích | Đánh đổi |
| --- | --- | --- |
| **Cắt bớt text trong ô** | Giữ hàng thấp, quét danh sách nhanh | Có thể giấu phần quan trọng ở cuối chuỗi |
| **Wrap text** | Message vừa phải, cần đọc nhiều dòng | Hàng cao, ít bản ghi xuất hiện một màn hình |
| **Điều chỉnh chiều rộng/chiều cao ô** | Ưu tiên field chứa thông tin quan trọng | Có thể cần cuộn ngang hoặc dọc |
| **Inspect / xem giá trị đầy đủ** nếu có | Text quá dài, cần sao chép chính xác | Cần thêm thao tác |
| **JSON view** nếu có | Payload có cấu trúc object/array | Chỉ có ích khi nội dung thực sự hợp lệ |
| **Link tới Explore/log gốc** | Muốn kiểm chứng message với timestamp/labels | Phải giữ được ngữ cảnh và quyền |

**Không sử dụng chuỗi đã truncate để tra cứu trace ID, request ID hoặc checksum.** Hiển thị rút gọn chỉ phục vụ giao diện; liên kết và phép so khớp nên dùng giá trị gốc.

### 9.2. Ví dụ thông điệp dài nhiều dòng

```text
payment upstream timeout after 3 retries
endpoint: POST /authorize
provider: gateway-x
timeout_ms: 1500
retry_budget_exhausted: true
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
```

Nếu cố hiển thị toàn bộ trong một cell có chiều cao một dòng, phần `retry_budget_exhausted` hay `trace_id` ở cuối có thể bị ẩn. Các giải pháp:

1. Giữ cột **Message** một đoạn tóm tắt, đặt `trace_id` thành cột riêng.
2. Bật **Wrap text** nếu màn hình/phiên bản hỗ trợ và số dòng không quá lớn.
3. Cho phép **xem đầy đủ nội dung** qua inspector hoặc mở log nguồn trong Explore.
4. Khi log là JSON, cân nhắc JSON view hoặc parse những trường quan trọng thành cột.
5. Nếu dữ liệu quá dài/thường xuyên, dùng **Logs visualization** thay vì buộc Table hiển thị mọi byte.

### 9.3. JSON view và kiểu dữ liệu

Ví dụ payload:

```json
{
  "error": "PAYMENT_TIMEOUT",
  "attempt": 3,
  "duration_ms": 1520,
  "provider": {
    "name": "gateway-x",
    "region": "ap-southeast-1"
  }
}
```

Một JSON view giúp người xem mở rộng `provider` và đọc `duration_ms` đúng cấu trúc. Tuy nhiên:

- Một field chứa **chuỗi không phải JSON hợp lệ** không thể hiện được như object có cấu trúc chỉ vì chọn JSON view.
- Nếu parser chuyển `duration_ms` thành chuỗi `"1520"`, phải kiểm tra kiểu trước khi gắn threshold số.
- JSON có thể chứa thông tin nhạy cảm. Chỉ thu thập và hiển thị những trường thực sự cần thiết.
- Khi lấy JSON từ Loki, parser/trích trường của LogQL không đồng nghĩa mọi trường đã trở thành index labels của Loki.

### 9.4. Markdown/HTML và nội dung không tin cậy

Một số phiên bản Table cho phép render **Markdown + HTML** trong ô. Hãy coi log messages, exception texts và payloads là **dữ liệu đầu vào không đáng tin cậy**: chúng có thể chứa markup do ứng dụng/người dùng gửi vào.

Không cố bật HTML tùy tiện, không dùng cơ chế bỏ qua sanitization để làm đẹp bảng, không nhúng script hoặc link có hành động nhạy cảm. Đối với log thô, **plain text hoặc JSON view an toàn và rõ nghĩa hơn**. Khi cần link, dùng data links được cấu hình và kiểm soát đích.

## 10. Lấy dữ liệu Table từ Prometheus

Prometheus thường có metrics với labels, không phải ngay một bảng sự kiện giống SQL. Một query minh họa:

```promql
sum by (service, route) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Kết quả là requests/s theo từng tổ hợp `service` và `route`. Để hiển thị như danh mục:

1. Chọn **Format = Table** hoặc **Instant query** khi plugin/editor hỗ trợ cách lấy một snapshot tại thời điểm đánh giá.
2. Quan sát data frame thực tế: field nào chứa Value, field nào mang labels?
3. Sử dụng **Labels to fields**, **Organize fields** hoặc transformation phù hợp nếu cần đưa `service` và `route` thành các cột.
4. Đặt tên cột `Service`, `Route`, `Requests/s`.
5. Đặt unit requests/s ở field số; nếu muốn link tới dashboard service, dùng field `service` có sẵn trong hàng.
6. Nếu route có nhiều giá trị động, hãy chuẩn hóa các route và giảm cardinality ở nguồn/truy vấn trước khi tạo bảng quá lớn.

**Đây là bảng tóm tắt metrics**, không phải danh sách request chi tiết. Không thể tự suy ra `trace_id` của từng request từ một chuỗi tổng hợp requests/s. Muốn trace ID cần logs, trace search hoặc instrumentation có tương quan thực tế.

### 10.1. Bảng hiển thị trạng thái scrape

Một query khác:

```promql
up{job="checkout"}
```

Dùng Instant query để có snapshot theo targets, giữ `instance` và giá trị `up`. Ánh xạ `1 → Scrape OK`, `0 → Scrape failed`; nếu thiếu dữ liệu, hiển thị **Unknown** thay vì “Scrape OK”. Hãy ghi rõ bảng mô tả **trạng thái thu thập metrics**, không phải cam kết toàn bộ dịch vụ khỏe.

## 11. Lấy dữ liệu Table từ Loki và liên kết Tempo

Trong một tình huống điều tra lỗi, dùng Loki để lọc log cùng service và thời gian:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Nếu logs là JSON, có thể parse và lọc theo field:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Sau khi xem kiểu dữ liệu đầu ra:

1. Giữ field timestamp và nội dung message.
2. Nếu `trace_id`, `status_code`, `duration_ms` là field đã parse, đưa chúng thành các cột hữu ích khi source/plugin hỗ trợ.
3. Đặt unit milliseconds cho `duration_ms` thực sự mang nghĩa ms.
4. Dùng Value mappings hoặc thresholds cho `status_code` sau khi xác minh kiểu số/chuỗi.
5. Tạo link từ `trace_id` sang Tempo theo cơ chế liên kết của môi trường.
6. Giữ đủ thời gian và nhãn khi mở đích; truy vấn traces/logs không tự chia sẻ toàn bộ dữ liệu chỉ vì có cùng tên field.

**Lưu ý về trace sampling:** Có log mà không có trace là tình huống thực tế. Link không mở được không chứng minh log sai hay không có request; kiểm tra trace retention/sampling và cấu hình nguồn.

### 11.1. Vì sao cần tránh biến trace_id thành label index

Trong Loki, những giá trị như `service` và `environment` thường thích hợp cho stream labels; `trace_id` thay đổi theo từng yêu cầu nên có cardinality rất lớn nếu được dùng làm nhãn index. Thông thường nên lưu trace ID như **field trong nội dung log** để trích khi điều tra, rồi liên kết sang Tempo.

Trong Prometheus, `trace_id` cũng không phù hợp làm label metrics thông thường vì có thể tạo số lượng series rất lớn. **Correlation theo trace ID** không đồng nghĩa tạo một time series riêng cho mỗi request.

## 12. Transformations: ghép, rút gọn và tránh mất ngữ cảnh

Khi cần kết hợp bảng metrics và logs, hãy cân nhắc liệu dữ liệu thực sự có **khóa chung và độ chi tiết tương đương** hay không.

| Transformation | Dùng để | Điều cần kiểm tra |
| --- | --- | --- |
| **Organize fields** | Đổi tên, sắp xếp, ẩn fields | Không làm mất field mà link cần |
| **Filter fields by name** | Chọn cột có ý nghĩa | Regex chọn đúng cột dù query đổi |
| **Labels to fields** | Đưa nhãn metrics thành cột | Nhãn phải còn trong kết quả |
| **Convert field type** | Chuyển chuỗi số thành number khi phù hợp | Dữ liệu lỗi hoặc null được xử lý thế nào |
| **Join by field** | Ghép hai frames theo một khóa | Khóa đủ để nhận diện đúng đối tượng |
| **Merge** | Hợp nhất cấu trúc phù hợp | Không nhân bản dòng/nhầm mốc thời gian |
| **Reduce** | Lấy giá trị đại diện của series | Last/Mean/Max mang nghĩa khác nhau |

### 12.1. Ví dụ ghép đúng theo khóa

Bảng metrics A chứa `service` và `requests_per_second`; bảng metadata B chứa `service` và `owner_team`. Nếu tên service là khóa ổn định, có thể ghép để thêm owner.

Nhưng nếu bảng A có **service=checkout, environment=prod** và **service=checkout, environment=staging**, còn B có owner khác nhau theo môi trường, ghép **chỉ theo service** có thể gán sai owner. Cần khóa đầy đủ hoặc cách chuẩn hóa nguồn phù hợp.

**Không ghép metric aggregate RPS theo service với từng dòng log timeout theo service rồi coi mỗi log có RPS riêng.** Hai kết quả có độ chi tiết khác nhau và việc join có thể nhân dòng hoặc tạo diễn giải sai.

### 12.2. Sắp xếp trên trạng thái được mapping hay giá trị gốc?

Khi field `status_code` được map từ `503` thành “Service Unavailable”, cách sort/filter phụ thuộc loại field và cách Grafana thực hiện thao tác trong phiên bản đó. Nếu cần xếp nhóm lỗi, có thể tạo một **field severity số hoặc nhóm trạng thái có thứ tự** tại nguồn/transformations thay vì phụ thuộc vào thứ tự chữ của label hiển thị.

Không coi màu sắc là một cấu trúc dữ liệu có thể dùng cho mọi loại phép tính. Muốn tính tỷ lệ lỗi, hãy truy vấn số đo thực tế.

## 13. Quyền truy cập, bảo mật và độ tin cậy của liên kết

Một Table panel có thể biến dữ liệu thành liên kết đến hệ thống khác. Điều này tạo ra một số yêu cầu bảo mật và vận hành:

- **Phân quyền:** người xem dashboard không mặc nhiên có quyền xem mọi data source, logs hoặc traces. Cần kiểm tra quyền Grafana/tenant/nguồn phù hợp.
- **Không để secret trong link:** không đưa token, password hoặc thông tin xác thực vào URL/data link.
- **Không dùng variables để thay authorization:** `$environment` có thể là bộ lọc giao diện, không phải biện pháp kiểm soát quyền truy cập.
- **Thông tin cá nhân:** logs và payloads có thể chứa email, ID, địa chỉ hoặc dữ liệu nhạy cảm; cần giảm thiểu, che phù hợp tại nguồn hoặc theo chính sách.
- **Đích bên ngoài:** nếu link mở hệ thống ticketing hoặc URL khác Grafana, cần xác minh domain, encoding, quyền và độ tin cậy của đích.
- **Hành động có tác động:** nếu phiên bản Table có cell **Actions** hoặc cơ chế kích hoạt request, phải áp dụng phân quyền, xác nhận và quy trình an toàn; **bài này chỉ thiết kế liên kết điều tra dạng đọc**, không tạo nút thay đổi trạng thái hệ thống.

Đặc biệt, **ẩn một cột** trong Table không đảm bảo dữ liệu đó không được gửi đến trình duyệt. Nếu một field chứa secret hoặc dữ liệu không được phép xem, phải giới hạn quyền/truy vấn ở **nguồn dữ liệu**, không chỉ dùng Organize fields để ẩn nó.

### 13.1. Dữ liệu dài không phải dữ liệu vô hạn

Dù Table có wrap hoặc inspect, query và backend vẫn có giới hạn số dòng, kích thước response, timeouts và retention. Một message bị cắt tại ingestion hoặc truy vấn sẽ không được khôi phục chỉ bằng Wrap text. Khi cần full stack trace, hãy mở log gốc và kiểm tra pipeline lưu trữ có bảo toàn nội dung.

## 14. Bài thực hành: xây bảng sự cố có trạng thái, trace link và message dài

**Mục tiêu:** tạo Table panel giúp phát hiện bản ghi lỗi, mở đúng trace và xem đầy đủ message mà vẫn giữ cấu trúc bảng dễ đọc.

**Dữ liệu đầu vào:** ưu tiên Loki có log JSON với fields `timestamp`, `service`, `environment`, `status_code`, `duration_ms`, `trace_id` và `message`. Nếu lab không có đủ fields hoặc Tempo chưa tích hợp, dùng dữ liệu thực hiện có và ghi rõ phần **N/A**; không tự tuyên bố đã mở trace. Bảng ở mục 2 là minh họa để đối chiếu thiết kế, không phải dataset đã được nạp.

### Bước 1 — Khảo sát dữ liệu trong Explore

1. Chọn Loki đúng môi trường và time range có logs.
2. Chạy selector phù hợp, ví dụ `{service="checkout", environment="prod"}`.
3. Nếu log JSON, thử parser `| json` và quan sát field nào thực sự được trích.
4. Ghi lại **kiểu của các fields**, đặc biệt `status_code` và `duration_ms` là number hay string.
5. Ghi thời gian và labels thực tế của một log lỗi, không dùng mốc giả định khi báo kết quả.

### Bước 2 — Tạo Table panel

Tạo panel mới từ query Loki hoặc nguồn tương thích mà môi trường hỗ trợ. Chọn **Table**, xem data frames ở Table view/Inspect. Nếu kết quả chưa có từng field, dùng cách parse/transform được plugin hỗ trợ để đưa về các cột.

Sắp thứ tự: **Time → Service → Route → HTTP → Latency → Trace → Message**. Chỉ ẩn field không phục vụ mục tiêu; giữ trường cần cho data links nếu còn được tham chiếu.

### Bước 3 — Cấu hình trạng thái HTTP

Chọn field `status_code`:

1. Xác minh kiểu number và ví dụ các giá trị gốc.
2. Đặt display name **HTTP**.
3. Thiết lập mapping cho các nhóm mã hoặc field phân loại tương đương khi nguồn hỗ trợ.
4. Chọn cell type Colored text/background phù hợp.
5. Dùng dữ liệu mẫu `200`, `503`, `504` và một trường hợp thiếu để kiểm chứng không ánh xạ thiếu dữ liệu thành thành công.

**Tiêu chí:** ô HTTP dễ quét, nhưng người xem vẫn biết mã gốc hoặc có cách truy xuất nó.

### Bước 4 — Cấu hình latency

Chọn field `duration_ms`, đặt unit milliseconds và threshold minh họa, ví dụ từ 1.000 ms cần chú ý. Thử một số dưới và một số trên threshold. Kiểm tra cả trường hợp field chuỗi, null và dữ liệu nguồn thực sự tính theo milliseconds.

### Bước 5 — Tạo liên kết Trace

Chọn `trace_id`, cấu hình data link tới đúng Tempo source hoặc cơ chế liên kết hiện có. Giữ **ID đầy đủ** cho đích dù ô hiển thị ID rút gọn hoặc nhãn “Xem trace”. Nhấn ít nhất hai hàng có IDs khác nhau để xác minh link không trỏ cứng đến một trace duy nhất.

Nếu Tempo không có hoặc trace đã hết retention, đánh dấu **N/A** hoặc lỗi tích hợp có giải thích. Không giả lập thành công bằng cách mở một URL không liên quan.

### Bước 6 — Xử lý message dài

Tạo một hàng có message dài **từ dữ liệu lab thực**, hoặc chọn log dài có sẵn:

1. Kiểm tra hiển thị với Cell height mặc định.
2. Nếu có hỗ trợ, bật **Wrap text** và chọn chiều rộng phù hợp.
3. Thử JSON view với một field JSON hợp lệ khi có.
4. Thử mở nội dung đầy đủ qua inspect/click/Explore; đối chiếu phần cuối message với dữ liệu gốc.
5. Nếu ô quá cao hoặc nhiều dòng, chuyển sang cách hiển thị bản tóm tắt trong Table cùng liên kết đến Logs view.

### Bước 7 — Kiểm thử liên kết qua dashboard và quyền

Nếu có dashboard service chi tiết, thêm data link ở field `service`. Nhấn hai hàng khác nhau, kiểm tra variable `service`, time range và environment của đích.

Dùng tài khoản có quyền viewer theo chính sách lab để xác nhận quyền truy cập; không dùng URL có token. Nếu viewer không có quyền Tempo, ghi nhận đúng vấn đề phân quyền thay vì sửa link bằng cách nhúng secret.

### Bước 8 — Lưu và đọc lại cấu hình

Save dashboard, reload rồi xem:

- Thứ tự field và độ rộng có còn đúng?
- Value mappings/thresholds và units có còn đúng?
- Link có vẫn mở đúng đối tượng?
- Message dài có còn cách xem đầy đủ?
- Nếu dashboard được quản lý bằng **provisioning**, nguồn cấu hình đã cập nhật và không ghi đè bản UI khi đồng bộ lại?

### Bước 9 — Báo cáo kết quả

| Hạng mục | Bằng chứng | Kết quả |
| --- | --- | --- |
| Nguồn và query đúng | Source, time range, labels | PASS / FAIL |
| Table fields đúng | Danh sách cột và kiểu dữ liệu | PASS / FAIL |
| Trạng thái HTTP | Mapping/threshold và giá trị gốc | PASS / FAIL |
| Độ trễ | Unit ms, threshold phù hợp | PASS / FAIL / N/A |
| Link service | Hai hàng mở đúng service/time | PASS / FAIL / N/A |
| Link trace | Hai trace IDs khác nhau mở đúng đích | PASS / FAIL / N/A |
| Message dài | Xem được phần cuối message, giữ nội dung gốc | PASS / FAIL |
| Bảo mật | Không lộ secret hoặc dữ liệu không được phép | PASS / FAIL |
| Save/reload | Cấu hình còn nguyên hoặc được quản lý đúng qua provisioning | PASS / FAIL |

**Tiêu chí đạt:** bảng giúp tìm đúng bản ghi, trạng thái không che ý nghĩa nguồn, liên kết được kiểm chứng theo từng hàng, nội dung dài có đường đọc đầy đủ, và không có thao tác yêu cầu người học vượt quyền hoặc giả định hệ thống đã có những tích hợp chưa cấu hình.

## 15. Tình huống gỡ lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Link Trace mở sai ID | Hardcode ID hoặc dùng field sai | Kiểm tra `__value.raw`, field cùng hàng và hai rows mẫu |
| Link mở đúng dashboard nhưng sai service | Không truyền variable hoặc tên biến đích khác | Kiểm tra URL sau nội suy, variable và dữ liệu hàng |
| Từ table tuần trước nhấn sang logs hiện tại | Link chỉ mang dashboard time range, không phải sự kiện | Xác minh From/To đích và timestamp của hàng |
| Ô status được tô xanh dù nguồn thiếu dữ liệu | Value mapping cho null/No data không phù hợp | Giữ trạng thái Unknown và kiểm tra nguồn |
| HTTP 503 không đổi màu | Field là chuỗi, mapping/threshold sai kiểu | Inspect type, sửa mapping hoặc convert đúng |
| Gauge trong ô hiển thị % sai | Unit 0–1 và 0–100 bị nhầm | So sánh số gốc với thang unit |
| Message dài bị mất đoạn cuối | Truncate của UI hoặc ingestion/query đã cắt | So sánh nguồn với Inspect; mở Logs view |
| JSON view không mở được cấu trúc | Field không phải JSON hợp lệ hoặc là text đã biến đổi | Kiểm tra payload nguồn và parser |
| Trường trace_id chỉ hiện `4bf92f…` và link lỗi | Đã truncate dữ liệu thay vì chỉ rút gọn hiển thị | Giữ raw ID trong field dùng tạo link |
| Link ra ngoài khiến người khác bị 403 | Quyền tài khoản/tenant khác nhau | Kiểm tra quyền ở Grafana và backend |
| Bảng có quá nhiều dòng, tải chậm | Query rộng, high cardinality hoặc log volume lớn | Thu hẹp time range/labels và giới hạn tại nguồn |
| Bấm sort không thấy bản ghi cũ | Chỉ sắp xếp dữ liệu đã được trả về | Thay query/time range/limit nguồn |
| Ghép service metadata bị nhân dòng | Join thiếu environment hoặc khóa không duy nhất | Kiểm tra cardinality của khóa và kết quả join |
| Settings biến mất sau redeploy | Provisioning ghi đè UI hoặc chưa Save | Sửa file nguồn được quản lý và kiểm tra reload |
| Ô chỉ có link mà không biết ngữ cảnh | Ẩn service/time fields hoặc tên link quá chung | Giữ cột định danh, đặt link label cụ thể |

## 16. Checklist trước khi đưa Table vào dashboard vận hành

1. **Nguồn:** bảng đang hiển thị logs, metrics tổng hợp hay traces? Người xem có biết sự khác biệt không?
2. **Fields:** kiểu time/number/string của từng cột có đúng? Có cột cần cho link bị ẩn/xóa không?
3. **Trạng thái:** label/mapping có mô tả đúng ngữ nghĩa? `up=1` có bị gọi sai thành ứng dụng khỏe không?
4. **Ngưỡng:** threshold dùng đúng đơn vị; có nhầm chế độ percentage của range với giá trị phần trăm không?
5. **Màu sắc:** vẫn đọc được ý nghĩa khi không phân biệt màu hoặc trong giao diện khác theme?
6. **Liên kết:** link dùng raw value và đúng field cùng hàng; đã thử với ít nhất hai đối tượng khác nhau?
7. **Thời gian:** đích nhận đúng time range và mốc sự kiện, nhất là khi panel có time override?
8. **Logs dài:** có đường xem toàn bộ message/JSON mà không phá bố cục?
9. **Giới hạn:** dữ liệu được cắt tại nguồn hay chỉ giới hạn UI? Người xem có hiểu điều này không?
10. **Bảo mật:** không có secret trong link, thông tin nhạy cảm không được gửi tới viewer trái quyền?
11. **Tính bền vững:** dashboard được Save/reload hoặc cập nhật đúng theo provisioning?
12. **Khả năng tái hiện:** có thể dùng Explore với cùng source, time range và filters để kiểm chứng một hàng cụ thể?

## 17. Tự kiểm tra

**Câu 1.** Một Table có cột HTTP status từ 200, 404, 503 và null. Có thể map mọi mã từ 400 thành “Service Down” không?

*Trả lời:* Không. 4xx và 5xx có ý nghĩa khác nhau; một phản hồi lỗi đơn lẻ chưa chứng minh dịch vụ ngừng hoạt động. Null cần giữ “Chưa xác định” hoặc trạng thái thiếu dữ liệu.

**Câu 2.** Vì sao cột `trace_id` có thể hiển thị 8 ký tự đầu nhưng link vẫn phải dùng toàn bộ giá trị?

*Trả lời:* Một ID bị cắt không định danh đúng trace. Rút gọn chỉ nên thực hiện ở lớp hiển thị, không thay giá trị raw mà data link sử dụng.

**Câu 3.** Bấm link từ bảng log ở thời điểm tuần trước nhưng Loki Explore mặc định “Last 15m” hiện tại. Người dùng nên làm gì?

*Trả lời:* Kiểm tra time range đích; sửa liên kết hoặc đặt From/To theo thời điểm log nguồn. Không kết luận thiếu log tuần trước từ một truy vấn vào 15 phút hiện tại.

**Câu 4.** Tại sao dùng Wrap text không khôi phục được stack trace đã bị cắt ở ingestion?

*Trả lời:* Wrap chỉ đổi cách dòng text được render. Những byte chưa từng được lưu hoặc trả về không thể xuất hiện từ thay đổi trình bày.

**Câu 5.** Query `up{job="checkout"}` trả 1. Nên hiển thị “Ứng dụng khỏe” hay “Scrape OK”?

*Trả lời:* “Scrape OK” chính xác hơn vì metric này nói về thành công của thao tác thu thập metrics, không bảo đảm toàn bộ hành vi nghiệp vụ hoặc mức lỗi HTTP.

## 18. Tổng kết

**Table panel** trong Grafana cần làm ba việc nhất quán: **diễn giải trạng thái**, **cho phép điều tra sâu bằng liên kết**, và **giữ được dữ liệu dài mà không mất ngữ cảnh**. Cell types, value mappings, thresholds và field overrides giúp người xem quét nhanh; data links giúp đi từ service/status/trace ID tới dashboard, Loki Explore hoặc Tempo; wrap, inspect và JSON view giúp đọc thông điệp dài.

Tất cả các thao tác trên nằm ở lớp **truy vấn và hiển thị dữ liệu**. Chúng không biến metrics tổng hợp thành log events, không tự tạo trace IDs, không sửa dữ liệu nguồn bị thiếu và không thay thế quyền truy cập. Một bảng vận hành đáng tin cậy cho phép người dùng **nhìn rõ trạng thái, mở đúng bằng chứng và tái hiện được kết luận**, kể cả khi dữ liệu có nhiều hàng hoặc thông điệp rất dài.
