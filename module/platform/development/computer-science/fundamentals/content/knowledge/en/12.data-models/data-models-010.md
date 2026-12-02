# Tuần tự hóa, lược đồ và thay đổi định dạng dữ liệu theo thời gian

Một dịch vụ đặt hàng lưu đơn hàng dưới dạng đối tượng trong bộ nhớ. Khi cần ghi xuống tệp, gửi qua HTTP hoặc phát sự kiện vào hàng đợi, đối tượng ấy phải biến thành một **biểu diễn có thể lưu và truyền**. Vài tháng sau, nhóm phát triển thêm thông tin kênh bán hàng. Dịch vụ mới đã hiểu trường dữ liệu đó, nhưng ứng dụng cũ vẫn đang chạy, một số thông điệp cũ còn nằm trong hàng đợi và dữ liệu lịch sử phải được đọc lại. Làm thế nào để tất cả tiếp tục hoạt động?

Câu trả lời liên quan đến ba khái niệm khác nhau nhưng gắn bó chặt chẽ: **tuần tự hóa** (*serialization*), **lược đồ dữ liệu** (*schema*) và **tiến hóa lược đồ** (*schema evolution*). Tuần tự hóa chuyển dữ liệu có cấu trúc thành chuỗi byte hoặc văn bản; lược đồ định nghĩa dữ liệu nào được chấp nhận và cách hiểu chúng; tiến hóa lược đồ giúp thay đổi cấu trúc theo thời gian mà không làm hỏng các bên đang dùng dữ liệu.

Đây là một bài học thuộc chương **Mô hình dữ liệu** trong nền tảng khoa học máy tính. Nó kết nối **biểu diễn thông tin**, logic kiểm tra điều kiện, thuật toán xử lý, cấu trúc dữ liệu và độ phức tạp với cách dữ liệu vận hành qua hệ điều hành, mạng, cơ sở dữ liệu và hệ thống thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **đối tượng trong bộ nhớ**, **giá trị dữ liệu**, **biểu diễn trên đường truyền** và **ý nghĩa nghiệp vụ**.
2. Giải thích các bước **serialize → encode → lưu/truyền → decode → deserialize → validate** và giới hạn của từng bước.
3. Đọc một lược đồ JSON Schema, hiểu trường bắt buộc/tùy chọn, kiểu dữ liệu, ràng buộc và quy tắc xử lý trường lạ.
4. Phân biệt **tương thích ngược**, **tương thích xuôi** và **tương thích hai chiều** khi producer/consumer khác phiên bản.
5. Đánh giá tác động của việc **thêm, bỏ, đổi tên, đổi kiểu** trường dữ liệu và thay đổi ý nghĩa của trường.
6. Thiết kế thay đổi an toàn theo quy trình **mở rộng → chuyển đổi → thu hẹp**, kết hợp kiểm thử hợp đồng và kế hoạch triển khai.
7. Nhận diện rủi ro khi dùng JSON, CSV, Protocol Buffers, Avro, cơ sở dữ liệu và hàng đợi sự kiện.
8. Viết ví dụ Python đọc/ghi JSON có kiểm tra dữ liệu, xử lý trường tùy chọn và phân biệt lỗi biểu diễn với lỗi nghiệp vụ.

## 1. Dữ liệu trong bộ nhớ không giống dữ liệu đã được gửi

Trong một chương trình, đơn hàng có thể được biểu diễn bằng đối tượng chứa mã đơn, số tiền, loại tiền và thời điểm phát sinh:

~~~python
order = {
    "order_id": "DH-101",
    "amount_minor": 125_000,
    "currency": "VND",
    "occurred_at": "2026-11-29T08:30:00Z",
}
~~~

Giá trị `order` là một **cấu trúc dữ liệu của chương trình Python**. Cấu trúc ấy có các tham chiếu, đối tượng chuỗi và số nguyên theo cách runtime Python quản lý. Một chương trình Java hoặc một trình xử lý tệp không thể tự hiểu toàn bộ biểu diễn bộ nhớ nội bộ này.

Muốn trao đổi dữ liệu, ta cần chọn một **định dạng chung**: JSON, CSV, Protocol Buffers, Avro hoặc định dạng khác. Chẳng hạn, sau khi chuyển sang JSON, nội dung biểu diễn có thể là:

~~~json
{
  "order_id": "DH-101",
  "amount_minor": 125000,
  "currency": "VND",
  "occurred_at": "2026-11-29T08:30:00Z"
}
~~~

Mỗi trường mang ý nghĩa cụ thể:

| Trường | Kiểu dữ liệu trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| `order_id` | Chuỗi | Định danh ổn định của đơn hàng |
| `amount_minor` | Số nguyên | Số tiền theo **đơn vị nhỏ nhất được quy ước**; với VND trong ví dụ là 1 VND |
| `currency` | Chuỗi | Mã đơn vị tiền tệ; ở đây chỉ chấp nhận `VND` |
| `occurred_at` | Chuỗi thời gian | Thời điểm sự kiện xảy ra, có múi giờ rõ ràng |

**Điều quan trọng:** JSON lưu con số `125000`, nhưng **không tự biết** đó là 125.000 VND, 125.000 xu hay số lượng sản phẩm. Ý nghĩa đến từ **hợp đồng dữ liệu** và lược đồ, không chỉ đến từ dấu ngoặc và kiểu số.

## 2. Tuần tự hóa và giải tuần tự hóa diễn ra thế nào?

**Tuần tự hóa** (*serialization*) là quá trình chuyển một giá trị/cấu trúc dữ liệu thành biểu diễn có thể ghi hoặc truyền. **Giải tuần tự hóa** (*deserialization*) tạo lại cấu trúc dữ liệu từ biểu diễn ấy.

Trong hệ thống thực tế, còn có các bước khác:

~~~mermaid
flowchart LR
    A["Giá trị trong bộ nhớ"] --> B["Tuần tự hóa theo định dạng"]
    B --> C["Mã hóa thành byte"]
    C --> D["Tệp / mạng / hàng đợi"]
    D --> E["Giải mã byte"]
    E --> F["Phân tích và giải tuần tự hóa"]
    F --> G["Kiểm tra lược đồ và nghiệp vụ"]
    G --> H["Đối tượng dùng trong chương trình"]
~~~

Ví dụ với JSON:

~~~python
import json

order = {"order_id": "DH-101", "amount_minor": 125_000}

json_text = json.dumps(order, ensure_ascii=False)
payload_bytes = json_text.encode("utf-8")

received_text = payload_bytes.decode("utf-8")
received_value = json.loads(received_text)

assert received_value == order
~~~

Phân biệt:

- `json.dumps`: tạo **chuỗi JSON** từ giá trị Python.
- `.encode("utf-8")`: mã hóa chuỗi ký tự thành **byte**.
- `.decode("utf-8")`: chuyển byte trở lại chuỗi ký tự.
- `json.loads`: phân tích văn bản JSON thành giá trị Python.

Đối với JSON trao đổi giữa các hệ thống mở, **UTF-8** là cách mã hóa cần dùng theo tiêu chuẩn hiện hành. Việc giải mã byte sai bảng mã có thể gây lỗi hoặc làm hỏng ký tự tiếng Việt.

### 2.1. Phân tích cú pháp không đồng nghĩa dữ liệu hợp lệ

Xét:

~~~json
{"order_id": "DH-101", "amount_minor": -500, "currency": "VND"}
~~~

Đây là **JSON hợp lệ về cú pháp**. Nhưng nếu quy tắc của ứng dụng yêu cầu số tiền không âm và có thời điểm phát sinh, bản ghi **không hợp lệ theo lược đồ/nghiệp vụ**.

Tương tự:

~~~json
{"order_id": 101, "amount_minor": "125000", "currency": "VND"}
~~~

Trình phân tích JSON vẫn đọc được, nhưng kiểu của `order_id` và `amount_minor` không đúng hợp đồng ví dụ. **Deserialize thành công không có nghĩa có thể tin dữ liệu.**

### 2.2. “Round-trip” không nhất thiết cho ra cùng chuỗi byte

Hai chuỗi JSON sau có thể biểu diễn **cùng một giá trị đối tượng**:

~~~json
{"a":1,"b":2}
~~~

~~~json
{
  "b": 2,
  "a": 1
}
~~~

Thứ tự khóa và khoảng trắng khác nhau nhưng ý nghĩa của đối tượng theo mô hình JSON thông thường vẫn tương đương. Do đó:

- **Round-trip ngữ nghĩa**: đọc rồi ghi lại vẫn giữ những giá trị/ý nghĩa cần thiết.
- **Round-trip byte**: đầu ra có chính xác cùng các byte như đầu vào hay không.

Hai yêu cầu này **khác nhau**. Nếu cần chữ ký số, băm nội dung hoặc cache key ổn định, phải xác định **quy tắc chuẩn hóa/canonicalization** phù hợp, không chỉ gọi một bộ tuần tự hóa bất kỳ.

## 3. Lược đồ dữ liệu là gì?

**Lược đồ** (*schema*) là mô tả có cấu trúc về dữ liệu được phép xuất hiện, các kiểu và ràng buộc. Một lược đồ có thể được viết thành tài liệu, kiểu lập trình, JSON Schema, mô tả Protobuf, Avro schema hoặc cấu trúc bảng của cơ sở dữ liệu.

Lược đồ của sự kiện `OrderCreated` cần làm rõ:

1. **Tên và ý nghĩa** của từng trường.
2. Trường nào **bắt buộc**; trường nào **tùy chọn**.
3. Kiểu và miền giá trị: số nguyên, số thực, chuỗi, enum, mảng, đối tượng.
4. Quy tắc với **trường không có**, **giá trị null** và **giá trị mặc định**.
5. Có chấp nhận **trường chưa biết** không.
6. Những ràng buộc nghiệp vụ: tiền không âm, mã định danh không rỗng, thời gian có múi giờ.
7. Phiên bản và **chính sách thay đổi** để producer/consumer phối hợp.

### 3.1. Schema khác dữ liệu cụ thể

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Schema | `amount_minor` là số nguyên ≥ 0 | Quy tắc áp dụng cho nhiều bản ghi |
| Record | `"amount_minor": 125000` | Một dữ liệu cụ thể |
| Định dạng | JSON/Protobuf/Avro | Cách đóng gói và diễn giải dữ liệu |
| Hợp đồng ngữ nghĩa | “125000 là 125.000 VND, không phải số xu” | Ý nghĩa nghiệp vụ |
| Phiên bản schema | v1, v2, v3 | Cách theo dõi thay đổi qua thời gian |

**Đúng kiểu chưa chắc đúng nghĩa.** Một trường `amount_minor` chuyển từ đơn vị VND sang đơn vị đồng xu nhưng vẫn giữ kiểu số nguyên là **thay đổi ngữ nghĩa** có thể làm sai báo cáo, dù bộ kiểm tra schema vẫn cho qua.

## 4. Ví dụ hợp đồng JSON Schema

Giả sử phiên bản đầu của sự kiện `OrderCreated` chỉ có bốn trường cơ bản. Lược đồ JSON Schema minh họa theo bản nháp **2020-12**:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderCreatedPayloadV1",
  "type": "object",
  "properties": {
    "order_id": {
      "type": "string",
      "minLength": 1
    },
    "amount_minor": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["VND"]
    },
    "occurred_at": {
      "type": "string",
      "format": "date-time"
    }
  },
  "required": [
    "order_id",
    "amount_minor",
    "currency",
    "occurred_at"
  ],
  "additionalProperties": true
}
~~~

Ý nghĩa:

- `type: object`: giá trị gốc phải là đối tượng JSON.
- `properties`: mô tả các trường đã biết.
- `required`: danh sách trường bắt buộc **phải xuất hiện**.
- `minimum: 0`: giới hạn số tiền không âm.
- `enum: ["VND"]`: ví dụ hiện chỉ cho phép một đơn vị tiền.
- `additionalProperties: true`: chấp nhận trường khác chưa khai báo; đây là lựa chọn **có chủ đích** để hỗ trợ một số thay đổi tương thích.

### 4.1. Kiểm tra `format` có thể phụ thuộc công cụ

Trong hệ sinh thái JSON Schema hiện đại, `format: "date-time"` có thể được xử lý như **thông tin chú thích** hoặc **ràng buộc được thực thi**, tùy bộ xác thực, cấu hình và vocabulary được hỗ trợ. Vì vậy **không được mặc định** mọi thư viện sẽ từ chối thời gian sai định dạng chỉ vì có `format`.

Ứng dụng cần **xác minh cơ chế bật kiểm tra format** và có thể kiểm tra thời điểm bằng bộ phân tích ngày giờ phù hợp. Bản thân schema cũng chưa tự bảo đảm rằng thời điểm đó thực sự là thời điểm sự kiện được tạo, chỉ giúp kiểm tra cấu trúc.

### 4.2. `additionalProperties` và mức độ nghiêm ngặt

Nếu đặt `additionalProperties: false`, bộ xác thực theo lược đồ trên sẽ từ chối mọi trường không có trong `properties`. Điều này có ích khi cần bắt lỗi gõ sai tên trường hoặc không chấp nhận mở rộng bất ngờ.

Nhưng nó cũng khiến một consumer cũ có thể **từ chối bản ghi mới** chỉ vì producer thêm một trường tùy chọn mà consumer cũ vốn không dùng. Không có lựa chọn “đúng trong mọi trường hợp”: phải cân bằng **kiểm soát dữ liệu** và **chiến lược tiến hóa**.

## 5. Thay đổi đầu tiên: thêm trường tùy chọn

Sau một thời gian, ứng dụng muốn lưu ghi chú giao hàng. Bản ghi **v1**:

~~~json
{
  "order_id": "DH-101",
  "amount_minor": 125000,
  "currency": "VND",
  "occurred_at": "2026-11-29T08:30:00Z"
}
~~~

Bản ghi **v2** thêm `customer_note`:

~~~json
{
  "order_id": "DH-101",
  "amount_minor": 125000,
  "currency": "VND",
  "occurred_at": "2026-11-29T08:30:00Z",
  "customer_note": "Giao trong giờ hành chính"
}
~~~

Phần cần bổ sung vào `properties` của lược đồ v2 có thể là:

~~~json
{
  "customer_note": {
    "type": "string",
    "maxLength": 500,
    "description": "Ghi chú giao hàng, có thể không xuất hiện"
  }
}
~~~

Đoạn trên là **mảnh lược đồ để ghép vào `properties`**, không phải một JSON Schema hoàn chỉnh. Trường `customer_note` **không** được thêm vào `required`, nên bản ghi v1 thiếu trường này vẫn phù hợp với lược đồ v2 nếu các trường còn lại hợp lệ.

### 5.1. Vì sao “tùy chọn” quan trọng?

Giả sử trong cơ sở dữ liệu và hàng đợi đang có hàng triệu sự kiện cũ, vốn không chứa `customer_note`. Nếu v2 bắt buộc phải có trường mới, consumer v2 có thể không đọc được các bản ghi lịch sử. Với trường tùy chọn và cách diễn giải vắng mặt rõ ràng, consumer v2 có thể tiếp tục đọc bản ghi cũ.

**Lưu ý:** việc thêm trường tùy chọn chỉ “thường tương thích” khi **cả lược đồ lẫn consumer** cho phép cách thay đổi đó. Consumer cũ có thể bị lỗi nếu nó từ chối trường lạ hoặc giả định đối tượng luôn có đúng bốn khóa.

### 5.2. Vì sao v1 không nhất thiết hiểu v2?

Một chương trình cũ có thể:

- **Bỏ qua** `customer_note` và tiếp tục dùng bốn trường đã biết.
- **Giữ nguyên trường lạ** để chuyển tiếp sang dịch vụ khác.
- **Từ chối** bản ghi có trường lạ, nếu đặt quy tắc nghiêm ngặt.
- **Làm mất trường mới** khi đọc rồi ghi lại với chỉ bốn trường v1.

Do đó không thể suy ra tính tương thích chỉ bằng câu “JSON cho phép thêm khóa”; phải xét **hành vi đọc/ghi của consumer thực tế**.

## 6. Tương thích ngược, tương thích xuôi và tương thích hai chiều

Các thuật ngữ thường dùng:

- **Tương thích ngược (*backward compatibility*)**: **reader mới đọc được dữ liệu do writer cũ tạo**.
- **Tương thích xuôi (*forward compatibility*)**: **reader cũ đọc được dữ liệu do writer mới tạo**.
- **Tương thích hai chiều (*full compatibility*)**: cả hai hướng trên đều được bảo đảm trong phạm vi phiên bản/chính sách đã xác định.

Trong các hệ thống đăng ký lược đồ, cách gọi được định nghĩa theo **writer schema** và **reader schema** cụ thể. Một số hệ thống còn phân biệt kiểm tra **chỉ phiên bản liền trước** với **mọi phiên bản trước đó** (*transitive*). Vì vậy khi đọc từ “backward” trong tài liệu một công cụ, hãy kiểm tra chính xác **hướng đọc** và **phạm vi phiên bản**.

### 6.1. Ma trận đọc/ghi cho ví dụ v1/v2

Giả sử tất cả consumer đều hiểu bốn trường cơ bản. Consumer v2 **chấp nhận thiếu ghi chú**; consumer v1 **bỏ qua trường chưa biết**.

| Reader | Dữ liệu writer v1 | Dữ liệu writer v2 |
| --- | --- | --- |
| Reader v1, bỏ qua trường lạ | Đọc được | Đọc được, bỏ qua `customer_note` |
| Reader v2, `customer_note` tùy chọn | Đọc được, không có ghi chú | Đọc được, có ghi chú |

Trong những **giả định này**, việc thêm trường tùy chọn đạt tính tương thích theo cả hai hướng.

Nếu thay reader v1 bằng bộ xác thực **từ chối trường lạ**, ô “reader v1 đọc writer v2” trở thành **không tương thích**. Nếu reader v2 bắt buộc `customer_note`, ô “reader v2 đọc writer v1” cũng trở thành **không tương thích**.

### 6.2. Không có tương thích “trừu tượng” độc lập với reader

Đánh giá chính xác cần đủ bốn thông tin:

1. **Writer cũ** thực sự tạo những trường, kiểu và giá trị nào?
2. **Writer mới** sẽ tạo những trường, kiểu và giá trị nào?
3. **Reader cũ** xử lý trường lạ, trường thiếu và kiểu sai ra sao?
4. **Reader mới** có thể đọc lịch sử và áp dụng giá trị mặc định đúng nghĩa hay không?

Nhiều sự cố “sai định dạng” thực ra là do **giả định ngầm** giữa producer và consumer chứ không phải lỗi trình phân tích JSON.

## 7. Những kiểu thay đổi schema và mức rủi ro

| Thay đổi | Mức rủi ro điển hình | Điều kiện để an toàn |
| --- | --- | --- |
| Thêm trường tùy chọn | Thường thấp | Reader cũ chịu được trường lạ; reader mới chịu được trường thiếu |
| Thêm trường bắt buộc | Cao | Dữ liệu lịch sử có giá trị/bước chuyển đổi hợp lệ; rollout phối hợp |
| Xóa trường | Có thể cao | Không reader nào còn phụ thuộc; mọi producer ngừng gửi; có kế hoạch dữ liệu cũ |
| Đổi tên trường | Cao | Duy trì alias hoặc cả tên cũ/mới trong giai đoạn chuyển tiếp |
| Đổi kiểu `integer` thành `string` | Cao | Hai bên thống nhất chuyển đổi có kiểm soát; không giả định tự ép kiểu |
| Đổi đơn vị `VND` thành `cent` nhưng giữ tên trường | Rất cao | Bắt buộc thay hợp đồng ngữ nghĩa/đơn vị và chuyển đổi dữ liệu |
| Mở rộng enum | Có thể gây lỗi | Reader cũ xử lý được giá trị chưa biết, hoặc bị chặn phát hành |
| Đổi kiểu thời gian/múi giờ | Cao | Chuẩn hóa theo cùng quy ước thời gian |
| Đổi `null` thành không có trường | Tùy trường hợp | Consumer phân biệt rõ vắng mặt và giá trị null |
| Thay nghĩa của một giá trị mặc định | Cao | Các bản ghi cũ được diễn giải đúng theo thời điểm/phạm vi |

Bảng là **hướng dẫn đánh giá**, không phải luật tự động của mọi định dạng. Ví dụ Protocol Buffers và Avro có những quy tắc tương thích riêng dựa trên **số hiệu trường**, **kiểu wire**, **writer/reader schema** hoặc **default**.

### 7.1. Đổi tên chưa chắc chỉ là “thay chuỗi”

Ví dụ thay:

~~~json
{"order_id": "DH-101"}
~~~

thành:

~~~json
{"id": "DH-101"}
~~~

Consumer cũ đọc `order_id` sẽ không nhận ra `id`; consumer mới chỉ đọc `id` lại không hiểu dữ liệu lịch sử. Thường cần giai đoạn cùng hỗ trợ cả `order_id` và `id`, hoặc một bộ chuyển đổi phiên bản ở ranh giới hệ thống.

### 7.2. Thay kiểu có thể làm mất độ chính xác

Thay số tiền nguyên thành số thực để “dễ tính” có thể tạo sai số dấu chấm động. Với tiền, nên có mô hình đơn vị rõ, dùng số nguyên theo đơn vị nhỏ nhất hoặc kiểu số thập phân cố định có quy tắc làm tròn.

Chuyển số lớn qua JSON và một runtime chỉ dùng số IEEE-754 double cũng có thể làm mất chính xác đối với số nguyên vượt **\(2^{53}-1\)** khi biểu diễn theo kiểu `Number` của JavaScript. Cần thống nhất biểu diễn số lớn, ví dụ chuỗi thập phân kèm quy tắc kiểm tra hoặc kiểu số nguyên của giao thức nhị phân.

## 8. Trường không có, `null` và giá trị mặc định

Ba trường hợp sau **không giống nhau**:

~~~json
{"order_id": "DH-101"}
~~~

~~~json
{"order_id": "DH-101", "customer_note": null}
~~~

~~~json
{"order_id": "DH-101", "customer_note": ""}
~~~

Ý nghĩa có thể là:

- **Không có trường**: producer không gửi; có thể do phiên bản cũ hoặc người dùng chưa nhập.
- **`null`**: producer chủ động nói “không có giá trị” theo hợp đồng.
- **Chuỗi rỗng**: có trường với giá trị là một chuỗi độ dài 0.

Trong JSON Schema, trường không thuộc `required` là **có thể vắng mặt**, nhưng nếu trường ấy xuất hiện với `null` và schema khai báo `type: "string"`, dữ liệu **không hợp lệ**. Muốn chấp nhận `null`, có thể khai báo:

~~~json
{"type": ["string", "null"]}
~~~

### 8.1. `default` không phải lời hứa tự điền dữ liệu

JSON Schema cho phép chú thích `default`, ví dụ:

~~~json
{
  "customer_note": {
    "type": "string",
    "default": ""
  }
}
~~~

Nhưng theo ngữ nghĩa chuẩn của JSON Schema, `default` là **metadata/chú thích**. Bộ xác thực **không bắt buộc tự sửa đối tượng** để thêm trường thiếu. Một số thư viện có tiện ích điền mặc định, nhưng phải được cấu hình và thử nghiệm riêng.

Trong Avro hay Protobuf, các quy tắc default và sự hiện diện của trường có ý nghĩa **khác**, do thiết kế giao thức. Không thể chuyển nguyên xi cách hiểu `default` từ định dạng này sang định dạng khác.

### 8.2. Phân biệt giá trị mặc định nghiệp vụ

Nếu không có `customer_note`, ứng dụng có thể hiện “Không có ghi chú”. Nhưng nếu thiếu `currency`, không được tự đoán VND trừ khi hợp đồng chỉ rõ và đảm bảo mọi dữ liệu cũ đều dùng VND. Một giá trị mặc định không đúng có thể **che giấu sai dữ liệu**.

## 9. Định dạng nào phù hợp với bài toán nào?

| Định dạng/cách biểu diễn | Đặc điểm chính | Điểm cần lưu ý khi thay đổi |
| --- | --- | --- |
| **JSON** | Văn bản, dễ đọc, phổ biến trên API | Kiểu số, trường lạ, vắng mặt/`null`, không có schema bắt buộc tích hợp |
| **CSV** | Bảng hàng/cột đơn giản | Đổi thứ tự cột, thêm cột, dấu phân tách, escape dấu ngoặc kép và xuống dòng |
| **Protocol Buffers** | Nhị phân, dùng trường có **số hiệu**, có hệ kiểu và công cụ sinh mã | Không tùy tiện tái sử dụng field number; kiểm tra quy tắc kiểu tương thích |
| **Avro** | Có schema, hỗ trợ cơ chế giải dữ liệu giữa writer và reader schema | Kiểm tra schema resolution, default, union và quy tắc tương thích |
| **Parquet** | Định dạng cột phục vụ lưu trữ/phân tích dữ liệu | Phụ thuộc kiểu cột, engine đọc và chiến lược schema evolution |
| **Bảng quan hệ** | Schema nằm ở DB, có khóa và ràng buộc | Migration, dữ liệu đang tồn tại, chỉ mục và phối hợp triển khai ứng dụng |

Không có định dạng tối ưu cho mọi mục tiêu:

- JSON thuận tiện khi cần giao tiếp giữa nhiều hệ, dễ kiểm tra thủ công.
- Định dạng nhị phân có schema thường hữu ích khi cần giao thức chặt chẽ, dữ liệu nhỏ hơn hoặc hiệu suất đọc/ghi cao.
- Định dạng cột phù hợp các phép quét và tổng hợp phân tích trên lượng dữ liệu lớn.
- Cơ sở dữ liệu quan hệ mạnh về ràng buộc, giao dịch và truy vấn.

**Cần tách định dạng khỏi schema:** cùng là JSON nhưng một API có thể áp dụng lược đồ rất nghiêm ngặt, API khác lại nhận mọi object tùy ý. Cùng dùng Protobuf nhưng hai bên vẫn có thể triển khai lỗi khi đổi số hiệu trường hoặc ngữ nghĩa dữ liệu.

## 10. CSV: một ví dụ về “định dạng đơn giản” nhưng dễ hỏng

Giả sử v1 gửi:

~~~csv
order_id,amount_minor,currency
DH-101,125000,VND
~~~

v2 thêm cột:

~~~csv
order_id,amount_minor,currency,customer_note
DH-101,125000,VND,"Giao buổi sáng, gọi trước"
~~~

Một consumer cũ **đọc cột theo tên header** và bỏ qua cột lạ có thể hoạt động bình thường. Nhưng nếu code cũ **đòi đúng ba cột** hoặc đọc theo vị trí cố định không kiểm tra header, dữ liệu mới có thể gây lỗi hoặc lệch ý nghĩa.

Ví dụ chú thích có dấu phẩy phải đặt trong dấu ngoặc kép và escape đúng quy tắc CSV. Các trường còn có thể chứa xuống dòng và ký tự Unicode; không nên tự phân tích CSV bằng `line.split(",")` trong trường hợp tổng quát.

### 10.1. Schema của CSV thường nằm ngoài tệp

CSV tự thân không buộc cột `amount_minor` là số nguyên không âm. Cùng một chuỗi `"0012"` có thể là mã định danh **phải giữ số 0 đầu** hoặc là số lượng cần chuyển thành 12. Nếu các hệ thống suy kiểu tự động khác nhau, dữ liệu có thể bị biến đổi ngay trong quá trình nhập.

Vì vậy CSV cần **hợp đồng cột**, kiểu, bảng mã, dấu phân tách, quy tắc quote, cách biểu diễn giá trị thiếu và chiến lược phiên bản rõ ràng.

## 11. Protobuf và Avro: tương thích phụ thuộc vào quy tắc wire

### 11.1. Protocol Buffers sử dụng số hiệu trường

Ví dụ minh họa một thông điệp Protobuf:

~~~protobuf
syntax = "proto3";

message OrderCreated {
  string order_id = 1;
  int64 amount_minor = 2;
  string currency = 3;
  string occurred_at = 4;
  optional string customer_note = 5;
}
~~~

Ở đây **số 1, 2, 3, 4, 5** là **field numbers** được ghi vào giao thức nhị phân. Đổi **tên trường** trong mã nguồn nhưng giữ số hiệu và kiểu wire tương thích có thể không đổi cách giải mã ở tầng wire, dù vẫn có thể ảnh hưởng code ứng dụng, JSON mapping hoặc công cụ sinh mã.

Nguyên tắc quan trọng:

- **Không tùy tiện đổi số hiệu** của trường đã công bố.
- **Không dùng lại** số hiệu của trường đã xóa cho một ý nghĩa khác; nên khai báo **`reserved`** khi loại trường.
- Không coi mọi thay đổi kiểu là an toàn chỉ vì cùng chiếm một số hiệu.
- **Unknown fields** có cách xử lý/phục hồi phụ thuộc thư viện, runtime, phiên bản và đường chuyển đổi; không mặc định mọi consumer sẽ giữ nguyên sau đọc–ghi.
- Trong proto3, **sự hiện diện của trường** và giá trị mặc định cần xem chính xác khai báo/phiên bản; `optional` làm rõ khả năng theo dõi presence của trường scalar.

**Lưu ý:** đoạn .proto là ví dụ cú pháp, không có yêu cầu biên dịch hay chạy công cụ sinh mã trong bài học.

### 11.2. Avro sử dụng writer schema và reader schema

Ở Avro, dữ liệu thường được hiểu qua cặp:

- **Writer schema:** lược đồ mà bên ghi sử dụng.
- **Reader schema:** lược đồ mà bên đọc muốn nhận.

Trong quá trình **schema resolution**, các quy tắc về tên trường, kiểu, default, union, alias và chuyển kiểu được áp dụng theo quy định của Avro. Đọc một bản ghi cũ bằng reader mới **không thể chỉ dựa vào** câu “trường mới có default” nếu không kiểm tra đúng cấu trúc và quy tắc resolution.

Vì vậy khi chọn một giao thức có schema, cần sử dụng **quy tắc tương thích chính thức của định dạng và công cụ đang dùng**, không sao chép máy móc kinh nghiệm từ JSON.

## 12. Trường hợp đặc biệt: thời gian, số, Unicode và dữ liệu nhị phân

### 12.1. Thời gian là một hợp đồng, không chỉ là chuỗi

~~~json
{"occurred_at": "2026-11-29T08:30:00Z"}
~~~

Chuỗi này biểu diễn thời điểm **UTC**. Nếu một producer chuyển sang `"2026-11-29T08:30:00"` mà bỏ múi giờ, cùng một ký tự giờ/phút có thể bị diễn giải khác nhau tùy môi trường.

Hợp đồng thời gian nên xác định:

- Dùng chuỗi chuẩn thời gian có offset hay số nguyên epoch?
- Đơn vị là **giây**, **mili giây** hay **micro giây**?
- Giá trị có bắt buộc mang múi giờ không?
- Thời gian là lúc sự kiện **xảy ra**, lúc **ghi nhận**, hay lúc **nhận ở hệ thống**?
- Xử lý dữ liệu quá cũ, lệch đồng hồ và đổi múi giờ như thế nào?

Một trường `timestamp` kiểu integer có thể vẫn hợp lệ về cú pháp nhưng sai hàng nghìn lần nếu một hệ hiểu là **giây** còn hệ khác hiểu **mili giây**.

### 12.2. Số thực và tiền tệ

JSON có kiểu giá trị số nhưng không chỉ định cách mọi ngôn ngữ biểu diễn chính xác mọi số. Các hệ dùng số nguyên 64-bit, số nguyên không giới hạn hoặc dấu chấm động có thể gặp vấn đề khi trao đổi giá trị lớn.

Đối với tiền, một hợp đồng tốt thường quy định:

- `amount_minor` là số nguyên theo đơn vị nhỏ nhất **của loại tiền được quy định**.
- `currency` dùng mã rõ ràng.
- Nếu có loại tiền với số chữ số thập phân khác nhau, không suy mặc định “minor unit luôn bằng cent”.
- Quy tắc làm tròn và hoàn tiền được xác định riêng.

**Đổi đơn vị mà không đổi hợp đồng là lỗi nguy hiểm hơn đổi kiểu:** dữ liệu vẫn có thể deserialize nhưng mọi phép cộng và thống kê trở nên sai.

### 12.3. Chuỗi Unicode

Hai chuỗi nhìn giống nhau có thể được biểu diễn bằng **chuỗi điểm mã Unicode khác nhau** (ví dụ ký tự có dấu kết hợp so với ký tự dựng sẵn). Nếu dùng chuỗi làm khóa, ký số hoặc so sánh định danh, phải xác định có áp dụng **Unicode normalization** không.

Việc chuyển JSON sang byte bằng UTF-8 đảm bảo một bảng mã chung, nhưng **không tự chuẩn hóa Unicode** và không bảo đảm hai chuỗi hiển thị giống nhau có cùng byte.

### 12.4. Byte trong JSON

JSON không có kiểu byte array nguyên thủy độc lập. Nếu cần truyền ảnh, chữ ký số hay dữ liệu nhị phân bên trong JSON, một phương án là **Base64**, nhưng hợp đồng phải khai báo đó là Base64, loại dữ liệu và giới hạn kích thước. Base64 tăng kích thước so với byte gốc, nên không phải lựa chọn tối ưu cho mọi payload lớn.

## 13. Thiết kế hợp đồng sự kiện v1 → v2 → v3

Giả sử một hệ thống có hai bên:

- **Producer:** dịch vụ đơn hàng phát sự kiện `OrderCreated`.
- **Consumer:** dịch vụ báo cáo, thông báo hoặc đồng bộ nhận sự kiện.

Đích đến là phát hành một thay đổi mà hệ thống cũ vẫn hoạt động trong thời gian triển khai xen kẽ.

### 13.1. Lịch sử thay đổi

| Phiên bản | Thay đổi | Ảnh hưởng chính |
| --- | --- | --- |
| v1 | `order_id`, `amount_minor`, `currency`, `occurred_at` | Hợp đồng ban đầu |
| v2 | Thêm `customer_note` tùy chọn | Reader mới phải chấp nhận dữ liệu v1; reader cũ cần chịu được trường lạ |
| v3 dự kiến | Đổi tên `order_id` thành `id` | Có nguy cơ phá vỡ cả hai hướng nếu chỉ đổi tên |

Thay vì thay ngay `order_id` bằng `id`, có thể thiết kế giai đoạn:

1. Reader mới hiểu **cả `order_id` lẫn `id`**, quy định ưu tiên và kiểm tra nếu hai trường mâu thuẫn.
2. Writer mới, trong giai đoạn chuyển tiếp, **vẫn phát `order_id`** và có thể phát thêm `id` theo hợp đồng.
3. Khi mọi consumer còn hoạt động đều có khả năng đọc `id`, chuyển reader sang dùng `id` làm trường chuẩn.
4. Chỉ sau khi không consumer nào còn cần `order_id` và kế hoạch dữ liệu lịch sử đã được giải quyết, mới ngừng phát rồi loại bỏ trường cũ.

### 13.2. Tại sao cần xem thứ tự triển khai?

Trong một hệ thống nhiều dịch vụ, producer và consumer hiếm khi nâng cấp **đồng thời tuyệt đối**. Có những khoảng thời gian:

~~~mermaid
flowchart TD
    A["Chỉ producer và consumer v1"] --> B["Consumer mới đọc được v1 và v2"]
    B --> C["Producer bắt đầu gửi v2"]
    C --> D["Hệ thống chạy xen kẽ nhiều phiên bản"]
    D --> E["Dữ liệu lịch sử được chuyển đổi hoặc đọc qua adapter"]
    E --> F["Có thể loại hỗ trợ cũ sau khi xác minh"]
~~~

Nếu đưa producer mới vào trước khi consumer cũ có khả năng đọc, thông điệp có thể bị từ chối ngay cả khi tất cả thành phần đều “đúng” theo phiên bản của riêng mình.

**Không có thứ tự triển khai cố định cho mọi thay đổi:** trong nhiều trường hợp, triển khai **reader chịu được cả hai dạng trước** rồi mới thay writer sẽ an toàn hơn. Nhưng kế hoạch cụ thể còn phụ thuộc yêu cầu tương thích, khả năng rollback và cách dịch vụ xử lý schema.

## 14. Phiên bản nằm ở đâu? Envelope, header và schema registry

Một hệ thống có thể chọn **đính kèm metadata** bên ngoài dữ liệu nghiệp vụ:

~~~json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "event_id": "evt-1001",
  "payload": {
    "order_id": "DH-101",
    "amount_minor": 125000,
    "currency": "VND",
    "occurred_at": "2026-11-29T08:30:00Z",
    "customer_note": "Giao trong giờ hành chính"
  }
}
~~~

Đối tượng ngoài được gọi là **envelope**. Các trường nghiệp vụ nằm trong `payload`. Producer/consumer có thể dùng `event_type` và `schema_version` để xác định cách giải mã hoặc chuyển đổi.

### 14.1. Vì sao chỉ thêm `schema_version` chưa đủ?

Nếu consumer cũ **từ chối mọi phiên bản khác 1**, nó vẫn không đọc được v2 dù nội dung chỉ thêm trường tùy chọn. Ngược lại, consumer bỏ qua số phiên bản mà không kiểm tra các thay đổi ngữ nghĩa cũng có thể đọc sai.

Phiên bản là **tín hiệu quản lý hợp đồng**, không tự tạo tương thích. Phải có quy tắc rõ khi gặp:

- Phiên bản được hỗ trợ.
- Phiên bản chưa biết nhưng có thể đọc theo chính sách cho phép.
- Phiên bản mới có thay đổi **không tương thích**.
- Phiên bản cũ đã hết thời hạn hỗ trợ.

### 14.2. Schema registry

Trong hệ thống sự kiện lớn, có thể lưu các lược đồ vào **schema registry** và đính kèm **schema ID** hoặc thông tin phiên bản với thông điệp. Registry có thể hỗ trợ:

- Đăng ký và tra cứu writer schema.
- Kiểm tra thay đổi có thỏa chính sách tương thích không.
- Tổ chức các lược đồ theo chủ đề, loại sự kiện và phiên bản.
- Giúp consumer biết định dạng chính xác để giải mã dữ liệu cũ.

Nhưng registry **không tự kiểm tra mọi điều kiện nghiệp vụ**. Ví dụ đổi đơn vị từ VND sang một đơn vị khác mà vẫn giữ kiểu integer có thể vượt qua kiểm tra schema cấu trúc nhưng vẫn làm sai báo cáo.

## 15. Python: đọc JSON cũ và mới có kiểm tra dữ liệu

Ví dụ sau tập trung vào **payload** của `OrderCreated`, chưa xử lý envelope. Nó có các lựa chọn rõ ràng:

- Bốn trường cơ bản là bắt buộc.
- `customer_note` **có thể thiếu**, nhưng nếu xuất hiện thì phải là chuỗi; `null` không được chấp nhận.
- Trường chưa biết được giữ trong `extras` để hạn chế mất dữ liệu khi đọc–ghi.
- Kiểm tra số tiền là `int` thực sự, tránh nhận `bool` (vì trong Python, `bool` là lớp con của `int`).
- Đầu vào JSON có khóa lặp hoặc giá trị không hữu hạn được từ chối.
- Thời điểm phải có thông tin múi giờ.

~~~python
from dataclasses import dataclass
from datetime import datetime
import json


KNOWN_FIELDS = {
    "order_id", "amount_minor", "currency",
    "occurred_at", "customer_note"
}


@dataclass(frozen=True)
class OrderCreated:
    order_id: str
    amount_minor: int
    currency: str
    occurred_at: str
    customer_note: str | None
    extras: dict[str, object]


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Khoa JSON lap: {key}")
        result[key] = value
    return result


def reject_nonfinite(value):
    raise ValueError(f"Gia tri JSON khong hop le: {value}")


def parse_order_created(text: str) -> OrderCreated:
    payload = json.loads(
        text,
        object_pairs_hook=reject_duplicate_keys,
        parse_constant=reject_nonfinite,
    )
    if type(payload) is not dict:
        raise ValueError("Payload phai la JSON object")

    required = {
        "order_id", "amount_minor", "currency", "occurred_at"
    }
    if not required.issubset(payload):
        missing = sorted(required - payload.keys())
        raise ValueError(f"Thieu truong bat buoc: {missing}")

    order_id = payload["order_id"]
    amount = payload["amount_minor"]
    currency = payload["currency"]
    occurred_at = payload["occurred_at"]

    if type(order_id) is not str or not order_id.strip():
        raise ValueError("order_id phai la chuoi khong rong")
    if type(amount) is not int or amount < 0:
        raise ValueError("amount_minor phai la so nguyen khong am")
    if currency != "VND":
        raise ValueError("Vi du chi ho tro currency=VND")
    if type(occurred_at) is not str:
        raise ValueError("occurred_at phai la chuoi")

    try:
        instant = datetime.fromisoformat(
            occurred_at.replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise ValueError("occurred_at khong phan tich duoc") from exc

    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("occurred_at phai co mui gio")

    if (
        "customer_note" in payload
        and type(payload["customer_note"]) is not str
    ):
        raise ValueError("customer_note neu co phai la chuoi")

    note = payload.get("customer_note")
    extras = {
        key: value
        for key, value in payload.items()
        if key not in KNOWN_FIELDS
    }

    return OrderCreated(
        order_id=order_id,
        amount_minor=amount,
        currency=currency,
        occurred_at=occurred_at,
        customer_note=note,
        extras=extras,
    )


def serialize_order_created(event: OrderCreated) -> str:
    if set(event.extras) & KNOWN_FIELDS:
        raise ValueError("extras khong duoc de len truong da biet")

    payload = dict(event.extras)
    payload.update({
        "order_id": event.order_id,
        "amount_minor": event.amount_minor,
        "currency": event.currency,
        "occurred_at": event.occurred_at,
    })
    if event.customer_note is not None:
        payload["customer_note"] = event.customer_note

    return json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
~~~

### 15.1. Kiểm tra hai phiên bản payload

~~~python
v1 = """
{
  "order_id": "DH-101",
  "amount_minor": 125000,
  "currency": "VND",
  "occurred_at": "2026-11-29T08:30:00Z"
}
"""

v2 = """
{
  "order_id": "DH-101",
  "amount_minor": 125000,
  "currency": "VND",
  "occurred_at": "2026-11-29T08:30:00Z",
  "customer_note": "Giao giờ hành chính",
  "sales_channel": "mobile"
}
"""

old_record = parse_order_created(v1)
new_record = parse_order_created(v2)

assert old_record.customer_note is None
assert new_record.customer_note == "Giao giờ hành chính"
assert new_record.extras == {"sales_channel": "mobile"}

round_trip = json.loads(serialize_order_created(new_record))
assert round_trip["sales_channel"] == "mobile"
assert round_trip["customer_note"] == "Giao giờ hành chính"
assert round_trip["amount_minor"] == 125000

try:
    parse_order_created(
        '{"order_id":"DH-101","order_id":"DH-999",'
        '"amount_minor":125000,"currency":"VND",'
        '"occurred_at":"2026-11-29T08:30:00Z"}'
    )
except ValueError:
    pass
else:
    raise AssertionError("Phai tu choi khoa JSON lap")
~~~

**Giới hạn cố ý của ví dụ:**

- Mã không triển khai toàn bộ JSON Schema hay kiểm tra từng giới hạn như `maxLength`, mọi quy tắc định dạng thời gian hoặc quy tắc ISO về mã tiền.
- `datetime.fromisoformat` chấp nhận một số biểu diễn ISO mà hợp đồng RFC 3339 nghiêm ngặt có thể không chấp nhận. Nếu cần chuẩn cụ thể, phải thêm bước kiểm tra đúng chuẩn ấy.
- `extras` giúp **giữ dữ liệu trường lạ** trong round-trip khi không bị biến đổi; nó **không chứng minh** ứng dụng hiểu nghĩa trường lạ, cũng không bảo đảm mọi hệ trung gian giữ nguyên dữ liệu.
- Hàm `serialize_order_created` giả định đối tượng `OrderCreated` đã được tạo qua các bước kiểm tra hợp lệ; với đối tượng được tạo thủ công, cần xác thực trước khi serialize.
- Đoạn mã xử lý payload JSON, không thay thế cơ chế phiên bản envelope, chữ ký số, bảo mật hoặc quy tắc giới hạn kích thước đầu vào.

**Điểm cốt lõi:** nhận và giữ được một trường tương lai chưa đủ để ứng dụng sử dụng đúng trường ấy. Đọc thành công chỉ là một lớp trong hợp đồng dữ liệu.

## 16. Mở rộng → chuyển đổi → thu hẹp khi triển khai

Với dữ liệu hoặc API phải phục vụ nhiều phiên bản song song, một chiến lược phổ biến là **expand–migrate–contract**.

### 16.1. Bước mở rộng (*expand*)

Thêm cấu trúc mới **mà chưa phá cấu trúc cũ**:

- Cho phép reader hiểu trường cũ và mới.
- Thêm cột mới dưới dạng nullable/tùy chọn nếu phù hợp.
- Thêm adapter chuyển đổi dữ liệu mà chưa xóa đường xử lý cũ.
- Đăng ký schema mới và kiểm tra tương thích.

Ví dụ đổi tên `order_id` thành `id`: reader mới có thể đọc cả hai trường; nếu cả hai được gửi mà giá trị khác nhau, **phải báo lỗi hoặc có chính sách giải quyết minh bạch**.

### 16.2. Bước chuyển đổi (*migrate*)

Khi consumer mới đã triển khai:

- Producer có thể phát cả hai trường trong giai đoạn chuyển tiếp.
- Backfill dữ liệu lịch sử nếu bắt buộc.
- Chuyển truy vấn và logic ứng dụng sang trường mới.
- Theo dõi log lỗi schema, tỷ lệ thông điệp bị từ chối, lưu lượng consumer cũ.
- Bảo đảm khả năng **retry** và **rollback** mà không làm mất dữ liệu.

Với dữ liệu lớn, quá trình backfill có thể cần chạy theo lô, giới hạn tải và đánh dấu tiến độ. Không nên giả định một lần cập nhật hàng triệu bản ghi sẽ hoàn tất ngay.

### 16.3. Bước thu hẹp (*contract*)

Chỉ xóa trường/đường xử lý cũ khi:

1. Không consumer đang chạy nào còn cần nó.
2. Các bản ghi lịch sử còn được đọc lại đã có chiến lược tương thích.
3. Quy trình rollback không còn cần trường cũ hoặc đã có phương án thay thế.
4. Việc xóa đã được kiểm tra trên dữ liệu và môi trường đại diện.

**Không nên xóa trường ngay sau khi phiên bản mới “đã deploy”**: ứng dụng di động chưa cập nhật, một worker đang tạm ngừng hoặc sự kiện tồn trong hàng đợi vẫn có thể dùng schema cũ.

## 17. Schema cơ sở dữ liệu và schema của thông điệp không phải một

Một ứng dụng có thể có:

- **Schema của bảng** `orders` trong cơ sở dữ liệu.
- **Schema của API** `GET /orders/{id}`.
- **Schema của sự kiện** `OrderCreated`.
- **Kiểu dữ liệu trong mã** của từng dịch vụ.

Các schema này có quan hệ nhưng **không nhất thiết trùng tên và cấu trúc**. Ví dụ bảng có cột `updated_at`, còn sự kiện tạo đơn chỉ cần `occurred_at`.

### 17.1. Ví dụ migration cột

Giả sử cơ sở dữ liệu đang có bảng:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    amount_minor BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL
);
~~~

Để thêm ghi chú có thể chọn một bước mở rộng như:

~~~sql
ALTER TABLE orders
ADD COLUMN customer_note VARCHAR(500) NULL;
~~~

**Lưu ý:** cú pháp, khóa/bảng bị khóa trong lúc DDL, khả năng thao tác online và chi phí migration khác nhau giữa các hệ quản trị. Đoạn SQL chỉ minh họa sự khác nhau giữa **thêm cột tùy chọn** và **thêm cột bắt buộc có dữ liệu ngay lập tức**.

### 17.2. Backfill và ràng buộc NOT NULL

Nếu sau này muốn `customer_note` bắt buộc:

1. Xác định **giá trị hợp lệ theo nghiệp vụ** cho bản ghi cũ, không tự bịa thông tin người dùng.
2. Cập nhật ứng dụng ghi dữ liệu để không tạo bản ghi mới thiếu trường.
3. Backfill dữ liệu cũ theo quy tắc được chấp nhận.
4. Xác minh không còn bản ghi thiếu và các consumer đều hiểu cấu trúc mới.
5. Chỉ sau đó cân nhắc thêm ràng buộc `NOT NULL`.

Đây là thay đổi của **schema lưu trữ**. Nó phải được phối hợp với **schema sự kiện/API**; thêm cột database **không tự động** cập nhật payload ngoài mạng.

## 18. Sự kiện lưu lâu: hôm nay đọc dữ liệu của nhiều năm trước

Trong hệ thống hàng đợi và nhật ký sự kiện, thông điệp cũ có thể được đọc lại để:

- Xây dựng lại báo cáo.
- Khôi phục trạng thái của một dịch vụ.
- Tạo consumer mới từ dữ liệu lịch sử.
- Điều tra lỗi hoặc kiểm toán.

Giả sử hôm nay reader v5 phải đọc thông điệp v1, v2, v3 và v4. **Chỉ kiểm tra tương thích với v4** chưa bảo đảm reader v5 đọc được v1. Một chính sách tương thích **xuyên suốt các phiên bản trước** hoặc chiến lược chuyển đổi trung gian có thể cần thiết.

### 18.1. Retention và replay

- **Retention:** dữ liệu được giữ bao lâu.
- **Replay:** đọc lại thông điệp đã lưu để tái xử lý.
- **Idempotency:** xử lý cùng một sự kiện nhiều lần mà không tạo tác dụng sai không mong muốn.
- **Schema history:** giữ lược đồ cũ để giải mã những byte đã ghi.

Nếu hệ thống xóa định nghĩa của schema cũ trong khi vẫn giữ dữ liệu cũ, consumer có thể không giải mã được. Nếu định nghĩa còn nhưng **logic nghiệp vụ đã đổi nghĩa**, dữ liệu vẫn có thể được decode mà báo cáo sai.

**Schema evolution không thay thế idempotency:** đọc đúng một sự kiện hai lần vẫn có thể tạo hai bút toán nếu nghiệp vụ không chống xử lý lặp bằng `event_id` hoặc cơ chế thích hợp.

### 18.2. Thông điệp tới sai thứ tự

Trong mạng hoặc hệ thống phân tán, sự kiện có thể đến trễ hoặc khác thứ tự mong đợi. Schema hợp lệ không chứng minh thứ tự xử lý đúng. Nếu xử lý cần thứ tự, cần quy định khóa phân vùng, sequence number, version của aggregate hoặc chính sách giải quyết xung đột.

Một `occurred_at` đúng định dạng cũng không tự bảo đảm thứ tự toàn cục: đồng hồ giữa máy có thể lệch và nhiều sự kiện có thể có cùng thời điểm.

## 19. Rủi ro bảo mật và độ tin cậy khi deserialize

Dữ liệu đến từ API, tệp hay hàng đợi nên được xem là **không đáng tin** cho đến khi kiểm tra phù hợp.

### 19.1. Không dùng parser có khả năng thực thi mã cho dữ liệu không tin cậy

Nếu chỉ cần dữ liệu, nên dùng bộ phân tích dữ liệu **không thực thi mã** và chỉ chấp nhận kiểu đã biết. Một số cơ chế giải tuần tự hóa đối tượng có thể tạo đối tượng tùy ý hoặc kích hoạt hành vi nguy hiểm khi nhận payload được tạo bởi kẻ tấn công.

Ví dụ Python: **không dùng `pickle.loads` với dữ liệu không tin cậy**; `pickle` không được thiết kế như định dạng trao đổi an toàn giữa các bên không tin cậy.

### 19.2. Kiểm tra giới hạn tài nguyên

Ngay cả một tài liệu JSON đúng cú pháp vẫn có thể rất lớn hoặc lồng nhau quá sâu, gây tiêu thụ RAM/CPU bất thường. Hệ thống nên có giới hạn về:

- Kích thước byte của payload.
- Độ sâu và số phần tử tối đa.
- Độ dài chuỗi/array.
- Thời gian xử lý và mức sử dụng bộ nhớ.
- Số lượng thông điệp xử lý đồng thời.

Bộ xác thực schema không tự động thay thế mọi biện pháp giới hạn tài nguyên.

### 19.3. Khóa lặp và giá trị không chuẩn

Một chuỗi JSON như:

~~~json
{"amount_minor": 100, "amount_minor": 999999}
~~~

có **tên khóa trùng lặp**. Các bộ parser có thể xử lý khác nhau: lấy giá trị đầu, lấy giá trị cuối hoặc từ chối. Nếu các lớp kiểm tra và xử lý hiểu khác, dữ liệu có thể vượt qua bước kiểm tra bằng một giá trị rồi được sử dụng theo giá trị khác.

JSON chuẩn cũng **không có** các số đặc biệt `NaN`, `Infinity` và `-Infinity`. Một số thư viện chấp nhận chúng theo chế độ mở rộng; hợp đồng trao đổi nên từ chối hoặc xử lý tường minh.

### 19.4. Chữ ký số và canonicalization

Nếu ký số trên **byte payload**, thay đổi khoảng trắng, thứ tự trường hoặc cách escape Unicode có thể làm chữ ký không còn khớp, dù đối tượng JSON vẫn có cùng ý nghĩa. Nếu ký trên **dữ liệu chuẩn hóa**, hai bên phải thống nhất một phương pháp canonicalization chính xác.

**Không tự giả định** `sort_keys=True` đã đủ cho một chuẩn chữ ký an toàn: còn những vấn đề như biểu diễn số, ký tự Unicode, khóa trùng, thời gian và cách mã hóa byte. Hãy dùng một chuẩn và thư viện được thiết kế cho mục tiêu mật mã tương ứng.

## 20. Kiểm thử tương thích phải bao phủ nhiều phiên bản

Kiểm thử một schema mới chỉ với một payload mới **chưa đủ**. Cần kiểm tra những cặp writer/reader mà hệ thống sẽ gặp khi deploy và replay.

### 20.1. Ma trận kiểm thử

| Dữ liệu | Reader cũ | Reader mới | Kết quả cần quan sát |
| --- | --- | --- | --- |
| Payload v1 đầy đủ | Có | Có | Đúng bốn trường cơ bản |
| Payload v2 thêm `customer_note` | Có, nếu được hỗ trợ | Có | Reader cũ bỏ qua/giữ được trường theo chính sách |
| Payload v2 không có ghi chú | Có | Có | Reader mới không giả định trường luôn xuất hiện |
| Payload với ghi chú `null` | Theo hợp đồng | Theo hợp đồng | Nếu schema chỉ cho `string`, phải từ chối |
| Payload thiếu `order_id` | Từ chối | Từ chối | Trường bắt buộc |
| Payload `amount_minor = -1` | Từ chối | Từ chối | Ràng buộc nghiệp vụ |
| Payload số tiền là chuỗi | Từ chối hoặc adapter tường minh | Tương tự | Không ép kiểu âm thầm |
| Payload có trường mới chưa biết | Theo chính sách | Theo chính sách | Không crash hay làm mất dữ liệu ngoài ý muốn |
| Dữ liệu lịch sử từ lưu trữ | Kiểm thử theo nhu cầu | Có | Replay thành công, giữ nghĩa |
| Payload nhiều MB hoặc quá sâu | Có giới hạn | Có giới hạn | Không làm cạn tài nguyên |

### 20.2. Consumer-driven contract test

Một cách thực tế là mỗi consumer công bố:

- Những trường **cần**.
- Kiểu dữ liệu và ý nghĩa mà nó dựa vào.
- Cách xử lý trường tùy chọn và trường lạ.
- Phiên bản tối thiểu/tối đa mà nó hỗ trợ.

Producer kiểm tra các hợp đồng ấy **trước khi triển khai thay đổi**. Tuy nhiên contract test chỉ bao phủ các trường hợp được mô tả; vẫn cần kiểm thử tích hợp, dữ liệu lịch sử và giám sát khi chạy.

### 20.3. Thử đổi thứ tự triển khai và rollback

Nên thử tối thiểu các kịch bản:

1. Reader mới + writer cũ.
2. Reader cũ + writer mới, nếu hệ thống cho phép cấu hình này.
3. Consumer mới đọc thông điệp cũ từ kho lưu trữ.
4. Producer mới rollback về phiên bản cũ khi consumer đã nâng cấp.
5. Thông điệp bị gửi lại hoặc tới trễ trong lúc nhiều phiên bản cùng tồn tại.

Một thay đổi chỉ an toàn khi **những cấu hình thực sự có thể xuất hiện** đều đã có cách xử lý rõ ràng.

## 21. Chi phí của định dạng và việc đổi phiên bản

Tuần tự hóa và giải tuần tự hóa có chi phí CPU, RAM, dung lượng truyền và lưu trữ. Lựa chọn định dạng nên căn cứ nhu cầu:

| Tiêu chí | Câu hỏi cần xem |
| --- | --- |
| Kích thước payload | Có cần tiết kiệm byte đường truyền hoặc ổ đĩa không? |
| CPU serialize/deserialize | Có hàng triệu thông điệp mỗi giây không? |
| Dễ quan sát | Có cần đọc log/thông điệp bằng mắt hoặc `curl` không? |
| Chi phí schema | Ai quản lý schema, sinh mã, đăng ký phiên bản và kiểm tra tương thích? |
| Phối hợp nhiều ngôn ngữ | Các bên dùng kiểu số, thời gian, null và Unicode như thế nào? |
| Truy cập dữ liệu | Cần đọc toàn bộ bản ghi hay chỉ vài cột? |
| Lưu trữ lâu dài | Có cần replay dữ liệu nhiều năm sau không? |

### 21.1. Đánh giá độ phức tạp thuật toán của serialize

Nếu một payload gồm n phần tử và ta phải đọc/ghi mọi phần tử, việc tuần tự hóa thường cần ít nhất **Ω(n)** thao tác xử lý phần tử trong mô hình mỗi phần tử có kích thước hằng số; việc xuất một chuỗi byte dài B thường đòi hỏi chi phí liên quan B.

Nhưng không thể khẳng định mọi thao tác JSON đều O(n) theo số phần tử nếu:

- Mỗi chuỗi có thể rất dài.
- Phải sắp xếp khóa để canonicalize.
- Có kiểm tra schema phức tạp hoặc ràng buộc liên trường.
- Có nén, mã hóa bảo mật, chuyển đổi phiên bản hoặc truy cập mạng.

**Kích thước phù hợp** có thể là số trường, số phần tử lồng nhau hoặc **tổng số byte**, tùy thuật toán đang phân tích.

### 21.2. Đánh đổi khi giữ nhiều phiên bản

Hỗ trợ nhiều phiên bản có thể cần:

- Nhiều adapter đọc và ghi.
- Bộ kiểm thử tương thích theo ma trận.
- Lưu trữ schema cũ.
- Thêm byte cho envelope/metadata.
- Công việc backfill, dual-write và giám sát triển khai.

Đây là chi phí có thật. Nhưng bỏ qua tương thích có thể gây lỗi dữ liệu, mất thông điệp, downtime hoặc khó rollback; vì vậy mục tiêu không phải “ít version nhất bằng mọi giá” mà là **chu trình thay đổi có kiểm soát**.

## 22. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi JSON hợp lệ cú pháp là dữ liệu hợp lệ | Chấp nhận số tiền âm, sai kiểu hoặc thiếu trường | Kiểm tra schema và ràng buộc nghiệp vụ |
| Cho rằng thêm trường luôn tương thích | Reader cũ từ chối trường lạ | Thử đúng reader/writer thực tế |
| Cho rằng trường tùy chọn đồng nghĩa `null` được phép | Sai kiểu khi trường xuất hiện với `null` | Phân biệt vắng mặt và null |
| Cho rằng `default` trong JSON Schema tự điền | Reader vẫn nhận dữ liệu thiếu | Kiểm tra cách thư viện áp dụng default |
| Đổi tên trường và xóa tên cũ ngay | Consumer cũ, dữ liệu lịch sử bị lỗi | Dùng adapter hoặc giai đoạn cả hai tên |
| Giữ kiểu integer nhưng đổi đơn vị đo | Tất cả phép tính có thể sai mà validator không phát hiện | Version hóa cả **ngữ nghĩa** |
| Dùng `float` tùy ý cho tiền | Có thể mất chính xác | Số nguyên minor units hoặc decimal phù hợp |
| Đổi giây sang mili giây không thông báo | Thời điểm sai theo hệ số 1.000 | Ghi rõ đơn vị và thực hiện chuyển đổi |
| Tái sử dụng field number Protobuf | Giải mã nhầm dữ liệu cũ | Giữ số hiệu ổn định, dùng reserved |
| Chỉ test schema mới với payload mới | Không phát hiện lỗi replay hoặc triển khai xen kẽ | Test ma trận phiên bản và rollback |
| Xóa schema cũ khi còn dữ liệu cũ | Không giải mã được dữ liệu lịch sử | Giữ schema history và chiến lược chuyển đổi |
| Bỏ qua unknown fields khi chuyển tiếp | Làm mất thông tin mà dịch vụ tương lai cần | Quy định cách bảo toàn hoặc chuyển đổi |
| Dùng deserializer đối tượng nguy hiểm với dữ liệu ngoài | Rủi ro thực thi mã | Chọn parser dữ liệu an toàn, giới hạn kiểu |
| Dùng JSON không chuẩn để ký số | Chữ ký không ổn định giữa hai triển khai | Dùng canonicalization và chuẩn mật mã phù hợp |
| Nghĩ schema registry thay thế được kiểm thử nghiệp vụ | Schema đúng kiểu nhưng sai nghĩa | Kiểm thử contract và quy tắc nghiệp vụ riêng |

## 23. Bài tập tự luyện

### Bài 1 — Phân biệt các giai đoạn

Cho đối tượng Python `{"name": "Hà", "age": 20}`. Hãy giải thích:

1. `json.dumps` tạo giá trị thuộc kiểu gì?
2. `.encode("utf-8")` tạo giá trị thuộc kiểu gì?
3. `json.loads` có tự kiểm tra `age >= 0` không?

### Bài 2 — Thêm trường mới

Một API v1 trả `{"id":"S01","name":"Lan"}`. v2 thêm `"avatar_url"` tùy chọn. Hãy mô tả điều kiện cần để **reader mới đọc dữ liệu cũ** và **reader cũ đọc dữ liệu mới**.

### Bài 3 — Bắt buộc và tùy chọn

Với schema có `required: ["order_id"]`, khai báo `customer_note` là string nhưng không required, hãy đánh giá:

1. Thiếu `customer_note`.
2. `customer_note = ""`.
3. `customer_note = null`.
4. Thiếu `order_id`.

*Gợi ý:* Nếu không có ràng buộc bổ sung, (1) và (2) có thể hợp lệ; (3) sai kiểu; (4) thiếu trường bắt buộc.

### Bài 4 — Ma trận tương thích

Reader v1 từ chối tất cả trường lạ. Reader v2 thêm trường `region` tùy chọn và vẫn đọc trường cũ. Writer v2 luôn gửi `region`. Hãy lập ma trận hai reader × hai writer và kết luận thay đổi có tương thích ngược, tương thích xuôi hay cả hai không.

### Bài 5 — Đổi tên trường

Một dịch vụ muốn đổi `student_id` thành `learner_id`. Hãy viết kế hoạch **expand–migrate–contract** với tối thiểu năm bước và nêu trường hợp rollback nào có thể làm lộ lỗi.

### Bài 6 — Đổi đơn vị

V1 có `duration = 90` nghĩa là **90 giây**. V2 muốn `duration = 90000` nghĩa là **90.000 mili giây**. Vì sao cả hai đều là số nguyên mà vẫn có thể không tương thích? Hãy đề xuất tên trường hoặc phiên bản hóa rõ ràng hơn.

### Bài 7 — Protobuf

Một thông điệp đã dùng số hiệu trường 3 cho `currency`. Nhóm phát triển muốn xóa trường này rồi dùng lại số 3 cho `customer_note`. Hãy chỉ ra rủi ro và cách quản lý field number an toàn hơn.

### Bài 8 — Thông điệp lịch sử

Hàng đợi lưu được dữ liệu hai năm; ứng dụng hiện là v5 nhưng một phần dữ liệu là v1. Tại sao kiểm tra tương thích v5 với v4 chưa đủ? Cần kiểm tra những cặp writer/reader nào khi replay?

### Bài 9 — JSON không bảo toàn byte

Hai chuỗi `{"a":1,"b":2}` và `{"b":2,"a":1}` có những điểm giống và khác nào? Khi ký số, vì sao phải xác định rõ ký **byte gốc** hay ký **dữ liệu được chuẩn hóa**?

### Bài 10 — Validation và tính đúng nghiệp vụ

Một payload có `amount_minor=100000` và `currency="VND"`, hoàn toàn hợp lệ theo schema. Nhưng thực tế đơn hàng chỉ có giá trị 10.000 VND. Đây là lỗi tuần tự hóa, lỗi schema hay lỗi nghiệp vụ? Làm sao phát hiện?

### Bài 11 — Đọc và ghi JSON bằng Python

Dựa vào phần 15, hãy bổ sung trường tùy chọn `sales_channel` có giá trị `"web"` hoặc `"mobile"`. Viết quy tắc khi trường thiếu, khi xuất hiện giá trị lạ và khi đọc–ghi qua một consumer chưa hiểu trường.

### Bài 12 — Thời gian và múi giờ

So sánh ba giá trị:

~~~text
2026-11-29T08:30:00Z
2026-11-29T15:30:00+07:00
2026-11-29T08:30:00
~~~

Hai giá trị đầu biểu diễn cùng thời điểm không? Giá trị cuối thiếu thông tin nào? Nếu API chỉ truyền số `1795941000`, cần biết thêm điều gì để diễn giải đúng?

### Bài 13 — Chọn định dạng

Một dịch vụ yêu cầu JSON dễ debug; hệ thống phân tích dữ liệu cần lưu hàng tỷ sự kiện theo cột; hệ thống RPC cần thông điệp nhị phân có schema. Hãy nêu ưu và nhược điểm khi cân nhắc JSON, Parquet và Protobuf cho từng nhu cầu, tránh chỉ dựa vào kích thước byte.

### Bài 14 — Chi phí và bảo mật

Một consumer nhận JSON lên tới 100 MB, có thể lồng sâu hàng nghìn lớp. Ngoài việc kiểm tra schema, hãy đề xuất các giới hạn an toàn về kích thước, độ sâu, thời gian, số lượng thông điệp và bộ nhớ.

## 24. Checklist trước khi thay đổi định dạng dữ liệu

1. **Đối tượng dữ liệu là gì?** Đang thay đổi bảng DB, payload API, sự kiện hay định dạng tệp?
2. **Định dạng và bảng mã nào?** JSON/UTF-8, CSV, Protobuf, Avro hay định dạng khác?
3. **Schema mô tả đầy đủ chưa?** Tên, kiểu, đơn vị, miền giá trị, trường bắt buộc, null và default?
4. **Ý nghĩa nghiệp vụ có thay đổi không?** Đơn vị tiền, thời gian, mã định danh, thứ tự hay trạng thái?
5. **Reader cũ gặp writer mới sẽ thế nào?** Có chấp nhận trường lạ, kiểu mới và giá trị enum mới?
6. **Reader mới gặp dữ liệu cũ sẽ thế nào?** Có xử lý trường thiếu và lịch sử không?
7. **Phiên bản được quản lý ở đâu?** Envelope, header, schema ID, registry hay API version?
8. **Thay đổi có theo quy tắc định dạng không?** Protobuf field numbers, Avro schema resolution, JSON Schema validation?
9. **Có lộ trình expand–migrate–contract không?** Thứ tự triển khai, backfill, dual-write, rollback?
10. **Dữ liệu cũ được giữ bao lâu?** Replay, backup, schema history và consumer chưa cập nhật?
11. **Phần mềm xử lý trường không biết ra sao?** Bỏ qua, giữ nguyên, chuyển đổi hay từ chối có giải thích?
12. **Đã kiểm tra các lỗi đặc biệt?** Trường trùng, số lớn, null, chuỗi rỗng, Unicode, thời gian, payload quá lớn?
13. **Có kiểm thử hợp đồng thực tế?** Ma trận writer/reader, dữ liệu lịch sử, rollback và thử lại?
14. **Đã xác định chi phí vận hành?** CPU serialize, RAM, byte qua mạng, lưu trữ, backfill?
15. **Có cách giám sát sau phát hành?** Tỷ lệ lỗi schema, thông điệp bị loại, độ trễ và dữ liệu thiếu?

## Ghi nhớ

- **Tuần tự hóa** chuyển dữ liệu trong chương trình thành biểu diễn để lưu/truyền; **giải tuần tự hóa** đọc biểu diễn trở lại. JSON hợp lệ về cú pháp **không tự bảo đảm dữ liệu hợp lệ theo nghiệp vụ**.
- **Lược đồ** mô tả tên trường, kiểu dữ liệu, ràng buộc và cách hiểu giá trị. Hợp đồng còn phải quy định **đơn vị, ý nghĩa và cách xử lý dữ liệu thiếu**.
- **Tương thích ngược** thường nói reader mới đọc được writer cũ; **tương thích xuôi** nói reader cũ đọc được writer mới. Cần kiểm tra **reader và writer thực tế**, không chỉ so hai tệp schema.
- **Thêm trường tùy chọn** thường dễ triển khai hơn thêm trường bắt buộc; **đổi tên, đổi kiểu hoặc đổi ý nghĩa** có thể phá vỡ hệ thống mà parser không phát hiện.
- **Trường vắng mặt, null và mặc định** có thể mang nghĩa khác nhau. JSON Schema `default` không mặc nhiên tự điền dữ liệu.
- **Các định dạng có quy tắc evolution khác nhau**: Protobuf dùng field numbers, Avro giải lược đồ writer/reader, JSON cần chính sách từ ứng dụng.
- **Expand–migrate–contract**, schema history, ma trận tương thích, kiểm thử rollback và replay giúp giảm rủi ro khi nhiều phiên bản cùng tồn tại.
- **Dữ liệu đúng định dạng vẫn có thể sai thực tế**. Cần kết hợp xác thực, kiểm thử nghiệp vụ, quản lý thay đổi, bảo mật deserialize và theo dõi hệ thống.

**Câu hỏi tự kiểm tra:** Một dịch vụ mới phát sự kiện có thêm trường `customer_note`; dịch vụ cũ đôi khi vẫn chạy, và hệ thống phải đọc lại dữ liệu cách đây hai năm. Những điều kiện nào giúp thay đổi này **đọc được theo cả hai hướng**, và bạn cần kiểm tra gì trước khi kết luận có thể xóa hoàn toàn cách đọc dữ liệu cũ?
