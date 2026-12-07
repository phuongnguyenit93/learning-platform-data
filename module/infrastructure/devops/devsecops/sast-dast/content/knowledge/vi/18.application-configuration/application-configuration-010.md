# Phân biệt cấu hình ứng dụng với phạm vi quét container và hạ tầng

## Mục tiêu và bối cảnh

Một API có thể trả đủ các HTTP security header nhưng vẫn chạy trong container có thư viện hệ điều hành tồn tại CVE; ngược lại, một image không có CVE được scanner báo cáo vẫn có thể triển khai ứng dụng cho phép mọi người gọi endpoint quản trị. Một cluster Kubernetes có NetworkPolicy chặt cũng không thay thế việc kiểm tra phân quyền cấp đối tượng (BOLA) trong code. Khi đưa nhiều công cụ quét vào CI/CD mà không phân biệt **lớp tài sản, đầu vào, điều kiện chạy và loại bằng chứng**, đội ngũ dễ nhận một kết quả “xanh” cho sai câu hỏi.

Bài thuộc chương **Cấu hình ứng dụng** của module **DEVSECOPS_SAST_DAST**. Mục tiêu chung là phân biệt **SAST** (phân tích bảo mật tĩnh như **Semgrep**, **CodeQL**) với **DAST** (kiểm tra ứng dụng đang chạy như **ZAP**), xác minh và triage cảnh báo sai rồi đưa kiểm tra phù hợp vào pipeline. Bài này mở rộng từ cấu hình ứng dụng sang **container image, runtime/orchestration, hạ tầng và cloud**, tập trung vào **ranh giới trách nhiệm của từng loại phép quét**.

Sau bài học, bạn có thể:

1. Xác định cấu hình nào thuộc **ứng dụng**, **image/build**, **container runtime**, **Kubernetes/orchestrator** hay **hạ tầng/cloud**.
2. Giải thích công cụ **SAST, DAST, SCA, image scan, secret scan, IaC scan và runtime posture assessment** nhìn thấy những gì và **không chứng minh được** điều gì.
3. Phân biệt **cấu hình khai báo trong repository** với **cấu hình thực sự có hiệu lực ở bản triển khai**, bao gồm environment variables, profiles, secrets, gateway và policy.
4. Đọc và đối chiếu ví dụ **Spring Boot**, **Dockerfile**, **Kubernetes manifest** và **Terraform**; biết ai cần sửa lỗi ở từng lớp.
5. Xây ma trận kiểm thử, bằng chứng về **commit → image digest → deployment → HTTP response**, quản lý TP/FP/FN và khoảng trống coverage.
6. Tổ chức pipeline CI/CD với các quality gate riêng, không xem `0 findings` của một scanner là bằng chứng các lớp khác đã an toàn.

> **Nguyên tắc thực hành:** Chỉ kiểm tra source, image, cluster và tài nguyên được chủ sở hữu cho phép. Không chủ động quét mạng ngoài phạm vi, không thay đổi firewall/IAM của môi trường thực, không triển khai manifest ví dụ lên production, không in secret vào log. Các hostname, account, digest, tên cluster và kết quả phía dưới chỉ là **mẫu minh họa**, không mô tả một hệ thống thực.

## 1. Cấu hình ứng dụng không đồng nghĩa cấu hình container và hạ tầng

### 1.1. Phân chia theo tài sản chịu trách nhiệm

| Lớp | Ví dụ cấu hình/tài sản | Câu hỏi an ninh chính | Chủ sở hữu điển hình |
| --- | --- | --- | --- |
| **Ứng dụng** | Spring Security filter chain, CORS, CSRF, authz, Actuator, logging, cookie, profile | Request có được xác thực/phân quyền/validate đúng không? | Application/backend team |
| **Dependency của ứng dụng** | Maven/Gradle dependencies, thư viện Java, generated code | Thành phần nào có lỗ hổng đã biết, phạm vi sử dụng là gì? | App team + AppSec |
| **Build và container image** | Dockerfile, base image, JRE, OS packages, file/secret bị copy | Image được tạo từ gì, chạy với quyền nào mặc định, có package rủi ro không? | App/platform/build team |
| **Runtime container** | User ID thực khi chạy, mounts, capabilities, seccomp, env, limits | Container thực tế có quyền và tài nguyên nào? | Platform/SRE |
| **Orchestrator** | Kubernetes Deployment, Pod securityContext, ServiceAccount, NetworkPolicy, Ingress | Pod được cấp quyền, cô lập và định tuyến ra sao? | Platform/Kubernetes owner |
| **Host/node** | Kernel, container runtime, kubelet, OS patching | Node và isolation layer có cấu hình/cập nhật đúng không? | Infrastructure/SRE |
| **Cloud/IaC** | Terraform, IAM, security group, subnet, managed DB, load balancer | Kết nối, quyền dịch vụ, mã hóa và exposure được thiết lập ra sao? | Cloud/platform/security |
| **Edge và mạng** | WAF, CDN, TLS termination, reverse proxy, API gateway | Cổng vào, rate limit, header và identity forwarding có hiệu lực thế nào? | Edge/network/platform |
| **Runtime và quan sát** | Logs, traces, admission controller, policy audit | Cấu hình nào đang thực thi, có drift hoặc hành vi bất thường không? | SRE/AppSec/operations |

Ranh giới không phải lúc nào cũng trùng ranh giới đội ngũ: ứng dụng có thể cấu hình cookie qua reverse proxy, TLS được kết thúc ở load balancer, hoặc một chart Helm vừa chứa Deployment vừa chứa config ứng dụng. **Phải xác định nơi quyết định an ninh có hiệu lực**, không chỉ nơi dòng cấu hình được viết.

### 1.2. Sơ đồ “từ code đến request”

~~~mermaid
flowchart TD
    A["Source code + app config + dependencies"] --> B["CI build / SAST / SCA / secret scan"]
    B --> C["Container build + OS/JRE layers"]
    C --> D["Registry image digest + image scan"]
    D --> E["IaC / Helm / Kustomize / Kubernetes admission"]
    E --> F["Running pod/container + node/cluster/cloud policies"]
    G["DNS / CDN / WAF / LB / Ingress / TLS"] --> F
    F --> H["Application runtime + auth / business handlers"]
    I["Browser / API client / ZAP"] --> G
    H --> J["DB / object storage / message queue"]
    K["Runtime policy/logs/observability"] -. "Quan sát" .-> F
    K -. "Đối chiếu" .-> H
~~~

Một phát hiện ở lớp này có thể **ảnh hưởng** lớp kia nhưng không tự thay thế bằng chứng của lớp kia. Ví dụ:

- `server.ssl.enabled: true` trong ứng dụng **không xác minh** TLS công khai nếu TLS kết thúc ở load balancer.
- Image scanner báo một CVE trong thư viện OS nhưng **không chứng minh** endpoint DAST có thể khai thác CVE đó.
- Kubernetes Pod chạy không root **không sửa** một API thiếu object-level authorization.
- ZAP kiểm tra `https://staging.example.test` và thấy header tốt nhưng **không biết** node đang chạy kernel version nào.
- SAST thấy `csrf.disable()` trong một nhánh test, nhưng **không chứng minh** nhánh này đang được bật ở production.

### 1.3. Ba thứ phải ghi cho mỗi finding

1. **Tài sản:** file/source, dependency, image digest, workload, host, cloud resource hay HTTP endpoint?
2. **Ngữ cảnh có hiệu lực:** commit, profile, environment, namespace, policy, container image và thời điểm nào?
3. **Bằng chứng và tác động:** scanner thấy một mẫu tĩnh, một package version, một misconfiguration ở runtime hay một hành vi từ request thật?

Nếu chưa có các thông tin này, một kết quả “critical” hoặc “passed” rất dễ bị hiểu rộng quá mức.

## 2. Phân loại công cụ theo loại quan sát

### 2.1. Ma trận phạm vi công cụ

| Phương pháp | Đầu vào điển hình | Phát hiện phù hợp | Không đủ để kết luận |
| --- | --- | --- | --- |
| **SAST** (Semgrep, CodeQL) | Source code, project models, một số file cấu hình khi được hỗ trợ | Code pattern, taint/data-flow, misuse API, một số cấu hình trong repo | Runtime profile nào thực sự bật, OS CVEs hoặc cloud policy đang áp dụng |
| **SCA/dependency scan** | Maven/Gradle lockfiles, SBOM, dependency tree | Thư viện và phiên bản có advisory, license nếu tính năng hỗ trợ | Lỗ hổng có reachable/exploitable ở deployment cụ thể không |
| **Secret scan** | Source, commit history hoặc artifact được chỉ định | Credential/key/token vô tình xuất hiện | Có secret nào tồn tại ngoài vùng quét, key còn hiệu lực hay không |
| **Container image scan** (Trivy, Grype, v.v.) | Image layers/filesystem/SBOM và vulnerability database | CVE của OS packages/dependencies được nhận diện, một số vấn đề image | Container đang chạy image nào, quyền runtime, network/IAM hoặc exploit thành công |
| **Dockerfile/config lint** | Dockerfile, build metadata | `USER root`, `ADD/COPY` bất cẩn, image tag/pinning, một số best practices | Có runtime override trong Kubernetes, file thực tế trong image không |
| **IaC static scan** (Checkov, tfsec hoặc quy tắc tương đương) | Terraform/CloudFormation/K8s manifests/Helm đã render tùy tool | Public ingress, quyền quá rộng, thiếu bảo vệ khai báo | Resource cloud thực tế có drift/policy bổ sung không |
| **Kubernetes config/policy check** | Pod/Deployment/NetworkPolicy/RBAC/admission configuration | Privileged, capabilities, runAs*, ServiceAccount, network isolation | App logic, CVE của image nếu không scan image, policy có được CNI hỗ trợ không |
| **Cloud posture/host/runtime scan** | API cloud hoặc node/cluster runtime có quyền | IAM thực tế, exposed services, patch level, runtime drift/misconfig | App request authorization, source-level flaws |
| **DAST** (ZAP) | URL/app đang chạy, HTTP request/response, flows được cấp phép | Lỗi response/runtime như header, auth/session, injection trong vùng test | Image/base OS CVEs, IaC nội bộ hoặc toàn bộ code paths |
| **Manual review / integration test** | Policy, code, deployment manifest, fixture/test principal | Quy tắc nghiệp vụ, cross-layer behavior, false positive và gaps | Không tự tạo coverage đầy đủ nếu test plan thiếu |

**Semgrep** có thể quét YAML và các loại source nhất định khi rule/ngôn ngữ được hỗ trợ; **CodeQL** thường dùng database ngôn ngữ và mô hình chương trình. Không mặc định CodeQL sẽ quét mọi `application.yml`/Terraform, hoặc Semgrep tự hiểu hết biến môi trường, Helm template hay hành vi runtime.

**Trivy** có nhiều chế độ như image, filesystem, IaC/config, SBOM và đôi khi các tài sản khác tùy phiên bản/cấu hình. Khi nói “Trivy đã quét”, phải nói rõ **chế độ và đối tượng**: một lần `image` scan không tự bao hàm tất cả cloud runtime resources.

### 2.2. Cùng từ “scan” nhưng các câu hỏi khác nhau

~~~mermaid
flowchart TD
    A{"Bạn muốn xác minh điều gì?"} -->|Mã có pattern/taint nguy hiểm?| B["SAST + code review"]
    A -->|Dependency có CVE/advisory?| C["SCA + SBOM / version evidence"]
    A -->|Image chứa package có CVE?| D["Image scanner trên image digest"]
    A -->|Manifest/IaC có cấu hình yếu?| E["IaC / K8s policy scanner"]
    A -->|Host/cloud thực sự đang cấu hình ra sao?| F["Runtime/cloud posture + owner logs"]
    A -->|Ứng dụng đang trả hành vi nào?| G["DAST + integration/browser tests"]
    B --> H["Triage tác động + owner + remediation"]
    C --> H
    D --> H
    E --> H
    F --> H
    G --> H
~~~

### 2.3. Ba ví dụ kết luận sai hay gặp

**Sai 1 — “ZAP xanh nên Docker image sạch CVE.”** ZAP chủ yếu nhìn request/response HTTP trong scope. Nó không đọc toàn bộ package filesystem của image. Cần image scan trên đúng digest, sau đó triage mức liên quan.

**Sai 2 — “Image scan không có CVE nên API an toàn.”** Một route `GET /orders/{id}` có thể trả đơn hàng người khác vì thiếu BOLA mà image scanner không phát hiện. Cần SAST/DAST/integration test với user A/B.

**Sai 3 — “IaC scan pass nên cấu hình thực tế khớp repo.”** Resource có thể bị thay đổi thủ công, policy runtime ghi đè hoặc pipeline chưa deploy commit đang được quét. Cần **plan/apply provenance và drift assessment** trong phạm vi có quyền.

## 3. Cấu hình ứng dụng: những thuộc tính chịu trách nhiệm ở tầng app

### 3.1. Ví dụ Spring Boot minh họa

~~~yaml
# application-staging.yml: mẫu học tập, không đưa nguyên vào production.
server:
  forward-headers-strategy: framework
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax

management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      show-details: never

logging:
  level:
    root: INFO
~~~

Đây là **một mẫu cấu hình**; property support và tác dụng phụ thuộc phiên bản Spring Boot, web stack, proxy setup và profiles. Không tự kết luận đã an toàn chỉ vì có các dòng này. Cần xác minh:

- **Spring Security** thực sự yêu cầu xác thực/phân quyền trên route nhạy cảm chưa?
- Cookie flags có xuất hiện trên **HTTP response thật** không?
- HTTP→HTTPS có được xử lý đúng tại ingress/LB không?
- `/actuator/health` có được phép public theo policy không, và có lộ chi tiết nội bộ?
- Gateway có ghi đè response header hoặc cookie không?
- CORS policy có giới hạn origin/credentials theo đúng nhu cầu không?
- Khi profile production hoạt động, có các biến môi trường override không?

### 3.2. Application configuration có thể chứa những rủi ro nào?

| Cấu hình/điểm kiểm soát | Rủi ro nếu sai | Nơi kiểm tra |
| --- | --- | --- |
| **Authentication/authorization** | Route nhạy cảm hoặc object thiếu kiểm soát | Spring Security/code review + DAST/integration |
| **CORS** | Origin không đáng tin được đọc tài nguyên trong bối cảnh credential phù hợp | Config review + browser preflight/response |
| **CSRF** | Thao tác browser dùng ambient cookies không có bảo vệ phù hợp | Security config + state-changing test có phép |
| **Cookie/Session** | Không `Secure`/`HttpOnly`, session không rotate/invalidate | App config + HTTP response/session tests |
| **Management endpoints** | Actuator/info/metrics/env hoặc debug bị lộ | Config + endpoint-specific DAST trong scope |
| **Error handling** | Stack trace, secret, đường dẫn nội bộ xuất ra client | Code + response tests |
| **Logging/redaction** | Token/API key/PII bị ghi vào app logs | Source review + log sample được phép |
| **Outbound TLS** | Không kiểm chứng hostname/certificate, mở rộng SSRF | Source/config + integration |
| **Secrets/data source** | Password hard-coded hoặc config sai secret source | Secret scan + config review + runtime source |
| **Business feature flags** | Tính năng debug/admin vô tình bật ở deployment | Source config, effective runtime config, behavior |
| **Rate limiting** | Abuse được phép quá mức hoặc deny nhầm user hợp lệ | Gateway/app policies + runtime metrics |

**Không tắt CSRF máy móc** chỉ vì API trả JSON. Việc có cần CSRF phụ thuộc browser tự gửi credential (cookie/session), phương thức xác thực và threat model. Cũng không mặc định `SameSite` hoặc CORS thay thế kiểm soát CSRF.

### 3.3. Phân biệt cấu hình khai báo và hiệu lực

Ví dụ trong repo:

~~~yaml
security:
  admin-api-enabled: false
~~~

Nhưng ở staging/production có một biến môi trường, profile hoặc secret/property source ưu tiên cao hơn khiến giá trị thực trở thành **true**. Một scanner chỉ đọc `application.yml` có thể báo đúng **trạng thái trong file** nhưng sai về **trạng thái hiệu lực**.

Các nguồn cần đối chiếu (tùy framework):

1. Properties mặc định của application artifact.
2. `application-<profile>.yml` và profile thực tế.
3. Environment variables, command-line arguments, config maps hoặc secret stores.
4. Cấu hình do gateway/service mesh đưa vào request context.
5. Flags động trong config service hoặc database.
6. Runtime server settings và response observable.

**Thứ tự ưu tiên cụ thể phụ thuộc framework/phiên bản**, không tự khẳng định chỉ một bảng precedence đúng cho mọi dự án. Khi cần biết cấu hình có hiệu lực, dùng **công cụ diagnostics có quyền hoặc bằng chứng hành vi** và **không xuất secret ra báo cáo**.

### 3.4. Ví dụ header và TLS: không được nhận nhầm nơi sửa

Giả sử ZAP thấy HTTP response không có `Strict-Transport-Security`. Có các khả năng:

- Ứng dụng không phát HSTS.
- Reverse proxy/LB vốn được giao phát header nhưng cấu hình sai.
- Chỉ một route/API gateway branch không đi qua lớp chèn header.
- Response là trang lỗi/chặn do WAF, không phải từ ứng dụng.
- Target đang truy cập bằng HTTP hoặc trong trường hợp mà header không có tác dụng như kỳ vọng.

**HSTS chỉ có hiệu lực khi được browser nhận qua HTTPS**, và policy giá trị cần review (bao gồm `max-age`, `includeSubDomains`, preload nếu chọn). Không yêu cầu dev sửa `application.yml` khi nguyên nhân thực nằm ở **ingress**; nhưng cũng không kết luận ingress đã bảo vệ nếu chưa thấy phản hồi qua đường đi thực tế.

### 3.5. DAST cần kiểm thử hành vi chứ không tự suy mã nguồn

Một request browser/ZAP trong phạm vi có quyền:

~~~http
GET /api/me HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: SESSION=<REDACTED_TEST_COOKIE>
~~~

Phản hồi mong đợi có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Strict-Transport-Security: max-age=31536000

{"id":"fixture-user-A","displayName":"Demo A"}
~~~

Đây là **ví dụ giả**. Chỉ từ response này không thể biết HSTS được thêm bởi app hay edge, hoặc session store có cơ chế revocation nào. Để đánh giá auth/session, cần **test positive/negative** với tài khoản test; để đánh giá cấu hình, đối chiếu với owner và nguồn đã được phép.

## 4. Phạm vi container image và Dockerfile

### 4.1. Image không phải running container

**Container image** là tập các lớp filesystem/config dùng để tạo container. **Running container** có thêm user/UID thực, environment, volume mounts, runtime security options, network namespace, capabilities và tài nguyên được orchestrator cấp.

| Image/file đầu vào | Running container/runtime | Hệ quả |
| --- | --- | --- |
| Dockerfile `USER 10001` | Pod có thể đặt `runAsUser` cụ thể | Phải kiểm tra **effective UID** |
| Image có thư viện OS version X | Runtime có thể mount file khác hoặc dùng image khác | Scan **đúng digest** đang chạy |
| Dockerfile không copy secret | Secret có thể được inject vào env/volume | Image scan không bao phủ đầy đủ secret runtime |
| `EXPOSE 8080` | Pod Service/Ingress và cloud firewall quyết định exposure | `EXPOSE` không tự công khai cổng ra Internet |
| Image khai báo port HTTPS | LB có thể terminate TLS trước pod | Xác định TLS trust boundary |
| Image có `HEALTHCHECK` | Kubernetes readiness/liveness probes do manifest quyết định | Không thay test chức năng/health app |
| Image scan chỉ ra CVE | Runtime có hoặc không dùng đường code liên quan | Cần triage reachability/tác động |

Một image có thể được triển khai trong nhiều namespace/cluster với **rủi ro vận hành khác nhau**; không nên sao chép kết luận quét image thành kết luận chung cho mọi deployment.

### 4.2. Dockerfile có rủi ro minh họa

~~~dockerfile
# CỐ TÌNH MINH HỌA RỦI RO — không dùng cho production.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY . /app
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
~~~

Các điểm cần review:

- `COPY .` có thể copy **.env, private keys, cache, source không cần thiết** nếu build context và `.dockerignore` thiếu kiểm soát.
- Không có chỉ thị `USER` ⇒ cần kiểm tra user mặc định của base image; **không giả định** mọi base image chạy root nhưng đây là một tín hiệu cần xác minh.
- Tag base image có thể **thay đổi trỏ tới digest khác** theo thời gian; cần pin và attest provenance theo chính sách.
- Không có bằng chứng xác minh package patch levels, SBOM hoặc dependency.
- Image scan không biết backend business policy, kể cả khi image không có CVE.

`EXPOSE 8080` chỉ là metadata Dockerfile, **không đồng nghĩa cổng 8080 được publish ra ngoài**.

### 4.3. Mẫu Dockerfile giảm bề mặt, có điều kiện

~~~dockerfile
# Ví dụ tối giản; base image/tag phải được kiểm tra và
# pin digest từ registry đã tin cậy trong pipeline thực tế.
FROM eclipse-temurin:21-jre
WORKDIR /app

# Artifact được tạo từ bước build riêng, tránh copy toàn bộ context.
COPY --chown=10001:10001 build/libs/service.jar /app/service.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Mẫu minh họa không bao gồm quy trình build/signing/SBOM hoàn chỉnh. Cần kiểm tra:

- Image gốc được duy trì, registry đáng tin, digest được duyệt và vulnerability updates.
- Artifact đã được build/verify từ đúng commit, không copy file bí mật từ workspace.
- User không root **thực sự đọc được** JAR và ghi được vào các mount/tạm cần thiết.
- Không dựa vào tag mutable để đối chiếu bản đang chạy.
- Read-only root filesystem, seccomp, capabilities và limits được đặt ở **runtime/orchestrator** nếu phù hợp.
- Quyền của process và các API không bị thay đổi khi sửa Dockerfile.

`USER 10001:10001` là một phần hardening, **không tự bảo vệ khỏi SQL injection, XSS hoặc BOLA**.

### 4.4. Image scan phát hiện gì?

Một công cụ quét image có thể:

1. Đọc image layers hoặc metadata từ registry/local image.
2. Xác định package OS, một số language dependencies và SBOM.
3. Đối chiếu phiên bản với cơ sở advisory/vulnerability database tại **thời điểm quét**.
4. Báo CVE, package, installed/fixed version, severity và trạng thái fix có/không.
5. Có thể thêm config/secret checks **nếu mode tương ứng được bật**.

Không được suy:

- **Có CVE = chắc chắn khai thác được** từ internet vào ứng dụng.
- **Không CVE = ứng dụng an toàn**, vì scanner không phát hiện mọi lỗ hổng, logic flaw hoặc zero-day.
- **Base image update = toàn bộ dependency ứng dụng sạch**.
- **Scan local tag = scan đúng image production**, trừ khi digest trùng khớp.

### 4.5. CVE và vấn đề cấu hình là hai loại finding

| Ví dụ | Phân loại | Hướng xử lý |
| --- | --- | --- |
| Thư viện hệ điều hành trong image có CVE | Image/software vulnerability | Đối chiếu package/version, fix availability, runtime context |
| Ứng dụng thêm `Access-Control-Allow-Origin: *` không phù hợp policy | App/edge CORS config | Xác định tầng phát header và credentials |
| Dockerfile/Pod chạy với đặc quyền cao | Build/runtime security config | Giảm privilege theo khả năng workload |
| Cloud security group mở SSH từ mọi nơi | Cloud/IaC network exposure | Owner mạng/IAM xem lại nguồn được phép |
| API `GetOrder` trả bản ghi của tenant khác | Application BOLA | Sửa server-side authz, regression |
| TLS certificate của ingress không đáng tin | Edge/TLS runtime config | Sửa chain/host/termination, không tắt verification |

Đừng tạo một ticket “lỗi SAST” cho mọi finding image; cũng không gọi mọi ứng dụng thiếu HTTP header là CVE của container.

## 5. Cấu hình container runtime và Kubernetes

### 5.1. Runtime mới là nơi quyền container có hiệu lực

Ứng dụng Java trong image có thể mặc định dùng một user không root, nhưng Kubernetes manifest có thể override một số thuộc tính, gắn thêm volume, cấp ServiceAccount hoặc mở kết nối mạng. Vì vậy cần phân biệt:

- **Image config:** các default được đóng gói (entrypoint, env, user, working directory).
- **Pod/container runtime config:** `securityContext`, volumes, network namespace, process capabilities, seccomp, resource limits.
- **Cluster policy:** Pod Security Admission, validating/mutating admission, RBAC, NetworkPolicy và policy engine tùy môi trường.
- **Effective runtime state:** cấu hình sau khi admission/mutation, pod đã schedule, image thực tế và trạng thái node.

Một lỗi được phát hiện trong manifest **chưa chắc** còn tồn tại khi admission controller áp chính sách bổ sung; nhưng không được mặc định admission luôn sửa mọi vấn đề. Chỉ có kiểm tra **configuration có hiệu lực** mới xác nhận được.

### 5.2. Một Deployment hardening minh họa

~~~yaml
# Rút gọn cho minh họa; image cần thay bằng digest đã được duyệt.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-demo
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-demo
  template:
    metadata:
      labels:
        app: orders-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.test/orders@sha256:<REVIEWED_DIGEST>
          ports:
            - containerPort: 8080
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          volumeMounts:
            - name: temp
              mountPath: /tmp
      volumes:
        - name: temp
          emptyDir:
            sizeLimit: 64Mi
~~~

**Đây là mẫu học tập, không triển khai trực tiếp**: `<REVIEWED_DIGEST>` phải thay bằng digest thật hợp lệ theo repository; namespace, port, bộ nhớ, process permissions và nhu cầu ghi tệp phải được đánh giá. Ứng dụng có thể cần file temp/cert/truststore/volume khác; `readOnlyRootFilesystem` mà thiếu writable locations sẽ làm ứng dụng lỗi. `emptyDir` không thay thế quota/retention và có thể bị cấu hình khác nhau về backing storage.

Điểm cần kiểm tra:

| Thuộc tính | Phần nào được bảo vệ | Điều không được suy |
| --- | --- | --- |
| `runAsNonRoot`, `runAsUser` | Giảm khả năng chạy process với UID 0 | Không sửa lỗ hổng authz trong ứng dụng |
| `allowPrivilegeEscalation: false` | Hạn chế một số cơ chế leo đặc quyền process | Không đảm bảo kernel/node không có CVE |
| `capabilities.drop: ["ALL"]` | Loại bỏ Linux capabilities mặc định của container | Không thay kiểm soát quyền Kubernetes API/IAM |
| `seccompProfile: RuntimeDefault` | Áp profile syscall hạn chế theo runtime | Không chứng minh ứng dụng không có command injection |
| `readOnlyRootFilesystem: true` | Giới hạn ghi lên root filesystem | Không ngăn ghi tới volumes có quyền |
| `automountServiceAccountToken: false` | Không tự mount token ServiceAccount mặc định | Không tự giảm RBAC nếu workload vẫn có credential khác |
| `resources.requests/limits` | Dự phòng và giới hạn tài nguyên theo scheduler/runtime | Không thay rate limiting ứng dụng hoặc kiểm thử DoS |

### 5.3. ServiceAccount, RBAC và workload identity

Một container gọi Kubernetes API hoặc cloud service có thể dùng **ServiceAccount token**, workload identity hoặc secret được mount. Những quyền này **khác** với role của end user trong ứng dụng.

Ví dụ: user A trong app chỉ có quyền đọc đơn của mình, nhưng pod dùng ServiceAccount có quyền `list secrets` trên namespace. **Quyền runtime quá rộng** làm tăng tác động nếu container bị xâm phạm, song **không tự chứng minh API hiện có BOLA**.

Review riêng:

1. Workload có thật sự cần truy cập Kubernetes API không?
2. RBAC rules có giới hạn verbs/resources/namespaces đúng least privilege không?
3. ServiceAccount/identity nào **được gắn lên Pod đang chạy**?
4. Token có bị mount vào container không cần dùng không?
5. Cloud IAM mapping có mở quyền cross-project hoặc cross-account không?
6. Có tài khoản chung nhiều workload khiến blast radius rộng không?

Quét Docker image **không thấy đầy đủ** RBAC binding hoặc cloud role đang gắn với running pod. Cần IaC/Kubernetes policy scan và runtime evidence.

### 5.4. NetworkPolicy và exposure của service

Một Pod chỉ nên nhận traffic từ những nguồn hợp lệ theo kiến trúc. Ví dụ sau **chỉ minh họa việc giới hạn ingress**, không phải chính sách đủ cho một cluster:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-ingress
  namespace: training
spec:
  podSelector:
    matchLabels:
      app: orders-demo
  policyTypes: ["Ingress"]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: approved-client
      ports:
        - protocol: TCP
          port: 8080
~~~

Các Pod `approved-client` ở **cùng namespace** có thể được chọn theo policy trên; nguồn namespace khác phải được mô tả rõ nếu được phép. Cần lưu ý:

- **NetworkPolicy chỉ có hiệu lực nếu CNI/network implementation hỗ trợ và áp dụng.**
- Policy này **không** tự giới hạn egress vì chỉ khai báo `Ingress`.
- Không tự coi ClusterIP Service là “chỉ truy cập được từ ứng dụng”; tùy cấu hình network.
- Ingress/controller, service mesh và cloud firewall là các tầng khác cần đối chiếu.
- Một policy có thể phá kết nối health/metrics hoặc tích hợp hợp lệ nếu thiếu allow rules.

Không áp NetworkPolicy mẫu lên production để “thử xem có chặn được không”. Dùng môi trường cô lập, review lưu lượng cần thiết và xác minh với owner.

### 5.5. Quét manifest và kiểm tra runtime là hai thời điểm

| Câu hỏi | Static manifest/IaC scan | Runtime/Kubernetes evidence |
| --- | --- | --- |
| `privileged: true` có khai báo trong YAML được quét? | Có thể phát hiện | Xác nhận Pod thực tế có privileged không |
| `securityContext` có bị admission mutate? | Không suy chắc từ raw YAML | Xem PodSpec có hiệu lực và admission events |
| Image digest nào chạy thực? | Manifest có thể khai báo tag/digest | Pod imageID/digest và rollout status |
| Node đang chạy kernel nào? | Không thấy từ Deployment manifest | Node inventory/runtime scan |
| NetworkPolicy có hiệu lực? | Kiểm tra cấu trúc và rule | CNI, policy enforcement, test được phép |
| RBAC đang có quyền gì? | Có thể đọc manifests trong repo | Role/RoleBinding/ClusterRoleBinding có hiệu lực |
| Secret được inject từ đâu? | Thấy ref/config trong manifest | CSI/SecretManager/Pod mounts và RBAC theo quyền |

## 6. Hạ tầng/cloud: phạm vi rộng hơn một ứng dụng và container

### 6.1. Những nguồn thay đổi exposure

Ở lớp hạ tầng, cùng một app có thể an toàn hơn hoặc rủi ro hơn tùy:

- **Load balancer và ingress:** public/private, TLS termination, listener, path routing, request limits.
- **Security group/firewall:** cổng, nguồn được phép, egress, kết nối dịch vụ nội bộ.
- **IAM:** service role, policy gắn với workload/node, key rotation và cross-account trust.
- **VPC/subnet/routing:** public IP, NAT, peering, private endpoint, network segmentation.
- **Managed database/storage:** public exposure, auth/encryption, bucket policies, backup access.
- **DNS/certificates:** hostname, trust chain, cấu hình HTTPS/h2/mTLS theo đường đi.
- **Node/host:** OS/kernel patch, container runtime config, control plane và worker node health.
- **Audit/monitoring:** cloud API logs, alerting, policy enforcement và drift.

Không thể kết luận toàn bộ những thuộc tính này bằng cách chạy ZAP vào một URL HTTP.

### 6.2. Ví dụ Terraform minh họa lỗi exposure

~~~hcl
# CHỈ LÀ MẪU PHÂN TÍCH RỦI RO, KHÔNG APPLY.
# Giả sử đây là security group gắn với máy chủ có SSH.
resource "aws_security_group" "example_ssh" {
  name        = "example-ssh-review"
  description = "Training example"
  vpc_id      = var.vpc_id

  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
~~~

IaC scanner có thể cảnh báo SSH inbound từ mọi địa chỉ IPv4. **Đừng kết luận ngay internet thực sự kết nối được tới host**: còn phụ thuộc attachment, route, NACL, public IP và các lớp bảo vệ khác. Nhưng rule rộng như vậy vẫn là **vi phạm chính sách mạng có khả năng cao** trong phần lớn threat model; cần owner review và thu hẹp nguồn theo chính sách, không phải chỉ chờ DAST chứng minh đường SSH khai thác được.

Ngược lại, một security group giới hạn nguồn không chứng minh app không có RCE, SQL injection hoặc logic bug từ **những client được phép**.

### 6.3. IaC declarative khác cloud state thực tế

~~~mermaid
flowchart LR
    A["Terraform / Helm / manifest trong repo"] --> B["Static IaC scanner"]
    A --> C["Plan / render / deployment approval"]
    C --> D["Apply / Kubernetes admission / cloud APIs"]
    D --> E["Effective deployed resources"]
    F["Manual change / default / managed policy"] --> E
    E --> G["Runtime/cloud posture & drift checks"]
    B --> H["Declared-state findings"]
    G --> I["Effective-state findings"]
    H --> J["Triage cùng resource identity + version"]
    I --> J
~~~

Các điểm cần phân biệt:

- **Raw Terraform source** có biến/module/dynamic blocks, chưa chắc scanner đã resolve đầy đủ.
- **Terraform plan** giúp thấy tài nguyên dự kiến nhưng không tự xác nhận apply thành công.
- **Helm chart template** cần được render với đúng values/profile để quét manifest có ý nghĩa.
- **Live cloud state** có thể khác do thay đổi thủ công, default của provider hoặc delay reconcile.
- **Policy ngoài repository** có thể bổ sung hoặc làm suy yếu bảo vệ.

Một finding “security group public ingress” cần gắn với **resource ID, environment, plan/commit, thời điểm, effective state và owner**, không chỉ tên file `network.tf`.

### 6.4. Cloud misconfiguration không đồng nhất container vulnerability

| Phát hiện | Lớp | Không nên chuyển thành |
| --- | --- | --- |
| IAM role cho quyền `*` ngoài nhu cầu | Cloud identity/IaC | “CVE trong image” |
| Public storage bucket sai policy | Cloud storage | “HTTP header issue” |
| Node kernel chưa vá CVE | Host/node | “Mọi image đều bị CVE đó” |
| Pod privileged | Runtime/K8s | “API có broken authorization” |
| S3 encryption thiếu ở bucket cụ thể | Cloud data at rest | “TLS của ứng dụng đã lỗi” |
| Reverse proxy thiếu HSTS | Edge/browser response | “Node phải update kernel” |

Từng mục có thể làm tăng tác động của một chuỗi tấn công, nhưng **nguyên nhân sửa và bằng chứng** khác nhau.

## 7. Cấu hình thực tế có hiệu lực: kiểm tra theo đường đi triển khai

### 7.1. Bốn khái niệm dễ nhầm

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Declared state** | Repo đang muốn gì? | `application-prod.yml` tắt endpoint admin |
| **Built artifact** | JAR/image thực chứa gì? | JAR từ commit A, image digest D |
| **Deployed state** | Hệ thống đã nhận version/cấu hình nào? | Pod chạy digest D, env `ADMIN_ENABLED=true` |
| **Observed behavior** | Request test nhìn thấy gì qua đường đi thật? | `GET /admin` từ account không quyền trả từ chối |

Không gộp bốn thứ này thành “cấu hình đã được quét”. Một source commit khác image đang chạy, một image khác pod đang chạy, hoặc một proxy khác URL đang kiểm thử đều làm kết luận có thể không tương ứng.

### 7.2. Chuỗi provenance tối thiểu

~~~text
Repository commit:       <commit-A>
Build job ID:            <build-123>
Application artifact:    <service.jar digest or signed reference>
Container image digest:  sha256:<verified-digest>
Registry repository:     <approved-registry>
Kubernetes namespace:    <authorized-staging-namespace>
Deployment revision:     <rollout-revision>
Pod imageID:             sha256:<running-image-digest>
Active application profile: <staging>
Ingress URL:             https://staging.example.test
DAST run ID:             <scan-456>
IaC plan/apply revision: <reviewed-revision>
~~~

Tất cả giá trị trong mẫu là **placeholder**. Để kết luận an toàn một phiên bản:

1. **SAST** chạy trên đúng source tree và config cần thiết.
2. **SCA** xác định dependency của đúng build/classpath nếu có khả năng.
3. **Image scan** chạy trên đúng digest của artifact được đưa vào deployment.
4. **IaC scan** tương ứng những manifests/plan/values áp cho environment.
5. **Runtime check** xác minh pod/node/cloud effective state.
6. **DAST** chạy trên URL/service thực dẫn đến đúng deployment/commit.

Nếu một link trong chuỗi thiếu, ghi **PROVENANCE_GAP** thay vì tự nhận đủ coverage.

### 7.3. Tag khác digest

Image tag như `my-service:stable` hoặc `my-service:latest` là **tên tham chiếu** có thể được trỏ sang image khác. Digest `sha256:...` xác định nội dung image manifest được tham chiếu trong registry/format tương ứng.

Điều đó có hai hệ quả:

- Scan image có tag trước build/rollout **không chứng minh** pod sau rollout đang chạy đúng nội dung đó.
- Quét đúng digest có tính lặp lại tốt hơn; tuy nhiên vẫn cần metadata về **vulnerability database tại thời điểm quét** và runtime deployment context.

Pin digest và ký/attest artifact giúp provenance, nhưng **không loại bỏ** CVE, secret, injection hay misconfiguration.

### 7.4. Ví dụ CORS và HSTS qua hai tầng

Giả sử:

~~~text
Spring app config:             CORS allowlist, session cookie flags
Kubernetes deployment:         PORT=8080, env + config mount
Ingress/gateway:               TLS termination, HSTS injection
WAF/CDN:                       challenge/block page for some clients
Browser/ZAP:                   sees one HTTP response at a URL
~~~

Nếu ZAP thấy `Access-Control-Allow-Origin` sai:

1. Xác minh request có **Origin** phù hợp, preflight/method/headers đúng.
2. Xác định response đến từ **app, gateway hay WAF**.
3. Kiểm tra CORS config hiệu lực ở tầng phát response.
4. Nếu có credentials, đánh giá origin/allow-credentials đúng threat model.
5. Xác minh bằng browser/integration test, không chỉ so chuỗi header.

Không sửa config Spring khi chính reverse proxy đã thêm header sai; cũng không đổi ingress theo suy đoán nếu app mới là nơi phát header. **Ownership và bằng chứng** quyết định hướng sửa.

## 8. Một tình huống xuyên lớp: ba scanner, ba loại vấn đề

### 8.1. Bối cảnh giả định

Ứng dụng `orders-service` là Spring Boot API được đóng gói thành image và triển khai lên Kubernetes staging. Người dùng thử có hai vai trò customer A/B, service được truy cập qua ingress HTTPS.

Các công cụ lần lượt đưa ra ba tín hiệu:

| Nguồn | Quan sát minh họa | Phân loại đúng ban đầu | Thông tin cần xác minh |
| --- | --- | --- | --- |
| **ZAP DAST** | `GET /actuator/env` trong phạm vi nhận response có dữ liệu cấu hình nhạy cảm | **Application/edge exposure** có thể là finding thực | Response do app hay proxy? Dữ liệu nào lộ? Chính sách Actuator và auth? |
| **Image scanner** | Image digest `D` có package OS với advisory CVE-EXAMPLE | **Container image/component vulnerability** | Package version, advisory, fix version, ảnh hưởng với runtime |
| **IaC scanner** | Terraform khai báo inbound SSH `0.0.0.0/0` vào một security group | **Cloud network misconfiguration** | Resource này gắn vào host nào, có effective ingress/routing không? |

Đây là **bộ dữ liệu giả định**. Không có nghĩa một hệ thống thật đã bị quét.

Nếu chỉ lập một ticket “ứng dụng có ba lỗi bảo mật” sẽ không đủ chính xác. Cần:

- Ticket **Actuator** cho backend/ingress owner: thu hẹp exposure, auth, dữ liệu được phép trả, xác minh bằng HTTP test.
- Ticket **package CVE** cho image/build owner: cập nhật base image/package, xác minh đúng digest và quét lại.
- Ticket **security group** cho cloud/network owner: giới hạn nguồn theo approved architecture, đối chiếu effective resource và review lại IaC.

Ba finding có thể cùng tác động lên một deployment nhưng **không phải ba biến thể của cùng một lỗ hổng**.

### 8.2. Một finding có thể xuất hiện ở nhiều scanner

Ngược lại, một lỗi có thể được nhiều công cụ phát hiện ở những biểu hiện khác nhau. Ví dụ:

- Semgrep gắn cảnh báo `management.endpoints.web.exposure.include: "*"` trong YAML.
- ZAP nhìn thấy endpoint `/actuator/env` thực tế có phản hồi ở staging.
- IaC scan thấy ingress/gateway rule cho phép route `/actuator/**` từ ngoài.
- Runtime policy audit ghi app dùng profile có Actuator exposure rộng.

Đây có thể là **một chuỗi nguyên nhân liên quan**: app mở endpoint, edge cho route đi qua, AuthZ không chặn đủ. Có thể cần **nhiều thay đổi** và **nhiều owner**. Khi triage:

1. Giữ rõ finding nào chỉ là **candidate** do source pattern.
2. Ghi evidence runtime chứng minh client nào được phép thấy dữ liệu.
3. Xác định root cause và biện pháp theo từng trust boundary.
4. Gộp ticket nếu cùng root cause và plan sửa, nhưng giữ linked scan records.
5. Tạo regression cho **app behavior** và **gateway/IaC policy**.

Không để việc “đã gộp duplicate” làm mất bằng chứng một lớp phòng vệ vẫn còn sai.

### 8.3. Ví dụ một scanner không báo nhưng lớp vẫn rủi ro

Giả sử ZAP được chạy với tài khoản test không đủ quyền, chỉ nhận HTTP `401` ở mọi API. Job báo `0 alerts`. Trong khi đó:

- Image scan vẫn thấy package CVE.
- IaC scan vẫn thấy cloud IAM quyền rộng.
- Một API protected chưa được kiểm thử thực vì session setup sai.

Kết luận đúng là **DAST_AUTH_SETUP_FAILED**, **image finding needs triage**, **IAM policy finding needs review**, không phải “mọi lớp an toàn”. **Không lấy số cảnh báo thấp của lớp này để xóa finding lớp kia.**

## 9. Quy trình thực hành phân biệt phạm vi quét

~~~mermaid
flowchart TD
    A["Nhận yêu cầu đánh giá bảo mật ứng dụng triển khai"] --> B["Chốt ROE, tài sản, owner, build, environment"]
    B --> C["Lập mapping source → artifact → digest → workload → URL"]
    C --> D["Phân lớp: app / dependency / image / runtime / IaC / cloud / edge"]
    D --> E["Chọn scanner và target phù hợp từng lớp"]
    E --> F["Chạy baseline/chỉ kiểm thử được phép"]
    F --> G["Thu findings + effective state + provenance"]
    G --> H{"Bằng chứng thuộc đúng layer và build?"}
    H -->|Không| I["Sửa setup, bổ sung evidence hoặc ghi coverage gap"]
    H -->|Có| J["Triage TP / FP / FN / impact + owner"]
    J --> K["Sửa đúng nguyên nhân ở lớp chịu trách nhiệm"]
    K --> L["Re-scan đúng target + regression behavior"]
    L --> M["Gate CI/CD + công bố phần chưa kiểm tra"]
~~~

### Bước 1 — Xác định Rules of Engagement (ROE)

Chủ hệ thống và AppSec thống nhất:

- Repository và phạm vi source code/config được phép đọc.
- Image registry/repository, digest, quyền truy cập SBOM/image scan.
- Cluster/namespace/workload, cloud account/project và resources được phép kiểm tra.
- URL/host/port/API scope cho DAST; tài khoản, thời gian, rate budget.
- Endpoint/operation không được phép tác động, dữ liệu fixture và rollback.
- Quy tắc thu log/redaction, người liên hệ và phân quyền xem findings.

**Quét source/image offline** thường ít tác động runtime nhưng vẫn cần quyền truy cập artifact và có thể làm lộ secrets trong kết quả. **DAST** tạo traffic và có thể gây side effects nên cần ROE chặt hơn.

### Bước 2 — Xây asset inventory và deployment map

Một inventory minh họa:

~~~yaml
# Hồ sơ thực hành giả, không phải input trực tiếp của scanner.
assessment_scope:
  service: "orders-service"
  commit: "abc1234"
  application: "Spring Boot"
  image_ref: "registry.example.test/orders@sha256:<reviewed-digest>"
  workload: "Deployment/orders-demo"
  namespace: "authorized-staging"
  ingress_url: "https://staging.example.test"
  terraform_revision: "plan-reviewed-123"
  app_profiles: ["staging"]
  owners:
    app: "orders-backend"
    image: "platform-build"
    kubernetes: "platform-sre"
    cloud: "cloud-infra"
  authorized_test_roles: ["fixture-user-A", "fixture-user-B"]
~~~

Nếu chưa biết image digest thực tế hay active profile, ghi **UNVERIFIED** thay vì tự điền từ tên tag/filename.

### Bước 3 — Tạo ma trận mục tiêu → công cụ → bằng chứng

| Mục tiêu | Công cụ/phương pháp | Artifact/evidence mong muốn |
| --- | --- | --- |
| Cấu hình Spring Security/Actuator | Semgrep rule + code/config review | File, line, commit, điều kiện profile |
| Data-flow trong Java | CodeQL + developer review | Source–sink path, build/extraction scope |
| Dependency vulnerabilities | SCA + SBOM | Package, version, advisory, usage |
| Image OS/JRE vulnerabilities | Image scan đúng digest | CVE, layer/package, digest, DB timestamp |
| Dockerfile/runtime privilege | Dockerfile/IaC policy + effective PodSpec | User, capabilities, mounts, policy |
| Kubernetes network/RBAC | Rendered manifests + cluster config review | Resource identity, roles, NetworkPolicy |
| Cloud public ingress/IAM | IaC policy + effective cloud state | Resource ID, plan, current rule, owner |
| Application runtime behavior | ZAP + integration tests | URL, request/response, role, trace, coverage |
| TLS, security headers ở edge | DAST + ingress/LB owner evidence | Effective endpoint/headers, config owner |

### Bước 4 — Chạy static scans trước, giữ nguyên nguồn gốc

Thực hiện SAST/SCA/image/IaC scan trong quyền đã được duyệt. Mỗi report phải gắn:

- **Scanner name, version và mode** (ví dụ image vs filesystem vs IaC).
- **Source commit / artifact digest / IaC plan revision**.
- **Rule/query/advisory DB version hoặc thời điểm**.
- Những thư mục, modules, file types hoặc package bị loại trừ.
- Exit code/scan errors và các warning của parser/extractor.

Một job quét **thất bại** vì thiếu quyền registry hoặc thiếu language extractor không được tự động đánh dấu **0 vulnerabilities**.

### Bước 5 — Kiểm tra effective runtime state có quyền

Nếu được owner cho phép, đối chiếu:

1. Image digest đang chạy với digest đã scan.
2. Effective PodSpec (user, env references, mounts, capabilities, seccomp, probes).
3. NetworkPolicy/RBAC thực tế và enforcement của cluster/CNI.
4. Cloud resource attachments, IAM effective grants và routing.
5. Config/profile app thực tế và các flag có hiệu lực, **không làm lộ secret**.
6. Edge/TLS/ingress settings ứng với URL DAST.

Không tự dùng `kubectl get secrets -o yaml` hoặc cloud API xuất tất cả credentials để “xem cấu hình”. Owner có thể cung cấp báo cáo **đã lọc** hoặc metrics/trace cần thiết.

### Bước 6 — Thử DAST trên baseline hợp lệ

Trước active scan, dùng một số request **đọc/ít rủi ro** đã được phép:

- Endpoint public theo chính sách trả đúng content.
- Account test A truy cập resource của A thành công.
- Account test B bị từ chối khi truy cập resource riêng của A, nếu ROE cho phép thử.
- Header/CORS/session được quan sát trên đường HTTPS thực.
- Không bị redirect vô tình sang login, WAF block, 429 hoặc timeout.

Nếu baseline không hợp lệ, **sửa setup hoặc ghi gap**, không đánh giá DAST findings của route đó.

### Bước 7 — Phân loại finding theo bằng chứng

Với mỗi phát hiện, hỏi:

1. Scanner nhìn **file, image, manifest, cloud resource hay response**?
2. Có cùng commit/image digest/deployment với hệ thống đang xét không?
3. Lỗi được phát bởi **app, edge, gateway, admission, runtime hay OS package**?
4. Có false positive do platform controls, build profile, dependency detection không?
5. Một lỗ hổng có **reachable** hoặc **ảnh hưởng** đến bối cảnh thực không?
6. Ai cần sửa, ai cần test lại và ai có quyền chấp nhận rủi ro?

**Reachability/exploitability** có thể khó chứng minh từ quét tĩnh. Nếu chưa có bằng chứng, giữ **NEEDS_INVESTIGATION**, không tự chuyển sang false positive hoặc accepted risk.

### Bước 8 — Sửa đúng tầng và chạy lại đúng phép kiểm

| Lỗi | Sửa chính | Xác minh lại |
| --- | --- | --- |
| Actuator lộ thông tin | Application/security config + edge access nếu có | SAST config + DAST endpoint test |
| CVE trong base image | Cập nhật package/base image, rebuild digest | Image scan/SBOM + test chạy app |
| Pod privileged | Deployment/Helm policy/securityContext | Rendered IaC + effective PodSpec |
| SSH public ingress | Terraform/cloud firewall/security group | IaC scan + live cloud effective state |
| HTTP security header sai | App hoặc ingress owner đã xác định | DAST response qua đường được phép |
| API thiếu BOLA check | Service/repository/object policy | SAST review + A/B integration/DAST |

### Bước 9 — Báo coverage, phần chưa kiểm tra và cleanup

Báo kết quả riêng theo từng layer. Thu hồi token/fixtures thử, dọn log hoặc report chứa dữ liệu nhạy cảm theo retention. Một scanner không có credential cloud, không truy cập được registry hoặc không đạt DAST auth baseline phải xuất **NOT_EVALUATED/SCAN_FAILED**, không được làm như đã hoàn thành.

## 10. SAST Semgrep/CodeQL cho cấu hình ứng dụng: tác dụng và giới hạn

### 10.1. Ví dụ rule Semgrep YAML cho Actuator exposure

~~~yaml
# Rule minh họa để ưu tiên review, không tự suy production exposed.
rules:
  - id: spring-actuator-wildcard-exposure-review
    languages: [yaml]
    severity: WARNING
    message: >-
      Cấu hình Actuator có thể mở rộng mọi endpoint.
      Xác minh active profile, auth, ingress và dữ liệu trả về.
    pattern: |
      management:
        endpoints:
          web:
            exposure:
              include: "*"
~~~

Rule nhắm tới cấu trúc YAML lồng nhau như:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
~~~

**Tín hiệu này chưa đủ để xác nhận endpoint public**:

- Có thể đây là `application-test.yml` không triển khai production.
- Spring Security hoặc ingress có thể chặn đúng chính sách.
- Cấu hình thực có thể bị property override.
- Actuator có thể chạy trên một management port/private network khác.
- Một endpoint có thể không được cung cấp trên build/version cụ thể.

Rule cũng **bỏ sót** cấu hình dạng dotted key, file properties, Helm template, environment variable hoặc framework wrapper khác. Cần test rule trên fixtures đúng và xem output/coverage của phiên bản Semgrep sử dụng; đây **không phải rule production đã được hiệu chỉnh**.

### 10.2. Fixtures positive, negative và edge

| Fixture | Cấu hình/bối cảnh | Nhãn kiểm tra rule | Hành vi runtime còn cần xác minh |
| --- | --- | --- | --- |
| P-01 | YAML lồng `include: "*"` ở profile thực | Match candidate | Auth + ingress + endpoint response |
| P-02 | `management.endpoints.web.exposure.include=*` trong properties | Positive mục tiêu mở rộng | Rule YAML đơn giản có thể FN; bổ sung rule khác |
| N-01 | `include: "health,info"` với policy đúng | Không match | Resource health/info có công khai hợp lệ không |
| N-02 | `include: "*"` trong fixture không deploy | Rule có thể match nhưng finding runtime không áp | Kiểm tra profile/deployment source |
| E-01 | Helm value thay vào Actuator config | Không biết nếu chưa render | Render values và quét effective manifest |
| E-02 | App config dùng private management port + auth | Cần review | Đường mạng thực và policy server |

**False positive của rule** khác với **finding runtime đúng nhưng đã được một layer khác chặn**. Một cấu hình rộng ở app có thể vẫn được owner yêu cầu giảm, dù ingress giảm khả năng khai thác từ Internet.

### 10.3. CodeQL phù hợp với logic Java hơn là toàn bộ YAML/cloud

CodeQL cho Java có thể hỗ trợ kiểm tra:

- Luồng dữ liệu từ input không đáng tin tới SQL/command/file/HTTP client.
- Bỏ qua hostname verification hoặc dùng API crypto không an toàn.
- Controller/handler và flow qua service/repository khi có mô hình.
- Một số cách xử lý auth, token hoặc logging trong mã nguồn.

Tuy nhiên:

- CodeQL **không tự hiểu** Terraform IAM policy, live Cloud Security Group hay quyền Pod runtime.
- Không mọi YAML/properties đều trở thành mô hình chương trình trong CodeQL DB.
- Nếu build/extractor thiếu module, kết quả **0 findings** không bảo đảm module đó đã được quét.
- Thư viện custom, annotations, policy engine hoặc generated code có thể cần model bổ sung.
- Khả năng diễn giải một object-level authorization phụ thuộc business policy và test fixtures, không chỉ một data-flow query.

**SAST config scan** và **runtime deployment verification** vì vậy cần đi cùng nhau.

### 10.4. Quy tắc chung khi viết detection cho cấu hình

1. Xác định **sai lệch** cụ thể: “Actuator expose tất cả endpoints”, “TLS hostname validation bị tắt” hay “debug flag production bật”.
2. Chọn **filetype/AST/regex/pattern** đúng engine và version.
3. Tạo ít nhất một **positive**, một **negative** và một **edge** fixture.
4. Phân tích override/active profile và khả năng lớp khác xử lý.
5. Không gọi `match` là exploitation; chuyển thành **candidate cần review** khi thiếu runtime evidence.
6. Nếu rule bỏ sót một dạng cấu hình hợp lệ trong scope, ghi **false negative/model gap**, không che.
7. Khi bật rule trong CI, đo precision, scan duration, coverage và owner xử lý.

Không cần viết rule cho mọi scanner: Dockerfile, Kubernetes YAML và Terraform thường có các bộ quy tắc IaC chuyên dụng hiệu quả hơn khi mục tiêu là **cấu hình hạ tầng**, còn Semgrep/CodeQL phát huy lợi thế ở **logic app và data-flow**.

## 11. CI/CD: nhiều quality gate cho nhiều lớp

### 11.1. Thiết kế theo chuỗi artifact

~~~mermaid
flowchart TD
    A["PR / source commit"] --> B["SAST + secret scan + dependency SCA"]
    B --> C["Unit / integration tests"]
    C --> D["Build JAR và container image + SBOM"]
    D --> E["Image vulnerability scan theo digest"]
    E --> F["IaC / Helm rendered manifest scan"]
    F --> G["Deploy staging được phê duyệt"]
    G --> H["Verify digest + effective app/K8s/cloud state"]
    H --> I["DAST ZAP + authenticated baseline"]
    I --> J["Triage findings, scan errors, scope gaps"]
    J --> K["Gate theo từng lớp + owner sign-off"]
~~~

Nhiều static scans có thể chạy song song. Điểm cốt lõi là **đầu ra có định danh thống nhất** và không dùng một bước thành công để che việc bước khác đã thất bại.

### 11.2. Một pipeline policy minh họa

~~~yaml
# Pseudoconfig thảo luận quality gate.
# KHÔNG phải cú pháp GitHub Actions/GitLab/ZAP/Trivy.
security_assessment:
  target_environment: "authorized-staging"
  artifacts:
    require_source_commit: true
    require_image_digest: true
    require_running_digest_match: true
    require_iac_revision: true
  source:
    require_sast_completed: true
    require_sca_completed: true
    require_secret_scan_completed: true
  image:
    require_scan_for_deployed_digest: true
    require_owner_review_for_unfixed_critical_findings: true
  infrastructure:
    require_rendered_manifest_or_plan_review: true
    require_effective_state_check_for_critical_resources: true
  application:
    require_valid_dast_authentication_baseline: true
    require_authorized_security_case_coverage: true
    prohibit_out_of_scope_active_scan: true
  reporting:
    separate_findings_from_scan_failures: true
    require_owners_and_expiry_for_risk_exceptions: true
    redact_secrets: true
~~~

Đây là **ý tưởng chính sách**, không phải các cờ có sẵn ở mọi sản phẩm. Cần triển khai bằng công cụ và quyền thực tế của tổ chức. Khi một stage không thể hoàn thành, trạng thái phải là **SCAN_FAILED/INCOMPLETE** thay vì `0 findings`.

### 11.3. Gating theo loại kết quả

| Kết quả | Có phải lỗi bảo mật đã xác minh? | Cách xử lý CI/CD |
| --- | --- | --- |
| SAST xác nhận data-flow nguy hiểm | Có thể, tùy triage/ground truth | Review severity và regression |
| SAST báo config pattern chưa rõ active profile | Chưa chắc | Candidate/needs review |
| Image có CVE package | Advisory match; exploitability chưa chắc | Đánh giá affected component, fix availability, SLA |
| IaC có public ingress trái policy | Misconfiguration candidate hoặc confirmed | Owner cloud xác minh plan/effective state |
| DAST xác minh BOLA bằng fixture | Có finding app rõ | Sửa server-side authz, regression |
| DAST 0 findings nhưng mọi response là login | **Không có kết luận** | `DAST_AUTH_SETUP_FAILED` |
| Image scan không truy cập được registry | **Không có kết luận** | `IMAGE_SCAN_FAILED` |
| Cloud scan thiếu permission đọc IAM | **Không có kết luận** | `CLOUD_SCOPE_INCOMPLETE` |
| Quét Helm chart chưa render values đích | **Không đủ bằng chứng** | `RENDERED_CONFIG_GAP` |

**Exit code 0** có thể chỉ là command chạy hết, không phải bảo đảm yêu cầu security đã đạt. Cần kiểm tra **coverage, scan diagnostics và bản deploy tương ứng** của từng công cụ.

### 11.4. Tách coverage cho từng đơn vị

Giả sử một chương trình kiểm thử có:

| Lớp | Planned unit | Valid units | Coverage |
| --- | ---: | ---: | ---: |
| SAST | 5 Java modules | 4 đã extract và scan | 80% |
| Dependency SCA | 3 build artifacts | 3 có SBOM/scan | 100% |
| Container image | 3 deployed digests | 2 đã scan | 66,7% |
| IaC | 12 critical resources | 11 đã review | 91,7% |
| DAST | 60 authorized testcases | 50 có verdict hợp lệ | 83,3% |
| Runtime posture | 2 clusters | 1 được xác minh | 50% |

Các số trên **chỉ minh họa**. Không cộng các tử/mẫu số để công bố một “tỷ lệ bảo mật”: **module**, **artifact**, **image digest**, **resource**, **testcase** và **cluster** là những đơn vị khác nhau. Ngay cả 100% planned scope không có nghĩa 100% bề mặt tấn công, vì inventory có thể thiếu tài sản.

### 11.5. Severity và remediation không giống nhau giữa các lớp

CVE `HIGH` trong package, IaC misconfiguration `HIGH` và BOLA `HIGH` có thể khác về khả năng tiếp cận, đường khai thác, loại dữ liệu bị ảnh hưởng, fix availability và các biện pháp giảm thiểu. Cần giữ **nguồn severity/advisory, confidence và business context**, không chỉ đếm findings.

Một ticket khắc phục phải gắn **owner, lớp nguyên nhân, artifact, SLA, regression và điều kiện đóng**. Việc vá base image cần **rebuild + re-scan đúng digest + smoke test**; việc sửa Spring Security cần **SAST/integration/DAST trên đúng build**; việc sửa cloud SG cần **IaC + effective-state validation**.

### 11.6. Ví dụ hồ sơ pipeline đã khử bí mật

~~~yaml
# Scan summary giả định, không chứa dữ liệu hệ thống thật.
scan_record:
  service: "orders-service"
  environment: "authorized-staging"
  source_commit: "abc1234"
  image_digest_ref: "sha256:<verified-digest>"
  deployment_revision: "<rollout-id>"
  iac_revision: "<reviewed-plan-id>"
  results:
    sast:
      status: "COMPLETED_WITH_MODULE_GAP"
      scope: "4/5 Java modules"
    image:
      status: "COMPLETED"
      target: "deployed image digest"
      findings: "separate advisory records"
    iac:
      status: "NEEDS_REVIEW"
      resource: "reviewed security group"
    dast:
      status: "COMPLETED_WITH_GAPS"
      valid_cases: 50
      planned_cases: 60
  outstanding:
    - "Java module not extracted"
    - "10 DAST cases not evaluated"
  secret_values_stored: false
  owners: ["AppSec", "backend", "platform", "cloud"]
~~~

Không dùng digest placeholder làm bằng chứng: phải đọc từ đúng image/deployment trong phạm vi có quyền rồi đối chiếu. Giữ liên kết artifact và thời điểm để không trộn findings của các build khác nhau.

## 12. Triage TP, FP, FN và khoảng trống theo tầng

### 12.1. Ma trận phân loại

| Nhãn | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **TP (true positive)** | Finding đúng theo policy/ground truth và có bằng chứng | Pod thực chạy privileged trái policy; API trả dữ liệu tenant khác |
| **FP (false positive)** | Scanner báo vấn đề nhưng điều kiện phát hiện không tồn tại theo bằng chứng | Nhận diện nhầm package version; đánh đồng test config với production |
| **FN (false negative)** | Vấn đề có thật trong phạm vi đã quét nhưng công cụ không phát hiện | Rule bỏ sót dạng khai báo; DAST bỏ sót lỗi trong case đã đánh giá |
| **Needs investigation** | Chưa đủ căn cứ về runtime applicability hoặc impact | Chưa biết image scan có đang chạy không |
| **Scan failed** | Công cụ không hoàn thành trên target | Registry không truy cập, CodeQL extraction lỗi, ZAP không login |
| **Coverage incomplete** | Vùng cần xem chưa được scan/test hợp lệ | Chưa scan cluster B hoặc các API methods quan trọng |
| **Risk accepted** | Rủi ro có thật được owner có thẩm quyền chấp nhận theo hạn | Package chưa có fix, có biện pháp bù và review date |
| **Duplicate/related** | Nhiều record cùng root cause hoặc chuỗi liên quan | Semgrep + ZAP đều gợi ý Actuator exposure |

**FP không đồng nghĩa “đã có biện pháp giảm thiểu”.** Một lỗi có thật nhưng tạm được WAF hoặc NetworkPolicy giảm khả năng tiếp cận vẫn có thể cần remediation hoặc **risk acceptance** đúng quy trình.

### 12.2. Scanner đúng về file nhưng chưa đúng về deployment

Semgrep thấy `debug: true` trong file `application-test.yml`. Quy tắc có thể **match chính xác**, nhưng không chứng minh profile này đang bật ở production. Có ba tầng kết luận:

1. **Pattern match:** source chứa một giá trị đáng review.
2. **Deployment relevance:** source property này có thực sự được chọn ở môi trường đích không?
3. **Security impact:** khi bật, debug có tiết lộ thông tin/chức năng nhạy cảm không?

Nếu scanner chỉ cam kết tìm pattern, match đúng theo mục tiêu rule nhưng vẫn **chưa phải TP của vulnerability runtime**. Gắn nhãn `REQUIRES_DEPLOYMENT_VERIFICATION` thay vì tạo kết luận quá rộng.

### 12.3. CVE image: phải đánh giá package, version và ảnh hưởng

Đặt các câu hỏi:

- Package thực sự có trong **digest đã deploy** không?
- Advisory có bị map sai do distro backport hoặc metadata package không?
- Chương trình vulnerable có được dùng ở runtime trong trường hợp đã mô tả không?
- Có fixed version/base image mới và kiểm thử hồi quy phù hợp không?
- Có giảm thiểu bởi quyền runtime/trust boundary đã **xác minh** không?
- Nếu chưa vá được, ai duyệt ngoại lệ, biện pháp bù và ngày hết hạn?

**Không xóa CVE chỉ vì ZAP không tái hiện được**: DAST thường không được thiết kế để chứng minh mọi package advisory không khai thác được. Cũng không bỏ qua CVE vì “có vẻ không dùng” khi thiếu đánh giá reachability đủ tin cậy.

### 12.4. IaC có thể báo sai vì chưa render hoặc chưa deploy

Ví dụ raw Helm template chứa `privileged: true` trong một nhánh template không được dùng ở staging. Một scanner tĩnh có thể gắn nhãn candidate. Cần:

1. Xác định **values/environment** thực sự render.
2. Đối chiếu resource nào được apply/admitted.
3. Xem effective PodSpec và policy bổ sung.
4. Giữ rule đối với trường hợp rủi ro thật, không tắt rộng để hết cảnh báo.
5. Nếu cấu hình thực vi phạm policy, sửa chart/values hoặc admission policy tương ứng.

Nhiều đội quét **cả source templates và rendered manifests** nhưng báo rõ ý nghĩa khác nhau.

### 12.5. DAST gặp WAF/CSRF/rate limit hoặc lỗi hạ tầng

Các response `403` do WAF, `429` do gateway, `502/503/504` do upstream, login redirect hoặc page fallback có thể khiến DAST **không đánh giá được handler**:

- Request phải tới đúng chức năng với session/preconditions hợp lệ.
- Trang WAF block chung không chứng minh app có object authorization đúng.
- Một error page có chuỗi đáng ngờ chưa chắc xuất phát từ API handler bị báo.
- HTTP 200 trả trang login không phải test API thành công.
- Timeout không đồng nghĩa server chưa có side effect.

Ghi `BLOCKED_BY_WAF`, `RATE_LIMITED`, `INFRA_FAILED` hoặc `AUTH_SETUP_FAILED` khi có bằng chứng. Những ca này **không phải true negative**.

### 12.6. Hồ sơ tối thiểu cho một ticket

~~~text
Finding ID: <unique-review-id>
Layer: app-config | image-CVE | runtime | IaC | cloud | DAST
Asset: <file/resource/image digest/URL pattern>
Environment: <authorized environment>
Version: <commit/digest/plan/rollout>
Detector: <scanner + mode + rule/advisory database version>
Observed condition: <redacted evidence>
Expected security policy: <specific condition>
Applicability: confirmed | suspected | not-applicable | unknown
Triage: TP | FP | needs-investigation | accepted-risk
Owner: <responsible team>
Remediation: <change at correct layer>
Verification: <same scope + regression + effective state>
Coverage gaps: <explicit unknowns>
~~~

Không đưa nguyên secret, token, private key, PII hoặc dữ liệu nhạy cảm vào ticket dù gọi đó là “bằng chứng”. Dùng reference đến nơi lưu chứng cứ có phân quyền và retention phù hợp.

## 13. Bài tập tình huống

Các bài tập sau dùng **tài sản giả, kết quả minh họa**, không yêu cầu kết nối tới hệ thống thật.

### Bài tập A — ZAP không tìm lỗi, image scanner báo CVE

Một image `orders-service` có CVE trong package hệ điều hành. ZAP trên `/api/orders` không có alert mới.

**Yêu cầu:** có thể đóng CVE không? Cần bằng chứng gì?

**Gợi ý:** không. ZAP kiểm tra hành vi HTTP của các route được thử, không chứng minh package CVE không ảnh hưởng. Cần package/advisory, image digest đang chạy, fix availability và triage runtime impact.

### Bài tập B — Spring config tốt nhưng ingress không có HTTPS

`application-prod.yml` khai báo `server.servlet.session.cookie.secure: true`. Tuy nhiên ingress public có listener HTTP được owner xác nhận chưa redirect/khóa theo policy, và một số chức năng còn truy cập qua HTTP.

**Yêu cầu:** tầng nào cần sửa và kiểm chứng?

**Gợi ý:** app cookie flag và edge TLS/HSTS/redirect là các trách nhiệm khác nhau. Không coi một property Spring là bằng chứng public HTTPS đã an toàn; cần xử lý edge và xác minh browser/HTTP behavior theo ROE.

### Bài tập C — Dockerfile chạy non-root, pod chạy privileged

Image dùng `USER 10001` nhưng Kubernetes workload có `privileged: true`. Image scan không có finding image misconfig.

**Yêu cầu:** có thể nói runtime đã harden hoàn toàn không?

**Gợi ý:** không. User UID khác quyền privileged và các capabilities/namespace. Kiểm tra effective PodSpec, admission policy và workload requirements; sửa Kubernetes config nếu trái policy.

### Bài tập D — SSH security group mở toàn Internet

Terraform mô tả inbound port 22 từ `0.0.0.0/0`. DAST chỉ kiểm tra URL HTTPS ứng dụng và báo 0 findings.

**Yêu cầu:** scanner nào phù hợp và ai nên xử lý?

**Gợi ý:** IaC/cloud network scan + effective-state review, owner cloud/network. ZAP không có mục tiêu quét policy security group; phải đánh giá attachment/routing và giảm exposure theo policy.

### Bài tập E — Helm values khác nhau giữa staging/production

Repo có `values-staging.yaml` bật debug, `values-prod.yaml` tắt debug. Scanner chỉ quét raw template và báo debug được bật ở production.

**Yêu cầu:** TP hay FP?

**Gợi ý:** cần xem render/plan/active values đúng môi trường. Pattern có thể đúng trong staging nhưng runtime production chưa được chứng minh. Báo candidate/needs verification, không sửa nhãn ground truth bằng suy đoán.

### Bài tập F — Container image scan nhầm artifact

Pipeline quét tag `orders:stable` vào buổi sáng. Đến chiều registry tag đó đã được trỏ sang image digest mới, và Kubernetes triển khai bản mới nhưng không quét lại.

**Yêu cầu:** tại sao báo “image đang chạy đã được scan” có thể sai?

**Gợi ý:** tag có thể mutable, trong khi kết quả quét gắn với nội dung ở một thời điểm. Cần so **digest quét ↔ digest image đang chạy**, scanner DB timestamp và build provenance. Nếu khác nhau, đánh dấu `IMAGE_PROVENANCE_GAP` và quét đúng digest.

### Bài tập G — Actuator bị lộ nhưng ba lớp cùng có trách nhiệm

Semgrep thấy `management.endpoints.web.exposure.include: "*"`, IaC cho ingress route `/actuator/**` và ZAP dùng account không quyền thấy dữ liệu environment nhạy cảm.

**Yêu cầu:** phân chia root cause và remediation.

**Gợi ý:** app config mở endpoint, ingress cho phép route, thiếu chặn đủ tại app/edge. Có thể là một sự cố xuyên lớp; phải có owner cho cả app và edge, giữ finding evidence của từng scanner, sửa policy/authorization rồi regression cả source config lẫn response.

### Bài tập H — Pod đã có NetworkPolicy, API vẫn bị BOLA

Kubernetes NetworkPolicy chỉ cho gateway gọi `orders-service`. Một user A đăng nhập qua gateway vẫn truy cập được đơn của user B vì API query chỉ dùng `orderId`.

**Yêu cầu:** NetworkPolicy đã làm nhiệm vụ gì và lỗ hổng nằm ở đâu?

**Gợi ý:** NetworkPolicy hạn chế **nguồn kết nối tới Pod**, không biết quyền end user trên đơn hàng. BOLA nằm ở **application object-level authorization**; sửa server policy/repository và kiểm chứng bằng tài khoản fixture A/B.

### Bài tập I — CodeQL không thấy lỗi vì Java module bị bỏ qua

CodeQL job thành công nhưng log extractor cho thấy module `payment-service` không được build/extract. Nhóm đưa ra kết luận “không có SAST finding trong payment”.

**Yêu cầu:** báo cáo phải ghi gì?

**Gợi ý:** ghi `SAST_COVERAGE_INCOMPLETE`, phạm vi module thiếu và lý do. Không gọi 0 findings của các module khác là bằng chứng payment an toàn; sửa build/extraction, chạy lại và liên kết artifact.

### Bài tập J — Terraform plan an toàn nhưng cloud state bị đổi thủ công

Repo IaC giới hạn inbound tới private CIDR. Runtime posture report của owner cho thấy một rule public đã được thêm thủ công trên resource thật.

**Yêu cầu:** kết quả nào nên dùng cho đánh giá rủi ro hiện tại?

**Gợi ý:** runtime effective state cho biết **tình trạng hiện hành**; source/plan nói tình trạng mong muốn. Cần xác minh resource/timestamp, xử lý drift và policy change control. IaC scan pass không xóa finding live cloud.

### Bài tập K — Quét image không cho phép truy cập registry

Pipeline chạy lệnh scan nhưng registry trả lỗi authorization. Bước CI dùng `continue-on-error` và vẫn xuất `0 critical CVEs`.

**Yêu cầu:** cần sửa quality gate thế nào?

**Gợi ý:** tách `SCAN_FAILED` khỏi kết quả `COMPLETED_WITH_NO_MATCHES`, kiểm tra scanner output/exit diagnostics, dùng credential có quyền và scan đúng digest. Không tự giả lập số không.

### Bài tập L — Cấu hình cookie đúng, logout vẫn không hủy session

ZAP xác nhận cookie có `Secure` và `HttpOnly`. Integration test trên tài khoản thử lại cho thấy session cũ sau logout vẫn được server chấp nhận để đọc tài nguyên bảo vệ.

**Yêu cầu:** đây là lỗi nào? Có liên quan tới container image scan không?

**Gợi ý:** đây là lỗi **session lifecycle/application security**. Cookie flags không thay thế server-side invalidation. Sửa logout/session store, thêm regression; image scan không thể khẳng định việc hủy phiên đúng.

## 14. Checklist trước khi chốt phạm vi quét

### 14.1. Tài sản và điều kiện đánh giá

- [ ] Có ROE cho source, image registry, cluster, cloud account và URL DAST.
- [ ] Có owner và quyền đọc bằng chứng ở từng lớp, không tự mở rộng phạm vi.
- [ ] Có sơ đồ đường đi **client → edge → app → DB** và pipeline build/deploy.
- [ ] Có commit, artifact, image digest, deployment revision và IaC revision.
- [ ] Có kiểm tra đúng profile và property sources, không suy từ tên file.
- [ ] Có phân biệt production/staging, URL public/private và những phần ngoài scope.

### 14.2. Cấu hình ứng dụng

- [ ] Đã xem Spring Security/authn/authz, object policy và session/CSRF theo threat model.
- [ ] Đã xem CORS, HTTP security headers, error handling, Actuator và debug flags.
- [ ] Đã kiểm tra secret source và log redaction, không lấy raw secret làm evidence.
- [ ] Đã phân biệt config trong source với effective runtime và edge overrides.
- [ ] DAST có baseline đúng role/session/fixture và tới được handler.
- [ ] Đã phân biệt response của application với WAF/gateway/login/error page.

### 14.3. Image và dependency

- [ ] Dockerfile/build context không vô tình copy secret hoặc file không cần thiết.
- [ ] Có SBOM/dependency scan và phân biệt với OS/package image scan.
- [ ] Image được quét bằng **đúng digest** đang deploy, có scanner DB time/version.
- [ ] Đã xem base image maintenance, CVE applicability/fix version và triage owner.
- [ ] Không coi `USER` hoặc `EXPOSE` trong Dockerfile là bảo đảm runtime.
- [ ] Không coi 0 CVE đã quét là ứng dụng không có logic vulnerability.

### 14.4. Container runtime/Kubernetes

- [ ] Effective PodSpec có user, privilege, capabilities, seccomp, filesystem và mounts hợp lệ.
- [ ] ServiceAccount/RBAC/workload identity có least privilege phù hợp.
- [ ] NetworkPolicy và CNI enforcement được xem cùng service mesh/ingress.
- [ ] Có resource limits/requests và biết impact của chúng đến availability.
- [ ] Admission/Helm values và live state có được đối chiếu, không chỉ quét raw YAML.
- [ ] Node/cluster runtime posture được báo riêng với image/package findings.

### 14.5. Cloud/IaC và edge

- [ ] Terraform/CloudFormation/Helm được review/render theo đúng environment.
- [ ] Live IAM, security group, load balancer, storage policy và routing được kiểm tra khi cần.
- [ ] Có phát hiện drift so với khai báo, biết resource ID và người chịu trách nhiệm.
- [ ] TLS termination/certificate/HSTS được kiểm tra ở nơi thực sự phát response.
- [ ] Không coi ingress chỉ mở HTTPS là minh chứng nội bộ không có lỗi.
- [ ] Không thay network/IAM production chỉ để xác minh một candidate.

### 14.6. Kết quả và pipeline

- [ ] SAST, SCA, secret, image, IaC, runtime và DAST được báo **đúng loại target/mode**.
- [ ] Scanner failure, parser/extractor warning và missing permissions không được đổi thành 0 findings.
- [ ] Coverage dùng đúng đơn vị: module, digest, resource, testcase hay cluster.
- [ ] TP/FP/FN, needs investigation, coverage gap và risk accepted được tách rõ.
- [ ] Mỗi finding có layer, owner, commit/digest, evidence và cách xác minh lại.
- [ ] Quality gate yêu cầu đúng artifact và precondition, không chỉ exit code.
- [ ] Findings được triage đúng quyền, secrets/PII trong log đã được redacted.
- [ ] Thử nghiệm có fixture, cleanup và kế hoạch rollback phù hợp.

## 15. Nguồn tham khảo để đọc sâu

Khi áp dụng thực tế, kiểm tra tài liệu đúng phiên bản công cụ/framework đang dùng:

1. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm thử hành vi ứng dụng, authentication, configuration và API.
2. [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — hardening container và phân biệt rủi ro runtime.
3. [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/) — build context, image, layers và quy trình build.
4. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — các mức bảo vệ Pod và kiểm soát privilege.
5. [Kubernetes — NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — policy ingress/egress và điều kiện enforcement.
6. [ZAP — Documentation](https://www.zaproxy.org/docs/) — scope, authentication, passive/active scan và reporting.
7. [Semgrep — Documentation](https://semgrep.dev/docs/) — quy tắc phân tích source/config và rule tests.
8. [CodeQL — Documentation](https://codeql.github.com/docs/) — extraction, queries, source–sink/data-flow.

Đây là tài liệu tham khảo phương pháp, **không phải bằng chứng các ví dụ trong bài đã được chạy**. Các flags, mẫu manifests và công cụ có thể thay đổi theo phiên bản và cách triển khai.

## Ghi nhớ

**Cấu hình ứng dụng**, **container image**, **runtime Kubernetes** và **hạ tầng/cloud** là những lớp khác nhau, nên **phép quét và lời kết luận phải gắn đúng lớp**. SAST như Semgrep/CodeQL tìm vấn đề trong source/config mà nó thực sự phân tích; SCA và image scan đánh giá dependencies/packages theo advisory; IaC/cluster/cloud assessment kiểm tra khai báo và quyền/tài nguyên có hiệu lực; DAST như ZAP xác minh hành vi HTTP của ứng dụng **đang chạy** trong phạm vi cho phép. Một scanner `0 findings` **không chứng minh** các lớp khác hoặc các mục tiêu chưa được đánh giá an toàn. Hãy gắn kết **commit → artifact → image digest → deployment/IaC revision → URL/runtime evidence**, phân loại TP/FP/FN và coverage gap có chủ sở hữu, sửa đúng tầng rồi chạy lại đúng phép kiểm. Trong CI/CD, **quality gate theo lớp, provenance và độ bao phủ hợp lệ** quan trọng hơn một trạng thái xanh chung.
