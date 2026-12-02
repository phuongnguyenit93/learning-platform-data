# Tên tệp quốc tế, tên không an toàn và trách nhiệm kiểm tra

Một người dùng tải lên tệp tên `Báo cáo quý IV – 東京.pdf`. Ứng dụng cần giữ được tên có dấu tiếng Việt và chữ Nhật để người dùng nhận ra tài liệu, nhưng không được biến tên đó thành đường dẫn ghi tệp tùy ý trên server. Cùng lúc, client khác có thể cố gửi `../../config.yml`, `CON.txt`, `report.pdf.exe` hoặc một chuỗi chứa ký tự xuống dòng để gây lỗi khi lưu, log hoặc phát header tải xuống.

Điểm cốt lõi của bài học: **tên tệp do người gọi cung cấp là dữ liệu không đáng tin**, dù nó có đuôi mở rộng hợp lý, xuất phát từ browser, hay được truyền trong `Content-Disposition`. Hệ thống cần tách **tên gốc được khai báo**, **tên hiển thị đã kiểm tra**, **khóa lưu trữ do server tạo** và **tên tải xuống do server đề xuất**. Mỗi giá trị có quy tắc mã hóa, giới hạn và trách nhiệm kiểm tra riêng.

Bài thuộc chương **Tệp và phạm vi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu học phần là hiểu toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; đồng thời thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải. Tên tệp là ví dụ rõ về một dữ liệu đi từ **request body** qua parser, storage, API metadata và trở lại **response headers**.

Sau bài này, bạn có thể:

- Phân biệt `name`, `filename` trong **multipart/form-data** với `filename`/`filename*` trong **download response**.
- Giải thích Unicode, UTF-8, percent-encoding, NFC/NFD, giới hạn byte và lý do cùng một tên có nhiều biểu diễn.
- Nhận diện path traversal, control characters, CRLF/header injection, tên đặc biệt của Windows, ký tự vô hình và tên gây nhầm lẫn.
- Thiết kế quy trình **kiểm tra đầu vào → lưu bằng ID server → tạo download header an toàn**.
- Nêu trách nhiệm của browser/SDK, proxy, multipart parser, service nghiệp vụ, storage và client tải xuống.
- Thực hành với `curl`, `FormData` và Spring Boot, kết hợp giới hạn file, HTTP status và quan sát lỗi đa hop.

## 1. Một tệp có ít nhất bốn “tên” khác nhau

Giả sử browser gửi một file có tên `Báo cáo quý IV.pdf`. Sau khi API tiếp nhận, có thể tồn tại bốn giá trị:

| Giá trị | Ví dụ | Do ai quyết định? | Dùng làm gì? |
|---|---|---|---|
| **Original filename / caller claim** | `Báo cáo quý IV.pdf` | Browser hoặc HTTP client **khai báo** | Metadata đầu vào, chưa đáng tin. |
| **Display name đã kiểm tra** | `Báo cáo quý IV.pdf` | Backend áp chính sách chuẩn hóa/kiểm tra | Hiển thị trong danh sách, audit UI, metadata. |
| **Storage key** | `objects/2026/11/0db4c8...` | **Server tạo** | Định vị byte tệp trong filesystem/object storage. |
| **Download filename** | `Bao-cao-quy-IV.pdf` hoặc Unicode đã làm sạch | Backend chọn cho response | Gợi ý tên khi client lưu xuống thiết bị. |

Chúng **không bắt buộc giống nhau**. Nếu hai khách hàng cùng upload `report.pdf` thì vẫn phải có hai storage keys và quyền sở hữu riêng. Một tên có thể được đổi trong UI mà không cần đổi tên object vật lý. Đặc biệt, **không dùng filename làm identity hoặc khóa phân quyền**.

```mermaid
flowchart LR
    C["Caller chọn file và khai filename"] --> M["HTTP multipart body"]
    M --> P["Multipart parser"]
    P --> V["Filename policy + validate file bytes"]
    V --> I["Server-generated object ID"]
    I --> S["Object store / vùng lưu trữ"]
    V --> D["Display name đã kiểm tra"]
    S --> R["GET theo object ID + authorization"]
    D --> R
    R --> H["Content-Type và Content-Disposition response"]
    H --> B["Browser / download client"]
```

**Quy tắc phân tầng:** tên caller gửi được dùng làm **đầu vào để đánh giá**, không phải chỉ thị để server mở file, ghi file, chọn tenant, cấp quyền hoặc xây dựng HTTP header nguyên xi.

### 1.1. Không nhầm tên trường biểu mẫu với tên tệp

Một multipart part có thể khai:

```text
Content-Disposition: form-data; name="attachment"; filename="Báo cáo.pdf"
Content-Type: application/pdf
```

`attachment` là **form field name** để parser/controller bind vào một tham số. `Báo cáo.pdf` là tên tệp **do caller khai báo**. `application/pdf` là media type **do caller công bố** cho part. Không giá trị nào tự chứng minh quyền sở hữu hoặc loại byte thực tế.

Đặt `name="admin"` không khiến caller thành quản trị viên. Đặt `filename="avatar.png"` cũng không khiến nội dung trở thành ảnh PNG.

## 2. Tên tệp quốc tế là dữ liệu Unicode, không chỉ ASCII

Tên file có thể chứa tiếng Việt, tiếng Nhật, tiếng Ả Rập, emoji hoặc dấu kết hợp:

```text
Báo cáo tháng 11.pdf
東京レポート.pdf
ملف-التقرير.pdf
Résumé final.txt
Ảnh đại diện 🐦.png
```

Unicode cho phép biểu diễn rất nhiều hệ chữ viết, nhưng từ **chuỗi ký tự** đến **byte trên wire** và **tên trong filesystem** có những khác biệt cần kiểm soát.

### 2.1. Ký tự, code point, byte và ký tự hiển thị không giống nhau

Ví dụ chữ `á`:

- Ở dạng UTF-8 sau chuẩn hóa NFC, nó thường được biểu diễn bằng **hai byte `C3 A1`**.
- Khi percent-encode hai byte đó, chuỗi hiển thị là **`%C3%A1`**.
- Ở dạng Unicode tách dấu NFD, có thể biểu diễn bằng `a` và **combining acute accent** (`U+0301`), là hai code points thay vì một.
- Cả hai cách có thể **trông giống nhau trên màn hình**, nhưng chuỗi/byte có thể khác.

Vì vậy không dùng `String.length()` của Java như **số byte UTF-8**, cũng không coi số code points luôn bằng số ký tự mà mắt người cảm nhận. Emoji có thể gồm nhiều code points, variation selectors hoặc zero-width joiner.

| Thước đo | Ý nghĩa | Khi nào cần? |
|---|---|---|
| Java `String.length()` | Số **UTF-16 code units** | Giới hạn kỹ thuật của Java, không phải số chữ nhìn thấy. |
| `codePointCount(...)` | Số Unicode code points | Một phần chính sách độ dài tên. |
| Byte của `getBytes(UTF_8)` | Dung lượng **UTF-8** | Giới hạn metadata/network/storage theo byte. |
| Grapheme clusters | Đơn vị người dùng thường nhìn như một ký tự | Thiết kế UI/cắt tên thân thiện; cần thư viện phù hợp. |

Khi nói “tên tối đa 100 ký tự”, API phải chỉ rõ đang đếm gì. Nhiều hệ thống cần **ít nhất một giới hạn theo byte** và một chính sách UI về độ dài hiển thị.

### 2.2. NFC, NFD, NFKC: chuẩn hóa là một quyết định

Unicode cung cấp các dạng normalization:

- **NFC:** kết hợp các chuỗi có thể tương đương thành dạng canonical composed thích hợp.
- **NFD:** tách thành chuỗi canonical decomposed.
- **NFKC/NFKD:** normalization **compatibility**, có thể thay đổi những khác biệt biểu diễn quan trọng với người dùng.

Ví dụ `é` và `e` + combining acute có thể được chuẩn hóa về cùng dạng NFC. Nhưng normalization **không** làm mọi tên trông giống nhau thành một tên giống hệt: chữ Latin `a` và một ký tự thuộc hệ chữ khác có hình giống `a` không tự trở nên tương đương.

Một chính sách thường hợp lý cho display name là dùng **NFC**, kết hợp lưu metadata nếu nghiệp vụ cần giữ tên gốc. Đừng áp NFKC tùy tiện với tài liệu pháp lý, định danh có ngữ nghĩa đặc thù hoặc tên bằng ngôn ngữ khác mà không đánh giá tác động.

### 2.3. Case folding và tên tệp trùng nhau theo nền tảng

Một hệ thống file có thể phân biệt `Report.pdf` và `report.pdf`, trong khi hệ thống khác không phân biệt chữ hoa/thường theo cấu hình. Tương tự, một số filesystem xử lý Unicode normalization khác nhau.

**Không dùng filename làm primary key**, vì những tên trông khác nhau hoặc khác byte có thể trùng sau khi lưu/đồng bộ sang nền tảng khác. Nếu ứng dụng có yêu cầu duy nhất theo tên hiển thị, nó phải định nghĩa **quy tắc so sánh, normalization, case folding và phạm vi tenant** riêng, đồng thời xử lý race condition khi hai người cùng lưu.

### 2.4. Ký tự vô hình và chiều viết

Một số Unicode code points tác động đến cách hiển thị, ví dụ:

- **Bidirectional formatting controls** có thể làm tên hiển thị ngược thứ tự từng phần.
- **Zero-width characters** có thể khiến hai tên nhìn gần như giống nhau.
- **Combining marks** có thể chồng lên nhau, gây khó nhận dạng.
- **Confusable characters** giữa các hệ chữ có thể tạo tên trông giống file đã biết.

Ví dụ tên có ký tự điều khiển hướng viết có thể trông như kết thúc bằng `.pdf` dù phần đuôi thực tế khác. Một ứng dụng quản lý tài liệu có thể chủ động **từ chối hoặc gắn cảnh báo** cho những tên gây nhầm lẫn này; nhưng cần cân nhắc ngôn ngữ viết từ phải sang trái hợp lệ. Không nên tuyên bố rằng “bỏ tất cả ký tự non-ASCII” là biện pháp duy nhất hay hợp lý cho mọi người dùng quốc tế.

## 3. Filename ở **upload multipart/form-data** theo RFC 7578

Khi upload file bằng HTML form hoặc `FormData`, request thường có `Content-Type: multipart/form-data; boundary=...`. Mỗi part dùng `Content-Disposition: form-data` với `name`; file part thường có thêm `filename`.

**Request headers:**

```http
POST /v1/documents HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=ExampleBoundary42

```

**Body hiển thị để học cấu trúc:**

```text
--ExampleBoundary42
Content-Disposition: form-data; name="title"
Content-Type: text/plain; charset=UTF-8

Báo cáo tháng
--ExampleBoundary42
Content-Disposition: form-data; name="file"; filename="Báo cáo.pdf"
Content-Type: application/pdf

[byte PDF thực tế]
--ExampleBoundary42--
```

Ví dụ này **lược HTTP message framing** (ví dụ `Content-Length`). Trên wire, multipart có các CRLF và byte của PDF, không phải chuỗi chú thích trong ngoặc. Đừng tự tính `Content-Length` từ ký tự hiển thị trong ví dụ.

### 3.1. `name` bắt buộc; `filename` không phải đường dẫn

| Giá trị | Mục đích | Mức độ tin cậy |
|---|---|---|
| `name="file"` | Ghép part vào tham số/field mà API định nghĩa. | Dữ liệu caller khai, phải hợp đồng hóa. |
| `filename="Báo cáo.pdf"` | Tên file được công bố cho part. | **Không đáng tin** cho lưu trữ/ACL. |
| `Content-Type: application/pdf` | Loại media được caller khai cho part. | Chỉ là **claim**, cần kiểm tra byte thực. |
| Part content | Byte file hoặc text/JSON của part. | Cần size limit, parsing, validation, authorization. |

Một số browser không gửi đường dẫn địa phương thật của người dùng, và mục tiêu của API cũng **không phải** lấy được đường dẫn đó. Dù browser thông thường chỉ khai tên cơ sở, một client HTTP tùy ý có thể gửi bất kỳ `filename` nào mà parser chấp nhận.

### 3.2. Quoted-string: dấu chấm phẩy không luôn chia tham số

Ví dụ:

```text
Content-Disposition: form-data; name="file"; filename="báo cáo; cuối.pdf"
```

Dấu `;` bên trong dấu ngoặc kép thuộc giá trị `filename`. Không parse bằng `String.split(";")` hoặc biểu thức chính quy giản lược. Dấu `"` và `\` cũng có các quy tắc escape riêng. Dùng multipart parser được bảo trì và kiểm thử để diễn giải cú pháp.

### 3.3. Upload `filename*` **không** theo cùng quy tắc với download

Theo RFC 7578, **không được dùng `filename*` theo cơ chế RFC 5987 trong `multipart/form-data`**. Một ví dụ thường bị hiểu nhầm:

```text
Content-Disposition: form-data; name="file"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
```

Không nên định nghĩa một API upload bắt mọi client tạo chính xác tham số `filename*` này. Nó thuộc cách viết extended parameter thường gặp trong **response download theo RFC 6266**, không phải yêu cầu của RFC 7578 đối với form-data request parts.

### 3.4. Unicode filename trong request multipart có tính tương thích phức tạp

RFC 7578 mô tả khả năng **percent-encoding các byte UTF-8** trong `filename`. Ví dụ biểu diễn:

```text
Content-Disposition: form-data; name="file"; filename="b%C3%A1o-c%C3%A1o.pdf"
```

Tuy vậy, các browser và thư viện trên thực tế có thể phát các byte non-ASCII hoặc dùng cách xử lý khác. **Không được mặc định mọi `%HH` trong `filename` đều phải decode**: dấu `%` cũng có thể là một ký tự thật trong tên file. Nếu tùy tiện decode hai lần, chuỗi `%252e%252e%252f` có thể biến thành `../` và gây mất an toàn khi nối path.

Một hệ thống tích hợp cần:

1. Chọn multipart parser phù hợp chuẩn và thực tế client hỗ trợ.
2. Xác định chính sách diễn giải filename từ parser, không tự ý decode thêm nhiều tầng.
3. Ghi nhận các trường hợp bất thường bằng log **đã che/lọc**, không lưu raw header độc hại.
4. Chuẩn hóa Unicode **sau** khi biết mình đã giải mã byte theo cách nào.
5. Dù tên được decode đúng, **không** sử dụng nó để định vị file trên server.

### 3.5. Tên file có thể rỗng hoặc vắng mặt

| Dạng part | Có gì trong request? | Ứng dụng phải làm gì? |
|---|---|---|
| Không có part `file` | Field vắng mặt. | Báo thiếu part nếu bắt buộc. |
| Part `file` có `filename=""` | Caller khai tên rỗng. | Theo contract: từ chối, sinh tên hiển thị hoặc dùng metadata khác. |
| Part `file` có filename và **0 byte** | Có file part rỗng. | Phân biệt với thiếu part; kiểm tra có cho phép file 0 byte. |
| Part không có `filename` nhưng có bytes | Part không khai tên file. | Không kết luận content chắc chắn là text; xét media type và hợp đồng. |
| Hai part đều có `name="files"` | File field lặp. | Bind list/array nếu được phép, giới hạn số part. |

Không suy diễn “tệp luôn có filename” hoặc “filename rỗng nghĩa là client không gửi body”. Số part và byte content phải được đánh giá độc lập.

## 4. Filename trong **response download** theo RFC 6266 và RFC 8187

Khi phục vụ file, server có thể gửi:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"

[byte PDF thực tế]
```

Đây là **response logic lược framing**, không phải PDF thật. `attachment` gợi ý client xử lý response như tệp đính kèm; `filename` gợi ý tên file khi lưu. Cũng có thể dùng `inline` để gợi ý hiển thị trực tiếp nếu client hỗ trợ.

**Cùng tên `Content-Disposition` nhưng khác ngữ cảnh**:

- Trong **request multipart**, nó là header **của một part trong body**, cần `form-data; name="..."`.
- Trong **response HTTP**, nó là **response header** cho toàn representation, thường có `attachment`/`inline`.

### 4.1. Tên Unicode ở response: `filename*`

RFC 6266 cho phép dùng `filename*` theo cú pháp extended parameter (RFC 5987, được cập nhật bởi RFC 8187):

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf

```

Ở đây:

- `filename="bao-cao.pdf"` là **fallback ASCII**.
- `filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf` gợi ý tên **`báo-cáo.pdf`**.
- Client hỗ trợ cả hai **nên ưu tiên `filename*`** theo quy tắc RFC 6266.
- Phần `UTF-8''` chỉ charset và language field rỗng; `%C3%A1` mã hóa hai byte UTF-8 của `á`.

**Tên thực được lưu trên máy client vẫn do user agent và người dùng quyết định.** HTTP không thể ép mọi hệ điều hành lưu đúng tên đề xuất.

### 4.2. Khi nào dùng fallback ASCII?

Với tên `Báo cáo cuối năm 2026.pdf`, một server có thể chọn fallback thân thiện như `bao-cao-2026.pdf` và thêm `filename*` UTF-8 cho tên đầy đủ. Việc chuyển tự (transliteration) **có thể mất dấu hoặc phân biệt ngữ nghĩa**, nên cần có chính sách UX/locale, không coi fallback là bản gốc bất biến.

Ví dụ một giá trị header minh họa:

```http
Content-Disposition: attachment; filename="bao-cao-2026.pdf"; filename*=UTF-8''B%C3%A1o%20c%C3%A1o%20cu%E1%BB%91i%20n%C4%83m%202026.pdf
```

Đừng xây dựng header bằng cách chèn nguyên chuỗi Unicode và dấu nháy từ người dùng mà không dùng header builder phù hợp; đồng thời kiểm tra kết quả của thư viện với **phiên bản Spring/server và các client mục tiêu**.

### 4.3. `filename` thường không mặc định decode %HH

```http
Content-Disposition: attachment; filename="sales%20Q4.pdf"

```

Một số user agents có thể giữ nguyên `%20`, một số khác diễn giải khác theo lịch sử. Do đó, **không phụ thuộc vào percent-encoding trong `filename` thông thường** để biểu diễn tên Unicode hoặc dấu cách ở response. Dùng `filename*` theo cú pháp chuẩn khi cần và có fallback phù hợp.

### 4.4. Tên có dấu nháy, chấm phẩy, backslash

```http
Content-Disposition: attachment; filename="quarter;final.pdf"

```

Dấu `;` nằm trong quoted-string là dữ liệu, không tách tham số mới. Một field với nhiều tham số **cùng tên** như `filename="a.pdf"; filename="b.pdf"` là giá trị không hợp lệ theo RFC 6266; client có thể xử lý không nhất quán. Server phải tạo **header duy nhất, hợp lệ, không CRLF injection**.

### 4.5. `Content-Type` độc lập với `Content-Disposition`

| Response header | Diễn giải |
|---|---|
| `Content-Type: image/png` | Server công bố byte là ảnh PNG. |
| `Content-Disposition: inline` | Gợi ý hiển thị trong ngữ cảnh hiện tại. |
| `Content-Disposition: attachment` | Gợi ý tải xuống như tệp. |
| `filename="avatar.png"` | Tên tệp đề xuất, **không chứng minh định dạng**. |
| `X-Content-Type-Options: nosniff` | Tín hiệu phòng vệ bổ sung trước một số hành vi sniff nội dung của browser. |

Nếu client upload một file HTML nhưng đặt `filename="photo.png"`, backend không được chỉ dựa vào tên để trả `Content-Type: image/png`. Cần kiểm tra byte, media type được cho phép, và thiết kế cách phục vụ nội dung không đáng tin.

## 5. Những tên không an toàn: từ đường dẫn tới ký tự điều khiển

### 5.1. Path traversal với `../` và `..\`

Ví dụ:

```text
filename="../../config.yml"
filename="..\..\secrets.txt"
filename="/etc/passwd"
filename="C:\Windows\system.ini"
filename="\\server\share\private.txt"
```

Các chuỗi trên là **đầu vào độc hại minh họa**, không phải đường dẫn cần truy cập. Nếu backend viết:

```java
// SAI: không dùng tên do client gửi làm đường dẫn đích.
Path target = uploadRoot.resolve(file.getOriginalFilename());
Files.copy(file.getInputStream(), target);
```

thì đường dẫn có thể vượt ra ngoài thư mục dự kiến hoặc gây hành vi khác trên Windows/Linux. Bảo vệ không nên chỉ dựa vào việc bỏ `../`, vì còn backslash, đường dẫn tuyệt đối, đường dẫn mạng, symlink và các cách mã hóa.

**Thiết kế an toàn:** tạo một `objectId` hoặc storage key **phía server**, dùng nó cho mọi truy cập storage; filename người dùng chỉ là metadata sau khi kiểm tra.

### 5.2. Percent-encoding, double-decoding và Unicode slash-like

Ví dụ một request có thể chứa chuỗi trông như:

```text
filename="%2E%2E%2Fsecret.txt"
filename="%252e%252e%252fsecret.txt"
filename="..／secret.txt"
```

Không tự động xem những chuỗi đó là an toàn hoặc nguy hiểm theo một thao tác `replace` duy nhất. Nguy cơ xuất hiện khi **các tầng giải mã/chuẩn hóa khác nhau**: một tầng thấy literal `%2F`, tầng sau lại decode thành `/`; dấu slash giống về hình thức có thể đổi nghĩa trong một số phép biến đổi compatibility.

Phòng vệ:

1. Quy định **decode bao nhiêu lần và ở tầng nào**; không “decode đến khi hết phần trăm”.
2. Không dùng filename để định vị file, nên kể cả giải mã sai cũng không tạo path traversal.
3. Giới hạn và kiểm tra lại sau normalization **nếu dùng normalized value** cho so sánh hoặc hiển thị.
4. Không để WAF và backend hiểu hai giá trị khác nhau rồi dựa vào kết quả WAF như đã được xác thực.

### 5.3. NUL, CR/LF và header injection

Tên có thể chứa các ký tự điều khiển:

```text
report.pdf<CR><LF>X-Fake-Header: yes
hidden<NUL>.exe
```

`<CR>`, `<LF>` và `<NUL>` ở đây là **ký hiệu minh họa**, không phải những ký tự có thể copy như filename hợp lệ. Một ứng dụng ghép nguyên filename vào response `Content-Disposition` có nguy cơ phá cú pháp header; một số stack dễ tổn thương với response splitting hoặc log injection.

Đừng viết:

```java
// SAI nếu filename đến từ caller chưa được xác minh và escape.
response.setHeader("Content-Disposition",
        "attachment; filename=\"" + filename + "\"");
```

Thay bằng **kiểm tra input**, giới hạn độ dài, loại ký tự điều khiển và dùng **HTTP header builder** có xử lý quoting/encoding. Log cũng cần escape/redact để một tên độc hại không tạo dòng log giả.

### 5.4. Tên file đặc biệt trên Windows

Một số tên thiết bị **được dành riêng** trong các bối cảnh Windows, ngay cả khi có phần mở rộng:

```text
CON
CON.txt
PRN.pdf
AUX
NUL
COM1.txt
LPT1.log
```

Ngoài ra, Windows có hạn chế với `< > : " / \ | ? *`, ký tự điều khiển, dấu chấm/space cuối tên và những quy tắc khác theo API/file system. Linux và macOS có các quy tắc khác; tên hợp lệ trên một nền tảng không bảo đảm an toàn/khả chuyển trên nền tảng còn lại.

Không nên giả định chỉ có danh sách trên là đủ cho mọi Windows version hoặc hệ thống lưu trữ; chuẩn hóa tên hiển thị và tạo storage key độc lập sẽ giảm phụ thuộc vào những quy tắc khác nhau đó.

### 5.5. Tệp ẩn, tên `.`/`..` và extension kép

```text
.
..
.env
.gitignore
invoice.pdf.exe
photo.jpg.html
report.final.backup
```

Một filename có dấu chấm đầu có thể biểu thị tệp ẩn trên Unix; `.` và `..` có ý nghĩa đường dẫn đặc biệt. Tên `invoice.pdf.exe` **không phải PDF chỉ vì có `.pdf` ở giữa**. Xác minh định dạng từ byte/parser, thiết lập danh sách media type cho phép và kiểm soát extension download phù hợp. Không có một quy tắc “chỉ nhìn phần sau dấu chấm cuối” nào đủ để thay thế kiểm tra nội dung.

### 5.6. Độ dài cực lớn và Unicode gây quá tải

Kẻ gửi có thể khai filename dài hàng chục kilobyte hoặc chứa hàng nghìn combining marks. Hậu quả có thể là:

- Vượt giới hạn **multipart part headers** ở tầng parser/body, thường dẫn đến lỗi parse hoặc lỗi kích thước theo triển khai, chẳng hạn `400` hoặc `413`. **`431` áp dụng cho HTTP request header fields**, không mặc định áp dụng cho part headers nằm bên trong body.
- Tốn RAM, CPU khi normalize, render hoặc ghi log.
- Gây lỗi API/filesystem vì độ dài thành phần path.
- Làm UI bị tràn hoặc khó đọc, tăng rủi ro spoofing.

Đặt **giới hạn byte UTF-8**, số code points, số part, kích thước part headers và độ dài display name. Những giới hạn cụ thể phụ thuộc sản phẩm; không có quy tắc HTTP cho phép filename bao nhiêu ký tự trong mọi môi trường.

## 6. Ai có trách nhiệm kiểm tra? Phân tách theo chặng

Không thể giao toàn bộ trách nhiệm cho browser hoặc CDN. Mỗi chặng thấy dữ liệu khác nhau và có quyền kiểm tra khác nhau:

| Thành phần | Có thể/ nên làm | Không được coi là đủ |
|---|---|---|
| **Browser/UI** | Hiển thị tên file, kiểm tra sớm size/extension để cải thiện UX, dùng `FormData` đúng. | Không phải rào chắn bảo mật; caller có thể dùng `curl` hoặc SDK riêng. |
| **SDK/HTTP client** | Mã hóa form-data/`Content-Disposition` đúng, tạo boundary, xử lý Unicode theo thư viện. | Không thể chứng thực nội dung hoặc phân quyền phía server. |
| **CDN/WAF/Ingress** | Giới hạn request/part header/body, chống lưu lượng bất thường, lọc route/host. | Không đủ để xác minh logic nghiệp vụ hoặc loại file thực. |
| **Multipart parser** | Phân tách boundary/part, diễn giải `name`/`filename`, giới hạn parser, báo lỗi cấu trúc. | Không xác minh filename an toàn hay object owner. |
| **API controller/validation** | Áp contract field, kiểm tra tên, quyền, size, media type, metadata và quota. | Không được dùng filename làm đường dẫn hoặc identity. |
| **Storage service** | Tạo storage key, hạn chế quyền filesystem/bucket, ghi tạm an toàn và commit atomically. | Không dựa vào giả định controller đã làm sạch mọi input. |
| **Download endpoint** | Chọn verified media type, safe filename, header builder, cache/auth/Range đúng. | Không phản chiếu raw filename vào response headers. |
| **Browser/download client** | Xử lý filename đề xuất như dữ liệu không đáng tin, chọn đường dẫn lưu an toàn. | Không coi `Content-Disposition` là mệnh lệnh ghi đè đường dẫn. |

### 6.1. Boundary bảo mật nằm ở backend, không nằm ở tên header

Một multipart request có `Content-Disposition: form-data; name="file"; filename="safe.pdf"` vẫn có thể chứa malware, tệp quá lớn hoặc nội dung của tenant khác. Parser đúng chuẩn chỉ giúp **đọc cấu trúc dữ liệu**, không xác nhận dữ liệu được phép xử lý.

Ngay cả khi gateway đã xác thực token, service vẫn cần kiểm tra quyền trên **object cụ thể** và quota. Một field `userId` hay `tenantId` trong multipart là dữ liệu caller khai, không tự tạo quyền.

### 6.2. Validation khác sanitization

Hai hành động khác nhau:

- **Validation (kiểm tra/từ chối):** tên vi phạm chính sách thì báo lỗi, ví dụ chứa `/`, `\`, CRLF, quá dài hoặc trùng tên thiết bị dành riêng.
- **Sanitization (chuyển đổi có chủ đích):** tạo một display name an toàn từ input, ví dụ chuẩn hóa NFC, thay ký tự bất thường bằng dấu `_` hoặc chọn tên mặc định.

Với thao tác quan trọng, **từ chối tên nguy hiểm** thường dễ hiểu và dễ audit hơn việc tự “sửa” âm thầm làm đổi nghĩa tên. Với UX của người dùng đa ngôn ngữ, một chính sách có thể giữ Unicode hợp lệ và sinh **ASCII fallback chỉ khi phát response**. Không cần biến mọi tên Unicode thành ASCII ngay khi upload.

### 6.3. Phân biệt **raw input**, **canonical display name** và **storage key**

Nếu phải giữ tên gốc cho mục đích tra cứu/audit, hãy tách trường và bảo vệ quyền truy cập:

```json
{
  "id": "f-42",
  "displayName": "Báo cáo tháng 11.pdf",
  "mediaType": "application/pdf",
  "sizeBytes": 184320
}
```

`id` phải do server quản lý; `displayName` đã được kiểm tra; `mediaType` nếu công bố là loại đã xác minh theo chính sách; `sizeBytes` là số byte object thực. **Không trả storage key nội bộ, raw path, token hoặc log bí mật** như thể đó là metadata công khai.

## 7. Quy trình kiểm tra tên file từ upload đến download

Một pipeline tham khảo:

```mermaid
flowchart TD
    A["Nhận request multipart"] --> B["Giới hạn request/part headers/body"]
    B --> C["Multipart parser tạo filename claim + byte stream"]
    C --> D{"Filename có mặt và đúng field contract?"}
    D -- "Không" --> E["400/422 theo contract"]
    D -- "Có" --> F["Decode theo parser đã chọn, không decode lặp"]
    F --> G["Unicode normalization + kiểm tra control/path/length"]
    G --> H{"Tên hợp lệ?"}
    H -- "Không" --> E
    H -- "Có" --> I["Xác thực + phân quyền + quota"]
    I --> J["Stream file vào vùng tạm dưới size limit"]
    J --> K["Xác minh content type / scan theo chính sách"]
    K --> L{"Content hợp lệ?"}
    L -- "Không" --> M["Xóa tạm, trả 400/413/415/422 ..."]
    L -- "Có" --> N["Server tạo storage key + publish"]
    N --> O["Lưu displayName/metadata đã kiểm tra"]
    O --> P["GET theo ID với authorization"]
    P --> Q["Response Content-Type + Content-Disposition an toàn"]
```

Sơ đồ là **gợi ý thiết kế**, không phải thứ tự bắt buộc cho mọi phần mềm. Kiểm tra quyền có thể thực hiện trước khi đọc body để tiết kiệm tài nguyên; khi streaming vẫn cần theo dõi quota và xử lý cleanup. Những kiểm tra như malware scanning có thể là bất đồng bộ, lúc đó response `202 Accepted` không đồng nghĩa file đã publish.

### 7.1. Chính sách cụ thể cần công bố

Một contract API tốt nêu:

1. Trường nào là file: `name="file"` hay `name="files"`?
2. Filename bắt buộc hay tùy chọn, có chấp nhận rỗng không?
3. Cho phép Unicode nào, normalization nào, mức dài tối đa tính theo **byte** và **code points**?
4. Với tên bất hợp lệ: **từ chối** hay **chuyển đổi**? API trả mã lỗi gì?
5. Có cho phép nhiều file cùng tên hiển thị trong một tenant không?
6. Những loại file, size, số part, độ sâu archive nào được phép?
7. Khi tải về, tên hiển thị lấy từ đâu và có fallback ASCII không?
8. Khi file bị đổi tên trong UI, object ID, ETag và cache policy thay đổi như thế nào?

Không tự suy ra những quy tắc này từ hành vi của một browser hoặc file system riêng lẻ.

### 7.2. Đơn vị giới hạn nên rõ ràng

Ví dụ **chính sách giả định**:

| Giới hạn | Giá trị minh họa | Lý do |
|---|---|---|
| Display filename | 120 Unicode code points | Tránh UI/metadata quá dài. |
| UTF-8 display filename | 180 byte | Tránh vượt các giới hạn lưu trữ/HTTP metadata được cấu hình. |
| Một file part | 10 MiB | Kiểm soát tệp lớn. |
| Tổng multipart body | 12 MiB | Tính cả boundary và part headers. |
| Số file parts | 5 | Chống flood nhiều file nhỏ. |
| Archive entries | 1.000 | Giới hạn chi phí giải nén. |
| Decoded bytes của archive | 50 MiB | Tránh decompression bomb. |

Đây **không phải** giới hạn chuẩn bắt buộc của HTTP, Spring Boot hoặc mọi file system. Đặt limit theo nhu cầu thực tế, kiểm tra ranh giới dưới/bằng/trên ngưỡng, và công bố đơn vị khi xây contract.

## 8. Spring Boot: kiểm tra filename ở lớp service

Với Spring MVC, `MultipartFile.getOriginalFilename()` trả tên file **do caller cung cấp**, có thể là `null`, chuỗi rỗng hoặc một chuỗi có path/ký tự bất thường. `MultipartFile.getContentType()` cũng chỉ phản ánh **lời khai trong request**.

### 8.1. Hàm kiểm tra display name theo chính sách thận trọng

Ví dụ dưới đây chủ động **từ chối ký tự nguy hiểm**, giữ lại chữ/dấu Unicode và vài dấu câu dễ hiển thị. Đây là **một chính sách tham khảo có chủ đích**, không phải bộ quy tắc duy nhất cho mọi ngôn ngữ hoặc mọi ứng dụng:

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Locale;
import java.util.Set;

final class FileNamePolicy {
    private static final Set<String> WINDOWS_RESERVED = Set.of(
            "CON", "PRN", "AUX", "NUL",
            "COM1", "COM2", "COM3", "COM4", "COM5",
            "COM6", "COM7", "COM8", "COM9",
            "LPT1", "LPT2", "LPT3", "LPT4", "LPT5",
            "LPT6", "LPT7", "LPT8", "LPT9");

    private FileNamePolicy() {}

    static String validatedDisplayName(String supplied) {
        if (supplied == null || supplied.isBlank()) {
            throw new IllegalArgumentException("Filename is required");
        }

        String name = Normalizer.normalize(
                supplied, Normalizer.Form.NFC);

        if (name.codePointCount(0, name.length()) > 120
                || name.getBytes(StandardCharsets.UTF_8).length > 180) {
            throw new IllegalArgumentException("Filename is too long");
        }

        if (name.equals(".") || name.equals("..")
                || name.startsWith(".")
                || name.endsWith(".") || name.endsWith(" ")) {
            throw new IllegalArgumentException("Unsafe filename");
        }

        for (int i = 0; i < name.length();) {
            int cp = name.codePointAt(i);
            int type = Character.getType(cp);
            boolean safeMark = type == Character.NON_SPACING_MARK
                    || type == Character.COMBINING_SPACING_MARK;
            boolean safeSeparator = cp == ' ' || cp == '-'
                    || cp == '_' || cp == '.'
                    || cp == '(' || cp == ')';

            if (!(Character.isLetterOrDigit(cp)
                    || safeMark || safeSeparator)) {
                throw new IllegalArgumentException(
                        "Unsupported filename character");
            }
            i += Character.charCount(cp);
        }

        String stem = name.split("\\.", 2)[0]
                .toUpperCase(Locale.ROOT);
        if (WINDOWS_RESERVED.contains(stem)) {
            throw new IllegalArgumentException(
                    "Reserved filename");
        }
        return name;
    }
}
```

**Giới hạn và lưu ý của chính sách minh họa:**

- Không cho phép ký tự `/`, `\`, dấu hai chấm, CR/LF, ký tự control/format, emoji hoặc nhiều dấu câu. Điều đó giúp đơn giản hóa security policy, nhưng **cũng có thể từ chối tên hợp pháp bằng một số ngôn ngữ hoặc emoji**; không nên sao chép mù quáng vào sản phẩm quốc tế.
- Việc cho phép combining marks có thể cần kiểm tra thêm số lượng dấu liên tiếp để tránh rendering abuse.
- Danh sách reserved names là nhóm phổ biến, **không phải bộ kiểm tra hoàn chỉnh cho mọi Windows API/filesystem**.
- Hàm này dùng để tạo một **display name theo policy**, **không** khiến nó trở thành storage path an toàn hoặc chứng cứ file type.
- Trên production, dùng error type có mã máy rõ; ánh xạ lỗi caller thành `400`/`422` phù hợp thay vì rò rỉ Java stack trace.

### 8.2. Controller chỉ nhận dữ liệu, service tạo storage key

Ví dụ Spring Boot 3 / Spring MVC:

```java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

record FileInfo(String id, String displayName) {}

@RestController
@RequestMapping("/v1/files")
class FileUploadController {
    private final FileService service;

    FileUploadController(FileService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<FileInfo> upload(
            @RequestPart("file") MultipartFile file)
            throws IOException {

        String displayName = FileNamePolicy.validatedDisplayName(
                file.getOriginalFilename());

        // Service phải xác thực/kiểm tra quyền, quota, byte thực,
        // loại content, lưu tạm/commit và sinh ID của server.
        FileInfo saved = service.store(
                displayName, file.getInputStream());

        return ResponseEntity
                .created(URI.create("/v1/files/" + saved.id()))
                .body(saved);
    }
}
```

`FileService` là **thành phần giả định cần tự triển khai**, không phải class có sẵn của Spring. Hàm `store` **không được** dùng `displayName` để chọn đường dẫn ghi file; nó phải sinh ID/storage key server-side, giới hạn byte, xử lý dừng giữa chừng và dọn file tạm khi lỗi.

Trong ứng dụng thật, security filter/service cần xác thực principal và kiểm tra quyền đối với tenant; filename không đóng vai trò authorization. Nếu có phần metadata khác như `folderId`, cũng phải kiểm tra quyền với folder trước khi lưu.

### 8.3. Lưu tệp dưới ID, không dưới filename

Một thiết kế storage có thể:

```text
caller filename  : Báo cáo tháng 11.pdf
validated display: Báo cáo tháng 11.pdf
server object id : 4cf3d2d8-0c5d-4d67-9e4e-7b6a3ab8cb50
storage key      : objects/4cf3d2d8-0c5d-4d67-9e4e-7b6a3ab8cb50
content metadata : application/pdf, sizeBytes=...
```

`displayName` và `objectId` là hai trường riêng; metadata về media type cần dựa trên validation, không phải tên file. Nếu dùng filesystem, còn phải kiểm soát symlink, directory permissions, atomic move, quota và concurrency. Với object storage, bucket/key và IAM policies cũng phải do server quyết định.

### 8.4. Cấu hình multipart size không xử lý mọi rủi ro tên file

Một cấu hình Spring Boot minh họa:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 12MB
```

Nó giúp giới hạn size của multipart theo cơ chế container/framework, **không kiểm tra tên Unicode, path traversal, số part, nội dung archive, quyền tài nguyên hoặc file type**. Các chặng CDN/ingress còn có thể áp giới hạn riêng; tệp có thể bị từ chối trước khi controller chạy. Tên property và hành vi cụ thể phải được xác minh với đúng phiên bản Spring Boot và servlet container.

## 9. Spring Boot: sinh `Content-Disposition` an toàn khi download

Khi client GET bằng object ID, server nên trả tên tải xuống từ **display metadata đã kiểm tra**, không từ raw multipart header.

### 9.1. Dùng header builder

Ví dụ:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.core.io.Resource;

// "file" là metadata của resource đã được service kiểm tra quyền.
String displayName = file.validatedDisplayName();

ContentDisposition cd = ContentDisposition.attachment()
        .filename(displayName, StandardCharsets.UTF_8)
        .build();

ResponseEntity<Resource> response = ResponseEntity.ok()
        .header(HttpHeaders.CONTENT_DISPOSITION, cd.toString())
        .body(file.resource());
```

Đây là **mẫu trích đoạn** nằm trong một phương thức Java có biến `file` đã được service trả về, không phải class biên dịch độc lập. Cần bổ sung `Content-Type` đã xác minh, `Cache-Control`, độ dài/streaming và Range/ETag nếu API hỗ trợ.

**Quan trọng:** các phiên bản Spring có thể sinh `filename`/`filename*` theo chi tiết khác nhau. Nếu API phải tương thích client cũ bằng fallback ASCII và tên Unicode trong `filename*`, phải kiểm tra **header thực sự được tạo**, đối chiếu RFC 6266/8187 và test trên clients đích. Không dùng một giá trị builder từ upload `multipart/form-data` rồi mặc định có cùng quy tắc `filename*`.

### 9.2. Ví dụ response Unicode đầy đủ về metadata

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
Cache-Control: private, max-age=0
X-Content-Type-Options: nosniff

[byte PDF thực tế]
```

Phần trong ngoặc là chú thích, không phải byte file; ví dụ không công bố `Content-Length` vì đã lược body/framing. `attachment` gợi ý tải xuống, **không ép browser lưu đúng tên**; `private` cho phép private cache theo HTTP nhưng không phải `no-store`.

### 9.3. Không phản chiếu filename thô vào response

Nếu đầu vào chứa:

```text
foo.pdf"<CR><LF>Set-Cookie: session=attacker
```

thì server phải từ chối hoặc chuyển đổi theo policy **trước** khi tạo header. Không ghép chuỗi literal `Content-Disposition: attachment; filename="...raw..."`; cần builder chuẩn, giới hạn, escape và kiểm tra. **Không dùng việc header builder đã escape làm cớ để bỏ qua validation đầu vào.**

### 9.4. CORS khi JavaScript muốn đọc tên file

Với cross-origin `fetch`, `Content-Disposition` không phải response header được JavaScript tự đọc theo mặc định. Server có thể cần:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: Content-Disposition
Content-Disposition: attachment; filename="bao-cao.pdf"

```

Đây chỉ là response header minh họa. CORS cần cấu hình theo origin/credentials thực tế; **CORS không phải authorization**. API phải kiểm tra quyền truy cập file trước khi trả bytes.

Frontend cũng không nên tự đọc `filename` bằng `split("filename=")` vì có quoted strings, dấu `;` và `filename*`. Dùng parser hoặc metadata API đã công bố.

## 10. `curl`, `FormData` và thực hành tên tệp

Thực hành trên endpoint thử nghiệm do bạn kiểm soát, ví dụ `http://localhost:8080/v1/files`. Dùng file giả định có sẵn; không gửi dữ liệu nhạy cảm hay cố ý tấn công môi trường không được phép.

### 10.1. Upload với tên Unicode

```bash
curl --http1.1 -i -v \
  -F 'file=@./sample.pdf;filename=Báo-cáo.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

`--form/-F` tạo `multipart/form-data` và boundary phù hợp. `./sample.pdf` là tên file **trên máy client**; `filename=Báo-cáo.pdf` là tên công bố **trong part**. Cách biểu diễn non-ASCII trong header thực tế phụ thuộc terminal, locale, curl/libcurl và parser server; cần đo trên môi trường test.

### 10.2. Chứng minh filename do caller tự chọn

```bash
curl --http1.1 -i \
  -F 'file=@./report.pdf;filename=other-name.pdf;type=application/pdf' \
  'http://localhost:8080/v1/files'
```

Tệp thật trên máy client có thể tên `report.pdf`, còn part khai `other-name.pdf`. Vì vậy `getOriginalFilename()` trên backend không thể dùng để xác minh tên “thật trên đĩa” hay quyền sở hữu.

### 10.3. Thử filename chứa dấu chấm phẩy (chỉ ở server test)

```bash
curl --http1.1 -i \
  -F 'file=@./report.pdf;filename="quarter;final.pdf";type=application/pdf' \
  'http://localhost:8080/v1/files'
```

Kiểm tra backend có nhận đúng **một filename** với dấu `;` trong giá trị hay không, và chính sách validation có chấp nhận nó không. Không nên viết một parser mới chỉ dùng `String.split(";")` để sửa lỗi nếu hành vi framework khác mong đợi; cần xem quy tắc quoting của curl và multipart parser.

### 10.4. Thử những tên nguy hiểm mà không ghi tệp nguy hiểm

Thay vì gửi request tấn công thật tới Internet, viết **unit test cho `FileNamePolicy`**:

```java
// Minh họa những assertions cần kiểm tra (pseudocode).
assertAccepted("Báo cáo 2026.pdf");
assertRejected("../../config.yml");
assertRejected("..\\private.txt");
assertRejected("CON.txt");
assertRejected("file\nX-Fake: yes");
// Nếu extension policy cấm đuôi kép, hãy viết một test riêng cho
// "avatar.png.html" ở lớp kiểm tra loại tệp/extension.
```

`assertAccepted`/`assertRejected` là **helper giả định** của bài test, không phải hàm JUnit có sẵn. Với `avatar.png.html`, hàm validation tên ở mục 8.1 **không từ chối chỉ vì có extension kép**; nếu doanh nghiệp muốn cấm thì phải bổ sung **media type/extension policy** và test tương ứng. Không nhầm đoạn pseudocode với kết quả mặc định của code hiện có.

### 10.5. Browser `FormData`

```javascript
const fileInput = document.querySelector("#document");
const file = fileInput.files?.[0];
if (!file) throw new Error("Chưa chọn tệp");

const form = new FormData();
form.append("file", file, "Báo cáo tháng 11.pdf");

const response = await fetch("/v1/files", {
  method: "POST",
  body: form
});

if (!response.ok) {
  throw new Error("Upload failed: " + response.status);
}
```

Browser tạo multipart boundary và `Content-Type` tổng request. Khi dùng `FormData`, **không tự gắn `Content-Type: multipart/form-data` mà bỏ boundary**. UI có thể kiểm tra sớm tên/loại file để giúp người dùng, nhưng backend vẫn phải kiểm tra như với mọi client khác.

### 10.6. Download với tên do client chọn

```bash
curl --http1.1 -D - \
  --output ./downloaded-report.pdf \
  'http://localhost:8080/v1/files/f-42/download'
```

`-D -` hiển thị response headers; `--output` chọn **đường dẫn do client quản lý**, tránh tin filename trong response. Nếu server trả lỗi JSON `403` hoặc `404`, không coi file được lưu dưới đuôi `.pdf` là một PDF thành công; kiểm tra HTTP status.

## 11. File archive: tên bên trong ZIP cũng là dữ liệu không đáng tin

Khi server cho người dùng upload `report.zip` rồi giải nén, **các entry names bên trong archive** cũng có thể chứa:

```text
docs/report.txt
../../outside.txt
..\..\outside.txt
/absolute/path.txt
folder/symlink-to-outside
```

Đây là vấn đề **Zip Slip/path traversal khi giải nén**, khác với `filename` của multipart part bên ngoài. Kiểm tra tên ZIP upload **không có nghĩa tất cả entry paths đều an toàn**.

Một quy trình giải nén an toàn cần:

1. Không giải nén tùy tiện một archive không được phép theo chính sách.
2. Giới hạn **số entry**, kích thước sau giải nén, tỷ lệ nén, độ sâu thư mục và thời gian CPU.
3. Chuẩn hóa entry path theo hệ thống đích và kiểm tra nó vẫn nằm trong **root giải nén được chỉ định**.
4. Xử lý symlinks, hard links và các loại entry đặc biệt theo policy, không cho chúng thoát root.
5. Không ghi đè file ứng dụng hoặc tệp của tenant khác.
6. Dùng vùng tạm/quarantine và chỉ publish khi mọi entry hợp lệ.

Một cách làm thường dùng là `root.resolve(entryName).normalize()` rồi kiểm tra `startsWith(root)` **trên các Path đã được canonicalize thích hợp**, nhưng chỉ kiểm tra chuỗi/path lexical **không đủ** chống symlink race và một số filesystem behaviors. Cần chính sách xử lý symlink và quyền filesystem phù hợp.

**Tên download `report.zip` an toàn không làm những tên entry bên trong archive an toàn.**

## 12. HTTP status và lỗi nên mô tả đúng nguyên nhân

| Tình huống | Status thường phù hợp | Cách giải thích cho client |
|---|---|---|
| Thiếu file part bắt buộc | `400 Bad Request` hoặc `422` theo contract | Cần field `file`. |
| Filename vi phạm quy tắc đã công bố | `400` hoặc `422 Unprocessable Content` | Tên chứa ký tự cấm/quá dài, kèm mã lỗi ổn định. |
| Multipart boundary sai, part header không parse được | `400 Bad Request` | Request content không đúng cấu trúc. |
| `Content-Type` toàn request không được hỗ trợ | `415 Unsupported Media Type` | Endpoint chỉ hỗ trợ raw/multipart theo contract. |
| File vượt size limit | `413 Content Too Large` | Giảm file hoặc dùng upload session được hỗ trợ. |
| Request headers quá lớn ở gateway | `431 Request Header Fields Too Large` hoặc lỗi theo triển khai | Đừng mặc định đây là lỗi filename của part trong body. |
| Chưa xác thực | `401 Unauthorized` | Cần credentials phù hợp. |
| Không đủ quyền cho folder/tenant/file | `403 Forbidden` | Tên file không cấp quyền. |
| Tên hiển thị trùng khi API yêu cầu duy nhất | `409 Conflict` có thể phù hợp | Lấy lại trạng thái hoặc đổi tên theo contract. |
| Server tạo file thành công | `201 Created` | Có thể có `Location` và metadata trả về. |
| Server chấp nhận xử lý file bất đồng bộ | `202 Accepted` | Chưa có nghĩa scan/commit hoàn tất. |
| GET file thành công | `200 OK`, hoặc `206` nếu có byte range | Đọc `Content-Type` và `Content-Disposition` ở response. |

`400`, `422` và `409` không có mapping duy nhất cho mọi “tên xấu”: API phải công bố quy tắc, đảm bảo nhất quán giữa endpoints và không để lỗi Java raw lộ ra ngoài.

### 12.1. Problem Details cho lỗi filename

Ví dụ `application/problem+json` theo RFC 9457:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-filename",
  "title": "Invalid uploaded filename",
  "status": 422,
  "detail": "The filename contains unsupported characters.",
  "code": "INVALID_FILE_NAME"
}
```

Đây là **response logic minh họa** chưa hiển thị framing. `code` là extension do API đặt, không phải thành viên bắt buộc của RFC 9457. Không phản chiếu nguyên filename chứa CRLF hoặc dữ liệu nhạy cảm vào JSON lỗi, log hoặc HTML mà chưa escape/giới hạn.

### 12.2. Không nhận được response không có nghĩa tên lỗi

Nếu request bị reset, TLS lỗi hoặc hết timeout, client có thể **không nhận được HTTP status**. Tìm log ở client, CDN, proxy, web server và backend. Nếu proxy từ chối multipart trước khi controller được gọi, lỗi có thể đến từ quota/body/parser của proxy, không phải `FileNamePolicy`.

### 12.3. Retry và idempotency

Nếu POST upload kết nối đứt sau khi body đã gửi, backend có thể đã lưu file xong dù client chưa thấy `201`. **Không tự retry vô hạn** vì có nguy cơ tạo file trùng. Dùng idempotency key (nếu API hỗ trợ), URI do client chỉ định với PUT theo contract, hoặc endpoint kiểm tra trạng thái upload. Filename giống nhau **không phải** cơ chế idempotency.

## 13. Cache, redirect và bảo mật khi tải file

### 13.1. `Content-Disposition` không ngăn cache

Một response có `Content-Disposition: attachment` vẫn có thể được cache theo `Cache-Control`, ETag và các quy tắc HTTP. Với file cá nhân:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"
Cache-Control: no-store

```

`no-store` phù hợp khi muốn cache không lưu response; `private` có ngữ nghĩa khác và có thể cho phép private cache. Không coi `attachment` hoặc filename khó đoán là cách bảo vệ tài liệu nhạy cảm.

### 13.2. Response redirect tới object storage

API có thể trả `302 Found`/`307 Temporary Redirect` tới URL tải file có chữ ký ngắn hạn. Khi đó **response cuối** từ nơi gửi file cần có `Content-Type` và `Content-Disposition` hợp lệ; header filename trên response redirect không tự bảo đảm áp dụng cho response cuối.

Không tự chuyển bearer token/cookie sang origin khác nếu chưa kiểm tra chính sách và an toàn đích. Signed URL phải được bảo vệ khỏi rò rỉ qua log, lịch sử, referrer và thời gian tồn tại quá dài.

### 13.3. Tải từng phần không phụ thuộc filename

Client có thể dùng:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99

```

Server hỗ trợ range có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Disposition: attachment; filename="bao-cao.pdf"
Content-Range: bytes 0-99/1000
Content-Length: 100

[đúng 100 byte thực tế]
```

Đoạn trong ngoặc không phải 100 byte trên wire. `Content-Range` cho biết byte offsets; `Content-Disposition` chỉ gợi ý tên/cách xử lý. Không ghép byte từ hai phiên bản file khác nhau chỉ vì chúng có cùng tên: dùng validator như ETag/`If-Range` phù hợp với selected representation.

## 14. Ma trận chẩn đoán tên file trong hệ thống thật

| Triệu chứng | Điều cần kiểm tra trước | Điều không nên suy ra |
|---|---|---|
| Tên tiếng Việt thành ký tự lạ | Encoding multipart, terminal/client, parser, Unicode normalization | “HTTP không hỗ trợ Unicode.” |
| Download chỉ còn tên không dấu | `filename*`, fallback ASCII, support browser/curl | “File đã bị đổi tên trong storage.” |
| `filename` chứa `%20` nhưng UI không hiện dấu cách | Đã dùng `filename` thường hay extended `filename*`? | “Mọi client phải percent-decode `filename`.” |
| Server lưu file ngoài thư mục upload | Backend dùng caller filename làm path hoặc giải nén entry path sai | “Browser đã kiểm tra tên nên an toàn.” |
| Hai file nhìn giống nhau nhưng tạo hai mục | NFC/NFD, confusables, case-sensitivity, uniqueness policy | “Hash byte tên chắc chắn giống nhau.” |
| Windows không lưu được file `CON.txt` | Tên dành riêng của hệ điều hành | “File PDF bị hỏng.” |
| Tên có dấu chấm phẩy bị cắt | Parser tự split header sai quoted-string | “Boundary MIME bị sai.” |
| Spring nhận `getOriginalFilename()` rỗng | File input rỗng, client không khai filename, parser behavior | “Chắc chắn không có part file.” |
| Server trả 400 ngay khi multipart parse | Boundary/part headers, size và config parser | “Tên Unicode bị cấm.” |
| Backend không có log nhưng client nhận `413` | CDN/ingress/web server đã chặn trước | “Controller đã chạy và từ chối filename.” |
| Tên tải xuống khác tên đã upload | Download display name/fallback/server policy | “Object storage chứa sai byte.” |
| Tệp được lưu nhưng tên tải gây lỗi browser | Response header encode/quote, `filename*`, CRLF, client support | “Multipart upload chắc chắn lỗi.” |
| File `invoice.pdf.exe` được chấp nhận dù API chỉ cho PDF | Chính sách extension/verified content type chưa đúng | “Có `.pdf` trong tên là đủ.” |
| Ứng dụng nhận hai file cùng tên | Storage key/uniqueness logic, không phải parser tự lỗi | “Hai file phải ghi đè nhau.” |
| File ZIP làm xuất hiện tệp ngoài thư mục | Archive entry path/symlink, decompression policy | “Tên ZIP tổng thể đã sạch nên mọi entry đều sạch.” |

### 14.1. Cách debug có thứ tự

1. **Xác định chiều truyền:** filename đang đến từ upload multipart hay từ response download?
2. Nếu upload, xem **request Content-Type và boundary**, part `name`, `filename` và part media type.
3. Xem giá trị đã qua **multipart parser** chứ không cố tái tạo bằng cách đoán từ raw logs.
4. Xác định **normalization/encoding** tại mỗi tầng và có decode lặp không.
5. Đối chiếu **filename policy** và object storage key; chúng phải độc lập.
6. Kiểm tra **verified content type**, size, quota, authentication và object-level authorization.
7. Nếu download, kiểm tra `Content-Disposition`/`filename*`, `Content-Type`, CORS expose, browser/curl version.
8. Phân biệt status do **proxy, container, parser hay service** tạo; nếu không có status, điều tra transport.
9. Log cần escape/redact, không chứa token, raw path nhạy cảm hoặc payload.

## 15. Bài tập tình huống có đáp án

### Bài 1 — Filename là khóa lưu trữ?

Hai người dùng cùng upload `report.pdf`. Server đặt file vào `/uploads/report.pdf` dựa trên tên gốc. Điều gì sai?

**Đáp án:** Có thể ghi đè, truy cập chéo tenant và phát sinh path traversal. Phải tạo **storage key do server kiểm soát**, kiểm tra quyền theo object, lưu filename như metadata đã kiểm tra.

### Bài 2 — UTF-8 và số ký tự

Chữ `á` ở dạng NFC UTF-8 có thể chiếm bao nhiêu byte? Khi percent-encode byte đó thành `%C3%A1`, chuỗi biểu diễn có bao nhiêu ký tự ASCII?

**Đáp án:** Chữ `á` dạng NFC thường là **2 byte UTF-8 `C3 A1`**; `%C3%A1` gồm **6 ký tự ASCII**. Không lấy số ký tự hiển thị thay cho byte length.

### Bài 3 — NFC và NFD

Hai tên nhìn như `café.txt` nhưng một tên dùng `é`, tên kia dùng `e` + combining acute. Có thể có byte khác nhau không?

**Đáp án:** Có. Unicode cho phép các chuỗi canonical equivalent khác representation. Normalization NFC có thể làm chúng về cùng dạng để so sánh/hiển thị, nhưng phải có chính sách rõ, không dùng tên làm primary key.

### Bài 4 — `name` và `filename`

Part `Content-Disposition: form-data; name="avatar"; filename="user.png"`. Spring `@RequestPart("avatar")` đọc theo trường nào?

**Đáp án:** Theo `name="avatar"`. `filename="user.png"` chỉ là tên file do caller khai.

### Bài 5 — Upload `filename*`

Một SDK gửi `filename*=UTF-8''...` và tuyên bố đó là cách bắt buộc chuẩn cho mọi multipart file part. Đúng không?

**Đáp án:** Không. RFC 7578 nói **không dùng `filename*` theo cơ chế RFC 5987** trong `multipart/form-data`. Tên upload Unicode cần xử lý theo quy tắc/thực tế tương thích của parser, không áp mù quáng header download vào upload.

### Bài 6 — Response `filename*`

Response có `Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf`. Client hỗ trợ RFC 6266 nên ưu tiên tên nào?

**Đáp án:** **`báo-cáo.pdf`** từ `filename*`; `bao-cao.pdf` là fallback ASCII. Client vẫn phải xử lý đường dẫn lưu an toàn.

### Bài 7 — Dấu chấm phẩy trong filename

Part khai `filename="Q1;final.pdf"`. Có thể parse bằng cách `split(";")` không?

**Đáp án:** Không. Dấu chấm phẩy nằm trong quoted-string là một phần giá trị; phải dùng parser hiểu quoting/escape.

### Bài 8 — Tên chứa `../`

Client upload `filename="../../config.yml"`. Cách xử lý an toàn nhất là gì?

**Đáp án:** Từ chối theo policy hoặc tạo display name được kiểm soát, **không dùng chuỗi này để tạo storage path**; sinh key phía server và giới hạn phạm vi ghi.

### Bài 9 — Double decoding

Một hệ thống tự decode `%252e%252e%252f` hai lần trước khi nối tên thành đường dẫn. Có rủi ro gì?

**Đáp án:** Sau nhiều lần decode có thể xuất hiện `../`, dẫn đến path traversal. Phải xác định decoding tại một tầng có kiểm soát và tách filename khỏi storage key.

### Bài 10 — Tên `CON.txt`

Một API chạy trên Windows gặp lỗi khi lưu tệp tên `CON.txt`. Vì sao kiểm tra extension `.txt` không đủ?

**Đáp án:** `CON` thuộc tên thiết bị dành riêng trong những bối cảnh Windows, kể cả khi có extension. Nên áp chính sách tên hiển thị và không dùng filename để định vị tệp vật lý.

### Bài 11 — Unicode bidi controls

Một filename có control characters điều khiển hướng chữ viết khiến phần mở rộng hiển thị gây hiểu lầm. Có nên tin phần đuôi nhìn thấy trên UI để quyết định định dạng?

**Đáp án:** Không. Phải kiểm tra các code points không mong muốn, xử lý tên theo policy và xác minh media type từ byte/format thực, không từ đuôi hiển thị.

### Bài 12 — MIME header và file bytes

Part khai `Content-Type: image/png` và `filename="photo.png"` nhưng byte là HTML. Có được phục vụ lại file như PNG mà không kiểm tra?

**Đáp án:** Không. Cả media type và filename đều là lời khai của caller. Backend cần validation nội dung và chính sách phục vụ file không đáng tin, kể cả `attachment`/`nosniff` khi phù hợp.

### Bài 13 — CORS và tên download

Response cross-origin có `Content-Disposition` nhưng JavaScript `fetch` đọc ra `null`. Có thể do đâu?

**Đáp án:** Response không expose header qua CORS; cần xem `Access-Control-Expose-Headers: Content-Disposition` cùng cấu hình origin/credentials. Expose không thay authentication.

### Bài 14 — Filename rỗng khác part vắng mặt

Client A không gửi part `file`, client B gửi một part với `filename=""` và 0 byte. Có giống nhau không?

**Đáp án:** Không. A **thiếu part**; B **có part nhưng tên/content rỗng**. Contract và parser phải phân biệt, kiểm tra điều kiện bắt buộc/cho phép tệp rỗng.

### Bài 15 — Filename có CRLF

Một tên tệp chứa CRLF được nối trực tiếp vào `Content-Disposition` response. Nguy cơ?

**Đáp án:** Header có thể bị phá cú pháp, gây header injection/response splitting ở stack dễ tổn thương. Cần kiểm tra input, loại control chars và dùng builder quote/encode đúng.

### Bài 16 — File ZIP có entry `../../x`

Tên upload của archive là `safe.zip`, nhưng bên trong có entry `../../outside.txt`. Việc `safe.zip` đã qua filename validation có đủ không?

**Đáp án:** Không. Phải kiểm tra **từng archive entry path**, giới hạn giải nén, chống symlink/path traversal và giữ vùng lưu trữ tạm an toàn.

### Bài 17 — Hai tên tương tự do case

Ứng dụng nhận `Report.pdf` và `report.pdf`, chạy trên nhiều hệ điều hành. Có thể lưu hai tệp bằng đúng filename như khóa không?

**Đáp án:** Không nên. Filesystems khác nhau về case-sensitivity và normalization. Dùng object ID riêng, còn chính sách uniqueness theo display name cần được định nghĩa tường minh.

### Bài 18 — `422` hay `413`?

Một filename có ký tự cấm nhưng body chỉ 1 KiB; một request khác có tên hợp lệ nhưng file vượt 10 MiB. Hai lỗi giống nhau không?

**Đáp án:** Không. Tên vi phạm contract có thể dùng **`400`/`422`**, còn request content quá lớn thường liên quan **`413 Content Too Large`**. Phải phân biệt phần nào của request không hợp lệ.

### Bài 19 — `getOriginalFilename()` có phải sự thật trên máy khách?

Client dùng `curl -F 'file=@./source.pdf;filename=public.pdf'`. `getOriginalFilename()` trên server có thể trả gì?

**Đáp án:** Thường là `public.pdf`, vì đó là tên **được khai trong multipart part**. Server không biết chắc đường dẫn/tên thật trên máy client và không nên coi đây là chứng cứ danh tính.

### Bài 20 — Retry POST khi mất kết nối

Client upload `report.pdf`, mất kết nối trước `201` rồi POST lại cùng tên. Có bảo đảm không tạo trùng không?

**Đáp án:** Không. Filename giống nhau không phải idempotency key. Cần cơ chế idempotency, kiểm tra trạng thái upload hoặc URI xác định/PUT theo hợp đồng trước khi retry.

## 16. Checklist kiểm tra tên tệp xuyên suốt HTTP

| Câu hỏi | Kết quả mong muốn |
|---|---|
| Đã phân biệt original filename, display name, storage key và download filename? | Có bốn vai trò rõ ràng, không dùng caller filename làm path/identity. |
| Upload dùng đúng `multipart/form-data`? | Có boundary khớp body, part `name` theo contract, file bytes đúng. |
| Đã hiểu Unicode/encoding do parser áp dụng? | Không decode lặp hay mặc định `filename*` trong upload. |
| Có chính sách Unicode normalization? | Có NFC hoặc lựa chọn được tài liệu hóa, xét case/confusables. |
| Tên có giới hạn rõ theo byte và code point? | Có, theo nhu cầu UI và hạ tầng. |
| Đã từ chối control/format characters nguy hiểm? | Có policy cho CRLF, NUL, bidi/zero-width và ký tự không cho phép. |
| Có phòng vệ traversal và tên dành riêng? | Không dùng path caller, xét Windows/Unix, symlink/absolute path. |
| Trùng tên được xử lý ra sao? | Có object ID riêng và quy tắc uniqueness theo tenant. |
| File content đã được xác minh? | Có size limit, media type từ byte/format, scan khi cần. |
| Storage an toàn với tệp dở? | Có vùng tạm, commit, cleanup, quota và quyền. |
| Có kiểm tra archive entry names? | Có chống Zip Slip, bomb, symlink và path escape. |
| Download header có được tạo bằng builder phù hợp? | Không raw string concatenation, đúng `attachment`/`inline` và quoting. |
| Tên Unicode download có fallback thích hợp? | Có `filename*` response theo RFC 6266/8187 khi cần, test client thật. |
| Response có đúng `Content-Type`/cache policy? | Có, không dựa vào extension hay disposition để thay auth/cache. |
| CORS expose header khi frontend cần? | Có, nhưng quyền file vẫn kiểm tra độc lập. |
| Có phân biệt lỗi filename với 413/415/parser/transport? | Có status và mã lỗi đúng nguyên nhân, log đa hop. |
| Có test ranh giới byte/nhiều part/trùng tên? | Có unit/integration tests và test trên browser/curl/OS cần hỗ trợ. |
| Có log an toàn? | Không log raw tên/headers độc hại, token, path hoặc dữ liệu nhạy cảm. |
| Có chính sách retry/idempotency? | Không dựa vào filename để chống upload trùng. |

## Ghi nhớ

**Tên tệp quốc tế có thể dùng Unicode nhưng không có nghĩa phải được tin khi nhận qua HTTP.** Tên trong `Content-Disposition: form-data; name="file"; filename="..."` của **multipart upload** là **lời khai của caller**. Tên trong `Content-Disposition: attachment; filename="..."; filename*=UTF-8''...` của **download response** là **gợi ý từ server cho client**; hai ngữ cảnh có quy tắc Unicode khác nhau (RFC 7578 so với RFC 6266/RFC 8187).

Một hệ thống an toàn phải **phân tách caller filename, display name đã kiểm tra, storage key server tạo và download filename**, áp normalization/length/character policy có chủ đích, kiểm tra byte file và quyền truy cập, chống path traversal/CRLF/encoding bất nhất, cũng như kiểm tra tên entry trong archive khi giải nén. Browser, proxy và multipart parser là các lớp hữu ích, nhưng **backend và storage phải bảo vệ ranh giới dữ liệu không đáng tin**.

**Tài liệu chuẩn tham khảo:** RFC 7578 (*Returning Values from Forms: multipart/form-data*); RFC 6266 (*Use of the Content-Disposition Header Field in HTTP*); RFC 8187 (*Indicating Character Encoding and Language for HTTP Header Field Parameters*); RFC 9110 (*HTTP Semantics*: content, status và request/response fields); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9457 (*Problem Details for HTTP APIs*); Unicode Standard Annex #15 (*Unicode Normalization Forms*). Với Spring Boot, browser `FormData`/Fetch, `curl`, filesystem và object storage, phải đối chiếu hành vi của **đúng phiên bản triển khai**.
