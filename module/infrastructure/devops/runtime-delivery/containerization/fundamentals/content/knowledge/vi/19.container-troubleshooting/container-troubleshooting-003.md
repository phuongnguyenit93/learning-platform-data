# Image không kéo được do sai tên, thiếu quyền hoặc lỗi xác thực registry

Trong chương **Chẩn đoán các lỗi container thường gặp**, bài học này hướng dẫn xử lý tình huống Docker hoặc Podman không thể tải image từ registry. Lỗi thường xuất phát từ tham chiếu image sai, tag hoặc digest không tồn tại, repository private, thông tin đăng nhập hết hạn, tài khoản thiếu quyền pull, giới hạn request hoặc sự cố mạng/TLS. Muốn xử lý nhanh, người vận hành cần đọc đúng thông báo lỗi, xác định registry thực tế, tài khoản đang dùng và host thực hiện kết nối.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Pull image là bước đầu của vòng đời triển khai. Nếu không xác định đúng nguồn image và quyền truy cập registry, pipeline build hoặc máy chủ runtime không thể tạo container từ image mong muốn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân tích cấu trúc tham chiếu image gồm registry, namespace, repository, tag và digest.
- Nhận diện registry mặc định khi tên image không ghi hostname.
- Phân biệt lỗi sai tên, sai tag, manifest không tồn tại và lỗi xác thực.
- Hiểu khác biệt giữa authentication và authorization.
- Đăng nhập registry bằng Docker CLI hoặc Podman CLI theo cách bảo vệ credential.
- Xử lý quyền pull repository public/private và token hết hạn.
- Nhận diện rate limit, quota và giới hạn số lần truy cập registry.
- Kiểm tra Docker context, daemon host, proxy, DNS, TLS và certificate.
- Xử lý lỗi manifest/platform khi image không hỗ trợ kiến trúc đang chạy.
- Xác minh image sau khi pull bằng inspect, digest và metadata.
- Thiết kế quy trình xác thực registry an toàn cho máy phát triển và CI/CD.

## 1. Luồng pull image

Khi chạy lệnh pull, client cần phân giải tên image, lấy thông tin xác thực nếu registry yêu cầu và yêu cầu tải manifest cùng các layer. Với Docker Engine, Docker CLI giao tiếp với daemon; daemon thực hiện việc tải nội dung từ registry. Vì vậy, cần kiểm tra cả thông tin ở client lẫn môi trường mạng của host chạy daemon.

~~~mermaid
flowchart TD
    A["docker pull / podman pull"] --> B["Phân tích image reference"]
    B --> C["Xác định registry và repository"]
    C --> D["Kiểm tra credential"]
    D --> E["Gửi request tới registry"]
    E --> F{"Registry phản hồi"}
    F -->|200 / manifest hợp lệ| G["Tải config và các layer"]
    G --> H["Kiểm tra digest và lưu image"]
    F -->|401| I["Thiếu hoặc sai xác thực"]
    F -->|403 / denied| J["Đã nhận diện nhưng thiếu quyền"]
    F -->|404 / not found| K["Sai repository, tag hoặc manifest"]
    F -->|429| L["Rate limit / quota"]
    F -->|DNS / TLS / timeout| M["Kiểm tra mạng và trust"]
~~~

Các bước tổng quát:

1. CLI nhận tên image từ lệnh hoặc từ trường image trong cấu hình.
2. Client xác định registry theo image reference.
3. Client kiểm tra credential đã lưu cho registry.
4. Registry trả challenge hoặc yêu cầu xác thực nếu cần.
5. Client/daemon gửi request lấy manifest.
6. Registry trả manifest và thông tin các layer.
7. Engine tải các blob cần thiết, kiểm tra nội dung và lưu image.
8. CLI báo hoàn tất hoặc hiển thị lỗi ở bước thất bại.

Một lỗi pull không nhất thiết do Dockerfile hoặc ứng dụng. Hãy phân loại lỗi theo bước xảy ra trước khi thay đổi cấu hình.

## 2. Đọc đúng image reference

Một image reference đầy đủ có dạng khái quát:

~~~text
registry.example.com/team/service:2.4.1
~~~

Các thành phần:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Registry | registry.example.com | Máy chủ registry |
| Namespace | team | Tổ chức hoặc tài khoản sở hữu |
| Repository | service | Tên image |
| Tag | 2.4.1 | Nhãn phiên bản hoặc biến thể |
| Digest | sha256:... | Định danh nội dung manifest |

Một tham chiếu có thể dùng tag hoặc digest:

~~~bash
docker pull registry.example.com/team/service:2.4.1
docker pull registry.example.com/team/service@sha256:<digest>
~~~

Tag dễ đọc và thuận tiện cho người vận hành. Digest giúp xác định chính xác nội dung đã được phê duyệt. Cả hai đều cần đúng registry và repository.

### Registry mặc định khi không ghi hostname

Nếu image reference không chỉ rõ registry, Docker thường sử dụng Docker Hub. Ví dụ:

~~~bash
docker pull nginx:1.27
~~~

Tên ngắn trên thường được phân giải tương đương repository official trong namespace library của Docker Hub. Để giảm nhầm lẫn, có thể viết rõ:

~~~bash
docker pull docker.io/library/nginx:1.27
~~~

Một image nội bộ có thể có tên:

~~~bash
docker pull registry.example.com/platform/orders-api:2026.12
~~~

Không được giả định image cùng tên ở hai registry là cùng một artifact. Repository có thể tồn tại ở Docker Hub nhưng không tồn tại ở registry nội bộ, hoặc ngược lại.

### Namespace và dấu phân cách

Tên repository thường được phân biệt chữ thường và có quy tắc đặt tên của registry. Sai một ký tự, sai namespace hoặc sai hostname có thể làm request tới repository khác hoặc trả not found.

Kiểm tra từng thành phần:

- Hostname có đúng registry được tổ chức công bố không?
- Namespace có đúng organization/team không?
- Repository có đúng tên và chính tả không?
- Tag có được publish chưa?
- Tag có bị xóa hoặc đổi chính sách retention không?
- Digest có được sao chép đầy đủ không?

Tránh chọn image từ kết quả tìm kiếm chỉ vì tên gần giống sản phẩm. Xác minh nguồn từ tài liệu hoặc website chính thức trước khi pull.

## 3. Phân biệt lỗi tên image, tag và manifest

Các lỗi thường thấy có thể mang thông điệp khác nhau tùy registry:

| Thông báo thường gặp | Khả năng nguyên nhân | Việc cần kiểm tra |
|---|---|---|
| repository does not exist | Sai registry, namespace hoặc repository | Image reference đầy đủ |
| pull access denied | Repository private, sai tên hoặc thiếu quyền | Repository và credential |
| manifest unknown | Tag hoặc digest không có manifest tương ứng | Tag, digest, platform |
| not found | Repository/tag không tồn tại hoặc registry che thông tin private | Tên, namespace và quyền |
| no matching manifest for platform | Image không có biến thể cho OS/architecture yêu cầu | Manifest list và platform |
| invalid reference format | Cú pháp image reference không hợp lệ | Ký tự, dấu :, @ và slash |

Thông báo không phải lúc nào cũng đủ để kết luận duy nhất. Một số registry trả lỗi not found để tránh tiết lộ repository private. Vì vậy, khi tên có vẻ đúng nhưng vẫn bị từ chối, hãy kiểm tra quyền và xác thực.

### Kiểm tra tag có tồn tại

Nếu có quyền truy cập registry, xem danh sách tag bằng giao diện/API hoặc công cụ registry được tổ chức phê duyệt. Với Docker Hub, trang repository thường hiển thị tags. Với registry riêng, dùng API hoặc UI của registry.

Có thể kiểm tra manifest cụ thể:

~~~bash
docker manifest inspect registry.example.com/team/service:2.4.1
~~~

Lệnh cần truy cập registry và có thể yêu cầu xác thực. Nếu manifest không tồn tại, kiểm tra tag hoặc digest đã publish. Không tự thay bằng latest trong production để “thử cho chạy”, vì tag latest có thể trỏ tới phiên bản khác.

### Kiểm tra cú pháp trước khi pull

Các ví dụ lỗi:

~~~text
docker pull registry.example.com:team/service:2.4.1
docker pull registry.example.com/team/service::
docker pull registry.example.com/team/service@sha256
~~~

Ví dụ hợp lệ:

~~~text
docker pull registry.example.com/team/service:2.4.1
docker pull registry.example.com/team/service@sha256:<64-hex-digest>
~~~

Hostname có port thì dấu hai chấm đầu tiên sau hostname biểu thị port; dấu hai chấm tiếp theo có thể phân tách tag. Digest dùng ký hiệu @. Khi copy lệnh từ CI hoặc tài liệu, kiểm tra ký tự xuống dòng, dấu nháy và biến môi trường có bị thiếu không.

## 4. Authentication và authorization khác nhau

Hai khái niệm thường bị nhầm:

- **Authentication (xác thực):** registry xác định bạn là ai, thông qua password, token, certificate hoặc cơ chế đăng nhập khác.
- **Authorization (phân quyền):** registry xác định danh tính đó được phép thực hiện hành động nào trên repository, ví dụ pull, push, delete hoặc quản lý tag.

Có thể đăng nhập thành công nhưng vẫn không pull được repository nếu tài khoản thiếu quyền đọc. Ngược lại, tài khoản có quyền trên repository nhưng credential sai hoặc hết hạn sẽ không qua bước xác thực.

~~~text
Client
  |
  +--> Authentication
  |       |
  |       +-- credential hợp lệ?
  |               |
  |               +-- Không --> 401 / unauthorized
  |
  +--> Authorization
          |
          +-- Có quyền pull repository?
                  |
                  +-- Không --> denied / 403
                  |
                  +-- Có --> tải manifest và layers
~~~

Một số registry dùng thông báo gộp như pull access denied hoặc requested access to the resource is denied. Khi đó cần kiểm tra cả tên repository, login identity và quyền pull.

## 5. Đăng nhập Docker registry

Docker CLI hỗ trợ đăng nhập registry bằng:

~~~bash
docker login
docker login registry.example.com
~~~

Lệnh đầu thường đăng nhập Docker Hub theo cấu hình mặc định. Lệnh thứ hai đăng nhập registry được chỉ định.

Với tài khoản yêu cầu username và token, truyền token qua stdin thay vì đặt trực tiếp trong command line:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" \
  --password-stdin
~~~

Các biến REGISTRY_TOKEN và REGISTRY_USER cần được cấp từ secret manager hoặc môi trường bảo mật của shell/CI. Không gõ token vào lịch sử lệnh, không commit vào script và không đưa token vào output log.

Kiểm tra trạng thái đăng nhập bằng cách thực hiện pull một image mà tài khoản được phép đọc. Docker CLI không cung cấp một lệnh kiểm tra quyền tổng quát cho mọi repository; pull thực tế là phép thử quyền theo scope.

Đăng xuất:

~~~bash
docker logout registry.example.com
~~~

Với Docker Hub:

~~~bash
docker logout
~~~

Logout xóa credential liên quan khỏi cơ chế lưu trữ mà Docker CLI sử dụng. Nó không thu hồi token ở phía registry. Nếu token bị lộ, cần revoke/rotate token tại registry hoặc identity provider.

## 6. Credential được lưu ở đâu?

Docker CLI thường đọc cấu hình người dùng từ thư mục Docker config. Trên Linux thường là:

~~~text
$HOME/.docker/config.json
~~~

Trên Windows thường nằm dưới thư mục profile người dùng trong .docker/config.json. Biến DOCKER_CONFIG có thể thay đổi vị trí thư mục cấu hình.

File config có thể chứa thông tin về credential store hoặc auth configuration. Nếu không có credential helper/store, trường auth có thể chỉ là dữ liệu Base64, không phải mã hóa an toàn. Không xem Base64 là biện pháp bảo vệ secret.

Một số cơ chế lưu credential:

- credsStore: dùng credential helper mặc định.
- credHelpers: chọn helper riêng theo registry.
- auths: lưu thông tin xác thực theo registry; mức bảo vệ phụ thuộc cách lưu.
- Credential helper: chuyển việc lưu secret sang hệ thống như keychain hoặc secret service.

Ví dụ cấu hình mang tính minh họa:

~~~json
{
  "credsStore": "desktop",
  "auths": {
    "registry.example.com": {}
  }
}
~~~

Không sao chép cấu hình này một cách máy móc. Tên helper phụ thuộc hệ điều hành và công cụ đã cài. Không chia sẻ toàn bộ config.json vì file có thể chứa thông tin xác thực hoặc tham chiếu nhạy cảm.

### Docker context và credential là hai phạm vi khác nhau

Docker context xác định daemon mà CLI đang điều khiển. Credential được CLI quản lý theo cấu hình user, còn daemon host thực hiện kết nối tới registry để tải image. Khi dùng remote context, cần xác định:

- CLI đang dùng tài khoản và Docker config nào?
- Daemon ở host nào?
- Daemon host có DNS, proxy và CA trust phù hợp không?
- Registry có cho phép kết nối từ mạng của daemon host không?

Kiểm tra context:

~~~bash
docker context show
docker context ls
docker info
~~~

Đừng mặc định pull đang chạy trên máy local nếu context trỏ tới daemon từ xa.

## 7. Dùng token thay password

Nhiều registry khuyến nghị hoặc yêu cầu access token, personal access token, deploy token hoặc robot account thay password tương tác.

Token có thể có scope như:

- Read/pull repository.
- Write/push repository.
- Delete artifact.
- Quản lý project hoặc repository.
- Đọc metadata.

Nguyên tắc cấp token:

1. Dùng token chỉ có quyền pull nếu workload chỉ cần tải image.
2. Giới hạn repository hoặc project được truy cập.
3. Đặt expiration theo policy.
4. Có quy trình rotate và revoke.
5. Không dùng token cá nhân của nhân viên làm credential lâu dài cho production.
6. Dùng robot/service account cho CI hoặc runtime khi registry hỗ trợ.
7. Theo dõi audit log để biết token nào đã truy cập repository.

Nếu push hoạt động nhưng pull bị từ chối, đừng giả định quyền push luôn bao gồm quyền pull trong mọi registry policy. Kiểm tra scope thực tế của token.

## 8. Pull image private từ registry

Một quy trình điển hình:

~~~bash
docker login registry.example.com
docker pull registry.example.com/team/private-api:2.4.1
docker image inspect registry.example.com/team/private-api:2.4.1
~~~

Nếu repository private, tài khoản cần quyền đọc đúng namespace/repository. Một tài khoản có quyền truy cập organization nhưng không được gán vào project cụ thể vẫn có thể bị từ chối.

Kiểm tra:

- Tài khoản đang đăng nhập có đúng organization không?
- Repository có private hay yêu cầu membership?
- Token có scope read/pull không?
- Token còn hạn và chưa bị revoke không?
- Registry có policy IP allowlist hoặc network restriction không?
- Tên repository có đúng case và namespace không?
- Repository có bị đổi tên, archive hoặc xóa không?

Nếu nhiều tài khoản được dùng trên cùng máy, xác nhận credential hiện tại thuộc đúng registry. Đăng nhập lại có thể thay credential đang lưu cho cùng hostname và ảnh hưởng các project khác của user.

## 9. Một số registry và cách xác thực

Cơ chế cụ thể phụ thuộc dịch vụ. Các ví dụ dưới đây minh họa mẫu lệnh; cần dùng region, tenant, project và quyền thực tế của tổ chức.

### Docker Hub

~~~bash
docker login
docker pull docker.io/organization/image:version
~~~

Repository private cần tài khoản hoặc access token có quyền đọc. Docker Hub có thể áp dụng rate limit hoặc giới hạn pull theo loại tài khoản và trạng thái xác thực. Kiểm tra dashboard và thông báo registry nếu gặp 429 hoặc thông tin quota.

### Amazon Elastic Container Registry (ECR)

ECR thường dùng token đăng nhập có thời hạn được tạo từ AWS CLI:

~~~bash
aws ecr get-login-password --region ap-southeast-1 |
  docker login \
    --username AWS \
    --password-stdin 123456789012.dkr.ecr.ap-southeast-1.amazonaws.com
~~~

Sau đó pull:

~~~bash
docker pull 123456789012.dkr.ecr.ap-southeast-1.amazonaws.com/team/api:2.4.1
~~~

Danh tính AWS cần có quyền lấy authorization token và quyền pull các layer/manifest tương ứng. Token đăng nhập ECR có thời hạn; khi hết hạn, cần lấy token mới. Kiểm tra account ID, region, repository URI và IAM policy.

### Azure Container Registry (ACR)

Có thể đăng nhập qua Azure CLI:

~~~bash
az acr login --name myregistry
docker pull myregistry.azurecr.io/team/api:2.4.1
~~~

Danh tính cần có role phù hợp để pull theo mô hình phân quyền ACR đang bật. Một số registry dùng repository-level permission hoặc token riêng. Kiểm tra tenant, subscription, registry name và role assignment.

### Google Artifact Registry

Ví dụ cấu hình credential helper:

~~~bash
gcloud auth configure-docker asia-southeast1-docker.pkg.dev
docker pull asia-southeast1-docker.pkg.dev/my-project/containers/api:2.4.1
~~~

Tài khoản cần quyền đọc artifact trong project/repository. Kiểm tra hostname region, project ID, repository name và credential helper đã được cấu hình cho đúng hostname.

### Registry tự quản lý

Với Harbor, GitLab Container Registry hoặc registry OCI riêng, cách đăng nhập thường là:

~~~bash
docker login registry.example.com
docker pull registry.example.com/project/image:tag
~~~

Tùy nền tảng, username có thể là username cá nhân, deploy token, robot account hoặc tên service account. Token cần có quyền read registry/repository. Kiểm tra tài liệu chính thức của instance và không dùng token có quyền admin chỉ để pull image.

## 10. Các mã lỗi xác thực thường gặp

### 401 Unauthorized

Registry chưa chấp nhận danh tính hoặc credential. Nguyên nhân thường gặp:

- Chưa đăng nhập.
- Username hoặc token sai.
- Token hết hạn hoặc bị revoke.
- Credential helper trả thông tin cũ.
- CLI gửi credential cho hostname khác với registry thực tế.
- Registry yêu cầu cơ chế token/challenge mà client không xử lý đúng do cấu hình.

Cách xử lý:

1. Xác nhận registry hostname trong image reference.
2. Xác nhận Docker context và user đang chạy CLI.
3. Đăng nhập đúng hostname.
4. Dùng token mới có scope phù hợp.
5. Thử pull một repository mà tài khoản chắc chắn được phép đọc.
6. Kiểm tra clock skew nếu registry dùng token/certificate có thời hạn.

### 403 Forbidden hoặc denied

Danh tính có thể đã được xác thực nhưng không có quyền thực hiện hành động. Kiểm tra role, project membership, repository scope, policy và token permissions.

Một số registry cố tình trả 404 hoặc pull access denied thay cho 403 để không tiết lộ repository private. Vì vậy, không nên phân loại chỉ dựa trên mã HTTP.

### no basic auth credentials

CLI không tìm thấy credential phù hợp với registry. Có thể chưa login, credential helper không hoạt động, DOCKER_CONFIG trỏ tới thư mục khác hoặc lệnh chạy trong môi trường CI không nhận secret.

Xác minh config path:

~~~bash
echo "$DOCKER_CONFIG"
docker context show
~~~

Nếu DOCKER_CONFIG rỗng, Docker thường dùng thư mục config mặc định của user. Đừng in toàn bộ config ra log CI để kiểm tra vì có thể làm lộ thông tin.

### incorrect username or password

Thông tin đăng nhập không được chấp nhận. Với registry dùng token, hãy kiểm tra token còn hạn, đúng loại và đúng scope. Không thử lặp lại nhiều lần với password cũ nếu có thể kích hoạt khóa tài khoản.

## 11. Rate limit, quota và giới hạn pull

Registry có thể giới hạn số request hoặc lượng dữ liệu tải xuống theo IP, tài khoản, organization hoặc thời gian. Docker Hub và registry dịch vụ có thể áp dụng chính sách khác nhau.

Thông báo thường gặp:

- Too Many Requests.
- 429 Too Many Requests.
- Rate limit exceeded.
- Quota exceeded.
- Pull rate limit.

Hướng xử lý:

- Xác thực bằng tài khoản được phép thay vì pull anonymous nếu policy yêu cầu.
- Kiểm tra quota của account/organization.
- Giảm số lần pull lặp lại bằng cache hoặc registry mirror.
- Tránh mỗi job CI đều tải lại toàn bộ image giống nhau nếu có thể dùng cache an toàn.
- Không chia sẻ một token vượt quá scope chỉ để né rate limit.
- Tôn trọng Retry-After nếu registry cung cấp.
- Thử lại với backoff có giới hạn thay vì vòng lặp pull liên tục.

### Registry mirror và cache

Một mirror nội bộ có thể giảm tải upstream và giúp CI kéo image ổn định hơn. Tuy nhiên, mirror phải có quy trình đồng bộ, kiểm tra digest và chính sách cập nhật. Không dùng mirror không rõ nguồn để tránh rate limit.

Nếu pull từ mirror thất bại, kiểm tra mirror có đồng bộ tag/digest đó chưa, cache có hết hạn không và mirror có yêu cầu login riêng không.

## 12. Lỗi DNS, proxy, timeout và kết nối registry

Các thông báo như connection timed out, no such host, temporary failure in name resolution hoặc connection reset thường liên quan đường mạng từ host thực hiện pull tới registry.

Các bước kiểm tra:

~~~bash
nslookup registry.example.com
curl -I https://registry.example.com/v2/
~~~

Endpoint /v2/ thường được dùng để kiểm tra Registry API v2. Registry có thể trả challenge 401 khi endpoint hoạt động và yêu cầu xác thực; phản hồi 401 tại bước kiểm tra này không tự chứng minh kết nối bị lỗi.

Kiểm tra DNS và HTTPS từ host daemon, không chỉ từ shell container. Docker Engine có thể chạy trên máy khác nếu dùng remote context hoặc Docker Desktop VM.

### Proxy

Nếu host cần HTTP/HTTPS proxy để truy cập Internet, cần cấu hình proxy cho đúng thành phần:

- Docker CLI hoặc credential helper nếu cần.
- Docker daemon host cho hoạt động pull.
- BuildKit builder nếu build có tải base image.
- CI runner hoặc môi trường triển khai.

Cấu hình proxy của shell không nhất thiết tự động áp dụng cho Docker daemon. Sau khi đổi daemon proxy, cần thực hiện quy trình reload/restart theo hệ thống và xác minh log daemon.

Không đưa proxy password vào file hoặc output chia sẻ. Dùng cơ chế secret và cấu hình được quản trị.

### Firewall và allowlist

Một số registry dùng nhiều hostname cho API và blob storage/CDN. Chỉ cho phép hostname API nhưng chặn endpoint tải layer có thể khiến pull lấy được manifest rồi thất bại khi tải blob. Dùng tài liệu mạng của registry để cấu hình allowlist đầy đủ, ưu tiên HTTPS và tránh mở rộng outbound không cần thiết.

## 13. Lỗi TLS và certificate

Các lỗi như x509: certificate signed by unknown authority, certificate has expired hoặc certificate is valid for ... thường liên quan trust chain, hostname hoặc thời hạn certificate.

Kiểm tra:

- Hostname trong image reference có khớp SAN của certificate không?
- Certificate còn hạn không?
- Host daemon có trust CA nội bộ cần thiết không?
- Proxy TLS inspection có thay certificate không?
- Registry có intermediate certificate đầy đủ không?
- Thời gian hệ thống có chính xác không?
- Docker daemon đang dùng certificate directory nào?

Với registry nội bộ dùng CA riêng, cần cài CA theo hướng dẫn của Docker Engine hoặc runtime trên host daemon. Không tắt TLS verification như cách sửa mặc định. Cấu hình insecure registry làm giảm khả năng xác minh endpoint và có thể khiến credential hoặc image bị đánh cắp/thay đổi.

Kiểm tra certificate từ host:

~~~bash
openssl s_client -connect registry.example.com:443 \
  -servername registry.example.com -showcerts
~~~

Lệnh cần có OpenSSL. Nó giúp xem chain và hostname handshake, nhưng vẫn cần đối chiếu CA trust của daemon.

## 14. Lỗi manifest và kiến trúc CPU

Một image có thể tồn tại nhưng không cung cấp manifest cho platform của host. Ví dụ image chỉ publish linux/amd64 nhưng máy đang chạy linux/arm64.

Thông báo thường gặp:

~~~text
no matching manifest for linux/arm64 in the manifest list entries
~~~

Kiểm tra platform host:

~~~bash
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Kiểm tra manifest:

~~~bash
docker manifest inspect registry.example.com/team/service:2.4.1
~~~

Nếu image hỗ trợ platform khác, có thể chỉ định platform khi pull:

~~~bash
docker pull --platform linux/amd64 registry.example.com/team/service:2.4.1
~~~

Chỉ dùng platform khác khi môi trường hỗ trợ emulation hoặc runtime phù hợp và ứng dụng đã được kiểm thử. Việc ép platform không biến binary amd64 thành arm64; nó chỉ chọn manifest tương ứng.

Với multi-platform image, cần xác minh manifest index và các platform con. Nếu registry mirror chỉ cache một architecture, pull có thể thành công trên máy này nhưng thất bại trên máy khác.

## 15. Docker context, daemon và nơi thực hiện pull

Một trong những nguyên nhân khó nhận diện là CLI đang kết nối tới daemon khác với máy người vận hành đang kiểm tra.

Kiểm tra:

~~~bash
docker context show
docker context ls
docker info --format '{{.Name}}'
docker info --format '{{.DockerRootDir}}'
~~~

Nếu context trỏ tới daemon từ xa:

- Daemon host cần truy cập registry qua DNS/network của chính nó.
- Proxy và CA trust cần cấu hình trên host daemon.
- Image được lưu trong storage của daemon đó, không phải local engine khác.
- Container tạo từ image sẽ chạy trên daemon host.
- Credential được Docker CLI cung cấp theo cơ chế client/daemon của phiên bản và cấu hình; cần kiểm tra log daemon nếu request bị lỗi.

Với Docker Desktop, daemon Linux thường chạy trong môi trường VM do Desktop quản lý. Mạng và certificate trust có thể khác shell Windows/macOS. Hãy dùng diagnostics của Desktop và kiểm tra đúng context.

## 16. Podman: đăng nhập và kiểm tra registry

Podman có các lệnh tương tự:

~~~bash
podman login registry.example.com
podman pull registry.example.com/team/service:2.4.1
podman images
podman image inspect registry.example.com/team/service:2.4.1
~~~

Credential của Podman thường được lưu theo user và cấu hình containers-auth. Đường dẫn và hành vi phụ thuộc phiên bản, biến REGISTRY_AUTH_FILE và cấu hình credential helper. Không giả định Podman dùng chung Docker config hoặc credential store trong mọi trường hợp.

Đăng xuất:

~~~bash
podman logout registry.example.com
~~~

Với rootless Podman, lệnh chạy dưới user nào thì store và credential scope thường thuộc user đó. Chuyển sang sudo podman có thể dùng storage và auth khác với podman rootless. Không trộn hai chế độ khi chẩn đoán lỗi image không tìm thấy.

Kiểm tra registry search/short-name resolution:

~~~bash
podman info --debug
~~~

Podman có thể áp dụng short-name alias và registry search configuration. Với production, nên dùng fully qualified image reference để tránh tên ngắn được phân giải tới registry ngoài dự kiến.

## 17. Pull trong CI/CD

Trong pipeline, lỗi pull thường xuất hiện trước bước build hoặc deploy. Có thể do secret không được inject, token hết hạn, runner dùng sai context hoặc job không có quyền đọc repository.

Một ví dụ dùng biến môi trường secret:

~~~bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin

docker pull "$REGISTRY_HOST/$IMAGE_PATH:$IMAGE_TAG"
~~~

Các biến phải được tạo từ secret store của CI. Không echo giá trị token, không bật debug có thể in command/environment chứa secret và không lưu Docker config có credential vào artifact pipeline.

Thực hành tốt:

- Tạo service account hoặc robot account riêng cho CI.
- Cấp quyền pull tối thiểu cho build job và quyền push riêng cho release job.
- Đặt token expiration và tự động rotate.
- Dùng credential helper hoặc cơ chế secret injection được nền tảng hỗ trợ.
- Xóa credential tạm sau job nếu môi trường runner dùng lại.
- Giới hạn quyền truy cập runner và bảo vệ cache.
- Pin base image bằng digest khi yêu cầu build reproducible.
- Ghi lại registry, repository và digest trong build metadata.
- Không để fork từ bên ngoài truy cập secret của pipeline tin cậy.

### Vì sao máy cá nhân pull được nhưng CI thất bại?

Máy cá nhân có thể đã login từ trước và giữ credential trong keychain. CI runner thường bắt đầu với môi trường sạch. Hãy xác minh bước login có chạy trước pull, secret có được inject vào đúng job và token có scope đúng repository không.

Nếu pipeline dùng BuildKit hoặc remote builder, builder có thể cần credential forwarding phù hợp để tải base image hoặc private dependency. Xác minh builder endpoint và cơ chế auth của nó.

## 18. Phân biệt lỗi pull với lỗi build

Một số thông báo xuất hiện trong lệnh build nhưng nguyên nhân vẫn là không lấy được base image:

~~~text
failed to solve: failed to resolve source metadata for ...
pull access denied
failed to authorize
failed to fetch anonymous token
~~~

Kiểm tra dòng FROM trong Dockerfile và xác minh pull riêng base image:

~~~bash
docker pull registry.example.com/team/base-runtime:2.4
~~~

Nếu pull riêng thất bại, tập trung vào image reference, registry access và network. Nếu pull riêng thành công nhưng build thất bại, kiểm tra BuildKit builder, build context, credential forwarding, platform và proxy của builder.

Một lệnh docker pull thành công trên host không đảm bảo builder từ xa có cùng credential, DNS hoặc trust configuration.

## 19. Quy trình chẩn đoán theo thông báo lỗi

~~~mermaid
flowchart TD
    A["docker pull thất bại"] --> B["Kiểm tra image reference đầy đủ"]
    B --> C{"Tên và tag đúng?"}
    C -->|Không| D["Sửa registry / namespace / repo / tag"]
    C -->|Có| E["Xác định context và daemon host"]
    E --> F{"Lỗi xác thực hoặc quyền?"}
    F -->|401 / no credentials| G["Login đúng registry, kiểm tra token"]
    F -->|denied / 403| H["Kiểm tra repository scope và role"]
    F -->|404 / manifest unknown| I["Kiểm tra tag, digest và platform"]
    F -->|429| J["Kiểm tra rate limit / quota / backoff"]
    F -->|DNS / TLS / timeout| K["Kiểm tra mạng, proxy và CA"]
    F -->|platform mismatch| L["Kiểm tra manifest và architecture"]
    D --> M["Pull lại và xác minh digest"]
    G --> M
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
~~~

Trình tự thực hiện:

1. Sao chép chính xác lệnh pull và toàn bộ thông báo lỗi.
2. Phân tích registry, namespace, repository, tag/digest.
3. Xác nhận Docker context và daemon host.
4. Kiểm tra image public/private và trạng thái repository.
5. Nếu lỗi 401, đăng nhập đúng registry bằng credential còn hạn.
6. Nếu denied/403, kiểm tra quyền pull và scope.
7. Nếu not found/manifest unknown, xác minh tag, digest và platform.
8. Nếu 429, kiểm tra quota, xác thực và backoff.
9. Nếu DNS/TLS/timeout, kiểm tra network từ daemon host.
10. Pull lại, ghi nhận digest và kiểm tra image metadata.

Không thay đổi nhiều lớp cùng lúc. Ví dụ, không đổi registry, tắt TLS verification và dùng tài khoản admin trong một lần thử; kết quả sẽ khó xác định nguyên nhân và có thể làm giảm bảo mật.

## 20. Bảng lỗi và hướng xử lý nhanh

| Lỗi | Nguyên nhân thường gặp | Hành động đầu tiên |
|---|---|---|
| invalid reference format | Sai cú pháp image name | Kiểm tra registry/repo/tag/digest |
| repository does not exist | Sai namespace hoặc repository | Đối chiếu nguồn chính thức |
| manifest unknown | Tag/digest không tồn tại | Kiểm tra tag và manifest |
| pull access denied | Repository private hoặc thiếu quyền | Login và kiểm tra quyền pull |
| 401 Unauthorized | Credential thiếu/sai/hết hạn | Login lại bằng token hợp lệ |
| 403 Forbidden | Không có quyền theo policy | Kiểm tra role và scope |
| no basic auth credentials | Không có credential cho hostname | Kiểm tra config/helper và login |
| 429 Too Many Requests | Rate limit hoặc quota | Kiểm tra quota, backoff, cache |
| no matching manifest | Sai platform/architecture | Kiểm tra manifest list |
| no such host | DNS lỗi | Kiểm tra resolver của daemon host |
| connection timed out | Firewall, route, proxy hoặc registry chậm | Kiểm tra network và endpoint |
| x509 certificate error | CA/hostname/expiry không hợp lệ | Sửa trust chain, không tắt verify |
| unexpected EOF / connection reset | Mạng hoặc proxy đóng kết nối | Kiểm tra proxy, MTU, backend và retry |
| blob unknown / checksum mismatch | Registry storage hoặc truyền dữ liệu lỗi | Thử lại có kiểm soát và kiểm tra registry |

## 21. Xác minh sau khi pull thành công

Pull thành công chỉ xác nhận registry đã cung cấp artifact theo tham chiếu. Trước khi dùng trong production, cần xác minh đúng digest và metadata.

Liệt kê image:

~~~bash
docker image ls
~~~

Inspect image:

~~~bash
docker image inspect registry.example.com/team/service:2.4.1
~~~

Xem RepoDigests:

~~~bash
docker image inspect \
  --format '{{json .RepoDigests}}' \
  registry.example.com/team/service:2.4.1
~~~

Kiểm tra kiến trúc và OS:

~~~bash
docker image inspect \
  --format '{{.Os}}/{{.Architecture}}' \
  registry.example.com/team/service:2.4.1
~~~

Khi yêu cầu tính toàn vẹn và nguồn gốc cao, đối chiếu digest với release metadata, chữ ký và provenance theo policy. Không chỉ dựa vào tag hiển thị trong docker image ls.

## 22. Các lỗi bảo mật khi xử lý credential

Một số cách khắc phục có thể tạo rủi ro lớn hơn lỗi pull ban đầu:

- Dùng tài khoản admin thay cho service account chỉ có quyền pull.
- Đặt token trực tiếp trong Dockerfile hoặc image ENV.
- Truyền password bằng tham số dòng lệnh có thể bị lưu trong shell history hoặc process list.
- Commit Docker config chứa auth vào repository.
- In toàn bộ environment trong CI log.
- Dùng một token không hết hạn cho nhiều môi trường.
- Tắt TLS verification hoặc thêm registry vào insecure registries mà không có phê duyệt.
- Dùng credential helper không rõ nguồn.
- Chia sẻ token giữa developer, CI và production.
- Không revoke token khi nhân sự hoặc runner bị thu hồi.

Nếu nghi ngờ token đã lộ:

1. Revoke token ở registry/identity provider.
2. Tạo token mới với scope tối thiểu.
3. Cập nhật secret store và pipeline.
4. Xóa credential cũ khỏi runner hoặc máy bị ảnh hưởng.
5. Kiểm tra audit log của registry.
6. Đánh giá repository và image có bị pull/push bất thường không.
7. Ghi nhận sự cố theo quy trình của tổ chức.

## 23. Checklist trước khi pull image trong môi trường triển khai

- [ ] Dùng fully qualified image reference khi cần xác định registry rõ ràng.
- [ ] Kiểm tra chính xác hostname, namespace, repository và tag/digest.
- [ ] Xác minh image source qua tài liệu hoặc registry được phê duyệt.
- [ ] Xác định Docker context và daemon host thực hiện pull.
- [ ] Kiểm tra platform/architecture của host.
- [ ] Đăng nhập đúng registry trước khi pull private image.
- [ ] Dùng token/service account có quyền pull tối thiểu.
- [ ] Kiểm tra token expiration và repository scope.
- [ ] Không truyền credential qua command line hoặc log không an toàn.
- [ ] Xác minh credential helper và Docker config path.
- [ ] Kiểm tra rate limit, quota và chính sách retry.
- [ ] Kiểm tra DNS, proxy, firewall và CA trust của daemon host.
- [ ] Không tắt TLS verification để vượt lỗi certificate.
- [ ] Xác minh manifest và digest sau khi pull.
- [ ] Lưu digest vào metadata triển khai nếu cần reproducibility.
- [ ] Có quy trình revoke/rotate khi credential bị lộ.

## Những nhầm lẫn thường gặp

### Pull access denied luôn có nghĩa password sai

Có thể repository private, namespace sai hoặc tài khoản thiếu quyền. Kiểm tra image reference, authentication và authorization riêng biệt.

### Login thành công nghĩa là có quyền pull mọi repository

Login chỉ xác thực danh tính. Quyền pull còn phụ thuộc organization, project, repository và token scope.

### Không ghi registry hostname thì Docker tự đoán đúng nguồn

Docker thường dùng registry mặc định. Một tên ngắn có thể trỏ tới Docker Hub thay vì registry nội bộ.

### 404 luôn có nghĩa repository không tồn tại

Registry có thể che repository private bằng lỗi not found. Xác minh quyền và tên repository từ nguồn chính thức.

### Dùng latest là cách sửa manifest unknown

latest có thể không tồn tại hoặc trỏ sang phiên bản không tương thích. Chọn tag đã publish và pin digest theo policy.

### Docker login lưu password ở dạng mã hóa an toàn trong mọi trường hợp

Nếu không có credential helper/store, auth data trong config có thể chỉ là Base64. Dùng credential helper hoặc secret mechanism phù hợp.

### Máy local pull được thì CI chắc chắn pull được

CI có thể thiếu login, token, scope, proxy hoặc credential forwarding tới builder. Xác minh môi trường của chính runner/builder.

### Pull lỗi TLS thì thêm insecure registry là đủ

Tắt xác minh TLS làm suy yếu tính xác thực endpoint. Sửa CA trust, certificate chain hoặc hostname đúng cách.

### 429 có thể giải quyết bằng cách retry liên tục

Retry dồn dập có thể làm quota tệ hơn. Dùng backoff, xác thực, cache và kiểm tra quota.

### Pull thành công chứng minh image an toàn

Pull chỉ xác nhận artifact được tải. Cần xác minh digest, signature, provenance, SBOM và scan theo policy.

## Tự kiểm tra

1. Một image reference đầy đủ gồm những thành phần nào?
2. Vì sao nginx:tag thường được phân giải qua Docker Hub?
3. Authentication khác authorization như thế nào?
4. Tại sao một registry có thể trả 404 cho repository private?
5. Cách dùng docker login với --password-stdin có lợi ích gì?
6. Token pull nên có scope và thời hạn như thế nào?
7. Lỗi 401, 403/denied và 429 khác nhau ra sao?
8. Vì sao credential trong Docker config có thể không được mã hóa an toàn?
9. Khi dùng remote Docker context, cần kiểm tra mạng và certificate ở host nào?
10. Lỗi no matching manifest thường liên quan tới yếu tố nào?
11. Vì sao docker pull thành công không bảo đảm BuildKit remote builder cũng pull được?
12. Cần kiểm tra gì khi gặp x509 certificate signed by unknown authority?
13. Làm thế nào giảm rate limit trong CI mà vẫn giữ kiểm soát nguồn image?
14. Nếu token registry bị lộ, cần thực hiện những bước nào?
15. Hãy xây dựng quy trình chẩn đoán cho lỗi pull private image trong CI: xác minh reference, login, quyền, network và digest.

Khi phân loại đúng lỗi tên image, xác thực, phân quyền, quota và kết nối, người học có thể khôi phục quá trình pull một cách có kiểm soát, bảo vệ credential và bảo đảm image được lấy từ đúng registry trước khi triển khai container.

