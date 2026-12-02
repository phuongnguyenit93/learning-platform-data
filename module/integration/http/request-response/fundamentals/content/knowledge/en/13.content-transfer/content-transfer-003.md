# Transfer-Encoding: chunked trong HTTP/1.1

## 1. Bài toán: chưa biết tổng độ dài body thì làm sao kết thúc một HTTP message?

Giả sử server đang tạo báo cáo CSV từ hàng nghìn bản ghi. Ngay khi có dòng đầu tiên, server muốn gửi cho client thay vì chờ tạo xong toàn bộ tệp. Nhưng HTTP client cần biết **body của response kết thúc tại đâu**, để không nhầm byte của response sau với nội dung hiện tại.

Nếu server đã biết chính xác số byte content, nó có thể dùng `Content-Length` trong HTTP/1.1. Khi chưa biết tổng độ dài và vẫn muốn giữ kết nối có thể tái sử dụng, một lựa chọn quan trọng là:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

5
hello
6
 world
0

```

Body mà ứng dụng nhận được sau khi **giải mã chunked** là `hello world`, không phải chuỗi chứa `5`, `6` và `0`. Những con số này là **framing metadata**: chúng cho bên nhận biết kích thước từng phần và lúc nào thông điệp kết thúc.

> **Định nghĩa trọng tâm:** `Transfer-Encoding: chunked` là một **transfer coding của HTTP/1.1**, trong đó content được truyền thành chuỗi các chunk có kích thước khai báo riêng; **zero-sized last chunk** cùng phần kết thúc trailer đánh dấu điểm hết thông điệp. Nó không phải kiểu dữ liệu JSON, không phải nén gzip và không phải cơ chế chia TCP packet.

Bài thuộc chương **Truyền nội dung** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, nhằm giúp người học hiểu hành trình HTTP request–response qua URL, method, status, header, body, phiên bản giao thức và kết nối; từ đó phân tích được cache, redirect, content negotiation và lỗi truyền tải một cách đúng ngữ nghĩa.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích lý do HTTP/1.1 cần message framing trên kết nối TCP giữ lâu.
2. Đọc đúng **chunk size hệ 16**, byte data, dấu CRLF, **last chunk** và **trailers**.
3. Tính được số byte content và số byte phát trên dây khi dùng chunked.
4. Phân biệt `Transfer-Encoding` với `Content-Encoding`, `Content-Type` và `Content-Length`.
5. Nhận diện framing sai, message bị cắt cụt, request smuggling và lỗi ở proxy.
6. Biết khi nào không được dùng chunked, nhất là với HTTP/2 và HTTP/3.
7. Quan sát HTTP/1.1 streaming bằng Java và `curl` mà không phải tự viết parser trong production.

Các ví dụ dùng domain `api.shop.example` và dữ liệu giả định; phần thực hành server nội bộ sẽ dùng `127.0.0.1` để có thể thử trên máy của mình.

## 2. Từ luồng TCP đến một thông điệp HTTP có ranh giới rõ ràng

TCP cung cấp **luồng byte có thứ tự**. Nó không bảo đảm một lần ghi ở bên gửi tương ứng một lần đọc ở bên nhận, cũng không đánh dấu “đây là hết một HTTP response”.

```mermaid
flowchart TD
    A["Ứng dụng tạo body dần dần"] --> B["HTTP/1.1 sender đóng khung content"]
    B --> C["TCP byte stream: có thể bị chia/gộp ở mọi lần đọc"]
    C --> D["HTTP/1.1 receiver đọc chunk sizes và data"]
    D --> E{"Đã gặp last chunk và kết thúc trailer?"}
    E -- "Chưa" --> D
    E -- "Rồi" --> F["Body hoàn tất, có thể xử lý byte tiếp theo"]
```

Trong HTTP/1.1, một TCP connection có thể được **tái sử dụng** cho nhiều lượt request–response. Nếu phía nhận chỉ dựa vào việc đóng socket, server sẽ phải kết thúc connection sau mỗi response không có độ dài rõ ràng. Chunked giải quyết bài toán **kết thúc body mà không cần đóng connection**.

Ba lựa chọn framing thường thấy trong HTTP/1.1:

| Trường hợp | Bên nhận biết body kết thúc nhờ đâu? | Hệ quả |
|---|---|---|
| Có `Content-Length: N` hợp lệ và áp dụng | Đọc đúng **N byte** | Cần biết số byte trước khi gửi headers |
| Có `Transfer-Encoding: chunked` hợp lệ | Đọc đến **last chunk 0**, trailer section và dòng trống cuối | Có thể tạo content dần mà không biết tổng trước |
| Một số response close-delimited | Server **đóng connection** | Khó phân biệt kết thúc đúng với kết nối bị ngắt khi content chưa đủ |

**Đừng nhầm:** chunked không phải “giao thức gửi nhiều HTTP response trong một response”. Nó là cách truyền **một message body** thành nhiều phần có độ dài rõ ràng.

## 3. Cấu trúc chính xác của chunked message body

Một chunk thông thường gồm:

```text
chunk-size [;chunk-extension...] CRLF
chunk-data                 CRLF
```

Trong đó:

- **`chunk-size`** là số nguyên **hệ thập lục phân (hexadecimal)**, cho biết số byte của `chunk-data` ngay sau dòng kích thước.
- **`CRLF`** là hai byte `\r\n`: carriage return và line feed.
- **`chunk-data`** là đúng số octet đã khai báo; nó có thể chứa ký tự xuống dòng, byte nhị phân hoặc các byte trông giống HTTP header.
- Sau `chunk-data` phải có **CRLF** xác nhận phần data của chunk đã kết thúc.

Sau các chunk thông thường có **last chunk** kích thước 0 và **trailer section** có thể rỗng:

```text
chunk-size CRLF
chunk-data CRLF
chunk-size CRLF
chunk-data CRLF
...
0 CRLF
[trailer-field CRLF] ...
CRLF
```

**Đoạn `0 CRLF ... CRLF` không phải dữ liệu ứng dụng.** Nó là tín hiệu kết thúc framing.

### Các bước bộ nhận phải làm

1. Parse request/status line và headers đến dòng trống.
2. Nếu theo quy tắc framing phải dùng chunked, đọc **dòng chunk-size**.
3. Chuyển số hex thành một số byte `N` không âm hợp lệ.
4. Nếu `N > 0`, đọc **chính xác N byte data**, rồi kiểm tra CRLF; lặp lại.
5. Nếu `N = 0`, đọc **trailer fields nếu có** đến dòng trống kết thúc.
6. Đánh dấu message body hoàn chỉnh; byte sau đó không còn thuộc body vừa đọc.

Đây là **mô hình học thuật**, không phải parser production; parser thực cần giới hạn kích thước, chống tràn số, kiểm tra field grammar và quy tắc HTTP/1.1 đầy đủ.

## 4. Giải mã từng byte trong ví dụ `hello world`

Xem lại response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

5
hello
6
 world
0

```

Trong biểu diễn trên, mỗi lần xuống dòng của **cú pháp HTTP/1.1** được hiểu là **CRLF**, không phải chỉ LF như cách văn bản Markdown có thể được hiển thị. Body truyền thực tế có thể ký hiệu rõ:

```text
5\r\nhello\r\n6\r\n world\r\n0\r\n\r\n
```

Đếm byte cho **riêng phần transfer-coded body**, không tính status line hoặc headers:

| Phần | Độ dài |
|---|---:|
| `5\r\n` (1 ký số hex + CRLF) | 3 byte |
| `hello` | 5 byte |
| `\r\n` kết thúc chunk thứ nhất | 2 byte |
| `6\r\n` | 3 byte |
| ` world` (bao gồm dấu cách đầu) | 6 byte |
| `\r\n` kết thúc chunk thứ hai | 2 byte |
| `0\r\n\r\n` (last chunk, trailer rỗng) | 5 byte |
| **Tổng byte transfer-coded body** | **26 byte** |
| **Tổng content sau dechunking** | **11 byte** |

Con số **26** và **11** không mâu thuẫn: **15 byte chênh lệch** là metadata framing, gồm chunk-size lines và CRLF. `Content-Length` không dùng để khai báo 26 byte ở response chunked này.

**Điểm cần phân biệt:** ứng dụng muốn đọc `hello world`; HTTP parser phải đọc thêm các byte metadata để tái dựng chính xác 11 byte content.

## 5. Chunk size là số hexadecimal, không phải decimal

Một chunk-size có thể là `A` hoặc `10`:

| Chunk-size trên dây | Giá trị hệ 10 | Số byte data phải đọc |
|---|---:|---:|
| `0` | 0 | Last chunk: bắt đầu phần kết thúc |
| `1` | 1 | 1 byte |
| `9` | 9 | 9 byte |
| `A` | 10 | 10 byte |
| `F` | 15 | 15 byte |
| `10` | 16 | 16 byte |
| `1F` | 31 | 31 byte |
| `100` | 256 | 256 byte |

Ví dụ đúng với 16 byte ASCII:

```text
10\r\n
0123456789ABCDEF\r\n
0\r\n
\r\n
```

Khi ghép lại thành byte stream, body là `0123456789ABCDEF`, gồm 16 byte. Dòng `10` nghĩa là **16 decimal**, không phải 10.

### Có bắt buộc mỗi chunk khớp một dòng của dữ liệu không?

Không. Một chunk có thể chứa nửa dòng CSV, nhiều bản ghi JSON Lines, một phần ảnh hoặc bất kỳ chuỗi byte nào. Chunk boundary thuộc **tầng truyền tải HTTP/1.1**, không tự tạo ranh giới bản ghi ứng dụng.

Với UTF-8, chunk có thể **cắt ngay giữa các byte của một ký tự**. Bên nhận phải gỡ chunked rồi dùng decoder có khả năng xử lý luồng UTF-8; không được parse mỗi chunk riêng như một chuỗi Unicode hoàn chỉnh.

Ví dụ `Sổ` mã UTF-8 có 4 byte: `53 E1 BB 95`. Chúng có thể được chia thành một chunk 2 byte rồi một chunk 2 byte mà nội dung cuối vẫn hợp lệ khi ghép lại. Giải mã riêng chunk đầu có thể tạo ký tự thay thế vì dãy UTF-8 bị chia giữa chừng.

## 6. Chunked không phải là nén dữ liệu

Ba khái niệm cần tách biệt:

| Tầng | HTTP field hoặc khái niệm | Công dụng |
|---|---|---|
| **Media type** | `Content-Type: application/json` | Nói content được biểu diễn theo định dạng JSON |
| **Content coding** | `Content-Encoding: gzip` | Nén/biến đổi representation content |
| **Transfer coding** | `Transfer-Encoding: chunked` | Đóng khung content trên HTTP/1.1 khi truyền |

Một response có thể kết hợp nén gzip và chunked:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

[chunked framing bao quanh các byte gzip đã nén]
```

**Dòng trong ngoặc vuông chỉ là chú thích**, không phải chunked body hợp lệ trên dây. Trong message thật sẽ có chunk-size, chunk-data và last chunk theo cú pháp.

Quy trình bên nhận:

```mermaid
flowchart LR
    W["Byte trên kết nối HTTP/1.1"] --> A["HTTP parser: dechunk"]
    A --> B["Content bytes đã áp dụng gzip"]
    B --> C["Giải nén theo Content-Encoding"]
    C --> D["Byte JSON"]
    D --> E["Giải mã ký tự và parse JSON theo schema"]
```

Nếu đảo sai thứ tự, application có thể đưa byte nén hoặc chunk-size lines cho JSON parser và nhận lỗi.

### Trường hợp Transfer-Encoding có nhiều transfer coding

Trong HTTP/1.1, một trường hợp hợp lệ về mặt ngữ nghĩa là `Transfer-Encoding: gzip, chunked` nếu các coding tương ứng được hỗ trợ: content được xử lý theo chuỗi transfer coding, **chunked phải là transfer coding cuối cùng trong message body có dùng chunked**. Bên nhận gỡ theo thứ tự ngược: dechunk trước, sau đó giải mã transfer coding `gzip`.

Đây là **transfer coding gzip**, không đồng nhất với `Content-Encoding: gzip`; hai cơ chế có ngữ nghĩa metadata khác nhau. Trong API thực tế, nén thường được thể hiện bằng `Content-Encoding`, còn chunked đảm nhiệm framing.

## 7. `Content-Length` và `Transfer-Encoding: chunked` không được cùng khai báo

Đoạn sau là ví dụ **không hợp lệ** nếu sender tự tạo:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Length: 27
Transfer-Encoding: chunked

[body]
```

Sender HTTP/1.1 **MUST NOT** gửi đồng thời `Content-Length` và `Transfer-Encoding` trong một message. Lý do là hai cơ chế có thể khiến các thành phần xử lý framing **khác nhau**, nhất là khi proxy và origin có parser hoặc chính sách không đồng nhất.

Khi receiver gặp cả hai, quy tắc framing HTTP/1.1 đặt `Transfer-Encoding` ở mức ưu tiên so với `Content-Length`, nhưng một request như vậy **có thể là dấu hiệu tấn công** và server có thể từ chối. Nếu một intermediary vẫn chuyển tiếp message, nó phải loại bỏ `Content-Length` nhận được và bảo đảm framing đầu ra hợp lệ.

| Request/response có gì? | Cách xử lý đúng về mặt thiết kế |
|---|---|
| `Content-Length: N` hợp lệ, không có TE | Đọc N byte khi quy tắc này áp dụng |
| `Transfer-Encoding: chunked`, không có CL | Giải mã các chunk tới last chunk hợp lệ |
| Cả CL và TE | Sender sai; receiver/proxy phải xử lý an toàn, không để parser ở các hop hiểu lệch |
| Nhiều CL mâu thuẫn | Framing không hợp lệ; không đoán một giá trị |
| Chunked kết thúc nhưng còn byte dư | Byte dư **không thuộc body vừa hoàn tất**; phải áp dụng quy tắc kết nối/message tiếp theo |

**Không được dùng một HTTP library bình thường để cố “ép” cùng lúc hai header framing.** Để thư viện quyết định dùng CL hay chunked theo byte publisher và phiên bản HTTP.

## 8. Last chunk: tại sao phải có `0\r\n\r\n`?

Chunked không kết thúc khi “server đã tạm dừng viết” hoặc khi “bên nhận không thấy thêm byte trong 1 giây”. Nó kết thúc khi parser nhận được **last chunk** cùng trailer section kết thúc.

Với trailer rỗng:

```text
0\r\n\r\n
```

Đây là 5 byte ASCII:

1. `0`: chunk-size bằng 0.
2. `\r\n`: kết thúc dòng last-chunk.
3. `\r\n`: kết thúc trailer section rỗng.

Ngay sau chuỗi này, message body đã hoàn tất. Trên một HTTP/1.1 connection đủ điều kiện tái sử dụng, các byte tiếp theo có thể thuộc message kế tiếp thay vì body hiện tại.

### Nếu bị cắt trước last chunk?

Giả sử sender phát:

```text
5\r\nhello\r\n
```

rồi kết nối bị ngắt. Client đã có 5 byte data, nhưng **chưa có last chunk**. Nó phải coi chunked message **chưa hoàn chỉnh**, không được coi việc đóng kết nối là điểm kết thúc thành công của chunked.

Điều này khác **close-delimited response**: ở kiểu framing bằng đóng kết nối, EOF chính là tín hiệu kết thúc, khiến việc phân biệt hoàn tất với ngắt mạng bất thường khó hơn.

## 9. Trailer fields: thông tin xuất hiện sau content

Chunked cho phép sender thêm một **trailer section** sau last chunk. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Example-Checksum

5
hello
0
Example-Checksum: abc123

```

Trong ví dụ:

- Content ứng dụng là `hello`.
- `0` báo hết các chunk data.
- `Example-Checksum: abc123` là **field mở rộng để minh họa**, không phải checksum tiêu chuẩn mà HTTP client nào cũng xác minh.
- Dòng trống cuối kết thúc trailer section và body theo chunked.
- `Trailer: Example-Checksum` trong header là lời khai báo/trình bày rằng trailer field có thể được gửi, không làm trailer trở thành body JSON.

Một trailer có thể mang metadata chỉ biết sau khi tạo xong content. Tuy nhiên, **không được đặt field định hướng framing/routing hoặc content control thiết yếu vào trailer** theo cách khiến bên nhận phải thay đổi cách diễn giải message đã nhận, ví dụ tự gửi `Content-Length` hay `Transfer-Encoding` ở trailer.

### Khả năng hỗ trợ trailers khác nhau

Một số proxy/client có thể bỏ qua hoặc không chuyển tiếp mọi trailer extension. Trong request HTTP/1.1, header `TE: trailers` cho biết client sẵn sàng nhận trailer fields, theo các quy tắc tương ứng; `TE` **khác** `Transfer-Encoding`.

Nếu dữ liệu là điều kiện bắt buộc để hoàn tất nghiệp vụ — ví dụ mã đơn hàng hoặc trạng thái thanh toán — không nên phụ thuộc vào một trailer custom khi chưa kiểm soát/kiểm chứng tất cả các hop.

### Tại sao không xem trailer như JSON record cuối?

Trailer nằm ở **HTTP metadata**, không phải một phần của representation content. Một JSON parser thông thường phải nhận được JSON body **sau khi HTTP client đã xử lý transfer coding**; không nên đưa trailer lines vào chuỗi JSON.

## 10. Chunk extensions và những giới hạn của parser

Một chunk-size line có thể có **chunk extensions**:

```text
5;source=demo\r\n
hello\r\n
0\r\n
\r\n
```

Kích thước data vẫn là **5 byte**. `;source=demo` là phần extension, không làm tăng độ dài `hello`. Chunk extensions hiếm khi cần trong các ứng dụng thông thường; bên nhận phải parse đúng cú pháp và thường bỏ qua extension không hiểu theo chính sách giao thức.

**Giới hạn bảo vệ tài nguyên:** một parser production cần giới hạn độ dài dòng chunk-size, tổng chiều dài extension, kích thước trailer và tổng số byte content, vì một client có thể gửi vô số chunk rất nhỏ hoặc header/trailer quá lớn để tiêu tốn CPU/bộ nhớ.

Các dạng không nên chấp nhận:

| Input | Vì sao sai |
|---|---|
| Kích thước `G` | `G` không phải chữ số hexadecimal |
| Kích thước âm như `-1` | Chunk-size không phải số âm |
| Giá trị quá lớn vượt số nguyên parser hỗ trợ | Nguy cơ overflow hoặc cấp phát tài nguyên bất hợp lý |
| Chunk-size 5 nhưng data chỉ có 3 byte rồi EOF | Chunk chưa đủ |
| Không có CRLF sau chunk-data | Không đúng cú pháp chunk |
| Không có last chunk 0/trailer end | Chunked message chưa hoàn chỉnh |

Không “cứu” framing bằng cách đọc đến ký tự `}`, newline của CSV hoặc dấu phân tách của multipart. Những dấu đó thuộc **định dạng ứng dụng**, không thay thế ranh giới HTTP.

## 11. HTTP/1.1 request có thể dùng chunked không?

**Có.** Chunked không chỉ dành cho response. Một client có thể gửi request body chưa biết độ dài khi bắt đầu upload hoặc stream. Ví dụ:

```http
POST /v1/events HTTP/1.1
Host: api.shop.example
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
6
 world
0

```

Server phải áp dụng HTTP parser để gỡ chunked và đưa content `hello world` cho endpoint. Endpoint có thể vẫn từ chối media type hoặc schema theo hợp đồng; framing đúng **không bảo đảm** nghiệp vụ chấp nhận payload.

### Khi nào request không có body?

Với HTTP/1.1, nếu request không thuộc trường hợp đặc biệt và **không có `Transfer-Encoding` hoặc `Content-Length`**, body length là **0 byte**. Server không được mặc định đọc tới khi client đóng connection, vì connection có thể được giữ lâu để phục vụ request khác.

### Có phải mọi server đều hỗ trợ upload chunked?

HTTP/1.1 có quy tắc chunked, nhưng một endpoint, reverse proxy hoặc hạ tầng ứng dụng vẫn có thể đặt giới hạn, buffering hoặc chính sách không chấp nhận upload streaming trong một số tình huống. Không được suy ra “API chắc chắn nhận chunked” chỉ vì server nói HTTP/1.1. Kiểm tra năng lực và hợp đồng endpoint, nhất là khi upload dung lượng lớn.

## 12. Response đặc biệt không có body: đừng chờ last chunk

Không phải response nào cũng có content. **Ngữ nghĩa status/method có thể quyết định không có message body**, trước khi xét các trường header framing thông thường.

| Trường hợp | Cách kết thúc response content |
|---|---|
| Response cho `HEAD` | **Không có content body**, kết thúc ở header section |
| Status `1xx Informational` | **Không có content body**, có thể có response cuối tiếp theo |
| Status `204 No Content` | **Không có content body** |
| Status `304 Not Modified` | **Không có content body**, xác thực representation trong cache |
| `2xx` response cho `CONNECT` truyền thống trong HTTP/1.1 | Sau headers là **tunnel**, không phải HTTP response body |

Ví dụ `304`:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v8"
Cache-Control: private, max-age=30

```

Client không cần — và không được — ngồi đợi last chunk `0` của một body không tồn tại. Quy tắc HTTP cho phép một số thông tin mô tả transfer coding trên response `HEAD` hoặc `304` trong điều kiện thích hợp, nhưng **không vì có metadata đó mà tạo content body**.

Sender không được phát `Transfer-Encoding` trong response `1xx`, `204` hoặc response `2xx` thành công cho `CONNECT`. Với `HEAD`/`304`, những field cho biết điều **sẽ áp dụng** cho GET tương ứng nếu được phép, không tạo một chunk stream mới.

## 13. Chuỗi transfer coding và thứ tự ưu tiên body framing

Để đọc HTTP/1.1 đúng, bên nhận không chỉ kiểm tra “có chunked không”. Nó phải phân loại message và áp dụng thứ tự ưu tiên:

```mermaid
flowchart TD
    A["Đã parse request/status line và headers"] --> B{"Response không có body theo quy tắc?"}
    B -- "HEAD / 1xx / 204 / 304" --> X["Kết thúc tại header section"]
    B -- "Không" --> C{"Response 2xx cho CONNECT?"}
    C -- "Có" --> Y["Chuyển sang tunnel"]
    C -- "Không" --> D{"Có Transfer-Encoding?"}
    D -- "Có" --> E{"Transfer coding cuối là chunked?"}
    E -- "Có" --> F["Dechunk tới last chunk và trailers"]
    E -- "Không, response" --> G["Response close-delimited"]
    E -- "Không, request" --> H["Framing request không hợp lệ"]
    D -- "Không" --> I{"Content-Length hợp lệ?"}
    I -- "Có" --> J["Đọc đúng N byte"]
    I -- "Request không có CL" --> K["Body length = 0"]
    I -- "Response không có CL" --> L["Close-delimited body"]
    I -- "Giá trị sai/mâu thuẫn" --> M["Framing error"]
```

Sơ đồ trên **giản lược phần validation**. Sender không được tạo thông điệp đồng thời có TE và CL; khi receiver thấy cả hai, cần xử lý đúng ưu tiên framing và cân nhắc từ chối request đáng ngờ. Parser chuẩn cần xử lý duplicate fields, syntax và các điều kiện đầy đủ của HTTP/1.1.

### Nếu transfer coding cuối không phải chunked?

Ở **response HTTP/1.1**, một chuỗi `Transfer-Encoding` không kết thúc bằng `chunked` có thể dùng **đóng kết nối** làm ranh giới theo quy tắc. Ở **request**, trường hợp transfer coding cuối không phải `chunked` là framing không hợp lệ vì server không biết request body kết thúc ở đâu một cách an toàn.

### Vì sao message length không phải kích thước tài nguyên?

Content length trong HTTP/1.1 và số byte chunked-framing chịu trách nhiệm **phân định message hiện tại**. Một response `206 Partial Content` có thể chỉ gửi một phần file; một representation gzip có kích thước khác bản chưa nén; một response chunked có metadata ngoài content. Không lấy kích thước file trên đĩa hoặc số ký tự JSON để quyết định khi nào đọc xong chunked.

## 14. Chunked và persistent connection: một request không nuốt request kế

Hãy hình dung server đang nhận hai request trên một HTTP/1.1 connection đủ điều kiện tái sử dụng:

```text
[POST /events + chunked headers]
[5\r\nhello\r\n0\r\n\r\n]
[GET /products/P-42 + headers]
```

Khi server đọc tới `0\r\n\r\n`, nó biết **body POST đã hết**. Byte tiếp theo được đưa vào parser của message kế tiếp, chứ không được tiếp tục “nuốt” vào body POST.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client HTTP/1.1
    participant S as Server
    C->>S: POST /events (chunked) + chunk(s) + last chunk
    Note over S: HTTP parser đánh dấu body POST hoàn tất
    S-->>C: 204 No Content
    C->>S: GET /products/P-42 trên connection tái sử dụng
    S-->>C: 200 OK + body GET
```

HTTP/1.1 không cho phép tùy tiện xen kẽ byte của hai message khác nhau như hai stream độc lập; HTTP/2 và HTTP/3 giải quyết concurrency bằng stream riêng.

**Không đồng nhất chunked với HTTP/1.1 pipelining.** Chunked phân định **một** body; pipelining là cơ chế gửi nhiều request liên tiếp trước khi nhận đủ response trước, có hạn chế về thứ tự và không được sử dụng phổ biến. Kể cả khi pipelining, parser vẫn phải nhận ra điểm kết thúc của từng request.

## 15. Streaming: chunked cho phép gửi sớm, không bảo đảm ứng dụng nhận sớm

Server có thể sản xuất nội dung theo luồng:

```mermaid
sequenceDiagram
    autonumber
    participant A as Ứng dụng server
    participant H as HTTP/1.1 stack
    participant P as Proxy / mạng
    participant C as HTTP client
    A->>H: Sinh phần dữ liệu A
    H->>P: Chunk(s) của phần A
    P->>C: Byte content khi được chuyển tiếp
    A->>H: Sinh phần dữ liệu B
    H->>P: Chunk(s) của phần B
    P->>C: Byte content khi được chuyển tiếp
    A->>H: Đóng luồng output
    H->>C: Last chunk và trailers nếu có
```

Nhưng không được hiểu rằng `write()` một lần ở phía server **tạo đúng một chunk** hoặc `flush()` **bảo đảm người dùng nhận ngay**. HTTP stack có thể gom các lần ghi, proxy có thể buffer, TLS có buffering, mạng có backpressure và client có thể chỉ hiển thị sau khi đủ dữ liệu/giải nén.

### Khi streaming giúp ích

- Trả dữ liệu được tạo dần, không cần buffer toàn bộ file trong RAM.
- Giảm thời gian trước khi client nhận được byte content đầu tiên.
- Hỗ trợ các response dài và luồng event trong HTTP/1.1 khi hạ tầng cho phép.

### Những yêu cầu bổ sung

- **Backpressure:** giới hạn tốc độ producer theo khả năng tiêu thụ của client, không ghi vô hạn vào buffer.
- **Timeout/heartbeat:** xử lý kết nối lâu và trường hợp client biến mất.
- **Giới hạn kích thước:** streaming vẫn cần bảo vệ CPU, RAM và tổng byte.
- **Huỷ/truncation:** kết thúc bất thường khác kết thúc hợp lệ bằng last chunk.
- **Proxy buffering:** cấu hình tương thích với nhu cầu cập nhật sớm.

**Chunk boundary không phải event boundary.** Với SSE, body còn có cú pháp `text/event-stream` để phân tách event; với JSON Lines, newline phân tách bản ghi ứng dụng; những quy tắc đó **nằm bên trong content đã được dechunk**.

## 16. Quan hệ giữa chunked với cache, redirect và content negotiation

Chunked chỉ trả lời câu hỏi **“HTTP/1.1 message body kết thúc ở đâu?”**. Những cơ chế khác có trách nhiệm riêng:

| Cơ chế | Nó điều khiển điều gì? | Tương tác với chunked |
|---|---|---|
| **Content negotiation** | Client muốn JSON/HTML/ngôn ngữ/nén nào | Representation khác nhau có thể được stream thành chunk khác nhau |
| **Content-Encoding: gzip** | Nội dung được nén bằng gzip | Có thể gửi byte gzip dưới chunked transfer coding |
| **Cache-Control và ETag** | Khi nào representation được tái sử dụng/xác thực lại | Cache lưu representation/metadata theo chính sách, không lưu chunk sizes như dữ liệu ứng dụng |
| **Redirect và Location** | Có nên gọi URI khác không? | Mỗi redirect response là một message riêng với framing riêng |
| **Status code** | Kết quả xử lý HTTP của request | `204`/`304` không có content body để dechunk |
| **HTTP version** | Cách trình bày/trao đổi message | HTTP/2/3 dùng framing khác, không sử dụng chunked |

### Ví dụ conditional GET

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v8"

```

Nếu representation không đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v8"
Cache-Control: private, max-age=30

```

Client/cache không nhận body mới; không được chờ last chunk chỉ vì response GET trước đó từng dùng chunked. **`no-cache` cho phép lưu nhưng cần xác thực lại trước khi dùng**, khác `no-store` là không lưu; các quy tắc cache nằm ở tầng representation, không phải chuỗi chunk-size.

### Ví dụ redirect

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42
Content-Length: 0

```

Response minh họa trên **dùng CL=0, không dùng chunked**. Nếu client theo redirect, nó tạo request mới đến URL trong `Location` theo ngữ nghĩa `307` (giữ method/body). Body của response chuyển hướng và body của response đích có **ranh giới riêng**.

## 17. HTTP/2 và HTTP/3 không dùng `Transfer-Encoding: chunked`

HTTP/2 và HTTP/3 kế thừa **ngữ nghĩa HTTP**: URL, method, status, headers, content negotiation và cache vẫn tồn tại. Tuy nhiên, cách đóng khung body thay đổi:

| Tiêu chí | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Cách truyền | Cú pháp văn bản trên TCP | Frame nhị phân trên TCP | Frame HTTP/3 trên QUIC |
| Biết body đã hết bằng gì? | CL, chunked hoặc một số close-delimited response | Cờ `END_STREAM` trên stream | Kết thúc QUIC stream hợp lệ |
| Có dùng `Transfer-Encoding: chunked`? | **Có** | **Không** | **Không** |
| Có thể có `Content-Length`? | Có theo quy tắc framing | Có, kiểm tra tính nhất quán | Có, kiểm tra tính nhất quán |
| Một connection chứa nhiều stream đồng thời? | Không có multiplexed message streams theo cơ chế H2 | Có | Có |

HTTP/2 minh họa:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEADERS :method=GET, :path=/v1/products/P-42, END_STREAM
    S-->>C: HEADERS :status=200, content-type=application/json
    S-->>C: DATA frame: phần content A
    S-->>C: DATA frame: phần content B + END_STREAM
    Note over C: Response stream kết thúc, không cần chunk 0
```

Với HTTP/3, `HEADERS` và `DATA` được truyền qua QUIC request stream; **kết thúc stream** là điểm hoàn tất chứ không có dòng `0\r\n\r\n`. HTTP/2/3 có thể mang trailer metadata theo quy tắc riêng, nhưng không mang chunk-size lines.

### Chú ý hai header có tên gần giống

- **`Transfer-Encoding`:** transfer coding của HTTP/1.1; **không được chuyển nguyên sang HTTP/2/3** như thể chúng hỗ trợ chunked.
- **`TE: trailers`:** một yêu cầu liên quan khả năng nhận trailer fields; các phiên bản mới có quy tắc riêng cho giá trị `trailers`. `TE` không đồng nghĩa `Transfer-Encoding`.

Khi gateway nhận HTTP/2 ở phía client và gửi HTTP/1.1 tới upstream, nó có thể **tự chọn lại framing**, ví dụ sinh `Content-Length` khi biết độ dài hoặc dùng chunked khi stream. Gateway phải đảm bảo byte content và ranh giới nhất quán khi chuyển đổi; **không sao chép nguyên các header framing khác phiên bản**.

## 18. Framing bị cắt cụt: nhận status `200` vẫn có thể thất bại

Giả sử server gửi response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
```

rồi socket bị ngắt **trước khi gửi `0\r\n\r\n`**. Client đã nhận header `200 OK` và chunk data `hello`, nhưng **không nhận đủ chunked message**. Không được coi `hello` là response hoàn chỉnh.

| Trường hợp | Tình trạng |
|---|---|
| Nhận đủ chunk data, CRLF, last chunk và trailer end | Message hoàn chỉnh theo framing |
| Chunk-size khai 10 nhưng chỉ nhận 8 byte rồi EOF | Message chưa hoàn chỉnh |
| Nhận đủ mọi chunk data nhưng không có chunk 0 | Message chưa hoàn chỉnh |
| Last chunk có trailer nhưng trailer section thiếu dòng trống kết thúc | Message chưa hoàn chỉnh |
| Có `200 OK` nhưng body bị ngắt giữa chừng | Status đã có, content vẫn lỗi |
| Chỉ thấy connection close khi đang chunked | Không thể thay việc thiếu last chunk bằng EOF |

**Lỗi đọc body** có thể xảy ra **sau khi client đã nhận headers**. Trong JavaScript `fetch()`, Promise có thể đã cho đối tượng `Response`, nhưng `response.text()`/`response.json()` vẫn có thể reject nếu body bị ngắt. Trong Java, body handler có thể hoàn tất ngoại lệ khi đọc chưa đủ theo framing.

### Nếu request POST bị ngắt thì sao?

Nếu client gửi POST tạo đơn và không nhận được response hoàn chỉnh, **không thể chắc chắn đơn chưa được tạo**. Server có thể đã commit rồi response bị cắt giữa đường. Retry POST cần chính sách idempotency/tra cứu trạng thái theo hợp đồng API; việc chuyển sang chunked không tự giải quyết bài toán này.

## 19. Proxy, load balancer và nguy cơ request smuggling

Framing là nền tảng bảo mật vì **hai tầng hiểu khác nhau về điểm kết thúc request** có thể dẫn đến sai lệch ranh giới giữa nhiều request dùng chung connection.

```mermaid
flowchart LR
    C["Client"] --> P["Front proxy: parser A"]
    P --> O["Origin: parser B"]
    O --> X["Nguy cơ lệch ranh giới nếu A và B bất đồng"]
```

Những dấu hiệu cần quản lý:

- Request mang cả `Content-Length` và `Transfer-Encoding`.
- Có nhiều giá trị CL khác nhau, cú pháp TE không hợp lệ hoặc chunk-size sai.
- Proxy chấp nhận whitespace/line endings khác với origin.
- Intermediary dechunk rồi chuyển tiếp nhưng **để sót header framing cũ**.
- Chuyển đổi HTTP/2 ↔ HTTP/1.1 làm sai body length hoặc message boundaries.
- Server/parser tự viết tự đoán body bằng JSON, newline hay kết thúc socket.

**Hướng phòng vệ:** dùng HTTP parser/gateway được cập nhật; từ chối framing mơ hồ; chuẩn hóa nhất quán theo quy tắc, đặt giới hạn tổng body/chunk/trailer, xử lý timeout, đóng kết nối không an toàn và kiểm thử tuyến chuyển phiên bản. Không đưa thông điệp có header CL/TE xung đột vào production để thử nghiệm.

Trong một gateway, `Transfer-Encoding` mô tả **chặng HTTP/1.1 hiện tại**; khi gateway giải mã transfer coding và truyền message sang chặng khác, nó phải xây dựng lại framing hợp lệ, không bắt ứng dụng downstream đọc các con số chunk-size như dữ liệu.

## 20. Thực hành Java: tạo response stream chunked trong HTTP/1.1

Ví dụ sau sử dụng **HTTP server có sẵn của JDK** (module `jdk.httpserver`), chỉ lắng nghe trên loopback để không mở dịch vụ ra ngoài máy. Khi gọi `sendResponseHeaders(200, 0)` với JDK `HttpServer` trong trường hợp này, server sử dụng **chunked transfer encoding** cho response HTTP/1.1.

```java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class ChunkedDemoServer {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8088), 0);

        server.createContext("/stream", exchange -> {
            try {
                if (!"GET".equals(exchange.getRequestMethod())) {
                    exchange.sendResponseHeaders(405, -1);
                    return;
                }
                exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
                exchange.getResponseHeaders().set(
                    "Cache-Control", "no-store");

                // 0 có nghĩa stream response dài không xác định trước
                // trong API của JDK HttpServer, KHÔNG phải CL=0.
                exchange.sendResponseHeaders(200, 0);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write("hello".getBytes(StandardCharsets.UTF_8));
                    out.flush();
                    out.write(" world".getBytes(StandardCharsets.UTF_8));
                } // Close output: HTTP stack viết last chunk.
            } finally {
                exchange.close();
            }
        });

        server.start();
        System.out.println("Listening: http://127.0.0.1:8088/stream");
    }
}
```

### Cách chạy trong môi trường thử nghiệm

Lưu ví dụ thành `ChunkedDemoServer.java` **tại môi trường học thử riêng**, biên dịch và chạy bằng JDK phù hợp:

```bash
javac --add-modules jdk.httpserver ChunkedDemoServer.java
java --add-modules jdk.httpserver ChunkedDemoServer
```

Server giữ tiến trình để nhận request, có thể dừng bằng Ctrl+C. Các bước chạy này dành cho **môi trường thực hành**, không phải lệnh thực thi trong bước soạn tài liệu.

### Điều quan trọng khi quan sát

- Gọi GET `/stream`: representation content là `hello world`.
- JDK HttpServer quyết định **chunk boundaries**. **Không bảo đảm mỗi lần `out.write(...)` ứng với một chunk trên dây**, ngay cả khi có `flush()`.
- `sendResponseHeaders(200, 0)` mang ý nghĩa riêng của API JDK HttpServer trong ví dụ, **không** có nghĩa HTTP header `Content-Length: 0`.
- HTTP stack quản lý header framing, chunk-size, CRLF và last chunk; ứng dụng chỉ viết content bytes.
- Server chạy ở loopback để giảm rủi ro; không coi mã mẫu là server production (thiếu timeout, kiểm soát tài nguyên, shutdown và logging đầy đủ).

## 21. Quan sát bằng `curl`: dạng đã dechunk và dạng raw

Khi ví dụ Java đang chạy, dùng `curl` hoặc `curl.exe` tùy môi trường. Các lệnh dưới là dạng dễ nhập trong một dòng:

```bash
curl --http1.1 -i http://127.0.0.1:8088/stream
curl --http1.1 --raw -i -N http://127.0.0.1:8088/stream
curl --http1.1 -v http://127.0.0.1:8088/stream
```

Trên Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`. Khi muốn dùng đúng tiện ích curl đã cài, gọi **`curl.exe`**:

```powershell
curl.exe --http1.1 -i http://127.0.0.1:8088/stream
curl.exe --http1.1 --raw -i -N http://127.0.0.1:8088/stream
```

| Tùy chọn | Quan sát |
|---|---|
| `--http1.1` | Yêu cầu giao tiếp HTTP/1.1 |
| `-i` | Hiện response status/headers cùng body |
| `--raw` | Tắt việc curl tự giải mã transfer/content coding bên trong, giúp quan sát raw chunked bytes khi thực sự dùng chunked |
| `-N` / `--no-buffer` | Yêu cầu curl không buffer output ở mức tool |
| `-v` | Hiển thị chi tiết request, response headers và kết nối |

Lần gọi bình thường thường thấy body `hello world` vì **curl đã dechunk**. Với `--raw`, bạn có thể thấy dòng kích thước chunk và last chunk (tùy cách server chia chunk). **Đừng kỳ vọng thấy đúng `5` rồi `6`**: JDK và network stack quyết định cách chia chunk. Nếu cần đối chiếu chính xác byte CRLF, sử dụng công cụ kiểm tra byte/hex trong môi trường test được kiểm soát.

Đối với HTTPS, headers và content còn đi qua TLS. Output `curl -v` không nhất thiết tương đương packet capture raw; tuyệt đối che token/cookie trước khi chia sẻ.

## 22. Java HttpClient đọc chunked: ứng dụng nhận content, không nhận chunk-size

Một Java client có thể dùng `BodyHandlers.ofInputStream()` để đọc response theo luồng. HTTP client sẽ xử lý framing của HTTP/1.1; ứng dụng **không phải tự parse chunk-size lines**.

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ChunkedDemoClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8088/stream"))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

        System.out.println("HTTP status: " + response.statusCode());
        try (InputStream in = response.body()) {
            byte[] contentBytes = in.readAllBytes();
            System.out.println(new String(
                contentBytes, StandardCharsets.UTF_8));
        }
    }
}
```

Kết quả dự kiến khi server mẫu đang hoạt động: `HTTP status: 200` và content `hello world`. Dòng `readAllBytes()` chỉ phù hợp với **body nhỏ trong bài thực hành**; với stream lớn cần đọc từng buffer, giới hạn kích thước, xử lý lỗi giữa chừng và luôn đóng stream.

**Chú ý:** việc nhận `HttpResponse<InputStream>` có thể diễn ra trước khi toàn bộ body được đọc. Nếu connection bị ngắt giữa chunked message, lỗi có thể xuất hiện trong lúc đọc `InputStream`. Status `200` không tự xác nhận content hoàn chỉnh.

### Client gửi body stream thì sao?

`HttpRequest.BodyPublishers.ofInputStream(...)` có thể cung cấp body mà kích thước chưa biết trước; khi giao tiếp HTTP/1.1, HTTP stack có thể chọn framing như chunked. Không tự đặt cả `Transfer-Encoding` và `Content-Length`. Với HTTP/2–3, thư viện sử dụng framing stream riêng.

## 23. Mô hình parser theo trạng thái để tự kiểm tra logic

Ta có thể học chunked bằng state machine thay vì tự viết parser socket:

```mermaid
stateDiagram-v2
    [*] --> ReadSize
    ReadSize --> ReadData: size > 0, giá trị hex hợp lệ
    ReadData --> ExpectCRLF: Đã nhận đủ size byte
    ExpectCRLF --> ReadSize: CRLF hợp lệ
    ReadSize --> ReadTrailers: size = 0
    ReadTrailers --> Complete: Dòng trống kết thúc trailers
    Complete --> [*]
    ReadSize --> Error: size sai / quá lớn
    ReadData --> Error: EOF hoặc timeout khi thiếu byte
    ExpectCRLF --> Error: Thiếu CRLF
    ReadTrailers --> Error: Trailer không hợp lệ / EOF
```

Ở trạng thái `ReadData`, phải đọc **đúng số byte** đã khai báo. **Không** được dừng trước vì thấy ký tự xuống dòng bên trong data, cũng **không** được ăn thêm byte thuộc CRLF hoặc chunk tiếp theo. Khi đến `ReadTrailers`, parser phải kiểm tra các quy tắc áp dụng cho trailer fields và giới hạn tài nguyên.

### Một bảng test ý tưởng

| Byte stream phần chunked body | Kết quả mong đợi |
|---|---|
| `0\r\n\r\n` | Content rỗng; hoàn chỉnh |
| `5\r\nhello\r\n0\r\n\r\n` | Content `hello`; hoàn chỉnh |
| `A\r\n0123456789\r\n0\r\n\r\n` | Content 10 byte; hoàn chỉnh |
| `5\r\nhello\r\n` | Chưa hoàn chỉnh: thiếu last chunk |
| `5\r\nabc\r\n0\r\n\r\n` | Sai: chunk 5 byte không được cung cấp đúng ranh giới |
| `G\r\nabc\r\n0\r\n\r\n` | Sai: size không phải hex |
| `3\r\nabc\r\n0\r\nX: y\r\n\r\n` | Content `abc`; có trailer field `X` (nếu hợp lệ theo hợp đồng/giới hạn) |

Đây là **các kịch bản học tập**, không phải danh sách kiểm thử đầy đủ cho HTTP parser. Một implementation cần xử lý extension grammar, giới hạn số nguyên, trailer field constraints, trạng thái kết nối và tình huống malformed khác.

## 24. Những hiểu lầm phổ biến

| Nhận định sai | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| “Một HTTP chunk là một TCP packet.” | TCP có thể chia/gộp byte tùy mạng | Chunk do HTTP/1.1 transfer coding xác định |
| “Chunk size dùng thập phân.” | Kích thước được ghi bằng hex | `A` = 10, `10` = 16 |
| “Dấu newline trong body là hết chunk.” | Data có thể có newline | Đọc đủ N byte rồi kiểm tra CRLF framing |
| “Chunk size luôn là số ký tự văn bản.” | UTF-8 có ký tự nhiều byte | Kích thước tính theo byte |
| “Mỗi out.write() tạo một chunk.” | HTTP stack có thể buffer, gộp hoặc chia | Không dựa vào số lần write |
| “Chunked tự nén JSON.” | Nó phân định dữ liệu, không nén | Dùng Content-Encoding để mô tả gzip |
| “Có `Transfer-Encoding: chunked` thì cần thêm CL tổng.” | Sender không được gửi cả TE và CL | Chọn một cơ chế framing hợp lệ |
| “Đã đọc được một chunk thì response hoàn tất.” | Còn chunk khác và last chunk | Chờ `0` và trailers end |
| “Connection close thay được last chunk.” | Chunked chưa đủ nếu thiếu kết thúc | Báo lỗi body chưa hoàn chỉnh |
| “HTTP/2 vẫn có dòng `0\r\n\r\n`.” | HTTP/2 dùng frame/END_STREAM | Không dùng chunked ở H2/H3 |
| “Trailer là phần cuối của JSON.” | Trailer là HTTP metadata | Parser JSON chỉ nhận content |
| “SSE event boundary = HTTP chunk boundary.” | Một event có thể trải nhiều chunk | Parse SSE sau dechunking |
| “Có status 200 nghĩa body đủ.” | Body có thể lỗi sau khi nhận headers | Kiểm tra hoàn tất luồng |
| “Đổi sang chunked tự tránh lỗi timeout POST.” | Server có thể đã xử lý nhưng response mất | Idempotency/tra cứu trạng thái theo hợp đồng |

## 25. Bài tập có đáp án gợi ý

### Bài 1 — hex hay decimal?

Chunk-size là `1F`. Bên nhận phải đọc bao nhiêu byte data?

**Đáp án:** 31 byte, vì `1F` trong hệ 16 = 1 × 16 + 15.

### Bài 2 — content và framing

Byte stream body là `5\r\nhello\r\n0\r\n\r\n`. Bao nhiêu byte là content và bao nhiêu byte nằm trong toàn bộ transfer-coded body?

**Đáp án:** Content 5 byte `hello`; transfer-coded body 3 + 5 + 2 + 5 = **15 byte**.

### Bài 3 — hai chunk

Body `5\r\nhello\r\n6\r\n world\r\n0\r\n\r\n` có bao nhiêu byte content và bao nhiêu byte tổng?

**Đáp án:** Content **11 byte**, tổng transfer-coded body **26 byte**.

### Bài 4 — không thấy chunk 0

Server gửi đủ một chunk 20 byte rồi connection ngắt mà chưa gửi last chunk. Có thể ghi nhận response hoàn tất không?

**Đáp án:** Không. Chunked message **chưa hoàn chỉnh** theo framing.

### Bài 5 — Unicode

Content UTF-8 là `Sổ` (4 byte). Chunk-size nên là `2`, `3` hay `4` nếu gửi toàn bộ content trong một chunk?

**Đáp án:** `4`. Chunk size đếm **byte UTF-8**, không phải số ký tự.

### Bài 6 — TE và Content-Length

Một HTTP/1.1 request do client tạo có cả `Transfer-Encoding: chunked` và `Content-Length: 11`. Có hợp lệ không?

**Đáp án:** Không. Sender không được gửi cả hai; receiver phải xử lý theo chuẩn/an toàn, có thể từ chối request mơ hồ.

### Bài 7 — HEAD

Response cho `HEAD` có `Transfer-Encoding` làm metadata theo trường hợp được phép. Client có cần đọc tới last chunk không?

**Đáp án:** Không. Response HEAD không có body; metadata không làm phát sinh content.

### Bài 8 — HTTP/2

HTTP/2 response có HEADERS, ba DATA frames và END_STREAM. Có bắt buộc gửi thêm chunk-size line `0` không?

**Đáp án:** Không. HTTP/2 sử dụng stream framing, không dùng chunked transfer coding.

### Bài 9 — gzip

Server dùng `Content-Encoding: gzip` và `Transfer-Encoding: chunked`. JSON parser nên nhận byte nào?

**Đáp án:** Byte content đã **dechunk** và **giải nén gzip**, rồi được giải mã ký tự theo media type/charset thích hợp.

### Bài 10 — trailer

Trong `0\r\nExample-Checksum: abc123\r\n\r\n`, `Example-Checksum` có thuộc body text `hello` không?

**Đáp án:** Không. Đó là HTTP trailer metadata; không phải content text.

### Bài 11 — proxy

Gateway nhận request chunked và muốn chuyển sang upstream bằng `Content-Length`. Nó phải làm gì?

**Đáp án:** Giải mã transfer coding để có content bytes, tính byte length chính xác, sinh framing HTTP/1.1 hợp lệ cho chặng upstream, bỏ header TE/CL không phù hợp và kiểm soát lỗi/truncation; không sao chép cả hai header.

### Bài 12 — body lỗi sau status 200

Java `HttpClient` nhận headers `200 OK` nhưng `InputStream` lỗi khi đọc vì chưa thấy last chunk. Có thể lưu body như response hoàn chỉnh không?

**Đáp án:** Không. Phải báo lỗi/truncation, không cache representation chưa hoàn tất. Với thao tác ghi, xem xét trạng thái nghiệp vụ trước retry.

## 26. Checklist khi làm việc với chunked HTTP/1.1

1. **Phiên bản:** message thực đang dùng HTTP/1.1 hay H2/H3? Chunked chỉ áp dụng cho H1.
2. **Loại message:** request/response nào, có thuộc HEAD, 1xx, 204, 304 hoặc CONNECT 2xx không?
3. **Header:** `Transfer-Encoding: chunked` có hợp lệ và là transfer coding cuối không? Có CL mâu thuẫn không?
4. **Chunk-size:** đã parse hệ 16, giới hạn số, xử lý extension và CRLF đúng chưa?
5. **Data:** có đọc đúng N byte bất kể nội dung JSON, Unicode hoặc newline không?
6. **Kết thúc:** đã nhận last chunk `0`, trailer section và CRLF cuối chưa?
7. **Trailers:** có field không hợp lệ hoặc phụ thuộc vào metadata bị proxy bỏ không?
8. **Content coding:** nếu có gzip/br, ứng dụng đang nhận bytes sau dechunk và giải nén đúng thứ tự chưa?
9. **Streaming:** có quản lý backpressure, memory, timeout, hủy và proxy buffering không?
10. **Intermediary:** gateway có xây lại framing đúng cho upstream và không để CL/TE conflict không?
11. **Security:** parser có từ chối thông điệp mơ hồ và giới hạn tổng byte, số chunk, extension/trailer không?
12. **Truncation:** thiếu last chunk hoặc EOF giữa data đã được coi là lỗi, không phải thành công?
13. **Quan sát:** `curl --raw`, headers và HTTP version đã được đọc đúng mà không suy từ UI text không?
14. **Nghiệp vụ:** nếu response POST bị mất, có idempotency hoặc tra cứu trạng thái trước retry không?

**Điểm cần ghi nhớ:** trong **HTTP/1.1**, `Transfer-Encoding: chunked` cho phép truyền content thành nhiều chunk mà không cần biết trước tổng độ dài. Bên nhận đọc **chunk-size hệ 16 → đúng N byte data → CRLF**, lặp lại đến **last chunk kích thước 0** và kết thúc trailer. Đó là cách xác định ranh giới một message trên connection có thể tái sử dụng, **không phải nén, không phải phân đoạn TCP, không phải ranh giới bản ghi JSON/SSE**. HTTP/2 và HTTP/3 dùng framing stream riêng. Khi lập trình, hãy để HTTP stack xử lý chunking, kiểm tra đầy đủ content và từ chối framing mơ hồ để bảo vệ tính đúng đắn lẫn an toàn khi client–server giao tiếp.
