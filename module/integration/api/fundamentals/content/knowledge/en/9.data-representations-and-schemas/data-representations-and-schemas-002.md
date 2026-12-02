# Lựa chọn JSON, XML, dữ liệu nhị phân hoặc văn bản theo nhu cầu

Trong một API, **định dạng dữ liệu trao đổi** là một phần của hợp đồng giữa hệ thống cung cấp dịch vụ và hệ thống sử dụng dịch vụ. Hai bên có thể thống nhất đúng URI và phương thức HTTP nhưng vẫn không tích hợp được nếu không hiểu cùng một cấu trúc dữ liệu, mã hóa, ý nghĩa trường hoặc quy tắc xử lý phiên bản.

Bài học thuộc chương **Biểu diễn dữ liệu và hợp đồng schema** của module `INTEGRATION_API_FUNDAMENTALS`. Trong nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống, mục tiêu là biết **khi nào chọn JSON, XML, định dạng nhị phân hoặc văn bản**, hiểu đánh đổi về tương thích, bảo mật, độ tin cậy, hiệu năng, và ghi rõ quyết định đó trong hợp đồng API.

## 1. Phân biệt nhu cầu trao đổi với định dạng truyền tải

Trước khi chọn định dạng, cần trả lời: **API đang trao đổi loại thông tin nào và với ai?**

- **Dữ liệu nghiệp vụ có cấu trúc:** đơn hàng, tài khoản, trạng thái thanh toán, kết quả tra cứu.
- **Tài liệu có cấu trúc và nội dung hỗn hợp:** hóa đơn điện tử theo chuẩn ngành, thông điệp doanh nghiệp đã có hợp đồng XML, tài liệu chứa văn bản xen thẻ định dạng.
- **Sự kiện hoặc số liệu có tần suất lớn:** telemetry, luồng sự kiện giữa dịch vụ, dữ liệu cảm biến.
- **Dữ liệu dạng bảng:** tệp danh sách sản phẩm, báo cáo giao dịch, lô dữ liệu xuất cho hệ thống phân tích.
- **Tệp nguyên bản:** ảnh, PDF, video, tệp nén, bản sao lưu; bản thân các byte của tệp là nội dung cần chuyển.

Không có định dạng “tốt nhất” cho tất cả các trường hợp. Cùng một hệ thống có thể dùng JSON cho API công khai, XML với đối tác theo chuẩn cũ, Protobuf cho luồng nội bộ nhiều thông điệp, và CSV cho xuất báo cáo.

### Ba lớp quyết định khác nhau

| Lớp | Quyết định | Ví dụ |
|---|---|---|
| **Ngữ nghĩa dữ liệu** | Những trường nào, giá trị gì, đơn vị nào, có thể thiếu trường không? | `totalAmount` là số tiền nguyên theo VND |
| **Định dạng biểu diễn** | Cấu trúc và cách mã hóa dữ liệu | JSON, XML, Protobuf, CSV |
| **Giao thức truyền tải** | Gửi, nhận, xác thực, nén, xử lý lỗi và luồng dữ liệu thế nào? | HTTP với `Content-Type`, `Accept`, mã trạng thái và TLS |

**Không nên nhầm JSON với HTTP hay Protobuf với gRPC.** JSON có thể truyền qua HTTP hoặc hàng đợi sự kiện; Protobuf có thể dùng ngoài gRPC; HTTP có thể chuyển văn bản hoặc byte nhị phân. Chọn định dạng **không thay thế** việc thiết kế resource, phương thức HTTP, bảo mật và điều kiện lỗi.

## 2. So sánh nhanh bốn nhóm định dạng

| Tiêu chí | JSON | XML | Nhị phân có cấu trúc | Văn bản thuần / CSV |
|---|---|---|---|---|
| Dữ liệu phù hợp | Đối tượng, mảng, cây dữ liệu ứng dụng | Tài liệu, cây dữ liệu, namespace, dữ liệu theo tiêu chuẩn XML | Bản ghi có schema, sự kiện lớn, dữ liệu truyền dày đặc | Nội dung người đọc, bảng phẳng, xuất nhập theo lô |
| Khả năng đọc bằng mắt | Cao | Khá cao nhưng thường dài | Thấp; cần decoder và thường cần schema | Cao |
| Độ phong phú cấu trúc | Object/array, kiểu cơ bản | Element, attribute, namespace, mixed content | Tùy chuẩn: kiểu trường, mảng, message lồng nhau | Thấp ở `text/plain` và CSV; quy ước dễ mơ hồ |
| Hợp đồng schema | JSON Schema, OpenAPI | XSD, Relax NG, chuẩn XML theo ngành | `.proto`, Avro schema, hợp đồng CBOR | Định nghĩa cột, thứ tự, kiểu và quy tắc escape riêng |
| Kích thước / xử lý | Thường hợp lý, hỗ trợ rất rộng | Có thể dài do thẻ; nén thường giúp nhiều | Có thể nhỏ và nhanh trong tải phù hợp | Nhỏ với bảng phẳng; kém hiệu quả cho dữ liệu lồng |
| Công cụ và tích hợp | Rộng trên web/mobile | Mạnh ở hệ sinh thái chuẩn doanh nghiệp và tài liệu | Cần thư viện, tương thích phiên bản/schema đúng | Phổ biến, dễ dùng nhưng dễ lệch quy ước |
| Rủi ro nổi bật | Kiểu số, phân biệt thiếu/null, khóa trùng, payload quá sâu | XXE/entity expansion, namespace và xác thực phức tạp | Phụ thuộc schema/tooling, khó debug bằng mắt | Dấu phân cách, xuống dòng, encoding, kiểu dữ liệu mơ hồ |
| Media type minh họa | `application/json` | `application/xml` | `application/cbor`, hoặc media type được công bố riêng cho Protobuf | `text/plain`, `text/csv` |

**Lưu ý về hiệu năng:** “nhị phân luôn nhanh hơn JSON” và “XML luôn chậm” đều là kết luận quá mức. Tốc độ thực tế phụ thuộc dữ liệu, độ lớn thông điệp, thư viện, CPU, băng thông, bộ nhớ, nén và cách xử lý theo luồng. Cần đo trên payload và môi trường triển khai thực tế.

## 3. JSON: mặc định thực dụng cho nhiều HTTP API

JSON biểu diễn dữ liệu theo object, array, string, number, boolean và `null`. Nó phù hợp với đa số API nghiệp vụ phục vụ web, mobile hoặc đối tác đã hỗ trợ JSON.

Ví dụ phản hồi khi tra cứu một đơn hàng:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "id": "ord_2048",
  "status": "confirmed",
  "total": {
    "amount": 250000,
    "currency": "VND"
  },
  "items": [
    {"sku": "SKU-51", "quantity": 2}
  ],
  "confirmedAt": "2026-11-20T08:30:00Z"
}
```

Ở đây, `Content-Type: application/json` mô tả định dạng phần thân phản hồi. HTTP status, headers và ý nghĩa nghiệp vụ vẫn phải được thiết kế cùng với payload.

### Vì sao JSON thường là lựa chọn ban đầu tốt?

1. Dễ lập trình và gỡ lỗi với công cụ HTTP phổ biến.
2. Tương thích rộng với trình duyệt, mobile, backend và hệ thống quan sát.
3. Diễn đạt tốt các đối tượng nghiệp vụ lồng nhau.
4. Có JSON Schema và OpenAPI để mô tả, kiểm tra và sinh client theo hợp đồng.
5. Không đòi hỏi một bộ sinh mã riêng để đọc nội dung đơn giản.

### Giới hạn cần thiết kế rõ

- **Số và độ chính xác:** JSON có loại `number` nhưng không ràng buộc chính xác kiểu số nguyên 64 bit giữa các ngôn ngữ. JavaScript `Number` chỉ biểu diễn chính xác các số nguyên đến `2^53 - 1`; với ID lớn hoặc số tiền yêu cầu độ chính xác khác, cần thống nhất biểu diễn như chuỗi hoặc số nguyên theo đơn vị nhỏ nhất.
- **Thời gian:** JSON không có kiểu ngày giờ riêng. Thống nhất chuỗi ISO 8601/RFC 3339, độ chính xác và múi giờ; ví dụ `2026-11-20T08:30:00Z`.
- **Thiếu trường và `null`:** hai trường hợp có thể mang ngữ nghĩa khác nhau khi tạo/cập nhật tài nguyên.
- **Khóa trùng:** JSON có object với cùng tên khóa có thể được các thư viện xử lý khác nhau; API nên từ chối hoặc quy định rõ, tránh nhập nhằng.
- **Dữ liệu nhị phân:** nếu nhúng byte bằng Base64, kích thước thô tăng xấp xỉ một phần ba trước khi nén; truyền tệp riêng thường hợp lý hơn.
- **Schema không đồng nghĩa với nghiệp vụ:** schema kiểm tra cấu trúc, nhưng không thể bảo đảm khách hàng còn tín dụng hoặc đơn đã đủ điều kiện xác nhận.

**Nên chọn JSON khi:** client đa dạng, payload nghiệp vụ vừa phải, cần đọc/gỡ lỗi dễ dàng và không có chuẩn tích hợp bắt buộc khác.

## 4. XML: phù hợp khi tài liệu hoặc hệ sinh thái yêu cầu

XML biểu diễn dữ liệu dưới dạng cây phần tử và thuộc tính. Điểm mạnh của XML là hệ sinh thái tiêu chuẩn lâu đời: **namespace**, XSD, các công nghệ xử lý tài liệu, nhiều giao thức/chuẩn theo ngành và khả năng biểu diễn nội dung văn bản xen cấu trúc (mixed content).

Cũng thông tin đơn hàng trên có thể được biểu diễn bằng XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order xmlns="urn:example:orders:v1">
  <id>ord_2048</id>
  <status>confirmed</status>
  <total currency="VND">250000</total>
  <items>
    <item sku="SKU-51" quantity="2"/>
  </items>
  <confirmedAt>2026-11-20T08:30:00Z</confirmedAt>
</order>
```

HTTP response tương ứng có thể dùng `Content-Type: application/xml`. Trong XML, giá trị thuộc tính như `quantity="2"` vẫn là **văn bản ở tầng cú pháp**; XSD hoặc bộ xử lý ứng dụng mới quy định đó là số nguyên dương.

### Những trường hợp XML có lợi thế

- Giao tiếp với hệ thống SOAP/WSDL hoặc đối tác đã có hợp đồng XSD.
- Kết nối theo một tiêu chuẩn ngành mà tài liệu quy định XML.
- Trao đổi tài liệu có phần tử lồng nhau, thứ tự phần tử, thuộc tính và namespace quan trọng.
- Sử dụng công cụ XML/XSLT/XPath khi yêu cầu xử lý văn bản/tài liệu thực sự phù hợp.

### Điều cần chú ý

XML thường có nhiều ký tự đánh dấu hơn JSON và phức tạp hơn khi triển khai; dù vậy, nén có thể giảm đáng kể chênh lệch kích thước. Namespace phải được hiểu bằng **URI namespace**, không dựa vào tiền tố tùy ý. Cấu trúc XML cần được kiểm tra bằng XSD hoặc quy định tương ứng nếu hợp đồng yêu cầu.

**Bảo mật XML:** parser phải được cấu hình an toàn, thường tắt DTD và khả năng tải thực thể bên ngoài (external entities) nếu không cần, để phòng ngừa XXE và mở rộng thực thể quá mức. Đặt giới hạn độ sâu, dung lượng và thời gian xử lý; nếu dùng chữ ký XML, chỉ dùng thư viện và quy trình xác thực phù hợp với chuẩn, tránh tự ghép chuỗi để ký.

**Nên chọn XML khi:** đối tác hoặc chuẩn ngành bắt buộc, hoặc cấu trúc tài liệu, namespace và công cụ XML đem lại lợi ích rõ ràng. Chuyển một hợp đồng XML có sẵn sang JSON không mặc nhiên làm tích hợp tốt hơn.

## 5. Nhị phân: tách thông điệp có cấu trúc khỏi tệp nguyên bản

“Dữ liệu nhị phân” thường được dùng cho **hai nhóm khác nhau**; cần xác định rõ vì thiết kế API cho chúng không giống nhau.

### 5.1. Biểu diễn dữ liệu có cấu trúc ở dạng nhị phân

Các định dạng như **Protocol Buffers (Protobuf), CBOR, Avro** mã hóa những bản ghi có cấu trúc thành chuỗi byte, thay vì văn bản JSON/XML. Chúng phù hợp khi cần kiểm soát schema, thông lượng, kích thước thông điệp hoặc xử lý liên tục.

Ví dụ một hợp đồng Protobuf tương đương với dữ liệu đơn hàng:

```protobuf
syntax = "proto3";

package example.orders.v1;

message Order {
  string id = 1;
  Status status = 2;
  int64 total_amount_vnd = 3;
  repeated Item items = 4;
  string confirmed_at = 5;
}

message Item {
  string sku = 1;
  uint32 quantity = 2;
}

enum Status {
  STATUS_UNSPECIFIED = 0;
  STATUS_CONFIRMED = 1;
}
```

Tệp `.proto` mô tả tên trường, kiểu và **số hiệu trường** để hai bên mã hóa và giải mã nhất quán. Payload gửi đi là byte nhị phân, không phải đoạn mã `.proto` ở trên. JSON và Protobuf có thể biểu diễn thông tin tương tự nhưng quy tắc kiểu, giá trị mặc định và khả năng mở rộng có khác biệt.

Trong hợp đồng Protobuf, việc **tái sử dụng số hiệu trường đã xóa** có thể làm sai ý nghĩa dữ liệu của client cũ; nên giữ số hiệu bị loại bằng `reserved` và thử nghiệm tương thích giữa các phiên bản. Với Protobuf, một số kiểu scalar ở cấu hình thông thường có khác biệt giữa “vắng mặt” và “giá trị mặc định”; cần thiết kế presence rõ ràng khi nghiệp vụ yêu cầu.

**Các lựa chọn hay gặp:**

| Định dạng | Phù hợp khi | Điều cần xác nhận |
|---|---|---|
| **Protobuf** | Thông điệp typed, client nhiều ngôn ngữ, RPC/sự kiện nội bộ | Quy trình quản lý `.proto`, sinh mã, số hiệu trường, quy tắc tiến hóa |
| **CBOR** | Muốn biểu diễn kiểu dữ liệu gần JSON nhưng dưới dạng byte; thiết bị hoặc môi trường hạn chế | Khả năng hỗ trợ type/tag, codec và schema/hợp đồng giữa hai phía |
| **Avro** | Pipeline dữ liệu, event streaming, tích hợp với schema registry | Cách quản lý writer/reader schema và quy tắc tương thích |

Không nên chọn nhị phân **chỉ vì** kỳ vọng giảm kích thước. Cần đánh giá chi phí thư viện, công cụ đọc log, debug, hỗ trợ client và việc kiểm soát schema. Trường hợp thông điệp nhỏ, tần suất thấp và tích hợp với nhiều đối tác, JSON có thể mang lại tổng chi phí thấp hơn.

### 5.2. Tệp byte nguyên bản: ảnh, PDF, video và dữ liệu tải xuống

Một ảnh JPEG hoặc PDF đã là nội dung nhị phân có định dạng riêng; thông thường không cần chuyển nó thành JSON.

Ví dụ lấy ảnh sản phẩm:

```http
GET /v1/products/sku_51/image HTTP/1.1
Accept: image/jpeg
```

```http
HTTP/1.1 200 OK
Content-Type: image/jpeg
Content-Length: 184320

[dữ liệu JPEG dạng byte]
```

`Content-Length` trong ví dụ là kích thước minh họa tính theo byte và chỉ hợp lệ khi biết chính xác độ dài của phần thân trả về. Với tệp lớn, có thể streaming, hỗ trợ `Range`/`206 Partial Content` nếu thiết kế API yêu cầu, hoặc dùng cơ chế truyền tệp phù hợp.

Ví dụ upload có thể dùng `PUT` với body trực tiếp kiểu `image/jpeg`; nếu cần kết hợp file và thông tin metadata trong một request thì `multipart/form-data` là một lựa chọn. Không biến mọi file thành chuỗi Base64 trong JSON nếu không có lý do tích hợp cụ thể.

**Nên chọn nhị phân khi:** nội dung vốn là tệp, hoặc có căn cứ rõ về hiệu năng, thông lượng và schema cho dữ liệu có cấu trúc. Hai trường hợp cần thiết kế và kiểm thử riêng.

## 6. Văn bản: đơn giản nhưng phải kiểm soát quy ước

`text/plain` phù hợp với thông tin thực sự là đoạn văn bản: mô tả, nội dung do con người đọc, một số phản hồi đơn giản trong môi trường đã kiểm soát. Nếu hệ thống cần nhiều trường dữ liệu với ý nghĩa ổn định, tự ghép `key=value` hoặc phân tách bằng dấu `|` thường dễ sinh lỗi escape và mở rộng.

Ví dụ trả một thông điệp văn bản:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8

Hệ thống đã tiếp nhận yêu cầu.
```

### CSV: trường hợp đặc biệt của văn bản dạng bảng

CSV tiện cho xuất/nhập lô danh sách phẳng như sản phẩm, đơn hàng, báo cáo. Một lô đơn hàng có thể có nội dung:

```csv
order_id,status,total_amount_vnd,confirmed_at
ord_2048,confirmed,250000,2026-11-20T08:30:00Z
ord_2049,confirmed,120000,2026-11-20T09:10:00Z
```

Media type thường dùng là `text/csv; charset=utf-8`. Tuy nhiên, CSV **không có hệ thống kiểu dữ liệu nội tại**: chuỗi `250000` có thể là tiền, mã định danh hoặc con số tùy theo hợp đồng. Cần công bố tên và thứ tự cột, header có hay không, dấu phân cách, quy tắc quote, xuống dòng, encoding, null, ngày giờ và phiên bản cấu trúc.

Trong CSV, những giá trị có dấu phẩy, dấu ngoặc kép hoặc xuống dòng phải được quote/escape đúng; **không tự tách dòng bằng `split(",")`**. Khi xuất CSV cho ứng dụng bảng tính, xử lý an toàn những giá trị có thể bị diễn giải thành công thức, chẳng hạn giá trị bắt đầu bằng `=`, `+`, `-` hoặc `@` theo chính sách và phần mềm đích.

### Dữ liệu văn bản theo luồng

- **NDJSON / JSON Lines:** mỗi dòng là một JSON value hoàn chỉnh, tiện cho stream log/sự kiện; phải công bố quy ước kết thúc dòng, xử lý lỗi từng dòng và media type sử dụng (ví dụ `application/x-ndjson` là một quy ước triển khai phổ biến).
- **Server-Sent Events (SSE):** media type `text/event-stream` truyền sự kiện máy chủ → client qua HTTP, với quy tắc riêng về dòng `data:`, `event:` và `id:`. Đây là **giao thức sự kiện dạng văn bản**; payload bên trong `data:` có thể là chuỗi JSON theo hợp đồng.
- **Plain text:** thích hợp để người đọc trực tiếp; nếu dùng cho máy đọc, hợp đồng cú pháp phải được chuẩn hóa thay vì dựa vào suy đoán từ câu chữ.

**Nên chọn văn bản khi:** nội dung vốn là văn bản, hoặc cần trao đổi bảng phẳng, lô dữ liệu đơn giản và đã thống nhất quy ước. Dùng JSON/XML/Protobuf thay cho CSV khi cần mảng hoặc object lồng nhau, typed fields và quan hệ cấu trúc chặt chẽ.

## 7. Cùng một nghiệp vụ, bốn biểu diễn khác nhau

Giả sử các hệ thống tích hợp cần trao đổi sự kiện **đơn hàng đã xác nhận** với bốn trường: `orderId`, `status`, `totalAmountVnd` và `confirmedAt`. Ý nghĩa nghiệp vụ không đổi; hợp đồng biểu diễn mới thay đổi.

**JSON — thích hợp cho API đối tác cần dễ đọc:**

```json
{
  "orderId": "ord_2048",
  "status": "confirmed",
  "totalAmountVnd": 250000,
  "confirmedAt": "2026-11-20T08:30:00Z"
}
```

**XML — thích hợp khi đối tác yêu cầu schema XML:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<orderConfirmed xmlns="urn:example:orders:events:v1">
  <orderId>ord_2048</orderId>
  <status>confirmed</status>
  <totalAmountVnd>250000</totalAmountVnd>
  <confirmedAt>2026-11-20T08:30:00Z</confirmedAt>
</orderConfirmed>
```

**Protobuf — hợp đồng typed cho sự kiện nhị phân:**

```protobuf
syntax = "proto3";

package example.orders.events.v1;

message OrderConfirmed {
  string order_id = 1;
  string status = 2;
  int64 total_amount_vnd = 3;
  string confirmed_at = 4;
}
```

Payload thực tế phải được tạo bằng encoder Protobuf phù hợp. Các định nghĩa trường trên là **schema**, chưa phải dữ liệu nhị phân gửi qua mạng.

**CSV — thích hợp cho xuất danh sách nhiều sự kiện phẳng theo lô:**

```csv
order_id,status,total_amount_vnd,confirmed_at
ord_2048,confirmed,250000,2026-11-20T08:30:00Z
```

Cả bốn cách đều cần thống nhất rằng số `250000` là **250.000 VND**, `confirmed` là giá trị hợp lệ của trạng thái đơn, `confirmedAt` là mốc thời gian UTC. Không có định dạng nào tự giải quyết ngữ nghĩa đó.

### Nhận diện những điều không thể chuyển đổi tùy tiện

Một số đối tượng XML có mixed content, namespace, attribute và thứ tự phần tử mang ý nghĩa riêng; chuyển máy móc sang JSON có thể làm mất thông tin. Ngược lại, một schema Protobuf có thể chứa kiểu, presence hoặc giá trị mặc định khác JSON. CSV không biểu diễn tự nhiên các dòng hàng lồng bên trong từng đơn. Khi phải chuyển định dạng, cần **quy tắc ánh xạ tường minh** và kiểm thử round-trip với dữ liệu đại diện.

## 8. Công bố và thương lượng định dạng qua HTTP

HTTP dùng các header để mô tả **body đang gửi** và **body mong muốn nhận**.

| Thành phần | Ai gửi? | Mục đích |
|---|---|---|
| `Content-Type` | Bên đang gửi body | Cho biết media type của body hiện tại |
| `Accept` | Client | Cho biết những media type client chấp nhận ở response |
| `Accept-Encoding` | Client | Cho biết dạng mã hóa nội dung/nén client hỗ trợ, chẳng hạn `gzip` |
| `Content-Encoding` | Bên gửi body đã mã hóa | Cho biết cách mã hóa/nén đã áp dụng cho body |
| `Vary` | Server response | Giúp cache nhận biết header request ảnh hưởng cách chọn representation |

Ví dụ client chấp nhận JSON, nhưng cũng đọc được XML với mức ưu tiên thấp hơn:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json, application/xml;q=0.5
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
```

Server có thể chọn JSON nếu hỗ trợ. Nếu client **chỉ** chấp nhận `application/xml` mà endpoint chỉ trả JSON, server có thể dùng `406 Not Acceptable` để báo không có biểu diễn phù hợp. Khi client gửi payload với `Content-Type` mà server không hỗ trợ, `415 Unsupported Media Type` là lựa chọn thích hợp.

Ví dụ tạo đơn gửi JSON:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{"items":[{"sku":"SKU-51","quantity":2}]}
```

Định dạng phản hồi và yêu cầu **có thể khác nhau**, tùy hợp đồng: một endpoint có thể nhận `multipart/form-data` rồi trả JSON mô tả tệp đã lưu. Không cần bắt cả hai chiều dùng cùng format.

**Phân biệt nén với định dạng:** `Content-Type: application/json` cùng `Content-Encoding: gzip` vẫn là JSON sau khi giải nén; `gzip` không biến JSON thành một schema nhị phân mới. Mọi bên liên quan cần cấu hình nén, giới hạn dung lượng sau giải nén và điều kiện cache phù hợp.

Nếu API chỉ hỗ trợ JSON thì công bố rõ điều đó thường đơn giản và đáng tin cậy hơn việc quảng cáo nhiều định dạng nhưng kết quả ánh xạ không nhất quán.

## 9. Schema và quy tắc tương thích là hợp đồng dài hạn

Định dạng chỉ là cú pháp của thông điệp. Hợp đồng cần mô tả **cấu trúc và ý nghĩa dữ liệu**. Tùy định dạng, công cụ phù hợp khác nhau:

| Định dạng | Công cụ/hợp đồng thường gặp | Thay đổi cần kiểm soát |
|---|---|---|
| JSON | JSON Schema, OpenAPI | Đổi tên/kiểu trường; thêm trường bắt buộc; thay enum, đơn vị, nullability |
| XML | XSD, WSDL hoặc tiêu chuẩn XML ngành | Namespace, thứ tự/kiểu phần tử, ràng buộc thuộc tính |
| Protobuf | `.proto` và công cụ kiểm tra compatibility | Thay số hiệu trường, wire type, quy tắc presence, enum |
| Avro | Avro schema, schema registry | Khả năng đọc giữa writer schema và reader schema |
| CSV | Data dictionary, versioning cho cột | Đổi tên/thứ tự cột, dấu phân cách, kiểu và biểu diễn null |
| Văn bản chuyên biệt | Ngữ pháp và quy tắc escape | Cách phân tách, encoding, ký tự điều khiển |

Chẳng hạn, đổi `totalAmountVnd` thành `amount` mà không có giai đoạn chuyển tiếp có thể làm hỏng ứng dụng đang đọc JSON. Giữ nguyên tên trường nhưng đổi từ VND sang đơn vị nghìn VND có thể **nguy hiểm hơn**, vì payload vẫn parse thành công nhưng mang ý nghĩa sai.

Các nguyên tắc hữu ích:

1. **Tách request và response schema:** trường do server quản lý không nên là đầu vào mà client tự gán.
2. **Phân biệt optional, required và null:** quy định khi vắng mặt, gửi `null` hoặc gửi giá trị mặc định thì có khác nhau không.
3. **Định nghĩa enum và quy tắc phát triển:** client cũ xử lý thế nào khi xuất hiện giá trị trạng thái mới?
4. **Quản lý phiên bản hợp đồng:** đổi lớn cần có phương án chuyển đổi, thời gian tồn tại song song và thông báo cho consumer; phiên bản trên URL chỉ là một kỹ thuật, không thay thế kiểm thử.
5. **Kiểm tra thực tế từ phía consumer:** test dữ liệu cũ/mới, parser khác nhau, ký tự Unicode, dữ liệu rỗng, trường không biết, số lớn, thời gian lệch múi giờ, dữ liệu lồng sâu.

## 10. Chọn định dạng theo nhu cầu tích hợp

Có thể theo thứ tự quyết định sau:

```mermaid
flowchart TD
  A["Dữ liệu cần trao đổi là gì?"] --> B{"Tệp byte nguyên bản?"}
  B -->|Có| C["Dùng media type của tệp<br/>image/jpeg, application/pdf..."]
  B -->|Không| D{"Tài liệu/đối tác yêu cầu XML?"}
  D -->|Có| E["XML + schema/chuẩn ngành"]
  D -->|Không| F{"Chủ yếu là bảng phẳng<br/>theo lô?"}
  F -->|Có| G["CSV nếu quy ước được chốt"]
  F -->|Không| H{"Ràng buộc thông lượng/kích thước<br/>và hệ sinh thái có schema?"}
  H -->|Có| I["Đánh giá Protobuf / CBOR / Avro<br/>bằng benchmark và tooling"]
  H -->|Không| J["JSON + OpenAPI/JSON Schema"]
```

Sơ đồ là **điểm bắt đầu cho đánh giá**, không phải quy tắc tuyệt đối. Thứ tự ưu tiên thay đổi khi hợp đồng đối tác, môi trường thiết bị hoặc quy định ngành đã quyết định sẵn định dạng.

### Tình huống áp dụng

| Bối cảnh | Lựa chọn khởi đầu | Vì sao và điều kiện |
|---|---|---|
| API cho ứng dụng web/mobile và đối tác mới | **JSON** | SDK rộng, dễ debug; cần OpenAPI, auth và chuẩn lỗi rõ |
| Tích hợp với hệ thống SOAP hoặc định dạng hóa đơn XML theo chuẩn bắt buộc | **XML** | Giữ tương thích với XSD, namespace và quy trình đối tác |
| Hàng triệu sự kiện giữa dịch vụ đã có schema registry và thư viện phù hợp | **Protobuf/Avro/CBOR**, tùy hệ sinh thái | Đo throughput, chi phí codec, dung lượng và tính tương thích |
| Xuất danh sách giao dịch hàng ngày cho hệ thống phân tích | **CSV** nếu dữ liệu phẳng, hoặc định dạng chuyên dụng nếu hệ sinh thái yêu cầu | Thống nhất cột, encoding, null, trường chứa dấu phân cách |
| Upload và tải ảnh chứng từ hoặc PDF | **Nhị phân nguyên bản** | Giữ media type, giới hạn kích thước, xác thực và streaming |
| Thông báo liên tục qua trình duyệt theo một chiều | **SSE (`text/event-stream`)** nếu phù hợp | Quy định dữ liệu event, xử lý kết nối lại và ID sự kiện |

### Khi cần đo hiệu năng, đo những gì?

Dùng cùng một bộ payload đại diện để so sánh **số byte trước/sau nén**, độ trễ end-to-end (p50/p95), CPU và bộ nhớ serialize/deserialize, tốc độ qua mạng mục tiêu, hiệu năng stream và tỷ lệ lỗi tương thích giữa client. Dữ liệu thử nên gồm object nhỏ, mảng lớn, trường tùy chọn, chuỗi Unicode và số có độ chính xác cao.

Đánh giá cả chi phí vận hành: khả năng soi payload khi phát hiện lỗi, tìm kiếm log, tracing, khả năng cập nhật SDK và công sức xử lý phiên bản. Một định dạng nhỏ hơn vài phần trăm nhưng tăng mạnh thời gian tích hợp có thể không có lợi cho API có lưu lượng thấp.

## 11. Bảo mật và độ tin cậy áp dụng cho mọi định dạng

Dù chọn kiểu nào, **đầu vào từ mạng là dữ liệu không đáng tin cậy**. Cần các giới hạn chung và cơ chế xử lý phù hợp:

- **Giới hạn kích thước, độ sâu và tài nguyên parser:** chống payload bất thường, nén giải ra quá lớn, mảng khổng lồ, tài liệu XML bị mở rộng thực thể.
- **Kiểm tra nội dung thực tế:** không chỉ tin phần mở rộng tệp hoặc `Content-Type` do client khai báo; xác định định dạng tệp nếu rủi ro của ứng dụng đòi hỏi.
- **Xác thực, phân quyền, TLS:** không có định dạng nào thay thế việc kiểm tra quyền và bảo vệ dữ liệu trên đường truyền.
- **Lọc dữ liệu nhạy cảm:** JSON dễ đọc không có nghĩa được ghi nguyên body vào log; nhị phân cũng có thể chứa PII và bí mật.
- **Mã hóa và chữ ký:** nếu cần ký payload, phải định nghĩa dạng byte/canonicalization và thứ tự xử lý để các bên xác minh giống nhau; không ký chuỗi JSON/XML được tái định dạng tùy ý.
- **Xử lý lỗi có hợp đồng:** phân biệt lỗi cú pháp/kiểu dữ liệu với vi phạm nghiệp vụ; trả HTTP status, mã lỗi ổn định và representation lỗi có schema. JSON có thể dùng `application/problem+json` nếu chọn chuẩn Problem Details.
- **Tương thích và quan sát:** ghi nhận schema/version, correlation ID và chỉ số parse/validation failure; tránh để hệ thống thất bại âm thầm khi nhận trường chưa biết.

Độ tin cậy phụ thuộc cả vào thiết kế **retry, idempotency, timeout, phân trang/streaming và kiểm soát xung đột**, không phải chỉ vào số byte hay định dạng payload. Ví dụ, chọn Protobuf không tự ngăn client tạo trùng đơn nếu retry một lệnh `POST` thiếu khóa idempotency.

## 12. Bài tập quyết định định dạng

Hãy chọn một định dạng khởi đầu và giải thích lý do cho từng tình huống:

1. Một ứng dụng quản lý kho cung cấp API tra cứu tồn kho cho website và ứng dụng mobile.
2. Doanh nghiệp gửi hóa đơn đến đối tác theo hợp đồng XSD, không được thay cấu trúc.
3. Nền tảng thu nhận dữ liệu cảm biến tần suất cao giữa các dịch vụ nội bộ, đã có hệ thống quản lý schema.
4. Hệ thống cần xuất hai triệu dòng báo cáo doanh số phẳng cho một công cụ ETL chỉ nhận CSV.
5. Ứng dụng cho phép người dùng tải lên ảnh chứng từ 15 MB.
6. Một nhóm đề xuất đổi API đơn hàng từ JSON sang Protobuf để “chắc chắn nhanh hơn”, nhưng chưa có số đo.

**Gợi ý đáp án:**

1. **JSON** với OpenAPI/JSON Schema vì nhiều loại client và payload nghiệp vụ thông thường; vẫn cần phân trang, auth và định dạng lỗi rõ.
2. **XML** đúng XSD và namespace đã thống nhất để bảo đảm khả năng tích hợp.
3. **Đánh giá định dạng nhị phân có schema** như Protobuf/Avro, benchmark với dữ liệu thực tế và kiểm tra quy tắc tương thích.
4. **CSV** với hợp đồng tên/thứ tự cột, encoding, null, quoting và cơ chế truyền file theo lô/stream.
5. **Byte ảnh nguyên bản** qua media type thích hợp hoặc multipart upload, xác thực loại tệp, giới hạn và kiểm soát lưu trữ; tránh Base64 trong JSON nếu không cần.
6. **Chưa đủ cơ sở để đổi:** đo kích thước sau nén, parse CPU, độ trễ p95 và chi phí triển khai trước khi quyết định. Có thể JSON đáp ứng đầy đủ yêu cầu.

Khi lựa chọn định dạng trao đổi dữ liệu, hãy bắt đầu từ **đặc điểm dữ liệu, khả năng của các bên tích hợp và ràng buộc hợp đồng**, rồi đánh giá schema, tính tương thích, bảo mật và hiệu năng bằng những yêu cầu có thể kiểm chứng. Định dạng là một phần của hợp đồng API lâu dài: lựa chọn đúng giúp hai hệ thống tiến hóa độc lập mà vẫn hiểu cùng một ý nghĩa dữ liệu.
