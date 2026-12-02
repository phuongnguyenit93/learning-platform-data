# Quét lỗ hổng image và diễn giải kết quả trong ngữ cảnh sử dụng

Một image container có thể bị báo **12 lỗ hổng HIGH**, nhưng điều đó chưa trả lời được câu hỏi: **dịch vụ đang chạy có thực sự bị khai thác theo những cách đã công bố hay không, và cần sửa lỗi nào trước?** Ngược lại, một báo cáo ghi **0 CVE** không chứng minh image an toàn: công cụ có thể không nhận diện được thư viện tự biên dịch, chưa có advisory về lỗi mới, phân tích sai phiên bản distro, hoặc ứng dụng có lỗ hổng logic và cấu hình ngoài phạm vi quét.

Trong chương **An toàn chuỗi cung ứng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, bài này hướng dẫn **quét lỗ hổng của Docker image, kiểm tra chất lượng kết quả và ưu tiên xử lý theo ngữ cảnh sử dụng**. Kiến thức được liên hệ với Docker Engine, Dockerfile, BuildKit/multi-stage, image layers, registry, Compose, tài nguyên và mạng, cùng các biện pháp bảo mật vận hành.

**Nguyên tắc xuyên suốt:** kết quả quét là **tín hiệu để điều tra**, không phải bằng chứng tự thân rằng image đã bị khai thác hay hoàn toàn không có rủi ro. Quyết định phải dựa trên **đúng artifact**, **đúng gói/phiên bản**, **mức độ khai thác thực tế**, **đường tiếp xúc với tác nhân tấn công**, **tác động nghiệp vụ** và **khả năng khắc phục**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vulnerability scan, Software Bill of Materials (**SBOM**), kiểm tra secret, misconfiguration, image signing và runtime monitoring.
2. Xác định đúng image reference, **digest**, nền tảng `linux/amd64` hay `linux/arm64`, phạm vi base image và dependency ứng dụng cần quét.
3. Chạy được các lệnh kiểm tra bằng **Docker Scout**, **Trivy** hoặc **Grype** khi công cụ đã cài và có quyền truy cập image.
4. Đọc package name, installed version, fixed version, distro namespace, vulnerability ID, advisory, severity, confidence và vị trí package trong image.
5. Giải thích khác biệt giữa **CVSS**, **EPSS**, **CISA KEV**, reachability, exposure, business impact và **VEX**.
6. Phân biệt **phát hiện đúng nhưng không khai thác được trong ngữ cảnh này**, **false positive**, **false negative**, **chưa có bản vá** và **bản vá backport**.
7. Xây dựng bảng ưu tiên sửa lỗi cho internet-facing API, internal worker, build-only dependency, image chạy đặc quyền hoặc service chứa dữ liệu nhạy cảm.
8. Đề xuất remediation hợp lý: nâng base image, nâng thư viện, bỏ package không cần, rebuild/redeploy theo digest, giảm đặc quyền hoặc đưa mitigations tạm thời.
9. Tích hợp quét vào CI/CD với chính sách fail gate, xử lý scanner errors, ngoại lệ có thời hạn và re-scan khi advisory/database cập nhật.
10. Hoàn thành lab minh họa build–SBOM–scan–triage–remediate–rescan mà **không tạo CVE giả** và không phụ thuộc số lượng findings cố định.

## 1. Image vulnerability scanning thực chất là gì?

Image được tạo từ Dockerfile, base image, các lệnh `RUN`, package managers, thư viện ứng dụng và các tệp được `COPY` vào runtime. Scanner cố gắng **nhận diện thành phần phần mềm** (tên, phiên bản, hệ sinh thái, nguồn gốc) rồi đối chiếu với **cơ sở dữ liệu advisory/lỗ hổng**.

~~~mermaid
flowchart TD
    A["Dockerfile + source + lockfile"] --> B["BuildKit: tạo OCI/Docker image"]
    C["Base image và OS packages"] --> B
    B --> D["Image theo digest + platform"]
    D --> E["Phân tích packages / SBOM"]
    E --> F["Đối chiếu CVE, GHSA, OS vendor advisories"]
    F --> G["Findings: package, version, severity, fix"]
    G --> H["Triage: deployment, reachability, impact, KEV/EPSS"]
    H --> I["Sửa / mitigation / VEX được chứng minh"]
    I --> J["Build lại và scan lại artifact mới"]
    J --> K["Deploy + theo dõi advisory mới"]
~~~

Một scanner **không** thường chạy thử exploit, chứng minh đường tấn công hoặc biết cấu hình ứng dụng đang phục vụ người dùng nào. Kết quả là các **matches** giữa inventory của image với dữ liệu lỗ hổng, có độ tin cậy và giới hạn riêng.

### 1.1. Các loại kiểm tra khác nhau

| Loại kiểm tra | Câu hỏi nó có thể trả lời | Điều nó không tự bảo đảm |
| --- | --- | --- |
| **Vulnerability scan** | Image chứa phần mềm nào có advisory đã biết? | Advisory chắc chắn khai thác được với ứng dụng này |
| **SBOM** | Có những thành phần nào, phiên bản/PURL nào? | Thành phần đó an toàn, không có CVE |
| **Secret scan** | Có dấu hiệu credential/key trong files/layers? | Mọi secret đã được tìm đủ, key đã được thu hồi |
| **Misconfiguration scan** | Dockerfile/image cấu hình có dấu hiệu rủi ro? | Network/Compose/runtime hoàn toàn an toàn |
| **Image signature/attestation** | Artifact do bên nào ký/chứng thực, có provenance gì? | Nội dung không chứa lỗ hổng |
| **Runtime detection** | Tiến trình có hành vi/kết nối bất thường khi chạy? | Phát hiện được mọi lỗ hổng chưa kích hoạt |
| **Penetration test/code review** | Đường tấn công và lỗi logic cụ thể là gì? | Tất cả dependency có CVE đều đã vá |

Các kỹ thuật **bổ sung cho nhau**. Nếu quét CVE không tìm thấy lỗi, vẫn cần kiểm tra auth, input validation, secret handling, network segmentation và health/observability.

### 1.2. Tại sao cùng Dockerfile có thể cho kết quả scan khác nhau?

Vì:

- `FROM python:3.13-slim` là **tag có thể dịch chuyển**, pull vào hai thời điểm có thể trỏ tới nội dung khác.
- Một tag đa kiến trúc có các manifests cho `linux/amd64` và `linux/arm64`, chứa các binaries/gói khác nhau.
- Cơ sở dữ liệu CVE và nguồn vendor advisory của scanner được **cập nhật theo thời gian**.
- Scanner A và B có cách nhận diện package, CPE/PURL, distro backports và confidence khác nhau.
- Một scan tính cả các layers cũ, còn scan khác chỉ xét **final filesystem/runtime**.
- Một scan chạy local image cũ; scan khác truy xuất tag cùng tên từ registry.
- Scanner không hỗ trợ hệ sinh thái package, binary đóng gói hoặc SBOM format nhất định.

**Vì vậy, muốn so sánh kết quả phải cố định artifact, platform, scanner version/config, thời điểm và nguồn dữ liệu.** Không so sánh đơn thuần số HIGH của hai lần scan khác đầu vào.

## 2. Xác định đúng artifact trước khi đọc findings

### 2.1. Tag, image ID và manifest digest không hoàn toàn giống nhau

Ví dụ:

~~~text
registry.example.com/team/api:1.2.3
registry.example.com/team/api@sha256:<manifest-digest>
local image ID: sha256:<image-config-digest>
~~~

**Tag** là tên tham chiếu tiện dụng, có thể bị thay đổi trong registry nếu không có immutable tag policy. **Registry/manifest digest** định danh nội dung manifest (hoặc index đa nền tảng); còn **image ID** local thường là digest của image config — không được coi hai trường này luôn bằng nhau.

Lệnh quan sát:

~~~bash
docker image inspect --format '{{.Id}}' IMAGE_REF
docker image inspect --format '{{json .RepoDigests}}' IMAGE_REF
docker image inspect --format '{{.Os}}/{{.Architecture}}' IMAGE_REF
~~~

Thay `IMAGE_REF` bằng tag/digest thật. Image build local chưa push có thể có `RepoDigests` rỗng; đó là trạng thái bình thường, không có nghĩa `docker image inspect` bị lỗi.

Khi có registry image, ưu tiên ghi **immutable reference** để mọi người quét đúng artifact đã triển khai. Nếu image index đa kiến trúc, lưu cả **index digest** và **platform cụ thể** của runtime.

### 2.2. Multi-platform: đừng quét amd64 rồi kết luận arm64 an toàn

Một image có thể chứa:

~~~text
image index
  ├── linux/amd64 -> manifest A -> OS packages A
  └── linux/arm64 -> manifest B -> OS packages B
~~~

Một scanner có thể tự chọn nền tảng mặc định của máy phân tích. Nếu hệ thống deploy cả hai architectures, hãy quét **đúng từng platform** và gắn findings với platform tương ứng. Docker Scout/Trivy có cờ `--platform` ở những lệnh thích hợp; cần kiểm tra tool version nếu không hỗ trợ.

Ví dụ, với một image đã được publish:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.2.3
docker scout cves --platform linux/amd64 registry.example.com/team/api:1.2.3
docker scout cves --platform linux/arm64 registry.example.com/team/api:1.2.3
~~~

Đây là **ví dụ cú pháp với registry giả định**; không chạy nguyên lệnh nếu không sở hữu image đó. Phải xác minh manifest index có platform yêu cầu. Nếu image chỉ có amd64, yêu cầu quét arm64 có thể thất bại; đó là **artifact/platform không tồn tại**, không phải bằng chứng không có CVE.

### 2.3. Stage build và final runtime image

~~~dockerfile
FROM golang:1.25 AS build
WORKDIR /src
COPY . .
RUN go build -o /out/app .

FROM scratch
COPY --from=build /out/app /app
ENTRYPOINT ["/app"]
~~~

Đây là **ví dụ cấu trúc**, thiếu mã nguồn ứng dụng và chưa bảo đảm biên dịch static hoàn toàn trên mọi hệ điều hành. Ý quan trọng: compiler/toolchain và packages ở **build stage** không mặc nhiên có trong **final image**.

Nếu CVE chỉ thuộc compiler trong builder stage mà binary cuối không bao gồm thư viện bị ảnh hưởng, **báo cáo CVE ở builder image không đồng nghĩa lỗ hổng hiện diện ở runtime image**. Tuy nhiên, rủi ro build stage vẫn cần xét riêng: build-time RCE, malicious toolchain, tác động tới artifact, CI credentials và integrity của chuỗi cung ứng.

Ngược lại, “final image nhỏ” không tự chứng minh an toàn: binary Go/Rust/C hoặc JAR có thể **nhúng dependency** và không có package manager database giúp scanner nhận diện.

### 2.4. Package thực sự nằm trong image cuối?

Những câu hỏi cần hỏi cho mỗi finding:

1. Package có trong **filesystem final image** hay chỉ ở build stage?
2. Có bị xóa ở layer sau không? Scanner đang xem final merged filesystem hay all layers?
3. Package là **OS package** (apk/dpkg/rpm), **language package** (pip/npm/Maven) hay binary tĩnh?
4. Package có thể được gọi tại runtime hay là công cụ debug không còn dùng?
5. Scanner có nhận diện đúng phiên bản đã **backport patch** từ vendor không?
6. Có nhiều phiên bản của cùng dependency tại các đường dẫn khác nhau không?

**Lưu ý bảo mật:** xóa một tệp chứa secret trong Dockerfile layer sau không loại secret khỏi các layers cũ. Một vulnerability scanner chỉ nhìn final filesystem cũng có thể không phát hiện mọi rủi ro dữ liệu trong lịch sử layer; phải kiểm tra secret/layer riêng.

## 3. Hiểu dữ liệu trong một finding trước khi xếp hạng

Một kết quả vulnerability scan thường có các trường:

| Trường | Ý nghĩa cần xác minh | Lỗi diễn giải phổ biến |
| --- | --- | --- |
| `VulnerabilityID` / CVE/GHSA | Định danh advisory/lỗ hổng | Tưởng một ID luôn tương ứng duy nhất một package |
| `PkgName` | Package được match | Nhầm package của builder với runtime |
| `InstalledVersion` | Phiên bản scanner nhận diện | Bỏ qua distro revision, epoch, backport |
| `FixedVersion` | Phiên bản scanner cho biết có bản sửa | Coi dấu trống là “không bao giờ có bản vá” |
| Package ecosystem/type | `apk`, `deb`, `rpm`, `npm`, `pypi`, `maven`, `golang`… | So phiên bản package từ các ecosystems khác nhau bằng quy tắc chung |
| Distro/namespace | Alpine, Debian, Ubuntu, RHEL… và release | Áp CVE NVD upstream cho vendor package đã backport |
| Severity/CVSS | Mức độ nghiêm trọng kỹ thuật theo nguồn dữ liệu | Đồng nhất với khả năng bị tấn công tại deployment |
| Advisory source | OS vendor, GHSA, NVD, OSV… | Nghĩ mọi nguồn dùng cùng tiêu chí/độ cập nhật |
| Match type/location | Match trực tiếp/heuristic, đường dẫn/layer | Không kiểm tra confidence, CPE sai |
| Fix state | Fixed/not fixed/unknown/won't-fix | Tự bỏ qua không có fix |
| SBOM/PURL | Cách định danh component và nguồn gốc | Coi SBOM hoàn chỉnh dù binary bị đóng gói |

### 3.1. Một finding minh họa, không phải CVE thực

~~~text
Finding ID: LAB-FINDING-01                  (chỉ là dữ liệu bài tập)
Image: example/api@sha256:<digest-giả-định>
Platform: linux/amd64
Package: libexample-http
Installed version: 1.4.0
Affected version range: < 1.4.3
Fixed version: 1.4.3
Severity: HIGH (nguồn vendor)
Path: /usr/lib/libexample-http.so
Status: chưa xác minh reachability
~~~

**Không có CVE thật nào được khẳng định ở đây.** Mục đích là luyện cách tách **phát hiện do scanner báo** khỏi **kết luận triage**. Package name, phiên bản và đường dẫn trong khung này đều là giả định.

Từ một dòng dữ liệu như vậy, chưa thể kết luận rằng API công khai đang gọi `libexample-http`, kẻ tấn công điều khiển được input tới API bị lỗi, hoặc `1.4.3` đã có trong đúng distro repository đang sử dụng.

### 3.2. Fixed version là một gợi ý theo nguồn, không phải lệnh nâng vô điều kiện

Nếu scanner nói “fixed in version X”, cần xem:

- X có thuộc **đúng distribution/repository** không, hay là upstream release khác?
- Bản sửa có được **backport** vào phiên bản thấp hơn với distro revision khác không?
- Dependency là direct/transitive, package manager có thể nâng riêng hay phải cập nhật base image?
- Nâng X có gây breaking changes, thay ABI, thay API hay lỗi runtime không?
- Có bản sửa được phát hành **trước thời điểm scan** nhưng scanner DB chưa cập nhật không?

Đối với các gói do OS vendor phân phối, **security advisory của vendor + package changelog** thường quan trọng để biết package đã được vá dù upstream version nhìn có vẻ cũ. Không tự kết luận backport đã xảy ra nếu không có bằng chứng từ vendor.

## 4. Severity khác với mức ưu tiên khắc phục trong thực tế

Không nên đặt thứ tự sửa lỗi chỉ bằng cách sort từ `CRITICAL` xuống `LOW`. Các mô hình chấm điểm giúp thu hẹp điều tra, nhưng **rủi ro tổ chức** còn phụ thuộc khả năng tiếp cận vulnerable code, mức đặc quyền container, dữ liệu và hệ thống đích.

### 4.1. CVSS: mức độ nghiêm trọng kỹ thuật

**Common Vulnerability Scoring System (CVSS)** mô tả đặc điểm kỹ thuật và tác động tiềm tàng của lỗ hổng qua các metrics. CVSS v3.x và v4.0 có cách chấm/nhóm metrics khác nhau; không trộn giá trị mà thiếu phiên bản.

Ví dụ các yếu tố thường quan tâm:

- **Attack vector**: khai thác qua network, adjacent network, local hay physical.
- **Attack complexity/requirements**: có cần điều kiện phức tạp hoặc trạng thái đặc biệt?
- **Privileges required**: kẻ tấn công phải có quyền gì trước?
- **User interaction**: có cần người dùng kích hoạt thao tác?
- **Impact**: confidentiality, integrity, availability bị ảnh hưởng đến đâu?

Một CVSS base score cao phản ánh lỗ hổng **có thể nghiêm trọng khi điều kiện khai thác thỏa mãn**, chứ không đo xác suất tấn công vào đúng service của bạn. Nếu scanner dùng severity của vendor thay vì NVD, nhãn HIGH/CRITICAL có thể khác nhau; nên lưu cả `SeveritySource`/advisory.

### 4.2. EPSS: xác suất khai thác quan sát được, không phải CVSS

**Exploit Prediction Scoring System (EPSS)** do FIRST công bố ước lượng xác suất một CVE được quan sát khai thác trên thực tế trong **30 ngày tiếp theo**, trên thang từ `0` đến `1`, cập nhật theo ngày.

Ví dụ **giả định**: EPSS `0.40` có thể hiểu là mô hình ước lượng xác suất khoảng 40% trong quần thể quan sát, **không phải** 40% số container của bạn sẽ bị xâm nhập. EPSS percentile là thứ hạng tương đối, **không phải xác suất**. EPSS không biết Docker Compose network của bạn, tài sản cần bảo vệ hay biện pháp phòng thủ tại chỗ.

**Không dùng EPSS thấp để xóa nghĩa vụ xử lý** khi đã có bằng chứng khai thác thực tế hoặc khi hệ thống chứa tài sản rất nhạy cảm. Điểm EPSS thay đổi theo thời gian; ghi ngày truy xuất khi đưa vào quyết định.

### 4.3. CISA KEV: có bằng chứng đã bị khai thác

**Known Exploited Vulnerabilities (KEV)** của CISA tập hợp các CVE có bằng chứng về việc bị khai thác thực tế theo tiêu chí danh mục. Nếu một finding thuộc KEV và thực sự ảnh hưởng tới image/service đang dùng, đó là tín hiệu **ưu tiên xử lý cao**, kể cả CVSS không nằm trong nhóm cao nhất.

**Phân biệt chính xác:**

- Có trong KEV → đã có bằng chứng exploitation theo tiêu chí CISA; **không** có nghĩa instance của bạn đã bị xâm nhập.
- Không có trong KEV → **không** chứng minh CVE chưa từng bị khai thác.
- EPSS thấp nhưng CVE có trong KEV → không bỏ qua KEV.
- Chưa có CVE/advisory → scanner có thể chưa biết lỗ hổng dù khai thác đã tồn tại.

Không nhầm thời hạn xử lý KEV dành riêng cho một số cơ quan theo quy định với **SLA tự động áp dụng cho mọi tổ chức**. Tổ chức phải đặt policy và nghĩa vụ pháp lý/hợp đồng riêng.

### 4.4. Reachability và exposure mới là ngữ cảnh

Đối với một CVE trong HTTP parser, hãy phân biệt:

1. Package có trong final runtime image không?
2. Application có **load/call** vulnerable function không?
3. Có luồng request/input **do tác nhân tấn công kiểm soát** dẫn tới vulnerable function không?
4. Service được expose ra Internet, chỉ trên private subnet hay hoàn toàn không nhận đầu vào không tin cậy?
5. Cần authentication/role đặc biệt trước khi tới đường khai thác không?
6. Các defenses có hiệu lực và được thử nghiệm không? Ví dụ WAF/validation, seccomp, read-only filesystem, dropped capabilities.
7. Kẻ tấn công có thể leo thang từ container tới host, DB, cloud identity hoặc secret không?

**Không có host port được publish không đồng nghĩa package không thể bị khai thác.** Một backend chỉ dùng nội bộ vẫn nhận dữ liệu từ HTTP API khác, queue messages, uploaded files, artifact registry hoặc dữ liệu do người dùng kiểm soát.

### 4.5. Đặt rủi ro vào tác động nghiệp vụ

| Ngữ cảnh deployment | Tín hiệu cần ưu tiên |
| --- | --- |
| Public API nhận input không tin cậy | Lỗi pre-auth RCE, deserialization, parser, auth bypass; KEV |
| Internal worker xử lý file upload | Vulnerability trong decoder/parser file, dù worker không publish host port |
| Sidecar có network/host permissions rộng | Tác động lateral movement và quyền runtime |
| Service có database credentials nhạy cảm | Khả năng đọc secret, truy cập dữ liệu, persistence |
| Image build tool chạy trong CI | Build-time exploit, CI token và artifact tampering |
| Image chỉ chứa binary không dùng gói bị cảnh báo | Điều tra component/reachability; có thể ghi VEX nếu đủ bằng chứng |
| EOL distro không còn advisories cập nhật | Lỗ hổng có thể bị **bỏ sót**, cần kế hoạch nâng distro |

**Câu hỏi quan trọng:** “Nếu lỗ hổng này bị kích hoạt trên instance cụ thể này, kết quả tồi tệ nhất và đường lây lan là gì?” Một lỗi medium trong service chạy đặc quyền với secret production có thể đáng ưu tiên hơn một lỗi high trong thành phần không có đường kích hoạt đã được xác minh.

### 4.6. Ma trận triage không chỉ dựa trên một số

| Yếu tố | Ví dụ tín hiệu tăng ưu tiên | Ví dụ tín hiệu giảm ưu tiên sau xác minh |
| --- | --- | --- |
| Exploitation | KEV, bằng chứng exploit đáng tin cậy, khai thác đang diễn ra | Chưa có bằng chứng không có nghĩa an toàn |
| Exposure | Input từ Internet, file không tin cậy, queue user-controlled | Code path không thể nhận input attacker theo thiết kế đã kiểm thử |
| Reachability | Vulnerable function được gọi, parser lộ tới input | Thư viện trong image nhưng vulnerable code không nằm trong đường thực thi được chứng minh |
| Privilege | Root, `--privileged`, host mount/host network, cloud credential | Non-root, cap drop, seccomp và quyền tối thiểu có kiểm chứng |
| Impact | Khách hàng/PII, thanh toán, production secrets | Chỉ dữ liệu lab/test không nhạy cảm |
| Fix feasibility | Bản vá chính thức, upgrade dễ, base refresh | Chưa có fix; cần mitigation + tracking |
| Confidence | Direct package match, vendor advisory hợp distro | Heuristic/CPE mismatch cần xác minh |
| Exposure duration | Internet-facing lâu dài, version bị pin lâu | Tác vụ ngắn nhưng vẫn cần xem input/credential trong thời gian chạy |

Không tạo một điểm tổng hợp “risk = CVSS × EPSS” rồi dùng cứng cho mọi môi trường nếu không có mô hình và validation. Hai tín hiệu đo **khía cạnh khác nhau**; cần ghi rõ tiêu chí và lập luận.

## 5. Công cụ quét: Docker Scout, Trivy và Grype

Bạn chỉ cần chọn một công cụ phù hợp để bắt đầu; với image quan trọng, có thể dùng thêm công cụ thứ hai hoặc SBOM độc lập để so sánh coverage. **Không mặc định cả ba đã được cài** trong Docker CLI. Phiên bản, quyền registry, internet để cập nhật vulnerability DB và chính sách tổ chức có thể ảnh hưởng khả năng chạy.

| Công cụ | Cách dùng điển hình | Ưu điểm/ngữ cảnh |
| --- | --- | --- |
| **Docker Scout** | `docker scout cves IMAGE` | Tích hợp hệ sinh thái Docker, SBOM, CVE, base recommendations, EPSS/KEV/VEX theo chức năng |
| **Trivy** | `trivy image IMAGE` | Quét image, OS/language dependencies, xuất JSON/SARIF/SBOM; CI policies |
| **Grype** | `grype IMAGE` | Package vulnerability matching, đối chiếu scanner/SBOM, JSON/SARIF và gates |

### 5.1. Docker Scout: xem nhanh, chi tiết, base image

Với image public **minh họa phiên bản**, hoặc image local đã được build:

~~~bash
docker scout version
docker scout quickview alpine:3.21
docker scout cves alpine:3.21
docker scout cves --details alpine:3.21
docker scout recommendations alpine:3.21
~~~

Số findings có thể là **0, vài lỗi hoặc thay đổi theo thời điểm**. Không đưa vào tài liệu một con số cố định hay khẳng định Alpine `3.21` chắc chắn có CVE cụ thể. Nếu command Scout thiếu, kiểm tra plugin/quyền/kết nối; không lẫn lỗi cài tool với kết luận “image không có lỗ hổng”.

Docker Scout cho phép phân biệt nguồn local và registry bằng prefix:

~~~bash
docker scout cves local://image-scan-lab:1
docker scout cves registry://docker.io/library/alpine:3.21
~~~

`local://` chỉ dùng image ở local image store; `registry://` chủ động truy cập registry. Với tag mutable, hai nguồn có thể chứa **bytes khác nhau**, nên hãy ghi rõ nguồn và digest.

Lọc để **điều tra**, không dùng để che toàn bộ findings:

~~~bash
docker scout cves --only-severity critical,high alpine:3.21
docker scout cves --only-fixed alpine:3.21
docker scout cves --only-cisa-kev alpine:3.21
docker scout cves --epss alpine:3.21
~~~

- `--only-fixed` chỉ hiện findings có fix được scanner biết; **không** có nghĩa các CVE không fix được đã hết rủi ro.
- `--only-cisa-kev` ưu tiên vulnerability thuộc KEV, **không** có nghĩa những CVE khác được phép bỏ qua.
- `--epss` thêm một tín hiệu dự báo, **không** thay thế deployment impact.
- `--only-severity` lọc presentation theo nguồn severity của công cụ, không đảm bảo đây là toàn bộ rủi ro cấp bách.

Xuất báo cáo có cấu trúc cho CI khi cần:

~~~bash
docker scout cves --format sarif --output scout-report.sarif alpine:3.21
~~~

Tập tin báo cáo có thể chứa package paths, tên image/private repository và metadata nhạy cảm về kiến trúc. Lưu trong artifact store được kiểm soát, không tự đăng lên public; ví dụ trên chỉ ghi file **khi bạn thực sự chạy lab**, không tạo ra file trong repository module này.

### 5.2. Trivy: quét vulnerability với phạm vi rõ

Nếu đã cài Trivy theo nguồn chính thức:

~~~bash
trivy --version
trivy image --scanners vuln alpine:3.21
trivy image --scanners vuln --severity HIGH,CRITICAL alpine:3.21
trivy image --scanners vuln --format json --output trivy-report.json alpine:3.21
~~~

Trivy hỗ trợ nhiều scanner types (vulnerability, secret, misconfiguration, license tùy phiên bản/config). Dùng `--scanners vuln` trong bài này để bảo đảm đang **chủ ý quét vulnerability**, không nhầm một secret finding với CVE.

Ví dụ CI gate:

~~~bash
trivy image --scanners vuln --severity HIGH,CRITICAL --exit-code 1 alpine:3.21
~~~

Khi có finding thuộc phạm vi filter, lệnh có thể trả exit code `1` theo tùy chọn, khiến CI fail. Không mặc định **exit code khác 0 luôn là finding**: DB download failure, network/auth/parse error cũng có thể làm lệnh thất bại. Cần phân biệt và bảo đảm kết quả scan **thực sự được tạo**.

Đừng dùng `--ignore-unfixed` như một nút “đảm bảo pass”. Nó chỉ lọc những vulnerability scanner đánh giá chưa có fix. Trường hợp KEV hoặc public-facing RCE chưa có bản vá càng cần mitigation và theo dõi.

### 5.3. Grype: công cụ đối chiếu độc lập

Ví dụ khi Grype đã có:

~~~bash
grype version
grype alpine:3.21
grype alpine:3.21 -o json
grype alpine:3.21 --fail-on high
~~~

`--fail-on high` yêu cầu lỗi policy khi có vulnerability severity từ high trở lên (theo semantics CLI/DB hiện hành), không xác thực được service có đường khai thác. Grype có thể phân tích image/SBOM và hỗ trợ cấu hình filters/VEX tùy phiên bản.

Nếu hai công cụ báo khác nhau:

1. Cố định image digest/platform.
2. Xem scanner version, vulnerability DB cập nhật lúc nào.
3. So sánh package inventory/PURL, distro namespace, OS/language ecosystem.
4. Xem advisory source và match confidence, vendor backport.
5. Đọc advisory gốc, không bỏ qua một finding chỉ vì scanner kia không thấy.

**Kết luận đúng là “cần đối chiếu dữ liệu”**, không tự chọn kết quả có ít CVE nhất làm sự thật.

### 5.4. Quét image và quét host/container runtime khác nhau

Một lệnh `trivy image` hoặc `docker scout cves` trên image **không tự kiểm tra** mọi thuộc tính của container đang chạy:

- Docker Compose có publish port nhạy cảm ra `0.0.0.0` hay không.
- Container có chạy `--privileged`, gắn Docker socket hoặc mount host filesystem không.
- Image đã được deploy có đúng digest bạn đang quét không.
- Dữ liệu runtime, secrets, plugin tải động hay các packages phát sinh khi start.
- Host kernel có vulnerability riêng hay network policy có cho lateral movement không.

Để triage đúng, cần **kết hợp scan report với deployment inventory, Compose/Engine configuration và observability**. Đây là trọng tâm của “diễn giải trong ngữ cảnh sử dụng”.

## 6. Lab A — Build image, lập inventory và quét lỗ hổng

Lab này cố tình **không cài một phiên bản thư viện có CVE**. Kết quả scan có thể ít, nhiều hoặc bằng 0 tùy thời điểm: điều ta cần học là **quy trình**, không phải làm ra một số lượng lỗ hổng giả định. Tất cả các giá trị URL, port và dữ liệu bên dưới chỉ phục vụ môi trường học tập.

**Điều kiện:** Docker Engine/BuildKit hoạt động; một trong các công cụ Docker Scout, Trivy hoặc Grype đã được cài theo hướng dẫn chính thức. Muốn chạy cả ba thì phải cài cả ba. Không yêu cầu tài khoản/credential mới nếu chỉ quét image public/local trong môi trường được hỗ trợ, nhưng từng công cụ có thể cần kết nối network hoặc registry authentication để cập nhật DB/lấy artifact.

### 6.1. Tạo thư mục và file tự chứa

~~~text
image-scan-lab/
├── Dockerfile
├── app.py
└── .dockerignore
~~~

Nội dung `app.py`:

~~~python
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status, body = 200, b"ok\n"
        else:
            status, body = 404, b"not found\n"
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 8080), Handler)
    print("server listening on 0.0.0.0:8080", flush=True)
    server.serve_forever()
~~~

Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
~~~

Tệp `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
__pycache__/
*.pyc
*.log
reports/
~~~

Đây là API demo dùng **Python standard library**, không có `pip install` hay token. `USER 10001:10001` minh họa không chạy root; vẫn cần đánh giá phần còn lại của runtime configuration. `EXPOSE 8080` chỉ là metadata, không tự publish host port. Tag `python:3.13-slim` là **tag phiên bản minh họa**, không được hiểu là lựa chọn mới nhất/an toàn nhất ở mọi thời điểm.

### 6.2. Build image và ghi nhận bằng chứng

Trong thư mục `image-scan-lab`:

~~~bash
docker build --pull -t image-scan-lab:1 .
docker image inspect --format '{{.Id}}' image-scan-lab:1
docker image inspect --format '{{.Os}}/{{.Architecture}}' image-scan-lab:1
docker image inspect --format '{{json .RepoDigests}}' image-scan-lab:1
docker image inspect --format '{{.Config.User}}' image-scan-lab:1
~~~

Lưu những thông tin không nhạy cảm: tên tag, **image ID**, OS/architecture, base reference, build date, Docker version và platform. `RepoDigests` có thể rỗng cho image chỉ build local. Nếu cần artifact bất biến ở registry, cần quy trình push/ký/provenance riêng; **không** tự suy manifest digest từ image ID.

`--pull` yêu cầu Docker kiểm tra base mới khi build; nó **không có nghĩa** các dependencies bên trong base image hoặc app chắc chắn được nâng lên phiên bản an toàn.

### 6.3. Chạy service và ghi nhận cấu hình runtime

Trước khi dùng host port `18088`, đảm bảo nó còn trống và chỉ thực hiện trên host lab:

~~~bash
docker run -d --name image-scan-lab \
  -p 127.0.0.1:18088:8080 \
  --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  image-scan-lab:1
~~~

**Đây là mẫu cho Linux containers**; một số security options có khác biệt theo Docker Desktop/backend/OS. Python `HTTPServer` và app ở ví dụ này không cần ghi file ứng dụng; nếu bạn bổ sung thư viện thực tế yêu cầu filesystem tạm, `--read-only` có thể cần tmpfs riêng có quyền phù hợp.

Kiểm tra:

~~~bash
docker ps --filter name=image-scan-lab
docker inspect --format '{{.Image}} {{.Config.User}}' image-scan-lab
docker inspect --format '{{json .HostConfig.PortBindings}}' image-scan-lab
curl --connect-timeout 2 --max-time 8 http://127.0.0.1:18088/healthz
~~~

Kỳ vọng `/healthz` trả `ok` khi container chạy đúng; không tuyên bố đã thực thi thành công nếu bạn chưa tự chạy lab. Nếu container chưa start, xem `docker logs image-scan-lab`; đừng vội đổi `--read-only` thành `--privileged`.

**Hai loại bằng chứng khác nhau:** scan report cho biết các component có advisory; `docker inspect`/Compose config và request test cho biết một phần **ngữ cảnh runtime**. Không dùng kết quả request `/healthz` để bác bỏ CVE.

### 6.4. Quét image local bằng công cụ hiện có

Chọn **một hoặc nhiều** cách; không cần chạy cả ba nếu chưa cài:

~~~bash
# Docker Scout, nếu plugin sẵn có:
docker scout cves local://image-scan-lab:1
docker scout sbom local://image-scan-lab:1

# Trivy, nếu binary sẵn có:
trivy image --scanners vuln image-scan-lab:1

# Grype, nếu binary sẵn có:
grype image-scan-lab:1
~~~

Hãy xác minh scanner báo **đã phân tích thành công** và có package inventory hoặc thông tin image digest tương ứng. Một lỗi `command not found`, `unauthorized`, `failed to download vulnerability DB` hoặc `no such image` là **lỗi thực thi scan**, không phải kết quả an toàn.

Nếu công cụ không resolve được image local, dùng cú pháp source mà công cụ hỗ trợ, kiểm tra Docker context/image store hoặc chuyển sang artifact ở registry có kiểm soát. Không tự push private image lên public registry chỉ để làm lab scan.

### 6.5. Lưu báo cáo phục vụ so sánh

Ví dụ nếu dùng Trivy:

~~~bash
trivy image --scanners vuln --format json --output trivy-before.json image-scan-lab:1
~~~

Nếu dùng Docker Scout:

~~~bash
docker scout cves --format sarif --output scout-before.sarif local://image-scan-lab:1
~~~

Các báo cáo được tạo **trong thư mục làm việc của người thực hành**, không phải trong module bài học; tài liệu này chỉ mô tả lệnh. Báo cáo có thể cho biết đường dẫn package, metadata nội bộ và vulnerability exposure — cần bảo vệ như artifact bảo mật.

Ghi vào ghi chú triage:

~~~text
Image reference : image-scan-lab:1
Image ID        : sha256:<đọc từ docker image inspect>
Platform        : <OS/architecture thực>
Scanner/version : <lệnh và version thực>
Vuln DB date    : <thời điểm từ log hoặc metadata tool>
Report path     : trivy-before.json / scout-before.sarif
Deployment      : loopback-only lab, non-root, no-new-privileges
Observed result : <số findings thật, không điền trước>
~~~

### 6.6. Đánh giá chứ không chỉ đếm

Với từng finding (nếu có), hãy ghi:

1. Package name/version/ecosystem và **advisory gốc**.
2. Có trong **final runtime filesystem** không?
3. Fix có sẵn trong **đúng repo/distro** không?
4. Có liên quan đến ứng dụng HTTP demo/đường request `/healthz` không?
5. Có chỉ là package không được load tại runtime? **Đã có bằng chứng chưa?**
6. Dữ liệu từ đâu vào ứng dụng? Container publish host loopback hay Internet?
7. Nếu chuyển cùng image sang production public API, quyết định ưu tiên có đổi không?

**Nếu báo cáo không có finding:** hãy giải thích khả năng có phần mềm ngoài coverage, CVE mới chưa công bố và cấu hình runtime chưa được phân tích bởi image scanner. Không tự bịa CVE hoặc cài thêm một package lỗi cũ chỉ để làm số lượng findings khác 0.

### 6.7. Dọn container lab an toàn

~~~bash
docker stop image-scan-lab
docker rm image-scan-lab
~~~

Lệnh trên chỉ dọn **đúng container**. Không xóa registry images, credentials hoặc Docker cache của các project khác. Nếu không còn cần image local, có thể chọn xóa đúng tag `image-scan-lab:1` sau khi xác nhận không có container khác đang dùng:

~~~bash
docker image rm image-scan-lab:1
~~~

Không dùng `docker system prune -a --volumes` để dọn một lab.

## 7. Lab B — Triage một báo cáo giả lập theo ngữ cảnh

Để thực hành mà không phụ thuộc số CVE thay đổi theo ngày, xét bảng **hoàn toàn giả định** dưới đây. Các định danh `LAB-A` đến `LAB-F` **không phải** CVE thực, package name là hư cấu và điểm số chỉ phục vụ so sánh lập luận.

| ID | Finding giả lập | Deployment | Thông tin bổ sung |
| --- | --- | --- | --- |
| **LAB-A** | Parser HTTP, CRITICAL, có fix | API nhận input Internet | Vulnerable function trên request path, giả định có bằng chứng exploit/KEV |
| **LAB-B** | Compiler package, HIGH | Chỉ có ở BuildKit builder stage | Không có package/binary bị ảnh hưởng trong final image; cần xem rủi ro CI |
| **LAB-C** | Parser file ảnh, MEDIUM | Worker không publish host port | Đọc file upload do khách hàng gửi, có credential truy cập object storage |
| **LAB-D** | Optional library, HIGH | Backend private network | Chưa tìm thấy đường thực thi; chưa có bằng chứng để tuyên bố not affected |
| **LAB-E** | OS library, HIGH, chưa có fix | Public API production | Distro vendor chưa phát hành bản vá; có thể giảm exposure |
| **LAB-F** | Package có backport fix, scanner vẫn báo HIGH | Internal service | Vendor advisory xác nhận distro revision hiện tại đã vá |

### 7.1. Đưa ra ưu tiên có giải thích

Một trình tự triage hợp lý:

- **LAB-A:** ưu tiên khẩn cấp. Có input không tin cậy, code path có thể bị kích hoạt, severity cao và giả định đã có bằng chứng khai thác. Cần xác minh service đang chạy đúng vulnerable version, theo dõi compromise indicators, áp bản vá/redeploy và thực hiện incident response khi có dấu hiệu xâm nhập.
- **LAB-C:** không tự hạ thành “thấp vì internal”. User upload có thể đi qua API vào worker; parser là đường tiếp xúc với dữ liệu không tin cậy. Cần xem impact đối với object storage credentials và lỗi xử lý file.
- **LAB-E:** chưa có fix **không** cho phép ignore. Theo dõi vendor và áp mitigation: vô hiệu chức năng dễ bị tấn công nếu có, giới hạn input/network, tách quyền, kiểm tra upstream workarounds, đặt owner và lịch rà soát.
- **LAB-D:** tiếp tục xác minh package có thật trong runtime, hàm có được gọi hay không, có input attacker-controlled nào tới đó. Chưa đủ bằng chứng để tạo VEX `not_affected`.
- **LAB-F:** nếu đã xác minh đúng distro/revision/vendor advisory backport, scanner match có thể sai hoặc thiếu dữ liệu. Có thể báo false positive với bằng chứng và tái scan khi DB cập nhật.
- **LAB-B:** tách khỏi **runtime image risk**, nhưng vẫn cần đánh giá toolchain/CI trust, vì builder chạy code và có thể tác động binary/credentials.

Không có một thứ tự số học bất biến cho mọi tổ chức. Ví dụ nếu `LAB-D` bất ngờ được phát hiện chạy trong privileged container có internet-exposed API, mức ưu tiên phải được cập nhật. Nếu worker `LAB-C` chỉ đọc file đã được server trung gian chuẩn hóa và có sandbox được kiểm thử, khả năng khai thác có thể giảm — nhưng phải có **bằng chứng**, không phải đoán.

### 7.2. Mẫu phiếu triage một finding

~~~yaml
finding_id: LAB-C                    # Ví dụ giả định, không phải CVE
image_digest: "sha256:<manifest-digest>"
platform: linux/amd64
package: image-parser-demo
installed_version: "2.4.0"
advisory_source: "vendor-advisory"
severity_source: "vendor"
scanner_status: "affected"
exposure: "worker xử lý file người dùng upload"
reachable_code_path: "đang xác minh"
privileges: "non-root; quyền đọc object storage"
evidence:
  - "SBOM: package nằm trong final image"
  - "Code: handler gọi parser với file tải từ upload store"
decision: "ưu tiên sửa/giảm thiểu theo policy"
owner: "application-security + service-owner"
next_review: "theo thời hạn triage"
~~~

Đây là **mẫu ghi nhận**, không phải file Compose và không tạo được image. Trong thực tế, ID lỗ hổng, vendor advisory URL, digest, commit/build, deployment, tài sản và issue tracker phải được liên kết **cụ thể**. Không đưa customer data/secret vào phiếu.

### 7.3. Hỏi đúng câu hỏi thay vì cố chọn “0 CVE”

1. Scanner báo package tồn tại — **độ tin cậy nhận diện** ra sao?
2. Package dễ bị tổn thương ở phiên bản **của vendor đang phân phối** hay chỉ ở upstream?
3. Code path có được dùng **khi container phục vụ request/job**?
4. Đối tượng tấn công có khả năng đưa input tới code path không?
5. Container có mount Docker socket, chạy root/privileged, có secret hoặc data quyền cao không?
6. Đã có exploit thực tế, có trong KEV, EPSS biến động ra sao?
7. Có bản vá an toàn không; nếu chưa có, mitigation nào thực thi được và đo ra sao?
8. Ai là chủ sở hữu remediation; khi nào kiểm tra lại; bằng chứng đóng finding là gì?

Một finding được đóng hợp lệ có thể vì **đã vá**, **đã loại package**, **đã xác minh not affected với bằng chứng**, hoặc **đã chấp nhận rủi ro đúng thẩm quyền có thời hạn**. Không đồng nhất “scanner không hiển thị nữa” với “rủi ro đã hết”.

## 8. Lý do xuất hiện false positive, false negative và mức độ không chắc chắn

Vulnerability scan là phép đối chiếu dữ liệu phần mềm với advisory, không phải oracle. Kết quả phải có phần **đánh giá chất lượng bằng chứng**.

### 8.1. Distro vendor backport: phiên bản “cũ” vẫn có thể được vá

Ví dụ minh họa:

~~~text
Upstream vulnerable: libfoo < 5.8
Debian package:      libfoo 5.4-1+debXsecurityY
Vendor advisory:     fixed in distro revision +debXsecurityY
Scanner:             naive upstream version check -> HIGH
~~~

Các tên/phiên bản ở trên là **hư cấu**. Distro vendor có thể áp dụng **security backport** mà không nâng số major/minor upstream, để giữ tương thích ABI/API. Một scanner sử dụng quy tắc so phiên bản upstream hoặc sai namespace có thể báo sai.

Cách xác minh:

1. Xác định distro và release thực từ image (không chỉ dựa vào tên tag).
2. Xác định tên/epoch/revision của **gói vendor thực tế**.
3. Đọc **vendor security advisory** và changelog có ghi fix CVE.
4. Đối chiếu installed package với fixed distro revision.
5. Nếu xác nhận đã vá, ghi evidence, cập nhật scanner/advisory feed hoặc ngoại lệ có thời hạn theo policy.

**Không** chỉ lấy `apt list --upgradable` hoặc `apk upgrade` không báo gì làm bằng chứng package an toàn; repository có thể EOL, hết metadata hoặc mirror không cập nhật.

### 8.2. CPE/PURL và nhận diện nhầm package

Các advisory DB có thể định danh thành phần qua CPE, PURL hoặc namespace package manager. Một tên như `openssl`, `libxml2` hay `netty` xuất hiện ở nhiều ecosystem/build có thể bị match sai nếu scanner không biết provenance/version chính xác.

Với một finding không rõ:

- Có package metadata từ package manager hay chỉ heuristic theo tên tệp?
- Scanner dùng đúng **ecosystem** và package vendor chưa?
- Có bản build tùy biến/vendor fork với patch riêng không?
- Một JAR chứa các dependency khác hoặc đã shade/relocate có bị nhận diện đúng không?
- Binary native/static có được liên kết với advisory cần thiết không?

Trong trường hợp nghi ngờ false positive, **không xóa record một cách mù quáng**: tạo issue để xác minh với maintainer/vendor, lưu package hash, file path và link advisory.

### 8.3. False negative: không tìm thấy không có nghĩa không tồn tại

Những thành phần có thể bị scanner bỏ sót:

- Binary được build thủ công, copy vào image mà thiếu package metadata.
- Library được vendor hoặc shade vào một JAR/ứng dụng lớn.
- Static binaries có linked libraries khó xác định.
- Dependency được **download lúc container start**, không có trong image scan tại build time.
- Package từ ecosystem hoặc format scanner chưa hỗ trợ.
- Vulnerability **chưa được công bố** hoặc advisory DB chưa cập nhật.
- Base distro đã EOL, nguồn dữ liệu vulnerability không còn đầy đủ.
- Platform khác với platform scanner đã phân tích.

Vì vậy cần kiểm tra **SBOM completeness**, lockfiles, build provenance, dependencies ở runtime và đôi khi kết hợp nhiều công cụ/kiểm thử chuyên sâu.

### 8.4. Một vulnerability trong nhiều packages

Một CVE có thể liên quan nhiều packages hoặc nhiều phiên bản của cùng thư viện trong image. Ngược lại, một package có thể liên quan nhiều advisories/CVE IDs.

Không chỉ đếm **số dòng scanner report** để kết luận số lỗ hổng độc lập hoặc tiến độ remediation. Khi so sánh, dùng khóa phù hợp như:

~~~text
image_digest + platform + package_identity + installed_version + vulnerability_id
~~~

Với một image có nhiều platforms, cùng một CVE có thể xuất hiện ở nhiều platform-specific manifests nhưng **không** là nhiều CVE khác nhau trong nghĩa advisory. Trong quản trị rủi ro, vẫn cần biết **bao nhiêu deployed assets** chịu ảnh hưởng.

### 8.5. Lỗ hổng ở package bị xóa khỏi layer cuối

Docker image có layers bất biến. Một package được cài ở layer trước rồi xóa ở layer sau có thể không xuất hiện trong **final root filesystem**, nhưng bytes vẫn có thể nằm trong lịch sử layers và image size.

Ý nghĩa triage phụ thuộc scanner scope:

- Một package không tồn tại ở final filesystem thường không được process load theo path đó tại runtime.
- Nhưng dữ liệu trong layer cũ có thể vẫn bị trích xuất bởi người đọc image; đây đặc biệt nguy hiểm với **credentials/secrets** và các artifacts nhạy cảm.
- Một số scanner hỗ trợ tìm ở all layers; đừng gộp kết quả all-layers với runtime-only một cách vô điều kiện.

Cách giảm rủi ro: thiết kế **multi-stage build**, cài và dọn trong cùng `RUN` khi phù hợp, không copy công cụ/build cache/secret vào final stage, và kiểm tra final image thật.

### 8.6. Distro end-of-life làm kết quả “ít CVE” đáng nghi

Khi distro không còn nhận security advisories, báo cáo có thể **ít findings hơn** vì nguồn dữ liệu thiếu hoặc policy scanner khác nhau, chứ không phải an toàn hơn. Base image cũ/EOL là một **rủi ro vòng đời**, cần kế hoạch nâng distro supported, kiểm thử tương thích và kiểm soát deadline.

**Không chọn base image EOL chỉ vì scanner báo số CVE thấp.**

## 9. Quy trình khắc phục: sửa đúng nguồn, rebuild và xác minh

Không sửa bằng cách vào một container đang chạy rồi `apt upgrade` thủ công và tưởng toàn bộ fleet được vá. Container bị recreate sẽ quay về image cũ nếu Dockerfile/registry artifact chưa thay đổi.

### 9.1. Tách lỗi từ base image và ứng dụng

| Finding ở đâu? | Hướng sửa thường hợp lý |
| --- | --- |
| OS package do base image mang vào | Chọn base image đã refresh, dùng distro/security update đúng, rebuild |
| Library do `pip/npm/Maven/Gradle` cài | Cập nhật dependency/lockfile, rebuild, test |
| Transitive dependency | Nâng direct dependency/BOM hoặc constraint/resolution phù hợp |
| Package dev/toolchain lọt vào final image | Chuyển sang multi-stage, chỉ copy runtime artifacts |
| Runtime binary tự biên dịch | Cập nhật toolchain/modules, rebuild binary và final image |
| Package không thực sự cần | Gỡ khỏi runtime, giảm attack surface |
| Không có fix | Mitigation, hardening, giảm exposure, monitoring, xem vendor timeline |
| Match sai / vendor backport đã vá | Bổ sung evidence, VEX/exception phù hợp rồi rà soát |

### 9.2. Refresh base image và tránh tag cũ bị cache

Ví dụ sau khi đã chọn bản base mới phù hợp:

~~~bash
docker build --pull --no-cache -t image-scan-lab:after .
docker scout cves local://image-scan-lab:after
~~~

Trong CI, `--pull` giúp kiểm tra base reference hiện hành; `--no-cache` yêu cầu build lại các steps nhưng có thể tốn thời gian/tài nguyên. **Không phải mọi lần remediation đều phải tắt cache**: với pin digest và cache management chuẩn, có thể vẫn build reproducible; hãy chọn chính sách build theo nhu cầu audit.

Nếu tag base **không đổi** và upstream chưa vá, rebuild có thể tạo cùng vulnerability. Nếu thay base release/minor/major, cần kiểm tra compatibility, package manager, libc, CA certificates, timezone, permissions và architectures.

**Không dùng `docker image prune` để làm CVE biến mất khỏi report**: xóa local image chỉ xóa bản sao cục bộ, không khắc phục artifact ở registry/production.

### 9.3. Nâng dependency ứng dụng

Một kế hoạch cập nhật package:

1. Xác định package direct hay transitive, source manager và lockfile liên quan.
2. Xem fixed version/changelog/advisory và compatibility.
3. Nâng dependency trong **source/manifest**, không chỉ chạy upgrade trong container runtime.
4. Cập nhật lockfile có thể tái tạo build, chạy unit/integration/regression tests.
5. Rebuild image, xuất SBOM mới và re-scan **final artifact**.
6. Triển khai theo digest/version đã được kiểm tra, quan sát logs/health/metrics.

Khi sửa một transitive dependency bằng override/constraint, đừng ép version mà không thử tương thích ABI/API. Có thể cần cập nhật thư viện gọi nó hoặc framework.

### 9.4. Multi-stage giảm packages trong final image

~~~dockerfile
# Ví dụ mô hình, giả định project Go có mã nguồn và go.mod/go.sum phù hợp.
FROM golang:1.25 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /out/service .

FROM scratch
COPY --from=build /out/service /service
USER 10001:10001
ENTRYPOINT ["/service"]
~~~

Đây là **ví dụ cần project Go tương ứng**, không phải Dockerfile chạy độc lập. Giảm số OS packages ở final stage có thể giảm bề mặt tấn công và một phần findings; nhưng scanner vẫn cần phân tích **Go modules được nhúng** trong binary nếu hỗ trợ. Một final image `scratch` cũng không tự an toàn nếu ứng dụng chứa vulnerable code.

Các nhu cầu thực như CA trust, timezone, non-root UID, DNS/TLS, shared libraries phải được thiết kế đủ; không chuyển sang `scratch` chỉ để đạt “0 CVE” trên báo cáo.

### 9.5. Khi chưa có fix

Mỗi finding không có bản vá nên có:

- Link advisory/vendor và ngày kiểm tra.
- Service/image/platform nào đang affected.
- Đường exposure/input có thể kích hoạt.
- Mitigation đã triển khai (giới hạn request, chặn feature, quyền tối thiểu, isolation, WAF nếu phù hợp).
- Owner, mốc review, điều kiện tái mở và SLA ứng phó.
- Plan cập nhật khi vendor phát hành fix hoặc khi KEV/EPSS thay đổi.

**Đừng “fix bằng cách ignore”** nếu không có phân tích. Và đừng tin một firewall rule/WAF tự phủ kín mọi kiểu exploit; phải đánh giá hiệu quả, thử đường bypass phù hợp và theo dõi.

### 9.6. Re-scan cần đúng artifact đã deploy

Một pipeline tốt lưu:

~~~text
Source commit -> Build metadata -> Image digest/platform
                                      |
                                      +-> SBOM + scan report
                                      |
                                      +-> CI gates/test results
                                      |
                                      '--> Registry digest -> Deployment
                                                                  |
                                                       Registry/runtime reconcile
                                                                  |
                                                          Continuous re-scan
~~~

Không đủ khi developer scan `myapp:latest` trên laptop, còn production triển khai digest khác. Khi deploy qua Compose, xác nhận `image:`/digest mà Engine thực sự chạy; khi dùng multi-platform phải ghi platform resolution.

### 9.7. Một lỗi CVE mới có thể xuất hiện mà code không đổi

Ngay cả khi commit và image digest không đổi, ngày mai một advisory mới có thể được phát hành cho package trong image. Vì vậy quét **chỉ lúc build** không đủ; cần quét định kỳ images đang deploy và xử lý phát hiện mới theo mức độ rủi ro.

**Phân biệt hai sự kiện:**

- Finding mới vì **advisory DB có thêm dữ liệu** trên image cũ.
- Finding mới vì **image khác** (package/version/platform/build) được deploy.

Hai sự kiện cần ghi nhận khác nhau, tránh quy lỗi cho một deployment khi chỉ có nguồn cảnh báo được cập nhật.

## 10. VEX, exceptions và chấp nhận rủi ro có kiểm soát

**Vulnerability Exploitability eXchange (VEX)** là cơ chế ghi tuyên bố có cấu trúc về tình trạng một vulnerability đối với **một product/artifact**. Nó giúp truyền tải đánh giá `affected`, `not_affected`, `fixed` hoặc `under_investigation` với bằng chứng/lý do.

VEX **không phải** công cụ làm CVE biến mất thật khỏi package và không thay thế patch. Trên một số tools/policies, VEX `not_affected` có thể làm finding bị suppress khi được tin cậy; đó là **thay đổi cách trình bày/quyết định**, không thay đổi bytes của image.

### 10.1. Khi nào có thể đánh dấu not affected?

Ví dụ có thể có cơ sở sau khi kiểm tra:

- Vulnerable component **không có** trong final artifact tương ứng.
- Vulnerable code **không có** trong version/vendor package đang sử dụng.
- Vulnerable function không nằm trên bất kỳ đường thực thi khả thi nào theo bằng chứng phân tích/kiểm thử.
- Tác nhân tấn công **không thể kiểm soát input** tới vulnerable function theo điều kiện khai thác, với controls đã được kiểm chứng.
- Đã có inline mitigation thực sự ngăn được exploit theo điều kiện và phạm vi tuyên bố.

Các cách biện minh/justification phải tuân theo schema của chuẩn VEX cụ thể. **Một nhà phát triển nói “chắc không dùng thư viện này” là chưa đủ** để kết luận `not_affected`.

### 10.2. VEX cần gắn với artifact và phạm vi cụ thể

Mẫu thông tin cần có:

~~~text
Product: image digest + platform
Vulnerability ID: CVE thực tế
Status: affected | not_affected | fixed | under_investigation
Justification: lý do theo schema/chính sách
Evidence: SBOM/package version + code path + deployment controls
Author/reviewer: người chịu trách nhiệm
Issued/updated: timestamp
Review trigger: image change, advisory change, code/config change
~~~

Không áp dụng VEX của `linux/amd64` cho `linux/arm64` hoặc cho digest khác mà chưa đánh giá phạm vi. Nếu threat model/Compose runtime thay đổi, kết luận reachability có thể không còn đúng.

### 10.3. VEX khác waiver và risk acceptance

| Hành động | Tuyên bố thực chất | Yêu cầu |
| --- | --- | --- |
| **Fix** | Artifact mới không còn bị ảnh hưởng theo advisory | Upgrade/rebuild/test/re-scan |
| **VEX not_affected** | Lỗ hổng không ảnh hưởng **artifact/phạm vi cụ thể** | Bằng chứng kỹ thuật và phạm vi |
| **VEX under_investigation** | Chưa xác định ảnh hưởng | Owner và mốc đánh giá lại |
| **Mitigation** | Giảm khả năng khai thác/tác động dù CVE còn đó | Kiểm chứng control và theo dõi |
| **Risk acceptance/waiver** | Tổ chức **chấp nhận rủi ro còn tồn tại** | Người duyệt, lý do, TTL, compensating controls |
| **Ignore filter** | Kết quả scanner bị lọc khỏi màn hình/report | Không nên coi là quyết định bảo mật nếu thiếu hồ sơ |

**Không dùng VEX `not_affected` để diễn đạt “chưa có fix”, “không có thời gian sửa” hoặc “scan quá nhiều lỗi”.** Trong các trường hợp đó dùng trạng thái điều tra, mitigation hoặc risk acceptance theo policy.

### 10.4. Docker Scout có cơ chế xét VEX khi phân tích

Khi đã có một VEX document **hợp lệ** và được phê duyệt theo quy trình, có thể tham chiếu bằng:

~~~bash
docker scout cves --vex-location ./approved-vex IMAGE_REF
~~~

Đường dẫn và `IMAGE_REF` là placeholders; không chạy khi chưa có tài liệu VEX hợp lệ. Kiểm tra kết quả **có/không áp VEX** và lưu evidence. Không tự thêm một statement `not_affected` cho tất cả CVE chỉ để pass CI.

### 10.5. Exception phải có thời hạn và người chịu trách nhiệm

Đối với finding chưa fix, một phiếu exception cần ghi:

~~~yaml
finding: "<vulnerability-id>"
image: "<immutable-digest-and-platform>"
reason: "mitigation hoặc risk acceptance đã phê duyệt"
evidence: ["link issue / vendor advisory / test"]
owner: "security-owner"
approved_by: "risk-approver"
expires_at: "<ngày hết hạn theo policy>"
reopen_when: "KEV/advisory/EPSS/exposure/deployment thay đổi"
~~~

Đây là **mẫu trường thông tin**, không phải schema VEX chuẩn hoặc file cấu hình của scanner. Trong thực tế, hệ thống ngoại lệ phải cưỡng chế review/expiry và không làm mất lịch sử vulnerability.

## 11. Tích hợp vulnerability scanning vào CI/CD mà không tạo cảm giác an toàn giả

Một chính sách tốt có ít nhất hai luồng:

1. **Build-time scan:** mỗi artifact mới được build cần inventory/SBOM, quét và áp dụng policy trước khi phát hành.
2. **Continuous re-scan:** image digest **đang deploy** được quét lại khi dữ liệu lỗ hổng, KEV/EPSS hoặc môi trường thay đổi.

### 11.1. Pipeline minh họa

~~~mermaid
flowchart TD
    A["Source + Dockerfile + lockfiles"] --> B["Build reproducible image"]
    B --> C["Xác minh image digest/platform"]
    C --> D["Generate SBOM / scan known CVEs"]
    D --> E{"Scanner chạy thành công?"}
    E -->|Không| F["Báo lỗi infrastructure / DB / auth; không tuyên bố 0 CVE"]
    E -->|Có| G["Phân loại KEV, severity, fix, exposure"]
    G --> H{"Vi phạm policy chưa được chấp nhận?"}
    H -->|Có| I["Block release, tạo ticket và remediation"]
    H -->|Không| J["Test + sign/attest + release theo digest"]
    J --> K["Deploy + smoke test + runtime controls"]
    K --> L["Continuous re-scan + review VEX/waivers"]
    L --> G
~~~

Quan trọng: **“scanner exit 0”** không đồng nghĩa image an toàn nếu CLI mặc định chỉ in findings mà vẫn trả 0. Từng scanner có policy-specific flag riêng.

### 11.2. Ví dụ gate với Trivy

~~~bash
# 1. Lấy inventory đầy đủ phục vụ điều tra; nếu command lỗi thì CI phải dừng.
trivy image --scanners vuln --format json --output scan-full.json IMAGE_REF

# 2. Áp policy mẫu: báo lỗi khi tìm HIGH/CRITICAL trong phạm vi được quét.
trivy image --scanners vuln --severity HIGH,CRITICAL --exit-code 1 IMAGE_REF
~~~

`IMAGE_REF` phải được thay bằng image/digest **đúng artifact**. Trong một shell CI, cần kiểm tra exit code của **từng lệnh**, không bỏ qua kết quả đầu tiên rồi chỉ dựa vào lệnh cuối. Một số CI wrappers/pipelines có thể nuốt lỗi khi redirect hoặc pipe output; xem semantics `pipefail`/`$LASTEXITCODE` tùy shell.

**Policy minh họa này chỉ dựa trên severity**; với production cần thêm KEV, exposure, criticality, fix availability và exception process. Nếu doanh nghiệp yêu cầu xử lý CVE đang bị khai thác dù không được phân loại HIGH, một gate chỉ lọc HIGH/CRITICAL là **thiếu**.

### 11.3. Ví dụ gate với Docker Scout

~~~bash
# Report phục vụ theo dõi đầy đủ.
docker scout cves --format sarif --output scan-scout.sarif IMAGE_REF

# Gate mẫu, chỉ xét HIGH/CRITICAL theo khả năng lọc của CLI.
docker scout cves --only-severity high,critical --exit-code IMAGE_REF
~~~

Theo tài liệu Docker Scout, `--exit-code` có thể trả **exit code 2** khi phát hiện vulnerabilities trong phạm vi được xử lý. Đừng gộp mã này với lỗi không lấy được image/DB/registry. Khi chạy trên CI, lưu log tool version và diagnostic code, không đơn giản biến mọi exit khác 0 thành “CVE đã được tìm thấy”.

### 11.4. Ví dụ gate với Grype

~~~bash
grype IMAGE_REF -o json
grype IMAGE_REF --fail-on high
~~~

Khi findings có severity từ HIGH trở lên theo ngữ nghĩa của Grype, `--fail-on high` sẽ trả mã lỗi policy; các lỗi không thể tải image/DB cũng phải được phân loại riêng. Không nên chạy cùng một pipeline ba công cụ mà không có owner/quy tắc deduplication: số lượng false positives và sự khác biệt source sẽ gây nhiễu.

### 11.5. Quy tắc fail-open và fail-closed phải minh bạch

| Tình huống | Hành vi nên định nghĩa rõ |
| --- | --- |
| Có CVE bị chặn theo policy | Không phát hành; ticket remediation/exception theo thẩm quyền |
| Scanner không thể chạy do DB/network/auth | Không báo “0 CVE”; retry có giới hạn, alert; release theo chính sách fail-closed/exception |
| Database quá cũ | Đánh dấu scan không đáp ứng freshness, yêu cầu refresh/recheck |
| Không có findings | Tiếp tục kiểm thử, nhưng không coi là chứng nhận an toàn tuyệt đối |
| Có CVE không fix được | Vẫn triage; mitigation/risk acceptance với expiry |
| Có VEX not_affected hợp lệ | Áp exception theo đúng artifact/scope, giữ audit trail |
| Có KEV mới cho image đã deploy | Tái đánh giá khẩn cấp mà không đợi bản build kế tiếp |

Đối với production có yêu cầu security cao, **fail-open âm thầm khi scanner hỏng là rủi ro lớn**. Tuy nhiên chính sách có thể cho phép emergency release qua approval riêng khi business continuity quan trọng; đây phải là ngoại lệ **được ghi nhận**, không phải một `|| true` đặt vô điều kiện trong script CI.

### 11.6. Baseline và giới hạn “new vulnerabilities”

Một số tổ chức chỉ block findings **mới** so với baseline để tránh khóa toàn bộ legacy release. Cách này giúp cải tiến dần nhưng có cạm bẫy:

- Một CVE **mới được công bố** trên image cũ vẫn cần xem xét, dù code không đổi.
- Không giữ baseline vô thời hạn cho các vulnerabilities đã biết.
- Không chỉ đếm số lượng; một KEV trên service public có thể quan trọng hơn 20 LOW.
- Phải so sánh cùng platform, scanner scope và nguồn advisory.
- Baseline/waiver cần owner, deadline và chính sách không cho vượt ngưỡng rủi ro.

Nếu chỉ gate các CVE có fix, cần **luồng riêng** để xử lý KEV/unfixed và mitigation. “Không có fixed version” không phải tín hiệu an toàn.

### 11.7. Bảo vệ chính scan pipeline

Scanner có thể tải image layers, đọc SBOM, tạo artifacts và truy cập registry credentials. Vì vậy:

- Dùng read-only registry tokens khi chỉ quét; tránh scope push/delete.
- Pin scanner binary/image theo phiên bản được kiểm soát, kiểm tra nguồn phát hành.
- Không thực thi scripts bên trong image không tin cậy chỉ để scan package metadata nếu không cần thiết.
- Không upload private image hoặc SBOM tới dịch vụ ngoài ngoài policy.
- Không ghi token, image registry URL chứa credential hay environment secrets vào report.
- Lưu scan reports với retention/access control theo quy định; có thể chứa đường dẫn, package inventory và thông tin nhạy cảm.

**Không phải mọi scanner chạy giống nhau**: có công cụ phân tích image offline/layers, có dịch vụ cloud/registry integration. Hãy hiểu dữ liệu nào được gửi đi trước khi bật trong tổ chức.

## 12. Giới hạn của image scan khi kết luận rủi ro runtime

### 12.1. Image giống nhau, deployment khác nhau

Xét **cùng một digest** được dùng ở ba môi trường:

~~~text
Environment A: local development
  - bind host 127.0.0.1:18088
  - test data
  - non-root, no-new-privileges

Environment B: production API
  - Internet-facing through reverse proxy
  - handles user uploads and authentication
  - access to customer database

Environment C: batch worker
  - no published host port
  - pulls user-submitted files from object storage
  - broad storage read permission
~~~

Scanner có thể báo **cùng findings** vì bytes image không đổi, nhưng **khả năng bị khai thác và tác động** không giống nhau. Với một thư viện xử lý file, môi trường C có thể nguy hiểm dù không có ingress port. Với lỗi pre-auth HTTP parser, môi trường B thường cần triage sớm nếu code path thực sự reachable.

### 12.2. Thông tin runtime cần bổ sung

Một phiếu triage có thể cần các dữ liệu sau:

| Loại ngữ cảnh | Câu hỏi |
| --- | --- |
| Ingress | Tên route/host port/reverse proxy nào tiếp nhận traffic? |
| Authentication | Có thể tới vulnerable function trước đăng nhập không? |
| Input | Payload đi từ user upload, queue hay hệ thống tin cậy nào? |
| Network | Container ở frontend/backend network nào, có egress Internet? |
| Identity | UID/GID, Linux capabilities, user namespaces, seccomp, AppArmor/SELinux? |
| Host access | Có bind mount host directories, `/var/run/docker.sock` hoặc `--privileged`? |
| Credentials | Token/DB role/secret có những quyền gì, vòng đời ra sao? |
| Data | Chứa PII, thanh toán, báo cáo nội bộ hay dữ liệu thử nghiệm? |
| Availability | Một container crash có làm hỏng luồng nghiệp vụ hoặc gây outage toàn hệ thống? |
| Operations | Có healthchecks, rate limits, logs, incident detection và rollback? |

**Không dùng một config control để đánh dấu not affected mà không chứng minh nó chặn được exploit cụ thể.** Ví dụ chạy non-root giảm tác động của một số exploit, nhưng không tự vô hiệu mọi RCE trong ứng dụng chạy non-root.

### 12.3. Scan image không đánh giá đủ host/kernel

Containers chia sẻ kernel host trong mô hình Linux container thường gặp. Một image không chứa kernel package tương ứng với host đang chạy; vulnerability của **host kernel/runtime (runc/containerd/Docker Engine)** cần đánh giá ở **tầng host**, không thể suy từ image scan.

Tương tự, Docker Desktop chạy Linux backend/VM trong một số cấu hình; scan Alpine image không đồng nghĩa Windows/macOS host đã được cập nhật bảo mật. Quản lý lỗ hổng phải có inventory **image, runtime engine, kernel/OS, network và CI builders**.

### 12.4. “Image nhỏ” và “distroless” không loại bỏ mọi CVE

Giảm gói không cần thiết thường giúp:

- Ít components hơn cần cập nhật.
- Giảm attack surface và số package matches.
- Giảm kích thước image và thời gian phân phối.

Nhưng:

- Static binary vẫn có dependency bugs.
- Distroless runtime vẫn có thư viện cần vá.
- App logic, secrets và auth flaws không biến mất.
- Image tối giản có thể khó debug, cần observability từ ngoài.

Đừng chọn `scratch`/distroless chỉ để làm dashboard hiện 0 CVE mà quên CA trust, timezone, non-root, signal handling, readiness hoặc khả năng quét binary.

### 12.5. Scanner không chứng minh tính toàn vẹn chuỗi cung ứng

Một image không có known CVE vẫn có thể bị **malicious package update**, build script bị chèn lệnh, registry tag bị thay, credential bị rò hoặc build chưa có provenance. Cần bổ sung:

- Pin/verify dependencies và artifact digests.
- Signed images/attestations và xác minh policy khi phù hợp.
- BuildKit secret mounts, build provenance và SBOM.
- SCA/lockfile review, nguồn base image được tin cậy.
- Runtime controls, audit và kiểm tra integrity.

**“Không có CVE” không đồng nghĩa “không độc hại” và cũng không đồng nghĩa “đã được ký đúng người”.**

## 13. Runbook triage: từ scanner report đến quyết định hành động

Khi CI hoặc chương trình giám sát thông báo vulnerability mới, điều đầu tiên không phải “xóa dòng lỗi”, mà là **lấy đúng bằng chứng**.

### 13.1. Triage từng bước

~~~mermaid
flowchart TD
    A["Một finding mới"] --> B{"Scan thành công và đúng digest/platform?"}
    B -->|Không| C["Sửa scanner/registry/DB/scope rồi scan lại"]
    B -->|Có| D{"Package match đúng distro/ecosystem?"}
    D -->|Không rõ| E["Đọc vendor advisory, kiểm tra SBOM/PURL và version"]
    D -->|Có| F{"Package có trong final runtime artifact?"}
    F -->|Không| G["Phân loại build-only/all-layers; đánh giá rủi ro CI riêng"]
    F -->|Có| H{"KEV/exploit đáng tin cậy/reachable?"}
    H -->|Có| I["Ưu tiên cao, fix/mitigation và cân nhắc incident response"]
    H -->|Chưa rõ| J["Xác minh đường dữ liệu, code path, quyền và impact"]
    I --> K{"Có bản sửa thích hợp?"}
    J --> K
    K -->|Có| L["Nâng, rebuild, test, scan đúng digest rồi deploy"]
    K -->|Chưa| M["Mitigation, owner, expiry, theo dõi vendor"]
    L --> N["Đóng bằng evidence và tiếp tục monitoring"]
    M --> N
~~~

**Không** áp dụng flow như một lệnh tự động cho mọi tổ chức: một exploit đang được khai thác có thể cần **cô lập service hoặc incident response ngay**, không đợi đủ các bước kiểm kê. Nhưng về nguyên tắc, bằng chứng phải được giữ để không có trạng thái “đã sửa” mơ hồ.

### 13.2. Bộ dữ liệu tối thiểu cho một ticket

Một issue có giá trị khi ghi:

~~~text
Asset/service       : tên service/project/môi trường
Image                : registry/repo@sha256:<digest>
Platform             : linux/amd64 hoặc linux/arm64
Source commit        : commit/build pipeline ID
Scanner              : tên + version + DB timestamp
Finding              : CVE/GHSA/advisory + package/PURL/version
Severity source      : vendor/NVD và CVSS version nếu có
Exploitation signals : KEV, EPSS probability + ngày
Exposure             : public/internal/queue/upload/dependency
Reachability         : confirmed / unconfirmed / disproven + evidence
Impact               : data/secrets/availability/privilege
Fix                  : available version + đúng distro?
Decision             : patch / mitigation / investigate / VEX / waiver
Owner                : accountable service/security owner
Due / review date    : theo policy
Proof of closure     : digest mới + test/scan results + deployment evidence
~~~

**Không** đưa dữ liệu khách hàng, password, token, cấu hình private keys hoặc toàn bộ biến môi trường vào ticket. Một số đường dẫn nội bộ/URL registry có thể cần giới hạn quyền xem.

### 13.3. Chính sách ưu tiên mẫu (không phải SLA phổ quát)

| Lớp xử lý | Tiêu chí minh họa | Hành động |
| --- | --- | --- |
| **P0 / khẩn cấp** | CVE đang bị khai thác, affected và reachable trong dịch vụ trọng yếu | Xem xét cô lập, mitigation khẩn, incident triage và emergency patch |
| **P1 / cao** | Public pre-auth exploit khả thi hoặc ảnh hưởng dữ liệu/secret nghiêm trọng | Sửa trong khung ngắn theo policy, kiểm thử và rollout ưu tiên |
| **P2 / theo kế hoạch** | Finding đã xác minh affected nhưng exposure hạn chế, có bản vá | Lập lịch nâng, theo dõi và chặn regression |
| **Investigation** | Package match chưa rõ, code path chưa xác minh hoặc scanner disagreement | Thu thập evidence, owner, deadline triage |
| **Not affected có bằng chứng** | Vendor backport hoặc VEX đúng artifact với proof | Lưu/duyệt statement, tái đánh giá khi thay đổi |
| **Accepted risk có thời hạn** | Chưa fix, mitigations/đánh giá được phê duyệt | Approval, expiry, monitoring, nhắc review |

Các tên P0/P1/P2 và thời hạn xử lý **phải được tổ chức định nghĩa** theo tài sản/pháp lý/khả năng vận hành. Không tự dùng bảng minh họa làm nghĩa vụ compliance bắt buộc.

### 13.4. Khi phát hiện KEV trên production image

Nếu một advisory thuộc KEV **và** image được xác minh affected:

1. Xác định đang có bao nhiêu instances/environments chạy digest đó, có Internet ingress hay input attacker-controlled không.
2. Kiểm tra exploit conditions, logs/telemetry và indicators of compromise theo kế hoạch incident response.
3. Nếu rủi ro khẩn, cân nhắc tạm ngừng chức năng, giảm exposure, tăng giám sát hoặc cô lập workload theo thẩm quyền.
4. Nâng package/base image, rebuild, test và phát hành artifact mới theo quy trình emergency patch.
5. Xác minh containers đã được **recreated** với digest mới; `docker restart` container từ image cũ không thay package.
6. Lưu ticket/bằng chứng và theo dõi advisory/KEV updates.

**Scanner không phải công cụ forensic.** Nếu có dấu hiệu một service đã bị xâm nhập, việc đơn thuần rebuild image không chứng minh host, credentials, dữ liệu và persistence đều sạch; cần quy trình xử lý sự cố riêng.

### 13.5. Khi chưa có fix: mitigation có kiểm chứng

Một remediation tạm thời có thể bao gồm:

- Chặn một endpoint/parser cụ thể hoặc giới hạn file types/sizes nếu exploit cần input đó.
- Tăng authentication/authorization ở boundary trước vulnerable path khi phù hợp.
- Giảm Linux capabilities, dùng non-root, không mount Docker socket, thiết lập seccomp/user namespace phù hợp.
- Thu hẹp ingress/egress/network segmentation; chú ý backend vẫn có thể nhận dữ liệu không tin cậy từ queue.
- Thiết lập rate limit/proxy validation hoặc WAF rules **được kiểm thử**, không chỉ bật mặc định.
- Bật alerting cho hành vi liên quan exploit và theo dõi vendor advisories.

Mitigation chỉ giảm **rủi ro trong hoàn cảnh cụ thể**; không ghi `FixedVersion` thành đã vá nếu bytes của package vẫn vulnerable.

### 13.6. Đóng một finding cần những bằng chứng gì?

| Loại kết luận | Bằng chứng tối thiểu |
| --- | --- |
| Đã vá package | Advisory + installed fixed version + SBOM/image digest mới |
| Đã loại component | Final image inventory/paths và kiểm tra runtime |
| Không bị ảnh hưởng | VEX/technical assessment gắn digest và điều kiện rõ |
| Có compensating controls | Cấu hình, kiểm thử hiệu quả, owner, expiry |
| Scanner match sai | Package identity/version/vendor advisory đối chiếu rõ |
| Rủi ro được chấp nhận | Quyết định đúng thẩm quyền, thời hạn, monitoring |

**Đừng chỉ chụp một màn hình có “0 vulnerabilities”** làm bằng chứng đóng tất cả tickets nếu báo cáo đó đã lọc `--ignore-unfixed` hoặc dùng sai image.

## 14. Các tình huống diễn giải nâng cao

### 14.1. “CVE critical trong thư viện JSON nhưng API chỉ có một endpoint”

Không thể kết luận an toàn từ số lượng endpoints. Phải xem endpoint nhận body, query parameters, header hoặc dữ liệu từ database/queue có thể đi qua JSON parser bị ảnh hưởng không. Nếu parser dùng trong authentication middleware, **mọi request** có thể đi qua nó.

**Hành động:** dùng dependency graph, code search, tracing/coverage và exploit preconditions từ advisory; nếu reachable, ưu tiên fix. Nếu không reachable, chứng minh bằng test/code và ghi VEX/exception có giới hạn, không suy đoán.

### 14.2. “CVE nằm trong compiler của build image, production chạy scratch”

Cần phân biệt **runtime exploitability** với **build supply-chain compromise**. Nếu compiler vulnerability chỉ xuất hiện khi xử lý source/code không tin cậy và CI builder chạy code từ pull request, kẻ tấn công có thể đánh vào **pipeline**, không phải HTTP service. Việc không có compiler ở final image giảm runtime attack surface nhưng không loại rủi ro build-time.

**Hành động:** scan runtime final image và builder/toolchain riêng; cô lập CI tokens, hạn chế network egress, cập nhật toolchain, xác minh provenance.

### 14.3. “Scanner báo HIGH cho OpenSSL cũ nhưng vendor nói đã backport”

Không chọn đơn giản kết quả “scanner sai” hoặc “vendor sai” theo cảm giác. Cần đối chiếu **installed distro package revision** với **vendor security advisory** và nguồn severity/match. Một upstream `openssl 1.x` được vendor vá khác package upstream chưa vá dù version prefix giống nhau.

**Hành động:** nếu backport đã áp dụng đúng, ghi evidence và báo scanner false positive; nếu bản image dùng package ngoài repo vendor, advisory đó có thể không áp dụng.

### 14.4. “Không có fix nên bỏ qua tất cả unfixed”

`--ignore-unfixed` chỉ là bộ lọc giúp nhìn findings có cách vá ngay. Nó làm giảm số rows thấy được nhưng **không làm giảm exposure thực tế**. Một CVE chưa có fix nhưng đã có exploit hoặc nằm trong KEV là trường hợp càng cần mitigation/tái đánh giá.

**Hành động:** có luồng triage riêng cho unfixed; giám sát vendor và deadline/waiver.

### 14.5. “Cùng tag nhưng Docker Desktop và CI cho số CVE khác nhau”

Có thể CI quét `linux/amd64` còn máy Mac Arm quét `linux/arm64`; tag registry đã đổi; cache DB khác; scanner metadata khác.

**Hành động:** lưu digest/platform và thời điểm DB; scan cùng artifact; đối chiếu ecosystem/distro. Không so sánh chỉ tag và số lượng CVE.

### 14.6. “Worker không publish port nên HIGH lỗ hổng có thể bỏ”

Nếu worker xử lý PDF/image/archive/email từ người dùng hoặc queue, đầu vào độc hại vẫn có đường tới vulnerability. Worker có thể nắm quyền truy cập database, storage hoặc cloud API.

**Hành động:** xác định trust boundary của **payload**, reachability, sandbox, credentials và output side effects; không dùng “internal” làm lý do miễn trừ mặc định.

### 14.7. “Đổi Dockerfile rồi vẫn thấy CVE ở production”

Có thể Dockerfile đã sửa nhưng:

- Image mới chưa build hoặc build không dùng đúng Dockerfile/stage.
- CI đã build nhưng chưa push/publish digest mới.
- Compose/Kubernetes vẫn triển khai image digest cũ.
- Một số replicas chưa recreate/rollout.
- CVE đến từ dependency khác chứ không phải package vừa đổi.
- Scanner DB mới có advisory cho package vẫn còn.

**Hành động:** kiểm tra source commit → build → registry digest → deployment digest → scan target. Không chỉ chạy `docker restart` và chờ CVE biến mất.

### 14.8. “Image quét 0 CVE nhưng app lộ database credential”

Một credential có thể nằm trong image layer, environment, log hoặc Kubernetes/Compose config; vulnerability scanner chỉ kiểm tra **known dependency advisories**. Secret exposure và quyền truy cập DB không được phủ hết bằng CVE scan.

**Hành động:** secret scanning, rotation, least privilege và forensic review theo incident plan; không coi báo cáo 0 CVE là lý do trì hoãn.

## 15. Bài tập thực hành và câu hỏi kiểm tra

### Bài A — Quét đúng image đã build

1. Tạo ba file `Dockerfile`, `app.py` và `.dockerignore` như phần 6.
2. Build tag `image-scan-lab:1` và ghi lại local image ID, OS/architecture.
3. Với ít nhất **một scanner đã cài**, quét image local và ghi tool version, thời điểm DB, số OS/language packages nhận diện.
4. Ghi ít nhất năm trường thông tin của một finding thực tế **nếu có**. Nếu 0 finding, ghi rõ điều đó và chuyển sang **báo cáo giả lập phần 7** để luyện triage; không bịa CVE.
5. Chạy container non-root chỉ publish `127.0.0.1:18088`, xem runtime config bằng `docker inspect`.
6. Nêu ba điều image scanner **không** xác minh được từ riêng kết quả scan, dù container chạy thành công.
7. Dọn đúng container/image lab, không xóa Docker cache/volumes của các dự án khác.

**Câu hỏi:** vì sao local image ID có thể khác registry manifest digest? Vì sao dùng một tag mà không ghi platform khiến hai scan khó so sánh?

### Bài B — Triage từ dữ liệu giả lập

Dùng `LAB-A` đến `LAB-F` ở phần 7:

1. Chọn finding nào cần xử lý ngay nếu public-facing service có exploit đang được sử dụng.
2. Giải thích vì sao lỗi trong parser file upload của internal worker vẫn có thể nghiêm trọng.
3. Phân biệt đánh giá vulnerability ở builder stage với final runtime.
4. Đối với `LAB-D`, cần thu thập evidence gì trước khi ghi `not_affected`?
5. Đối với `LAB-E` chưa có fix, đề xuất mitigation, owner và mốc xem lại.
6. Đối với `LAB-F`, chỉ ra bằng chứng backport nào sẽ giúp kết luận scanner match không đúng.

**Tiêu chí:** mỗi quyết định phải có **artifact, package, input, reachability, impact, evidence và hành động**, không dùng mỗi severity label.

### Bài C — Phân biệt CVSS, EPSS và KEV

Giả sử có ba vulnerabilities **hư cấu**:

| Mẫu | CVSS severity | EPSS giả định | CISA KEV giả định | Deployment |
| --- | --- | --- | --- | --- |
| **X** | CRITICAL | 0.02 | Không | Package runtime chưa rõ có được gọi; private API |
| **Y** | HIGH | 0.76 | Có | Internet-facing, code path đã xác minh |
| **Z** | MEDIUM | 0.31 | Không | File parser của worker có access token cloud |

Hãy trả lời:

- Vì sao X không nhất thiết được sửa trước Y chỉ vì CRITICAL?
- Vì sao Y cần được ưu tiên dù điểm CVSS của nó thấp hơn X?
- Vì sao Z không được bỏ qua chỉ vì worker không publish host port?
- EPSS `0.76` nói về **30 ngày tiếp theo** trong dữ liệu quan sát như thế nào?
- Nếu Z có biện pháp sandbox được kiểm thử, điều đó tác động tới risk assessment ra sao?
- Nếu vulnerability X xuất hiện trong KEV vào ngày mai, phải thay đổi gì trong priority?

**Lưu ý:** cả ba vulnerabilities, điểm EPSS và trạng thái KEV trong bảng đều là **giả định học thuật**, không đại diện cho một CVE có thật.

### Bài D — Nâng image và so sánh findings

1. Ghi lại tag/image ID/scan report của image gốc.
2. Cập nhật base tag **trong nhánh lab**, chọn release được hỗ trợ và không cài package lỗi thời cố ý.
3. Build lại với `docker build --pull` và tag khác, ví dụ `image-scan-lab:after`.
4. Scan cùng scanner/config/platform, lưu kết quả; kiểm tra image mới thực sự khác hay không.
5. Nếu tổng CVE giảm, kiểm tra cụ thể package/version nào đã đổi; có CVE nào mới xuất hiện không?
6. Nếu tổng CVE không đổi, nêu ít nhất bốn khả năng ngoài việc build thất bại.
7. Giải thích vì sao phải chạy thử ứng dụng `/healthz` và các bài test ngoài scan.

**Không** chọn base image dựa duy nhất vào số CVE. Một bản base cũ/EOL hoặc image được “tối giản” không phù hợp có thể khiến kết quả scan đẹp nhưng tăng rủi ro vận hành.

### Bài E — Kiểm tra một report “sạch bất thường”

Một pipeline có kết quả:

~~~text
Scanner report: 0 HIGH, 0 CRITICAL
Command: trivy image --ignore-unfixed --severity HIGH,CRITICAL ...
Production: public API, base distro đã hết hỗ trợ
~~~

Phân tích:

1. Report đã **lọc mất loại finding nào**?
2. Distro EOL có thể làm sai lệch coverage ra sao?
3. Có phải scanner đã phân tích đúng digest/platform đang deploy không?
4. Vulnerabilities chưa có fix có thể có trong KEV không?
5. Cần thực hiện các bước nào trước khi tuyên bố image an toàn để phát hành?
6. Phải lưu report đầy đủ và danh sách ngoại lệ như thế nào để audit?

### Bài F — Viết một chính sách CI có thể vận hành

Thiết kế policy cho dự án Docker Compose gồm `api`, `worker` và `db`:

- Scan khi build, ghi SBOM và image digest.
- Có gate ưu tiên KEV/reachable critical vulnerabilities.
- Có quy định scanner DB freshness và hành vi khi scanner timeout.
- Có phân biệt `api` public với `worker` nhận file user upload.
- Có quy trình exception/VEX `not_affected` được duyệt, có expiry.
- Có continuous re-scan những images **đang deploy**, không chỉ source mới.
- Có trách nhiệm của security owner, service owner và người duyệt production.
- Có kế hoạch giảm exposure/tạm ngừng feature khi chưa có fix.

Không cần viết CI YAML phụ thuộc một nền tảng cụ thể; hãy mô tả rõ **input, output, exit conditions, owner và bằng chứng**. Nếu muốn thể hiện bằng pipeline, dùng sơ đồ như phần 11.

### Bài G — Xác minh một ngoại lệ VEX

Một nhóm muốn viết `not_affected` vì “chưa ai thấy exploit”:

1. Giải thích vì sao đây **không** phải bằng chứng not affected.
2. So sánh “không có package”, “không có vulnerable code”, “code path không reachable” và “khó bị khai thác do mitigations”.
3. Yêu cầu gắn assertion với image digest/platform và link advisory nào?
4. Cần ai review và trigger tái đánh giá khi code/Compose/network thay đổi?
5. Nếu doanh nghiệp chưa có thời gian vá, nên dùng risk acceptance/waiver hay VEX not_affected?
6. Vì sao scan report **đã apply VEX** cần lưu song song với raw report khi điều tra?

### Bài H — Ứng phó khi có CVE mới trên image production

Giả sử scanner vừa phát hiện advisory mới, image digest production không thay đổi. Hãy viết một incident triage note gồm:

1. CVE/advisory, installed package/version, affected range và fix.
2. Dữ liệu/ứng dụng bị ảnh hưởng, ingestion path và quyền runtime.
3. KEV/EPSS/CVSS có ngày/sources và caveats.
4. Các bản sao image theo digest/platform trong môi trường dev/staging/prod.
5. Khả năng exploit, dấu hiệu compromise và bước giảm thiểu ngay.
6. Chiến lược patch/rebuild/test/rollout và điều kiện rollback.
7. Bằng chứng xác minh final image mới và deployment đã thực sự thay.

**Câu hỏi:** tại sao một scanner phát hiện lỗ hổng mới không nhất thiết có nghĩa một developer vừa đưa lỗ hổng đó vào source code?

### Tiêu chí hoàn thành bài

Một học viên đạt yêu cầu khi có thể:

- Dùng một scanner để quét image theo **đúng reference/platform**, phân biệt scan success và tool error.
- Giải thích ít nhất năm trường dữ liệu từ một finding có thể xác minh với advisory gốc.
- Phân biệt CVSS, EPSS, KEV, VEX và rủi ro của deployment cụ thể.
- Chỉ ra sự khác nhau giữa base/OS package, language dependency, build stage và final runtime.
- Đề xuất remediation/mitigation có thể thực hiện rồi **scan lại digest mới**.
- Không ẩn CVE chưa fix hoặc lấy kết quả 0 CVE làm chứng nhận bảo mật tuyệt đối.
- Tạo ticket có owner, evidence, deadline và tiêu chí đóng rõ ràng.

## 16. Checklist review trước khi phát hành hoặc chấp nhận rủi ro

| Hạng mục | Câu hỏi | Bằng chứng mong đợi |
| --- | --- | --- |
| Artifact | Đã quét đúng image digest/tag và platform? | Registry manifest/index, image scan metadata |
| Build | Dockerfile, lockfile và provenance có liên kết được? | Commit/build ID, SBOM |
| Scan execution | Tool chạy thành công hay report rỗng do lỗi? | Exit code, scanner logs |
| DB freshness | Vulnerability DB/advisory cập nhật gần đây? | Version/timestamp và retry policy |
| Package coverage | OS và language packages, binary/static artifacts có đủ? | SBOM/PURL, scanner coverage notes |
| Match confidence | Package/version/distro/backport đã xác minh? | Vendor advisory, changelog |
| Threat intel | Có trong KEV, EPSS và exploit reports? | Nguồn và ngày kiểm tra |
| Exposure | Internet, internal API, queue, file upload hay build-time? | Data-flow/network diagrams |
| Reachability | Vulnerable code path có thể bị kích hoạt? | Code/test/tracing evidence |
| Privileges | UID/GID, mounts, capabilities, cloud secrets? | Compose/runtime policy |
| Business impact | Tác động đến dữ liệu, integrity, availability? | Asset classification |
| Fix | Có phiên bản sửa đúng ecosystem/vendor? | Changelog, fixed version |
| Mitigation | Nếu chưa fix, kiểm soát bù có hiệu lực? | Config/test/log/monitoring |
| VEX/waiver | Có căn cứ, đúng digest/scope, người duyệt và expiry? | Approved record |
| Rebuild | Image đã xây dựng lại với packages mới? | Digest mới, SBOM mới |
| Test | Ứng dụng còn chạy đúng, API/worker/health/Compose không hỏng? | Unit/integration/smoke test |
| Deployment | Tất cả replicas đã dùng digest mới? | Runtime inventory |
| Monitoring | Có continuous re-scan và cảnh báo advisory mới? | Scan schedule/dashboard |
| Incident readiness | Có owner/runbook khi KEV/exploit mới xuất hiện? | Ticket/escalation policy |
| Secrets | Scan report/build logs có lộ thông tin nhạy cảm? | Access/retention review |

## 17. Bảng ghi nhớ ngắn

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| CVE trong image đồng nghĩa ứng dụng đã bị hack | **Sai** | Scanner nhận diện advisory, không xác minh compromise |
| Image báo 0 CVE thì an toàn tuyệt đối | **Sai** | Coverage, zero-day, code/config/secret ngoài phạm vi |
| HIGH/Critical luôn phải ưu tiên tuyệt đối theo nhãn | **Sai** | Cần KEV, reachability, exposure, impact, confidence |
| EPSS 0.70 nghĩa 70% container của tổ chức sẽ bị hack | **Sai** | EPSS là dự báo exploitation quan sát trên quần thể trong 30 ngày |
| CVE thuộc KEV là tín hiệu cần ưu tiên cao | **Đúng** | Có bằng chứng exploitation, nhưng vẫn phải xác minh asset affected |
| Không publish port nghĩa mọi lỗi parser trong worker vô hại | **Sai** | Worker vẫn xử lý input không tin cậy từ queue/files |
| Base image tag được refresh thì production tự vá | **Sai** | Phải rebuild, push và redeploy đúng digest |
| Vendor backport có thể sửa CVE mà upstream version prefix giữ nguyên | **Đúng** | Cần đối chiếu distro revision và vendor advisory |
| `--ignore-unfixed` vá các CVE chưa có fix | **Sai** | Chỉ lọc report |
| VEX `not_affected` có thể được ghi khi chưa đủ bằng chứng | **Sai** | Cần justification/assessment đúng artifact |
| Re-scan image đang deploy sau khi advisory DB cập nhật | **Cần thiết** | CVE mới có thể xuất hiện trên image digest không đổi |
| SBOM, scanning, signing và runtime hardening thay thế nhau | **Sai** | Chúng trả lời những câu hỏi bảo mật khác nhau |

**Kết luận:** quét image là bước quan trọng trong an toàn chuỗi cung ứng Docker, nhưng **giá trị thực nằm ở việc diễn giải đúng kết quả**. Hãy chốt **đúng image digest và platform**, xác minh **package + advisory**, ưu tiên **KEV/EPSS trong ngữ cảnh reachability, exposure, privilege và tác động**, khắc phục bằng **source/base update → rebuild → test → scan lại → redeploy**, và giữ hồ sơ VEX/waiver/monitoring minh bạch. Không đánh đổi an toàn thực tế chỉ để dashboard hiển thị “0 CVE”.

### Tài liệu tham khảo chính thức

- [Docker Scout: Lệnh docker scout cves](https://docs.docker.com/reference/cli/docker/scout/cves/)
- [Docker Scout: Quickview, SBOM và các subcommands](https://docs.docker.com/reference/cli/docker/scout/)
- [Docker Scout: Recommendations nâng base image](https://docs.docker.com/reference/cli/docker/scout/recommendations/)
- [Docker Scout: Tạo và xác minh ngoại lệ VEX](https://docs.docker.com/scout/how-tos/create-exceptions-vex/)
- [Docker Scout: Hướng dẫn quickstart](https://docs.docker.com/scout/quickstart/)
- [Trivy: Cấu hình lệnh trivy image](https://trivy.dev/docs/latest/references/configuration/cli/trivy_image/)
- [Trivy: Cơ chế phát hiện và severity nguồn vendor](https://trivy.dev/docs/latest/scanner/vulnerability/)
- [Anchore Grype: Vulnerability scanning](https://oss.anchore.com/docs/guides/vulnerability/)
- [Anchore Grype: CLI và fail-on](https://oss.anchore.com/docs/reference/grype/cli/)
- [FIRST: Exploit Prediction Scoring System (EPSS)](https://www.first.org/epss/)
- [FIRST: EPSS FAQ và cách diễn giải xác suất](https://www.first.org/epss/faq)
- [CISA: Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog)
- [FIRST: CVSS specifications](https://www.first.org/cvss/)
- [NVD: National Vulnerability Database](https://nvd.nist.gov/)
- [OSV: Open Source Vulnerabilities](https://osv.dev/)
- [Dockerfile reference và multi-stage](https://docs.docker.com/reference/dockerfile/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: Image digests](https://docs.docker.com/dhi/core-concepts/digests/)
- [Docker: BuildKit provenance/attestations](https://docs.docker.com/build/metadata/attestations/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker: Bridge/network security](https://docs.docker.com/engine/network/packet-filtering-firewalls/)






