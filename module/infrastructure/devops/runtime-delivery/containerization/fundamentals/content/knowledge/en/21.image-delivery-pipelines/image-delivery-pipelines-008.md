# Kiểm tra lỗ hổng, SBOM hoặc chữ ký tại các điểm kiểm soát thích hợp

Một image container đi qua nhiều bước trước khi được chạy trong production: mã nguồn được kiểm tra, dependency được phân giải, image được build, đẩy lên registry, kiểm thử, phê duyệt và triển khai. Nếu chỉ quét một lần hoặc chỉ ký image ở cuối pipeline mà không xác minh khi deploy, tổ chức có thể bỏ sót lỗ hổng mới, triển khai nhầm artifact hoặc chạy image không rõ nguồn gốc.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách image và layer được tạo, phân phối qua registry, chạy trong runtime và quản lý trong vòng đời triển khai. Bài học này giải thích cách bố trí các điểm kiểm soát lỗ hổng, Software Bill of Materials (SBOM), chữ ký và provenance trong CI/CD; cách gắn bằng chứng với đúng image digest; và cách áp dụng policy từ lúc build đến khi triển khai.

## 1. Vì sao cần nhiều điểm kiểm soát?

Mỗi loại kiểm tra trả lời một câu hỏi khác nhau:

| Cơ chế | Câu hỏi chính | Bằng chứng tạo ra |
|---|---|---|
| Dependency/source scan | Mã nguồn hoặc dependency đã khai báo có lỗ hổng hay rủi ro nào? | Báo cáo dependency, secret, license hoặc source findings |
| Image vulnerability scan | Các package thực tế trong image có CVE đã biết không? | Báo cáo lỗ hổng gắn với image và thời điểm scan |
| SBOM | Artifact chứa những thành phần phần mềm nào? | Danh mục component và dependency |
| Image signature | Artifact có đúng digest và được danh tính tin cậy ký không? | Chữ ký mật mã |
| Provenance/attestation | Artifact được build từ nguồn và quy trình nào? | Tuyên bố có thể xác minh về builder, source và build process |
| Deployment policy | Artifact có đáp ứng điều kiện được phép chạy trong môi trường này không? | Quyết định allow/deny cùng lý do |

Không cơ chế nào thay thế hoàn toàn cơ chế khác. SBOM không tự chứng minh không có CVE; scanner sạch không chứng minh artifact được build từ source đáng tin; chữ ký hợp lệ không đồng nghĩa image không có lỗ hổng.

## 2. Xác định artifact cần bảo vệ

Tag như payments-api:2.7.0 thuận tiện cho con người nhưng có thể được cập nhật để trỏ tới nội dung khác. Digest xác định nội dung manifest cụ thể:

~~~text
registry.example.com/team/payments-api@sha256:<digest>
~~~

Các quyết định scan, SBOM, signature, provenance và deploy nên liên kết với digest. Nếu pipeline scan tag rồi tag bị ghi đè trước khi deploy, bằng chứng scan có thể không còn nói về artifact thực sự được chạy.

Với image đa kiến trúc, một tag có thể trỏ tới OCI image index chứa nhiều manifest con, chẳng hạn linux/amd64 và linux/arm64. Cần xác định index digest, các platform được publish và manifest con mà runtime sẽ chọn. Policy phải bảo đảm mọi platform mục tiêu đều được kiểm tra.

Quy tắc vận hành quan trọng là build một artifact ứng viên, kiểm tra artifact đó và promote cùng digest qua staging tới production. Không rebuild lại image cho từng môi trường nếu muốn giữ nguyên mối liên hệ giữa kết quả kiểm tra và nội dung được triển khai.

## 3. Bố trí điểm kiểm soát trong pipeline

Một pipeline thường có thể đặt các kiểm soát theo chuỗi sau:

~~~mermaid
flowchart TD
    A[Commit / pull request] --> B[Source, dependency, secret và license checks]
    B --> C[Build image ứng viên]
    C --> D[Đẩy image theo digest vào registry]
    D --> E[Tạo SBOM từ image cuối]
    E --> F[Quét CVE theo từng platform]
    F --> G[Đánh giá policy và exception]
    G -->|Đạt| H[Ký image và phát hành attestations]
    G -->|Không đạt| X[Chặn release hoặc remediation]
    H --> I[Verify chữ ký, provenance và SBOM]
    I --> J[Deploy đúng digest]
    J --> K[Rescan registry và theo dõi runtime]
~~~

Các điểm kiểm soát có thể được chia thành:

1. **Pull request:** phát hiện dependency nguy hiểm, secret bị commit, cấu hình build không an toàn và license không phù hợp càng sớm càng tốt.
2. **Sau build:** kiểm tra image cuối, tạo SBOM, quét package và cấu hình.
3. **Trước release:** áp dụng policy severity, exploitability, fixed version và exception.
4. **Trước deploy:** xác minh digest, chữ ký, danh tính signer và attestation bắt buộc.
5. **Sau deploy:** theo dõi runtime và quét lại image trong registry khi dữ liệu CVE thay đổi.

Không nhất thiết chạy mọi phép kiểm tra nặng ở mỗi commit. Chọn vị trí sao cho phản hồi sớm, không bỏ qua kiểm soát bắt buộc trước khi phát hành.

## 4. Kiểm tra dependency trước khi build

Ở bước source/PR, scanner có thể phân tích lockfile và manifest để tìm dependency có CVE hoặc license không được chấp nhận. Ví dụ:

- npm: package-lock.json hoặc pnpm-lock.yaml.
- Java: Maven/Gradle dependency graph và lock/version catalog nếu có.
- Python: requirements/lock files.
- Go: go.mod và go.sum.
- .NET: project.assets.json và package references.

Kiểm tra source sớm giúp developer biết dependency nào cần nâng cấp trước khi build image. Tuy nhiên, lockfile không phản ánh đầy đủ mọi thành phần thực tế của image: base image, package cài bằng OS package manager, binary tải thủ công hoặc thư viện được copy từ build stage có thể không xuất hiện trong manifest của ứng dụng.

Vì vậy, source scan bổ sung cho image scan. Không dùng một báo cáo dependency scan để thay cho việc kiểm tra filesystem của image cuối.

## 5. Quét cấu hình build và secret

Trước hoặc trong build, kiểm tra Dockerfile và build context để phát hiện:

- Chạy container bằng root khi không cần thiết.
- Dùng image base đã hết hỗ trợ.
- Dùng tag mutable ở nơi cần pin digest.
- Copy toàn bộ repository hoặc file không cần vào image.
- Để package manager cache hoặc toolchain trong runtime image.
- Đưa password, token hoặc private key vào layer.
- Dùng ARG hoặc ENV để truyền secret.

Secret có thể vẫn tồn tại trong layer cũ ngay cả khi Dockerfile xóa file ở layer sau. Dùng BuildKit secret mount cho dữ liệu cần trong build và secret scanner cho repository/build context.

Ví dụ mount secret trong Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=package_token \
    TOKEN="$(cat /run/secrets/package_token)" && \
    /usr/local/bin/fetch-private-dependency
~~~

Lệnh fetch ở ví dụ đại diện cho công cụ của dự án. Secret được mount tạm trong build step thay vì ghi thành một layer thông thường. Vẫn cần bảo đảm command không in secret ra log hoặc copy secret vào output.

## 6. Tạo SBOM từ image cuối

SBOM (Software Bill of Materials) là danh mục component có trong một artifact. Nó có thể bao gồm tên package, phiên bản, nhà cung cấp, định danh component, license và quan hệ dependency tùy định dạng và công cụ.

Hai định dạng phổ biến:

- **SPDX:** chuẩn biểu diễn thông tin về component và license.
- **CycloneDX:** định dạng SBOM và dữ liệu liên quan tới chuỗi cung ứng phần mềm.

Có thể tạo SBOM từ image bằng Syft:

~~~bash
syft registry.example.com/team/payments-api:2.7.0 \
  -o cyclonedx-json > payments-api.sbom.cdx.json
~~~

Hoặc SPDX JSON:

~~~bash
syft registry.example.com/team/payments-api:2.7.0 \
  -o spdx-json > payments-api.sbom.spdx.json
~~~

Tạo SBOM từ image cuối giúp ghi nhận package có trong artifact runtime. Nếu cần hiểu build tool hoặc dependency chỉ tồn tại trong build stage, quét riêng build environment hoặc lưu SBOM của stage đó theo mục tiêu quản trị.

SBOM phụ thuộc khả năng nhận diện của công cụ. Binary không có metadata, thư viện được bundle hoặc package tùy biến có thể không được nhận diện đầy đủ. Báo cáo nên lưu công cụ và phiên bản tạo SBOM, định dạng, image digest và thời điểm tạo.

## 7. SBOM không phải vulnerability report

SBOM mô tả thành phần. Vulnerability scanner đối chiếu thành phần đó với advisory/CVE database. Có thể dùng cùng SBOM để đánh giá lại khi có CVE mới mà không cần build lại image, nếu SBOM đủ chi tiết và dữ liệu package còn phù hợp.

| Tài liệu | Trả lời |
|---|---|
| SBOM | Image chứa component nào và version nào? |
| Vulnerability report | Component nào bị ảnh hưởng bởi advisory/CVE đã biết? |
| License report | Component có license nào và có phù hợp policy không? |
| Provenance | Artifact được tạo từ source, builder và quy trình nào? |
| Signature | Digest artifact có được danh tính tin cậy ký không? |

SBOM không bảo đảm image an toàn. Nó cũng không nhất thiết chứa mọi thông tin runtime như process thực sự được nạp, cấu hình host hoặc đường đi khai thác.

## 8. Quét lỗ hổng trên image

Sau khi build, quét image cuối để nhận diện OS package và application dependency có CVE. Ví dụ với Trivy:

~~~bash
trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  registry.example.com/team/payments-api:2.7.0
~~~

Có thể cấu hình pipeline thất bại khi phát hiện đạt ngưỡng:

~~~bash
trivy image \
  --scanners vuln \
  --severity CRITICAL,HIGH \
  --exit-code 1 \
  registry.example.com/team/payments-api:2.7.0
~~~

Tùy chọn lọc finding chưa có bản vá:

~~~bash
trivy image --ignore-unfixed --severity HIGH,CRITICAL \
  registry.example.com/team/payments-api:2.7.0
~~~

Không dùng ignore-unfixed làm báo cáo duy nhất nếu policy yêu cầu biết cả lỗ hổng chưa có fixed version. Với image đã push, ưu tiên quét tham chiếu digest thay vì chỉ tag.

Grype là lựa chọn khác:

~~~bash
grype registry.example.com/team/payments-api:2.7.0
~~~

Các scanner có thể đưa ra kết quả khác nhau do nguồn dữ liệu, cách catalog package, cách xử lý distro backport và thời điểm cập nhật database. Khi có khác biệt, so sánh package identity, distro release, installed version, advisory và fixed version.

## 9. Đánh giá severity và khả năng khai thác

Severity là tín hiệu ưu tiên, không phải quyết định release duy nhất. Khi review finding, xem:

- CVSS hoặc mức severity từ vendor.
- Có exploit công khai hoặc xuất hiện trong CISA Known Exploited Vulnerabilities (KEV) không.
- EPSS hoặc tín hiệu khác về xác suất khai thác nếu tổ chức sử dụng.
- Package có được dùng trong runtime image và có thể tiếp cận từ đường request nào.
- Điều kiện khai thác có phù hợp với cấu hình container và quyền process không.
- Có fixed version hoặc workaround được vendor hỗ trợ không.
- Image chạy ở production, build stage, test hay công cụ nội bộ.

Một CVE Critical trong package có thể truy cập từ mạng cần ưu tiên cao. Một finding ở build-only tool không có trong final runtime image có thể có exposure khác, nhưng vẫn cần kiểm soát build environment.

Không kết luận một package không bị ảnh hưởng chỉ vì scanner báo false positive hoặc version có vẻ cũ. Một số distro backport bản vá mà không đổi version upstream theo cách scanner mong đợi. Đối chiếu advisory và changelog chính thức của vendor.

## 10. Đặt policy gate cho vulnerability scan

Policy gate biến kết quả scan thành quyết định tiếp tục hay dừng pipeline. Ví dụ:

| Điều kiện | Hành động gợi ý |
|---|---|
| Critical có exploit đã biết và image production exposed | Chặn release, yêu cầu remediation |
| Critical/High có fixed version | Yêu cầu nâng cấp và rebuild trước khi phát hành |
| High chưa có bản vá | Đánh giá exposure, giảm thiểu và exception có hạn |
| Medium/Low | Ghi nhận và xử lý theo SLA |
| Finding nghi false positive | Review bằng chứng và phê duyệt exception |
| Base OS đã hết vòng đời | Chuyển sang base image được hỗ trợ |

Đây là mẫu thiết kế, không phải ngưỡng áp dụng cho mọi tổ chức. Policy thực tế phải dựa vào mức độ quan trọng của service, dữ liệu xử lý, exposure, SLO, yêu cầu pháp lý và năng lực vá.

Exception cần ghi:

- CVE/package và image digest bị ảnh hưởng.
- Lý do chưa thể xử lý và bằng chứng đánh giá.
- Biện pháp giảm thiểu.
- Người chịu trách nhiệm và người phê duyệt.
- Ngày hết hạn và điều kiện đóng exception.

Không dùng file ignore vô thời hạn để làm sạch dashboard. Khi có fixed version, exploit mới hoặc image được build lại, exception phải được xem xét lại.

## 11. Ký image để bảo đảm integrity và nguồn ký

Chữ ký image gắn với digest artifact và cho phép bên nhận xác minh rằng digest được ký bởi danh tính hoặc khóa được tin cậy. Ví dụ với Cosign dùng khóa:

~~~bash
cosign sign --key cosign.key \
  registry.example.com/team/payments-api@sha256:<digest>
~~~

Xác minh:

~~~bash
cosign verify --key cosign.pub \
  registry.example.com/team/payments-api@sha256:<digest>
~~~

Các lệnh trên minh họa luồng ký/xác minh bằng khóa. Cần quản lý private key trong KMS hoặc secret store, giới hạn người có quyền ký và bảo vệ public key/trust policy ở phía verifier.

Cosign cũng hỗ trợ keyless signing trong môi trường có OIDC identity. Khi dùng keyless, verifier cần kiểm tra identity, issuer và các ràng buộc certificate theo policy; không chấp nhận mọi chữ ký chỉ vì certificate hợp lệ về mặt kỹ thuật.

Chữ ký chỉ chứng minh digest được ký bởi signer phù hợp theo trust policy. Nó không tự chứng minh image không có CVE, SBOM đầy đủ hoặc build pipeline an toàn. Muốn ràng buộc các điều kiện đó, cần phát hành và xác minh attestation tương ứng.

## 12. Ký sau khi kiểm tra và gắn với digest bất biến

Thứ tự phát hành thường là:

1. Build image ứng viên.
2. Push image để registry cấp digest.
3. Tạo SBOM và quét đúng digest/platform.
4. Áp dụng policy gate.
5. Nếu đạt, ký digest và phát hành attestation.
6. Lưu report, SBOM, provenance và release record.
7. Deploy chính digest đó.

Nếu image được sửa hoặc build lại sau khi ký, digest thay đổi và chữ ký cũ không xác thực cho artifact mới. Phải chạy lại các kiểm tra cần thiết và ký digest mới.

Tránh quy trình scan một tag, sau đó build lại cùng tag rồi deploy mà không quét lại. Tag không bảo đảm nội dung bất biến.

## 13. SBOM attestation và Cosign

Có thể đính kèm SBOM dưới dạng attestation gắn với image digest. Ví dụ:

~~~bash
cosign attest \
  --key cosign.key \
  --type cyclonedx \
  --predicate payments-api.sbom.cdx.json \
  registry.example.com/team/payments-api@sha256:<digest>
~~~

Xác minh attestation:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type cyclonedx \
  registry.example.com/team/payments-api@sha256:<digest>
~~~

Cú pháp và kiểu predicate phụ thuộc phiên bản Cosign cùng định dạng attestation được sử dụng. Kiểm tra tài liệu tương ứng, xác nhận subject digest trong predicate và áp dụng policy về signer/identity.

Attestation giúp gắn một tuyên bố có cấu trúc vào artifact. Nó không tự làm nội dung tuyên bố trở thành đúng; verifier vẫn phải tin cậy danh tính phát hành và quy trình tạo predicate.

## 14. Provenance và build attestation

Provenance mô tả artifact được tạo ra như thế nào. Tùy chuẩn và builder, nội dung có thể bao gồm:

- Source repository và revision.
- Build definition hoặc workflow.
- Builder identity/version.
- Materials và dependency đầu vào.
- Tham số build.
- Thời điểm và kết quả build.
- Digest của artifact đầu ra.

Provenance giúp xác minh image có được tạo từ repository, branch, workflow và builder được phép hay không. Nó bổ sung cho image label như commit SHA; label là metadata khai báo, trong khi attestation có chữ ký cho phép verifier kiểm tra nguồn phát hành.

Không chấp nhận provenance chỉ dựa trên tên repository. Cần ràng buộc danh tính workflow, issuer, source ref, builder và subject digest theo policy. Nếu builder hoặc workflow có thể bị sửa bởi người không tin cậy, provenance có thể phản ánh một quy trình không an toàn.

## 15. Điểm kiểm soát trước khi push và sau khi push

Có thể quét image local trước khi push để phản hồi nhanh. Tuy nhiên, trước release nên xác nhận image đã push đúng digest:

| Thời điểm | Lợi ích | Giới hạn |
|---|---|---|
| Trước push | Phản hồi sớm, chặn image có vấn đề trước khi lên registry | Có thể chưa đại diện hoàn toàn cho artifact sau publish/index |
| Sau push theo digest | Kiểm tra đúng artifact mà deploy sẽ pull | Cần quyền truy cập registry và thời gian pipeline |
| Khi deploy | Ngăn artifact không đạt policy đi vào môi trường | Phụ thuộc verifier/admission integration |
| Sau deploy/định kỳ | Phát hiện CVE mới công bố hoặc drift | Không thay thế kiểm tra trước khi chạy |

Đối với hệ thống có registry scan tự động, kết quả scan có thể được cập nhật sau khi push. Pipeline cần chờ kết quả đạt trạng thái hoàn tất và đánh giá đúng digest, thay vì coi việc upload image là đã được kiểm tra.

## 16. Kiểm tra nhiều platform

Image index đa kiến trúc chứa manifest con cho các platform. Một scanner chạy trên máy AMD64 có thể mặc định chọn child manifest AMD64, trong khi production ARM64 chạy một artifact khác dưới cùng tag.

Quy trình:

1. Inspect image index để liệt kê platform.
2. Xác định index digest và child manifest digest.
3. Scan từng platform mà hệ thống triển khai hỗ trợ.
4. Tạo hoặc lưu SBOM tương ứng với từng platform nếu component khác nhau.
5. Áp dụng policy cho toàn bộ platform mục tiêu.
6. Ký và deploy đúng digest/index theo chiến lược phân phối.

Xem thông tin manifest:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/team/payments-api:2.7.0
~~~

Nếu công cụ hỗ trợ chọn platform, dùng tùy chọn tương ứng. Nếu không, kéo hoặc tham chiếu child manifest digest riêng để scan đúng nội dung. Không coi một lần scan trên một kiến trúc là bằng chứng cho tất cả kiến trúc.

## 17. Kiểm tra tại thời điểm deploy

CI có thể tạo image đúng và ký thành công, nhưng deploy vẫn có thể chọn nhầm tag, digest hoặc registry. Trước khi chạy, hệ thống triển khai cần xác minh:

- Image reference là digest đã được phê duyệt.
- Chữ ký hợp lệ và signer/identity nằm trong allowlist.
- Provenance chỉ ra source và workflow được phép.
- SBOM attestation gắn với cùng subject digest.
- Vulnerability result đáp ứng policy hiện hành.
- Exception còn hiệu lực và đúng artifact/environment.

Với Kubernetes, các admission controller hoặc policy engine có thể kiểm tra chữ ký và attestation trước khi cho phép workload. Với Docker Engine độc lập, có thể thực hiện verify trong deployment pipeline hoặc công cụ triển khai trước khi gọi docker run/Compose.

Không chỉ xác minh chữ ký một lần ở CI rồi bỏ qua deploy. Trust boundary tại nơi chạy cần kiểm tra artifact thực sự được yêu cầu.

## 18. Promote cùng một digest giữa các môi trường

Một quy trình đáng tin cậy build image một lần và promote cùng digest:

~~~text
Build -> Scan -> SBOM -> Sign -> Staging -> Verify -> Production
~~~

Staging và production dùng cùng digest. Chỉ cấu hình runtime như environment variables, secrets, network và volume thay đổi theo môi trường.

Nếu rebuild cho production, nội dung artifact có thể khác staging dù cùng source commit. Khi đó phải tạo lại SBOM, scan, provenance và signature cho digest mới.

Việc promote cùng digest giúp kết quả kiểm tra trong staging liên kết trực tiếp với artifact production. Nó cũng hỗ trợ rollback về digest đã biết.

## 19. Continuous scanning sau khi image được phát hành

CVE có thể được công bố sau khi image đã triển khai. Một image sạch tại thời điểm build có thể trở thành vulnerable khi advisory mới xuất hiện.

Nên:

- Lưu SBOM theo image digest.
- Duy trì inventory image đang chạy và image còn trong registry.
- Quét lại khi vulnerability database hoặc advisory cập nhật.
- Ưu tiên CVE có exploit thực tế hoặc ảnh hưởng tới package exposed.
- Tạo ticket/remediation deadline cho image bị ảnh hưởng.
- Xác minh image đã được rebuild, ký và deploy sau remediation.

Không xóa report cũ khi có report mới. Lịch sử giúp biết thời điểm lỗ hổng được phát hiện, artifact nào bị ảnh hưởng và khi nào đã được xử lý.

## 20. Ví dụ pipeline bằng các công cụ phổ biến

Ví dụ dưới đây minh họa thứ tự thao tác. Các giá trị registry, digest, key và version phải được pipeline cung cấp từ nguồn tin cậy:

~~~bash
# 1. Build và push image; lưu metadata build để lấy digest.
docker buildx build \
  --push \
  --metadata-file build-metadata.json \
  -t registry.example.com/team/payments-api:2.7.0 .

# 2. Lấy digest từ metadata do Buildx xuất ra.
DIGEST="$(jq -r '."containerimage.digest"' build-metadata.json)"
IMAGE_REF="$(printf '%s@%s' 'registry.example.com/team/payments-api' "$DIGEST")"

# 3. Tạo SBOM từ artifact theo digest.
syft "$IMAGE_REF" -o cyclonedx-json > payments-api.sbom.cdx.json

# 4. Quét vulnerability và làm pipeline thất bại theo policy ví dụ.
trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE_REF"

# 5. Ký digest sau khi các gate đã đạt.
cosign sign --key cosign.key "$IMAGE_REF"

# 6. Gắn SBOM attestation với đúng digest.
cosign attest --key cosign.key --type cyclonedx \
  --predicate payments-api.sbom.cdx.json "$IMAGE_REF"
~~~

Ví dụ này giả định pipeline đã cài Docker Buildx, jq, Syft, Trivy và Cosign; đã đăng nhập registry; và khóa ký được cấp an toàn. Không lưu private key trong repository hoặc image. Trong hệ thống thực tế, cân nhắc KMS/keyless identity, provenance của builder và verify policy ở deployment.

Sau khi publish, lưu lại:

- Image digest.
- SBOM và digest của SBOM.
- Scan report, scanner version và database timestamp.
- Signature/attestation reference.
- Provenance.
- Commit, workflow run và release ID.

## 21. Xác minh chữ ký và attestation trong bước deploy

Ví dụ verify image signature:

~~~bash
cosign verify --key cosign.pub "$IMAGE_REF"
~~~

Verify SBOM attestation:

~~~bash
cosign verify-attestation \
  --key cosign.pub \
  --type cyclonedx \
  "$IMAGE_REF"
~~~

Sau khi verify, policy engine hoặc script triển khai cần kiểm tra nội dung attestation, subject digest và danh tính signer. Không chỉ kiểm tra lệnh có exit code 0 mà bỏ qua việc attestation có đúng loại và đúng subject hay không.

Trong keyless signing, thay public key cố định bằng trust policy về OIDC issuer, certificate identity và các điều kiện source/workflow. Quy tắc cụ thể phụ thuộc hệ thống CI và cách phát hành certificate.

## 22. Quản lý khóa ký và danh tính CI

Chữ ký chỉ có ý nghĩa khi private key hoặc identity phát hành được bảo vệ:

- Lưu khóa trong KMS/HSM hoặc secret manager.
- Giới hạn workflow nào được quyền ký.
- Tách quyền build, approve và deploy nếu mức rủi ro yêu cầu.
- Không in token hoặc private key vào log.
- Có quy trình rotation, revoke và xử lý khi key bị lộ.
- Verifier pin trust root hoặc identity policy từ nguồn quản trị đáng tin.
- Ghi nhận ai hoặc workflow nào ký digest nào.

Không để mọi nhánh pull request có quyền ký artifact production. Workflow từ fork hoặc source không tin cậy cần quyền hạn thấp hơn workflow release được bảo vệ.

## 23. Xử lý false positive, false negative và exception

Scanner có thể tạo false positive do package detection, distro backport hoặc advisory mapping. Nó cũng có thể tạo false negative nếu không nhận diện binary, package bundle hoặc platform chưa quét.

Khi review:

1. Xác định package, ecosystem, distro và revision.
2. Đọc advisory của vendor.
3. Kiểm tra fixed version hoặc bằng chứng backport.
4. So sánh nguồn scanner khi cần.
5. Ghi exception có phạm vi và thời hạn nếu chưa thể sửa.
6. Giữ lại report gốc và bằng chứng phê duyệt.

Exception không nên áp dụng cho mọi version của image hoặc toàn bộ repository nếu chỉ một digest cụ thể bị ảnh hưởng. Gắn exception với image digest, CVE, lý do, owner và ngày hết hạn.

## 24. Các lỗi thường gặp khi bố trí kiểm soát

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ scan source dependency | Bỏ sót OS package hoặc binary trong image | Scan image cuối |
| Chỉ scan một lần lúc build | Không phát hiện CVE mới sau phát hành | Rescan theo advisory/database |
| Tạo SBOM từ lockfile rồi coi là SBOM image | Thiếu base OS và package cài lúc build | Tạo SBOM từ final image |
| Scan tag mutable | Report có thể không khớp artifact deploy | Scan và lưu digest |
| Scan một platform | Bỏ sót package khác ở kiến trúc còn lại | Scan từng child manifest |
| Ký image trước khi policy gate | Image chưa đạt policy vẫn có chữ ký được tin | Chỉ ký sau khi gate đạt hoặc dùng attestation thể hiện rõ trạng thái |
| Nghĩ chữ ký chứng minh image sạch CVE | Đánh đồng integrity với vulnerability status | Verify signature và scan evidence riêng |
| Verify signature nhưng không kiểm tra signer | Chấp nhận artifact từ danh tính không tin cậy | Ràng buộc issuer, identity, workflow và source |
| Deploy lại tag thay vì digest | Có thể chạy nội dung khác với artifact đã scan | Deploy theo digest |
| Rebuild khi promote production | Artifact khác staging dù cùng source | Promote cùng digest |
| Exception không hết hạn | Finding bị bỏ qua vô thời hạn | Owner, rationale và expiry bắt buộc |

## 25. Checklist điểm kiểm soát image delivery

- [ ] Source và dependency được kiểm tra trước build.
- [ ] Secret và cấu hình Dockerfile/build context được scan.
- [ ] Image được build từ builder/workflow được kiểm soát.
- [ ] Image được push và định danh bằng digest.
- [ ] SBOM được tạo từ final image và lưu cùng digest.
- [ ] Vulnerability scan bao phủ package và mọi platform mục tiêu.
- [ ] Policy gate xét severity, exploitability, fixed version và exposure.
- [ ] Exception có owner, bằng chứng và ngày hết hạn.
- [ ] Image chỉ được ký sau khi đạt gate phát hành.
- [ ] Signature verifier kiểm tra đúng digest và signer identity.
- [ ] SBOM/provenance attestation được liên kết với subject digest.
- [ ] Deployment xác minh chữ ký và policy trước khi chạy.
- [ ] Staging và production promote cùng digest.
- [ ] Report, SBOM, provenance và release record được lưu để truy vết.
- [ ] Registry inventory được rescan khi có advisory mới.

## 26. Ghi nhớ

- Vulnerability scan, SBOM, signature và provenance là các loại bằng chứng khác nhau.
- Source scan phát hiện rủi ro sớm; image scan kiểm tra package thực tế trong artifact cuối.
- SBOM liệt kê component, còn scanner đối chiếu component với CVE/advisory.
- Chữ ký gắn với digest và danh tính signer; chữ ký hợp lệ không chứng minh image không có lỗ hổng.
- Provenance mô tả nguồn và quy trình build; verifier phải kiểm tra identity và subject.
- Quét, ký, attest và deploy cần tham chiếu cùng image digest.
- Multi-platform image cần kiểm tra từng platform và manifest liên quan.
- Policy gate phải dựa vào severity, exploitability, exposure, fixed version và exception có thời hạn.
- Verify chữ ký và attestation tại deployment boundary.
- Promote cùng digest giữa staging và production để giữ nguyên artifact đã kiểm tra.
- Rescan image đang dùng khi database hoặc advisory thay đổi.

Một pipeline phân phối image đáng tin cậy tạo và lưu bằng chứng ở đúng thời điểm: kiểm tra source trước build, tạo SBOM và scan image sau build, ký digest sau khi đạt policy, rồi xác minh chữ ký và attestation trước deploy. Khi mọi bằng chứng cùng trỏ tới artifact bất biến và được kiểm tra lại trong môi trường chạy, nhóm vận hành có thể truy vết nguồn gốc, đánh giá rủi ro và ngăn image không đạt yêu cầu đi vào production.
