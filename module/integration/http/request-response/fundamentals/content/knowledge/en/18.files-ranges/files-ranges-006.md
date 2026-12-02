# Yêu cầu phạm vi byte bằng Range

Khi một tệp có kích thước 1 GiB đang tải được 700 MiB thì kết nối bị ngắt, client không nhất thiết phải tải lại từ byte đầu tiên. HTTP hỗ trợ cơ chế **range request**: client dùng trường `Range` để yêu cầu **một hoặc nhiều phạm vi của biểu diễn tài nguyên**. Nếu server đáp ứng phạm vi, nó thường trả `206 Partial Content` và mô tả đoạn byte được gửi bằng `Content-Range`. Nếu phạm vi không thể thỏa mãn, `416 Range Not Satisfiable` có thể cho client biết kích thước hiện tại.

Nhưng `Range: bytes=...` **không phải lời hứa** rằng server sẽ luôn trả một phần tệp. Server có thể **bỏ qua Range** và trả toàn bộ biểu diễn với `200 OK`. Cũng không thể nối các byte từ hai phiên bản file khác nhau chỉ vì chúng có cùng tên: tải tiếp đáng tin cậy cần xác định **selected representation**, validator và content coding.

Bài thuộc chương **Tệp và phạm vi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Module giúp hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải. Chủ đề này tập trung vào **phạm vi byte khi tải xuống**, đồng thời kết nối `GET`, response headers, cache, ETag, CDN và streaming Java.

Sau bài học, bạn sẽ:

- Đọc và tự tính `Range: bytes=0-99`, `bytes=500-`, `bytes=-200` và danh sách nhiều phạm vi.
- Phân biệt `Range` trong **request** với `Content-Range` trong **response**, `206` với `200`, `416` và `304`.
- Hiểu `Accept-Ranges` có và không có ý nghĩa gì.
- Biết tại sao `If-Range` cần **strong validator**, và vì sao content coding ảnh hưởng byte offsets.
- Phân biệt `multipart/byteranges` của **download** với `multipart/form-data` của **upload**.
- Thực hành yêu cầu/tải tiếp bằng `curl`, Java `HttpClient` và thiết kế endpoint Spring MVC có xử lý Range.
- Nhận diện lỗi bảo mật, hiệu năng, cache và các tình huống client phải tải lại từ đầu.

## 1. Range giải quyết bài toán nào?

Một tài nguyên `/v1/files/f-42/download` được server biểu diễn bằng đúng **1.000 byte**, đánh số từ **0** đến **999**. Client chỉ muốn lấy 100 byte đầu:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99

```

Nếu đáp ứng thành công một range, server có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="example.bin"
Accept-Ranges: bytes
Content-Range: bytes 0-99/1000
Content-Length: 100

[100 byte thực tế, không hiển thị trong ví dụ]
```

Đây là **minh họa HTTP**: dòng trong ngoặc không phải 100 byte thật; trên wire server phải gửi đúng content tương ứng. `Content-Length: 100` nói về **độ dài response content**, còn `Content-Range` nói về **vị trí của phần đó trong selected representation**.

Range hữu ích trong các tình huống:

1. **Tiếp tục download** sau khi một phần dữ liệu đã được lưu.
2. **Seek** video/audio hoặc đọc một đoạn có thể truy cập ngẫu nhiên.
3. **Đọc một phân đoạn** của đối tượng lớn phục vụ xử lý nghiệp vụ.
4. **Khôi phục một response chưa hoàn chỉnh trong cache**, nếu đủ điều kiện validator.
5. **Tải có chọn lọc** khi API thực sự hỗ trợ byte-range trên biểu diễn ổn định.

Range **không** tự tạo giao thức upload từng chunk. `Range` định nghĩa việc yêu cầu **một phần representation trong GET**; muốn gửi tiếp file lên server cần một upload session/offset/part contract riêng.

### 1.1. Bốn câu hỏi trước khi triển khai

| Câu hỏi | Vì sao quan trọng? |
|---|---|
| Tài nguyên nào đang được GET? | URI, quyền truy cập và trạng thái tài nguyên phải xác định rõ. |
| Biểu diễn nào đã được chọn? | `Accept`, `Accept-Encoding` và các yếu tố khác có thể tạo byte khác nhau. |
| Server có hỗ trợ Range và đáp ứng cụ thể không? | `206`, `200`, `416` mang những ý nghĩa khác nhau. |
| Byte đã lưu và byte sắp nhận có cùng phiên bản không? | Nếu không, ghép các phần có thể tạo file hỏng hoặc lộ dữ liệu không đúng. |

## 2. Ngữ nghĩa và cú pháp của `Range: bytes=...`

`Range` là một **HTTP request field**. Đơn vị phạm vi phổ biến là **`bytes`**, với vị trí byte **đếm từ 0** và khoảng có cả hai đầu.

```text
Range: bytes=0-99       # 100 byte đầu
Range: bytes=500-999    # từ vị trí 500 đến 999
Range: bytes=500-       # từ vị trí 500 đến cuối
Range: bytes=-200       # 200 byte cuối
Range: bytes=0-99,200-299 # hai khoảng
```

Các dòng chú thích chỉ minh họa ý nghĩa, không phải thành phần value gửi trên wire. Trong header thật, client gửi `Range: bytes=0-99`, **không kèm** dấu `#` và chú thích.

### 2.1. Phạm vi đóng: `bytes=first-last`

Với một representation dài **1.000 byte**:

| Request | Byte bắt đầu | Byte cuối | Số byte nếu được đáp ứng |
|---|---:|---:|---:|
| `bytes=0-0` | 0 | 0 | 1 |
| `bytes=0-99` | 0 | 99 | 100 |
| `bytes=100-199` | 100 | 199 | 100 |
| `bytes=500-999` | 500 | 999 | 500 |
| `bytes=999-999` | 999 | 999 | 1 |
| `bytes=0-999` | 0 | 999 | 1.000 |

**Công thức khi cả hai đầu hợp lệ:** số byte = `last − first + 1`. Không nhầm `0-99` là 99 byte. Byte cuối có chỉ số `N − 1` nếu độ dài biểu diễn là `N`.

Nếu client yêu cầu `bytes=900-1200` với representation 1.000 byte, server **có thể thỏa mãn phần giao nhau**, ví dụ trả `Content-Range: bytes 900-999/1000` và 100 byte. Client không nên tin rằng server đã gửi tới byte 1.200 chỉ vì request viết như thế.

### 2.2. Phạm vi mở: `bytes=first-`

```http
Range: bytes=400-
```

Với representation 1.000 byte, yêu cầu này có nghĩa **byte 400 đến byte cuối 999**, tức 600 byte. Nó thường hữu ích khi client đã lưu **chính xác 400 byte đầu** và muốn lấy phần còn lại.

Nếu đã lưu 400 byte mà lại gửi `bytes=399-`, byte 399 sẽ bị trùng khi nối. Client phải ghi nhận **số byte hợp lệ đã lưu** và cách đánh số 0-based, không đoán offset từ tên file hoặc tốc độ tải.

### 2.3. Phạm vi suffix: `bytes=-suffixLength`

```http
Range: bytes=-200
```

Với 1.000 byte, đây là **200 byte cuối**, tức **800–999**. Nếu file chỉ dài 150 byte, một suffix dài 200 có thể tương ứng với **toàn bộ 150 byte**. `bytes=-0` không yêu cầu byte nào và không tạo một phạm vi thỏa mãn theo ngữ nghĩa suffix-byte-range.

Phân biệt:

- `bytes=200-`: từ byte **200 đến cuối**;
- `bytes=-200`: **200 byte cuối**.

Hai yêu cầu có thể cho kết quả rất khác nhau.

### 2.4. Nhiều range trong một request

```http
Range: bytes=0-99,400-499
```

Client yêu cầu hai đoạn không liên tiếp. Server có thể trả **`206 multipart/byteranges`**, có thể gộp các khoảng trùng/đủ gần nhau, hoặc bỏ qua Range để trả `200` tùy quy tắc và triển khai.

**Không được giả định** rằng thứ tự, số lượng hay ranh giới part trong response luôn giống đúng từng khoảng client liệt kê. Client phải đọc **`Content-Range` thực tế của mỗi part**.

### 2.5. Phạm vi không thỏa mãn và cú pháp sai

Với tệp 1.000 byte:

| Request | Diễn giải |
|---|---|
| `bytes=1000-1200` | Điểm bắt đầu ở ngoài biểu diễn → không có byte để trả. |
| `bytes=2000-` | Điểm bắt đầu vượt cuối → không thỏa mãn. |
| `bytes=900-800` | `last` nhỏ hơn `first` → cú pháp byte-range-spec không hợp lệ. |
| `bytes=-0` | Suffix 0 không tạo phạm vi byte thỏa mãn. |
| `bytes=0-99,2000-2999` | Có một phạm vi thỏa mãn; server có thể trả phần có thể thỏa mãn. |
| `bytes=0-999999999999999999999999` | Giá trị quá lớn cần được parser xử lý an toàn, không overflow. |

Với range **không thỏa mãn**, server có thể trả `416`; với range **sai cú pháp**, xử lý phụ thuộc quy tắc parse và server, có thể bị từ chối hoặc bỏ qua. **Không tự tin rằng mọi request “lạ” nhất thiết phải là `416`**. Việc server **bỏ qua Range và trả `200`** vẫn là một khả năng quan trọng.

### 2.6. Tài nguyên 0 byte

Một representation rỗng có `N = 0`, nên **không có byte số 0**. Client không thể nhận `206` chứa một byte từ representation rỗng. Nếu server từ chối một Range không thể thỏa, response `416` có thể chứa:

```http
Content-Range: bytes */0
```

Tuy nhiên server cũng có thể bỏ qua Range và trả `200 OK` với content rỗng theo ngữ nghĩa thích hợp. Với file rỗng, client nên xử lý “không còn byte để lấy” thay vì thử đọc byte 0 vô hạn.

## 3. Các trường `Range`, `Content-Range` và `Accept-Ranges` khác nhau

Ba tên giống nhau nhưng nằm ở vị trí, ý nghĩa khác nhau:

| Field | Phía thường gửi | Ví dụ | Ý nghĩa |
|---|---|---|---|
| **`Range`** | **Request** | `Range: bytes=0-99` | Client yêu cầu một phần representation. |
| **`Content-Range`** | **Response** | `Content-Range: bytes 0-99/1000` | Server mô tả phần representation thực sự trả. |
| **`Accept-Ranges`** | **Response** | `Accept-Ranges: bytes` | Server thông báo hỗ trợ range unit `bytes` cho tài nguyên. |

`Content-Range` có format khác `Range`:

```text
Range:         bytes=0-99
Content-Range: bytes 0-99/1000
```

Phần `/1000` là **tổng độ dài của selected representation** (khi biết), không phải kích thước đoạn response. `Content-Range` dùng **dấu cách** sau unit `bytes`, chứ không dùng dấu `=` như `Range`.

### 3.1. `Accept-Ranges: bytes` có đảm bảo `206` không?

**Không.** Trường `Accept-Ranges: bytes` nói rằng server **có hỗ trợ** các yêu cầu phạm vi byte; nó không buộc server phải chấp nhận mọi yêu cầu cụ thể. Có thể có vấn đề auth, thay đổi representation, request malformed, giới hạn đa range hoặc chính sách resource.

```http
HTTP/1.1 200 OK
Accept-Ranges: bytes
ETag: "file-v7"
Content-Length: 1000

```

Đây là **đoạn response headers minh họa**. Một client có thể học khả năng hỗ trợ Range từ response này, nhưng **phải kiểm tra final status** của request Range tiếp theo.

### 3.2. `Accept-Ranges: none` hoặc vắng mặt

`Accept-Ranges: none` là cách server báo không hỗ trợ range unit cho resource. Nếu **không có `Accept-Ranges`**, không thể kết luận chắc chắn không hỗ trợ Range; nhiều client vẫn có thể thử một GET có `Range`.

Không xử lý logic tải tiếp bằng cách chỉ nhìn `Accept-Ranges` rồi **bỏ qua status/Content-Range**. Giá trị có ích để khám phá khả năng, nhưng kết quả thực tế vẫn nằm ở response.

### 3.3. `Range` áp dụng cho GET, không phải giải pháp upload

Theo HTTP Semantics, xử lý `Range` được định nghĩa cho **GET**; server phải bỏ qua trường này đối với method mà ngữ nghĩa Range không được định nghĩa. Vì vậy:

```http
POST /v1/files HTTP/1.1
Host: api.example.test
Range: bytes=0-999
Content-Type: application/octet-stream

[byte được gửi lên]
```

không tự biến POST thành “upload chunk 0–999”. Tương tự, `PUT + Content-Range` không phải cơ chế partial PUT chung mà client có thể tùy ý dùng; API upload từng phần cần một hợp đồng/resumable-upload protocol riêng.

Một `HEAD` dùng để hỏi metadata; **HEAD response không gửi content** và request `Range` không biến HEAD thành GET một đoạn dữ liệu.

## 4. Đọc ba kết quả lớn: `206`, `200` và `416`

Điều đầu tiên khi nhận download response là **status**, sau đó mới xét các trường liên quan.

### 4.1. `206 Partial Content`: server thực sự trả phạm vi

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=200-299

```

Response:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 200-299/1000
Content-Length: 100
ETag: "file-v7"

[100 byte thực tế, từ offset 200 tới 299]
```

**Đoạn đơn `206`** cần mô tả phạm vi được phục vụ qua `Content-Range`; `Content-Length` (nếu có) phản ánh số byte response content, không phải 1.000 byte toàn representation. Client phải so sánh phạm vi thực tế với đoạn đang thiếu, không nối mù quáng toàn body vào file tạm.

### 4.2. `200 OK`: server không xử lý Range

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=200-

```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1000
ETag: "file-v8"

[toàn bộ 1000 byte của representation]
```

Nếu client đang có 200 byte cũ và **nối tiếp body `200` vào đó**, file kết quả sẽ bị lặp 200 byte hoặc kết hợp sai phiên bản. Khi nhận `200` cho request Range, client phải xử lý như **full representation**: thay/khởi tạo lại file tạm theo contract, không mặc định append.

`200` không nhất thiết là lỗi server. Lý do có thể gồm server bỏ qua Range, thay đổi representation sau khi kiểm tra `If-Range`, hoặc endpoint không hỗ trợ tải từng phần.

### 4.3. `416 Range Not Satisfiable`: không có đoạn phù hợp

Với file 1.000 byte:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=2000-2999

```

Response có thể là:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

`Content-Range: bytes */1000` báo **độ dài hiện tại** của selected representation, không phải một byte interval. `416` thường xuất hiện khi range không thể thỏa, nhưng server còn có thể từ chối một tập range quá bất thường theo quy tắc/giới hạn.

Client tải tiếp cần:

1. Đọc độ dài representation từ `Content-Range` nếu có.
2. So sánh với kích thước dữ liệu tạm đã lưu.
3. Kiểm tra validator/phiên bản, không cho rằng “đã đủ byte” chỉ vì một offset ngoài phạm vi.
4. Nếu trạng thái không nhất quán, kiểm tra lại hoặc tải từ đầu.

### 4.4. Không nhầm `304 Not Modified` với `206`

`304` là kết quả của **conditional GET** khi cache đã có representation phù hợp; nó **không chứa response content**. Với một request có cả `If-None-Match` và `Range`, các HTTP preconditions được xét theo thứ tự trước khi Range được áp dụng. Nếu điều kiện dẫn tới `304`, server không cần trả `206` chỉ vì có `Range`.

| Status | Có nghĩa | Có nên append body vào file tạm? |
|---|---|---|
| **`206`** | Một hoặc nhiều byte ranges được phục vụ. | **Chỉ sau** kiểm tra Content-Range, version, coding và độ dài. |
| **`200`** | Representation đầy đủ theo ngữ nghĩa GET. | **Không append mù quáng**; ghi thay thế/full file. |
| **`416`** | Range không thỏa hoặc bị từ chối theo tình huống. | Không append; kiểm tra lại size, validator và offset. |
| **`304`** | Representation không thay đổi đối với điều kiện phù hợp. | Không có response content để append. |
| **`401`/`403`/`404`** | Auth, quyền hoặc tài nguyên không sẵn có. | Không coi body lỗi là byte file. |

## 5. Một `206` có thể là `multipart/byteranges`

Khi client yêu cầu nhiều phạm vi không liên tiếp:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-9,100-109

```

server có thể trả **một response `206`** chứa nhiều MIME parts:

```text
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=RangeBoundary42
ETag: "file-v7"

--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 0-9/1000

[10 byte vị trí 0..9]
--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 100-109/1000

[10 byte vị trí 100..109]
--RangeBoundary42--
```

Đây là **sơ đồ hiển thị cấu trúc**, không phải HTTP byte stream hoàn chỉnh; các dòng trong ngoặc không phải byte tệp và ví dụ lược framing. MIME multipart trên wire dùng **CRLF** và delimiter đúng cú pháp. Response `multipart/byteranges` thực phải có boundary khớp `Content-Type`.

### 5.1. Các phạm vi nằm ở **part headers**

Với response nhiều part:

- **`Content-Type` toàn response** là `multipart/byteranges; boundary=...`.
- **Mỗi part** có `Content-Range` cho đoạn byte của chính nó.
- Mỗi part có thể có `Content-Type` mô tả media type của selected representation.
- **Response không được đặt một `Content-Range` cấp ngoài để mô tả toàn multipart** như thể đó chỉ là một đoạn byte liên tục.
- `Content-Length` nếu xuất hiện phải tính **toàn bộ multipart response body**, gồm delimiters, CRLF, part headers và các byte dữ liệu, không chỉ cộng 10 + 10.

### 5.2. Khác hoàn toàn `multipart/form-data` khi upload

| `multipart/form-data` | `multipart/byteranges` |
|---|---|
| Thường là **request body** khi người dùng upload form/tệp. | Là **response body** khi server phục vụ nhiều byte ranges. |
| Mỗi part thường mang `Content-Disposition: form-data; name="file"; filename="..."`. | Mỗi part mang **`Content-Range`** để xác định byte offset. |
| Part là những **trường biểu mẫu**. | Part là những **đoạn của một selected representation**. |
| `filename` là metadata do caller khai. | Tên download nếu có thường ở `Content-Disposition` **cấp response**, không phải form field part. |
| Mục tiêu là parse field/file. | Mục tiêu là ghép hoặc đọc các đoạn byte đúng offset. |

**Boundary ở đây chỉ là cách đóng gói MIME**, không thay thế `Content-Range` và không có ý nghĩa “đang upload một phần”.

### 5.3. Server có thể gộp hoặc từ chối nhiều khoảng

Một client gửi hàng trăm phạm vi nhỏ có thể tạo tải CPU, nhiều part headers và I/O ngẫu nhiên. HTTP cho phép server áp dụng chính sách với nhiều range, gộp các khoảng trùng/đủ gần hoặc bỏ qua Range theo hoàn cảnh.

Client không nên yêu cầu nhiều phạm vi chỉ vì muốn kiểm tra băng thông; với download thông thường, **một range nối tiếp** dễ kiểm tra và ít overhead hơn. Khi thật sự cần multi-range, hãy đọc và kiểm tra **từng part**, không giả định thứ tự part bằng thứ tự yêu cầu.

## 6. `If-Range`: tránh ghép byte từ hai phiên bản

Giả sử client đã tải và lưu byte `0–399` của file phiên bản **v7**. Trong lúc mất mạng, file trên server được cập nhật thành **v8**. Nếu client gửi `Range: bytes=400-` và nhận byte từ v8, việc nối `v7[0..399] + v8[400..]` tạo ra dữ liệu **không phải phiên bản nào**.

`If-Range` giúp client diễn đạt: **“Nếu biểu diễn vẫn là phiên bản tôi đang có, hãy gửi phần thiếu; nếu đã thay đổi, gửi lại toàn bộ.”**

### 6.1. ETag mạnh và request tải tiếp

Lần GET đầu, server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
ETag: "file-v7"
Content-Length: 1000

[1000 byte, nhưng kết nối bị ngắt sau khi nhận 400 byte]
```

Client có 400 byte đầu **đã xác minh** của v7, yêu cầu tiếp:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "file-v7"

```

Nếu selected representation vẫn khớp **strong ETag** `"file-v7"`, server có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 400-999/1000
Content-Length: 600
ETag: "file-v7"

[600 byte còn thiếu]
```

Nếu representation đã thay đổi:

```http
HTTP/1.1 200 OK
ETag: "file-v8"
Content-Length: 1000

[toàn bộ byte của v8]
```

Client phải **ghi thay thế** file tạm khi nhận full `200`, không nối v8 vào phần v7.

### 6.2. Strong ETag khác weak ETag

Hai cách viết:

```http
ETag: "file-v7"
ETag: W/"file-v7"
```

là **hai ví dụ giá trị khác nhau**, không đặt thành hai `ETag` mâu thuẫn trong cùng một response thực. `W/` đánh dấu **weak validator**. Với `If-Range` dùng entity-tag, client **không được tạo `If-Range` chứa weak ETag**; việc kiểm tra dùng strong comparison.

Weak ETag có thể hữu ích cho những tình huống cache semantic equivalence, nhưng **không đủ để chắc byte của hai representation giống hệt** khi nối một file tải dở. Muốn resumable byte stream đáng tin, hãy yêu cầu strong validator hoặc một giao thức/manifest/checksum riêng.

### 6.3. `If-Range` cũng có thể mang HTTP-date

`If-Range` có thể chứa một **HTTP-date** thay vì ETag khi không có entity-tag phù hợp và ngày đó là validator đủ mạnh theo quy tắc. Nhưng độ chính xác thời gian, cách resource được tạo và việc cập nhật nhiều lần trong cùng khoảng thời gian có thể khiến date không đảm bảo đồng nhất byte.

**Ưu tiên strong ETag ổn định** khi có thể. Không tạo `If-Range` từ một `Last-Modified` tùy ý rồi mặc định nó bảo đảm phiên bản tuyệt đối. Server phải đánh giá validator theo quy tắc HTTP; nếu không phù hợp, cần gửi lại full representation thay vì một phần sai phiên bản.

### 6.4. `If-Range` khác `If-None-Match`

| Field | Mục tiêu |
|---|---|
| `If-None-Match: "v7"` | “Nếu biểu diễn chưa thay đổi, có thể trả `304` thay vì toàn body.” |
| `If-Match: "v7"` | Yêu cầu precondition khớp; thường hữu ích chống ghi đè/mất cập nhật. |
| `If-Range: "v7"` + `Range` | “Khớp v7 thì trả phần yêu cầu; không khớp thì trả toàn bộ.” |

Không sử dụng `If-None-Match` như một thay thế tự động cho `If-Range` trong thuật toán append file. Với `If-None-Match` khớp, `304` không có content và không cấp các byte còn thiếu để hoàn thành file tạm.

### 6.5. Trình tự xử lý preconditions

Server phải xét các request preconditions bình thường trước; Range được áp dụng khi request GET không có Range vốn sẽ tạo response `200`. Vì vậy request có `Range` vẫn có thể dẫn đến `304 Not Modified` hoặc `412 Precondition Failed` do những điều kiện khác. **Không xây client dựa trên giả định mọi request có Range chỉ có ba status 200/206/416.**

## 7. “Byte của file” hay “byte của selected representation”?

Đây là nguồn lỗi khó phát hiện khi tải tiếp.

### 7.1. Range tính trên selected representation

Một endpoint có thể có:

- Bản **identity** (không content coding);
- Bản được áp dụng **`Content-Encoding: gzip`**;
- Nhiều media types theo `Accept` (ví dụ JSON/CSV);
- Nhiều ngôn ngữ theo `Accept-Language`.

Theo HTTP, byte ranges áp dụng cho **selected representation**. Khi có content coding, các byte positions áp dụng cho **biểu diễn đã được content-encode**, không phải byte sau khi client tự giải nén.

Ví dụ:

```http
GET /docs/guide.txt HTTP/1.1
Host: docs.example.test
Accept-Encoding: gzip
Range: bytes=0-99

```

Nếu server chọn một representation có `Content-Encoding: gzip`, `bytes=0-99` liên quan tới **100 byte đầu của representation đã gzip**, không nhất thiết là 100 ký tự hoặc 100 byte văn bản giải nén.

**Đừng ghép byte từ bản gzip và byte từ bản identity**. Chúng là hai chuỗi byte khác nhau, dù sau giải mã có thể hiển thị cùng nội dung.

### 7.2. `Accept-Encoding: identity` khi muốn download byte gốc

Client muốn lưu đúng byte của một file có thể gửi:

```http
GET /files/archive.zip HTTP/1.1
Host: api.example.test
Accept-Encoding: identity
Range: bytes=500-
```

Đây là cách thể hiện mong muốn **không áp thêm content coding**. Tuy nhiên client vẫn cần **kiểm tra response thực tế**: `Content-Encoding`, `Content-Range`, `ETag` và byte đã lưu. Không coi chỉ việc gửi `identity` là bằng chứng mọi CDN/proxy đã gửi cùng byte như file trong storage.

Một tệp ZIP có `Content-Type: application/zip` **không** tự cần `Content-Encoding: gzip` chỉ vì định dạng ZIP đã nén; định dạng file và content coding là hai lớp khác.

### 7.3. Thư viện HTTP có thể tự giải nén

Một số HTTP clients tự xử lý gzip/br dựa trên API/configuration. Nếu client ghi byte **đã giải nén** xuống đĩa nhưng lại tính offset `Range` theo byte **nén**, resume sẽ bị sai.

Với `curl`, `--compressed` yêu cầu nội dung nén và có thể tự giải nén khi nhận, nên cần thận trọng khi kết hợp với lưu partial bytes. Cần kiểm tra cách thư viện lưu/giải mã, chọn representation nhất quán và xác minh checksum/validator.

### 7.4. `Content-Length` trong `206`

Khi trả một range đơn giản, `Content-Length` nếu có tính theo số byte **response content** được gửi. Với response nhiều range, nó tính **cả MIME overhead**. Khi có `Content-Encoding`, nó tính byte của content đã mã hóa được truyền.

Đừng lấy `Content-Length` của `206` làm **tổng kích thước tài nguyên**: tổng kích thước (khi biết) nằm ở phần sau dấu `/` của `Content-Range` hoặc metadata độc lập.

## 8. Cache và Range: điều gì được lưu, khi nào ghép được?

HTTP caches có thể lưu và sử dụng các partial responses theo những điều kiện trong HTTP Caching, nhưng việc kết hợp nhiều phần của cùng một tài nguyên phải đảm bảo chúng thuộc **cùng representation**.

### 8.1. Cache không được trộn hai phiên bản

Giả sử:

```text
Cache A có bytes 0–499 của ETag "file-v7"
Cache B có bytes 500–999 của ETag "file-v8"
```

Không được ghép chúng thành một file 1.000 byte. Tên tài nguyên và độ dài giống nhau không đủ chứng minh từng byte thuộc cùng phiên bản. Với việc kết hợp partial responses, cache phải tuân thủ quy tắc validator; **strong validator** đóng vai trò quan trọng trong ghép các đoạn.

### 8.2. `Vary` và cách chọn representation

Nếu origin thay đổi representation theo `Accept-Encoding` hoặc `Accept`, response có thể cần `Vary` phù hợp:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Range: bytes 0-99/640
ETag: "gzip-v3"

```

Đây là **đoạn headers minh họa**; trong một response thực, `206` còn phải có đúng byte content của đoạn. Cache không được dùng partial byte của `gzip-v3` để bổ sung cho bản identity khác.

### 8.3. File private và shared cache

Download có dữ liệu người dùng cần authentication và cache policy:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
Cache-Control: no-store
Content-Range: bytes 0-99/1000

```

`no-store` yêu cầu cache không lưu request/response theo quy tắc, phù hợp với tài liệu nhạy cảm khi chính sách yêu cầu. `private` và `public` mang ngữ nghĩa khác. **`206` không làm dữ liệu tự công khai**, và `Content-Disposition: attachment` không ngăn CDN lưu.

### 8.4. `304 Not Modified` liên quan cache, không phải “range rỗng”

`304` không có response content. Nó có thể giúp cập nhật cache metadata/validator của representation đã lưu theo quy tắc HTTP. Client không được hiểu `304` là “server đã gửi đủ phần còn thiếu”; muốn hoàn thành một partial file phải biết dữ liệu còn thiếu nằm ở đâu và có validator nhất quán.

## 9. Thuật toán tải tiếp an toàn phía client

Một download client thực tế nên lưu **metadata đi kèm file tạm**, thay vì chỉ giữ một file có đuôi `.part` rồi đoán version.

Ví dụ trạng thái:

```json
{
  "url": "https://api.example.test/v1/files/f-42/download",
  "representation": "identity",
  "etag": "\"file-v7\"",
  "expectedTotalBytes": 1000,
  "verifiedPrefixBytes": 400,
  "temporaryFile": "f-42.part"
}
```

Đây là **định dạng metadata do ứng dụng tự định nghĩa**, không phải HTTP request/response. Đường dẫn file tạm trên thiết bị client phải được quản lý an toàn; không lấy filename chưa kiểm tra từ server làm path tự do.

### 9.1. Các bước đề xuất

1. **GET ban đầu** qua HTTPS, xác thực/quyền nếu cần; ghi byte vào file tạm. Lưu URL đích, media type, content coding, ETag mạnh và tổng độ dài nếu được công bố.
2. Khi mạng đứt, **đếm chính xác số byte đã ghi thành công và xác minh**. Không lấy số byte trong progress UI làm cam kết mọi byte đã flush xuống đĩa.
3. Nếu có strong validator phù hợp, gửi `Range: bytes=N-` và `If-Range: "<ETag>"`; giữ cùng cách chọn representation (ví dụ `Accept-Encoding: identity`).
4. Nếu nhận **`206`**, xác nhận `Content-Range` bắt đầu đúng **N**, tổng độ dài phù hợp, ETag/content coding đồng nhất và số byte body đúng; rồi mới append theo vị trí được trả.
5. Nếu nhận **`200`**, coi đó là **toàn representation mới**, ghi vào file tạm mới hoặc truncate đúng cách, không nối vào phần cũ.
6. Nếu nhận **`416`**, kiểm tra `Content-Range: bytes */N` và validator. Nếu local file đã đủ kích thước, **vẫn kiểm tra tính toàn vẹn**; không tự kết luận đã hoàn tất chỉ từ status.
7. Nếu nhận **`304`**, lỗi auth, redirect hoặc lỗi transport, xử lý theo ý nghĩa riêng; không lưu body JSON lỗi vào file đang tải.
8. Sau khi có đủ byte, kiểm tra tổng size/digest/manifest nếu hợp đồng hỗ trợ; sau đó mới **rename/commit** file tạm thành file tải xong.

```mermaid
flowchart TD
    A["Có N byte hợp lệ đã lưu"] --> B["GET + Range: bytes=N- + If-Range: strong ETag"]
    B --> C{"Status?"}
    C -->|"206"| D["Kiểm tra Content-Range, validator, coding, byte count"]
    D --> E{"Phần trả có đúng vị trí/phiên bản?"}
    E -->|"Có"| F["Append/ghi theo offset, xác minh toàn vẹn"]
    E -->|"Không"| G["Bỏ partial không an toàn, tải lại hoặc báo lỗi"]
    C -->|"200"| H["Representation đầy đủ: thay file tạm"]
    C -->|"416"| I["Đối chiếu length/validator; có thể đã đủ hoặc offset sai"]
    C -->|"304 / 4xx / 5xx"| J["Xử lý theo status, không append"]
    C -->|"Không có HTTP response"| K["Transport error: giữ partial đã xác minh, retry có giới hạn"]
```

### 9.2. Vì sao “số byte trên đĩa” chưa đủ?

Một file tạm dài N byte có thể:

- Chứa byte của phiên bản cũ;
- Chứa dữ liệu đã được HTTP client tự giải nén;
- Bị ghi dở bởi hai tiến trình song song;
- Bao gồm byte của HTTP error body nếu client không kiểm tra status;
- Bị hỏng vì quá trình ghi ngắt khi filesystem chưa hoàn tất.

Vì thế client nên lưu **validator**, **cách chọn representation**, **trạng thái verify**, khóa ghi file tạm phù hợp và kiểm tra checksum nếu được cung cấp. `Content-Length` và ETag hỗ trợ đối chiếu nhưng không thay thế mọi cơ chế integrity khi cần mức đảm bảo cao.

### 9.3. Nếu server không hỗ trợ Range

Hệ thống vẫn có thể download bằng `200 OK`. Client cần tải lại file đầy đủ, hoặc thiết kế **API chia nội dung thành các đối tượng/segments riêng** nếu khối lượng dữ liệu và UX yêu cầu. Không thể ép HTTP origin hỗ trợ `206` chỉ bằng cách tự thêm `Range` phía client.

## 10. Thực hành `curl`: quan sát request/response đúng byte

Các lệnh dùng endpoint **giả định được phép kiểm thử** ở `http://localhost:8080/files/example.bin` hoặc môi trường lab. Không chạy kiểm thử tải nặng/multi-range bất thường lên dịch vụ của bên khác. Tệp test lý tưởng là một binary file ổn định với kích thước biết trước và server có hỗ trợ Range.

### 10.1. Yêu cầu 100 byte đầu

```bash
curl --http1.1 \
  --range 0-99 \
  --dump-header - \
  --output ./first-100.bin \
  'http://localhost:8080/files/example.bin'
```

`--range 0-99` (tương đương `-r 0-99`) yêu cầu `bytes=0-99`; `--dump-header -` in response headers ra stdout, còn `--output` lưu **chỉ response body** vào tệp. Kiểm tra server có trả **`206`** và `Content-Range: bytes 0-99/...` hay không.

**Không kết hợp `-i` với `--output ./first-100.bin` để lấy dữ liệu byte sạch**: tùy cách gọi, việc đưa headers vào output có thể làm file không còn đúng nội dung tệp. Sử dụng `-D -` hoặc một file headers riêng.

### 10.2. Yêu cầu từ offset tới cuối

```bash
curl --http1.1 \
  -r 400- \
  -D - \
  -o ./tail-from-400.bin \
  'http://localhost:8080/files/example.bin'
```

Nếu file có 1.000 byte và server trả `206` với `Content-Range: bytes 400-999/1000`, body dài **600 byte**. Nhưng nếu server trả `200`, file `tail-from-400.bin` có thể chứa **cả 1.000 byte**, không phải 600. Đọc response status trước khi ghép.

### 10.3. Yêu cầu N byte cuối

```bash
curl --http1.1 \
  -r -200 \
  -D - \
  -o ./last-200.bin \
  'http://localhost:8080/files/example.bin'
```

`-r -200` diễn đạt suffix range `bytes=-200`. Với file ngắn hơn 200 byte, một response `206` hợp lệ có thể chứa toàn bộ file. Không hiểu nhầm thành “từ byte 200”.

### 10.4. Gửi `If-Range` với ETag mạnh

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "file-v7"' \
  -H 'Accept-Encoding: identity' \
  -D - \
  -o ./resume-response.bin \
  'http://localhost:8080/files/example.bin'
```

Đoạn này **chỉ tải response vào một file riêng**. Muốn tạo một downloader đầy đủ phải viết logic kiểm tra `206`/`200`, `Content-Range`, ETag, coding và sau đó mới quyết định append/truncate. Không dùng lệnh `cat` nối file tạm nếu chưa xác minh.

### 10.5. Multi-range

```bash
curl --http1.1 \
  -H 'Range: bytes=0-9,100-109' \
  -D - \
  -o ./two-ranges.body \
  'http://localhost:8080/files/example.bin'
```

Nếu server trả `Content-Type: multipart/byteranges`, tệp đầu ra chứa **cả cấu trúc MIME**, không chỉ 20 byte dữ liệu. Không nối thẳng multipart body vào một file nhị phân mà chưa parse các part và `Content-Range`.

### 10.6. Yêu cầu ngoài độ dài

```bash
curl --http1.1 \
  -r 2000-2999 \
  -D - \
  -o ./range-error-body.txt \
  'http://localhost:8080/files/example.bin'
```

Với file 1.000 byte, response **có thể** là `416` và `Content-Range: bytes */1000`. Nhưng client phải chấp nhận khả năng server **trả full `200`** khi bỏ qua Range, hoặc một lỗi khác theo tình huống. Không dựa vào tên tệp đầu ra để phán đoán thành công.

### 10.7. HEAD và `Accept-Ranges`

```bash
curl --http1.1 -I \
  'http://localhost:8080/files/example.bin'
```

HEAD giúp quan sát metadata như `Content-Type`, `Content-Length`, `ETag` và `Accept-Ranges` **mà không tải response content**. Việc không thấy `Accept-Ranges` không chắc chắn chứng minh server không hỗ trợ; kiểm tra bằng GET Range thực tế khi cần.

### 10.8. Không tự động tin redirect hoặc download filename

Nếu dùng `curl -L` để theo redirect, kiểm tra **URL cuối**, đặc biệt khi chuyển sang object storage/signed URL. Không vô tình chuyển token/cookie sang origin không đáng tin. `Content-Disposition` chỉ đề xuất tên tải xuống, không phải khóa lưu trữ hay bằng chứng file đã xác thực.

## 11. Java `HttpClient`: tự tạo Range request

Java 11+ có `java.net.http.HttpClient` để gửi HTTP request. Ví dụ sau cố ý tải **một đoạn nhỏ** vào bộ nhớ để dễ quan sát:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class RangeProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("http://localhost:8080/files/example.bin"))
                .header("Range", "bytes=0-99")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        System.out.println("Status = " + response.statusCode());
        System.out.println("Content-Range = "
                + response.headers()
                        .firstValue("Content-Range")
                        .orElse("(none)"));
        System.out.println("Body bytes = " + response.body().length);
    }
}
```

Nếu server trả `206` đúng đoạn 0–99, thường in `Body bytes = 100`. Nếu server trả `200`, `ofByteArray()` sẽ đọc **full response body**, có thể rất lớn. Vì vậy ví dụ chỉ phù hợp **server test/file nhỏ**; downloader production cần streaming/file temp, giới hạn dung lượng, timeout, retry và kiểm tra metadata trước khi append.

### 11.1. Không chỉ kiểm tra `statusCode() == 206`

Khi xây downloader thực:

1. Parse `Content-Range` bằng parser phù hợp, kiểm tra unit, start/end/total và giới hạn số.
2. So sánh với offset đang thiếu, validator và response `Content-Encoding`.
3. Chặn ghi file nếu response là JSON lỗi hoặc media type bất ngờ.
4. Với `200`, thay thế file tạm thay vì append.
5. Với file lớn, dùng `BodyHandlers.ofFile` hoặc streaming phù hợp nhưng vẫn đảm bảo xử lý trạng thái **trước khi commit dữ liệu cuối**.
6. Không tạo file hoàn chỉnh cho tới khi byte count và integrity check PASS.

`HttpClient` hỗ trợ HTTP/2 tùy cấu hình/điều kiện, nhưng **Range semantics không đổi vì HTTP version**.

## 12. Spring Boot / Spring MVC: trả Resource có hỗ trợ Range

Ở phía Java server, Spring MVC có khả năng xử lý HTTP byte-range requests với một số kiểu trả về `Resource`/`ResponseEntity<Resource>` khi cấu hình và loại resource phù hợp. Tuy nhiên **không phải bất kỳ controller trả byte stream nào cũng tự có Range support**.

### 12.1. Một controller minh họa cho tài nguyên đã được phân quyền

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

record StoredDownload(
        Path serverControlledPath,
        String safeAsciiFilename,
        MediaType verifiedMediaType,
        String strongEtag) {
}

@RestController
@RequestMapping("/v1/files")
class DownloadController {
    private final FileCatalog files;

    DownloadController(FileCatalog files) {
        this.files = files;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id) {
        // Service phải xác thực caller và kiểm tra quyền theo file ID.
        // Path không được lấy trực tiếp từ URL hoặc filename caller gửi.
        StoredDownload asset = files.findAuthorizedDownload(id);
        Resource resource =
                new FileSystemResource(asset.serverControlledPath());

        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(asset.safeAsciiFilename())
                .build();

        return ResponseEntity.ok()
                .contentType(asset.verifiedMediaType())
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .header(HttpHeaders.ACCEPT_RANGES, "bytes")
                .header(HttpHeaders.ETAG, asset.strongEtag())
                .body(resource);
    }
}
```

`FileCatalog` là **service ứng dụng giả định**, không phải class Spring có sẵn. `findAuthorizedDownload` phải kiểm tra object-level authorization, chặn path traversal/symlink, xác minh file tồn tại/đọc được và cung cấp **strong ETag phản ánh byte của selected representation**. Không lấy `safeAsciiFilename` từ đầu vào thô mà không chuẩn hóa.

**Giới hạn của ví dụ:** Spring MVC có hỗ trợ Range cho `Resource` khi đủ điều kiện (thường yêu cầu `Resource` hỗ trợ độ dài và truy cập lặp, **không phải `InputStreamResource` chỉ đọc một lần**). Với `ResponseEntity<Resource>`, status ban đầu cần là `200` để cơ chế Range tự động của framework tham gia. Hãy kiểm tra **Spring Framework/Spring Boot version**, servlet stack, message converters và cách xử lý điều kiện `If-Range`/ETag thực tế; đoạn code không phải bảo đảm tuyệt đối mọi container đều tự xử lý chính xác mọi biến thể multi-range.

### 12.2. Vì sao không tự đặt status `206`?

Controller thường chỉ biết đã **tìm được resource**, chưa chắc đã biết Range của client có hợp lệ hoặc còn thỏa không. Nếu dùng cơ chế Range của framework, để framework tính `206`, `Content-Range`, byte count và xử lý `416` theo khả năng. Không đặt:

```java
// SAI nếu không thực sự cắt đúng dữ liệu và điền Content-Range.
return ResponseEntity.status(206)
        .body(resource);
```

`206` không có nghĩa “tải file thành công bằng mọi giá”; đó là một lời khẳng định response chứa **một phần xác định của selected representation**. Gửi toàn file dưới `206` hoặc thiếu metadata phạm vi sẽ làm client nối dữ liệu sai.

### 12.3. Một số cách triển khai không tự hỗ trợ Range

| Cách trả response | Điều cần kiểm tra |
|---|---|
| `ResponseEntity<Resource>` với `FileSystemResource` | Spring MVC version và converter có áp dụng Range/Content-Range hay không. |
| `ResponseEntity<byte[]>` | Không mặc định giả định tự xử lý Range chỉ vì là mảng byte. |
| `InputStreamResource` | Thường không thích hợp cho Range tự động cần truy cập/đọc lại; một stream có thể chỉ đọc một lần. |
| `StreamingResponseBody` | Cần logic Range riêng nếu không có lớp xử lý khác hỗ trợ. |
| Server/CDN gửi file trực tiếp | Xem tầng nào chịu trách nhiệm Range và validator, tránh hai tầng xử lý mâu thuẫn. |

Nếu cần kiểm soát thuật toán phục vụ range, có thể nghiên cứu `HttpRange` và `ResourceRegion` của Spring cùng converter hỗ trợ `ResourceRegion`, thay vì tự cắt raw header bằng `split("-")`. Với các yêu cầu nhiều range, chính sách giới hạn và xử lý `multipart/byteranges` phải thống nhất.

### 12.4. Thuật toán một range (minh họa, không phải parser HTTP hoàn chỉnh)

Với representation dài `total`, sau khi thư viện đã parse một **byte range hợp lệ**:

```text
Nếu total == 0:
    không có byte nào thỏa

Nếu yêu cầu "start-end":
    nếu start >= total: không thỏa
    nếu end < start: malformed
    actualEnd = min(end, total - 1)
    actualLength = actualEnd - start + 1

Nếu yêu cầu "start-":
    nếu start >= total: không thỏa
    actualEnd = total - 1
    actualLength = total - start

Nếu yêu cầu "-suffix":
    nếu suffix == 0: không thỏa
    actualLength = min(suffix, total)
    actualStart = total - actualLength
    actualEnd = total - 1
```

Đây là **pseudocode giải thích số học**, chưa xử lý cú pháp quoted inputs, overflow, multi-range, If-Range, conditional requests, content coding, cache hay stream error. **Không dùng trực tiếp làm HTTP server parser production**. Nên dựa trên thư viện và kiểm thử đúng ranh giới.

### 12.5. Validator và file thay đổi khi đang stream

Nếu ETag được tính lúc bắt đầu nhưng tệp bị ghi đè trong lúc gửi một phần, response có thể chứa byte không còn khớp validator. Hãy phục vụ **đối tượng bất biến/versioned object** hoặc có cơ chế đọc snapshot và lock phù hợp, để nội dung, độ dài và ETag nhất quán trong suốt response.

Một `ETag` dựa đơn thuần vào filename hay size có thể không đủ mạnh: hai file cùng kích thước nhưng byte khác nhau. `strongEtag` ở ví dụ phải đại diện cho **đúng byte của representation** theo contract, kể cả biến thể content coding.

## 13. Proxy/CDN, lỗi kết nối và tính nhất quán giữa các hop

Một GET Range có thể đi qua:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Edge
    participant O as Origin / Java
    C->>E: GET + Range: bytes=400- + If-Range: "v7"
    alt Edge có cùng representation hợp lệ
        E-->>C: 206 + Content-Range + bytes
    else Cần origin
        E->>O: Forward request / revalidate theo cache policy
        O-->>E: 206 hoặc 200/416/304
        E-->>C: Final HTTP response đúng semantics
    end
```

CDN có thể trả một phần từ cache, hợp nhất cache slices hoặc chuyển tiếp về origin theo sản phẩm/cấu hình. Một số reverse proxy không hỗ trợ multi-range, có thể buffer hoặc thay content coding. **Không mặc định backend trực tiếp tạo mọi `206`**; log và `Via`/`Cache-Status` (nếu có) có thể hỗ trợ quan sát, nhưng phải đối chiếu với route và cấu hình thật.

### 13.1. Range và HTTP/1.1, HTTP/2, HTTP/3

`Range`, `Content-Range`, `Accept-Ranges` có **cùng ngữ nghĩa HTTP** trong HTTP/1.1, HTTP/2 và HTTP/3. Điểm khác là **framing/transport**:

| Khía cạnh | HTTP/1.1 | HTTP/2/HTTP/3 |
|---|---|---|
| Truyền response content | HTTP/1.1 message framing, có thể dùng chunked trong trường hợp hợp lệ. | DATA frames trên streams, không dùng HTTP/1.1 chunked coding. |
| Range request | `Range: bytes=...` | Cùng header semantics. |
| Partial response | `206` + `Content-Range` | Cùng status và field semantics. |
| Multi-range | `multipart/byteranges` trong body | Vẫn `multipart/byteranges` trong content. |
| Timeout/lỗi stream | TCP/TLS hoặc HTTP/1.1 framing problems | Stream reset/QUIC/connection failure tùy giao thức. |

Không nhầm **HTTP DATA frames** với **byte ranges**: một DATA frame không phải “một phần byte 0–999” theo `Content-Range`. Việc chia frames là vấn đề truyền tải; Range mô tả vị trí trong representation.

### 13.2. Khi client không nhận final HTTP response

Nếu mạng ngắt hoặc TLS thất bại, client có thể **không có status code** để đọc. Nó nên giữ phần byte đã được xác minh và metadata validator nếu thích hợp, sau đó retry có giới hạn/backoff. Đừng tự gán một `500` hoặc tin rằng server đã trả `206` khi client không nhận đầy đủ headers.

### 13.3. Server đã gửi `206` nhưng stream lỗi giữa chừng

Nếu status và headers đã commit, server không thể đổi response đó thành `500` kèm JSON lỗi một cách hợp lệ. Client có thể thấy truncated body, thiếu byte so với `Content-Length` hoặc stream reset. Một downloader cần **đếm byte thực sự đã lưu**, không chỉ tin `Content-Length`/progress dự kiến.

## 14. An toàn và giới hạn khi phục vụ Range

### 14.1. Range không cấp quyền truy cập

Server phải xác thực và phân quyền cho **toàn resource**, kể cả request Range:

```http
GET /v1/tenants/t-99/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99
Authorization: Bearer TOKEN_REDACTED

```

Một user không có quyền tải file đầy đủ cũng **không được lấy 100 byte đầu** chỉ nhờ gửi `Range`. Việc đoán filename, biết ETag hoặc phát hiện `Accept-Ranges` không phải credential.

### 14.2. Không cho truy cập storage bằng path do caller khai

Không dùng:

```java
// Không an toàn: client tự kiểm soát filesystem path.
Path path = uploadDir.resolve(request.getParameter("filename"));
```

Thay bằng resource ID, kiểm tra quyền theo tenant/object, resolve đến storage key server kiểm soát, ngăn path traversal/symlink race và phục vụ đúng representation. `Range` chỉ tác động **đoạn byte của object đã được phép**, không được làm thay object đích.

### 14.3. Giới hạn các yêu cầu nhiều range bất thường

Một client có thể yêu cầu hàng trăm khoảng nhỏ, chồng lấn hoặc lộn xộn. Điều đó làm tăng overhead MIME, I/O ngẫu nhiên và CPU. Server có thể:

- Giới hạn **số range** hoặc tổng byte/overhead mỗi request.
- Bỏ qua Range và trả full `200` nếu phù hợp ngữ nghĩa.
- Gộp các ranges chồng lấn/đủ gần theo quy tắc.
- Từ chối những range sets bất thường theo khả năng và chính sách.
- Áp rate limit, timeout, auth và quota tương ứng.

Giới hạn phải được kiểm thử qua **origin và CDN**; không nên cho phép endpoint range trở thành cách khuếch đại tải I/O.

### 14.4. Parser an toàn với số lớn và khoảng âm

Không parse `Range` bằng cách tùy tiện chuyển mọi substring sang `int` hay cắt chuỗi mà không xử lý overflow, whitespace, nhiều range và cú pháp. Một field như:

```http
Range: bytes=999999999999999999999999999-
```

có thể vượt kiểu số thông thường. Server cần một HTTP range parser đủ an toàn để **từ chối hoặc xử lý hợp lệ** mà không gây overflow hoặc cấp phát bộ nhớ nguy hiểm.

### 14.5. Tránh tiết lộ metadata không cần thiết

Response `416` hoặc `206` có thể tiết lộ độ dài file. Nếu tài nguyên nhạy cảm, chỉ gửi metadata sau khi **kiểm tra quyền**. Một hệ thống có chính sách che giấu sự tồn tại của object có thể trả `404` cho người không có quyền, nhưng vẫn phải thống nhất và tránh side-channel rõ ràng.

## 15. Ma trận chẩn đoán khi Range không hoạt động

| Hiện tượng | Giả thuyết cần kiểm tra | Hành động |
|---|---|---|
| Gửi `Range` nhưng nhận `200` | Server bỏ qua Range, If-Range không khớp, CDN xử lý khác. | Coi response là full file; xem ETag/Content-Encoding và route. |
| `206` nhưng body không đúng số byte yêu cầu | Server kẹp end, multi-range, content coding hoặc lỗi truyền. | Đọc `Content-Range` thực tế và đếm byte. |
| `416` khi resume | Offset vượt file hiện tại, file đã đổi/nhỏ hơn, dữ liệu local không nhất quán. | Xem `Content-Range: bytes */N`, ETag và local size. |
| `304` khi client đang cần byte còn thiếu | `If-None-Match`/conditional GET tạo 304 trước Range. | Dùng `If-Range` phù hợp, không append 304. |
| Hai range trả một body MIME lớn hơn tổng byte file | Có `multipart/byteranges` overhead. | Parse part headers/boundary, không coi body là raw file. |
| Download resume bị hỏng sau proxy | Proxy đổi content coding, version hoặc ETag. | Giữ selected representation, validator và `Vary` nhất quán. |
| `Accept-Ranges` vắng mặt | Server không quảng bá support. | Thử Range khi được phép; kiểm tra status thực tế. |
| HEAD không trả byte | Đúng ngữ nghĩa HEAD. | GET với Range nếu muốn byte. |
| File có ETag yếu `W/"..."` | Không thích hợp làm `If-Range` để ghép byte. | Dùng strong validator hoặc tải lại. |
| Tải về file chứa JSON lỗi | Client bỏ qua `401`/`403`/`404` và chỉ ghi body. | Kiểm tra status/media type trước khi commit. |
| Client chỉ tải 100 byte nhưng lưu nhầm cả headers | Lệnh `curl -i` kết hợp output hoặc parser sai. | Dùng `-D -` và `-o` tách headers/body. |
| Range bị trả lỗi nhưng backend không có log | Edge/CDN/proxy chặn trước. | Truy vết đa hop, kiểm tra giới hạn request. |
| Byte offsets đúng nhưng file mở không được | Ghép khác version/coding, thiếu byte hoặc dữ liệu chưa flush. | Kiểm tra ETag, digest, body length và representation. |
| Server phản hồi chậm với multi-range | I/O ngẫu nhiên hoặc nhiều MIME parts. | Giới hạn ranges, xem storage/CDN, tối ưu streaming. |
| Browser tự tải nhiều đoạn | Media player/download manager đang seek. | Quan sát `Range` và `206` trong network traces. |
| Không có HTTP status | TLS/DNS/timeout/reset stream. | Phân biệt transport error với `416`/`500`. |

### 15.1. Quy trình điều tra ngắn

1. Xác định **method GET**, URI, identity và quyền object.
2. Ghi lại **`Range`** chính xác và cách client đã tính offset.
3. Xem **final status** (không chỉ `Accept-Ranges`).
4. Với `206`, parse **`Content-Range`** và xác định single-range hay multi-range.
5. Kiểm tra `ETag`/`If-Range` và nội dung của local partial file.
6. So sánh `Content-Encoding`, `Vary` và media type giữa các request.
7. Kiểm tra byte thực nhận, HTTP framing/transport và chính sách CDN/cache.
8. Không chia sẻ token, signed URL, tên file nhạy cảm hoặc raw response body khi debug.

## 16. Bài tập thực hành và đáp án

### Bài 1 — Vì sao `0-99` là 100 byte?

File có 1.000 byte, client gửi `Range: bytes=0-99`. Bao nhiêu byte được yêu cầu?

**Đáp án:** **100 byte**, vì phạm vi bao gồm cả byte đầu 0 lẫn byte cuối 99: `99 − 0 + 1 = 100`.

### Bài 2 — Phạm vi mở

File dài 1.000 byte, request `Range: bytes=400-`. Nếu đáp ứng một range, đoạn và số byte là gì?

**Đáp án:** **Byte 400–999**, tổng **600 byte**.

### Bài 3 — Suffix range

File dài 1.000 byte, request `Range: bytes=-200`. Byte nào được phục vụ?

**Đáp án:** **Byte 800–999**, 200 byte cuối. Khác với `bytes=200-`.

### Bài 4 — Suffix lớn hơn file

File dài 150 byte; client gửi `Range: bytes=-200`. Có nhất thiết trả `416` không?

**Đáp án:** Không. Suffix 200 dài hơn file nhưng có thể thỏa bằng **toàn bộ 150 byte** trong `206`, hoặc server có thể bỏ qua Range và trả `200`.

### Bài 5 — Client yêu cầu vượt byte cuối

Representation 1.000 byte, request `bytes=900-1200`. Một response `206` hợp lệ có thể có `Content-Range` nào?

**Đáp án:** **`Content-Range: bytes 900-999/1000`**, body 100 byte. Server kẹp phần cuối vào chiều dài thực.

### Bài 6 — Không có byte thỏa mãn

File 1.000 byte, request `Range: bytes=2000-2999`. Response `416` có thể chứa header nào báo chiều dài?

**Đáp án:** **`Content-Range: bytes */1000`**. Đó là độ dài hiện tại, không phải một range đã phục vụ.

### Bài 7 — `200` sau `Range`

Client có 400 byte đầu, gửi `bytes=400-` nhưng nhận `200 OK` và body toàn file. Có được append không?

**Đáp án:** **Không.** `200` có nghĩa server trả full selected representation. Client phải xử lý như tải lại/ghi thay thế, không nối byte vào partial cũ.

### Bài 8 — `Accept-Ranges` vắng mặt

HEAD response không có `Accept-Ranges`. Có chắc GET `Range` không được hỗ trợ?

**Đáp án:** Không. Trường vắng mặt không chứng minh không hỗ trợ. Cần kiểm tra GET Range thực tế và status.

### Bài 9 — `Range` trên POST

Client gửi POST body và `Range: bytes=0-99` để “upload 100 byte đầu”. HTTP có tự hiểu là partial upload không?

**Đáp án:** **Không.** `Range` được định nghĩa cho GET, không tạo upload resumable. Cần giao thức/endpoint gửi part riêng.

### Bài 10 — `Content-Length` trong `206`

Response `206` có `Content-Range: bytes 400-999/1000`. Nếu một range đơn giản và không có overhead, `Content-Length` có thể bằng bao nhiêu?

**Đáp án:** **600 byte**. Tổng representation là 1.000 byte, không phải response length.

### Bài 11 — Multipart nhiều range

Client yêu cầu `0-9,100-109` và nhận `multipart/byteranges`. Có thể lấy toàn body rồi nối trực tiếp thành 20 byte file gốc không?

**Đáp án:** Không. Body có **boundary, part headers và Content-Range**; phải parse từng part rồi đặt byte vào đúng offsets.

### Bài 12 — Multipart download khác upload

`multipart/byteranges` có cần `Content-Disposition: form-data; name="file"` cho mỗi part không?

**Đáp án:** Không. Đó là format cho **nhiều đoạn biểu diễn trong response**, không phải form upload. Mỗi part dùng `Content-Range` phù hợp.

### Bài 13 — Strong và weak ETag

Server chỉ trả `ETag: W/"v7"`. Client có nên dùng `If-Range: W/"v7"` để ghép byte chắc chắn không?

**Đáp án:** **Không.** `If-Range` với entity-tag cần **strong validator**, không được tạo từ weak ETag. Muốn chắc cùng byte, dùng strong ETag hoặc cơ chế integrity/phiên bản khác.

### Bài 14 — File thay đổi khi resume

Client lưu 400 byte của v7, gửi `Range: bytes=400-` + `If-Range: "v7"`; server trả `200` với v8. Client phải làm gì?

**Đáp án:** **Bỏ phần v7 khi ghép**, ghi/nhận lại full v8, cập nhật validator và xác minh. Không append body `200` vào partial v7.

### Bài 15 — `If-None-Match` khác `If-Range`

Request có `If-None-Match: "v7"` và `Range`, server trả `304`. Có byte mới nào để hoàn tất file tạm không?

**Đáp án:** Không. `304` không mang response content. Muốn tải phần thiếu của cùng phiên bản, cân nhắc `If-Range` với strong validator và xử lý status đúng.

### Bài 16 — Gzip và byte offsets

Client lưu 500 byte đầu của identity representation nhưng lần resume server chọn gzip representation. Có được nối cùng offset 500 không?

**Đáp án:** Không. Range byte được tính trên **selected representation**; byte gzip khác identity. Phải chọn coding/validator nhất quán hoặc tải lại.

### Bài 17 — Resource rỗng

Một file dài 0 byte. Client gửi `Range: bytes=0-0`. Có byte 0 để server trả không?

**Đáp án:** Không. File rỗng không có byte nào; server có thể báo `416` với `Content-Range: bytes */0` hoặc bỏ qua Range trả `200` content rỗng.

### Bài 18 — Range và quyền truy cập

Một user không được tải file `f-42` nhưng thử `Range: bytes=0-10`. Có được cung cấp 11 byte đầu không?

**Đáp án:** **Không.** Range không phải bypass auth; server phải kiểm tra object-level authorization trước khi phục vụ bất kỳ byte hoặc metadata nhạy cảm nào.

### Bài 19 — HEAD có tải byte không?

Client gửi HEAD và nhận `Content-Length: 1000`. Có phải server gửi theo 1.000 byte body không?

**Đáp án:** Không. HEAD response **không có content**; `Content-Length` nếu xuất hiện mô tả độ dài content mà GET tương ứng sẽ gửi.

### Bài 20 — Range và các phiên bản HTTP

Một client dùng HTTP/2, origin dùng HTTP/1.1 qua proxy. Có phải proxy phải chuyển Range thành một giao thức khác?

**Đáp án:** Không. `Range`/`Content-Range` giữ ngữ nghĩa HTTP qua phiên bản; proxy chuyển framing/headers theo quy tắc, không thay ý nghĩa byte offsets.

### Bài 21 — Server cắt đúng byte nhưng ETag sai

Origin trả `206` cho byte của file mới nhưng giữ strong ETag của file cũ. Rủi ro?

**Đáp án:** Client/cache có thể tin hai đoạn từ một representation và **ghép thành file hỏng**. Validator phải nhất quán với byte thực tế của selected representation.

### Bài 22 — Không nhận được status

Client tải được 200 byte rồi TLS/transport reset trước khi nhận final response đầy đủ của request tiếp theo. Có thể kết luận server trả `416` không?

**Đáp án:** Không. Đây có thể là lỗi transport **không có HTTP status**. Giữ phần byte đã xác minh, điều tra kết nối và retry theo chính sách có giới hạn.

## 17. Checklist triển khai Range đúng ngữ nghĩa

| Câu hỏi kiểm tra | Kết quả mong muốn |
|---|---|
| Endpoint là GET của representation được xác định rõ? | Không dùng Range làm upload protocol. |
| Đã xử lý các dạng `start-end`, `start-`, `-suffix`? | Số học 0-based, inclusive, bounds đúng. |
| Có xử lý resource rỗng và offset vượt cuối? | Không overflow; `416`/`200` theo quy tắc. |
| Có phân biệt `206`/`200`/`416`/`304`? | Client xử lý từng status riêng, không append mù quáng. |
| `Content-Range` có đúng với body và total length? | Có start/end/total hợp lệ, byte count chính xác. |
| Có kiểm tra `Accept-Ranges` nhưng không tin quá mức? | Dùng làm capability hint; final status quyết định. |
| Multi-range có giới hạn và parser MIME đúng? | Có boundary/part `Content-Range`, tránh DoS/mơ hồ. |
| Có phân biệt `multipart/byteranges` với form-data? | Có; không tìm part `name="file"` ở download. |
| Có strong validator cho resume khi cần? | ETag phù hợp byte của selected representation. |
| `If-Range` có đúng strong validation và fallback? | Nếu đổi version, full `200` và client tải lại. |
| Conditional GET/`304` có được xử lý trước Range? | Có; không xem `304` là một partial response. |
| `Content-Encoding` có nhất quán? | Không trộn byte gzip/identity hoặc các biến thể khác. |
| Cache/`Vary` có bảo toàn representation? | Không ghép slices khác ETag/variant. |
| Có policy cho file private? | Auth theo object, Cache-Control phù hợp, không lộ size tùy tiện. |
| HTTP/1.1–HTTP/3 có cùng ngữ nghĩa? | Có; chỉ framing/transport khác nhau. |
| Backend file có ổn định khi streaming? | Không đổi byte, length và ETag trong cùng response. |
| Spring Resource có hỗ trợ Range trên phiên bản thật? | Có integration test cho 206, 416, multi-range, If-Range. |
| Client có ghi temp file và kiểm tra integrity? | Có byte count, validator, digest khi cần và commit sau khi hoàn tất. |
| Có giới hạn ranges và I/O đồng thời? | Có chống multi-range abuse, rate limit, timeout. |
| Có kiểm tra cả origin và CDN? | Có log/status của chặng phát response và content coding. |
| Ví dụ `curl` có tách headers và body? | Có `-D -`, `-o`; không ghi headers vào binary output. |
| Có phân biệt HTTP error với transport failure? | Có; không tự suy status nếu chưa nhận final response. |

## Ghi nhớ

**`Range` là request field của GET để yêu cầu một phần của selected representation.** `bytes=0-99` là 100 byte đầu; `bytes=500-` là từ 500 tới cuối; `bytes=-200` là 200 byte cuối. Khi phục vụ một range, server dùng **`206 Partial Content`** và **`Content-Range`**; khi không thỏa có thể dùng **`416`**; khi bỏ qua Range hoặc validator `If-Range` không khớp có thể trả **`200 OK`** với toàn biểu diễn.

**Tải tiếp an toàn không chỉ là nối byte.** Client cần xác minh status, offset, tổng độ dài, **strong ETag/If-Range**, content coding và tính toàn vẹn của dữ liệu tạm. Với nhiều range, `multipart/byteranges` là cấu trúc MIME của **response**, khác `multipart/form-data` của upload. Mọi đoạn byte đều phải tuân thủ authorization, caching, giới hạn tài nguyên và HTTP semantics nhất quán qua client, CDN và origin.

**Tài liệu chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: Range Requests, Content-Range, If-Range, 206 và 416); RFC 9111 (*HTTP Caching*: partial content và combining responses); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 2046 (*MIME multipart*). RFC 7233 là tài liệu lịch sử về range requests đã được RFC 9110 thay thế về ngữ nghĩa HTTP. Với Spring MVC `Resource`/`ResourceRegion`, Java `HttpClient`, `curl` và CDN, hãy kiểm thử trên **đúng phiên bản triển khai và selected representation thực tế**.
