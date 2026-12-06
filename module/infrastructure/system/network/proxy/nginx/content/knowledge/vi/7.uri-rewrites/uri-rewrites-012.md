# Kiểm tra đường dẫn chứa ký tự mã hóa và ngăn chuyển hướng đến đích tùy ý

## 1. Mục tiêu và tình huống thực tế

Trong chương **URI và rewrite** của module **NETWORK_PROXY_NGINX**, Nginx được sử dụng làm web server và reverse proxy: nhận yêu cầu từ client, lựa chọn `server`/`location`, định tuyến tới `upstream`, có thể rewrite URI, trả redirect và áp các chính sách TLS/HTTPS, cache, logging, kiểm soát truy cập hoặc giới hạn lưu lượng. Những thao tác này phải hiểu đúng **đường dẫn nào đang được kiểm tra** và **đích nào trình duyệt thực sự sẽ truy cập**.

Xét hai tính năng thường gặp:

- `GET /files/report-2026`: Nginx chuyển yêu cầu tải tài liệu tới backend; hệ thống cần đảm bảo client không thể dùng những dạng mã hóa khác nhau của `/`, `.`, `..` hoặc ký tự đặc biệt để đi tới tài nguyên ngoài phạm vi cho phép.
- `GET /go?to=dashboard`: Nginx chuyển người dùng đến một trang sau khi đăng nhập; hệ thống cần tránh trường hợp đối số `to` bị thay thành `https://attacker.example/` hoặc `//attacker.example/` khiến trình duyệt chuyển sang website bên ngoài do người gọi chỉ định.

Hai nhóm rủi ro liên quan nhau: **đường dẫn/URL là dữ liệu không đáng tin**, có thể được giải mã, chuẩn hóa, ghép nối hoặc diễn giải lại ở những tầng khác nhau. Kiểm tra sơ sài bằng chuỗi ký tự có thể bỏ sót cách diễn giải thực tế.

Sau bài học, bạn sẽ:

1. Phân biệt URI request gốc, URI đã chuẩn hóa và URI được gửi tới upstream trong Nginx.
2. Nhận diện percent-encoding, encoded slash, dot-segment, double-encoding và các trường hợp chuẩn hóa khác nhau giữa nhiều hop.
3. Thiết kế chính sách cho phép đường dẫn phù hợp với hợp đồng API thay vì chỉ “chặn chuỗi đáng ngờ”.
4. Hiểu **open redirect**, phát hiện redirect từ `return`, `rewrite`, upstream và header `Location`.
5. Viết cấu hình minh họa chỉ nhận đường dẫn tệp dạng định danh rõ ràng và redirect theo **bảng đích cố định**.
6. Dùng `curl --path-as-is`, `curl -i`, log Nginx và kiểm thử backend để chứng minh những trường hợp hợp lệ được chấp nhận, còn những trường hợp nguy hiểm bị từ chối.

> **Giới hạn ví dụ:** Tên miền `*.example.test`, địa chỉ `127.0.0.1` và cổng 8080/8081 chỉ phục vụ thực hành. Mã cấu hình giúp minh họa chính sách cụ thể; chính sách bảo mật thực tế còn phải được kiểm tra cùng ứng dụng, CDN/load balancer và các proxy khác. Không dùng những ví dụ cố ý sai trong cấu hình chạy thật.

## 2. Ba cách nhìn URI trên đường đi của request

Một request HTTP đi qua nhiều bộ phân tích cú pháp:

```mermaid
flowchart LR
    A["Client: request target được gửi"] --> B["Nginx: parse và chuẩn hóa URI"]
    B --> C["Chọn server/location, rewrite và proxy_pass"]
    C --> D["Upstream: HTTP router / framework"]
    D --> E["Ứng dụng: ánh xạ tài nguyên và kiểm tra quyền"]
    D --> F["Response 3xx + Location (nếu redirect)"]
    F --> G["Client: phân giải URL và truy cập đích"]
```

Trong Nginx HTTP, các biến quan trọng có ý nghĩa khác nhau:

| Biến/thành phần | Ý nghĩa sử dụng | Điều cần nhớ |
| --- | --- | --- |
| `$request_uri` | Request URI gốc mà Nginx nhận, **có thể kèm query string** | Thường giữ dạng percent-encoded ban đầu; không biến thành URI mới khi rewrite nội bộ |
| `$uri` / `$document_uri` | URI đã chuẩn hóa hiện tại | Có thể đổi khi Nginx xử lý rewrite/internal redirect; không gồm query string |
| `$args` / `$query_string` | Chuỗi query của request ở trạng thái hiện tại | Không đồng nghĩa với path; dữ liệu query vẫn cần xác thực |
| `$arg_to`, `$arg_next` | Giá trị đối số query tương ứng | Là đầu vào do client kiểm soát, không phải đích redirect đã được xác minh |
| `location` | Khối cấu hình được chọn theo quy tắc khớp URI của Nginx | Nginx dùng **URI đã chuẩn hóa** cho việc so khớp location |
| `proxy_pass` | Quy định backend và cách chuyển URI tới backend | Có/không có thành phần URI trong chỉ thị có thể tạo kết quả khác nhau |

Với đường dẫn thông thường, Nginx chuẩn hóa URI để so khớp `location`, gồm giải mã các chuỗi `%XX`, xử lý các thành phần `.`/`..` và, theo cấu hình mặc định, gộp các dấu `/` liên tiếp. Tuy nhiên, **URI gửi tới backend không phải lúc nào cũng giống `$uri`**.

Ví dụ minh họa:

```text
Client gửi:
GET /files/a%2Fb?download=1 HTTP/1.1

$request_uri  ≈ /files/a%2Fb?download=1   (dạng yêu cầu ban đầu)
$uri          ≈ /files/a/b               (đã chuẩn hóa để chọn location)
$args         ≈ download=1
```

Ký hiệu `≈` nhấn mạnh đây là cách diễn giải trong tình huống thông thường, không phải lời hứa mọi phiên bản/module xử lý mọi URI bất thường giống nhau. Nếu Nginx hoặc tầng HTTP từ chối request không hợp lệ trước khi định tuyến, sẽ không có các biến tương ứng trong luồng xử lý bình thường.

### 2.1. `proxy_pass` thay đổi cách backend nhìn đường dẫn

Hai cấu hình này **không tương đương**:

```nginx
# Trường hợp A: proxy_pass KHÔNG có URI sau địa chỉ upstream
location /files/ {
    proxy_pass http://127.0.0.1:9000;
}
```

Khi xử lý request gốc chưa bị rewrite, Nginx thường chuyển request URI ban đầu theo dạng client gửi. Đường dẫn `/files/a%2Fb` có thể được chuyển tới upstream với chuỗi `%2F` còn nguyên. Backend có thể giải mã nó thành `/files/a/b`.

```nginx
# Trường hợp B: proxy_pass CÓ thành phần URI là dấu /
location /files/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

Ở dạng B, Nginx thay phần URI đã chuẩn hóa khớp với `location /files/` bằng `/`. Request `/files/a%2Fb` có thể trở thành `/a/b` ở backend. Quy tắc thay URI còn phụ thuộc loại `location` và việc sử dụng `rewrite` hoặc biến trong `proxy_pass`; không áp dụng một công thức duy nhất cho mọi trường hợp.

**Hệ quả an toàn:** một chính sách xác thực ở Nginx có thể nhìn vào URI đã chuẩn hóa, còn ứng dụng lại kiểm tra hoặc giải mã URI được gửi qua upstream theo cách khác. Thiết kế phải thống nhất “định danh tài nguyên cuối cùng” và kiểm tra quyền ở nơi sử dụng tài nguyên, đặc biệt với download endpoint, object storage, file server và route admin.

## 3. Percent-encoding và những cách biểu diễn một đường dẫn

Trong URI, ký tự có thể được biểu diễn bằng percent-encoding: `%` theo sau hai chữ số hex. Ví dụ `%2F` biểu diễn ký tự `/` (ASCII), còn `%2E` là dấu chấm `.`. Hex có thể viết hoa hoặc viết thường.

| Biểu diễn | Sau một lần percent-decoding | Nguy cơ khi xử lý không nhất quán |
| --- | --- | --- |
| `%2F` hoặc `%2f` | `/` | Biến dữ liệu trong một segment thành dấu phân cách path |
| `%2E` | `.` | Có thể kết hợp tạo `.` hoặc `..` |
| `%2E%2E` | `..` | Có thể trở thành thành phần đi lên thư mục cha |
| `%5C` | `\` | Một số nền tảng/ứng dụng coi backslash là dấu phân cách đường dẫn |
| `%25` | `%` | Có thể tạo chuỗi percent-encoded mới nếu một tầng khác giải mã tiếp |
| `%3F` | `?` | Có thể khiến tầng diễn giải khác nhầm ranh giới path/query |
| `%23` | `#` | Nếu bị diễn giải như URL mới, có thể trở thành fragment delimiter |
| `%00` | NUL | Có thể gây lỗi xử lý chuỗi ở một số thư viện/hệ thống |
| `%0D%0A` | CRLF | Cần xử lý đúng để tránh sai khác khi xử lý header/log/URL |

Ví dụ về **double-encoding**:

```text
Client gửi:            /files/%252e%252e%252fsecret
Sau giải mã lần 1:     /files/%2e%2e%2fsecret
Sau giải mã lần 2:     /files/../secret
```

Nếu Nginx, ứng dụng và tầng lưu trữ cùng tự động giải mã, giá trị cuối có thể khác giá trị đã được kiểm tra ở tầng trước. Không được suy ra rằng mọi request như vậy luôn khai thác thành công; nhiều parser sẽ chuẩn hóa hoặc từ chối sớm. Điểm cần kiểm chứng là **các hop có cùng hiểu một danh tính đường dẫn hay không**.

### 3.1. Dot-segment, slash kép và backslash

Các đường dẫn sau khác nhau về chuỗi ký tự gốc nhưng có thể dẫn tới kết quả chuẩn hóa hoặc ánh xạ tài nguyên liên quan:

```text
/files/../private
/files/%2e%2e/private
/files/%2E%2E%2Fprivate
/files/a%2Fb
/files//a
/files/a%5Cb
/files/%252e%252e%252fprivate
```

Với những đường dẫn chứa `..`, Nginx có thể chuẩn hóa sang vị trí không còn nằm trong `/files/` hoặc từ chối request bất thường. Ở một ứng dụng khác, phép nối đường dẫn hệ điều hành (như `path.join(base, userInput)`) có thể có hành vi riêng. Đừng coi việc chọn `location /files/` là bằng chứng cuối cùng rằng backend chỉ truy cập được tài nguyên thuộc `/files/`.

**Cách phòng vệ đúng lớp** thường gồm:

- Xác định chuẩn URI mà endpoint chấp nhận: đường dẫn định danh, tên file, hay đường dẫn phân cấp?
- Chuẩn hóa/giải mã theo quy tắc nhất quán, tránh giải mã lặp ở nhiều nơi mà không kiểm soát.
- Kiểm tra đầu vào sau chuẩn hóa, từ chối biểu diễn nhập nhằng nếu hợp đồng endpoint không cần chúng.
- Khi truy cập file thật, backend phải dùng phép ánh xạ tài nguyên an toàn, đảm bảo đường dẫn cuối nằm trong vùng được phép và kiểm tra quyền theo người dùng/tài nguyên.
- Nếu có CDN, API Gateway, Ingress Controller, Service Mesh, Nginx và ứng dụng, kiểm thử cùng request qua **toàn bộ chuỗi**, vì từng lớp có thể xử lý path khác nhau.

### 3.2. URL fragment không đến Nginx như path/query

Ký tự fragment `#` dùng trong URL của client thường phân tách fragment; trình duyệt **không gửi fragment** trong HTTP request target. Ví dụ `https://app.example.test/files/a#secret` thường chỉ gửi `/files/a` tới server. Vì vậy, không dùng fragment để mang dữ liệu server cần xác thực, và không nhầm `%23` trong path với fragment thực sự của URL đã được parse ở client.

## 4. Các kiểu lỗ hổng do kiểm tra đường dẫn không nhất quán

### 4.1. Vượt qua chính sách dựa trên prefix

Giả sử proxy có chính sách cho `/public/` và `/admin/`, còn backend tự giải mã path sau khi proxy quyết định route. Nếu proxy kiểm tra một phiên bản URI nhưng backend nhận phiên bản khác, attacker có thể thử dạng biểu diễn tương đương để truy cập endpoint được bảo vệ.

Đây là **rủi ro sai khác chuẩn hóa** (*path normalization mismatch*); kết quả thực tế còn phụ thuộc Nginx, cách cấu hình `proxy_pass`, proxy ở phía trước, ứng dụng và framework. Biện pháp không chỉ là regex chặn `..`, mà là **đảm bảo backend luôn xác thực quyền đối với tài nguyên thật**, độc lập với việc proxy kiểm tra URL như thế nào.

### 4.2. Directory traversal khi ánh xạ tới file

Nếu ứng dụng nối chuỗi path do người dùng điều khiển với thư mục gốc rồi mở file mà không đảm bảo kết quả nằm trong thư mục được phép, các chuỗi `../` sau chuẩn hóa có thể đưa đường dẫn ra ngoài vùng dữ liệu.

Một ví dụ logic sai (mã giả):

```text
filePath = publicDirectory + "/" + requestPath
return readFile(filePath)
```

Một cách tổ chức an toàn hơn là: client gửi **ID tài liệu** theo hợp đồng rõ ràng; backend tìm metadata của ID đó, kiểm tra quyền tải xuống, rồi ánh xạ tới file đã đăng ký. Nếu bắt buộc dùng path động, backend phải chuẩn hóa theo đúng hệ điều hành, giới hạn root an toàn, xử lý symlink và bảo vệ chống thay đổi đường dẫn giữa kiểm tra và mở file.

**Chỉ thêm `try_files`, `root` hoặc `alias` trong Nginx không thay thế việc kiểm tra quyền tại backend.** Với `alias`, chú ý cặp slash ở `location` và đường dẫn đích; cấu hình prefix không khớp có thể dẫn đến ánh xạ ngoài dự kiến.

### 4.3. Hai tầng giải mã dẫn đến bỏ qua chặn chuỗi

Một quy tắc như “nếu request chứa `../` thì chặn” không kiểm tra được mọi dạng tương đương:

```text
Chuỗi gốc:               /files/%2e%2e%2fsecret
Không chứa chuỗi "../"   → kiểm tra thô có thể cho qua
Sau giải mã:             /files/../secret
```

Tương tự, chỉ chặn `%2e` có thể bỏ qua `%252e` ở chuỗi qua hai lần decode. Tuy nhiên, cố liệt kê mọi chuỗi cấm cũng không giải quyết gốc vấn đề. Phù hợp hơn là **định nghĩa chính xác cú pháp được chấp nhận** và xử lý đúng một cách xuyên suốt.

## 5. Thiết kế hợp đồng URI với allowlist

Thay vì cố phân tích mọi dạng đường dẫn có thể xuất hiện trong internet, với endpoint đơn giản hãy xác định **dạng được phép**, ví dụ:

```text
GET /files/{document_id}

document_id chỉ gồm:
  A-Z, a-z, 0-9, dấu gạch dưới "_" và dấu gạch ngang "-"
Không cho phép query trong endpoint minh họa này.
Không cho phép "/" hay "." trong document_id.
Không nhận percent-encoding trong đường dẫn đầu vào của endpoint này.
```

Các request hợp lệ:

```text
/files/report-2026
/files/invoice_123
/files/ABC123
```

Các request bị từ chối theo hợp đồng trên:

```text
/files/../private
/files/%2e%2e/private
/files/report%2F2026
/files/%252e%252e%252fsecret
/files/report.pdf
/files/report-2026?download=1
/%66iles/report-2026
```

Việc từ chối `report.pdf` hoặc query ở ví dụ là **lựa chọn chủ động của hợp đồng minh họa**, không phải vì mọi tên file chứa dấu chấm hay query đều nguy hiểm. Nếu ứng dụng cần filename, Unicode hoặc query, thiết kế lại hợp đồng và hàm kiểm tra phù hợp, đồng thời kiểm thử các biểu diễn tương đương.

### 5.1. Kiểm tra request target gốc ở biên

Nginx cho phép kiểm tra `$request_uri` trước khi proxy tới backend. Một cấu hình kiểm thử minh họa:

```nginx
# Các đoạn dưới được đặt trong http { ... }.
map $request_uri $download_uri_allowed {
    default 0;

    # Chỉ chấp nhận "/files/" + ID gồm chữ, số, "_" hoặc "-".
    # Không chấp nhận ký tự %, dấu / phụ, dấu . hoặc query.
    ~^/files/[A-Za-z0-9_-]+$ 1;
}

upstream file_backend {
    server 127.0.0.1:9000;
}

server {
    listen 8080;
    server_name download.example.test;

    # Dùng "if" chỉ để return ở server context.
    # Kiểm tra cả request target trước khi chọn route.
    if ($download_uri_allowed = 0) {
        return 400;
    }

    location /files/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://file_backend;
    }
}
```

Ý nghĩa từng thành phần:

1. `map` phải nằm trong context `http`; nó trả `1` khi toàn bộ `$request_uri` phù hợp regex, ngược lại `0`.
2. Regex dùng `^` và `$` để buộc khớp **toàn chuỗi**: request có `?query`, `%XX`, thêm slash, dot, hay prefix bị mã hóa đều không được chấp nhận trong ví dụ.
3. `if` trong `server` chỉ sử dụng cùng `return 400;`, tránh những cấu hình `if` phức tạp có tác dụng phụ; ở đây chỉ dùng để từ chối sớm.
4. `location /files/` nhận request hợp lệ và chuyển nguyên request target sang backend qua `proxy_pass` không có thành phần URI.
5. Backend phải **tiếp tục** xác thực người dùng, xác định document ID, kiểm tra quyền và xử lý file an toàn.

Cấu hình minh họa này chỉ phục vụ hostname/cổng chuyên dùng cho API tải file. Nếu cùng `server` còn có `/health`, `/metrics` hoặc các route khác, điều kiện ở cấp `server` cần được thiết kế lại để không chặn chúng; không sao chép nguyên quy tắc này vào một virtual host tổng hợp mà chưa kiểm tra đường đi.

**Không phụ thuộc vào việc viết danh sách những chuỗi “độc hại” đơn lẻ.** Quy tắc trên chỉ cho phép những đường dẫn đáp ứng hợp đồng; vì vậy cả dạng `%2f`, `%2F`, `%252f`, `/%2e` đều bị từ chối mà không phải duy trì từng biến thể trong regex.

### 5.2. Nếu endpoint cần đường dẫn phân cấp

Ví dụ `/images/2026/12/banner.png` là URI hợp lệ trong nhiều ứng dụng và không đáp ứng regex ID ở trên. Khi yêu cầu là đường dẫn phân cấp, nên:

1. Quy định tập ký tự, độ dài và số segment hợp lệ.
2. Xác định cách xử lý percent-encoding, Unicode và phân cách path.
3. Chuẩn hóa một cách nhất quán; từ chối đầu vào gây nhầm lẫn giữa các tầng nếu không có lý do nghiệp vụ để cho phép.
4. Đảm bảo logic xác thực dùng **cùng danh tính tài nguyên** với logic phục vụ file.
5. Kiểm tra file cuối thực sự nằm trong root được phép, cân nhắc symlink và các trường hợp thay đổi file đồng thời.
6. Kiểm thử các dạng chồng chéo (slash kép, dot-segment, encoding nhiều tầng) qua proxy và backend.

Nên ưu tiên những URL có **opaque ID** thay cho path hệ thống tệp do client cung cấp nếu ứng dụng không thật sự cần biểu diễn cây thư mục.

## 6. Open redirect: chuyển hướng đến đích do client chọn

**Open redirect** là tình trạng ứng dụng/proxy trả redirect HTTP để trình duyệt truy cập một URL mà người dùng gọi API có thể điều khiển ngoài phạm vi cho phép. Ví dụ kẻ tấn công gửi đường dẫn thuộc tên miền đáng tin, nhưng nó chuyển người nhận sang tên miền giả mạo.

Một phản hồi redirect điển hình:

```http
HTTP/1.1 302 Found
Location: https://attacker.example/phishing
```

Trình duyệt sẽ phân giải `Location` và có thể gửi request mới đến đích đó. Trong các luồng đăng nhập/OAuth, SSO, thanh toán hoặc liên kết trong email, open redirect có thể góp phần vào lừa đảo, rò rỉ dữ liệu URL hoặc làm hỏng ràng buộc redirect URI. Mức độ tác động phụ thuộc ngữ cảnh; bản thân redirect không tự cấp quyền truy cập tài nguyên bảo vệ.

### 6.1. Cấu hình không an toàn: dùng trực tiếp tham số query

```nginx
# KHÔNG DÙNG: đích redirect do client tự cung cấp.
location = /go {
    return 302 $arg_next;
}
```

Client có thể gọi:

```text
/go?next=https://attacker.example/phishing
```

Nếu cấu hình tạo header `Location` từ biến ấy, client có thể nhận redirect tới tên miền bên ngoài. Không có cơ sở để coi `$arg_next` là URL tin cậy chỉ vì nó nằm trong query của một đường dẫn nội bộ.

Ngoài URL tuyệt đối `https://...`, cần hiểu các biến thể:

| Giá trị do client cung cấp | Tại sao cần cảnh giác |
| --- | --- |
| `https://attacker.example/a` | URL tuyệt đối ngoài miền cho phép |
| `http://attacker.example/a` | Chuyển sang HTTP không mã hóa và khác origin |
| `//attacker.example/a` | URL tham chiếu theo scheme; trình duyệt có thể chuyển sang host bên ngoài |
| `\\attacker.example\a` | Dấu backslash có thể được một số trình phân tích URL xử lý như dấu slash trong các ngữ cảnh nhất định |
| `%2F%2Fattacker.example` | Có thể biến thành `//attacker.example` khi qua một lần giải mã ở tầng khác |
| `https://trusted.example.test.attacker.example/` | Bắt đầu bằng chuỗi giống miền tin cậy nhưng host thật khác |
| `https://trusted.example.test@attacker.example/` | Phần trước `@` là userinfo; host đích vẫn là `attacker.example` |
| `https://attacker.example#trusted.example.test` | Chuỗi sau `#` là fragment, không thay đổi host đích |
| `javascript:...` hoặc scheme không mong muốn | Không được chấp nhận làm redirect target; cách client xử lý tùy ngữ cảnh |

Không phải mọi chuỗi sẽ được Nginx hoặc trình duyệt chấp nhận theo cùng một cách. Mục tiêu kiểm thử là **đích cuối sau khi client phân giải URL**, không chỉ so sánh ký tự thô của tham số.

### 6.2. Dùng `$host` hoặc `X-Forwarded-Host` thiếu kiểm soát

Cấu hình dưới đây cũng cần xem xét:

```nginx
# RỦI RO: hostname trong redirect có thể dựa vào đầu vào không đáng tin.
return 301 https://$host$request_uri;
```

Trong các tình huống virtual host được chọn làm default hoặc có cấu hình chấp nhận nhiều tên miền, `$host` có thể phản ánh tên host do client đưa đến. Kẻ tấn công có thể thử Host tùy ý để khiến hệ thống sinh URL chuyển hướng khác mong muốn. `$http_host` và các header `X-Forwarded-Host` càng cần quy tắc nguồn tin cậy và validation rõ ràng.

**Khuyến nghị:** với chuyển hướng đến tên miền chuẩn, sử dụng **hostname cố định do hệ thống quản lý**:

```nginx
# Đích có origin cố định, không lấy hostname từ request.
location = /old-login {
    return 301 https://app.example.test/login;
}
```

Nếu cần redirect sang nhiều host thật sự hợp lệ, phải có allowlist tên miền/origin chặt chẽ do hệ thống sở hữu, phân tích URL theo quy tắc chuẩn và kiểm tra lại ở nơi phát redirect. Tránh kiểm tra kiểu chuỗi chứa `example.test` hoặc bắt đầu bằng `https://example.test` vì dễ bỏ sót hostname giả mạo.

## 7. Giải pháp ưu tiên: đích redirect cố định theo token

Khi sản phẩm chỉ cần chuyển đến một số trang đã định, **không nhận URL tùy ý**. Client gửi một token có nghĩa nghiệp vụ, ví dụ `dashboard` hoặc `help`; server ánh xạ token ấy tới URL đầy đủ do cấu hình sở hữu.

```nginx
# Đặt trong http { ... }, không đặt map trong location.
map $arg_to $safe_redirect_target {
    default   https://app.example.test/;
    dashboard https://app.example.test/dashboard;
    help      https://app.example.test/help;
}

server {
    listen 8081;
    server_name app.example.test;

    location = /go {
        return 302 $safe_redirect_target;
    }

    location / {
        return 404;
    }
}
```

Cách hoạt động:

- `/go?to=dashboard` → `Location: https://app.example.test/dashboard`.
- `/go?to=help` → `Location: https://app.example.test/help`.
- `/go?to=https://attacker.example/` → **giá trị mặc định** `https://app.example.test/`.
- `/go?to=//attacker.example` → **giá trị mặc định**.
- `/go` không có `to` → **giá trị mặc định**.

Chính sách này không phải regex “đoán URL an toàn”; nó ánh xạ những token được kiểm soát tới một số **URL hằng số**. Giá trị query không được ghép trực tiếp vào header `Location`, nên các dạng mã hóa, ký tự phân cách và host giả mạo không tạo ra đích ngoài allowlist.

**Chú ý nghiệp vụ:** `map` so khớp các khóa chuỗi theo quy tắc của Nginx; hãy định nghĩa token rõ ràng và kiểm thử cả giá trị trống, ký tự hoa/thường, lặp query key và mã hóa query. Nếu ứng dụng bắt buộc phân biệt chính xác từng byte hoặc cần kiểm soát token theo người dùng, triển khai validation ở backend thay vì suy đoán từ `$arg_to`.

### 7.1. Nếu bắt buộc chấp nhận URL tự do từ client

Đây là bài toán khó hơn; nên để một thành phần chuyên trách phân tích URL theo chuẩn và có cùng cách phân giải như client. Các yêu cầu tối thiểu gồm:

1. **Xác định loại đích được cho phép:** tốt nhất là route nội bộ hoặc một tập origin chuẩn xác; tránh chấp nhận URL bất kỳ.
2. **Phân tích URL thành phần:** scheme, hostname (kể cả dạng IDN/punycode), port, username/password, path, query; chỉ cho phép scheme cần thiết, thường là HTTPS cho external target.
3. **So khớp hostname/origin chính xác** hoặc kiểm tra ranh giới subdomain đúng cách. `example.test.attacker.example` không phải subdomain của `example.test`.
4. **Xử lý tham chiếu tương đối:** `//host`, backslash, dấu chấm, percent-encoding và Unicode theo chính sách nhất quán, không kiểm tra một chuỗi rồi phát một chuỗi được diễn giải khác.
5. **Giới hạn chuyển hướng trung gian:** một URL thuộc allowlist có thể bản thân trả redirect tới nơi khác; nếu yêu cầu bảo mật đích cuối, phải xem xét chuỗi redirect.
6. **Không đưa token nhạy cảm vào URL:** đặc biệt trong các flow SSO/OAuth, phải dùng `redirect_uri` đã đăng ký và so khớp chính xác theo quy định của giao thức/nhà cung cấp định danh.

Nếu không cần một URL tự do như vậy, bảng token ở phần 7 giảm đáng kể các trường hợp phải kiểm tra.

### 7.2. `return`, `rewrite` và redirect từ backend

Redirect có thể xuất hiện ở nhiều nơi:

```nginx
# Chuyển hướng cố định bằng return.
location = /old {
    return 301 https://app.example.test/new;
}

# Một ví dụ rewrite chuyển hướng với đích cố định.
rewrite ^/legacy/orders$ /orders permanent;
```

`return 301/302/307/308` tạo phản hồi chuyển hướng theo ngữ cảnh. `rewrite ... permanent` thường tạo 301; `rewrite ... redirect` thường tạo 302 khi replacement là redirect tương ứng. `rewrite ... last` và `rewrite ... break` lại phục vụ quá trình xử lý/đổi URI trong Nginx, không nên đánh đồng với redirect trình duyệt.

Các nguồn redirect khác cần kiểm toán:

- **Upstream application:** backend trả `Location` do tham số `next`, `returnTo` hoặc `redirect_uri`; Nginx chỉ proxy response vẫn có thể khiến client nhận open redirect.
- **`proxy_redirect`:** Nginx có thể sửa các header `Location`/`Refresh` của response upstream theo quy tắc cấu hình. Kiểm tra quy tắc rewrite header, không chỉ request URI.
- **Chuyển HTTP → HTTPS:** nếu dùng biến hostname không tin cậy, redirect có thể phản ánh host giả.
- **Redirect tự động khi thêm dấu `/`:** một số prefix `location` được cấu hình với `proxy_pass` và dạng URI nhất định có thể khiến Nginx trả 301 thêm dấu slash khi client gọi thiếu slash; kiểm tra header `Location` và tên host được dùng.
- **Ứng dụng phía sau OAuth/login/logout:** sau khi Nginx proxy xong, backend có thể thực hiện redirect riêng.

**Không thể kết luận “không có open redirect” chỉ bằng cách xem một directive `return`.** Hãy quan sát phản hồi `Location` từ toàn bộ chuỗi và trách nhiệm của các tầng.

## 8. Ví dụ cấu hình lab: kiểm soát path và redirect cùng lúc

Đây là cấu hình đầy đủ để minh họa hai chính sách độc lập. Backend file server ở `127.0.0.1:9000` phải được khởi động riêng nếu muốn thử request thành công; request bị từ chối và redirect có thể kiểm chứng không cần backend.

```nginx
# nginx.conf cho lab. Đường dẫn log, quyền và mô-đun phụ thuộc máy.
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # Chỉ /files/{opaque_id}, không query, không ký tự %.
    map $request_uri $download_uri_allowed {
        default 0;
        ~^/files/[A-Za-z0-9_-]+$ 1;
    }

    # Dùng token để chọn URL đích do server sở hữu.
    map $arg_to $safe_redirect_target {
        default   https://app.example.test/;
        dashboard https://app.example.test/dashboard;
        help      https://app.example.test/help;
    }

    upstream file_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name download.example.test;

        # Trả lỗi trước khi định tuyến nếu request target
        # không thỏa hợp đồng endpoint duy nhất trên host này.
        if ($download_uri_allowed = 0) {
            return 400;
        }

        location /files/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://file_backend;
        }
    }

    server {
        listen 8081;
        server_name app.example.test;

        location = /go {
            return 302 $safe_redirect_target;
        }

        location / {
            return 404;
        }
    }
}
```

**Các giả định rõ ràng:**

- Đây là một tệp cấu hình chính độc lập trong lab. Nếu máy đã có `nginx.conf`, không dán thêm khối `events`/`http` vào bên trong khối `http` hiện hữu. Hãy đưa `map` và `upstream` vào đúng context, `server` vào `http`.
- Port 8080 và 8081 không mã hóa TLS; có thể thử local trước. Khi triển khai HTTPS, cần bổ sung `listen 443 ssl`, chứng chỉ, kiểm thử SNI, cổng và DNS phù hợp.
- API tải file **chưa có xác thực/ủy quyền** trong ví dụ. Dù path hợp lệ, backend vẫn phải kiểm tra quyền đọc tài liệu và đảm bảo file mapping an toàn.
- Quy tắc file chỉ cho phép ID theo hợp đồng. Nếu cần file tên dạng `report.pdf`, có query string, hoặc thêm route `/health`, phải mở rộng hợp đồng một cách có chủ đích.
- `if` ở server chỉ dùng để `return` (cách dùng đơn giản); tránh nhét rewrite phức tạp, proxy hoặc nhiều tác dụng phụ vào các khối `if` tùy tiện.
- `server_name` dùng cho chọn virtual host, nhưng trong lab một `server` có thể là default cho cổng nếu không có server khác. Ở sản xuất, cần quy định hành vi với Host lạ và ràng buộc HTTPS theo thiết kế.

### 8.1. Kiểm tra cú pháp trước khi chạy

```bash
# Dùng bản Nginx và tệp cấu hình thực tế trên máy lab.
sudo nginx -t

# Chỉ khi kiểm tra thành công mới áp dụng:
sudo nginx -s reload
```

`nginx -t` chỉ kiểm tra cấu hình/tài nguyên mà Nginx có thể kiểm tra khi tải file, **không chứng minh** đường dẫn được từ chối đúng cách hay endpoint backend hoạt động. Vì vậy phải gửi các request thực tế bên dưới.

## 9. Bộ kiểm thử đường dẫn mã hóa bằng curl

`curl` có thể chuẩn hóa một số dot-segment trước khi gửi request. Khi thử những chuỗi có `..`, dùng `--path-as-is` để giữ request path như được chỉ định nhằm quan sát Nginx và backend xử lý nó thế nào.

### 9.1. Kiểm thử endpoint file

```bash
# Hợp lệ về cú pháp: request sẽ được chuyển tới backend.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/files/report-2026'

# Slash được mã hóa: bị từ chối bởi allowlist.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/files/report%2F2026'

# Dot-segment dạng percent-encoding: bị từ chối.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/files/%2e%2e%2fprivate'

# Double-encoding: bị từ chối.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/files/%252e%252e%252fsecret'

# Prefix /files bị mã hóa, không đúng cú pháp yêu cầu.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/%66iles/report-2026'

# Query cũng bị từ chối theo hợp đồng lab.
curl --path-as-is -i \
  -H 'Host: download.example.test' \
  'http://127.0.0.1:8080/files/report-2026?download=1'
```

Kết quả kỳ vọng: các request không khớp hợp đồng phải bị chặn, thông thường là HTTP 400 do điều kiện `return 400` hoặc từ chối sớm bởi HTTP parser nếu request bất thường. Request `/files/report-2026` đi tới upstream; mã phản hồi thực tế tùy backend. **Không lấy 200 làm điều kiện duy nhất:** cần xác minh backend nhận đúng ID và không trả nội dung của tài nguyên ngoài phạm vi.

### 9.2. Thử các biến thể bổ sung

Nên mở rộng ma trận thử nghiệm với:

```text
/files//report
/files/./report
/files/../private
/files/%2Freport
/files/%5Creport
/files/%00report
/files/report%252F2026
/files/Report-2026
/files/report-2026/
/files/report-2026?x=1
/files/report-2026%3Fadmin=true
```

Trong lab, tất cả trừ những đường dẫn đúng `/files/{ID}` phải bị từ chối theo hợp đồng. Riêng `/files/Report-2026` hợp lệ theo regex vì có chữ hoa, còn việc có thật tài liệu đó hay không là trách nhiệm backend.

Hãy lưu HTTP status, `Location` nếu có, log Nginx, route được chọn và path mà ứng dụng nhận. Nếu request không đi tới Nginx do client/proxy phía trước xử lý khác, kết luận cần nêu chính xác **lớp nào** đã ngăn nó.

## 10. Bộ kiểm thử redirect và header Location

Không dùng tùy chọn `-L` trong lần kiểm thử đầu tiên: ta muốn xem `Location` của **phản hồi đầu tiên**, không tự động đi theo redirect đến một host bất kỳ.

```bash
# Đích hợp lệ.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8081/go?to=dashboard'

# Đích ngoài danh sách: phải trở về đích mặc định.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8081/go?to=https://attacker.example/phishing'

# Protocol-relative URL: phải trở về đích mặc định.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8081/go?to=//attacker.example'

# Dạng mã hóa của //: cũng không thể khớp token hợp lệ.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8081/go?to=%2F%2Fattacker.example'

# Thiếu tham số: trở về đích mặc định.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8081/go'
```

Với cấu hình lab, mã trạng thái dự kiến là **302**. Header `Location` phải nằm trong hai URL được cho phép và trang mặc định: `https://app.example.test/dashboard`, `https://app.example.test/help` hoặc `https://app.example.test/`. Không được thấy `attacker.example` trong host đích.

Nếu cần kiểm thử redirect HTTPS và SNI trên một IP cụ thể, dùng `curl --resolve` với đúng hostname và port; tránh dùng `-k` như cách hợp thức hóa chứng chỉ sai.

### 10.1. Ma trận kiểm thử ngắn

| Đầu vào | Quyết định mong muốn | Bằng chứng cần lưu |
| --- | --- | --- |
| `/files/ABC_123` | Chuyển tới file backend | Request tới backend, ID `ABC_123` |
| `/files/a%2Fb` | Từ chối | HTTP 400 hoặc parser từ chối sớm |
| `/files/%252e%252e%252fsecret` | Từ chối | Không có request truy cập secret ở backend |
| `/files/report.pdf` | Từ chối theo hợp đồng lab | HTTP 400 |
| `/go?to=help` | Redirect sang trang help cố định | 302 + `Location: https://app.example.test/help` |
| `/go?to=https://attacker.example` | Redirect về trang mặc định | 302 + `Location: https://app.example.test/` |
| `/go?to=//attacker.example` | Redirect về trang mặc định | Không có Location ngoài allowlist |

Đường dẫn còn phải được thử bằng chính client, load balancer và API Gateway đang dùng ở môi trường thực. `curl --path-as-is` giúp kiểm soát request trong lab, nhưng không mô phỏng hoàn toàn mọi hành vi của trình duyệt hoặc CDN.

## 11. Quan sát log để xác định chỗ diễn giải khác nhau

Một lỗi thường khó phân biệt là “Nginx thấy path nào?” và “backend nhận path nào?”. Có thể cấu hình log riêng, trong `http`:

```nginx
log_format uri_audit escape=json
    '{"request":"$request",'
    '"raw_uri":"$request_uri",'
    '"normalized_uri":"$uri",'
    '"status":"$status",'
    '"location":"$sent_http_location",'
    '"upstream":"$upstream_addr"}';

# Chỉ bật trên môi trường kiểm thử hoặc theo chính sách logging đã duyệt.
access_log /var/log/nginx/uri-audit.log uri_audit;
```

Ý nghĩa:

- `$request_uri` giúp thấy request-target gốc, gồm query.
- `$uri` cho biết URI đã chuẩn hóa **ở thời điểm log**, có thể đã đổi qua rewrite/internal redirect.
- `$sent_http_location` giúp kiểm tra header Location thực sự Nginx gửi cho client.
- `$upstream_addr` cho biết địa chỉ upstream mà Nginx đã kết nối, nếu có.

**Cảnh báo dữ liệu:** query string và header redirect có thể chứa token, thông tin cá nhân hoặc dữ liệu nhạy cảm. Không bật log chi tiết ở sản xuất vô thời hạn hoặc xuất log thô cho bên không có quyền. `escape=json` hỗ trợ ghi giá trị trong chuỗi JSON an toàn về mặt ký tự, **không che giấu bí mật**. Khi làm việc với dữ liệu thật, cần chọn trường log tối thiểu, làm sạch và giới hạn quyền truy cập.

Để chẩn đoán, nên đối chiếu thêm access log ứng dụng: URI mà backend router nhận, giá trị ID sau khi framework parse, tài nguyên cuối cùng được truy xuất và kết quả kiểm tra quyền. Nếu hai tầng nhìn thấy URI khác nhau, hãy xác định **chỗ giải mã hoặc rewrite** thay vì thêm regex ngẫu nhiên.

## 12. Các tình huống sai và cách xử lý

| Hiện tượng | Nguyên nhân cần điều tra | Hướng xử lý |
| --- | --- | --- |
| Request `/files/a%2Fb` vào được route khác dự kiến | Nginx chuẩn hóa path hoặc backend giải mã thêm | So sánh `$request_uri`, `$uri`, URI upstream, path framework |
| 404 sau khi đổi `proxy_pass` | Dấu `/` ở URL upstream làm thay đổi URI forwarded | Kiểm tra prefix replacement và ví dụ path cụ thể |
| Gọi `/files/../admin` vẫn trả trang admin | Nhiều lớp canonicalize khác nhau hoặc điều kiện bảo vệ chỉ xét raw prefix | Định nghĩa chính sách ở biên và xác thực quyền tại tài nguyên đích |
| Request chứa `%252f` đi qua bộ lọc cấm `%2f` | Double-encoding qua hai tầng xử lý | Dùng allowlist hợp đồng, kiểm thử multi-decode |
| `/go?next=https://attacker.example` redirect sang website khác | Dùng trực tiếp đầu vào trong `return`, `rewrite` hoặc backend | Đổi sang token/allowlist và kiểm tra Location cuối |
| Redirect đúng trên một host nhưng sai khi gửi Host khác | Xây Location từ `$host`, `$http_host` hoặc forwarded host chưa xác minh | Dùng origin cố định, kiểm soát virtual host và trusted proxy |
| Redirect sang trang hợp lệ rồi lại chuyển tiếp ra ngoài | Đích trung gian cũng có open redirect | Kiểm tra chuỗi redirect và trách nhiệm của đích trung gian |
| API tải file hợp lệ về mặt regex nhưng người dùng lấy tài liệu khác | Quyền trên document ID không được xác thực ở backend | Kiểm tra quyền theo tài nguyên, không chỉ kiểm tra URI |

**Nginx không thay thế kiểm tra quyền theo đối tượng tại backend.** Ở lớp reverse proxy, bộ lọc URL giúp giảm sự nhập nhằng và loại bỏ request sai hợp đồng. Ứng dụng mới là nơi biết document nào thuộc người dùng nào, tài nguyên nào được chia sẻ và đối tượng nào được phép tải.

## 13. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A: phân biệt raw và normalized URI

Giả sử client gửi:

```text
GET /files/a%2Fb?mode=preview HTTP/1.1
```

Hãy trả lời:

1. `$request_uri` và `$uri` khác nhau ở đâu?
2. `location /files/` được chọn dựa trên phiên bản nào?
3. Vì sao hai cấu hình `proxy_pass http://backend;` và `proxy_pass http://backend/;` có thể gửi path khác nhau?
4. Nếu ứng dụng quản lý tài liệu theo ID, tại sao không nên tự động coi `a/b` và `a%2Fb` là một ID?

**Đáp án định hướng:** `$request_uri` giữ request URI ban đầu và query, còn `$uri` là URI đã chuẩn hóa hiện tại không gồm query. Location khớp trên URI chuẩn hóa. `proxy_pass` có thành phần URI sẽ áp quy tắc thay prefix và dùng URI chuẩn hóa; không có phần URI thường chuyển request-target gốc khi request chưa bị rewrite. ID phải có hợp đồng biểu diễn duy nhất để tránh hai lớp hiểu tài nguyên khác nhau.

### Bài tập B: sửa open redirect

Đoạn sau thiếu an toàn:

```nginx
location = /continue {
    return 302 $arg_next;
}
```

Yêu cầu: client được phép chọn **chỉ một trong hai đích** `/dashboard` hoặc `/help` trên `https://app.example.test`; mọi đầu vào khác về trang chủ.

Một lời giải:

```nginx
# Trong http:
map $arg_page $safe_target {
    default   https://app.example.test/;
    dashboard https://app.example.test/dashboard;
    help      https://app.example.test/help;
}

# Trong HTTP server:
location = /continue {
    return 302 $safe_target;
}
```

Đừng đặt `map` bên trong `server` hoặc `location`; nó thuộc context `http`. Thử `?page=dashboard`, `?page=//attacker.example`, `?page=https://attacker.example` và không có `page`; kiểm tra `Location` ở response đầu tiên.

### Bài tập C: phát hiện cấu hình chỉ chặn một biến thể

Đoạn dưới cố chặn chuỗi traversal:

```nginx
# KHÔNG DÙNG như cơ chế bảo vệ duy nhất.
if ($request_uri ~ "\.\./") {
    return 403;
}
```

Hãy chỉ ra ít nhất ba lý do chưa đủ.

**Gợi ý đáp án:** (1) encoded dot hoặc slash có thể che `../` trong raw URI; (2) double-encoding tạo đường dẫn nguy hiểm sau nhiều lần decode; (3) regex không giải quyết đường dẫn cuối, symlink và quyền truy cập ở backend; (4) vị trí áp dụng kiểm tra có thể khác với vị trí Nginx/framework xử lý URI; (5) các ký tự phân cách được một số hệ thống diễn giải khác nhau.

### Bài tập D: xây ma trận kiểm thử

Thiết kế tối thiểu tám test cho endpoint `GET /files/{id}` gồm đường dẫn hợp lệ, encoded slash viết hoa/thường, encoded dot, double-encoding, dấu slash kép, query string và prefix bị mã hóa. Ghi:

- Request target chính xác được gửi.
- Status do Nginx trả.
- URI ở backend (nếu request đi qua).
- Tài nguyên mà backend tìm cách truy xuất.
- Kết quả quyền truy cập.
- Kết luận: phù hợp hay vi phạm hợp đồng.

**Điều kiện hoàn thành:** không có đầu vào sai hợp đồng được dẫn đến một tài liệu ngoài quyền; redirect (nếu có) phải nằm trong tập đích được định nghĩa.

## 14. Checklist trước khi áp dụng ở hệ thống thật

- [ ] Đã xác định hợp đồng path của từng endpoint và những dạng percent-encoding thật sự cần hỗ trợ.
- [ ] Đã biết Nginx kiểm tra `$request_uri`, `$uri` và backend nhận request target nào.
- [ ] Các policy ở proxy và backend dựa trên cùng danh tính tài nguyên; backend luôn xác thực quyền truy cập.
- [ ] Các dạng `%2F`, `%2E`, `%5C`, `%25`, dot-segment, slash kép và double-encoding được đưa vào test.
- [ ] Các redirect từ `return`, `rewrite`, backend, `proxy_redirect` và chuyển HTTP → HTTPS đều đã được rà soát.
- [ ] Mọi redirect dựa trên đầu vào client dùng token cố định hoặc allowlist đã chuẩn hóa; không sử dụng hostname/URL tùy ý.
- [ ] Đã chạy `nginx -t`, reload có kiểm soát, thử request bằng `curl --path-as-is` và xem header `Location`.
- [ ] Nếu có CDN, API Gateway, Ingress Controller hoặc Service Mesh, đã thử chuỗi request xuyên suốt các tầng.
- [ ] Log kiểm thử đủ để xác định chỗ đổi URI nhưng không lưu token hoặc dữ liệu nhạy cảm trái quy định.

---

### Ghi nhớ

**URI mà client gửi, URI Nginx dùng để chọn `location` và URI backend dùng để tìm tài nguyên có thể khác nhau.** Percent-encoding, dot-segment, slash kép và giải mã nhiều lần làm cho phép kiểm tra chuỗi đơn giản trở nên thiếu tin cậy. Hãy dùng hợp đồng URI rõ ràng, cho phép đúng những biểu diễn cần thiết và kiểm tra quyền tại nơi xử lý tài nguyên.

Đối với redirect, **không đưa tham số URL do client kiểm soát trực tiếp vào `Location`**. Khi chỉ cần một số trang, ánh xạ token sang những URL cố định là cách dễ kiểm chứng. Sau cùng, luôn kiểm thử path và redirect ở cấp HTTP thực tế, vì `nginx -t` chỉ xác nhận tính hợp lệ của cấu hình, không xác nhận an toàn của các đường đi và đích chuyển hướng.
