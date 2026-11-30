# Giới hạn phạm vi Nexus registry với các nội dung container chuyên sâu

## 1. Mục tiêu và ranh giới trách nhiệm

Sonatype Nexus Repository có thể lưu trữ, proxy và phân phối container image qua Docker/OCI registry format được phiên bản và edition hỗ trợ. Trong chuỗi build/phát hành, CI publish image vào hosted repository; developer, CI hoặc cluster pull image từ endpoint được cấp quyền; proxy repository lấy image từ upstream và cache theo cơ chế Nexus.

Một nền tảng container còn có builder, runtime, orchestrator, network, storage, vulnerability scanner, image signer, admission controller và hệ thống quan sát. Nexus đảm nhiệm vai trò **artifact repository và registry endpoint**; nó không thay thế thành phần build, chạy, điều phối hay bảo vệ runtime.

Bài học trong chương **Container** giúp bạn:
- Hiểu Nexus Docker/OCI hosted, proxy và group.
- Phân biệt endpoint, image path, tag, manifest digest và layer.
- Xác định trách nhiệm của registry, builder, scanner, signer và runtime.
- Thiết kế luồng push/pull giữa CI, Nexus và cluster.
- Kiểm soát TLS, authentication, authorization, namespace, tag và digest.
- Xây dựng kiểm thử nghiệm thu và runbook vận hành.

**Phạm vi:** Ví dụ dùng Nexus Repository 3 và Docker/OCI-compatible registry endpoint. Connector/port, reverse proxy, Bearer Token Realm, group và media type phụ thuộc version/edition. Domain và tên repository là giả định; cần đối chiếu tài liệu của phiên bản đang triển khai.

## 2. Registry chịu trách nhiệm về điều gì?

Container registry lưu trữ và phân phối image artifact. Trong phạm vi sản phẩm hỗ trợ, Nexus registry có thể nhận image từ publisher, lưu và phục vụ manifest/config/layer blobs, cung cấp tag/digest, proxy image upstream, tổng hợp repository thành group, xác thực và phân quyền client, quản lý lifecycle artifact và dung lượng blob store, cũng như cung cấp log/API hoặc thông tin vận hành hỗ trợ truy vết.

| Câu hỏi | Phạm vi registry |
| --- | --- |
| Image publish ở đâu? | Hosted repository và endpoint push |
| Image bên ngoài lấy từ đâu? | Proxy repository và upstream |
| Client pull qua URL nào? | Registry endpoint hoặc group |
| Tag trỏ image nào? | Manifest/tag resolution |
| Nội dung có đúng byte không? | Digest và checksum |
| Ai được push/pull? | Authentication, roles và privileges |
| Artifact giữ bao lâu? | Retention/cleanup theo cấu hình |
| Registry còn dung lượng không? | Blob store/storage monitoring |

Nexus là điểm phân phối artifact có kiểm soát; registry không phải máy chủ chạy container.

## 3. Những chức năng nằm ngoài registry

| Nhu cầu | Thành phần thực hiện | Quan hệ với Nexus |
| --- | --- | --- |
| Viết Dockerfile, build image | BuildKit, Buildah, Kaniko hoặc builder được chọn | Cung cấp base image và nhận image kết quả |
| Chạy container | Docker Engine, containerd hoặc runtime khác | Runtime pull image từ Nexus |
| Điều phối workload | Kubernetes, OpenShift hoặc orchestrator | Node pull image qua registry |
| Network/service discovery | CNI, service mesh, platform networking | Không thay network runtime |
| Persistent storage | CSI và storage platform | Không thay volume runtime |
| Scan lỗ hổng | Trivy, Grype hoặc scanner được phê duyệt | Lưu image; kết quả scan thuộc scanner/workflow |
| Ký image, attestation | Cosign/Sigstore hoặc giải pháp khác | Có thể phân phối dữ liệu ký nếu workflow hỗ trợ |
| Admission policy | Admission controller/policy engine | Không tự quyết định workload được deploy |
| Runtime detection | Runtime security platform/agent | Không giám sát process đang chạy |
| Logs, traces, metrics | Observability stack | Không thay monitoring ứng dụng |
| Secret trong workload | Secret manager/orchestrator | Không tự inject secret |

Tích hợp với công cụ khác không có nghĩa chức năng đó tự nằm trong registry. Kiến trúc phải chỉ rõ hệ thống nào build, scan/sign, lưu image và cho phép triển khai.

## 4. Hosted, proxy và group cho container image

### 4.1. Hosted

Hosted repository nhận image do CI hoặc publisher nội bộ gửi lên. Ví dụ `docker-releases` dành cho image phát hành chính thức và `docker-development` dành cho image dev nếu tổ chức cần tách vòng đời. Hosted là đích push có xác thực; cần giới hạn namespace, quyền push, chính sách tag overwrite, retention và dung lượng.

### 4.2. Proxy

Proxy repository truy xuất image từ upstream như Docker Hub hoặc registry vendor rồi cache theo khả năng Nexus. Ví dụ `dockerhub-proxy` hoặc `vendor-images-proxy`. Proxy tập trung endpoint, cache và kiểm soát nguồn nhưng không tự chứng minh image an toàn. Cần xét auth upstream, token exchange, rate limit, TLS, quota và điều khoản sử dụng.

### 4.3. Group

Group gom repository cùng format thành endpoint đọc chung khi Nexus version hỗ trợ. Ví dụ:

```text
docker-public (group)
  - docker-releases (hosted)
  - approved-base-images (hosted hoặc proxy)
  - dockerhub-proxy (proxy)
```

Consumer pull qua group; CI publish vào hosted. Thứ tự member, quyền và hành vi tag/manifest resolution cần xác minh theo Docker/OCI implementation. Không mặc định group Docker hoạt động giống hoàn toàn Maven group.

```mermaid
flowchart TD
    SRC["Source + Dockerfile"] --> CI["CI image builder"]
    CI --> SCAN["Scanner / policy gate"]
    SCAN --> SIGN["Signer / provenance"]
    SIGN --> HOST["Nexus hosted"]
    EXT["External registry"] --> PROXY["Nexus proxy"]
    HOST --> GROUP["Nexus group / pull endpoint"]
    PROXY --> GROUP
    GROUP --> NODE["Container runtime on node"]
    NODE --> RUN["Running workload"]
```

Sơ đồ tham khảo; scan/sign có thể diễn ra trước hoặc sau push tùy công cụ. Orchestrator/runtime mới thực hiện pull và chạy workload.

## 5. Image, tag, digest, manifest và layer

Image thường được tham chiếu như sau:

```text
registry.example.org/team/payments-api:2.7.1
```

Hostname/port xác định registry, path xác định namespace/image name, tag là nhãn giúp định vị manifest. Manifest mô tả config và layer blobs; OCI còn có image index cho multi-platform image.

### 5.1. Tag và digest

Tag như `2.7.1`, `stable` hoặc `latest` có thể được cập nhật để trỏ manifest khác. Tag thuận tiện nhưng không luôn là định danh bất biến. Digest thường có dạng `sha256:...` và xác định nội dung manifest theo hash. Pull theo digest giúp chỉ định chính xác một manifest đã kiểm chứng:

```bash
docker pull registry.example.org/team/payments-api@sha256:REPLACE_WITH_DIGEST
```

Thay placeholder bằng digest lấy từ registry hoặc release record đáng tin cậy. Với multi-platform image, digest của image index có thể khác digest manifest của từng platform; ghi rõ loại digest trong hồ sơ phát hành.

### 5.2. Manifest và layers

Manifest chứa descriptor tham chiếu config/layer. Layer là nội dung filesystem được truyền tới client. Nhiều image có thể chia sẻ layer cùng digest, nên mỗi tag không nhất thiết có bản sao vật lý đầy đủ độc lập.

Pull có thể lỗi ở bước lấy manifest, xác thực blob, redirect/object storage, truyền layer, timeout hoặc media type không tương thích. Tag hiện diện trên UI chưa chứng minh runtime tải được mọi layer.

### 5.3. Docker schema và OCI media types

Docker và OCI có media type/manifest representation khác nhau. Khi build multi-platform hoặc chuyển format, kiểm tra builder xuất manifest/index nào, Nexus version hỗ trợ loại đó không, proxy upstream có trả media type phù hợp không, runtime hỗ trợ OS/architecture nào và digest thuộc index hay platform manifest. Không chỉnh manifest/blob nội bộ bằng tay để khắc phục format mismatch.

## 6. Endpoint, DNS, TLS và reverse proxy

Docker client yêu cầu registry endpoint. Nexus có thể sử dụng connector port hoặc endpoint qua reverse proxy tùy triển khai. Ví dụ giả định:

```text
Registry endpoint: registry.example.org
Hosted repository: docker-releases
Reverse proxy: HTTPS :443
Nexus connector: port do quản trị viên cấu hình
```

Lấy hostname/port từ cấu hình Nexus và DNS thực tế. Không tự ghép URL theo mẫu Maven `/repository/<name>/` vì Docker Registry API có định tuyến và authentication challenge riêng.

Triển khai production nên dùng DNS ổn định, HTTPS với certificate hợp lệ, reverse proxy theo hướng dẫn Nexus Docker connector, giữ header cần thiết cho Registry API/Bearer token challenge, timeout/body-size phù hợp với layer upload/download, và kiểm tra redirect/chunked upload. Không expose cổng quản trị Nexus ra Internet để thay cho registry endpoint.

### 6.1. TLS trust

```bash
docker login registry.example.org
```

Client có thể hỏi credential tương tác hoặc dùng credential helper. Nếu có private CA, cài CA theo trust mechanism của Docker client/runtime. Không dùng insecure registry hoặc tắt TLS verification trong production.

Khi Kubernetes pull image, node runtime mới là máy kết nối registry. Laptop developer tin CA không chứng minh worker node đã tin CA; cấu hình trust ở đúng node/runtime hoặc managed platform.

### 6.2. Authentication challenge

Docker Registry V2 thường dùng challenge để client lấy token theo realm, service và scope. Trong Nexus, Docker Bearer Token Realm hoặc cơ chế auth liên quan cần cấu hình đúng với connector/reverse proxy. Tên realm và cách bật phụ thuộc phiên bản. Khi login trả 401, kiểm tra challenge header, hostname, HTTPS, realm, credential helper và quyền; không nhúng token vào URL.

## 7. Push và pull image qua Nexus

Giả sử CI build local image:

```bash
docker build -t payments-api:2.7.1 .
```

Gắn registry path:

```bash
docker tag payments-api:2.7.1 registry.example.org/team/payments-api:2.7.1
```

Đăng nhập và push:

```bash
docker login registry.example.org
docker push registry.example.org/team/payments-api:2.7.1
```

Đường dẫn image phải khớp connector/hosted repository. Cách định tuyến có thể khác theo connector và reverse proxy; xác minh endpoint cụ thể thay vì sao chép ví dụ.

Pull theo tag:

```bash
docker pull registry.example.org/team/payments-api:2.7.1
```

Hoặc pull theo digest:

```bash
docker pull registry.example.org/team/payments-api@sha256:REPLACE_WITH_DIGEST
```

Pull thành công chỉ cho biết client có thể lấy image trong ngữ cảnh đó. Nó không chứng minh image đã scan, ký hoặc được phép deploy. Những kiểm tra này phải gắn với digest. Sau push, lưu image name, tag, manifest digest, platform, Git SHA, CI run, builder/base-image version, scan result, signature/attestation reference, repository và thời gian push.

## 8. Ranh giới build, scan, sign và runtime

### 8.1. Build

Builder đọc Dockerfile/context, tải base image, thực hiện build stages và tạo layer/manifest. Nexus có thể làm nguồn base image qua proxy hoặc nhận image sau build, nhưng không thực thi lệnh Dockerfile, không tạo layer từ source và không thay BuildKit/Buildah/Kaniko.

Khi build lỗi, phân biệt không tải được base image, lệnh trong Dockerfile thất bại, runner hết disk/cache, platform không phù hợp, hoặc build đạt nhưng push tới Nexus thất bại.

### 8.2. Scan

Scanner phân tích OS packages, thư viện ngôn ngữ và thành phần trong image. Scanner có feed, policy, exception và threshold riêng. Không giả định image tự động an toàn chỉ vì đã được lưu trong Nexus. Gắn kết quả scan với digest và thời điểm scan; nếu tag chuyển sang digest khác, kết quả của image cũ không tự áp dụng cho image mới.

### 8.3. Sign và provenance

Công cụ ký/attestation tạo chữ ký, certificate, provenance hoặc SBOM. Registry có thể phân phối dữ liệu liên quan nếu workflow và format hỗ trợ, nhưng Nexus không mặc nhiên xác minh chữ ký hoặc chứng minh image do builder đáng tin tạo ra.

Admission/deployment policy cần kiểm tra chữ ký/provenance: digest được ký bởi identity tin cậy, source repository/commit được phê duyệt, builder identity/workflow phù hợp, SBOM/attestation gắn với digest chính xác và exception có owner/lý do/thời hạn.

### 8.4. Runtime và orchestration

Kubernetes/container runtime thực hiện pull, unpack layer, tạo container và chạy process. Scheduler, probes, network policy, volume, resource limit, secret injection và autoscaling thuộc cluster/platform. Nexus chỉ cần sẵn sàng làm registry endpoint mà node có quyền truy cập.

`ImagePullBackOff` là trạng thái Kubernetes cho biết node không pull được image và đang retry; không phải mã lỗi riêng của Nexus. Đọc Pod events/runtime logs để biết lỗi gốc như unauthorized, not found, x509, DNS timeout hoặc manifest không hỗ trợ.

## 9. CI/CD và release có thể truy vết

```mermaid
flowchart TD
    G["Protected source commit/tag"] --> B["Build image"]
    B --> I["Record digest"]
    I --> S["Scan + policy"]
    S --> Q{"Gate passes?"}
    Q -- No --> F["Stop release"]
    Q -- Yes --> A["Sign / provenance"]
    A --> P["Push/promote in Nexus hosted"]
    P --> V["Pull by digest and verify"]
    V --> R["Release approval"]
    R --> D["Deploy using digest"]
    D --> O["Runtime monitoring"]
```

Thứ tự push/scan/sign tùy công cụ; có scanner cần image trong registry, có scanner phân tích local trước push. Điều quan trọng là scan/sign gắn với **cùng digest** được promote và deploy.

| Job | Endpoint/quyền nên có |
| --- | --- |
| Build từ pull request không tin cậy | Pull base image; không có quyền push release |
| Publish development | Push hosted dev, namespace giới hạn |
| Release publish | Push/promote hosted release qua protected job |
| Production deploy | Pull-only qua endpoint approved |
| Nexus administration | Admin riêng, có audit/change control |

Không cấp admin credential cho build runner hoặc secret push cho fork không tin cậy. Tách read/write nếu kiến trúc cho phép.

Ví dụ deployment Kubernetes dùng digest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: app
          image: registry.example.org/team/payments-api@sha256:REPLACE_WITH_DIGEST
```

Đây chỉ là ví dụ image reference; thay digest bằng giá trị được release pipeline xác minh. Cluster triển khai manifest; Nexus không triển khai workload.

## 10. Bảo mật namespace, quyền và tag

Tách vai trò: developer pull image; CI development push vào namespace dev; release CI push/promote qua gate; production runtime pull-only; Nexus administrator quản trị connector/repository/group/realm. Kiểm quyền hiệu lực, anonymous access, token scope và reverse proxy auth. Reader không nên push hosted; runtime pull identity không cần delete/edit.

Dùng namespace rõ ràng như `team-a/payments-api`. Tránh tên image nội bộ/public mơ hồ trong cùng endpoint. Với proxy public, đánh giá namespace trùng và nguồn group thực tế. Thứ tự member không tự xác minh source hay signature.

Tag `latest`, `stable` hoặc `prod` có thể thay đổi. Quy trình release nên dùng tag versioned, hạn chế overwrite tag release theo tính năng/policy Nexus version hỗ trợ, lưu digest sau push, promote cùng digest qua môi trường, deploy bằng digest khi cần tái lập và audit thao tác retag/delete/policy change.

Không giả định Docker hosted có deployment policy giống Maven. Kiểm tra behavior thực tế của Docker format/version.

## 11. Retention, cleanup và storage

Image gồm manifest, config và blobs; nhiều image có thể chia sẻ layer. Xóa tag không nhất thiết giải phóng ngay byte vật lý nếu layer còn được manifest khác tham chiếu hoặc backend cần cleanup/compaction.

Retention cần xét số release cần giữ để rollback, tag dev có thể dọn sớm hơn, image đang được QA/cluster dùng, layer chia sẻ, digest trong deployment record, audit/incident/legal hold, backup và tốc độ tăng blob store.

Dùng cleanup policy/task Nexus hỗ trợ. Không xóa file blob hoặc sửa metadata nội bộ. Thử cleanup ở sandbox và xác nhận pull các digest cần giữ. Backup/restore phải xét metadata/database, blob store và cấu hình nhất quán; sau restore kiểm manifest, config, layers, tag, digest và pull end-to-end.

## 12. Runbook xử lý sự cố

| Triệu chứng | Lớp cần kiểm tra | Hướng điều tra |
| --- | --- | --- |
| docker login 401 | Auth/realm/token | Bearer challenge, credential helper, realm, role |
| Login được nhưng push lỗi | Hosted/write/upload route | Connector, path, token scope, body size, timeout |
| Layer lớn timeout | Proxy/network/storage | Timeout, upload buffering, disk/blob store |
| Pull 404 | Tag/path/member | Image path, tag, group member, upstream |
| Pull 403 | Read privilege/token scope | Runtime identity, anonymous policy, role |
| TLS certificate error | Client/node trust | Hostname, CA chain, trust store máy kết nối |
| Manifest media type error | Client/format | Docker/OCI schema, multi-platform index, version |
| Manifest được nhưng blob lỗi | Layer transfer/storage | Blob URL, redirect, range request, disk, logs |
| ImagePullBackOff | Kubernetes/node runtime | Events, imagePullSecrets, DNS/TLS, architecture |
| Tag mới nhưng workload chạy image cũ | Runtime cache/pull policy | Digest, rollout, imagePullPolicy, node cache |
| Image sai dù tag đúng | Mutable tag/source | Digest, manifest, hosted/proxy/group, provenance |
| Upstream rate limited | Proxy/upstream | Credentials, quota, cache, retry |

Với `ImagePullBackOff`, điều tra:
1. Image reference trong Pod có đúng registry/namespace/tag/digest?
2. Pod/ServiceAccount có imagePullSecret đúng namespace?
3. Worker node resolve DNS và kết nối HTTPS tới registry?
4. Node runtime trust CA và có credential đúng?
5. Manifest có platform phù hợp node?
6. Nexus log có thấy request không?
7. Nếu có, kiểm repository, member, privilege, upstream và blob store.

Không mặc định lỗi nằm ở Nexus chỉ vì image reference trỏ tới Nexus; request có thể chưa tới registry.

Mẫu incident record:

```text
Incident ID / thời điểm:
Nexus version / repository / group:
Registry hostname / connector / reverse proxy:
Client và runtime version:
Image reference (tag và digest):
Git commit / CI run / builder:
Push/pull request ID và HTTP error:
Manifest/media type / OS-architecture:
Authentication principal (không ghi token):
TLS/DNS/network observations:
Blob store và dung lượng:
Scan/sign/provenance reference:
Hành động, ảnh hưởng và kết quả xác minh:
```

Không đưa token, password, private key hoặc raw authorization header vào báo cáo.

## 13. Kiểm thử nghiệm thu trước production

1. Tạo image test nhỏ, có build ID.
2. Login bằng publisher có quyền write đúng hosted.
3. Push tag thử nghiệm.
4. Lấy manifest digest từ client/UI/API được hỗ trợ.
5. Pull bằng account read-only từ endpoint consumer dự kiến.
6. Kiểm digest và chạy test container ở sandbox.
7. Pull theo digest, không chỉ tag.
8. Kiểm proxy upstream bằng image public được phê duyệt.
9. Xác nhận reader không push; publisher không sửa repository config.
10. Kiểm TLS/DNS từ developer, CI runner và worker node đại diện.
11. Thử cleanup trong sandbox; kiểm digest cần giữ.
12. Ghi Nexus/client/runtime/reverse proxy versions và bằng chứng.

Duplicate tag, unauthorized push, missing manifest và upstream outage nên thử trong repository sandbox, không trên production.

## 14. Tình huống thực hành

**Tình huống A.** Build image thành công nhưng push không được.

**Đáp án:** Build và registry là hai bước khác nhau. Kiểm endpoint/connector, login, token scope, path, write privilege, TLS và reverse proxy. Không sửa Dockerfile nếu build local đạt mà push bị từ chối.

**Tình huống B.** Developer push thành công, Kubernetes báo ImagePullBackOff.

**Đáp án:** Node runtime là client pull. Kiểm image reference, imagePullSecrets, DNS/TLS trust ở node, network, read permission, manifest architecture và Pod events. Login từ laptop không chứng minh node truy cập được.

**Tình huống C.** Tag stable được cập nhật nhưng production vẫn chạy image cũ.

**Đáp án:** Tag mutable và runtime có cache/pull policy. So digest, rollout, imagePullPolicy và node cache; với release tái lập, deploy digest đã duyệt.

**Tình huống D.** Login được nhưng layer upload lớn timeout.

**Đáp án:** Kiểm reverse proxy, body size/upload buffering, timeout, connector và blob store. Auth thành công không chứng minh upload hoàn chỉnh.

**Tình huống E.** Scanner báo CVE nghiêm trọng dù image đã lưu trong Nexus.

**Đáp án:** Lưu trữ không đồng nghĩa đã scan/an toàn. Gắn scan với digest và áp release/admission gate; scanner/policy engine thực hiện phân tích.

**Tình huống F.** Đội muốn dùng Nexus thay Kubernetes.

**Đáp án:** Nexus phân phối image artifact; Kubernetes điều phối workload và runtime chạy container. Hai hệ thống tích hợp qua image reference/quyền pull nhưng không thay thế nhau.

**Tình huống G.** Sau cleanup, inventory còn tag nhưng pull layer thất bại.

**Đáp án:** Kiểm cleanup task, manifest/blob consistency, shared layer, storage và log. Xác minh backup/restore; không sửa blob thủ công.

## 15. Checklist nghiệm thu

- [ ] Nexus version/edition hỗ trợ Docker/OCI format cần dùng.
- [ ] Hosted, proxy và group có mục đích, member và endpoint rõ.
- [ ] CI publish vào hosted; developer/runtime pull từ endpoint được duyệt.
- [ ] DNS, HTTPS, CA trust, connector và reverse proxy được kiểm từ client thật.
- [ ] Bearer Token Realm/auth flow và role/read-write đã xác minh.
- [ ] Namespace nội bộ không bị proxy public cung cấp nhầm; tag overwrite có kiểm soát.
- [ ] Release lưu tag và digest; production có thể pin digest.
- [ ] Build, scan, sign, provenance và admission gate có owner rõ.
- [ ] Scan/sign result gắn với digest chính xác.
- [ ] Runtime/node có quyền pull, DNS, TLS và architecture phù hợp.
- [ ] Retention xét shared layers, rollback, audit và storage.
- [ ] Backup/restore bao gồm metadata và blob store nhất quán.
- [ ] Có runbook 401/403/404, TLS, timeout, media type và ImagePullBackOff.
- [ ] Push/pull/duplicate/unauthorized được kiểm thử trong sandbox.

## 16. Kết luận

Nexus container registry quản lý **image artifact và luồng phân phối**: hosted nhận image nội bộ, proxy cache upstream, group tạo endpoint pull tổng hợp khi được hỗ trợ. Registry lưu manifest/config/layer và phục vụ tag/digest; nó không tự build image, chạy container, điều phối Kubernetes, scan mọi image, ký artifact hay giám sát runtime.

Kiến trúc đáng tin cậy kết nối đúng thành phần: builder tạo image; scanner/signer kiểm tra và ghi provenance; Nexus lưu/phân phối artifact; cluster/runtime pull theo digest và thực thi policy triển khai. Khi xác định rõ endpoint, quyền, TLS, digest, retention và ranh giới trách nhiệm, tổ chức có thể dùng Nexus an toàn trong CI/CD mà không nhầm registry với toàn bộ nền tảng container.

