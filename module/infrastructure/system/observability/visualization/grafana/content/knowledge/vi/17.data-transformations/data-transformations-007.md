# Trích xuất trường từ nội dung có cấu trúc khi phù hợp

## 1. Mục tiêu: biến một trường chứa nội dung thành các cột có thể phân tích

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Trong chương **Biến đổi dữ liệu**, bài này tập trung vào thao tác **Extract fields**: lấy các thuộc tính có cấu trúc nằm bên trong một field văn bản để làm cột hoặc field riêng.

Ví dụ một datasource trả về một cột `payload` chứa chuỗi JSON:

```json
{
  "service": "checkout",
  "route": "/payment",
  "status_code": 503,
  "duration_ms": 840,
  "region": "ap-southeast-1"
}
```

Con người đọc được đó là HTTP response lỗi, nhưng một Table panel chỉ có `time` và `payload` sẽ khó sắp xếp theo `status_code`, tô màu theo `duration_ms` hoặc tạo data link theo `route`. Nếu dữ liệu được trích xuất đúng, bảng có thêm các cột mang ý nghĩa cụ thể mà **không cần thay đổi hệ thống ghi log**.

Bài này giúp bạn:

1. Xác định **khi nào nên dùng Extract fields trong Grafana**, khi nào nên parse/aggregate ở datasource hoặc ingest pipeline.
2. Biết chọn **Source field** và phương thức trích xuất phù hợp với **JSON**, **key–value**, **RegExp** hoặc **Auto** nếu phiên bản hỗ trợ.
3. Đọc đúng **data frame, kiểu field, timestamp, tên trường và null** sau transformation, không ngộ nhận rằng trích xuất đã tính ra SLI.
4. Xếp thứ tự transformations hợp lý: **Extract fields → Convert field type → lọc/nhóm/định dạng**, tùy mục tiêu và đầu ra thực tế.
5. Phân biệt việc trích xuất thuộc tính từ **log line Loki**, cột JSON trong **SQL**, labels có sẵn của **Prometheus** và attributes trong **Tempo**.
6. Kiểm tra tình huống payload sai schema, dữ liệu nested, ký tự đặc biệt, trường vắng mặt, lỗi hiệu năng và lộ dữ liệu nhạy cảm.
7. Thực hành tạo **Table và Time series** dựa trên các trường đã trích xuất, rồi dùng Explore/Inspect để đối chiếu.

> **Lưu ý giao diện:** Tên các lựa chọn của transformation có thể thay đổi theo phiên bản Grafana và plugin. Trong các phiên bản có chức năng **Extract fields**, những định dạng thường gặp là **JSON**, **Key+value pairs**, **RegExp** và đôi khi **Auto**. Các tùy chọn như **Replace all fields** hoặc **Keep Time** không nhất thiết có ở mọi dạng dữ liệu/phiên bản. Hãy dựa vào kết quả thực trong panel editor, không xem ví dụ UI là hợp đồng cố định.

## 2. Phân biệt trích xuất trường với thay đổi dữ liệu nguồn

Một **field** trong Grafana là đơn vị có tên, kiểu, danh sách giá trị và metadata trong **data frame**. Một field `payload` có thể chứa chuỗi JSON; việc trích xuất tạo các fields mới từ nội dung chuỗi đó. Tuy nhiên, **trích xuất không tự tạo dữ liệu mới về mặt nghiệp vụ**: số `503` sau trích xuất vẫn là mã HTTP đã có trong payload ban đầu.

```mermaid
flowchart LR
    A["Datasource: log/SQL/raw payload"] --> B["Query trả time + payload"]
    B --> C["Grafana data frame"]
    C --> D["Extract fields: đọc cấu trúc trong payload"]
    D --> E["status_code, route, duration_ms..."]
    E --> F["Convert field type nếu cần"]
    F --> G["Filter / Group by / Reduce / Organize"]
    G --> H["Table, Time series, Stat, Data links"]
    C -.-> I["Explore / Query Inspector: xem dữ liệu gốc"]
    H -.-> J["Panel Inspect: xem dữ liệu sau xử lý"]
```

Ba tầng xử lý cần được phân biệt:

| Nơi xử lý | Thực hiện việc gì? | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Ứng dụng/collector/ingest** | Phát dữ liệu có schema, labels hoặc attributes đúng từ đầu | Phục vụ nhiều người tiêu thụ, tái sử dụng và quản trị dữ liệu | Cần sửa instrumentation/pipeline và kiểm soát thay đổi |
| **Datasource query** | Parse, lọc, nhóm, tính tỷ lệ hoặc thống kê ở SQL/LogQL/PromQL | Có thể giảm dữ liệu trả về và dùng khả năng backend | Cú pháp và tính năng phụ thuộc datasource |
| **Grafana transformation** | Chuyển hình dạng các frames đã trả về, như Extract fields, Convert type, Group by | Nhanh để xây panel, không nhất thiết sửa nguồn | Không thay thế bảo mật/retention/backend aggregation; phải quản lý hiệu năng và thứ tự bước |

**Nguyên tắc:** nếu mục tiêu chỉ là hiện một cột từ chuỗi payload nhỏ đã truy vấn, **Extract fields** có thể phù hợp. Nếu cần tìm kiếm hàng triệu log events theo `status_code`, tính SLO/alert, áp policy truy cập hay tái sử dụng dữ liệu ở nhiều hệ thống, nên ưu tiên **schema và phép xử lý ở nguồn/query** phù hợp, thay vì dựa hoàn toàn vào transformation của một panel.

## 3. Khi nào nên và không nên Extract fields?

| Nhu cầu | Có nên dùng Extract fields? | Lý do |
| --- | --- | --- |
| Bảng có cột `payload` JSON nhỏ; muốn hiển thị `service`, `route`, `status_code` | **Có thể** | Trường đầu vào chứa cấu trúc rõ ràng, mục tiêu là trình bày |
| Một chuỗi `"status=503 duration_ms=840"` cần tách hai thuộc tính để tô màu | **Có thể**, với Key+value/RegExp | Mẫu chuỗi ổn định và có thể kiểm tra |
| Cần tính tổng số HTTP 5xx theo service trên 30 ngày, dữ liệu rất lớn | **Ưu tiên backend query** | Tránh tải toàn bộ raw logs về panel để parse rồi đếm |
| Cần lọc hàng triệu log lines có `status_code=503` ngay trong Loki | **Ưu tiên LogQL** | Backend lọc trước khi truyền dữ liệu |
| Prometheus đã có label `status_class`, `service` và value numeric | **Thường không cần** | Label/field đã có cấu trúc, không cần parse văn bản |
| Tempo đã hiển thị trace/span attributes qua giao diện trace | **Thường không cần** | Trace view/TraceQL phù hợp hơn khi điều tra spans |
| Payload chứa token, email, dữ liệu khách hàng mà người xem không được phép đọc | **Không dùng như cơ chế che giấu** | Transformation không đảm bảo dữ liệu nhạy cảm không đến client |
| JSON có schema thay đổi liên tục, nhiều mảng/đối tượng lồng nhau và cần metric ổn định | **Cân nhắc xử lý ở nguồn** | Dễ sinh fields thiếu, trùng hoặc không thể aggregate an toàn |

Điều kiện quan trọng nhất là **định dạng có thể dự đoán và được kiểm chứng**. Một regex chọn được vài ví dụ không có nghĩa nó phù hợp mọi dòng log trong production.

## 4. Bộ dữ liệu mẫu: từ cột payload đến các fields

Giả sử một nguồn SQL hoặc log export trả bảng gồm `time` và `payload`. Các dòng bên dưới là **dữ liệu giả định** của checkout; timestamps theo UTC, duration tính bằng mili giây:

| time (UTC) | payload (chuỗi JSON) |
| --- | --- |
| 14:00:01 | `{"service":"checkout","route":"/payment","status_code":200,"duration_ms":120,"region":"ap"}` |
| 14:00:05 | `{"service":"checkout","route":"/payment","status_code":503,"duration_ms":840,"region":"ap"}` |
| 14:00:07 | `{"service":"checkout","route":"/cart","status_code":200,"duration_ms":95,"region":"eu"}` |
| 14:00:11 | `{"service":"checkout","route":"/payment","status_code":502,"duration_ms":910,"region":"ap"}` |
| 14:00:16 | `{"service":"checkout","route":"/cart","status_code":200,"duration_ms":110,"region":"eu"}` |

Sau **Extract fields → JSON**, kết quả mong muốn có cấu trúc tương tự:

| time | service | route | status_code | duration_ms | region |
| --- | --- | --- | ---: | ---: | --- |
| 14:00:01 | checkout | /payment | 200 | 120 | ap |
| 14:00:05 | checkout | /payment | 503 | 840 | ap |
| 14:00:07 | checkout | /cart | 200 | 95 | eu |
| 14:00:11 | checkout | /payment | 502 | 910 | ap |
| 14:00:16 | checkout | /cart | 200 | 110 | eu |

Khi đó có thể **lọc những rows `status_code >= 500`**, sắp theo duration hoặc tạo Table màu cảnh báo. Nhưng nhớ rằng:

- `status_code` là **mã trạng thái HTTP**, không phải số lỗi đã cộng.
- `duration_ms` là **thời lượng của một response**, không phải p95 latency.
- `route`/`region` là các thuộc tính của từng hàng; một bảng tổng hợp theo vùng cần thêm **Group by hoặc query aggregation**.
- Cột `time` đến từ datasource; nếu xóa time field, Time series có thể không còn trục thời gian.
- Dữ liệu minh họa chỉ có **5 responses**, không đủ làm SLI đại diện production.

### 4.1. Ví dụ số học sau trích xuất

Trong năm rows, có **2 HTTP responses 5xx** (`503` và `502`). Tổng số responses là **5**, nên tỷ lệ 5xx **trong tập 5 hàng này** là:

```text
5xx count = 2
all responses count = 5
5xx share in these five rows = 100 × 2 / 5 = 40%
```

Con số **40% không phải tỷ lệ lỗi checkout của toàn hệ thống** nếu datasource trả sample, giới hạn dòng, đã lọc logs hoặc dữ liệu bị thiếu. Extract fields **không tự đảm bảo độ phủ, tính duy nhất hay mẫu số đúng**.

## 5. Data frames và Source field: chọn đúng đầu vào

Một query có thể trả **nhiều frames** hoặc nhiều fields:

```text
Frame A:
  Time        time
  Line        string
  labels      metadata

Frame B:
  time        time
  payload     string
  source      string
```

Trong editor của **Extract fields**, thường phải chọn **Source field**. Đó phải là **field thực sự chứa chuỗi cần parse**, ví dụ `Line`, `message` hoặc `payload`; không phải field `Time`, `Value` numeric hay một label vốn đã được tách sẵn.

Trước khi thêm transformation:

1. Mở **Panel Inspect → Data** nếu phiên bản hỗ trợ, xác nhận các tên fields, kiểu dữ liệu, số frames và ít nhất vài giá trị thô.
2. Trong **Explore**, chạy query tương đương để xem raw log line hoặc SQL row gốc.
3. Xác định một field chứa **nội dung có cấu trúc**; nếu query trả một object JSON đã được plugin chuyển thành nhiều fields thì không nhất thiết cần trích xuất nữa.
4. Nếu có nhiều frames với tên field khác nhau, kiểm tra transform đang áp dụng vào những frames nào; có thể cần **Filter data by query**, merge hoặc tách panel theo tính năng bản Grafana.
5. Kiểm tra `time` vẫn có và đúng kiểu khi mục tiêu là Time series.

**Ví dụ bẫy:** Loki trả log line chứa JSON, nhưng bảng sau một transformation khác đã đổi tên `Line` thành `message`. Nếu Extract fields vẫn chọn `Line`, nó có thể không thấy dữ liệu. Hãy đọc pipeline transformations **từ trên xuống** và chọn field theo **đầu ra hiện tại**, không theo ký ức về tên trước đó.

## 6. Cách làm chung trong panel editor

Các bước sau áp dụng cho **dashboard thực hành hoặc bản sao được phép sửa**:

1. Tạo hoặc mở panel, chọn datasource và chạy query trong khoảng thời gian phù hợp.
2. Chọn visualization **Table** trước để dễ nhìn các hàng và fields; với log chuyên biệt, giữ cách hiển thị Logs nếu phù hợp mục tiêu.
3. Mở **Transformations → Add transformation** và tìm **Extract fields**.
4. Chọn **Source field** chứa JSON/key–value/text cần parse.
5. Chọn **Format** phù hợp, nếu giao diện có: **JSON**, **Key+value pairs**, **RegExp**, hoặc **Auto**.
6. Nếu chọn **RegExp**, cung cấp mẫu có capture groups theo cú pháp được hỗ trợ; ưu tiên tên field rõ ràng.
7. Kiểm tra tùy chọn liên quan việc giữ lại hoặc thay các fields gốc, ví dụ **Replace all fields** và **Keep Time** khi có.
8. Quan sát dữ liệu ở **preview** sau từng thay đổi; xác định field name/type và các hàng không parse được.
9. Khi cần, thêm **Convert field type**, **Filter**, **Group by**, **Organize fields** ở bước tiếp theo.
10. **Apply/Save** theo quyền, reload, rồi so sánh với dữ liệu trong Explore/Inspect.

**Điều quan trọng:** một transformation có thể làm thay đổi **những gì panel render**, không có nghĩa dữ liệu nguồn đã biến đổi ở Prometheus/Loki/Tempo. Bạn phải kiểm chứng bằng một kết quả trước/sau có thể đối chiếu.

## 7. Trích xuất JSON: phù hợp với payload có schema ổn định

Với `payload` là JSON string như phần 4:

```json
{"service":"checkout","route":"/payment","status_code":503,"duration_ms":840,"region":"ap"}
```

Trong **Extract fields**:
- **Source field:** `payload`.
- **Format:** `JSON`.
- **Kết quả dự kiến:** những fields `service`, `route`, `status_code`, `duration_ms`, `region` nếu parser/phiên bản hỗ trợ cách giải mã này.

### 7.1. Những trường hợp cần kiểm tra đặc biệt

| Trường hợp | Payload minh họa | Rủi ro |
| --- | --- | --- |
| Thiếu thuộc tính | `{"status_code":503}` | Các field khác có thể `null` hoặc không được sinh như mong muốn |
| Giá trị là string | `{"duration_ms":"840"}` | Có thể cần Convert field type trước khi threshold hoặc tính toán |
| JSON sai cú pháp | `{"status_code":503` | Không parse được; cần giữ raw để chẩn đoán |
| Object lồng nhau | `{"http":{"status_code":503}}` | Có thể cần flatten/đường truy cập phù hợp; không mặc định field `status_code` xuất hiện ở top-level |
| Array | `{"errors":[500,503]}` | Array không tự thành hai event rows; cần định nghĩa xử lý riêng |
| Cùng key khác type | `{"duration_ms":840}` và `{"duration_ms":"n/a"}` | Type không đồng nhất, aggregation có thể sai |
| Key trùng với field gốc | `{"time":"yesterday"}` trong frame đã có Time | Đụng tên, ghi đè hoặc tên hiển thị khó hiểu |
| Chuỗi chứa dữ liệu nhạy cảm | `{"token":"redacted-example"}` | Không được dùng Extract fields như lớp bảo mật |

Trước khi dựa vào parser JSON, lấy **một số dòng đại diện**: thành công, thất bại, thiếu key, giá trị null, payload dài và nested. Đừng chỉ kiểm tra một dòng “đẹp”.

### 7.2. Chọn fields sau trích xuất

Nếu JSON có 30 thuộc tính nhưng dashboard chỉ cần `route`, `status_code` và `duration_ms`, cân nhắc **Organize fields** hoặc **Filter fields by name** sau Extract fields để bảng dễ đọc. Tuy nhiên, nếu payload chứa thông tin người xem không có quyền truy cập, phải loại/chặn **tại nguồn hoặc query có kiểm soát quyền**; ẩn một cột bằng transformation không phải cách bảo vệ dữ liệu nguồn.

## 8. Trích xuất key–value pairs: cấu trúc vừa đủ nhưng cần delimiter ổn định

Một log message có thể có dạng:

```text
service=checkout route=/payment status_code=503 duration_ms=840 region=ap
```

Nếu chức năng **Key+value pairs** có trong editor, nó có thể tách thành các cột tương ứng. Cách này phù hợp khi mỗi dòng dùng một cấu trúc `key=value` khá nhất quán.

**Bẫy về dấu cách và ký tự đặc biệt:**

```text
service=checkout route=/payment error="upstream connection timed out" status_code=503
```

Nếu parser đơn giản tách theo dấu cách, giá trị `error` có thể bị cắt thành nhiều phần. Cú pháp trích xuất key–value phụ thuộc parser/phiên bản; **không tự giả định** mọi trường hợp dấu nháy, dấu bằng trong value, escape hay Unicode đều được xử lý đúng.

Kiểm tra ít nhất:

- Một value chứa **dấu cách**, ví dụ thông điệp lỗi.
- Một value chứa **dấu bằng** hoặc URL query string.
- Một key **không xuất hiện** ở mọi dòng.
- Một key **lặp lại** trong cùng message.
- Một field số có format khác nhau, ví dụ `duration_ms=840` và `duration_ms=840.5`.
- Trường hợp tên key đổi, ví dụ `status` thay `status_code`.

Khi log có nhiều ký tự không đều hoặc quoting phức tạp, **structured JSON logging** từ ứng dụng thường đáng tin hơn việc phải liên tục bổ sung các quy tắc split chuỗi.

## 9. Trích xuất bằng RegExp: lấy trường từ văn bản có mẫu ổn định

Khi thông điệp không phải JSON hoặc key–value chuẩn, **RegExp** có thể phù hợp nếu chuỗi có mẫu ổn định. Ví dụ:

```text
HTTP status=503 duration_ms=840 route=/payment
```

Dùng mẫu RegExp có **named capture groups**:

```regex
status=(?<status_code>\d{3})\s+duration_ms=(?<duration_ms>\d+(?:\.\d+)?)\s+route=(?<route>\S+)
```

Trong các bản Grafana hỗ trợ named groups cho **Extract fields → RegExp**, các nhóm có tên giúp tạo fields `status_code`, `duration_ms` và `route` tương ứng.

### 9.1. Đọc từng phần của biểu thức

| Thành phần | Ý nghĩa | Ví dụ match |
| --- | --- | --- |
| `status=` | Chuỗi cố định | `status=` |
| `(?<status_code>\d{3})` | Ba chữ số vào field `status_code` | `503` |
| `\s+` | Một hoặc nhiều khoảng trắng | Dấu cách giữa thuộc tính |
| `(?<duration_ms>\d+(?:\.\d+)?)` | Số nguyên hoặc có dấu chấm thập phân | `840` hoặc `840.5` |
| `(?<route>\S+)` | Chuỗi không chứa khoảng trắng | `/payment` |

Nếu message đổi thành:

```text
route=/payment duration_ms=840 status=503
```

Regex trên **có thể không khớp**, vì thứ tự các phần khác nhau. Đó là đặc tính của parser, không phải sự cố Grafana. Một regex quá dài và không kiểm thử có thể âm thầm làm nhiều rows mất trường; tốt hơn là sửa log schema, tạo parser backend hoặc tách một số trường có format cố định.

### 9.2. Không lạm dụng regex cho JSON có sẵn

JSON hỗ trợ escaped quotes, nested objects và arrays. Ví dụ một message có `"error":"expected token \"status\""` rất dễ đánh lừa regex đơn giản. Với JSON hợp lệ, hãy **parse JSON** thay vì cố lấy giá trị giữa dấu nháy bằng regex.

### 9.3. Chú ý type sau regex

Capture groups thường bắt được **đoạn văn bản**. Một chuỗi `"840"` chưa chắc là field number, tùy cách Grafana suy type. Muốn so `duration_ms > 500`, hãy **kiểm tra type** và chuyển về number khi cần. Không áp unit milliseconds lên string rồi cho rằng nó đã thành số.

## 10. Auto format: tiện để thử, không phải hợp đồng schema

Nếu phiên bản **Extract fields** có **Auto**, nó có thể thử nhận diện cấu trúc và trích xuất fields mà không cần chọn rõ JSON, regex hay key–value. Auto hữu ích trong giai đoạn khám phá nhanh nhưng **không nên thay cho định nghĩa schema** khi dashboard quan trọng.

Cách dùng cẩn trọng:

1. Dùng Auto để xem mẫu dữ liệu có thể nhận diện được gì.
2. So sánh kết quả với **JSON/Key+value/RegExp** được cấu hình tường minh.
3. Thử nhiều loại message khác nhau; không lấy một dòng làm chuẩn.
4. Nếu triển khai ổn định, ưu tiên cách parse **có định dạng/điều kiện rõ** khi phiên bản cho phép.
5. Ghi rõ fields nào là bắt buộc và cách xử lý khi chúng không xuất hiện.

Không phải mọi plugin hoặc phiên bản đều cung cấp chính xác cùng một chế độ Auto; nếu không có, **không cần tạo workaround khó kiểm soát** chỉ để bắt chước nó.

## 11. Giữ time và fields gốc: Replace all fields có thể làm mất ngữ cảnh

Một frame query ban đầu có thể chứa:

```text
Time          payload                  source
14:00:05      {"status_code":503,...}  checkout-logs
```

Sau Extract fields, bạn có thể muốn giữ `Time`, `source`, `payload` và thêm các fields mới; hoặc chỉ giữ fields đã trích xuất để Table gọn hơn. Một số phiên bản cung cấp các lựa chọn như **Replace all fields** và **Keep Time**.

**Vấn đề cần phân biệt:**

- **Giữ payload gốc** hữu ích cho chẩn đoán khi parser fail; nhưng có thể khiến Table quá rộng.
- **Replace all fields** có thể bỏ những fields không được trích xuất, bao gồm nguồn, labels hoặc time nếu không có lựa chọn giữ tương ứng.
- **Keep Time** nếu khả dụng giúp giữ timestamp khi thay những fields còn lại; phải xác nhận trên preview.
- **Time series cần field time** với giá trị numeric có thể vẽ; nếu mất Time, chỉ còn bảng thuộc tính mà không còn chuỗi thời gian.
- **Không xóa source trước khi xác minh parser**, nhất là payload có schema thay đổi.

Trong bản thực hành, thử hai cấu hình rồi kiểm tra **đầu ra từng bước**. Với dashboard sản xuất, chỉ chọn Replace all fields khi đã rõ tác động đến data links, tooltips, transformations phía sau và mục đích của panel.

## 12. Chuyển kiểu sau trích xuất: Number, Time và Boolean

Extract fields lấy thuộc tính ra ngoài nhưng **không bảo đảm** mọi trường sẽ có type phù hợp với visualization hoặc toán học. Tùy datasource/parser, `status_code` có thể là numeric hoặc string; `duration_ms` có thể là string; `event_time` có thể là ISO 8601 text.

| Field | Giá trị thô | Type mong muốn | Vì sao |
| --- | --- | --- | --- |
| `status_code` | `"503"` | Number/integer | Lọc range 500–599, đếm status classes |
| `duration_ms` | `"840.5"` | Number | Threshold, Time series, phân tích latency |
| `event_time` | `"2026-12-08T07:00:05Z"` | Time | Trục X, sắp xếp sự kiện theo thời gian |
| `success` | `"false"` | Boolean nếu nguồn/transform hỗ trợ | Phân biệt boolean với chuỗi chữ `false` |
| `route` | `"/payment"` | String | Nhóm/filter theo route |
| `trace_id` | Chuỗi định danh | String | Data link vào trace; **không** cộng/tính trung bình |

Nếu cần **Convert field type**, đặt nó **sau Extract fields** và chọn trường/kiểu đúng. Khi chuyển timestamp text, kiểm tra format và timezone; không biến `07:00 UTC` thành `07:00 Asia/Ho_Chi_Minh` nếu thực tế hai thời điểm cách nhau 7 giờ.

### 12.1. Giá trị parse được nhưng đơn vị sai

Giả sử payload có `duration_seconds=0.84`. Nếu bạn đổi tên field bằng **Display name** thành “Latency (ms)” nhưng không có phép quy đổi, giá trị vẫn là **0,84 giây**, không phải **0,84 ms**.

Có hai hướng đúng:
- Giữ đơn vị **seconds** khi biểu diễn.
- Hoặc chuyển giá trị `duration_ms = 1000 * duration_seconds` ở query/transformation tính toán phù hợp và chỉ khi phép tính được kiểm chứng.

**Extract fields không phải phép đổi đơn vị.** Tương tự, `error_ratio=0.05` chỉ bằng **5%** nếu đúng định nghĩa tử/mẫu; gắn Unit Percent (0–100) không thể thay cho phép nhân 100 hoặc chọn formatter tỷ lệ 0–1 phù hợp.

### 12.2. Chuyển kiểu thất bại

Nếu một dòng trả `duration_ms="timeout"` hoặc `duration_ms="N/A"`, phép chuyển thành numeric có thể sinh null/error tùy phiên bản. Không điền 0 vô điều kiện; “không đo được thời lượng” khác “thời lượng bằng 0 ms”. Nên giữ một chỉ báo `PARSE_FAILED` hoặc cách nhận biết hàng có dữ liệu không hợp lệ.

## 13. Thứ tự transformations quyết định ý nghĩa kết quả

Một pipeline gợi ý cho Table phân tích HTTP events:

```mermaid
flowchart LR
    A["Query raw rows"] --> B["Extract fields từ payload"]
    B --> C["Convert field type"]
    C --> D["Filter rows: status_code 5xx"]
    D --> E["Group by route / Reduce"]
    E --> F["Organize fields / Unit / Thresholds"]
    F --> G["Table và data links"]
```

Đây là **một lựa chọn theo mục tiêu**, không phải trình tự bắt buộc cho mọi panel. Nếu muốn tính **tỷ lệ lỗi 5xx**, không thể chỉ lọc còn 5xx rồi lấy số hàng đã lọc làm cả tử và mẫu: khi ấy phần trăm sẽ sai. Cần giữ **tổng responses trước lọc** hoặc tính **tử và mẫu song song** ở backend.

### 13.1. Một phép toán đặt sai chỗ có thể khiến bảng trông đúng nhưng sai số

Giả sử có 100 responses gồm 5 lỗi 5xx. Nếu bạn:
1. Extract `status_code`.
2. Filter chỉ giữ 5xx → còn 5 rows.
3. Group by `service` và đếm rows → được 5.

Kết quả đó là **số lỗi**, không phải tổng request. Nếu sau đó gọi nó là `requests` và tính `errors/requests`, bạn sẽ ra **100%** thay vì **5%**.

Cách làm đúng:
- Query ở SQL hoặc LogQL/PromQL phù hợp tính **all requests** và **5xx requests** trong cùng scope/window; hoặc
- Dùng pipeline hai nhánh/dữ liệu tổng hợp được thiết kế rõ ở Grafana khi phiên bản hỗ trợ, đối chiếu tử/mẫu từ raw rows.

Đặc biệt khi dùng **Group by** hoặc **Reduce**, cần biết một field là **giá trị từng sự kiện**, **count trong time range** hay **rate mỗi giây**; không đặt chung tên `Value` rồi đoán ý nghĩa.

### 13.2. Merge, Join và tên trường trùng

Nếu Query A trả `time, service, payload` và Query B trả `time, service, severity`, việc merge/join theo timestamp có thể tạo rows không mong đợi nếu key không đủ xác định. Một response duy nhất phải có khóa định danh phù hợp; **không join chỉ dựa vào service khi nhiều events cùng service**.

Khi trích xuất ra field `service` từ JSON trong khi frame đã có `service` do datasource, bạn có thể có hai cột cùng tên hoặc xử lý đè tên tùy pipeline. Hãy quyết định nguồn nào đáng tin, đổi alias rõ hoặc giữ một field sau khi đã so sánh, thay vì để regex/filter chọn nhầm.

## 14. Loki: parse log ở query hay ở Grafana?

Loki rất thường chứa log lines dạng JSON. Nếu raw log có dạng:

```json
{"service_name":"checkout","route":"/payment","status_code":503,"duration_ms":840}
```

Có hai chiến lược:

**Chiến lược A — Trích xuất ở LogQL**, phù hợp khi cần **lọc hoặc tổng hợp sớm**:

```logql
{service_name="checkout"} | json | status_code=~"5.."
```

Ở đây `| json` yêu cầu Loki parse nội dung log để có các nhãn/fields tạm thời phục vụ pipeline query, rồi điều kiện `status_code=~"5.."` chọn những log có status phù hợp. Đây là **query log entries**, chưa phải request error rate. Mặc dù JSON source có number, giá trị dùng trong một số điều kiện pipeline có thể được biểu diễn dạng label text; phải kiểm tra cú pháp thật của Loki đang chạy.

**Chiến lược B — Trích xuất ở Grafana panel**, phù hợp khi query đã trả **một tập log nhỏ hoặc cột Line/message** và bạn chỉ cần bố trí Table:

1. Query log entries qua Loki phù hợp thời gian và label.
2. Chọn field `Line` hoặc field string hiện tại chứa JSON.
3. **Extract fields → JSON**.
4. Kiểm tra field `status_code`, `duration_ms` và timestamp.
5. Định dạng bảng hoặc thêm data link tương quan.

### 14.1. Tại sao A thường hợp lý hơn cho khối dữ liệu lớn?

Nếu có một triệu log records nhưng bạn chỉ cần những dòng `status_code=503`, lọc ở **LogQL** giúp backend quyết định tập dữ liệu trước khi trả về panel. Nếu tải nhiều logs về Grafana rồi Extract + Filter, hệ thống có thể tốn băng thông, bộ nhớ và thời gian render hơn; còn có thể bị line limit làm sai số đếm.

Ví dụ một **metric query LogQL** minh họa để đếm log lines 5xx theo route trong cửa sổ 5 phút:

```logql
sum by (route) (
  count_over_time(
    {service_name="checkout"}
    | json
    | __error__=""
    | status_code=~"5.."
    [5m]
  )
)
```

Kết quả là **số log lines khớp điều kiện trong 5 phút**, không tự là **số HTTP requests lỗi**: một request có thể tạo nhiều log lines hoặc không được ghi log. Việc lọc `__error__=""` giúp loại các dòng mà parser gắn lỗi, nhưng cũng có thể khiến missing/bad JSON bị bỏ qua; phải giám sát chất lượng log riêng.

### 14.2. Khi nào không nên parse lại?

Nếu datasource Loki hoặc transformation trước đó đã cung cấp các fields `route`, `status_code` hoặc parsed labels sẵn, thêm Extract fields lần nữa có thể tạo field trùng hoặc giá trị sai. Dùng **Inspect → Data** xem cấu trúc đang có rồi mới quyết định.

## 15. SQL: parse JSON ở backend để kiểm soát kiểu và khối lượng

Giả sử PostgreSQL có bảng giả định `checkout_events(event_time timestamptz, environment text, payload jsonb)`, trong đó mỗi hàng là một event được ghi đủ. Muốn hiển thị raw payload trong Grafana:

```sql
SELECT
  event_time AS "time",
  payload::text AS payload
FROM checkout_events
WHERE $__timeFilter(event_time)
  AND environment = 'prod'
ORDER BY event_time ASC;
```

Khi ấy có thể áp **Extract fields → JSON** với `payload`, tương tự phần 7.

Nhưng nếu bạn cần lọc theo status và tính duration ở backend, SQL có thể trích xuất và chuyển type ngay trong query:

```sql
SELECT
  event_time AS "time",
  payload ->> 'service' AS service,
  payload ->> 'route' AS route,
  CASE
    WHEN (payload ->> 'status_code') ~ '^[0-9]{3}$'
      THEN (payload ->> 'status_code')::integer
    ELSE NULL
  END AS status_code,
  CASE
    WHEN (payload ->> 'duration_ms') ~ '^[0-9]+(\.[0-9]+)?$'
      THEN (payload ->> 'duration_ms')::numeric
    ELSE NULL
  END AS duration_ms
FROM checkout_events
WHERE $__timeFilter(event_time)
  AND environment = 'prod'
ORDER BY event_time ASC;
```

**Giải thích:**

- `payload ->> 'field'` lấy giá trị JSONB dưới dạng text. Đây là cú pháp PostgreSQL trong ví dụ, **không phải cú pháp SQL chung cho mọi datasource**.
- `CASE ... ~ 'pattern'` kiểm tra giá trị trước khi ép kiểu, tránh cast không hợp lệ đối với những trường không đúng định dạng.
- `duration_ms` được chuyển về numeric, thuận tiện cho filter/thống kê.
- Query vẫn phải xử lý JSON nested hoặc payload sai schema theo mô hình thật.
- Nếu muốn tỷ lệ lỗi cho production, cần xác định **mỗi row đại diện một response duy nhất**, không phải mọi log message đều là request.

Khi nguồn có dữ liệu nhạy cảm, việc **chỉ SELECT các thuộc tính được phép** từ backend có thể là bước giảm phơi bày tốt hơn việc lấy nguyên `payload` rồi ẩn field trong Grafana. Tuy nhiên quyền truy cập và chính sách bảo mật vẫn phải được kiểm soát tại datasource.

## 16. Prometheus và Tempo: khi cấu trúc đã hiện diện, đừng parse văn bản cho có

### 16.1. Prometheus: labels khác JSON payload

Prometheus metric:

```promql
http_requests_total{service="checkout",route="/payment",status_class="5xx"}
```

đã có các **labels** có cấu trúc (`service`, `route`, `status_class`) và giá trị numeric. Nếu mục tiêu là tỷ lệ HTTP 5xx, hãy dùng PromQL tính theo counter:

```promql
100 *
sum by (service) (
  rate(http_requests_total{status_class="5xx"}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
```

Đây chỉ là ví dụ khi **counter và labels tồn tại thực** và mẫu số dương. Nếu 5xx series chưa tồn tại khi không có lỗi, phép chia có thể không trả một số 0; cần quy ước instrumentation/no-data phù hợp. **Extract fields trên một chuỗi JSON không tự giải quyết bài toán tử/mẫu của Prometheus.**

Nếu cần đưa label vào Table column, cân nhắc các transformations chuyên cho labels/fields hoặc query format thích hợp, **không chuyển metrics thành text rồi parse bằng regex** chỉ để có cột.

### 16.2. Tempo: trace/span attributes vốn có cấu trúc

Tempo lưu trace/span attributes như `service.name`, `http.route`, `http.response.status_code` tùy OpenTelemetry instrumentation. Trong **Trace view** và **TraceQL**, những thuộc tính này có thể được xem/lọc bằng chức năng tương ứng.

Ví dụ TraceQL minh họa khi instrumentation có attribute:

```traceql
{ resource.service.name = "checkout" }
```

Nếu bạn chỉ có một **JSON export của trace** trong cột SQL text, Extract fields có thể giúp xem một số thuộc tính top-level. Nhưng **không** mặc định một object chứa nhiều nested spans sẽ được chuyển thành bảng “mỗi span một hàng” chỉ bằng Extract fields. Khi điều tra độ trễ, dùng Trace view/Tempo trước; muốn tính service-level latency SLI, dùng dữ liệu phân phối/metrics phù hợp, hiểu sampling và phạm vi truy vấn.

## 17. Những giới hạn làm kết quả trông đẹp nhưng sai

| Biểu hiện | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Bảng có cột `status_code` nhưng nhiều hàng null | JSON lỗi, key thiếu hoặc khác tên | Xem raw payload; đếm rows parse thất bại |
| Cột `duration_ms` có vẻ là số nhưng sort theo chữ | Field type String | Inspect type; Convert field type và đối chiếu |
| Regex chọn được một vài dòng nhưng bỏ sót phần lớn logs | Thứ tự field/delimiter thay đổi | Test nhiều messages, cải thiện schema hoặc regex |
| Cột Time biến mất | Replace all fields loại time field | Xem tùy chọn Keep Time và pipeline trước/sau |
| `status=503` bị parse thành `status_code="503 duration"` | Regex capture quá rộng | Thử regex trên các dòng có khoảng trắng/quote |
| Thêm `service` đã tồn tại khiến hai cột cùng tên | Payload và query đều có service | Alias, chọn trường ưu tiên, kiểm tra join |
| Kết quả Top N không đổi sau khi thêm Extract | Transform chỉ xử lý rows đã có, backend đã LIMIT trước | Kiểm tra query limit và thứ tự transformations |
| Tỷ lệ lỗi tính từ logs nhỏ hơn Prometheus | Sampling/line limit/ingest lag, đơn vị khác | Đối chiếu nguồn và định nghĩa tử/mẫu |
| Time series không có đường dù status/duration hiện trong Table | Thiếu time field, duration vẫn string, reduce sai | Inspect time/numeric fields và transformations |
| Một mã HTTP 0, null hoặc 999 được tô “healthy” | Value mapping/threshold không phân biệt invalid | Kiểm tra miền hợp lệ, missing vs zero |
| Trích xuất chậm khi time range rộng | Tải/parse quá nhiều raw rows ở panel | Đẩy lọc/aggregation xuống datasource |
| Dashboard ẩn `token` nhưng raw payload vẫn có | Dữ liệu nhạy cảm đã được query trả về | Loại ở nguồn, cấp quyền, kiểm tra network/data access |
| Loki không có log dù metric 5xx tăng | Label/time scope sai, log sampling hoặc pipeline lag | Kiểm tra Explore và ingest thay vì suy 0 lỗi |
| Tempo không có trace tương ứng | Sampling, retention, query filter, tenant | Xác minh trace ID và phạm vi; không kết luận request không xảy ra |

### 17.1. Null, No data và lỗi parse khác nhau

- **`null` trong một field**: hàng có thể vẫn tồn tại, nhưng thuộc tính không có hoặc không parse được.
- **`No data`**: query/panel không có hàng hoặc series phù hợp để hiển thị.
- **Query error**: datasource/backend/plugin không thực thi được truy vấn.
- **`0`**: giá trị numeric bằng 0, nếu thật sự được đo.
- **`NaN` hoặc `Inf`**: kết quả không hữu hạn, thường cần xem phép tính/tử/mẫu.

Không dùng `Fill missing values → 0` cho mọi cột chỉ để bảng kín ô. Một duration không có mẫu phải giữ **không xác định**, không bị biến thành **0 ms**.

## 18. Bảo mật: trích xuất không thay thế kiểm soát truy cập

Structured payload thường chứa thêm nhiều thuộc tính ngoài các trường cần hiển thị, chẳng hạn email, IP, authorization headers, token, session IDs, identifiers của người dùng. Đây là lý do phải phân biệt **ẩn trên panel** với **không gửi tới client**.

Một số nguyên tắc:

1. **Thu thập tối thiểu:** instrumentation và logging không nên ghi secrets vào payload.
2. **Lọc ở nguồn/query:** chỉ trả về các fields người xem được phép đọc khi datasource hỗ trợ.
3. **Phân quyền thực:** dashboard RBAC, datasource permissions, tenant isolation và cơ chế truy cập backend phải được cấu hình độc lập với transformations.
4. **Không dùng Organize fields/Hide field như lớp bảo mật:** raw payload có thể đã tới browser, Inspect hoặc đường truy cập khác tùy hệ thống.
5. **Chú ý data links:** đừng nội suy nguyên payload, user ID hoặc token vào URL để mở dashboard/trace.
6. **Test bằng quyền người xem:** một tài khoản tác giả có quyền cao có thể thấy dữ liệu khác người trực ca.
7. **Tuân thủ chính sách retention và chia sẻ:** log JSON có thể chứa dữ liệu liên quan cá nhân ngay cả khi dashboard chỉ hiển thị status code.

Với log có PII hoặc secrets, **không nên tải nguyên log rồi Extract fields** chỉ vì muốn xem một chỉ số; tạo query/pipeline có lọc và giới hạn quyền phù hợp.

## 19. Case study: một bảng “tất cả 5xx” thực ra bỏ sót schema mới

Đội trực ca có panel Table hiển thị lỗi checkout. Pipeline ban đầu parse log line bằng RegExp:

```regex
status=(?<status_code>\d{3})\s+duration_ms=(?<duration_ms>\d+)\s+route=(?<route>\S+)
```

Sau khi ứng dụng đổi log format, một phần messages chuyển sang JSON:

```json
{"route":"/payment","status_code":503,"duration_ms":840}
```

Panel vẫn hiện các hàng cũ, nhưng **nhiều hàng mới không parse được**; một transformation sau đó lọc `status_code >= 500`, nên các rows thiếu `status_code` biến mất. Người trực ca nhìn Table và tưởng số lỗi giảm.

Quy trình chẩn đoán:

1. **Đối chiếu nguồn:** Prometheus cho thấy 5xx rate tăng, còn Table trích xuất từ logs giảm. Không mặc định một nguồn đúng tuyệt đối; kiểm tra query và số mẫu.
2. **Mở Explore Loki:** xem raw log lines cùng time range. Nhận ra hai formats khác nhau: key–value và JSON.
3. **Inspect dữ liệu trước/ sau Extract fields:** đếm rows có payload nhưng `status_code` null hoặc không được tạo.
4. **Không điền 0 hoặc bỏ qua âm thầm:** phân loại `PARSE_FAILED`/`SCHEMA_MISMATCH` để biết dữ liệu không đầy đủ.
5. **Sửa cách phát logs:** ưu tiên định dạng JSON có schema nhất quán cho phiên bản ứng dụng, hoặc cập nhật parser ở query/pipeline phù hợp.
6. **Kiểm chứng lại:** so số log parse thành công/tổng log, đối chiếu timestamp, labels, line limits và Prometheus. Không đổi tên “5xx requests” cho count log lines nếu một request có thể có nhiều logs.

**Kết luận:** Extract fields có thể giúp dashboard sử dụng nhanh dữ liệu có cấu trúc, nhưng **schema drift** làm một bảng có vẻ hợp lệ trở nên **thiếu đại diện**. Độ đầy đủ của parser phải được xem là một tín hiệu chất lượng dữ liệu.

## 20. Thực hành trong Grafana: ba kiểu trích xuất

Bài thực hành dùng dashboard có quyền chỉnh sửa hoặc bản sao học tập. Với datasource không có sẵn ví dụ JSON, có thể dùng dữ liệu SQL/log demo được tổ chức cho phép; không tự ghi log vào production chỉ để thử.

### Bước 1 — Chọn đầu vào nhỏ và có thể kiểm tra

Tạo một Table trả `time` và `payload` chứa vài JSON strings như phần 4. Ghi **số hàng trước xử lý**, ví dụ 5 hàng, để có mốc đối chiếu. Chọn time range đủ nhỏ để tránh kéo nhiều dữ liệu.

### Bước 2 — Thử JSON

- Mở Panel editor → **Transformations → Extract fields**.
- Chọn `Source field = payload`.
- Chọn `Format = JSON` nếu có.
- Kiểm tra `service`, `route`, `status_code`, `duration_ms` xuất hiện.
- Kiểm tra `time` còn trong frame; nếu có `Replace all fields`, thử tác động ở bản thực hành và khôi phục cấu hình phù hợp.
- Trong Inspect, so **5 rows đầu vào** với **số rows đầu ra**, không chỉ xem vài cell đầu.

### Bước 3 — Thử Key+value

Dùng một message dạng:

```text
service=checkout route=/payment status_code=503 duration_ms=840
```

Chọn kiểu **Key+value pairs** nếu có. Thêm một message có value chứa dấu cách hoặc dấu bằng, ghi **các trường hợp parser không nhận diện đúng**. Nếu phiên bản không hỗ trợ format này, dùng JSON hoặc chuyển phần thực hành thành phân tích lý thuyết; không cài plugin lạ khi chưa được cấp phép.

### Bước 4 — Thử RegExp

Dùng message:

```text
HTTP status=503 duration_ms=840 route=/payment
```

Thử regex named captures:

```regex
status=(?<status_code>\d{3})\s+duration_ms=(?<duration_ms>\d+)\s+route=(?<route>\S+)
```

Xem fields tạo ra, thêm một dòng đổi thứ tự thuộc tính và ghi cách parser phản ứng. Không cho rằng regex xử lý mọi format; cần nhận diện rows không match.

### Bước 5 — Chuyển type và định dạng

Với `duration_ms`, xác nhận nó là **Number**. Nếu String, thêm **Convert field type** khi phiên bản hỗ trợ và chọn Number. Áp **Unit milliseconds** ở field option/override; kiểm tra `840` hiển thị **840 ms**, không phải **0,84 ms** hoặc **840 seconds**.

Với `status_code`, bảo đảm numeric trước khi dùng threshold/filter số; với `route`, giữ String. Với time, giữ kiểu Time và timezone đúng.

### Bước 6 — Tạo bảng điều tra có ý nghĩa

Hiển thị `time, route, status_code, duration_ms, region` và lưu ý cột nào thiếu ở rows lỗi parse. Có thể tô màu duration `>500 ms` làm ngưỡng thực hành. Nên để status code và thời điểm rõ, không biến 503 thành một màu mà giấu số.

### Bước 7 — Tạo Time series khi dữ liệu phù hợp

Nếu raw rows chứa timestamp và duration của từng event, bạn có thể thử cách hiển thị duration theo thời gian; **mỗi điểm là một event**, không phải p95 latency. Nếu cần p95 theo phút hoặc tỷ lệ lỗi, phải aggregate hợp lý từ dữ liệu đủ phạm vi ở datasource/transformation phù hợp. Với nhiều events cùng timestamp, kiểm tra cách Time series xử lý trước khi diễn giải.

### Bước 8 — Drilldown và kiểm chứng

Nếu có logs Loki/trace Tempo được instrument, mở một log/trace có liên quan theo cùng thời gian và service, qua data link thật. **Không** dựng trace ID giả hoặc đưa thông tin nhạy cảm vào URL. So sánh field `status_code`, duration và route với nguồn ban đầu.

### Bước 9 — Save và readback

Lưu dashboard nếu có quyền, reload, kiểm tra lại **source field**, format, regex, type conversion, trường Time và các value mappings. Với dashboard được provisioning/Git quản lý, cập nhật nguồn theo quy trình hoặc dùng bản sao thực hành.

## 21. Tiêu chí nghiệm thu và câu hỏi tự kiểm tra

| Hạng mục | Điều cần chứng minh |
| --- | --- |
| **Source field** | Chỉ đúng field chứa nội dung structured, không chọn nhầm Time/Value |
| **JSON extraction** | Fields `status_code`, `route`, `duration_ms` khớp payload mẫu |
| **Key+value / RegExp** | Có ít nhất một trường hợp match và một trường hợp không match được ghi rõ |
| **Field types** | Numbers có thể filter/sort đúng số; Time giữ timestamp; String không dùng làm phép tính |
| **Không làm mất ngữ cảnh** | Trường Time/source được giữ khi cần; Replace all fields có lý do |
| **Transformation order** | Không lấy mẫu số sau khi lọc chỉ còn các rows 5xx |
| **Data quality** | Nhận biết null, parse failure, schema drift và giới hạn query/line limit |
| **Units** | `duration_ms=840` hiển thị 840 ms; không đổi seconds thành ms chỉ bằng Display name |
| **Security** | Không dựa vào ẩn cột để chặn dữ liệu nhạy cảm |
| **Lưu cấu hình** | Sau Save/reload, các fields và thứ tự transformation vẫn đúng |

**Câu hỏi 1:** Một Table có field `payload` chứa JSON. Khi nào nên dùng Extract fields JSON ở panel, khi nào nên dùng SQL `->>` hoặc Loki `| json` ở backend? Hãy nêu một lợi ích và một giới hạn của mỗi lựa chọn.

**Câu hỏi 2:** Một regex chỉ khớp khi message có thứ tự `status → duration → route`, nhưng sau deploy format đổi thành `route → status → duration`. Vì sao Table có thể trông như lỗi đã giảm? Bạn cần đo kiểm điều gì trước khi kết luận?

**Câu hỏi 3:** Raw field `duration_ms` là chuỗi `"840"`. Vì sao chỉ đặt Unit milliseconds chưa đủ để dùng ngưỡng `>500`? Hãy nêu thứ tự transformations phù hợp.

**Câu hỏi 4:** Sau Extract fields, bạn chọn Replace all fields và panel Time series không còn đường. Bạn sẽ dùng Inspect để kiểm tra gì, và tại sao field Time quan trọng?

**Câu hỏi 5:** Bạn lọc rows `status_code >= 500` trước khi tính error rate. Nếu chỉ dùng những rows còn lại làm mẫu số, có sai không? Hãy giải thích bằng ví dụ 100 responses có 5 lỗi.

**Câu hỏi 6:** Loki có 500 dòng log chứa `status_code=503`, nhưng Prometheus đo 80 HTTP 5xx requests. Vì sao không được kết luận một bên chắc chắn sai chỉ từ hai con số đó? Nêu ít nhất ba yếu tố cần kiểm tra.

**Ghi nhớ:** **Extract fields giúp đưa cấu trúc có sẵn trong chuỗi sang các fields có thể trình bày**, không thay thế việc định nghĩa mẫu số, lọc ở backend, kiểm tra kiểu dữ liệu, tính đầy đủ và bảo vệ thông tin. Hãy chọn JSON/key–value/regex theo schema thật, quan sát kết quả sau từng transformation, và luôn đối chiếu với dữ liệu nguồn trước khi tin một bảng hoặc biểu đồ.

