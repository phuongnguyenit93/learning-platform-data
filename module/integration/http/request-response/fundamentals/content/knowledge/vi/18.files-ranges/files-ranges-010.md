# Tải lại từng phần, phát hiện tệp thay đổi và kiểm tra toàn vẹn

Một ứng dụng cần tải tệp 2 GiB về máy người dùng. Mạng ngắt sau khi client ghi được 700 MiB; hôm sau người dùng bấm “Tiếp tục”. Nếu client chỉ đọc kích thước tệp tạm rồi gửi `Range: bytes=<offset>-`, ứng dụng có thể tiết kiệm băng thông **hoặc** vô tình ghép 700 MiB từ phiên bản cũ với phần còn lại của phiên bản mới. Ngay cả khi số byte cuối cùng bằng kích thước mong đợi, tệp vẫn có thể **bị hỏng** hoặc không phải đúng bản mà người dùng định tải.

Tải lại từng phần (resume/partial re-download) vì thế là bài toán phối hợp **HTTP semantics**, **quản lý phiên bản biểu diễn**, **trạng thái ghi tệp** và **xác minh tính toàn vẹn**. `Range` giúp yêu cầu byte còn thiếu; `If-Range` cùng **strong validator** giúp tránh trộn hai phiên bản; `Content-Range` xác nhận offset thực trả; còn size, checksum hoặc digest theo hợp đồng giúp phát hiện dữ liệu thiếu, trùng hoặc sai nội dung. Những cơ chế đó giải quyết **những vấn đề khác nhau** và không thể thay thế tùy tiện cho nhau.

Bài học thuộc chương **Tệp và phạm vi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Module đặt mục tiêu hiểu hành trình HTTP request–response qua URL, method, status code, header, body, các phiên bản giao thức và kết nối, cùng khả năng phân tích cache, redirect, content negotiation và lỗi truyền tải. Bài này tập trung vào **tải tệp xuống**, đặc biệt là các lượt GET bị gián đoạn, cách phục hồi an toàn và kiểm tra dữ liệu sau khi kết hợp nhiều response.

Sau bài học, bạn sẽ:

- Phân biệt **tải lại từ đầu**, **tải tiếp một phần**, **tải một đoạn cố định** và **tải song song nhiều đoạn**.
- Hiểu tại sao `200`, `206`, `304`, `412`, `416` và lỗi truyền tải cần những nhánh xử lý khác nhau.
- Dùng strong ETag/`If-Range` để phát hiện representation thay đổi; biết giới hạn của `Last-Modified`, weak ETag và metadata tên tệp.
- Xác định byte offsets đúng khi có `Content-Encoding`, content negotiation, `Vary`, CDN hoặc redirect.
- Phân biệt **đúng số byte**, **đúng phiên bản**, **đúng checksum**, **đúng nguồn tin cậy** và **ghi tệp bền vững**.
- Xây dựng state machine và quy trình lưu file tạm có thể phục hồi sau crash.
- Thực hành bằng `curl`, Java `HttpClient` và thiết kế endpoint Spring MVC phù hợp.
- Viết test cho network reset, resource đổi version, partial body, phạm vi lệch và checksum sai.

## 1. “Đã nhận đủ byte” chưa đồng nghĩa “đúng tệp”

Giả sử representation v7 gồm 1.000 byte. Client đã nhận offset **0–399**, rồi mất kết nối. Sau đó server đổi tài nguyên thành v8, vẫn dài **1.000 byte**.

```text
Tệp v7: [ byte 0........399 ][ byte 400........999 ]
Client: [ đã lưu v7 0..399 ][        chưa có        ]

Tệp v8: [ byte 0........399 ][ byte 400........999 ]
                             \_____________________/
                                khác v7 ở vài vị trí

Ghép sai: [ v7 0..399 ][ v8 400..999 ]
```

Kết quả ghép sai vẫn có **1.000 byte**, nhưng không đại diện cho v7 cũng không đại diện cho v8. Nếu là ZIP, PDF, ảnh, media hoặc executable, file có thể không mở được hoặc sinh kết quả sai âm thầm.

### 1.1. Bốn lớp kiểm tra không được đánh đồng

| Cấp kiểm tra | Câu hỏi trả lời | Ví dụ | Điều **không** chứng minh |
|---|---|---|---|
| **Số byte** | Đã nhận đúng độ dài kỳ vọng? | 1.000 byte trên đĩa. | Không chứng minh từng byte đúng. |
| **Phạm vi byte** | Mỗi phần nằm đúng offset? | `Content-Range: bytes 400-999/1000`. | Không bảo đảm cùng phiên bản. |
| **Phiên bản biểu diễn** | Phần mới có cùng selected representation? | Strong ETag `"v7"`, `If-Range`. | ETag không tự là checksum hay chữ ký. |
| **Tính toàn vẹn** | Nội dung cuối có khớp giá trị tin cậy? | SHA-256 từ manifest đáng tin. | Không tự xác thực nguồn nếu manifest cũng không đáng tin. |

Một hệ thống quan trọng còn cần lớp thứ năm: **độ bền của việc ghi file**. Nếu byte trong RAM đã đúng nhưng không được ghi an toàn xuống đĩa trước khi đánh dấu hoàn tất, lần khởi động sau vẫn có thể thấy file thiếu hoặc bị hỏng.

### 1.2. Ba mục tiêu sử dụng HTTP khác nhau

**Tải tiếp (resume):** client đã có **prefix liên tục** dài N byte, muốn lấy từ N tới cuối:

```http
Range: bytes=400-
If-Range: "file-v7"
```

**Tải một đoạn cố định:** client muốn đọc một khoảng có chủ đích (ví dụ metadata nằm gần cuối object):

```http
Range: bytes=900-999
```

**Tải song song:** client chia đối tượng thành nhiều khoảng không chồng lấn, phát nhiều GET riêng và ghi vào đúng offset. Cách này phức tạp hơn vì mọi worker phải dùng **cùng selected representation**, kiểm soát race và chỉ hoàn tất khi **không còn lỗ hổng**.

`Range` của HTTP **không tự tạo upload resumable**. Nếu người dùng đang *gửi* file lên server, cần giao thức/session upload riêng, không dùng `Range` của GET như quy tắc ghi tiếp.

## 2. Vòng đời một download bị gián đoạn

### 2.1. Lượt GET ban đầu

Client bắt đầu bằng GET thông thường, yêu cầu một representation ổn định, chẳng hạn không nén thêm bởi HTTP:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Accept-Encoding: identity

```

Origin trả metadata:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="archive.bin"
Content-Length: 1000
ETag: "archive-v7"
Accept-Ranges: bytes
Cache-Control: private, max-age=60

[dự kiến 1000 byte, kết nối ngắt sau khi client lưu 400 byte]
```

Các dòng trong ngoặc vuông là **chú thích**, không phải response body thật. Lưu ý:

- `Content-Length: 1000` là số byte của **response content** được kỳ vọng cho `200` này, không nói client đã thực sự nhận đủ.
- `ETag: "archive-v7"` là **strong entity-tag** nếu server cấp theo đúng ngữ nghĩa (không có tiền tố `W/`).
- `Accept-Ranges: bytes` quảng bá hỗ trợ byte ranges, **không bảo đảm** mọi lượt resume sẽ trả `206`.
- `Cache-Control: private` là chính sách minh họa, không thay thế authorization của endpoint.
- `Content-Disposition` gợi ý tên lưu, không phải định danh phiên bản hoặc đường dẫn tin cậy.

### 2.2. Mất kết nối sau 400 byte thực nhận

Client phải phân biệt:

```text
Server dự định gửi:    1000 byte
Socket nhận được:       425 byte (giả sử)
Ứng dụng xử lý được:    420 byte
File tạm ghi thành công:400 byte
Prefix đã xác minh:    400 byte
Byte còn thiếu đầu:    400
```

**Offset để resume phải dựa trên phần byte đã lưu và xác minh**, không dựa vào `Content-Length`, thống kê socket hay progress UI. Nếu ứng dụng đã nhận 420 byte nhưng chỉ ghi được 400, request `bytes=420-` sẽ tạo một khoảng thiếu **20 byte**.

### 2.3. Lượt GET tiếp tục

Khi có strong ETag tương ứng với prefix đã lưu:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "archive-v7"
Accept-Encoding: identity

```

Ý nghĩa: “Nếu selected representation hiện vẫn khớp validator v7, hãy gửi phần bắt đầu tại offset 400. Nếu không, gửi lại toàn bộ.”

Đây là một **GET** thông thường có hai request fields quan trọng; server vẫn phải xử lý authentication, authorization, HTTP preconditions và policy Range.

### 2.4. Nếu server còn v7

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 400-999/1000
Content-Length: 600
ETag: "archive-v7"
Accept-Ranges: bytes

[600 byte của cùng selected representation v7]
```

Client phải xác nhận:

1. Status đúng là **`206`**, không phải `200`.
2. `Content-Range` mô tả **`400–999` của total `1000`**.
3. Phần body thực nhận có **600 byte** nếu response hoàn chỉnh.
4. Validator/representation variant/content coding không mâu thuẫn.
5. Các byte ghi vào file tạm bắt đầu đúng offset 400, không ghi lặp byte 399.
6. Tổng file cuối có đủ byte và vượt qua integrity check.

### 2.5. Nếu server đã thay sang v8

Với `If-Range: "archive-v7"` không khớp, server bỏ qua Range và thường trả full `200`:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1100
ETag: "archive-v8"

[1100 byte đầy đủ của v8]
```

**Không nối body `200` vào prefix v7**. Client phải tải/ghi lại representation v8 từ đầu, cập nhật validator và size. Nếu body v8 cũng bị gián đoạn, client có thể giữ phần v8 đã xác minh và tiếp tục với validator mới trên lượt GET sau.

### 2.6. Tổng quan quyết định bằng sơ đồ

```mermaid
flowchart TD
    A["Có N byte prefix đã lưu + metadata"] --> B["GET Range: bytes=N- + If-Range: strong ETag"]
    B --> C{"Final status?"}
    C -- "206" --> D["Parse Content-Range, variant, validator, byte count"]
    D --> E{"Đúng offset và byte đã nhận?"}
    E -- "Có" --> F["Ghi theo offset, kiểm tra integrity khi đủ"]
    E -- "Không" --> G["Không ghép, tải lại hoặc báo lỗi"]
    C -- "200" --> H["Full representation: thay file tạm"]
    C -- "416" --> I["Đối chiếu total, validator, local prefix, integrity"]
    C -- "304 / 412 / 401 / 403 / 404" --> J["Xử lý điều kiện/quyền, không append"]
    C -- "Không có final response" --> K["Lỗi transport; chỉ giữ byte đã xác minh"]
    F --> L{"Tất cả kiểm tra PASS?"}
    H --> L
    L -- "Có" --> M["Commit/rename file tạm an toàn"]
    L -- "Không" --> G
```

**Status là bước phân nhánh đầu tiên, không phải bước kiểm tra duy nhất.**

## 3. Kiểm tra đúng byte ranges và `Content-Range`

HTTP byte ranges dùng đơn vị `bytes`, chỉ số đếm từ **0** và **gồm cả hai đầu**. Với representation có N byte, offset hợp lệ là `0` đến `N - 1`.

### 3.1. Ba dạng request cơ bản

| Request | Nghĩa | Với representation 1.000 byte |
|---|---|---|
| `Range: bytes=0-99` | Byte 0 đến 99. | 100 byte đầu. |
| `Range: bytes=400-` | Byte từ 400 đến cuối. | 600 byte, từ 400 đến 999. |
| `Range: bytes=-200` | 200 byte cuối. | Byte 800 đến 999. |
| `Range: bytes=900-1200` | Khoảng được yêu cầu vượt cuối. | Có thể kẹp thành 900–999, 100 byte. |
| `Range: bytes=1000-` | Bắt đầu ở offset bằng total. | Không còn byte để phục vụ. |
| `Range: bytes=2000-3000` | Hoàn toàn ngoài representation. | Không có byte nào thỏa. |

Công thức cho một đoạn byte đơn hợp lệ:

\[
\operatorname{count}=\operatorname{last}-\operatorname{first}+1.
\]

Không nhầm `bytes=400-` (“từ 400”) với `bytes=-400` (“400 byte cuối”). Với suffix dài hơn file, server có thể trả toàn bộ file. Với resource rỗng, không có byte 0.

### 3.2. `Content-Range` mô tả đoạn thực sự trả

Ví dụ:

```http
Content-Range: bytes 400-999/1000
```

Phân tích:

- `bytes` là range unit.
- `400`: vị trí byte đầu trong selected representation.
- `999`: vị trí byte cuối, **được tính**.
- `1000`: tổng độ dài selected representation.

Khác với request `Range: bytes=400-`, **`Content-Range` dùng dấu cách sau `bytes` và có `/total`**. Một client phải parse đúng cú pháp thay vì tách tùy ý trên dấu `-`.

### 3.3. `Content-Length` của `206` không phải total file

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 400-999/1000
Content-Length: 600

[600 byte thực tế]
```

Ở đây **600** là độ dài response content, **1.000** là độ dài representation. `Content-Length` không thay `Content-Range`.

### 3.4. Khi response không đúng yêu cầu

Client đã lưu 400 byte đầu nhưng nhận:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 399-999/1000
Content-Length: 601

[601 byte]
```

Không thể append mù quáng **601 byte** vào cuối file tạm: byte 399 đã có, tạo dữ liệu bị lặp. Một client có thể chọn đọc dữ liệu có overlap rồi ghi đúng vị trí sau khi kiểm tra, nhưng chính sách đơn giản và an toàn hơn là **chỉ chấp nhận `first = verifiedPrefixBytes`** cho thuật toán tải tiếp prefix.

Tương tự, nếu server trả `Content-Range: bytes 400-999/1000` nhưng body thực nhận chỉ 590 byte rồi stream kết thúc, **không đánh dấu đoạn 600 byte đã hoàn thành**.

### 3.5. Multi-range và dữ liệu không liên tục

Client có thể gửi:

```http
Range: bytes=0-99,400-499
```

Server có thể trả `206` với `Content-Type: multipart/byteranges; boundary=...`. Trong trường hợp này, body gồm **boundary, MIME part headers và nội dung từng đoạn**. Mỗi part có `Content-Range` riêng, không được lấy toàn multipart body nối thẳng vào file nhị phân.

Tải tiếp prefix đơn **không cần multi-range**. Nếu áp dụng multi-range hoặc tải song song, phải quản lý **tập các khoảng byte đã có**, phát hiện gaps/overlap và xác minh mọi part thuộc cùng representation.

### 3.6. Status `416` không xác nhận file đã hoàn tất

Giả sử client có 1.000 byte local và gửi `Range: bytes=1000-`. Server có thể trả:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

`Content-Range: bytes */1000` công bố total length hiện tại. Nó **không** chứng minh 1.000 byte local có nội dung đúng; file có thể bị ghi nhầm, thay đổi version hoặc giải nén khác. Client phải so sánh validator/variant và integrity trước khi kết thúc.

`416` cũng có thể phát sinh khi server từ chối một tập range bất thường. Server có quyền bỏ qua `Range` để trả full `200`. Không thiết kế downloader coi `416` là “download complete” trong mọi trường hợp.

## 4. Phát hiện thay đổi bằng validator HTTP

Một downloader không thể chỉ dựa vào URI, tên file hoặc byte length. Cần một cách nhận biết selected representation đã thay đổi giữa các lượt GET.

### 4.1. Strong ETag và weak ETag

Hai ví dụ **riêng biệt**:

```text
ETag: "archive-v7"        # strong ETag
ETag: W/"archive-v7"      # weak ETag
```

`W/` biểu thị **weak validator**. Các dấu `#` chỉ là chú thích; không có nghĩa server gửi hai header ETag mâu thuẫn cùng lúc.

| Validator | Dùng để ghép bytes được không? | Tại sao |
|---|---|---|
| **Strong ETag** `"archive-v7"` | Phù hợp với `If-Range` nếu server tạo đúng. | Strong comparison phục vụ xác định cùng representation byte. |
| Weak ETag `W/"archive-v7"` | **Không** được client đưa vào `If-Range`. | Có thể tương đương ngữ nghĩa nhưng khác octets. |
| Tên tệp `archive.bin` | Không. | Cùng tên có thể là phiên bản khác. |
| `Content-Length: 1000` | Không. | Cùng kích thước có thể khác byte. |
| `Content-Type: application/zip` | Không. | Media type không định danh một content version. |
| `Last-Modified` bất kỳ | Chưa đủ. | Timestamp có thể không phải strong validator. |

ETag là **opaque value** do server cấp. Nó **không bắt buộc là SHA-256 hay MD5**. Một strong ETag có thể dựa vào object version bất biến hoặc digest phù hợp, nhưng phải bảo đảm strong comparison không khẳng định byte giống nhau khi representation thực tế đã thay đổi.

### 4.2. `If-Range`: nếu đúng phiên bản thì chỉ tải phần thiếu

```http
Range: bytes=400-
If-Range: "archive-v7"
```

Khi strong validator còn khớp và Range được xử lý, server có thể trả `206`. Khi validator không khớp, server **bỏ qua Range** và xử lý GET bình thường, thường là `200` full representation.

**Không trả `412` chỉ vì `If-Range` không khớp**: mục đích của `If-Range` là lấy full representation mới ngay trong cùng request, tránh một vòng `412` rồi GET lại.

### 4.3. Không dùng weak ETag trong `If-Range`

```http
If-Range: W/"archive-v7"
```

Client **không được tạo** header trên với weak entity-tag. Một downloader chỉ có weak ETag nên tìm cơ chế version/digest đáng tin khác hoặc **tải lại toàn bộ** khi không thể chắc chắn rằng byte đã lưu thuộc cùng representation.

### 4.4. HTTP-date và `Last-Modified`: đường dự phòng có điều kiện

`If-Range` có thể mang HTTP-date:

```http
Range: bytes=400-
If-Range: Wed, 21 Oct 2015 07:28:00 GMT
```

Theo quy tắc HTTP, **client chỉ được tạo date-based `If-Range` khi không có entity-tag cho representation và ngày đó là strong validator**. Không dùng timestamp bất kỳ hoặc `Date` (thời điểm tạo response) thay cho `Last-Modified`. Một file có thể thay đổi nhiều lần trong cùng giây; `Last-Modified` không luôn đủ mạnh để nối byte an toàn.

Server đánh giá HTTP-date của `If-Range` bằng **exact match** với validator ngày của selected representation theo quy tắc, không so sánh kiểu “cũ hơn thì vẫn được”. Nếu không phù hợp, server bỏ qua Range.

### 4.5. `If-Range` khác những conditional GET headers khác

| Request field | Mục đích | Kết quả điển hình khi điều kiện không phù hợp |
|---|---|---|
| `If-Range: "v7"` + `Range` | Nếu vẫn là v7, lấy phần thiếu; nếu không, lấy full. | Bỏ qua Range, thường `200`. |
| `If-Match: "v7"` | Chỉ thực hiện method khi strong condition khớp. | `412 Precondition Failed` có thể xảy ra. |
| `If-None-Match: "v7"` với GET | Nếu representation chưa đổi thì không tải lại body. | Khi tag khớp, `304 Not Modified` có thể xảy ra. |
| `If-Unmodified-Since: <date>` | Điều kiện rằng representation không đổi sau thời điểm. | `412` có thể xảy ra. |
| `If-Modified-Since: <date>` | Conditional GET/HEAD dựa trên thời điểm sửa. | `304` có thể xảy ra. |

`If-None-Match` thích hợp để **revalidate một cached representation đầy đủ**, nhưng không phải thay thế trực tiếp của `If-Range` để lấy các byte **chưa từng lưu**. `304` không chứa content, không tự hoàn thiện một file tạm thiếu dữ liệu.

### 4.6. Khi ETag thay đổi nhưng body chưa chắc thay đổi

ETag có thể đổi vì server triển khai lại cách đánh version hoặc representation selector thay đổi. Dù body có thể giống nhau, client không được **tự quyết định strong ETag mới “tương đương” tag cũ**. Muốn ghép an toàn phải dựa vào quy tắc validator hoặc một phép xác minh nội dung đáng tin khác, không phải giả định hai version IDs là giống nhau.

## 5. “Cùng URL” vẫn có thể là hai selected representations

Byte ranges luôn áp dụng cho **selected representation**, không phải chuỗi Unicode sau decode, tên tệp hoặc “file gốc” trừ khi những thứ đó đúng là representation đang được chọn.

### 5.1. `Accept-Encoding` và `Content-Encoding`

Giả sử cùng tài liệu có:

| Representation | Content coding | Tổng độ dài giả định |
|---|---|---:|
| Identity | Không có `Content-Encoding` | 1.000 byte |
| Gzip | `Content-Encoding: gzip` | 420 byte |

`Range: bytes=400-` với identity còn **600 byte**, còn với gzip chỉ còn **20 byte**. Nếu client lưu 400 byte identity rồi nhận 20 byte gzip, ghép lại sẽ tạo file sai, dù hai lượt GET dùng cùng URL.

Trong HTTP, vị trí của byte ranges trên content-encoded representation tính theo **byte đã áp content coding**, không phải byte sau giải nén. Một số HTTP clients có thể tự giải nén, khiến **số byte trong ứng dụng** khác byte trên wire.

### 5.2. `Accept-Encoding: identity` để giảm biến động

Khi cần tải file nhị phân có thể tiếp tục, client có thể chọn:

```http
Accept-Encoding: identity
```

Nhưng đây là ý định chọn representation, **không thay thế kiểm tra response**. Client vẫn phải xác minh `Content-Encoding`, ETag, `Content-Range` và hành vi CDN. Cũng không nên nhầm `Content-Type: application/zip` (định dạng ZIP) với `Content-Encoding: gzip` (HTTP coding).

### 5.3. `Vary` và content negotiation

Server có thể chọn bản PDF hoặc CSV theo `Accept`, bản tiếng Việt hay tiếng Anh theo `Accept-Language`, gzip hay identity theo `Accept-Encoding`. Response/caching cần `Vary` thích hợp khi request fields quyết định biểu diễn.

Client resume phải giữ **ngữ cảnh chọn representation** hoặc versioned URL cụ thể. Không trộn:

- PDF bytes với CSV bytes;
- Identity bytes với gzip bytes;
- Language variant A với B;
- File v7 với v8;
- Body được HTTP client tự decode với body chưa decode.

### 5.4. Response redirect và object storage

Một API có thể chuyển hướng tới signed URL:

```text
GET /v1/files/f-42/download      → 302 Found + Location
GET https://storage.example/...  → 200 hoặc 206 từ storage
```

Client phải kiểm tra **response cuối** thực sự gửi byte, không mặc định ETag ở response redirect hoặc API origin giống strong ETag của object storage. HTTP clients có thể giới hạn việc chuyển headers/credentials qua redirect. Signed URL cần được bảo vệ; không gửi bearer token của origin sang host không tin cậy.

### 5.5. Cache/CDN có thể trả `206` trước origin

Một CDN có thể phục vụ Range từ cache hoặc origin; cache chỉ được kết hợp các partial responses khi đáp ứng quy tắc **cùng selected representation** và validators tương ứng. Hai slices cùng URL nhưng khác strong ETag **không được ghép** chỉ vì tổng byte đủ.

Đừng xem `206` là bằng chứng Java controller của origin đã trực tiếp xử lý request. Để điều tra, dùng log/correlation ID, `Via`/`Cache-Status` khi có và so sánh content coding/validator ở các chặng.

## 6. Kiểm tra toàn vẹn: size, validator, checksum và nguồn tin cậy

Cơ chế HTTP `If-Range` hỗ trợ tránh trộn các **phiên bản representation khác nhau** khi server và cache hoạt động đúng. Nhưng một hệ thống vẫn nên xác minh nội dung nếu **file có giá trị cao**, được lưu lâu, được thực thi hoặc phục vụ nghiệp vụ quan trọng.

### 6.1. So sánh độ dài: bước cần nhưng chưa đủ

Ví dụ một tệp dự kiến dài 1.000 byte:

```text
Trường hợp A: 1000 byte đúng        → size PASS
Trường hợp B: 1000 byte khác v7     → size PASS nhưng nội dung sai
Trường hợp C:  999 byte            → size FAIL
Trường hợp D: 1001 byte, lặp 1 byte → size FAIL
```

Nếu cần độ dài tuyệt đối, client phải kiểm tra **byte thực có trên đĩa**, không chỉ `Content-Length`/`Content-Range` do server khai. Số byte trùng nhau không xác nhận từng byte giống nhau.

### 6.2. ETag mạnh giúp phát hiện thay đổi, không mặc nhiên là checksum

Một giá trị:

```http
ETag: "version-884"
```

có thể là strong ETag hợp lệ nếu origin tạo và quản lý đúng theo byte representation. Nhưng client **không thể** tính SHA-256 từ file rồi so trực tiếp với `"version-884"`. Nó là **opaque validator**, không phải digest format bắt buộc.

Đặc biệt với object storage, ETag của một đối tượng được upload nhiều phần hoặc được xử lý bằng một cơ chế mã hóa có thể **không bằng MD5 của file**. Không dựa vào hình dạng ETag, dấu gạch ngang hoặc chiều dài chuỗi để suy “đây chắc chắn là MD5”.

### 6.3. Hash toàn tệp sau khi ghép

Giả sử một manifest tin cậy công bố:

```json
{
  "objectId": "f-42",
  "version": "archive-v7",
  "length": 1000,
  "digest": {
    "algorithm": "sha-256",
    "hex": "GIÁ_TRỊ_HEX_SHA256_ĐÃ_ĐƯỢC_XÁC_MINH"
  }
}
```

Chuỗi `GIÁ_TRỊ_HEX_SHA256_ĐÃ_ĐƯỢC_XÁC_MINH` là **placeholder**, không phải một SHA-256 hợp lệ; ví dụ này mô tả **cấu trúc metadata do ứng dụng định nghĩa**, không phải schema JSON chuẩn của HTTP. Trong triển khai thật, manifest phải có digest **đúng cú pháp và thực sự khớp** với byte file.

Quy trình xác minh:

1. Hoàn tất việc ghi các byte vào đúng offset.
2. Xác định chính xác tập byte được tính hash (ví dụ **toàn file đã lưu ở dạng identity**).
3. Đọc lại toàn bộ byte file tạm để tính digest theo thuật toán đã thỏa thuận.
4. So sánh digest một cách chính xác với giá trị kỳ vọng lấy từ nguồn tin cậy.
5. Chỉ commit file khi tổng size và digest đều khớp.

Hash SHA-256 phát hiện nội dung khác nhau với xác suất va chạm cực thấp cho mục tiêu integrity thông thường; nó **không tự bảo đảm nguồn phát hành đáng tin** nếu chính manifest do kẻ tấn công điều khiển.

### 6.4. Minh họa SHA-256 bằng dữ liệu đã biết

Chuỗi ASCII `abc` có đúng ba byte `61 62 63` ở hệ thập lục phân. SHA-256 tương ứng:

```text
ba7816bf8f01cfea414140de5dae2223
b00361a396177a9cb410ff61f20015ad
```

Hai dòng ở trên phải được **nối liền không khoảng trắng** để tạo digest hex 64 ký tự:

```text
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

Ví dụ lệnh trên máy có `sha256sum`:

```bash
printf 'abc' | sha256sum
```

Không dùng `echo abc` tùy tiện cho phép thử này vì nó thường thêm byte xuống dòng; hash của `abc\n` khác hash của ba byte `abc`.

### 6.5. Digest của từng chunk so với digest toàn file

Giả sử file 1.000 byte được chia thành:

```text
Chunk A: bytes 0-249   (250 byte)
Chunk B: bytes 250-499 (250 byte)
Chunk C: bytes 500-749 (250 byte)
Chunk D: bytes 750-999 (250 byte)
```

Với manifest tin cậy có digest cho **từng chunk**, client có thể xác minh chunk trước khi đánh dấu một vùng byte đã hoàn tất. Điều này giúp:

- Phát hiện sớm một đoạn lỗi mà không phải tải lại cả file.
- Resume nhiều đoạn độc lập khi tải song song.
- Biết chính xác đoạn nào cần tải lại sau khi một worker thất bại.
- Giảm thời gian chờ tới cuối file mới phát hiện corruption.

Nhưng phải chỉ rõ **kích thước và thứ tự chunk**, phạm vi của từng digest, representation version và thuật toán. Không thể lấy hash của chunk A + hash của chunk B rồi **nối chuỗi** để ra hash toàn file; hash của các digest không bằng digest của phép nối byte nguyên bản, trừ khi hợp đồng dùng một cấu trúc riêng như Merkle tree với quy tắc xác định.

### 6.6. RFC 9530: `Content-Digest` và `Repr-Digest` khác nhau

HTTP có các trường digest được chuẩn hóa trong **RFC 9530**:

| Field | Đối tượng kiểm tra | Cảnh báo khi dùng cùng Range |
|---|---|---|
| **`Content-Digest`** | Digest của **HTTP message content** hiện được gửi. | Với `206`, content có thể chỉ là **một phần representation**, hoặc body dạng MIME nhiều parts; không mặc định là hash toàn file. |
| **`Repr-Digest`** | Digest của **selected representation** theo định nghĩa RFC. | Cần xác định đúng representation variant/content coding và cách server công bố, không dùng một digest của biến thể khác để kiểm tra file local. |

Ví dụ một field có cú pháp Structured Fields:

```http
Content-Digest: sha-256=:ungWv48Bz+pBQUDeXa4iI7ADYaOWF3qctBD/YfIAFa0=:
```

Giá trị trên tương ứng SHA-256 của **ba byte ASCII `abc`** trong định dạng base64 được đặt giữa hai dấu `:` của Structured Fields. Nó chỉ đúng nếu **message content cần kiểm tra thực sự là ba byte `abc`**. Không sao chép header này lên một `206` gửi các byte khác.

**Lưu ý quan trọng:** Một digest do chính server không đáng tin gửi kèm dữ liệu chỉ cho biết hai giá trị có nhất quán hay không; nó không xác thực rằng nội dung đó là bản phát hành bạn mong muốn. Muốn chống server/manifest giả mạo cần HTTPS, cơ chế xác thực nguồn và khi thích hợp **manifest được ký số hoặc digest lấy qua kênh tin cậy độc lập**.

### 6.7. `Content-Digest` của `206` không phải `Repr-Digest` của file hoàn chỉnh

Ví dụ một representation có 1.000 byte, client nhận 600 byte còn lại trong `206`. Khi content response là đúng 600 byte, `Content-Digest` của response đó được kiểm tra trên **600 byte message content**. Nó không thay thế digest của **file hoàn chỉnh sau khi nối**.

Với `206 multipart/byteranges`, **message content** gồm cả cấu trúc MIME. Không thể lấy digest của toàn multipart body rồi coi đó là digest của hai đoạn file đã được ghép ở những offset rời nhau. Chỉ dùng `Repr-Digest` hoặc checksum từ manifest đúng khi đã hiểu chính xác phạm vi representation và content coding của giá trị digest.

### 6.8. Tại sao CRC32, MD5, SHA-256 phục vụ mục tiêu khác nhau?

| Cơ chế | Thường hữu ích cho | Hạn chế |
|---|---|---|
| Số byte và `Content-Range` | Bắt lỗi thiếu/lệch/trùng offset phổ biến. | Không chứng minh nội dung byte đúng. |
| CRC32 | Kiểm tra lỗi truyền/lưu ngẫu nhiên khi contract cho phép. | Không chống sửa đổi có chủ đích, va chạm dễ hơn hash mạnh. |
| MD5 | Một số hệ thống cũ dùng để phát hiện lỗi ngẫu nhiên. | Không phù hợp làm bằng chứng chống giả mạo; có rủi ro collision đã biết. |
| **SHA-256** | Integrity của file/chunk với expected digest đáng tin. | Không tự xác thực nguồn nếu digest không đáng tin. |
| Chữ ký số trên manifest | Xác thực manifest/digest và publisher khi khóa được tin cậy. | Cần quản lý khóa, chain of trust và chính sách cập nhật. |

Đừng dùng một checksum yếu để “xác thực bảo mật” cho phần mềm tải về, firmware hoặc tài liệu có yêu cầu chống giả mạo cao.

### 6.9. Digest và content coding phải thống nhất

Nếu client đã lưu byte **đã giải nén** trong khi server công bố digest cho **representation gzip** thì so sánh không hợp lệ. Trước khi tính hash phải trả lời:

- Hash được tính trên **HTTP message content**, **representation đã content-encode**, hay **file identity sau decode**?
- Có `Transfer-Encoding`/HTTP framing được tháo ở tầng transport không? (HTTP chunk framing **không** là byte của representation.)
- Có redirect/CDN/transformation làm đổi content coding hoặc body không?
- Expected digest áp dụng cho **version** nào và **toàn file** hay **chunk** nào?

Hợp đồng integrity nên phát biểu rõ bằng văn bản và có test vectors, không chỉ ghi “SHA-256 của file” khi những byte mà mỗi bên gọi là “file” khác nhau.

## 7. Lưu file tạm và metadata an toàn khi ứng dụng crash

Một downloader có thể làm đúng HTTP nhưng vẫn làm hỏng tệp khi process bị kill, ổ cứng đầy, máy mất điện hoặc hai tác vụ cùng ghi một file.

### 7.1. Tách file tạm khỏi file hoàn chỉnh

Ví dụ tổ chức thư mục do client kiểm soát:

```text
downloads/
  .tmp/
    f-42.v7.part
    f-42.v7.state.json
  completed/
    archive.bin
```

Tên trên chỉ là **ví dụ**, không phải cấu trúc chuẩn. Không tạo đường dẫn bằng cách nối raw `filename` từ `Content-Disposition`, query parameter hay header chưa kiểm tra. Dùng storage key nội bộ hoặc tên ngẫu nhiên/UUID.

### 7.2. Lưu trạng thái prefix đã xác minh

Ví dụ:

```json
{
  "resourceId": "f-42",
  "resolvedRepresentation": "identity",
  "strongEtag": "\"archive-v7\"",
  "expectedTotalBytes": 1000,
  "verifiedPrefixBytes": 400,
  "digestAlgorithm": "sha-256",
  "expectedDigestHex": null,
  "temporaryStorageKey": "f-42.v7.part",
  "stateVersion": 1
}
```

Đây là **schema do ứng dụng thiết kế**, không phải HTTP metadata được server bắt buộc trả. `expectedDigestHex: null` nghĩa là chưa có giá trị checksum tin cậy; không thể tự coi integrity toàn tệp đã PASS.

### 7.3. Quy tắc cập nhật trạng thái để không khai quá byte đã lưu

Một thứ tự an toàn ở mức khái niệm:

1. **Khóa** tệp tạm hoặc phiên download (tránh hai writer không điều phối).
2. Ghi bytes của segment đã được xác minh vào đúng offset.
3. Đảm bảo dữ liệu đã được ghi bền vững theo yêu cầu (flush/sync file nếu cần).
4. Cập nhật **metadata trạng thái** để xác nhận prefix mới.
5. Ghi metadata bằng cách tạo file trạng thái mới rồi rename/replace atomically theo khả năng filesystem, và đồng bộ metadata khi cần.

Nếu crash **sau khi byte đã ghi nhưng trước metadata**, file tạm có thể **dài hơn verifiedPrefixBytes**. Khi khởi động lại, client có thể **truncate phần thừa về prefix đã xác minh** và tải lại, thay vì tin toàn bộ byte hiện có. Nếu metadata ghi trước khi dữ liệu thực sự bền vững, client có thể tin nhầm một đoạn chưa tồn tại; vì vậy **không cập nhật checkpoint quá sớm**.

Mức bảo đảm thực tế của `fsync`, atomic rename và directory durability phụ thuộc hệ điều hành, filesystem và đường dẫn cùng volume; không được xem mọi `rename` là cam kết chống mất điện trên mọi hệ thống.

### 7.4. Sparse file và tải song song

Khi ghi đoạn 750–999 trước đoạn 250–499, nhiều filesystem có thể báo kích thước file là **1.000 byte** dù vẫn có **khoảng chưa tải**. Do đó:

```text
File length = 1000 bytes   !=   coverage đầy đủ của [0,1000)
```

Downloader song song phải lưu **set/bitmap các ranges đã được xác minh** hoặc manifest từng chunk. Không lấy `File.length() == expectedTotal` làm bằng chứng file hoàn chỉnh; sparse holes hoặc vùng chưa ghi có thể chứa byte zero giả.

### 7.5. Khi integrity thất bại

Nếu full checksum không khớp:

- **Không commit file tạm** thành file hoàn chỉnh.
- Giữ log/correlation ID và thông tin version không nhạy cảm để điều tra.
- Nếu có chunk hashes, xác định chunk nào sai rồi tải lại chunk đó từ **cùng version**.
- Nếu không có chunk-level integrity, cân nhắc **tải lại toàn file** từ một representation có version cố định.
- Không retry vô hạn khi server liên tục phục vụ dữ liệu khác hash kỳ vọng.
- Báo lỗi rõ ràng cho ứng dụng/người dùng nếu không thể hoàn thành an toàn.

Nếu expected digest được cung cấp bởi chính nguồn có thể bị xâm nhập, một file sai nhưng digest đi kèm vẫn khớp sẽ không bị phát hiện như một hành vi giả mạo nguồn; cần xác thực manifest khi mức đe dọa yêu cầu.

### 7.6. Commit file hoàn chỉnh

Chỉ sau khi đã xác minh byte count, coverage, version và integrity:

1. Đóng các file handles ghi và kiểm tra lỗi I/O.
2. Đồng bộ file tạm nếu ứng dụng yêu cầu độ bền sau mất điện.
3. Rename/move tới vị trí hoàn chỉnh **trên cùng filesystem** nếu cần atomicity.
4. Xử lý tên file/download path an toàn, quyền truy cập và filename collision.
5. Xóa hoặc đánh dấu metadata tải dở đã được commit theo cách có thể phục hồi.

Không để một ứng dụng khác đọc file `completed/archive.bin` khi downloader mới ghi được 70% nội dung.

## 8. Thuật toán tải tiếp tuần tự có kiểm tra toàn vẹn

### 8.1. Những giả định cần ghi rõ

Thuật toán sau dành cho:

- **GET** của một selected representation có thể lưu dưới dạng byte.
- Client có thể dùng Range/If-Range hoặc tải full nếu Range không hỗ trợ.
- Có file tạm và metadata riêng, lưu được **verified prefix**.
- Nếu muốn chống thay đổi phiên bản khi resume, cần **strong ETag** hoặc validator khác đủ mạnh theo RFC.
- Nếu muốn integrity của bản cuối, cần **expected digest đáng tin** hoặc một phép xác thực tương đương.

Không có strong validator thì client có thể **tải lại toàn bộ**, hoặc dùng versioned immutable URL/hợp đồng integrity riêng. Đừng giả lập `If-Range` với `W/"weak"`.

### 8.2. Pseudocode phía client

```text
state = loadVerifiedDownloadState()

if state is absent or state.verifiedPrefixBytes == 0:
    response = GET(resourceUrl, preferredRepresentation)
else if state.strongEtag exists:
    response = GET(
        resourceUrl,
        Range = "bytes=" + state.verifiedPrefixBytes + "-",
        If-Range = state.strongEtag,
        sameRepresentationSelectionAsBefore
    )
else:
    response = GET(resourceUrl, preferredRepresentation)  // full restart

switch response.status:
  case 206:
    require single byte range response for this sequential algorithm
    parse Content-Range and validate first/last/total
    require first == state.verifiedPrefixBytes
    require same representation/coding and compatible validator
    stream exact response bytes to temporary file at first
    checkpoint only bytes successfully written and verified

  case 200:
    start a fresh temporary representation
    update validator, encoding, expected length metadata
    stream full response from offset 0
    replace old partial state only when safely recorded

  case 416:
    parse "Content-Range: bytes */total" if present
    compare local byte coverage, expected size, validator and coding
    verify full integrity before declaring complete
    otherwise refresh metadata or restart full download

  case 304:
    do not append; inspect conditional request/cache state

  case 401, 403, 404, 412:
    do not append; handle authorization, resource or precondition failure

  other HTTP errors:
    do not append as file content; retry only per policy

if no final HTTP response:
    record transport error; keep only previously verified bytes

if coverage is complete and total length matches:
    if trusted whole-file digest exists:
        require computedHash(tempFile) == expectedDigest
    ensure files are durable as required
    commit temporary file atomically where supported
```

**Đây là pseudocode**, chưa phải downloader production: cần các bước streaming API, redirects, disk quota, decompression, cancellable request, timeout, recovery, số học 64-bit, manifest authenticity, multipart parsing và chính sách retry. Quan trọng nhất là **không append khi gặp `200`** và **không commit khi integrity chưa xác minh theo contract**.

### 8.3. Khi response `206` bị ngắt giữa body

Ví dụ headers công bố `Content-Range: bytes 400-999/1000`, `Content-Length: 600` nhưng client chỉ nhận **250 byte** trước khi kết nối reset.

Client không được tăng `verifiedPrefixBytes` từ 400 lên 1000 chỉ vì server **dự định** gửi 600. Nó có thể:

- Giữ checkpoint cũ 400 và tải lại từ 400;
- Hoặc nếu 250 byte thực nhận đã được ghi và có cách xác minh thích hợp, checkpoint tới **650** (offset tiếp theo), rồi tải tiếp từ 650.

Không nên tự thêm 600 vào offset khi byte mới chưa tới, chưa ghi hoặc chưa được xác minh.

### 8.4. Nếu `206` trả range lệch offset

Giả sử client yêu cầu `bytes=400-` nhưng response `Content-Range: bytes 300-999/1000`. Một downloader tuần tự đơn giản nên **không append** body đó. Nếu muốn chấp nhận overlap, nó phải có thuật toán đặt byte đúng vị trí, xác minh vùng chồng lấn và đảm bảo không dùng bytes từ một version khác.

Tối giản logic **start phải bằng verified prefix** thường an toàn và dễ kiểm thử hơn.

### 8.5. Nếu `200` cũng bị ngắt giữa chừng

Khi `If-Range` mismatch và server trả `200` v8 nhưng mạng lại ngắt sau 200 byte, client có thể lưu **prefix 0–199 của v8** cùng **ETag v8**. Nó không cần quay lại v7; metadata phải được thay thành phiên bản v8 một cách nhất quán.

### 8.6. Trường hợp `416` và file local đúng size

Nếu client có 1.000 byte local, remote báo `Content-Range: bytes */1000`, trước khi hoàn tất vẫn cần:

- Kiểm tra strong ETag có thuộc cùng representation không;
- Không có phần local bị trùng/lỗ hổng;
- Content coding/representation selector không đổi;
- Checksum/manifest của full file đạt yêu cầu;
- File đã ghi bền vững theo contract.

Nếu không có bằng chứng đủ mạnh, hãy kiểm tra lại hoặc tải full. **`416` không tự là một mã “thành công của resume”.**

### 8.7. Khi server không hỗ trợ Range

Response có thể thiếu `Accept-Ranges` hoặc có `Accept-Ranges: none`; server cũng được phép bỏ qua Range để trả `200`. Downloader nên có **fallback tải full** thay vì retry vô hạn `bytes=N-`. Nếu ứng dụng rất cần random access, cân nhắc API versioned chunks/manifest hoặc storage service thực sự hỗ trợ Range.

## 9. Thực hành với `curl`: tạo các lượt tải có thể quan sát

Các lệnh dưới đây dùng **endpoint giả định do bạn kiểm soát** tại `http://localhost:8080/files/example.bin`. Ví dụ tính toán thường giả định representation dài 1.000 byte và ETag mạnh `"archive-v7"`. Bạn phải tạo server/file test tương ứng để quan sát đúng kết quả; không có giả định endpoint đã chạy.

### 9.1. Kiểm tra metadata bằng HEAD

```bash
curl --http1.1 -I \
  'http://localhost:8080/files/example.bin'
```

Cần quan sát:

- `Content-Length` nếu server biết và trả theo quy tắc HEAD;
- `ETag` và xem có `W/` hay không;
- `Content-Type` và `Content-Encoding`;
- `Accept-Ranges` nếu có;
- `Cache-Control` và các redirect headers.

HEAD **không có response content**. `Content-Length` của HEAD nếu được công bố đúng là độ dài mà GET tương ứng sẽ gửi, không phải số byte body HEAD. `Accept-Ranges` vắng mặt không chứng minh server chắc chắn không hỗ trợ.

### 9.2. Yêu cầu prefix 400 byte

```bash
curl --http1.1 \
  --range 0-399 \
  --dump-header - \
  --output ./prefix-400.bin \
  'http://localhost:8080/files/example.bin'
```

`--range 0-399` tạo `Range: bytes=0-399`. `--dump-header -` in response headers ra stdout, còn `--output` lưu **response content** vào file riêng. Nếu server trả `206` với `Content-Range: bytes 0-399/1000` thì file đúng có **400 byte**. Nếu server trả `200`, file output có thể chứa cả 1.000 byte; không chỉ nhìn tên file rồi suy status.

Không dùng `curl -i -o prefix.bin` rồi mặc định file chứa byte sạch, vì tùy cách gọi nó có thể thêm response headers vào output.

### 9.3. Tải phần còn lại với `If-Range`

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "archive-v7"' \
  -H 'Accept-Encoding: identity' \
  -D - \
  -o ./resume-response.bin \
  'http://localhost:8080/files/example.bin'
```

Nếu server vẫn có v7 và xử lý Range, `206` có thể mang `Content-Range: bytes 400-999/1000` với **600 byte**. Nếu đã đổi phiên bản hoặc server bỏ qua Range, `200` có thể chứa toàn file. **Lệnh curl này chưa tự append**: nó cố ý lưu response vào file riêng để bạn xác minh trước.

### 9.4. Cố ý dùng ETag cũ

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "stale-version"' \
  -D - \
  -o ./stale-response.bin \
  'http://localhost:8080/files/example.bin'
```

Với một server tuân thủ `If-Range`, nếu validator không khớp và GET thông thường thành công, server bỏ qua Range, thường trả **`200` full**. Không mong chờ `412` chỉ vì `If-Range` stale.

### 9.5. Offset ngoài cuối

```bash
curl --http1.1 \
  -r 1000- \
  -D - \
  -o ./range-error.body \
  'http://localhost:8080/files/example.bin'
```

Với 1.000 byte, một phản hồi khi Range được xét là `416` và `Content-Range: bytes */1000`. Nhưng server có thể bỏ qua Range để trả `200` full. `416` cũng có thể mang body JSON giải thích lỗi; không nối body đó vào file đang tải.

### 9.6. Nhiều phạm vi và MIME overhead

```bash
curl --http1.1 \
  -H 'Range: bytes=0-9,100-109' \
  -D - \
  -o ./multi-range.body \
  'http://localhost:8080/files/example.bin'
```

Nếu server trả `multipart/byteranges`, tổng response body **lớn hơn 20 byte** vì chứa boundary và part headers. Parser phải đọc `Content-Range` của từng part, ghi byte về offsets tương ứng. **Không dùng công cụ nối file thô** với toàn MIME body.

### 9.7. Tính hash bằng công cụ hệ điều hành

Trên môi trường có `sha256sum`:

```bash
sha256sum ./download-complete.bin
```

Trên Windows PowerShell:

```powershell
Get-FileHash -LiteralPath '.\download-complete.bin' -Algorithm SHA256
```

So sánh kết quả với **expected SHA-256 của đúng representation version** từ manifest tin cậy. **Không lấy SHA-256 của một `206` response riêng rồi so với SHA-256 toàn file**; không so digest hex với một opaque ETag không được định nghĩa là SHA-256.

### 9.8. Lỗi thường gặp khi dùng `curl -C -`

`curl` có cơ chế resume tự động theo offset bằng `-C -`/`--continue-at -`, giúp thử tải tiếp trong nhiều môi trường:

```bash
curl --http1.1 \
  -C - \
  -o ./download.part \
  'http://localhost:8080/files/example.bin'
```

Tuy nhiên **`-C -` không thay thế quy trình bảo vệ version và integrity ở ứng dụng**. Trước khi chạy phải biết file tạm đúng là partial của resource/representation nào; sau khi chạy vẫn phải kiểm tra validator, server behavior, byte count và checksum theo hợp đồng. Khi cần kiểm soát `If-Range` và xử lý `200` mismatch một cách xác định, nên tự triển khai downloader có metadata thay vì chỉ chạy lại lệnh `curl`.

### 9.9. HTTP status và exit code của curl khác nhau

Một lệnh curl có thể **hoàn tất truyền response lỗi HTTP** mà exit code không phản ánh “download file nghiệp vụ thành công”, tùy flags. Khi test, đọc cả **final status** lẫn dữ liệu/headers. `--fail`/`--fail-with-body` có thể giúp coi một số 4xx/5xx là lỗi, nhưng một downloader vẫn phải có logic riêng cho `206`/`200`/`416`.

### 9.10. Redirect và credentials

Nếu dùng `-L` theo redirect tới storage, kiểm tra destination cuối cùng, cách client chuyển `Range`/`If-Range` và credential policy. Không để bearer token/signed URL bị ghi vào log công khai. `ETag` của API origin và object storage có thể có format hoặc ý nghĩa khác; không tự coi chúng tương đương.

## 10. Java `HttpClient`: kiểm tra headers trước khi lưu bytes

Java 11+ có `java.net.http.HttpClient`, đủ để gửi `Range`/`If-Range`. Một **probe** dùng cho file test nhỏ:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class PartialDownloadProbe {
    public static void main(String[] args) throws Exception {
        var client = HttpClient.newHttpClient();
        var request = HttpRequest.newBuilder(
                        URI.create("http://localhost:8080/files/example.bin"))
                .header("Range", "bytes=400-")
                .header("If-Range", "\"archive-v7\"")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Range: "
                + response.headers().firstValue("Content-Range")
                        .orElse("(absent)"));
        System.out.println("ETag: "
                + response.headers().firstValue("ETag")
                        .orElse("(absent)"));
        System.out.println("Content-Encoding: "
                + response.headers().firstValue("Content-Encoding")
                        .orElse("(absent)"));
        System.out.println("Bytes received: "
                + response.body().length);

        if (response.statusCode() == 206) {
            System.out.println("Validate partial body before append");
        } else if (response.statusCode() == 200) {
            System.out.println("Full body: replace old partial");
        } else {
            System.out.println("Handle status; do not append");
        }
    }
}
```

`BodyHandlers.ofByteArray()` giữ **toàn bộ response content** trong RAM. Nếu server bất ngờ trả `200` full thay vì `206`, một file lớn có thể gây hết bộ nhớ. Chỉ dùng cho file test nhỏ; production cần streaming, quota và kiểm tra response metadata trước khi ghi.

### 10.1. Không dùng `status 2xx` để quyết định append

Sai:

```java
// Không an toàn cho download có resume:
if (response.statusCode() >= 200
        && response.statusCode() < 300) {
    appendToExistingFile(response.body());
}
```

`200` chứa full representation, `206` có thể chứa một hoặc nhiều ranges; những status 2xx khác cũng không nhất thiết chứa byte file. Với `206`, phải parse `Content-Range`, kiểm tra selected representation và ghi đúng offset.

### 10.2. Java: tính SHA-256 của file thực đã lưu

Ví dụ Java 17+:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public final class FileSha256 {
    private FileSha256() {}

    public static String sha256Hex(Path file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream in = Files.newInputStream(file)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = in.read(buffer)) != -1) {
                digest.update(buffer, 0, n);
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }

    public static void main(String[] args) throws Exception {
        Path path = Path.of("download-complete.bin");
        System.out.println(sha256Hex(path));
    }
}
```

Hàm dùng **buffer 64 KiB** thay vì đọc toàn file vào RAM, và tính digest **trên đúng các byte file hiện có**. Việc so sánh digest với expected value cần một nguồn tin cậy (signed manifest, kênh authenticated phù hợp). Nếu file tạm có những vùng chưa tải, hash sẽ tính cả những byte không hợp lệ đó; vì vậy kiểm tra **coverage** trước khi chỉ dựa vào digest.

### 10.3. Kiểm tra `Content-Range` bằng parser nghiêm ngặt

Với `206` chỉ trả một byte interval, có thể mô hình hóa dữ liệu đã parse:

```java
record ServedRange(long first, long last, long total) {
    ServedRange {
        if (total <= 0 || first < 0
                || first > last || last >= total) {
            throw new IllegalArgumentException("Invalid Content-Range");
        }
    }

    long byteCount() {
        return last - first + 1;
    }

    void requireResumeAt(long verifiedPrefix) {
        if (first != verifiedPrefix) {
            throw new IllegalStateException("Unexpected range start");
        }
    }
}
```

Đây là **record kiểm tra số học sau khi parser đã đọc ba số hợp lệ**, không phải parser HTTP đầy đủ. Nó không hỗ trợ `total=*`, multipart, range unit khác, overflow trong lúc parse hoặc biểu diễn rỗng; production cần parser chuẩn và kiểm soát numeric bounds.

### 10.4. Header có thể đúng nhưng stream vẫn đứt giữa chừng

Một `206` công bố:

```http
Content-Range: bytes 400-999/1000
Content-Length: 600
```

Nhưng ứng dụng chỉ ghi được 250 byte sau đó thì không được tăng checkpoint lên 1000. HTTP/1.1 chunk framing, HTTP/2 DATA frames và HTTP/3 QUIC streams là **cơ chế truyền tải**, không phải thước đo những byte đã ghi bền vững. Nếu server đã commit status `206`, nó không thể đổi status thành `500` giữa body; client phải nhận diện truncated response/stream reset.

### 10.5. Streaming handler ở production

`BodyHandlers.ofInputStream()` hoặc một streaming subscriber cho phép xử lý content theo luồng, nhưng **đọc streaming không tự giải quyết** việc xác minh status, metadata và crash recovery. Một thiết kế production thường:

1. Nhận response headers trước khi chọn append hay replace.
2. Với `206`, validate range/validator/coding và chọn ghi theo offset.
3. Giới hạn số byte, timeout và tổng dung lượng; không tin một size quá lớn để cấp phát RAM.
4. Ghi file tạm riêng, đồng bộ checkpoint với byte được xác minh.
5. Tính digest cuối, chỉ atomic commit khi đạt.

Nếu dùng handler ghi trực tiếp tệp đích mà không kiểm tra `200`/`206`, body lỗi JSON hoặc full response có thể làm hỏng phần đã lưu.

## 11. Spring MVC và object storage: server phải phát byte nhất quán

Server hỗ trợ resumable download phải giữ **resource identity, validator, total length và byte content** khớp nhau trong mỗi response.

### 11.1. Controller minh họa cho file có version cố định

Ví dụ Spring Boot 3/Spring MVC:

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record DownloadAsset(
        Path immutablePath,
        String safeAsciiFilename,
        String strongEtag,
        MediaType verifiedMediaType) {
}

@RestController
@RequestMapping("/v1/files")
class FileDownloadController {
    private final FileCatalog catalog;

    FileDownloadController(FileCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id) {
        // Catalog xác thực caller, kiểm tra tenant/object-level authorization,
        // và trả đường dẫn versioned/immutable do server kiểm soát.
        DownloadAsset asset = catalog.findAuthorizedImmutableAsset(id);
        Resource resource = new FileSystemResource(asset.immutablePath());

        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(asset.safeAsciiFilename())
                .build();

        return ResponseEntity.ok()
                .contentType(asset.verifiedMediaType())
                .eTag(asset.strongEtag())
                .header("Accept-Ranges", "bytes")
                .header("Content-Disposition", disposition.toString())
                .body(resource);
    }
}
```

`FileCatalog` là **service giả định**, không phải class Spring có sẵn. Nó phải kiểm tra quyền và xác định file/path an toàn; strong ETag phải gắn với **đúng representation bytes**. Không lấy `@PathVariable id` hay filename upload gốc để tự resolve filesystem path mà không có bảng ánh xạ/kiểm tra.

### 11.2. Framework hỗ trợ Range tới đâu?

Spring MVC có cơ chế phục vụ byte ranges với **một số** kiểu `Resource`/`ResponseEntity<Resource>` và message converters khi đáp ứng điều kiện. Nhưng hành vi **`If-Range`**, `206`/`416`, multipart, conditional requests và resource streaming phụ thuộc phiên bản Spring, servlet container và proxy.

| Kiểu response | Cần xác minh |
|---|---|
| `FileSystemResource` | Có thể đọc/seek và xác định length; MVC có xử lý Range đúng? |
| `InputStreamResource` | Thường stream chỉ đọc một lần; không phù hợp mọi cơ chế random access. |
| `StreamingResponseBody` | Không tự xem là hỗ trợ Range; có thể cần logic tự triển khai. |
| `ResponseEntity<byte[]>` | Không mặc định là Range-aware chỉ vì trả byte array. |
| `ResourceRegion`/`HttpRange` | API có thể hỗ trợ chia/đọc vùng, nhưng vẫn cần preconditions và tests. |
| CDN/object storage | Có tự phát `200`/`206`/`416` hoặc đổi content coding/ETag không? |

Không tự đặt `206` khi vẫn gửi full Resource:

```java
// SAI: status 206 nhưng chưa cắt byte và thiếu Content-Range.
return ResponseEntity.status(206).body(resource);
```

### 11.3. Khi file thay đổi giữa lúc stream

Nếu server tính `Content-Length=1000` và ETag v7, rồi file đĩa bị ghi đè thành v8 trước lúc đọc xong, client có thể nhận **metadata v7 + byte v8**. Cách khắc phục:

- Lưu theo **immutable versioned object** (ví dụ mỗi version có storage key riêng).
- Mở snapshot/read handle có hành vi ổn định trong suốt response.
- Đảm bảo total length, media type, encoding, strong ETag và byte content từ cùng version.
- Nếu origin không hỗ trợ snapshot, cân nhắc sao chép sang object bất biến trước khi public download.
- Giữ cache key/CDN behavior tương thích với version.

### 11.4. Phân biệt integrity của storage và integrity của client

Backend có thể kiểm tra checksum lúc upload hoặc khi lưu object, nhưng điều đó không chứng minh client đã tải **đủ và đúng** trong lúc mạng mất kết nối. Ngược lại, client có một SHA-256 tin cậy cũng không bỏ qua nhu cầu xác thực người dùng, kiểm tra ACL và chính sách chia sẻ tệp ở server.

Với artifact phát hành công khai, có thể cung cấp **versioned URL + manifest có SHA-256 và chữ ký số**. Với hồ sơ cá nhân, có thể cần authenticated metadata và `Cache-Control` hạn chế lưu trữ. Thiết kế integrity và security tùy dữ liệu, nhưng **không đồng nhất hai mục tiêu**.

### 11.5. Server có thể không hỗ trợ Range

Ngay cả với `Accept-Ranges: bytes`, một request Range cụ thể vẫn có thể bị bỏ qua hoặc không được đáp ứng. Server có thể dùng `200` full. Với `If-Range` mismatch, việc trả full `200` là cách tránh ghép byte sai. Client cần luôn có fallback tải lại đầy đủ.

### 11.6. Thứ tự preconditions trước Range

Nếu request có `If-None-Match` khớp, GET có thể trả `304` mà không có content; `If-Match` thất bại có thể tạo `412`. `Range` chỉ được xử lý khi GET **nếu không có Range** sẽ trả `200`. Không thiết kế server gửi `206` bất chấp auth và những preconditions khác.

## 12. HTTP transport, cache, redirect và bảo mật thực tế

### 12.1. Không nhầm message framing với representation bytes

| Vấn đề | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status | Status line `HTTP/1.1 206 Partial Content`. | `:status: 206` pseudo-header. | `:status: 206` pseudo-header. |
| Content framing | Message framing HTTP/1.1, có thể chunked khi thích hợp. | DATA frames trên streams. | DATA frames qua QUIC streams. |
| `Range`, `If-Range` | HTTP semantics chung. | **Cùng semantics**. | **Cùng semantics**. |
| `Content-Range` | Offset của selected representation. | Không đổi. | Không đổi. |
| Lỗi truyền tải | TCP/TLS/HTTP framing error. | HTTP/2 stream reset/connection error. | QUIC/HTTP/3 stream/connection error. |

Một HTTP/1.1 **chunk** hay HTTP/2 **DATA frame** **không phải** byte-range interval. Client không nên lấy vị trí frame làm `Content-Range`; nó phải dựa vào body **sau khi HTTP transport framing được xử lý** và representation/content coding xác định.

### 12.2. Có thể không có HTTP status khi mạng lỗi

Nếu DNS không phân giải, TLS handshake thất bại, timeout trước headers hoặc connection reset, client có thể **không nhận một final HTTP response**. Không được tự chuyển mọi lỗi đó thành `500 Internal Server Error`, `416 Range Not Satisfiable` hoặc `200`.

Đối với GET, retry có giới hạn/backoff thường phù hợp, nhưng cần:

- Tách **retry network** với **retry do HTTP status**;
- Chỉ giữ byte đã ghi và xác minh;
- Không dùng lại validator/offset đã lỗi thời mà không kiểm tra;
- Tránh vòng lặp khi server luôn trả `200` cho yêu cầu Range;
- Tuân thủ policy rate limit, timeout, token expiration và user cancellation.

### 12.3. `Cache-Control` của file private

`Content-Disposition: attachment` không tự ngăn lưu cache. Một tài liệu riêng tư có thể chọn:

```http
Cache-Control: no-store
```

hoặc policy khác tùy mức độ nhạy cảm. `private` mang ý nghĩa khác với `no-store`; **private cache** và **shared cache** có quy tắc riêng. Không đánh đổi bí mật dữ liệu chỉ để làm resume nhanh hơn.

### 12.4. CDN không được trộn các partial response khác validator

Giả sử:

```text
Edge slice A: 0–399/1000, ETag "file-v7"
Edge slice B: 400–999/1000, ETag "file-v8"
```

CDN không được ghép thành full v7 hay v8 chỉ vì tổng độ dài khớp. Nó cần tuân thủ HTTP caching rules, strong validators và selected representation variants. Một CDN re-encode body nhưng giữ nguyên strong ETag/Content-Range cũ có thể làm client resume sai.

### 12.5. Redirect làm thay đổi nơi lấy byte

Nếu ứng dụng chuyển tới storage/CDN, hãy xác minh:

1. **URI/host cuối** có được tin cậy và được phép truy cập không?
2. HTTP client có **chuyển tiếp `Range`/`If-Range`** đúng policy không?
3. Strong ETag từ API trước redirect có tương thích với object version ở storage không?
4. Nếu signed URL hết hạn, xử lý thế nào để không vô tình đổi file/version?
5. Có lộ bearer token/cookie/signed URL qua redirect/log/referrer không?

Đừng lấy status `302` hoặc `307` làm bằng chứng một phần file đã được tải; **final response gửi byte mới quyết định**.

### 12.6. Range không cấp quyền truy cập

Một caller không có quyền đọc file cũng không được nhận `Range: bytes=0-0` chỉ vì nó yêu cầu đúng một byte. Server phải áp authorization trước khi phục vụ byte hay metadata nhạy cảm như:

- Tổng kích thước công bố trong `Content-Range: bytes */N`;
- ETag/version identifiers;
- `Last-Modified`;
- Tên file hoặc content disposition;
- Thông tin cache đại diện cho đối tượng private.

### 12.7. Không lấy đường dẫn file từ input chưa kiểm tra

Một endpoint tải file có thể nhận `/v1/files/{id}/download`. Nó không nên làm:

```java
// Không an toàn nếu caller điều khiển raw filename hoặc path.
Path file = storageRoot.resolve(
        request.getParameter("filename"));
```

Thay vào đó, nhận object ID, kiểm tra principal/tenant/quyền, resolve sang storage key server kiểm soát, ngăn path traversal và symlink race, rồi mới áp `Range` cho resource đúng. `If-Range`/checksum không giải quyết lỗi chọn sai object.

### 12.8. Range flood và quota

Một client có thể gửi hàng trăm khoảng nhỏ, chồng lấn hoặc tải song song quá nhiều. Cần giới hạn:

- Số ranges mỗi request;
- Tổng byte/overhead MIME của multipart;
- Số kết nối/streams/request đồng thời;
- I/O ngẫu nhiên từ disk/object storage;
- Tốc độ retry và yêu cầu bất thường;
- Numeric bounds để tránh overflow khi parse `Range`/`Content-Range`.

Server có quyền bỏ qua Range, hợp nhất hoặc từ chối những range sets không hợp lý theo ngữ nghĩa HTTP. **Không cấp phát một byte array lớn theo chiều dài Range do caller khai**.

### 12.9. Bảo vệ cả client khỏi phản hồi sai

Một server/proxy có thể gửi `Content-Range` chứa số rất lớn, total vượt kiểu số hoặc `Content-Length` mâu thuẫn. Downloader phải parse bằng kiểu số thích hợp, kiểm tra overflow, giới hạn kích thước và không tin header để cấp phát RAM vô hạn.

Checksum kỳ vọng cũng có thể bị thay thế nếu lấy từ nguồn không tin cậy. Một downloader phát hành phần mềm cần xem cả **integrity** lẫn **authenticity**: hash đúng với manifest đã bị tráo vẫn không xác nhận phần mềm từ nhà phát hành thật.

## 13. Ma trận kiểm thử cho download có resume

Một số lỗi không lộ ra ở unit test hàm tính offset; cần **integration tests** qua HTTP và fault injection khi ghi file.

| Test case | Điều kiện tạo ra | Kết quả mong đợi |
|---|---|---|
| Full download bình thường | GET không Range | `200`, đủ byte, final digest đúng. |
| Mất kết nối giữa body | Server gửi 1.000 byte nhưng ngắt sau 400 | Chỉ checkpoint byte đã lưu/xác minh; retry đúng offset. |
| Resume cùng version | `Range: bytes=400-`, `If-Range: "v7"`; origin còn v7 | `206` nếu server xử lý, `Content-Range: bytes 400-999/1000`; ghép đúng. |
| Version đổi v7 → v8 | Client có v7, origin là v8 | `200` full, **không append** vào v7. |
| Server bỏ qua Range | Client muốn `206` nhưng nhận `200` | Thay file tạm; không retry vô hạn. |
| Offset vượt total | `bytes=1000-` trên file 1.000 byte | `416` khi xử lý Range, kiểm tra `bytes */1000` và integrity. |
| Range lệch start | Yêu cầu 400 nhưng `Content-Range` bắt đầu 399 | Không append trực tiếp; từ chối hoặc xử lý overlap có kiểm tra. |
| Truncated `206` body | Header nói 600 byte, chỉ nhận 250 | Không đánh dấu nhận đủ 600; retry theo checkpoint thật. |
| Sai length trong response | `Content-Range` nói 100 byte, body 99 | Không commit; phát hiện mismatch. |
| ETag yếu | Chỉ `ETag: W/"v7"` | Không sinh `If-Range` từ weak ETag. |
| Strong ETag bị tái sử dụng sai | v7/v8 có byte khác nhưng cùng tag | Test phát hiện bằng expected digest/versioned object. |
| Last-Modified không đủ mạnh | File thay đổi nhiều lần cùng giây | Không dùng date yếu làm bằng chứng resume. |
| Identity → gzip | Lượt đầu identity, resume gzip | Không ghép hai biến thể. |
| Proxy đổi content coding | CDN tự nén hoặc re-encode | Client kiểm tra final coding, ETag, byte offsets. |
| Multi-range response | `multipart/byteranges` có hai parts | Parser đọc đúng boundary/part Content-Range; không lưu MIME như file. |
| Nhiều GET song song | Các ranges hoàn thành khác thứ tự | Coverage đầy đủ, không có lỗ hổng, một version duy nhất. |
| Sparse file | File length bằng total nhưng nhiều vùng chưa ghi | Không công bố completed chỉ từ file length. |
| Crash sau ghi byte, trước checkpoint | Trạng thái cũ, file tạm dài hơn | Recovery tin verifiedPrefix, xử lý phần thừa an toàn. |
| Crash sau checkpoint nhưng trước flush | Cố ý fault injection | Thiết kế không công bố prefix chưa bền vững. |
| Disk full | Ghi thiếu so với body nhận | Không tăng verifiedPrefix theo byte socket. |
| Checksum toàn file sai | Body đủ byte nhưng byte bị biến đổi | Không commit, thử lại theo policy hoặc báo lỗi. |
| Manifest giả | Hash và file bị thay cùng nhau | Kiểm thử trust model/chữ ký, không chỉ hash comparison. |
| Auth hết hạn | Response `401`/`403` JSON | Không ghi body lỗi vào file tạm. |
| Resource không còn | `404` hoặc policy che giấu | Không append, báo lỗi đúng. |
| Conditional GET | `If-None-Match` dẫn tới `304` | Không coi `304` là data còn thiếu. |
| ETag khác và `If-Match` | `412` | Không append; phân biệt `If-Range`. |
| Redirect sang storage | Final endpoint đổi ETag hoặc version | Đảm bảo chỉ commit selected representation đã xác minh. |
| Cache khác tenant | Cùng URL path với user khác | Không lộ byte/metadata qua CDN/shared cache. |
| Range số rất lớn | Vượt `long` hoặc parser limit | Không crash/overflow hoặc allocate vô hạn. |
| Dừng và khởi động lại app | File tạm + state.json còn | Resume từ checkpoint được xác minh. |

### 13.1. Dữ liệu fixture có thể tính tay

Tạo một file ASCII nhỏ:

```text
0123456789ABCDEF
```

Nó gồm đúng **16 byte** nếu không có newline.

- Request `bytes=0-7`: body kỳ vọng là `01234567`.
- Request `bytes=8-`: body kỳ vọng là `89ABCDEF`.
- Ghép hai body theo thứ tự tạo đúng `0123456789ABCDEF`.
- Sau khi thay nội dung server thành `abcdefghijklmnop`, client đang giữ prefix cũ phải nhận full response mới khi `If-Range` không khớp.

Với một fixture 16 byte, có thể in từng byte bằng hex dump và bắt lỗi off-by-one dễ hơn so với một tệp nhị phân hàng GiB.

### 13.2. Test integrity với file khác nhưng cùng chiều dài

Tạo hai biểu diễn:

```text
v7 = 0123456789ABCDEF
v8 = abcdefghijklmnop
length(v7) == length(v8) == 16
SHA256(v7) != SHA256(v8)
```

Nếu server có ETag mạnh khác nhau, request `Range: bytes=8-` + `If-Range: "v7"` khi origin là v8 phải **không được ghép phần v8 với prefix v7**. Nếu server vẫn dùng chung strong ETag cho cả hai, đó là lỗi chiến lược validator cần bị test phát hiện.

### 13.3. Test lỗi sau khi response headers đã commit

Trong môi trường test do bạn kiểm soát, cấu hình server gửi:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 400-999/1000
Content-Length: 600

[chỉ truyền 250 byte rồi đóng kết nối]
```

Client phải phát hiện body **không đầy đủ**, không đánh dấu nhận 600 byte. Server không thể chuyển response đã commit thành một `500` hợp lệ ở giữa body. Test case này khác với lỗi HTTP `503` được trả ngay từ đầu.

### 13.4. Test crash recovery với checkpoint

Giả sử metadata có `verifiedPrefixBytes=400`, nhưng file tạm dài 450 byte vì crash sau khi ghi thêm mà chưa checkpoint. Khi khởi động lại:

1. Đọc metadata và kiểm tra tính hợp lệ.
2. Xác minh file tạm có ít nhất 400 byte phù hợp.
3. Không tự tin 50 byte cuối chưa checkpoint.
4. Có thể truncate về 400 rồi tiếp tục, hoặc xác minh thêm 50 byte theo contract trước khi dùng.
5. Không giữ hai writer cùng cập nhật state mà không có lock.

### 13.5. Test checksum trên tệp cuối

Một integration test lý tưởng có:

1. **Expected digest** được tính từ fixture độc lập/manifest tin cậy.
2. Download bị ngắt chủ động sau N byte.
3. Resume với đúng strong ETag.
4. Xác minh output có đúng tổng số byte.
5. Tính lại SHA-256 từ **file đã ghép**.
6. So sánh digest, rồi mới đánh dấu test PASS.

Không được chỉ kiểm tra status `206` và `Content-Length` rồi tuyên bố integrity PASS.

## 14. Ma trận chẩn đoán: vì sao tệp tải tiếp bị hỏng?

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| File dài hơn remote | Append body `200` vào prefix, duplicate offsets. | Kiểm tra status và chuyển `200` thành full replace. |
| File ngắn hơn remote | Offset tính theo socket bytes thay vì durable bytes. | Dùng verifiedPrefix thực trên đĩa/checkpoint. |
| File đúng length nhưng checksum sai | Khác version, lỗi byte, sparse holes hoặc coding. | So ETag, coverage, content coding, hash. |
| `206` start lệch offset đã lưu | Server clamp/merge, request sai hoặc proxy can thiệp. | Parse `Content-Range` thực, không append mù quáng. |
| Tải tiếp ra PDF/ZIP không mở được | Ghép hai versions hoặc identity/gzip. | Dùng `If-Range`/strong ETag, kiểm tra coding và digest. |
| ETag v7 giống v8 nhưng byte khác | Server tạo strong ETag sai. | Sửa version strategy và test immutable objects. |
| `If-Range` có `W/` | Weak ETag không hợp lệ cho client tạo `If-Range`. | Tải lại full hoặc có version/strong validator. |
| `Last-Modified` không đổi dù byte đổi | Timestamp có độ phân giải không đủ. | Không dựa vào date yếu để ghép byte. |
| `416` với local length = total | Có thể đủ byte hoặc sai nội dung. | Kiểm tra coverage, validator và full digest. |
| `304` khi client muốn byte thiếu | Dùng `If-None-Match` thay `If-Range`. | Sửa loại precondition; `304` không mang content. |
| `200` dù `If-Range` còn khớp | Server bỏ qua Range hoặc CDN khác policy. | Full replace, không kết luận lỗi ngay. |
| Tệp trên đĩa mất vài byte sau crash | Checkpoint cập nhật quá sớm, chưa sync. | Thay thứ tự durable data → checkpoint. |
| Tệp length đủ nhưng có vùng zero | Sparse file chưa điền đầy các khoảng. | Quản lý coverage/chunk manifests. |
| `206 multipart` chứa chữ “Content-Range” trong file | Ghi nguyên MIME body thay vì parse từng part. | Parse boundary/part headers, đặt đúng offsets. |
| Hash không khớp nhưng file xem được | Byte khác expected version hoặc digest tính trên representation khác. | Làm rõ bytes được hash, nguồn manifest và coding. |
| SHA-256 khớp với digest cùng response nhưng publisher sai | Digest và body đều do nguồn bị tráo phát. | Cần trust/signature/authenticated manifest. |
| Cache dùng partial của tenant khác | Shared cache key/ACL sai. | Sửa auth + cache policy, tránh rò rỉ bytes. |
| `Content-Range` quá lớn gây crash | Numeric overflow/allocate theo header. | Parser an toàn, giới hạn kích thước. |
| Origin không có log nhưng client có `206` | CDN phục vụ từ cache. | Truy vết edge, ETag, coding và Vary. |
| Không có status/headers | Lỗi transport trước final response. | Retry có giới hạn, giữ checkpoint đã xác minh. |

### 14.1. Quy trình debug 10 bước

1. **Xác định resource identity:** URL, object ID, tenant, access policy.
2. **Xác định biểu diễn:** media type, `Accept-Encoding`, `Content-Encoding` và `Vary`.
3. **Đọc strong ETag:** có tồn tại không, có đúng version của prefix local không?
4. **Đọc checkpoint:** `verifiedPrefixBytes` là bao nhiêu, file tạm và metadata có nhất quán không?
5. **Đọc request:** giá trị `Range`, `If-Range` và các preconditions khác.
6. **Đọc final status:** `206`/`200`/`416`/`304`/`412`/lỗi khác.
7. **Đọc `Content-Range`:** range start/end/total và single/multi-range format.
8. **Đếm bytes thực:** có bị truncated transport/body/đĩa đầy không?
9. **Kiểm tra integrity:** full digest/chunk digest so với nguồn kỳ vọng tin cậy.
10. **Truy vết chặng tạo response:** CDN, proxy, object storage hoặc Java origin.

Không đưa bearer token, signed URL, full filename riêng tư hoặc raw file content vào logs công khai.

### 14.2. Ví dụ log có thể kiểm tra

```text
requestId=req-1010
method=GET
route=/v1/files/{id}/download
resourceId=f-42
requestedRange=bytes=400-
ifRangeKind=strong-etag
ifRangeMatched=true
selectedCoding=identity
selectedVersion=archive-v7
responseStatus=206
servedRange=bytes 400-999/1000
actualBytesSent=600
responseSource=origin
```

Đây là **các field log do ứng dụng định nghĩa**, không phải HTTP headers bắt buộc. Chỉ ghi `ifRangeMatched` và `actualBytesSent` nếu hệ thống **thực sự đo được**; một log được viết trước khi stream hoàn tất không thể khẳng định đã gửi/nhận đủ byte.

## 15. Bài tập tình huống có đáp án

### Bài 1 — Tính offset khi mất mạng

Server có file 1.000 byte. Client đã ghi và xác minh đúng byte `0–399`. Header `Range` cho lượt tiếp theo nên là gì?

**Đáp án:** `Range: bytes=400-`. Prefix gồm 400 byte, nên byte đầu còn thiếu có offset 400.

### Bài 2 — Sự khác nhau giữa byte nhận và byte đã ghi

Client nhận qua socket 420 byte nhưng chỉ ghi thành công 400 byte. Dựa vào chỉ số nào để tạo Range an toàn?

**Đáp án:** Dùng **400 byte prefix đã ghi và xác minh**, không dùng 420 byte chỉ mới nhận qua socket. Nếu không, file bị thiếu byte 400–419.

### Bài 3 — Tại sao size đúng vẫn sai?

File tạm và remote đều dài 1.000 byte nhưng SHA-256 khác nhau. Có thể coi download hoàn chỉnh không?

**Đáp án:** Không. **Byte count đúng không chứng minh byte content đúng**; có thể ghép hai versions hoặc hỏng dữ liệu.

### Bài 4 — Strong ETag giúp gì?

Client có prefix v7 và strong ETag `"v7"`. Dùng `Range` cùng header điều kiện nào để tải tiếp đúng version?

**Đáp án:** `If-Range: "v7"`. Server xử lý Range nếu selected representation còn khớp validator; nếu không thì bỏ qua Range và thường trả full `200`.

### Bài 5 — Version đổi giữa các request

Client có 400 byte v7, sau đó server chỉ có v8. Client dùng `Range: bytes=400-` và `If-Range: "v7"` rồi nhận `200` full v8. Có được append vào file v7?

**Đáp án:** **Không.** `200` phải được coi là full representation mới; ghi thay thế file tạm v7 và cập nhật validator.

### Bài 6 — `206` của cùng version

Server v7 dài 1.000 byte, trả `Content-Range: bytes 400-999/1000`. Response body đơn phạm vi phải có bao nhiêu byte?

**Đáp án:** **600 byte**, vì `999 - 400 + 1 = 600`.

### Bài 7 — Một byte bị trùng

Client đã lưu byte 0–399 nhưng gửi `Range: bytes=399-` rồi nối toàn body. Lỗi gì?

**Đáp án:** Byte 399 bị lặp, tạo file dài hơn/khác nội dung mong đợi. Phải tính đúng offset 400 hoặc có thuật toán overlap và ghi theo vị trí.

### Bài 8 — Lỗi response start

Client yêu cầu `bytes=400-` nhưng nhận `206` với `Content-Range: bytes 300-999/1000`. Được append body không?

**Đáp án:** Không append mù quáng. Range bắt đầu không bằng offset cần; downloader tuần tự đơn giản nên từ chối hoặc xử lý overlap theo thuật toán có kiểm tra.

### Bài 9 — `Content-Length` và total

`206` có `Content-Length: 600` và `Content-Range: bytes 400-999/1000`. Kích thước selected representation là gì?

**Đáp án:** **1.000 byte**. `600` chỉ là độ dài response content hiện tại.

### Bài 10 — `416` có xác nhận download hoàn tất?

Client có 1.000 byte local, server trả `416` với `Content-Range: bytes */1000`. Có chắc local là file đúng?

**Đáp án:** Không. Còn phải xác minh strong ETag, content coding/variant, byte coverage, checksum và trạng thái ghi file.

### Bài 11 — Tệp bị rút ngắn

Client lưu 1.000 byte, server nay báo `Content-Range: bytes */800` trong `416`. Có thể cắt 200 byte cuối của local rồi coi đúng file mới?

**Đáp án:** Không. File có thể đã thay đổi nội dung, không chỉ bị cắt; phải kiểm tra validator và tải lại đúng representation.

### Bài 12 — Weak ETag

Response đầu có `ETag: W/"v7"`. Client có được phát `If-Range: W/"v7"` không?

**Đáp án:** **Không.** Client không được tạo `If-Range` chứa weak entity-tag. Cần strong validator hoặc cơ chế xác minh/version khác.

### Bài 13 — ETag có bắt buộc là MD5?

Object storage trả `ETag: "generation-7"`. Có phải là digest MD5 của toàn file không?

**Đáp án:** Không. ETag là **opaque validator**; không có quy tắc chung rằng nó là MD5. Đặc biệt multipart object ETag có thể không tương ứng MD5 của full byte content.

### Bài 14 — Hai version cùng độ dài

File v7 và v8 cùng 16 byte nhưng nội dung khác. Strong ETag được thiết kế chỉ từ size nên cả hai có tag `"size-16"`. Điều gì có thể xảy ra?

**Đáp án:** Client/cache có thể ghép các phần từ hai versions sai. Đây là **cách tạo strong validator không đủ mạnh**, cần thay bằng object version/digest phù hợp.

### Bài 15 — `Last-Modified` một giây

File bị sửa hai lần trong cùng giây, vẫn có timestamp chỉ chính xác đến giây. Ngày này có chắc là strong validator cho `If-Range`?

**Đáp án:** Không. Timestamp có thể không phân biệt được hai phiên bản byte. Ưu tiên strong ETag hoặc tải lại khi không có ngày đủ mạnh.

### Bài 16 — `If-None-Match` và file chưa hoàn chỉnh

Client chỉ có 400 byte, dùng `If-None-Match: "v7"` và nhận `304`. Đã có 600 byte còn thiếu chưa?

**Đáp án:** Chưa. `304` không có response content; `If-None-Match` không thay `If-Range` trong thuật toán lấy phần thiếu.

### Bài 17 — `If-Match` khác `If-Range`

Client gửi `Range` + `If-Match: "v7"`, server có v8 và trả `412`. `If-Range` mismatch khác gì?

**Đáp án:** `If-Match` là precondition có thể dẫn đến **`412`**. `If-Range` không khớp khiến server **bỏ qua Range**, thường trả full `200` để client tải lại trong một request.

### Bài 18 — Suffix range

Với file 1.000 byte, `Range: bytes=-200` có nghĩa là gì?

**Đáp án:** **200 byte cuối**, offsets 800–999. Nó không phải “từ offset 200”.

### Bài 19 — File rỗng

File dài 0 byte, client yêu cầu `Range: bytes=0-0`. Có thể trả `206` với `Content-Range: bytes 0-0/0` không?

**Đáp án:** Không. Không có byte số 0 trong representation rỗng; server có thể bỏ qua Range trả `200` rỗng hoặc xử lý `416` khi phù hợp.

### Bài 20 — Chỉ có `Accept-Ranges`

Server gửi `Accept-Ranges: bytes`. Có thể chắc rằng mọi GET Range sau đó đều trả `206` không?

**Đáp án:** Không. Server có thể bỏ qua Range, điều kiện `If-Range` có thể không khớp, Range có thể không thỏa hoặc auth/preconditions dẫn tới status khác.

### Bài 21 — Gzip sau identity

Client lưu 400 byte identity nhưng response mới là `206` của gzip representation. Có nên ghép theo offset 400 không?

**Đáp án:** Không. Byte ranges tính theo **selected representation**, và gzip bytes khác identity bytes. Phải giữ coding/validator nhất quán hoặc tải lại.

### Bài 22 — ZIP và HTTP gzip

Response có `Content-Type: application/zip` nhưng không có `Content-Encoding`. Có phải HTTP tự nén gzip thêm lần nữa?

**Đáp án:** Không. ZIP là định dạng file, không đồng nghĩa HTTP `Content-Encoding: gzip`.

### Bài 23 — Hash full file và hash một phần

Client nhận `206` 600 byte rồi có SHA-256 của **600 byte response content**. Có thể so trực tiếp với expected SHA-256 của file 1.000 byte không?

**Đáp án:** Không. Hai digest tính trên **những tập byte khác nhau**. Cần tính hash trên toàn file đã ghép hoặc dùng manifest chunk hashes đúng phạm vi.

### Bài 24 — `Content-Digest` và `Repr-Digest`

Tại sao `Content-Digest` trên `206` không tự chứng minh toàn selected representation đúng?

**Đáp án:** `Content-Digest` kiểm tra **message content hiện tại**, có thể chỉ là một phần hoặc multipart body. `Repr-Digest` theo RFC 9530 liên quan representation, nhưng cũng phải xác định variant và tin cậy nguồn digest.

### Bài 25 — SHA-256 nhưng nguồn không tin cậy

Kẻ tấn công thay cả file lẫn SHA-256 trong manifest không được ký. Client thấy hash khớp. Điều đó có xác thực publisher thật không?

**Đáp án:** Không. Hash khớp chỉ cho thấy hai giá trị nhất quán; muốn xác thực nguồn cần trust model và khi thích hợp **chữ ký số/manifest authenticated**.

### Bài 26 — Test vector `abc`

Tại sao `printf 'abc' | sha256sum` khác `echo abc | sha256sum` trên nhiều shell?

**Đáp án:** `echo` thường thêm newline. Hash của **ba byte `abc`** khác hash của **bốn byte `abc\n`**.

### Bài 27 — Hash chunks có nối được không?

Client có SHA-256 của chunk A và SHA-256 của chunk B. Nối hai chuỗi hex đó có tạo SHA-256 của file A+B không?

**Đáp án:** Không. Phải hash **byte A nối byte B** hoặc dùng cấu trúc Merkle tree có contract riêng. Hash của các digest không phải hash của dữ liệu gốc.

### Bài 28 — Sparse file

Downloader song song đã ghi byte 750–999 trước, khiến file length đạt 1.000, nhưng byte 250–499 chưa từng được nhận. File đã hoàn chỉnh chưa?

**Đáp án:** **Chưa.** Cần quản lý byte coverage/chunk bitmap; file length không chứng minh mọi offset có byte hợp lệ.

### Bài 29 — Crash sau khi ghi nhưng trước metadata

Metadata ghi `verifiedPrefixBytes=400`, file tạm có 450 byte sau crash. Có được lập tức resume từ 450 không?

**Đáp án:** Không. Chỉ 400 byte có checkpoint đáng tin. Có thể truncate phần thừa hoặc xác minh thêm 50 byte theo hợp đồng trước khi dùng.

### Bài 30 — Checkpoint trước khi flush

Ứng dụng cập nhật state thành 600 byte đã xác minh, nhưng chỉ 400 byte đã được ghi bền vững khi máy mất điện. Vấn đề gì?

**Đáp án:** Metadata đã **hứa quá byte thực còn trên đĩa**. Cần thứ tự ghi/sync dữ liệu trước, cập nhật checkpoint sau và recovery phù hợp filesystem.

### Bài 31 — Stream `206` bị cắt

Headers nói body 600 byte, client chỉ ghi được 250 byte rồi connection reset. Được tăng checkpoint 400 → 1000 không?

**Đáp án:** Không. Chỉ tính byte **đã nhận, ghi và được xác minh**; nếu 250 byte ấy hợp lệ và đã checkpoint đúng, offset mới có thể là 650, không phải 1000.

### Bài 32 — CDN phục vụ partial từ version khác

CDN có slice 0–399 của v7 và slice 400–999 của v8. Có thể ghép chỉ vì URL và total length đều giống?

**Đáp án:** Không. Cache chỉ được combine partial responses theo quy tắc HTTP caching và **cùng selected representation/validator phù hợp**.

### Bài 33 — Redirect tới signed URL

API trả `302` tới storage với ETag khác origin. Có được tin ETag ở `302` để ghép bytes của response cuối không?

**Đáp án:** Không tự động. Kiểm tra **final response**, storage object version, cách client chuyển `Range`/`If-Range` và trust policy.

### Bài 34 — Body lỗi JSON trong file nhị phân

Token hết hạn, server trả `401` với JSON mô tả lỗi. Downloader dùng mọi response body để append vào `.part`. Hậu quả?

**Đáp án:** File bị nhiễm JSON và sai nội dung. Phải **kiểm tra status trước khi ghi** và xử lý auth riêng.

### Bài 35 — Công bố file khi chưa kiểm tra digest

Downloader đủ 1.000 byte nhưng expected SHA-256 chưa được kiểm tra. Có nên rename sang thư mục `completed` nếu hợp đồng đòi hỏi checksum?

**Đáp án:** **Không.** Chỉ commit khi byte count, coverage, version, checksum và yêu cầu durability đều PASS.

### Bài 36 — Range lạ làm overflow

Server nhận `Range: bytes=999999999999999999999999999-` và parse bằng `int`. Rủi ro?

**Đáp án:** Overflow, seek sai, crash hoặc cấp phát quá lớn. Dùng HTTP parser an toàn, giới hạn numeric bounds và resource consumption.

### Bài 37 — User không có quyền xem một byte

Người không có quyền nhưng biết ETag gửi `Range: bytes=0-0`. Có được trả một byte không?

**Đáp án:** Không. Auth/object-level authorization phải áp dụng với **toàn bộ resource**, kể cả request Range và metadata `416`.

### Bài 38 — Không nhận status HTTP

TLS handshake thất bại ngay từ đầu. Client có thể khẳng định server trả `500` hoặc `416` không?

**Đáp án:** Không. Đây có thể là **transport failure không có final HTTP response**. Cần xử lý retry/telemetry riêng.

### Bài 39 — Server không hỗ trợ Range

Client gửi `Range: bytes=400-` nhưng liên tục nhận `200` full file. Có nên retry Range vô hạn?

**Đáp án:** Không. `200` là full representation; fallback tải lại từ đầu hoặc dùng protocol/versioned chunks khác nếu cần.

### Bài 40 — Lỗi HTTP và checksum đúng

Client tính SHA-256 của body một response `200` và khớp với expected digest, nhưng caller không có quyền tải resource đó. Hash đúng có làm việc phục vụ file hợp lệ không?

**Đáp án:** Không. **Integrity không thay thế authorization**. Server vẫn phải kiểm tra quyền, đồng thời client phải tuân thủ mục đích sử dụng và chính sách truy cập.

## 16. Checklist thiết kế tải lại từng phần đáng tin cậy

| Câu hỏi | Yêu cầu thực hiện |
|---|---|
| Resource có định danh rõ ràng không? | URI/object ID và quyền theo tenant/principal được xác minh. |
| Có selected representation ổn định không? | Content type/coding/variant nhất quán giữa lượt tải. |
| Có strong validator nếu muốn resume byte-accurate không? | Dùng strong ETag hoặc cơ chế version/integrity tương đương. |
| ETag có thực sự đại diện byte/version không? | Không dùng size/filename như strong ETag giả. |
| Nếu chỉ có weak ETag? | Không tạo `If-Range` từ `W/"..."`. |
| Nếu dùng date-based If-Range? | Không có entity-tag, date là strong validator và server exact-match đúng. |
| Client biết byte đầu còn thiếu? | Offset dựa vào verified prefix, không phải socket count. |
| `Range` có đúng 0-based/inclusive không? | `0-99` = 100 byte, `N-` bắt đầu sau N byte prefix. |
| Có gửi `If-Range` khi có validator phù hợp? | Giúp full fallback khi representation đổi. |
| Có kiểm tra `206` riêng với `200` không? | `206` validate Content-Range; `200` replace, không append. |
| `Content-Range` có đúng vị trí/total không? | Kiểm tra first/end/total và số byte thực nhận. |
| Multi-range có parser MIME chưa? | Không lưu nguyên `multipart/byteranges` thành file. |
| Có xử lý `304`/`412` do preconditions? | Không coi là byte còn thiếu. |
| Có xử lý `416` đúng? | So size, coverage, validator, integrity; không tự kết luận completed. |
| Có fallback khi server bỏ qua Range? | Tải full, không retry Range vô hạn. |
| HTTP client có tự giải nén không? | Offsets phải tương ứng byte của selected representation. |
| `Vary`/content negotiation đã thống nhất? | Không trộn identity/gzip hoặc nhiều media/language variants. |
| Có expected digest đáng tin? | Nếu cần integrity, hash đúng representation và source/trust rõ. |
| Có phân biệt `Content-Digest`/`Repr-Digest`? | Kiểm tra message content vs representation theo RFC 9530. |
| Có test digest từng chunk khi tải song song? | Mỗi chunk gắn đúng offset, length, version và checksum. |
| Có coverage bitmap/checkpoints? | Không dùng file length đơn lẻ cho sparse file. |
| Có file tạm riêng và crash recovery? | Durable bytes trước checkpoint, recovery an toàn. |
| Có atomic commit khi được hỗ trợ? | Chỉ rename/publish file đã hoàn tất và xác minh. |
| Có giới hạn dung lượng, RAM và disk quota? | Không cấp phát vô hạn theo headers/Range values. |
| Có auth trước Range/HEAD/416 metadata? | Không tiết lộ byte hoặc kích thước file private. |
| Có chính sách cache phù hợp? | Không trộn tenant/versions; `private`/`no-store` nếu cần. |
| Có kiểm tra redirect/URL cuối? | Không gửi credential sang host lạ, ETag/version đúng origin cuối. |
| Có kiểm tra qua CDN/proxy thật? | Status/Content-Range/ETag/coding nhất quán end-to-end. |
| Có fault injection mất mạng và disk full? | Chỉ checkpoint byte thật đã ghi/xác minh. |
| Có retry budget, timeout và cancel? | Không vòng lặp vô hạn, không tạo tải quá mức. |
| Có log an toàn? | Log request ID/status/offset đã đo, không lộ secrets hay byte data. |
| Có tests với file khác nội dung nhưng cùng length? | Phát hiện version mismatch bằng validator/digest. |
| Có xác thực nguồn manifest khi cần? | Chữ ký hoặc trust channel, không chỉ hash khớp. |

## Ghi nhớ

**Tải tiếp một phần không chỉ là gửi `Range` rồi nối byte.** Client cần biết **đã lưu chính xác những byte nào**, phần đó thuộc **selected representation nào**, server có còn phục vụ **cùng phiên bản** không, và byte mới nhận có nằm **đúng offset** hay không. Khi server xử lý Range và validator phù hợp, `206 Partial Content` cùng `Content-Range` hỗ trợ lấy phần thiếu. Khi representation thay đổi hoặc server bỏ qua Range, `200 OK` phải được coi là **full response**, không được append. `416` không tự chứng minh file đã hoàn chỉnh.

**Strong ETag/`If-Range` bảo vệ logic ghép theo phiên bản; checksum/digest bảo vệ tính toàn vẹn theo những byte được chỉ định.** Không đồng nhất ETag với MD5/SHA-256, không lấy `Content-Digest` của một partial response làm hash toàn file, và không xem digest từ nguồn không tin cậy là chứng cứ publisher thật. Nếu cần authenticity, hãy tin cậy/kiểm tra chữ ký của manifest.

**Một file hoàn chỉnh phải vượt qua cả HTTP và lưu trữ:** status đúng, range coverage đầy đủ, không nhầm content coding, byte count và digest đạt, ghi file tạm bền vững, rồi mới commit. Dữ liệu phải được phân quyền, cache đúng biến thể, không rò rỉ qua redirect/CDN, và có xử lý riêng cho network failure không có HTTP status.

**Tài liệu chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: `Range`, `Content-Range`, `If-Range`, `ETag`, preconditions, `206` và `416`); RFC 9111 (*HTTP Caching*: validation, partial content và combining responses); RFC 9530 (*Digest Fields*: `Content-Digest`, `Repr-Digest`); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 2046 (*MIME multipart syntax*). RFC 7233 là tài liệu lịch sử về range requests, với ngữ nghĩa HTTP hiện nằm trong RFC 9110. Khi dùng Spring MVC, Java `HttpClient`, `curl`, CDN và object storage, luôn kiểm thử trên **đúng phiên bản triển khai và selected representation thực tế**.




