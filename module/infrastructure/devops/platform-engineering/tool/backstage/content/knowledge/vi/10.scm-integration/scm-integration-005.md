# Quản lý host riêng, API endpoint và chứng thư của dịch vụ SCM nội bộ trong Backstage

## 1. Mục tiêu và bối cảnh

Nhiều tổ chức vận hành GitHub Enterprise, GitLab Self-Managed hoặc Bitbucket Data Center bên trong mạng doanh nghiệp. Các máy chủ này có thể dùng DNS nội bộ, cổng hoặc context path riêng, API endpoint khác dịch vụ công cộng và chứng thư TLS được ký bởi CA nội bộ. Để Backstage đọc repository, nhập Software Catalog hoặc tạo repository từ Software Template, backend phải phân giải đúng host, gọi đúng endpoint và tin cậy chuỗi chứng thư của máy chủ.

Bài học thuộc chương **Tích hợp SCM** của module `DEVOPS_BACKSTAGE`, hướng dẫn cách khai báo host riêng, API endpoint, thông tin xác thực và CA cho dịch vụ nội bộ. Trọng tâm là luồng kết nối từ Backstage backend tới SCM; các plugin có thể dùng chung cấu hình tích hợp nhưng mỗi plugin vẫn có thể yêu cầu quyền và endpoint riêng.

Sau bài học, bạn có thể:

1. Phân biệt `host`, `baseUrl`, `apiBaseUrl` và `rawBaseUrl`.
2. Cấu hình GitHub Enterprise, GitLab Self-Managed và Bitbucket Server/Data Center.
3. Hiểu vai trò của `integrations` và cấu hình `connections` trong các backend mới.
4. Cấp token/credential theo nguyên tắc quyền tối thiểu và phân biệt credential SCM với thông tin đăng nhập người dùng.
5. Cấu hình Node.js tin cậy CA nội bộ bằng `NODE_EXTRA_CA_CERTS`.
6. Kiểm tra DNS, API endpoint, chứng thư và quyền truy cập để khoanh vùng lỗi kết nối.

## 2. Hiểu các địa chỉ trong một SCM self-hosted

### 2.1. Bốn khái niệm không nên đánh đồng

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `host` | Host của SCM, dùng để nhận diện URL repository và chọn cấu hình tích hợp tương ứng | `git.example.corp` |
| `baseUrl` | URL gốc của dịch vụ web/instance khi integration có hỗ trợ trường này | `https://gitlab.example.corp` |
| `apiBaseUrl` | URL gốc của REST API | `https://gitlab.example.corp/api/v4` |
| `rawBaseUrl` | Endpoint dùng để tải nội dung file thô từ repository, áp dụng với GitHub integration | `https://ghe.example.corp/raw` |

`host` thường chỉ chứa hostname; không ghi `https://` hoặc path vào trường này. Với các backend connection dùng chiến lược tra cứu theo host, Backstage phân tích URL mà plugin cung cấp rồi so khớp host chính xác. Nếu repository URL trỏ tới host khác, connection có thể không được chọn dù API endpoint đúng.

Các URL `baseUrl`, `apiBaseUrl` và `rawBaseUrl` cần có scheme `https://` trong môi trường production. `apiBaseUrl` phải trỏ tới API của đúng sản phẩm và phiên bản; không tự suy ra rằng mọi SCM đều dùng `/api/v3` hoặc `/api/v4`.

### 2.2. Ví dụ về các endpoint

| Dịch vụ | URL web/repository | API endpoint phổ biến |
| --- | --- | --- |
| GitHub Enterprise Server | `https://ghe.example.corp/acme/payment-api` | `https://ghe.example.corp/api/v3` |
| GitLab Self-Managed | `https://gitlab.example.corp/platform/payment-api` | `https://gitlab.example.corp/api/v4` |
| Bitbucket Server/Data Center | `https://bitbucket.example.corp/projects/PLAT/repos/payment-api` | `https://bitbucket.example.corp/rest/api/1.0` |

Các đường dẫn trên là ví dụ phổ biến. Nếu reverse proxy đặt ứng dụng dưới context path, chẳng hạn `/bitbucket`, hãy dùng URL thực tế mà người dùng và backend truy cập được, ví dụ `https://bitbucket.example.corp/bitbucket/rest/api/1.0`. Không thêm context path vào `host`.

### 2.3. Đảm bảo backend nhìn thấy đúng host

Backstage backend cần phân giải DNS và truy cập mạng tới SCM. Kiểm tra các điểm sau:

- DNS của container/VM Backstage phân giải đúng hostname nội bộ.
- Firewall và proxy cho phép backend đi tới cổng HTTPS của SCM.
- URL trong `catalog-info.yaml`, `RepoUrlPicker`, cấu hình integration và `host` dùng cùng hostname chuẩn.
- Nếu có load balancer hoặc reverse proxy, nó chuyển tiếp đúng API path, header và TLS.
- Không trộn hostname nội bộ với alias public nếu hai tên đó được xem là hai host khác nhau trong cấu hình.

Một máy lập trình viên truy cập được Git server không chứng minh rằng container production của Backstage cũng truy cập được. Hãy kiểm tra từ đúng môi trường chạy backend.

## 3. Cấu hình SCM trong app-config.yaml

### 3.1. GitHub Enterprise

GitHub integration hỗ trợ `github.com` và GitHub Enterprise. Với host Enterprise, khai báo rõ API v3 và raw content endpoint:

```yaml
integrations:
  github:
    - host: ghe.example.corp
      apiBaseUrl: https://ghe.example.corp/api/v3
      rawBaseUrl: https://ghe.example.corp/raw
      token: ${GHE_TOKEN}
```

- `host` khớp hostname trong URL repository, ví dụ `https://ghe.example.corp/acme/payment-api`.
- `apiBaseUrl` trỏ tới REST API v3 của GitHub Enterprise.
- `rawBaseUrl` trỏ tới endpoint phục vụ nội dung file thô.
- `token` là credential backend dùng khi gọi SCM; giá trị được lấy từ biến môi trường.

Với GitHub Enterprise, API thường ở `https://<host>/api/v3` hoặc `https://api.<host>` tùy cách triển khai. Hãy xác nhận URL API thực tế của instance. `apiBaseUrl` và `rawBaseUrl` không có dấu `/` ở cuối trong cấu hình ví dụ của tài liệu Backstage.

Nếu dùng GitHub App, cấu hình danh sách `apps` thay cho token tĩnh khi integration và plugin hỗ trợ. Private key, client secret và các thông tin App phải được cấp từ secret manager hoặc biến môi trường; không commit file credential vào Git.

### 3.2. GitLab Self-Managed

GitLab integration cho phép khai báo host riêng, URL web của instance và API v4:

```yaml
integrations:
  gitlab:
    - host: gitlab.example.corp
      baseUrl: https://gitlab.example.corp
      apiBaseUrl: https://gitlab.example.corp/api/v4
      token: ${GITLAB_TOKEN}
```

`baseUrl` là URL gốc của GitLab instance; `apiBaseUrl` là REST API. Nếu GitLab được publish dưới context path, hãy xác minh cấu hình external URL và endpoint API thực tế trước khi khai báo.

Tài liệu integration GitLab hiện hành nêu các scope token cần thiết tùy thao tác; với quy trình có đọc repository và ghi repository, token có thể cần `api`, `read_repository` và `write_repository`. Chỉ cấp scope mà các tính năng Backstage thực sự dùng. Nếu chỉ nhập metadata từ repository, hãy kiểm tra xem token read-only có đáp ứng được nhu cầu hay không.

### 3.3. Bitbucket Server hoặc Data Center

Bitbucket Server/Data Center dùng khóa `bitbucketServer` trong `integrations`:

```yaml
integrations:
  bitbucketServer:
    - host: bitbucket.example.corp
      apiBaseUrl: https://bitbucket.example.corp/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
```

Nếu instance dùng context path `/bitbucket`, endpoint có thể là:

```yaml
apiBaseUrl: https://bitbucket.example.corp/bitbucket/rest/api/1.0
```

Bitbucket Server integration cũng hỗ trợ Basic Auth qua `username` và `password` ở những cấu hình tương ứng. Ưu tiên token hoặc cơ chế xác thực được tổ chức quản lý tập trung. Không dùng cấu hình Bitbucket Cloud cho Bitbucket Server/Data Center vì đây là các loại dịch vụ và endpoint khác nhau.

### 3.4. Khai báo nhiều SCM host

Có thể khai báo nhiều máy chủ cùng loại trong một danh sách. Ví dụ:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
    - host: ghe.example.corp
      apiBaseUrl: https://ghe.example.corp/api/v3
      rawBaseUrl: https://ghe.example.corp/raw
      token: ${GHE_TOKEN}

  gitlab:
    - host: gitlab.com
      token: ${GITLAB_CLOUD_TOKEN}
    - host: gitlab.example.corp
      baseUrl: https://gitlab.example.corp
      apiBaseUrl: https://gitlab.example.corp/api/v4
      token: ${GITLAB_INTERNAL_TOKEN}
```

Khi có nhiều host, URL repository là căn cứ để integration chọn cấu hình. Không khai báo hai entry trùng host cho cùng một loại integration nếu không có cơ chế phân biệt được hỗ trợ; điều này có thể gây mơ hồ khi chọn credential.

## 4. integrations và connections: dùng đúng cơ chế

### 4.1. `integrations`

`integrations` là cấu hình SCM phổ biến ở root của `app-config.yaml`. Các thư viện tích hợp và tính năng như Catalog location processing, Catalog Import hoặc Scaffolder có thể sử dụng thông tin host và credential tại đây.

Ví dụ GitHub Enterprise:

```yaml
integrations:
  github:
    - host: ghe.example.corp
      apiBaseUrl: https://ghe.example.corp/api/v3
      rawBaseUrl: https://ghe.example.corp/raw
      token: ${GHE_TOKEN}
```

### 4.2. `connections` trong backend system mới

Backstage có Connections service để backend plugin/module lấy endpoint và credential theo loại dịch vụ, host và phạm vi plugin. Ví dụ:

```yaml
connections:
  - type: github
    title: Company GitHub Enterprise
    host: ghe.example.corp
    apiBaseUrl: https://ghe.example.corp/api/v3
    rawBaseUrl: https://ghe.example.corp/raw
    auth:
      - method: token
        token: ${GHE_TOKEN}
```

Với connection kiểu host lookup, `host` phải khớp host được phân tích từ URL repository; không đưa scheme hoặc path vào đó. Có thể khai báo nhiều connection cùng loại nếu mỗi entry có host khác nhau. Connections service hiện được tài liệu Backstage đánh dấu là **experimental**, vì vậy cấu trúc có thể thay đổi theo phiên bản.

`integrations` và `connections` phục vụ các API/consumer khác nhau. Không mặc định rằng khai báo một bên sẽ tự cấu hình bên còn lại. Hãy kiểm tra plugin đang dùng API tích hợp SCM truyền thống hay Connections service trước khi chọn cấu hình. Tránh sao chép cả hai block theo thói quen nếu plugin không yêu cầu, vì điều đó làm tăng số credential và nguồn cấu hình phải quản lý.

### 4.3. Phạm vi credential theo plugin

Connections service hỗ trợ nhiều authentication entry và có thể giới hạn entry cho plugin cụ thể. Điều này hữu ích khi Catalog chỉ cần quyền đọc còn Scaffolder cần quyền tạo repository:

```yaml
connections:
  - type: github
    host: ghe.example.corp
    auth:
      - method: token
        title: Catalog read token
        token: ${GHE_CATALOG_TOKEN}
        match:
          plugins:
            - catalog
      - method: token
        title: Scaffolder publish token
        token: ${GHE_SCAFFOLDER_TOKEN}
        match:
          plugins:
            - scaffolder
```

Đây là ví dụ cho Connections service; khả năng scoping phụ thuộc plugin consumer và phiên bản Backstage. Nếu plugin không hỗ trợ Connections hoặc plugin scoping, hãy cấu hình credential theo cơ chế tích hợp mà plugin đó yêu cầu.

## 5. Phân biệt SCM credential và đăng nhập người dùng

Thông tin trong `integrations` hoặc `connections` thường là credential để **backend Backstage** đọc repository, truy vấn API hoặc publish mã nguồn. Cấu hình OAuth/SAML/identity provider trong `auth.providers` dùng cho **người dùng đăng nhập vào portal**. Hai mục đích khác nhau:

| Cấu hình | Dùng cho | Ví dụ |
| --- | --- | --- |
| `integrations.github` | Backend truy cập GitHub/GitHub Enterprise | PAT hoặc GitHub App |
| `integrations.gitlab` | Backend truy cập GitLab | Access token |
| `integrations.bitbucketServer` | Backend truy cập Bitbucket Server | Personal access token hoặc Basic Auth |
| `auth.providers.github` | Người dùng đăng nhập Backstage bằng GitHub OAuth | Client ID, client secret, callback |
| `auth.providers.gitlab` | Người dùng đăng nhập Backstage bằng GitLab OAuth | Client ID, client secret, callback URL |

Một token có thể đọc được repository không có nghĩa nó là OAuth client dùng cho đăng nhập. Ngược lại, OAuth client đăng nhập người dùng không tự động cấp quyền cho Catalog đọc tất cả repository. Hãy thiết lập riêng theo từng use case.

## 6. Chọn quyền truy cập và lưu credential

### 6.1. Quyền tối thiểu theo tác vụ

Trước khi tạo token, liệt kê tính năng cần dùng:

| Tác vụ Backstage | Quyền cần kiểm tra |
| --- | --- |
| Đọc `catalog-info.yaml` từ repository riêng tư | Quyền đọc repository tương ứng |
| Đồng bộ User/Group từ tổ chức | Quyền đọc organization/group và hồ sơ người dùng |
| Catalog Import hoặc tạo pull request | Quyền đọc repository và quyền ghi cần thiết cho import workflow |
| Scaffolder tạo repository | Quyền tạo repository, ghi mã nguồn và quyền workflow nếu template tạo CI workflow |
| Gửi webhook hoặc xử lý sự kiện | Quyền cấu hình webhook và xác minh secret phù hợp |

Scope và permission chính xác phụ thuộc SCM, loại token, GitHub App installation, GitLab role và cấu hình tổ chức. Không cấp quyền admin toàn tổ chức chỉ để làm cho một bước import hoặc publish chạy được.

### 6.2. Lưu secret ngoài source control

Trong `app-config.yaml`, chỉ tham chiếu tên biến:

```yaml
integrations:
  github:
    - host: ghe.example.corp
      apiBaseUrl: https://ghe.example.corp/api/v3
      rawBaseUrl: https://ghe.example.corp/raw
      token: ${GHE_TOKEN}
```

Khi chạy backend, cấp `GHE_TOKEN` từ secret manager hoặc môi trường runtime. Không ghi token thật vào `app-config.yaml`, `catalog-info.yaml`, Software Template, TechDocs, log hoặc thông tin trả về frontend.

Với máy phát triển cá nhân, có thể dùng `app-config.local.yaml` nếu file được ignore trong Git và quyền truy cập máy được bảo vệ. Với staging/production, ưu tiên secret manager, workload identity hoặc cơ chế cấp credential do nền tảng triển khai quản lý.

### 6.3. Xoay vòng token

Khi thay token:

1. Cấp token mới với scope tối thiểu.
2. Cập nhật secret trong secret manager hoặc môi trường runtime.
3. Restart/redeploy backend nếu cấu hình được đọc lúc khởi động.
4. Kiểm tra thao tác đọc repository và publish theo đúng quyền mới.
5. Thu hồi token cũ sau khi xác nhận luồng mới hoạt động.

Không xóa token cũ trước khi xác minh các tiến trình hoặc worker còn dùng nó đã chuyển sang credential mới.

## 7. Quản lý chứng thư TLS của dịch vụ nội bộ

### 7.1. Vì sao cần CA nội bộ?

SCM nội bộ thường dùng chứng thư do CA riêng của doanh nghiệp ký. Trình duyệt trên laptop có thể đã tin cậy CA này, trong khi Node.js chạy trong container Backstage chưa có CA tương ứng. Khi đó request HTTPS từ backend có thể thất bại với lỗi xác minh certificate dù URL và token đều đúng.

Trust store của trình duyệt và trust store của tiến trình Node là hai môi trường riêng. Cài CA trên laptop không tự động cài CA vào container backend; ngược lại, `NODE_EXTRA_CA_CERTS` của backend cũng không cài CA vào trình duyệt của người dùng. Nếu người dùng mở SCM trực tiếp hoặc luồng OAuth chuyển hướng tới SCM, trình duyệt của họ vẫn phải tin cậy certificate của host đó.

Backstage chạy trên Node.js. Cách phổ biến để bổ sung CA tin cậy cho tiến trình Node là biến môi trường `NODE_EXTRA_CA_CERTS` trỏ tới một file PEM chứa một hoặc nhiều chứng thư CA:

```text
-----BEGIN CERTIFICATE-----
... corporate root CA ...
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
... corporate intermediate CA ...
-----END CERTIFICATE-----
```

Nên dùng CA nội bộ được tổ chức quản lý và cấp chứng thư server đúng hostname. Tránh dựa vào chứng thư self-signed leaf được tạo thủ công cho production.

### 7.2. Cấu hình NODE_EXTRA_CA_CERTS

Linux:

```bash
export NODE_EXTRA_CA_CERTS=/run/secrets/company-ca-bundle.pem
yarn start
```

macOS:

```bash
export NODE_EXTRA_CA_CERTS=/etc/company/certs/company-ca-bundle.pem
yarn start
```

PowerShell:

```powershell
$env:NODE_EXTRA_CA_CERTS = 'C:\company\certs\company-ca-bundle.pem'
yarn start
```

Trong container hoặc Kubernetes, mount CA bundle ở chế độ chỉ đọc và đặt `NODE_EXTRA_CA_CERTS` trong môi trường của container backend. Đường dẫn phải tồn tại bên trong container, không phải chỉ trên máy host.

Node.js đọc `NODE_EXTRA_CA_CERTS` **khi tiến trình khởi chạy lần đầu**. Nếu đổi biến hoặc cập nhật file CA, hãy khởi động lại tiến trình Backstage. File cần chứa PEM hợp lệ; Node có thể phát warning nếu file không tồn tại hoặc định dạng không đọc được.

`NODE_EXTRA_CA_CERTS` mở rộng danh sách CA mặc định của Node. Nếu một HTTP/TLS client cấu hình riêng tùy chọn `ca`, danh sách CA mặc định và extra certificates có thể không được dùng cho kết nối đó; khi plugin tự tạo HTTPS agent, cần kiểm tra cấu hình TLS riêng của plugin.

### 7.3. Kiểm tra chứng thư máy chủ

Một certificate server hợp lệ cần:

- Còn thời hạn hiệu lực.
- Có Subject Alternative Name (SAN) khớp hostname mà Backstage gọi.
- Được ký bởi CA mà Node tin cậy.
- Máy chủ gửi đủ intermediate certificate để client dựng được chuỗi tin cậy.
- Dùng thuật toán và phiên bản TLS được runtime hỗ trợ.

Có thể kiểm tra từ máy có OpenSSL:

```bash
openssl s_client \
  -connect ghe.example.corp:443 \
  -servername ghe.example.corp \
  -CAfile /run/secrets/company-ca-bundle.pem \
  -verify_return_error
```

`-servername` gửi SNI đúng hostname; `-CAfile` chỉ rõ CA bundle dùng để kiểm tra. Nếu lệnh không xác minh được chuỗi, cần kiểm tra CA, intermediate certificate, SAN và cấu hình reverse proxy trước khi điều tra token.

### 7.4. Kiểm tra bằng chính Node.js

`curl` và trình duyệt có thể dùng trust store khác với Node.js. Để kiểm tra gần với runtime Backstage, chạy một request bằng Node sau khi cấp CA:

```bash
NODE_EXTRA_CA_CERTS=/run/secrets/company-ca-bundle.pem \
node -e "fetch('https://ghe.example.corp/api/v3').then(r => console.log(r.status)).catch(e => { console.error(e); process.exitCode = 1; })"
```

HTTP `401` hoặc `403` vẫn có thể chứng minh DNS/TLS/API đã tới được máy chủ nhưng credential hoặc quyền chưa hợp lệ. `200` cho thấy endpoint trả lời thành công với request đó; nó không thay thế kiểm tra đầy đủ quyền của Catalog hoặc Scaffolder.

### 7.5. Không tắt xác minh TLS để sửa lỗi

Không dùng `NODE_TLS_REJECT_UNAUTHORIZED=0` trong production. Biến này tắt xác minh chứng thư cho request TLS của tiến trình Node, khiến backend dễ bị giả mạo máy chủ hoặc tấn công trung gian. Hãy cài CA đúng, sửa chain hoặc hostname certificate và giữ xác minh TLS bật.

### 7.6. Phân biệt CA trust và mutual TLS

`NODE_EXTRA_CA_CERTS` giúp Node **tin cậy chứng thư của server**. Nó không tự gửi client certificate/private key để xác thực hai chiều (mTLS).

Nếu SCM nội bộ yêu cầu mTLS, plugin hoặc HTTP client phải hỗ trợ cấu hình client certificate và private key/HTTPS agent riêng. Cần kiểm tra schema và API của plugin đang sử dụng; không tự thêm `clientCert`, `clientKey` hoặc `tls.ca` vào `integrations` nếu schema của integration không định nghĩa các trường đó. Private key client phải được mount/cấp từ secret manager và bảo vệ quyền đọc.

## 8. Quy trình kiểm tra kết nối end-to-end

Khi một SCM host không hoạt động, kiểm tra theo thứ tự để tách lỗi mạng, endpoint, TLS và authentication:

1. **Host:** xác nhận URL repository dùng đúng hostname đã khai báo trong `host`.
2. **DNS:** chạy `nslookup ghe.example.corp` hoặc `Resolve-DnsName ghe.example.corp` từ môi trường backend.
3. **Network:** xác nhận backend truy cập được cổng HTTPS của SCM; kiểm tra firewall, proxy và route.
4. **Certificate:** kiểm tra SAN, thời hạn, chain và CA bundle.
5. **Node trust:** khởi chạy lệnh kiểm tra Node với `NODE_EXTRA_CA_CERTS` được đặt trước process.
6. **API endpoint:** gọi đúng `apiBaseUrl` hoặc `rawBaseUrl`, kiểm tra redirect và context path.
7. **Authentication:** xác nhận token tồn tại, chưa hết hạn và có scope phù hợp.
8. **Plugin consumer:** kiểm tra Catalog, Scaffolder hoặc plugin nào đang dùng integration/connection và credential entry nào được chọn.
9. **Restart:** restart backend sau khi thay cấu hình hoặc biến môi trường.

Ví dụ kiểm tra nhanh:

```bash
curl -I https://ghe.example.corp/api/v3
curl -I https://gitlab.example.corp/api/v4
curl -I https://bitbucket.example.corp/rest/api/1.0
```

Lệnh `curl -I` kiểm tra phản hồi HTTP nhưng có thể trả `401`, `403`, `405` hoặc redirect tùy API. Hãy dùng nó để kiểm tra reachability và TLS, sau đó kiểm tra quyền bằng một request phù hợp với token. Nếu `curl` thành công nhưng Node thất bại, hãy so sánh trust store của hai runtime và xác nhận CA được cấp cho đúng tiến trình Backstage.

## 9. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Host không được nhận diện | `host` không khớp URL repository hoặc có thêm scheme/path | Khai báo đúng hostname và kiểm tra URL nguồn |
| API trả `404` | Sai `apiBaseUrl`, API version hoặc context path | Kiểm tra endpoint REST thực tế của SCM |
| GitHub Enterprise tải được repository nhưng không đọc raw file | `rawBaseUrl` thiếu hoặc trỏ sai | Khai báo raw endpoint tương ứng với instance |
| GitLab API trả `401` | Token thiếu, hết hạn hoặc sai host | Kiểm tra `GITLAB_TOKEN` và credential |
| GitLab API trả `403` | Token không đủ scope/role hoặc policy tổ chức chặn | Cấp quyền tối thiểu phù hợp tác vụ |
| Bitbucket API trả `404` ở `/rest/api/1.0` | Instance đặt dưới context path hoặc dùng URL khác | Kiểm tra base URL và reverse proxy |
| `UNABLE_TO_VERIFY_LEAF_SIGNATURE` | Thiếu intermediate CA hoặc chain server không đầy đủ | Cấu hình server gửi đủ chain và cấp CA đúng |
| `SELF_SIGNED_CERT_IN_CHAIN` | CA nội bộ chưa được Node tin cậy | Cấp CA bundle qua `NODE_EXTRA_CA_CERTS` |
| `ERR_TLS_CERT_ALTNAME_INVALID` | SAN của certificate không khớp hostname gọi tới | Dùng hostname chuẩn hoặc cấp lại certificate có SAN phù hợp |
| Certificate expired | Chứng thư server hoặc intermediate hết hạn | Gia hạn và triển khai lại certificate chain |
| OpenSSL thành công nhưng Node thất bại | Node chưa nhận CA, biến được đặt sau khi process chạy hoặc client có CA riêng | Đặt biến trước khi start, restart backend và kiểm tra TLS agent |
| `curl` thành công nhưng plugin lỗi | `curl` và Node dùng trust store khác nhau, hoặc plugin gọi endpoint khác | Kiểm tra bằng Node và xác nhận endpoint thực tế |
| Catalog đọc được nhưng Scaffolder publish lỗi | Credential chỉ có quyền đọc hoặc action dùng host chưa cấu hình | Cấp credential publish riêng và kiểm tra host picker |

## 10. Ví dụ triển khai cho DEVOPS_BACKSTAGE

Giả sử tổ chức có GitHub Enterprise tại `ghe.example.corp`, GitLab tại `gitlab.example.corp` và Bitbucket Data Center tại `bitbucket.example.corp`. Các máy chủ đều dùng certificate do CA doanh nghiệp ký.

**Cấu hình dùng chung** trong `app-config.yaml`:

```yaml
integrations:
  github:
    - host: ghe.example.corp
      apiBaseUrl: https://ghe.example.corp/api/v3
      rawBaseUrl: https://ghe.example.corp/raw
      token: ${GHE_TOKEN}
  gitlab:
    - host: gitlab.example.corp
      baseUrl: https://gitlab.example.corp
      apiBaseUrl: https://gitlab.example.corp/api/v4
      token: ${GITLAB_TOKEN}
  bitbucketServer:
    - host: bitbucket.example.corp
      apiBaseUrl: https://bitbucket.example.corp/rest/api/1.0
      token: ${BITBUCKET_SERVER_TOKEN}
```

**Môi trường chạy backend** cấp các biến token từ secret manager và mount CA bundle tại `/run/secrets/company-ca-bundle.pem`, sau đó đặt `NODE_EXTRA_CA_CERTS` trước khi khởi động tiến trình. Không lưu token hoặc private key trong repository.

Trong Software Template, `RepoUrlPicker` cần cho phép các host mà tổ chức hỗ trợ, ví dụ:

```yaml
ui:field: RepoUrlPicker
ui:options:
  allowedHosts:
    - ghe.example.corp
    - gitlab.example.corp
    - bitbucket.example.corp
```

Danh sách host được phép trên giao diện chỉ kiểm soát lựa chọn đầu vào của form. Nó không tự cấu hình backend integration, cấp credential, mở firewall hoặc làm cho certificate được tin cậy. Cần cấu hình cả backend lẫn template.

Khi triển khai, nhóm platform nên kiểm tra riêng các luồng: Catalog đọc `catalog-info.yaml`, Catalog Import đăng ký entity, Scaffolder tạo repository và thao tác Git cần thiết. Một luồng đọc thành công không chứng minh token đã có quyền ghi.

## 11. Bài tập thực hành

Một doanh nghiệp triển khai GitLab Self-Managed tại `gitlab.intra.example`, đặt dưới context path `/git`, và cấp certificate từ CA nội bộ. Backstage chạy trong Kubernetes.

1. Xác định `host`, `baseUrl` và `apiBaseUrl` phù hợp cho GitLab.
2. Viết cấu hình `integrations.gitlab` sử dụng token lấy từ secret manager.
3. Mô tả cách mount CA bundle vào backend Pod và đặt `NODE_EXTRA_CA_CERTS`.
4. Nêu vì sao đổi biến `NODE_EXTRA_CA_CERTS` trong một tiến trình đang chạy không làm Node nạp lại CA.
5. Đề xuất các bước kiểm tra nếu `curl` thành công nhưng request từ Backstage vẫn báo lỗi TLS.
6. Phân biệt token dùng để Catalog đọc repository với OAuth client dùng để người dùng đăng nhập portal.
7. Giải thích vì sao `allowedHosts` trong `RepoUrlPicker` không thay thế cấu hình integration ở backend.

**Tiêu chí hoàn thành:** cấu hình host và endpoint đúng, token được cấp ngoài source control, Node tin cậy CA nội bộ mà vẫn bật xác minh TLS, và người học có thể phân loại lỗi theo DNS, network, endpoint, certificate hoặc authentication.

## Tài liệu tham khảo chính thức

- [Backstage – Integrations overview](https://backstage.io/docs/integrations/)
- [Backstage – GitHub Locations / GitHub Enterprise](https://backstage.io/docs/integrations/github/locations/)
- [Backstage – GitLab Locations / Self-Managed GitLab](https://backstage.io/docs/integrations/gitlab/locations/)
- [Backstage – Bitbucket Server Locations](https://backstage.io/docs/integrations/bitbucketServer/locations/)
- [Backstage – Configure and manage Connections](https://backstage.io/docs/backend-system/core-services/connections/configuring-connections/)
- [Backstage – GitHub Connections](https://backstage.io/docs/backend-system/core-services/connections/types/github/)
- [Backstage – GitLab Connections](https://backstage.io/docs/backend-system/core-services/connections/types/gitlab/)
- [Node.js – NODE_EXTRA_CA_CERTS](https://nodejs.org/api/cli.html#node_extra_ca_certsfile)
- [Node.js – TLS/SSL](https://nodejs.org/api/tls.html)
