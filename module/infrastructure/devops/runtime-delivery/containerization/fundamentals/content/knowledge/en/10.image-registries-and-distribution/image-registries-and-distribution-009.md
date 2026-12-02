# Xác thực TLS, proxy và kết nối registry trong mạng nội bộ

> **Chương:** Registry và phân phối image có kiểm soát

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Trong môi trường doanh nghiệp, image thường được lưu tại registry nội bộ để kiểm soát nguồn phát hành, quyền truy cập và luồng phân phối. Kết nối đến registry cần được cấu hình đúng về DNS, mạng, TLS, proxy và xác thực.

TLS bảo vệ kết nối HTTPS và xác minh danh tính máy chủ registry. Proxy giúp node hoặc builder truy cập registry qua cổng mạng được cho phép. Cơ chế đăng nhập registry xác định người dùng hoặc workload nào được pull và push image. Đây là các lớp khác nhau, cần cấu hình và kiểm tra riêng để tránh nhầm lẫn giữa lỗi chứng thư, lỗi đường truyền và lỗi quyền truy cập.

## 1. Kiến trúc kết nối đến registry nội bộ

Một registry nội bộ có thể được triển khai trực tiếp trong mạng doanh nghiệp hoặc đặt phía sau reverse proxy, load balancer hay gateway. Docker Engine, containerd hoặc BuildKit cần truy cập endpoint registry để tải image nền, pull image triển khai và push image mới.

Luồng kết nối điển hình:

```mermaid
flowchart LR
    A["Developer / CI"] --> B["Docker CLI / BuildKit"]
    B --> C["Docker Engine hoặc node runtime"]
    C --> D["DNS và định tuyến nội bộ"]
    D --> E["Proxy nếu được cấu hình"]
    E --> F["TLS endpoint / reverse proxy"]
    F --> G["Private image registry"]
    G --> H["Image manifests và blobs"]
```

Trong một số cấu hình, proxy được bỏ qua cho registry nội bộ và node kết nối trực tiếp. Trong cấu hình khác, proxy thực hiện HTTP CONNECT để chuyển tiếp TLS đến registry. Nếu TLS được kết thúc tại reverse proxy, proxy phải chuyển tiếp yêu cầu đến registry backend theo cấu hình được hỗ trợ.

Các thành phần cần xác định trước khi cấu hình:

- **Registry hostname và port:** ví dụ `registry.corp.example` hoặc `registry.corp.example:5000`.
- **DNS:** hostname phải phân giải đến địa chỉ endpoint đúng từ node chạy runtime hoặc builder.
- **TLS certificate:** chứng thư phải còn hạn, có SAN khớp hostname và có chuỗi tin cậy đến CA mà client tin cậy.
- **Proxy:** xác định endpoint proxy, cách xác thực proxy và các hostname cần đưa vào `NO_PROXY`.
- **Registry authentication:** xác định tài khoản, token, robot account hoặc cơ chế identity được cấp quyền.
- **Network policy:** cho phép kết nối đến proxy hoặc registry qua đúng port, đồng thời cho phép registry backend truy cập storage và dịch vụ xác thực của nó.

Khi Docker Engine chạy trên máy từ xa, các thao tác pull/push được thực hiện qua daemon từ xa. Cấu hình CA và proxy phải có hiệu lực tại môi trường thực sự thực hiện kết nối. Cài chứng thư trên máy laptop điều khiển Docker không tự động làm daemon ở máy chủ tin cậy registry.

## 2. Phân biệt TLS, xác thực registry và xác thực proxy

Ba cơ chế thường cùng xuất hiện nhưng có mục đích khác nhau.

| Cơ chế | Câu hỏi được giải quyết | Ví dụ |
|---|---|---|
| TLS server authentication | Client có đang kết nối đúng máy chủ registry không? | Kiểm tra chứng thư server do CA tin cậy ký và SAN khớp hostname |
| Registry authentication | Người dùng hoặc workload có được phép pull/push không? | Docker login, bearer token, robot account |
| Proxy authentication | Client có được phép sử dụng proxy không? | Proxy yêu cầu tài khoản hoặc thông tin xác thực riêng |

Một kết nối HTTPS có thể xác minh TLS thành công nhưng vẫn bị registry trả về `401 Unauthorized` hoặc `403 Forbidden` vì thiếu thông tin đăng nhập hoặc quyền. Ngược lại, thông tin đăng nhập đúng cũng không khắc phục được lỗi chứng thư không đáng tin cậy.

TLS cung cấp mã hóa, tính toàn vẹn dữ liệu và xác minh danh tính endpoint theo chính sách chứng thư. Khi dùng mutual TLS (mTLS), registry hoặc reverse proxy còn có thể yêu cầu client cung cấp chứng thư để xác minh danh tính máy khách. mTLS không tự thay thế chính sách phân quyền repository; hệ thống vẫn cần xác định client được pull hoặc push những image nào.

Không gửi mật khẩu, token hoặc private key qua kết nối HTTP không mã hóa. Cũng không đưa thông tin xác thực vào URL registry, Dockerfile hoặc log lệnh.

## 3. TLS certificate của registry cần đáp ứng gì?

### 3.1. Chứng thư server và tên máy chủ

Khi client kết nối đến `registry.corp.example`, client kiểm tra chứng thư server có đại diện cho hostname đó hay không. Tên DNS nên được khai báo trong Subject Alternative Name (SAN) của chứng thư. Việc chỉ đặt hostname trong Common Name có thể không đáp ứng quy tắc xác minh hostname của client hiện đại.

Nếu registry được truy cập qua port tùy chỉnh, port không nằm trong SAN; SAN xác minh hostname hoặc IP, còn port là một phần của endpoint kết nối.

Ví dụ endpoint:

```text
https://registry.corp.example
https://registry.corp.example:5000
```

Chứng thư cần được cấp cho đúng hostname. Nếu client kết nối bằng alias DNS khác, alias đó cũng cần có trong SAN hoặc client phải sử dụng hostname đã được chứng thư xác nhận.

### 3.2. Chuỗi chứng thư và CA

Thông thường registry gửi chứng thư server cùng các intermediate certificate cần thiết. Client xây dựng chuỗi từ chứng thư server đến một CA gốc mà trust store của client tin cậy.

Một chuỗi có thể gồm:

```text
Root CA (được client tin cậy)
  └── Intermediate CA
        └── Registry server certificate
```

Nếu reverse proxy chỉ gửi leaf certificate mà thiếu intermediate certificate, một số client có thể không xây dựng được chuỗi tin cậy. Hãy cấu hình endpoint gửi đầy đủ intermediate certificate cần thiết. Client thường chỉ cần tin cậy root CA phù hợp; không nên biến leaf certificate thành CA tin cậy tùy tiện.

Trong môi trường nội bộ, tổ chức có thể dùng private CA để cấp chứng thư cho registry. Khi đó, CA nội bộ phải được phân phối an toàn đến đúng node hoặc builder cần truy cập registry. Không tải một file CA không xác minh nguồn rồi cài vào trust store.

### 3.3. Thời hạn và thời gian hệ thống

Chứng thư có thời điểm bắt đầu và hết hạn. Nếu đồng hồ của node sai, client có thể từ chối chứng thư vì cho rằng nó chưa có hiệu lực hoặc đã hết hạn. Hệ thống máy chủ và node nên đồng bộ thời gian qua NTP hoặc cơ chế quản trị thời gian của tổ chức.

Trước khi thay chứng thư, kiểm tra:

- `notBefore` và `notAfter`.
- SAN có chứa hostname client sử dụng không.
- Issuer và chuỗi intermediate.
- Extended Key Usage phù hợp với server authentication.
- Chứng thư mới đã được triển khai đồng bộ trên các endpoint sau load balancer chưa.

## 4. Kiểm tra TLS từ node Linux

Trước khi cấu hình Docker hoặc containerd, kiểm tra endpoint registry trực tiếp từ node chạy runtime. Các lệnh sau giả định có `curl` và OpenSSL.

### 4.1. Kiểm tra API v2 qua HTTPS

```bash
curl -i https://registry.corp.example/v2/
```

Registry Distribution API v2 thường trả `200 OK` nếu endpoint cho phép truy cập không cần xác thực tại đường dẫn này, hoặc `401 Unauthorized` kèm challenge nếu cần đăng nhập. Cả hai phản hồi đều có thể cho thấy DNS, TCP và TLS đã hoạt động; cần đọc header và nội dung để xác định bước xác thực tiếp theo.

Nếu nhận lỗi xác minh chứng thư, chưa cần kiểm tra thông tin đăng nhập registry. Hãy xử lý trust chain, SAN, thời hạn và hostname trước.

Nếu registry dùng port riêng:

```bash
curl -i https://registry.corp.example:5000/v2/
```

### 4.2. Kiểm tra CA riêng bằng curl

Nếu CA nội bộ chưa nằm trong trust store hệ điều hành, có thể chỉ định CA dùng cho lần kiểm tra:

```bash
curl --cacert /etc/registry-ca/corp-root-ca.crt \
  -i https://registry.corp.example/v2/
```

Nếu lệnh thành công với `--cacert` nhưng thất bại khi không có tùy chọn này, nhiều khả năng trust store mặc định của môi trường chưa có CA cần thiết. Đây là phép thử chẩn đoán; Docker Engine hoặc containerd vẫn cần được cấu hình trust riêng theo runtime đang dùng.

Không dùng `curl -k` hoặc `--insecure` để biến một kết nối không xác minh được thành cấu hình production. Tùy chọn đó bỏ qua việc xác minh chứng thư và che khuất nguyên nhân cần sửa.

### 4.3. Xem chứng thư và SNI bằng OpenSSL

```bash
openssl s_client \
  -connect registry.corp.example:443 \
  -servername registry.corp.example \
  -showcerts \
  -verify_return_error </dev/null
```

`-servername` gửi SNI để reverse proxy hoặc load balancer chọn đúng virtual host và chứng thư. Nếu bỏ SNI, endpoint dùng nhiều hostname có thể trả về chứng thư mặc định không khớp.

Để xem ngày hiệu lực và SAN của một chứng thư đã lưu:

```bash
openssl x509 -in registry.crt -noout -subject -issuer -dates -ext subjectAltName
```

Kết quả cần được đối chiếu với hostname mà Docker hoặc containerd sử dụng.

## 5. Cài CA nội bộ cho Docker Engine trên Linux

Docker Engine cần tin cậy CA cấp chứng thư cho registry. Trên Linux, Docker hỗ trợ thư mục chứng thư theo từng registry:

```text
/etc/docker/certs.d/
└── registry.corp.example/
    └── ca.crt
```

Nếu registry dùng port không mặc định, tên thư mục cần bao gồm hostname và port:

```text
/etc/docker/certs.d/
└── registry.corp.example:5000/
    └── ca.crt
```

Đặt CA certificate phù hợp vào file `ca.crt`. Ví dụ:

```bash
sudo install -d -m 0755 /etc/docker/certs.d/registry.corp.example
sudo install -m 0644 corp-root-ca.crt \
  /etc/docker/certs.d/registry.corp.example/ca.crt
```

Đảm bảo file chứa CA certificate đúng định dạng PEM và đã xác minh fingerprint từ nguồn quản trị đáng tin cậy. Docker Engine cần được khởi động lại nếu thay đổi trust hoặc cấu hình yêu cầu restart trong môi trường đang dùng; thực hiện theo quy trình vận hành của node.

Kiểm tra:

```bash
sudo systemctl restart docker
docker pull registry.corp.example/team/base-image:1.0
```

Tên thư mục phải khớp chính xác endpoint mà Docker sử dụng, bao gồm port nếu có. Với Docker Desktop, daemon chạy trong môi trường backend do Desktop quản lý; không nên giả định đường dẫn Linux trên máy host Windows/macOS được daemon sử dụng trực tiếp. Cấu hình CA theo hướng dẫn và giao diện quản trị của phiên bản Docker Desktop đang triển khai.

### 5.1. Chứng thư client cho mTLS

Nếu registry yêu cầu client certificate, Docker có thể dùng chứng thư và private key đặt trong thư mục chứng thư của registry. Ví dụ cấu trúc:

```text
/etc/docker/certs.d/registry.corp.example/
├── ca.crt
├── client.cert
└── client.key
```

- `ca.crt` là CA dùng để xác minh chứng thư server.
- `client.cert` là chứng thư client.
- `client.key` là private key tương ứng.

Tên file và cách nhận diện phần mở rộng có ý nghĩa: CA certificate dùng `.crt`; client certificate dùng `.cert` và private key dùng `.key`. Bảo vệ private key với quyền truy cập tối thiểu, chỉ cấp cho tài khoản hoặc tiến trình cần dùng. Không commit private key vào source repository, build context hoặc image.

mTLS và registry login có thể được dùng đồng thời. Chứng thư client xác minh danh tính kết nối ở tầng TLS; registry vẫn có thể yêu cầu bearer token hoặc kiểm tra quyền repository ở tầng ứng dụng.

## 6. Cấu hình trust cho containerd

Các node Kubernetes hoặc nền tảng container có thể dùng containerd thay cho Docker Engine. Khi đó, cài CA vào `/etc/docker/certs.d` không tự động cấu hình trust cho containerd.

Containerd hỗ trợ cấu hình registry theo thư mục `certs.d` và file `hosts.toml`. Một cấu trúc ví dụ:

```text
/etc/containerd/certs.d/
└── registry.corp.example:5000/
    ├── hosts.toml
    └── corp-root-ca.crt
```

Ví dụ `hosts.toml`:

```toml
server = "https://registry.corp.example:5000"

[host."https://registry.corp.example:5000"]
  capabilities = ["pull", "resolve", "push"]
  ca = ["/etc/containerd/certs.d/registry.corp.example:5000/corp-root-ca.crt"]
```

`server` xác định registry endpoint chính. Khối `host` mô tả endpoint được sử dụng và các capability mà client cho phép. Chỉ bật `push` ở node hoặc môi trường thực sự cần push. Đường dẫn CA phải tồn tại và đọc được bởi tiến trình containerd.

Cần cấu hình containerd để sử dụng đúng `config_path` trỏ đến thư mục `certs.d`. Vị trí và cú pháp cấu hình plugin có thể khác giữa containerd 1.x, 2.x và bản phân phối Kubernetes; kiểm tra cấu hình của phiên bản đang chạy trước khi thay đổi. Sau khi cập nhật, restart containerd theo quy trình bảo trì node và xác minh pull bằng runtime hoặc công cụ CRI tương ứng.

Ví dụ kiểm tra từ node dùng CRI:

```bash
sudo crictl pull registry.corp.example:5000/team/base-image:1.0
```

Nếu cluster dùng credential riêng, cần cấu hình image pull secret hoặc credential provider theo cơ chế của Kubernetes. CA trust và registry credentials là hai cấu hình riêng.

## 7. Cấu hình proxy cho Docker daemon

Trong mạng doanh nghiệp, Docker daemon có thể phải dùng HTTP proxy để truy cập registry hoặc các dịch vụ bên ngoài. Cấu hình proxy của terminal người dùng không nhất thiết được kế thừa bởi system service `dockerd`.

Trên Linux dùng systemd, có thể tạo drop-in cho Docker service:

```ini
[Service]
Environment="HTTP_PROXY=http://proxy.corp.example:3128"
Environment="HTTPS_PROXY=http://proxy.corp.example:3128"
Environment="NO_PROXY=localhost,127.0.0.1,.corp.example,registry.corp.example"
```

Ví dụ file thường dùng:

```text
/etc/systemd/system/docker.service.d/http-proxy.conf
```

Sau khi lưu cấu hình, nạp lại systemd và restart Docker:

```bash
sudo systemctl daemon-reload
sudo systemctl restart docker
systemctl show --property=Environment docker
```

`HTTPS_PROXY` thường có thể trỏ đến proxy URL dùng giao thức HTTP để thực hiện CONNECT tunnel cho đích HTTPS. Cần dùng đúng endpoint và phương thức mà proxy doanh nghiệp cung cấp. Không giả định mọi proxy đều dùng cùng port hoặc cùng cơ chế xác thực.

Nếu proxy yêu cầu tài khoản, tránh đặt password dạng rõ trong file có quyền đọc rộng. Dùng cơ chế quản lý secret và quyền file theo chính sách của hệ điều hành. Không đưa thông tin xác thực proxy vào Dockerfile hoặc image.

### 7.1. Phân biệt proxy của daemon và proxy của build process

Có ít nhất hai luồng truy cập khác nhau:

- **Daemon/runtime pull hoặc push image:** Docker Engine cần proxy để truy cập registry khi thực hiện pull/push.
- **Lệnh chạy trong build stage:** một tiến trình như `apt`, `npm`, `pip` hoặc `curl` trong `RUN` có thể cần proxy để tải dependency.

Cấu hình proxy của daemon không đảm bảo mọi tiến trình `RUN` trong build container tự có proxy. Ngược lại, truyền proxy cho build step không tự cấu hình đường truy cập registry của daemon.

BuildKit hỗ trợ các predefined build arguments cho proxy trong các trường hợp phù hợp. Cấu hình proxy cho builder phụ thuộc builder local hay remote và môi trường chạy worker. Nếu dùng remote BuildKit, cần kiểm tra proxy và CA ở máy worker thực hiện build.

Không ghi proxy URL có thông tin xác thực vào lệnh `ARG`, `ENV` cố định trong Dockerfile hoặc layer. Dùng cấu hình build secret hoặc cơ chế proxy được quản trị an toàn của builder.

## 8. NO_PROXY và truy cập registry nội bộ

`NO_PROXY` liệt kê các host hoặc domain mà client không đi qua proxy. Nếu registry nội bộ cần truy cập trực tiếp nhưng hostname không nằm trong danh sách này, request có thể bị gửi ra proxy và thất bại do proxy không phân giải được DNS nội bộ hoặc không có route đến địa chỉ private.

Ví dụ:

```ini
NO_PROXY=localhost,127.0.0.1,registry.corp.example,.corp.example
```

Cú pháp hỗ trợ domain suffix, IP, CIDR hoặc port có thể khác giữa thư viện HTTP, runtime và hệ điều hành. Hãy xác nhận cách client cụ thể diễn giải `NO_PROXY`. Đừng dựa vào một chuỗi mẫu mà không kiểm tra request thực tế.

Nếu registry dùng port riêng, xác minh client có cần ghi hostname kèm port trong `NO_PROXY` hay không. Khi registry có nhiều hostname alias, thêm đúng các tên được dùng trong image reference.

Một số vấn đề thường gặp:

- Proxy được đặt ở terminal nhưng không có trong environment của `dockerd`.
- `NO_PROXY` thiếu hostname registry nội bộ.
- `NO_PROXY` có domain suffix không khớp quy tắc của client.
- DNS của node phân giải hostname khác với DNS của máy developer.
- Proxy resolve hostname thay client, dẫn đến proxy không truy cập được vùng mạng nội bộ.
- Registry dùng địa chỉ IP trong image reference nhưng chứng thư chỉ có DNS SAN.

Để xác định đường đi, kiểm tra environment của service, log proxy, DNS và kết quả truy cập trực tiếp từ chính node runtime.

## 9. Reverse proxy và registry trong mạng nội bộ

Registry thường đặt sau Nginx, HAProxy, ingress controller hoặc load balancer để kết thúc TLS, áp dụng policy và chuyển tiếp request. Khi đó cần kiểm tra cả đường client-to-proxy và proxy-to-registry.

Một cấu hình reverse proxy cần bảo đảm:

- Chứng thư TLS của endpoint nội bộ có SAN khớp hostname registry.
- Chuỗi intermediate certificate được gửi đầy đủ.
- Header `Host` và các header chuyển tiếp cần thiết được giữ đúng.
- Header `Authorization` hoặc luồng xác thực được chuyển tiếp theo thiết kế.
- Request body lớn và upload nhiều chunk được hỗ trợ.
- Timeout đủ dài cho việc truyền blob lớn.
- Reverse proxy không sửa hoặc cache sai manifest và nội dung blob.
- Đường dẫn API `/v2/` được chuyển tiếp chính xác đến registry.

Ví dụ cấu hình khái quát cho Nginx:

```nginx
server {
    listen 443 ssl;
    server_name registry.corp.example;

    ssl_certificate     /etc/nginx/tls/registry-fullchain.crt;
    ssl_certificate_key /etc/nginx/tls/registry.key;

    client_max_body_size 0;

    location /v2/ {
        proxy_pass http://registry-backend:5000;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_read_timeout 900s;
        proxy_send_timeout 900s;
        proxy_request_buffering off;
    }
}
```

Đây là cấu hình minh họa, không phải cấu hình production hoàn chỉnh. Cần điều chỉnh TLS policy, xác thực, log, rate limit, timeout và bảo vệ backend theo kiến trúc thực tế. Nếu reverse proxy yêu cầu xác thực riêng, phải bảo đảm cơ chế đó tương thích với Registry API và luồng token challenge.

Khi TLS kết thúc tại reverse proxy, cần xác định kết nối từ proxy đến registry backend có được mã hóa và xác minh hay không. Trong mạng nhạy cảm, có thể dùng TLS nội bộ hoặc mTLS ở cả hai chặng. Không nên mặc định rằng mạng backend an toàn chỉ vì kết nối từ client đến proxy đã dùng HTTPS.

## 10. Đăng nhập và pull/push image qua registry

Sau khi DNS, mạng và TLS hoạt động, người dùng hoặc CI cần xác thực với registry theo cơ chế được cấp.

Đăng nhập:

```bash
docker login registry.corp.example
```

Với port tùy chỉnh:

```bash
docker login registry.corp.example:5000
```

Không truyền mật khẩu bằng tham số dòng lệnh vì có thể lưu trong shell history hoặc lộ qua danh sách tiến trình. Khi nhập tương tác, Docker có thể lưu credential trong credential store hoặc cấu hình client theo môi trường. Với CI, dùng secret store và token có phạm vi quyền tối thiểu.

Gắn tag image local theo địa chỉ registry:

```bash
docker tag web-service:1.0 \
  registry.corp.example/team/web-service:1.0
```

Push:

```bash
docker push registry.corp.example/team/web-service:1.0
```

Pull:

```bash
docker pull registry.corp.example/team/web-service:1.0
```

Image reference gồm hostname registry, namespace hoặc project, repository và tag. Nếu thiếu hostname registry, Docker có thể mặc định dùng registry công cộng. Với image nội bộ, luôn dùng reference đầy đủ để tránh push nhầm hoặc pull nhầm nguồn.

Đăng nhập thành công không đồng nghĩa tài khoản có quyền với mọi repository. Registry có thể phân quyền pull và push riêng theo project, namespace, repository hoặc tag policy. Dùng robot account hoặc token CI chuyên biệt, giới hạn quyền và thời hạn phù hợp.

## 11. Proxy và TLS khi dùng Docker Desktop hoặc builder từ xa

Docker Desktop chạy Docker Engine trong môi trường backend được quản lý. Cấu hình proxy, CA và mạng của backend có thể khác với trust store và proxy của hệ điều hành host. Sử dụng phần cấu hình proxy và chứng thư được Docker Desktop hỗ trợ ở phiên bản đang dùng, sau đó khởi động lại backend nếu cần.

Với remote Docker context:

```bash
docker context show
docker info
```

Context cho biết CLI đang điều khiển daemon nào. Nếu daemon ở máy chủ Linux từ xa, hãy cấu hình CA và proxy trên máy chủ đó. Không chỉ cài CA trên máy client rồi cho rằng pull sẽ sử dụng trust store của client.

Với remote BuildKit, image base và các nguồn build có thể được tải từ worker thay vì máy client. CA, DNS, proxy và route phải có hiệu lực trên worker. Hãy xác định đúng thành phần thực hiện request trước khi sửa cấu hình.

## 12. Quy trình triển khai registry nội bộ có TLS

Một quy trình triển khai có thể thực hiện theo thứ tự sau:

### Bước 1: Xác định endpoint

Ghi lại hostname, port, DNS record, địa chỉ mạng, endpoint `/v2/` và các node cần truy cập. Dùng hostname thống nhất trong image reference và chứng thư.

### Bước 2: Cấp và triển khai chứng thư

Cấp server certificate có SAN đúng, còn hạn và chain đầy đủ. Cài private key vào reverse proxy hoặc registry endpoint với quyền tối thiểu. Phân phối CA root tin cậy đến node Docker Engine, containerd hoặc BuildKit worker cần kết nối.

### Bước 3: Xác minh mạng và TLS

Từ node runtime, kiểm tra DNS, TCP port, `curl https://registry.../v2/` và `openssl s_client` với SNI. Nếu có proxy, thử đúng đường đi dự kiến và kiểm tra `NO_PROXY`.

### Bước 4: Cấu hình runtime trust

Với Docker Engine, đặt CA trong `/etc/docker/certs.d/<registry-host[:port]>/ca.crt`. Với containerd, cấu hình `certs.d` và `hosts.toml` theo phiên bản đang chạy. Restart hoặc reload service theo yêu cầu và xác nhận cấu hình có hiệu lực.

### Bước 5: Cấu hình proxy

Thiết lập `HTTP_PROXY`, `HTTPS_PROXY` và `NO_PROXY` cho daemon hoặc builder thực hiện request. Xác nhận proxy không chặn TLS CONNECT, không thay chứng thư trái phép và cho phép truyền blob lớn.

### Bước 6: Cấu hình identity

Tạo robot account hoặc token dành riêng cho CI/runtime. Cấp quyền pull hoặc push theo nhu cầu. Dùng credential helper hoặc secret store để lưu thông tin xác thực.

### Bước 7: Thử nghiệm pull và push

Đăng nhập, pull một image thử nghiệm, tag và push vào repository được cấp quyền. Sau đó pull lại từ node khác để xác nhận đường phân phối và cache.

### Bước 8: Vận hành chứng thư và secret

Theo dõi ngày hết hạn, lập lịch gia hạn, cập nhật CA và client certificate theo quy trình có kiểm soát. Có kế hoạch thay chứng thư mà không làm gián đoạn toàn bộ node đang chạy.

## 13. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `x509: certificate signed by unknown authority` | Node chưa tin cậy CA hoặc thiếu intermediate | Kiểm tra CA trust store và chain server |
| `certificate is valid for ..., not ...` | Hostname không khớp SAN | Kiểm tra image reference, DNS alias và SAN |
| `certificate has expired` | Chứng thư hết hạn hoặc đồng hồ sai | Kiểm tra `notAfter` và đồng bộ thời gian |
| `no such host` | DNS không phân giải được | Kiểm tra resolver trên node thực hiện pull |
| `connection refused` | Sai port hoặc dịch vụ không listen | Kiểm tra listener, firewall và endpoint |
| `i/o timeout` | Route, firewall, proxy hoặc endpoint không phản hồi | Kiểm tra đường mạng từ node runtime |
| `407 Proxy Authentication Required` | Proxy yêu cầu xác thực | Kiểm tra credential và cấu hình proxy daemon |
| `401 Unauthorized` | Chưa đăng nhập hoặc token không hợp lệ | Kiểm tra login, token và thời hạn |
| `403 Forbidden` | Identity không có quyền repository | Kiểm tra role và policy pull/push |
| Pull hoạt động nhưng push thất bại | Thiếu quyền push hoặc proxy giới hạn upload | Kiểm tra repository permission và giới hạn reverse proxy |
| `http: server gave HTTP response to HTTPS client` | Endpoint hoặc proxy đang trả HTTP cho client mong đợi HTTPS | Kiểm tra scheme, port và cấu hình TLS termination |
| Upload blob lớn bị lỗi | Proxy timeout, body size hoặc buffering | Kiểm tra giới hạn request body và timeout |
| Docker hoạt động nhưng containerd thất bại | CA/proxy được cấu hình cho sai runtime | Kiểm tra `certs.d`, `hosts.toml` và service containerd |

### 13.1. Trình tự chẩn đoán

Khi pull image thất bại, kiểm tra từ lớp thấp đến lớp cao:

1. **Tên endpoint:** hostname và port trong image reference có đúng không?
2. **DNS:** node thực hiện request phân giải hostname thành địa chỉ nào?
3. **TCP:** node có mở được kết nối đến proxy hoặc registry không?
4. **TLS:** chain, SAN, SNI, thời hạn và CA có hợp lệ không?
5. **Proxy:** request có đi qua proxy đúng dự kiến và `NO_PROXY` có phù hợp không?
6. **Registry API:** endpoint `/v2/` trả status và challenge gì?
7. **Authentication:** credential/token có hợp lệ và còn hạn không?
8. **Authorization:** identity có quyền trên repository và thao tác đang thực hiện không?
9. **Transfer:** proxy, load balancer và storage có xử lý blob lớn hoặc upload chunk không?

Không sửa bằng cách tắt xác minh TLS khi chưa biết nguyên nhân. Một lỗi chứng thư cần được xử lý ở CA, hostname hoặc chain; một lỗi `401` cần xử lý ở identity; một lỗi timeout cần điều tra mạng và proxy.

## 14. Các lựa chọn không an toàn cần tránh

Một số cấu hình có thể làm kết nối chạy được trong thử nghiệm nhưng không phù hợp cho môi trường vận hành:

- Đặt registry vào danh sách `insecure-registries` chỉ để bỏ qua lỗi CA.
- Dùng `curl -k`, `--insecure` hoặc `skip_verify = true` trong production.
- Dùng HTTP không mã hóa cho registry qua mạng không tin cậy.
- Dùng chung tài khoản admin cho developer, CI và node runtime.
- Đưa password, token hoặc private key vào Dockerfile, image layer, Git repository hay log.
- Cấp quyền push cho workload chỉ cần pull.
- Dùng một CA root quá rộng hoặc cài CA không xác minh nguồn.
- Không kiểm tra hostname/SAN vì nghĩ rằng kết nối đến IP nội bộ là đủ.
- Để proxy ghi log URL có token hoặc nội dung xác thực nhạy cảm.

Nếu buộc phải kiểm tra một endpoint HTTP hoặc chứng thư chưa tin cậy trong lab cô lập, giới hạn phạm vi, thời gian và quyền truy cập; sau thử nghiệm phải khôi phục cấu hình xác minh TLS. Production nên dùng HTTPS với CA tin cậy và danh tính registry được xác minh.

## 15. Quản lý xoay vòng chứng thư và credential

Chứng thư và credential đều có thời hạn hoặc có thể bị thu hồi. Cần thiết kế quy trình cập nhật để không làm gián đoạn pull/push:

- Theo dõi ngày hết hạn của server certificate, intermediate CA và client certificate.
- Phân phối CA mới đến node trước khi endpoint bắt đầu dùng chứng thư do CA đó cấp.
- Trong giai đoạn chuyển đổi, giữ trust cho CA cũ và mới nếu chính sách cho phép.
- Cập nhật chứng thư server trên mọi endpoint sau load balancer và kiểm tra từng hostname.
- Thay client certificate hoặc token trước khi hết hạn, kiểm tra quyền sau khi đổi.
- Thu hồi credential cũ sau khi xác nhận workload đã dùng credential mới.
- Giới hạn quyền đọc private key và credential file; tránh ghi chúng vào log hoặc bản sao lưu không được bảo vệ.

Không thay CA hoặc server certificate đồng loạt mà chưa xác nhận mọi node, builder và runtime đã nhận trust mới. Một node cũ chưa cập nhật CA có thể tiếp tục pull thất bại dù developer workstation đã hoạt động.

## 16. Checklist xác nhận kết nối registry nội bộ

Trước khi đưa registry vào quy trình build và triển khai, xác nhận:

- [ ] Hostname và port registry thống nhất giữa DNS, chứng thư và image reference.
- [ ] DNS và route hoạt động từ đúng node hoặc builder thực hiện pull/push.
- [ ] Firewall cho phép cổng registry hoặc proxy cần thiết.
- [ ] Server certificate còn hạn, SAN khớp hostname và chain đầy đủ.
- [ ] CA nội bộ đã được cài cho đúng runtime: Docker Engine, containerd hoặc BuildKit.
- [ ] mTLS client certificate được cấu hình nếu registry yêu cầu.
- [ ] Proxy daemon/builder được cấu hình riêng với proxy của terminal.
- [ ] `NO_PROXY` chứa đúng hostname nội bộ khi cần truy cập trực tiếp.
- [ ] Registry API `/v2/` phản hồi qua HTTPS.
- [ ] Login và token được lưu trong secret store hoặc credential helper.
- [ ] Quyền pull/push được giới hạn theo repository và workload.
- [ ] Pull, push và upload blob lớn đã được kiểm tra.
- [ ] Quy trình gia hạn CA, server certificate và credential đã được xác định.

## 17. Kết luận

Kết nối registry trong mạng nội bộ cần phối hợp DNS, định tuyến, TLS, proxy và xác thực ứng dụng. TLS xác minh endpoint và bảo vệ dữ liệu truyền; CA nội bộ phải được cài tại đúng runtime hoặc builder; proxy daemon và `NO_PROXY` phải phản ánh đường mạng thực tế; registry credentials phải có quyền tối thiểu.

Khi điều tra lỗi, hãy kiểm tra endpoint và DNS trước, sau đó TCP, TLS chain/SAN, proxy, Registry API, authentication và authorization. Không bỏ qua xác minh chứng thư để xử lý tạm lỗi kết nối. Một quy trình trust, credential và xoay vòng chứng thư rõ ràng giúp developer, CI và node triển khai pull/push image an toàn, ổn định trong mạng doanh nghiệp.

