# Cấu hình xác thực registry và kiểm tra Docker Bearer Token Realm trong Nexus Repository

## 1. Bài toán: Docker login thành công chưa chắc pull/push đã đúng

Một nhóm vận hành **Sonatype Nexus Repository** để lưu và phân phối container image cho CI/CD. Pipeline build image **billing-api:2.4.0**, publish vào Docker hosted repository; Kubernetes node và developer pull image qua một endpoint đọc. Khi chạy:

~~~bash
docker login docker.example.internal
docker pull docker.example.internal/platform/billing-api:2.4.0
~~~

Docker client có thể nhận phản hồi **401 Unauthorized** ngay ở request đầu tới registry. Điều đó không nhất thiết là lỗi: với Docker Registry HTTP API V2, registry thường dùng **Bearer Token authentication challenge** để chỉ dẫn client lấy token có scope phù hợp. Nếu Nexus chưa bật realm cần thiết, token service không truy cập được, role thiếu privilege hoặc reverse proxy làm sai URL challenge, client không thể hoàn tất quy trình.

Bài thuộc chương **Container** trong module vận hành **Sonatype Nexus Repository** để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Chủ đề trực tiếp là **cấu hình xác thực registry và kiểm tra Docker Bearer Token Realm**. Nội dung kết nối Docker hosted/proxy/group, quyền truy cập, TLS, connector, CI/CD và xử lý sự cố.

Sau bài này, bạn có thể:

1. Giải thích vai trò của Docker Bearer Token Realm trong xác thực Docker Registry V2 trên Nexus.
2. Phân tích luồng challenge 401, WWW-Authenticate: Bearer, token và request có Authorization: Bearer.
3. Bật/kiểm tra realm trong cấu hình bảo mật Nexus và nhận diện khi Docker CLI không lấy được token.
4. Phân biệt xác thực Docker client → Nexus với xác thực Nexus proxy → upstream registry.
5. Phân quyền pull/push theo repository và service account thay vì cấp quyền admin rộng.
6. Kiểm tra HTTPS, registry connector, reverse proxy, hostname, Docker CLI và credential store.
7. Khoanh vùng các lỗi 401, 403, 404, TLS, token scope và sai endpoint bằng bằng chứng.

> Hostname, repository name, port và image trong bài là ví dụ. Vị trí UI, tên privilege chi tiết, token service URL và cách công bố connector phụ thuộc phiên bản Nexus Repository 3, cấu hình security realm và kiến trúc reverse proxy. Hãy quan sát challenge thực tế từ chính registry thay vì đoán token endpoint cố định. Các thao tác thay đổi realm hoặc connector trên dịch vụ dùng chung cần theo quy trình vận hành của tổ chức.

## 2. Docker Registry V2 và Bearer Token là gì?

Docker Registry HTTP API V2 định nghĩa giao thức client dùng để kiểm tra registry, tra cứu manifest và truyền các layer. Khi registry cần xác thực, nó có thể trả về challenge trong header:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://docker.example.internal/token",
                  service="docker.example.internal",
                  scope="repository:platform/billing-api:pull"
~~~

Đây là ví dụ rút gọn để giải thích cấu trúc. Giá trị realm, service và scope thực tế do registry trả về; Nexus có thể công bố token service URL theo cấu hình và phiên bản.

| Thành phần | Ý nghĩa |
| --- | --- |
| 401 Unauthorized | Registry yêu cầu client xác thực hoặc token phù hợp |
| WWW-Authenticate | Header challenge mô tả authentication scheme và endpoint liên quan |
| Bearer | Kiểu token client dùng trong request tới registry |
| realm | URL mà client liên hệ để lấy token |
| service | Định danh dịch vụ registry mà token dành cho |
| scope | Quyền cần cho tài nguyên, ví dụ repository và hành động pull/push |
| Authorization: Bearer | Header client gửi khi tiếp tục request sau khi lấy token |

**Docker Bearer Token Realm** trong Nexus cung cấp cơ chế tích hợp để registry và token service của Nexus thực hiện luồng xác thực này. Đây là **security realm của Nexus**, không phải tên repository, Docker connector hay một Docker Registry khác.

### 2.1. Vì sao request đầu tiên có thể là 401 bình thường?

Một client chưa có token có thể gửi:

~~~http
GET /v2/ HTTP/1.1
Host: docker.example.internal
~~~

Registry phản hồi challenge để client biết cách lấy token. Nếu client tiếp tục đúng flow, nó sẽ lấy token rồi thử lại. Vì vậy, chỉ thấy 401 ở request đầu tiên không đủ kết luận đăng nhập thất bại.

Cần phân biệt:

- **Challenge hợp lệ:** header WWW-Authenticate có Bearer realm/service phù hợp và client có thể tiếp tục lấy token.
- **Credential sai:** token service từ chối thông tin xác thực hoặc cấp token không có scope cần thiết.
- **Thiếu quyền:** token không cấp action pull/push trên repository đích.
- **Challenge sai URL:** realm trỏ hostname/path không truy cập được từ client.
- **Proxy làm sai header:** reverse proxy xóa hoặc viết lại header/URL khiến client không hoàn tất được flow.

### 2.2. Bearer token không giống password

Password/token đầu vào từ docker login là thông tin xác thực của người dùng. Token Bearer được cấp sau challenge là credential dùng trong một request hoặc nhóm thao tác với scope nhất định, thời hạn nhất định theo cơ chế token service.

Không nên coi token Bearer lấy được là password vĩnh viễn, cũng không ghi token ra log. Docker CLI thường lưu credential qua credential helper/store; không nên tự copy token từ debug output để dùng lại.

## 3. Ba endpoint trong kiến trúc Docker/Nexus

Một hệ thống có thể công bố:

~~~text
Docker hosted (push):
docker-push.example.internal

Docker group (pull nội bộ):
docker-read.example.internal

Docker proxy (pull upstream/cache):
docker-proxy.example.internal
~~~

Các hostname trên là **endpoint registry công khai** được reverse proxy hoặc Docker connector định tuyến tới repository tương ứng. Trong Nexus, repository vẫn có tên nội bộ ví dụ docker-hosted, docker-group, docker-hub-proxy.

| Lớp | Vai trò | Ví dụ |
| --- | --- | --- |
| Docker Registry endpoint | Hostname/cổng mà Docker CLI kết nối | docker-push.example.internal |
| Nexus repository | Hosted/proxy/group bên trong Nexus | docker-hosted |
| Docker Bearer Token Realm | Cơ chế security/token challenge | Bật trong Security Realms theo bản Nexus |
| Nexus role/privilege | Quyết định pull/push tới repository | Role publisher hoặc consumer |
| Upstream registry | Nguồn ngoài cho Docker proxy | Docker Hub hoặc private registry |
| Reverse proxy/ingress | Định tuyến TLS tới Docker connector/Nexus | Host-based routing hoặc cấu hình được hỗ trợ |

### 3.1. Hosted, proxy và group

~~~mermaid
flowchart LR
  CI["CI build/publisher"] -->|"docker push"| H["docker-hosted"]
  D["Developer / cluster"] -->|"docker pull"| G["docker-read (group)"]
  G --> H
  G --> P["docker-hub-proxy"]
  P --> U["Upstream Registry"]
~~~

- **Hosted:** nhận image nội bộ do CI push.
- **Proxy:** lấy và cache image từ upstream.
- **Group:** tập hợp các repository Docker cùng định dạng để cung cấp một endpoint pull.
- **Publisher** push vào hosted cụ thể.
- **Consumer** pull qua group hoặc endpoint đọc được công bố.

Không publish vào group. Group là luồng đọc; việc hỗ trợ push và member routing phải theo loại repository và tính năng phiên bản. Thiết kế an toàn tách endpoint publish và pull để quyền của consumer không có khả năng upload.

### 3.2. Docker connector và đường dẫn Registry V2

Docker client sử dụng API Registry V2, thường kiểm tra:

~~~text
https://docker-read.example.internal/v2/
~~~

Không lấy URL Maven/npm kiểu /repository/name rồi đặt thành Docker image hostname. Nexus Docker connector có thể sử dụng port riêng; reverse proxy có thể công bố hostname ở HTTPS 443 và chuyển request tới connector backend. Cách ánh xạ chính xác phải theo cấu hình Docker repository và hướng dẫn reverse proxy cho bản Nexus triển khai.

## 4. Cấu hình Docker Bearer Token Realm trong Nexus

### 4.1. Kiểm tra realm hiện tại

Trong Nexus Repository 3, tài khoản được ủy quyền có thể kiểm tra khu vực quản trị bảo mật, thường nằm dưới **Administration → Security → Realms** hoặc mục tương ứng của phiên bản.

Quy trình:

1. Đăng nhập bằng tài khoản quản trị được cấp quyền.
2. Mở phần cấu hình **Security Realms**.
3. Tìm realm có tên **Docker Bearer Token Realm**.
4. Xác nhận realm này được đưa vào danh sách **Active/Selected Realms** theo thứ tự và cách cấu hình được bản Nexus hỗ trợ.
5. Lưu thay đổi nếu cần, theo change control.
6. Kiểm tra endpoint Docker Registry V2 từ client sau khi cấu hình.
7. Ghi lại thời điểm, người thao tác và kết quả kiểm thử.

Một số phiên bản Nexus có thể hiển thị realm ở danh sách Available/Active; chỉ việc thấy tên trong danh sách có sẵn **không chứng minh realm đang hoạt động**. Cần kiểm tra cấu hình đã lưu và challenge thực tế.

### 4.2. Bật realm có ảnh hưởng gì?

Realm này giúp Nexus tham gia quá trình cấp/kiểm tra Bearer token dành cho Docker Registry API. Khi thay đổi active realms, cần hiểu tác động tới các luồng authentication khác trên Nexus. Không bật/tắt hàng loạt realm theo hướng dẫn chung mà chưa xem những cơ chế xác thực đang dùng trong instance.

Sau khi bật, kiểm tra:

- Challenge có WWW-Authenticate: Bearer hay không.
- realm URL có hostname/path đúng và truy cập được từ Docker client.
- Token service phản hồi phù hợp cho user thử nghiệm.
- Scope pull/push được giới hạn đúng repository/action.
- Client có thể thực hiện docker login, docker pull hoặc docker push tùy role.
- Các luồng Maven/npm và đăng nhập UI/API không bị ảnh hưởng ngoài dự kiến.

### 4.3. Thứ tự realm và xác thực chung

Nexus có nhiều security realms phục vụ các kiểu xác thực khác nhau. Cấu hình active realm là cấu hình cấp hệ thống, nên phải xem xét ảnh hưởng tổng thể và hướng dẫn phiên bản. Docker Bearer Token Realm không thay thế user database/LDAP/SSO; nó phối hợp với hệ thống xác thực/ủy quyền của Nexus để cấp quyền Docker phù hợp.

Nếu người dùng có thể đăng nhập UI bằng LDAP nhưng Docker CLI không lấy được token, điều đó không tự chứng minh realm LDAP lỗi. Cần xem challenge, token service, danh tính được xác thực và quyền repository riêng.

## 5. Luồng xác thực end-to-end

### 5.1. Challenge và token

~~~mermaid
sequenceDiagram
  participant D as Docker CLI
  participant R as Nexus Docker Registry
  participant T as Nexus Token Service
  participant A as Nexus Authentication/RBAC
  D->>R: GET /v2/
  R-->>D: 401 + WWW-Authenticate: Bearer realm/service
  D->>T: Yêu cầu token theo challenge
  Note over D,T: Credential được cung cấp theo cơ chế login/config
  T->>A: Xác thực identity và kiểm tra scope
  A-->>T: Kết quả identity/permissions
  T-->>D: Token Bearer có scope được cấp
  D->>R: Request manifest/layer + Authorization: Bearer
  R->>A: Xác minh token và quyền
  A-->>R: Cho phép hoặc từ chối
  R-->>D: Manifest/layer hoặc lỗi
~~~

Đây là mô hình khái niệm. Chi tiết endpoint, header, caching token và request có thể khác tùy client/phiên bản; luôn đọc challenge thực tế.

### 5.2. Phân tích các bước

**Bước 1: Docker client kết nối registry.** Client truy cập /v2/ hoặc endpoint manifest. Nếu chưa có token phù hợp, registry yêu cầu xác thực.

**Bước 2: Registry gửi challenge.** Header WWW-Authenticate cho client biết scheme, realm, service và scope theo tài nguyên được yêu cầu.

**Bước 3: Client yêu cầu token.** Client giao tiếp với token service theo URL realm và cung cấp credential theo cơ chế client hỗ trợ. Nếu login chưa được thực hiện, client có thể yêu cầu người dùng đăng nhập hoặc nhận lỗi.

**Bước 4: Nexus xác thực identity.** Nexus xác định user/service account qua realm và credential phù hợp.

**Bước 5: Nexus đánh giá quyền.** Token service kiểm tra quyền pull/push cho repository/action. User có quyền pull không mặc nhiên có quyền push.

**Bước 6: Token được cấp.** Token chỉ mang các scope được phép theo cơ chế token service, thường có thời hạn.

**Bước 7: Client gửi request có Bearer token.** Registry xác minh token và quyền trước khi trả manifest/layer hoặc nhận upload.

Nếu token bị từ chối, hãy xác định lỗi nằm ở token endpoint hay registry resource endpoint. Hai endpoint có thể có hostname/path khác nhau trong kiến trúc reverse proxy.

### 5.3. Pull và push yêu cầu action khác nhau

Ví dụ scope theo kiểu Registry V2:

~~~text
repository:platform/billing-api:pull
repository:platform/billing-api:pull,push
~~~

Đây là ví dụ biểu diễn scope, không phải giá trị cần tự nhập vào Nexus. Client/registry tạo scope trong challenge; token service cấp action theo privilege thực tế của user.

| Thao tác | Action thường liên quan | Yêu cầu |
| --- | --- | --- |
| Pull image | pull | Read/pull privilege trên repository |
| Push image | push, thường cần đọc/kiểm tra metadata liên quan | Upload/push privilege theo cấu hình Nexus |
| Xem manifest | Pull/read | Quyền đọc image path |
| Upload layer/manifest | Push/write | Đúng hosted endpoint và quyền ghi |
| Xóa image | Delete | Quyền riêng, không cấp mặc định cho publisher |

Tên privilege chính xác có thể thay đổi theo phiên bản và format. Kiểm tra danh mục privilege trong Nexus thay vì suy ra từ scope string hoặc tự tạo tên role không tồn tại.

## 6. Tạo role và cấp quyền tối thiểu

### 6.1. Tách consumer và publisher

| Identity/role | Endpoint | Quyền |
| --- | --- | --- |
| docker-consumer | Docker group/read | Pull |
| ci-billing-publisher | Docker hosted/push | Push vào image namespace được giao |
| ci-platform-publisher | Docker hosted/push | Push vào namespace Platform tương ứng |
| nexus-operator | Nexus Administration | Quản trị connector, realm, repository và xử lý sự cố theo trách nhiệm |
| docker-auditor | Endpoint/log/report | Read-only hoặc quyền audit được duyệt |

Không dùng tài khoản admin cho Docker CLI trong CI. Một pipeline build billing-api không cần quyền xóa image của team khác hoặc thay Docker Bearer Token Realm.

### 6.2. Quy trình cấu hình user/role

Tùy hệ thống quản lý danh tính (Nexus local user, LDAP, SSO hoặc service account), quy trình tổng quát:

1. Xác định user hoặc service account cho consumer/publisher.
2. Tạo role hoặc nhóm gắn với privilege Docker phù hợp.
3. Giới hạn privilege theo repository/format và phạm vi được hỗ trợ.
4. Gán role cho identity.
5. Xác minh account consumer pull được image đã được phép.
6. Xác minh consumer không push được.
7. Xác minh publisher push được vào hosted được giao.
8. Xác minh publisher không được quyền delete/admin nếu không cần.
9. Lưu owner và ngày review.

Một role có tên docker-pull-platform hoặc docker-push-billing chỉ là quy ước đặt tên nội bộ. Tạo role cần gắn những privilege thực tế của Nexus.

### 6.3. Anonymous access

Nếu anonymous access được bật, một số request pull có thể không cần docker login. Điều này có thể phù hợp với registry chỉ chứa artifact công khai, nhưng rủi ro cao nếu group chứa image nội bộ.

Khi kiểm thử, phân biệt:

- Pull thành công không cần login vì endpoint cho anonymous read.
- Pull thành công vì Docker credential store có sẵn identity.
- Push bị từ chối vì user chỉ có read.
- Token challenge vẫn xuất hiện nhưng anonymous scope được cấp theo policy.

Nếu cần image nội bộ private, kiểm tra quyền anonymous trên repository/group. Không mặc định docker login thành công nghĩa là endpoint private: image có thể vẫn được pull ẩn danh.

## 7. Kiểm tra challenge bằng curl

### 7.1. Gửi request tới /v2/

Với registry HTTPS công khai trong ví dụ:

~~~bash
curl -sS -D - -o /dev/null https://docker-read.example.internal/v2/
~~~

Xem các trường:

- HTTP status, thường có thể là 200 khi anonymous access được cho phép hoặc 401 khi cần challenge.
- WWW-Authenticate: scheme và tham số Bearer.
- Docker-Distribution-Api-Version nếu registry công bố.
- Location nếu có redirect; đích redirect có thể ảnh hưởng TLS/auth.

Challenge mẫu:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://docker-read.example.internal/service/token",
                  service="docker-read.example.internal",
                  scope="repository:platform/billing-api:pull"
Docker-Distribution-Api-Version: registry/2.0
~~~

Giá trị trên chỉ minh họa. **Không copy URL realm/service này vào cấu hình cố định**. Hãy lấy header response thực tế; token endpoint có thể được Nexus công bố dưới path khác.

### 7.2. Đọc header an toàn

Lệnh trên không gửi password/token. Tuy vậy, khi chia sẻ output, hãy xem có thông tin nội bộ nhạy cảm trong hostname hoặc header hay không. Không dùng curl -v với credential thật trong log công khai.

Không dùng một lệnh curl GET /v2/ trả 401 làm tiêu chí thất bại duy nhất. Nếu header challenge hợp lệ, đó có thể là bước đầu của authentication flow.

### 7.3. Theo dõi token realm có truy cập được không

Sau khi đọc challenge, xác nhận hostname trong realm phân giải và truy cập HTTPS từ môi trường Docker client. Nếu là URL nội bộ sau reverse proxy, DNS và TLS certificate phải đúng với hostname được công bố.

Không tự thêm credential vào URL token endpoint hoặc phát lại token từ debug output. Hãy để Docker CLI thực hiện flow bằng docker login với credential store được bảo vệ.

## 8. Kiểm chứng bằng Docker CLI

### 8.1. Đăng nhập registry

Dùng tài khoản thử đã được cấp quyền:

~~~bash
docker login docker-read.example.internal
~~~

Docker CLI sẽ yêu cầu username/password hoặc token theo cách client đang dùng. Với CI, cung cấp secret qua secret store và cơ chế non-interactive thích hợp, tránh để password xuất hiện trong process arguments, shell history hoặc build log.

Nếu hệ thống hỗ trợ Docker credential helper, cấu hình helper để Docker không ghi credential dạng rõ vào tệp cấu hình. Không commit ~/.docker/config.json có thông tin xác thực vào Git.

### 8.2. Pull image được phép

~~~bash
docker pull docker-read.example.internal/platform/billing-api:2.4.0
~~~

Nếu image private và consumer được phép pull, lệnh phải hoàn tất sau challenge/token. Ghi image reference, identity thử, thời điểm và kết quả.

Có thể xem thông tin image:

~~~bash
docker image inspect docker-read.example.internal/platform/billing-api:2.4.0
~~~

Image inspect cho biết metadata tại client, không phải bằng chứng đầy đủ về member Nexus đã phục vụ image. Cần đối chiếu log Nexus/group và digest/manifest.

### 8.3. Push từ publisher

Đăng nhập vào endpoint hosted/push được công bố:

~~~bash
docker login docker-push.example.internal
docker tag billing-api:2.4.0 docker-push.example.internal/platform/billing-api:2.4.0
docker push docker-push.example.internal/platform/billing-api:2.4.0
~~~

Không push vào hostname group/read. Nếu cùng một registry hostname phục vụ nhiều repository theo port/path, hãy dùng chính xác endpoint mà operator cung cấp.

Sau push, xác minh image có thể pull qua endpoint đọc:

~~~bash
docker pull docker-read.example.internal/platform/billing-api:2.4.0
~~~

Consumer chỉ được pull khi group chứa member hosted và quyền read cho phép.

### 8.4. Kiểm thử âm tính

Để chứng minh phân quyền:

| Test | Identity | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| A | Consumer | Pull image được phép | Thành công |
| B | Consumer | Push lên hosted | Bị từ chối |
| C | Publisher Billing | Push image thuộc namespace được giao | Thành công |
| D | Publisher Billing | Push vào repository/namespace ngoài phạm vi | Bị từ chối nếu quyền đã được giới hạn |
| E | Anonymous | Pull image private | Bị từ chối |
| F | Không login | GET /v2/ | Challenge hoặc phản hồi theo anonymous policy |

Chạy các test với account lab được cấp phép; không dùng tài khoản admin để thử quyền của consumer.

## 9. TLS, Docker daemon và reverse proxy

### 9.1. HTTPS là điều kiện quan trọng

Registry endpoint nên sử dụng HTTPS với certificate mà Docker daemon tin cậy. Docker CLI kết nối tới Docker daemon, và daemon là thành phần thực hiện network operations. Cài CA ở shell client nhưng daemon chạy trên host/VM/container khác có thể không giải quyết được trust.

Kiểm tra certificate bao phủ hostname registry; full chain có CA phù hợp; hostname trong Docker image reference khớp certificate; đồng hồ máy/runner không sai đáng kể; token realm hostname cũng có certificate được tin cậy; reverse proxy không trả certificate của một virtual host khác.

### 9.2. Docker daemon certificate trust

Trên Linux Docker Engine, CA cho registry nội bộ thường được cấu hình theo thư mục certificate dành riêng cho registry hostname/port, tùy cách cài Docker. Sau khi cài CA, kiểm tra Docker daemon đã nhận cấu hình mới theo quy trình vận hành nền tảng.

Không bật insecure-registries như một cách khắc phục mặc định. Nó làm suy yếu bảo vệ TLS và có thể khiến thông tin xác thực/image truyền qua kết nối không được xác minh. Nếu lab cô lập cần thử HTTP, phải giới hạn vào môi trường không chứa secret và không áp dụng cho production.

### 9.3. Reverse proxy phải giữ challenge và header

Nếu Nexus nằm sau Nginx/ingress/load balancer, proxy cần:

- Chuyển đúng Docker Registry API path tới đúng connector.
- Giữ các header authentication quan trọng như WWW-Authenticate và Authorization theo cấu hình an toàn.
- Không viết lại realm thành hostname nội bộ mà Docker client không truy cập được.
- Giữ scheme HTTPS đúng trong URL được Nexus công bố.
- Cho phép request body và upload lớn, timeout phù hợp với layer.
- Chuyển tiếp host/proto theo hướng dẫn Nexus và cấu hình ứng dụng.

Một lỗi thường gặp: UI Nexus chạy ở https://nexus.example.internal, nhưng challenge đưa client tới http://nexus-node:8081/... Docker client từ bên ngoài không truy cập được hostname/backend đó. Cần kiểm tra public base URL, connector/reverse proxy và thông tin host/proto được Nexus dùng để tạo challenge.

### 9.4. Port connector và hostname

Nexus Docker connector có thể gắn với port riêng cho từng repository. Reverse proxy có thể ánh xạ hostnames:

~~~text
docker-push.example.internal:443 -> Nexus Docker hosted connector
docker-read.example.internal:443 -> Nexus Docker group connector
~~~

Cổng backend là ví dụ; không coi 5001/5002 hoặc một port bất kỳ là mặc định. Operator cần cung cấp rõ external endpoint, mapping và certificate. Nếu Docker CLI dùng hostname có port khác 443, image reference và certificate phải phù hợp chính xác với hostname:port đó.

## 10. Token scope và quyền theo image namespace

### 10.1. Scope giới hạn repository/action

Ví dụ:

~~~text
repository:platform/billing-api:pull
repository:platform/billing-api:pull,push
~~~

Scope thực tế được tạo từ request và policy. Không yêu cầu publisher token với quyền rộng nếu CI chỉ publish một namespace. Việc giới hạn đến mức path cụ thể phụ thuộc khả năng privilege/repository của Nexus; nếu không hỗ trợ phân tách theo image path trong cùng repository như mong muốn, hãy tạo ranh giới repository hoặc danh tính phù hợp.

### 10.2. Docker image path khác Nexus repository name

Một Docker image reference:

~~~text
docker-push.example.internal/platform/billing-api:2.4.0
~~~

Trong đó hostname là registry endpoint; platform/billing-api là image repository path; 2.4.0 là tag. Nexus repository có thể tên docker-hosted. Ba khái niệm này không được nhập nhằng khi tạo role hoặc xem scope.

### 10.3. Tách quyền xóa

Xóa manifest/tag/image có thể ảnh hưởng các deployment đang tham chiếu. Không cấp quyền delete cho publisher chỉ vì cần push. Tách vai trò pull-only consumer, push-limited publisher, cleanup/operator được duyệt và Nexus administrator. Nếu tổ chức dùng cleanup task, kiểm tra task có thể xóa dữ liệu theo tag/tuổi/dung lượng thế nào. Quyền publish không đồng nghĩa quyền dọn repository.

## 11. Phân biệt Nexus Bearer Realm với upstream registry authentication

Một Docker proxy có thể lấy image từ Docker Hub hoặc private registry. Có hai luồng xác thực khác nhau:

~~~mermaid
flowchart LR
  D["Docker client"] -->|"Bearer token từ Nexus"| N["Nexus Docker proxy"]
  N -->|"Upstream token/auth nếu cần"| U["Docker Hub / private registry"]
~~~

**Luồng 1 — Client → Nexus:** Docker Bearer Token Realm giúp Nexus thực hiện challenge/token với Docker client. Tài khoản consumer/publisher được đánh giá qua Nexus security và privileges.

**Luồng 2 — Nexus → Upstream:** proxy có thể cần cấu hình upstream credentials, Docker Hub index hoặc xử lý token challenge của registry ngoài. Cấu hình này thuộc repository proxy/HTTP client theo format và phiên bản.

Bật Docker Bearer Token Realm **không tự cấp credential Docker Hub cho Nexus proxy**. Ngược lại, cấu hình upstream account đúng cũng không tự cho consumer đăng nhập được vào Docker endpoint Nexus.

### 11.1. Ví dụ Docker Hub proxy

~~~text
Nexus repository: docker-hub-proxy
Type:             docker / proxy
Upstream:         Docker Hub (cấu hình đúng theo mẫu Nexus version)
Consumer:         docker-read.example.internal
~~~

Docker Hub có cơ chế token, giới hạn pull và cấu hình index đặc thù. Hãy theo cấu hình Docker Hub proxy được phiên bản Nexus hỗ trợ, đo cache miss với image chưa có trong cache và kiểm tra quota/429. Không dùng request pull từ cache để kết luận upstream credential vẫn hợp lệ.

## 12. Troubleshooting: từ challenge đến manifest/layer

| Triệu chứng | Nguyên nhân cần kiểm tra | Bằng chứng |
| --- | --- | --- |
| GET /v2/ trả 401 + Bearer challenge | Có thể là challenge bình thường | WWW-Authenticate, realm/service/scope |
| Không có WWW-Authenticate phù hợp | Realm chưa active, proxy làm mất header hoặc sai endpoint | Security Realms, response trực tiếp và qua ingress |
| Token realm URL không truy cập được | Host/proto/path công bố sai, DNS/TLS hoặc reverse proxy | URL trong challenge, status/token-service log |
| docker login thất bại | Credential sai, realm/token service hoặc endpoint sai | Client output, challenge và Nexus auth log |
| Login được nhưng pull 403 | Identity thiếu pull privilege hoặc scope bị giới hạn | Role, repository privilege, token scope |
| Login được nhưng push 403 | Thiếu push privilege hoặc đang dùng endpoint/group sai | Hosted endpoint, publisher role |
| Pull 404 | Image path/tag sai, group thiếu member hoặc manifest không tồn tại | Browse, group members, manifest request |
| Push trả 404/405 | Sai Docker connector hoặc host route | Repository connector, proxy mapping |
| TLS certificate error | Docker daemon không trust CA hoặc hostname mismatch | Certificate chain, daemon trust config |
| /v2/ trả HTML/UI page | Trỏ hostname tới Nexus UI thay vì Docker connector | Reverse proxy route và connector |
| Token có nhưng request tiếp theo vẫn 401 | Token service/scope/service mismatch hoặc header không tới registry | Challenge và Authorization forwarding (không log token) |
| Upload layer timeout/413/502 | Body limit, buffering hoặc timeout proxy/backend | Ingress logs, request size, Nexus log |
| Cache hit pull được, cache miss thất bại | Nexus outbound/upstream auth, DNS/TLS hoặc rate limit | Proxy remote config và upstream response |
| Docker Hub 429 | Upstream rate limit/quota | Response header, tải đồng thời và upstream account |
| Consumer không login vẫn pull được image private | Anonymous read đang rộng hoặc endpoint khác | Anonymous role, test từ client sạch |
| Token realm hoạt động với hosted nhưng fail ở group | Scope/repository path hoặc endpoint group chưa đúng | Challenge theo từng hostname/repository |

Không dùng một mã HTTP để kết luận nguyên nhân. Một 401 tại registry có thể là challenge hợp lệ; một 403 ở token service khác với 403 khi tải manifest; một 404 có thể là sai tag hoặc group không chứa member.

### 12.1. Checklist điều tra theo lớp

1. **Endpoint:** hostname/port có trỏ Docker connector không?
2. **TLS:** Docker daemon và token realm có trust certificate không?
3. **Challenge:** response /v2/ có WWW-Authenticate hợp lệ không?
4. **Realm:** Docker Bearer Token Realm đã active và cấu hình đã lưu chưa?
5. **Token service:** URL realm có truy cập được và trả token cho identity thử không?
6. **Identity:** người dùng/service account được xác thực như mong đợi không?
7. **Scope:** token yêu cầu pull hay push trên đúng image repository?
8. **RBAC:** role có privilege phù hợp không?
9. **Repository:** hosted/proxy/group đang ở trạng thái Online, đúng members và connector không?
10. **Upstream:** nếu proxy cache miss, Nexus có kết nối được upstream không?
11. **Proxy:** reverse/forward proxy có giữ header, host/proto, body size và timeout phù hợp không?
12. **Client state:** Docker credential store có đang dùng account/token cũ không?

## 13. Quan sát log và bảo vệ dữ liệu xác thực

Khi điều tra authentication, log rất hữu ích nhưng có thể chứa dữ liệu nhạy cảm.

### 13.1. Dữ liệu nên ghi

| Dữ liệu | Có nên lưu? | Ghi chú |
| --- | --- | --- |
| Timestamp và request path | Có | Xác định thứ tự challenge/token/manifest |
| Repository/image path | Có theo chính sách | Phục vụ định tuyến và owner |
| HTTP status | Có | Phân loại lỗi |
| Username/service account identifier | Theo chính sách | Không ghi password |
| Token scope/action | Có thể ghi nếu không chứa token | Xác định pull/push |
| Bearer token đầy đủ | **Không** | Secret có thể bị dùng lại trong thời hạn |
| Password hoặc Authorization Basic header | **Không** | Bí mật xác thực |
| Certificate/host/proxy mapping | Có | Hữu ích điều tra TLS và route |
| Image digest/tag | Có | Truy vết artifact |

Không bật debug logging rộng trên production nếu chưa đánh giá rủi ro token/header bị ghi. Khi chia sẻ log, làm sạch giá trị Authorization, token, cookie và thông tin nhạy cảm.

### 13.2. Kiểm tra token mà không làm lộ token

Docker CLI là cách kiểm thử ưu tiên vì nó thực hiện challenge/token flow. Dùng docker login, docker pull, docker push và log đã được lọc. Nếu cần quan sát token endpoint, xem status, header không nhạy cảm và scope; không in response body hoặc token ra báo cáo nếu có nguy cơ lộ.

### 13.3. Credential rotation và thu hồi

Khi token hoặc account bị lộ:

1. Thu hồi hoặc đổi credential theo hệ thống danh tính/Nexus.
2. Xác định CI runners, developer machines và registry hosts bị ảnh hưởng.
3. Kiểm tra access logs với các request đáng ngờ.
4. Tạo lại secret ở secret manager và cập nhật pipeline.
5. Test pull/push với credential mới, xác nhận quyền đúng.
6. Xóa credential cũ khỏi Docker credential store theo quy trình được hỗ trợ.
7. Theo dõi lỗi 401/403 sau rotation để phát hiện client còn dùng credential cũ.

Token Bearer thường có thời hạn, nhưng thu hồi tài khoản hoặc đổi credential không nhất thiết vô hiệu hóa tức thời mọi token đang phát hành nếu cơ chế token còn hiệu lực theo TTL. Phải đánh giá thời hạn token và khả năng revoke/rotation của phiên bản Nexus, không giả định logout từ một máy đã xóa mọi token.

## 14. Vận hành production: backup, retention và availability

### 14.1. Docker endpoint là hợp đồng với workload

Hostname registry có thể xuất hiện trong Docker build/tag/push của CI; Kubernetes Deployment/StatefulSet image references; Kubernetes imagePullSecrets; Helm values, Kustomize manifests và GitOps repositories; Docker daemon trust configuration và allowlist mạng; secret store của runner/cluster.

Đổi hostname, port hoặc route token realm cần migration có kiểm soát. Nếu token challenge công bố hostname cũ, chỉ cập nhật image reference mà không sửa reverse proxy/base URL vẫn có thể làm login/pull thất bại.

### 14.2. Retention và manifest digest

Tag như 2.4.0 có thể được tham chiếu bởi deployment. Không dọn image/tag chỉ vì không có pull gần đây; cân nhắc workload còn chạy, rollback, release support và yêu cầu audit.

Đối với môi trường production, pin image digest có thể giúp chỉ định manifest cụ thể:

~~~text
docker-read.example.internal/platform/billing-api@sha256:<manifest-digest>
~~~

<manifest-digest> là placeholder cần thay bằng giá trị đã xác minh. Cần giữ retention cho digest được tham chiếu và đảm bảo consumer vẫn có quyền kéo image đó.

### 14.3. Backup và restore

Kế hoạch backup Nexus cần xét tính nhất quán giữa **database/metadata, blob store và cấu hình repository/security** theo phiên bản và mô hình triển khai. Docker image cần kiểm tra manifest và layer, không chỉ tên/tag trên UI.

Sau restore:

- Docker hosted/group/proxy và connector được cấu hình đúng.
- Security Realm và identity integration được khôi phục theo kế hoạch.
- Challenge realm/service trỏ hostname có thể truy cập từ client.
- TLS certificate hợp lệ cho registry và token service.
- Consumer có thể pull digest thử nghiệm.
- Publisher có thể push image lab đúng hosted nếu đó là phạm vi kiểm thử.
- Quyền anonymous, pull, push và delete đúng như chính sách.

Restore test không cần thực hiện bằng cách publish image production mới; dùng image thử nghiệm và account có phạm vi rõ.

## 15. Bài thực hành: kiểm tra Docker Bearer Token Realm end-to-end

### 15.1. Bối cảnh lab

Một Nexus lab có:

~~~text
docker-hosted : Docker / hosted
docker-proxy  : Docker / proxy
docker-group  : Docker / group
~~~

Endpoint được công bố:

~~~text
docker-push.example.internal -> docker-hosted connector
docker-read.example.internal -> docker-group connector
~~~

Có hai identity:

~~~text
ci-billing-publisher : push vào hosted được giao
billing-consumer     : pull từ group
~~~

Hãy xác nhận Docker Bearer Token Realm đã được cấu hình active theo hướng dẫn phiên bản Nexus và certificate của registry/token realm được Docker daemon tin cậy.

### 15.2. Phần A — Quan sát challenge

Từ môi trường client được cấp quyền:

~~~bash
curl -sS -D - -o /dev/null https://docker-read.example.internal/v2/
~~~

Ghi HTTP status; có hay không WWW-Authenticate; scheme Bearer nếu có; host/path của realm; service và scope (không ghi token/secret); TLS certificate và hostname.

Giải thích vì sao 401 ban đầu có thể là challenge bình thường.

### 15.3. Phần B — Kiểm thử pull

Với consumer:

~~~bash
docker login docker-read.example.internal
docker pull docker-read.example.internal/platform/billing-api:2.4.0
~~~

Kiểm tra image được pull từ endpoint đúng. Nếu anonymous access được bật, thực hiện thêm phép thử từ Docker credential store sạch để xác định endpoint có thực sự yêu cầu login hay không.

### 15.4. Phần C — Kiểm thử push và negative test

Với publisher:

~~~bash
docker login docker-push.example.internal
docker tag billing-api:2.4.0 docker-push.example.internal/platform/billing-api:2.4.0
docker push docker-push.example.internal/platform/billing-api:2.4.0
~~~

Sau đó thử theo ma trận:

| Identity | Pull từ group | Push hosted |
| --- | --- | --- |
| billing-consumer | Thành công | Bị từ chối |
| ci-billing-publisher | Theo quyền đã cấp | Thành công trong namespace được giao |
| Anonymous | Theo anonymous policy | Bị từ chối |
| Publisher không liên quan | Theo read policy | Không được push ra ngoài phạm vi |

Không cấp quyền cao để làm cho test chạy. Nếu một negative test thành công ngoài ý muốn, sửa role/privilege trong lab và lặp lại.

### 15.5. Phần D — Mô phỏng lỗi an toàn

Trong lab, phân tích từng trường hợp:

1. Realm chưa active: quan sát challenge khác kỳ vọng hoặc flow token thất bại.
2. Token realm hostname sai: client nhận URL không truy cập được.
3. TLS CA chưa trust: Docker daemon từ chối HTTPS tới registry hoặc token service.
4. Consumer thiếu pull privilege: token/scope hoặc manifest request bị từ chối.
5. Publisher thiếu push privilege: login có thể thành công nhưng upload bị từ chối.
6. Reverse proxy mất header: challenge/token flow không hoàn tất.
7. Hosted/group connector nhầm: /v2/ trả HTML UI hoặc route sai.
8. Anonymous read quá rộng: pull image private không cần login.
9. Upstream Docker proxy lỗi: cached image pull thành công nhưng image chưa cache thất bại.

Không tắt TLS, mở anonymous read hoặc bật admin để khắc phục thử trên production.

### 15.6. Mẫu phiếu bằng chứng

~~~text
Nexus version:
Docker client/daemon version:
Registry endpoint:
Nexus repository name/type:
Connector or reverse-proxy route:
Docker Bearer Token Realm active:
GET /v2/ status:
WWW-Authenticate scheme:
Token realm hostname/path (không ghi token):
TLS issuer/hostname verification:
Test identity/role:
Requested action/scope:
docker login result:
docker pull/push result:
Manifest digest:
Nexus/auth log evidence (đã lọc secret):
Root cause:
Corrective change:
Retest result:
Reviewer/owner:
~~~

### 15.7. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Đúng Docker endpoint | Registry V2 /v2/ tới connector/group đã công bố |
| Realm đã active | Security Realms và challenge thực tế |
| Bearer challenge hợp lệ | WWW-Authenticate có realm/service/scope phù hợp |
| Token service truy cập được | DNS, TLS và phản hồi auth hợp lệ |
| Identity được nhận diện | Consumer/publisher login theo chính sách |
| Scope đúng | Pull và push chỉ cấp action cần thiết |
| RBAC đúng | Consumer không push, publisher không admin/delete tùy tiện |
| HTTPS hợp lệ | Docker daemon tin certificate của registry/token realm |
| Reverse proxy đúng | Giữ host/proto/header và route API V2 |
| Hosted/group tách rõ | Push vào hosted, pull qua endpoint đọc |
| Upstream auth tách biệt | Client→Nexus và Nexus→upstream không dùng nhầm credential |
| Log không lộ secret | Không ghi Bearer token/password/Authorization |
| Có phương án rotation | Owner, secret manager và thu hồi credential |
| Restore test | Realm/connector/certificate/image digest hoạt động sau khôi phục |

## 16. Câu hỏi tự đánh giá

1. Vì sao Docker Registry có thể trả 401 ở request GET /v2/ mà chưa chắc đó là lỗi?
2. WWW-Authenticate: Bearer cho client những thông tin nào?
3. Docker Bearer Token Realm trong Nexus có vai trò gì so với LDAP hoặc user database?
4. Sự khác nhau giữa credential dùng ở docker login và Bearer token cấp sau challenge là gì?
5. Vì sao user có thể pull image nhưng không push được dù docker login thành công?
6. Tại sao token scope phải giới hạn repository và action?
7. Nếu UI Nexus mở được nhưng Docker /v2/ trả HTML, cần kiểm tra thành phần nào?
8. Vì sao Docker daemon có thể không trust CA dù trình duyệt trên máy developer mở HTTPS bình thường?
9. Docker Bearer Token Realm có tự cấp credential cho Nexus Docker proxy truy cập Docker Hub không?
10. Làm thế nào nhận ra anonymous read đang cho phép pull một image vốn được coi là private?
11. Nếu reverse proxy viết lại realm thành hostname backend nội bộ, client bên ngoài sẽ gặp vấn đề gì?
12. Sau khi thay đổi security realm, những luồng nào cần kiểm chứng để tránh ảnh hưởng Maven/npm hoặc user authentication?

**Tiêu chí hoàn thành:** người học giải thích được Docker Registry V2 Bearer challenge, kiểm tra và cấu hình Docker Bearer Token Realm theo phiên bản Nexus, phân quyền pull/push tối thiểu, xác minh TLS/connector/reverse proxy, và chứng minh end-to-end bằng Docker CLI cùng bằng chứng challenge/log mà không làm lộ token.
