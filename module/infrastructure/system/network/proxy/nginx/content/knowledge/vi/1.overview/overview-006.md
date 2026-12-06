# Phân biệt Nginx Open Source, NGINX Plus và các mô-đun mở rộng

## 1. Mục tiêu và bối cảnh

Nginx có thể đảm nhiệm vai trò web server, reverse proxy, bộ cân bằng tải và điểm kết thúc TLS trước các ứng dụng. Khi triển khai, người vận hành thường gặp ba khái niệm dễ nhầm lẫn:

- **Nginx Open Source (OSS)**: phần mềm mã nguồn mở, cung cấp những khả năng cốt lõi để phục vụ HTTP, chuyển tiếp yêu cầu, cân bằng tải, cache, giới hạn lưu lượng và nhiều tác vụ mạng khác.
- **NGINX Plus**: sản phẩm thương mại của F5 NGINX, kế thừa các khả năng nền tảng và bổ sung một số tính năng vận hành, quan sát, quản trị cũng như dịch vụ hỗ trợ theo gói đăng ký.
- **Mô-đun (module) Nginx**: thành phần mở rộng chức năng của một bản Nginx cụ thể. Có mô-đun được biên dịch sẵn, mô-đun động được nạp từ tệp `.so`, mô-đun chính thức và mô-đun của cộng đồng. Mô-đun không đồng nghĩa với một phiên bản sản phẩm.

Sau bài học, người học cần phân biệt được năng lực của các lựa chọn trên; quyết định khi nào dùng OSS hay cân nhắc Plus; nhận diện yêu cầu về phiên bản, bản dựng và tương thích mô-đun; đồng thời tự kiểm tra những giả định đó trên máy chủ.

Phạm vi bài học thuộc mô-đun **NETWORK_PROXY_NGINX**. Các ví dụ đặt Nginx trước nhiều backend, liên hệ tới virtual host, `location`, `upstream`, TLS/HTTPS, WebSocket, gRPC, cache, giới hạn truy cập, logging và chẩn đoán lỗi.

## 2. Ba lớp cần phân biệt: sản phẩm, tính năng và mô-đun

Một cấu hình Nginx hoạt động được là kết quả kết hợp **bản phân phối/bản dựng**, **các mô-đun có sẵn** và **các chỉ thị cấu hình**.

~~~text
Client ──HTTP/HTTPS──> Nginx ──HTTP/gRPC/WebSocket──> Backend A
                          │                         └──> Backend B
                          ├── Core HTTP / Stream
                          ├── Mô-đun được biên dịch sẵn
                          └── Mô-đun động được nạp (nếu có)
~~~

Ví dụ, `proxy_pass` thuộc khả năng reverse proxy của Nginx HTTP. Muốn dùng một chỉ thị do mô-đun tùy chọn cung cấp, máy chủ phải có đúng mô-đun đó và nạp nó đúng cách. Ngược lại, một số tính năng chỉ được cung cấp trong sản phẩm NGINX Plus: cài thêm một mô-đun cộng đồng không tự biến bản OSS thành Plus.

Cần phân biệt thêm:

- **Nginx** là phần mềm xử lý luồng kết nối và yêu cầu; **Plus** là một lựa chọn phân phối/sản phẩm kèm các năng lực thương mại.
- **Bản dựng (build)** xác định mô-đun nào được biên dịch tĩnh hoặc cho phép nạp động; **cấu hình** chỉ có thể sử dụng những chức năng thực sự có mặt.
- **Sản phẩm liên quan** như OpenResty, NGINX Unit hoặc các bộ điều khiển Ingress có vòng đời và phạm vi riêng. Không nên coi chúng là tên gọi khác của NGINX Plus.

## 3. So sánh theo nhu cầu vận hành

| Tiêu chí | Nginx Open Source | NGINX Plus |
|---|---|---|
| Giấy phép và hỗ trợ | Mã nguồn mở; chủ yếu dựa vào tài liệu, cộng đồng hoặc nhà cung cấp dịch vụ do tổ chức lựa chọn | Sản phẩm thương mại theo đăng ký; có kênh hỗ trợ và điều khoản theo hợp đồng |
| Web server và virtual host | Có `server`, `location`, phục vụ tệp tĩnh và reverse proxy | Có các khả năng nền tảng tương tự |
| TLS/HTTPS | Có thể chấm dứt TLS, dùng chứng chỉ và cấu hình bảo mật phù hợp | Có thể chấm dứt TLS; Plus không phải điều kiện để bật HTTPS |
| HTTP và TCP/UDP proxy | HTTP proxy; TCP/UDP qua `stream` khi bản dựng có mô-đun tương ứng | Có các khả năng nền tảng và một số tính năng quản trị, kiểm tra nâng cao |
| Cân bằng tải | Round robin mặc định; có `least_conn`, `ip_hash`, `hash` theo ngữ cảnh, phiên bản | Các thuật toán nền tảng cùng một số khả năng điều phối, duy trì phiên nâng cao |
| Kiểm tra backend | **Passive health check**: suy ra sự cố từ lỗi xảy ra khi xử lý lưu lượng thực | Ngoài kiểm tra thụ động còn có **active health check**: gửi yêu cầu thăm dò chủ động |
| Gắn phiên vào backend | Có thể dùng `ip_hash` hoặc cách định tuyến phù hợp; dựa vào IP không tương đương cookie affinity | Có những cơ chế session persistence bổ sung, chẳng hạn sticky cookie, tùy phiên bản/cấu hình |
| Thay đổi nhóm upstream | Thường quản trị qua cấu hình và reload; một số khả năng DNS/động phụ thuộc phiên bản OSS | Có API và các cơ chế cập nhật trạng thái/cấu hình upstream trong phạm vi được hỗ trợ |
| Trạng thái và số liệu | Access/error log, `stub_status` nếu có, công cụ quan sát bên ngoài | API trạng thái và dashboard chi tiết hơn, bao gồm thông tin upstream và kiểm tra sức khỏe |
| Cache và giới hạn lưu lượng | `proxy_cache`, `limit_req`, `limit_conn` cùng các chỉ thị nền tảng | Có các khả năng nền tảng, thêm một số tiện ích thương mại như cơ chế purge cache |
| WebSocket và gRPC | Hỗ trợ proxy WebSocket, gRPC với cấu hình phù hợp | Cũng hỗ trợ; không cần Plus chỉ để proxy hai loại lưu lượng này |
| Xác thực | Basic authentication, `auth_request` tới dịch vụ xác thực ngoài nếu mô-đun hiện diện | Có thể dùng thêm mô-đun xác thực JWT được Plus cung cấp |
| Mô-đun mở rộng | Mô-đun tích hợp, tùy chọn, động và bên thứ ba khi tương thích | Mô-đun do bản phân phối Plus cung cấp hoặc hỗ trợ; không mặc nhiên tương thích với mọi `.so` của OSS |

Bảng trình bày **khác biệt theo nhóm khả năng**, không phải cam kết mọi bản cài đều có đủ từng chỉ thị. NGINX Plus, Nginx OSS, kho gói của hệ điều hành và các nhà cung cấp mô-đun có thể thay đổi chức năng theo phiên bản. Khi chọn một tính năng cho môi trường thật, hãy đối chiếu tài liệu của phiên bản đang chạy và quyền sử dụng sản phẩm.

### 3.1. Kiểm tra sức khỏe: thụ động và chủ động

Đây là một khác biệt có ảnh hưởng trực tiếp tới hệ thống nhiều backend.

- **Thụ động**: Nginx ghi nhận những lần thử kết nối/yêu cầu bị lỗi trong quá trình phục vụ người dùng; các tham số như `max_fails` và `fail_timeout` giúp quyết định khi nào tạm tránh một upstream server. Cần có lưu lượng thực để phát hiện lỗi theo cách này.
- **Chủ động**: NGINX Plus có thể định kỳ gọi một đường dẫn kiểm tra, ví dụ `/healthz`, ngay cả khi chưa có yêu cầu của người dùng. Backend không đạt điều kiện kiểm tra có thể bị loại tạm thời khỏi lựa chọn cân bằng tải.

Health check chỉ hữu ích nếu endpoint phản ánh được trạng thái phục vụ thực tế. Endpoint luôn trả thành công dù backend mất kết nối cơ sở dữ liệu có thể tạo cảm giác hệ thống khỏe mạnh sai lệch.

### 3.2. Khả năng quan sát và thay đổi cấu hình

Với OSS, `access_log` cho phép phân tích request; `error_log` giúp tìm lỗi kết nối, timeout, TLS và upstream. `stub_status` (nếu được bật) đưa ra một số thống kê kết nối tổng quát. Có thể kết hợp exporter, log aggregation và metrics collector để mở rộng khả năng quan sát.

NGINX Plus cung cấp thêm API và dữ liệu trạng thái chi tiết phục vụ quản trị. Những API này cần được bảo vệ bằng mạng quản trị và chính sách truy cập thích hợp; không nên công khai ra Internet. Một số tính năng cập nhật upstream qua API của Plus giúp giảm nhu cầu sửa tệp rồi reload trong tình huống vận hành thường xuyên, nhưng phải xác nhận phạm vi API theo bản phát hành.

### 3.3. Xác thực và chính sách truy cập

Cả hai có thể hạn chế truy cập bằng cấu hình IP, Basic Auth, TLS phía client hoặc tích hợp dịch vụ ngoài tùy mô-đun. Plus bổ sung hỗ trợ xác minh JWT thông qua mô-đun tương ứng. **Xác minh JWT không tự tạo nên toàn bộ luồng OAuth 2.0/OIDC**: đăng nhập, cấp token, khóa ký, hết hạn và thu hồi phiên vẫn phải được thiết kế cùng hệ thống danh tính.

Nếu yêu cầu chỉ là kiểm tra phiên qua một dịch vụ auth riêng, OSS với `auth_request` có thể đã đủ. Nhu cầu xác minh JWT tại proxy, vận hành hỗ trợ chính thức và tích hợp doanh nghiệp có thể khiến Plus phù hợp hơn.

## 4. Ví dụ: reverse proxy cân bằng tải bằng OSS

Giả sử dịch vụ ứng dụng chạy trên `10.0.0.11:8000` và `10.0.0.12:8000`. Cấu hình dưới đây là một tệp Nginx độc lập minh họa cho môi trường học tập; IP và hostname cần được thay bằng giá trị thật khi triển khai.

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        least_conn;
        server 10.0.0.11:8000 max_fails=3 fail_timeout=10s;
        server 10.0.0.12:8000 max_fails=3 fail_timeout=10s;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

Những điều đáng chú ý:

1. **`upstream`** mô tả tập backend; `least_conn` ưu tiên server có số kết nối đang hoạt động ít hơn.
2. **`proxy_pass`** chuyển yêu cầu sang nhóm này. Đoạn cấu hình vẫn chạy trên Open Source nếu bản dựng có các mô-đun HTTP proxy thông thường.
3. **`max_fails=3 fail_timeout=10s`** liên quan tới cơ chế phát hiện lỗi thụ động, không tự tạo request định kỳ tới backend.
4. **`proxy_set_header`** truyền thông tin host và tuyến truy cập để backend có dữ liệu cần thiết. Khi Nginx đứng sau một proxy khác, phải cấu hình mô hình tin cậy IP/header cẩn thận.
5. Cổng `8080` dùng cho minh họa. HTTPS cần cấu hình `listen ... ssl` cùng chứng chỉ/khóa hợp lệ; không cần NGINX Plus chỉ để làm điều đó.

Khi một backend dừng nhận kết nối, Nginx có thể phát hiện lỗi trong các lần phục vụ thật và tạm tránh server đó theo cấu hình. Không nên diễn giải điều này thành bảo đảm mọi request đều không bị lỗi: các request đầu tiên đi tới backend hỏng vẫn có thể thất bại, tùy timeout, phương thức, chính sách retry và trạng thái ứng dụng.

## 5. Ví dụ: active health check bằng NGINX Plus

Với ứng dụng có endpoint `GET /healthz`, Plus có thể chủ động thăm dò backend. Đây là ví dụ riêng, **chỉ áp dụng cho NGINX Plus có hỗ trợ `health_check`**:

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        zone app_backend 64k;
        server 10.0.0.11:8000;
        server 10.0.0.12:8000;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
            health_check uri=/healthz;
        }
    }
}
~~~

Trong cấu hình này, `zone` tạo vùng bộ nhớ chia sẻ để các worker theo dõi trạng thái upstream. Chỉ thị `health_check` yêu cầu kiểm tra chủ động ở ngữ cảnh `location`. Khi server không đạt điều kiện kiểm tra, Plus có thể tạm ngừng chọn nó cho các request mới; khi kiểm tra hồi phục, server có thể quay lại vòng cân bằng tải.

Nếu sao chép `health_check` vào bản OSS thông thường, bước kiểm tra cấu hình sẽ báo **`unknown directive "health_check"`**. Đây là khác biệt về tính năng của sản phẩm, không phải lỗi chính tả và cũng không thể xử lý chỉ bằng cách đổi tên tệp cấu hình.

Ví dụ còn giản lược vì chưa thiết lập timeout, chính sách retry, tiêu chí thành công cụ thể, TLS phía backend, bảo vệ endpoint kiểm tra hoặc metric cảnh báo. Những yếu tố này phải được thiết kế khi đi vào hệ thống production.

## 6. Mô-đun mở rộng hoạt động ra sao?

### 6.1. Ba kiểu phân phối mô-đun

| Kiểu | Cách có mặt | Ví dụ điển hình | Điểm cần kiểm tra |
|---|---|---|---|
| Biên dịch tĩnh | Được gắn vào executable lúc build | HTTP proxy, rewrite hoặc các mô-đun core tùy bản dựng | Tùy chọn build và hỗ trợ chỉ thị |
| Mô-đun động chính thức/tùy chọn | Cài gói mô-đun phù hợp rồi `load_module` | NJS, image filter, một số mô-đun xử lý luồng và thống kê | Gói có tồn tại cho phiên bản, nền tảng và sản phẩm không? |
| Mô-đun cộng đồng/bên thứ ba | Cài từ nguồn đáng tin cậy hoặc tự biên dịch | GeoIP2, Brotli, headers-more, mô-đun Lua trong hệ sinh thái phù hợp | ABI, thư viện phụ thuộc, cập nhật bảo mật và trách nhiệm hỗ trợ |

**Tĩnh** và **động** nói về *cách nạp mã*. **Chính thức**, **bên thứ ba** và **chỉ dành cho Plus** nói về *nguồn cung cấp/quyền sử dụng*. Hai trục phân loại này độc lập: một mô-đun có thể là mô-đun chính thức được phân phối động.

Ví dụ ứng dụng của từng nhóm:

- **NJS**: bổ sung logic nhỏ bằng JavaScript trong những ngữ cảnh được hỗ trợ; không nên coi nó là ứng dụng Node.js chạy nguyên trạng.
- **GeoIP2**: tra cứu thông tin mạng/địa lý từ cơ sở dữ liệu tương thích qua mô-đun phù hợp; cân nhắc dữ liệu cập nhật và quyền riêng tư.
- **Brotli**: nén phản hồi nếu dùng mô-đun hỗ trợ; phải xem khả năng tương thích và cấu hình tránh nén không cần thiết.
- **headers-more**: thao tác header ngoài các chỉ thị HTTP mặc định; không nên cài chỉ để giải quyết vấn đề đã xử lý được bằng Nginx chuẩn.
- **Lua/OpenResty**: cung cấp cơ chế lập trình mở rộng trong một hệ sinh thái cụ thể; OpenResty không phải là tên gọi của NGINX Plus.

Nginx có sẵn nhiều chỉ thị cho cache, WebSocket, gRPC, TLS và rate limiting. **Không phải cứ có yêu cầu mới là cần cài mô-đun bên ngoài**. Hãy kiểm tra khả năng đã có trong bản dựng trước.

### 6.2. Kiểm tra mô-đun có sẵn

Trên máy có Nginx, dùng các lệnh sau:

~~~bash
nginx -v
nginx -V 2>&1
nginx -t
~~~

- `nginx -v`: xem phiên bản Nginx.
- `nginx -V`: xem phiên bản và tham số biên dịch, giúp nhận diện nhiều mô-đun tĩnh hoặc mô-đun có thể nạp động. Đầu ra **không phải** danh mục chắc chắn của mọi tệp `.so` đã cài.
- `nginx -t`: kiểm tra cú pháp và khả năng mở các tệp cấu hình/phụ thuộc theo điều kiện hiện tại trước khi reload.

Có thể dùng `nginx -T` để in cấu hình hiệu lực phục vụ chẩn đoán, nhưng đầu ra có thể chứa thông tin nhạy cảm trong chỉ thị cấu hình; chỉ ghi hoặc chia sẻ cho người được phép truy cập.

Trên nhiều bản đóng gói Linux, các mô-đun động nằm ở thư mục dạng `/usr/lib/nginx/modules/`; đường dẫn thực tế và cách cài đặt thay đổi theo bản phân phối. Một ví dụ chỉ thị nạp mô-đun:

~~~nginx
# Đặt ở ngữ cảnh chính (main), ngoài events/http/server.
# Chỉ dùng nếu đúng tệp .so đã được cài và tương thích.
load_module modules/ngx_http_image_filter_module.so;

events {
    worker_connections 1024;
}

http {
    server {
        listen 8080;

        location /preview/ {
            root /srv/www;
            image_filter resize 800 600;
        }
    }
}
~~~

Chỉ thị `load_module` được đặt ở **main context**, trước khi cấu hình dùng chỉ thị của mô-đun đó. Ví dụ nhằm minh họa mối liên hệ giữa *cài*, *nạp* và *sử dụng* mô-đun. Nó không ngụ ý mọi máy đều có sẵn `ngx_http_image_filter_module.so`.

### 6.3. Tại sao mô-đun có thể không nạp được?

Nginx và mô-đun động phải tương thích về bản dựng/binary interface, kiến trúc và thư viện phụ thuộc. Tùy chọn build như `--with-compat` có thể hỗ trợ xây dựng mô-đun động tương thích trong phạm vi được quy định, nhưng **không bảo đảm** một mô-đun bất kỳ hoạt động trên mọi bản Nginx.

Những lỗi thường gặp:

| Hiện tượng | Hướng kiểm tra |
|---|---|
| `unknown directive` | Xác nhận tên chỉ thị, ngữ cảnh được phép, mô-đun đã được build/nạp; kiểm tra xem có phải tính năng chỉ có trên Plus |
| `dlopen() ... No such file` | Kiểm tra đường dẫn, gói mô-đun và thư viện phụ thuộc |
| `module ... is not binary compatible` | Đối chiếu phiên bản, flags build, kiến trúc và nơi cung cấp mô-đun |
| `module ... is already loaded` | Kiểm tra `load_module` bị lặp hoặc mô-đun đã được nạp qua tệp cấu hình khác |
| Nginx chạy nhưng hành vi sai | Đọc `error_log`, kiểm tra thứ tự `location`, ngữ cảnh chỉ thị, header, timeout và đường đi tới backend |

Khi nâng cấp Nginx, phải đánh giá lại các mô-đun động, nhất là mô-đun bên thứ ba. Không nên copy tệp `.so` giữa hai server chỉ vì cùng là Linux hoặc cùng số phiên bản hiển thị.

## 7. Chọn OSS, Plus hay mô-đun mở rộng?

Hãy bắt đầu từ yêu cầu có thể kiểm chứng được thay vì bắt đầu từ tên sản phẩm.

| Tình huống | Lựa chọn khởi đầu hợp lý | Lý do |
|---|---|---|
| Website tĩnh, virtual host, TLS, HTTP reverse proxy cho vài service | Nginx OSS | Các tính năng đó đã có trong nền tảng |
| WebSocket/gRPC, cache tĩnh, giới hạn request, log tập trung | Nginx OSS | Thường cấu hình được bằng khả năng chuẩn; cần kiểm tra đúng phiên bản/mô-đun |
| Nhiều backend cần health probe chủ động và nhìn rõ trạng thái từng node ngay tại proxy | Cân nhắc NGINX Plus | Có active health check và khả năng quan sát upstream bổ sung |
| Yêu cầu session persistence bằng cookie tại proxy, API quản trị upstream, hợp đồng hỗ trợ | Đánh giá NGINX Plus | Phù hợp với một số năng lực và cam kết vận hành thương mại |
| Chỉ cần logic biến đổi header hoặc xử lý dữ liệu đặc thù | Kiểm tra chỉ thị chuẩn, rồi mới cân nhắc mô-đun | Tránh tăng phụ thuộc khi chức năng sẵn có đã đủ |
| Cần logic Lua hoặc module ngoài tương thích môi trường đặc biệt | Đánh giá hệ sinh thái module/OpenResty và khả năng bảo trì | Phải tính chi phí cập nhật, hỗ trợ, rủi ro tương thích |

Chi phí lựa chọn không chỉ là giá gói Plus. Với OSS, đội ngũ có thể phải tự triển khai dashboard, health probe từ hệ thống bên ngoài, quy trình cập nhật và phương án hỗ trợ. Với Plus, cần tính chi phí đăng ký, thiết kế vận hành phù hợp và các giới hạn theo phiên bản/gói dịch vụ. Tính sẵn sàng cao vẫn đòi hỏi ít nhất nhiều backend khỏe mạnh, thiết kế retry/timeout, quản lý cấu hình, giám sát và xử lý lỗi mạng.

### Quy trình ra quyết định thực hành

1. Liệt kê **yêu cầu bắt buộc**: thuật toán cân bằng tải, health check chủ động, kiểu sticky session, cách quản trị upstream, logging/metrics và SLA.
2. Lập bảng **khả năng đã có** trên bản Nginx dự định cài; kiểm chứng bằng tài liệu phiên bản, `nginx -V` và thử cấu hình trong môi trường thử nghiệm.
3. Nếu thiếu khả năng, phân biệt **tính năng Plus** với **mô-đun có thể thêm cho OSS**. Kiểm tra cả nguồn gốc, bảo trì và đường nâng cấp của mô-đun.
4. Kiểm thử đường đi của request khi backend chậm, trả 5xx, ngắt kết nối, hết hạn TLS và khi reload proxy. Quyết định dựa trên yêu cầu vận hành thực tế.

## 8. Những hiểu lầm phổ biến

**“Dùng reverse proxy, load balancing hoặc HTTPS thì phải mua Plus.”** Không đúng. Cả ba đều là khả năng phổ biến của OSS; Plus chỉ cần được cân nhắc khi có yêu cầu về năng lực bổ sung hoặc hỗ trợ thương mại.

**“OSS không có kiểm tra sức khỏe.”** Không chính xác. OSS có kiểm tra thụ động dựa trên các lần truy cập thất bại. Thứ thường được nhắc đến như tính năng bổ sung của Plus là kiểm tra **chủ động**.

**“Có module động là có mọi tính năng Plus.”** Không đúng. Module động phụ thuộc cách build, sản phẩm, giấy phép và tương thích. `health_check` trong ví dụ Plus không tự xuất hiện khi cài mô-đun image filter hay NJS.

**“Dùng `ip_hash` sẽ giữ phiên chính xác cho từng người.”** Không chắc. Nhiều người dùng có thể chia sẻ một IP qua NAT, và IP của người dùng có thể thay đổi. Hãy chọn chiến lược lưu phiên phía ứng dụng hoặc sticky session theo yêu cầu thực tế.

**“Có `nginx -t` thành công nghĩa là upstream đều khỏe.”** Không. Lệnh này xác thực cấu hình và một số điều kiện mở tệp; nó không đảm bảo backend sẵn sàng, route đúng hay chứng chỉ ở mọi phía còn hợp lệ trong toàn bộ thời gian vận hành.

## 9. Bài tập áp dụng

**Bài 1 — Phân loại tính năng.** Một nhóm triển khai hai backend HTTP, cần TLS, cân bằng tải round robin, cache và giới hạn 100 request/giây cho một vùng chính sách. Nhóm có bắt buộc dùng Plus không?  
*Gợi ý đáp án:* Không bắt buộc. OSS có các thành phần cần thiết nếu được build và cấu hình phù hợp. Cần định nghĩa chính xác cách tính rate limit, xử lý vượt ngưỡng và key áp dụng.

**Bài 2 — Phân biệt sự cố.** Dùng cấu hình OSS ở mục 4, backend B bị treo nhưng vẫn giữ TCP connection trong một số trường hợp. Vì sao người dùng có thể gặp request chậm trước khi proxy ngừng chọn B?  
*Gợi ý đáp án:* Kiểm tra thụ động phát hiện lỗi thông qua request thực và timeout; không có phép thăm dò định kỳ độc lập. Cần điều chỉnh timeout/retry an toàn và cân nhắc active health check hoặc cơ chế phát hiện khác.

**Bài 3 — Chẩn đoán module.** Sau khi chuyển cấu hình từ Plus sang OSS, `nginx -t` báo `unknown directive "health_check"`. Người vận hành nên làm gì?  
*Gợi ý đáp án:* Xác nhận phiên bản/sản phẩm; đối chiếu danh sách tính năng và thiết kế lại health check theo khả năng của OSS hoặc triển khai Plus theo yêu cầu. Không cố sửa bằng cách đổi `location`, và không tải một `.so` không rõ nguồn gốc.

**Bài 4 — Đánh giá extension.** Một nhóm đề xuất module Brotli bên thứ ba để giảm băng thông. Trước khi cài lên production, cần kiểm tra những gì?  
*Gợi ý đáp án:* Khả năng có sẵn qua gói chính thức; tương thích với Nginx và hệ điều hành; thư viện phụ thuộc; nguồn cung, bảo trì và cảnh báo bảo mật; tác động CPU/độ trễ; khả năng rollback khi nâng cấp.

## 10. Ghi nhớ khi vận hành

- **OSS** đủ cho phần lớn bài toán web server, virtual host, proxy, TLS, upstream, cache, giới hạn truy cập và logging thông dụng.
- **NGINX Plus** đáng đánh giá khi cần health check chủ động, API/trạng thái upstream nâng cao, session persistence chuyên biệt hoặc dịch vụ hỗ trợ thương mại.
- **Mô-đun mở rộng** tăng khả năng xử lý nhưng kéo theo yêu cầu quản lý bản dựng, nguồn gốc, tương thích, bảo mật và nâng cấp.
- Muốn biết một chỉ thị có dùng được hay không, hãy kiểm tra **đúng sản phẩm + đúng phiên bản + đúng mô-đun + đúng ngữ cảnh cấu hình** và xác minh bằng `nginx -t` cùng thử nghiệm trên lưu lượng đại diện.

Các ví dụ IP, hostname và cấu hình trong bài có mục đích học tập. Trong môi trường thật, bổ sung HTTPS, timeout, chính sách tin cậy IP, log/metric, kiểm soát truy cập vào giao diện quản trị và thử nghiệm kịch bản backend lỗi trước khi đưa vào vận hành.
