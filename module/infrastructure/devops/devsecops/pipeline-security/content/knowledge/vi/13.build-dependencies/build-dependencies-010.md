# Cập nhật phụ thuộc có kiểm chứng và kế hoạch xử lý khẩn cấp

## Vì sao cập nhật dependency cần một quy trình bảo mật

Dependency thay đổi liên tục. Nhà phát hành sửa lỗi, bổ sung tính năng, thay đổi API, vá lỗ hổng, xoay vòng khóa ký hoặc chuyển package sang maintainer mới. Một dependency chưa được cập nhật có thể để lại lỗ hổng đã công bố; một dependency vừa cập nhật cũng có thể đưa mã độc, thay đổi hành vi build hoặc kéo thêm package không được dự kiến. Vì vậy, cập nhật dependency là một quyết định thay đổi ranh giới tin cậy của pipeline CI/CD.

Quy trình cập nhật an toàn phải trả lời được bốn câu hỏi: dependency nào đang được sử dụng; phiên bản hoặc nội dung nào bị ảnh hưởng; bản cập nhật đến từ nguồn đáng tin và đã được xác minh ra sao; và nếu cập nhật hoặc upstream bị xâm phạm thì tổ chức sẽ ngăn phát hành, xác định phạm vi, khôi phục và chứng minh kết quả như thế nào.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần quản lý dependency từ lúc phát hiện advisory đến khi bản sửa được triển khai, cũng như chuẩn bị trước cho tình huống khẩn cấp. Không thể chỉ dựa vào một bot tự mở pull request hoặc một điểm số CVSS. Cần kết hợp inventory, mức độ phơi nhiễm, nguồn phát hành, lockfile, digest, chữ ký, provenance, kiểm thử, phê duyệt và khả năng rollback. Khi có dấu hiệu package hoặc publisher bị xâm phạm, ưu tiên ngăn nội dung đó tiếp tục đi vào build và xác định mọi artifact có thể đã bị ảnh hưởng.

Sau bài học này, người đọc có thể:

- Thiết lập inventory dependency đủ để xác định package, phiên bản, nguồn và artifact tiêu thụ.
- Phân loại advisory và ưu tiên cập nhật theo tác động thực tế.
- Xác minh bản phát hành mới, publisher, nguồn tải, digest, chữ ký và provenance.
- Quản lý pull request cập nhật manifest và lockfile với kiểm thử và review phù hợp.
- Triển khai cập nhật theo giai đoạn và có kế hoạch rollback.
- Ứng phó khi dependency có lỗ hổng nghiêm trọng hoặc upstream/package bị xâm phạm.
- Quarantine package, cache và artifact; thu hồi credential và rebuild từ nguồn sạch.
- Lưu bằng chứng, ngoại lệ, quyết định rủi ro và chỉ số vận hành.

## 1. Vòng đời quản lý dependency

Một dependency cần được quản lý xuyên suốt vòng đời, không chỉ tại thời điểm cài đặt. Mô hình tổng quát:

```mermaid
flowchart TD
    A[Inventory and dependency graph] --> B[Advisory or update detected]
    B --> C[Verify package and affected versions]
    C --> D[Assess exposure and priority]
    D --> E[Verify candidate release and source]
    E --> F[Update manifest and lockfile]
    F --> G[Run build, security and compatibility gates]
    G --> H{Evidence and approval pass?}
    H -->|No| I[Reject, investigate or revise]
    H -->|Yes| J[Stage and deploy update]
    J --> K[Monitor behavior and security signals]
    K --> L[Record evidence and close]
    C --> M{Upstream compromise?}
    M -->|Yes| N[Emergency quarantine and incident response]
    N --> O[Scope, revoke, rebuild and recover]
```

Mỗi giai đoạn có đầu vào và đầu ra có thể kiểm toán:

| Giai đoạn | Đầu vào | Bằng chứng cần lưu |
|---|---|---|
| Inventory | Manifest, lockfile, build metadata, SBOM | Package graph, version, source, owner, artifact liên quan |
| Phát hiện | Advisory, scanner, upstream notice, threat intel | ID advisory, nguồn thông tin, thời điểm phát hiện |
| Đánh giá | Affected range, exposure, usage, exploitability | Mức ưu tiên, lý do, owner và deadline |
| Xác minh candidate | Release metadata, digest, signature, provenance | Nguồn, signer, digest, revision và kết quả xác minh |
| Thay đổi | Manifest, lockfile, policy | Pull request, diff, reviewer, commit SHA |
| Kiểm thử | Build, test, SCA, integration, policy gate | Run ID, report, kết quả và artifact digest |
| Triển khai | Release candidate và approval | Environment, rollout, người phê duyệt, kết quả |
| Khép sự kiện | Monitoring, scan lại, audit | Bằng chứng hoàn tất hoặc ngoại lệ còn hiệu lực |

Một quy trình tốt phải nối được package với artifact và môi trường sử dụng. Nếu chỉ biết repository khai báo package mà không biết artifact nào thực sự chứa package đó, việc ứng phó sẽ chậm và dễ bỏ sót hệ thống đang chạy phiên bản bị ảnh hưởng.

## 2. Xây dựng inventory có thể dùng khi ứng phó

Inventory cần phản ánh dependency thực tế được resolver và build sử dụng. Manifest cho biết ý định khai báo; lockfile cho biết lựa chọn được khóa; SBOM hoặc dependency graph từ build cho biết thành phần đã đi vào artifact. Ba nguồn này bổ sung cho nhau.

Mỗi record dependency nên có:

- Tên package, ecosystem và namespace.
- Phiên bản, revision hoặc digest thực tế.
- Quan hệ trực tiếp hay bắc cầu.
- Registry, repository hoặc URL nguồn.
- Publisher/maintainer và signer identity nếu có.
- Manifest/lockfile và commit SHA liên quan.
- Build run ID, artifact digest và SBOM reference.
- Ứng dụng, service, environment và owner tiêu thụ dependency.
- License, trạng thái hỗ trợ và advisory đã biết.
- Ngày phát hiện, ngày cập nhật gần nhất và trạng thái ngoại lệ.

### Inventory từ nhiều nguồn

Kết hợp:

1. Manifest và lockfile trong repository.
2. Dependency graph từ package manager hoặc build tool.
3. SBOM được tạo từ build artifact.
4. Metadata từ registry/proxy và log tải package.
5. Image inventory và OS package inventory của container/VM.
6. Danh mục artifact đã phát hành và deployment record.
7. Scanner report, advisory feed và thông báo từ maintainer.

Không nên dùng riêng một nguồn. Lockfile có thể không bao gồm toolchain cài ngoài; SBOM có thể bỏ sót thành phần được tải động; log proxy có thể cho biết package đã tải nhưng không xác nhận nó có đi vào artifact hay không.

### Giữ inventory có thể truy vấn

Lưu inventory theo định danh package chuẩn của từng ecosystem, version và digest. Với package trùng tên ở nhiều registry, ghi nguồn thực tế để tránh nhập nhằng. Với container, lưu image digest và platform architecture; với Git dependency, lưu repository và commit SHA. Duy trì quan hệ từ dependency đến build run và artifact để khi advisory xuất hiện có thể tìm nhanh các consumer bị ảnh hưởng.

Inventory cần cập nhật ở mỗi build quan trọng và mỗi lần phát hành. Một SBOM cũ không thể đại diện cho artifact mới nếu dependency graph đã thay đổi.

## 3. Nguồn phát hiện cập nhật và advisory

Nguồn phát hiện có thể gồm:

- Scanner SCA và dependency review trong pull request.
- Advisory database của ecosystem hoặc registry.
- Thông báo bảo mật từ vendor và maintainer.
- CISA Known Exploited Vulnerabilities (KEV) hoặc nguồn threat intelligence có uy tín.
- OSV hoặc database advisory phù hợp với package ecosystem.
- Bot cập nhật dependency.
- Thông báo package bị yanked, deprecated, compromised hoặc maintainer bị thay đổi.
- Theo dõi chữ ký, key rotation và provenance của publisher.
- Báo cáo nội bộ từ SOC, incident response hoặc nhóm sản phẩm.

Cần lưu nguồn và thời điểm phát hiện. Advisory có thể thay đổi affected range, severity, fixed version hoặc thông tin khai thác khi có dữ liệu mới. Không đóng ticket chỉ vì scanner tạm thời không còn phát hiện; cần xác nhận phiên bản đang được triển khai và lý do advisory được đánh giá là không còn áp dụng.

### Phân biệt các loại sự kiện

| Sự kiện | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Security advisory | Lỗ hổng được công bố cho package/version | Xác định affected range, exposure và bản sửa |
| Malicious release | Phiên bản package có dấu hiệu mã độc | Chặn version/digest, điều tra publisher và consumer |
| Publisher/maintainer compromise | Tài khoản hoặc khóa phát hành có thể bị chiếm | Xác minh toàn bộ release trong khoảng ảnh hưởng |
| Package yanked/deprecated | Maintainer hoặc registry rút package khỏi phân phối | Đánh giá build hiện tại và khả năng tái tạo |
| Dependency takeover | Namespace hoặc package được chuyển cho chủ thể khác | Xem lại trust, owner và nội dung phát hành |
| Signing key compromise | Khóa ký không còn đáng tin | Xác định release ký bằng khóa bị ảnh hưởng và quy trình thay khóa |
| Registry/proxy compromise | Nguồn phân phối hoặc metadata có thể bị sửa | So sánh digest, quarantine cache và kiểm tra log |

Một advisory lỗ hổng và một sự cố upstream bị xâm phạm có cách xử lý khác nhau. Lỗ hổng thường yêu cầu cập nhật hoặc giảm exposure; package độc hại cần ngăn phân phối, điều tra credential và xác định artifact bị ảnh hưởng.

## 4. Phân loại mức độ ưu tiên

Không nên chỉ sắp xếp theo CVSS. Điểm CVSS mô tả mức độ nghiêm trọng của lỗ hổng theo một bộ tiêu chí, nhưng không tự trả lời ứng dụng có sử dụng code path bị ảnh hưởng, có thể bị khai thác từ xa hay đã có exploit trong thực tế hay không.

Đánh giá nên kết hợp:

- Severity và vector của advisory.
- Exploit có được công khai hoặc được quan sát trong thực tế không.
- Package có được gọi trong runtime/build path đang sử dụng không.
- Dependency có được đưa vào production artifact hay chỉ dùng trong test/build.
- Service có thể truy cập từ Internet hoặc vùng mạng nhạy cảm không.
- Quyền của process sử dụng dependency và secret/credential có sẵn.
- Dữ liệu hoặc tài nguyên có thể bị ảnh hưởng.
- Có bản sửa chính thức, workaround hoặc mitigation khả thi không.
- Mức độ tin cậy của nguồn advisory và tình trạng publisher.
- Chi phí tương thích và rủi ro của bản cập nhật.

### Ma trận ưu tiên tham khảo

| Mức ưu tiên | Dấu hiệu | Hành động |
|---|---|---|
| P0 – Khẩn cấp | Package độc hại, signing key/maintainer bị xâm phạm, exploit đang được khai thác trong hệ thống hoặc credential có nguy cơ lộ | Kích hoạt incident response, chặn nguồn/version, đánh giá artifact và credential ngay |
| P1 – Cao | Lỗ hổng nghiêm trọng, service phơi nhiễm, exploit dễ thực hiện hoặc package có quyền cao trong build | Ưu tiên cập nhật/mitigate theo SLA khẩn cấp của tổ chức |
| P2 – Trung bình | Lỗ hổng có điều kiện khai thác, exposure hạn chế hoặc dependency không nằm trên đường chạy chính | Lập kế hoạch cập nhật trong chu kỳ gần nhất, theo dõi thay đổi advisory |
| P3 – Thấp | Rủi ro thấp, không có exposure đáng kể hoặc package chỉ dùng trong phạm vi hạn chế | Gộp vào đợt cập nhật định kỳ và tiếp tục giám sát |

Các mức này là khung vận hành, không phải SLA chung cho mọi tổ chức. Đặt thời hạn cụ thể theo phân loại tài sản, hợp đồng, yêu cầu pháp lý và năng lực đội ngũ. Nếu có dấu hiệu package bị cài mã độc, không hạ mức ưu tiên chỉ vì CVSS không cao hoặc scanner chưa gắn điểm số.

### Reachability và exposure

Reachability giúp xác định code bị ảnh hưởng có thể được gọi trong ứng dụng hay không. Exposure cho biết đường tiếp cận và quyền của attacker. Hai yếu tố này hỗ trợ ưu tiên nhưng không nên dùng làm lý do duy nhất để bỏ qua advisory.

Ví dụ, một lỗ hổng trong parser chỉ nguy hiểm khi service nhận input không tin cậy có thể có exposure cao nếu endpoint công khai nhận dữ liệu đó. Một package trong build tool có thể không chạy ở production nhưng có quyền truy cập token và source trong runner, nên vẫn có rủi ro supply chain. Đánh giá cần xét cả runtime và build-time.

## 5. Xác minh advisory và affected version

Trước khi thay đổi dependency, xác nhận advisory thực sự áp dụng cho package đang dùng.

Các bước:

1. Xác minh package identity, ecosystem, namespace và registry nguồn.
2. Đọc affected range và fixed version từ advisory gốc hoặc maintainer.
3. Đối chiếu phiên bản thực tế trong lockfile/SBOM, bao gồm dependency bắc cầu.
4. Kiểm tra package có bị fork, vendor hoặc patch nội bộ khiến version không phản ánh chính xác code hay không.
5. Xác định code path, feature hoặc điều kiện cần để lỗ hổng có thể bị khai thác.
6. Xác định service, build job, artifact và environment đang tiêu thụ package.
7. Kiểm tra exploit status, workaround và thông báo cập nhật mới nhất.
8. Ghi rõ kết luận affected, not affected hoặc under investigation cùng bằng chứng.

### Tránh đánh giá sai phiên bản

Một package có thể được vendor vào repository dưới tên khác; một fork nội bộ có thể giữ version upstream nhưng đã áp dụng patch; package manager có thể resolve nhiều version cùng tên trong một dependency graph. Cần dùng package URL hoặc định danh tương đương, source và digest để đối chiếu khi có thể.

Với container, kiểm tra package bên trong image thay vì chỉ xem tag image. Với OS package, đối chiếu phiên bản phân phối và backport của vendor; version string có thể không tăng giống upstream. Không kết luận vulnerable chỉ dựa trên so sánh số phiên bản nếu vendor đã backport patch, và không kết luận safe chỉ vì số version có vẻ mới hơn.

## 6. Xác minh bản cập nhật trước khi chấp nhận

Bản sửa phải được lấy từ nguồn đã được phê duyệt và được xác minh như một dependency mới.

Kiểm tra:

- Package name, namespace và ecosystem có đúng không.
- Release được phát hành bởi publisher/maintainer dự kiến không.
- Version hoặc commit có khớp thông báo chính thức không.
- Digest/checksum có khớp với metadata đã xác minh không.
- Chữ ký có hợp lệ và signer có nằm trong policy không.
- Provenance có xác định builder, source repository và revision không.
- Release notes và source diff có phù hợp với thay đổi được công bố không.
- Dependency graph mới có thêm package, source hoặc script lạ không.
- Package có bị yanked, deprecated hoặc thay owner gần đây không.

Nếu maintainer hoặc signing key bị nghi xâm phạm, không mặc định bản phát hành mới nhất là bản sửa đáng tin. Có thể cần chờ maintainer xác minh, dùng bản build nội bộ từ source đã review hoặc áp dụng workaround tạm thời. Việc build từ source cũng cần xác minh source revision, build environment và toolchain; nó không tự loại bỏ nguy cơ source đã bị chèn mã.

### Hash, chữ ký và provenance trong cập nhật

Hash/digest cho biết byte nhận được có khớp giá trị kỳ vọng hay không. Chữ ký cho biết nội dung hoặc metadata được ký bởi khóa được xác minh. Provenance mô tả source, builder và quy trình tạo artifact. Các bằng chứng này bổ sung cho nhau:

- Digest giúp cố định nội dung.
- Chữ ký giúp xác minh signer theo trust policy.
- Provenance giúp liên kết output với source và builder.
- SBOM giúp xác định thành phần có trong artifact.
- Advisory và scan giúp đánh giá rủi ro đã biết.

Không bằng chứng nào riêng lẻ chứng minh package hoàn toàn an toàn. Nếu nguồn phát hành bị xâm phạm, một package có thể có chữ ký hợp lệ nhưng vẫn độc hại.

## 7. Quy trình cập nhật thông thường bằng pull request

Một dependency bot có thể tạo pull request, nhưng quy trình review cần hiểu thay đổi và nguồn của nó. Không nên tự động merge mọi PR chỉ vì CI xanh.

Một pull request cập nhật nên bao gồm:

- Package và phiên bản cũ/mới.
- Lý do cập nhật: advisory, bug fix, maintenance hoặc định kỳ.
- Link advisory/release note từ nguồn chính thức.
- Thay đổi manifest và lockfile.
- Dependency graph diff hoặc SBOM diff khi phù hợp.
- Thay đổi registry, URL, namespace hoặc publisher.
- Digest/checksum/signature verification result.
- Kết quả build/test/security scan.
- Tác động tương thích và hướng rollback.
- Owner/reviewer chịu trách nhiệm.

### Review thay đổi

Reviewer cần chú ý:

- Có package mới nào được kéo vào không?
- Có thay đổi nguồn registry hoặc repository không?
- Có Git URL, script cài đặt hoặc binary tải trực tiếp mới không?
- Có package nào bị thay bằng package cùng tên từ nguồn khác không?
- Lockfile có bị cập nhật ngoài dự kiến không?
- Có thay đổi major version hoặc API không tương thích không?
- Có permission hoặc workflow nào thay đổi để phục vụ bản cập nhật không?
- Bản sửa có thực sự loại bỏ advisory trong SBOM sau build không?

Nếu PR chỉ cập nhật manifest nhưng không cập nhật lockfile, hoặc lockfile thay đổi nhiều package ngoài phạm vi, yêu cầu giải thích và tạo lại thay đổi từ môi trường chuẩn. Không sửa hash bằng tay để làm pipeline pass khi chưa xác minh package.

## 8. Tự động hóa cập nhật mà vẫn giữ kiểm soát

Bot như Dependabot, Renovate hoặc công cụ nội bộ giúp phát hiện version mới và mở pull request. Tự động hóa có thể giảm thời gian phơi nhiễm nhưng cũng có thể tạo số lượng thay đổi lớn hoặc cập nhật package từ nguồn chưa được review.

Thiết kế bot:

- Chỉ theo dõi registry/repository đã phê duyệt.
- Giới hạn package và nhóm repository theo owner.
- Gộp patch/minor update khi rủi ro và tương thích cho phép.
- Tách major update hoặc thay đổi nguồn thành PR riêng.
- Không tự động thay đổi trust policy, registry URL hoặc signer policy.
- Giới hạn quyền bot ở mức tạo branch/PR; không cấp quyền deploy hoặc sửa branch protection.
- Yêu cầu required checks và review theo CODEOWNERS.
- Đặt giới hạn số PR mở để tránh quá tải reviewer.
- Có lịch kiểm tra và cơ chế xử lý advisory khẩn cấp ngoài lịch.
- Ghi log bot version, config version và nguồn advisory.

### Auto-merge có điều kiện

Auto-merge có thể phù hợp với cập nhật patch đã được kiểm soát nếu:

- Package và nguồn nằm trong allowlist.
- Lockfile diff chỉ chứa thay đổi dự kiến.
- Không có advisory hoặc cảnh báo supply chain mới.
- Test, scan, license và policy gate đạt.
- Không thay đổi workflow, build script, registry, namespace hoặc permission.
- Có owner chịu trách nhiệm và khả năng rollback.

Nếu một điều kiện không đạt hoặc dữ liệu không đầy đủ, chuyển sang review thủ công. Auto-merge không được bỏ qua required check hoặc dùng token có quyền rộng hơn bot cần.

## 9. Kiểm thử tương thích và chất lượng sau cập nhật

Một bản cập nhật có thể sửa lỗ hổng nhưng gây regression. Cần kiểm tra cả chức năng và security property.

Các lớp test:

1. **Build test:** xác nhận dependency resolve từ nguồn đúng và build hoàn tất.
2. **Unit/integration test:** xác minh hành vi ứng dụng và tương thích API.
3. **Security test:** SCA, SAST, secret scan, policy check và test cho lỗ hổng đã sửa.
4. **Compatibility test:** runtime, framework, OS, architecture và phiên bản toolchain.
5. **Performance test:** latency, memory, CPU và throughput nếu dependency ảnh hưởng đường chạy quan trọng.
6. **License/policy test:** xác minh license, export restriction hoặc chính sách sử dụng.
7. **Provenance/integrity test:** kiểm tra source, digest, signer và build metadata.
8. **SBOM comparison:** xác nhận package cũ được thay thế và không xuất hiện dependency ngoài dự kiến.

Không chỉ kiểm tra scanner không còn cảnh báo. Xác nhận fixed version thực sự được đưa vào artifact cuối, không có một version cũ khác vẫn nằm trong dependency graph hoặc container layer.

### Test cho advisory cụ thể

Nếu advisory mô tả một điều kiện khai thác có thể tái hiện an toàn, thêm regression test để xác nhận hành vi đã được sửa. Dùng fixture không chứa dữ liệu thật và tránh triển khai exploit vào môi trường production. Test cần kiểm tra cả đường vào ứng dụng và điều kiện lỗi đã được khắc phục.

## 10. Rollout và rollback

Sau khi cập nhật đã qua kiểm thử, triển khai theo mức độ rủi ro của ứng dụng và dependency.

Một rollout có thể gồm:

- Build release candidate từ commit đã review.
- Xác minh artifact digest, signature, provenance và SBOM.
- Deploy vào môi trường thử nghiệm.
- Chạy smoke test và security validation.
- Canary một phần traffic hoặc một nhóm service.
- Theo dõi lỗi, hiệu năng, log bảo mật và hành vi dependency.
- Mở rộng rollout khi các chỉ số đạt ngưỡng.
- Ghi nhận artifact digest và phiên bản dependency đã triển khai.

### Chuẩn bị rollback trước khi triển khai

Rollback cần xác định:

- Artifact trước đó có còn đáng tin và không chứa lỗ hổng đang xử lý không.
- Có thể quay về version trước hay cần hotfix khác.
- Schema/database/config có tương thích ngược không.
- Có thể pin lại lockfile hoặc image digest cũ không.
- Credential hoặc protocol có thay đổi khiến rollback không hoạt động không.
- Ai có quyền quyết định rollback và ai thực hiện.
- Sau rollback, advisory có cần được chấp nhận tạm thời với mitigation không.

Không rollback về artifact chứa package bị xác nhận độc hại hoặc lỗ hổng đang bị khai thác chỉ vì bản cập nhật gây lỗi. Trong trường hợp đó, dùng workaround an toàn, feature flag, tắt chức năng bị ảnh hưởng hoặc hotfix khác. Quyết định chấp nhận rủi ro phải có owner và thời hạn.

## 11. Kế hoạch xử lý khẩn cấp

Sự cố dependency cần playbook được chuẩn bị trước. Khi upstream bị xâm phạm hoặc lỗ hổng đang bị khai thác, thời gian xác định consumer và chặn nguồn quan trọng hơn việc tuân thủ chu kỳ cập nhật thông thường.

Kế hoạch nên xác định:

- Incident commander và nhóm bảo mật chịu trách nhiệm phân loại.
- Owner của registry/proxy và package ecosystem.
- Nhóm ứng dụng có thể tiêu thụ dependency.
- Người có quyền quarantine package, revoke credential và dừng release.
- Nguồn inventory/SBOM và cách truy vấn artifact consumer.
- Kênh liên lạc nội bộ và quy trình thông báo vendor/maintainer.
- Quy trình phê duyệt emergency change và break-glass.
- Tiêu chí khôi phục, rebuild và đóng sự cố.

### Khi nhận cảnh báo khẩn cấp

1. Ghi nhận advisory/incident ID, nguồn, thời điểm và package/version/digest bị ảnh hưởng.
2. Xác minh thông báo với maintainer, registry hoặc nguồn advisory chính thức khi có thể.
3. Xác định affected range và các bản sửa/workaround đã được xác nhận.
4. Tìm dependency trong manifest, lockfile, SBOM, cache, image và artifact đã phát hành.
5. Đánh giá service phơi nhiễm, khả năng khai thác, quyền runner và secret có thể bị truy cập.
6. Chọn biện pháp: cập nhật, pin về bản an toàn đã xác minh, tắt tính năng, chặn package hoặc cô lập service.
7. Đặt owner, deadline và tiêu chí hoàn tất.
8. Theo dõi advisory và cập nhật kết luận khi có thông tin mới.

Nếu có dấu hiệu mã độc hoặc publisher bị chiếm quyền, xử lý như supply-chain incident ngay cả khi chưa có CVE hoặc điểm severity.

## 12. Ứng phó khi package hoặc upstream bị xâm phạm

Khi package có dấu hiệu độc hại, không chỉ tạo PR nâng version. Cần ngăn nội dung tiếp tục được phân phối và tìm mọi nơi đã tiêu thụ nó.

### Ngăn phân phối

- Quarantine package/version/digest trong registry nội bộ hoặc proxy.
- Chặn upstream hoặc publisher liên quan theo quy trình khẩn cấp.
- Ngăn resolver chọn version bị ảnh hưởng.
- Xóa hoặc đánh dấu cache object sau khi bảo toàn bằng chứng.
- Tạm dừng promotion và release sử dụng package.
- Bảo vệ log, metadata, archive và audit record để điều tra.
- Không chỉ dựa vào việc upstream đã yank package; mirror/cache nội bộ có thể vẫn giữ nội dung.

### Xác định phạm vi

Tìm package/version/digest trong:

- Manifest và lockfile của mọi repository.
- Dependency graph và SBOM của artifact.
- Container image, base image và OS package inventory.
- Build cache, package cache và proxy/mirror.
- Artifact registry và release record.
- Deployment record của staging/production.
- Build log và network/proxy log trong khoảng thời gian ảnh hưởng.

Nếu package đã chạy script trên runner, kiểm tra process, filesystem, network egress và credential mà job có thể truy cập. Một dependency độc hại có thể tác động đến runner ngay cả khi artifact cuối không chứa file của package đó.

### Thu hồi credential và đánh giá artifact

Nếu runner có thể đọc token registry, cloud credential, signing key hoặc secret khác, đánh giá khả năng lộ và thu hồi/rotate theo mức độ ảnh hưởng. Không chờ bằng chứng chắc chắn về exfiltration nếu credential có quyền cao và đã nằm trong phạm vi mã độc.

Artifact được tạo trong khoảng thời gian bị ảnh hưởng cần được xác định bằng digest và provenance. Nếu không thể chứng minh artifact không bị tác động, quarantine và rebuild từ source/dependency đã xác minh trên runner sạch. Kiểm tra cả artifact đã deploy và release được sao chép sang registry khác.

## 13. Xử lý khi bản cập nhật gây sự cố

Không phải sự cố dependency nào cũng là upstream compromise. Bản cập nhật có thể làm thay đổi API, hiệu năng, behavior hoặc license.

Quy trình xử lý:

1. Dừng rollout ở phạm vi hiện tại.
2. Ghi nhận artifact digest và phiên bản dependency đã triển khai.
3. So sánh log, metric và lỗi với phiên bản trước.
4. Xác định dependency thay đổi trực tiếp hay bắc cầu.
5. Chọn rollback, pin lại phiên bản an toàn, hotfix hoặc workaround.
6. Kiểm tra rollback không đưa trở lại lỗ hổng hoặc package đã bị thu hồi.
7. Chạy lại regression test và security gate.
8. Cập nhật PR, release note và incident record.
9. Điều chỉnh test suite để phát hiện vấn đề tương tự trước rollout sau.

Không dùng việc rollback như một cách xóa bằng chứng. Giữ lại manifest, lockfile, SBOM, provenance và log của bản cập nhật gây sự cố để có thể điều tra.

## 14. Ngoại lệ và chấp nhận rủi ro có thời hạn

Có trường hợp chưa thể cập nhật ngay do breaking change, thiếu bản sửa, tương thích với hệ thống cũ hoặc vendor chưa hỗ trợ. Ngoại lệ cần được quản lý như một quyết định rủi ro, không phải comment trong ticket.

Hồ sơ ngoại lệ nên có:

- Package, ecosystem, version, source và digest.
- Advisory/incident liên quan và affected range.
- Ứng dụng, artifact và environment bị ảnh hưởng.
- Lý do chưa cập nhật và bằng chứng kỹ thuật.
- Exposure, exploitability và tác động tiềm tàng.
- Mitigation thay thế, ví dụ tắt endpoint, chặn input, giới hạn network hoặc loại bỏ feature.
- Owner chịu trách nhiệm và approver có thẩm quyền.
- Ngày hết hạn và ngày review tiếp theo.
- Điều kiện tự động đóng ngoại lệ khi fixed version được phát hành.
- Kế hoạch cập nhật hoặc thay dependency.

Ngoại lệ P0/P1 cần approval cấp phù hợp và thời hạn ngắn. Không để ngoại lệ vô thời hạn hoặc được sao chép sang repository khác mà không đánh giá. Nếu advisory thay đổi hoặc exploit được phát hiện, đánh giá lại ngay.

### VEX và trạng thái affected

Nếu tổ chức dùng Vulnerability Exploitability eXchange (VEX), có thể ghi trạng thái affected, not affected, fixed hoặc under investigation theo chuẩn và policy đang áp dụng. Mỗi kết luận cần có justification và evidence. Không dùng not affected chỉ vì scanner không tìm thấy code path nếu chưa đánh giá cách package được build và thực thi.

## 15. Tình huống thực tế: package phát hành bị xâm phạm

Giả sử một package phổ biến được maintainer phát hành version mới sau khi tài khoản publish bị chiếm. Version đó chứa install script bất thường. Một số repository đã tự động cập nhật và chạy build trên runner có token đọc registry.

**Tài sản bị đe dọa:** source code, token registry, cloud session, signing credential, artifact và môi trường deploy.

**Đường sự cố:** maintainer account bị chiếm → package version độc hại được publish → bot tạo update PR hoặc resolver chọn version mới → install script chạy trong runner → credential có thể bị đọc → artifact có thể bị sửa hoặc dữ liệu bị gửi ra ngoài.

**Dấu hiệu cần tìm:** release ngoài lịch, maintainer/key thay đổi, digest hoặc source diff bất thường, install script mới, network egress lạ, package xuất hiện trong SBOM và build log.

**Kiểm soát tức thời:** quarantine version/digest, chặn upstream, dừng promotion/release, tìm consumer qua SBOM và lockfile, bảo toàn cache/log, thu hồi credential có thể bị truy cập.

**Khôi phục:** pin vào version đã xác minh hoặc bản sửa được maintainer xác nhận; rebuild trên runner sạch; xác minh provenance, signature và digest; triển khai có kiểm soát; kiểm tra artifact đã phát hành và environment đã nhận bản bị ảnh hưởng.

**Điều kiện đóng sự cố:** mọi consumer đã được xác định; package độc hại bị chặn khỏi nguồn phân phối; credential có nguy cơ đã được xử lý; artifact bị ảnh hưởng được quarantine hoặc thay thế; các pipeline dùng nguồn sạch; ngoại lệ còn lại có owner và thời hạn.

## 16. Kiểm thử playbook trước khi xảy ra sự cố

Playbook chỉ hữu ích nếu đội ngũ có thể thực hiện trong thời gian cần thiết. Nên diễn tập bằng package fixture và registry sandbox.

Kịch bản diễn tập:

- Advisory nghiêm trọng xuất hiện cho dependency bắc cầu.
- Package version bị yanked sau khi đã được cache.
- Digest registry khác digest lockfile.
- Publisher signing key bị thu hồi.
- Proxy trả package từ upstream không được phê duyệt.
- Một package bị nghi độc hại đã chạy install script trên runner.
- Bot cập nhật tự động mở nhiều PR chứa package bị ảnh hưởng.
- Artifact đã được phát hành và triển khai trước khi advisory xuất hiện.

Đo thời gian từ phát hiện đến xác định consumer, quarantine, thu hồi credential, rebuild và triển khai bản sửa. Ghi lại bước nào phụ thuộc vào thao tác thủ công, dữ liệu inventory nào thiếu và quyền nào không rõ owner.

Không dùng package độc hại thực hoặc credential production trong diễn tập. Fixture cần có tên/digest giả, key thử nghiệm và tài nguyên sandbox.

## 17. Ví dụ quy trình cập nhật có kiểm soát

Ví dụ dưới đây là **mã giả mô tả policy**, không phải cấu hình dùng trực tiếp cho một nền tảng cụ thể:

```yaml
dependency_update:
  intake:
    sources:
      - approved_advisory_feeds
      - approved_registries
      - maintainer_security_notices
    require_package_identity: true

  assessment:
    record:
      - affected_range
      - deployed_consumers
      - exploit_status
      - exposure
      - owner
      - priority
    upstream_compromise:
      route_to_incident_response: true

  candidate:
    require:
      - approved_source
      - immutable_version_or_digest
      - integrity_verification
      - signer_policy_when_available
      - provenance_when_available
    reject_unexpected_source_change: true

  pull_request:
    require:
      - manifest_and_lockfile_review
      - dependency_graph_diff
      - build_and_test
      - security_scan
      - compatibility_check
      - code_owner_approval_for_source_changes

  release:
    require:
      - verified_artifact_digest
      - sbom_and_provenance
      - deployment_approval
      - rollback_plan

  emergency:
    quarantine_affected_package: true
    block_release_until_scope_known: true
    revoke_exposed_credentials: true
    rebuild_on_clean_runner: true
    retain_audit_evidence: true
```

Policy này cần được triển khai thành workflow, registry rule, branch protection, identity permission và incident procedure có thể thực thi. Một trường trong YAML không tạo ra enforcement nếu không có thành phần kiểm tra và chặn tương ứng.

## 18. Kiểm toán và chỉ số vận hành

Audit record nên liên kết:

advisory/incident ID → package identity → affected version/digest → source registry → repository/lockfile → build run → artifact digest → deployment environment → decision/approval → remediation

Theo dõi:

- Thời gian từ advisory đến triage.
- Thời gian từ triage đến quarantine hoặc mitigation.
- Thời gian từ fixed version đến artifact được triển khai.
- Tỷ lệ dependency có owner và inventory đầy đủ.
- Tỷ lệ build phát hành có SBOM/provenance.
- Số dependency ngoài allowlist hoặc thay đổi source bất ngờ.
- Số package bị quarantine và số consumer được xác định.
- Số ngoại lệ còn hiệu lực và thời gian đến hạn.
- Tỷ lệ emergency update có regression test và rollback plan.
- Số lần rebuild từ runner sạch sau upstream incident.
- Số artifact bị thu hồi hoặc thay thế.

Không tối ưu chỉ số bằng cách đóng advisory nhanh hoặc giảm số finding. Đo cả độ chính xác của quyết định, chất lượng bằng chứng và thời gian giảm exposure thực tế.

## 19. Những lỗi thường gặp

- Chỉ dựa vào CVSS mà không đánh giá exploitability và exposure.
- Không có inventory để tìm dependency bắc cầu hoặc artifact đã triển khai.
- Tự động merge dependency bot mà không review nguồn và lockfile.
- Chấp nhận version mới chỉ vì số version lớn hơn.
- Tin chữ ký hợp lệ dù signer hoặc publisher đang bị xâm phạm.
- Cập nhật manifest nhưng không xác minh dependency graph cuối cùng.
- Chỉ scan source mà không scan artifact hoặc image đã build.
- Quarantine package ở upstream nhưng quên proxy/mirror/cache nội bộ.
- Rollback về version cũ đã bị xác nhận vulnerable hoặc malicious.
- Rebuild trên runner persistent có thể đã bị xâm nhập.
- Không rotate credential dù install script có thể đọc token.
- Không truy vết artifact đã được triển khai.
- Ngoại lệ không có owner hoặc ngày hết hạn.
- Không diễn tập playbook và không biết ai có quyền chặn release.

## 20. Lộ trình triển khai

Có thể triển khai theo thứ tự:

1. **Tạo inventory:** kết hợp manifest, lockfile, dependency graph, SBOM, registry log và artifact/deployment record.
2. **Chuẩn hóa advisory intake:** xác định nguồn, ID, affected range, fixed version và owner xử lý.
3. **Xây dựng risk triage:** kết hợp severity, exploit status, reachability, exposure, quyền runner và tác động tài sản.
4. **Chuẩn hóa update PR:** bot mở PR nhưng required checks, lockfile review và source verification vẫn bắt buộc.
5. **Xác minh candidate:** nguồn, publisher, digest, chữ ký, provenance và dependency graph.
6. **Bổ sung compatibility gate:** build, test, security scan, SBOM diff và rollout thử.
7. **Chuẩn bị rollback:** giữ artifact đã xác minh, cấu hình triển khai và điều kiện không được rollback.
8. **Viết incident playbook:** quarantine, scope, revoke, rebuild, artifact review và recovery.
9. **Diễn tập:** dùng fixture cho advisory, malicious release, key compromise và cache contamination.
10. **Đo và cải tiến:** theo dõi thời gian xử lý, inventory coverage, ngoại lệ và kết quả diễn tập.

## 21. Danh sách kiểm tra trước khi đóng cập nhật hoặc sự cố

- [ ] Dependency được định danh bằng ecosystem, namespace, version và source.
- [ ] Inventory/SBOM xác định được artifact và environment đang tiêu thụ package.
- [ ] Advisory được xác minh từ nguồn đáng tin và affected range được đối chiếu.
- [ ] Priority xét exploit status, exposure, reachability và quyền của workload.
- [ ] Candidate release có nguồn, publisher, digest và chữ ký/provenance được kiểm tra theo khả năng.
- [ ] Manifest và lockfile được review; không có source change ngoài dự kiến.
- [ ] Dependency graph diff và SBOM sau build phản ánh bản sửa mong đợi.
- [ ] Build, test, security, compatibility và policy gate đều đạt.
- [ ] Artifact được xác định bằng digest và liên kết với build run.
- [ ] Rollout có theo dõi và rollback plan đã được review.
- [ ] Package nghi bị xâm phạm đã được quarantine ở registry, proxy, mirror và cache liên quan.
- [ ] Credential có thể bị truy cập trong build đã được đánh giá và thu hồi/rotate khi cần.
- [ ] Artifact và deployment trong khoảng ảnh hưởng đã được xác định.
- [ ] Rebuild dùng runner sạch và dependency đã xác minh.
- [ ] Ngoại lệ có owner, approver, mitigation và ngày hết hạn.
- [ ] Audit record liên kết advisory, package, build, artifact, deployment và quyết định.
- [ ] Playbook đã được diễn tập và các điểm thiếu dữ liệu/quyền đã được khắc phục.

## Kết luận

Cập nhật dependency là một thay đổi có kiểm soát đối với chuỗi cung ứng build. Cần có inventory đủ sâu để tìm consumer, triage dựa trên tác động thực tế, xác minh publisher và nội dung, review manifest/lockfile, chạy security và compatibility gate, rồi rollout với kế hoạch rollback. Bot có thể tăng tốc phát hiện và đề xuất, nhưng không thay thế việc xác minh nguồn và quyết định rủi ro.

Khi package hoặc upstream bị xâm phạm, chuyển ngay sang quy trình sự cố: quarantine nguồn và cache, xác định artifact bị ảnh hưởng, thu hồi credential có nguy cơ, rebuild trên runner sạch và xác minh output trước khi khôi phục. Bằng chứng liên kết package, build run, artifact digest và deployment giúp tổ chức biết chính xác điều gì đã đi vào phần mềm và chứng minh rằng biện pháp khắc phục đã hoàn tất.
