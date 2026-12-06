# Phục vụ nội dung nội bộ qua internal và X-Accel-Redirect

Một ứng dụng có các báo cáo, hóa đơn hoặc tệp đính kèm chỉ người dùng đã đăng nhập mới được tải. Nếu ứng dụng tự đọc từng tệp rồi gửi toàn bộ byte qua worker, việc tải tệp lớn sẽ chiếm tài nguyên ứng dụng và làm tăng độ trễ. Nginx có thể đảm nhận phần truyền file sau khi ứng dụng đã xác thực người dùng và quyết định tệp nào được phép tải.

Cơ chế thường dùng là **internal location kết hợp header `X-Accel-Redirect`**. Ứng dụng trả về một URI nội bộ trong response header. Nginx thực hiện internal redirect tới location được đánh dấu `internal`, ánh xạ URI đó vào file trên đĩa và phục vụ file trực tiếp. Người dùng vẫn gọi URL tải ban đầu; URI nội bộ và đường dẫn filesystem không cần được công khai.

Bài thuộc chương **Nội dung tĩnh** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Trọng tâm ở đây là **cách bảo vệ file tĩnh trong vùng lưu trữ riêng, dùng `internal` để giới hạn đường truy cập và dùng `X-Accel-Redirect` để Nginx gửi file sau khi backend đã cấp quyền**.

Sau khi học, bạn có thể:

- Giải thích internal request và internal redirect trong Nginx.
- Phân biệt `internal` với cơ chế xác thực/ủy quyền người dùng.
- Mô tả luồng ứng dụng trả `X-Accel-Redirect` và Nginx phục vụ file.
- Cấu hình `location` nội bộ với `alias` hoặc `root`.
- Phân biệt URI nội bộ với đường dẫn file trên filesystem.
- Thiết kế ánh xạ file ID an toàn và tránh path traversal.
- Điều khiển `Content-Type`, `Content-Disposition`, cache, rate limit và byte range.
- Kiểm tra quyền đọc file, symlink, SELinux/AppArmor và quyền truy cập trực tiếp.
- Quan sát internal redirect qua access/error log và kiểm tra bằng `curl`.
- Xây dựng lab tải file riêng tư mà ứng dụng không phải tự truyền nội dung file.

## 1. Bài toán phục vụ file riêng tư

Giả sử ứng dụng có URL công khai:

```text
GET https://files.example.test/download/INV-2026-0042
```

Người dùng yêu cầu tải hóa đơn có mã `INV-2026-0042`. Ứng dụng cần kiểm tra:

1. Người dùng đã xác thực chưa?
2. Người dùng có quyền xem hóa đơn này không?
3. Hóa đơn có tồn tại và đang ở trạng thái được phép tải không?
4. File thực tế tương ứng nằm ở đâu trong vùng lưu trữ riêng?
5. Tên file, loại nội dung và chính sách cache nào cần gửi cho client?

Nếu hợp lệ, ứng dụng có thể trả response như sau:

```http
HTTP/1.1 200 OK
X-Accel-Redirect: /_protected/invoices/2026/INV-2026-0042.pdf
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice-0042.pdf"
Cache-Control: private, no-store
```

Nginx nhận `X-Accel-Redirect`, chuyển request nội bộ sang URI `/_protected/invoices/2026/INV-2026-0042.pdf` rồi tìm file trong vùng lưu trữ được cấu hình. Ứng dụng chỉ quyết định quyền và file cần phục vụ; Nginx thực hiện truyền byte file.

### 1.1. Luồng xử lý tổng thể

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant N as Nginx
    participant A as Ứng dụng
    participant F as Vùng file riêng
    U->>N: GET /download/INV-2026-0042
    N->>A: Proxy request + thông tin xác thực
    A->>A: Xác thực và kiểm tra quyền file
    A->>A: Tra cứu ID thành đường dẫn lưu trữ đã kiểm soát
    A-->>N: 200 + X-Accel-Redirect: /_protected/...
    Note over N: Internal redirect tới location internal
    N->>F: Mở file trong storage root
    F-->>N: File bytes
    N-->>U: File response
```

Người dùng không được gọi trực tiếp URI nội bộ. Họ chỉ gọi endpoint công khai `/download/...`; backend quyết định có trả `X-Accel-Redirect` hay không.

### 1.2. Vì sao không để thư mục riêng trong web root?

Nếu đặt file nhạy cảm dưới document root công khai, người dùng có thể thử đoán URL và tải file mà không đi qua bước authorization của ứng dụng.

Ví dụ đường dẫn không nên public:

```text
/var/www/html/private/invoices/INV-2026-0042.pdf
```

Thay vào đó, đặt file ngoài document root:

```text
/srv/app-private/invoices/2026/INV-2026-0042.pdf
```

Nginx worker có quyền đọc vùng lưu trữ này, còn URL public không ánh xạ trực tiếp vào đó. Internal location chỉ là đường truy cập nội bộ được cấu hình để phục vụ file sau khi ứng dụng cho phép.

### 1.3. Những thành phần có trách nhiệm khác nhau

| Thành phần | Trách nhiệm |
| --- | --- |
| Ứng dụng | Xác thực, kiểm tra quyền, tra cứu file ID và quyết định file được tải |
| Header `X-Accel-Redirect` | Yêu cầu Nginx internal redirect tới URI đích |
| `location` có `internal` | Chỉ cho phép request nội bộ đi vào vùng phục vụ file |
| `alias` hoặc `root` | Ánh xạ URI sang đường dẫn filesystem |
| Nginx static file handler | Đọc và truyền file, hỗ trợ các hành vi HTTP phù hợp |
| Filesystem/OS | Bảo vệ quyền đọc, quyền traverse thư mục và tính toàn vẹn file |

Không thành phần nào thay thế hoàn toàn trách nhiệm của thành phần khác. `internal` không xác thực người dùng, và việc file nằm ngoài web root không tự bảo đảm backend đã kiểm tra quyền đúng.

## 2. Internal request và directive internal

Directive `internal` chỉ được đặt trong `location` của HTTP core module:

```nginx
location /_protected/ {
    internal;
}
```

Khi một client bên ngoài gửi request trực tiếp tới URI thuộc location này, Nginx trả về **404 Not Found**. Với request nội bộ, Nginx cho phép xử lý location đó.

Các trường hợp tạo internal request gồm:

- Request được chuyển nội bộ bởi `error_page`.
- Request được xử lý qua `index`, `random_index` hoặc `try_files`.
- Request được chuyển bởi directive `rewrite`.
- Request được chuyển bởi header `X-Accel-Redirect` từ upstream.
- Một số subrequest nội bộ như `auth_request`, `mirror`, SSI hoặc module liên quan.

Do đó, `internal` không có nghĩa “chỉ backend A mới truy cập được”. Nó có nghĩa “client không thể truy cập location bằng một request HTTP bên ngoài; các cơ chế internal redirect của Nginx có thể đi vào”.

### 2.1. Truy cập trực tiếp bị từ chối

Với cấu hình:

```nginx
location /_protected/ {
    internal;
    alias /srv/app-private/;
}
```

Client gửi:

```bash
curl -i https://files.example.test/_protected/invoices/2026/INV-2026-0042.pdf
```

Kết quả mong đợi:

```http
HTTP/1.1 404 Not Found
```

404 ở đây là hành vi có chủ đích để không công khai đường truy cập file. Nó không cho biết file có tồn tại hay không; request bên ngoài bị chặn trước khi dùng location phục vụ file.

### 2.2. Internal redirect không phải HTTP redirect

Internal redirect diễn ra bên trong Nginx. Browser không nhận response `301`, `302`, `307` hoặc `308` để đổi URL.

| Đặc điểm | Internal redirect | HTTP redirect |
| --- | --- | --- |
| Ai thực hiện? | Nginx bên trong quá trình xử lý request | Client/browser theo response |
| Header thường gặp | `X-Accel-Redirect` từ upstream | `Location` |
| Browser đổi URL? | Không | Có thể đổi URL theo status |
| Client gửi request mới? | Không cần một round trip mới tới URL khác | Có request mới theo redirect |
| Có thể vào `location internal`? | Có | Request bên ngoài tới URI nội bộ vẫn bị 404 |

Ví dụ `X-Accel-Redirect: /_protected/file.pdf` không làm browser hiển thị `/_protected/file.pdf`. Browser vẫn ở URL công khai ban đầu như `/download/INV-2026-0042`.

### 2.3. Giới hạn vòng lặp internal redirect

Nginx giới hạn số lần internal redirect trong một request; nếu vượt giới hạn, request kết thúc với lỗi 500. Điều này giúp tránh cấu hình tự chuyển qua lại giữa các location vô hạn.

Một số nguyên nhân tạo vòng lặp:

- Backend luôn trả cùng `X-Accel-Redirect` tới location lại proxy về backend đó.
- `error_page` chuyển sang URI tiếp tục tạo lỗi giống cũ.
- `try_files` và `rewrite` đưa request qua lại giữa các location.
- Location nội bộ proxy tới upstream, upstream lại trả redirect sai.

Khi gặp lỗi 500 kèm thông báo vượt số lần internal redirection trong error log, hãy vẽ lại chuỗi URI/location và tìm điểm lặp.
## 3. X-Accel-Redirect hoạt động như thế nào?

`X-Accel-Redirect` là một response header đặc biệt mà Nginx HTTP proxy module xử lý từ upstream. Giá trị header là **URI đích cho internal redirect**, không phải đường dẫn filesystem và cũng không phải URL công khai.

Ví dụ:

```http
X-Accel-Redirect: /_protected/reports/2026/report-01.pdf
```

Nginx dùng URI đó để tìm location tương ứng. Nếu location có `internal`, internal request được phép tiếp tục. Sau đó directive `alias` hoặc `root` xác định file trên đĩa.

### 3.1. X-Accel-Redirect được xử lý mặc định

Với HTTP proxy module, Nginx xử lý `X-Accel-Redirect` từ upstream theo mặc định. Các header `X-Accel-*` không được chuyển tiếp ra client theo mặc định.

Directive `proxy_ignore_headers` có thể vô hiệu hóa việc xử lý header đặc biệt:

```nginx
location /legacy-download/ {
    proxy_pass http://application;

    # Không xử lý X-Accel-Redirect từ upstream này.
    proxy_ignore_headers X-Accel-Redirect;
}
```

Chỉ dùng khi endpoint đó không được phép điều khiển internal redirect hoặc khi cần vô hiệu hóa hành vi này theo chính sách. Đừng thêm directive này vào location phục vụ file theo X-Accel-Redirect, vì nó sẽ khiến Nginx bỏ qua lệnh internal redirect.

Phân biệt:

- `proxy_ignore_headers X-Accel-Redirect;` tắt việc Nginx diễn giải header để internal redirect.
- `proxy_hide_header` điều khiển header response nào không được gửi tới client; các header `X-Accel-*` vốn đã bị ẩn mặc định.
- `proxy_pass_header` cho phép chuyển tiếp một header vốn bị ẩn; không cần bật để Nginx xử lý `X-Accel-Redirect`.

### 3.2. Giá trị header phải là URI nội bộ

Đúng:

```http
X-Accel-Redirect: /_protected/reports/report-01.pdf
```

Không đúng cho cơ chế này:

```http
X-Accel-Redirect: /srv/app-private/reports/report-01.pdf
```

Dòng thứ hai là đường dẫn filesystem, không phải URI. Nginx sẽ dùng giá trị header như URI để xử lý location, không hiểu đó là chỉ thị mở một đường dẫn tuyệt đối tùy ý trên đĩa.

Không đặt URL đầy đủ như `https://files.example.test/...` vào header này. Hãy dùng URI nội bộ bắt đầu bằng `/` và được ánh xạ trong cấu hình Nginx.

### 3.3. X-Accel-Redirect không phải cơ chế authorization

Nginx không biết user nào được phép tải invoice hay report. Backend phải xác thực và kiểm tra quyền trước khi trả header.

Nếu backend trả `X-Accel-Redirect` cho một file không được phép, Nginx sẽ phục vụ file đó theo cấu hình. Nếu một upstream không đáng tin có thể tự đặt header này, nó có thể yêu cầu Nginx truy cập các URI nội bộ khác mà Nginx cho phép.

Vì vậy:

- Chỉ tin cậy upstream có quyền cấp đường dẫn file.
- Không chuyển tiếp tùy tiện header do client gửi thành header response.
- Không cho người dùng tự chọn URI nội bộ hoặc filesystem path.
- Phân quyền từng file ở ứng dụng trước khi phát header.
- Hạn chế các internal location có thể được upstream truy cập.
- Dùng các upstream/location tách biệt nếu nhiều ứng dụng có mức tin cậy khác nhau.

## 4. Ánh xạ URI vào file bằng alias và root

Sau khi internal redirect tới URI đích, Nginx cần xác định đường dẫn thực tế trên filesystem. Hai directive phổ biến là `alias` và `root`.

### 4.1. alias thay thế phần URI khớp location

Ví dụ:

```nginx
location /_protected/ {
    internal;
    alias /srv/app-private/;
}
```

URI nội bộ:

```text
/_protected/invoices/2026/INV-2026-0042.pdf
```

Được ánh xạ thành:

```text
/srv/app-private/invoices/2026/INV-2026-0042.pdf
```

Nginx bỏ phần prefix `/_protected/` đã khớp location rồi nối phần còn lại vào đường dẫn alias. Vì vậy dấu slash ở cuối location và alias cần được thiết kế nhất quán.

### 4.2. root nối URI vào document root

Nếu dùng:

```nginx
location /_protected/ {
    internal;
    root /srv/app-private;
}
```

URI:

```text
/_protected/invoices/2026/INV-2026-0042.pdf
```

Được ánh xạ thành:

```text
/srv/app-private/_protected/invoices/2026/INV-2026-0042.pdf
```

`root` nối URI đầy đủ vào root path. Nếu muốn bỏ prefix `/_protected/` khỏi phép ánh xạ, `alias` thường dễ đọc hơn.

### 4.3. So sánh alias và root

| Directive | Cách tạo đường dẫn | Ví dụ URI | File được tìm |
| --- | --- | --- | --- |
| `alias /srv/app-private/;` | Thay prefix location bằng alias path | `/_protected/a/b.pdf` | `/srv/app-private/a/b.pdf` |
| `root /srv/app-private;` | Nối toàn bộ URI vào root path | `/_protected/a/b.pdf` | `/srv/app-private/_protected/a/b.pdf` |

Không dùng chung một ví dụ ánh xạ cho cả hai directive mà không tính phần prefix URI; rất dễ tạo ra đường dẫn thừa hoặc trỏ sai thư mục.

### 4.4. Dấu slash ở cuối location và alias

Cấu hình điển hình:

```nginx
location /_protected/ {
    internal;
    alias /srv/app-private/;
}
```

Với prefix location có dấu slash cuối, alias cũng nên có dấu slash cuối để phần URI còn lại được nối chính xác. Nếu location không có slash cuối hoặc dùng regex location, quy tắc alias có thể khác; cần kiểm tra cấu hình cụ thể và biến `$request_filename` trong môi trường thử nghiệm.

### 4.5. Named location có thể dùng internal redirect khác

Nginx cũng hỗ trợ named location, ví dụ `@private_file`, thường dùng trong `error_page` hoặc các luồng nội bộ. Tuy nhiên `X-Accel-Redirect` được mô tả theo URI; để phục vụ file, dùng URI rõ ràng như `/_protected/...` sẽ dễ kiểm tra và ít gây nhầm hơn.
## 5. Thiết kế URI nội bộ an toàn

Không nên để client gửi một đường dẫn file tùy ý rồi ghép trực tiếp vào `X-Accel-Redirect`. Hãy dùng ID nghiệp vụ hoặc opaque token và để ứng dụng tra cứu bản ghi file đã được kiểm soát.

### 5.1. Ánh xạ ID sang đường dẫn lưu trữ

Ví dụ luồng ứng dụng:

```text
Client request:
  /download/INV-2026-0042

Application:
  1. Xác thực session/token.
  2. Tìm invoice theo ID.
  3. Kiểm tra user có quyền đọc invoice.
  4. Lấy storage_key đã lưu trong database.
  5. Xây URI nội bộ từ storage_key đã xác thực.
  6. Trả X-Accel-Redirect.
```

Ví dụ header cuối cùng:

```http
X-Accel-Redirect: /_protected/invoices/2026/INV-2026-0042.pdf
```

ID không nhất thiết phải chính là tên file. Ứng dụng có thể dùng UUID hoặc mã lưu trữ riêng, sau đó ánh xạ tới object key nội bộ. Không nên dùng ID tuần tự làm cơ chế bảo mật; quyền truy cập vẫn phải được kiểm tra cho từng yêu cầu.

### 5.2. Không nối trực tiếp input của người dùng thành filesystem path

Tránh kiểu xử lý:

```python
# Không an toàn: filename đến trực tiếp từ request.
path = "/srv/app-private/" + request.args["filename"]
```

Nếu không kiểm tra chặt chẽ, input có thể chứa dấu phân cách, thành phần traversal như `..`, ký tự encode hoặc tên file ngoài dự kiến. Hậu quả có thể là đọc file ngoài vùng lưu trữ.

Cách an toàn hơn là tìm metadata theo ID và lấy storage key do hệ thống quản lý:

```python
# Minh họa logic; hàm truy vấn phải áp dụng quyền truy cập.
record = repository.find_file(file_id=request.path_params["file_id"])

if record is None or not policy.can_read(current_user, record):
    return not_found()

storage_key = record.storage_key  # Giá trị do hệ thống tạo/lưu
internal_uri = "/_protected/" + storage_key
return Response(
    status=200,
    headers={"X-Accel-Redirect": internal_uri},
)
```

Đoạn code chỉ minh họa luồng. Trong ứng dụng thật, cần bảo đảm storage key được tạo từ dữ liệu tin cậy, đã chuẩn hóa và không thể chứa URI ngoài prefix được phép.

### 5.3. Kiểm tra path traversal và URI normalization

Nginx chuẩn hóa URI trong quá trình xử lý location, nhưng backend vẫn phải kiểm soát giá trị header mà nó phát ra. Không dựa vào việc Nginx có normalize URI để thay thế kiểm tra quyền ở ứng dụng.

Các biện pháp:

- Chỉ phát URI dưới một prefix nội bộ cố định.
- Dùng ID hoặc storage key đã tra cứu từ database.
- Từ chối path có thành phần `..`, ký tự điều khiển hoặc encoding không hợp lệ.
- Không cho client chọn filesystem path hoặc URI nội bộ.
- Không cho phép header response chứa CR/LF hoặc giá trị do user kiểm soát.
- Kiểm tra symlink và quyền filesystem nếu storage có thể bị thay đổi bởi process khác.
- Giữ vùng file riêng ngoài web root và không có location public khác trỏ tới nó.

### 5.4. Tách nhiều loại file bằng nhiều internal location

Có thể tách route theo loại tài liệu:

```nginx
location /_protected/invoices/ {
    internal;
    alias /srv/app-private/invoices/;
}

location /_protected/avatars/ {
    internal;
    alias /srv/app-private/avatars/;
}

location /_protected/exports/ {
    internal;
    alias /srv/app-private/exports/;
}
```

Mỗi nhóm có thể dùng filesystem permissions, cache policy, content type và rate limit khác nhau. Backend chỉ được phát URI thuộc nhóm mà nó có quyền cấp. Đừng tạo một internal location quá rộng nếu các upstream có mức tin cậy khác nhau.

### 5.5. File không tồn tại và lỗi quyền đọc

Nếu URI nội bộ ánh xạ tới file không tồn tại, Nginx trả lỗi 404. Nếu worker không có quyền đọc file hoặc traverse thư mục, thường sẽ thấy lỗi 403 hoặc lỗi filesystem trong error log tùy tình huống.

Cần phân biệt:

- 404 do client truy cập trực tiếp internal location.
- 404 do file không tồn tại sau internal redirect.
- 403 do quyền filesystem hoặc access rule.
- 500 do vòng lặp internal redirect hoặc lỗi cấu hình xử lý.
- 502/504 khi không thể nhận response hợp lệ từ ứng dụng trước internal redirect.

Không sửa mọi lỗi bằng cách cấp quyền đọc rộng cho toàn bộ thư mục. Hãy kiểm tra đúng user/group chạy worker và quyền tối thiểu cần thiết.
## 6. Cấu hình Nginx hoàn chỉnh cho protected download

Một cấu hình điển hình có ba phần:

1. Upstream ứng dụng nhận URL public và kiểm tra quyền.
2. Public location proxy request tới ứng dụng.
3. Internal location ánh xạ URI được backend cấp sang file trên đĩa.

Ví dụ:

```nginx
http {
    upstream file_application {
        server 127.0.0.1:8080;
    }

    server {
        listen 443 ssl;
        server_name files.example.test;

        ssl_certificate     /etc/nginx/certs/files-fullchain.pem;
        ssl_certificate_key /etc/nginx/certs/files-privkey.pem;

        # Endpoint công khai: ứng dụng xác thực và quyết định file.
        location /download/ {
            proxy_pass http://file_application;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
        }

        # URI này chỉ được dùng bởi internal redirect.
        location /_protected/ {
            internal;
            alias /srv/app-private/;

            sendfile on;
            default_type application/octet-stream;
        }
    }
}
```

Giả sử backend trả:

```http
X-Accel-Redirect: /_protected/invoices/2026/INV-2026-0042.pdf
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice-0042.pdf"
Cache-Control: private, no-store
```

Nginx ánh xạ URI thành:

```text
/srv/app-private/invoices/2026/INV-2026-0042.pdf
```

và truyền file cho client. Client vẫn gọi `/download/...`; nó không cần biết URI nội bộ hoặc storage root.

### 6.1. Vì sao proxy_pass không có URI suffix?

Trong ví dụ:

```nginx
location /download/ {
    proxy_pass http://file_application;
}
```

`proxy_pass` không có phần URI phía sau hostname, nên Nginx chuyển URI request tới upstream theo dạng ban đầu (sau các quy tắc xử lý URI của Nginx). Backend có thể nhận `/download/INV-2026-0042` và dùng route này để xác thực.

Nếu viết `proxy_pass http://file_application/;`, phần URI `/` có thể làm thay đổi cách Nginx thay prefix location trong request gửi upstream. Hãy hiểu quy tắc URI của `proxy_pass` trước khi thêm dấu slash.

### 6.2. Tách route public và route nội bộ

Hai location cần phân biệt rõ:

```nginx
location /download/ {
    proxy_pass http://file_application;
}

location /_protected/ {
    internal;
    alias /srv/app-private/;
}
```

- `/download/` là endpoint người dùng được gọi; nó đi qua authorization của ứng dụng.
- `/_protected/` là URI nội bộ mà backend yêu cầu Nginx phục vụ sau khi đã cho phép.
- Không tạo location public khác dùng `root` hoặc `alias` trỏ tới `/srv/app-private/`.
- Không để backend trả URI ngoài prefix nội bộ đã thiết kế.

### 6.3. Nhiều ứng dụng và trust boundary

Nếu có nhiều upstream, không nên mặc định tất cả upstream đều có quyền phát `X-Accel-Redirect` tới mọi vùng file. Có thể chia vùng theo location và storage root:

```nginx
location /_protected/billing/ {
    internal;
    alias /srv/private-billing/;
}

location /_protected/hr/ {
    internal;
    alias /srv/private-hr/;
}
```

Backend billing chỉ được phép phát URI trong vùng billing; backend HR chỉ được cấp URI trong vùng HR. Việc tách route không tự xác thực header, nhưng làm giảm phạm vi ảnh hưởng khi cấu hình upstream và quyền phát header được quản lý riêng.

## 7. Response headers, cache và giới hạn tốc độ

Sau khi Nginx thực hiện internal redirect, response file vẫn cần các metadata phù hợp để browser hiển thị hoặc tải đúng cách.

### 7.1. Content-Type và Content-Disposition

`Content-Type` mô tả kiểu nội dung:

```http
Content-Type: application/pdf
```

`Content-Disposition` điều khiển cách trình duyệt xử lý file:

```http
Content-Disposition: attachment; filename="invoice-0042.pdf"
```

- `attachment` yêu cầu browser tải file thay vì ưu tiên hiển thị inline.
- `inline` cho phép browser hiển thị nếu hỗ trợ loại nội dung.
- `filename` là tên gợi ý cho file tải xuống.

Tên file nên được backend tạo hoặc làm sạch từ metadata tin cậy. Không chèn trực tiếp tên do client gửi vào header; cần loại bỏ ký tự CR/LF, dấu phân cách và ký tự điều khiển để tránh response header injection.

Nếu không có `Content-Type` từ upstream, Nginx có thể suy ra MIME type theo bảng `types` hoặc dùng `default_type`. Với nội dung nhạy cảm hoặc file do người dùng tải lên, có thể chọn `application/octet-stream` để tránh browser diễn giải như nội dung chủ động; quyết định phụ thuộc loại file và yêu cầu sản phẩm.

### 7.2. Cache cho file riêng tư

Với tài liệu chứa dữ liệu người dùng, backend thường trả:

```http
Cache-Control: private, no-store
```

Ý nghĩa:

- `private`: response dành riêng cho cache phía người dùng, không dành cho shared cache.
- `no-store`: cache không được lưu response theo chính sách HTTP cache.

Không bật proxy cache công khai cho protected download chỉ vì file tĩnh thường có thể cache. Nếu có nhu cầu cache, cần xác định cache key có gắn identity/authorization đúng cách, chính sách purge và nguy cơ một user nhận file của user khác.

Nginx proxy module cũng xử lý `X-Accel-Expires`, `Expires` và `Cache-Control` từ upstream cho mục đích caching nếu proxy cache được cấu hình. Có thể tắt việc xử lý một số header bằng `proxy_ignore_headers`, nhưng phải hiểu tác động tới toàn bộ endpoint.

### 7.3. X-Accel-Limit-Rate

Ứng dụng có thể gửi header `X-Accel-Limit-Rate` để yêu cầu Nginx giới hạn tốc độ truyền response:

```http
X-Accel-Limit-Rate: 262144
```

Giá trị là byte/giây; ví dụ trên tương đương khoảng 256 KiB/s. Cơ chế này có thể hữu ích khi ứng dụng áp dụng quota hoặc muốn điều tiết một số loại file.

Không để người dùng tự quyết định header rate limit. Backend cần chọn giá trị theo chính sách; đồng thời theo dõi số download đồng thời và băng thông tổng để tránh giới hạn từng request nhưng vẫn vượt capacity ở mức hệ thống.

### 7.4. Byte ranges và resume download

Nginx static file handler hỗ trợ byte range cho file tĩnh. Client có thể yêu cầu một đoạn:

```http
Range: bytes=0-1023
```

Response thành công cho một range thường có:

```http
HTTP/1.1 206 Partial Content
Accept-Ranges: bytes
Content-Range: bytes 0-1023/500000
```

Byte range cho phép browser tải tiếp hoặc tải từng phần khi client hỗ trợ. Tuy nhiên, nếu file có thể bị thay thế trong khi client tải nhiều phần, các range có thể lấy từ các phiên bản khác nhau. Với file có tính toàn vẹn quan trọng, dùng tên/version bất biến, ETag hoặc Last-Modified để client kiểm tra representation.

### 7.5. HEAD request

HTTP HEAD yêu cầu metadata response mà không gửi response body. Nginx static handler có thể trả headers như `Content-Length`, `Last-Modified`, `ETag` mà không truyền toàn bộ file.

Public application endpoint cũng cần hỗ trợ HEAD nếu sản phẩm cần kiểm tra metadata qua URL download. Lab phía sau sẽ minh họa cả GET và HEAD; backend vẫn phải thực hiện authorization trước khi phát X-Accel-Redirect.
## 8. Hardening cho vùng lưu trữ riêng

Protected download phải được bảo vệ ở nhiều lớp: authorization ứng dụng, URI routing, quyền filesystem và chính sách response.

### 8.1. Đặt storage ngoài document root

Ví dụ:

```text
Public web root:
  /var/www/files-site/public/

Private storage:
  /srv/app-private/
    invoices/
    avatars/
    exports/
```

Không tạo symlink từ public web root tới private storage. Không khai báo một location public khác có `root` hoặc `alias` trỏ vào cùng thư mục riêng. Kiểm tra cả virtual host mặc định và các server block khác để tránh route ngoài dự kiến.

### 8.2. Quyền đọc của Nginx worker

Nginx worker cần:

- Quyền traverse (execute) trên các thư mục cha.
- Quyền read trên file được phục vụ.
- Không cần quyền ghi vào storage nếu Nginx chỉ tải file.

Ví dụ trên Linux, thư mục có thể thuộc group chuyên dụng mà worker là thành viên; quyền nên ở mức tối thiểu cần thiết. Không dùng `chmod -R 777` để sửa lỗi 403.

Nếu SELinux hoặc AppArmor đang bật, filesystem mode đúng vẫn chưa chắc đủ. Cần kiểm tra policy/context và log audit của hệ điều hành. Thư mục được mount từ volume/container cũng cần quyền và label tương ứng.

### 8.3. Kiểm soát symlink

Nếu storage có thể chứa symlink do ứng dụng hoặc người dùng tạo, cần đánh giá khả năng symlink trỏ ra ngoài private root. Nginx có directive `disable_symlinks` trong HTTP core module; ví dụ:

```nginx
location /_protected/ {
    internal;
    alias /srv/app-private/;

    disable_symlinks if_not_owner from=/srv/app-private;
}
```

Directive này cần được kiểm thử theo hệ điều hành, filesystem và cách triển khai. Nó có thể tăng chi phí kiểm tra file; không thay thế việc ngăn ứng dụng tạo symlink không an toàn. Nếu không có nhu cầu symlink, chính sách filesystem không cho người dùng tạo symlink trong storage thường dễ kiểm soát hơn.

### 8.4. Không để lộ thông tin nhạy cảm qua response

Kiểm tra các response headers:

- Không gửi filesystem path như `/srv/app-private/...`.
- Không đưa access token, session ID hoặc dữ liệu cá nhân vào tên file.
- Không để `X-Accel-Redirect` bị chuyển tiếp ra client như header thông thường.
- Dùng `Cache-Control: private, no-store` cho file cần giữ riêng tư.
- Dùng `Content-Disposition` với filename đã làm sạch.
- Tránh thông báo lỗi phân biệt quá chi tiết giữa “file không tồn tại” và “người dùng không có quyền” nếu có nguy cơ dò ID.

Không ghi Authorization, Cookie hoặc token vào access log. Nếu cần correlation, dùng request ID thay vì log credential.

### 8.5. Mọi phương thức tải phải đi qua authorization

Ứng dụng phải kiểm tra quyền cho từng request, kể cả:

- GET tải file.
- HEAD lấy metadata.
- Range request tải một phần.
- Request retry hoặc resume sau khi client mất kết nối.

Không cấp URI nội bộ dài hạn cho client rồi cho phép họ tự gọi trực tiếp; URI nội bộ chỉ là cơ chế Nginx xử lý trong cùng request. Nếu sản phẩm cần signed URL có thời hạn, đó là một cơ chế authorization khác cần thiết kế token, expiry và replay policy riêng.

### 8.6. Cẩn thận với nhiều upstream có quyền phát X-Accel-Redirect

Nginx xử lý `X-Accel-Redirect` từ upstream của proxy module. Nếu một ứng dụng chỉ cần trả JSON nhưng có thể trả header tùy ý, cân nhắc vô hiệu hóa xử lý header tại location đó:

```nginx
location /api/ {
    proxy_pass http://general_api;
    proxy_ignore_headers X-Accel-Redirect;
}
```

Chỉ giữ xử lý X-Accel cho endpoint/upstream được thiết kế để cấp file. Đây là một ranh giới tin cậy quan trọng khi nhiều dịch vụ cùng chạy sau một Nginx.

## 9. Logging và chẩn đoán internal redirect

Một protected download có ít nhất hai giai đoạn: request tới upstream ứng dụng và internal redirect tới file. Log nên giúp phân biệt URL ban đầu với URI hiện tại sau khi Nginx chuyển nội bộ.

Ví dụ:

```nginx
log_format protected_download
    'time="$time_iso8601" '
    'request_id="$request_id" '
    'remote="$remote_addr" '
    'request="$request" '
    'request_uri="$request_uri" '
    'uri="$uri" '
    'filename="$request_filename" '
    'status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time="$request_time" '
    'bytes=$body_bytes_sent '
    'type="$sent_http_content_type"';

access_log /var/log/nginx/protected-download.log protected_download;
error_log  /var/log/nginx/error.log warn;
```

Các biến hữu ích:

| Biến | Ý nghĩa |
| --- | --- |
| `$request_uri` | URI request ban đầu, gồm query string |
| `$uri` | URI hiện tại đã chuẩn hóa; có thể thay đổi sau internal redirect |
| `$request_filename` | Đường dẫn filesystem tương ứng với URI hiện tại theo root/alias |
| `$upstream_addr` | Địa chỉ upstream đã được liên hệ |
| `$upstream_status` | HTTP status từ upstream |
| `$upstream_response_time` | Thời gian response upstream |
| `$request_time` | Tổng thời gian xử lý request |
| `$body_bytes_sent` | Số byte body đã gửi cho client |
| `$sent_http_content_type` | Content-Type gửi tới client |
| `$request_id` | ID request để liên kết log giữa Nginx và ứng dụng |

`$request_uri` giúp biết client gọi endpoint nào; `$uri` có thể phản ánh URI nội bộ sau redirect. Tùy thời điểm ghi log và phiên bản, cần đối chiếu với error log và upstream log để xác định đường xử lý chính xác. Không ghi `$http_authorization` hoặc cookie vào log.

### 9.1. Những dấu hiệu cần kiểm tra

- 404 khi gọi URI nội bộ trực tiếp: thường là `internal` đang chặn đúng như thiết kế.
- 404 sau khi gọi endpoint download hợp lệ: kiểm tra URI backend trả, alias mapping và file có tồn tại không.
- 403: kiểm tra filesystem permission, directory traversal permission, SELinux/AppArmor và access rules.
- 500 với thông báo internal redirection cycle: kiểm tra X-Accel URI và chuỗi rewrite/error_page.
- 502: ứng dụng upstream không trả response hợp lệ hoặc kết nối thất bại.
- 504: ứng dụng không phản hồi trong timeout.
- Response trả JSON/HTML thay vì file: kiểm tra backend có gửi X-Accel-Redirect đúng header và Nginx có bỏ qua header qua proxy_ignore_headers không.
- Response có URI nội bộ hoặc filesystem path: rà soát header forwarding và cấu hình upstream.

### 9.2. Quan sát hiệu năng tải file

Theo dõi:

- Thời gian upstream authorization.
- Tổng request time.
- Số byte gửi và tốc độ truyền.
- Download đồng thời và file size distribution.
- Tỷ lệ 401/403/404/5xx.
- Tỷ lệ client disconnect khi đang tải.
- Dung lượng và tốc độ ghi access log.
- Disk I/O, page cache, file descriptor và network throughput.

Mục tiêu là xác định phần nào đang chậm: kiểm tra quyền ở ứng dụng, truy xuất filesystem, hay truyền file từ Nginx tới client.
## 10. Lab: protected download với Python và Nginx

Lab dựng một ứng dụng HTTP nhỏ trên loopback. Ứng dụng kiểm tra bearer token và ánh xạ ID `demo` tới một URI nội bộ cố định. Nginx proxy request tới ứng dụng; khi nhận `X-Accel-Redirect`, Nginx phục vụ file từ private storage.

Lab dùng HTTP nội bộ để tập trung vào luồng internal redirect. Không mở listener ra mạng công cộng và không dùng token mẫu trong production.

### 10.1. Chuẩn bị file riêng

Trên máy Linux có Nginx và Python 3:

```bash
sudo mkdir -p /srv/app-private/demo
printf 'This is a private file.\n' | sudo tee /srv/app-private/demo/hello.txt >/dev/null
```

Xác định user/group của Nginx worker bằng cấu hình Nginx và process đang chạy. Cấp quyền traverse thư mục và read file cho đúng user/group đó. Ví dụ nếu worker thuộc group `www-data`:

```bash
sudo chgrp -R www-data /srv/app-private
sudo chmod 750 /srv/app-private /srv/app-private/demo
sudo chmod 640 /srv/app-private/demo/hello.txt
```

Tên group phụ thuộc bản phân phối; thay `www-data` bằng group thực tế. Không cấp quyền ghi cho Nginx worker nếu chỉ cần phục vụ file.

### 10.2. Tạo ứng dụng kiểm tra quyền

Tạo file `file_app.py` trong thư mục lab:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

FILES = {
    "/download/demo": "/_protected/demo/hello.txt",
}
LAB_TOKEN = "lab-token"


class DownloadHandler(BaseHTTPRequestHandler):
    def handle_download(self, send_body):
        if self.headers.get("Authorization") != f"Bearer {LAB_TOKEN}":
            self.send_response(401)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if send_body:
                self.wfile.write(b"Unauthorized\n")
            return

        request_path = urlsplit(self.path).path
        internal_uri = FILES.get(request_path)

        if internal_uri is None:
            self.send_response(404)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if send_body:
                self.wfile.write(b"Not found\n")
            return

        # Chỉ phát URI được tra từ allowlist ở trên.
        self.send_response(200)
        self.send_header("X-Accel-Redirect", internal_uri)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header(
            "Content-Disposition",
            'attachment; filename="hello.txt"',
        )
        self.send_header("Cache-Control", "private, no-store")
        self.end_headers()

    def do_GET(self):
        self.handle_download(send_body=True)

    def do_HEAD(self):
        self.handle_download(send_body=False)


server = ThreadingHTTPServer(("127.0.0.1", 18080), DownloadHandler)
print("Lab application listening on 127.0.0.1:18080")
server.serve_forever()
```

Ứng dụng chỉ cho phép một ID mẫu. Token cố định chỉ phục vụ bài lab; ứng dụng thật phải dùng cơ chế xác thực, session/token và policy thực tế. Allowlist giúp minh họa rằng client không thể gửi filesystem path tùy ý.

Chạy ứng dụng:

```bash
python3 file_app.py
```

### 10.3. Tạo cấu hình Nginx riêng cho lab

Tạo thư mục `nginx-lab` và thư mục log:

```bash
mkdir -p nginx-lab/logs
```

Tạo file `nginx-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log info;

events {
    worker_connections 128;
}

http {
    log_format lab_download
        'request="$request" request_uri="$request_uri" uri="$uri" '
        'filename="$request_filename" status=$status '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'request_time=$request_time bytes=$body_bytes_sent';

    access_log logs/access.log lab_download;
    sendfile on;

    upstream file_application {
        server 127.0.0.1:18080;
    }

    server {
        listen 127.0.0.1:18081;
        server_name localhost;

        location /download/ {
            proxy_pass http://file_application;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_connect_timeout 2s;
            proxy_read_timeout 10s;
        }

        location /_protected/ {
            internal;
            alias /srv/app-private/;
            default_type application/octet-stream;
        }
    }
}
```

Listener chỉ bind `127.0.0.1:18081`; backend chỉ bind `127.0.0.1:18080`. Đây là lab local. Cấu hình production cần TLS, hostname, certificate, firewall và quyền file tương ứng.

### 10.4. Kiểm tra và khởi động instance lab

Từ thư mục chứa `nginx-lab`:

```bash
nginx -p "$PWD/nginx-lab/" -c nginx.conf -t
nginx -p "$PWD/nginx-lab/" -c nginx.conf
```

Nếu Nginx binary yêu cầu đường dẫn tuyệt đối cho prefix, dùng đường dẫn tuyệt đối tới thư mục `nginx-lab`. Không reload instance production đang chạy; lệnh trên tạo instance lab riêng với PID và log riêng.

### 10.5. Request hợp lệ: tải file

```bash
curl -i \
  -H 'Authorization: Bearer lab-token' \
  http://127.0.0.1:18081/download/demo
```

Kết quả mong đợi:

- HTTP status `200 OK`.
- Nội dung `This is a private file.`.
- `Content-Type` và `Content-Disposition` theo response ứng dụng.
- `Cache-Control: private, no-store`.
- Không cần client biết URI `/_protected/...`.

Nginx đã xử lý `X-Accel-Redirect` và đọc file từ `/srv/app-private/demo/hello.txt`.

### 10.6. Không có token: ứng dụng từ chối

```bash
curl -i http://127.0.0.1:18081/download/demo
```

Kết quả mong đợi là `401 Unauthorized`. Backend không phát `X-Accel-Redirect`, nên Nginx không truy cập file.

### 10.7. Gọi trực tiếp internal URI: Nginx chặn

```bash
curl -i http://127.0.0.1:18081/_protected/demo/hello.txt
```

Kết quả mong đợi là `404 Not Found`. Đây là kiểm tra quan trọng để xác nhận location nội bộ không thể được gọi trực tiếp từ client.

### 10.8. ID không có trong allowlist

```bash
curl -i \
  -H 'Authorization: Bearer lab-token' \
  http://127.0.0.1:18081/download/unknown
```

Ứng dụng trả `404 Not Found` vì ID không có trong mapping. Nginx không nhận URI nội bộ cho file khác.

### 10.9. Kiểm tra HEAD và Range

HEAD:

```bash
curl -I \
  -H 'Authorization: Bearer lab-token' \
  http://127.0.0.1:18081/download/demo
```

Range:

```bash
curl -i \
  -H 'Authorization: Bearer lab-token' \
  -H 'Range: bytes=0-4' \
  http://127.0.0.1:18081/download/demo
```

Với file mẫu, Range `bytes=0-4` yêu cầu 5 byte đầu tiên. Khi request được xử lý như range hợp lệ, Nginx có thể trả `206 Partial Content` và `Content-Range`. Backend vẫn kiểm tra token trước khi trả internal redirect.

### 10.10. Đọc access log và error log

```bash
tail -f nginx-lab/logs/access.log
```

```bash
tail -f nginx-lab/logs/error.log
```

Đối chiếu request URI ban đầu, URI sau internal redirect, request filename, upstream status, thời gian và số byte. Khi gọi trực tiếp internal URI, access log sẽ thể hiện 404; khi gọi endpoint hợp lệ, upstream trả 200 và Nginx phục vụ file.

### 10.11. Dừng instance lab

Dừng Nginx lab bằng:

```bash
nginx -p "$PWD/nginx-lab/" -c nginx.conf -s quit
```

Dừng Python server bằng Ctrl+C trong terminal đang chạy. Xóa thư mục lab và file mẫu khi không còn cần thiết; kiểm tra đúng đường dẫn trước khi xóa.
## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Client gọi URI nội bộ nhận 404 | Directive `internal` đang hoạt động đúng | Kiểm tra client có đang gọi endpoint public thay vì URI nội bộ không |
| Endpoint public trả response của ứng dụng thay vì file | Backend không gửi `X-Accel-Redirect`, header sai hoặc bị `proxy_ignore_headers` bỏ qua | Xem response/header ở upstream log và cấu hình proxy location |
| Endpoint public trả 404 | ID không tồn tại, backend từ chối hoặc file không tồn tại sau internal redirect | Đối chiếu ID, URI header, alias mapping và filesystem |
| 403 sau internal redirect | Worker không có quyền đọc file/traverse thư mục hoặc policy OS chặn | Kiểm tra owner/group/mode, SELinux/AppArmor và error log |
| 500 kèm internal redirection cycle | Header trỏ lại route proxy hoặc rewrite/error_page tạo vòng lặp | Theo dõi chuỗi URI/location và loại bỏ vòng lặp |
| 502 Bad Gateway | Nginx không kết nối được ứng dụng hoặc upstream trả response lỗi | Kiểm tra backend listen, upstream address và error log |
| 504 Gateway Timeout | Ứng dụng xác thực/tra cứu file quá lâu hoặc upstream không phản hồi | Kiểm tra proxy_connect_timeout, proxy_read_timeout và backend latency |
| File trả sai nội dung | Alias/root ánh xạ sai hoặc URI header trỏ nhầm file | Kiểm tra `$request_filename`, URI và đường dẫn thật |
| Browser hiển thị PDF thay vì tải xuống | Content-Disposition thiếu hoặc đặt inline | Kiểm tra response header từ ứng dụng |
| Browser tải file với tên lạ | Filename header sai hoặc chứa ký tự không an toàn | Tạo filename từ metadata tin cậy và kiểm tra encoding |
| Response có thể bị cache ngoài ý muốn | Thiếu Cache-Control hoặc proxy cache được cấu hình không phù hợp | Kiểm tra Cache-Control, X-Accel-Expires và proxy cache policy |
| Range request trả 200 thay vì 206 | Client không gửi Range, file handler không nhận request range hoặc response bị xử lý ở upstream | Kiểm tra request header, internal redirect và response Content-Range |
| HEAD trả 501 | Ứng dụng không hỗ trợ HEAD ở endpoint public | Triển khai HEAD và áp dụng cùng authorization như GET |
| X-Accel-Redirect bị lộ cho client | Header được cấu hình chuyển tiếp thủ công hoặc gateway khác sửa response | Kiểm tra proxy_pass_header/proxy_hide_header và response path |
| File tồn tại nhưng Nginx báo permission denied | Quyền traverse thư mục cha, mount, SELinux/AppArmor hoặc symlink policy | Xem error log và audit log của OS |
| Chỉ một số file lỗi | Storage key sai, ký tự URI được encode khác dự kiến hoặc symlink | Kiểm tra record, normalized URI, alias và file metadata |
| File tải được sau khi đăng xuất | Cache phía client/shared cache hoặc authorization không chạy trên mọi request | Kiểm tra cache headers, cookie/token và mọi method/Range route |
| Một upstream API bất kỳ có thể truy cập file riêng | Upstream không đáng tin được phép phát X-Accel-Redirect | Giới hạn trust boundary và dùng proxy_ignore_headers cho endpoint không cần |
| File bị thay trong lúc client tải range | Storage key trỏ tới file mutable | Dùng object/version bất biến và validator như ETag/Last-Modified |

### 11.1. Trình tự điều tra

1. Gọi endpoint public và xác nhận request có tới đúng virtual host.
2. Kiểm tra ứng dụng có xác thực thành công và phát đúng `X-Accel-Redirect`.
3. Xác nhận header trỏ tới URI nằm dưới prefix internal được dự kiến.
4. Kiểm tra location có `internal` và `alias`/`root` ánh xạ đúng.
5. Kiểm tra file tồn tại, worker có quyền đọc và OS policy cho phép.
6. Xem `$request_uri`, `$uri`, `$request_filename`, `$upstream_status` và error log.
7. Kiểm tra response headers, cache policy, Range và Content-Disposition.
8. Thử trực tiếp URI internal từ client để xác nhận Nginx vẫn trả 404.

Không bỏ qua bước authorization để “thử xem file có đọc được không” trong môi trường thật. Có thể kiểm tra filesystem bằng quyền của Nginx worker hoặc dùng một file lab không nhạy cảm.

## 12. Checklist triển khai production

1. **Storage:** đặt file riêng ngoài document root và không tạo public alias/symlink tới vùng này.
2. **Authorization:** backend xác thực user và kiểm tra quyền đọc đúng file cho mỗi request.
3. **ID mapping:** dùng file ID/opaque token tra cứu từ metadata tin cậy; không nhận filesystem path từ client.
4. **Internal URI:** chỉ phát URI dưới prefix cố định, ví dụ `/_protected/`.
5. **Internal location:** đặt `internal;` cho mọi location phục vụ file riêng.
6. **Path mapping:** kiểm tra chính xác `alias`/`root`, dấu slash và `$request_filename`.
7. **Upstream trust:** chỉ cho backend đáng tin phát `X-Accel-Redirect`; cân nhắc `proxy_ignore_headers` cho endpoint khác.
8. **Filesystem:** cấp quyền traverse/read tối thiểu cho worker; không cấp quyền ghi nếu không cần.
9. **Symlink:** kiểm soát việc tạo symlink và đánh giá `disable_symlinks` khi phù hợp.
10. **Headers:** thiết lập Content-Type, Content-Disposition và filename đã làm sạch.
11. **Cache:** chọn Cache-Control theo độ nhạy dữ liệu; không dùng shared cache nếu key/authorization không an toàn.
12. **Range/HEAD:** bảo đảm GET, HEAD, Range và resume đều đi qua authorization.
13. **Rate:** dùng X-Accel-Limit-Rate hoặc limit phù hợp nếu cần kiểm soát băng thông.
14. **Logging:** ghi request ID, URI ban đầu, URI hiện tại, filename, upstream status, request time và bytes; không ghi token.
15. **Error handling:** phân biệt 401/403/404/500/502/504 và không để internal redirect cycle.
16. **Testing:** kiểm tra direct internal URI phải 404, request không token phải bị từ chối, request hợp lệ phải tải đúng file.
17. **Performance:** đo disk I/O, sendfile, network throughput, download concurrency và file descriptor.
18. **Operations:** kiểm tra cấu hình bằng `nginx -t`, xem `nginx -T`, triển khai staging và xác minh rollback.
19. **Multiple services:** tách internal prefix/storage root theo trust boundary nếu có nhiều ứng dụng.
20. **File lifecycle:** quản lý version, xóa file, retention và quyền truy cập khi tài liệu bị thu hồi.

## 13. Bài tập vận dụng có đáp án

**Câu 1.** Directive `internal` có tác dụng gì?

**Đáp án:** Nó giới hạn location để chỉ internal request của Nginx có thể xử lý. Client gọi trực tiếp URI đó nhận 404 Not Found.

**Câu 2.** `internal` có tự xác thực người dùng đã đăng nhập không?

**Đáp án:** Không. Backend phải xác thực người dùng và kiểm tra quyền đọc file trước khi trả X-Accel-Redirect.

**Câu 3.** Giá trị của `X-Accel-Redirect` là filesystem path hay URI?

**Đáp án:** Là URI nội bộ để Nginx thực hiện internal redirect, ví dụ `/_protected/reports/a.pdf`. Nginx dùng location và alias/root để ánh xạ URI thành file.

**Câu 4.** Vì sao browser vẫn hiển thị URL `/download/42` sau khi file được phục vụ?

**Đáp án:** X-Accel-Redirect tạo internal redirect bên trong Nginx, không phải HTTP redirect trả Location để browser gửi request mới.

**Câu 5.** Khác biệt giữa `alias` và `root` là gì?

**Đáp án:** `alias` thay phần URI khớp location bằng đường dẫn alias; `root` nối toàn bộ URI vào root path.

**Câu 6.** Với location `/_protected/` và `alias /srv/app-private/`, URI `/_protected/a.pdf` ánh xạ thành đường dẫn nào?

**Đáp án:** `/srv/app-private/a.pdf`.

**Câu 7.** Nếu dùng `root /srv/app-private` cho cùng URI, file được tìm ở đâu?

**Đáp án:** `/srv/app-private/_protected/a.pdf`, vì root nối toàn bộ URI vào root path.

**Câu 8.** `proxy_ignore_headers X-Accel-Redirect;` làm gì?

**Đáp án:** Nó tắt việc Nginx xử lý header X-Accel-Redirect để internal redirect. Không dùng ở endpoint cần cơ chế này.

**Câu 9.** Vì sao không nên ghép trực tiếp query parameter filename vào URI nội bộ?

**Đáp án:** Input có thể chứa path traversal, ký tự encode hoặc tên file ngoài vùng cho phép. Hãy tra cứu ID trong metadata tin cậy và kiểm tra authorization.

**Câu 10.** Nếu file tồn tại nhưng Nginx trả 403, cần kiểm tra những gì?

**Đáp án:** Quyền read file, quyền traverse các thư mục cha, user/group worker, mount permission, SELinux/AppArmor và symlink policy.

**Câu 11.** `X-Accel-Limit-Rate: 262144` có đơn vị gì?

**Đáp án:** Byte mỗi giây, tương đương khoảng 256 KiB/s.

**Câu 12.** Header nào yêu cầu browser tải file thay vì ưu tiên hiển thị inline?

**Đáp án:** `Content-Disposition: attachment; filename="..."`.

**Câu 13.** Vì sao protected download thường trả `Cache-Control: private, no-store`?

**Đáp án:** Để tránh shared cache hoặc cache lưu trữ response chứa dữ liệu riêng tư. Chính sách cụ thể cần phù hợp yêu cầu bảo mật và sản phẩm.

**Câu 14.** Client gửi Range request có cần authorization lại không?

**Đáp án:** Có. Mỗi request, kể cả Range và resume, phải đi qua bước kiểm tra quyền.

**Câu 15.** Access log có thể dùng biến nào để so sánh URI gốc và URI sau internal redirect?

**Đáp án:** `$request_uri` giữ URI request ban đầu; `$uri` là URI hiện tại và có thể thay đổi sau internal redirect.

**Câu 16.** Một upstream API không liên quan trả X-Accel-Redirect. Nên xử lý ra sao?

**Đáp án:** Không cấp quyền phát internal redirect cho upstream đó; dùng `proxy_ignore_headers X-Accel-Redirect` ở endpoint phù hợp và tách trust boundary.

## 14. Ghi nhớ khi vận hành

Luồng protected download có thể tóm tắt:

```text
Client
  |
  | GET /download/<file-id>
  v
Nginx public location
  |
  | proxy_pass
  v
Application
  |
  | Authenticate + authorize + resolve trusted file ID
  | X-Accel-Redirect: /_protected/<storage-key>
  v
Nginx internal redirect
  |
  | internal location + alias/root
  v
Private filesystem
  |
  | file bytes
  v
Client
```

Ba ranh giới cần giữ rõ:

- **Authorization thuộc ứng dụng:** chỉ backend biết người dùng có quyền xem tài liệu hay không.
- **URI nội bộ thuộc Nginx:** `internal` ngăn client gọi trực tiếp location; `X-Accel-Redirect` chuyển request vào location đó.
- **Quyền đọc thuộc filesystem/OS:** worker chỉ đọc được file mà hệ điều hành cho phép.

**Kết luận:** `X-Accel-Redirect` cho phép ứng dụng quyết định quyền truy cập và file cần tải, sau đó Nginx thực hiện internal redirect để phục vụ file từ vùng lưu trữ riêng. Kết hợp với `internal`, `alias`/`root`, quyền filesystem tối thiểu, response headers phù hợp và logging đúng lớp, hệ thống có thể phục vụ file lớn hiệu quả mà không công khai đường dẫn lưu trữ. Bảo mật vẫn phụ thuộc vào authorization ở backend và việc chỉ các upstream đáng tin mới được quyền phát URI nội bộ.

## Tài liệu tham khảo

- [Nginx — ngx_http_core_module: internal, root, alias](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [Nginx — ngx_http_proxy_module: X-Accel-Redirect and proxy_ignore_headers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html)
- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx — Serving static content](https://nginx.org/en/docs/beginners_guide.html#static)
