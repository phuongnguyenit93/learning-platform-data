# Thành phần hết vòng đời (End-of-life component)

Thành phần hết vòng đời (End-of-life, EOL) là phần mềm, thư viện, nền tảng, thiết bị hoặc dịch vụ đã tới mốc kết thúc hỗ trợ theo chính sách của nhà cung cấp hoặc tổ chức. Tùy sản phẩm, nhà cung cấp có thể ngừng phát hành bản vá bảo mật, sửa lỗi, cập nhật tương thích, hỗ trợ kỹ thuật hoặc cung cấp dịch vụ. Một số sản phẩm có giai đoạn hỗ trợ mở rộng trả phí; một số khác vẫn chạy nhưng không còn được duy trì.

Thành phần EOL tạo ra rủi ro cho chuỗi cung ứng vì tổ chức tiếp tục phụ thuộc vào mã nguồn, runtime, hệ điều hành, image, package, firmware hoặc dịch vụ mà không còn nhận được biện pháp khắc phục từ nguồn hỗ trợ chính thức. Lỗ hổng mới được phát hiện có thể không có bản vá; dependency cũ có thể không tương thích với công cụ bảo mật mới; và nhà cung cấp có thể ngừng cung cấp advisory hoặc hỗ trợ sự cố. Tuy nhiên, EOL không tự động có nghĩa thành phần đang bị khai thác hoặc chứa lỗ hổng đã biết. Rủi ro cần được đánh giá theo mức phơi nhiễm, chức năng, dữ liệu, exploitability, khả năng thay thế và các kiểm soát còn hiệu lực.

Quản lý thành phần EOL cần bắt đầu từ việc phát hiện toàn bộ thành phần trực tiếp và bắc cầu, xác minh trạng thái hỗ trợ từ nguồn đáng tin, liên kết component với workload và owner, đánh giá đường tấn công, lập kế hoạch nâng cấp hoặc thay thế, kiểm soát ngoại lệ và theo dõi cho tới khi loại bỏ. Bài học này tập trung vào việc nhận diện và giảm bề mặt tấn công do thành phần hết vòng đời trong phần mềm, hạ tầng, cloud, container, thiết bị và dịch vụ bên thứ ba.

## 1. EOL, EOS và các mốc vòng đời

Nhà cung cấp dùng các thuật ngữ và mốc vòng đời khác nhau. Cần đọc định nghĩa trong chính sách hỗ trợ của từng sản phẩm thay vì giả định mọi nhãn có cùng ý nghĩa.

| Thuật ngữ | Ý nghĩa thường gặp | Tác động cần xác minh |
|---|---|---|
| End of Life (EOL) | Sản phẩm kết thúc vòng đời hỗ trợ | Có thể ngừng bảo trì hoặc hỗ trợ |
| End of Support (EOS) | Kết thúc hỗ trợ kỹ thuật hoặc bảo trì | Có thể không còn hỗ trợ chính thức |
| End of Security Updates | Ngừng phát hành bản cập nhật bảo mật | Lỗ hổng mới có thể không được vá |
| End of Maintenance | Ngừng sửa lỗi và cập nhật định kỳ | Lỗi mới có thể không được khắc phục |
| End of Sale (EOSale) | Ngừng bán hoặc cấp license mới | Không nhất thiết đã ngừng hỗ trợ |
| Extended Support | Giai đoạn hỗ trợ mở rộng | Có điều kiện, chi phí và phạm vi riêng |
| Deprecated | Khuyến nghị ngừng dùng hoặc chuẩn bị loại bỏ | Có thể vẫn được hỗ trợ trong một thời gian |
| Archived / Unmaintained | Dự án hoặc package không còn được duy trì | Không có cam kết sửa lỗi hoặc phát hành mới |

Phân biệt ngày ngừng bán với ngày ngừng cập nhật bảo mật. Một sản phẩm có thể không còn được bán nhưng vẫn được hỗ trợ; ngược lại, một package mã nguồn mở có thể không có ngày EOL chính thức nhưng maintainer đã ngừng hoạt động.

## 2. Vì sao thành phần EOL mở rộng attack surface?

Thành phần hết hỗ trợ có thể trở thành điểm yếu trong đường tấn công vì tổ chức khó khắc phục lỗ hổng hoặc nhận hỗ trợ khi có sự cố.

Các rủi ro thường gặp:

- Lỗ hổng mới được công bố nhưng không có bản vá chính thức.
- Package không được duy trì chứa dependency dễ bị tấn công hoặc bị chiếm namespace.
- Runtime cũ không hỗ trợ cơ chế bảo mật hoặc giao thức mới.
- Hệ điều hành không còn nhận security update.
- Container base image chứa thư viện lỗi thời và CVE đã biết.
- Firmware hoặc thiết bị không thể cập nhật an toàn.
- Phiên bản database hoặc middleware cũ không được nhà cung cấp hỗ trợ.
- Dịch vụ cloud hoặc API version bị ngừng hỗ trợ.
- Công cụ build cũ không tạo được artifact có provenance hoặc chữ ký phù hợp.
- Không còn advisory, tài liệu hoặc hỗ trợ điều tra từ vendor.
- Tổ chức duy trì ngoại lệ lâu dài mà không có owner và ngày kết thúc.
- Thành phần EOL bị bỏ sót trong SBOM hoặc inventory nên không được ưu tiên.

EOL làm giảm khả năng khắc phục và tăng độ bất định. Mức rủi ro thực tế còn phụ thuộc component có được expose ra mạng, có xử lý dữ liệu không tin cậy, có quyền cao hay nằm trên đường build/deploy quan trọng hay không.

## 3. Phạm vi thành phần cần theo dõi

Không chỉ ứng dụng production mới có rủi ro EOL. Cần kiểm kê toàn bộ thành phần có ảnh hưởng tới việc phát triển, build, phân phối, vận hành hoặc khôi phục hệ thống.

Các nhóm chính:

- **Application dependencies:** thư viện trực tiếp và transitive, framework, SDK, plugin.
- **Language runtime:** JDK, .NET, Node.js, Python, PHP, Ruby, Go toolchain và runtime tương ứng.
- **Operating system:** server OS, desktop OS, appliance OS và Linux distribution.
- **Container:** base image, runtime, sidecar, init image và image của agent.
- **Build and CI/CD:** compiler, build tool, runner image, action/plugin, artifact repository.
- **Infrastructure:** database, message broker, web server, reverse proxy, cache và storage engine.
- **Cloud service:** API version, managed runtime, agent và service tier.
- **Kubernetes ecosystem:** cluster version, node image, ingress, CNI, CSI, operator và Helm chart.
- **Firmware and hardware:** router, firewall, switch, hypervisor, BMC, IoT và thiết bị chuyên dụng.
- **Third-party product:** commercial software, SaaS connector, security agent và integration platform.
- **Developer tooling:** IDE plugin, package manager, local runtime và signing utility.

Thành phần trong môi trường build hoặc quản trị có thể có quyền cao dù không chạy trực tiếp trong production. Đưa chúng vào inventory để tránh tạo điểm mù trong chuỗi cung ứng.

## 4. Xác định trạng thái hỗ trợ đáng tin cậy

Không suy ra EOL chỉ từ số phiên bản hoặc kết quả tìm kiếm. Cần ghi nhận nguồn và thời điểm xác minh.

Nguồn nên ưu tiên:

1. Lifecycle/support policy chính thức của vendor.
2. Security advisory hoặc release announcement của maintainer.
3. Repository chính thức và release metadata.
4. Package registry hoặc distribution support matrix.
5. Hợp đồng hỗ trợ, subscription và thông báo trực tiếp từ vendor.
6. SBOM, scanner hoặc inventory tool như tín hiệu phát hiện ban đầu.

Với package mã nguồn mở, kiểm tra release gần nhất, maintainer activity, repository archived status, issue/security policy và thông báo từ ecosystem. Không dùng số ngày kể từ lần phát hành cuối làm bằng chứng duy nhất: package ổn định có thể ít cần release, còn dự án hoạt động có thể vẫn không hỗ trợ nhánh đang dùng.

Ghi lại:

- Product và component name.
- Vendor hoặc maintainer.
- Phiên bản và edition.
- Mốc EOL/EOS hoặc support window.
- Phạm vi hỗ trợ còn lại.
- URL hoặc tài liệu nguồn chính thức.
- Ngày xác minh và người xác minh.
- Hợp đồng hoặc extended support nếu có.
- Mức độ tin cậy và điểm chưa rõ.

## 5. Inventory và dependency graph

Inventory cần liên kết component với nơi sử dụng và đường phụ thuộc. Một package có thể được dùng trong nhiều ứng dụng; một ứng dụng có thể phụ thuộc vào nhiều runtime và base image.

Nguồn dữ liệu:

- SBOM của build artifact.
- Package manager lockfile và manifest.
- Container image metadata và digest.
- Host inventory, endpoint management và CMDB.
- Cloud asset inventory và service catalog.
- Kubernetes workload, node image và operator catalog.
- CI/CD runner, build image và pipeline definition.
- Firmware inventory và device management.
- Vendor contract và subscription register.
- Vulnerability scanner và endpoint detection inventory.

Trường inventory nên gồm:

| Trường | Nội dung |
|---|---|
| Component ID | Định danh ổn định |
| Name / ecosystem | Tên package, product hoặc service |
| Vendor / maintainer | Nhà cung cấp hoặc maintainer |
| Version / edition | Phiên bản và edition đang dùng |
| Component type | Library, runtime, OS, image, firmware, SaaS |
| Direct / transitive | Phụ thuộc trực tiếp hay bắc cầu |
| EOL / EOS date | Mốc kết thúc hỗ trợ đã xác minh |
| Support status | Supported, extended, EOL, unknown |
| Workload / asset | Ứng dụng, host, image, device hoặc service |
| Environment | Production, staging, development, recovery |
| Exposure | Public, internal, isolated hoặc offline |
| Data / privilege | Dữ liệu và quyền component có thể truy cập |
| Owner | Nhóm chịu trách nhiệm |
| Dependency path | Chuỗi phụ thuộc hoặc parent component |
| Replacement | Phiên bản hoặc sản phẩm thay thế |
| Exception | Mã ngoại lệ và expiry |
| Evidence date | Ngày cập nhật bằng chứng |

Không lưu credential hoặc dữ liệu nhạy cảm trong inventory. Dùng component identifier, version, digest và asset reference.

### 5.1. Direct và transitive dependency

Dependency trực tiếp được khai báo bởi ứng dụng. Dependency bắc cầu được kéo vào thông qua dependency khác. Một package EOL có thể không xuất hiện trong manifest cấp cao nhưng vẫn nằm trong dependency tree.

Cần phân tích:

- Dependency path và parent package.
- Version được resolve thực tế từ lockfile.
- Platform-specific hoặc optional dependency.
- Dependency được vendored hoặc đóng gói sẵn.
- Library được copy trực tiếp vào source tree.
- Dependency chỉ dùng ở build/test hay có mặt trong runtime.
- Version khác nhau giữa các artifact hoặc environment.

Không chỉ quét manifest; đối chiếu SBOM của artifact đã build để tìm thành phần thực sự được phân phối.

## 6. SBOM và dữ liệu vòng đời

SBOM cung cấp danh sách component, version và quan hệ phụ thuộc tại một thời điểm. Nó là đầu vào quan trọng để phát hiện EOL nhưng không tự chứng minh trạng thái hỗ trợ hiện tại.

Sử dụng SBOM cần:

- Tạo từ artifact thực tế hoặc build process có thể truy vết.
- Gắn SBOM với artifact digest.
- Ghi ecosystem, package URL (PURL), version và supplier khi có.
- Bao gồm dependency bắc cầu và component được vendored.
- Lưu thời điểm tạo và công cụ tạo.
- Cập nhật khi rebuild hoặc thay đổi dependency.
- Đối chiếu với vendor lifecycle feed và advisory.
- Phát hiện component không có version hoặc supplier rõ ràng.
- Lưu lịch sử SBOM để so sánh drift.

SBOM cũ có thể bỏ sót component được thêm sau đó hoặc tiếp tục liệt kê component đã bị loại bỏ. Vì vậy, cần dùng SBOM gắn với đúng artifact digest và có thời điểm rõ ràng.

## 7. Phân biệt EOL với lỗ hổng đã biết

EOL và vulnerability là hai thuộc tính khác nhau:

- Component có thể còn được hỗ trợ nhưng chứa CVE cần vá.
- Component có thể EOL nhưng chưa có CVE đã biết.
- Component EOL có CVE đã được công bố nhưng không còn bản vá.
- Component có thể được hỗ trợ mở rộng và nhận bản vá theo hợp đồng.
- Component có thể không còn được vendor hỗ trợ nhưng tổ chức có fork hoặc backport được duy trì riêng.

Không dùng trạng thái EOL để thay thế vulnerability assessment. Cũng không bỏ qua EOL chỉ vì scanner hiện không tìm thấy CVE.

Đánh giá cần kết hợp trạng thái hỗ trợ, CVE/advisory, khả năng khai thác, exposure, privilege, dữ liệu và dependency path.

## 8. Ưu tiên rủi ro và tác động

Không phải mọi component EOL đều cần xử lý cùng một thời hạn. Ưu tiên dựa trên tác động và khả năng giảm rủi ro.

Các yếu tố:

- Component có được expose trực tiếp ra Internet không?
- Có xử lý input từ người dùng hoặc đối tác không?
- Có quyền truy cập dữ liệu nhạy cảm hoặc credential không?
- Có chạy với quyền admin/root hoặc trong control plane không?
- Có CVE đang bị khai thác hoặc exploit công khai không?
- Vendor còn phát hành bản vá không?
- Component có nằm trong build/sign/deploy chain không?
- Có thể cô lập hoặc tắt tính năng không?
- Có bản thay thế tương thích không?
- Số workload, tenant và hệ thống phụ thuộc.
- Khả năng khôi phục nếu nâng cấp thất bại.

Ví dụ phân loại:

| Mức ưu tiên | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Khẩn cấp | Public-facing, quyền cao, CVE đang bị khai thác hoặc không có biện pháp bảo vệ | Cô lập/giảm exposure và thay thế ngay theo incident/change process |
| Cao | Production, dữ liệu nhạy cảm, EOL và có lỗ hổng nghiêm trọng hoặc dependency quan trọng | Lập kế hoạch khắc phục ưu tiên với owner và deadline ngắn |
| Trung bình | Internal hoặc scope hạn chế, chưa có exploit phù hợp, có kiểm soát bù trừ | Lập migration plan, theo dõi và review định kỳ |
| Thấp có điều kiện | Không chạy, artifact lưu trữ hoặc môi trường isolated có biện pháp bảo vệ | Xác minh không còn sử dụng và lên lịch loại bỏ |

Bảng này là khung phân loại, không phải SLA cố định. Tổ chức cần ánh xạ vào risk appetite và quy trình incident/change của mình.

## 9. Xác định đường tấn công tới component EOL

Một component EOL trở nên đáng lo khi attacker có đường tới nó hoặc có thể dùng nó để tiến sâu hơn.

Xây dựng attack path:

1. Xác định điểm vào: request, file import, package feed, API, network port hoặc admin interface.
2. Xác định component EOL xử lý dữ liệu hoặc thực thi code ở đâu.
3. Kiểm tra quyền của process và credential có thể truy cập.
4. Xác định dữ liệu, service account và network path liên quan.
5. Xem component có thể ảnh hưởng build, deployment hoặc trust policy không.
6. Xác định các lớp kiểm soát còn lại: segmentation, WAF, sandbox, EDR, egress policy.
7. Ước lượng tác động nếu component bị khai thác.
8. Xác định cách containment trước khi thay thế.

~~~mermaid
flowchart LR
    A[External input or dependency source] --> B[Application / build pipeline]
    B --> C[EOL component]
    C --> D[Process identity and permissions]
    D --> E[Secrets, data or downstream service]
    E --> F[Production or supply-chain impact]
    G[Segmentation / policy / monitoring] -. reduces .-> C
~~~

Attack path giúp ưu tiên component có khả năng dẫn tới tài sản quan trọng. Không chỉ đếm số package EOL; cần biết package nào nằm trên đường xử lý input không tin cậy hoặc có quyền cao.

## 10. EOL trong ứng dụng và thư viện

Với application dependency, cần xác định package đang được sử dụng ở runtime hay chỉ ở build/test.

Kiểm tra:

- Version được lock và version được đóng gói thực tế.
- Dependency trực tiếp và bắc cầu.
- Package có được vendored hoặc fork không.
- Repository upstream còn hoạt động không.
- Có security advisory hoặc bản vá riêng không.
- API thay đổi giữa phiên bản được hỗ trợ.
- Package có thể thay bằng thư viện khác không.
- Test coverage và contract compatibility.
- License và nghĩa vụ khi fork hoặc thay thế.
- Các service khác có dùng chung package không.

Không nâng cấp chỉ dựa trên việc đổi version trong manifest. Kiểm tra transitive dependency, lockfile, runtime behavior, serialization format và dữ liệu lưu trữ.

## 11. EOL của language runtime và framework

Runtime hết hỗ trợ có thể khiến toàn bộ ứng dụng mất khả năng nhận bản vá cho lỗi trong interpreter, VM, standard library hoặc framework.

Ví dụ nhóm cần theo dõi:

- Java/JDK và application server.
- .NET runtime và framework.
- Node.js và package ecosystem.
- Python interpreter và framework.
- PHP runtime và extension.
- Ruby runtime và framework.
- Go toolchain và standard library.
- Web framework, ORM và application server.

Lập kế hoạch nâng cấp theo compatibility matrix của framework và dependency. Một framework cũ có thể chỉ hỗ trợ runtime cũ; nâng runtime đơn lẻ có thể làm ứng dụng lỗi hoặc thay đổi hành vi bảo mật. Kiểm tra TLS defaults, certificate handling, parser behavior, serialization, cryptographic provider và logging.

## 12. EOL của hệ điều hành và máy chủ

OS hết hỗ trợ làm giảm khả năng vá kernel, system library, package manager và service nền.

Inventory cần gồm:

- OS distribution và release.
- Kernel version và support channel.
- Edition, subscription và extended support.
- Installed package và repository nguồn.
- Server role và network exposure.
- Host identity, privilege và dữ liệu.
- Backup, recovery và compatibility dependency.
- Application/vendor certification.

Ưu tiên thay thế server public-facing, domain controller, management node, build runner và host chứa dữ liệu nhạy cảm. Nếu chưa thể nâng cấp, giảm network exposure, tắt service không cần thiết, cô lập workload và tăng giám sát trong thời gian có ngoại lệ.

Không coi việc thay kernel hoặc cài package riêng lẻ là bằng chứng OS đã được hỗ trợ. Cần xác minh support status của toàn distribution và kênh cập nhật.

## 13. EOL của container base image và image layer

Container image có thể giữ lại package EOL dù ứng dụng đã được cập nhật. Base image cũ thường kéo theo OS package, runtime, CA bundle, shell và thư viện hệ thống không còn được duy trì.

Kiểm soát:

- Dùng base image còn hỗ trợ từ registry tin cậy.
- Pin image bằng digest và theo dõi lifecycle của tag/version.
- Quét cả base layer và application layer.
- Xác minh image thực tế được triển khai, không chỉ Dockerfile.
- Rebuild định kỳ để nhận bản vá mới.
- Loại bỏ package, shell và tool không cần trong runtime image.
- Tách build image khỏi runtime image.
- Theo dõi multi-architecture manifest và từng platform digest.
- Cập nhật image của sidecar, init container và agent.
- Ký lại artifact và cập nhật provenance sau rebuild.

Không chỉ đổi tag sang phiên bản mới rồi giả định image đã sạch. Đọc SBOM và scan kết quả trên digest mới; kiểm tra package EOL còn sót trong layer.

## 14. EOL của CI/CD tool, runner và build dependency

Build system có thể truy cập source code, package registry, signing service, deployment credential và secret. Một runner hoặc plugin EOL có thể trở thành đường chiếm quyền chuỗi cung ứng.

Kiểm tra:

- CI server và agent version.
- Runner OS/image.
- Build tool, compiler và plugin.
- Git client và credential helper.
- Package manager và registry client.
- Pipeline action, task và extension.
- Artifact repository và signing integration.
- Runner privilege, isolation và network egress.
- Support status của hosted/self-hosted runner.
- Khả năng tái tạo build sau khi nâng cấp.

Tách runner không tin cậy khỏi release runner. Không để pipeline chạy trên agent EOL có thể đọc signing key hoặc production credential. Nếu runner không thể vá, dừng quyền ký/phát hành trên runner đó cho tới khi có biện pháp được phê duyệt.

## 15. EOL của database, broker và middleware

Database, message broker, cache, web server, reverse proxy và middleware thường xử lý dữ liệu hoặc kết nối quan trọng.

Rà soát:

- Version server và client.
- Protocol và TLS version.
- Authentication plugin.
- Extension, module và connector.
- Replication và failover.
- Backup format và restore compatibility.
- Driver/ORM của ứng dụng.
- Vendor support matrix.
- Data migration và schema compatibility.
- Consumer/producer phụ thuộc vào version.

Nâng cấp cần kiểm thử cả dữ liệu, replication, failover, client compatibility và rollback. Với broker, kiểm tra protocol compatibility, message format, ordering và retention. Với database, kiểm tra collation, index, query plan, encryption và restore path.

## 16. EOL của cloud service và API version

Managed service có thể được vendor cập nhật hoặc ngừng một API version, runtime, agent hoặc feature. Tổ chức không kiểm soát trực tiếp host nhưng vẫn chịu trách nhiệm về compatibility và migration.

Theo dõi:

- Cloud provider lifecycle notice.
- API version và deprecation schedule.
- Managed runtime version.
- Database engine version.
- Kubernetes control plane và node image.
- Agent, extension và connector.
- Region-specific availability.
- Service tier và extended support terms.
- SDK/CLI version và authentication behavior.
- Migration deadline và service dependency.

Không giả định managed service luôn tự động cập nhật. Xác định trách nhiệm giữa provider và customer trong shared responsibility model. Lập kế hoạch migration trước khi API hoặc runtime bị ngừng.

## 17. EOL của firmware, appliance và thiết bị

Thiết bị mạng, firewall, hypervisor, BMC, storage appliance, camera, IoT và thiết bị công nghiệp có thể tiếp tục hoạt động lâu sau khi vendor ngừng hỗ trợ.

Rà soát:

- Model, hardware revision và firmware version.
- Vendor support status.
- Firmware signing và update channel.
- Management interface exposure.
- Default credential và account lifecycle.
- Network segmentation.
- Remote access và vendor support tunnel.
- Backup cấu hình và recovery.
- Thay thế vật lý, lead time và spare device.
- Khả năng tương thích với giao thức hoặc thiết bị khác.

Thiết bị không thể cập nhật cần được cô lập ở network segment phù hợp, giới hạn management access, tắt giao thức không cần và theo dõi hành vi. Đối với thiết bị safety-critical hoặc OT, migration phải phối hợp owner vận hành và quy trình an toàn, tránh thay đổi ngoài cửa sổ bảo trì.

## 18. EOL của SaaS, plugin và dịch vụ bên thứ ba

Một SaaS integration hoặc plugin có thể bị ngừng hỗ trợ, thay đổi API hoặc chuyển sang phiên bản mới có semantics khác.

Theo dõi:

- Vendor lifecycle notice và hợp đồng.
- API endpoint/version và authentication method.
- Plugin/connector version.
- OAuth scope và service account.
- Data export và deletion capability.
- Subprocessor và data residency.
- Support SLA và incident communication.
- Replacement provider và migration path.
- Token, webhook và callback đang hoạt động.
- Dữ liệu còn lưu sau khi contract kết thúc.

Khi ngừng dùng dịch vụ, thu hồi token, certificate, webhook secret và network allowlist; xác minh dữ liệu được export hoặc xóa theo yêu cầu hợp đồng. Không chỉ gỡ connector khỏi UI mà bỏ credential còn hiệu lực.

## 19. Kế hoạch nâng cấp và thay thế

Mục tiêu là đưa workload về component còn được hỗ trợ mà vẫn giữ integrity, availability và compatibility.

Quy trình đề xuất:

1. Xác định owner, workload và dependency path.
2. Xác minh mốc EOL và phạm vi hỗ trợ.
3. Đánh giá vulnerability, exposure và tác động.
4. Chọn phiên bản được hỗ trợ hoặc sản phẩm thay thế.
5. Đọc migration guide và breaking changes.
6. Kiểm tra license, support contract và vendor certification.
7. Lập test plan, data backup và rollback/restore plan.
8. Nâng cấp trong development và staging.
9. Kiểm tra security behavior và integration.
10. Triển khai theo canary hoặc phased rollout.
11. Xác minh artifact, runtime và inventory sau thay đổi.
12. Gỡ component cũ, credential và exception.
13. Cập nhật SBOM, CMDB, service catalog và lifecycle register.

Nếu không thể nâng cấp trực tiếp, có thể dùng intermediate supported release hoặc thay thế theo từng service. Không kéo dài nhánh trung gian vượt support window mà không cập nhật kế hoạch.

## 20. Đánh giá compatibility và kiểm thử migration

Một bản nâng cấp có thể thay đổi API, ABI, protocol, data format hoặc security default. Kiểm thử cần tập trung vào hành vi quan trọng của workload.

Ma trận cần xem xét:

| Nhóm kiểm thử | Nội dung |
|---|---|
| Functional | Chức năng và business flow |
| Compatibility | API, ABI, protocol và client version |
| Data | Migration, encoding, schema và integrity |
| Security | Authentication, authorization, TLS, crypto và parser |
| Performance | Latency, throughput và resource usage |
| Resilience | Failover, restart, retry và recovery |
| Observability | Log, metric, trace và alert |
| Supply chain | SBOM, signature, provenance và artifact digest |
| Rollback | Khả năng quay lại trạng thái được hỗ trợ |
| Operations | Runbook, monitoring và owner readiness |

Không chỉ chạy unit test. Cần integration test trên môi trường tương tự production, dùng dữ liệu giả lập hoặc đã được bảo vệ và xác minh đường triển khai thực tế.

## 21. Biện pháp bù trừ khi chưa thể thay thế

Có trường hợp legacy system không thể nâng cấp ngay do vendor dependency, thiết bị chuyên dụng, regulatory validation hoặc downtime constraints. Khi đó, biện pháp bù trừ giúp giảm rủi ro trong một thời gian giới hạn.

Có thể áp dụng:

- Cô lập network và chỉ cho phép nguồn/đích cần thiết.
- Đưa workload sau gateway, reverse proxy hoặc WAF phù hợp.
- Tắt service, protocol, plugin và port không cần.
- Giảm quyền process, service account và credential.
- Chặn egress không cần thiết.
- Tăng giám sát endpoint, file integrity và network behavior.
- Dùng virtual patching khi phù hợp và đã kiểm thử.
- Giới hạn dữ liệu nhạy cảm mà component được truy cập.
- Tách workload khỏi hệ thống trọng yếu.
- Backup và kiểm thử restore.
- Dùng application allowlisting hoặc sandbox nếu tương thích.

Biện pháp bù trừ không khôi phục hỗ trợ vendor và không thay thế bản vá. WAF hoặc network isolation cũng không thể ngăn mọi khai thác cục bộ hoặc mọi đường đi qua dependency. Ghi rõ rủi ro còn lại và ngày kết thúc ngoại lệ.

## 22. Exception management cho component EOL

Ngoại lệ phải được phê duyệt, có phạm vi và thời hạn. Không dùng nhãn legacy hoặc technical debt làm lý do duy trì vô thời hạn.

Một exception record nên có:

~~~yaml
componentException:
  component: legacy-runtime
  version: "x.y"
  assets:
    - service-reference
  businessReason: "Vendor-dependent integration"
  riskOwner: application-owner
  compensatingControls:
    - isolated-network-segment
    - restricted-service-identity
    - enhanced-monitoring
  residualRisk: "No vendor security updates"
  remediationPlan: "Migration to supported runtime"
  targetDate: "YYYY-MM-DD"
  reviewDate: "YYYY-MM-DD"
  approvalReference: "RISK-REFERENCE"
~~~

Đây là mẫu minh họa, không phải schema của công cụ quản lý rủi ro cụ thể.

Exception cần nêu:

- Component và version chính xác.
- Asset, environment và dependency path.
- Lý do chưa thể thay thế.
- Rủi ro còn lại và tác động.
- Biện pháp bù trừ đã triển khai.
- Owner chấp nhận rủi ro.
- Người phê duyệt và reference.
- Remediation plan, target date và review date.
- Trigger để thu hồi ngoại lệ sớm.

Khi hết hạn, ngoại lệ phải được đóng hoặc đánh giá lại. Không tự động gia hạn chỉ vì migration chưa hoàn thành.

## 23. Procurement và lựa chọn component còn hỗ trợ

Ngăn EOL mới từ đầu bằng quy trình lựa chọn sản phẩm và dependency.

Trước khi đưa vào sử dụng:

- Xác minh support lifecycle và chính sách security update.
- Xác định thời hạn hỗ trợ tối thiểu cần thiết.
- Đánh giá lịch sử duy trì và khả năng thay thế.
- Kiểm tra vendor security advisory và disclosure process.
- Xác định nguồn package và update channel.
- Kiểm tra license và quyền sử dụng phiên bản mới.
- Yêu cầu SBOM hoặc thông tin thành phần khi phù hợp.
- Đánh giá khả năng xuất dữ liệu và migration.
- Xác định SLA hỗ trợ và thời gian xử lý lỗ hổng.
- Ghi ngày EOL dự kiến vào asset/service register.

Với open source, xem xét sức khỏe dự án, maintainer diversity, release cadence, security policy, dependency tree và khả năng fork/maintain nội bộ. Fork nội bộ cần owner, quy trình nhận advisory, backport, build và release; không mặc định fork sẽ được duy trì an toàn.

## 24. Theo dõi EOL và thay đổi vòng đời

Lifecycle status thay đổi theo thời gian. Inventory một lần không đủ để phát hiện sản phẩm sắp hết hỗ trợ.

Cần xây dựng:

- Feed hoặc lịch kiểm tra vendor lifecycle.
- Cảnh báo trước các mốc EOL theo ngưỡng của tổ chức.
- Đối chiếu component inventory với advisory.
- Phát hiện package version mới hoặc cũ trong build.
- Scan container image theo digest.
- Theo dõi cloud API deprecation.
- Theo dõi firmware và thiết bị trong CMDB.
- Kiểm tra contract renewal và extended support expiry.
- Báo cáo component không rõ owner hoặc support status.
- Theo dõi exception và remediation milestone.

Mỗi cảnh báo cần có owner, asset, version, deadline và bước tiếp theo. Không tạo cảnh báo chung chỉ liệt kê hàng trăm package mà không liên kết với workload.

## 25. CI/CD policy gate và ngăn component EOL mới

Có thể kiểm tra support status trong CI/CD để ngăn dependency EOL mới đi vào release. Policy gate cần minh bạch và có exception path rõ ràng.

Các gate có thể:

- Từ chối component đã EOL trong production build nếu policy yêu cầu.
- Cảnh báo component sắp EOL trong khoảng thời gian xác định.
- Yêu cầu owner cho dependency không có support metadata.
- Kiểm tra direct và transitive dependency.
- Đối chiếu SBOM với lifecycle feed.
- Kiểm tra base image và runner image.
- Chặn release nếu component EOL có risk vượt ngưỡng.
- Yêu cầu approval cho exception chưa hết hạn.
- Ghi policy version và finding vào build evidence.
- Phát hiện thay đổi dependency giữa build và release.

Không nên chỉ so sánh tên/version bằng regex tự viết. Dùng package ecosystem identity và lifecycle data có nguồn. Tránh làm pipeline fail vì dữ liệu lifecycle thiếu hoặc không chắc chắn mà không có quy trình review; cần phân biệt trạng thái EOL đã xác minh với trạng thái unknown.

## 26. Logging, metrics và chỉ số quản trị

Theo dõi tiến độ xử lý EOL bằng chỉ số có thể liên kết với asset và owner.

Chỉ số gợi ý:

- Số component EOL theo environment và mức exposure.
- Số workload production phụ thuộc component EOL.
- Số component có trạng thái hỗ trợ unknown.
- Số component có CVE nghiêm trọng hoặc exploit đang được khai thác.
- Số ngày từ ngày EOL tới remediation.
- Số exception còn hiệu lực và exception quá hạn.
- Tỷ lệ artifact có SBOM mới nhất.
- Tỷ lệ build bị chặn bởi EOL policy gate.
- Số image hoặc host chứa base OS EOL.
- Số service đã migration và đã xác minh loại bỏ component cũ.
- Số asset không có owner.
- Thời gian trung bình từ cảnh báo tới quyết định xử lý.

Metric cần phân biệt số component unique với số instance/workload. Một thư viện có thể xuất hiện trong hàng trăm artifact; một host OS EOL có thể ảnh hưởng nhiều service.

## 27. Ứng phó khi component EOL bị khai thác

Khi phát hiện component EOL có lỗ hổng bị khai thác hoặc dấu hiệu compromise:

1. Xác định component, version, digest và tất cả asset sử dụng.
2. Xác minh advisory, exploitability và phạm vi ảnh hưởng.
3. Xác định exposure, privilege, data access và attack path.
4. Cô lập hoặc giảm exposure theo incident playbook.
5. Chặn exploit path bằng cấu hình hoặc biện pháp bù trừ đã kiểm thử.
6. Kiểm tra log, process, file, network và credential liên quan.
7. Xác định artifact hoặc image nào chứa component.
8. Xây dựng bản nâng cấp, backport hoặc replacement từ nguồn tin cậy.
9. Kiểm thử và phát hành artifact mới có SBOM/provenance cập nhật.
10. Thu hồi credential nếu có khả năng bị lộ.
11. Triển khai theo mức độ khẩn cấp và xác minh runtime version.
12. Loại bỏ image, package và host cũ khỏi registry/deployment.
13. Đóng hoặc cập nhật exception và theo dõi sau khắc phục.

Nếu vendor không phát hành bản vá, không giả định tự vá một phần là đủ. Đánh giá fork/backport với owner chuyên môn, test regression, review patch và kế hoạch duy trì lâu dài; nếu không đủ năng lực, ưu tiên cô lập hoặc thay thế.

## 28. Sai lầm thường gặp

**Coi EOL đồng nghĩa có CVE.** EOL là trạng thái hỗ trợ, vulnerability là trạng thái bảo mật. Theo dõi cả hai thuộc tính.

**Chỉ quét dependency trực tiếp.** Package bắc cầu hoặc vendored vẫn có thể chạy trong artifact. Đối chiếu dependency tree và SBOM.

**Dựa vào ngày release cuối để kết luận EOL.** Maintainer có thể không phát hành thường xuyên. Xác minh support policy và trạng thái dự án.

**Chỉ cập nhật manifest mà không rebuild.** Runtime artifact vẫn có thể chứa version cũ. Kiểm tra digest và SBOM sau build.

**Chỉ cập nhật container tag.** Image layer có thể vẫn chứa package EOL. Scan image mới theo digest.

**Cho rằng managed service tự động được vá.** Customer vẫn có thể phải nâng API version, runtime hoặc engine. Kiểm tra shared responsibility và lifecycle notice.

**Duy trì ngoại lệ không thời hạn.** Rủi ro legacy trở thành bình thường. Yêu cầu owner, target date và review.

**Dùng WAF như giải pháp thay thế vĩnh viễn.** WAF không sửa lỗi component và không bảo vệ mọi đường khai thác. Dùng như kiểm soát bù trừ tạm thời.

**Nâng cấp trực tiếp production mà không kiểm thử.** Breaking change có thể gây outage hoặc lỗi dữ liệu. Dùng staging, canary và recovery plan.

**Xóa public key hoặc metadata lịch sử không đúng cách.** Có thể làm mất khả năng xác minh artifact cũ. Giữ evidence theo retention policy.

**Không loại bỏ credential và dependency sau migration.** Component cũ vẫn có thể được gọi hoặc triển khai. Kiểm tra runtime, registry, pipeline và access policy.

**Không xác minh trạng thái hỗ trợ sau thay thế.** Phiên bản mới có thể sắp hết hỗ trợ hoặc không được vendor chứng nhận. Kiểm tra lifecycle trước khi chốt migration.

## 29. Checklist rà soát thành phần EOL

- [ ] Đã kiểm kê library, runtime, OS, image, middleware, firmware, SaaS và build tooling.
- [ ] Đã bao gồm direct, transitive và vendored dependencies.
- [ ] Inventory liên kết component với asset, workload, environment và owner.
- [ ] EOL/EOS được xác minh từ vendor hoặc maintainer đáng tin cậy.
- [ ] Có ngày xác minh, nguồn và phạm vi hỗ trợ/extended support.
- [ ] SBOM gắn với artifact digest và thời điểm tạo.
- [ ] EOL được đánh giá riêng với CVE và exploitability.
- [ ] Đã xác định exposure, privilege, dữ liệu và attack path.
- [ ] Production build không đưa thêm component EOL trái policy.
- [ ] Base image, runner image và runtime được theo dõi lifecycle.
- [ ] Cloud API, managed runtime và firmware có migration schedule.
- [ ] Có replacement/upgrade plan, test và rollback/restore.
- [ ] Có biện pháp bù trừ cho component chưa thể thay.
- [ ] Exception có risk owner, approval, target date và expiry.
- [ ] Có alert trước mốc EOL và khi vendor thay đổi lifecycle.
- [ ] Sau migration đã xác minh version/digest runtime thực tế.
- [ ] Component cũ, image cũ, credential và access path đã được loại bỏ.
- [ ] SBOM, CMDB, service catalog và dependency graph đã cập nhật.
- [ ] Có playbook khi component EOL bị khai thác.
- [ ] Có metric về EOL exposure, remediation và exception aging.

## 30. Đầu ra cần có

Một chương trình quản lý thành phần EOL nên tạo ra:

1. **EOL component inventory:** component, version, vendor, support status, EOL date và source evidence.
2. **Dependency graph:** direct/transitive dependency, workload, artifact digest và owner.
3. **SBOM lifecycle mapping:** SBOM, PURL, version, artifact subject và ngày tạo.
4. **Asset exposure map:** public/internal/isolated, privilege, data classification và attack path.
5. **Risk register:** exploitability, business impact, compensating control và priority.
6. **Migration roadmap:** target version, replacement, owner, milestone và deadline.
7. **Compatibility test plan:** functional, security, data, performance, resilience và rollback.
8. **Exception register:** reason, residual risk, approval, control, expiry và remediation.
9. **CI/CD policy baseline:** lifecycle gate, unknown-state handling và exception workflow.
10. **Vendor lifecycle watchlist:** advisory, deprecation, support renewal và EOL milestone.
11. **Monitoring dashboard:** EOL count, affected assets, overdue exception và remediation progress.
12. **Incident playbook:** identify, contain, patch/replace, rotate credential và verify cleanup.
13. **Retirement evidence:** runtime version, removed image/package, revoked credential và updated inventory.

Các đầu ra cần liên kết trạng thái vòng đời với đúng phiên bản và đúng asset đang sử dụng. Khi vendor công bố EOL hoặc một package bị ngừng duy trì, nhóm có thể xác định workload chịu ảnh hưởng, đường tấn công, mức ưu tiên, phương án thay thế và bằng chứng xác nhận đã loại bỏ component cũ.

Thành phần EOL là rủi ro tích lũy trong chuỗi cung ứng. Khi tổ chức duy trì inventory có dependency graph, xác minh lifecycle từ nguồn tin cậy, đánh giá exposure và exploitability, nâng cấp theo kế hoạch, kiểm soát ngoại lệ có thời hạn và xác minh runtime sau migration, bề mặt tấn công do phần mềm hoặc dịch vụ hết hỗ trợ sẽ giảm dần và có thể kiểm chứng.

