# Kiểm soát kết nối ra ngoài theo nhu cầu bản dựng

Trong module `DEVSECOPS_PIPELINE_SECURITY`, runner và container build thường cần kết nối ra ngoài để lấy source, tải dependency, truy cập registry, gửi kết quả scan hoặc gọi dịch vụ phát hành. Mỗi kết nối là một đường dữ liệu đi qua ranh giới mạng. Nếu mọi job đều được truy cập Internet và mạng nội bộ không giới hạn, mã độc trong pull request, dependency bị xâm nhập hoặc script build bị chiếm quyền có thể gửi dữ liệu ra ngoài, tải thêm công cụ không được kiểm soát hoặc dò tìm tài nguyên nội bộ.

Kiểm soát kết nối ra ngoài (egress control) giới hạn nơi một job được phép kết nối, giao thức được phép dùng và thời điểm kết nối được mở. Chính sách cần dựa trên nhu cầu thật của từng loại job: job kiểm thử pull request có thể chỉ cần truy cập package mirror; job phát hành có thể cần registry và dịch vụ ký; job triển khai có thể cần một API nội bộ cụ thể. Không nên cấp quyền mạng rộng cho toàn bộ pipeline chỉ vì một bước cần tải dependency.

Nguyên tắc cốt lõi là **mặc định từ chối, chỉ cho phép đích và giao thức đã được xác định, phân quyền theo job và kiểm tra lưu lượng thực tế**. Egress control giúp giảm khả năng exfiltration và lateral movement, nhưng phải đi cùng secret isolation, runner isolation, xác minh TLS, pin dependency và kiểm soát danh tính ở hệ thống đích.

## 1. Xem egress là một ranh giới bảo mật

Egress là lưu lượng khởi tạo từ runner, container hoặc workload bên trong môi trường build đi tới một đích bên ngoài phạm vi mạng đó. Đích có thể là Internet công cộng, SaaS, package registry, cloud API, dịch vụ nội bộ hoặc một subnet khác trong cùng VPC.

Một job có quyền kết nối mạng có thể:

- Tải dependency, compiler, base image và công cụ build.
- Gửi source, log, artifact, biến môi trường hoặc secret tới endpoint bên ngoài.
- Truy cập metadata service hoặc API nội bộ nếu định tuyến và firewall cho phép.
- Tải script hoặc binary mới trong lúc build, làm thay đổi nội dung thực thi ngoài những gì đã review.
- Giao tiếp với command-and-control server nếu mã độc đã chạy trên runner.
- Thăm dò port, hostname và dịch vụ nội bộ để tìm đường di chuyển ngang.

Do đó, việc một lệnh `npm ci`, `pip install` hoặc `docker pull` cần Internet không có nghĩa mọi process trong job cần quyền Internet. Cần xác định từng destination và giới hạn theo bước/job nếu nền tảng hỗ trợ.

### Phân biệt inbound và outbound

- **Inbound:** kết nối từ bên ngoài vào runner hoặc dịch vụ build. Cần kiểm soát listener, webhook, agent endpoint và remote administration.
- **Outbound/egress:** kết nối do job tạo ra tới registry, API hoặc Internet. Cần kiểm soát DNS, IP/hostname, port, protocol và dữ liệu gửi đi.
- **East-west:** kết nối giữa runner, container, service trong cùng mạng hoặc giữa các subnet. Cần giới hạn tương tự egress Internet vì đây là đường lateral movement.

Một firewall chỉ chặn inbound nhưng cho phép outbound toàn bộ không bảo vệ được dữ liệu khi mã độc đã thực thi bên trong runner. Một proxy chỉ ghi log nhưng không chặn kết nối trực tiếp cũng không tạo được enforcement.

## 2. Lập danh mục nhu cầu kết nối theo job

Trước khi viết firewall rule, lập inventory các kết nối mà mỗi job thực sự cần. Danh mục nên dựa trên log từ một lần chạy đại diện, tài liệu chính thức của dịch vụ và phân tích dependency; không suy đoán dựa trên một danh sách domain chung.

Với mỗi destination, ghi:

- Tên dịch vụ và mục đích nghiệp vụ.
- Hostname/FQDN, IP range nếu thực sự ổn định, port và protocol.
- Job/workflow nào cần kết nối và trong giai đoạn nào.
- Hướng lưu lượng, dữ liệu gửi/nhận và loại credential được sử dụng.
- Cách xác minh TLS/certificate và danh tính endpoint.
- Owner nội bộ, owner dịch vụ và thời hạn rà soát.
- Hành vi dự kiến khi endpoint không khả dụng: fail, retry có giới hạn hay chuyển sang mirror.

| Nhóm destination | Ví dụ nhu cầu | Job có thể cần |
|---|---|---|
| Source control | Checkout source, tải submodule | Checkout/build/test |
| Package registry | npm, PyPI mirror, Maven repository, NuGet feed | Dependency install |
| Container registry | Pull base image, push image ứng viên | Build/publish |
| Tool distribution | Tải compiler hoặc scanner đã pin | Provisioning/tool setup |
| Identity provider | Đổi OIDC token lấy session ngắn hạn | Publish/deploy |
| Artifact storage | Upload/download artifact theo digest | Build/promote/deploy |
| Security service | Gửi kết quả scan, lấy policy hoặc advisory | Scan/compliance |
| Deployment API | Kubernetes API, cloud control plane, release service | Deploy |
| Observability | Log, metrics, trace hoặc audit endpoint | Các job được phép gửi telemetry |

Không cấp một rule chung cho tất cả nhóm. Ví dụ job test có thể cần package mirror nhưng không cần cloud control plane; job deploy có thể cần cloud API nhưng không cần truy cập public package registry nếu artifact đã được tạo trước đó.

### Thu thập baseline lưu lượng

Trong môi trường thử nghiệm, ghi nhận DNS query, kết nối TCP/UDP, destination, process/container và thời điểm. Kết hợp firewall/proxy log với log của runner và build tool để phân biệt kết nối cần thiết với telemetry tùy chọn hoặc endpoint bất ngờ. Baseline cần được lấy từ build thành công và build thất bại, vì một số dependency chỉ được tải trong nhánh platform hoặc khi cache miss.

Không tự động biến mọi destination từng được gọi thành allowlist. Một dependency độc hại cũng có thể tạo lưu lượng trong lúc baseline. Đối chiếu từng hostname với nguồn phát hành, tài liệu nhà cung cấp, package lockfile và mục đích cụ thể trước khi phê duyệt.

## 3. Áp dụng deny-by-default và quyền theo job

Chính sách egress nên mặc định từ chối mọi kết nối không được khai báo. Mở quyền theo job hoặc nhóm job có cùng mức tin cậy và nhu cầu mạng.

| Loại job | Quyền mạng phù hợp | Đích thường không cần |
|---|---|---|
| Pull request từ fork | Package mirror đã kiểm soát; dịch vụ test tối thiểu | Mạng nội bộ, metadata service, production API, registry ghi |
| Pull request nội bộ chưa merge | Tương tự job không tin cậy; không có secret nhạy cảm | Cloud control plane và endpoint quản trị |
| Build/test trên branch feature | Source control, package mirror, dịch vụ test cần thiết | Production API, registry phát hành |
| Scan/security analysis | Source, vulnerability database/mirror, scanner service đã phê duyệt | Credential publish/deploy và mạng quản trị không cần thiết |
| Build release | Dependency mirror, base image registry, artifact store ứng viên | Endpoint tùy ý và mạng production runtime |
| Publish/sign | Artifact registry, signing service/KMS và audit endpoint | Public Internet tổng quát |
| Deploy | Identity provider, cloud API hoặc cluster API cụ thể, artifact store | Package registry công cộng nếu không cần build |

### Tách job theo nhu cầu mạng

Nếu một workflow có nhiều bước với nhu cầu khác nhau, tách thành job riêng và truyền artifact đã xác minh qua kênh được kiểm soát. Ví dụ, job build tải dependency trong vùng egress giới hạn; job ký chỉ truy cập signing service; job deploy chỉ truy cập cloud API và artifact registry. Không để tất cả step dùng chung một runner có toàn bộ credential và network access.

### Egress policy không thay thế permission

Cho phép kết nối tới cloud API không đồng nghĩa job được phép thay đổi mọi resource. Cloud IAM, service account và API authorization vẫn phải giới hạn hành động. Ngược lại, role IAM read-only cũng không ngăn process gửi source hoặc secret ra một endpoint công cộng. Cần cả network policy lẫn identity/permission policy.

## 4. Kiến trúc kiểm soát mạng cho runner

Có thể thực thi egress bằng nhiều lớp: firewall ở subnet/VPC, security group, network policy của Kubernetes, egress gateway, proxy có xác thực, DNS policy và host firewall. Các lớp nên bổ trợ nhau để job không thể bypass chỉ bằng cách bỏ cấu hình proxy.

```mermaid
flowchart LR
    A[Job / container] --> B[Host hoặc pod policy]
    B --> C{Destination được phép?}
    C -->|Không| D[Drop và ghi audit]
    C -->|Có| E[Egress gateway / proxy]
    E --> F[TLS và hostname validation]
    F --> G[Registry / SaaS / API đã allowlist]
    E --> H[Private endpoint / dịch vụ nội bộ]
    H --> I[API authorization và audit]
```

Các lựa chọn kiến trúc:

- **Subnet riêng cho runner:** đặt runner trong subnet không có route trực tiếp tới mạng nhạy cảm; chỉ đi qua firewall/egress gateway.
- **Proxy bắt buộc:** chỉ cho phép runner kết nối tới proxy; proxy áp dụng allowlist hostname, port, TLS policy và ghi log.
- **Egress gateway:** tập trung quản lý route và policy cho nhiều runner/pod; tách gateway theo trust class.
- **Network policy ở pod/container:** giới hạn kết nối từ workload tới DNS, registry mirror và dịch vụ cần thiết.
- **Private endpoint:** truy cập registry, object storage hoặc cloud API qua mạng riêng khi nhà cung cấp hỗ trợ.
- **Host firewall:** lớp bổ sung để ngăn process bypass proxy hoặc truy cập metadata/local network.

Không nên đặt runner không tin cậy trong cùng subnet hoặc security group với controller, database, secret manager và production cluster. Nếu runner cần truy cập dịch vụ nội bộ, dùng endpoint riêng, identity riêng và route hẹp.

## 5. Dùng proxy egress có kiểm soát

Proxy giúp tập trung policy và audit hostname/destination. Runner có thể được cấu hình `HTTP_PROXY`, `HTTPS_PROXY` và `NO_PROXY` hoặc cấu hình riêng theo công cụ. Tuy nhiên, biến môi trường proxy chỉ là cấu hình cho ứng dụng; process có thể bỏ qua hoặc tự mở socket trực tiếp nếu firewall vẫn cho phép.

Ví dụ cấu hình biến môi trường ở cấp job:

```yaml
jobs:
  dependency-build:
    runs-on: self-hosted
    env:
      HTTP_PROXY: http://egress-proxy.internal:3128
      HTTPS_PROXY: http://egress-proxy.internal:3128
      NO_PROXY: localhost,127.0.0.1,.svc,.cluster.local,registry.internal
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: npm ci
      - run: npm test
```

Đây là ví dụ cấu hình client; `<FULL_COMMIT_SHA>` cần thay bằng commit đã xác minh. Firewall của subnet/host vẫn phải chặn direct egress và chỉ cho phép kết nối tới proxy cùng các private endpoint được phê duyệt. Kiểm tra `NO_PROXY` cẩn thận vì một entry quá rộng có thể cho phép ứng dụng bỏ proxy khi truy cập một domain hoặc subnet ngoài ý muốn.

### Proxy có xác thực và phân tách policy

- Dùng credential proxy ngắn hạn hoặc workload identity; không nhúng password vào URL, workflow hoặc image.
- Xác thực runner/job theo identity riêng; không dùng một credential proxy toàn tổ chức nếu có thể tránh.
- Tách policy cho PR không tin cậy, build trusted, publish và deploy.
- Ghi log destination, job/run ID, policy decision, byte count và kết quả kết nối; tránh log header/body có secret.
- Chặn CONNECT tới port tùy ý; chỉ cho phép port cần thiết như HTTPS qua cổng proxy được quản lý.
- Không cho phép runner sửa cấu hình proxy hoặc CA trust store trong job có quyền cao.

Proxy không nên giải mã TLS tùy tiện nếu chưa có thiết kế bảo vệ private key, dữ liệu nhạy cảm và trust store. Nếu dùng TLS inspection, quản lý CA nội bộ, phân quyền truy cập log và xử lý certificate pinning/ứng dụng không tương thích theo policy.

## 6. Thiết kế allowlist hostname và DNS

Allowlist nên chỉ rõ FQDN hoặc domain cần thiết. Wildcard rộng như `*.com`, `*.cloudprovider.com` hoặc toàn bộ domain của một SaaS có thể mở nhiều dịch vụ không liên quan. Một hostname có thể phục vụ nhiều tenant hoặc endpoint khác nhau; cần xác định chính xác API mà job dùng.

Các nguyên tắc:

- Ưu tiên hostname cụ thể theo tài liệu nhà cung cấp thay vì toàn bộ domain cấp cao.
- Ghi port và protocol; không mặc định mọi port của host đều được phép.
- Kiểm tra CNAME, redirect và domain tải artifact phụ trợ; chỉ thêm đích đã xác minh.
- Phân biệt endpoint công khai, private endpoint, endpoint regional và endpoint quản trị.
- Hạn chế wildcard; nếu buộc phải dùng, nêu lý do, phạm vi, owner và ngày hết hạn.
- Rà soát DNS resolution và thay đổi IP; không dựa vào một IP tĩnh nếu nhà cung cấp dùng CDN hoặc IP động.
- Chặn DNS resolver ngoài resolver được quản lý; ghi nhận truy vấn bất thường.

### DNS filtering và giới hạn của IP allowlist

Một dịch vụ có thể trả về nhiều IP theo vùng, CDN hoặc thời điểm. IP allowlist tĩnh dễ gây gián đoạn và có thể mở nhầm tenant nếu IP dùng chung. Domain-aware proxy hoặc egress gateway có khả năng kiểm tra hostname thường phù hợp hơn cho dịch vụ dùng IP động.

DNS allowlist không tự chặn kết nối tới IP đã biết nếu runner có thể bỏ qua DNS và dùng địa chỉ trực tiếp. Kết hợp policy DNS với firewall/route để chặn egress trực tiếp không được phép. Chặn DNS-over-HTTPS hoặc resolver tùy ý nếu policy yêu cầu quan sát DNS; chỉ mở endpoint DoH đã được phê duyệt khi thực sự cần.

Không giả định DNS query thành công có nghĩa TLS endpoint đáng tin. Ứng dụng vẫn phải xác minh certificate, hostname và issuer theo chuẩn.

## 7. Bảo vệ TLS và xác minh endpoint

Egress allowlist xác định nơi được phép kết nối; TLS xác minh danh tính endpoint và bảo vệ dữ liệu trên đường truyền. Hai kiểm soát cần đi cùng nhau.

- Bật xác minh certificate chain và hostname trong mọi client.
- Không dùng `curl -k`, `--insecure`, `NODE_TLS_REJECT_UNAUTHORIZED=0` hoặc tắt certificate verification để xử lý lỗi tạm thời.
- Quản lý CA nội bộ qua runner image hoặc trust store được kiểm soát; không tải CA từ nguồn tùy ý trong job.
- Dùng TLS version/cipher suite theo baseline tổ chức và yêu cầu dịch vụ.
- Nếu cần mTLS, cấp certificate ngắn hạn và chỉ cho job cần thiết; không chia sẻ private key giữa trust domain.
- Theo dõi certificate expiration, rotation và thay đổi endpoint.
- Không ghi authorization header, cookie, token hoặc URL có credential vào proxy log.

Certificate pinning có thể tăng ràng buộc nhưng tạo chi phí vận hành khi certificate/key rotation. Chỉ áp dụng khi có quy trình cập nhật pin, nhiều key dự phòng và kiểm thử failover. Với phần lớn dịch vụ web, xác minh TLS chuẩn cùng trust store được quản lý và endpoint allowlist là nền tảng cần thiết.

## 8. Tách egress cho pull request và mã không tin cậy

Pull request từ fork có thể chứa script cài đặt, test, Dockerfile và build hook tùy ý. Nếu runner có Internet rộng, mã đó có thể gửi source, environment hoặc dữ liệu runner ra ngoài. Nếu runner có route tới mạng nội bộ, nó có thể thăm dò dịch vụ riêng.

Với job xử lý source chưa review:

- Dùng runner ephemeral, không có credential production và không dùng chung volume/cache với release.
- Mặc định chặn egress Internet; nếu cần dependency, chỉ mở package mirror đã kiểm soát.
- Chặn route tới VPC nội bộ, metadata service, control plane và subnet quản trị.
- Không cấp proxy credential dùng chung có quyền truy cập mọi domain.
- Giới hạn DNS và chỉ cho phép resolver đã quản lý.
- Không cho job PR ghi vào cache, registry hoặc artifact namespace mà release tin cậy sử dụng.
- Nếu test cần dịch vụ ngoài, dùng mock, sandbox hoặc endpoint test riêng với dữ liệu giả.

Một số job cần truy cập public registry để cài dependency. Có thể dùng mirror/proxy nội bộ tải dependency đã pin và scan; job PR chỉ được đọc mirror, không được publish hoặc thay đổi cache trusted. Nếu không thể xác định đầy đủ nhu cầu mạng, cân nhắc chạy test không có Internet hoặc yêu cầu review trước khi cấp ngoại lệ.

### Không để job không tin cậy tự thay policy

Không lấy allowlist từ file trong pull request rồi áp dụng ngay cho chính job đó. Người gửi có thể thêm hostname tùy ý vào danh sách. Policy egress phải đến từ cấu hình quản trị hoặc repository/path được bảo vệ, được review độc lập và áp dụng ở lớp mạng bên ngoài runner.

## 9. Kiểm soát truy cập package và container registry

Package registry và container registry thường là các đích cần thiết nhất trong build. Dùng mirror/proxy nội bộ giúp kiểm soát nguồn, cache và lưu lượng.

### Package registry

- Khóa version bằng lockfile và dùng chế độ cài đặt tái lập.
- Cấu hình scope/namespace để package nội bộ chỉ được lấy từ registry đúng.
- Dùng read-only token cho job cài dependency; tách publish token khỏi build/test.
- Giới hạn package registry credential theo project/package và thời hạn.
- Kiểm tra integrity/checksum/signature nếu hệ sinh thái hỗ trợ.
- Ghi nhận package name, version, registry và digest trong SBOM hoặc build metadata.
- Không cho script dependency có quyền mạng rộng nếu không cần; cài dependency trong job không có secret nhạy cảm.

### Container registry

- Dùng registry đầy đủ và image digest thay vì tag mutable.
- Cho phép pull từ registry/base image mirror đã phê duyệt.
- Tách credential pull và push; job build không cần quyền xóa hoặc ghi đè image phát hành.
- Chỉ cấp quyền push cho job phát hành đã qua gate.
- Hạn chế registry egress theo repository/namespace nếu proxy hỗ trợ.
- Xác minh chữ ký/provenance và digest trước khi promote/deploy.

### Không cho build tải tùy ý

Tránh script `curl URL | sh`, `wget latest` hoặc package cài từ Git branch không pin. Nếu cần tải binary, dùng URL/version cố định, xác minh checksum/chữ ký và lưu nguồn vào mirror nội bộ. TLS không thay thế xác minh nội dung.

## 10. Giới hạn truy cập cloud metadata và control plane

Runner trong cloud có thể chạy trên VM, node hoặc pod có metadata service. Nếu job không tin cậy truy cập được metadata endpoint, nó có thể lấy thông tin instance hoặc credential của node tùy cấu hình. Tương tự, route tới Kubernetes API, database, secret manager hoặc quản trị VPC có thể tạo đường lateral movement.

Các biện pháp:

- Chặn metadata endpoint khỏi job không cần; dùng firewall/host policy và cấu hình metadata service theo baseline cloud.
- Ưu tiên workload identity/OIDC với audience và trust policy hẹp thay cho credential gắn với instance có quyền rộng.
- Nếu cần metadata service, chỉ cho job tin cậy và giới hạn credential scope; bật cơ chế bảo vệ metadata theo yêu cầu cloud provider.
- Chặn subnet quản trị, control plane, database và production network khỏi runner test.
- Dùng private endpoint cụ thể cho dịch vụ cần thiết thay vì mở toàn bộ VPC.
- Giới hạn Kubernetes API theo cluster, namespace, verb và service account.
- Không để runner truy cập Docker daemon hoặc host control socket từ job không tin cậy.

Địa chỉ metadata và cách bảo vệ khác nhau theo cloud provider, OS và network mode. Xác minh chính xác endpoint trong môi trường của tổ chức; không dựa vào một rule chung cho mọi nền tảng.

## 11. Kiểm soát egress trong container và Kubernetes

Container không tự động tạo ranh giới egress an toàn. Container thường dùng network namespace/bridge của host và có thể đi theo route, DNS và firewall của node. Nếu runner cho phép Docker socket, job có thể tạo container khác hoặc thay đổi network mode.

### Nguyên tắc cho container build

- Dùng network mode hạn chế; chỉ mở mạng trong bước cần tải dependency.
- Tách build stage tải dependency khỏi stage chạy test/mã không tin cậy nếu có thể.
- Dùng BuildKit secret mount cho credential cần thiết; không lưu token trong image layer.
- Hạn chế `--network=host`, privileged container và mount host socket.
- Pin base image bằng digest và xác minh nguồn registry.
- Chặn container kết nối metadata service, host network và subnet nội bộ ngoài policy.
- Tách network của build/test khỏi publish/deploy.

### Kubernetes NetworkPolicy

Kubernetes NetworkPolicy có thể áp dụng default-deny egress cho pod runner rồi mở các luồng cần thiết. Khả năng thực thi phụ thuộc CNI plugin; policy không có tác dụng nếu CNI không hỗ trợ NetworkPolicy.

Ví dụ policy chặn egress mặc định cho pod có label `ci-job: untrusted`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: untrusted-ci-default-deny-egress
  namespace: ci-runners
spec:
  podSelector:
    matchLabels:
      ci-job: untrusted
  policyTypes:
    - Egress
  egress: []
```

Để job truy cập DNS hoặc registry, tạo rule riêng với selector và port cụ thể. Ví dụ DNS tới pod CoreDNS cần dùng namespace/pod label đúng với cluster:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: untrusted-ci-allow-dns
  namespace: ci-runners
spec:
  podSelector:
    matchLabels:
      ci-job: untrusted
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

Label CoreDNS và cách DNS service được triển khai có thể khác giữa cluster; phải kiểm tra selector thực tế. NetworkPolicy chuẩn không cung cấp allowlist FQDN phổ quát cho mọi CNI. Để cho phép hostname Internet, dùng egress gateway/proxy hoặc tính năng FQDN policy của CNI đã chọn. Không thay bằng rule cho toàn bộ CIDR Internet.

### Docker và BuildKit

BuildKit hỗ trợ cấu hình network theo từng build step trong một số chế độ. Bước không cần mạng có thể dùng `--network=none` hoặc tùy chọn tương ứng của Dockerfile; bước tải dependency dùng mạng được giới hạn. Cần kiểm tra phiên bản builder và semantics thực tế. Tắt mạng ở một bước không bảo vệ các bước khác nếu container vẫn có route rộng.

## 12. GitHub-hosted, self-hosted và runner trong VPC

Khả năng kiểm soát egress phụ thuộc loại runner:

| Loại runner | Đặc điểm | Hướng kiểm soát |
|---|---|---|
| GitHub-hosted standard | Hạ tầng do nền tảng quản lý; địa chỉ outbound có thể thay đổi theo vùng/dải công bố | Dùng runner/network option có static IP hoặc private networking khi yêu cầu allowlist; không giả định IP cố định |
| Larger runner có static IP | Có thể cung cấp dải outbound ổn định tùy cấu hình/gói | Kết hợp allowlist ở đích và quyền job; cập nhật dải IP theo nền tảng |
| Self-hosted trong VPC | Tổ chức kiểm soát subnet, route, firewall và proxy | Tách subnet/pool theo trust class, default deny và runner ephemeral |
| Kubernetes runner | Pod có thể có policy egress riêng | NetworkPolicy/CNI egress gateway, service account riêng và node isolation |
| Runner trên máy lâu dài | Có thể tồn tại cache, process và credential giữa job | Tách user/workspace, cleanup và tái tạo host; tránh job không tin cậy |

GitHub-hosted runner tiêu chuẩn không tự cung cấp một firewall tùy chỉnh theo từng job trong workflow YAML. Nếu tổ chức cần egress allowlist nghiêm ngặt, chọn mô hình runner hoặc tính năng networking phù hợp, hoặc đưa build vào hạ tầng do tổ chức quản lý. Với self-hosted runner, cần chịu trách nhiệm cập nhật OS, bảo vệ agent, cô lập job và hủy máy sau lần chạy nhạy cảm.

## 13. Tránh bypass policy qua giao thức và đường mạng khác

Một policy chỉ cho phép HTTPS qua proxy có thể bị bypass nếu runner vẫn có thể kết nối trực tiếp qua IPv6, UDP, port khác hoặc resolver tùy ý.

Kiểm tra các đường bypass:

- IPv4 và IPv6: firewall phải áp dụng cho cả hai stack nếu runner bật IPv6.
- DNS: chặn resolver ngoài danh sách; xem xét DNS-over-HTTPS/DoT nếu cần kiểm soát.
- Proxy bypass: chặn direct egress ở network layer, không chỉ đặt `HTTP_PROXY`.
- Alternate ports: giới hạn TCP/UDP port; không mở toàn bộ outbound chỉ vì một dịch vụ dùng port đặc biệt.
- Redirect/CDN: xác minh hostname phụ và endpoint tải artifact sau redirect.
- Tunneling: phát hiện SSH tunnel, VPN, SOCKS proxy, WebSocket hoặc QUIC nếu không được phép.
- Metadata/local endpoints: chặn địa chỉ link-local, loopback/host gateway và subnet nội bộ theo topology.
- Container network mode: ngăn job không tin cậy dùng host network hoặc privileged container.
- User-defined resolver: kiểm soát file resolver, proxy setting và cấu hình ứng dụng.

Không chặn tùy tiện mọi UDP hoặc QUIC nếu một dependency hợp lệ cần giao thức đó; hãy xác định nhu cầu, kiểm tra rủi ro và phê duyệt có phạm vi. Mục tiêu là policy tường minh, không phải một danh sách port mặc định áp dụng không xét môi trường.

## 14. Quản lý ngoại lệ và thay đổi dependency

Một dependency mới có thể yêu cầu hostname hoặc port chưa có trong allowlist. Không mở rộng egress ngay trên production runner chỉ để sửa lỗi build.

Quy trình ngoại lệ:

1. Người yêu cầu nêu job, package/service, hostname, port, protocol và lý do nghiệp vụ.
2. Xác minh nguồn chính thức, owner, TLS certificate, registry/release và dữ liệu trao đổi.
3. Kiểm tra có thể dùng mirror nội bộ hoặc private endpoint thay thế không.
4. Đánh giá trust class, secret có mặt và tác động nếu endpoint bị chiếm.
5. Tạo rule giới hạn theo job/subnet/proxy policy, có owner và thời hạn.
6. Test cả kết nối được phép và kết nối ngoài phạm vi; ghi log policy decision.
7. Rà soát ngoại lệ khi dependency bỏ dùng, đổi hostname hoặc hết hạn.

Không cho phép toàn bộ domain chỉ vì một package dùng một subdomain. Không giữ ngoại lệ vĩnh viễn nếu dependency đã chuyển sang mirror hoặc endpoint khác.

## 15. Kiểm thử egress policy

Kiểm thử cần chứng minh các destination hợp lệ hoạt động và destination không hợp lệ bị chặn. Chạy test trên runner cùng loại, subnet và network policy với môi trường thật.

| Tình huống | Kết quả mong đợi |
|---|---|
| Pull package từ mirror đã allowlist | Thành công qua proxy/private endpoint |
| Truy cập registry không được phê duyệt | Bị chặn và ghi audit |
| Kết nối trực tiếp bỏ qua proxy | Bị firewall/network policy từ chối |
| DNS tới resolver ngoài policy | Bị chặn hoặc ghi cảnh báo theo policy |
| Kết nối tới metadata service từ job PR | Bị chặn |
| Truy cập subnet production từ runner test | Bị chặn |
| IPv6 tới Internet khi chỉ cho phép IPv4 | Bị chặn nếu IPv6 không nằm trong policy |
| Redirect tới hostname ngoài allowlist | Bị chặn cho đến khi đích được xác minh và phê duyệt |
| Dependency mới yêu cầu endpoint mới | Build fail rõ ràng; mở ngoại lệ qua review |
| Egress proxy không khả dụng | Job fail hoặc retry có giới hạn; không tự mở direct egress |
| Container dùng host network | Bị policy runner cấm với job không tin cậy |
| Job deploy truy cập API được phép | Thành công với identity/role có scope hẹp |
| Job test thử gọi API production | Bị chặn ở network và/hoặc API authorization |

### Kiểm thử không chỉ bằng ping

`ping` kiểm tra ICMP, không chứng minh HTTPS/proxy/DNS policy hoạt động. Dùng request thực tế tới endpoint test, kiểm tra TLS hostname, port, proxy log và firewall deny log. Dùng endpoint canary do tổ chức kiểm soát để xác nhận không thể gửi dữ liệu ra ngoài. Không gửi secret thật trong thử nghiệm; dùng marker giả lập và xác nhận nó không rời khỏi runner.

## 16. Logging, giám sát và phản ứng sự cố

Log egress nên nối được lưu lượng với job và identity. Ghi nhận:

- Runner ID, pod/VM, repository, workflow run ID, job ID và trust class.
- Process/container identity nếu hệ thống quan sát hỗ trợ.
- Destination hostname/IP, port, protocol, DNS answer và proxy route.
- Policy rule đã khớp, allow/deny decision, thời gian và byte count.
- TLS handshake/certificate result và lỗi kết nối.
- Thời điểm thay đổi allowlist, người phê duyệt và lý do.
- Dependency/tool version hoặc build step liên quan khi có thể xác định.

Không ghi request/response body, authorization header, cookie, secret hoặc URL có token. Log cần có retention và access control phù hợp vì hostname/path có thể tiết lộ thông tin nội bộ.

### Dấu hiệu bất thường

- Job PR kết nối tới domain mới hoặc IP không liên quan dependency.
- Lưu lượng outbound tăng mạnh hoặc truyền dữ liệu lớn ngoài thời gian tải dependency.
- Kết nối tới metadata service, subnet quản trị, database hoặc production endpoint từ runner test.
- DNS query tới domain mới tạo gần đây hoặc domain có dạng random/subdomain bất thường.
- Một process build mở nhiều kết nối trực tiếp thay vì qua proxy.
- Runner kết nối tới endpoint không có trong inventory hoặc policy.
- Job cố đổi resolver, proxy, firewall hoặc network namespace.

### Ứng phó

1. Cô lập runner/pod và chặn destination hoặc route đáng ngờ.
2. Dừng job có thể tiếp tục gửi dữ liệu; giữ log và metadata cần điều tra.
3. Xác định source revision, workflow, dependency, process và credential có mặt.
4. Thu hồi/rotate token, secret hoặc session có thể đã bị truy cập.
5. Kiểm tra dữ liệu outbound, artifact, cache và resource nội bộ có thể đã bị truy cập.
6. Hủy runner/volume bị ảnh hưởng và tái tạo từ image sạch.
7. Cập nhật allowlist, test và cảnh báo; chỉ mở lại khi xác minh được luồng hợp lệ.

Không chỉ thêm destination vào allowlist để làm build chạy lại nếu chưa xác minh nguyên nhân. Một kết nối mới có thể là dấu hiệu dependency bị xâm nhập hoặc script build đã thay đổi hành vi.

## 17. Chỉ số vận hành

Theo dõi cả độ hiệu quả và mức độ kiểm soát:

- Tỷ lệ job chạy với default-deny egress.
- Tỷ lệ destination có owner, mục đích và policy rule rõ ràng.
- Số lần kết nối bị từ chối theo repository, workflow, job và trust class.
- Số job không tin cậy có route tới mạng nội bộ hoặc Internet rộng.
- Tỷ lệ package được lấy qua mirror đã kiểm soát.
- Số ngoại lệ egress đang hoạt động và số ngoại lệ quá hạn.
- Tỷ lệ runner dùng proxy/gateway bắt buộc và tỷ lệ direct egress bị chặn.
- Số lần truy cập metadata service hoặc subnet nhạy cảm bị phát hiện.
- Thời gian phát hiện, cô lập runner và thu hồi credential sau sự cố.
- Tỷ lệ workflow có test allow/deny cho destination và giao thức.

Không tối ưu bằng cách giảm số deny event nếu điều đó đồng nghĩa allowlist quá rộng. Một deny có thể là dấu hiệu policy thiếu endpoint hợp lệ, nhưng cũng có thể là tín hiệu tấn công; cần phân tích theo job, source và destination.

## 18. Các lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho phép outbound `0.0.0.0/0` và `::/0` | Mọi process có thể kết nối Internet | Default deny, proxy/gateway và allowlist theo job |
| Chỉ cấu hình `HTTP_PROXY` | Process có thể bypass bằng direct socket | Chặn direct egress ở firewall/network policy |
| Dùng wildcard domain quá rộng | Mở nhiều dịch vụ không liên quan | Allowlist FQDN cụ thể, port và owner |
| Allowlist IP tĩnh cho CDN | Build gián đoạn hoặc mở nhầm dịch vụ dùng chung IP | Domain-aware proxy/egress gateway và quản lý DNS |
| Cho PR truy cập VPC | Mã không tin cậy có thể dò dịch vụ nội bộ | Runner/subnet riêng, chặn route và metadata |
| Dùng proxy credential toàn tổ chức | Một job bị xâm nhập có thể dùng quyền rộng | Credential ngắn hạn, identity/job scope riêng |
| Tắt TLS verification | Có thể nhận dữ liệu hoặc credential qua endpoint giả | Quản lý CA và xác minh certificate/hostname |
| Dùng `curl | sh` | Thực thi nội dung thay đổi từ URL | Pin version, tải về, xác minh checksum/chữ ký |
| Dùng chung network policy cho mọi job | Job test nhận quyền của deploy hoặc ngược lại | Tách runner/pool/policy theo trust class |
| Cho container `host` network/privileged | Container có thể vượt ranh giới mạng/host | Cấm cho job không tin cậy và giới hạn capability |
| Không ghi log egress | Khó điều tra exfiltration hoặc endpoint lạ | Proxy/firewall/DNS telemetry gắn với run/job ID |
| Mở ngoại lệ không hết hạn | Allowlist phình rộng theo thời gian | Owner, lý do, expiry và review định kỳ |

## 19. Checklist trước khi mở kết nối

- [ ] Job và bước cần kết nối đã được xác định.
- [ ] Destination có hostname/FQDN, port, protocol, owner và mục đích.
- [ ] Chỉ mở đích cần thiết; mặc định từ chối các kết nối khác.
- [ ] Runner không tin cậy được tách khỏi VPC, metadata service và production network.
- [ ] Proxy/gateway là đường egress bắt buộc; direct egress bị chặn.
- [ ] DNS resolver được quản lý và wildcard/redirect được kiểm soát.
- [ ] TLS certificate và hostname được xác minh; không tắt kiểm tra TLS.
- [ ] Package được pin và lấy từ registry/mirror đã phê duyệt.
- [ ] Pull token và push token được tách; credential ngắn hạn và scope hẹp.
- [ ] Container/pod network policy và host policy được kiểm tra thực tế.
- [ ] Có test destination hợp lệ, destination bị cấm, IPv4/IPv6 và proxy bypass.
- [ ] Log egress liên kết được với runner, repository, workflow và job.
- [ ] Ngoại lệ có owner, lý do, phạm vi và ngày hết hạn.
- [ ] Có quy trình cô lập runner, thu hồi credential và purge cache/artifact liên quan.

## 20. Câu hỏi tự đánh giá

1. Mỗi job trong pipeline cần truy cập chính xác những hostname, port và protocol nào?
2. Job xử lý pull request có thể kết nối tới Internet rộng, metadata service hoặc mạng nội bộ không?
3. Nếu process bỏ qua `HTTP_PROXY`, lớp firewall nào sẽ chặn kết nối trực tiếp?
4. Allowlist có phụ thuộc IP động/CDN hoặc wildcard quá rộng không?
5. DNS, IPv6, redirect, DoH và alternate port có thể tạo đường bypass nào?
6. Package và container image có được lấy từ registry/mirror đã xác minh không?
7. Job có cần cloud API hay chỉ cần artifact đã được tạo ở job trước?
8. Network policy của container/Kubernetes có thực sự được CNI thực thi không?
9. Log có thể liên kết một kết nối outbound bất thường với process, job và source revision không?
10. Khi phát hiện exfiltration, tổ chức có thể cô lập runner và thu hồi credential trong thời gian bao lâu?

Kiểm soát kết nối ra ngoài theo nhu cầu bản dựng giúp mỗi job chỉ có đường mạng cần thiết để hoàn thành nhiệm vụ. Khi policy được áp dụng ở lớp mạng bên ngoài process, phân tách theo trust domain, xác minh TLS và ghi audit theo job, pipeline sẽ giảm đáng kể khả năng tải mã ngoài kiểm soát, gửi dữ liệu ra ngoài hoặc di chuyển từ runner sang tài nguyên nội bộ.
