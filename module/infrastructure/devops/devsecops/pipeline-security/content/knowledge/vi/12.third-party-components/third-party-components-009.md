# Quản lý thành phần ngừng duy trì hoặc bị nghi chiếm quyền

Pipeline CI/CD phụ thuộc vào nhiều thành phần bên ngoài repository: thư viện trực tiếp và gián tiếp, action/plugin, image nền, công cụ build, package manager, runner image, module IaC, script tải về và dịch vụ tích hợp. Những thành phần này có thể trở thành điểm yếu khi nhà cung cấp ngừng duy trì, bản phát hành không còn được vá, tài khoản phát hành bị chiếm quyền hoặc gói bị thay thế bằng nội dung độc hại.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần có quy trình riêng để xử lý hai tình huống có liên quan nhưng khác nhau: **thành phần ngừng duy trì (end-of-life, EOL)** và **thành phần bị nghi chiếm quyền hoặc xâm phạm (suspected compromise)**. EOL thường tạo ra rủi ro tích lũy vì không còn bản vá hoặc hỗ trợ; nghi bị chiếm quyền đòi hỏi phản ứng sự cố vì mã, gói hoặc quy trình phát hành có thể đã bị kiểm soát trái phép. Cả hai trường hợp đều cần biết thành phần nằm ở đâu, được thực thi trong ngữ cảnh nào, có quyền gì và artifact nào đã chịu ảnh hưởng.

## 1. Nhận diện hai trạng thái rủi ro

### Thành phần ngừng duy trì

Một thành phần được xem là EOL hoặc không còn được hỗ trợ khi nhà cung cấp/chủ dự án thông báo kết thúc hỗ trợ, ngừng phát hành bản vá, kho mã bị lưu trữ hoặc không còn người duy trì có trách nhiệm. Một dự án vẫn có commit mới không nhất thiết được duy trì an toàn; cần xác minh ai chịu trách nhiệm xử lý lỗ hổng và phát hành bản vá.

Rủi ro thường gặp:

- Lỗ hổng mới được công bố nhưng không có bản vá chính thức.
- Phiên bản runtime, compiler hoặc package không còn tương thích với nền tảng được hỗ trợ.
- Chứng thư, khóa ký, endpoint hoặc registry của nhà cung cấp hết hạn hoặc bị đóng.
- Không có người xử lý báo cáo bảo mật, issue hoặc sự cố chuỗi cung ứng.
- Nhóm nội bộ buộc phải tự duy trì fork nhưng chưa có năng lực, quy trình review và phát hành an toàn.

### Thành phần bị nghi chiếm quyền

Nghi ngờ compromise xuất hiện khi có dấu hiệu tài khoản maintainer, kho mã, pipeline phát hành, registry, khóa ký hoặc hạ tầng build của nhà cung cấp bị truy cập trái phép. Dấu hiệu có thể là bản phát hành bất thường, thay đổi mã không giải thích được, chữ ký hoặc provenance không hợp lệ, package có hành vi mới ngoài phạm vi chức năng, thông báo sự cố từ nhà cung cấp hoặc cảnh báo từ đội ứng phó sự cố.

Rủi ro thường gặp:

- Phiên bản package/action/image bị thay bằng nội dung độc hại hoặc phát hành từ tài khoản bị chiếm.
- Dependency bị cài cắm mã thực thi trong lifecycle hook, plugin, script khởi tạo hoặc bước build.
- Khóa ký, token publish hoặc credential registry bị đánh cắp.
- Bản build không được tạo từ revision và quy trình đã công bố.
- Thành phần bị xâm phạm đọc secret, sửa artifact, thay đổi workflow hoặc truy cập hệ thống triển khai.

Không đồng nhất một cảnh báo CVE với bằng chứng compromise. Lỗ hổng đã biết thường cần đánh giá khả năng khai thác và bản vá; dấu hiệu phát hành trái phép cần được xử lý như một sự cố chuỗi cung ứng ngay cả khi chưa có CVE.

## 2. Duy trì danh mục thành phần và quan hệ phụ thuộc

Không thể xử lý thành phần EOL hoặc bị xâm phạm nếu không biết chúng đang được dùng ở đâu. Duy trì danh mục thành phần cho cả mã ứng dụng và hạ tầng CI/CD.

Danh mục nên bao gồm:

- Package trực tiếp và gián tiếp, phiên bản đã resolve, lockfile, package manager và nguồn registry.
- Action, plugin, reusable workflow, extension và script tải từ bên ngoài.
- Image container, image runner, image nền và digest được dùng trong build/test/deploy.
- Compiler, SDK, runtime, build tool, scanner, IaC provider và công cụ ký.
- Module IaC, chart, manifest, template và binary được tải trước khi triển khai.
- Dịch vụ SaaS/tích hợp bên ngoài, tài khoản ứng dụng, quyền, webhook và nhà cung cấp chịu trách nhiệm.
- SBOM, provenance, chữ ký, kết quả scan, owner và môi trường sử dụng.

Với mỗi thành phần, ghi tối thiểu tên định danh, phiên bản/digest, nguồn, chủ sở hữu nội bộ, người duy trì upstream, ngày phát hành, trạng thái hỗ trợ, mức quan trọng, repository/workflow sử dụng và cách cập nhật. Ghi lại cả dependency gián tiếp vì package cấp cao có thể kéo theo một thành phần EOL hoặc bị compromise mà nhóm ứng dụng không khai báo trực tiếp.

SBOM giúp lập danh sách thành phần trong artifact nhưng không tự chứng minh thành phần là an toàn hoặc artifact không bị thay đổi. Kết hợp SBOM với lockfile, digest, provenance, thông tin nguồn và lịch sử build để truy vết.

## 3. Xác định phạm vi ảnh hưởng

Khi phát hiện một thành phần có vấn đề, câu hỏi đầu tiên là nó xuất hiện ở đâu và có thể tác động đến tài sản nào. Tìm theo tên package, namespace, phiên bản, digest, commit, image ID, action reference và nguồn registry.

Lần theo các mối quan hệ:

1. **Repository:** repository nào khai báo hoặc kéo thành phần vào qua dependency gián tiếp?
2. **Workflow/job:** job nào tải, cài đặt, import hoặc thực thi thành phần? Trigger nào có thể gọi job đó?
3. **Môi trường thực thi:** runner, container, build image, cache hoặc service nào đã chứa thành phần?
4. **Quyền:** tiến trình có thể đọc secret, token, source code, registry, khóa ký hoặc credential cloud nào?
5. **Artifact:** package, image, binary, SBOM hoặc provenance nào được tạo từ thành phần đó?
6. **Triển khai:** artifact nào đã được publish, promote hoặc chạy ở staging/production?
7. **Bằng chứng:** log, workflow run, digest, audit event và phê duyệt nào liên kết các bước?

Đối với nghi ngờ compromise, xác định khoảng thời gian có thể bị ảnh hưởng. Không chỉ tìm phiên bản hiện đang khai báo; kiểm tra lockfile cũ, cache, artifact lịch sử, runner image, tag registry và các bản phát hành đã triển khai. Một phiên bản đã bị xóa khỏi repository vẫn có thể còn trong image hoặc cache.

## 4. Đánh giá mức độ ưu tiên

Không phải mọi thành phần EOL đều có cùng mức rủi ro, và không phải mọi cảnh báo về nhà cung cấp đều chứng minh thành phần đã bị khai thác. Đánh giá theo khả năng tiếp xúc và tác động thực tế.

| Yếu tố | Câu hỏi đánh giá | Tác động đến ưu tiên |
|---|---|---|
| Trạng thái upstream | Có thông báo EOL, ngừng vá, kho bị archive hoặc mất maintainer không? | EOL không có phương án vá làm tăng mức cấp bách, nhất là với thành phần quan trọng. |
| Dấu hiệu compromise | Có bản phát hành trái phép, chữ ký sai, thay đổi bất thường hoặc cảnh báo xác nhận từ nhà cung cấp không? | Dấu hiệu xâm phạm đáng tin cần kích hoạt quy trình sự cố ngay. |
| Khả năng thực thi | Thành phần chỉ được lưu trữ hay được chạy trong build, test, deploy hoặc runtime? | Thành phần thực thi mã có khả năng tác động trực tiếp hơn. |
| Quyền được cấp | Có thể đọc secret, ghi repository/registry, ký artifact hoặc triển khai không? | Quyền càng rộng, phạm vi thiệt hại tiềm năng càng lớn. |
| Mức tiếp xúc | Có được tải trong mọi pipeline, từ fork hoặc từ mạng công cộng không? | Nguồn tiếp xúc rộng và tự động làm tăng khả năng lan truyền. |
| Phạm vi sử dụng | Có trong nhiều repository, image nền hoặc dịch vụ production không? | Thành phần dùng chung có thể ảnh hưởng nhiều hệ thống. |
| Bản vá/thay thế | Có phiên bản đã xác minh hoặc giải pháp thay thế tương thích không? | Có phương án thay thế tin cậy giúp rút ngắn thời gian xử lý. |
| Khả năng truy vết | Có SBOM, digest, provenance và log để xác định artifact bị ảnh hưởng không? | Thiếu bằng chứng làm tăng thời gian điều tra và cần mở rộng phạm vi kiểm tra. |

Ưu tiên cao khi thành phần bị nghi compromise có thể thực thi trong runner đặc quyền, truy cập secret hoặc ảnh hưởng artifact đã phát hành. Với EOL, ưu tiên theo mức phơi nhiễm, lỗ hổng đã biết, quyền thực thi và khả năng cô lập; đặt thời hạn thay thế dựa trên rủi ro và yêu cầu vận hành.

## 5. Phản ứng ban đầu khi nghi ngờ compromise

Khi có dấu hiệu thành phần bị chiếm quyền, xử lý theo quy trình ứng phó sự cố chuỗi cung ứng. Không chờ có kết luận đầy đủ mới giới hạn đường phát hành có nguy cơ cao.

Các bước ban đầu:

1. **Ghi nhận cảnh báo:** lưu nguồn cảnh báo, thời điểm, package/phiên bản/digest, registry và bằng chứng ban đầu.
2. **Thông báo đúng chủ sở hữu:** kích hoạt nhóm security incident response, DevSecOps, chủ repository và người phụ trách nhà cung cấp.
3. **Tạm dừng sử dụng:** chặn tải hoặc thực thi phiên bản bị nghi ngờ trong các pipeline liên quan; tạm dừng publish/deploy nếu artifact có thể bị ảnh hưởng.
4. **Giữ bằng chứng:** bảo toàn log CI, registry audit, workflow revision, lockfile, SBOM, provenance, chữ ký, cache và artifact cần điều tra.
5. **Cô lập nguồn quyền:** đánh giá và thu hồi token, credential hoặc khóa ký có thể đã bị thành phần truy cập.
6. **Xác định phạm vi:** truy tìm repository, job, runner, artifact và môi trường đã sử dụng phiên bản liên quan.
7. **Thiết lập kênh cập nhật:** theo dõi thông báo chính thức từ nhà cung cấp và cập nhật trạng thái cho các nhóm bị ảnh hưởng.

Việc dừng pipeline hoặc khóa package cần có phạm vi rõ ràng để tránh xóa bằng chứng hoặc làm mất khả năng phát hành bản vá khẩn cấp. Nếu cần duy trì hoạt động, sử dụng quy trình phát hành dự phòng đã được phê duyệt, với nguồn và artifact được xác minh độc lập.

## 6. Cô lập và ngăn thành phần tiếp tục đi vào pipeline

Sau khi xác định thành phần hoặc phiên bản bị ảnh hưởng, áp dụng biện pháp ngăn chặn theo từng lớp:

- Chặn phiên bản/digest trong policy dependency, allowlist, proxy hoặc registry nội bộ.
- Tạm dừng action/plugin/reusable workflow có nguồn hoặc revision bị nghi ngờ.
- Pin các tham chiếu còn lại vào revision/digest đã xác minh; không dùng tag di động làm cơ sở tin cậy.
- Vô hiệu hóa cache có thể chứa package hoặc image bị ảnh hưởng; kiểm tra nguồn tạo cache trước khi tái sử dụng.
- Tạm ngừng build/publish/deploy từ runner hoặc image build bị nghi compromise; tạo môi trường sạch từ image đã xác minh.
- Thu hẹp hoặc thu hồi credential mà thành phần có thể đã đọc, bao gồm token registry, cloud, deploy và signing.
- Nếu nhà cung cấp phát hành cảnh báo chính thức, làm theo hướng dẫn ứng phó và kiểm tra phạm vi phiên bản/khóa được công bố.

Không chỉ xóa package khỏi lockfile rồi tiếp tục chạy job trên runner cũ. Nếu runner hoặc build environment có thể đã chạy mã độc, cần xem xét tái tạo runner, thu hồi credential, xóa workspace/cache liên quan và xác minh các artifact tạo ra trong khoảng thời gian nghi vấn.

## 7. Bảo toàn và phân tích bằng chứng

Điều tra cần phân biệt giữa bằng chứng xác nhận và giả thuyết. Ghi lại nguồn dữ liệu, thời gian thu thập, người thu thập và cách bảo toàn. Không sửa artifact hoặc log gốc trước khi lưu bản sao có kiểm soát.

Các nguồn bằng chứng thường cần xem:

- Commit, tag, release metadata, maintainer signature và lịch sử thay đổi upstream.
- Lockfile, package manager log, registry metadata, checksum/digest và lịch sử tải.
- Action/plugin reference, reusable workflow revision, image digest và runner image.
- CI run ID, job log, environment, network egress log và audit event của credential.
- SBOM, provenance, attestation, chữ ký và kết quả security gate.
- Artifact đã publish, manifest triển khai, digest runtime và lịch sử promote/rollback.
- Log truy cập secret manager, cloud STS, registry, hệ thống ký và môi trường đích.

Nếu có thể, so sánh nội dung phiên bản bị nghi ngờ với bản phát hành đã xác minh trước đó và nguồn upstream đáng tin. Phân tích cần được thực hiện trong môi trường cô lập, không thực thi thành phần nghi độc hại trên runner hoặc máy vận hành đang có credential thật.

## 8. Thay thế thành phần EOL hoặc bị xâm phạm

Chọn phương án thay thế dựa trên mức tin cậy và khả năng duy trì lâu dài:

1. **Nâng cấp lên phiên bản được hỗ trợ:** xác minh release, chữ ký/digest, provenance, changelog và hướng dẫn migration từ nguồn chính thức.
2. **Chuyển sang thành phần thay thế:** đánh giá chức năng, quyền, tương thích, nguồn phát hành, chu kỳ hỗ trợ và khả năng audit.
3. **Duy trì fork nội bộ có kiểm soát:** chỉ dùng khi có lý do kỹ thuật rõ ràng, owner, quy trình nhận bản vá, review độc lập, build và phát hành riêng. Fork không tự động an toàn hơn upstream.
4. **Loại bỏ thành phần:** xóa dependency, action hoặc công cụ không còn cần và xác minh không còn đường tham chiếu gián tiếp.

Trước khi chấp nhận bản thay thế:

- Xác minh nguồn tải và danh tính nhà phát hành.
- Kiểm tra phiên bản/digest bất biến, chữ ký và provenance nếu có.
- Review thay đổi mã, dependency mới, script cài đặt và quyền được yêu cầu.
- Quét lỗ hổng, secret, license và cấu hình không an toàn.
- Kiểm thử tương thích, migration, hiệu năng và rollback trong môi trường không production.
- Cập nhật lockfile, SBOM, tài liệu và chính sách allowlist/blocklist.

Không thay một package EOL bằng package có tên gần giống chỉ dựa vào kết quả tìm kiếm. Xác minh namespace, repository chính thức, publisher và lịch sử phát hành để tránh nhầm package hoặc dependency confusion.

## 9. Làm sạch và build lại artifact bị ảnh hưởng

Nếu thành phần bị nghi compromise đã được dùng trong build, cần xác định artifact nào có thể chứa nội dung bị ảnh hưởng. Không giả định build thành công hoặc scanner không báo lỗi có nghĩa artifact sạch.

Quy trình đề xuất:

1. Xác định khoảng thời gian và revision nguồn đã dùng thành phần bị nghi ngờ.
2. Tra cứu workflow run, builder, dependency resolution, image digest và artifact digest.
3. Đánh dấu artifact bị ảnh hưởng để ngăn promote hoặc triển khai tiếp; nếu đã chạy, xác định môi trường và chủ sở hữu.
4. Tạo runner/build environment sạch từ image đã xác minh; không tái sử dụng cache hoặc workspace có thể bị nhiễm.
5. Khóa dependency và công cụ vào phiên bản đã xác minh; kiểm tra nguồn, digest, chữ ký và provenance.
6. Build lại từ revision đã review, tạo SBOM/provenance mới và chạy security gate.
7. Ký và publish artifact mới; ghi nhận quan hệ thay thế với artifact cũ.
8. Triển khai theo quy trình phê duyệt, xác minh digest thực tế đang chạy và theo dõi sau phát hành.

Nếu không thể tái tạo chính xác build cũ, ghi rõ giới hạn, thay đổi đầu vào và lý do. Không tuyên bố artifact đã được làm sạch nếu thiếu bằng chứng về nguồn và môi trường build.

## 10. Quản lý ngoại lệ cho thành phần EOL

Đôi khi thành phần EOL chưa thể thay thế ngay do tương thích, chứng nhận hoặc ràng buộc vận hành. Ngoại lệ phải có thời hạn và biện pháp giảm thiểu cụ thể, không trở thành trạng thái mặc định.

Hồ sơ ngoại lệ nên có:

- Thành phần, phiên bản/digest, repository, artifact và môi trường chịu ảnh hưởng.
- Lý do chưa thể nâng cấp hoặc thay thế, cùng các phương án đã đánh giá.
- Lỗ hổng và mức phơi nhiễm đã biết; quyền và đường thực thi liên quan.
- Biện pháp giảm thiểu như cô lập network, loại bỏ chức năng không dùng, giới hạn quyền, chặn trigger không đáng tin hoặc pin nguồn đã xác minh.
- Người chịu trách nhiệm, người phê duyệt, ngày hết hạn và mốc chuyển đổi.
- Điều kiện thu hồi ngoại lệ sớm, ví dụ xuất hiện exploit, cảnh báo compromise hoặc có bản thay thế được hỗ trợ.

Không dùng ngoại lệ EOL để cho phép tiếp tục một thành phần đang bị nghi compromise mà chưa qua điều tra. Trường hợp compromise cần quy trình ứng phó sự cố và quyết định dựa trên bằng chứng.

## 11. Ngăn tái diễn bằng chính sách chuỗi cung ứng

Sau khi xử lý, cập nhật các kiểm soát để phát hiện sớm hơn:

- Duy trì SBOM cho artifact phát hành và có khả năng truy vấn theo package, phiên bản, digest.
- Theo dõi thông báo EOL, security advisory, release và thay đổi trạng thái maintainer của thành phần quan trọng.
- Pin dependency, action, plugin và image vào phiên bản hoặc digest bất biến; kiểm soát cập nhật tự động bằng review.
- Ưu tiên registry/proxy nội bộ có audit, allowlist nguồn và khả năng chặn phiên bản bị thu hồi.
- Xác minh chữ ký, checksum/digest và provenance theo policy trước khi dùng thành phần hoặc artifact.
- Giới hạn quyền publish của maintainer/bot và bảo vệ tài khoản, khóa ký, token phát hành.
- Tách job tải dependency, build, ký, publish và deploy theo quyền cần thiết.
- Theo dõi thay đổi dependency, workflow, runner image và script bootstrap như thay đổi bảo mật.
- Có playbook xử lý package bị thu hồi, khóa ký bị lộ và nhà cung cấp bị compromise.

Tự động cập nhật dependency có thể giảm thời gian tồn tại của lỗ hổng nhưng cần kiểm soát nguồn và review. Không tự động chấp nhận mọi phiên bản mới chỉ vì nó mới hơn; thay đổi phiên bản phải qua kiểm tra tương thích và chính sách bảo mật.

## 12. Ví dụ quy trình xử lý thành phần bị nghi xâm phạm

```mermaid
flowchart TD
    A[Advisory or suspicious release detected] --> B[Identify component and affected versions]
    B --> C[Trace repositories, jobs, runners and artifacts]
    C --> D[Preserve logs, digests and provenance]
    D --> E[Contain: block version and pause affected release path]
    E --> F[Revoke exposed credentials and isolate builders]
    F --> G[Verify trusted replacement or remove component]
    G --> H[Clean rebuild and regenerate SBOM/provenance]
    H --> I[Security gates and approval]
    I --> J[Publish and deploy verified digest]
    J --> K[Monitor, audit and close incident]
```

Các bước có thể diễn ra song song khi nhóm ứng phó đủ năng lực, nhưng cần một người điều phối giữ danh sách quyết định, bằng chứng và trạng thái từng repository. Không mở lại đường phát hành chỉ vì phiên bản mới đã xuất hiện; phải xác minh nguồn, builder, credential và artifact.

## 13. Checklist quản lý EOL và nghi compromise

- [ ] Danh mục bao phủ dependency trực tiếp/gián tiếp, action/plugin, image, toolchain, runner và dịch vụ tích hợp.
- [ ] Mỗi thành phần có owner, nguồn, phiên bản/digest, trạng thái hỗ trợ và repository sử dụng.
- [ ] Có SBOM/lockfile và khả năng truy vết thành phần đến artifact đã phát hành.
- [ ] Có quy trình tiếp nhận thông báo EOL, advisory và cảnh báo compromise.
- [ ] Đã phân biệt lỗ hổng đã biết với dấu hiệu phát hành hoặc tài khoản bị xâm phạm.
- [ ] Đánh giá khả năng thực thi, quyền, phạm vi tiếp xúc và artifact/môi trường bị ảnh hưởng.
- [ ] Khi nghi compromise, đã chặn phiên bản/nguồn, giữ bằng chứng và tạm dừng đường phát hành liên quan.
- [ ] Credential, token và khóa ký có thể đã bị lộ được đánh giá và thu hồi/rotation.
- [ ] Runner, workspace, cache và image build bị nghi nhiễm được cô lập hoặc tái tạo sạch.
- [ ] Bản thay thế có nguồn, digest, chữ ký/provenance và kết quả kiểm tra được xác minh.
- [ ] Artifact bị ảnh hưởng được truy vết, ngăn promote và build lại khi cần.
- [ ] Ngoại lệ EOL có owner, biện pháp giảm thiểu, phê duyệt và ngày hết hạn.
- [ ] Policy allowlist/blocklist, pinning, registry proxy và security gate được cập nhật.
- [ ] Có audit trail cho quyết định, hành động, artifact mới và triển khai phục hồi.

## 14. Hồ sơ cần lưu để kiểm toán và đóng sự cố

Với mỗi thành phần EOL hoặc nghi compromise, duy trì hồ sơ gồm:

1. **Danh tính thành phần:** tên, namespace, phiên bản/digest, nguồn, publisher/maintainer và trạng thái hỗ trợ.
2. **Phạm vi sử dụng:** repository, lockfile, workflow, runner, image, artifact và môi trường triển khai liên quan.
3. **Đánh giá rủi ro:** advisory, dấu hiệu compromise, khả năng thực thi, quyền, mức tiếp xúc và tác động.
4. **Bằng chứng:** log tải/build, registry audit, chữ ký, provenance, SBOM, digest và lịch sử triển khai.
5. **Containment:** phiên bản bị chặn, workflow tạm dừng, credential thu hồi, runner/cache cô lập và người phê duyệt.
6. **Khắc phục:** phiên bản thay thế, nguồn xác minh, kết quả kiểm tra, build mới, digest và phê duyệt phát hành.
7. **Ngoại lệ/đóng sự cố:** rủi ro còn lại, thời hạn, owner, hành động tiếp theo và tiêu chí đóng.

Đóng sự cố chỉ khi đã xác định được phạm vi hợp lý, đường phát hành bị ảnh hưởng được kiểm soát, credential liên quan được xử lý, artifact cần thiết được thay thế và bằng chứng phục hồi đã được lưu. Với thành phần EOL chưa thể thay thế, tiếp tục theo dõi ngoại lệ đến khi chuyển đổi hoàn tất.
