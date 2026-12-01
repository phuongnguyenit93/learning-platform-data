# Kiểm tra mã, phụ thuộc và artifact trong quy trình mặc định

Internal Developer Platform (IDP) giúp lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một golden path đáng tin cậy cần đưa các bước kiểm tra an toàn chuỗi cung ứng vào quy trình phát triển mặc định. Mỗi thay đổi mã nguồn có thể kéo theo thư viện bên thứ ba, công cụ build, container base image, module Infrastructure as Code (IaC) và artifact được triển khai. Nếu chỉ quét mã nguồn hoặc chỉ kiểm tra image ở cuối pipeline, nhiều rủi ro vẫn có thể đi qua các bước trung gian.

Mục tiêu của quy trình kiểm tra mặc định là phát hiện sớm thành phần không an toàn, xác minh nguồn gốc artifact và áp dụng chính sách nhất quán trước khi phần mềm được promote sang môi trường tiếp theo. Các bước kiểm tra cần chạy tự động, có kết quả dễ hiểu, có cách xử lý false positive và không tạo ra những cổng kiểm soát khó dự đoán đối với developer.

## 1. Xác định phạm vi kiểm tra từ source đến artifact

Chuỗi cung ứng phần mềm gồm nhiều thành phần và bước biến đổi. Quy trình mặc định nên kiểm tra các đầu vào có thể ảnh hưởng đến artifact cuối cùng, không chỉ file source.

| Đối tượng | Ví dụ | Rủi ro cần phát hiện |
|---|---|---|
| Source code | Application code, build script, workflow definition | Lỗ hổng, code nguy hiểm, cấu hình yếu hoặc thay đổi không được review |
| Dependency | Package, library, plugin, compiler, base image | CVE, package giả mạo, dependency bị chiếm quyền, license không phù hợp |
| Secret | API key, token, private key, password | Credential bị commit hoặc xuất hiện trong lịch sử Git |
| IaC và cấu hình | Terraform/OpenTofu, Helm, Kubernetes manifest | Public exposure, quyền quá rộng, cấu hình không an toàn |
| Build environment | Toolchain, builder image, action/plugin | Công cụ lỗi thời, nguồn không tin cậy hoặc bị thay đổi |
| Artifact | Container image, binary, package, chart | Malware, lỗ hổng, nội dung không khớp source hoặc bị thay thế |
| Provenance | Build attestation, SBOM, signature | Không xác định được ai build, từ revision nào và bằng quy trình nào |

Quy trình cần theo dõi mối liên hệ giữa source revision, dependency graph, build identity và artifact digest. Một lần quét độc lập không chứng minh artifact đang triển khai chính là artifact đã được kiểm tra; cần liên kết kết quả kiểm tra với digest bất biến.

## 2. Đặt kiểm tra an toàn vào đúng giai đoạn

Kiểm tra càng gần nơi rủi ro được đưa vào thì chi phí sửa thường càng thấp. Một pipeline có thể chia thành các lớp:

1. **Khi viết code:** IDE/editor feedback, secret detection cục bộ và lint rule.
2. **Khi tạo pull request:** diff review, SAST, secret scan, dependency review, license check và IaC scan.
3. **Khi build:** xác minh lockfile, toolchain, dependency source, build script và test.
4. **Sau khi tạo artifact:** image/package scan, SBOM generation, malware scan và kiểm tra cấu hình artifact.
5. **Trước khi publish/promote:** ký artifact hoặc attestation, xác minh provenance và policy gate.
6. **Trước khi deploy:** xác minh lại digest, chữ ký, kết quả scan còn hiệu lực và policy của environment.
7. **Sau khi phát hành:** theo dõi vulnerability mới, revoke artifact bị ảnh hưởng và tạo remediation work.

Không phải mọi phép quét đều cần chạy ở mọi giai đoạn. Có thể chạy SAST đầy đủ trên pull request và incremental scan trên commit; image scan chỉ có kết quả sau build; deployment gate xác minh kết quả gắn với đúng digest. Điều quan trọng là không để một lớp bị bỏ qua mà không có lý do được quản lý.

## 3. Thiết kế baseline kiểm tra dùng chung cho mọi service

IDP có thể cung cấp pipeline template hoặc reusable workflow để các service nhận cùng baseline. Baseline giúp nhóm không phải tự chọn và cấu hình từng công cụ từ đầu.

Một baseline ban đầu có thể gồm:

- Secret scanning trên diff và repository history theo chính sách.
- Static Application Security Testing (SAST) cho ngôn ngữ được hỗ trợ.
- Dependency/SCA scan và kiểm tra lockfile.
- License policy cho dependency trực tiếp và bắc cầu.
- IaC và Kubernetes configuration scanning.
- Container/base image scanning nếu service đóng gói image.
- Unit/integration test và build validation.
- SBOM generation cho artifact phát hành.
- Provenance/attestation và signature theo trust policy.
- Policy evaluation trước khi publish hoặc deploy.

Baseline cần có phiên bản, owner và lịch cập nhật. Khi công cụ hoặc rule thay đổi, IDP nên công bố thay đổi, kiểm thử với service đại diện và hỗ trợ migration. Không nên âm thầm thay rule khiến hàng loạt pipeline bất ngờ bị chặn.

## 4. Kiểm tra source code bằng SAST

Static Application Security Testing (SAST) phân tích mã nguồn hoặc biểu diễn trung gian mà không cần chạy ứng dụng theo luồng production. Công cụ có thể phát hiện các mẫu như injection, xử lý dữ liệu không an toàn, xác thực yếu, deserialization nguy hiểm hoặc sử dụng API mật mã sai.

SAST nên được cấu hình theo ngôn ngữ và framework của service. Một rule chung có thể không hiểu context của framework hoặc tạo nhiều cảnh báo sai. Nên ưu tiên:

- Quét diff để phản hồi nhanh trên pull request.
- Quét đầy đủ theo lịch hoặc trên branch chính để tìm vấn đề tồn tại lâu.
- Gắn finding với file, dòng, rule ID, severity và đường dữ liệu nếu công cụ hỗ trợ.
- Phân loại finding theo exploitability và mức độ ảnh hưởng.
- Chặn merge đối với lỗi nghiêm trọng có độ tin cậy cao theo policy.
- Tạo remediation guidance và ví dụ sửa lỗi.

SAST không thay thế code review, test động hoặc threat modeling. Công cụ chỉ phân tích những mẫu mà rule và engine có thể nhận biết; không phát hiện được mọi lỗi logic hoặc thiết kế.

## 5. Kiểm tra secret và credential bị lộ

Secret scanning tìm chuỗi có hình dạng hoặc entropy giống credential như API token, private key, password và cloud access key. Kiểm tra nên chạy trên diff trước khi merge và có thể quét toàn bộ repository để phát hiện secret cũ.

Khi phát hiện secret:

1. Xác định loại credential, owner và hệ thống đích.
2. Không in giá trị đầy đủ vào log hoặc comment công khai.
3. Chặn merge hoặc phát hành theo mức độ và chính sách.
4. Thu hồi/rotate credential ở hệ thống đích; xóa khỏi code không làm credential cũ mất hiệu lực.
5. Kiểm tra Git history, build log, artifact và cache có thể chứa bản sao.
6. Ghi incident hoặc remediation record và xác minh credential cũ không còn dùng được.

Secret scan có thể có false positive, ví dụ test fixture hoặc chuỗi giả. Exception cần gắn với finding cụ thể, lý do và thời hạn; không tắt scanner toàn repository. Với secret hợp lệ cho test, dùng giá trị giả hoặc secret manager injection trong môi trường test.

## 6. Phân tích dependency bằng SCA

Software Composition Analysis (SCA) xác định thư viện và thành phần bên thứ ba, sau đó đối chiếu với vulnerability database, advisory và license policy. SCA cần bao gồm dependency trực tiếp và dependency bắc cầu (transitive), vì lỗ hổng thường nằm ở thư viện mà developer không khai báo trực tiếp.

Kết quả cần cung cấp:

- Package name, ecosystem, version và nguồn registry.
- Dependency path từ package gốc đến thành phần bị ảnh hưởng.
- CVE/advisory hoặc mã định danh tương ứng.
- Severity, trạng thái exploitability và phiên bản đã sửa.
- Package có được sử dụng trong artifact/runtime hay chỉ là dependency build/test.
- Hướng nâng cấp hoặc mitigation.

Không nên chỉ dựa vào điểm CVSS để quyết định. Cần kết hợp khả năng khai thác, exposure, chức năng có sử dụng đoạn code dễ tổn thương, service criticality và khả năng cập nhật. Một CVE nghiêm trọng trong package không được tải vào artifact có thể có rủi ro khác với lỗ hổng có thể khai thác từ endpoint public.

## 7. Bảo đảm dependency có thể tái lập

Dependency resolution không ổn định có thể khiến hai lần build cùng commit tạo ra artifact khác nhau. Lockfile ghi lại phiên bản đã giải quyết và checksum/integrity metadata khi ecosystem hỗ trợ.

Các quy tắc:

- Commit lockfile vào repository cho ứng dụng cần build tái lập.
- Dùng package manager và version được chuẩn hóa trong toolchain.
- Xác minh checksum/integrity của package tải về.
- Pin action, plugin, base image và module quan trọng theo version hoặc digest.
- Hạn chế dependency từ registry không được phê duyệt.
- Theo dõi thay đổi lockfile như thay đổi mã có thể ảnh hưởng bảo mật.
- Dùng cache theo trust domain và không để cache không tin cậy ghi đè artifact đã xác minh.

Pin version giúp tránh thay đổi ngoài dự kiến nhưng không tự bảo đảm dependency an toàn. Một version được pin vẫn có thể chứa lỗ hổng; cần cập nhật có kiểm soát và quét lại định kỳ.

## 8. Kiểm tra nguồn và tính hợp lệ của package

Dependency có thể bị thay thế, chiếm quyền hoặc phát hành từ namespace giả mạo. Quy trình nên xác minh nguồn package, checksum, publisher metadata và provenance nếu hệ sinh thái cung cấp.

Những dấu hiệu cần xem xét:

- Package mới xuất hiện trong lockfile mà không có lý do rõ ràng.
- Dependency đổi sang registry hoặc namespace khác.
- Package name gần giống package phổ biến (typosquatting).
- Version vừa phát hành có hành vi hoặc metadata bất thường.
- Maintainer, publisher hoặc signing identity thay đổi đáng kể.
- Dependency không còn được duy trì hoặc bị đánh dấu deprecated/compromised.

Private registry hoặc proxy có thể giúp kiểm soát nguồn và cache package, nhưng cũng trở thành dependency quan trọng. Cần bảo vệ quyền publish, kiểm tra upstream và có quy trình quarantine package nghi ngờ bị xâm nhập.

## 9. Áp dụng license compliance cho dependency

License của dependency ảnh hưởng đến cách phân phối, sửa đổi và kết hợp phần mềm. License check nên bao gồm dependency trực tiếp và bắc cầu, đồng thời đối chiếu với chính sách pháp lý của tổ chức.

Một quy trình hữu ích:

- Nhận diện license expression và nguồn dữ liệu.
- Phân loại license theo policy nội bộ: allowed, restricted, review-required hoặc prohibited.
- Phát hiện package không khai báo license hoặc có metadata không rõ.
- Tạo danh sách dependency cần legal review.
- Lưu kết quả theo artifact digest/release.
- Yêu cầu phê duyệt khi thêm dependency thuộc nhóm hạn chế.

Không nên tự kết luận tính tương thích pháp lý chỉ từ tên license. License expression, cách sử dụng, phân phối và nghĩa vụ notice/source có thể cần chuyên gia pháp lý đánh giá. Công cụ cung cấp tín hiệu và bằng chứng để review, không thay thế quyết định pháp lý.

## 10. Quét IaC và cấu hình triển khai

Infrastructure as Code và manifest triển khai có thể tạo ra quyền hoặc bề mặt tấn công lớn. IaC scan và configuration policy giúp phát hiện cấu hình không an toàn trước khi apply.

Ví dụ kiểm tra:

- Storage bucket hoặc database vô tình public.
- Security group mở cổng quản trị cho toàn Internet.
- IAM role có wildcard action/resource không cần thiết.
- Kubernetes workload chạy privileged hoặc dùng host namespace không phù hợp.
- Container chạy root hoặc thiếu resource limit.
- Secret được nhúng trực tiếp trong manifest hoặc values file.
- TLS bị tắt hoặc dùng cấu hình yếu.
- Logging, backup, encryption at rest hoặc network policy bị thiếu.

Kết quả scan cần gắn với file, resource address, rule và giá trị cấu hình. Với IaC plan, có thể áp dụng policy trên thay đổi dự kiến để đánh giá resource sẽ được tạo hoặc sửa. Cần kiểm tra cả source configuration và plan vì module hoặc biến có thể làm thay đổi kết quả cuối.

## 11. Kiểm tra container image và base image

Nếu service được đóng gói thành container, pipeline nên quét image sau khi build. Image scan cần phân tích OS packages, language packages, binary và metadata có thể nhận diện.

Các bước thường dùng:

1. Xác định base image và digest.
2. Quét OS package và application dependency.
3. Kiểm tra image configuration như user, exposed port, entrypoint và layer.
4. Phát hiện secret hoặc file không cần thiết trong image.
5. Kiểm tra malware hoặc dấu hiệu artifact bất thường nếu công cụ hỗ trợ.
6. Tạo SBOM gắn với image digest.
7. Đánh giá policy theo severity, exploitability và environment đích.

Base image nên lấy từ nguồn được phê duyệt, dùng digest hoặc version đã pin và có lịch cập nhật. Image nhỏ hơn thường giảm attack surface nhưng không tự động an toàn; cần đánh giá package thực tế và khả năng vá lỗi.

## 12. Sinh và lưu SBOM cho artifact

Software Bill of Materials (SBOM) là danh mục thành phần phần mềm trong một artifact. SBOM giúp biết artifact chứa package nào, version nào và quan hệ dependency ra sao.

SBOM nên:

- Được tạo từ build hoặc artifact đã xác định, không chỉ từ source tree nếu artifact có thể chứa thành phần được thêm trong build.
- Dùng định dạng chuẩn được hệ thống tiêu thụ hỗ trợ, như SPDX hoặc CycloneDX.
- Gắn với artifact digest, builder, source revision và thời điểm tạo.
- Được lưu cùng release metadata hoặc registry reference.
- Có thể tra cứu khi vulnerability advisory mới được công bố.
- Được cập nhật khi artifact được build lại hoặc dependency thay đổi.

SBOM không phải chứng nhận an toàn. Nó có thể thiếu thành phần, sai phiên bản hoặc không phản ánh nội dung thực tế nếu quá trình sinh không đáng tin. Cần kiểm tra tính đầy đủ và liên kết SBOM với digest artifact.

## 13. Tạo provenance và attest build

Provenance mô tả cách artifact được tạo ra: source repository/revision, builder identity, workflow, tham số build và dependency liên quan. Attestation đóng gói tuyên bố này dưới dạng có thể xác minh và có thể được ký.

Một provenance hữu ích thường trả lời:

- Artifact digest nào được tạo?
- Source repository và commit SHA nào là đầu vào?
- Builder identity và build service nào thực thi?
- Workflow definition và toolchain version nào được sử dụng?
- Build chạy trên ref/branch/event nào?
- Các tham số và dependency quan trọng là gì?
- Kết quả kiểm tra nào đã hoàn tất?

Attestation cần được tạo bởi builder hoặc service được tin cậy, không nhận nội dung tùy ý từ source code rồi tự ký mà không xác minh. Nếu build runner bị xâm nhập, provenance do runner đó tự khai có thể không đáng tin; cần bảo vệ builder identity, signing service và execution environment.

## 14. Ký artifact và xác minh chữ ký

Artifact signing giúp phát hiện nội dung bị thay đổi và xác minh danh tính ký. Có thể ký container image, package, binary hoặc attestation theo công cụ và registry được chọn.

Các nguyên tắc:

- Ký digest bất biến, không chỉ ký tag có thể thay đổi.
- Giữ private signing key trong KMS/HSM hoặc signing service được bảo vệ.
- Dùng workload identity để yêu cầu ký, giới hạn repository, workflow và artifact scope.
- Lưu signature và certificate/identity material cần thiết để xác minh.
- Kiểm tra issuer, subject, timestamp, digest và trust policy.
- Có quy trình xoay vòng key, thu hồi trust và quarantine artifact bị phát hiện không an toàn.

Chữ ký hợp lệ chứng minh artifact khớp với nội dung được ký và danh tính ký theo trust model; nó không chứng minh code không có lỗ hổng. Vì vậy, signing phải kết hợp với provenance và scan policy.

## 15. Xây dựng policy gate theo mức rủi ro

Policy gate quyết định pipeline có được tiếp tục hay không dựa trên kết quả kiểm tra và bối cảnh triển khai. Không nên dùng một ngưỡng giống nhau cho mọi finding, service và environment.

Một policy có thể xét:

- Severity và exploitability của vulnerability.
- Artifact có chứa package bị ảnh hưởng hay không.
- Dependency có được tải vào runtime hay chỉ dùng trong test/build.
- Service tier và mức độ exposure.
- Environment đích: development, staging hay production.
- Có bản vá hoặc mitigation khả dụng không.
- Finding mới phát sinh từ thay đổi hiện tại hay đã tồn tại trước đó.
- Có exception được phê duyệt và còn hiệu lực không.

Ví dụ, pipeline có thể cho phép finding mức thấp trong development nhưng yêu cầu remediation trước production; vulnerability nghiêm trọng có exploit đang được khai thác có thể chặn promotion ở mọi môi trường. Ngưỡng phải được tổ chức định nghĩa và công bố rõ.

## 16. Phân biệt lỗi chặn merge, chặn release và cảnh báo

Nếu mọi finding đều chặn merge, developer có thể tìm cách bỏ qua scanner hoặc giảm tin cậy vào pipeline. Nếu không có finding nào chặn, kiểm tra trở thành báo cáo hình thức.

Có thể chia kết quả:

| Kết quả | Hành vi pipeline | Ví dụ |
|---|---|---|
| Block | Dừng bước hoặc không cho promote | Secret thật bị phát hiện; artifact signature sai; policy cấm rõ ràng |
| Require approval | Tạm dừng đến khi người có thẩm quyền quyết định | License cần legal review; vulnerability cao có mitigation được đề xuất |
| Warn | Cho tiếp tục nhưng tạo finding/remediation task | Issue mức thấp chưa vượt ngưỡng policy |
| Informational | Lưu kết quả để theo dõi | Metadata hoặc cải tiến không bắt buộc |

Block cần có lý do, rule ID, bằng chứng và hướng xử lý. Nếu pipeline bị chặn do dependency có bản vá, nên nêu version được khuyến nghị hoặc cách cập nhật lockfile. Nếu lỗi do scanner unavailable, cần policy riêng về fail-open/fail-closed theo loại kiểm tra; không tự động coi “không quét được” là “đã an toàn”.

## 17. Quản lý false positive và exception có thời hạn

Scanner có thể báo false positive do code path không reachable, package không được sử dụng hoặc rule không hiểu framework. Exception giúp xử lý finding cụ thể mà không tắt toàn bộ kiểm tra.

Một exception cần có:

- Finding ID, rule ID và artifact/repository scope.
- Lý do kỹ thuật và bằng chứng đánh giá.
- Người yêu cầu, người phê duyệt và owner remediation.
- Môi trường hoặc release được áp dụng.
- Ngày hết hạn và điều kiện xem xét lại.
- Mitigation hoặc kiểm soát bù nếu có.

Exception không nên áp dụng wildcard cho mọi repository hoặc mọi version package. Khi artifact mới được build, finding cần được đánh giá lại vì code, dependency hoặc exposure có thể thay đổi. Exception hết hạn phải làm pipeline quay lại policy mặc định.

## 18. Theo dõi vulnerability mới sau khi phát hành

Một artifact sạch tại thời điểm build có thể trở nên rủi ro khi advisory mới được công bố. Vì vậy, SCA và image scan cần liên kết SBOM với inventory artifact đã phát hành.

Quy trình theo dõi:

1. Nhận advisory mới từ nguồn vulnerability đáng tin cậy.
2. Tìm SBOM/artifact inventory có package và version bị ảnh hưởng.
3. Xác định service, environment, deployment và owner liên quan.
4. Đánh giá exploitability, exposure và mitigation.
5. Tạo remediation task hoặc incident theo mức độ.
6. Build artifact mới, quét lại, ký và promote theo pipeline.
7. Xác minh phiên bản cũ đã được thay thế hoặc quarantine.

Không nên chỉ quét dependency trong pull request rồi bỏ qua các image đang chạy. Cần biết artifact nào thực sự được deploy và ở môi trường nào để ưu tiên xử lý.

## 19. Xác minh lại artifact trước khi deploy

Giữa lúc build và deploy có thể có khoảng thời gian dài. Vulnerability advisory, trust policy hoặc trạng thái artifact có thể thay đổi. Deployer cần xác minh lại artifact được tham chiếu trước khi áp dụng.

Các kiểm tra nên gồm:

- Digest khớp release record và artifact registry.
- Signature và provenance hợp lệ theo trust root hiện tại.
- Source revision và builder nằm trong allowlist.
- Scan result gắn đúng digest và còn trong thời hạn policy.
- Không có revoke/quarantine record mới.
- SBOM tồn tại và đạt yêu cầu.
- Environment policy cho phép artifact và service tier tương ứng.
- Approval gắn đúng artifact digest, target và cấu hình triển khai.

Không deploy bằng tag mutable nếu có thể bị ghi đè. Nếu image tag `stable` trỏ sang digest khác sau approval, hệ thống phải phát hiện và từ chối thay đổi không được duyệt.

## 20. Tích hợp kết quả kiểm tra vào developer experience

Security check là một phần của golden path. Developer cần hiểu điều gì bị phát hiện, mức độ, nơi xuất hiện và cách sửa. Một pipeline chỉ trả “security scan failed” tạo ra chi phí điều tra không cần thiết.

Kết quả nên hiển thị:

- Tên scanner, phiên bản rule set và thời điểm scan.
- File/package/image layer hoặc resource bị ảnh hưởng.
- Severity, advisory và mô tả tác động.
- Dependency path hoặc đoạn code liên quan.
- Phiên bản đã sửa, mitigation hoặc tài liệu hướng dẫn.
- Finding mới hay đã tồn tại từ trước.
- Policy gate đã áp dụng và lý do quyết định.
- Exception hiện có, owner và ngày hết hạn nếu có.

IDP có thể gom finding vào trang service catalog hoặc developer portal, liên kết với repository, artifact digest, release và deployment. Không nên buộc developer tìm kết quả rời rạc trong nhiều công cụ mà không có correlation ID.

## 21. Quản lý scanner, rule và pipeline template

Scanner cũng là dependency của chuỗi cung ứng. Phiên bản công cụ, rule database, plugin và action cần được quản lý như các thành phần phần mềm khác.

Các nguyên tắc:

- Pin version hoặc digest của scanner image/action quan trọng.
- Cập nhật vulnerability database và rule set theo lịch.
- Kiểm thử phiên bản scanner mới trên repository đại diện.
- Ghi scanner version và policy version trong kết quả.
- Bảo vệ pipeline template và reusable workflow bằng review.
- Không cho repository không tin cậy thay thế bước scan bắt buộc bằng script riêng.
- Theo dõi scanner outage, timeout và coverage.

Nếu scanner không hoạt động, cần quyết định theo mức rủi ro. Secret scan hoặc signature verification cho production có thể yêu cầu fail-closed; một kiểm tra thông tin không critical có thể cho phép tiếp tục với trạng thái degraded và remediation rõ ràng. Mọi quyết định bypass phải có owner, lý do và thời hạn.

## 22. Ví dụ pipeline mặc định

Pipeline minh họa dưới đây thể hiện các lớp kiểm tra. Đây là YAML khái niệm, cần chuyển thành cú pháp của CI provider thực tế.

```yaml
stages:
  - validate
  - security-source
  - build
  - security-artifact
  - attest
  - publish

validate:
  run:
    - format-check
    - unit-tests
    - lockfile-validation

security-source:
  run:
    - secret-scan
    - sast-scan
    - dependency-scan
    - license-policy-check
    - iac-config-scan
  policy:
    block_on:
      - confirmed_secret
      - critical_exploitable_vulnerability
      - prohibited_license

build:
  run:
    - build-from-locked-dependencies
    - publish-candidate-by-digest

security-artifact:
  run:
    - container-or-package-scan
    - generate-sbom
    - verify-artifact-content

attest:
  run:
    - create-provenance
    - sign-artifact-digest

publish:
  run:
    - verify-policy-result
    - publish-release-metadata
```

Trong môi trường thực tế, các bước cần được thực thi trên runner và identity phù hợp. Kết quả kiểm tra phải liên kết với commit và digest. Job publish chỉ được công bố artifact release khi các gate bắt buộc hoàn tất; deploy workflow xác minh lại signature, provenance và policy theo environment.

## 23. Ví dụ: phát hiện dependency dễ bị khai thác

Một developer cập nhật service `orders-api` và thêm một thư viện xử lý dữ liệu. Pull request pipeline kiểm tra lockfile, phát hiện thư viện mới kéo theo một dependency bắc cầu có advisory mức nghiêm trọng. SCA xác định dependency path, version bị ảnh hưởng và phiên bản đã sửa.

Policy của tổ chức chặn merge khi vulnerability có mức độ nghiêm trọng và exploitability vượt ngưỡng đã công bố. Portal hiển thị package, đường dependency, advisory và lệnh cập nhật. Developer nâng version thư viện gốc, cập nhật lockfile và chạy lại pipeline. SCA xác nhận dependency bắc cầu đã chuyển sang version được vá.

Sau khi build, image scan kiểm tra lại nội dung artifact. Pipeline tạo SBOM gắn với digest, provenance từ builder identity và signature. Khi deploy, hệ thống xác minh đúng digest đã qua gate. Nếu một advisory mới được công bố sau đó, inventory SBOM giúp xác định release `orders-api` nào bị ảnh hưởng và tạo remediation cho đúng owner.

## 24. Đo độ bao phủ và hiệu quả của kiểm tra mặc định

Không nên chỉ đo số lần scanner chạy. Cần biết các service có được bảo vệ đầy đủ không và finding được xử lý ra sao.

Các chỉ số hữu ích:

- Tỷ lệ repository áp dụng pipeline baseline hiện hành.
- Tỷ lệ build artifact có SBOM, provenance và signature hợp lệ.
- Tỷ lệ artifact được deploy có kết quả scan gắn đúng digest.
- Số secret thật được phát hiện và thời gian từ phát hiện đến revoke.
- Số vulnerability theo severity, exploitability và tuổi finding.
- Mean time to remediate (MTTR) theo loại finding.
- Tỷ lệ finding false positive hoặc exception còn hiệu lực.
- Tỷ lệ dependency có lockfile và nguồn registry được phê duyệt.
- Tỷ lệ IaC/image scan coverage theo service tier.
- Số pipeline bị suy giảm do scanner unavailable hoặc policy misconfiguration.
- Tỷ lệ artifact bị quarantine/revoke sau khi phát hiện rủi ro mới.

Coverage cao không đồng nghĩa chất lượng cao nếu scanner cấu hình yếu hoặc exception tràn lan. Cần review chất lượng rule, thời gian xử lý và số finding tái xuất hiện.

## 25. Quản lý chi phí và thời gian pipeline

Kiểm tra bảo mật làm tăng thời gian pipeline và tiêu thụ compute. Cần đặt scanner vào đúng giai đoạn và tránh quét lặp không cần thiết.

Các cách tối ưu:

- Quét diff trên pull request và full scan theo lịch/branch chính.
- Cache vulnerability database và package metadata an toàn.
- Chạy các scanner độc lập song song sau khi source đã được checkout.
- Chỉ chạy image scan khi artifact được build hoặc thay đổi digest.
- Dùng incremental scan nếu công cụ bảo đảm coverage và policy cho phép.
- Ưu tiên kiểm tra nhanh trước feedback loop, kiểm tra sâu trước release.
- Theo dõi p50/p95 thời gian từng scanner và tỷ lệ timeout.

Không nên bỏ một kiểm tra quan trọng chỉ để giảm vài phút pipeline. Thay vào đó, xác định scanner chậm, tối ưu cache, cấu hình rule hoặc phân bổ runner. Nếu cần bỏ qua tạm thời, phải ghi exception có phạm vi và thời hạn.

## 26. Xử lý lỗi scanner và dữ liệu kiểm tra không đầy đủ

Scanner có thể timeout, không tải được advisory database, không hỗ trợ ngôn ngữ hoặc trả kết quả không đầy đủ. Trạng thái này cần khác với kết quả “không tìm thấy vấn đề”.

Một mô hình kết quả:

| Trạng thái | Ý nghĩa | Hành vi đề xuất |
|---|---|---|
| Passed | Scan hoàn tất và không vi phạm policy | Cho tiếp tục theo pipeline |
| Findings | Có finding cần xử lý hoặc review | Áp dụng block/warn/approval theo policy |
| Incomplete | Scan không bao phủ đủ file/package hoặc dữ liệu thiếu | Không coi là sạch; yêu cầu chạy lại hoặc approval theo risk |
| Unavailable | Scanner/service không hoạt động | Fail-closed cho gate critical; degraded có kiểm soát cho gate khác |
| Error | Cấu hình hoặc execution lỗi | Dừng bước liên quan và báo owner sửa pipeline |

Không chuyển trạng thái `Unavailable` thành `Passed` chỉ để pipeline xanh. Dashboard cần thể hiện coverage và scanner health để nhóm nền tảng biết service nào đang thiếu kiểm tra.

## 27. Quản lý exception và remediation theo vòng đời

Finding không được xử lý có thể tồn tại qua nhiều release. IDP nên tạo remediation record có owner, deadline và liên kết đến repository/artifact.

Một vòng đời:

1. Scanner tạo finding với ID ổn định.
2. IDP liên kết finding với service owner và release bị ảnh hưởng.
3. Policy xác định severity, deadline và hành động cần thiết.
4. Developer sửa dependency/code/config hoặc đề xuất exception.
5. Approver review exception và mitigation.
6. Pipeline quét lại, xác nhận finding đã được khắc phục.
7. IDP đóng remediation record và giữ lịch sử.

Nếu finding vẫn còn trong artifact đã deploy, sửa source không tự làm release hiện tại an toàn. Cần build artifact mới, promote và xác minh runtime đã chuyển sang digest mới.

## 28. Mẫu rà soát pipeline kiểm tra chuỗi cung ứng

Trước khi công bố pipeline baseline cho một service, nhóm nền tảng có thể dùng checklist:

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Source | SAST và secret scan chạy ở giai đoạn nào, bao phủ những nhánh nào? |
| Dependency | SCA bao gồm dependency trực tiếp/bắc cầu và lockfile không? |
| Package source | Registry, namespace, checksum và publisher có được xác minh không? |
| License | License policy và luồng legal review được định nghĩa thế nào? |
| IaC/config | Manifest, module và plan được quét theo policy nào? |
| Container | Base image, OS package, application package và image config được kiểm tra ra sao? |
| SBOM | SBOM được tạo từ artifact nào, định dạng gì và gắn với digest thế nào? |
| Provenance | Source, builder, workflow và toolchain có thể xác minh không? |
| Signature | Ai ký, key được bảo vệ ra sao và deploy xác minh thế nào? |
| Policy gate | Finding nào block, warn hoặc cần approval? |
| Exception | Có owner, lý do, scope và expiry không? |
| Deployment | Digest, scan result và approval có được xác minh lại trước deploy không? |
| Monitoring | Advisory mới có thể tìm được artifact và service bị ảnh hưởng không? |
| Developer UX | Finding có hướng dẫn sửa và liên kết đến service owner không? |
| Scanner health | Unavailable/incomplete được phân biệt với Passed không? |
| Metrics | Coverage, MTTR, exception và pipeline latency được đo thế nào? |

Kiểm tra mã, phụ thuộc và artifact trong quy trình mặc định giúp an toàn chuỗi cung ứng trở thành một phần tự nhiên của đường đi phát triển. Khi source, dependency, cấu hình, artifact và provenance được kiểm tra theo policy có phiên bản, kết quả gắn với digest bất biến và developer nhận hướng dẫn khắc phục rõ ràng, IDP có thể giảm rủi ro trước khi phát hành mà vẫn duy trì được tốc độ và tính nhất quán giữa các nhóm.
