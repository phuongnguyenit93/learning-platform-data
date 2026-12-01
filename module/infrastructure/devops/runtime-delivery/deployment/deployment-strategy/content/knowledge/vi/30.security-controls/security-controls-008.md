# Xử lý phát hành bản vá bảo mật khi không thể chờ đủ chu kỳ thông thường

> **Phạm vi bài học:** Bảo mật và kiểm soát trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn tổ chức một luồng phát hành khẩn cấp khi lỗ hổng đang bị khai thác, có nguy cơ ảnh hưởng lớn hoặc bản vá cần được triển khai trước chu kỳ release thông thường. Trọng tâm là phân loại rủi ro, xác định phạm vi ảnh hưởng, rút ngắn thời gian ra quyết định, giữ các kiểm soát bảo mật thiết yếu, chọn chiến lược rollout phù hợp, xác minh sau triển khai và phục hồi an toàn.

## 1. Vì sao cần luồng phát hành bản vá khẩn cấp?

Chu kỳ release thông thường thường có lịch cố định: code freeze, kiểm thử đầy đủ, phê duyệt theo lịch, triển khai theo batch và observation window. Quy trình này phù hợp với thay đổi sản phẩm thông thường, nhưng có thể quá chậm khi:

- Lỗ hổng đã có exploit công khai hoặc đang bị khai thác thực tế.
- Một thư viện/runtime nền tảng có lỗ hổng ảnh hưởng nhiều service.
- Secret, signing key hoặc credential bị lộ và cần thay đổi ngay.
- Một endpoint public có thể bị truy cập trái phép hoặc thực thi mã.
- Vendor phát hành bản vá cho thành phần quan trọng và yêu cầu cập nhật gấp.
- Một security advisory cho thấy cấu hình hiện tại không còn biện pháp giảm thiểu đủ an toàn.

Trong tình huống này, chờ đến release train tiếp theo có thể làm tăng thời gian phơi nhiễm. Tuy vậy, triển khai vội một artifact không xác minh nguồn gốc có thể tạo thêm sự cố hoặc mở đường cho supply-chain compromise.

Luồng emergency patch rút ngắn thời gian chờ bằng cách ưu tiên công việc theo rủi ro, chạy song song các bước độc lập và dùng phạm vi kiểm thử phù hợp. Các gate chứng minh artifact đáng tin cậy, đúng mục tiêu và có khả năng phục hồi vẫn cần được duy trì.

~~~text
Security advisory / exploit signal
              |
              v
      Triage severity + exposure
              |
        +-----+------+
        |            |
   Contain now    Patch required
        |            |
        +------v-----+
          Emergency change
                 |
          Identify affected assets
                 |
          Build trusted patch
                 |
       Minimum security/quality gates
                 |
       Approve scope + rollout plan
                 |
       Canary / rolling / blue-green
                 |
       Verify fixed version and health
                 |
       Close exposure / retain evidence
~~~

## 2. Phân biệt emergency patch, expedited release và compensating control

Không phải mọi bản vá bảo mật đều cần cùng một quy trình. Cần phân biệt:

| Hình thức | Khi dùng | Mục tiêu |
| --- | --- | --- |
| **Emergency patch** | Exploit đang diễn ra hoặc rủi ro tức thời cao | Thay đổi artifact/runtime để loại bỏ lỗ hổng nhanh |
| **Expedited security release** | Lỗ hổng nghiêm trọng nhưng chưa có bằng chứng khai thác trực tiếp | Đưa bản sửa qua luồng rút gọn có kiểm soát |
| **Compensating control** | Chưa thể vá ngay hoặc cần thời gian chuẩn bị | Giảm exposure bằng WAF, network policy, disable feature, revoke access hoặc cô lập |
| **Scheduled patch** | Rủi ro đã được kiểm soát và có thể chờ lịch | Triển khai theo release cycle bình thường |

Compensating control không thay thế bản vá lâu dài nếu thành phần vẫn dễ bị khai thác. Nó là biện pháp tạm thời có owner, thời hạn và điều kiện gỡ bỏ.

### 2.1. Khi nào cần xử lý ngay?

Một lỗ hổng có thể cần emergency path nếu nhiều yếu tố cùng xuất hiện:

- Có exploit đang được sử dụng hoặc hướng dẫn khai thác đáng tin cậy.
- Thành phần dễ bị tấn công có thể truy cập từ Internet hoặc mạng không tin cậy.
- Code path dễ bị ảnh hưởng thực sự được bật và có thể đạt tới.
- Tài sản chứa dữ liệu nhạy cảm hoặc có quyền cao.
- Hậu quả có thể là remote code execution, auth bypass, data exfiltration hoặc privilege escalation.
- Không có compensating control đủ mạnh.
- Bản vá đã được vendor xác minh hoặc có cách khắc phục đáng tin cậy.

CVSS là một đầu vào hữu ích nhưng không tự quyết định urgency. Cần kết hợp exploitability, exposure, asset criticality, business impact và khả năng giảm thiểu trong môi trường thực tế.

## 3. Phân loại mức độ ưu tiên theo rủi ro thực tế

Triage cần đánh giá cả mức nghiêm trọng của lỗ hổng và khả năng hệ thống của tổ chức bị ảnh hưởng.

| Yếu tố | Câu hỏi cần trả lời |
| --- | --- |
| Exploit status | Có exploit in-the-wild, PoC hoặc chiến dịch tấn công đã xác nhận không? |
| Exposure | Thành phần có public-facing hoặc reachable từ mạng không tin cậy không? |
| Reachability | Ứng dụng có thực sự gọi code path bị lỗi không? |
| Asset criticality | Service có xử lý payment, identity, secrets hoặc dữ liệu nhạy cảm không? |
| Privilege | Thành phần chạy với quyền gì và có thể ảnh hưởng hệ thống nào? |
| Impact | Có thể đọc/sửa dữ liệu, thực thi mã, vượt xác thực hoặc làm gián đoạn dịch vụ không? |
| Patch confidence | Vendor patch có xác minh, release note và checksum/signature đáng tin cậy không? |
| Mitigation | Có thể chặn vector khai thác trong lúc chuẩn bị patch không? |
| Deployment risk | Patch có thay ABI, protocol, schema, runtime hoặc behavior quan trọng không? |

### 3.1. Ví dụ phân loại

| Tình huống | Hướng xử lý điển hình |
| --- | --- |
| RCE đang bị khai thác trên public endpoint | Emergency containment và patch ngay theo rollout có kiểm soát |
| Lỗ hổng nghiêm trọng trong package nhưng package không được load ở production | Xác minh reachability, exposure và asset; đặt deadline expedited |
| Lỗ hổng trong thư viện dev-only, không có trong runtime artifact | Ghi nhận phạm vi, cập nhật dependency và kiểm tra build chain |
| Credential bị lộ trên repository | Revoke/rotate credential ngay; điều tra access và phát hành config |
| Kernel/runtime vulnerability trên fleet | Áp dụng mitigation, chia nhóm node/VM, lập lịch restart/reboot và kiểm tra live patch support |
| Vendor chưa có patch | Cô lập/disable vector, tăng monitoring và theo dõi advisory cho đến khi có bản sửa |

Không kết luận “không ảnh hưởng” chỉ vì scanner không tìm thấy package name. Cần kiểm tra image layer, vendored dependency, static binary, runtime plugin, base image và bản sao package được đóng gói.

## 4. Xác định phạm vi tài sản bị ảnh hưởng

Trước khi triển khai, cần lập danh sách nơi có thành phần dễ bị tổn thương.

Nguồn inventory có thể gồm:

- Software Bill of Materials (SBOM) của artifact đang chạy.
- Container registry và image digest.
- VM/server inventory và package manifest.
- Function/runtime version và deployment package.
- Kubernetes workload, DaemonSet, node image và sidecar.
- Dependency lockfile và build provenance.
- Cloud service, managed runtime và provider advisory.
- CMDB/service catalog và owner của từng service.
- Region/account/project và môi trường staging/production.

### 4.1. Tìm theo artifact đang chạy

Danh sách source repository không đủ. Một service có thể đang chạy image được build từ commit cũ hoặc base image chứa package dễ tổn thương. Cần ánh xạ:

~~~text
Vulnerability / package version
              |
              v
       SBOM + image digest
              |
              v
    Running deployment inventory
              |
      +-------+--------+
      |       |        |
    K8s      VM     Serverless
   workload fleet   revision
      |       |        |
      +-------+--------+
              |
              v
      Owner + region + exposure
              |
              v
      Patch coverage / exception
~~~

### 4.2. Xác định owner và blast radius

Mỗi tài sản cần có owner, môi trường, mức exposure, criticality, release channel và trạng thái patch. Nếu package nằm trong base image được nhiều service dùng chung, ưu tiên cập nhật base image và lập danh sách tất cả image downstream cần rebuild.

### 4.3. Xác minh cả đường triển khai phụ

Kiểm tra worker, cron job, migration job, admin console, sidecar, build runner, bastion, image cache và disaster-recovery region. Một API đã vá nhưng worker vẫn chạy runtime dễ tổn thương có thể để lại đường khai thác.

## 5. Containment trong lúc chuẩn bị bản vá

Khi chưa thể phát hành ngay, giảm exposure trước nếu có thể làm an toàn.

Các biện pháp tạm thời:

- Chặn route hoặc endpoint bị ảnh hưởng tại WAF/API Gateway.
- Tắt tính năng hoặc protocol dễ bị khai thác.
- Hạn chế ingress bằng firewall/security group/network policy.
- Giảm quyền service account hoặc workload identity.
- Cô lập workload khỏi dữ liệu/segment không cần thiết.
- Tắt plugin/module dễ bị ảnh hưởng.
- Chặn egress đến đích không cần thiết.
- Tăng logging/detection cho dấu hiệu khai thác.
- Revoke hoặc rotate credential nếu có khả năng bị lộ.

### 5.1. Đánh giá tác động của mitigation

Một WAF rule quá rộng có thể chặn traffic hợp lệ. Network isolation có thể làm hỏng health check hoặc dependency. Disable feature có thể ảnh hưởng nghiệp vụ. Mỗi control cần owner, phạm vi, thời gian áp dụng, cách xác minh và điều kiện rollback.

### 5.2. Ghi nhận thời hạn

Mỗi compensating control phải có:

- Incident/change ID.
- Lỗ hổng và asset được bảo vệ.
- Owner chịu trách nhiệm.
- Ngày/giờ áp dụng.
- Cách kiểm tra hiệu quả.
- Expiry/review time.
- Điều kiện gỡ bỏ sau khi patch hoàn tất.

Không để temporary firewall rule, feature flag hoặc exception tồn tại vô thời hạn.

## 6. Emergency change: quyền quyết định và audit

Emergency release cần đường phê duyệt nhanh, nhưng vẫn phải xác định ai chịu trách nhiệm cho quyết định thay đổi production.

Thông tin tối thiểu của emergency change record:

- Security advisory/CVE hoặc incident reference.
- Lý do không thể chờ release cycle thông thường.
- Service, asset, environment và region bị ảnh hưởng.
- Risk assessment và exploit/exposure evidence.
- Artifact/version hiện tại và version mục tiêu.
- Test evidence và security scan result.
- Rollout strategy, batch size và stop condition.
- Rollback/roll-forward plan.
- Owner triển khai, approver và incident commander.
- Thời điểm bắt đầu, deadline và kết quả xác minh.

### 6.1. Break-glass approval

Có thể dùng quy trình break-glass khi người phê duyệt thông thường không sẵn sàng và trì hoãn tạo rủi ro cao. Cần:

- Quyền break-glass được cấp trước và giới hạn theo role.
- Có ít nhất một người chịu trách nhiệm phê duyệt độc lập khi tình huống cho phép.
- Ghi actor, lý do, timestamp và phạm vi.
- Credential đặc quyền có thời hạn ngắn.
- Audit log không thể bị sửa bởi người thực hiện.
- Review hậu kiểm trong thời hạn quy định.

Không dùng break-glass để bỏ qua kiểm tra nguồn gốc artifact hoặc triển khai một binary không xác định. Nếu phải chấp nhận test scope rút gọn, ghi rõ phần chưa kiểm tra và biện pháp giám sát bổ sung.

### 6.2. Phân biệt approval với thông báo

Approval là quyết định có trách nhiệm và có thể kiểm toán. Thông báo cho stakeholder không thay thế approval. Emergency change vẫn cần record để các nhóm liên quan biết release nào đang chạy và ai điều phối.

## 7. Những quality gate tối thiểu cần giữ

Luồng khẩn cấp có thể rút ngắn thời gian chờ, giảm test scope theo rủi ro và chạy song song các bước độc lập. Không nên bỏ các kiểm soát cốt lõi sau:

| Gate | Bằng chứng tối thiểu |
| --- | --- |
| Patch authenticity | Nguồn vendor/repository tin cậy, checksum/signature khi có |
| Scope validation | Xác nhận đúng package/version/asset bị ảnh hưởng |
| Code/build integrity | Build từ source/commit được kiểm soát, artifact digest rõ |
| Security scan | SCA/image scan và policy check cho artifact mới |
| Targeted tests | Test tái hiện lỗi đã sửa và regression liên quan |
| Compatibility | Runtime/config/schema/protocol tương thích |
| Deployment plan | Target, batch, health gate, stop condition rõ |
| Rollback/forward plan | Bản an toàn, dữ liệu và config phục hồi được |
| Approval/audit | Owner, approver hoặc break-glass record |
| Post-deploy verification | Xác nhận version đã vá và health/security signal đạt |

### 7.1. Những phần có thể chạy song song

- Inventory asset và xác minh advisory.
- Chuẩn bị test environment và kiểm tra patch notes.
- Build candidate và chuẩn bị rollout manifest.
- Kiểm tra quota/capacity và readiness của rollback target.
- Soạn mitigation và monitoring query.
- Chuẩn bị change record và thông báo nội bộ.

Không chạy song song hai thay đổi xung đột trên cùng production resource. Dùng concurrency lock cho release của cùng service/environment.

### 7.2. Test scope rút gọn có căn cứ

Ưu tiên test theo đường code bị ảnh hưởng, protocol, runtime và business critical path. Nếu chưa thể chạy full regression, ghi rõ phần còn thiếu, đánh giá impact và tăng monitoring/rollout guard. Không tuyên bố test PASS cho phần chưa chạy.

## 8. Xác minh patch và chuỗi cung ứng phần mềm

Bản vá khẩn cấp thường được phát hành trong thời gian áp lực cao, nên nguy cơ lấy nhầm package hoặc artifact giả mạo cũng tăng.

Kiểm tra:

- Advisory và release note đến từ vendor/maintainer chính thức.
- Package/version đúng với hệ sinh thái và runtime đang dùng.
- Checksum hoặc signature hợp lệ khi provider công bố.
- Dependency lockfile được cập nhật có chủ đích.
- Build runner và source repository được bảo vệ.
- Artifact được gắn digest bất biến.
- SBOM được tạo hoặc cập nhật.
- Image/package scan đạt policy đã định.
- Signature/provenance/attestation được lưu nếu pipeline hỗ trợ.
- Deployment chỉ tham chiếu artifact digest đã kiểm thử.

Ví dụ release manifest:

~~~yaml
release:
  service: checkout
  change_type: emergency-security-patch
  source_commit: "a1b2c3d4"
  artifact:
    image: registry.example.com/checkout
    digest: "sha256:REPLACE_WITH_VERIFIED_DIGEST"
  security:
    advisory: "CVE-YYYY-NNNN"
    fixed_component: "example-library"
    fixed_version: "4.8.2"
    sbom_reference: "artifact://security/checkout/sbom.json"
    signature_verified: true
  rollout:
    strategy: RollingUpdate
    initial_batch: 1
~~~

Các giá trị là placeholder minh họa. Không dùng digest hoặc CVE giả trong change record thật. Release manifest cần liên kết đúng artifact, advisory và môi trường.

### 8.1. Không dùng mutable tag làm bằng chứng

Tag như latest, stable hoặc security-patch có thể bị di chuyển. Ghi image digest hoặc package checksum để có thể chứng minh chính xác binary nào đã được triển khai.

### 8.2. Rebuild từ base image đã vá

Nếu lỗ hổng nằm trong OS/base image, cập nhật dependency ở application repository thôi có thể không đủ. Cần rebuild toàn bộ image downstream từ base image đã vá, scan lại và xác nhận các deployment đang chạy đã được thay.

## 9. Kiểm thử bản vá theo risk-based test plan

Một bản vá có thể sửa lỗ hổng nhưng thay đổi behavior hoặc gây regression. Chọn test theo thành phần bị ảnh hưởng.

| Loại kiểm thử | Mục tiêu |
| --- | --- |
| Reproduction test | Chứng minh điều kiện khai thác không còn hoạt động trong môi trường lab an toàn |
| Unit/regression | Xác minh code path được sửa |
| Dependency compatibility | Xác minh API/ABI/runtime version |
| Integration | Database, queue, cache, identity, network |
| Authentication/authorization | Không phát sinh bypass hoặc quyền dư |
| Performance | Latency, CPU, memory và startup |
| Startup/readiness | Process khởi động và đạt readiness |
| Security scan | Artifact không còn component/version bị chặn theo policy |
| Smoke test | Luồng nghiệp vụ quan trọng vẫn hoạt động |
| Rollback/forward rehearsal | Xác nhận cách phục hồi khả thi |

### 9.1. Reproduction test phải an toàn

Tái hiện lỗ hổng trong isolated lab hoặc test harness được kiểm soát. Không chạy exploit trên production để “xác nhận” bản vá. Có thể dùng regression assertion hoặc vendor-provided test để xác minh behavior an toàn.

### 9.2. Test config và data compatibility

Bản vá có thể thay đổi config key, TLS default, database driver hoặc protocol. Trong rollout nhiều phiên bản, stable và patched version có thể cùng truy cập state. Kiểm tra:

- Schema database và migration order.
- Event/message schema.
- Cache key/serialization.
- Session/token format.
- TLS/certificate trust.
- Secret rotation và permission.
- API/ABI compatibility với service phụ thuộc.

### 9.3. Test tối thiểu trước production

Ít nhất phải chứng minh candidate khởi động được, config hợp lệ, regression trọng yếu đạt, artifact đúng nguồn và có cách dừng/khôi phục. Nếu lỗ hổng đang bị khai thác nghiêm trọng, có thể rút ngắn soak time sau khi cân nhắc rủi ro, nhưng phải đặt guardrail và giám sát tăng cường.

## 10. Chọn chiến lược rollout cho emergency patch

Không có một chiến lược duy nhất phù hợp cho mọi bản vá. Chọn theo blast radius, thời gian phơi nhiễm, khả năng phục hồi, capacity và mức thay đổi.

| Chiến lược | Ưu điểm | Rủi ro/chi phí | Phù hợp khi |
| --- | --- | --- | --- |
| Recreate | Đơn giản, bảo đảm thay toàn bộ process/image | Downtime trong lúc dừng và khởi động; blast radius có thể tập trung | Service nhỏ, chấp nhận downtime hoặc cần restart toàn bộ runtime |
| Rolling Update | Thay theo batch, giữ một phần capacity | Mixed-version, cần compatibility và đủ capacity | Workload nhiều replica, patch tương thích và cần giảm downtime |
| Blue-Green | Có pool cũ để failback nhanh, candidate kiểm thử riêng | Chi phí chạy hai pool, dữ liệu dùng chung cần tương thích | Service quan trọng, cần chuyển traffic nhanh và có capacity |
| Canary | Blast radius ban đầu nhỏ, quan sát dưới traffic thật | Tăng thời gian triển khai và yêu cầu metric tốt | Patch có thay đổi behavior, dependency hoặc runtime cần quan sát |

### 10.1. Khi exploit đang hoạt động

Một Canary 1% kéo dài nhiều giờ có thể để phần lớn traffic tiếp tục chạy trên phiên bản dễ bị khai thác. Khi đó, có thể chọn:

- Áp dụng containment trước để giảm exposure.
- Dùng batch lớn hơn sau khi candidate qua gate tối thiểu.
- Triển khai song song theo zone/region nếu capacity cho phép.
- Dùng Rolling Update nhanh với maxUnavailable được tính theo availability.
- Dùng Blue-Green để cutover nhanh khi candidate đã được xác minh.
- Giữ Canary ngắn, có stop condition và deadline rõ.

Quyết định phải cân bằng rủi ro tiếp tục phơi nhiễm với rủi ro triển khai. Không mặc định “Canary luôn an toàn nhất”.

### 10.2. Thứ tự ưu tiên

- Nếu patch không thay behavior và tương thích tốt: Rolling Update có thể hiệu quả.
- Nếu cần restart toàn bộ runtime/kernel: chia node/VM thành batch và kiểm tra capacity.
- Nếu patch có rủi ro regression cao: Canary hoặc Blue-Green.
- Nếu bản cũ không thể tiếp tục phục vụ an toàn: cần cutover nhanh hoặc containment, không kéo dài thời gian chạy song song.
- Nếu không có capacity cho hai pool: dùng Rolling Update có kiểm soát hoặc maintenance window.

## 11. Thiết lập rollout gate và stop condition

Trước khi phát hành, định nghĩa các điều kiện tiếp tục, tạm dừng và rollback/forward.

| Tín hiệu | Gate ví dụ | Hành động |
| --- | --- | --- |
| Patch coverage | Target batch chạy đúng fixed version/digest | Không chuyển batch tiếp nếu version sai |
| Readiness/availability | Đạt ngưỡng healthy đã định | Pause khi Pod/instance không Ready |
| Error rate | Không vượt baseline + threshold | Dừng ramp/điều tra |
| Latency | p95/p99 không regression nghiêm trọng | Hold hoặc route back |
| Authentication failures | Không tăng bất thường | Kiểm tra config/credential |
| Security detection | Không còn signal khai thác đã xác định | Escalate nếu tiếp tục thấy exploit |
| Resource saturation | CPU/memory/connection trong giới hạn | Scale hoặc giảm batch |
| Business invariant | Không duplicate/lost transaction | Dừng ngay nếu sai |
| Version coverage | Không còn asset vulnerable trong scope | Chỉ đóng incident khi có evidence |

### 11.1. Đặt deadline cho từng batch

Emergency patch cần giảm exposure nhanh. Mỗi batch có timeout và owner. Nếu batch không đạt health trong thời gian định trước, dừng rollout để phân loại lỗi; không để pipeline treo không rõ trạng thái.

### 11.2. Dùng cả numerator và denominator

Error ratio thấp trên vài request không đủ chứng minh an toàn. Ghi tổng request, số lỗi, observation time và traffic mix. Với patch bảo mật, cần thêm evidence version coverage và security signal, không chỉ SLI ứng dụng.

### 11.3. Rollout nhiều region

Có thể triển khai theo thứ tự region/cell để giảm blast radius, nhưng nếu vulnerability public-facing toàn cầu, không để region dễ bị khai thác tiếp tục chờ lâu mà không có mitigation. Ghi rõ thứ tự và lý do ưu tiên.

## 12. Ví dụ Rolling Update trên Kubernetes

Ví dụ Deployment có bốn replica. Bản vá được build thành image digest mới và rollout theo batch:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
~~~

Trước rollout:

- Xác nhận image digest đã scan và ký/verify theo policy.
- Xác nhận config và secret reference.
- Kiểm tra PodDisruptionBudget và node capacity.
- Xác nhận database/event compatibility với Pod cũ.
- Xác nhận rollback target là phiên bản an toàn.
- Xác định batch, deadline và người điều phối.

Triển khai theo GitOps hoặc pipeline release đã phê duyệt. Các lệnh dưới đây chỉ minh họa cách quan sát:

~~~bash
kubectl -n production rollout status deployment/checkout --timeout=120s
kubectl -n production get deployment checkout
kubectl -n production get pods -l app=checkout -o wide
kubectl -n production get replicasets -l app=checkout
kubectl -n production get events --sort-by=.lastTimestamp
~~~

Nếu rollout thất bại, kiểm tra Pod events, readiness, image pull, config và dependency. Không chỉ dựa vào trạng thái command exit code.

### 12.1. PDB và Rolling Update

PodDisruptionBudget bảo vệ voluntary eviction qua Eviction API; nó không phải giới hạn cho Deployment controller trong Rolling Update. maxUnavailable và maxSurge điều khiển rollout. Cần tính riêng capacity cho rollout và node maintenance.

### 12.2. Không rollback mù quáng về image dễ tổn thương

Lệnh rollout undo có thể đưa Deployment về revision cũ. Chỉ làm vậy nếu revision đó không còn lỗ hổng đang xử lý hoặc có mitigation đủ mạnh được phê duyệt. Nếu revision cũ vẫn vulnerable, ưu tiên forward fix hoặc giữ workload cô lập/giảm exposure cho đến khi có bản an toàn.

Trong GitOps, cập nhật desired state trong Git theo quy trình; thao tác imperative trên cluster có thể bị controller reconcile ghi đè.

## 13. Vá VM, server và hệ điều hành

Bản vá OS/kernel/runtime có thể cần restart service hoặc reboot máy.

Quy trình:

1. Xác định package, kernel/runtime và image đang chạy.
2. Tạo machine image mới hoặc cập nhật package từ repository tin cậy.
3. Kiểm thử boot, agent, storage, network và application startup.
4. Drain một VM/node khỏi Load Balancer.
5. Cập nhật hoặc thay VM theo batch.
6. Reboot nếu patch yêu cầu.
7. Chạy preflight, readiness và smoke test.
8. Đưa máy trở lại LB và quan sát.
9. Tiếp tục batch tiếp theo khi gate đạt.
10. Xác minh toàn fleet đã chạy fixed package/kernel.

### 13.1. Live patching

Một số OS/kernel hỗ trợ live patch cho một số loại lỗi mà không cần reboot ngay. Phải xác minh:

- Kernel/distro/version có được hỗ trợ không.
- Advisory có nằm trong phạm vi live patch không.
- Patch đã thực sự được áp dụng và active chưa.
- Có cần reboot để áp dụng phần còn lại không.
- Security scanner/inventory có nhận diện trạng thái mới không.

Không coi package đã cài là kernel đang chạy đã được vá. Nếu patch yêu cầu reboot, cần ghi nhận máy nào còn pending reboot và deadline hoàn tất.

### 13.2. Fleet coverage

Dùng inventory để xác minh từng instance/host. Không đóng incident chỉ vì image mới đã được tạo; các máy đang chạy từ image cũ vẫn có thể còn dễ tổn thương.

## 14. Serverless và managed runtime

Với serverless, bản vá có thể nằm trong function package, container image, runtime version hoặc managed runtime do provider cập nhật.

Cần xác định trách nhiệm:

- **Customer-managed dependency:** rebuild package/image và deploy version mới.
- **Custom container base image:** rebuild từ base image đã vá.
- **Managed runtime:** kiểm tra provider advisory, runtime policy và deadline migration.
- **Layer/extension:** xác minh layer version và tất cả function sử dụng.
- **Edge/API gateway:** cập nhật policy/routing/config nếu vector nằm ở lớp edge.

Triển khai candidate revision/version, chạy smoke test, chia traffic nếu provider hỗ trợ và xác minh version thực sự xử lý invocation. Với runtime managed, không giả định provider update đã thay ngay mọi execution environment; kiểm tra thông báo, rollout semantics và telemetry.

## 15. Compensating controls và feature flag

Khi patch chưa thể deploy ngay, có thể giảm rủi ro bằng control tạm thời:

| Control | Trường hợp sử dụng | Cần xác minh |
| --- | --- | --- |
| WAF/API rule | Chặn request pattern hoặc route khai thác | False positive và coverage |
| Network isolation | Hạn chế nguồn truy cập | Dependency và health path |
| Feature flag OFF | Tắt code path dễ bị ảnh hưởng | Không còn đường gọi khác |
| IAM/role reduction | Giảm quyền khai thác sau khi xâm nhập | Quyền tối thiểu vẫn đủ cho service |
| Disable plugin/module | Thành phần tùy chọn dễ tổn thương | Không có dependency ẩn |
| Secret rotation/revoke | Credential có thể bị lộ | Consumer đã nhận secret mới |
| Egress restriction | Chặn kết nối đến đích không cần thiết | Không phá outbound hợp lệ |

Feature flag chỉ giảm exposure nếu mọi đường gọi tới code path đều được kiểm soát. Flag không thay thế patch nếu code dễ tổn thương vẫn reachable qua API, job nền hoặc worker khác.

## 16. Rollback, roll-forward và trường hợp không được quay lại bản cũ

Emergency security release có một khác biệt quan trọng: phiên bản trước có thể chính là phiên bản dễ bị khai thác. Vì vậy, rollback thông thường có thể làm mất tác dụng bảo vệ.

| Tình huống | Hướng xử lý |
| --- | --- |
| Patch gây regression, bản cũ không thuộc phạm vi lỗ hổng | Rollback về revision an toàn đã kiểm chứng |
| Patch gây regression, bản cũ vẫn vulnerable | Forward fix, containment hoặc cô lập; không route về bản vulnerable nếu chưa có mitigation |
| Patch thay config sai | Khôi phục config tương thích nhưng giữ fixed artifact nếu có thể |
| Patch làm lỗi schema | Forward migration/adapter; không down migration phá dữ liệu |
| Patch làm credential cũ không còn an toàn | Giữ credential mới, sửa consumer; không khôi phục secret đã revoke |
| Runtime/kernel patch yêu cầu reboot | Hoàn tất reboot theo batch; không đánh dấu máy pending reboot là fixed |
| Candidate bị compromise hoặc signature không hợp lệ | Dừng phát hành, thu hồi artifact và điều tra supply chain |

### 16.1. Rollback target phải là bản an toàn

Trước emergency release, ghi rõ:

- Artifact digest/version có thể quay lại.
- Bản đó có chứa lỗ hổng đang vá không.
- Mitigation nào cần duy trì nếu phải quay lại.
- Config/schema có tương thích không.
- Secret/certificate có còn hiệu lực không.
- Thời gian phục hồi và capacity cần thiết.

Nếu không có rollback target an toàn, runbook phải mô tả forward recovery và containment.

### 16.2. Roll-forward có thể an toàn hơn

Nếu bản cũ dễ tổn thương, cách phục hồi thường là sửa patch mới, triển khai bản fixed tiếp theo hoặc tắt chức năng liên quan. Giữ nguyên security control và không đưa traffic về binary dễ bị khai thác chỉ để khôi phục nhanh.

### 16.3. Data compatibility

Không chạy down migration trong incident nếu có thể làm mất dữ liệu hoặc khiến bản fixed khác không đọc được. Dùng Expand–Migrate–Contract, giữ schema backward-compatible và tách rollback artifact khỏi rollback data.

### 16.4. RTO và RPO trong emergency patch

- **RTO:** đặt thời gian tối đa để khôi phục dịch vụ an toàn sau khi patch gây regression hoặc rollout bị gián đoạn. Đo từ lúc phát hiện lỗi đến khi traffic đi qua phiên bản an toàn, health gate đạt và các thao tác đang chạy được xử lý.
- **RPO:** xác định mức mất dữ liệu nghiệp vụ có thể chấp nhận trong quá trình failback/forward recovery. Với order, payment và event đã commit, ưu tiên đối soát và compensation có audit thay vì xóa hoặc replay mù quáng.
- Nếu bản cũ còn vulnerable, RTO phải đo theo phương án forward fix/containment đã diễn tập; không dùng thời gian route về bản cũ làm mục tiêu phục hồi.
- Ghi rõ thời gian phát hiện, quyết định, scale/cutover, warm-up, verification và reconciliation để so sánh với mục tiêu.

## 17. Secret, certificate và credential rotation khi có sự cố

Nếu vulnerability liên quan đến khả năng đọc secret hoặc credential đã có dấu hiệu bị lộ, chỉ vá code là chưa đủ.

Quy trình:

1. Xác định credential/token/certificate có thể bị ảnh hưởng.
2. Kiểm tra audit log và access history.
3. Tạo credential mới hoặc certificate mới.
4. Cấp quyền tối thiểu và phân phối qua secret manager.
5. Chuyển workload sang credential mới.
6. Xác minh authentication/connection.
7. Revoke credential cũ theo incident policy.
8. Kiểm tra không còn consumer dùng secret cũ.
9. Lưu secret version reference, không lưu secret value.

Trong trường hợp credential chắc chắn bị compromise, không giữ credential cũ chỉ để hỗ trợ rollback. Có thể cần một compatibility bridge tạm thời nhưng phải dựa trên đánh giá rủi ro và thời hạn rõ ràng.

## 18. Xác minh sau triển khai

Sau rollout, cần chứng minh cả hai điều: service hoạt động bình thường và lỗ hổng đã được loại bỏ trên toàn bộ phạm vi.

### 18.1. Kiểm tra coverage

- Tất cả target trong scope chạy fixed package/version.
- Không còn Pod/VM/function cũ nhận traffic hoặc chạy background job.
- Base image và downstream image đã được rebuild.
- Node/host đã reboot nếu patch yêu cầu.
- Managed runtime đã ở version/policy đã xác nhận.
- Không còn image cache hoặc autoscaling template tạo instance vulnerable.
- Disaster recovery region và standby environment đã được cập nhật.

### 18.2. Kiểm tra security

- Scanner nhận diện fixed version.
- SBOM và artifact provenance được cập nhật.
- Advisory/vulnerability status được đối chiếu.
- Detection signal liên quan exploit giảm về mức mong đợi.
- WAF/network mitigation còn hiệu lực cho đến khi patch coverage đủ.
- Không phát hiện dấu hiệu compromise cần incident response riêng.

### 18.3. Kiểm tra service health

- Availability/readiness.
- Error rate và latency.
- CPU/memory/disk/network.
- Database connection/query.
- Queue lag/retry/DLQ.
- Authentication/authorization failure.
- Business invariant và transaction integrity.

Một deployment có thể thành công ở cấp orchestrator nhưng vẫn còn instance vulnerable trong fleet. Không đóng incident chỉ dựa trên “rollout complete”.

## 19. Theo dõi patch coverage và deadline

Dashboard emergency patch nên hiển thị:

| Trường | Mục đích |
| --- | --- |
| Advisory/CVE | Nhận diện lỗ hổng |
| Affected component | Package/runtime/base image |
| Fixed version | Phiên bản mục tiêu |
| Asset count | Tổng tài sản trong scope |
| Patched count | Tài sản đã xác minh fixed |
| Pending count | Tài sản chưa cập nhật |
| Exception count | Tài sản chưa thể vá và lý do |
| Mitigation status | Control tạm thời đang bật |
| Region/environment | Phạm vi triển khai |
| Last verified | Thời điểm xác minh gần nhất |
| Owner/deadline | Trách nhiệm và hạn hoàn tất |

Metric gợi ý:

- security_patch_assets_total
- security_patch_assets_verified
- security_patch_assets_pending
- security_patch_rollout_failures_total
- security_patch_version_mismatch_total
- security_mitigation_active
- security_exception_age_seconds
- security_patch_time_to_verified_seconds

Không dùng CVE, host ID hoặc secret làm metric label có cardinality cao nếu không cần. Chi tiết từng asset nên nằm trong inventory/ticket/audit record.

## 20. Runbook emergency security patch

### Giai đoạn A — Triage và containment

1. Xác nhận advisory, fixed version và exploit status.
2. Xác định exposure, reachability, asset criticality và blast radius.
3. Lập inventory artifact/VM/Pod/function bị ảnh hưởng.
4. Áp dụng mitigation tạm thời nếu patch chưa sẵn sàng.
5. Mở emergency change/incident record và chỉ định owner.

### Giai đoạn B — Build và verify

1. Lấy patch từ nguồn tin cậy.
2. Kiểm tra signature/checksum và release note.
3. Cập nhật dependency/base image.
4. Build artifact bất biến và tạo SBOM.
5. Scan image/package và xác minh provenance.
6. Chạy reproduction/regression test, integration và smoke test trọng yếu.
7. Xác nhận config/schema compatibility.
8. Ghi artifact digest, test evidence và rollout plan.

### Giai đoạn C — Approve và deploy

1. Xác nhận approver/break-glass authority.
2. Chọn Recreate, Rolling, Blue-Green hoặc Canary.
3. Đặt batch size, deadline, health gate và stop condition.
4. Kiểm tra capacity, PDB/Deployment strategy hoặc VM fleet capacity.
5. Deploy candidate theo scope ưu tiên.
6. Theo dõi health, security signal và patch coverage.
7. Dừng batch nếu gate fail; không tự động rollback về bản vulnerable.

### Giai đoạn D — Verify và close

1. Xác minh fixed version/digest trên mọi target.
2. Xác minh không còn worker/job/region dùng bản cũ.
3. Kiểm tra scanner, SBOM và security detection.
4. Kiểm tra business SLI và data integrity.
5. Gỡ compensating control chỉ khi patch coverage và owner approval đạt.
6. Ghi exception, residual risk và deadline còn lại.
7. Lưu audit evidence và hậu kiểm emergency change.

## 21. Bài thực hành: phát hành bản vá cho thư viện dễ tổn thương

### Mục tiêu

- Triage một advisory giả lập.
- Tìm các artifact và workload chứa dependency dễ tổn thương.
- Áp dụng mitigation tạm thời.
- Build patch artifact có digest/SBOM.
- Chạy minimum security/quality gates.
- Triển khai theo Rolling hoặc Canary.
- Xác minh patch coverage và quyết định rollback/forward.

### Điều kiện lab

- Repository checkout thử nghiệm.
- Container registry sandbox.
- Kubernetes namespace riêng hoặc VM fleet giả lập.
- SBOM và image/package scanner.
- Dashboard metrics theo version.
- Test database/queue sandbox.
- Advisory giả lập có fixed version rõ.
- Không chạy exploit trên production hoặc dùng secret thật.

### Thực hành A — Triage và inventory

1. Nhận advisory giả lập cho một thư viện trong runtime.
2. Xác định package/version và fixed version.
3. Tìm package trong lockfile và SBOM.
4. Ánh xạ image digest đang chạy tới Deployment/VM/function.
5. Ghi exposure, owner, region và criticality.
6. Phân loại emergency hoặc expedited release với lý do.

### Thực hành B — Containment

1. Xác định endpoint/code path có thể bị ảnh hưởng.
2. Tạo WAF/network/feature flag mitigation trong lab.
3. Chạy smoke test để phát hiện false positive.
4. Ghi owner, thời điểm và expiry của mitigation.
5. Xác nhận traffic/attack surface đã giảm theo kỳ vọng.

### Thực hành C — Build và test patch

1. Cập nhật dependency lên fixed version.
2. Rebuild image từ base image tin cậy.
3. Tạo SBOM và ghi digest.
4. Verify signature/provenance theo khả năng lab.
5. Chạy scanner và targeted regression test.
6. Chạy integration/smoke test.
7. Lưu test report và release manifest.

### Thực hành D — Rollout

1. Deploy candidate không nhận traffic hoặc ở batch đầu nhỏ.
2. Xác nhận readiness và fixed version.
3. Tăng batch/traffic theo gate.
4. Theo dõi error, latency, restart, resource và security signal.
5. Mô phỏng regression để kích hoạt stop condition.
6. Nếu bản cũ vẫn vulnerable, thực hành forward fix/containment thay vì rollback mù quáng.
7. Xác minh tất cả target trong scope.

### Thực hành E — Close

1. Đối chiếu inventory ban đầu và patched inventory.
2. Tìm instance/image/function còn version cũ.
3. Xác nhận worker, cron, standby region và autoscaling template đã cập nhật.
4. Gỡ mitigation theo approval khi coverage đủ.
5. Ghi thời gian từ advisory đến verified patch.
6. Lưu change record, evidence và bài học.

### Nhật ký lab

| Mốc | Evidence | Trạng thái | Quyết định |
| --- | --- | --- | --- |
| Triage | Advisory, exposure, affected assets | Scoped | Emergency/expedited |
| Containment | WAF/network/flag control | Verified | Giảm exposure |
| Build | Commit, digest, SBOM, provenance | Verified | Candidate ready |
| Test | Regression, scan, compatibility | PASS/known gap | Approve hoặc hold |
| Rollout | Batch, target version, health | Stable/failed | Continue/stop |
| Coverage | Patched/pending/exceptions | Measured | Close hoặc tiếp tục |
| Mitigation | Owner, expiry, removal evidence | Active/removed | Review |
| Close | Audit, SLI, security evidence | Complete | Hậu kiểm |

Không điền PASS nếu chưa chạy test. Ghi rõ sample, target count, version, digest, timestamp và exception.

## 22. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ dựa vào CVSS | Bỏ sót exposure và exploit thực tế | Kết hợp exploitability, reachability và asset criticality |
| Chỉ vá source repository | Image/runtime đang chạy vẫn chứa package cũ | Inventory theo SBOM và artifact digest |
| Tải patch từ nguồn không xác minh | Supply-chain compromise | Verify vendor source, checksum/signature và provenance |
| Bỏ toàn bộ test vì khẩn cấp | Patch gây outage hoặc không thực sự sửa lỗi | Giữ minimum gates và targeted regression |
| Canary quá chậm khi exploit đang active | Phần lớn hệ thống tiếp tục phơi nhiễm | Containment và rollout deadline/batch theo risk |
| Tăng batch quá nhanh khi patch có regression risk | Blast radius lớn | Chọn strategy theo impact và khả năng phục hồi |
| Rollback về bản vulnerable | Khôi phục lại lỗ hổng | Forward fix hoặc mitigation/containment |
| Chỉ kiểm tra Deployment rollout complete | Worker/VM/region khác còn vulnerable | Inventory-wide patch coverage |
| Quên autoscaling template/base image | Instance mới lại chạy bản cũ | Cập nhật image/template và cache |
| Gỡ WAF rule quá sớm | Exposure quay lại trước khi patch đủ coverage | Gỡ theo evidence và approval |
| Reboot chưa hoàn tất | Kernel cũ vẫn đang chạy | Theo dõi pending reboot và active kernel |
| Không rotate credential bị lộ | Kẻ tấn công tiếp tục dùng credential cũ | Revoke/rotate và xác minh consumer |
| Không giữ audit record | Không chứng minh được ai quyết định và bản nào chạy | Emergency change record và immutable evidence |
| Không có expiry cho exception | Temporary risk tồn tại vô thời hạn | Owner, deadline và review |
| Đóng incident theo số lượng deploy | Không biết asset nào đã thực sự được vá | Verify fixed version trên từng target |

## 23. Tự kiểm tra kiến thức

1. Khi nào cần dùng emergency patch thay vì chờ release cycle?
2. Vì sao CVSS không đủ để quyết định urgency?
3. Những thông tin nào cần có để xác định blast radius?
4. Compensating control có vai trò gì và cần điều kiện kết thúc nào?
5. Vì sao emergency change vẫn cần approval/audit?
6. Những quality gate nào không nên bỏ qua?
7. Vì sao cần xác minh signature, digest và SBOM của patch artifact?
8. Khi nào Rolling Update phù hợp hơn Canary?
9. Vì sao Canary nhỏ và kéo dài có thể không phù hợp khi exploit đang active?
10. PDB và Deployment maxUnavailable khác nhau thế nào khi vá trên Kubernetes?
11. Vì sao không được rollback mù quáng về phiên bản dễ tổn thương?
12. Khi nào cần roll-forward thay vì rollback?
13. Vì sao cập nhật package trên disk chưa chứng minh kernel đang chạy đã được vá?
14. Những target nào cần kiểm tra ngoài API Pod/VM chính?
15. Khi nào được gỡ mitigation tạm thời và đóng emergency change?

**Gợi ý đối chiếu:** (1) exploit/exposure/impact cao và thời gian chờ làm tăng rủi ro; (2) CVSS không phản ánh đầy đủ exploit in-the-wild, reachability và criticality nội bộ; (3) SBOM, digest, runtime inventory, region, owner, worker, job và standby; (4) giảm exposure trong khi chuẩn bị patch, cần owner/expiry/verification; (5) để xác định trách nhiệm, scope và quyết định production có thể kiểm toán; (6) patch authenticity, artifact integrity, targeted test, compatibility, rollout/rollback plan và post-deploy verification; (7) bảo đảm artifact đến từ nguồn/build đáng tin và đúng binary đã kiểm thử; (8) patch ít behavior change, workload nhiều replica và cần thay theo batch; (9) làm phần lớn fleet tiếp tục dễ bị khai thác; (10) PDB bảo vệ eviction qua API, Deployment maxUnavailable điều khiển rollout; (11) bản cũ có thể khôi phục chính lỗ hổng; (12) khi bản cũ không an toàn hoặc data/config đã tiến về trạng thái mới; (13) kernel có thể cần reboot/live patch activation; (14) worker, cron, sidecar, base image, autoscaling template và DR region; (15) coverage đã xác minh, security signal đạt, owner phê duyệt và không còn target cần control.

---

**Nguyên tắc vận hành:** emergency patch cần giảm thời gian phơi nhiễm bằng triage nhanh, inventory chính xác, build đáng tin và rollout theo blast radius. Giữ các gate chứng minh artifact và bản sửa an toàn; đặt stop condition và deadline; xác minh fixed version trên toàn bộ fleet. Nếu phiên bản cũ vẫn dễ bị khai thác, phục hồi bằng forward fix hoặc containment thay vì đưa hệ thống quay lại trạng thái không an toàn.
