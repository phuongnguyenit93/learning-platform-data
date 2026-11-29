# If-Range và tiếp tục tải khi biểu diễn vẫn phù hợp

Hãy hình dung người dùng đang tải tệp báo cáo dài **1.000 byte**. Sau khi client nhận và lưu được 400 byte đầu, kết nối bị ngắt. Trong lúc mất kết nối, báo cáo trên server có thể đã được cập nhật. Nếu client chỉ gửi `Range: bytes=400-` và nối những byte mới nhận vào phần cũ, nó có nguy cơ tạo ra một tệp **không tương ứng với bất kỳ phiên bản hợp lệ nào**.

HTTP giải quyết tình huống này bằng trường điều kiện **`If-Range`**: *nếu selected representation vẫn phù hợp với validator đang có, hãy xử lý yêu cầu Range; nếu không, bỏ qua Range và gửi lại toàn bộ representation*. Đây là cơ chế hỗ trợ **tải tiếp an toàn về mặt phiên bản**, giảm nhu cầu gửi thêm một request sau khi biết tài nguyên đã đổi. Tuy nhiên, `If-Range` không tự kiểm tra checksum, không cấp quyền truy cập và không buộc server phải hỗ trợ mọi Range.

Bài thuộc chương **Tệp và phạm vi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu của module là hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành cache, redirect, content negotiation và lỗi truyền tải. Bài này tập trung vào cách client và server **đàm phán tải tiếp cùng một biểu diễn bằng `Range` kết hợp `If-Range`**, từ cú pháp cho tới xử lý lỗi qua proxy/CDN.

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa **`Range`** và **`If-Range`**, cũng như `If-Match`, `If-None-Match` và `If-Unmodified-Since`.
- Hiểu giá trị **strong ETag** và khi nào HTTP-date có thể dùng làm `If-Range`.
- Phân tích ba kết quả quan trọng: **`206 Partial Content` khi trả phần còn thiếu**, **`200 OK` khi trả lại toàn bộ**, **`416 Range Not Satisfiable` khi một Range không thể đáp ứng**.
- Thấy vì sao *selected representation*, `Content-Encoding`, `Vary` và validator phải nhất quán khi tính offset.
- Thiết kế thuật toán tải tiếp có file tạm, metadata, kiểm tra byte count, integrity và retry.
- Kiểm tra bằng `curl`, Java `HttpClient` và Spring MVC, tránh giả định sai về auto-Range của framework.
- Xử lý xác thực, cache, redirect, lỗi I/O, ngắt stream và hành vi CDN phù hợp.

## 1. Bài toán: giữ 400 byte đầu của v7, tải phần còn lại của v7

Giả sử selected representation có đúng **1.000 byte** và validator mạnh là `ETag: "report-v7"`.

### 1.1. Lần GET đầu tiên bị gián đoạn

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Accept-Encoding: identity

```

Response bắt đầu:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report.bin"
Content-Length: 1000
ETag: "report-v7"
Accept-Ranges: bytes

[đáng lẽ 1000 byte của v7, nhưng kết nối ngắt sau 400 byte]
```

Đoạn trong ngoặc vuông là **chú thích**, không phải 1.000 byte thực. Client đã ghi được **400 byte hợp lệ** tại các offset **0–399**. Byte còn thiếu đầu tiên có vị trí **400**, không phải 399 hoặc 401.

Nếu byte nhận chưa được xác minh hoặc content coding đã bị thư viện tự giải nén, client phải làm rõ phần nào thực sự là **400 byte của selected representation** trước khi phát Range mới.

### 1.2. Tiếp tục với `Range` và `If-Range`

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "report-v7"
Accept-Encoding: identity

```

Client đang diễn đạt:

> Tôi đã có một phần của representation mang validator mạnh `"report-v7"`. Nếu selected representation hiện vẫn khớp validator này, hãy gửi phần từ byte 400 trở đi. Nếu không khớp, hãy gửi lại toàn bộ nội dung.

**Không có dấu `=` trong cú pháp `If-Range`**: nó chứa **một entity-tag** hoặc **một HTTP-date**, không phải danh sách các key/value.

### 1.3. Nhánh A: validator khớp, server xử lý Range

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 400-999/1000
Content-Length: 600
ETag: "report-v7"
Accept-Ranges: bytes

[đúng 600 byte còn lại của v7]
```

Khi server chọn phục vụ phạm vi, status `206` và `Content-Range` xác nhận:

- Byte đầu tiên được trả: **400**.
- Byte cuối cùng được trả: **999**.
- Tổng chiều dài selected representation: **1.000 byte**.
- Số byte response content của một range đơn: **600 byte** (`999 - 400 + 1`).

Client phải xác minh những giá trị đó, validator và dữ liệu thật nhận được **trước khi ghi đúng offset 400**. `If-Range` không đồng nghĩa “server chắc chắn sẽ trả `206`”; server vẫn có thể bỏ qua Range theo HTTP, resource có thể không hỗ trợ hoặc có điều kiện khác.

### 1.4. Nhánh B: validator không khớp, server gửi toàn bộ

Trong lúc gián đoạn, resource chuyển sang phiên bản v8:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1100
ETag: "report-v8"

[toàn bộ 1100 byte của v8]
```

Ở đây **`200 OK` là kết quả đúng với ý định của `If-Range`**: server bỏ qua phạm vi cũ và trả full representation mới. Client **không append** 1.100 byte v8 vào 400 byte v7; nó phải **thay thế file tạm** rồi cập nhật metadata/validator.

Server không cần trả `412 Precondition Failed` chỉ vì **`If-Range` không khớp**. Điểm khác biệt cốt lõi giữa `If-Range` và `If-Match` nằm ở đây.

### 1.5. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Client lưu N byte hợp lệ và strong ETag"] --> B["GET + Range: bytes=N- + If-Range"]
    B --> C["Server xác thực, kiểm tra quyền, chọn representation"]
    C --> D{"GET không có Range sẽ trả 200?"}
    D -- "Không" --> E["304 / 412 / 401 / 403 / 404 ..."]
    D -- "Có" --> F{"If-Range phù hợp validator hiện tại?"}
    F -- "Không" --> G["Bỏ qua Range → 200 full representation"]
    F -- "Có" --> H{"Server có xử lý Range?"}
    H -- "Không" --> G
    H -- "Có, phạm vi thỏa" --> I["206 + Content-Range + đúng byte"]
    H -- "Không thỏa / từ chối set" --> J["416 khi thích hợp"]
```

Sơ đồ là **mô hình suy luận**, không thay thế đầy đủ RFC hay parser thực. Nó nhấn mạnh `If-Range` được xét trong **GET có Range** và sau các preconditions bình thường. Một intermediary có thể tạo final response trước origin.

## 2. Cú pháp và ý nghĩa chính thức của `If-Range`

`If-Range` là một **HTTP request field**. Cú pháp có hai lựa chọn:

```text
If-Range: "report-v7"
If-Range: Wed, 21 Oct 2015 07:28:00 GMT
```

Đây là **hai request header ví dụ riêng biệt**, không đặt cả hai cùng lúc trong một request thật. Giá trị hợp lệ là **một entity-tag** hoặc **một HTTP-date**:

| Dạng | Ví dụ | Ý nghĩa |
|---|---|---|
| **Entity-tag mạnh** | `If-Range: "report-v7"` | So sánh validator mạnh của selected representation. |
| **HTTP-date** | `If-Range: Wed, 21 Oct 2015 07:28:00 GMT` | So sánh với validator ngày giờ theo quy tắc HTTP. |

### 2.1. Phải đi cùng `Range`

`If-Range` chỉ hữu ích khi client đồng thời có `Range`:

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
If-Range: "report-v7"

```

Trong request trên **không có `Range`**, nên origin phải **bỏ qua `If-Range`**. Nó không phải `If-None-Match`, không tự biến GET thành conditional GET trả `304`, cũng không buộc server chỉ gửi phần dữ liệu.

Nếu target resource không hỗ trợ Range, server cũng phải bỏ qua `If-Range` theo quy tắc HTTP.

### 2.2. Ý nghĩa giống một rẽ nhánh, không phải precondition thất bại

So sánh:

```text
Range: bytes=400-
If-Range: "report-v7"
```

- Khi validator phù hợp: có thể **xử lý Range** để trả phần thiếu.
- Khi validator không phù hợp: **bỏ qua Range** và phục vụ request GET như thông thường, thường là `200` full representation.

Không nên biến nhánh không khớp thành một `412` chỉ vì “có chữ If”. `412` là kết quả có thể có của những điều kiện khác như `If-Match` hoặc `If-Unmodified-Since`; `If-Range` được thiết kế để **tránh vòng request thứ hai** khi dữ liệu đã đổi.

### 2.3. `If-Range` không xác định vị trí byte

Vị trí vẫn nằm trong `Range`:

```http
Range: bytes=400-999
If-Range: "report-v7"
```

`If-Range` **không chứa offset**. Nó chỉ quyết định **có nên áp dụng Range lên selected representation hiện tại hay không**. Client vẫn phải kiểm tra `Content-Range` trong response `206` để biết phần nào thực sự được gửi.

### 2.4. Không phải cơ chế dành cho upload

`Range` có ngữ nghĩa chuẩn cho **GET**. Một request `POST`/`PUT` mang `If-Range` và `Range` không tự trở thành partial upload. Muốn upload tiếp, cần một giao thức có định nghĩa về session, offset, part IDs và quyền ghi. `If-Range` dành cho **lấy một phần representation qua HTTP**, không phải thay thế việc kiểm soát cập nhật file phía server.

## 3. Strong ETag là lựa chọn chính cho tải tiếp byte-accurate

ETag là một **opaque validator** do server cấp cho representation. Client không nên tự giải mã ý nghĩa bên trong hay tự suy rằng ETag phải là checksum SHA-256. Điều quan trọng với `If-Range` là **độ mạnh của validator** và việc nó phản ánh **đúng selected representation**.

### 3.1. Phân biệt ETag mạnh và yếu

```text
ETag: "report-v7"       # ví dụ strong entity-tag
ETag: W/"report-v7"     # ví dụ weak entity-tag
```

Các dấu `#` là **chú thích của bài học**, không phải dữ liệu header thực. `W/` đánh dấu **weak validator**.

| Validator | Có bảo đảm cho so sánh byte cần thiết khi `If-Range` không? | Có được client sinh `If-Range` từ đó? |
|---|---|---|
| `"report-v7"` (strong) | Có thể dùng **strong comparison** theo RFC, nếu server tạo đúng. | **Có**, khi client có partial representation tương ứng. |
| `W/"report-v7"` (weak) | Không đủ để bảo đảm byte chính xác. | **Không**. |
| Tên file `report.pdf` | Không phải HTTP validator. | **Không**. |
| Kích thước file = 1000 | Không chứng minh nội dung không đổi. | **Không**. |
| Hash client tự tạo nhưng server không chấp nhận làm ETag | Không phải validator server đã công bố. | **Không** được dùng làm `If-Range` ETag tùy ý. |

RFC yêu cầu client **không tạo `If-Range` mang weak ETag**. Khi server nhận entity-tag trong `If-Range`, nó phải **so sánh mạnh** với validator hiện tại của selected representation.

### 3.2. Strong comparison khác weak comparison

Một weak ETag có thể cho thấy hai representation **tương đương về ý nghĩa** dù byte không giống nhau. Nhưng khi tải tiếp, client cần byte **đúng vị trí và đúng phiên bản**.

Ví dụ hai tệp CSV chứa cùng dữ liệu nghiệp vụ nhưng thứ tự whitespace/line ending khác nhau. Chúng có thể được xem là tương đương ở một số trường hợp cache yếu, nhưng **byte offsets có thể khác**. Không nên ghép các byte dựa trên weak validator.

### 3.3. Strong ETag phải phản ánh biến thể

Một tài nguyên có thể có:

- Bản `Content-Encoding: identity`;
- Bản `Content-Encoding: gzip`;
- Biểu diễn theo `Accept`, `Accept-Language` hoặc tham số nghiệp vụ;
- File mới dù URI và filename không đổi.

Nếu octets khác nhau giữa hai selected representations, **strong validator dùng cho chúng cần bảo đảm phân biệt theo tiêu chí strong comparison**. Không lấy chung `ETag: "report-v7"` cho gzip và identity bytes nếu điều đó khiến client/cache hiểu sai rằng cùng một chuỗi byte có thể ghép được.

### 3.4. Tạo ETag từ nội dung hoặc object version

Server có thể xây strong ETag từ hash của selected representation hoặc một version ID đủ tin cậy để thay đổi mỗi lần byte đổi. Không có yêu cầu rằng value phải công khai thuật toán hash; HTTP coi ETag là **opaque**.

Ví dụ server lưu:

```json
{
  "fileId": "f-42",
  "objectVersion": "generation-0007",
  "sizeBytes": 1000,
  "httpStrongEtag": "\"report-v7\"",
  "selectedEncoding": "identity"
}
```

Đây là **metadata ứng dụng tự định nghĩa**. Nếu một object có thể bị ghi đè trong khi đang stream, version ID/ETag/size phải được buộc vào **snapshot hoặc bản bất biến** để không gửi header của v7 với body từ v8.

### 3.5. ETag cũng không phải chữ ký bảo mật hoặc quyền truy cập

Biết `ETag: "report-v7"` không cấp quyền xem file. ETag không phải credential. Ngay cả khi validator là hash có vẻ khó đoán, server vẫn phải xác thực và phân quyền theo principal/tenant/resource ID trước khi phục vụ bất kỳ byte nào.

## 4. `If-Range` có thể dùng HTTP-date — nhưng phải rất thận trọng

Cú pháp cũng cho phép:

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: Wed, 21 Oct 2015 07:28:00 GMT

```

### 4.1. Khi nào client được tạo `If-Range` chứa ngày?

Theo RFC 9110, client **không được tạo `If-Range` với HTTP-date** trừ khi:

1. Client **không có entity-tag** cho representation tương ứng.
2. Ngày giờ đó là **strong validator** theo quy tắc HTTP.

Vì vậy không nên lấy một `Last-Modified` bất kỳ rồi mặc định nó đủ chính xác. Một file có thể được sửa nhiều lần trong cùng một giây; timestamp có độ phân giải giây không phải lúc nào phân biệt được các thay đổi nội dung.

### 4.2. So sánh ngày chính xác, không phải “mới hơn”

Khi server nhận `If-Range` dưới dạng HTTP-date, quy tắc đánh giá là **exact match** với validator ngày của selected representation; không so sánh “ngày hiện tại nhỏ hơn hoặc bằng ngày client khai” như thể đó là `If-Unmodified-Since`.

| Client có | Có nên tạo `If-Range` từ nó? |
|---|---|
| Strong ETag `"v7"` | **Nên ưu tiên ETag**, nếu gắn với partial đã lưu. |
| Weak ETag `W/"v7"` | **Không** được dùng weak ETag cho `If-Range`. |
| Chỉ có `Last-Modified` nhưng không biết nó đủ mạnh | **Không tự động** dùng làm `If-Range`. |
| Không có ETag và có HTTP-date được xác định là strong validator | Có thể dùng dạng HTTP-date. |

### 4.3. Server vẫn phải đánh giá ngày nhận được đúng quy tắc

RFC quy định server dùng **exact match** khi đánh giá một HTTP-date trong `If-Range`, kể cả nếu date bản thân không đủ mạnh. Đây là quy tắc phía **server**; nó không cho phép client tự tạo date yếu bất chấp hạn chế ở mục 4.1.

Khi có điều kiện phù hợp, server có thể xử lý Range; nếu date không phù hợp, phải bỏ qua Range và xử lý full representation. Client không được xem một header date do mình tự làm tròn/đổi timezone thành bằng chứng cùng byte.

### 4.4. `Date` response khác `Last-Modified`

Đừng lấy `Date` của response (thời điểm thông điệp được tạo) rồi dùng như validator nội dung. `Last-Modified` mô tả thời điểm representation được sửa đổi, nhưng nó chỉ là strong validator trong những điều kiện thích hợp. `If-Range` dạng date phải phản ánh **validator của representation**, không phải đồng hồ hiện tại của client.

## 5. Phân biệt `If-Range` với những conditional request fields khác

Các tên header bắt đầu bằng `If-` rất dễ bị trộn lẫn. Chúng liên quan cùng mô hình validator nhưng trả lời các câu hỏi khác nhau.

| Request field | Câu hỏi chính | Kết quả khi không phù hợp |
|---|---|---|
| **`If-Range: "v7"`** + `Range` | “Nếu vẫn là v7, cho tôi những byte cần thiết; nếu không thì full.” | **Bỏ qua Range**, thường trả `200` full representation. |
| `If-Match: "v7"` | “Chỉ thực hiện request nếu validator khớp mạnh.” | Có thể **`412 Precondition Failed`**. |
| `If-None-Match: "v7"` với GET | “Nếu chưa thay đổi thì đừng gửi lại content.” | Khi khớp, có thể **`304 Not Modified`**. |
| `If-Unmodified-Since: <date>` | “Chỉ thực hiện nếu tài nguyên không đổi sau thời điểm đó.” | Có thể **`412`**. |
| `If-Modified-Since: <date>` với GET/HEAD | “Chỉ gửi content nếu đã sửa từ thời điểm đó.” | Có thể **`304`**. |

### 5.1. Vì sao `If-Match` kết hợp `Range` có thể tốn thêm lượt request?

Một client có partial v7 và gửi:

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Match: "v7"

```

Nếu file đã là v8, `If-Match` không khớp và server có thể trả **`412`**. Để lấy toàn bộ v8, client phải phát một GET mới. `If-Range` được thiết kế để **rút ngắn quy trình này**: validator không khớp thì bỏ qua Range và trả toàn bộ v8 trong chính lượt GET đó (nếu không có điều kiện/lỗi khác).

### 5.2. `If-None-Match` có thể khiến GET trả `304` trước Range

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-None-Match: "v7"

```

Nếu ETag vẫn là v7 và điều kiện cache phù hợp, server có thể trả `304 Not Modified` mà **không có response content**. Điều này **không giúp lấy byte 400 trở đi** khi client chỉ giữ 400 byte đầu. Do đó `If-None-Match` **không thay thế `If-Range`** trong downloader đang cần byte thiếu.

### 5.3. Thứ tự áp dụng preconditions

HTTP yêu cầu đánh giá những điều kiện request thông thường trước khi xử lý `Range`; `Range` chỉ được xét khi GET **nếu không có Range** sẽ dẫn tới `200 OK`. Vì vậy một request vừa có `Range` vừa có `If-None-Match` hoặc `If-Match` vẫn có thể kết thúc ở `304` hoặc `412`.

`If-Range` chỉ ra cách xử lý **Range ở giai đoạn sau**, không bỏ qua authentication, authorization hoặc những preconditions có thứ tự đánh giá ưu tiên.

### 5.4. Quy tắc chọn header cho từng mục tiêu

- Muốn **tải lại file nếu đã đổi**, nhưng **chỉ lấy phần thiếu nếu cùng phiên bản**: dùng **`Range` + `If-Range` với strong ETag**, khi server hỗ trợ.
- Muốn **tránh GET toàn file nếu cache có bản còn mới**: dùng `If-None-Match`/cơ chế cache phù hợp.
- Muốn **ngăn cập nhật bị ghi đè do version thay đổi**: dùng `If-Match` cho phương thức cập nhật theo contract.
- Muốn **tải byte bất kỳ của một object lớn**: dùng `Range`, nhưng vẫn phải kiểm tra validator/variant nếu cần ghép.

## 6. Đọc status khi client gửi `Range` và `If-Range`

Không được viết downloader chỉ biết một trạng thái `206`. Một request có `If-Range` không phù hợp có thể dẫn đến `200`; một Range không thể thỏa có thể dẫn đến `416`; preconditions khác hoặc lỗi bảo mật có thể cho status khác nữa.

### 6.1. `206 Partial Content`: trả một range đã được phục vụ

Một ví dụ số học có thể đối chiếu:

```text
Selected representation: 0123456789ABCDEF
Total bytes: 16
Client has already saved: 01234567  (8 byte đầu)
Strong ETag: "sixteen-v1"
```

Request:

```http
GET /examples/sixteen.txt HTTP/1.1
Host: api.example.test
Range: bytes=8-
If-Range: "sixteen-v1"
Accept-Encoding: identity

```

Response phù hợp nếu cùng representation:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=us-ascii
Content-Range: bytes 8-15/16
Content-Length: 8
ETag: "sixteen-v1"

89ABCDEF
```

Body `89ABCDEF` là **đúng 8 byte ASCII**, nối sau `01234567` sẽ thành `0123456789ABCDEF`. Tuy nhiên, trước khi nối, client phải kiểm tra:

1. **Status là `206`**.
2. `Content-Range` bắt đầu từ **8** và kết thúc ở **15**, tổng độ dài **16**.
3. Body thực nhận có đủ **8 byte**.
4. Selected representation và strong validator vẫn tương ứng.
5. Không có biến đổi content coding khiến byte nhận là chuỗi byte khác.

### 6.2. `200 OK`: không được append vào dữ liệu cũ

Ví dụ representation đã chuyển sang v2:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=us-ascii
Content-Length: 16
ETag: "sixteen-v2"

abcdefghijklmnop
```

Khi nhận `200`, body là toàn bộ 16 byte của v2. Nếu client append vào 8 byte v1, nó có 24 byte không phải một representation hợp lệ. Phải ghi thay thế/khởi tạo file tạm mới.

**`200` không chứng minh `If-Range` chắc chắn không khớp**: server cũng có thể bỏ qua Range vì không hỗ trợ hoặc không muốn xử lý request này. Điều client cần làm dựa trên **status thực nhận** vẫn là không append.

### 6.3. `416 Range Not Satisfiable`: validator có thể khớp nhưng offset ngoài file

Với file dài đúng 1.000 byte, client gửi:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=1000-
If-Range: "file-v7"

```

Nếu validator khớp nhưng không còn byte số 1000, server có thể trả:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

Đây **không phải** nhánh validator mismatch của `If-Range`. Nó nói yêu cầu Range không thể được phục vụ theo ngữ nghĩa Range trong tình huống này. Nếu server bỏ qua Range thay vì xử lý, `200` full representation vẫn có thể xảy ra.

Với `416`, client cần đối chiếu **total length, byte thực sự đã lưu, selected representation và integrity**. Không kết luận “đã tải xong” chỉ vì local file length cũng bằng 1.000.

### 6.4. `304 Not Modified` / `412 Precondition Failed` đến từ điều kiện khác

Nếu request có thêm `If-None-Match`, `If-Match` hoặc điều kiện khác và chúng quyết định response, client có thể nhận `304` hoặc `412` **trước bước xử lý Range**. `If-Range` một mình **không** phải nguyên nhân trực tiếp khiến validator mismatch trả `304` hoặc `412`.

### 6.5. `401`, `403`, `404` và lỗi truyền tải

Đăng nhập hết hạn có thể trả `401 Unauthorized`; không đủ quyền có thể là `403 Forbidden` hoặc `404 Not Found` theo chính sách; mất kết nối/TLS failure có thể **không mang HTTP status**. Không ghi body JSON lỗi hay bytes của response từ URL khác vào file tạm rồi coi nó là phần thiếu.

### 6.6. Bảng quyết định cho downloader

| Final response | Mục tiêu và ý nghĩa | Hành vi với file tạm |
|---|---|---|
| **`206` một range** | Một phần selected representation đã phục vụ. | Parse `Content-Range`, ETag/coding/body count; ghi **đúng offset**. |
| **`206` nhiều range** | Một `multipart/byteranges` chứa nhiều phần. | Parse mỗi part; không append nguyên MIME body. |
| **`200`** | GET trả toàn bộ selected representation. | **Replace/truncate** file tạm cũ, không append. |
| **`416`** | Range không được phục vụ. | So sánh `bytes */N`, validator và integrity; điều chỉnh hoặc tải lại. |
| **`304`** | Cache validator phù hợp; response không có content. | Không append. |
| **`412`** | Một precondition khác thất bại. | Không append; đánh giá lại điều kiện. |
| **`401`/`403`/`404`** | Auth/quyền/tài nguyên không sẵn có. | Dừng/đổi quyền hoặc báo lỗi, không ghi như file. |
| **Không nhận final response** | Transport/TLS/stream failure. | Giữ phần byte **đã xác minh**, retry có giới hạn. |

## 7. `If-Range` không thay thế việc tính phạm vi đúng

Ngay cả khi validator còn phù hợp, `Range` vẫn phải chỉ đến các byte **có thể phục vụ**. Client cần biết các dạng phạm vi sau.

### 7.1. Phạm vi đóng `bytes=first-last`

```http
Range: bytes=400-499
If-Range: "file-v7"
```

Nếu representation dài 1.000 byte và validator khớp, server có thể trả `Content-Range: bytes 400-499/1000`, gồm **100 byte**.

Công thức: `last - first + 1`, vì hai đầu **đều được tính**. Byte range bắt đầu từ offset 0, không phải 1.

### 7.2. Phạm vi mở `bytes=first-`

```http
Range: bytes=400-
If-Range: "file-v7"
```

Nếu representation dài 1.000 byte, đoạn có thể phục vụ là **400–999**, dài **600 byte**. Đây là dạng hợp lý để tiếp tục khi client đã giữ đúng một **prefix liên tục** dài 400 byte.

### 7.3. Suffix range `bytes=-length`

```http
Range: bytes=-200
If-Range: "file-v7"
```

Với 1.000 byte, suffix request tương ứng **800–999**, không phải 200–999. Nếu file chỉ dài 150 byte, suffix dài 200 có thể cho **toàn bộ 150 byte** khi server xử lý. `bytes=-0` không yêu cầu một byte nào.

### 7.4. Range kết thúc vượt file

```http
Range: bytes=900-1200
If-Range: "file-v7"
```

Với file 1.000 byte, phạm vi giao là **900–999**, gồm **100 byte**. Server có thể kẹp last vào `N - 1`. Một server không nhất thiết trả `416` chỉ vì chỉ số last trong request vượt cuối, miễn còn ít nhất một đoạn có thể phục vụ.

### 7.5. Range bắt đầu ngoài file

```http
Range: bytes=2000-
If-Range: "file-v7"
```

Nếu representation dài 1.000 byte và validator khớp, không có byte số 2000; `416` là một kết quả có thể phù hợp. Nếu validator **không khớp**, `If-Range` khiến Range được bỏ qua và server thường trả full `200` nếu request GET bình thường thành công.

### 7.6. Có nhiều ranges

```http
Range: bytes=0-9,100-109
If-Range: "file-v7"
```

Nếu validator còn phù hợp và server đáp ứng cả hai khoảng, response có thể là `206` với `Content-Type: multipart/byteranges; boundary=...`:

```text
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=ExampleRangeBoundary
ETag: "file-v7"

--ExampleRangeBoundary
Content-Type: application/octet-stream
Content-Range: bytes 0-9/1000

[10 byte vị trí 0..9]
--ExampleRangeBoundary
Content-Type: application/octet-stream
Content-Range: bytes 100-109/1000

[10 byte vị trí 100..109]
--ExampleRangeBoundary--
```

Đây là **sơ đồ cấu trúc**, không phải byte stream MIME hoàn chỉnh; các dòng trong ngoặc là chú thích, còn MIME thực dùng CRLF và part bodies đúng byte. `Content-Range` nằm **trong từng part**, không gộp thành một khoảng cấp response ngoài. `Content-Length` cấp ngoài nếu có phải tính cả boundary/part headers.

**`multipart/byteranges` khác `multipart/form-data` của upload.** Một phần download range dùng `Content-Range` để xác định offset, không dùng `Content-Disposition: form-data; name="file"` để định nghĩa form field.

### 7.7. Server có thể bỏ qua Range hoặc từ chối tập quá phức tạp

Nếu client yêu cầu hàng trăm khoảng nhỏ/chồng lấn, server có thể áp giới hạn, gộp các khoảng gần nhau, bỏ qua Range hoặc từ chối tập không hợp lý theo HTTP semantics. **`If-Range` khớp không phải một lệnh buộc server phải phục vụ mọi phạm vi**.

## 8. Selected representation và content coding: cùng URL chưa chắc cùng byte

Một URL có thể phục vụ nhiều biến thể tùy các request fields. Cần xác định selected representation **trước khi** dùng byte offsets.

### 8.1. Identity và gzip có những byte khác nhau

Ví dụ một tài nguyên văn bản:

| Biểu diễn | `Content-Type` | `Content-Encoding` | Độ dài giả định |
|---|---|---|---:|
| Identity | `text/plain; charset=utf-8` | Không có | 1.000 byte |
| Gzip | `text/plain; charset=utf-8` | `gzip` | 420 byte |

Với `Range: bytes=400-`:

- Trong **identity representation**, còn 600 byte (400–999).
- Trong **gzip representation**, còn 20 byte (400–419).

Nếu client đã ghi **400 byte identity** mà server chọn **gzip** khi resume, nhận 20 byte gzip **không giúp hoàn thiện 1.000 byte identity**. Nó sẽ làm hỏng file dù status có là `206`.

### 8.2. `Content-Encoding` khác `Content-Type`

`Content-Type` nói representation là text, PDF, ảnh hoặc ZIP. `Content-Encoding: gzip` là một **HTTP content coding** áp dụng cho representation. Byte ranges đối với representation đã content-encode được tính trên **byte đã áp dụng content coding**, không phải byte text sau giải nén.

Một file ZIP với `Content-Type: application/zip` không tự có `Content-Encoding: gzip` chỉ vì nó là định dạng nén. Đừng trộn định dạng file với content coding khi tính offset.

### 8.3. Dùng `Accept-Encoding: identity` khi cần raw bytes nhất quán

Một downloader có thể gửi:

```http
GET /files/archive.zip HTTP/1.1
Host: api.example.test
Accept-Encoding: identity
Range: bytes=400-
If-Range: "archive-v7"

```

Trường này diễn đạt ý định nhận representation **không áp thêm content coding**, giúp đơn giản hóa việc lưu byte. Nhưng client phải kiểm tra **response thực**: `Content-Encoding`, ETag, `Content-Range` và có proxy/CDN nào làm thay đổi nội dung không. Không coi gửi `identity` là một bảo đảm tuyệt đối rằng mọi hop sẽ đáp ứng đúng như kỳ vọng.

### 8.4. Thư viện HTTP có thể tự giải nén

Một số HTTP clients tự động giải mã gzip/br trước khi ứng dụng nhận byte. Nếu dùng số byte **đã giải nén** làm offset cho request Range trên **representation đã nén**, phép ghép sẽ sai.

Đặc biệt, một response gzip partial có thể không phải một gzip stream độc lập có thể giải nén từ byte giữa chừng. Nếu ứng dụng cần tải tiếp byte-accurate, phải kiểm soát cơ chế content coding và byte nào đang được ghi xuống file tạm.

### 8.5. `Vary` và content negotiation

Nếu server thay đổi representation theo `Accept-Encoding`, response thường cần `Vary: Accept-Encoding` thích hợp để cache phân biệt các biến thể. Tương tự, `Vary: Accept` hoặc `Vary: Accept-Language` có thể cần khi những field đó ảnh hưởng lựa chọn representation.

`Vary` giúp cache chọn response đúng, nhưng **không thay thế ETag mạnh hoặc kiểm tra integrity**. Một CDN cũng không được trộn các partial slices có validator/variant khác nhau chỉ vì cùng URL.

### 8.6. ETag mạnh cho biến thể và byte content

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "guide-gzip-v3"

[representation đã gzip]
```

Client không được lấy các byte của `"guide-gzip-v3"` để nối với một file tạm của `"guide-identity-v3"`. Hai giá trị ETag chỉ mang ý nghĩa khi **server công bố nhất quán**; client không tự đặt lại tag theo tên file hoặc ngày tháng.

## 9. Thiết kế trạng thái tải tiếp phía client

Một file tạm duy nhất như `report.part` không chứa đủ ngữ cảnh để biết byte nào thực sự đang được lưu. Một downloader nên lưu **metadata gắn với phần byte đã xác minh**.

### 9.1. Mô hình metadata tối thiểu

Ví dụ JSON **do ứng dụng thiết kế**, không phải cấu trúc HTTP bắt buộc:

```json
{
  "resourceUrl": "https://api.example.test/v1/files/f-42/download",
  "selectedEncoding": "identity",
  "strongEtag": "\"report-v7\"",
  "expectedTotalBytes": 1000,
  "verifiedPrefixBytes": 400,
  "temporaryFile": "f-42.part",
  "integrityAlgorithm": "SHA-256",
  "expectedDigest": null
}
```

Ở đây:

- `resourceUrl` hoặc object ID cho biết resource đang tải; nếu redirect, cần nhận diện representation cuối.
- `selectedEncoding` ghi lại cách content coding khi những byte đã lưu được lấy.
- `strongEtag` là validator server thực sự cấp.
- `expectedTotalBytes` nếu biết là tổng chiều dài của **selected representation**.
- `verifiedPrefixBytes` chỉ đếm một **prefix liên tục đã được ghi và kiểm tra**, không phải tổng các khoảng rải rác.
- `temporaryFile` là tên/đường dẫn **do client kiểm soát**, không lấy raw filename nguy hiểm từ response.
- `expectedDigest` có thể được lấy từ một manifest hoặc contract riêng khi có cơ chế integrity đáng tin cậy; ở đây `null` biểu thị chưa có digest.

Không dùng `Content-Disposition: filename="report.pdf"` làm bằng chứng rằng dữ liệu local thuộc đúng representation, hay dùng filename để xác định phiên bản.

### 9.2. Các bước tải tiếp một prefix liên tục

**Bước 1 — GET ban đầu.** Client nhận response `200`, đọc `Content-Type`/`Content-Encoding`/`Content-Length` và strong ETag (nếu có), ghi byte vào file tạm. Nếu kết nối đứt, xác định **số byte thực đã ghi thành công**.

**Bước 2 — Xác minh trạng thái.** Kiểm tra file tạm vẫn có phần prefix hợp lệ, metadata khớp, không có writer khác làm thay đổi nó. Không tính offset từ số byte *đã dự kiến* trong progress UI.

**Bước 3 — Gửi request resume.** Nếu có strong validator phù hợp:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "report-v7"
Accept-Encoding: identity

```

**Bước 4 — Rẽ nhánh theo status.** Với `206`, phân tích `Content-Range` và xác minh offset/byte count/representation. Với `200`, coi toàn body là file mới, không append. Với `416`, đối chiếu size/validator; với lỗi auth hoặc transport, xử lý riêng.

**Bước 5 — Commit an toàn.** Sau khi có đủ byte và kiểm tra integrity theo hợp đồng, rename/commit file tạm thành file download hoàn chỉnh. Không xuất hiện file “đã tải xong” chỉ vì response headers nói sẽ gửi đủ byte.

### 9.3. Kiểm tra `Content-Range` trước khi ghi vào offset

Với `Range: bytes=400-` của representation 1.000 byte, phản hồi mong muốn khi validator phù hợp:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 400-999/1000
Content-Length: 600
ETag: "report-v7"

[600 byte]
```

Client cần kiểm tra:

1. Unit là `bytes`, không phải đơn vị khác.
2. `first = 400` chính xác bằng byte đầu còn thiếu.
3. `last = 999` và `total = 1000` hợp lệ: `0 <= first <= last < total`.
4. Body có đúng **600 byte** khi kết nối hoàn thành.
5. Validator/representation variant/coding phù hợp với file tạm.
6. Không có malformed headers hoặc redirect làm thay đổi resource đích ngoài chính sách.

**Không tự động ghi vào offset 400** chỉ vì status là `206`, bởi một `Content-Range` khác với dự kiến, multi-range body hoặc một lỗi ở origin có thể khiến byte bị ghi sai.

### 9.4. `416` khi offset trùng chiều dài — chưa chắc thành công

Nếu client đã lưu 1.000 byte, `Range: bytes=1000-` có thể cho:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

Điều này **chưa chứng minh** local file đúng:

- Tệp local có thể có 1.000 byte nhưng đã ghi lặp 20 byte và thiếu 20 byte khác.
- Selected representation có thể cùng chiều dài nhưng khác nội dung/ETag.
- Byte đã lưu có thể là dữ liệu sau HTTP decompression, trong khi offset request tính theo byte đã content-encode.
- File tạm có thể chưa được flush hoặc có lỗi I/O.

Client nên kiểm tra strong ETag, variant, expected length và digest/checksum nếu có, hoặc tải lại/kiểm tra trạng thái theo contract.

### 9.5. `200` có thể xuất hiện ngay cả khi ETag còn phù hợp

Server **được phép bỏ qua Range** theo HTTP semantics. Vì vậy, khi nhận `200` không cần kết luận file chắc chắn đã đổi. Hành vi đúng **vẫn là xử lý full representation** và thay file tạm hoặc tải vào file mới.

### 9.6. Retry có giới hạn và idempotency của GET

GET được thiết kế là phương thức **safe**; retry GET sau lỗi truyền tải thường hợp lý hơn retry POST upload, nhưng client vẫn nên giới hạn số lần, backoff và giữ trạng thái integrity. Không tạo vòng retry vô hạn khi Range liên tục không thỏa hoặc server luôn trả `200`.

### 9.7. Tải nhiều đoạn song song

Nếu downloader yêu cầu nhiều ranges qua các GET độc lập:

- Mỗi đoạn phải gắn với **cùng selected representation và strong validator**.
- Mỗi worker ghi vào **offset riêng** và không đè nhau.
- Khi bất kỳ worker nào nhận `200` hoặc validator thay đổi, cần đánh giá lại **toàn bộ kế hoạch**; không ghép partials từ hai phiên bản.
- Chỉ publish khi tất cả đoạn đã được điền, không có lỗ hổng hoặc xung đột và integrity đạt.
- Hạn chế số request/đọc ngẫu nhiên để không gây quá tải origin/CDN.

`If-Range` hỗ trợ consistency theo từng request, nhưng **client vẫn phải điều phối đồng bộ** giữa các worker tải song song.

## 10. Thực hành `curl`: nhìn rõ `206` hay `200`

Ví dụ dùng endpoint thử nghiệm **giả định do bạn sở hữu** tại `http://localhost:8080/files/example.bin`. Không có giả định server đó đang chạy. Để kiểm chứng chính xác, tạo một file test bất biến có chiều dài biết trước và ETag được server trả.

### 10.1. Xem metadata ban đầu bằng HEAD

```bash
curl --http1.1 -I \
  'http://localhost:8080/files/example.bin'
```

HEAD có thể trả `Content-Type`, `Content-Length`, `ETag` và `Accept-Ranges`, nhưng **không gửi response content**. Nếu `Content-Length` xuất hiện trong HEAD, nó phải phù hợp với số byte content của GET tương ứng theo quy tắc HTTP; không phải body của HEAD.

**Không giả định vắng mặt `Accept-Ranges` đồng nghĩa không hỗ trợ Range**. Server có thể xử lý range mà không quảng bá trước; status GET thật mới quyết định.

### 10.2. Tải một đoạn, tách headers khỏi binary output

```bash
curl --http1.1 \
  -r 0-399 \
  -D - \
  -o ./first-400.bin \
  'http://localhost:8080/files/example.bin'
```

`-r 0-399` tương ứng `Range: bytes=0-399`. `-D -` in headers ra stdout, còn `-o` lưu **response body** vào tệp. Nếu server trả `206` với `Content-Range: bytes 0-399/1000`, body đúng sẽ dài 400 byte; nếu trả `200`, tệp có thể chứa toàn representation.

Không dùng `-i -o ./first-400.bin` rồi mặc định file binary không chứa header. Dùng `-D -`/`--dump-header -` để tách headers và content.

### 10.3. Tải tiếp với `If-Range`

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "report-v7"' \
  -H 'Accept-Encoding: identity' \
  -D - \
  -o ./resume-response.bin \
  'http://localhost:8080/files/example.bin'
```

Đoạn này **chỉ gửi request và lưu response**. Nó chưa tự phân nhánh `206`/`200` và **không tự append**. Hãy quan sát status cùng `Content-Range`, `ETag`, byte count trước khi quyết định ghép với file đã có.

### 10.4. Thử validator cố ý không còn phù hợp

Trên server test của bạn, dùng một ETag giả định đã cũ:

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "stale-version"' \
  -D - \
  -o ./stale-result.bin \
  'http://localhost:8080/files/example.bin'
```

Nếu `If-Range` được server đánh giá theo chuẩn và validator không khớp, nó sẽ **bỏ qua Range**; khi GET bình thường thành công, bạn có thể nhận **`200` full representation**. Đừng mong đợi `412` chỉ vì validator ở `If-Range` đã cũ.

### 10.5. Thử offset vượt cuối

```bash
curl --http1.1 \
  -H 'Range: bytes=2000-' \
  -H 'If-Range: "report-v7"' \
  -D - \
  -o ./beyond-end-result.bin \
  'http://localhost:8080/files/example.bin'
```

Với representation 1.000 byte và validator thực sự khớp, server xử lý Range có thể trả `416` kèm `Content-Range: bytes */1000`. Nếu validator không khớp hoặc Range bị bỏ qua, `200` full response cũng có thể xảy ra.

### 10.6. Thử multi-range cùng `If-Range`

```bash
curl --http1.1 \
  -H 'Range: bytes=0-9,100-109' \
  -H 'If-Range: "report-v7"' \
  -D - \
  -o ./multipart-result.body \
  'http://localhost:8080/files/example.bin'
```

Nếu server đáp ứng hai phạm vi, response có thể có `Content-Type: multipart/byteranges`. File output chứa **toàn bộ MIME structure**, không chỉ 20 byte raw của hai đoạn. Cần parser nhận diện boundary, `Content-Range` từng part và định vị byte đúng.

### 10.7. Kiểm tra date-based `If-Range`

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: Wed, 21 Oct 2015 07:28:00 GMT' \
  -D - \
  -o ./date-range-result.bin \
  'http://localhost:8080/files/example.bin'
```

Đây là **bài thử cú pháp**. Trong một downloader thật, chỉ tạo date-based `If-Range` khi **không có ETag** và date đủ mạnh theo RFC. Một ngày bất kỳ trong ví dụ **không chứng minh** phù hợp với file của bạn.

### 10.8. Redirect qua object storage

```bash
curl --http1.1 -L \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "report-v7"' \
  -D - \
  -o ./redirected-download.bin \
  'http://localhost:8080/v1/files/f-42/download'
```

`-L` yêu cầu curl theo redirect, nhưng **đừng mặc định** redirect sang origin khác vẫn giữ đúng Range, If-Range, authorization và selected representation như origin ban đầu. Kiểm tra response cuối, policy chuyển headers của client, signed URL và ETag của object storage. Không đưa token thật vào lệnh/log chia sẻ.

## 11. Java `HttpClient`: kiểm tra status trước khi ghi file

Trong Java 11+, `java.net.http.HttpClient` cho phép tự gửi `Range` và `If-Range`, đọc response status và headers. Một ví dụ **dành cho file test nhỏ**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class IfRangeProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("http://localhost:8080/files/example.bin"))
                .header("Range", "bytes=400-")
                .header("If-Range", "\"report-v7\"")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        String contentRange = response.headers()
                .firstValue("Content-Range")
                .orElse("(absent)");
        String etag = response.headers()
                .firstValue("ETag")
                .orElse("(absent)");
        String coding = response.headers()
                .firstValue("Content-Encoding")
                .orElse("(identity or unspecified)");

        System.out.println("Status: " + status);
        System.out.println("Content-Range: " + contentRange);
        System.out.println("ETag: " + etag);
        System.out.println("Content-Encoding: " + coding);
        System.out.println("Received bytes: " + response.body().length);

        if (status == 206) {
            System.out.println(
                    "Partial response: verify headers before append");
        } else if (status == 200) {
            System.out.println(
                    "Full representation: replace prior partial file");
        } else {
            System.out.println(
                    "Do not append: handle this status separately");
        }
    }
}
```

Ví dụ này **không thực hiện append** vì thiếu bước kiểm tra `Content-Range`, variant, validator và integrity. `BodyHandlers.ofByteArray()` giữ toàn bộ body trong RAM: nếu server trả `200` full file thay vì `206`, một file lớn có thể gây memory pressure. Chỉ dùng cho tài nguyên thử nghiệm nhỏ; production cần cách streaming/bounded file output.

### 11.1. Không coi mọi `2xx` là “các byte còn thiếu”

Đoạn mã như:

```java
// KHÔNG ĐỦ AN TOÀN cho một HTTP downloader có resume.
if (response.statusCode() >= 200 && response.statusCode() < 300) {
    append(response.body());
}
```

sẽ sai với `200` full representation, `206 multipart/byteranges`, hoặc những 2xx khác theo API. **Chỉ ghi khi metadata và phạm vi thực nhận đã được xác minh**.

### 11.2. Cần parser `Content-Range` có kiểm tra số học

Với một `206` đơn phạm vi, quy trình logic:

```text
if status == 206 and selected response is single-range:
    read Content-Range as "bytes first-last/total"
    validate unit == bytes
    validate first >= 0, last >= first
    if total known: validate last < total
    validate first == verifiedPrefixBytes (or expected offset)
    validate body bytes == last - first + 1
    validate representation version / strong ETag / content coding
    then write the bytes to the validated offset
else if status == 200:
    store response as a new full representation
else if status == 416:
    inspect Content-Range bytes */total, validator and local state
else:
    handle auth, preconditions, cache or transport error
```

Đây là **pseudocode để học**, không phải bộ parser chuẩn dùng ngay: chưa xử lý số nguyên quá lớn, multiple ranges, HTTP-date, selected variant bị đổi, streaming bị ngắt và không có body ở `304`. Đừng tự tách header bằng `split("-")` rồi bỏ qua các ràng buộc khác.

### 11.3. Mô hình trạng thái cho downloader

Có thể dùng một state machine:

```mermaid
stateDiagram-v2
    [*] --> New
    New --> Downloading: GET
    Downloading --> PartialSaved: Đứt kết nối, ghi được N byte hợp lệ
    PartialSaved --> ResumeRequested: Range + If-Range
    ResumeRequested --> Downloading: 206, validate và ghi tiếp
    ResumeRequested --> Replacing: 200 full representation
    ResumeRequested --> Rechecking: 416 hoặc status khác
    Replacing --> Downloading: Bắt đầu file tạm mới
    Rechecking --> ResumeRequested: Còn byte, offset/validator hợp lệ
    Rechecking --> Failed: Không thể đồng bộ
    Downloading --> Completed: Full data + integrity PASS
    Completed --> [*]
    Failed --> [*]
```

Đây là **mô hình đơn giản hóa**; một phần mềm thực còn xử lý timeout, cancel, re-authentication, retry budget, tự động giải nén, disk quota và crash recovery.

### 11.4. Mỗi request thành công chưa chắc file đã an toàn trên đĩa

Một `206` có thể kết thúc giữa chừng vì I/O hoặc kết nối reset; nếu server đã gửi headers, nó không thể thay status thành `500` trong cùng response. Client phải:

1. Đếm **byte thực sự ghi thành công**.
2. Flush hoặc đồng bộ metadata/file tạm theo nhu cầu độ bền.
3. Không coi `Content-Length` là số byte đã chắc chắn nhận được.
4. Kiểm tra integrity nếu có manifest/checksum.
5. Giữ hoặc loại bỏ phần dở theo trạng thái xác minh và tính lại offset lần sau.

## 12. Spring Boot/Spring MVC: phục vụ Range và validator nhất quán

Ở phía server Java, một download endpoint phải xác định **tệp nào** caller được xem **trước khi** quyết định byte ranges. `If-Range` không giải quyết authorization hoặc path traversal.

### 12.1. Endpoint `Resource` có strong ETag

Ví dụ Spring Boot 3/Spring MVC:

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record DownloadAsset(
        Path serverControlledPath,
        String safeAsciiFilename,
        MediaType verifiedMediaType,
        String strongEtag) {
}

@RestController
@RequestMapping("/v1/files")
class DownloadController {
    private final DownloadCatalog catalog;

    DownloadController(DownloadCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id) {
        // Phân quyền theo object ID và principal trước khi đọc file.
        // ID và original filename không được biến thành filesystem path.
        DownloadAsset asset = catalog.findAuthorizedDownload(id);
        Resource content =
                new FileSystemResource(asset.serverControlledPath());

        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(asset.safeAsciiFilename())
                .build();

        return ResponseEntity.ok()
                .contentType(asset.verifiedMediaType())
                .eTag(asset.strongEtag())
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .header("Accept-Ranges", "bytes")
                .body(content);
    }
}
```

`DownloadCatalog` là **service giả định của ứng dụng**, không phải class có sẵn trong Spring. Nó phải kiểm tra authentication, tenant/object authorization, storage root, loại file, quyền đọc và strong validator. Tệp cần ổn định trong lúc streaming: tránh gửi ETag/size của v7 với byte từ v8.

### 12.2. Có tự xử lý `If-Range` trong mọi Spring version không?

**Không được mặc định có.** Spring MVC có cơ chế xử lý byte-range cho một số kiểu return value `Resource`/`ResponseEntity<Resource>`, thường khi response status ban đầu là `200` và resource hỗ trợ đọc/đo độ dài. Tuy nhiên cách xử lý `If-Range`, conditional request, multi-range và thứ tự framework can thiệp **phải được kiểm chứng ở phiên bản đang triển khai**.

| Loại response | Điều phải kiểm tra |
|---|---|
| `FileSystemResource` | Resource có thể mở lại/đọc theo offset, độ dài chính xác; cơ chế MVC Range có được kích hoạt? |
| `InputStreamResource` | Có thể chỉ đọc một lần; không phải mọi Range converter đều hỗ trợ. |
| `StreamingResponseBody` | Không mặc định tự xử lý Range; cần logic riêng hoặc tầng khác đảm nhiệm. |
| `ResponseEntity<byte[]>` | Không tự suy framework sẽ chuyển thành `206` chỉ vì body là byte array. |
| `ResourceRegion`/`HttpRange` | Có thể hỗ trợ xử lý các vùng ở tầng framework khi cấu hình đúng. |
| Object storage / CDN | Chặng nào phát `206`/`200`/`416` và đánh giá `If-Range`? |

**Chỉ gắn `Accept-Ranges: bytes` không bảo đảm endpoint thật sự xử lý đúng `If-Range`.** Cần integration tests cho trường hợp validator đúng và sai.

### 12.3. Quy tắc phía origin khi tự xử lý

Nếu ứng dụng tự hiện thực thay vì dựa vào message converters/framework, logic **khái niệm** phải:

```text
authenticate + authorize caller for object ID
select a stable representation and strong ETag
evaluate normal HTTP preconditions
if GET without Range would not be 200:
    return that result (such as 304, 412, 403, 404)

if there is no supported Range request:
    return normal full 200 response

if If-Range is present:
    compare against current selected representation:
        entity-tag -> strong comparison
        HTTP-date -> exact validator-date match
    if it does not match:
        ignore Range and return full 200

validate Range syntax, limits and satisfiability
if no range can be served or unacceptable range set:
    respond 416 when appropriate, with "Content-Range: bytes */N"
else if a single interval is being returned:
    respond 206 with "Content-Range: bytes first-last/N"
    stream exactly those bytes
else:
    respond 206 multipart/byteranges with Content-Range in each part
```

Đây là **pseudocode**, không phải HTTP server implementation đầy đủ. Trong RFC, các trường khác như `If-Match`, `If-None-Match`, `If-Unmodified-Since` có thứ tự xử lý cụ thể; không chỉ dùng ba dòng if tùy ý. **Server phải bỏ qua `If-Range` nếu request không có `Range` hoặc resource không hỗ trợ Range**.

### 12.4. Vì sao không tự gắn `206` khi vẫn gửi toàn file?

Ví dụ không đúng:

```java
// SAI: chưa cắt đúng bytes, không có Content-Range hợp lệ.
return ResponseEntity.status(206).body(content);
```

`206` là lời khẳng định response chứa **một hoặc nhiều phần đã xác định** của selected representation. Nếu gửi nguyên Resource nhưng dùng status `206` tùy tiện, client có thể append nhầm toàn file. Với Range đơn phải có `Content-Range` và byte count đúng; với nhiều ranges phải có `multipart/byteranges` đúng cấu trúc hoặc một cách đáp ứng hợp lệ khác.

### 12.5. Integration tests tối thiểu

| Request/test | Kỳ vọng phải xác minh |
|---|---|
| GET không `Range` | `200` full, media type và strong ETag đúng. |
| GET `Range: bytes=0-0` | Nếu hỗ trợ, `206` với 1 byte và `Content-Range`. |
| GET `Range: bytes=400-` + `If-Range: "v7"` với file v7 | `206` nếu server xử lý Range, đúng offset và byte count. |
| Cùng Range/If-Range nhưng file đổi sang v8 | **`200` full** khi validator mismatch. |
| `If-Range: W/"v7"` | Không được xem weak tag là match theo strong comparison. |
| `If-Range` chứa date hợp lệ và strong | So sánh theo date validator đúng quy tắc. |
| `If-Range` với date không khớp | Bỏ qua Range; thường `200`. |
| Chỉ có `If-Range`, không `Range` | Không áp If-Range; GET thông thường. |
| `Range: bytes=1000-` và validator khớp | Nếu xử lý Range, `416` kèm `bytes */1000` khi thích hợp. |
| `Range` sai cú pháp hoặc unit lạ | Không đánh đồng mọi lỗi với `416`. |
| `Range` nhiều khoảng | `206 multipart` đúng part headers hoặc chính sách fallback rõ. |
| Có `If-None-Match` khớp + Range | `304` theo preconditions, không gửi byte để append. |
| Có `If-Match` thất bại + Range | `412` theo preconditions, không append. |
| Gzip và identity variants | ETag/Range/Content-Encoding nhất quán theo selected representation. |
| File đổi giữa lúc stream | Không phục vụ byte của v8 dưới metadata v7. |
| Caller không được phép | Không trả bất kỳ byte hoặc size/ETag nhạy cảm nào. |

**Không chỉ test controller bằng cách gọi Java method trực tiếp**; việc xử lý Range có thể nằm ở message converter, servlet container, reverse proxy hoặc CDN. Cần ít nhất một test HTTP thật trên đường đi dự định triển khai.

## 13. Cache và `If-Range`: tránh trộn partial responses

Một HTTP cache hoặc CDN có thể giữ một phần representation đã tải. Nhưng **cùng URI, cùng filename hay cùng chiều dài không đồng nghĩa cùng byte**.

### 13.1. Hai mảnh của cùng strong ETag

```text
Slice A: bytes 0-399/1000,   ETag "report-v7"
Slice B: bytes 400-999/1000, ETag "report-v7"
```

Khi có đủ điều kiện trong HTTP Caching, hai slices cùng selected representation/strong validator có thể được kết hợp để phục vụ nội dung đầy đủ. Cache phải tuân thủ quy tắc cacheability, freshness, `Vary` và combining partial responses.

### 13.2. Không ghép hai strong ETag khác nhau

```text
Slice A: bytes 0-399/1000,   ETag "report-v7"
Slice B: bytes 400-999/1000, ETag "report-v8"
```

Không thể ghép chỉ vì tổng offset vừa đúng 1.000 byte. File cuối có thể không tương ứng với v7 hay v8.

### 13.3. `If-Range` khác `If-None-Match` trong chiến lược cache

`If-None-Match` phù hợp khi client/cache **đã có representation đầy đủ** và muốn tránh tải lại nếu chưa thay đổi. `If-Range` phù hợp khi client **chỉ có một phần** và muốn lấy các byte còn thiếu nếu version còn phù hợp.

Một response `304` không chứa byte mới để hoàn thành file tạm. Một response `200` sau `If-Range` mismatch chứa toàn representation mới, giúp tránh cần thêm request.

### 13.4. `Cache-Control` không bị vô hiệu bởi `attachment`

`Content-Disposition: attachment` gợi ý tải file nhưng **không ngăn caching**. Với tài liệu riêng tư:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
Cache-Control: no-store
ETag: "invoice-v7"

[byte PDF riêng tư]
```

`no-store` hạn chế cache lưu response theo HTTP; `private` có ngữ nghĩa khác, cho phép private cache trong những điều kiện phù hợp. Cần cân nhắc UX tải tiếp với chính sách cache và mức độ nhạy cảm. **ETag và kích thước tài nguyên cũng có thể là metadata nhạy cảm**, không nên công bố trước khi kiểm tra quyền.

### 13.5. Shared cache và authorization

Response có `Authorization` đi kèm có các quy tắc riêng đối với shared caches. Không tự thêm `Cache-Control: public` cho file cá nhân chỉ để giúp resume, hoặc giả định CDN luôn tuân thủ phân tách tenant nếu cache key/configuration bị thiết kế sai. Download theo Range phải có policy xuyên suốt các chặng.

## 14. CDN, redirect và các phiên bản HTTP

### 14.1. Một lượt `If-Range` có thể được xử lý ở edge

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Edge
    participant O as Java origin
    C->>E: GET + Range: bytes=400- + If-Range: "v7"
    alt Edge có representation v7 hợp lệ
        E-->>C: 206 + Content-Range + byte của v7
    else Edge cần origin hoặc revalidation
        E->>O: GET/revalidate theo cache và Range policy
        O-->>E: 200 / 206 / 304 / 416 ...
        E-->>C: Response cuối nhất quán với selected representation
    end
```

Edge có thể phục vụ partial responses từ cache, quyết định Range theo policy hoặc chuyển về origin. Không thể suy rằng **backend controller đã chạy** chỉ vì client nhận `206` hay `200`.

Khi debug, có thể xem `Via`, `Cache-Status` nếu có, correlation IDs và log origin/CDN. Đừng tin một custom header không được bảo vệ như chứng cứ tuyệt đối; cần đối chiếu đường đi thực.

### 14.2. HTTP/1.1, HTTP/2, HTTP/3 giữ cùng ngữ nghĩa

| Đặc điểm | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status | `HTTP/1.1 206 Partial Content` | `:status: 206` | `:status: 206` |
| Request fields | Dòng header text trên wire | Header block HPACK | Header block QPACK |
| Content framing | HTTP/1.1 framing, có thể chunked khi phù hợp | DATA frames trên stream | DATA frames trên QUIC stream |
| `Range` + `If-Range` | Cùng ngữ nghĩa HTTP | Không đổi | Không đổi |
| `Content-Range` và `206` | Cùng ý nghĩa byte offsets | Không đổi | Không đổi |
| Multi-range | MIME `multipart/byteranges` | Vẫn MIME body | Vẫn MIME body |

**Đừng nhầm HTTP/2 DATA frame hoặc HTTP/1.1 chunk với byte-range interval.** Framing quyết định cách truyền content; Range mô tả vị trí **trong selected representation**.

### 14.3. Redirect tới signed download URL

Ứng dụng có thể cấp một redirect tới object storage có URL chữ ký ngắn hạn:

```text
GET /v1/files/f-42/download   -> 302 Found + Location tới storage
GET signed storage URL        -> 200 hoặc 206 từ storage
```

Một số HTTP clients/SDK không giữ nguyên custom headers qua redirect theo cùng cách; security policy còn ngăn chuyển credentials sang origin khác. Vì vậy:

1. Xác nhận API có **hỗ trợ Range và If-Range khi đi qua redirect** hay không.
2. Kiểm tra response cuối ở nơi **thật sự gửi byte**, không chỉ metadata của `302`.
3. Xem URL có thể chuyển sang **object version khác** không; signed URL phải buộc vào đối tượng/version phù hợp khi cần.
4. Không tự chuyển bearer token hoặc cookie của ứng dụng sang origin không đáng tin.
5. Giữ kín signed URL khỏi log/referrer không cần thiết.

Một sự thay đổi destination có thể khiến strong ETag của origin không tương thích với validator storage trả về. Khi đó không được tự ghép dữ liệu cũ.

### 14.4. Proxy đổi content coding hoặc response body

Một reverse proxy có thể buffer, gzip hoặc re-encode data. Nếu nó đổi selected representation mà vẫn giữ nguyên strong ETag/`Content-Range` không còn đúng, client có thể tải tiếp hỏng. Hãy kiểm thử **end-to-end** và tránh áp content coding không kiểm soát cho các download cần random access.

### 14.5. Transport lỗi không phải HTTP status

Nếu TLS failure, stream reset hoặc timeout xảy ra trước khi client nhận final status, nó có thể **không biết server định trả 206, 200 hay 416**. Không tự gán `500` cho mọi lỗi mạng. Client giữ trạng thái partial đã xác minh và retry theo chính sách, thay vì đoán kết quả.

## 15. Bảo mật và độ tin cậy khi dùng `If-Range`

### 15.1. `If-Range` không bỏ qua authentication hoặc authorization

Một caller không có quyền xem file riêng tư không được lấy **bất kỳ byte nào** chỉ nhờ gửi validator đúng và `Range` nhỏ:

```http
GET /v1/tenants/t-17/files/f-42/download HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Range: bytes=0-0
If-Range: "report-v7"

```

Server phải kiểm tra principal, tenant, object ID và quyền truy cập trước khi đọc bytes hoặc công bố metadata nhạy cảm. `If-Range` và ETag là **cơ chế kiểm tra phiên bản**, không phải chứng cứ quyền sở hữu.

### 15.2. Không dùng filename hoặc path do client cung cấp làm resource identity

Ví dụ không an toàn:

```java
// KHÔNG LÀM: caller có thể điều khiển đường dẫn vật lý.
Path requestedFile = fileRoot.resolve(
        request.getParameter("filename"));
```

Không kết hợp raw filename với một offset do caller khai rồi đọc bất kỳ byte của filesystem. Hãy nhận **resource ID**, phân quyền theo ID và tenant, resolve tới **storage key do server kiểm soát**, kiểm tra symlink/path traversal, rồi mới phục vụ range của object đã xác minh.

### 15.3. Tránh ETag sai hoặc bị tái sử dụng

Một strong ETag tạo từ **chỉ kích thước file** là không đủ nếu hai versions có cùng số byte nhưng nội dung khác:

```text
v7: size = 1000, content = X
v8: size = 1000, content = Y
ETag sai: "size-1000" cho cả hai
```

Client có thể gửi `If-Range: "size-1000"` và nhận `206` từ v8 để ghép với partial v7. Hãy dùng validator thật sự đủ mạnh cho selected representation, ví dụ dựa vào version ID bất biến hoặc digest phù hợp.

### 15.4. Resource đang stream phải nhất quán

Nếu server tính `ETag: "v7"` và `Content-Length: 1000` rồi đọc file đang bị ghi đè thành v8, nó có thể gửi metadata v7 kèm byte v8. Để tránh:

- Phục vụ object **bất biến** hoặc versioned key.
- Dùng snapshot/read handle ổn định theo đặc tính storage.
- Tránh các race conditions khi file bị thay thế, truncate hoặc rename.
- Không nhận partial responses từ nhiều content versions dưới cùng strong validator.
- Đo byte thực gửi và xử lý I/O failure sau khi response đã commit.

### 15.5. Range abuse vẫn tồn tại khi `If-Range` khớp

Một client có thể gửi hàng trăm ranges nhỏ trong một request hoặc hàng nghìn GET Range song song. Điều đó gây:

1. I/O ngẫu nhiên cao, đặc biệt với storage mạng.
2. Tăng CPU để tính và sắp xếp ranges.
3. Overhead MIME `multipart/byteranges` lớn.
4. Tăng số cache misses/connection streams.
5. Chi phí log và memory cao dù lượng content hữu ích nhỏ.

Server nên giới hạn số ranges, total byte/overhead, concurrency và request rate. `If-Range` khớp **không tạo ngoại lệ** cho resource limits. Không dùng `Range` như cách lách quota, và không cấp phát mảng lớn dựa trực tiếp vào độ dài user yêu cầu.

### 15.6. Parser cần chống overflow

Ví dụ:

```http
Range: bytes=999999999999999999999999999-
If-Range: "report-v7"
```

Một `If-Range` hợp lệ không làm giá trị offset trên an toàn. Nếu parser ép sang `int` rồi overflow thành số âm, server có thể tìm đến vị trí sai hoặc crash. Cần parser chuẩn, giới hạn số chữ số, kiểm tra trước khi seek/cấp phát và xử lý malformed/unsatisfiable phân biệt.

### 15.7. `416` có thể tiết lộ kích thước

Response:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */8543021

```

tiết lộ selected representation hiện dài 8.543.021 byte. Với file private, chỉ phát metadata sau khi caller được phép. Một API có chính sách che giấu sự tồn tại có thể chọn `404` cho caller không được xem resource, nhưng phải áp nhất quán trên GET/HEAD/Range.

### 15.8. `Content-Disposition` không thay quyền hoặc chính sách cache

`Content-Disposition: attachment` chỉ gợi ý hành vi download, không bảo đảm file không bị cache, cũng không ngăn user agent mở tệp. Với dữ liệu nhạy cảm, chọn `Cache-Control` thích hợp, media type đã xác minh và các biện pháp bảo mật browser/origin khác khi cần.

### 15.9. Không log URL có chữ ký và token

Khi điều tra resume, log có thể hữu ích nếu chứa object ID, offset, status và validator version. Nhưng không nên log raw `Authorization`, signed URL còn hạn, session cookie, nội dung file hoặc tên file nhạy cảm. Cần escaping/redaction vì tên file/headers do caller cung cấp có thể chứa ký tự gây log injection.

## 16. Chẩn đoán khi `If-Range` “không hoạt động”

### 16.1. Ma trận triệu chứng

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| Có `If-Range` và `Range` nhưng vẫn nhận `200` | Validator không khớp hoặc Range bị bỏ qua. | Kiểm tra ETag hiện tại, selected representation, route/server. |
| Nhận `206` dù tài nguyên đã đổi | ETag mạnh bị tái sử dụng sai, cache stale hoặc origin gửi metadata sai. | Xác minh byte/version và validator trên các hop. |
| Nhận `206` nhưng tệp ghép bị hỏng | Offset sai, content coding khác, local partial hỏng hoặc body không đúng. | Parse Content-Range, so ETag/coding, đếm byte và checksum. |
| Nhận `304` dù muốn byte còn thiếu | Có `If-None-Match`/cache precondition đã khớp. | Xem thứ tự điều kiện và dùng `If-Range` đúng mục tiêu. |
| Nhận `412` | Có `If-Match`/`If-Unmodified-Since` thất bại. | Không quy kết cho `If-Range` mismatch đơn thuần. |
| Nhận `416` với `bytes */1000` | Offset ngoài representation hoặc range set bị từ chối. | Kiểm tra local prefix length, version và total. |
| `If-Range: W/"v7"` không cho partial như mong đợi | Weak ETag không dùng được cho strong comparison. | Lấy strong validator hoặc tải lại. |
| HTTP-date `If-Range` hiếm khi khớp | Date bị làm tròn, timezone/format khác, validator không đủ mạnh. | Kiểm tra Last-Modified và điều kiện exact match. |
| Gửi If-Range không có Range nhưng vẫn full `200` | `If-Range` bị bỏ qua đúng ngữ nghĩa. | Thêm `Range` nếu muốn partial và server hỗ trợ. |
| `Content-Encoding` chuyển từ identity sang gzip | Biến thể khác nhau, offset không còn tương thích. | Giữ request negotiation và xác minh response cuối. |
| CDN trả khác origin | Edge xử lý Range/cache/ETag hoặc re-encode. | Trace response source, validators và headers của từng hop. |
| File ZIP tải tiếp lỗi | Gzip content coding nhầm với định dạng ZIP hoặc file bị thay thế. | Kiểm tra Content-Encoding và byte gốc của ZIP. |
| `Accept-Ranges` không xuất hiện | Server không quảng bá trước hỗ trợ. | Có thể thử Range hợp lệ nếu được phép, xem status thực tế. |
| Response `206 multipart` trông lớn hơn byte dữ liệu yêu cầu | MIME boundary/headers cũng nằm trong body. | Parse từng part, không append toàn MIME. |
| File 0 byte dẫn tới `416` | Không có offset 0 để phục vụ. | Đọc `bytes */0` nếu có, không tạo byte giả. |
| Server không có log request nhưng client nhận `200`/`206` | Edge/CDN có thể đã trả từ cache. | Xem CDN/request IDs và origin traffic. |
| Server trả status `206` nhưng content thiếu | Stream reset, proxy buffering hoặc storage I/O failure. | Đếm byte thực nhận, không chỉ tin Content-Length. |
| Có cùng filename nhưng ETag khác | File đã đổi hoặc representation variant khác. | Không lấy filename làm phiên bản. |
| Có ETag giống nhau nhưng byte khác | Strong validator tạo sai hoặc intermediary biến đổi. | Sửa ETag strategy và cache/content coding policy. |
| Không nhận HTTP status | DNS, TCP, TLS, timeout, stream reset trước response. | Phân biệt lỗi transport, retry có giới hạn. |

### 16.2. Thứ tự debug thực tế

1. Ghi nhận **URI, method GET**, principal và file ID được phép xem.
2. Xác định request ban đầu trả **ETag mạnh hay yếu**, content type/coding và total length nào.
3. Xác nhận partial local còn một **prefix liên tục hợp lệ** và offset N chính xác.
4. Kiểm tra request resume có **cả `Range` và `If-Range`** không.
5. Đọc **final response status**, không chỉ `Accept-Ranges`.
6. Với `206`, xác minh `Content-Range`, body byte count và validator.
7. Với `200`, xác định representation mới và **không append**.
8. Với `416`, đọc `Content-Range: bytes */N` nếu có; không tự kết luận file đã đủ.
9. So sánh `Accept-Encoding`, `Content-Encoding`, `Vary`, redirect URL và ETag.
10. Xác định response được tạo ở CDN, proxy, storage hay origin.
11. Kiểm tra stream có hoàn thành hay bị reset; log không chứa secrets.

### 16.3. Mẫu structured log an toàn

```text
requestId=req-906
method=GET
route=/v1/files/{id}/download
resourceId=f-42
requestedRange=bytes=400-
ifRangeKind=strong-etag
ifRangeMatched=true
selectedEncoding=identity
selectedVersion=report-v7
responseStatus=206
servedContentRange=bytes 400-999/1000
bytesActuallyWritten=600
responseSource=origin
```

Các field trên **do ứng dụng tự định nghĩa**, không phải bộ HTTP headers bắt buộc. Chỉ ghi `ifRangeMatched` hoặc `bytesActuallyWritten` nếu hệ thống **thực sự xác định/đo được**, không đoán từ headers. Tránh log full ETag nếu nó chứa thông tin nhạy cảm hoặc lộ cấu trúc nội bộ; dùng version fingerprint được quản lý nếu cần.

## 17. Bài tập thực hành có đáp án

### Bài 1 — `If-Range` làm nhiệm vụ gì?

Client có 400 byte đầu của v7, muốn lấy byte 400 trở đi **chỉ khi file vẫn là v7**. Cần những request fields nào?

**Đáp án:** `Range: bytes=400-` và `If-Range: "v7"` (với `"v7"` là **strong ETag** server đã cấp cho selected representation).

### Bài 2 — Vẫn là v7

File v7 dài 1.000 byte, client gửi `Range: bytes=400-` + `If-Range: "v7"`. Server xử lý Range và tag khớp. Một response `206` đúng có thể có gì?

**Đáp án:** `Content-Range: bytes 400-999/1000`, body **600 byte**, ETag/representation tương ứng với v7.

### Bài 3 — Đã chuyển sang v8

Client có partial v7 nhưng origin hiện là v8. `If-Range: "v7"` không khớp. Server nên làm gì với `Range`?

**Đáp án:** **Bỏ qua Range**, xử lý GET như thông thường và thường trả **`200 OK` với full v8** khi không có lỗi/điều kiện khác. Không trả `412` chỉ vì `If-Range` không khớp.

### Bài 4 — Vì sao không append `200`?

Client có 400 byte v7, nhận `200` body 1.100 byte v8. Append sẽ tạo file dài bao nhiêu, và có an toàn không?

**Đáp án:** Có thể thành **1.500 byte** (400 + 1.100) sai representation. Cần **ghi thay thế** full v8, không append.

### Bài 5 — Server tự bỏ qua Range

Client gửi `Range` và `If-Range` đúng ETag nhưng nhận `200`. Có chắc ETag đã đổi không?

**Đáp án:** Không. Server có thể **bỏ qua Range** dù validator vẫn phù hợp. Client vẫn phải coi `200` là full response.

### Bài 6 — `If-Range` không kèm `Range`

Client GET chỉ gửi `If-Range: "v7"`. Server có cần chọn một đoạn byte hoặc trả `304` không?

**Đáp án:** Không. **`If-Range` bị bỏ qua** khi không có `Range`; request được xử lý như GET thường và theo các điều kiện khác nếu có.

### Bài 7 — Weak ETag

Response ban đầu chỉ có `ETag: W/"v7"`. Client có được tạo `If-Range: W/"v7"` không?

**Đáp án:** **Không.** RFC cấm client tạo `If-Range` với weak entity-tag, vì weak comparison không bảo đảm byte-accurate resume.

### Bài 8 — Strong ETag không nhất thiết là hash

Một ETag là `"generation-22"`, không có chuỗi SHA-256. Nó có thể là strong ETag không?

**Đáp án:** Có, nếu **server đảm bảo** strong validator thay đổi khi byte của selected representation thay đổi theo quy tắc. ETag là **opaque** với client; không bắt buộc là hash công khai.

### Bài 9 — ETag chỉ dựa trên kích thước

Hai file versions đều dài 1.000 byte nhưng byte khác nhau, server cấp cùng strong ETag `"size-1000"`. Vì sao nguy hiểm?

**Đáp án:** Client/cache có thể ghép partials từ hai versions sai vì validator không thực sự đại diện cho byte. Cần sửa cách tạo ETag.

### Bài 10 — HTTP-date trong `If-Range`

Client có ETag mạnh và `Last-Modified`. Nên ưu tiên validator nào cho tải tiếp?

**Đáp án:** Ưu tiên **strong ETag**. Client không được tạo date-based `If-Range` khi đã có entity-tag, và date chỉ dùng khi nó là strong validator theo RFC.

### Bài 11 — Server so sánh ngày thế nào?

`If-Range` chứa HTTP-date. Server có thể xem mọi ngày gần trước thời điểm hiện tại là khớp không?

**Đáp án:** Không. Với date form, server phải đánh giá **exact match** với validator ngày của selected representation, không dùng phép “nhỏ hơn hoặc bằng” tùy ý.

### Bài 12 — `Date` và `Last-Modified`

Có nên lấy `Date` của response làm `If-Range` cho file không?

**Đáp án:** Không. `Date` mô tả thời điểm thông điệp; validator ngày thường liên quan `Last-Modified` và phải đủ mạnh theo điều kiện RFC trước khi client dùng.

### Bài 13 — `If-Match` mismatch

GET Range gửi `If-Match: "v7"` nhưng server đã có v8. Response nào có thể phù hợp và khác gì `If-Range`?

**Đáp án:** `If-Match` không khớp có thể tạo **`412 Precondition Failed`**, trong khi `If-Range` mismatch làm server bỏ qua Range và thường trả **`200` full**.

### Bài 14 — `If-None-Match` khớp

GET có `Range` và `If-None-Match: "v7"`, server trả `304`. Client có byte còn thiếu để append không?

**Đáp án:** Không. `304` không có response content; `If-None-Match` là cơ chế conditional cache, không thay thế `If-Range` để tải byte còn thiếu.

### Bài 15 — Byte đầu tiên còn thiếu

Client lưu chính xác offset 0–399. `Range: bytes=399-` có đúng để tải tiếp không?

**Đáp án:** Không, nó bắt đầu từ byte **399 đã có**, gây trùng nếu append. Offset đúng là **400**, nên dùng `bytes=400-`.

### Bài 16 — Tính số byte

Representation v7 dài 1.000 byte, server trả `Content-Range: bytes 400-999/1000`. Body một range đơn phải dài bao nhiêu?

**Đáp án:** **600 byte** (`999 - 400 + 1`).

### Bài 17 — `Content-Length` có phải tổng file?

Response `206` có `Content-Length: 600` và `Content-Range: bytes 400-999/1000`. File gốc có 600 hay 1.000 byte?

**Đáp án:** Selected representation dài **1.000 byte**; response `206` lần này mang **600 byte**.

### Bài 18 — `416` với validator khớp

File v7 dài 1.000 byte, client gửi `Range: bytes=1000-` + `If-Range: "v7"`. Server xử lý Range. Status nào có thể phù hợp?

**Đáp án:** **`416 Range Not Satisfiable`** với `Content-Range: bytes */1000` nếu từ chối phạm vi không có byte. Server cũng có thể bỏ qua Range trả full `200`.

### Bài 19 — `416` chứng minh hoàn tất?

Local file có 1.000 byte, nhận `416` với `bytes */1000`. Có thể tuyên bố checksum đúng không?

**Đáp án:** Không. Trùng byte count không chứng minh nội dung đúng. Cần kiểm tra strong validator, variant và integrity/checksum theo contract.

### Bài 20 — Suffix và If-Range

Client gửi `Range: bytes=-200` với file v7 dài 1.000 byte. Nếu `If-Range` khớp và server xử lý, phần có thể nhận là gì?

**Đáp án:** Byte **800–999**, 200 byte cuối. `If-Range` không thay đổi cách tính suffix.

### Bài 21 — Range vượt byte cuối

File có 1.000 byte, request `bytes=900-1200` với `If-Range` khớp. Có phải luôn `416`?

**Đáp án:** Không. Server có thể kẹp và trả **`bytes 900-999/1000`**, 100 byte.

### Bài 22 — Multi-range

Client yêu cầu `bytes=0-9,100-109` với `If-Range` khớp; response `multipart/byteranges`. Có thể append toàn body thành 20 byte file gốc không?

**Đáp án:** Không. Body chứa **boundary, CRLF và part headers**. Cần parse từng part và `Content-Range` rồi ghi đúng offset.

### Bài 23 — Identity so với gzip

Client có 400 byte identity, sau đó nhận `206` của gzip representation. Ghép theo offset 400 có an toàn không?

**Đáp án:** Không. Byte ranges áp dụng cho **selected representation**, có thể là byte đã gzip. Cần giữ cùng coding/validator hoặc tải lại.

### Bài 24 — File ZIP

Client download `application/zip` qua Range. Có phải mặc nhiên dùng `Content-Encoding: gzip`?

**Đáp án:** Không. ZIP là **định dạng file**, khác HTTP content coding. Byte-range offsets theo representation thực đang truyền.

### Bài 25 — Redirect

API trả redirect tới signed URL object storage. Có thể coi ETag trên response redirect tự áp dụng cho response cuối không?

**Đáp án:** Không. Phải xem **final response** gửi byte thật, validator của storage, cách client chuyển Range/If-Range và resource version.

### Bài 26 — Cùng filename

Hai phiên bản cùng có `Content-Disposition: attachment; filename="report.pdf"`. Có thể ghép byte vì tên giống nhau không?

**Đáp án:** Không. Filename không phải validator. Cần cùng selected representation và strong ETag/phiên bản chính xác.

### Bài 27 — Lỗi truyền tải

Server dự định trả `206` nhưng TCP/TLS kết nối ngắt trước khi client nhận headers. Có thể tự gán status `206` hoặc `500` cho request không?

**Đáp án:** Không. Client có thể **không có final HTTP status**. Phải phân biệt transport failure và HTTP response thực nhận.

### Bài 28 — `If-Range` cấp quyền?

User không được phép tải file nhưng biết ETag mạnh. Có thể dùng `If-Range: "v7"` + `Range: bytes=0-0` lấy một byte không?

**Đáp án:** Không. Server phải kiểm tra **object-level authorization** trước khi gửi byte hoặc metadata nhạy cảm.

### Bài 29 — Trình tải xuống song song

Hai worker tải các phạm vi khác nhau; một worker nhận `206` v7, worker còn lại nhận `200` full v8. Có được ghép các phần thành một file không?

**Đáp án:** Không. Phải đồng bộ lại toàn kế hoạch, chọn một selected representation/strong validator và chỉ commit sau khi kiểm tra đủ byte.

### Bài 30 — Framework tự xử lý

Spring MVC controller đã trả `ResponseEntity<Resource>` với ETag và `Accept-Ranges: bytes`. Có thể chắc chắn `If-Range` hoạt động đúng ở mọi Spring version và CDN không?

**Đáp án:** Không. Phải kiểm thử HTTP thật với validator đúng/sai, `200`/`206`/`416`, multi-range, content coding, proxy/cache và I/O failure.

## 18. Checklist triển khai tải tiếp với `If-Range`

| Câu hỏi | Kết quả mong muốn |
|---|---|
| Có đúng GET của một resource được phân quyền không? | Không dùng `If-Range` làm token hoặc cơ chế upload. |
| Client có lưu chính xác N byte đã xác minh? | Offset kế tiếp là `N`, không trùng/lệch 1 byte. |
| Có **strong ETag** từ representation cũ? | Có và được lưu nguyên dạng opaque validator. |
| ETag có phản ánh byte/version thực? | Không chỉ dựa vào filename hoặc file size. |
| Nếu chỉ có weak ETag? | Không tạo `If-Range` từ `W/"..."`. |
| Nếu dùng date-based `If-Range`? | Không có ETag, date đủ mạnh và đúng HTTP-date. |
| Server đánh giá date-based `If-Range` đúng? | So sánh exact match, không tùy ý “cũ hơn”. |
| `If-Range` có đi kèm `Range`? | Có; khi thiếu Range server bỏ qua If-Range. |
| Có đánh giá normal preconditions trước Range? | `304`/`412` được xử lý đúng ngữ nghĩa. |
| Validator không khớp được xử lý thế nào? | Bỏ qua Range; GET bình thường thường trả full `200`. |
| Khi validator khớp, server có buộc trả `206` không? | Không; có thể bỏ qua Range theo HTTP. |
| Với `206` một range, có `Content-Range` đúng? | Có first/last/total hợp lệ và body đúng byte. |
| Với `206 multipart/byteranges`? | Parse từng part, không append MIME nguyên bản. |
| Với `200`? | Replace/truncate file tạm, không append. |
| Với `416`? | Đối chiếu total, ETag, content coding, local bytes và integrity. |
| Có giữ selected representation nhất quán? | Không trộn identity/gzip/ngôn ngữ/định dạng. |
| Có kiểm tra `Content-Encoding` và `Vary`? | Phù hợp cách chọn cache và byte offsets. |
| File đang stream có bất biến? | Strong ETag, total length và body từ cùng snapshot/version. |
| Có giới hạn request Range/multi-range? | Chống overflow, resource exhaustion, range flood. |
| Có kiểm tra quyền trước khi gửi byte/size? | Không lộ dữ liệu private bằng Range/416/HEAD. |
| Có chính sách cache đúng cho file private? | `private`/`no-store` theo nhu cầu, không dựa vào attachment. |
| Có kiểm tra redirect và CDN? | Response cuối có status, ETag và byte đúng. |
| Client có file tạm và checksum khi cần? | Chỉ commit sau khi hoàn tất và integrity PASS. |
| Có xử lý stream reset/timeout? | Không đoán HTTP status, giữ phần byte đã xác minh. |
| Spring/framework có được test trực tiếp qua HTTP? | Test ETag khớp/sai, `206`/`200`/`416` và variants. |

## Ghi nhớ

**`If-Range` giúp client tiếp tục tải khi selected representation vẫn phù hợp với validator đang giữ.** Khi gửi cùng `Range`, client diễn đạt: **nếu validator còn khớp thì xử lý byte range; nếu không thì gửi toàn bộ representation**. Với entity-tag, `If-Range` yêu cầu **strong comparison** và client **không được tạo từ weak ETag**. Với HTTP-date, client chỉ được tạo khi không có entity-tag và date đủ mạnh; server đánh giá dạng date bằng **exact match**.

Khi tải tiếp, **`206` chỉ hữu ích nếu `Content-Range`, số byte thực nhận, strong validator và content coding đều nhất quán**. `200` có nghĩa client phải xử lý một **full representation** thay vì append; `416` không tự chứng minh đã tải xong; `304`/`412` có thể đến từ những preconditions khác. Không dùng tên tệp hoặc `Content-Length` đơn lẻ làm validator.

Để triển khai tin cậy, cần **file tạm kèm metadata**, version/ETag ổn định, xác thực và phân quyền theo object, giới hạn ranges, cache/CDN policy và kiểm tra integrity trước khi commit. Luôn kiểm tra **response cuối** khi có redirect hoặc content coding, và đo byte thực truyền thay vì chỉ tin vào headers.

**Tài liệu chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: `If-Range`, entity-tag và strong comparison, `Range`/`Content-Range`, `206`/`416`, preconditions); RFC 9111 (*HTTP Caching*: validation, partial responses và kết hợp stored responses); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 2046 (*MIME multipart*). RFC 7233 là tài liệu lịch sử về byte-range requests, với HTTP semantics hiện được tích hợp trong RFC 9110. Với Spring MVC `Resource`/`ResourceRegion`, Java `HttpClient`, `curl`, CDN và object storage, cần kiểm thử trên **đúng phiên bản triển khai và selected representation thực tế**.



