# Reverse proxy, TLS termination và header chuyển tiếp

> **Trọng tâm bài học:** Phân chia trách nhiệm giữa reverse proxy kết thúc TLS, máy chủ WSGI/ASGI và ứng dụng Python khi khôi phục ngữ cảnh URL công khai. **Nguyên tắc cốt lõi:** Chỉ diễn giải metadata từ peer trực tiếp được cho phép bằng địa chỉ chính xác, đồng thời tách thông tin đó khỏi giao thức thật của từng chặng kết nối.

## Mục tiêu học tập

- Vẽ được hai chặng kết nối khi proxy kết thúc TLS.
- Phân biệt transport thực với thông tin URL công khai mà ứng dụng cần biết.
- Viết hợp đồng chuyển tiếp cho scheme, host và địa chỉ client.
- Chỉ rõ peer nào được phép cung cấp metadata, bằng địa chỉ chính xác.
- Đối chiếu phạm vi cấu hình Uvicorn, Gunicorn và middleware WSGI.
- Kiểm tra tính nhất quán của một hồ sơ phát hành bằng fixture tĩnh, không gửi request.

Một ứng dụng Python chạy đúng trong môi trường phát triển chưa chắc đã nhìn thấy đúng thông tin khi được đặt sau máy chủ trung gian. Trình duyệt dùng HTTPS, nhưng tiến trình Python nhận HTTP trên loopback; địa chỉ kết nối trực tiếp là địa chỉ proxy, không nhất thiết là địa chỉ người dùng. Nếu không thiết kế rõ cách chuyển tiếp thông tin, ứng dụng có thể tạo đường dẫn sai scheme, chuyển hướng lặp hoặc ghi log thiếu ngữ cảnh.

Bài này thuộc chương **Vòng đời máy chủ** trong phạm vi xây dựng và phát hành ứng dụng Python. Trọng tâm là phân chia trách nhiệm giữa reverse proxy, máy chủ WSGI/ASGI và ứng dụng, để cấu hình phát hành có thể được giải thích, kiểm tra và bảo trì.

Các sơ đồ, cấu hình và bản ghi bên dưới là tài liệu tĩnh. Tên `app.example.test` dành cho ví dụ; mọi đường dẫn chứng thư chỉ là chỗ giữ chỗ. Không có dịch vụ thực, chứng thư thực hay kết quả chạy thử nào được ngụ ý. Phần thực hành chỉ yêu cầu đọc và đối chiếu dữ liệu bình thường có sẵn, không gửi request hoặc triển khai máy chủ.

Bạn nên biết HTTP request/response, ý nghĩa của URL, địa chỉ loopback, cổng lắng nghe và vai trò cơ bản của WSGI/ASGI. Bài không trình bày cài đặt Nginx, cấp chứng thư, OAuth hay vận hành một hệ thống cân bằng tải hoàn chỉnh.

## 1. Một request, hai chặng kết nối

### Reverse proxy đứng ở đâu?

Reverse proxy tiếp nhận request thay mặt cho ứng dụng rồi tạo kết nối tới máy chủ phía sau, thường gọi là **upstream** hoặc **backend**. Người dùng tương tác với địa chỉ công khai; tiến trình Python không cần trực tiếp tiếp nhận mọi kết nối từ bên ngoài.

Mô hình học tập trong bài đặt cả proxy và ứng dụng trên cùng máy, chỉ dùng listener loopback:

```mermaid
flowchart TD
    B["Trình duyệt mô phỏng"] -->|"Chặng A: HTTPS"| N["Nginx: 127.0.0.1:8443, kết thúc TLS"]
    N -->|"Chặng B: kết nối HTTP mới"| U["Uvicorn: 127.0.0.1:8000"]
    U -->|"Peer chính xác được tin: 127.0.0.1"| C["Ngữ cảnh ASGI đã chuẩn hóa"]
    C --> A["Ứng dụng tạo URL công khai"]
    N --> L["Log proxy giữ thông tin chặng TLS và peer"]
```

URL bình thường của fixture là `https://app.example.test:8443/orders`.

Chặng A và B không phải cùng một kết nối được kéo dài. Vì thế, câu “request này có HTTPS không?” cần làm rõ đang nói đến chặng nào:

- Với trình duyệt: có TLS tới Nginx.
- Với socket mà Uvicorn nhận: không có TLS trong mô hình này.
- Với logic tạo URL công khai: cần biết scheme ngoài proxy là `https`.

Header chuyển tiếp mang thông tin ngữ cảnh qua ranh giới đó. Chúng không biến một socket HTTP thành socket TLS.

### Phân công trách nhiệm

| Thành phần | Trách nhiệm trong thiết kế của bài | Không nên suy ra |
|---|---|---|
| Reverse proxy | Tiếp nhận kết nối, kết thúc TLS, chọn upstream, chuẩn hóa metadata | Có proxy nghĩa là ứng dụng đã được xác thực người dùng |
| Máy chủ ASGI/WSGI | Phục vụ ứng dụng, áp dụng cấu hình proxy được cho phép | Tự biết mọi quy ước của hạ tầng phía trước |
| Framework | Dùng ngữ cảnh request để tạo URL, redirect, xử lý cookie | Có thể đọc tùy ý header thô thay cho hợp đồng tin cậy |
| Ứng dụng | Xử lý nghiệp vụ, phân quyền, ghi log theo chính sách | Địa chỉ IP đồng nghĩa với danh tính tài khoản |
| Hạ tầng vận hành | Kiểm soát đường truy cập, cấp và thay chứng thư, giám sát | Một lần cấu hình đúng sẽ không bao giờ cần cập nhật |

Có thể giao thêm việc như phục vụ tệp tĩnh hay giới hạn kích thước request cho proxy, nhưng đó là các quyết định riêng. Không nên dùng một cấu hình “tổng hợp mọi thứ” khi chưa hiểu những trường mà nó sửa đổi.

## 2. TLS termination không đồng nghĩa với mã hóa mọi chặng

**TLS termination** là điểm kết thúc phiên TLS. Proxy giải mã dữ liệu để xử lý HTTP, sau đó chọn cách liên lạc với upstream.

| Phương án | Chặng tới proxy | Chặng tới Python | Hệ quả thiết kế |
|---|---|---|---|
| Kết thúc TLS, HTTP nội bộ | HTTPS | HTTP | Phải đánh giá và bảo vệ chặng nội bộ |
| Kết thúc rồi mã hóa lại | HTTPS | Một phiên HTTPS khác | Proxy phải xác minh chứng thư upstream |
| Chuyển tiếp TLS ở tầng vận chuyển | TLS đi xuyên qua | TLS kết thúc phía sau | Proxy không xử lý HTTP theo cách của ví dụ này |

Không chọn HTTP nội bộ chỉ vì một địa chỉ được gọi là “private”. Khi hai tiến trình ở khác máy, khác miền quản trị hoặc đi qua mạng dùng chung, cần đánh giá lại yêu cầu mã hóa và xác thực giữa các dịch vụ. Ví dụ loopback trong bài không phải khuyến nghị mở cổng backend trên mạng nội bộ.

### Chứng thư cần khớp với tên nào?

Trong mô hình, trình duyệt đánh giá chứng thư cho `app.example.test`; cổng `8443` không phải một phần tên DNS trong chứng thư. Tệp chứng thư, chuỗi trung gian và khóa riêng phải thuộc đúng cấu hình của listener nhận TLS. Khóa riêng không được đưa vào kho mã nguồn hoặc log.

Nginx có các chỉ thị `ssl_certificate`, `ssl_certificate_key` và `ssl_protocols`. Chứng thư máy chủ đứng trước các chứng thư trung gian trong tệp chuỗi. Chính sách TLS trong ví dụ chọn `TLSv1.2 TLSv1.3`; khả năng sử dụng còn phụ thuộc bản dựng Nginx/OpenSSL, nên đối chiếu tài liệu đúng bản đã đóng gói thay vì suy từ một ví dụ trên mạng. [Tài liệu HTTPS của Nginx](https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_certificate).

Đối với miền `.test`, môi trường học tập cần cơ chế tin cậy thử nghiệm được quản lý riêng nếu sau này được triển khai. Bài này không cung cấp hay yêu cầu tạo khóa, không yêu cầu tắt kiểm tra chứng thư và không thực hiện kết nối.

### Scheme công khai và scheme nội bộ là hai khái niệm

Nếu chặng B cũng dùng TLS, scheme nội bộ lúc này là `https`, nhưng ứng dụng vẫn cần hợp đồng rõ ràng về scheme mà người dùng đã sử dụng ở biên. Đổi upstream sang HTTPS không tự giải quyết vấn đề host, cổng công khai hay đường dẫn gốc của ứng dụng.

Với mã hóa lại, chỉ đổi `proxy_pass` sang upstream HTTPS là chưa đủ. Nginx có các thiết lập riêng cho tên upstream, SNI, CA tin cậy và xác minh chứng thư: `proxy_ssl_name`, `proxy_ssl_server_name`, `proxy_ssl_trusted_certificate`, `proxy_ssl_verify`. Đây là một cấu hình khác cần thiết kế và duyệt riêng, không bổ sung nửa chừng vào fixture HTTP loopback. [Tham chiếu TLS tới upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify).

## 3. Hợp đồng tin cậy cho thông tin chuyển tiếp

### Peer trực tiếp khác với client được mô tả

**Peer trực tiếp** là đầu bên kia của kết nối mà máy chủ nhận được. Trong sơ đồ trên, Uvicorn thấy kết nối từ Nginx qua `127.0.0.1`. Đó là căn cứ để quyết định có chấp nhận metadata do proxy đưa tới hay không.

**Client được mô tả** là địa chỉ mà proxy báo lại trong ngữ cảnh request. Thông tin này hữu ích cho quan sát và một số chính sách lưu lượng, nhưng không thay thế phiên đăng nhập, API key hoặc chứng thư client.

Một nguyên tắc cần giữ xuyên suốt:

> Trước hết xác định bên được phép cung cấp metadata, sau đó mới diễn giải metadata của bên đó.

Không lấy chính một header chứa địa chỉ để quyết định ai được quyền gửi các header còn lại.

### Chọn đúng trường, đúng bên ghi

| Trường | Ý nghĩa theo hợp đồng của bài | Bên tạo giá trị trước khi vào Python |
|---|---|---|
| `Host` | Authority công khai cố định: `app.example.test:8443` | Nginx ghi giá trị đã định trước |
| `X-Forwarded-Proto` | Scheme ở chặng A | Nginx lấy từ kết nối mà nó xử lý |
| `X-Forwarded-For` | Địa chỉ client mà proxy biên quan sát | Nginx ghi từ địa chỉ kết nối trực tiếp |
| `Forwarded` | Không dùng trong hợp đồng này | Không chuyển tiếp |
| `X-Forwarded-Host`, `X-Forwarded-Port` | Không dùng vì authority đã có trong `Host` | Không chuyển tiếp |
| `X-Forwarded-Prefix` | Không dùng vì ứng dụng ở gốc `/` | Không chuyển tiếp |

`Forwarded` là header được chuẩn hóa trong RFC 7239, có thể biểu diễn thông tin như `for`, `proto`, `host`. Nó không đồng nhất về cú pháp với họ `X-Forwarded-*`. Sự hiện diện của một chuẩn không có nghĩa mọi máy chủ Python đều tự xử lý chuẩn đó. Hợp đồng phải chọn rõ loại header mà thành phần nhận hỗ trợ. [RFC 7239](https://datatracker.ietf.org/doc/html/rfc7239).

Trong bài, proxy là biên HTTP duy nhất. Nó tạo mới các giá trị cần dùng, thay vì duy trì một chuỗi lịch sử chưa được định nghĩa. Không có nhu cầu để ứng dụng tự tách một danh sách địa chỉ và chọn một phần tử bằng quy tắc tùy ý.

### Danh sách tin cậy phải cụ thể

Đối với fixture, danh sách peer được tin chỉ gồm **`127.0.0.1`**. Không tự động thêm `::1` vì mẫu này không sử dụng listener IPv6. Khi thực sự thêm đường kết nối IPv6, phải cập nhật cả sơ đồ, listener và danh sách peer bằng địa chỉ chính xác tương ứng.

Danh sách cho phép metadata không phải cơ chế chặn kết nối. Hai lớp phải cùng có mặt:

1. **Đường truy cập backend:** chỉ bên được phép mới tới được listener theo thiết kế hạ tầng.
2. **Diễn giải metadata:** máy chủ chỉ dùng thông tin chuyển tiếp từ peer đã xác định.

Loopback ngăn máy khác kết nối trực tiếp tới listener đó, nhưng không phân biệt các tiến trình cùng máy. Mẫu này giả định máy không chạy tiến trình cục bộ không đáng tin. Nếu giả định không đúng, cần cách ly tiến trình hoặc một kênh IPC có kiểm soát quyền phù hợp, không mở rộng danh sách tin cậy để tiện cấu hình.

Không dùng miền IP rộng, toàn bộ mạng container hoặc chế độ tin mọi peer chỉ vì backend chưa thấy client bên ngoài. Khi địa chỉ peer thay đổi do NAT hay thay đổi mạng, cần xác nhận lại peer thực tế từ hồ sơ hạ tầng được phép và sửa đúng địa chỉ đó.

## 4. Sản phẩm mẫu: hồ sơ đơn proxy từ TLS đến URL Python

**Bối cảnh đầu-cuối:** Nhóm phát hành một ứng dụng ASGI quản lý đơn hàng, chỉ có trang `/orders` cần đối chiếu trong hồ sơ này. Đầu vào là URL `https://app.example.test:8443/orders`, một Nginx tại `127.0.0.1:8443`, một Uvicorn tại `127.0.0.1:8000` và trình duyệt cục bộ có địa chỉ `127.0.0.1`. Đầu ra gồm mảnh cấu hình proxy, bản kê Uvicorn và mô-đun dữ liệu Python ghi đầy đủ kết quả mong đợi của lượt truy cập bình thường; tất cả chỉ được đọc tĩnh.

### Điều kiện của mẫu

Đây là **mảnh cấu hình tĩnh để phân tích**, không phải tệp Nginx hoàn chỉnh và không phải hướng dẫn khởi chạy. Các khối được đặt trong ngữ cảnh `http` của một cấu hình giả định đã có cấu trúc cơ bản hợp lệ.

Các điều kiện đi kèm không được bỏ qua:

- Chỉ có một proxy HTTP trước Uvicorn.
- Cả hai listener đều ở loopback IPv4 như sơ đồ.
- Không có CDN, load balancer phía trước hay cấu hình Real IP kế thừa làm đổi ý nghĩa `$remote_addr`.
- Tên được chấp nhận là `app.example.test`; cổng công khai của fixture là `8443`.
- Ứng dụng phục vụ ở `/`, không bỏ tiền tố đường dẫn.
- Các tệp TLS chỉ là tên minh họa; mẫu không thể chạy nguyên trạng nếu chưa có thiết lập chứng thư riêng.

```nginx
# Mảnh cấu hình minh họa trong ngữ cảnh http.
ssl_protocols TLSv1.2 TLSv1.3;

server {
    listen 127.0.0.1:8443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/example-tls/app.example.test-chain.pem;
    ssl_certificate_key /etc/example-tls/app.example.test-key.pem;

    # Ràng buộc tên HTTP, không chỉ dựa vào server_name.
    if ($host != app.example.test) {
        return 400;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        # Hợp đồng authority và hai trường metadata đang sử dụng.
        proxy_set_header Host app.example.test:8443;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Không cung cấp các nguồn metadata thay thế ngoài hợp đồng.
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Host "";
        proxy_set_header X-Forwarded-Port "";
        proxy_set_header X-Forwarded-Prefix "";
        proxy_set_header X-Real-IP "";
        proxy_set_header X-Forwarded-Protocol "";
        proxy_set_header X-Forwarded-Ssl "";
    }
}
```

Trong Nginx, `proxy_set_header` định nghĩa lại trường gửi tới upstream; giá trị rỗng khiến trường đó không được gửi. Việc ghi địa chỉ bằng `$remote_addr` trong mẫu là quyết định cho **một proxy biên**, không phải quy tắc cho mọi chuỗi proxy. Danh sách chỉ thị header cũng cần được kiểm tra theo phạm vi kế thừa khi tách cấu hình thành nhiều `location`. [Tham chiếu `proxy_set_header`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header).

`server_name` tham gia chọn virtual host; tên không khớp có thể được đưa vào server mặc định của listener. Vì vậy không xem riêng dòng `server_name` là toàn bộ chính sách chấp nhận tên. Mẫu có kiểm tra tên HTTP; một cấu hình phát hành hoàn chỉnh còn cần chính sách virtual host mặc định và TLS tương ứng. [Cách Nginx chọn server](https://nginx.org/en/docs/http/request_processing.html).

### Bản kê Uvicorn tương ứng

Bảng sau mô tả cấu hình dự kiến, không phải lệnh thực thi:

| Thiết lập | Giá trị trong mẫu | Lý do chọn |
|---|---|---|
| `host` | `127.0.0.1` | Chỉ lắng nghe loopback IPv4 |
| `port` | `8000` | Khớp upstream trong proxy |
| `proxy_headers` | `True` | Bật diễn giải các trường được hỗ trợ |
| `forwarded_allow_ips` | Chuỗi `127.0.0.1` | Chỉ tin peer kết nối đã chỉ định |
| `root_path` | Chuỗi rỗng | Không có tiền tố bị proxy loại bỏ |

Uvicorn tài liệu hóa `--proxy-headers` và `--forwarded-allow-ips` cho việc dùng `X-Forwarded-Proto`, `X-Forwarded-For` từ peer được tin. Cấu hình này không tự biến mọi header mang tiền tố `X-Forwarded-` thành thông tin đáng tin. Nên đặt giá trị tường minh thay vì phụ thuộc mặc định hoặc biến môi trường không được quản lý. [Thiết lập HTTP của Uvicorn](https://uvicorn.dev/settings/#http).

Chỉ định `forwarded_allow_ips` là cấu hình **tin metadata**, không phải tường lửa cho listener. Không được thay `host` thành địa chỉ mọi giao diện rồi cho rằng danh sách này đã hạn chế ai có thể gửi HTTP đến ứng dụng.

### Vì sao cố định `Host`?

Ứng dụng minh họa chỉ có một authority công khai. Cố định `Host` giúp hợp đồng dễ kiểm tra và giữ đúng cổng `8443` khi ứng dụng xây dựng URL. Đây không phải mẫu cho nền tảng đa khách hàng với nhiều tên miền.

Nếu hệ thống cần nhiều tên hợp lệ, phải thiết kế danh sách tên, quy tắc chọn authority và chính sách framework tương ứng. Đừng chuyển tiếp một giá trị bất kỳ chỉ để làm mất lỗi tạo URL. Kiểm soát tên hợp lệ và kiểm soát peer cung cấp scheme là hai việc khác nhau.

### Đầu ra hoàn chỉnh để bàn giao

`release_fixture.py` dưới đây là một mô-đun dữ liệu Python hoàn chỉnh, chỉ có hằng dữ liệu, không có I/O, lời gọi máy chủ hoặc thao tác tạo request. Đây là bản kê kỳ vọng để đọc cùng cấu hình phía trên, không phải kết quả đo hay tệp được Uvicorn tự động nạp. Nó cũng không mô phỏng các header thô.

```python
RELEASE_FIXTURE = {
    "public_url": "https://app.example.test:8443/orders",
    "proxy_listener": ("127.0.0.1", 8443),
    "backend_listener": ("127.0.0.1", 8000),
    "tls_termination": "nginx",
    "backend_transport": "http",
    "backend_direct_peer": "127.0.0.1",
    "uvicorn_settings": {
        "host": "127.0.0.1",
        "port": 8000,
        "proxy_headers": True,
        "forwarded_allow_ips": "127.0.0.1",
        "root_path": "",
    },
    "expected_context": {
        "client_host": "127.0.0.1",
        "scheme": "https",
        "public_host": "app.example.test",
        "public_port": 8443,
        "path": "/orders",
    },
    "expected_url": "https://app.example.test:8443/orders",
    "review_scope": "static_local_fixture_only",
}
```

**Ba quyết định thiết kế:**

1. **Tách transport khỏi URL:** `backend_transport` giữ giá trị `http`, còn `expected_context.scheme` là `https`. Nhờ đó hồ sơ không ngụ ý chặng nội bộ đã được mã hóa chỉ vì URL công khai dùng HTTPS.
2. **Giới hạn bên cung cấp ngữ cảnh:** Listener và peer tin cậy đều là địa chỉ cụ thể `127.0.0.1`, nhưng được ghi ở các trường riêng vì chúng giải quyết hai vấn đề khác nhau. Hồ sơ giả định tiến trình cùng máy thuộc miền tin cậy đã nêu ở mục 3.
3. **Giữ nguyên authority ngoài proxy:** Host công khai và cổng `8443` được ghi riêng, rồi xuất hiện đầy đủ trong `expected_url`. Cổng backend `8000` chỉ phục vụ chặng B, không được dùng để tạo liên kết công khai.

**Tiêu chí chấp nhận:** Đối chiếu trên giấy phải truy vết được URL đầu vào qua Nginx, kết nối mới tới Uvicorn, ngữ cảnh sau chuẩn hóa và URL đầu ra giống nhau; đồng thời hồ sơ vẫn ghi chặng B là HTTP. Kết luận này chỉ xác nhận fixture nhất quán, không xác nhận một dịch vụ đã được triển khai.

**Nhánh biên:** Khi hồ sơ thay chứng thư chưa có bằng chứng tên `app.example.test` trong danh tính chứng thư hoặc thiếu chuỗi trung gian, ghi “chưa đủ bằng chứng TLS” và giữ hồ sơ ở bước chờ rà soát. Không sửa scheme kỳ vọng thành `http`, bỏ kiểm tra chứng thư hay kết luận sẵn sàng phát hành từ bảng metadata; phần thiếu phải được người phụ trách TLS bổ sung trước.

## 5. Python nên đọc ngữ cảnh đã chuẩn hóa

### Nhánh ASGI

Ứng dụng ASGI nhận thông tin HTTP qua `scope`. Những trường như `scheme`, `client`, `server` và danh sách `headers` có ý nghĩa riêng. `server` không nhất thiết trở thành authority công khai chỉ vì có middleware proxy; ứng dụng nên dùng cơ chế request/URL do framework cung cấp đúng với hợp đồng triển khai. [Đặc tả HTTP ASGI](https://asgi.readthedocs.io/en/stable/specs/www.html#http-connection-scope).

Không thêm đoạn xử lý tự đổi scheme trong từng endpoint. Nếu endpoint A dùng ngữ cảnh của framework còn endpoint B đọc trực tiếp một header khác, ứng dụng có hai định nghĩa về cùng một request. Các lỗi redirect và log khi đó khó tái hiện bằng cách đọc cấu hình.

Nên có một nơi chịu trách nhiệm chuẩn hóa, rồi để các lớp nghiệp vụ tiêu thụ kết quả. Đồng thời, giữ riêng dữ liệu vận hành về peer tại proxy; việc trường client trong ứng dụng đã được chuẩn hóa không chứng minh nó là peer socket ban đầu.

### Nhánh WSGI: không bê nguyên kỳ vọng từ ASGI

Với WSGI, các giá trị thường cần kiểm tra là `wsgi.url_scheme`, `HTTP_HOST`, `SCRIPT_NAME` và `PATH_INFO`. Chúng góp phần tái dựng URL và đường dẫn ứng dụng. [PEP 3333, biến môi trường WSGI](https://peps.python.org/pep-3333/#environ-variables).

Gunicorn có `forwarded_allow_ips` và `secure_scheme_headers` cho việc xác định scheme từ proxy được phép. Một bản kê tĩnh tương ứng cho phần scheme có thể là:

```python
# Giá trị minh họa của cấu hình Gunicorn, không khởi chạy dịch vụ.
bind = "127.0.0.1:8000"
forwarded_allow_ips = "127.0.0.1"
secure_scheme_headers = {"X-FORWARDED-PROTO": "https"}
```

Thiết lập scheme không có nghĩa `REMOTE_ADDR` tự trở thành địa chỉ client theo `X-Forwarded-For`. Phải kiểm tra riêng cách framework/middleware xử lý địa chỉ. Không xem tùy chọn Gunicorn và Uvicorn là hoàn toàn tương đương chỉ vì có tên gần giống nhau. [Thiết lập scheme của Gunicorn](https://gunicorn.org/reference/settings/#secure_scheme_headers).

Werkzeug `ProxyFix` dùng số lượng giá trị tin cậy riêng cho từng loại header, không dùng danh sách IP peer. Vì vậy số đếm không thay cho một ranh giới truy cập backend đã được bảo vệ. Không thêm middleware chỉ để “cho chắc”; phải xác định ai đã chuẩn hóa trường nào, và chỉ dùng nó sau lớp kiểm soát peer chính xác phù hợp. Bài không đưa cấu hình `ProxyFix` dùng độc lập. [Tài liệu `ProxyFix`](https://werkzeug.palletsprojects.com/en/stable/middleware/proxy_fix/).

## 6. Những thay đổi hạ tầng buộc phải xem lại hợp đồng

### Thêm một load balancer trước Nginx

Khi có thêm một proxy, Nginx không còn trực tiếp thấy kết nối từ client ban đầu. Không thể tiếp tục gọi `$remote_addr` là địa chỉ người dùng theo giả định cũ.

Trước khi thay cấu hình, cần trả lời:

1. Proxy nào thực sự tiếp xúc client và quan sát TLS bên ngoài?
2. Chặng nào có TLS, chặng nào là HTTP?
3. Peer trực tiếp của từng listener là địa chỉ chính xác nào?
4. Thành phần nào tạo mới, giữ lại hoặc chuẩn hóa từng trường?
5. Thành phần nào chuyển metadata thành ngữ cảnh mà Python đọc?
6. Mỗi đường truy cập tới backend có cùng đi qua chuỗi đã mô tả không?

Không tăng số lượng proxy tin cậy như một cách đoán mò. Mỗi header có thể được các thành phần xử lý khác nhau; “hai proxy” không đủ mô tả một hợp đồng.

Nếu Nginx được giao nhiệm vụ khôi phục địa chỉ bằng Real IP, các chỉ thị `set_real_ip_from`, `real_ip_header`, `real_ip_recursive` liên quan trực tiếp đến cách xác định địa chỉ. Chỉ liệt kê các peer chính xác đã xác minh; cần phân biệt địa chỉ kết nối trước và sau chuẩn hóa khi ghi log. Mẫu đơn proxy phía trên không bật cơ chế này. [Module Real IP của Nginx](https://nginx.org/en/docs/http/ngx_http_realip_module.html).

### Đưa ứng dụng xuống một tiền tố URL

Giả sử sau này URL công khai là `/portal/orders`, nhưng upstream nhận `/orders`. Khi ấy cần thỏa thuận về tiền tố được loại bỏ. ASGI dùng `root_path`, WSGI có `SCRIPT_NAME`; không thể chỉ sửa scheme rồi hy vọng mọi URL trở lại đúng.

Đây là thay đổi định tuyến, không phải đổi chứng thư. Cần kiểm tra các URL tự tạo, đường dẫn tài liệu API và callback đã đăng ký. Fixture hiện tại để ứng dụng ở `/` nhằm tránh ghép lẫn hai thay đổi độc lập.

### Thay đổi cách phục vụ request dài

Mẫu dùng HTTP thông thường. Nó chưa mô tả nâng cấp WebSocket, luồng sự kiện dài hoặc chính sách buffering cho tải lớn. Việc TLS và header đúng không chứng minh các giao thức đó đã sẵn sàng. Khi có yêu cầu mới, hãy bổ sung hợp đồng giao thức, timeout và giới hạn tài nguyên thay vì sao chép nguyên mẫu.

## 7. Tính đúng đắn khi phát hành và bảo trì

### Quy trình thay đổi nên tạo ra bằng chứng gì?

Một thay đổi proxy/TLS nên được xem như thay đổi ứng dụng: có bản cấu hình được quản lý, người chịu trách nhiệm, tiêu chí chấp nhận và phương án quay lại.

Các bằng chứng cần chuẩn bị trong quy trình phát hành của một môi trường được ủy quyền gồm:

| Nhóm bằng chứng | Điều cần thể hiện |
|---|---|
| Sơ đồ kết nối | Listener, giao thức và peer chính xác của từng chặng |
| Hồ sơ TLS | Tên chứng thư, chuỗi CA, hạn dùng, nơi lưu khóa và người phụ trách gia hạn |
| Hợp đồng metadata | Tên trường, bên ghi, bên đọc và tác dụng được phép |
| Cấu hình hiệu lực | Không có thiết lập kế thừa hoặc biến môi trường làm thay đổi giả định |
| Kỳ vọng chức năng | URL, redirect, cookie và log cùng phản ánh một authority công khai |
| Khả năng quay lại | Cặp cấu hình proxy/ứng dụng trước thay đổi vẫn được lưu theo quy trình |

Bài này chỉ lập và đọc các bằng chứng trên. Không có thao tác reload, thay chứng thư hay gửi lưu lượng nào được thực hiện trong phần học.

### Liên hệ với redirect và cookie

Một URL công khai đúng cần khớp scheme, authority và tiền tố. Nếu trình duyệt đang ở HTTPS nhưng ứng dụng vẫn coi request là HTTP, lớp chuyển hướng HTTPS có thể liên tục yêu cầu điều vốn đã đúng ở biên. Khi đó cần đối chiếu điểm kết thúc TLS và cách chuẩn hóa scheme trước, không tắt bảo vệ HTTPS theo cảm tính.

Cookie dùng cho phiên nhạy cảm vẫn cần chính sách `Secure`, `HttpOnly`, `SameSite` phù hợp ở framework. Metadata đúng chỉ cung cấp ngữ cảnh; nó không tự quyết định hết chính sách cookie và cũng không làm một chặng HTTP trở nên được mã hóa.

HSTS là chính sách do trình duyệt ghi nhớ cho việc dùng HTTPS, được truyền qua response HTTPS. Nó không thay thế chứng thư hợp lệ hoặc mã hóa chặng upstream. Phạm vi tên miền và thời hạn của chính sách cần được quyết định trước khi bật, đặc biệt với các miền con; bài không gắn sẵn HSTS dài hạn vào fixture. [RFC 6797](https://datatracker.ietf.org/doc/html/rfc6797).

### Quan sát mà không thu thập quá mức

Log nên giúp trả lời request đã đi qua đâu và ứng dụng hiểu nó thế nào. Chỉ lưu trường cần thiết theo chính sách dữ liệu; không ghi cookie phiên, token hay toàn bộ header để tiện chẩn đoán.

Phân biệt rõ:

- Peer socket do proxy hoặc máy chủ quan sát.
- Địa chỉ client sau chuẩn hóa theo hợp đồng.
- Scheme và authority công khai mà ứng dụng sử dụng.
- Mã tương quan request do hệ thống quản lý nếu có.

Sau khi triển khai thay đổi trong thực tế, những chỉ số như lỗi upstream, vòng chuyển hướng bất thường hoặc thời hạn chứng thư cần có chủ sở hữu theo dõi. Sức khỏe tiến trình Python và sức khỏe đường đi HTTPS là hai nhóm tín hiệu bổ sung cho nhau.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong hồ sơ |
|---|---|---|
| Ghi “toàn bộ đường đi có TLS” vì URL là HTTPS | Bỏ qua kết nối mới do proxy tạo; đánh giá sai mức bảo vệ dữ liệu nội bộ | Ghi riêng chặng A là HTTPS, chặng B là HTTP loopback; nếu đổi sang khác máy thì rà soát lại mã hóa và xác thực upstream |
| Cho ứng dụng dùng metadata chỉ vì header tồn tại | Chưa xác định bên được phép cung cấp ngữ cảnh; URL và log mất căn cứ tin cậy | Gắn mỗi trường với bên ghi, bên đọc và peer chính xác `127.0.0.1` theo hợp đồng đơn proxy |
| Xem `forwarded_allow_ips` là ACL mạng | Nhầm quyền diễn giải metadata với quyền kết nối; listener có thể vượt phạm vi thiết kế | Đối chiếu cả bind `127.0.0.1:8000` lẫn danh sách peer, không coi một thiết lập thay cho thiết lập kia |
| Dùng một số hop cho mọi header hoặc thêm middleware “cho chắc” | Các thành phần xử lý từng trường khác nhau; một trường có thể được chuẩn hóa hai lần | Lập bảng trách nhiệm từng trường, chọn một nơi chuẩn hóa và kiểm tra cách framework tiêu thụ kết quả |
| Tin cả mạng container thay vì peer đã xác nhận | Dựa vào vị trí triển khai thay vì danh tính đầu kết nối; phạm vi tin cậy rộng hơn thiết kế | Chỉ điền địa chỉ peer chính xác có trong hồ sơ hạ tầng; khi thiếu dữ kiện thì dừng việc thay danh sách |
| Khẳng định Gunicorn đã sửa `REMOTE_ADDR` khi mới cấu hình scheme | Suy diễn tác dụng của `secure_scheme_headers`; log client có thể bị gán sai ý nghĩa | Ghi rõ bản kê ở mục 5 chỉ xử lý scheme; rà soát cơ chế địa chỉ client riêng, không suy từ tên tùy chọn |
| Endpoint đọc thêm các header thô để dự phòng | Nhiều nguồn sự thật gây URL và redirect không nhất quán giữa endpoint | Dùng ngữ cảnh request đã chuẩn hóa qua một nơi; để metadata ngoài hợp đồng không tham gia nghiệp vụ |
| Sửa scheme rồi bỏ qua host, cổng và tiền tố | Tái dựng URL thiếu thành phần; liên kết có thể trỏ tới cổng nội bộ hoặc mất `/portal` | Kiểm tra đủ scheme, authority, `root_path` hoặc `SCRIPT_NAME` và path; fixture gốc phải giữ `8443` |
| Xem mảnh Nginx minh họa là hồ sơ production hoàn tất | Thiếu virtual host mặc định, chứng cứ TLS, giới hạn và quy trình thay đổi; không có căn cứ vận hành hay quay lại | Gắn cấu hình với hồ sơ TLS, giám sát, chủ sở hữu và cặp cấu hình quay lại; phân biệt rà soát tĩnh với xác nhận triển khai |

## Bài thực hành

### Dữ kiện chung

Toàn bộ dữ liệu dưới đây được dựng sẵn, chỉ dùng trên giấy hoặc trình soạn thảo. Không tạo request, không chèn header và không kết nối tới tên miền mẫu.

- Có đúng một Nginx và một Uvicorn như mục 4.
- Peer tin cậy của Uvicorn chỉ là `127.0.0.1`.
- Fixture mô tả một lượt truy cập bình thường từ trình duyệt cục bộ.
- TLS và các chứng thư được giả định hợp lệ trong mô hình học tập.
- Không có tiền tố đường dẫn bị loại bỏ.

Bản ghi quan sát tại các ranh giới:

| Điểm quan sát | Trường | Giá trị bình thường được cung cấp |
|---|---|---|
| Trình duyệt | URL | `https://app.example.test:8443/orders` |
| Nginx nhận kết nối | Địa chỉ kết nối | `127.0.0.1` |
| Nginx nhận kết nối | Scheme | `https` |
| Uvicorn nhận kết nối | Peer socket | `127.0.0.1` |
| Uvicorn nhận kết nối | Transport nội bộ | HTTP |
| Ứng dụng sau chuẩn hóa | Scheme | `https` |
| Ứng dụng sau chuẩn hóa | Client host | `127.0.0.1` |
| Ứng dụng sau chuẩn hóa | Host được cung cấp | `app.example.test:8443` |

Ở fixture local, địa chỉ client và peer có cùng giá trị. Điều đó không làm hai khái niệm trở thành một. Hãy dựa vào nguồn hình thành mỗi giá trị, không chỉ so sánh chuỗi ký tự.

### Đề bài

1. **Lập bản đồ hai chặng.** Dùng bảng fixture chung với Nginx `127.0.0.1:8443` và Uvicorn `127.0.0.1:8000`. Đầu ra: bảng hai dòng nêu điểm nhận, giao thức của từng chặng, nơi kết thúc TLS và nơi tạo kết nối mới. Không cần vẽ lại toàn bộ ứng dụng.
2. **Giữ cổng công khai.** Đầu vào riêng: URL `https://app.example.test:8443/orders`, ngữ cảnh ứng dụng có scheme `https`, authority `app.example.test:8443`, path `/orders`, còn transport backend là HTTP cổng `8000`. Đầu ra: bốn thành phần scheme/host/port/path, URL đầy đủ và hai câu giải thích vì sao giữ `8443` và `https`.
3. **Rà soát giới hạn nhánh WSGI.** Đầu vào riêng: Gunicorn bind `127.0.0.1:8000`, `forwarded_allow_ips = "127.0.0.1"`, `secure_scheme_headers = {"X-FORWARDED-PROTO": "https"}`; không có cấu hình chuẩn hóa địa chỉ nào khác trong hồ sơ. Đầu ra: bảng phân loại ba thiết lập theo tác dụng và kết luận có đủ căn cứ gọi `REMOTE_ADDR` là client ban đầu hay chưa. Nêu dữ kiện còn thiếu, không tự thêm middleware.
4. **Thiết kế cổng rà soát khi đổi hạ tầng.** Đầu vào riêng: đề xuất thêm một load balancer trước Nginx, nhưng chưa có địa chỉ peer, nơi kết thúc TLS mới hoặc hợp đồng metadata; hồ sơ hiện tại vẫn là fixture đơn proxy. Đầu ra: danh sách thông tin cần thu thập trước khi sửa cấu hình và quyết định được/chưa được cập nhật danh sách tin cậy. Không suy đoán địa chỉ, số hop, không tạo request để tìm dữ kiện.

<details>
<summary>Đáp án gợi ý Bài thực hành</summary>

1. **Bản đồ hai chặng:**

   | Chặng | Điểm nhận | Giao thức và ranh giới |
   |---|---|---|
   | A | Nginx `127.0.0.1:8443` | HTTPS; TLS của trình duyệt kết thúc tại Nginx |
   | B | Uvicorn `127.0.0.1:8000` | HTTP; Nginx tạo kết nối mới qua loopback |

   Phải ghi thành hai chặng vì kết nối Uvicorn nhận không phải phiên TLS của trình duyệt kéo dài tới Python.
2. **URL:** Scheme `https`, host `app.example.test`, port `8443`, path `/orders`; kết quả `https://app.example.test:8443/orders`. Cổng `8443` thuộc authority công khai, còn `8000` chỉ là điểm nhận của backend. Scheme `https` mô tả chặng người dùng theo ngữ cảnh đã chuẩn hóa từ proxy được tin, không khẳng định socket nội bộ có TLS.
3. **Phạm vi WSGI:**

   | Thiết lập | Tác dụng trong hồ sơ |
   |---|---|
   | `bind` | Chọn địa chỉ và cổng lắng nghe |
   | `forwarded_allow_ips` | Chọn peer được phép cung cấp metadata cho cơ chế scheme tương ứng; không phải ACL mạng |
   | `secure_scheme_headers` | Quy định dấu hiệu để xác định scheme công khai |

   Chưa đủ căn cứ kết luận `REMOTE_ADDR` là client ban đầu: ba thiết lập không mô tả cơ chế khôi phục địa chỉ client. Cần hồ sơ về thành phần xử lý trường địa chỉ và chính sách tin cậy của nó; địa chỉ trùng nhau trong fixture local không chứng minh có phép chuyển đổi đó.
4. **Cổng rà soát:** Cần sơ đồ chuỗi mới, bên quan sát client, nơi kết thúc TLS, giao thức từng chặng, peer trực tiếp chính xác tại mỗi listener, các đường truy cập backend và trách nhiệm ghi/chuẩn hóa/đọc từng trường. Chưa được sửa danh sách tin cậy khi những dữ kiện đó còn thiếu, vì một số hop chung hoặc tên “load balancer” không xác định được bên nào thực sự cung cấp metadata.

</details>

## Câu hỏi tự kiểm tra

1. `Forwarded` theo RFC 7239 có thể thay nguyên xi cho `X-Forwarded-Proto` và `X-Forwarded-For` trong mọi máy chủ Python không? Vì sao?
2. Vì sao danh sách host hợp lệ ở framework không thay thế danh sách peer được phép cung cấp scheme?
3. Peer và client trong fixture đều là `127.0.0.1`. Có thể gộp hai trường này thành một khái niệm không?
4. Khi yêu cầu mã hóa chặng upstream đã được duyệt, chỉ đổi giao thức của `proxy_pass` có đủ để xác minh máy chủ upstream không?
5. Vì sao số giá trị tin cậy trong Werkzeug `ProxyFix` không xác nhận được địa chỉ peer trực tiếp?
6. HSTS và cookie `Secure` có làm chặng HTTP giữa Nginx và Python được mã hóa không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. **Không.** Chuẩn `Forwarded` có cú pháp và tham số riêng; máy chủ chỉ diễn giải những trường nó hỗ trợ. Phải chọn hợp đồng phù hợp thay vì đổi tên trường rồi giả định tác dụng không đổi.
2. **Chúng kiểm soát hai điều khác nhau.** Host hợp lệ giới hạn tên ứng dụng chấp nhận; peer tin cậy xác định ai được quyền mô tả scheme ngoài proxy. Một tên hợp lệ không chứng minh nguồn metadata có quyền cung cấp nó.
3. **Không.** Peer là đầu kết nối máy chủ trực tiếp quan sát; client là địa chỉ được mô tả theo hợp đồng. Hai giá trị giống nhau chỉ là đặc điểm của mô hình cục bộ, không làm nguồn gốc của chúng giống nhau.
4. **Chưa đủ.** Cần chính sách tên upstream, SNI, CA tin cậy và xác minh chứng thư tương ứng. Đổi giao thức không tự hoàn thành việc xác nhận danh tính phía nhận; đó là một thiết kế TLS riêng cần rà soát.
5. **Vì số đếm không phải danh sách IP.** `ProxyFix` xác định phần giá trị được dùng cho từng header, còn ranh giới truy cập và xác nhận peer phải do lớp khác bảo đảm. Không dùng middleware đó độc lập như một cơ chế lọc peer.
6. **Không.** HSTS tác động cách trình duyệt dùng HTTPS; `Secure` giới hạn việc gửi cookie trên chặng trình duyệt phù hợp. Cả hai không bổ sung TLS cho kết nối upstream vốn là HTTP.

</details>

## Checklist trước khi xuất bản

- [ ] Sơ đồ ghi đủ hai listener, địa chỉ chính xác và giao thức của từng chặng; điểm kết thúc TLS khớp cấu hình.
- [ ] Hồ sơ TLS có tên chứng thư phù hợp `app.example.test`, chuỗi trung gian và nơi giữ khóa riêng theo quyền truy cập đã quy định.
- [ ] Hợp đồng liệt kê bên ghi/bên đọc của từng trường metadata và các trường không sử dụng.
- [ ] Backend fixture chỉ bind `127.0.0.1:8000`; hồ sơ nêu rõ giả định tin cậy tiến trình cùng máy.
- [ ] Danh sách peer tin cậy chỉ gồm `127.0.0.1`, không có phạm vi mạng rộng hoặc địa chỉ tự thêm.
- [ ] Bản kê Uvicorn tường minh `proxy_headers`, `forwarded_allow_ips` và `root_path`; giá trị khớp sơ đồ và mảnh Nginx.
- [ ] URL kỳ vọng giữ `https`, `app.example.test`, cổng `8443` và `/orders`; cổng backend không xuất hiện trong authority công khai.
- [ ] Phần WSGI phân biệt thiết lập scheme với chuẩn hóa địa chỉ client và không áp dụng thêm middleware trùng trách nhiệm.
- [ ] Thay đổi load balancer, tiền tố URL hoặc hồ sơ chứng thư thiếu bằng chứng được đánh dấu cần rà soát, không tự mở rộng phạm vi tin cậy.
- [ ] Hồ sơ phân biệt kết quả đọc fixture với xác nhận triển khai; có chủ sở hữu TLS, log tối thiểu và phương án quay lại trước phát hành thực tế.

## Tổng kết

Điểm cốt lõi không nằm ở việc thêm thật nhiều header. Một cấu hình tốt cho phép trả lời ngắn gọn: **ai quan sát thông tin gốc, ai được quyền chuyển tiếp, Python tin peer chính xác nào và ứng dụng tiêu thụ kết quả ở đâu**. Khi bốn câu trả lời này khớp với sơ đồ kết nối, việc phát hành và bảo trì máy chủ Python sẽ rõ ràng hơn nhiều.

## Tài liệu tham khảo

1. [Nginx — Module ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): Tra cứu `proxy_pass`, `proxy_set_header`, quy tắc kế thừa và các tùy chọn TLS tới upstream.
2. [Nginx — Module ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): Tra cứu chứng thư, thứ tự chuỗi chứng thư, khóa riêng và thiết lập giao thức TLS tại listener.
3. [Uvicorn — Settings](https://uvicorn.dev/settings/): Tra cứu socket binding, `proxy-headers`, `forwarded-allow-ips` và `root-path` để đối chiếu bản kê ASGI.
4. [Gunicorn — Settings](https://gunicorn.org/reference/settings/): Tra cứu `secure_scheme_headers` và `forwarded_allow_ips`, tránh suy diễn cấu hình scheme thành xử lý địa chỉ client.
5. [ASGI — HTTP Connection Scope](https://asgi.readthedocs.io/en/stable/specs/www.html#http-connection-scope): Tra cứu ý nghĩa `scheme`, `client`, `server`, `headers` và `root_path` mà ứng dụng nhận.
6. [IETF — RFC 7239: Forwarded HTTP Extension](https://datatracker.ietf.org/doc/html/rfc7239): Tra cứu cú pháp `Forwarded`, các tham số và giới hạn tin cậy của thông tin chuyển tiếp.
