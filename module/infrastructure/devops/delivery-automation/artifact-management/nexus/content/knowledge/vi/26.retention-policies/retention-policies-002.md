# Kiểm tra khả năng cleanup theo edition và phiên bản

> **Chương:** Chính sách lưu giữ. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý và phân phối artifact trong chuỗi build/phát hành, bao gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## 1. Bài toán: có menu cleanup chưa có nghĩa mọi tính năng đều dùng được

Một đội platform muốn tự động xóa SNAPSHOT cũ, package không còn được tải và các version phát hành vượt số lượng cần giữ. Ở Nexus của họ, quản trị viên thấy Cleanup Policies nhưng không thấy lựa chọn giữ lại N version. Một môi trường khác có cùng policy name nhưng không có nút preview hoặc không hỗ trợ tiêu chí cần cho định dạng Docker.

Cleanup trong Nexus phụ thuộc nhiều điều kiện cùng lúc:

- Edition/license và entitlement đang áp dụng.
- Nexus Repository version và giao diện đang dùng (Classic UI hay Nexus One UI).
- Data Store (OrientDB, H2 hay PostgreSQL).
- Format của repository và tiêu chí cleanup được format hỗ trợ.
- Repository type (hosted/proxy), tag/manifest và metadata hiện có.
- Task thực thi cleanup, task dọn asset không còn dùng và compact blob store.

Vì vậy, trước khi thiết kế retention policy, cần lập ma trận khả năng theo từng instance thay vì suy luận từ một nút trên UI. Bài này tập trung vào cách kiểm tra edition/version, phân biệt tiêu chí có sẵn, hiểu tác động của soft-delete/hard-delete và xác nhận policy trước khi chạy production.

Sau bài này, người học có thể:

1. Xác định Cleanup Policies có được cấp quyền theo edition/license hay không.
2. Kiểm tra phiên bản Nexus, loại database và UI để xác định feature availability.
3. Phân biệt Component Age, Component Usage, Release Type, Retain Select Versions và Asset Name Matcher.
4. Xác định format nào hỗ trợ từng tiêu chí, gồm khác biệt mốc 3.70 và 3.95.
5. Giải thích vòng đời soft-delete, cleanup unused asset blobs và compact blob store.
6. Dùng preview, CSV và kiểm thử để giảm nguy cơ xóa nhầm.
7. Nhận diện advisory lỗi cleanup cũ và biết khi nào cần dừng task.

Thông tin phiên bản trong bài được đối chiếu với tài liệu Sonatype hiện hành tại ngày 30/11/2026. UI, edition và release cụ thể của instance phải được xác minh trước khi triển khai.

## 2. Kiểm tra edition/license trước khi thiết kế

Tài liệu Sonatype hiện hành liệt kê Cleanup Policies cho các entitlement Nexus Repository Pro, Pro+, Enterprise và Sonatype Cloud; Self-Hosted được hỗ trợ trong các edition có license tương ứng. Cleanup Policies API cũng ghi rõ chỉ có trong licensed Nexus Repository entitlements. Do đó, không được mặc định Nexus Repository Community Edition có đầy đủ Cleanup Policies chỉ vì instance có task bảo trì hoặc một số chức năng cleanup cũ.

| Edition/deployment | Khả năng Cleanup Policies theo tài liệu hiện hành | Việc cần xác minh |
| --- | --- | --- |
| Community Edition (self-hosted) | Không được liệt kê trong entitlement Cleanup Policies | Kiểm tra license/feature entitlement; không giả định API/policy UI Pro khả dụng |
| Nexus Repository Pro | Có Cleanup Policies khi license hợp lệ | Kiểm tra trạng thái license và database nếu dùng Retain Select Versions |
| Nexus Repository Pro+ | Có Cleanup Policies | Kiểm tra license/feature theo phiên bản; Pro+ không tự bỏ điều kiện database của từng tính năng |
| Nexus Repository Enterprise | Có Cleanup Policies | Xác nhận tenant/self-hosted entitlement và trách nhiệm vận hành |
| Sonatype Cloud | Có Cleanup Policies theo entitlement Cloud | Một số thao tác compact blob store được Sonatype quản lý tự động |

Edition trả lời câu hỏi instance có entitlement hay không; edition không tự xác nhận mọi cleanup criterion đều dùng được. Ví dụ, Retain Select Versions còn yêu cầu Nexus Repository Pro và PostgreSQL. Cần kiểm tra điều kiện riêng của tính năng đó.

Tài liệu tham khảo:

- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html)
- [Sonatype — Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html)
- [Sonatype — Cleanup Policies API](https://help.sonatype.com/en/cleanup-policies-api.html)

## 3. Lập inventory phiên bản, UI và database

Trước khi tạo policy, lập một bản ghi cho mỗi Nexus instance:

| Thuộc tính | Cách kiểm tra | Lưu lại |
| --- | --- | --- |
| Nexus version/build | System Information/About hoặc endpoint/version theo instance | Version đầy đủ, build number |
| Edition/license | License Management/Administration và thông tin subscription | Community/Pro/Pro+/Enterprise, trạng thái license |
| Deployment | Self-hosted, SAGE hoặc Sonatype Cloud | Owner vận hành và feature boundary |
| UI | Classic UI hay Nexus One UI | UI được dùng để cấu hình |
| Database | Data Store menu, cấu hình nexus.properties và cấu hình JDBC | OrientDB/H2/PostgreSQL |
| Repository format | Repositories view | Maven/npm/Docker/Raw/PyPI/... |
| Repository type | Hosted, proxy hoặc group | Policy gắn vào repository nào |
| Blob store | Repository/blob store settings | Blob store và storage backend |
| Retention owner | Catalog/runbook | Người duyệt và người vận hành |

### 3.1. Kiểm tra database

Với các bản Nexus có Data Store mới, tài liệu hỗ trợ Sonatype hướng dẫn kiểm tra file cấu hình data directory:

```properties
nexus.datastore.enabled=true
```

Khi thuộc tính này hiện diện, instance dùng H2 hoặc PostgreSQL thay cho OrientDB. Để phân biệt PostgreSQL, kiểm tra file cấu hình store của Nexus có PostgreSQL JDBC URL theo hướng dẫn Sonatype; nếu không có, có thể là H2. Có thể xác nhận từ Administration → Repository → Data Store nếu menu này xuất hiện.

Đường dẫn cấu hình có thể khác theo cách cài đặt/container/volume. Không sửa các file cấu hình này chỉ để thử nhận diện database; chỉ đọc và đối chiếu với hướng dẫn đúng phiên bản.

### 3.2. Kiểm tra UI

| Phiên bản/UI | Điều cần biết |
| --- | --- |
| Trước 3.95 | Không có các lựa chọn mới gắn policy vào repository cụ thể và Retain Select Versions trong New UI |
| 3.95 trở lên, Nexus One UI | Có các lựa chọn mới để áp policy vào selected repositories và giữ số version theo điều kiện hỗ trợ |
| Classic UI | Có màn hình tạo policy/preview kiểu cũ; một số format mới của Retain Select Versions yêu cầu chuyển sang Nexus One UI |

Mốc 3.95 là mốc giao diện/khả năng mới cho selected repositories và Retain Select Versions với các format bổ sung; nó không có nghĩa mọi format, database hay edition đều tự động đủ điều kiện.

## 4. Feature matrix: tiêu chí nào hỗ trợ theo format?

Cleanup criterion được quyết định theo format. Tài liệu Sonatype liệt kê các tiêu chí chính:

| Format | Component Age | Component Usage | Release Type | Retain Select Versions | Asset Name Matcher |
| --- | --- | --- | --- | --- | --- |
| Maven | Có | Có | Có | Có | Có |
| Docker | Có | Có | Không | Có¹ | Có |
| npm | Có | Có | Có | Có² | Có |
| NuGet | Có | Có | Có | Có² | Có |
| PyPI | Có | Có | Có | Có² | Có |
| Go | Có | Có | Có | Có² | Có |
| Helm | Có | Có | Có | Có² | Có |
| APT | Có | Có | Có | Có² | Có |
| YUM | Có | Có | Có | Có² | Có |
| Raw | Có | Có | Không | Không | Có |
| OCI | Có | Có | Có | Không | Không |
| Hugging Face | Không | Không | Không | Không | Không |
| Bower | Có³ | Có³ | Không | Không | Có³ |

Ghi chú về bảng:

1. Retain Select Versions cho Docker và Maven được hỗ trợ trên Classic UI. Docker cleanup chỉ đánh giá tagged manifests.
2. Các format bổ sung này được thêm từ 3.95; tùy format, sử dụng Nexus One UI và PostgreSQL.
3. Bower cleanup áp dụng cho proxy repositories.

Bảng trên là phần trích chọn để minh họa các format thường gặp; danh sách đầy đủ và thay đổi theo phiên bản phải đối chiếu bảng Cleanup Criteria by Format trên trang Sonatype. Một ô không hỗ trợ không thể được thay thế bằng cách nhập một tên criterion tương tự trong task.

### 4.1. Mốc phiên bản quan trọng

| Mốc | Khả năng được bổ sung | Điều kiện còn lại |
| --- | --- | --- |
| 3.70 | Retain Select Versions cho Maven và Docker | Nexus Repository Pro + PostgreSQL |
| 3.95 | Retain Select Versions mở rộng cho npm, APT, PyPI, Go, Helm, NuGet, Pub, RubyGems, Swift, Terraform, YUM | PostgreSQL và Nexus One UI; vẫn cần edition/license phù hợp |
| 3.95 | Áp Cleanup Policy vào một tập repository được chọn trong Nexus One UI | Cần dùng New UI và kiểm tra format/repository |

Với Maven, số version được so sánh theo version number và lựa chọn Releases; với Docker, tuổi của manifest được dùng để sắp xếp. Các format mới áp dụng quy tắc chuẩn hóa riêng: npm theo SemVer; PyPI theo PEP 440; NuGet theo quy tắc version NuGet; YUM theo RPM version comparison; Go/Helm/Terraform theo quy tắc tương ứng được Sonatype công bố.

Không tự so sánh version bằng sort chuỗi trong script ngoài rồi cho rằng kết quả giống Nexus. Ví dụ thứ tự lexicographic có thể đặt 10.0.0 trước/sau 2.0.0 sai với numeric/semantic ordering.

## 5. Hiểu từng cleanup criterion

Cleanup policy chỉ chọn component thỏa **tất cả** tiêu chí được cấu hình trong policy. Nếu thêm nhiều điều kiện, tập component đủ điều kiện sẽ bị thu hẹp theo phép AND; nhiều policy cùng gắn vào một repository có thể chồng lấn.

### 5.1. Component Age (Days)

Tiêu chí này dựa trên tuổi component:

- Hosted repository: tính theo thời điểm component được upload hoặc cập nhật.
- Proxy repository: tính theo thời điểm component được download lần đầu vào cache.

Ví dụ policy chỉ chọn component có tuổi trên 180 ngày. Điều này không có nghĩa “không ai dùng trong 180 ngày”; component vừa được upload nhưng không có lượt download vẫn có thể bị chọn khi đủ tuổi.

### 5.2. Component Usage (Days)

Tiêu chí này dựa trên thời gian kể từ lần tải gần nhất. Component chưa bao giờ được download dùng thời điểm publish/update làm mốc.

Ví dụ policy chọn component không được tải trong 90 ngày. Hãy cân nhắc package hiếm khi dùng nhưng phải có sẵn để rollback, build legacy hoặc khôi phục disaster recovery. Lượt download là tín hiệu sử dụng, không phải bằng chứng rằng artifact không còn quan trọng.

### 5.3. Release Type

Tách pre-release khỏi release chính thức. Cách nhận diện khác nhau theo format:

| Format | Ví dụ nhận diện pre-release theo tài liệu |
| --- | --- |
| Maven | Version chứa SNAPSHOT |
| npm | Version SemVer có dấu gạch nối cho prerelease |
| YUM | RPM header property release chứa alpha, beta, rc, pre, prerelease hoặc snapshot |
| Format khác | Xem đúng cleanup criteria theo format |

Không áp dụng một regex chung cho mọi package format. Tag Docker, version Maven và prerelease NuGet có semantics khác nhau.

### 5.4. Retain Select Versions

Cho phép giữ lại N version mới nhất của mỗi component thay vì chỉ dựa trên tuổi hoặc download activity. Ví dụ giữ 10 version mới nhất của package Maven Releases. Với Docker, quy tắc dùng age của manifest; không áp dụng số version theo kiểu so sánh SemVer.

Điều kiện bắt buộc theo tài liệu Sonatype:

- Nexus Repository Pro.
- PostgreSQL database.
- Format/version có hỗ trợ criterion.
- Với các format bổ sung từ 3.95, dùng Nexus One UI.

Nếu không thấy checkbox Number of Versions, kiểm tra đủ bốn điều kiện này trước khi kết luận UI lỗi.

### 5.5. Asset Name Matcher

Đây là criterion dựa trên component name, namespace hoặc repository path. Hỗ trợ regex khác nhau giữa database legacy OrientDB và môi trường H2/PostgreSQL.

**OrientDB:** dùng cú pháp regular expression kiểu Lucene; không tương thích trực tiếp với Perl PCRE hoặc Java Pattern. Khi không có wildcard, biểu thức có thể phải khớp toàn bộ tên.

**H2/PostgreSQL:** dùng Java regular expressions; có thể match một phần component path. Khi migrate sang PostgreSQL, Sonatype khuyến nghị điều chỉnh matcher để bao gồm dấu slash đầu path. Policy cũ có thể match khác hoặc xóa nhiều asset hơn sau migration nếu không được rà soát.

Trước migration database hoặc chuyển regex, chạy test trên path đại diện và preview policy. Không đưa một regex từ OrientDB sang H2/PostgreSQL mà không xác minh.

## 6. Vòng đời cleanup: soft-delete khác với giải phóng dung lượng

Cleanup không diễn ra trong một thao tác duy nhất:

```mermaid
flowchart TD
    A["Cleanup Policy gắn vào repository"] --> B["Preview / review candidates"]
    B --> C["Admin - Cleanup repositories using associated policies"]
    C --> D["Component bị soft-delete"]
    D --> E["Admin - Cleanup unused asset blobs"]
    E --> F["Blob được đánh dấu không còn dùng"]
    F --> G["Admin - Compact blob store"]
    G --> H["Blob bị hard-delete / reclaim space"]
```

### 6.1. Cleanup repositories using associated policies

Task này áp cleanup policy được gắn vào repository và soft-delete component thỏa điều kiện. Component không còn hiển thị trong UI nhưng blob vẫn chiếm dung lượng vật lý. Soft-delete giúp có cơ hội phục hồi khi xóa nhầm trước khi compact.

Trang Sonatype ghi cleanup service task được Nexus tự tạo và tự thêm lại sau restart nếu bị xóa; không cần tạo thủ công task trùng tên. Mặc định theo tài liệu hiện hành, cleanup service chạy mỗi giờ; kiểm tra schedule thực tế trên instance.

### 6.2. Cleanup unused asset blobs

Task theo format dọn các asset blob không còn được component sử dụng sau quá trình component cleanup. Nexus tạo task cho từng format khi repository format tương ứng được thêm; mặc định các task chạy theo chu kỳ ngắn (tài liệu ghi mỗi 30 phút). Có delay property để tránh soft-delete file vẫn đang upload:

```properties
nexus.assetBlobCleanupTask.blobCreatedDelayHour=1
nexus.assetBlobCleanupTask.blobCreatedDelayMinute=60
```

Kiểm tra đúng tên property và đơn vị theo version; không thêm property mẫu vào production chỉ vì thấy trong tài liệu. Giá trị delay phải đủ để không đánh dấu blob đang upload hoặc mới tạo là unused.

### 6.3. Compact blob store

Task Admin - Compact blob store giải phóng dung lượng bằng cách hard-delete blob đã soft-delete. Đây là bước có tác động lâu dài: sau khi compact, việc phục hồi component không còn đơn giản như trước đó.

- Lên lịch compact vào giờ thấp tải.
- Chạy cho từng blob store cần reclaim.
- Bảo đảm backup có thể khôi phục và đã được kiểm tra.
- Tránh compact cùng lúc với task bảo trì xung đột hoặc migration.
- Với Nexus Cloud, compact task được quản lý và lên lịch tự động; tài liệu ghi blob soft-delete phải đủ 3 ngày mới được compact, sau đó storage nền có thể giữ dữ liệu tối đa 45 ngày trước khi xóa vĩnh viễn.
- Với Nexus Repository 3.80 trở lên, compact task có thuộc tính Blobs Older Than để giữ blob đã xóa mềm thêm một số ngày trước khi xóa vĩnh viễn; mặc định 0 ngày.

Đừng đo dung lượng được giải phóng ngay sau policy run. Component có thể đã soft-delete nhưng blob vẫn tồn tại đến khi unused blob cleanup và compact hoàn tất; object storage còn có thể có lifecycle/version retention riêng.

## 7. Preview, CSV và kiểm soát trước khi chạy

Sonatype khuyến nghị preview kết quả trước khi chạy cleanup trên production. Preview cho biết component nào sẽ được đánh dấu cleanup tại thời điểm truy vấn.

### 7.1. Preview không phải cam kết danh sách sẽ bị xóa

Preview là snapshot tại một thời điểm:

- Component mới được publish sau preview có thể thay đổi tập kết quả.
- Component được download sau preview có thể không còn thỏa Component Usage.
- Component được thay/update trong khi chờ task có thể có tuổi khác.
- Số lượng là gần đúng; kết quả thực tế có thể chênh lệch do thay đổi đồng thời.

Tài liệu ghi preview có timeout một phút để giảm ảnh hưởng hiệu năng. Với PostgreSQL, có thể tạo CSV chứa namespace, name, version và path; thời gian sinh phụ thuộc kích thước repository. Không coi preview là audit record đủ để thay thế backup hoặc phê duyệt.

### 7.2. Quy trình phê duyệt

Trước khi bật task:

1. Xác nhận edition/license, version, database, UI và format support.
2. Liệt kê repository được áp policy.
3. Kiểm tra criteria được ghép theo AND và các policy khác đang chồng lấn.
4. Tạo preview/CSV cho từng repository.
5. Phân loại candidate: SNAPSHOT/prerelease, proxy cache cũ, package release, package legacy/rollback.
6. Đối chiếu catalog owner và release support window.
7. Lưu preview, ngày chạy, policy version, reviewer và lý do.
8. Chỉ bật schedule sau khi owner dữ liệu phê duyệt.

Đối với release stable, cân nhắc giữ theo version N và thời gian support lâu hơn. Với snapshot hoặc cache proxy, có thể đặt tuổi/usage ngắn hơn nhưng phải bảo đảm pipeline còn tải được dependency khi cần.

## 8. API và quyền quản lý Cleanup Policies

Cleanup Policies API có từ Nexus Repository 3.70.0 theo tài liệu hiện hành và chỉ dùng trong licensed Nexus Repository entitlements. Quyền đọc cần nexus:settings.read; quản trị policy cần quyền settings edit tương ứng.

Endpoint thường dùng:

```text
GET    /service/rest/v1/cleanup-policies
GET    /service/rest/v1/cleanup-policies/{name}
POST   /service/rest/v1/cleanup-policies
PUT    /service/rest/v1/cleanup-policies/{name}
DELETE /service/rest/v1/cleanup-policies/{name}
```

Gán policy vào repository được thực hiện thông qua Repositories API. Do đó, tạo policy thành công chưa có nghĩa policy đã được áp vào repository.

Ví dụ liệt kê policy:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/cleanup-policies"
```

Trước khi POST/PUT, lấy schema từ OpenAPI/Swagger theo đúng instance. Không suy đoán field format, criteria ID hay regex syntax từ ví dụ của release khác. Không chạy DELETE policy trong automation nếu chưa xác định repository nào đang sử dụng policy đó.

### 8.1. Quyền tối thiểu

| Hoạt động | Quyền/nhóm quyền cần kiểm tra |
| --- | --- |
| Tạo/sửa cleanup policy | Administrator/settings permissions (ví dụ nexus:* theo tài liệu) |
| Đọc policy qua API | nexus:settings.read |
| Gán policy vào repository | Repository admin edit privilege cho format/repository |
| Sửa task cleanup | nx-tasks-update hoặc nx-tasks-all theo tài liệu Tasks |
| Theo dõi tác vụ | Quyền xem task/log tương ứng trên instance |

Chia tách người tạo policy, repository owner và người duyệt dữ liệu bị xóa. Automation dùng service account riêng; không cấp administrator cho job chỉ cần đọc preview.

## 9. Advisory về lỗi cleanup lịch sử: kiểm tra database và version

Sonatype công bố Critical Cleanup Policy Bug Advisory về lỗi có thể khiến cleanup policy vô tình xóa binary trong một số triển khai dùng H2 hoặc PostgreSQL. Phạm vi bị ảnh hưởng phải thỏa **đồng thời tất cả** điều kiện:

- Nexus Repository phiên bản 3.31.0 đến 3.41.0.
- Deployment dùng H2 hoặc PostgreSQL (migrate rõ ràng hoặc cài mới với database đó).
- Một hoặc nhiều repository đã được gắn Cleanup Policy.
- Policy có tiêu chí Component Age hoặc Component Usage.

Sonatype cho biết lỗi đã được sửa trong 3.41.1. Advisory hướng dẫn instance nằm trong phạm vi ảnh hưởng phải disable Cleanup Service task; nếu dùng File/Azure Blob Store thì disable Compact Blob Store task; nếu dùng S3/Azure lifecycle rule ở storage side thì disable các rule liên quan và giữ nguyên backup media hiện có.

Đối với deployment H2/PostgreSQL có cleanup policy cần đánh giá theo advisory, không tự tạo policy mới hoặc tiếp tục chạy task trước khi xác nhận version/fix path với tài liệu hỗ trợ Sonatype. Advisory này nhắm vào range 3.31.0–3.41.0; không suy rộng rằng mọi Nexus mới đều mắc cùng lỗi. Tuy nhiên, mọi bản nâng cấp vẫn cần kiểm tra release note và regression test trước khi bật cleanup.

### 9.1. Checklist nhận diện

1. Ghi đầy đủ Nexus version/build.
2. Xác định OrientDB, H2 hay PostgreSQL.
3. Inventory repository có cleanup policy.
4. Inventory policy dùng Component Age hoặc Component Usage.
5. Nếu version nằm trong 3.31.0–3.41.0 và DB là H2/PostgreSQL, đối chiếu tất cả điều kiện trong advisory ngay.
6. Nếu bị ảnh hưởng, làm theo hướng dẫn disable task và preservation backup của Sonatype; không tự chạy compact để thử khôi phục dung lượng.
7. Sau upgrade/fix, xác minh backup/restore, policy preview và các task trước khi bật lại.

Tài liệu tham khảo: [Sonatype — Critical Cleanup Policy Bug Advisory](https://help.sonatype.com/en/critical-cleanup-policy-bug-advisory.html).

## 10. Khác biệt replication, migration và storage

### 10.1. Content Replication

Cleanup policy chỉ chạy trên instance mà task được thực thi. Content Replication không tự replicate deletion sang remote repository. Nếu có nhiều Nexus instance/remote, mỗi nơi cần policy/retention phù hợp và được quản lý riêng. Không giả định xóa ở nguồn sẽ xóa ở đích hoặc ngược lại.

### 10.2. Migration OrientDB sang PostgreSQL

Khi migrate database, rà lại Asset Name Matcher:

- OrientDB dùng Lucene regex syntax.
- H2/PostgreSQL dùng Java regex.
- Dấu slash đầu path có thể cần thiết để matcher PostgreSQL khớp đúng.
- Preview lại từng policy trước khi bật cleanup task trên database mới.

Đồng thời xác nhận tiêu chí Retain Select Versions chỉ xuất hiện khi edition/license, PostgreSQL, version và UI thỏa điều kiện.

### 10.3. Blob store và lifecycle rule

Nexus có blob store riêng để lưu component/asset bytes. Không xóa hoặc đổi file trực tiếp trong blob store bằng filesystem/object storage API; dùng Nexus task/API được hỗ trợ. Nếu dùng S3/Azure lifecycle rule, tránh để rule storage-side xóa blob mà Nexus metadata vẫn tham chiếu. Đối chiếu cleanup, compact và lifecycle rule để không tạo double deletion ngoài ý muốn.

## 11. Ma trận quyết định trước khi bật policy

| Câu hỏi | Nếu câu trả lời là Không | Hành động |
| --- | --- | --- |
| Edition/license có Cleanup Policies? | Không có entitlement | Dừng thiết kế policy/API; kiểm tra feature/contract với Sonatype |
| Nexus version hỗ trợ API/UI cần dùng? | Version cũ | Đối chiếu tài liệu phiên bản, lập kế hoạch nâng cấp |
| Database thỏa điều kiện Retain Select Versions? | Không phải PostgreSQL | Dùng criterion khác; không hiển thị N versions bằng script sort tự chế |
| Format có hỗ trợ criterion? | Không | Thiết kế retention thủ công phù hợp format hoặc giữ nguyên |
| Regex đã được preview trên database hiện tại? | Chưa | Không bật policy; kiểm tra syntax và path |
| Policy preview đã được owner duyệt? | Chưa | Không schedule task |
| Backup/restore đã kiểm chứng? | Chưa | Hoãn hard-delete/compact |
| Task cleanup và compact có lịch không xung đột? | Chưa | Điều chỉnh maintenance window |
| Storage-side lifecycle rule đã đối chiếu? | Chưa | Không cho phép hard-delete đồng thời |

## 12. Bài thực hành: kiểm tra Retain Select Versions và cleanup trên hai instance

**Bối cảnh lab:** Có hai Nexus self-hosted instance:

- Instance A: Nexus Repository Community Edition, OrientDB, một Maven hosted và một Docker hosted.
- Instance B: Nexus Repository Pro, PostgreSQL, Nexus Repository 3.95 trở lên, Nexus One UI, Maven/npm/Docker hosted.

Mục tiêu là xác định criterion nào sử dụng được, kiểm tra policy preview và làm rõ khác biệt giữa soft-delete và giải phóng dung lượng.

### Thực hiện

1. **Inventory A/B:** ghi edition/license, version/build, UI, database, repository format/type và blob store.
2. **Kiểm tra entitlement:** đối chiếu trang Cleanup Policies và Edition/Feature Availability; xác nhận policy/API có nằm trong license của từng instance.
3. **Kiểm tra database:** xác nhận OrientDB và PostgreSQL bằng UI/config đọc-only.
4. **Kiểm tra Retain Select Versions:** xác định Instance A không đáp ứng entitlement; Instance B thỏa điều kiện Pro + PostgreSQL + version/UI phù hợp.
5. **Kiểm tra format:** đối chiếu Maven/Docker từ 3.70 và npm/PyPI/NuGet/Go/Helm/Apt/YUM từ 3.95; ghi rõ format có/không hỗ trợ.
6. **Tạo policy lab:** policy Maven releases giữ N version và age criterion cho package test.
7. **Gán policy:** áp policy đúng repository qua UI hoặc API được hỗ trợ.
8. **Preview:** tạo preview/CSV, lưu danh sách component/path và nhờ owner duyệt.
9. **Soft-delete test:** chạy Cleanup Service trong môi trường lab; xác minh component không hiển thị nhưng blob store chưa giảm dung lượng tương ứng.
10. **Unused blob test:** chạy task cleanup unused asset blobs và xác minh asset orphan được xử lý.
11. **Compact test:** sau khi có backup được xác minh, chạy compact task trên blob store test; đo dung lượng trước/sau.
12. **Regex test:** với instance PostgreSQL, kiểm tra Asset Name Matcher có leading slash và preview kết quả.
13. **Replication test:** xác nhận cleanup trên instance A không tự xóa component trên instance B.
14. **Advisory check:** kiểm tra version 3.31.0–3.41.0 + H2/PostgreSQL + Age/Usage để nhận diện phạm vi bug lịch sử.
15. **Runbook:** ghi edition/version/database/format matrix, policy owner, task schedule, backup proof và rollback/recovery steps.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| RET-VER-01 | Inventory edition/license đầy đủ | Screenshot/license record |
| RET-VER-02 | Ghi đúng Nexus version và UI | Version/build + UI name |
| RET-VER-03 | Xác định đúng database | Data Store/config evidence |
| RET-VER-04 | Retain Select Versions có/không có theo đúng điều kiện | Feature matrix |
| RET-VER-05 | Format support matrix được đối chiếu | Cleanup criteria table |
| RET-VER-06 | Policy chỉ áp cho repository được chọn | Repository configuration |
| RET-VER-07 | Preview/CSV được owner duyệt | CSV/report + approval |
| RET-VER-08 | Phân biệt soft-delete với compact | Component/blob store evidence |
| RET-VER-09 | Asset Name Matcher phù hợp database | Regex tests và preview |
| RET-VER-10 | Advisory lịch sử đã được kiểm tra | Version/DB/policy assessment |
| RET-VER-11 | Replication không bị giả định xóa đồng bộ | Test hai instance |
| RET-VER-12 | Có backup/restore và runbook trước hard-delete | Restore evidence + runbook |

**Câu hỏi tự kiểm tra:** Cleanup Policies có phải tính năng mặc định cho mọi edition không? Vì sao Retain Select Versions yêu cầu PostgreSQL và Pro? Mốc 3.70 và 3.95 khác nhau ở điểm nào? Vì sao cùng một cleanup policy có thể match khác sau migration OrientDB sang PostgreSQL? Component Age khác Component Usage ra sao ở hosted và proxy? Vì sao preview không phải cam kết cuối cùng? Soft-delete có giải phóng dung lượng ngay không? Compact blob store có vai trò gì? Cleanup có replicate deletion sang remote không? Những điều kiện nào xác định phạm vi Critical Cleanup Policy Bug Advisory?

Người học đạt yêu cầu khi có thể đưa ra quyết định bật/tắt cleanup dựa trên edition, version, database và format; giải thích rõ từng criterion; preview và duyệt candidate; xác minh soft-delete/compact; đồng thời chứng minh không thuộc phạm vi advisory lỗi xóa nhầm trước khi triển khai production.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): edition, policy workflow, preview, soft-delete, compact, cleanup criteria và format support.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): task cleanup service, unused asset blobs và compact blob store.
- [Sonatype — Cleanup Policies API](https://help.sonatype.com/en/cleanup-policies-api.html): version, entitlement và REST API quản lý policy.
- [Sonatype — Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): edition và feature availability.
- [Sonatype — Critical Cleanup Policy Bug Advisory](https://help.sonatype.com/en/critical-cleanup-policy-bug-advisory.html): phạm vi Nexus 3.31.0–3.41.0 dùng H2/PostgreSQL với Component Age/Usage.
- [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html): quan hệ repository, blob store và storage backend.
