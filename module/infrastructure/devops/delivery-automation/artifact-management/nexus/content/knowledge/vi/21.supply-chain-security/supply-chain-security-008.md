# Thiết kế cách ly và xử lý artifact bị nghi ngờ mà vẫn giữ khả năng điều tra

## 1. Mục tiêu: ngăn sử dụng artifact nhưng giữ lại bằng chứng

Một artifact bị nghi ngờ có thể là package upstream chứa mã độc, image container bị thay thế, binary nội bộ bị phát hành nhầm, hoặc file được phát hiện có checksum/provenance không khớp. Phản ứng vội vàng bằng cách xóa ngay có thể làm mất bằng chứng về nguồn gốc, người publish, thời điểm, nội dung và các hệ thống đã tải artifact đó.

Bài học thuộc chương **Chuỗi cung ứng** của module vận hành Sonatype Nexus Repository. Mục tiêu là xây dựng quy trình xử lý để:

- Ngăn CI/CD, developer và môi trường triển khai tiếp tục tải hoặc sử dụng artifact đáng ngờ.
- Giữ lại bytes, metadata, checksum, audit log và dấu vết build để điều tra.
- Xác định artifact đến từ proxy upstream hay được publish vào hosted repository.
- Truy tìm pipeline, image, release và hệ thống có thể đã tiêu thụ artifact.
- Chỉ giải phóng, thay thế hoặc xóa artifact sau khi có quyết định của security/incident owner.
- Khôi phục luồng phát hành an toàn và lưu lại quyết định xử lý.

**Cách xử lý phụ thuộc nơi artifact đang nằm.** Repository Firewall quarantine bảo vệ luồng tải từ proxy khi policy được cấu hình ở proxy stage. Artifact nội bộ đã publish vào hosted cần quy trình cô lập riêng bằng quyền, endpoint, group membership và kiểm soát pipeline. Không giả định bật Firewall quarantine cho một proxy sẽ tự cách ly artifact đã được publish ở hosted.

> **Nguyên tắc ứng phó:** Contain trước, preserve evidence, investigate, decide, rồi mới remediate. Mỗi lần thay đổi trạng thái artifact phải có người chịu trách nhiệm, thời gian, lý do và bằng chứng trước/sau.

## 2. Phân loại sự cố trước khi hành động

Không phải mọi cảnh báo đều có cùng mức độ. Trước tiên cần ghi nhận điều gì khiến artifact bị nghi ngờ và loại nguồn dữ liệu liên quan.

| Tình huống | Ví dụ | Rủi ro cần đánh giá |
|---|---|---|
| Malware hoặc hành vi nguy hiểm | Repository Firewall đánh dấu Security-Malicious | Thực thi mã độc trong build/runtime |
| Integrity mismatch | SHA-256/digest khác release manifest | Artifact bị thay thế hoặc publish sai |
| Provenance không rõ | Không có commit/build attestation, publisher lạ | Không xác định được nguồn tạo |
| Vulnerability nghiêm trọng | Package có CVE khai thác được | Khai thác qua dependency/runtime |
| License/policy violation | Component không được tổ chức phê duyệt | Rủi ro pháp lý/chính sách |
| Package typosquatting/confusion | Tên gần giống package hợp lệ | Developer tải nhầm dependency |
| Secret bị đóng gói | Token/private key trong archive hoặc image layer | Lộ credential và lateral movement |
| Publish nhầm môi trường | Snapshot/dev artifact xuất hiện trong release | Không kiểm soát chất lượng/phát hành |

Phân loại sơ bộ:

- **Confirmed malicious:** có bằng chứng đáng tin cậy về mã độc hoặc hành vi độc hại.
- **Suspected:** dấu hiệu bất thường, chưa kết luận.
- **Policy blocked:** vi phạm policy nhưng có thể không phải malware.
- **Integrity/provenance failure:** không chứng minh được artifact đúng với bản đã build/phê duyệt.
- **False positive/accepted risk:** đã review và có quyết định chấp nhận có điều kiện.

Không tự hạ mức cảnh báo chỉ vì component tải được hoặc checksum hiện tại khớp với checksum do cùng một nguồn không đáng tin cung cấp.

## 3. Hiểu nơi artifact tồn tại trong Nexus

### 3.1. Proxy repository

Proxy lấy component từ remote repository và cache nội dung theo request. Repository Firewall có thể audit component khi developer/build yêu cầu; nếu policy action ở proxy stage là **FAIL**, component vi phạm có thể bị quarantine và không được download qua proxy đó.

Đây là đường kiểm soát trước khi dependency đi vào build. Tuy nhiên, quarantine trong proxy không xóa bản sao đã được tải vào:

- CI workspace hoặc dependency cache.
- Maven local repository, npm cache, Gradle cache hoặc package-manager cache.
- Docker daemon/containerd image store.
- Build artifact hoặc release bundle đã đóng gói.
- Developer workstation, test environment hoặc runtime deployment.

Nếu component đã từng được tải trước khi bị phát hiện, cần xử lý cả các bản sao đã phân phối.

### 3.2. Hosted repository

Hosted repository chứa component/image/file do tổ chức publish. Các cách cô lập có thể gồm:

- Gỡ repository khỏi group endpoint mà consumer đang dùng.
- Thu hồi quyền read/download của các role không thuộc incident response.
- Tạm dừng publisher credentials hoặc pipeline đang tạo thêm bản phát hành.
- Dùng endpoint/hosted riêng có quyền truy cập giới hạn để bảo toàn evidence.
- Cấm promotion/copy sang release repository cho tới khi có quyết định.

Không nên coi Repository Firewall proxy quarantine là cơ chế tự động chặn artifact trong hosted. Kiểm tra quyền truy cập trực tiếp vào hosted và mọi group chứa repository đó.

### 3.3. Group repository

Group cung cấp endpoint tổng hợp. Một artifact có thể vẫn truy cập được qua group ngay cả khi người vận hành đã điều chỉnh một URL member khác. Khi contain:

1. Tìm tất cả group có hosted/proxy member liên quan.
2. Kiểm tra member order và endpoint consumer đang sử dụng.
3. Gỡ hoặc thay đổi route/group membership theo change process.
4. Kiểm tra direct repository URL và group URL bằng consumer account.
5. Xác minh endpoint cũ, mirror, reverse proxy và cache không còn cung cấp nội dung.

Không chỉ gỡ artifact khỏi một group rồi kết luận đã chặn mọi đường truy cập.

## 4. Quy trình ứng phó tổng thể

~~~mermaid
flowchart TD
  A["Alert / report artifact đáng ngờ"] --> B["Ghi nhận incident và xác định owner"]
  B --> C["Xác định format, repository, path, digest"]
  C --> D["Preserve evidence trước thay đổi"]
  D --> E["Contain: chặn publish và download"]
  E --> F["Hunt các consumer/build/deployment đã dùng"]
  F --> G["Phân tích nguồn gốc, hash, logs và provenance"]
  G --> H{"Security owner quyết định"}
  H -->|False positive / approved| I["Release có kiểm soát, ghi rationale"]
  H -->|Artifact hợp lệ nhưng sai bản| J["Thay bằng release đã xác minh"]
  H -->|Malicious / không tin cậy| K["Giữ evidence, rồi remove theo incident plan"]
  I --> L["Theo dõi và đóng incident"]
  J --> L
  K --> L
~~~

Các pha không nhất thiết hoàn thành trong một lượt. Với sự cố nghiêm trọng, incident commander có thể yêu cầu containment ngay cả khi evidence collection chưa đầy đủ; khi đó cần ghi rõ bằng chứng nào có nguy cơ mất và lý do thay đổi khẩn cấp.

## 5. Bước 1 — Mở incident và xác định phạm vi

Tạo incident record trước khi sửa repository, trừ trường hợp cần hành động khẩn cấp để giảm thiệt hại.

Ghi lại tối thiểu:

| Trường | Nội dung |
|---|---|
| Incident ID | Mã sự cố nội bộ |
| Detected time | Thời gian phát hiện kèm timezone |
| Reporter/source | Người, hệ thống hoặc dashboard phát cảnh báo |
| Severity/status | Mức nghiêm trọng và trạng thái |
| Artifact identity | Format, name, version, path, tag hoặc digest |
| Repository | Hosted/proxy/group, tên repository và endpoint |
| Indicator | Malware name, CVE, hash mismatch, secret fingerprint hoặc policy |
| First known time | Thời điểm sớm nhất biết artifact tồn tại/tải về |
| Incident owner | Người quyết định containment/remediation |
| Evidence location | Nơi lưu evidence đã giới hạn quyền |

Xác định phạm vi không chỉ bằng tên và version. Hai artifact có cùng tên/version có thể có bytes khác nhau. Với container, ghi cả manifest digest, platform-specific manifest digest và image tag. Với file archive, ghi SHA-256 của đúng bytes đã tải. Với Maven/npm, ghi tọa độ package/version và hash từng asset khi có thể.

## 6. Bước 2 — Preserve evidence trước khi thay đổi

### 6.1. Bộ evidence tối thiểu

Trước khi xóa, move, redeploy, invalidate cache hoặc đổi group configuration, lưu:

- Artifact bytes hoặc bản evidence được bảo toàn theo quy trình pháp chứng.
- SHA-256/SHA-512 tính trực tiếp từ bytes thu được.
- Component coordinate, repository/path, version, tag và digest.
- Nexus Browse/API metadata và asset identifiers.
- Publisher identity, CI job/run ID, source commit và build timestamp.
- Request/audit logs, reverse proxy logs và firewall/quarantine event.
- Repository configuration snapshot: type, remote URL, group members, policy và permissions.
- Thời điểm capture, người thực hiện, công cụ và phiên bản công cụ.
- Các quyết định/changes đã thực hiện trước khi incident được mở.

Nếu cần bảo toàn chain of custody, ghi hash cho cả file evidence bundle và lưu bản sao read-only trong evidence store được security quản lý.

### 6.2. Audit log của Nexus

Nexus Audit capability ghi sự kiện khi user hoặc internal process thay đổi cấu hình, thêm hoặc xóa asset/component. Tài liệu Sonatype mô tả audit log tại:

~~~text
<data-dir>/log/audit/audit.log
~~~

Log được rotate hằng ngày và giữ tối đa 90 ngày theo tài liệu Auditing hiện hành. Vì retention có giới hạn, hãy export log liên quan sớm tới SIEM/evidence store theo quy trình tổ chức. Không giả định log còn đủ nếu incident chỉ được phát hiện sau nhiều tháng.

Tìm các event liên quan:

- User/service account đã upload hoặc xóa component.
- Thay đổi repository configuration, group members hoặc privilege.
- Thay đổi capability/quarantine setting.
- Thời điểm artifact xuất hiện hoặc bị thay thế.
- IP/host initiator và nodeId nếu triển khai nhiều node.

Không chỉnh sửa file audit log gốc. Nếu cần trích xuất, giữ bản gốc và tạo bản phân tích riêng.

### 6.3. Bảo toàn artifact mà không phá metadata

Không xóa trực tiếp blob bằng filesystem hoặc chỉnh sửa database. Blob storage và metadata của Nexus có quan hệ; thay đổi thủ công có thể gây inconsistency và phá bằng chứng.

Dùng phương pháp backup/snapshot được Sonatype hỗ trợ cho version/deployment. Nếu cần export file để phân tích, tải bằng endpoint được phép, ghi lại response/time/identity và hash ngay sau khi capture. Giữ bản evidence read-only riêng với bản làm việc của analyst.

### 6.4. Mẫu evidence manifest

~~~yaml
incidentEvidence:
  incidentId: "SEC-2026-0042"
  artifact:
    format: "docker"
    repository: "docker-hosted"
    name: "team-a/payment-api"
    tag: "4.8.1"
    digest: "sha256:FULL_MANIFEST_DIGEST"
  capture:
    capturedAt: "2026-11-30T10:15:00+07:00"
    capturedBy: "security-response"
    sourceEndpoint: "registry.example.org:18443"
    sha256: "ACTUAL_SHA256_OF_EXPORTED_FILE"
  provenance:
    publisher: "ci-release-account"
    pipelineRun: "release-84271"
    sourceCommit: "FULL_COMMIT_SHA"
  evidence:
    - "artifact.bin"
    - "audit.log.export"
    - "repository-config.json"
  custody:
    evidenceStore: "SECURE_EVIDENCE_LOCATION"
    readOnly: true
~~~

Đây là mẫu record nội bộ, không phải Nexus API schema. Không đưa secret, token hoặc private key vào evidence manifest. Digest container manifest và SHA-256 của file export là hai loại hash ở hai lớp khác nhau; ghi nhãn chính xác cho từng giá trị.

## 7. Bước 3 — Containment cho proxy và Repository Firewall

### 7.1. Repository Firewall quarantine

Repository Firewall có thể quarantine component khi policy violation action được đặt là **FAIL tại PROXY stage**. Component bị quarantine không được download thông qua proxy repository; build nhận lỗi cùng thông tin chi tiết và link tới component/quarantine view.

Quy trình cấu hình/kiểm tra:

1. Xác định IQ Server/Repository Firewall integration đang gắn với proxy repository nào.
2. Kiểm tra policy áp dụng và action tại Proxy stage.
3. Xác nhận policy có action FAIL cho loại vi phạm cần chặn.
4. Xác nhận capability Audit and Quarantine đang enabled cho repository.
5. Kiểm tra dashboard/repository results để biết component hiện đang quarantined hay chỉ có violation.
6. Test bằng component lab vi phạm policy trong môi trường an toàn.
7. Xác nhận consumer không tải được component trong trạng thái quarantine.

Quarantine là quyết định policy theo repository/proxy stage. Một component vi phạm nhưng action chỉ là WARN hoặc NO ACTION có thể vẫn được tải.

### 7.2. Không tắt quarantine để “sửa” build

Sonatype cảnh báo khi disable quarantine, các component đang bị quarantine có thể được giải phóng và trở nên tải được qua proxy. Bật lại quarantine sau đó không tự động quarantine lại những component đã được giải phóng; chỉ component mới được đánh giá theo lần bật lại.

Do đó:

- Không disable toàn bộ capability chỉ để một pipeline chạy qua.
- Không bỏ action FAIL khi chưa có quyết định risk acceptance.
- Nếu cần workaround, dùng dependency/version đã được security approve hoặc repository riêng được kiểm soát.
- Nếu lỡ disable, lập tức kiểm tra component đã được release và đánh giá lại từng component liên quan.
- Ghi rõ ai đổi setting, thời gian, lý do và các component chịu ảnh hưởng.

### 7.3. Component đã được tải trước khi quarantine

Quarantine ngăn download qua proxy trong trạng thái quarantine; nó không tự xóa bản đã có ở local cache hoặc build output. Nếu artifact có thể đã được tải:

1. Xác định lần tải đầu tiên và các request logs liên quan.
2. Tìm CI jobs/builds dùng component name/version/digest.
3. Kiểm tra package manager cache và runner images.
4. Xác định image/archive đã được publish tiếp vào hosted/release repository.
5. Xác định deployment/runtime đã nhận artifact.
6. Chuyển sự cố sang incident response nếu có khả năng thực thi hoặc compromise.

Tài liệu Sonatype về malware removal nhấn mạnh nếu malware đã xuất hiện trong repository mà chưa được quarantine, component có thể đã được tải vào môi trường phát triển; cần báo InfoSec để xử lý forensic ở môi trường đó.

## 8. Bước 4 — Containment cho hosted repository

Artifact nội bộ bị nghi ngờ cần xử lý theo luồng publish và quyền hiện hành.

### 8.1. Chặn đường publish trước

Nếu nghi ngờ pipeline hoặc publisher account đang tạo thêm artifact:

- Tạm dừng release job liên quan.
- Disable/revoke token của publisher nếu có dấu hiệu credential compromise.
- Tạm ngừng quyền add/edit trên repository hoặc namespace bị ảnh hưởng.
- Kiểm tra service account, role và các pipeline có dùng chung credential.
- Không xóa account/log trước khi giữ thông tin cần thiết cho điều tra.

Nếu publisher token bị lộ, thu hồi credential tại Nexus/identity system; chỉ xóa biến CI không làm token cũ mất hiệu lực.

### 8.2. Chặn consumer download

Chọn biện pháp theo kiến trúc:

1. Gỡ hosted repository khỏi group consumer đang dùng nếu việc đó không làm lộ đường vòng khác.
2. Thu hồi quyền read/browse của consumer role trên repository/namespace liên quan.
3. Thay đổi reverse proxy/routing theo change/incident process nếu có endpoint public.
4. Chặn deploy/promotion và mọi job mirror/copy tiếp artifact.
5. Với sự cố nghiêm trọng, cân nhắc tạm khóa endpoint/repository theo quy trình đã phê duyệt.

Sau thay đổi, test bằng consumer account thật qua:
- Hosted URL trực tiếp.
- Tất cả group URL chứa repository.
- Reverse proxy/registry hostname.
- Cache mirror và endpoint triển khai.

Không sử dụng account admin để chứng minh đã chặn; admin có thể vẫn có quyền đọc.

### 8.3. Cách ly vật lý/logical trong Nexus

Có thể thiết kế một hosted repository riêng dành cho evidence/quarantine với tên rõ ràng, blob store và role riêng. Chỉ incident response/security được đọc; consumer và CI thông thường không có quyền. Tuy nhiên, **không tự move/redeploy artifact nghi ngờ vào repository đó trước khi bảo toàn bytes, metadata và logs**.

Nếu cần sao chép để phân tích, tạo bản evidence có hash, lưu trong nơi read-only và ghi rõ đây là bản sao. Giữ artifact gốc ở vị trí có kiểm soát cho tới khi incident owner quyết định xử lý. Không đưa quarantine repository vào group consumer.

## 9. Staging và promotion: ngăn artifact chưa được duyệt đi tiếp

Nexus Staging trong các entitlement được cấp phép hỗ trợ luồng hosted repository theo các giai đoạn. CI có thể upload component vào staging repository, áp kiểm tra, rồi promote/move sang release repository. Staging hỗ trợ build tags, trạng thái, rule và promotion/discard; tài liệu Sonatype mô tả việc move giữa hosted repositories không tạo bản sao artifact.

Mô hình tham khảo:

~~~text
maven-dev-hosted
      |
      v
maven-staging
      |
  security + QA gate
      |
      v
maven-releases
~~~

Với image/container, topology phải theo format và khả năng Staging thực tế; không giả định mọi registry/group hỗ trợ promotion giống Maven. Đặc biệt, Docker writable repositories là member của Docker group có giới hạn Staging moves theo tài liệu Docker group.

Khi phát hiện artifact staging đáng ngờ:

- Đóng băng build tag/release candidate tương ứng.
- Chặn promotion/move sang release.
- Giữ build metadata và danh sách component của staging build.
- Không discard staging trước khi capture evidence.
- Nếu artifact đã promote, truy vết release repository và downstream consumers.

Staging không thay thế incident containment. Artifact đã ở release repository cần bị chặn trên endpoint thực tế và được điều tra.

## 10. Bước 5 — Điều tra nguồn gốc và blast radius

### 10.1. Xác định artifact identity

Với từng artifact, ghi:

- Format, name, version, repository, path, tag/digest.
- Asset/component identifiers do Nexus hiển thị.
- Hash của bytes thực tế.
- Publish/download timestamps nếu có.
- Upstream URL hoặc source commit.
- Publisher/service account và pipeline run.
- Policy/Firewall violations, CVE hoặc threat intelligence indicator.

Tên và version là khóa tìm kiếm ban đầu, không phải bằng chứng duy nhất về identity. Với Docker, pin và so sánh digest; với archive, hash bytes; với package format, capture tất cả asset liên quan như POM, tarball, wheel, manifest.

### 10.2. Truy tìm ai đã tải

Tìm access/request logs của Nexus, reverse proxy, gateway và CI. Liên kết request với:

- Principal/token identity.
- Source IP, runner/host hoặc cluster node.
- Timestamp và timezone.
- HTTP method/path/status.
- User-Agent/package-manager version nếu có.
- Build job/run ID và repository URL.
- Artifact name/version/digest nếu log có.

Không phải mọi log mặc định đều ghi đủ component identity hoặc user-agent. Nếu thiếu, cần tương quan thời gian, request path, proxy logs và build dependency graph. Thiết lập log/audit bổ sung sau incident để giảm khoảng trống trong tương lai.

### 10.3. Tìm downstream copies

Kiểm tra:

| Nơi có thể đã nhận artifact | Ví dụ cần tra |
|---|---|
| CI cache | Maven/Gradle/npm/Pip cache, Docker layer cache |
| Build output | JAR, ZIP, installer, SBOM, generated image |
| Container registry | Image tag/digest đã push tới hosted |
| Deployment | Kubernetes workload, VM, server, edge device |
| Release distribution | Raw download, package mirror, object storage |
| Developer workstation | Local package cache, Docker images |
| External consumer | Mirror, customer environment hoặc partner pipeline |

Nếu artifact có thể thực thi, đánh giá process execution, network activity, secret access và credential exposure ở các môi trường đã nhận nó. Nexus giúp truy vết repository activity nhưng không thay thế endpoint forensics.

## 11. Bước 6 — Phân tích và quyết định xử lý

Security/incident owner xem evidence và chọn một trong các hướng:

| Kết quả đánh giá | Quyết định |
|---|---|
| False positive, artifact đúng và được phép | Release khỏi quarantine hoặc mở lại quyền có kiểm soát |
| Vi phạm policy nhưng được exception có thời hạn | Ghi risk acceptance, owner, scope và expiry |
| Artifact đúng bytes nhưng thiếu provenance | Giữ blocked cho tới khi xác minh nguồn tạo |
| Artifact sai version/bytes nhưng không có malware | Thay bằng build đã xác minh; giữ evidence của bản cũ |
| Malicious/compromised | Giữ evidence, thu hồi phân phối và remove theo incident plan |
| Không thể kết luận | Duy trì cách ly, bổ sung phân tích và không tự động release |

Mọi exception cần có owner, lý do, component/digest cụ thể, repository, thời hạn và điều kiện review. Không dùng waiver cho một component version để vô tình chấp nhận mọi version cùng tên.

### 11.1. Giải phóng khỏi Repository Firewall quarantine

Repository Firewall hỗ trợ review violation và release component sau khi vấn đề được giải quyết hoặc policy violation được waiver theo quyết định. Automatic Quarantine Release có thể được cấu hình để release component khi không còn failing violations; phạm vi và entitlement của tính năng phụ thuộc sản phẩm.

Trước khi release:

1. Xác nhận component identity và digest.
2. Kiểm tra violation đã được resolve/waive đúng scope.
3. Xác nhận security owner chấp thuận.
4. Kiểm tra component không còn policy FAIL khác.
5. Release component theo giao diện Firewall.
6. Kiểm tra consumer pull qua proxy và ghi lại kết quả.
7. Theo dõi policy re-evaluation và audit trail.

Không release chỉ vì build đang bị chặn hoặc vì developer cần dependency gấp.

### 11.2. Loại bỏ component độc hại

Sonatype hướng dẫn tìm malware trong Repository Firewall dashboard, xác định name/version trong Nexus, sau đó xóa component khỏi proxy repository. Khi incident yêu cầu điều tra, phải giữ evidence trước bước delete.

Sau khi security owner cho phép xóa:

1. Capture artifact bytes/metadata/logs theo chain of custody.
2. Xác định tất cả repositories chứa component.
3. Xóa component bằng UI/API được hỗ trợ; không xóa blob trực tiếp.
4. Kiểm tra group và proxy endpoint không còn cung cấp component.
5. Theo dõi dashboard/Repository Health Check cập nhật.
6. Kiểm tra các bản sao downstream và thực hiện containment tương ứng.

Tài liệu Sonatype lưu ý malware banner có thể cần tới 24 giờ để cập nhật sau khi component bị xóa khỏi proxy repositories. Không lấy banner chưa biến mất làm bằng chứng việc xóa thất bại nếu API/Browse đã xác nhận; cũng không coi banner đã biến mất là bằng chứng các bản sao downstream đã an toàn.

## 12. Khôi phục release an toàn

Sau khi xử lý artifact:

1. Xác định artifact thay thế từ source commit/build đã được phê duyệt.
2. Build lại trong môi trường sạch nếu cần.
3. Chạy test, scan, policy evaluation và tạo SBOM/provenance.
4. So sánh bytes/digest với release manifest.
5. Publish thành version/tag mới hoặc release candidate mới theo policy.
6. Promote qua staging/security gate nếu workflow hỗ trợ.
7. Cập nhật deployment manifest/lockfile để pin version/digest đã xác minh.
8. Xác nhận consumer tải đúng artifact mới.
9. Theo dõi error rate và pipeline trong giai đoạn hậu sự cố.

Không tái sử dụng cùng version/tag mutable cho artifact thay thế nếu tổ chức cần traceability. Với container, deploy theo digest; với package, phát hành version mới hoặc quy trình yank/replace chính thức được ecosystem hỗ trợ.

## 13. Mẫu runbook containment

~~~text
INCIDENT: SEC-YYYY-NNNN
OWNER:
SEVERITY:
DETECTED_AT:
ARTIFACT_FORMAT:
ARTIFACT_NAME_VERSION:
REPOSITORY_TYPE:
REPOSITORY_NAME:
PATH_OR_TAG:
DIGEST_SHA256:
SOURCE_UPSTREAM_OR_COMMIT:
PUBLISHER_IDENTITY:
FIRST_KNOWN_DOWNLOAD:
EVIDENCE_LOCATION:

[ ] Capture bytes/hash/metadata
[ ] Export audit/request/reverse-proxy logs
[ ] Record repository/group/privilege configuration
[ ] Suspend affected publisher/pipeline
[ ] Block proxy download or hosted/group consumer access
[ ] Test direct endpoint and all group routes
[ ] Identify CI caches and downstream builds
[ ] Identify deployed workloads and runtime exposure
[ ] Security review and decision documented
[ ] Release, replace or delete with approval
[ ] Validate new artifact by digest/provenance
[ ] Record closure and prevention actions
~~~

Mẫu trên là checklist vận hành, không phải Nexus command/API. Ghi người thực hiện và timestamp cho từng thao tác. Không lưu token hoặc private key trong incident ticket.

## 14. Kiểm soát phòng ngừa sau sự cố

| Kiểm soát | Mục đích | Bằng chứng |
|---|---|---|
| Repository Firewall quarantine | Chặn component vi phạm policy tại proxy | Policy action FAIL, capability status và test |
| Private hosted repositories | Giới hạn read của artifact nhạy cảm | RBAC và direct/group URL tests |
| Staging/promotion | Không đưa candidate chưa duyệt vào release | Build tag, gate results, promotion log |
| Immutable release policy | Tránh thay đổi bytes dưới cùng version/path | Redeploy policy và digest records |
| Least-privilege publisher | Giảm khả năng publish sai/độc hại | Role review, token ownership |
| CI provenance/SBOM | Truy vết source/build/dependency | Attestation, SBOM, commit/run IDs |
| Audit log export | Giữ bằng chứng lâu hơn local retention | SIEM/evidence ingestion |
| Artifact access monitoring | Tìm request bất thường | Logs, dashboards, alerts |
| Consumer cache inventory | Biết artifact đã lan tới đâu | Cache/runner/node inventory |
| Restore/incident drill | Đảm bảo có thể điều tra và khôi phục | Drill record, RTO/RPO |

### 14.1. Cấu hình alert

Tối thiểu theo dõi:

- Security-Malicious hoặc quarantine event mới.
- Publisher đăng nhập từ host/IP không thường lệ.
- Upload component ngoài namespace hoặc giờ phát hành.
- Redeploy cùng path/version.
- Thay đổi group membership, repository privileges hoặc Firewall capability.
- Xóa component/repository hoặc đổi blob store.
- Tăng đột biến tải xuống artifact nhạy cảm.
- Audit log gần đạt retention hoặc không được ingest.

## 15. Những thao tác không được làm trong lúc điều tra

- Không xóa trực tiếp file blob hoặc sửa database Nexus.
- Không disable quarantine để làm pipeline xanh trở lại.
- Không xóa artifact trước khi capture evidence, trừ khi incident commander quyết định containment khẩn cấp và ghi rõ rủi ro mất evidence.
- Không chỉ xóa khỏi group mà bỏ quên hosted/proxy direct endpoint.
- Không cho rằng xóa từ Nexus thu hồi bản đã tải vào cache hoặc triển khai.
- Không dùng admin token để test consumer access.
- Không ghi token/secret vào incident evidence.
- Không release/waive violation chỉ vì version cần cho build.
- Không coi checksum do cùng nguồn đáng ngờ phát hành là bằng chứng provenance.
- Không chỉnh sửa audit logs gốc.

## 16. Bài thực hành: cách ly artifact nhưng bảo toàn điều tra

### Bài A — Component bị quarantine ở proxy

1. Tạo proxy lab gắn Repository Firewall capability.
2. Dùng policy test với action FAIL tại Proxy stage.
3. Yêu cầu component vi phạm trong môi trường lab.
4. Kiểm tra build nhận response và quarantine details.
5. Xác nhận component không tải được qua proxy.
6. Export Repository Results và ghi evidence.
7. Kiểm tra nếu component đã được tải trước đó thì cần hunt cache nào.

**Kết quả:** phân biệt component đang quarantined với component đã từng vào build cache.

### Bài B — Artifact nội bộ đáng ngờ trong hosted

1. Publish một file lab vào Raw hosted hoặc image vào Docker hosted.
2. Ghi hash, publisher identity và request/audit evidence.
3. Dùng endpoint consumer/group để chứng minh file có thể được truy cập.
4. Gỡ hosted khỏi group consumer hoặc thu hồi quyền read theo kịch bản lab.
5. Thử lại bằng consumer account qua direct URL và group URL.
6. Giữ artifact/evidence read-only, không xóa blob.
7. Kiểm tra publisher role đã bị chặn nếu pipeline được đánh dấu compromised.

**Kết quả:** consumer không còn tải được artifact qua các endpoint đã xác định nhưng evidence vẫn được bảo toàn.

### Bài C — Kiểm tra hậu quả khi disable quarantine

Chỉ mô phỏng trong môi trường lab:

1. Đưa một component test vào quarantine.
2. Ghi trạng thái và kết quả pull.
3. Disable quarantine theo kịch bản thử nghiệm.
4. Quan sát component cũ có thể được giải phóng.
5. Enable lại và kiểm tra component cũ có tự bị quarantine lại không.
6. Ghi quy tắc vận hành ngăn việc disable trong production.

**Kết quả:** hiểu vì sao disable/enable không phải cách pause/resume an toàn.

### Bài D — Điều tra và khôi phục

1. Tạo incident record với artifact identity và digest.
2. Export audit/request logs và repository configuration.
3. Tìm CI job/build dùng artifact.
4. Tạo artifact thay thế từ source commit sạch.
5. Scan, tạo manifest/SBOM và verify digest.
6. Publish version mới vào staging/hosted phù hợp.
7. Chạy consumer pull và deployment smoke test.
8. Ghi quyết định release/removal và đóng incident.

### Tiêu chí PASS

| Tiêu chí | Bằng chứng |
|---|---|
| Classification | Xác định loại cảnh báo và phạm vi |
| Identity | Có format/name/version/repository/digest |
| Evidence | Giữ bytes, hash, metadata, audit và request logs |
| Containment | Chặn publish/download qua direct và group routes |
| Firewall | Hiểu policy FAIL, quarantine và hậu quả disable |
| Hosted | Cô lập bằng RBAC/endpoint và giữ evidence |
| Blast radius | Tìm CI cache, build output, image và runtime |
| Decision | Có security owner và rationale |
| Remediation | Replace/release/delete có approval |
| Recovery | Artifact mới được xác minh bằng digest/provenance |

## 17. Câu hỏi tự kiểm tra

1. **Repository Firewall quarantine bảo vệ luồng nào?** Component vi phạm khi được yêu cầu qua proxy repository đã cấu hình.
2. **Hosted artifact có tự được quarantine bởi proxy capability không?** Không; cần quy trình containment hosted riêng.
3. **Policy action nào đưa component vào quarantine ở proxy stage?** FAIL.
4. **Tắt quarantine có thể gây hậu quả gì?** Component đang quarantined có thể được release và không tự quarantine lại khi bật lại.
5. **Vì sao phải giữ hash trước khi xóa?** Để nhận diện đúng bytes và chứng minh evidence không bị thay đổi.
6. **Audit log Nexus ghi gì?** Thay đổi cấu hình và thao tác thêm/xóa asset/component do user hoặc internal process thực hiện.
7. **Audit log local được giữ bao lâu theo tài liệu?** Tối đa 90 ngày; cần export sớm theo retention incident.
8. **Gỡ artifact khỏi group có đủ không?** Không; phải kiểm tra hosted/proxy direct URL và mọi group route.
9. **Artifact đã tải trước quarantine thì sao?** Hunt local cache, CI workspace, build output và deployment.
10. **Có nên xóa blob trực tiếp để chặn tải?** Không; dùng UI/API được hỗ trợ và giữ metadata nhất quán.
11. **Staging giúp gì?** Tách candidate, áp gate và promote/move giữa hosted repositories trong entitlement hỗ trợ.
12. **Ai quyết định release khỏi quarantine?** Security/policy owner theo quy trình waiver/approval.
13. **Checksum có chứng minh nguồn tạo không?** Không; cần provenance/attestation đáng tin.
14. **Khi nào xóa artifact?** Sau khi evidence đã bảo toàn và incident owner phê duyệt remediation.
15. **Làm sao xác nhận containment thành công?** Test bằng consumer account qua mọi direct/group/registry endpoint và kiểm tra downstream routes.

## Tài liệu tham khảo chính thức

- [Sonatype – Firewall Audit and Quarantine Capability](https://help.sonatype.com/en/firewall-audit-and-quarantine-capability.html): cấu hình audit/quarantine theo repository và tác động khi disable.
- [Sonatype – Firewall Quarantine](https://help.sonatype.com/en/firewall-quarantine.html): policy FAIL ở proxy stage và behavior component trong quarantine.
- [Sonatype – Guide to Removing Malware](https://help.sonatype.com/en/guide-to-removing-malware.html): tìm malware, xóa component proxy và báo InfoSec khi có khả năng đã tải vào môi trường phát triển.
- [Sonatype – Malware Risk](https://help.sonatype.com/en/malware-risk.html): Security-Malicious, Automatic Malware Management và remediation.
- [Sonatype – Auditing](https://help.sonatype.com/en/auditing.html): audit log, event attributes, rotation và retention.
- [Sonatype – Staging](https://help.sonatype.com/en/staging.html): hosted repositories, component tags, build và REST promotion/move.
- [Sonatype – Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): pipeline gates, promotion và không duplicate artifact.
- [Sonatype – Repository Results View](https://help.sonatype.com/en/repository-results-view.html): trạng thái component, violation và quarantine time.
- [Sonatype – Automatic Quarantine Release](https://help.sonatype.com/en/automatic-quarantine-release.html): điều kiện auto-release sau khi violation không còn fail.

*Tên repository, host, incident ID, artifact và digest trong ví dụ là giả định. Quarantine, Firewall, Staging và audit capability phụ thuộc Nexus version, edition/license và cấu hình IQ Server. Trong sự cố production, tuân theo incident response policy của tổ chức; giữ evidence trước thao tác xóa và kiểm chứng containment qua tất cả endpoint mà consumer thực sự dùng.*
