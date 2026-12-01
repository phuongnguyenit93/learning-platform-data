# Cô lập dữ liệu, mạng và mã chưa tin cậy trong môi trường phát triển

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Môi trường phát triển cần đủ gần với môi trường chạy thật để kiểm thử có ý nghĩa, nhưng cũng phải giới hạn tác động khi dữ liệu thử nghiệm bị lộ, một dependency độc hại được thực thi hoặc mã từ pull request không đáng tin cậy chạy trong pipeline.

Cô lập môi trường phát triển là thiết kế nhiều lớp cho **dữ liệu**, **mạng**, **danh tính** và **mã thực thi**. Mỗi lớp giảm một loại rủi ro và giới hạn phạm vi ảnh hưởng nếu lớp khác bị vượt qua. Một namespace riêng không tự bảo vệ dữ liệu nhạy cảm; một container không mặc nhiên là sandbox an toàn; một database staging không an toàn nếu chứa bản sao dữ liệu production và có credential rộng. IDP cần cung cấp profile và guardrail nhất quán để nhóm phát triển có thể tạo môi trường nhanh mà vẫn bảo vệ hệ thống dùng chung.

## Mục tiêu và mô hình đe dọa

Môi trường phát triển thường chạy mã đang thay đổi, dependency mới, công cụ thử nghiệm và dữ liệu giả lập. Người dùng có thể cài package, chạy script, mở port, tạo service account hoặc thử tích hợp. Những hành động này hữu ích cho phát triển nhưng tạo ra các đường tấn công nếu môi trường có thể truy cập dữ liệu thật, mạng nội bộ rộng hoặc credential dùng chung.

Các tình huống cần xem xét:

- Developer vô tình đưa dữ liệu production hoặc secret vào log, fixture hay repository.
- Mã từ pull request của fork bên ngoài chạy trong CI và đọc được token có quyền ghi repository hoặc deploy.
- Dependency bị chiếm quyền phát hành thực thi script cài đặt trong runner.
- Một container bị khai thác và attacker tìm cách truy cập host, socket container runtime hoặc workload khác.
- Một môi trường staging bị xâm nhập rồi dùng quyền network để dò database, metadata service hoặc control plane nội bộ.
- Hai nhóm dùng chung cluster hoặc database nhưng thiếu phân vùng quyền, khiến một nhóm đọc hoặc sửa dữ liệu của nhóm khác.
- Developer mở dịch vụ thử nghiệm ra Internet mà không có xác thực hoặc kiểm soát ingress.
- Credential tạm thời không bị thu hồi sau khi preview environment hoặc runner kết thúc.
- Môi trường thử nghiệm bị bỏ quên, giữ dữ liệu và tài nguyên trong thời gian dài mà không còn owner.

Mục tiêu không phải làm mọi môi trường giống production về mọi mặt. Mục tiêu là xác định rõ tài sản cần bảo vệ, mức tin cậy của từng nguồn mã và dữ liệu, các luồng mạng cần thiết, quyền tối thiểu và hậu quả có thể chấp nhận khi một thành phần bị xâm nhập.

### Tài sản cần bảo vệ

| Tài sản | Rủi ro điển hình | Biện pháp trọng tâm |
| --- | --- | --- |
| Dữ liệu khách hàng và dữ liệu nghiệp vụ | Lộ dữ liệu, sao chép trái phép, retention không kiểm soát | Synthetic data, masking, access control, retention |
| Secret và credential | Token bị đọc từ log, env var, runner hoặc image | Secret manager, short-lived identity, scope hẹp |
| Source code và artifact | Mã độc, sửa đổi artifact, dependency compromise | Review, protected branch, scanning, provenance, signing |
| Hạ tầng dùng chung | Lateral movement, sửa cấu hình hoặc gây gián đoạn | Network segmentation, least privilege, policy |
| CI runner và developer workspace | Mã không tin cậy chiếm host hoặc đọc workspace khác | Ephemeral runner, sandbox, VM isolation |
| Catalog và metadata | Sai owner, lộ topology, gắn nhầm resource | Authorization, data minimization, audit |
| Dịch vụ production | Truy cập trái phép hoặc ảnh hưởng availability | Tách môi trường, identity và release gate |

### Các ranh giới tin cậy

Nên phân biệt ít nhất các vùng sau:

- **Developer workstation:** thiết bị người dùng; có thể chứa mã, credential và công cụ cá nhân.
- **Shared development platform:** cluster, database hoặc dịch vụ dùng chung cho nhiều nhóm.
- **Ephemeral preview environment:** môi trường ngắn hạn được tạo từ branch hoặc pull request.
- **CI runner:** nơi thực thi mã build và test, có thể chạy mã từ nguồn chưa tin cậy.
- **Staging:** môi trường tích hợp gần production, có dữ liệu và quyền được kiểm soát.
- **Production:** vùng vận hành dịch vụ và dữ liệu thật, có yêu cầu bảo vệ cao hơn.
- **Control plane:** IDP, service catalog, provisioning controller, secret broker và hệ thống quản lý quyền.

Ranh giới phải được thực thi bằng identity, policy, network và hạ tầng. Chỉ đặt tên namespace là dev hoặc staging không tạo ra một ranh giới bảo mật nếu các workload vẫn dùng cùng credential và có thể truy cập mọi network.

## Phân loại môi trường theo mức độ tin cậy

Một cách thực tế là phân loại môi trường dựa trên nguồn mã, loại dữ liệu, quyền và thời gian tồn tại.

| Loại môi trường | Mã được chạy | Dữ liệu | Quyền và kết nối |
| --- | --- | --- | --- |
| Local development | Mã do developer đang chỉnh sửa | Synthetic hoặc dữ liệu đã làm sạch | Credential cá nhân ngắn hạn; không có quyền production mặc định |
| Shared development | Mã từ branch đã được kiểm soát theo quy tắc nhóm | Synthetic hoặc dataset đã masking | Network và identity phân vùng theo team/service |
| Preview từ pull request nội bộ | Mã thay đổi, chưa nhất thiết được merge | Dữ liệu giả lập hoặc fixture giới hạn | Môi trường ngắn hạn, không secret production |
| Preview từ fork bên ngoài | Mã chưa tin cậy | Không có dữ liệu nội bộ | Runner/sandbox cô lập, không secret và không truy cập mạng nội bộ |
| CI build/test | Mã commit hoặc pull request | Fixture, test database riêng | Token ngắn hạn, quyền tối thiểu, runner ephemeral |
| Staging | Mã đã qua gate và artifact đã xác minh | Dữ liệu synthetic/masked hoặc dữ liệu kiểm thử được phê duyệt | Dependency có allowlist, credential riêng |
| Production | Artifact được promotion | Dữ liệu thật theo phân loại | Quyền tách biệt, approval và audit đầy đủ |

Không phải mọi pull request đều có cùng mức tin cậy. Mã từ branch của nhân viên có thể được xử lý khác mã từ fork công khai, nhưng vẫn cần bảo vệ token và runner. Mức tin cậy cần dựa trên nguồn, review status, danh tính workflow và policy, không chỉ dựa vào tên branch.

## Cô lập dữ liệu

Dữ liệu thường là tài sản có giá trị cao nhất trong môi trường phát triển. Một môi trường có thể bị xâm nhập mà không gây hậu quả lớn nếu chỉ chứa dữ liệu tổng hợp; ngược lại, một staging cluster có thể trở thành đường rò rỉ nghiêm trọng nếu chứa bản sao đầy đủ của database production.

### Ưu tiên dữ liệu tổng hợp

Synthetic data được tạo để phục vụ test và không sao chép bản ghi người dùng thật. Nó có thể mô phỏng quan hệ, phân bố, trạng thái và edge case cần thiết cho ứng dụng. Dữ liệu tổng hợp giúp developer tái tạo tình huống mà không cần truy cập dữ liệu khách hàng.

Một bộ dữ liệu tốt nên:

- Có schema và quan hệ tương tự dữ liệu ứng dụng cần xử lý.
- Bao gồm trường hợp bình thường, biên, lỗi và dữ liệu thiếu.
- Có kích thước phù hợp để test hiệu năng mà không mang dữ liệu thật.
- Có seed cố định hoặc cơ chế tạo dữ liệu tái lập để test ổn định.
- Không chứa thông tin có thể liên kết ngược đến cá nhân hoặc khách hàng.

### Masking và tokenization khi cần dữ liệu gần thực tế

Trong một số trường hợp, dữ liệu tổng hợp không tái hiện đủ đặc tính production. Khi đó, dữ liệu có thể được masking hoặc tokenization theo quy trình được phê duyệt. Cần chú ý rằng che một vài trường như tên hoặc email chưa chắc làm dữ liệu vô danh. Các trường kết hợp, timestamp, địa chỉ, ID và thuộc tính hiếm có thể cho phép tái nhận diện.

Quy trình đưa dữ liệu vào môi trường phát triển cần:

1. Xác định mục đích và trường dữ liệu thực sự cần dùng.
2. Phân loại dữ liệu và xác định cơ sở cho phép sử dụng.
3. Giảm thiểu trường và bản ghi trước khi sao chép.
4. Mask hoặc token hóa bằng cơ chế được kiểm soát.
5. Kiểm tra khả năng tái nhận diện và tính toàn vẹn quan hệ.
6. Giới hạn người dùng, thời gian lưu giữ và khả năng export.
7. Ghi nhận nguồn dữ liệu, policy version và người phê duyệt.
8. Xóa hoặc làm mới dataset khi hết mục đích sử dụng.

Masking phải diễn ra trước khi dữ liệu đi vào môi trường có độ tin cậy thấp. Không dựa vào việc developer tự che dữ liệu sau khi đã tải bản sao production về máy.

### Tách database và quyền truy cập

Mỗi môi trường hoặc nhóm nên có database/schema, role và credential riêng theo mức độ cần thiết. Một database dùng chung có thể tiết kiệm chi phí nhưng cần row-level/tenant isolation, schema ownership và giới hạn quyền rõ ràng. Với dữ liệu nhạy cảm hoặc test không tin cậy, database riêng thường dễ chứng minh ranh giới hơn.

Không nên dùng một tài khoản database quản trị cho mọi service và môi trường. Mỗi workload chỉ nên có quyền cần thiết trên schema hoặc database của nó. Credential phải được cấp động hoặc luân chuyển, không commit vào file cấu hình.

### Bảo vệ snapshot, backup và export

Snapshot production không tự động trở thành dataset phát triển an toàn. Snapshot giữ nguyên dữ liệu, index, metadata và có thể chứa secret hoặc thông tin nhạy cảm. Trước khi restore vào dev/staging cần chạy quy trình masking, kiểm tra quyền và giới hạn truy cập. Backup cần mã hóa, quyền restore riêng và retention rõ.

Export dữ liệu từ môi trường phát triển cũng cần được kiểm soát. Một developer có thể vô tình đưa dump database vào artifact hoặc tải lên dịch vụ bên ngoài. Policy nên giới hạn export, kiểm tra kích thước và loại dữ liệu, đồng thời phát hiện secret hoặc dữ liệu nhạy cảm trong repository và artifact.

## Quản lý secret và danh tính

Secret thường xuất hiện dưới dạng API token, password database, signing key, certificate hoặc credential cloud. Đặt secret trong file .env, image, command line, log hoặc biến pipeline có thể khiến nó bị đọc bởi người hoặc tiến trình không cần quyền.

Các nguyên tắc:

- Không commit secret vào repository, kể cả repository private.
- Dùng secret manager hoặc broker được tổ chức quản lý.
- Ưu tiên workload identity và credential ngắn hạn thay vì token tĩnh.
- Tách credential giữa local, preview, CI, staging và production.
- Cấp scope hẹp theo service, environment và thao tác.
- Chỉ cấp secret cho job hoặc container cần dùng, trong thời gian cần thiết.
- Redact secret khỏi log, test report, crash dump và artifact.
- Thu hồi credential khi runner hoặc environment kết thúc.
- Audit việc cấp, đọc, rotate và revoke secret.

Đối với pull request từ fork không tin cậy, không cung cấp secret repository hoặc token có quyền ghi. Nếu test cần gọi dependency, hãy dùng mock hoặc dịch vụ test không chứa dữ liệu nội bộ. Không dùng một runner có quyền deploy production để chạy mã chưa được review.

## Cô lập mạng

Network isolation giới hạn workload có thể kết nối đến đâu và ai có thể gọi workload. Một môi trường phát triển thường cần truy cập source control, artifact registry, package repository, telemetry và một số dependency. Nó hiếm khi cần truy cập toàn bộ mạng nội bộ hoặc production.

### Phân đoạn theo môi trường và nhóm

Có thể tách network theo:

- Môi trường: dev, preview, staging, production.
- Team hoặc tenant: namespace, subnet, project hoặc network segment riêng.
- Mức tin cậy: PR nội bộ, PR từ fork, CI, runtime.
- Loại dữ liệu: public, internal, confidential.
- Vai trò workload: ingress, application, database, management plane.

Network policy cần xác định cả ingress và egress. Chặn ingress nhưng để egress mở toàn bộ vẫn cho phép mã độc gọi ra Internet, tải payload hoặc gửi dữ liệu ra ngoài. Chặn egress quá mạnh có thể làm pipeline không cài được dependency. Vì vậy cần allowlist theo domain/service, proxy có kiểm soát hoặc registry nội bộ.

### Nguyên tắc ingress

- Không công khai endpoint preview nếu không cần thiết.
- Dùng authentication hoặc access proxy cho môi trường có thể truy cập từ Internet.
- Chỉ mở port cần thiết và giới hạn nguồn truy cập.
- Tách ingress nội bộ và công khai.
- Dùng TLS và certificate lifecycle chuẩn.
- Tránh cho developer workspace truy cập trực tiếp control plane hoặc management port.

### Nguyên tắc egress

- Chỉ cho phép các dependency cần thiết như source control, package mirror, registry và telemetry endpoint.
- Chặn truy cập metadata endpoint của cloud từ workload không cần quyền.
- Hạn chế kết nối đến dải IP nội bộ, control plane, production database và management network.
- Dùng egress proxy hoặc firewall policy để ghi nhận domain, destination và volume.
- Giới hạn DNS resolver và ngăn DNS tunneling theo khả năng phát hiện của tổ chức.
- Kiểm soát truy cập Internet trực tiếp từ CI runner và preview workload.

### NetworkPolicy minh họa

Ví dụ dưới đây mô tả một namespace chỉ nhận traffic từ ingress gateway và chỉ cho phép ứng dụng truy cập database cùng telemetry trong namespace được chỉ định:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-api-default
  namespace: team-commerce-dev
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              platform.example/role: internal-ingress
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              platform.example/role: database
      ports:
        - protocol: TCP
          port: 5432
    - to:
        - namespaceSelector:
            matchLabels:
              platform.example/role: telemetry
      ports:
        - protocol: TCP
          port: 4317
~~~

Đây là ví dụ minh họa cho Kubernetes NetworkPolicy. Hành vi thực tế phụ thuộc CNI và policy engine. Cần kiểm tra DNS, egress proxy, health check và các dependency cần thiết; không sao chép manifest mà không xác minh label selector và phạm vi network của cluster.

## Cô lập mã chưa tin cậy

Mã chưa tin cậy có thể đến từ pull request, fork, plugin, script build, package install hook, notebook hoặc công cụ do developer tải về. Khi thực thi, mã có thể đọc file, biến môi trường, socket, credential hoặc network mà tiến trình có quyền truy cập.

### CI runner cần ephemeral và có quyền tối thiểu

Runner cho mã không tin cậy nên được tạo cho từng job hoặc nhóm job có cùng mức tin cậy, sau đó bị hủy. Runner không nên tái sử dụng workspace, cache nhạy cảm hoặc credential giữa các repository/tenant khác nhau.

Các kiểm soát cần có:

- Runner ephemeral hoặc workspace sạch sau mỗi job.
- Không mount Docker socket hoặc container runtime socket vào job không tin cậy.
- Không chạy privileged container trừ trường hợp có đánh giá và ranh giới mạnh hơn.
- Không mount host path, SSH agent hoặc thư mục credential của worker.
- Chạy bằng user không phải root khi khả thi.
- Giới hạn CPU, memory, process count, disk, thời gian và network.
- Dùng seccomp, AppArmor/SELinux hoặc cơ chế tương đương theo nền tảng.
- Không cấp token deploy, signing key hoặc secret production cho pull request chưa tin cậy.
- Tách cache theo trust boundary; không để mã ngoài ghi cache được mã nội bộ sử dụng.
- Cập nhật runner image và pin toolchain/dependency.

### Container không mặc nhiên là sandbox mạnh

Container chia sẻ kernel host. Namespace và cgroup giúp cô lập process, filesystem view và tài nguyên, nhưng một lỗ hổng kernel hoặc cấu hình privileged có thể vượt ranh giới. Vì vậy, container phù hợp cho nhiều workload tin cậy có kiểm soát, nhưng mã thực sự không tin cậy hoặc có rủi ro cao có thể cần một ranh giới mạnh hơn.

Các lựa chọn:

| Cơ chế | Đặc điểm | Khi cân nhắc |
| --- | --- | --- |
| Container rootless | Giảm quyền daemon/runtime và user trong container | Build/test thông thường, giảm tác động của lỗi cấu hình |
| Container với seccomp và MAC | Giới hạn syscall và hành vi truy cập | Workload cần sandbox bổ sung trên host dùng chung |
| gVisor hoặc sandbox runtime tương tự | Thêm lớp cách ly syscall/kernel interface | Job không tin cậy cần cách ly mạnh hơn container thường |
| Kata Containers | Container chạy trong lightweight VM boundary | Workload cần kernel boundary riêng nhưng vẫn muốn giao diện container |
| Ephemeral VM/microVM | Kernel và hệ điều hành guest riêng, hủy sau job | Fork công khai, plugin hoặc build có rủi ro cao |

Lựa chọn phụ thuộc threat model, hiệu năng, khả năng vận hành và mức độ tin cậy của runtime. Không có công nghệ sandbox nào loại bỏ nhu cầu giới hạn secret, network, resource và quyền truy cập.

### Không chia sẻ trạng thái giữa job không cùng mức tin cậy

Cache package, build artifact tạm, workspace và daemon có thể chứa dữ liệu từ job trước. Nếu job không tin cậy ghi vào cache dùng chung cho job tin cậy, nó có thể thay package hoặc file build để thực thi mã độc ở lần sau. Cache key cần gắn với repository, trust level, toolchain và dependency lock; cache từ fork không được tự động dùng như cache có thẩm quyền cho nhánh protected.

Tương tự, không tái sử dụng VM/runner giữa tenant nếu chưa xóa sạch disk, process, credential, network namespace và cache. Cách an toàn đơn giản nhất là hủy môi trường sau job và tạo môi trường mới cho job tiếp theo.

## Cô lập môi trường local và remote development

Local development cần giảm việc sử dụng dữ liệu và credential production. Developer nên dùng:

- Dataset synthetic hoặc fixture đã được phê duyệt.
- Credential riêng cho dev, có thời hạn và scope giới hạn.
- Local service/container không chứa secret thật.
- Proxy hoặc VPN có policy thay vì kết nối tùy ý đến mọi subnet.
- Secret manager tích hợp với identity người dùng.
- Toolchain và dependency được pin để tái lập.

Remote development workspace có thể cung cấp môi trường nhất quán trên cloud. Nó cũng tạo ra tài nguyên cần bảo vệ: source code, terminal, SSH session, token và network path. Cần xác thực mạnh, mã hóa kết nối, phân quyền theo repository/team, idle timeout, audit và cleanup khi người dùng rời nhóm. Workspace không nên có quyền production chỉ vì nó chạy trong cloud nội bộ.

Nếu dùng shared dev cluster, cần phân vùng namespace, quota, network policy, service account, secret và storage. Một namespace riêng không thay thế được kiểm soát cluster-level: quyền tạo privileged pod, hostPath, hostNetwork hoặc cluster-scoped resource phải được giới hạn.

## Tách môi trường phát triển khỏi production

Tách biệt cần thể hiện ở nhiều mặt:

| Lớp | Development/Preview | Production |
| --- | --- | --- |
| Identity | Dev workload identity và user role | Production workload identity riêng |
| Secret | Secret riêng, ngắn hạn, dữ liệu test | Secret production trong vault/broker với approval và audit |
| Network | Allowlist dependency; chặn đường vào production | Network policy theo kiến trúc vận hành |
| Data | Synthetic hoặc masked | Dữ liệu nghiệp vụ theo classification |
| CI/CD | PR/test job không có quyền production | Promotion job có gate và quyền riêng |
| Runtime | Quota và giới hạn chi phí; có thể ephemeral | SLO, capacity và change management |
| Observability | Telemetry test, không lộ dữ liệu nhạy cảm | Retention, access và alert theo policy |
| Lifecycle | TTL, auto cleanup, owner review | Decommission riêng, có approval |

Không dùng cùng cloud role hoặc service account cho dev và production. Không cho phép dev runner assume role production chỉ bằng cách đổi biến môi trường. Promotion cần một workflow được bảo vệ, xác minh artifact và cấp credential đúng thời điểm.

## Thiết kế Golden Path và profile an toàn trong IDP

IDP có thể cung cấp profile theo mức tin cậy thay vì bắt developer tự cấu hình từng lớp bảo vệ:

- **Local profile:** synthetic data, local dependencies, không có quyền production.
- **Shared development profile:** namespace/team riêng, quota, network policy và secret dev.
- **Preview untrusted profile:** ephemeral sandbox, không secret nội bộ, egress allowlist và TTL ngắn.
- **CI trusted profile:** runner ephemeral, quyền đọc source và ghi artifact theo scope.
- **CI untrusted profile:** runner cách ly mạnh, không token có quyền, network hạn chế và cache riêng.
- **Staging profile:** artifact đã xác minh, data masked/synthetic, identity và network riêng.

Mỗi profile cần công bố:

- Mức tin cậy và loại mã được phép chạy.
- Loại dữ liệu được phép sử dụng.
- Ingress/egress được phép.
- Identity và secret có thể nhận.
- Resource quota, timeout và TTL.
- Các kiểm tra bắt buộc.
- Log/audit được thu thập và thời hạn lưu.
- Owner, cách hỗ trợ và quy trình ngoại lệ.

Ví dụ hợp đồng môi trường preview:

~~~yaml
apiVersion: platform.example/v1
kind: DevelopmentEnvironment
metadata:
  name: order-api-pr-184
  serviceId: svc-7f31
  ownerTeamId: team-commerce
spec:
  profile: preview-untrusted
  source:
    repository: scm.example/team-commerce/order-api
    trustLevel: pull-request
  data:
    mode: synthetic
    productionCopyAllowed: false
  network:
    ingress: authenticated-preview
    egressProfile: package-mirror-and-test-dependencies
    productionAccess: denied
  execution:
    isolation: ephemeral-vm
    privileged: false
    rootFilesystem: read-only
  credentials:
    productionSecrets: false
    tokenLifetime: 15m
  lifecycle:
    ttl: 24h
~~~

Đây là schema minh họa. Nền tảng phải thực thi các thuộc tính bằng policy và cấu hình hạ tầng; chỉ ghi productionAccess=denied trong manifest không có tác dụng nếu network và identity vẫn cho phép truy cập.

## Luồng cấp phát môi trường an toàn

Một luồng self-service có thể thực hiện:

1. Developer chọn profile và khai báo service, owner, nguồn mã, mục đích và thời hạn.
2. IDP xác thực danh tính, kiểm tra quyền, trust level của repository và policy dữ liệu.
3. Policy engine xác định runner/runtime isolation, network profile, secret scope và quota.
4. Provisioning tạo workspace/namespace/VM, identity, network policy và dataset phù hợp.
5. Secret broker cấp credential ngắn hạn đúng scope nếu profile cho phép.
6. CI hoặc developer chạy mã trong ranh giới được chỉ định.
7. Observability thu thập audit, metric và log mà không làm lộ secret.
8. Khi hết TTL hoặc job kết thúc, controller thu hồi credential, hủy runner/workspace và xử lý dữ liệu theo retention.
9. Catalog cập nhật trạng thái, owner, resource mapping và lịch sử.

~~~mermaid
flowchart TD
    D[Developer / Pull Request] --> I[IDP: identity, service, owner]
    I --> T{Trust level}
    T --> P[Policy: data, network, secret, quota]
    P --> E{Profile}
    E -->|Untrusted code| S[Ephemeral VM / sandbox]
    E -->|Trusted development| N[Isolated namespace/workspace]
    S --> X[Synthetic data + restricted egress]
    N --> Y[Dev identity + masked/synthetic data]
    X --> R[Build / test]
    Y --> R
    R --> O[Audit and observability]
    O --> L[TTL / cleanup controller]
    L --> C[Revoke credentials, destroy workspace, update catalog]
~~~

Nếu policy không thể đáp ứng yêu cầu, IDP nên từ chối hoặc đề xuất profile phù hợp. Không tự động hạ cấp isolation hoặc cấp thêm secret để làm cho pipeline chạy thành công.

## Bảo vệ chuỗi cung ứng phần mềm

Mã chưa tin cậy không chỉ đến từ developer. Dependency, build action, compiler plugin, container base image và script cài đặt đều có thể thực thi trong pipeline.

Các biện pháp:

- Pin dependency bằng lockfile và xác minh nguồn package.
- Dùng package mirror hoặc registry được kiểm soát.
- Quét dependency và image trước khi publish.
- Hạn chế script install khi không cần hoặc chạy trong sandbox.
- Pin phiên bản action/plugin theo commit hoặc digest đáng tin cậy.
- Tạo SBOM và provenance cho artifact.
- Ký artifact bằng danh tính máy được bảo vệ.
- Promotion chỉ nhận artifact có digest, nguồn gốc và policy result hợp lệ.
- Tách quyền build, publish và deploy.
- Không để mã PR chưa review truy cập signing key hoặc token deploy.

Một image đã được scan không có nghĩa là runtime được an toàn nếu nó có quyền quá rộng hoặc network mở. Supply chain security cần kết hợp kiểm tra artifact với runtime isolation.

## Quan sát, phát hiện và phản ứng

Môi trường cô lập vẫn cần telemetry để phát hiện hành vi bất thường và chứng minh policy được thực thi. Các tín hiệu có thể gồm:

- Kết nối egress đến domain/IP ngoài allowlist.
- Truy cập metadata endpoint hoặc management subnet.
- Đọc file secret hoặc credential path bất thường.
- Thực thi binary không nằm trong toolchain được phép.
- Tạo privileged container, host mount hoặc process bất thường.
- Tải dữ liệu lớn hoặc truyền dữ liệu ra ngoài.
- Thay đổi network policy, service account hoặc role binding.
- Runner/job chạy quá TTL hoặc không kết thúc.
- Resource vẫn tồn tại sau khi operation cleanup báo thành công.

Log cần có request ID, operation ID, service ID, environment ID, workload identity, runner/job ID và policy version. Không ghi nội dung secret hoặc payload dữ liệu nhạy cảm. Quyền xem log và trace cũng cần giới hạn vì metadata có thể tiết lộ topology.

Khi phát hiện vi phạm, quy trình phản ứng có thể:

1. Cô lập workload hoặc runner khỏi network.
2. Thu hồi token và credential có thể bị lộ.
3. Giữ evidence cần thiết theo chính sách điều tra.
4. Xác định dữ liệu, resource và service bị ảnh hưởng.
5. Kiểm tra artifact, cache và image có thể đã bị sửa.
6. Rebuild runner từ image sạch và hủy workspace cũ.
7. Thông báo owner và security/platform team.
8. Khôi phục môi trường từ cấu hình có thẩm quyền.
9. Ghi nhận nguyên nhân và cải thiện profile/policy.

Không nên tự động xóa mọi evidence khi phát hiện mã độc; cần phối hợp với quy trình incident để giữ log hoặc snapshot cần thiết mà vẫn cô lập được nguy cơ.

## Vòng đời và cleanup môi trường phát triển

Môi trường dev và preview thường có thời hạn. Nếu không thu hồi, credential và dữ liệu test có thể tồn tại lâu hơn mục đích ban đầu.

Lifecycle controller cần:

- TTL mặc định theo profile và loại workload.
- Nhắc owner trước khi hết hạn nếu môi trường có dữ liệu cần giữ.
- Thu hồi workload identity, token và secret lease khi kết thúc.
- Hủy runner/VM/workspace ephemeral.
- Xóa hoặc giữ dataset theo retention policy.
- Dọn volume, snapshot, IP, DNS và resource phụ thuộc theo dependency graph.
- Cập nhật catalog và provider inventory.
- Phát hiện orphan resource và cleanup operation thất bại.

Cleanup phải idempotent và có concurrency control. Nếu owner gia hạn cùng lúc với cleanup, version check hoặc lock theo environment ID cần bảo đảm chỉ một thay đổi lifecycle được commit. Không xóa shared resource khi còn consumer.

## Các lỗi thiết kế thường gặp

- **Dùng dữ liệu production chưa masking:** staging trở thành bản sao dữ liệu nhạy cảm.
- **Một credential cho mọi môi trường:** token dev có thể truy cập production.
- **Chỉ chặn ingress:** mã độc vẫn có thể gửi dữ liệu ra ngoài qua egress.
- **Mở egress toàn bộ để cài dependency:** runner trở thành điểm pivot vào mạng nội bộ hoặc Internet.
- **Chạy fork PR trên runner tin cậy:** mã ngoài đọc được token, cache hoặc workspace nội bộ.
- **Mount Docker socket:** job có thể điều khiển runtime host và vượt ranh giới container.
- **Tái sử dụng runner không làm sạch:** job sau đọc file hoặc credential của job trước.
- **Cho container privileged mặc định:** giảm hiệu quả của namespace/cgroup isolation.
- **Dùng namespace như ranh giới duy nhất:** quyền cluster-wide hoặc network vẫn cho phép lateral movement.
- **Để secret trong image hoặc log:** secret tồn tại lâu và khó thu hồi.
- **Không tách cache theo trust level:** cache poisoning đưa mã độc vào build đáng tin cậy.
- **Không có TTL và cleanup:** preview environment cùng credential tồn tại vô thời hạn.
- **Không đo telemetry coverage:** không có log bị hiểu nhầm là không có hoạt động.

## Đo chất lượng cô lập

Đội nền tảng nên đo cả mức độ bảo vệ và ảnh hưởng đến trải nghiệm developer:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Environment policy coverage | Tỷ lệ môi trường có profile, owner, data/network policy và TTL hợp lệ |
| Synthetic/masked data adoption | Tỷ lệ môi trường phát triển không dùng bản sao dữ liệu production thô |
| Secret exposure incidents | Số sự cố secret xuất hiện trong repository, log, artifact hoặc runner |
| Untrusted job isolation coverage | Tỷ lệ job từ nguồn không tin cậy chạy trong runner/sandbox phù hợp |
| Egress policy violations | Số lần workload thử kết nối ngoài allowlist |
| Privileged workload count | Số workload dùng privileged mode hoặc quyền host-level |
| Credential lifetime | Thời gian tồn tại của credential theo profile |
| Cleanup completion rate | Tỷ lệ môi trường và runner được thu hồi đúng hạn |
| Orphan resource count | Số tài nguyên không còn owner hoặc environment mapping |
| Isolation-related build failure | Tỷ lệ job thất bại do policy hoặc sandbox cấu hình sai |
| Time to create secure environment | Thời gian developer nhận môi trường có guardrail |
| Policy exception rate | Tỷ lệ yêu cầu cần ngoại lệ và thời gian xử lý |

Không nên tối ưu bằng cách nới policy để giảm build failure mà không hiểu nguyên nhân. Phân biệt lỗi do policy đúng đang chặn một hành vi nguy hiểm với lỗi do cấu hình allowlist thiếu dependency hợp lệ. Theo dõi cả false positive, security incident và thời gian tạo môi trường để cân bằng an toàn với tốc độ.

## Lộ trình triển khai trong IDP

Một lộ trình thực tế có thể bắt đầu từ các baseline dễ áp dụng:

1. **Chuẩn hóa identity và ownership:** mọi service/environment có ID ổn định, owner team và environment type.
2. **Phân loại dữ liệu:** cấm dữ liệu production thô trong profile phát triển mặc định; cung cấp synthetic dataset và quy trình masking.
3. **Tách credential:** tạo identity và secret scope riêng cho dev, CI, staging và production.
4. **Thiết lập network profile:** ingress/egress mặc định deny hoặc allowlist theo nhu cầu; tách production network.
5. **Cô lập runner:** runner ephemeral, không mount host socket, cache theo trust level và không secret cho fork PR.
6. **Bổ sung sandbox mạnh hơn:** dùng VM/microVM hoặc runtime sandbox cho mã có mức tin cậy thấp.
7. **Tự động hóa lifecycle:** TTL, revoke, cleanup và reconciliation.
8. **Bổ sung telemetry và incident workflow:** đo vi phạm, policy coverage, cleanup và phản hồi.
9. **Kiểm thử ranh giới:** mô phỏng truy cập trái phép, egress, cache poisoning, credential leakage và worker escape theo quy trình được phê duyệt.

Mỗi profile nên có owner, policy version, tài liệu sử dụng và quy trình ngoại lệ. Thay đổi baseline cần được kiểm thử với các workload đại diện để tránh phá vỡ developer workflow mà không tăng thêm bảo vệ thực tế.

## Checklist đánh giá một môi trường phát triển

1. Môi trường có service ID, environment ID, owner team và trust level không?
2. Loại dữ liệu được phép sử dụng đã được phân loại và công bố chưa?
3. Dataset là synthetic hoặc đã masking trước khi được đưa vào môi trường chưa?
4. Database, schema, role và credential có được tách theo service/team/environment không?
5. Secret có được lấy từ secret manager hoặc workload identity và có thời hạn không?
6. Mã từ fork hoặc pull request chưa tin cậy có chạy trên runner riêng không?
7. Runner có ephemeral, không mount host socket và có giới hạn tài nguyên không?
8. Cache và artifact tạm có tách theo repository và trust level không?
9. Ingress/egress có allowlist và chặn đường đến production/control plane không?
10. Cloud metadata endpoint và management network có được bảo vệ không?
11. Container privilege, hostPath, hostNetwork và cluster-scoped permission có bị giới hạn không?
12. Có kiểm tra dependency, image, secret và provenance trước promotion không?
13. Log/trace có correlation ID nhưng không chứa secret hoặc dữ liệu nhạy cảm không?
14. TTL, revoke credential, cleanup và reconciliation có được tự động hóa không?
15. Có telemetry cho egress, privileged workload, secret exposure và cleanup failure không?

## Kết luận

Cô lập dữ liệu, mạng và mã chưa tin cậy là nền tảng để môi trường phát triển vừa thuận tiện vừa an toàn. IDP cần phân loại mức tin cậy của nguồn mã và môi trường; ưu tiên synthetic data hoặc masking có kiểm soát; tách database, identity và secret; giới hạn ingress/egress; và chạy mã chưa tin cậy trên runner ephemeral hoặc sandbox phù hợp với rủi ro.

Các lớp bảo vệ phải được thực thi bằng policy, identity, network và runtime, không chỉ bằng nhãn hoặc cấu hình mô tả. Khi Golden Path cung cấp profile an toàn, telemetry, TTL và cleanup mặc định, developer có thể tạo môi trường nhanh mà không phải tự giải quyết từng quyết định bảo mật. Đội nền tảng đồng thời giữ được khả năng truy vết, phát hiện vi phạm và giới hạn tác động khi một thành phần phát triển bị xâm nhập.
