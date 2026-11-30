# Đánh giá lỗ hổng image và quy trình xử lý bản vá

## 1. Bối cảnh và mục tiêu

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học triển khai ứng dụng trên Alibaba Cloud thông qua RAM, VPC, ECS, ACR, ACK, OSS, cơ sở dữ liệu và các dịch vụ quan sát. Ở chương **Bảo vệ hạ tầng và ứng dụng**, một rủi ro quan trọng là **container image chứa phần mềm dễ bị khai thác** hoặc bí mật, cấu hình thiếu an toàn và mã độc, ngay cả khi ứng dụng chạy bình thường.

Ví dụ xuyên suốt: một dịch vụ `orders-api` viết bằng Java/Spring Boot được đóng gói thành OCI image, đẩy lên **Alibaba Cloud Container Registry (ACR)** rồi chạy trên **Container Service for Kubernetes (ACK)**. Image có thể chứa JDK/JRE, thư viện hệ điều hành, các dependency Maven và mã của ứng dụng. Nếu phát hiện CVE trong một thư viện nền tảng, **sửa mã nguồn Java thôi chưa đủ**; cần biết CVE nằm ở lớp nào, có ảnh hưởng tới dịch vụ thật không, làm sao tạo image mới, và có thể chứng minh các Pod đang chạy đúng bản đã sửa hay không.

Sau bài học, người học có thể:

- Hiểu các lớp tạo nên image, khác biệt giữa **lỗ hổng đã biết (CVE)**, cấu hình sai, secret bị lộ và hành vi độc hại.
- Lập danh mục image theo **digest**, liên kết image trong registry với workload thực tế trên ACK và chủ sở hữu dịch vụ.
- Quét image qua **ACR Enterprise Edition**, **Security Center** hoặc công cụ CI phù hợp, biết điều kiện edition/region và giới hạn từng kiểu quét.
- Đánh giá phát hiện bằng **severity, khả năng khai thác, mức phơi bày, phạm vi ảnh hưởng và tính sẵn có của bản vá**, thay vì đếm CVE đơn thuần.
- Thực hiện vòng đời **phát hiện → ưu tiên → khắc phục trong nguồn build → rebuild → scan lại → ký → triển khai → xác minh runtime → theo dõi**.
- Thiết kế chính sách chặn image chưa đạt chuẩn trong pipeline/admission, quản lý ngoại lệ có thời hạn và xử lý bản vá khẩn cấp.
- Vận hành quy trình có bằng chứng audit, không làm lộ credentials, không tự ý sửa container đang chạy và không phát hành image mới chỉ vì quét một lần thấy ít CVE.

**Phạm vi:** kiến trúc dùng Alibaba Cloud ACR/ACK/Security Center và ví dụ Java 21. Những tính năng ACR/Security Center tùy thuộc edition, region, cấu hình và quyền; mọi ví dụ về CLI, SLA và chính sách là **mẫu học tập**, không phải chính sách bắt buộc của Alibaba Cloud.

## 2. Những gì thật sự nằm trong container image

Một OCI/container image thường gồm các **layer bất biến**, manifest, metadata và tham chiếu tới base image. Khi chạy Pod, container runtime tạo một writable layer bên trên image, nhưng layer đó **không** làm thay đổi image gốc được lưu trong ACR.

```mermaid
flowchart TB
    S["Mã nguồn Java + pom.xml<br/>Dockerfile + build config"] --> B["Build CI/CD"]
    O["Base image JRE + OS packages"] --> B
    B --> I["OCI image theo digest sha256:..."]
    I --> A["ACR Enterprise registry"]
    A --> SC["Quét CVE / secrets / baseline / malware"]
    SC --> G{"Đạt policy?"}
    G -->|Không| F["Ticket, triage, patch và rebuild"]
    F --> B
    G -->|Có| K["Ký và phát hành image digest"]
    K --> D["ACK admission + Deployment"]
    D --> P["Pod / container runtime"]
    P --> R["Giám sát và quét liên tục<br/>khi CVE mới được công bố"]
```

### 2.1. Các lớp rủi ro

| Thành phần | Ví dụ | Cách khắc phục thường gặp |
| --- | --- | --- |
| **Base image/OS packages** | `glibc`, `openssl`, `zlib`, distro package, JRE native libraries | Chọn base image được duy trì, cập nhật tag/digest và rebuild; kiểm tra bản vá backport của distro. |
| **JVM và Java runtime** | JRE/JDK lỗi thời hoặc có security fix mới | Nâng JDK patch version được hỗ trợ, cập nhật runtime image. |
| **Dependencies của ứng dụng** | `spring-web`, `jackson-databind`, thư viện transitive Maven/Gradle | Sửa BOM/dependency version, loại thư viện không cần, build lại artifact. |
| **Binaries và thư viện bên thứ ba** | CLI thêm vào image, thư viện native, agent giám sát | Nâng phiên bản hoặc loại bỏ, xác minh nguồn cung cấp và chữ ký. |
| **Dockerfile/build instruction** | `USER` thiếu, `COPY` quá rộng, secret trong `ARG`/`ENV`, file nhạy cảm | Sửa Dockerfile và build context, dùng BuildKit secrets, rebuild và kiểm tra layers. |
| **Malware hoặc file nhạy cảm** | Webshell, khóa riêng, token, `.env` được đưa vào layer | Cách ly artifact, điều tra sự cố, thu hồi/rotate secret, làm sạch nguồn và rebuild. |
| **Cấu hình runtime/cluster** | Pod đặc quyền, hostPath, egress mở, RAM role quá rộng | Sửa manifest, Pod Security Admission/RBAC/NetworkPolicy; **quét image không thay thế kiểm tra runtime**. |

**Đừng nhầm "image scan PASS" với "hệ thống đã an toàn".** Scanner có thể không phát hiện zero-day, lỗi logic nghiệp vụ hoặc một dependency tải động sau lúc container khởi động. Ngược lại một kết quả `HIGH` có thể cần kiểm tra phạm vi sử dụng, bản vá của nhà phân phối và mức phơi bày trước khi quyết định thứ tự xử lý.

### 2.2. Tag và digest không giống nhau

- `registry.example.invalid/team/orders-api:1.4.2` là **tag**; có thể bị ghi đè nếu không có immutable tag policy.
- `registry.example.invalid/team/orders-api@sha256:<digest>` xác định nội dung manifest image (thực tế còn phụ thuộc nền tảng/manifest list và architecture).
- Hai tag khác nhau có thể trỏ tới cùng một digest; cùng một tag theo thời gian có thể trỏ sang digest khác.
- Kết quả quét, bản kê thành phần (SBOM), chữ ký, kết quả test và bằng chứng phát hành nên gắn vào **digest cụ thể** để tránh rủi ro tag thay đổi sau khi duyệt.

Không lấy tên tag `latest` hoặc số phiên bản Java trong Dockerfile làm bằng chứng rằng Pod đã chạy bản an toàn. Cần kiểm tra **imageID/digest của container đang chạy**.

## 3. Tổng quan công cụ trên Alibaba Cloud

### 3.1. ACR Enterprise Edition: quét ngay tại registry

Trong **Container Registry Enterprise Edition**, vào **Instances → chọn instance → Security and Trust → Image Scanning** hoặc repository → Image Version → Security Scan (tên menu tùy giao diện). Tài liệu ACR công bố hai loại scan engine:

| ACR scan engine | Phạm vi chính | Lưu ý |
| --- | --- | --- |
| **Trivy Scan Engine** | Lỗ hổng OS packages và application dependencies | Cơ sở dữ liệu lỗ hổng được cập nhật; không hỗ trợ tính năng **Fix** cho system vulnerability trong ACR. |
| **Security Center Scan Engine** | System/application vulnerabilities, baseline risks, malicious samples | Có hướng dẫn và tính năng **Fix** với các system vulnerabilities được hỗ trợ; cần kích hoạt/quyền dịch vụ liên quan. |

ACR có **scan rule** khi push, quét thủ công và tích hợp delivery chain để chặn artifacts không đạt chính sách. **Không mặc định mọi registry hoặc mọi image đều được quét tự động**: phải kiểm tra đã bật rule/policy, edition, scan quota và trạng thái task. Tài liệu ACR có giới hạn đáng chú ý: Trivy engine có thể thất bại nếu **một layer vượt 3 GiB**; khi đó dùng engine khác hoặc giảm kích thước layer.

Sau scan, xem `CVE number`, severity, package, installed version, fixed version (nếu có), layer/location và trạng thái. Một bản quét cũ có thể đã mất giá trị khi có CVE mới; cần quét lại theo lịch và sau thay đổi digest.

### 3.2. Security Center: nhiều loại rủi ro và ảnh hưởng tới runtime

**Security Center → Protection Configuration → Container Protection → Container Image Scan** giúp quản lý scan/rủi ro image. Theo tài liệu năm 2026, các nhóm bao gồm:

1. **System Vulnerability**: OS/library lỗ hổng; một số trường hợp có quick fix.
2. **Application Vulnerability**: phụ thuộc/middleware ứng dụng; thường cần thay đổi version/config và rebuild.
3. **Image Baseline Check**: Dockerfile hoặc cài đặt bảo mật không đáp ứng baseline.
4. **Malicious Image Sample**: mã/file độc hại; cần điều tra nguồn gốc trước khi sử dụng.
5. **Sensitive Image File**: cấu hình hoặc file chứa credential/khóa riêng/thông tin nhạy cảm.
6. **Image Build Command Risks**: lệnh build có nguy cơ, ví dụ không khai báo `USER` hoặc đưa secret vào `ENV`.

**Điều kiện cấp phép quan trọng:** image scan là add-on của Security Center; bản tài liệu hiện hành nêu các edition có thể mua tính năng này gồm **Advanced, Enterprise, Ultimate và Value-added Plan**. Security Center có thể đồng bộ thông tin repository của **ACR Enterprise** và **Personal**, nhưng **scan image ACR thông qua tính năng này chỉ hỗ trợ ACR Enterprise Edition**. Đừng đồng nhất việc “thấy repository trên giao diện” với “được phép scan”.

Chi phí/quota theo loại dịch vụ và billing mode; không dùng mặc định một mức giá cố định. Trước khi bật scan rộng cho hàng nghìn digests, kiểm tra quota, region, thời hạn và bảng giá hiện tại.

> **Phân biệt nguồn:** ACR Image Scanning và Security Center Container Image Scan có thể dùng liên kết scan engine, nhưng là các luồng thao tác/quyền/tính phí và giao diện khác nhau. Nếu tổ chức đã có pipeline scan bằng Trivy/SCA riêng, cần thống nhất nguồn kết quả và trách nhiệm triage, tránh hiểu ba báo cáo trùng CVE là ba lỗ hổng riêng.

### 3.3. ACK: chặn khi triển khai, giám sát lúc chạy

Tại giai đoạn **deploy**, ACK có thể áp **validating admission webhook/image security policy** để từ chối workload dùng image không đạt điều kiện như chưa quét, severity vượt ngưỡng hoặc chữ ký không hợp lệ; hình thức chi tiết phụ thuộc addon/controller và edition có sẵn. Tài liệu ACK mô tả **kritis-validation-hook** để xác minh image signature tích hợp ACR/KMS. **Ký image giúp xác minh tính toàn vẹn và nguồn phát hành, không chứng minh image không có CVE.**

Ở **runtime**, Security Center có tính năng theo dõi image/container đang chạy và rủi ro phát sinh; kernel/node patching, kiểm soát đặc quyền và RBAC/NetworkPolicy là những lớp bảo vệ riêng. Scanner tĩnh không thay thế runtime detection, host vulnerability scanning và cập nhật node ACK.

### 3.4. Công cụ nên dùng ở đâu?

| Giai đoạn | Công cụ/phương thức | Câu hỏi cần trả lời |
| --- | --- | --- |
| Trước build | Maven/Gradle dependency scanning, secret scanning, SCA | Thư viện transitive nào có rủi ro? Build context có secret? |
| Ngay sau build | Local/CI Trivy/Grype, SBOM generator, container lint | Final image chứa gói gì và có CVE nào? |
| Sau push tới ACR | ACR Image Scanning, Security Center scan (theo edition) | Digest được lưu ở registry có đạt policy, task scan đã hoàn tất? |
| Trước triển khai | CI/CD gate, signing, admission verification | Artifact vừa được duyệt có đúng digest và signer không? |
| Sau triển khai | ACK inventory, Security Center/runtime, monitoring | Pod có dùng digest mới không? Có CVE mới xuất hiện? |

## 4. Xây danh mục image theo digest

Một chương trình patch không thể vận hành nếu chỉ có danh sách CVE mà không biết **image nào đang chạy ở đâu**. Danh mục tối thiểu nên lưu:

| Trường | Ví dụ | Công dụng |
| --- | --- | --- |
| Service/owner | `orders-api / team-orders` | Tìm người phải xử lý và phê duyệt. |
| Environment, region, cluster, namespace | `prod / Singapore / ack-prod / orders` | Nhận diện mức phơi bày và tài nguyên liên quan. |
| Registry/repository + digest | `.../orders-api@sha256:...` | Định danh artifact bất biến. |
| Build commit, release timestamp | `git commit`, build ID | Truy tìm nguồn, reproducible build và rollback. |
| Base image và Java dependency BOM | `JRE 21`, `Spring Boot BOM` | Xác định nguồn phát sinh rủi ro. |
| SBOM và scan timestamp | Link CycloneDX/SPDX, scanner/version/DB update | Đánh giá chất lượng và độ mới của bằng chứng. |
| Lỗ hổng mở, mức ưu tiên, ticket/SLA | CVE, severity, owner, due date | Điều phối xử lý và báo cáo. |
| Runtime status | số Pod và `imageID` | Chứng minh bản vá đã đi tới production. |

Đối với namespace có Deployment, StatefulSet, DaemonSet, Job/CronJob và init container, **đừng chỉ lấy danh sách Deployment**. Sidecar được inject bởi service mesh hoặc agent cũng là image cần kiểm soát; việc chúng được nhà cung cấp quản lý không có nghĩa không cần theo dõi CVE.

### 4.1. Kiểm tra image trên ACK

```bash
# Liệt kê image reference đã khai báo trong PodSpec.
kubectl -n orders get pods \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\n"}{end}'

# Kiểm tra imageID/digest mà container runtime thực sự sử dụng.
kubectl -n orders get pod <orders-api-pod> \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.imageID}{"\n"}{end}'

# Gồm cả init containers nếu workload có:
kubectl -n orders get pod <orders-api-pod> \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{"\t"}{.imageID}{"\n"}{end}'
```

Các lệnh dùng cú pháp `jsonpath` của `kubectl` và Pod mẫu; phải thay tên/namespace thật. Trường `imageID` có thể chứa tiền tố tùy container runtime; đối chiếu digest với ACR repository và kiến trúc CPU của image. Khi kiểm tra toàn cluster cần quyền chỉ đọc đủ rộng; không cấp `cluster-admin` chỉ để inventory.

### 4.2. Vì sao push tag đã sửa mà Pod vẫn dễ bị ảnh hưởng?

Nếu Pod đang chạy từ digest cũ, push một image mới dưới **cùng tag** không tự làm process tải lại layer mới. Kubernetes Deployment cũng có thể không rollout nếu Pod template không thay đổi. Giải pháp đáng tin cậy:

1. Phát hành **tag phiên bản mới** và ghi nhận digest mới.
2. Cập nhật manifest/Helm/GitOps sang digest được duyệt.
3. Cho rollout theo chính sách rolling update/canary.
4. Xác minh `imageID` của **tất cả Pod Ready** và kiểm tra workload khác còn dùng digest cũ không.
5. Chỉ kết thúc ticket khi rủi ro của **runtime assets** đã giảm, không chỉ khi ACR có image mới.

## 5. Đọc kết quả scan đúng cách

Các trường thường gặp trong một finding:

```json
{
  "imageDigest": "sha256:example-digest-placeholder",
  "findingId": "CVE-EXAMPLE-0001",
  "severity": "HIGH",
  "package": "library-example",
  "installedVersion": "1.2.0",
  "fixedVersion": "1.2.4",
  "source": "os-package-or-application-dependency",
  "status": "OPEN",
  "detectedAt": "2026-11-29T07:00:00Z"
}
```

**Đây là bản ghi giả định**, `CVE-EXAMPLE-0001` không phải CVE thật; schema của Trivy, ACR và Security Center khác nhau. Đọc từng field:

- **CVE/advisory ID:** tra mô tả, ảnh hưởng, phương thức khai thác và nhà cung cấp.
- **Severity:** mức độ kỹ thuật; không đủ để quyết định ưu tiên nếu chưa biết ứng dụng có dùng code path liên quan.
- **Package/installedVersion/fixedVersion:** bằng chứng gói có trong image; fixed version có thể chưa công bố hoặc đã được nhà phân phối **backport patch** mà version number nhìn có vẻ cũ.
- **Location/layer:** nơi scanner thấy gói; một gói build tool chỉ xuất hiện ở **build stage** có thể không nằm trong final image, nhưng vẫn là rủi ro với CI build environment.
- **Image digest và scan time:** để nối kết quả với artifact triển khai; scan cũ thiếu CVE mới được công bố.
- **Status:** OPEN/FIXED/ACCEPTED/FALSE_POSITIVE phải có **bằng chứng** và audit; không tự đóng chỉ vì đã đăng ticket.

### 5.1. CVE severity không phải risk của tổ chức

Khi triage, kết hợp:

| Yếu tố | Câu hỏi |
| --- | --- |
| Khả năng khai thác | Có exploit public, đang bị khai thác thực tế hoặc nằm trong **CISA KEV** không? |
| Xác suất khai thác | **EPSS** gợi ý xác suất khai thác trong 30 ngày, nhưng không biết context riêng của doanh nghiệp. |
| Mức phơi bày | Image chạy API public qua ALB hay job nội bộ không nhận dữ liệu không tin cậy? |
| Quyền của process | Container chạy root/privileged, có mount socket host hay secret có quyền rộng không? |
| Lộ trình tấn công | Input từ bên ngoài có tới component/code path dễ bị ảnh hưởng không? |
| Mức ảnh hưởng | Có thể đọc dữ liệu khách hàng, chiếm tài khoản RAM, thoát container, làm gián đoạn dịch vụ không? |
| Bản vá | Có fixed version, mitigation hay vendor advisory xác nhận backport chưa? |
| Tính trọng yếu dịch vụ | Production thanh toán/đặt hàng hay môi trường thử nghiệm tách biệt? |

**CISA Known Exploited Vulnerabilities (KEV)** là nguồn tín hiệu về lỗ hổng đã được quan sát khai thác; **EPSS** của FIRST là ước tính xác suất có khai thác ngoài thực tế trong 30 ngày, **không phải** đánh giá tác động lên riêng công ty. Dùng chúng cùng CVSS, phạm vi phơi bày và asset importance, không thay thế triage kỹ thuật.

### 5.2. Một ví dụ ưu tiên xử lý

Giả sử scanner báo ba phát hiện:

| Finding giả định | Bối cảnh | Độ ưu tiên đề xuất |
| --- | --- | --- |
| A: Critical, có bằng chứng khai thác thực tế, image đang ở backend public và có quyền đọc secrets | Có đường tấn công rõ, ảnh hưởng dữ liệu nghiêm trọng | **Khẩn cấp:** cô lập/giảm phơi bày ngay; vá và kiểm tra khả năng bị xâm nhập. |
| B: High ở thư viện Java transitive, service chỉ chạy batch nội bộ; chưa xác định code path | Chưa có dữ liệu cho thấy bị khai thác, có fixed version | **Cao:** lập kế hoạch nâng dependency, test và scan lại; tiếp tục rà soát điều kiện thực thi. |
| C: Medium trong base distro, vendor thông báo bản package đã backport fix | Scanner có thể so semver thô và báo sai | **Xác minh:** kiểm tra advisory distro, đánh dấu false positive/accepted với tài liệu và ngày review. |

Đây là phân loại **minh họa**, không phải kết luận mặc định cho mọi CVE. Không biến "code path chưa tìm thấy" thành lý do vô thời hạn bỏ qua một lỗ hổng dễ bị khai thác.

### 5.3. SLA tham khảo cho tổ chức

Một ma trận SLA nội bộ có thể bắt đầu như sau rồi điều chỉnh theo threat model, ngành và yêu cầu pháp lý:

| Mức ưu tiên theo rủi ro thực tế | Bắt đầu triage | Mục tiêu khắc phục |
| --- | --- | --- |
| **P0**: đang bị khai thác, rủi ro chiếm quyền dữ liệu/hạ tầng | Ngay khi phát hiện | Mitigate ngay; phát hành bản vá nhanh nhất theo incident response. |
| **P1**: high/critical có đường khai thác tin cậy | Trong ngày | Khoảng 1–3 ngày làm việc theo khả năng thay đổi an toàn. |
| **P2**: high/medium có bản vá, ảnh hưởng hạn chế | Theo vòng quản lý lỗ hổng | Khoảng 7–30 ngày. |
| **P3**: low hoặc chưa có fix | Tại kỳ review | Theo chu kỳ release hoặc review định kỳ và threat intel. |

**Không dùng số ngày trên làm cam kết của Alibaba Cloud hoặc chuẩn pháp lý.** Một số lỗ hổng cần emergency change nhanh hơn; một số bản vá phức tạp cần mitigation và ngoại lệ được phê duyệt có thời hạn.

## 6. Quy trình xử lý bản vá end-to-end

```mermaid
flowchart TD
    A["ACR/Security Center/CI phát hiện finding"] --> B["Gắn digest, owner, runtime assets"]
    B --> C["Triage: severity + KEV/EPSS + exposure + fixed version"]
    C --> D{"Có đường khắc phục an toàn?"}
    D -->|Có| E["Sửa source/BOM/Dockerfile/base image"]
    D -->|Chưa| X["Mitigation + exception có hạn + theo dõi"]
    E --> F["Rebuild artifact và final image digest mới"]
    F --> G["Unit/integration tests + SBOM + scan lại"]
    G --> H{"Qua policy?"}
    H -->|Không| C
    H -->|Có| I["Ký image, promote digest, deploy canary"]
    I --> J["Rollout ACK + verify imageID/metrics"]
    J --> K{"SLO & security OK?"}
    K -->|Không| L["Rollback/contain và điều tra"]
    K -->|Có| M["Đóng ticket, lưu audit, rescan định kỳ"]
    X --> M
```

### Bước 1 — Phát hiện và định danh đúng đối tượng

1. Lấy kết quả scan với timestamp và engine/version/digest; không xử lý chỉ từ screenshot thiếu metadata.
2. Tìm image digest xuất hiện trong các workload ACK, namespace/region và những service owner có liên quan.
3. Tra nhà cung cấp gói và upstream advisory. Xác minh finding là OS, JDK, Java dependency, binary tự chép, config, malware hay secret.
4. Xác nhận có **fixed version** hoặc vendor mitigation, xem image có bị ảnh hưởng ở runtime (khác với build-only tool).
5. Mở ticket gắn **CVE + image digest + workload + owner + due date**; có thể một CVE ảnh hưởng nhiều image, một image chứa nhiều CVE.

### Bước 2 — Mitigate rủi ro trước khi có bản vá nếu cần

Với CVE bị khai thác, ưu tiên giảm nguy cơ **ngay khi triage**, ví dụ hạn chế public ingress, siết security group/NetworkPolicy, tắt tính năng dễ bị ảnh hưởng, chặn đường input độc hại, giảm quyền RAM/Pod, cô lập container nghi nhiễm. Mitigation **không** đồng nghĩa đã vá. Khi có dấu hiệu xâm nhập, đưa vào quy trình incident response: lưu bằng chứng, rotate secrets, rà soát access logs và bảo đảm môi trường sạch trước khi rollout.

Đừng sửa trực tiếp thư viện trong container đang chạy bằng `kubectl exec`: thay đổi sẽ mất khi Pod restart, không thể tái lập, làm lệch digest so với artifact đã kiểm tra và có thể không xử lý các replica khác.

### Bước 3 — Sửa đúng nguồn tạo image

Các tình huống:

- **Base image lỗi thời:** chuyển sang image/vendor được duy trì và bản patch mới hơn; pin digest đã phê duyệt trong Dockerfile hoặc quy trình build.
- **JDK/JRE vulnerability:** nâng Java LTS patch release và xác nhận runtime thật sự đi kèm image mới; không chỉ đổi biến `JAVA_VERSION` không được Dockerfile sử dụng.
- **Java dependency:** thay version/BOM trong `pom.xml`/`build.gradle`, kiểm tra transitive dependency, viết compatibility tests, tránh ép version gây lỗi ABI/API.
- **OS package:** cập nhật qua base image được nhà phân phối vá hoặc package manager trong build stage phù hợp; ưu tiên bản vá của distro thay vì tải binary không xác minh từ Internet.
- **Dockerfile baseline:** chuyển sang non-root, giảm build context, bỏ tools không cần ở runtime, hạn chế quyền file và kiểm tra cấu hình TLS.
- **Secret lộ trong image:** xóa khỏi cả **nguồn và các image layers**, revoke/rotate secret và rebuild; `RUN rm secret` ở layer sau **không xóa** nội dung secret đã được lưu ở layer trước.
- **Malware hoặc artifact không tin cậy:** không chỉ xóa file rồi tiếp tục dùng image cũ; tìm nguồn xâm nhập build/CI, kho package hoặc registry, sau đó xây dựng từ nguồn tin cậy.

### Bước 4 — Rebuild từ nguồn kiểm soát

Một Dockerfile Java mẫu **multi-stage**, tách Maven build tool khỏi image runtime và chạy bằng user thường. Ví dụ giả định Maven tạo file `target/orders-api.jar`:

```dockerfile
# Chọn và phê duyệt bản base image cụ thể theo policy nội bộ.
# Với môi trường production, pin digest đã được scan/duyệt.
FROM maven:3.9-eclipse-temurin-21 AS builder
WORKDIR /src
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=builder --chown=10001:10001 \
    /src/target/orders-api.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Lưu ý cho ví dụ:** tag `maven:3.9-eclipse-temurin-21` và `eclipse-temurin:21-jre` là lựa chọn minh họa; tại môi trường thực cần lấy digest trusted từ registry được phép, xác minh signature/provenance và phiên bản hỗ trợ. `-DskipTests` chỉ minh họa bỏ test trong bước **package image** vì unit/integration tests phải chạy riêng và PASS trước đó; không được coi bỏ test là tiêu chuẩn CI. Maven phải có cấu hình tạo đúng `orders-api.jar` và giải quyết dependencies từ nguồn tin cậy.

Một số điểm tăng bảo mật:

1. Dùng `.dockerignore` để loại `.git`, `.env`, khóa riêng, output thừa; cấu hình `COPY` chọn lọc.
2. Không dùng `ARG ACCESS_KEY_SECRET` hoặc `ENV PASSWORD=...` cho build credentials; với registry Maven private, dùng **BuildKit secret mount** hoặc cơ chế secret của CI, tránh in vào logs.
3. Chạy image cuối bằng **non-root** và không đưa Maven/compiler vào runtime.
4. Nếu base image đã có bản vá OS, rebuild để nhận bản vá; **không tin tag mutable** nếu chưa xác định digest thay đổi.
5. Đừng tự động cập nhật `apt upgrade` khi runtime container khởi động; update phải nằm trong build pipeline, có test và artifact mới.

### Bước 5 — Test, scan lại và tạo bằng chứng

Trước khi phát hành:

- **Unit/integration tests:** xác nhận chức năng, API contract, kết nối RDS/PolarDB, ApsaraMQ và các đường lỗi.
- **Smoke test:** image thực sự khởi động được trên architecture của ACK node, có readiness, chấp nhận traffic và shutdown đúng.
- **Regression tests:** version Java/lib update không làm thay đổi serialization, TLS handshake, database migrations hoặc latency vượt SLO.
- **Security scan:** quét **final digest** từ CI và ACR; có policy khi scan chưa hoàn tất/scan lỗi thì không cho deploy.
- **SBOM:** lưu danh sách dependencies/packages (CycloneDX hoặc SPDX) gắn với digest/build ID; có thể so sánh trước–sau.
- **Secret/malware/baseline scan:** không chỉ chạy quét CVE; kiểm tra image layers, cấu hình và file nhạy cảm.
- **Scan evidence:** xuất báo cáo có scanner/database version, CVE, fixed version, thời điểm, digest và trạng thái policy.

Ví dụ các lệnh **tham khảo tại máy build/lab được phép**:

```bash
# Sản phẩm Maven đã được test và tên artifact đã xác minh.
docker build -t registry.example.invalid/team/orders-api:1.4.3 .

# Quét final image bằng Trivy nếu CI đã cài công cụ:
trivy image --scanners vuln,secret,misconfig \
  --severity HIGH,CRITICAL \
  registry.example.invalid/team/orders-api:1.4.3

# Ví dụ tạo SBOM CycloneDX của image, nếu CLI hỗ trợ:
trivy image --format cyclonedx --output sbom.cdx.json \
  registry.example.invalid/team/orders-api:1.4.3

# Sau khi policy scan PASS mới push vào ACR được kiểm soát:
docker push registry.example.invalid/team/orders-api:1.4.3
```

`registry.example.invalid` là hostname minh họa **không có thật**. Trivy CLI và bộ scan plugins có thể thay đổi giữa versions: kiểm tra `trivy --help` cho phiên bản đã pin, xác nhận scan có **exit code khác 0** khi vượt ngưỡng (nhiều CLI in findings nhưng mặc định trả exit code 0). Không mặc định scan trong CI là toàn bộ ACR/SC scan; sau push phải chờ task ACR hoàn tất và đối chiếu digest.

### Bước 6 — Ký, promote và kiểm soát triển khai

Trong môi trường ACR Enterprise phù hợp, có thể dùng **image signing** tích hợp **Key Management Service (KMS)** và ACK signature verification. Tài liệu ACR quy định **Advanced Edition** cho image signing và signing rule áp dụng **cho image được push sau khi rule tạo**, không tự ký ngược những image trước đó.

Quy trình khuyến nghị:

1. Build reproducible/traceable và scan image digest.
2. Chỉ ký artifact **đã vượt qua gate** hoặc thiết kế policy để chữ ký gắn với kết quả duyệt cụ thể.
3. Promote **đúng digest** từ staging lên production, dùng private ACR repository và RAM role có quyền tối thiểu.
4. Admission policy kiểm tra digest/signature/scanning state theo quy tắc đã thống nhất; thử deny policy trên cluster test trước.
5. Không dùng chữ ký cũ cho nội dung image mới; bản vá tạo digest mới cần scan/sign lại.

Chữ ký không ngăn một dependency có CVE bị ký nhầm nếu pipeline policy yếu. Ngược lại chính sách scan không ngăn image bị thay thế giữa build và deploy nếu pipeline vẫn dùng tag mutable. **Cần cả hai lớp bảo đảm**.

### Bước 7 — Rolling update trên ACK

Manifest mẫu tham chiếu **digest đã được duyệt**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.invalid/team/orders-api@sha256:<approved-digest>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
```

Đây là **template**, không phải manifest có thể áp dụng nguyên vẹn: thay registry/digest và kiểm tra ServiceAccount, security group, NetworkPolicy, resource requests/limits, writable paths, startup/liveness probes, PodDisruptionBudget và rollout chiến lược của ứng dụng. `imagePullPolicy: IfNotPresent` vẫn an toàn về nội dung khi **pin digest**, nhưng cần registry credentials/ACR private pull phù hợp.

Kiểm chứng sau deploy:

```bash
kubectl -n orders rollout status deployment/orders-api --timeout=5m
kubectl -n orders get pods -l app=orders-api -o wide

# Đối chiếu imageID Pod mới với approved digest ở ACR:
kubectl -n orders get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'

# Nếu rollout lỗi, xem events và log:
kubectl -n orders describe deployment orders-api
kubectl -n orders get events --sort-by=.lastTimestamp
```

Theo dõi **p95/p99, 5xx, startup failures, CrashLoopBackOff/OOMKilled, RDS connection pool, MQ backlog** và image scan status. Khi rollback vì functional regression, không vô thức quay lại bản đã biết bị khai thác; có thể cần release hotfix từ branch sạch hoặc biện pháp cô lập tạm được security phê duyệt.

### Bước 8 — Đóng finding dựa trên runtime, không dựa trên file mới

Chỉ chuyển ticket sang `FIXED` khi:

- Digest mới có scan mới nhất, đạt gate, SBOM/signature phù hợp.
- Pod/Jobs/daemonsets/sidecars liên quan đã cập nhật, digest cũ không còn chạy tại môi trường trong phạm vi ticket.
- Chức năng và SLO không suy giảm, monitoring/alert bình thường.
- Kết quả scan Security Center đã refresh/verify và trạng thái phản ánh đúng tài sản.
- Có link tới commit, image digest, scan result, deployment change, người phê duyệt và thời điểm kiểm tra.

Image cũ có thể còn trong ACR cho mục đích audit/rollback nhưng cần quarantine, hạn chế pull/không dùng để deploy và dọn theo retention policy có kiểm soát; không xóa vội bản duy nhất phục vụ điều tra incident.

## 7. Quy trình CI/CD kiểm soát chất lượng image

### 7.1. Pipeline đề xuất

```mermaid
flowchart LR
    PR["PR / commit"] --> UT["Unit tests + SCA + secrets scan"]
    UT --> BL["Build artifact + final image"]
    BL --> IS["Image scan + SBOM + policy"]
    IS -->|PASS| PU["Push ACR staging"]
    IS -->|FAIL| RF["Fail pipeline + ticket"]
    PU --> RS["Registry scan wait for completion"]
    RS -->|PASS| SG["Sign + promote approved digest"]
    RS -->|FAIL/UNKNOWN| RF
    SG --> AD["ACK admission verify"]
    AD --> CA["Canary/rolling update"]
    CA --> VD["Verify runtime digest + SLO"]
```

Một pipeline build image cần chú ý **race condition**:

- ACR scan sau push là tác vụ bất đồng bộ; **push thành công không có nghĩa scan PASS**.
- Chờ scan trả `Completed` với kết quả được gắn **đúng digest**, không chỉ trùng tag hiển thị.
- Nếu scan failed, timeout, DB nguồn chưa cập nhật hoặc không thể xác minh policy, **fail closed** cho production, có cơ chế retry thu thập kết quả theo giới hạn.
- Không đưa image vào production trong khi ticket CVE đã mở mà chưa có đánh giá/ngoại lệ phù hợp.
- Quyền **CI builder** và **production deployer** tách biệt: build không tự có quyền rộng tới cluster production.

### 7.2. Pseudocode điều kiện chất lượng

```text
on release_candidate:
  verify tests passed
  build OCI image
  determine immutable image digest
  create and archive SBOM for same digest
  trigger vulnerability + secret + malware + baseline scans
  wait scan completion with deadline
  if scanner failed or result missing:
      block release
  if active-exploited critical finding and no approved mitigation:
      block release
  if policy threshold exceeded and no time-bound exception:
      block release
  sign accepted digest
  promote exactly that digest
  deploy canary; inspect metrics and running imageIDs
  if health/SLO regression:
      stop rollout and apply safe rollback/containment procedure
  else:
      complete rollout and archive evidence
```

Pseudocode là **mẫu thiết kế**, không khẳng định có một CLI ACR duy nhất thực thi tất cả bước. Cần dùng API/delivery chain hoặc CI plugin được edition/region hỗ trợ, kiểm tra response và quyền thật. Các job scan và build phải có timeout/capacity để không làm nghẽn pipeline vô hạn.

### 7.3. Chính sách minh họa ở production

| Điều kiện | Cách xử lý |
| --- | --- |
| Scan chưa chạy, lỗi hoặc quá cũ so với policy | **BLOCK** hoặc yêu cầu scan lại; không giả định an toàn. |
| Known exploited/critical có ảnh hưởng production và chưa mitigated | **BLOCK** và kích hoạt xử lý khẩn cấp. |
| High, có fixed version và asset reachable | **BLOCK** hoặc yêu cầu phê duyệt ngoại lệ theo quy trình. |
| Medium/low chưa có fix, khó khai thác | Cho phép có điều kiện nếu được triage và theo dõi đến hạn. |
| Secret/token trong layer hoặc malware xác nhận | **QUARANTINE**, xử lý incident và phát hành từ nguồn sạch. |
| Image không có chữ ký/đúng provenance được phê duyệt | **BLOCK** khi admission signature policy đã áp dụng. |
| Phát hiện false positive | Document vendor advisory, scan evidence, người phê duyệt và ngày xét lại. |

Mức chặn phụ thuộc risk appetite của tổ chức; tăng policy quá đột ngột có thể làm workloads quan trọng không thể rollout. Nên áp ở môi trường test, chạy mode cảnh báo/audit trước (nếu công cụ hỗ trợ), kiểm tra ngoại lệ chính đáng rồi chuyển sang enforce. Không loại trừ mãi mãi cả một namespace production chỉ để bỏ qua một vài CVE.

## 8. Baseline bảo vệ image và workload

### 8.1. Build image nhỏ, tối thiểu đặc quyền

- Dùng **multi-stage** để build tools và cache không có mặt trong final image.
- Chọn base image đã duy trì, theo dõi security advisory và update cadence; image quá cũ có thể không còn bản vá.
- Chạy process bằng **UID không phải root**; bỏ capability không cần, chặn privilege escalation.
- Dùng filesystem chỉ đọc khi ứng dụng cho phép; nếu cần tệp tạm, tạo mount ghi riêng với dung lượng được giới hạn.
- Chỉ copy artifact runtime cần thiết, không copy source secrets/credentials, không dùng package manager để tự cập nhật trong lúc container khởi động.
- Có `.dockerignore`; quản lý build cache và private Maven credentials an toàn.
- Tối ưu architecture Linux/amd64, Linux/arm64 tương ứng ACK node; multi-arch image cần scan từng manifest/platform thích hợp nếu công cụ scan chỉ chọn một platform mặc định.

### 8.2. Runtime policy trên ACK

Ngoài quét image, cần thiết kế:

- **Pod Security Standards**: `restricted` khi khả thi; `seccompProfile: RuntimeDefault`, `runAsNonRoot`, `allowPrivilegeEscalation: false`, hạn chế hostPath/privileged.
- **ServiceAccount/RAM**: sử dụng quyền thấp nhất; không nhúng Alibaba Cloud AccessKey vào image.
- **NetworkPolicy/VPC**: chỉ cho egress tới RDS/OSS/ApsaraMQ cần thiết; dùng private endpoints và security groups.
- **Image pull**: ACR private repository, credential-free pull hoặc auth integration đúng edition; hạn chế quyền push/retag.
- **Node/ECS patching**: cập nhật ACK node OS/kernel/container runtime theo quy trình riêng; bản vá ở image **không** tự vá kernel của node.
- **Runtime monitoring**: Security Center, logs/traces, phát hiện hành vi lạ, Pod restarts, image drift và truy cập bất thường.

Đối với môi trường có `readOnlyRootFilesystem: true`, phải biết Java/Spring Boot thường sử dụng `/tmp` hoặc tệp logs/agents; cấu hình mount/caches phù hợp trước khi enforce để tránh lỗi vận hành.

### 8.3. Signing và admission là lớp chống thay thế artifact

ACR Advanced Edition hỗ trợ image signing tích hợp KMS với witness/signing rules; ở ACK có `kritis-validation-hook` để kiểm tra chữ ký. Chỉ bật enforcement khi đã ký các image nghiệp vụ và xử lý sidecar/agent được inject bởi platform; nếu không, những Pod quan trọng có thể bị từ chối tạo mới.

Một signature hợp lệ chỉ trả lời **"artifact có được ký bởi thực thể tin cậy không, và có bị sửa không?"**. Để trả lời **"artifact này có an toàn để chạy không?"**, phải kiểm tra scan policy, provenance, SBOM, build attestation và runtime security.

## 9. Xử lý tình huống đặc biệt

### 9.1. Không có fixed version

Nếu vendor chưa có bản vá:

1. Xác minh advisory, nguồn CVE và có package thật sự bị ảnh hưởng không.
2. Chọn mitigation tạm: tắt feature, giảm phơi bày, WAF/network controls, hạn chế quyền process, chặn input nguy hiểm.
3. Tạo **exception có thời hạn**: owner, lý do, bằng chứng rủi ro, phạm vi áp dụng, ngày review, kế hoạch update.
4. Theo dõi advisory và threat intel để khắc phục ngay khi fixed version xuất hiện.

Không thay một bản vá thật bằng WAF rule khi lỗ hổng có thể bị khai thác qua đường khác hoặc khi đã có dấu hiệu compromise.

### 9.2. Scanner báo CVE nhưng distro đã backport

Một số distro giữ version package gần như cũ nhưng đã backport security fix. Cần tra **vendor advisory**, package release/revision và proof từ nhà phân phối; không chỉ so chuỗi semantic version. Nếu xác nhận false positive, ghi tài liệu, liên kết advisory và thời hạn xét lại. Không bỏ qua mọi findings của cùng package trên tất cả image bằng một wildcard rộng.

### 9.3. CVE chỉ nằm trong build stage

Với multi-stage Dockerfile, final image thường không chứa Maven build tools và các package trong builder. Tuy nhiên một CVE ở builder có thể tác động đến **sự an toàn của quá trình build** hoặc artifact tạo ra. Do đó tách hai loại scan:

- **Runtime-image scan:** bảo vệ image đem đi chạy trên ACK.
- **Build-environment scan:** bảo vệ CI workers, builder images, Maven plugin, artifact repository và supply chain.

Không đơn giản xóa finding build-stage khỏi backlog; gán đúng owner và mức rủi ro riêng.

### 9.4. Secret bị đưa vào image

Nếu phát hiện Alibaba Cloud AccessKey, token DB, KMS key material hoặc private key:

1. Hạn chế pull/triển khai image, xác định ai đã truy cập.
2. Revoke/rotate secret và rà soát usage/audit logs theo incident response.
3. Xóa secret khỏi nguồn, image layers và build context; nếu đã được push, image cũ vẫn cần quarantine/xóa theo chính sách có xét forensic.
4. Rebuild sạch với BuildKit secret mounts hoặc credential injection **lúc runtime**, scan secret lại và xác minh Pod dùng digest sạch.
5. Rà soát phạm vi ảnh hưởng của các secret đã lộ; chỉ xóa file hoặc rotate sau khi sự cố kết thúc là không đủ.

### 9.5. Tính năng Fix image trong ACR/Security Center

ACR với Security Center scan engine có thể tạo image đã sửa cho **một số system vulnerabilities**; giao diện có thể cho lựa chọn overwrite/tạo image mới với hậu tố riêng. Đừng dựa vào chức năng này để kết luận các **Java dependencies, Dockerfile misconfigurations, secrets, malware** đều đã được vá. Trong production, ưu tiên lưu bản vá vào **Dockerfile/source/BOM và pipeline** để lần build sau không tạo lại CVE.

Nếu dùng automated fixing, cần ghi nhận digest mới, xác minh binary/application behavior, test và scan lại trước deploy. Không overwrite tag production đang được workload sử dụng nếu không có change control.

## 10. Case study: image đã sửa nhưng production còn CVE

Giả sử ACR báo lỗi `HIGH` trong base OS package của `orders-api:1.8.0`:

1. Đội phát triển nâng JRE image lên patch mới, build `orders-api:1.8.1`, ACR scan trả kết quả PASS.
2. Dashboard security vẫn báo 3 container đang chạy digest bị ảnh hưởng.
3. Kiểm tra `kubectl get deployment` cho thấy manifest dùng `orders-api:1.8.0`. Một Pod đã được restart vì thiếu memory nhưng vẫn pull digest cũ.
4. Đội phát triển cập nhật Deployment theo **digest** của `1.8.1`, canary một Pod, so p95/p99 và error rate, sau đó rollout hết.
5. Kiểm tra `containerStatuses[*].imageID` ở 3 Pod Ready cho thấy digest mới; Security Center scan/runtime inventory được cập nhật.
6. Ticket được đóng với bằng chứng scan result, commit fix, SBOM, digest và trạng thái rollout.

**Kết luận:** "đã có image sạch trong registry" không bằng "production đã được vá". Mục tiêu thực sự là tất cả workload liên quan đang chạy artifact đã được đánh giá.

## 11. Giám sát chất lượng bản vá và báo cáo

Tạo dashboard security theo **risk và coverage**, không chỉ tổng số CVE:

| KPI | Ý nghĩa |
| --- | --- |
| Tỷ lệ image digests có scan hợp lệ trong vòng chính sách | Kiểm tra coverage, tránh blind spots. |
| Số digests đang chạy có finding P0/P1 | Ưu tiên rủi ro thực tế ở production. |
| **MTTR patch** theo mức ưu tiên | Thời gian từ phát hiện đến runtime đã cập nhật và được xác minh. |
| Tỷ lệ findings được khắc phục đúng hạn | Đánh giá compliance với SLA nội bộ. |
| Số exceptions sắp hết hạn | Tránh bỏ qua CVE vô thời hạn. |
| Số artifact unsigned hoặc policy bypass | Theo dõi tính toàn vẹn supply chain. |
| Scan failures/missing results theo ngày | Phát hiện pipeline fail-open hoặc integration hỏng. |
| Tỷ lệ rollout thất bại sau security patch | Đo an toàn thay đổi và cần cải thiện test/canary. |

Không dùng chỉ số "CVE count" không chuẩn hóa để so các service khác nhau: image lớn có nhiều package sẽ có nhiều finding hơn, nhưng service nhỏ hơn vẫn có thể có rủi ro nặng hơn nếu public và đang bị khai thác.

Tài liệu audit cho mỗi security release nên chứa: image digest trước/sau, CVE/advisory, owner, threat assessment, patch version, scan engine/database timestamp, kết quả test, signature, change approval, deployment timestamp, runtime inventory và kiểm soát hậu triển khai. Tránh lưu credentials, tokens, nội dung khách hàng hoặc lộ thông tin chi tiết nhạy cảm vào ticket công khai.

### 11.1. Lịch vận hành đề xuất

- **Mỗi PR/release:** SCA, secret scan, image scan, quality gate, SBOM/provenance trước deploy.
- **Khi có digest mới:** quét ở ACR, phát hành chỉ sau scan completed/PASS.
- **Định kỳ:** rescan image đang chạy vì lỗ hổng mới được công bố dù digest không đổi; tần suất theo risk/quota/edition, kiểm tra hành vi thực của scanner.
- **Khi có thông báo khai thác khẩn cấp:** tra ảnh hưởng theo inventory/SBOM, mở incident/patch workstream thay vì chờ release định kỳ.
- **Hằng kỳ:** review exception, unsupported base images/JDK end-of-support, audit quyền registry và số liệu chi phí scan.

## 12. Bài thực hành

Các bài tập dưới đây chỉ dùng **repository, ACR instance và ACK namespace thử nghiệm** mà người học được phép quản trị. Không dùng image chứa malware thật hoặc credentials thật để thử scan; nên dùng **scan findings giả lập** hoặc image demo an toàn đã được tổ chức phê duyệt. Kiểm tra phí ACR/Security Center trước khi chạy nhiều lượt quét.

### Bài A — Inventory và scan một image Java

1. Dựng image Spring Boot Java 21 bằng Dockerfile multi-stage, gắn tag `orders-api:lab-1` và đẩy lên ACR repository test.
2. Trong ACR Enterprise Edition, chạy Image Scanning bằng Trivy engine nếu edition hỗ trợ. Ghi lại digest, thời điểm scan, severity và package/fixed version.
3. Nếu đã bật Security Center image scan, xem cùng digest theo các nhóm system/application/baseline/secrets; ghi nhận các phần khác biệt so với Trivy.
4. Tạo bảng inventory gồm owner, repository, digest, trạng thái scan và workload dự kiến; giải thích vì sao tag không đủ.
5. Kiểm tra điều kiện scan của ACR Personal/Enterprise và Security Center trong tài khoản; **không** coi việc thấy repository là đã quét thành công.

### Bài B — Vá một dependency hoặc base image

1. Chọn một finding **đã có fixed version và không cần khai thác thực tế** hoặc dùng một advisory giả lập trong bài tập.
2. Xác định nằm trong OS/base image, JRE hay `pom.xml`; tra nhà cung cấp và fix version.
3. Sửa Dockerfile hoặc Maven dependency, chạy unit/integration tests, build final image mới và so SBOM trước–sau.
4. Quét lại image mới: giải thích số finding giảm, giữ nguyên hay tăng là do thành phần nào và thời điểm cập nhật vulnerability DB.
5. Nêu tình huống scanner báo false positive vì package đã backport fix, cách chứng minh bằng advisory và cách lưu exception.

### Bài C — Bảo đảm ACK dùng digest đã vá

1. Triển khai `orders-api:lab-1` vào ACK test namespace; lấy `imageID` của Pod.
2. Push `orders-api:lab-2` đã sửa, nhưng **chưa cập nhật Deployment**; kiểm tra Pod tiếp tục chạy digest cũ.
3. Update manifest theo `@sha256:<approved-digest>`, rolling update/canary rồi so `imageID` ở Pod mới.
4. Chạy smoke test, đo error rate/latency và xác nhận image không có secret. Ghi lại bằng chứng để đóng ticket.
5. Diễn tập rollback an toàn: nếu bản đã vá gây lỗi chức năng thì chọn bản hotfix sạch, không tự động quay lại digest dễ bị khai thác mà không có mitigation.

### Bài D — Thiết kế policy và xử lý ngoại lệ

1. Lập policy chặn known-exploited/critical ảnh hưởng production; mô tả khi nào cho phép high/medium và điều kiện exception.
2. Thiết kế CI gate đợi ACR scan hoàn tất với timeout và digest matching; nêu cách fail closed khi scan không có kết quả.
3. Thiết kế một exemption có owner, lý do, phạm vi CVE/digest, ngày hết hạn, reviewer, mitigation và điều kiện mở lại.
4. Nếu có edition phù hợp, ký image ở ACR và thử admission verification trên ACK test; xác minh signed-but-vulnerable vẫn không được duyệt qua security gate.
5. Tính chi phí scan theo số digest mới được tạo và lịch scan lại thực tế; không sử dụng một mức giá giả định để tính hóa đơn.

### Checklist nghiệm thu

- [ ] Phân biệt image, tag, digest, layer, build stage và runtime workload.
- [ ] Biết dùng ACR Image Scanning/Security Center phù hợp edition và xác nhận task scan **Completed**.
- [ ] Có inventory liên kết digest với owner, môi trường, Pod/Deployment và scan timestamp.
- [ ] Triage CVE dựa trên severity, KEV/EPSS, mức phơi bày, impact và fixed version; không bỏ qua false positive không có bằng chứng.
- [ ] Bản vá được đưa vào source/BOM/Dockerfile, rebuild và test; không chỉ `kubectl exec` sửa container.
- [ ] Image mới có digest, SBOM, scan result và signature/policy phù hợp; không lộ secrets.
- [ ] Pipeline/admission không fail open khi scanner thiếu kết quả hoặc chữ ký không hợp lệ.
- [ ] Runtime Pod dùng digest được duyệt và vẫn đạt SLO sau rollout.
- [ ] Có owner, ticket, SLA/exception hết hạn, audit và kiểm tra các CVE mới định kỳ.

## 13. Câu hỏi tự kiểm tra

1. Một image `orders-api:latest` vừa được quét PASS. Vì sao không thể kết luận các Pod chạy `latest` đều an toàn?
2. OS vulnerability và application dependency vulnerability thường cần những cách sửa khác nhau như thế nào?
3. ACR Trivy Scan Engine và Security Center Scan Engine khác gì về phạm vi và khả năng Fix?
4. Security Center thấy một repository ACR Personal Edition. Điều đó có chứng minh tính năng image scan của Security Center sẽ quét image ở repository này không?
5. Khi scanner phát hiện một CVE Critical nhưng không có fixed version, những mitigation nào nên xem xét và bằng chứng nào phải ghi lại?
6. Vì sao một CVE có EPSS thấp nhưng đang ảnh hưởng thành phần public quan trọng vẫn cần triage?
7. Một Dockerfile `COPY secret.txt /app/secret.txt` rồi `RUN rm /app/secret.txt`. Vì sao secret vẫn có thể truy xuất từ image history/layers?
8. Push image đã sửa vào ACR có tự thay đổi digest container đang chạy trên ACK không?
9. Vì sao ký image không chứng minh image không có CVE và quét CVE không chứng minh image không bị thay thế?
10. Sau khi update Java dependency, cần kiểm tra những regression nào trước khi cho production rollout?
11. Khi CI không đọc được kết quả scan sau push, lựa chọn nào an toàn hơn cho production: cho phép deploy hay fail closed có xử lý ngoại lệ?
12. Scanner đánh dấu một package cũ là vulnerable, nhưng vendor thông báo đã backport patch. Làm cách nào xác minh và ghi nhận?
13. Vì sao security patch có thể yêu cầu cùng lúc cập nhật container image **và** ACK node OS/kernel?
14. Khi cần rollback, điều gì khác biệt giữa rollback do regression thông thường và rollback từ một digest đã biết có lỗ hổng đang bị khai thác?

## 14. Tài liệu tham khảo

Các tài liệu dưới đây nên được đối chiếu lại theo **edition, region, phiên bản ACR/Security Center/ACK và thời điểm triển khai**:

1. [Alibaba Cloud ACR — Container image security scanning](https://www.alibabacloud.com/help/en/acr/user-guide/scan-container-images) — quét image theo tag, scan engines, policy và kết quả.
2. [Alibaba Cloud Security Center — Container image scan overview](https://www.alibabacloud.com/help/en/security-center/user-guide/overview-8) — phạm vi hệ thống/ứng dụng/baseline/malware/secrets và giới hạn.
3. [Alibaba Cloud Security Center — Add image repositories](https://www.alibabacloud.com/help/en/security-center/add-image-repositories-to-security-center) — ACR Personal/Enterprise và điều kiện quét.
4. [Alibaba Cloud Security Center — View and handle image risks](https://www.alibabacloud.com/help/en/security-center/user-guide/view-image-scan-results) — xác minh findings, fix guidance và rescan.
5. [Alibaba Cloud Security Center — Enable container image scan](https://www.alibabacloud.com/help/en/security-center/user-guide/enable-container-image-scan) — editions, scan quota và billing.
6. [Alibaba Cloud ACK — Software supply chain security](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/supply-chain-security) — build/registry/deploy/runtime controls, image scan và signing.
7. [Alibaba Cloud ACR — Use container image signing](https://www.alibabacloud.com/help/en/acr/user-guide/use-container-image-to-sign) — KMS, Advanced Edition, signing rules và ACK verification.
8. [Alibaba Cloud Security Center — Fix vulnerabilities](https://www.alibabacloud.com/help/en/security-center/use-cases/fix-vulnerabilities) — severity/urgency scoring và khuyến nghị xử lý.
9. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet) — build secrets, images tối thiểu, non-root và runtime protection.
10. [CISA — Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — CVE đã bị khai thác thực tế; ưu tiên xử lý theo rủi ro.
11. [FIRST — Exploit Prediction Scoring System (EPSS)](https://www.first.org/epss/) — ước tính xác suất khai thác trong 30 ngày.
12. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, pull policies và digests.
13. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — restricted baseline, non-root, capabilities và seccomp.
14. [CycloneDX — SBOM Standard](https://cyclonedx.org/specification/overview/) — chuẩn kê khai thành phần phần mềm.
15. [SPDX — Software Package Data Exchange](https://spdx.dev/) — chuẩn quản lý thông tin thành phần/pháp lý/supply chain.
