# Phân loại dữ liệu cần giữ lâu và dữ liệu có thể dọn

## Mục tiêu bài học

Nexus Repository lưu nhiều loại dữ liệu với giá trị và vòng đời rất khác nhau. Một release production đang được triển khai, một snapshot build mỗi ngày, cache dependency từ upstream, image Docker cũ, SBOM phục vụ kiểm toán và file upload dở dang không nên có cùng thời hạn lưu giữ. Nếu giữ tất cả vô hạn, Blob Store và database tăng liên tục, backup/restore chậm, chi phí tăng và component dễ bị lãng quên tiếp tục được consumer sử dụng. Nếu dọn quá sớm, đội phát triển có thể mất khả năng tái dựng bản phát hành, điều tra sự cố hoặc đáp ứng yêu cầu kiểm toán.

Retention policy phải phân loại theo **mục đích, mức độ quan trọng, mức sử dụng, khả năng tái tạo và nghĩa vụ pháp lý**. Nexus Cleanup Policies giúp xác định component nào đủ điều kiện bị dọn; task cleanup thực hiện soft-delete và task compact blob store mới thu hồi dung lượng vật lý. Chính sách cần được thiết kế cùng repository lifecycle, backup, quyền truy cập, release process và yêu cầu audit.

Bài thuộc chương **Chính sách lưu giữ** trong module vận hành Sonatype Nexus Repository để quản lý và phân phối artifact qua build/release. Sau bài học, bạn có thể:

- Phân loại dữ liệu cần giữ lâu, dữ liệu ngắn hạn và cache có thể tái tạo.
- Phân biệt component, asset, blob, metadata và task cleanup trong Nexus.
- Chọn Component Age, Component Usage, Release Type, Asset Name Matcher và Retain Select Versions đúng mục tiêu.
- Hiểu các điều kiện cleanup được kết hợp và các giới hạn theo format/edition/version.
- Tạo và gắn Cleanup Policy cho hosted/proxy repository.
- Preview kết quả, đánh giá false positive và triển khai theo giai đoạn.
- Phân biệt soft-delete với compact blob store và dung lượng hiển thị.
- Thiết kế Docker cleanup nhiều bước để tránh xóa nhầm image/layer còn dùng.
- Lập retention matrix theo lifecycle, audit, SBOM/provenance và legal hold.
- Bảo vệ release, rollback candidate và component đang được consumer sử dụng.
- Theo dõi task, dung lượng Blob Store, database, log và xử lý sự cố.
- Xây quy trình backup, restore, exception và review retention định kỳ.

> **Phạm vi:** Sonatype Nexus Repository 3.x, Cleanup Policies và maintenance tasks. UI, tiêu chí theo format, endpoint/API, task schedule và entitlement thay đổi theo edition/version. Các thời hạn trong bài là ví dụ để thiết kế policy, không phải thời hạn bắt buộc cho mọi tổ chức. Kiểm tra đúng Cleanup Criteria của Nexus instance trước khi gắn policy production. Không coi Cleanup Policy là thay thế backup, legal hold hoặc quy trình quản lý vulnerability.

## 1. Retention là quyết định vòng đời, không chỉ là xóa file cũ

Retention policy trả lời ba câu hỏi:

1. **Cần giữ gì?** Artifact release, build candidate, proxy cache, test evidence, SBOM, signature, provenance, installer, metadata hoặc file upload dở.
2. **Giữ bao lâu và theo điều kiện nào?** Theo version, tuổi, lần tải cuối, loại release, số version gần nhất, quy định audit hoặc trạng thái đang deploy.
3. **Khi hết hạn thì làm gì?** Soft-delete, quarantine, archive, xin phê duyệt, compact blob hoặc giữ vĩnh viễn.

Không thể dùng một ngưỡng ngày cho mọi repository. Release production có thể cần giữ nhiều năm; build PR có thể chỉ cần vài ngày; proxy cache không còn được dùng có thể dọn sau một khoảng không hoạt động; SBOM và provenance cần theo vòng đời release để điều tra khi có vulnerability mới.

### 1.1. Hậu quả của giữ vô hạn

- Blob Store tăng nhanh và có thể hết dung lượng.
- Component database và index lớn hơn, làm search/browse/maintenance tốn tài nguyên.
- Backup kéo dài, tăng storage và chi phí truyền dữ liệu.
- Developer có thể cài nhầm version cũ hoặc component có lỗ hổng đã biết.
- Dữ liệu không còn owner nhưng vẫn tồn tại, khó phân loại và audit.

Sonatype khuyến nghị đặt cleanup policy cho repository đang nhận component; cân bằng tốc độ ingest và tốc độ dọn, dọn development nhanh hơn production, và dùng usage/last-download để loại proxy component không còn được sử dụng. (https://help.sonatype.com/en/administration-best-practices.html)

### 1.2. Hậu quả của dọn quá sớm

- Rollback về release trước không còn artifact.
- CI không thể tái dựng build vì dependency cache đã mất.
- Không thể tái kiểm tra package được triển khai nhiều tháng trước.
- Mất SBOM/provenance/signature cần điều tra CVE hoặc incident.
- Bằng chứng phục vụ hợp đồng, pháp lý hoặc audit không còn.
- Một team khác vẫn đang tham chiếu artifact tưởng như không dùng.

Retention cần có owner và consumer inventory. Download ít không đồng nghĩa không quan trọng: một installer disaster-recovery có thể không được tải trong nhiều tháng nhưng phải luôn sẵn sàng.

## 2. Hiểu dữ liệu Nexus trước khi đặt policy

Các khái niệm storage liên quan:

| Khái niệm | Ý nghĩa | Liên quan retention |
|---|---|---|
| **Repository** | Endpoint hosted, proxy hoặc group | Nơi policy được gắn và consumer truy cập |
| **Component** | Đơn vị package logic, thường có name/version | Cleanup Policy thường đánh dấu component |
| **Asset** | File cụ thể của component, ví dụ JAR/POM/checksum | Có thể có nhiều asset trong một component |
| **Blob** | Nội dung nhị phân lưu trong Blob Store | Tiếp tục chiếm storage sau soft-delete |
| **Component metadata** | Thông tin tọa độ/version/asset và repository | Được quản lý bởi database/metadata store |
| **Tag** | Nhãn gắn với component hoặc build | Hữu ích cho lifecycle; phải hiểu tag cleanup semantics |
| **Cleanup Policy** | Quy tắc chọn component đủ điều kiện xóa | Không tự chạy nếu chưa gắn và task chưa thực thi |
| **Cleanup Task** | Công việc chạy policy hoặc dọn blob | Chuyển trạng thái component/blob và reclaim storage |

Một component Maven có thể gồm POM, JAR, checksum và signature. Một Docker image có manifest và nhiều layer; layer có thể được dùng chung giữa nhiều tag/image. Một Raw repository có thể lưu file tĩnh mà không có package metadata như Maven. Vì vậy cùng một rule có thể có hiệu quả khác nhau theo format.

### 2.1. Soft-delete và hard-delete

Cleanup Policy của Nexus thường đánh dấu component để xóa (**soft-delete**). Component không còn hiển thị như trước trong UI, nhưng dữ liệu blob vẫn có thể chiếm dung lượng. Task **Admin - Compact blob store** xử lý các blob đã soft-delete để xóa vật lý và thu hồi dung lượng, theo khả năng của Blob Store/deployment. (https://help.sonatype.com/en/cleanup-policies.html; https://help.sonatype.com/en/tasks.html)

~~~mermaid
flowchart LR
    Active["Component active"] --> Policy["Cleanup Policy matches"]
    Policy --> Soft["Soft-deleted metadata/blob"]
    Soft --> Recover["Recovery window / validation"]
    Recover --> Compact["Admin - Compact blob store"]
    Compact --> Removed["Blob physically removed"]
~~~

Do đó:

- Component count giảm không có nghĩa disk usage giảm ngay.
- Chạy cleanup task không bảo đảm ngay lập tức có free space ở filesystem/object store.
- Cần theo dõi cả cleanup task, unused-asset cleanup và compact task.
- Sau khi compact hoàn tất, khả năng khôi phục component bằng thao tác metadata thông thường có thể không còn; phải dựa backup/restore hoặc upstream rebuild.

### 2.2. Cleanup Policy không phải lịch chạy

Policy định nghĩa **cái gì** được chọn. Repository cần được gắn policy. Task xác định **khi nào** thực thi. Compact task quyết định **khi nào** blob vật lý được thu hồi. Cấu hình policy mà không gắn vào repository hoặc không có task phù hợp sẽ không đạt mục tiêu retention.

## 3. Phân loại dữ liệu cần giữ lâu và có thể dọn

Một retention matrix khởi đầu:

| Nhóm dữ liệu | Ví dụ | Retention gợi ý | Cách xử lý |
|---|---|---|---|
| Production release | Maven release, npm package, installer, Docker image được deploy | Theo vòng đời hỗ trợ/audit; có thể nhiều năm | Giữ immutable; loại khỏi cleanup tự động rộng |
| Release rollback window | Phiên bản production gần nhất | Giữ đủ số release/period theo SLA | Giữ cho đến khi hết rollback window |
| UAT candidate | Bản đang kiểm thử và release candidate | Đến khi quyết định promote/reject cộng thời hạn audit | Giữ khi test active; drop candidate đã reject |
| Development snapshot | Maven SNAPSHOT, nightly package | Ngắn, theo cadence build | Dọn version cũ/không dùng |
| Pull-request build | Artifact của branch/PR | Vài ngày hoặc sau merge/close | Cleanup nhanh |
| Proxy cache | Dependency upstream được cache | Dựa lần dùng cuối và khả năng fetch lại | Dọn cache không được sử dụng |
| Docker temporary upload | Upload không hoàn tất | Ngắn theo task riêng | Dọn incomplete upload |
| Docker tag/image cũ | Tag không còn tham chiếu | Theo lifecycle tag | Dọn tag, manifest/layer mồ côi theo thứ tự |
| SBOM/provenance/signature | Evidence của mỗi release | Theo cùng hoặc lâu hơn release | Lưu bất biến, kiểm soát quyền xóa |
| Test report/build logs | Evidence CI | Theo audit/security retention | Lưu ở hệ thống log/evidence phù hợp, tham chiếu từ release |
| Raw docs/current assets | Runbook, site tĩnh hiện hành | Theo vòng đời tài liệu | Giữ bản được duyệt và snapshot cần truy vết |
| File upload thử nghiệm | Test binary, scratch file | Rất ngắn | Dọn theo owner/namespace riêng |

Các thời hạn cụ thể phải được quyết định với product owner, security, compliance, support và platform team. Trước khi bật cleanup, lập danh sách artifact có thể tái tạo, artifact không thể tái tạo và artifact phải giữ vì nghĩa vụ pháp lý.

### 3.1. Giữ lâu không đồng nghĩa để trong repository online

Một bản release cũ có thể được chuyển sang archive repository hoặc archive storage với quyền read hạn chế. Nếu cần giữ dài hạn nhưng không cần xuất hiện trong group production, tách nó khỏi endpoint consumer chính. Khi archive, vẫn giữ manifest/digest, signature/provenance và metadata đủ để xác định artifact.

### 3.2. Phân biệt retention và backup

- **Retention** quy định dữ liệu nào còn được cung cấp trong hoạt động bình thường.
- **Backup** tạo bản phục hồi khi có lỗi, thao tác xóa nhầm hoặc sự cố hệ thống.
- **Archive** lưu dữ liệu lâu dài với mục đích truy xuất/audit, thường ít thay đổi.
- **Legal hold** ngăn xóa dữ liệu liên quan vụ việc/nghĩa vụ cụ thể.

Không thay backup bằng cách giữ nhiều version trong repository; backup không thay retention policy và retention không thay backup.

## 4. Xác định ngưỡng theo dữ liệu sử dụng

### 4.1. Dựa trên build cadence

Nếu team build mỗi ngày, giữ PR artifact vài ngày có thể đủ để debug. Nếu team phát hành mỗi quý, cleanup theo 30 ngày có thể xóa dependency/component vẫn cần cho build lặp lại. Chọn window dài hơn khoảng thời gian thông thường giữa các lần sử dụng, cộng buffer cho kỳ nghỉ, release freeze và incident investigation.

Ví dụ:

| Cadence sử dụng | Window cần cân nhắc |
|---|---|
| PR build liên tục | Theo vòng đời PR/merge cộng thời gian debug |
| Nightly | Giữ đủ số nightly gần nhất và khoảng điều tra |
| Weekly build | Dài hơn một vài chu kỳ build |
| Quarterly release | Dài hơn một chu kỳ phát hành |
| Disaster-recovery installer | Theo policy DR, không dựa last download đơn thuần |

Sonatype gợi ý dùng last-download window dài hơn cadence build và dọn proxy components không được tải trong một khoảng như 30 ngày trong ví dụ best practice. Đây là điểm khởi đầu để thử nghiệm, không phải cấu hình mặc định bắt buộc. (https://help.sonatype.com/en/administration-best-practices.html)

### 4.2. Dựa trên khả năng tái tạo

Hỏi owner:

- Source commit và build toolchain còn tồn tại không?
- Dependency upstream có thể biến mất hoặc thay nội dung không?
- License/registry terms có cho phép tải lại không?
- Signing key/trust metadata còn có thể xác minh không?
- Có thể tái dựng artifact bit-for-bit không?
- Artifact đã được triển khai ở môi trường nào?
- Có ticket, audit, incident hoặc support obligation yêu cầu giữ không?

Artifact dễ tái tạo không tự động được phép xóa; cần kiểm tra dependency, owner và policy trước.

### 4.3. Dựa trên lần tải cuối

Component không được download trong thời gian dài có thể là cache không cần thiết. Tuy nhiên last-download chỉ là proxy cho mức sử dụng. Một file recovery hoặc production image ít tải nhưng rất quan trọng. Kết hợp usage data với release registry, deployment inventory, owner và legal hold.

## 5. Các tiêu chí Cleanup Policy của Nexus

Nexus Cleanup Policies có các tiêu chí theo format. Không phải mọi format đều hỗ trợ mọi tiêu chí; kiểm tra bảng Cleanup Criteria trên tài liệu và UI của instance. (https://help.sonatype.com/en/cleanup-policies.html)

### 5.1. Component Age (Days)

Chọn component theo tuổi:

- Với **hosted repository**, age dựa trên thời điểm component được upload hoặc update.
- Với **proxy repository**, age dựa trên lần component được download lần đầu vào proxy cache.

Ví dụ: policy chọn component cũ hơn 180 ngày. Chỉ nên áp dụng khi tuổi là tín hiệu hợp lý cho việc hết giá trị; không dùng một mình cho production release.

### 5.2. Component Usage (Days)

Chọn component theo thời gian kể từ lần download cuối. Nếu component chưa bao giờ được download, Nexus dùng thời điểm component được publish/update làm mốc theo tài liệu.

Đây là tiêu chí hữu ích cho proxy cache và repository chứa nhiều artifact ít dùng. Cần đặt khoảng dài hơn cadence build/consumer và loại trừ component phải giữ dù ít tải.

### 5.3. Release Type

Một số format phân biệt Releases với Pre-Releases/Snapshots. Cách nhận diện phụ thuộc format; ví dụ Maven dùng hậu tố SNAPSHOT, npm dựa semver prerelease, Yum dựa metadata release trong RPM. Không suy release type bằng cách so chuỗi tên tùy tiện nếu Nexus đã có parser theo format.

Có thể gắn policy riêng cho prerelease/snapshot và release; thông thường cleanup prerelease nhanh hơn, còn release được bảo vệ theo support lifecycle.

### 5.4. Asset Name Matcher

Một số format hỗ trợ lọc component theo tên asset. Dùng khi cần dọn file có pattern xác định, nhưng regex sai có thể match quá rộng. Trước khi chạy:

1. Lập danh sách asset path sẽ match.
2. Thử regex trên dữ liệu sample.
3. Dùng preview trên repository staging.
4. Kiểm tra cả file phụ như checksum, POM, signature và metadata.
5. Chỉ gắn policy khi owner đồng ý tập kết quả.

### 5.5. Retain Select Versions / Number of Versions

Một số phiên bản/edition hỗ trợ giữ lại N version mới nhất theo component. Khả năng này bị ràng buộc bởi edition, PostgreSQL, format và version. Tài liệu hiện hành ghi tính năng Retain Select Versions yêu cầu Nexus Repository Pro và PostgreSQL; các format hỗ trợ và quy tắc sort version khác nhau.

Từ Nexus 3.95, Number of Versions xuất hiện trong Nexus One UI cho các trường hợp được hỗ trợ; cần kiểm tra UI/API của chính instance trước khi dùng. Release notes Nexus Repository Cloud ngày 4-9-2026 thông báo tạm disable tùy chọn này cho một số format do lỗi có thể đánh dấu version mới để xóa trong khi giữ version cũ. Thông tin Cloud không tự động áp dụng cho mọi bản Self-Hosted; kiểm tra release notes/entitlement cụ thể và không bật feature này cho production nếu chưa xác minh. (https://help.sonatype.com/en/cleanup-policies.html; https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html)

### 5.6. Các criteria được kết hợp thế nào?

Sonatype mô tả các criteria của một Cleanup Policy được kết hợp để chỉ xóa component đáp ứng **mọi điều kiện được cấu hình**. Có thể gắn nhiều policy vào một repository; nhiều policy có thể overlap và cùng chọn một component. Vì vậy cần phân biệt:

- Nhiều criteria trong **một policy**: thường là điều kiện AND.
- Nhiều policy gắn vào **một repository**: mỗi policy có thể độc lập chọn component; tập kết quả tổng hợp có thể rộng hơn.
- Chính sách giữ N versions và matcher có thể tương tác; kiểm tra preview trên phiên bản đang dùng.

Đừng nghĩ thêm một criteria luôn làm policy “mạnh hơn” theo nghĩa xóa nhiều hơn. Với điều kiện AND, thêm một tiêu chí thường làm tập component thỏa điều kiện hẹp hơn.

## 6. Tạo Cleanup Policy an toàn

### 6.1. Quy trình trong UI

Trong Nexus One UI:

1. Mở **Settings → Cleanup Policies**.
2. Chọn **Create Cleanup Policy**.
3. Đặt tên unique, mô tả và format phù hợp.
4. Nếu UI/version hỗ trợ, chọn repository đích và release type.
5. Chọn ít nhất một cleanup criterion.
6. Cấu hình số ngày/số version/asset matcher theo policy đã duyệt.
7. Dùng Preview Cleanup Policy Results trên repository thử nghiệm.
8. Kiểm tra danh sách component bị chọn.
9. Save policy sau khi owner review.

Trong Classic UI, Cleanup Policies thường nằm ở Settings → Repository → Cleanup Policies. Tên menu có thể đổi theo version. Sonatype nêu chỉ admin privilege phù hợp mới tạo/sửa policy; người có repository edit privilege có thể gắn policy vào repository. (https://help.sonatype.com/en/cleanup-policies.html)

### 6.2. Đặt tên và mô tả policy

Tên phải cho biết scope và mục tiêu:

~~~text
maven-prerelease-14d
npm-proxy-unused-45d
docker-dev-components-30d
raw-pr-preview-7d
release-archive-exempt
~~~

Mô tả nên nêu owner, repository/format, criteria, window, lý do và ticket/policy source. Tránh tên chung như cleanup-old hoặc delete-everything.

### 6.3. Preview trước production

Preview cho biết component nào policy sẽ đánh dấu tại thời điểm preview. Preview là snapshot, không phải audit đảm bảo; dữ liệu có thể đổi khi component mới được upload/download trước thời điểm task thực chạy. Sonatype nêu preview có timeout giới hạn (một phút trong tài liệu hiện hành) để hạn chế ảnh hưởng hiệu năng. Với repository lớn, tạo preview có thể mất thời gian. (https://help.sonatype.com/en/cleanup-policies.html)

Trước khi apply:

- Xuất CSV/report nếu UI hỗ trợ.
- Kiểm tra component/version/namespace/path.
- Tìm artifact trong deployment inventory.
- So sánh với release list và retention matrix.
- Tìm SBOM/provenance/signature cùng version.
- Kiểm tra legal hold/incident hold.
- Có owner thứ hai review nếu repository production.

Không chạy preview một lần rồi nhiều ngày sau mới áp dụng mà không kiểm tra lại.

## 7. Gắn policy vào repository và lên lịch task

### 7.1. Assign policy

Cleanup Policy cần được gắn vào repository:

1. Mở Settings → Repositories.
2. Chọn hosted hoặc proxy repository.
3. Vào phần Cleanup.
4. Chọn policy có format tương thích.
5. Chuyển policy sang Applied.
6. Save và xác minh repository settings.

Sonatype hỗ trợ gắn Cleanup Policy vào cả hosted và proxy repository. Group repository là endpoint tổng hợp; cần áp policy trên các member hosted/proxy chứa component. Không giả định gắn policy cho group sẽ dọn tất cả member. (https://help.sonatype.com/en/cleanup-policies.html)

### 7.2. Task repository cleanup

Task **Admin - Cleanup repositories using their associated policies** thực thi cleanup policy đã gắn trên repository. Task được Nexus quản lý/tạo tự động theo tài liệu; schedule mặc định và khả năng reschedule có thể thay đổi theo version/edition. Kiểm tra task list của instance và thời gian server thực tế trước khi thiết lập lịch vận hành. (https://help.sonatype.com/en/tasks.html)

### 7.3. Cleanup unused asset blobs

Task **Admin - Cleanup unused asset blobs** dọn asset blob không còn cần sau khi component bị xóa hoặc metadata thay đổi. Task này khác repository cleanup; nó cần chạy đúng định dạng và có delay để tránh xóa blob mới được tạo trong quá trình upload kéo dài. Kiểm tra task/task log theo format. (https://help.sonatype.com/en/tasks.html)

### 7.4. Compact blob store

Task **Admin - Compact blob store** mới là bước thu hồi dung lượng vật lý cho các blob đã soft-delete. Có task cho mỗi Blob Store cần reclaim. Schedule ở giờ thấp tải, tránh chạy nhiều tác vụ nặng đồng thời; theo dõi thời gian chạy, log và dung lượng trước/sau.

Từ Nexus 3.80.0, compact task có thuộc tính **Blobs Older Than** để giữ soft-deleted blob trong một khoảng ngày trước khi hard-delete; giá trị mặc định được tài liệu mô tả là 0 ngày. Dùng retention delay nếu quy trình recovery cần một cửa sổ phục hồi, nhưng phải cân nhắc storage capacity. (https://help.sonatype.com/en/cleanup-policies.html)

~~~mermaid
flowchart TD
    Assign["Assign Cleanup Policy to hosted/proxy"] --> Schedule["Repository cleanup task"]
    Schedule --> Soft["Components soft-deleted"]
    Soft --> Asset["Cleanup unused asset blobs"]
    Asset --> Compact["Compact blob store per Blob Store"]
    Compact --> Space["Physical storage reclaimed"]
    Soft --> Review["Validate deletion logs / recovery window"]
~~~

## 8. Retention theo format

Mỗi format có component model khác nhau. Thiết kế policy theo format và test trên sample:

| Format | Dữ liệu thường cần phân loại | Lưu ý cleanup |
|---|---|---|
| Maven | Release, SNAPSHOT, metadata, POM/JAR | Snapshot/prerelease có thể dọn nhanh; giữ release cần rollback |
| npm | Release version, prerelease, tarball | Lockfile/integrity và semver ảnh hưởng consumer |
| PyPI | Wheel, sdist, version theo PEP 440 | Không giả định package version lexical sort |
| NuGet | Package ID/version | Xem retention theo package lifecycle |
| Docker | Tag, manifest, layer, incomplete upload | Cần chuỗi task Docker riêng và kiểm tra digest pull |
| Raw | ZIP, installer, docs, SBOM, logs | Cần manifest/path/owner; tiêu chí phụ thuộc hỗ trợ format |
| Helm | Chart version | Giữ chart đang được deploy/rollback |
| Apt/Yum | Package version và repository metadata | Metadata/signature và client cache cần nhất quán |

Không ép một Cleanup Policy All Formats lên mọi repository nếu format có criteria riêng hoặc dữ liệu có retention khác nhau. Kiểm tra khả năng của từng criteria trong UI/API.

### 8.1. Maven

Một Maven repository có thể lưu release và SNAPSHOT. Prerelease/SNAPSHOT thường được dọn nhanh hơn; release đang deploy hoặc cần reproducibility phải có retention rõ. Không xóa metadata quan trọng bằng script trực tiếp; dùng cleanup được hỗ trợ và test Maven client sau cleanup.

### 8.2. npm, PyPI và NuGet

SemVer/PEP 440/NuGet version có quy tắc so sánh riêng. Khi giữ N version, phải hiểu cách Nexus normalize/sort version của format và version đang chạy. Không dùng sort chuỗi đơn giản để tự xác định “version mới nhất” rồi xóa phần còn lại.

### 8.3. Raw

Raw repository thường lưu file tĩnh theo path; owner tự đặt version, directory và manifest. Dùng staging/preview repository, build ID và path rõ. Không dọn README/runbook/SBOM/provenance chỉ vì file ít tải; kiểm tra quan hệ tới release trước.

### 8.4. Docker cần chiến lược riêng

Docker cleanup có nhiều bước:

1. **Docker - Delete incomplete uploads:** soft-delete upload tạm chưa hoàn tất.
2. **Admin - Cleanup repositories using their associated policies:** soft-delete component/tag cũ theo Cleanup Policy.
3. **Docker - Delete unused manifests and images:** soft-delete manifest/layer mồ côi không còn được tag tham chiếu.
4. **Admin - Compact blob store:** reclaim file blob đã soft-delete cho Blob Store phù hợp.

Sonatype cảnh báo request pull theo digest không tham chiếu tag có thể bị task unused-manifest/image cleanup dọn. Nếu deployment manifest pin digest mà image không còn tag, policy có thể xóa image cần thiết. Vì vậy cần đảm bảo tag/reference hoặc inventory đủ để giữ image đang dùng; không chạy task Docker orphan cleanup thiếu kiểm soát. (https://help.sonatype.com/en/cleanup-policies.html)

## 9. Lập retention matrix theo môi trường

Một mẫu policy matrix:

| Repository | Loại dữ liệu | Criteria gợi ý | Thời hạn ví dụ | Owner |
|---|---|---|---|---|
| maven-pr | PR snapshot | Age/usage | 7–14 ngày | Dev team |
| maven-snapshot | SNAPSHOT | Release Type + Age | 30–60 ngày | Build platform |
| maven-proxy | Cache upstream | Usage | 45–90 ngày | Platform |
| npm-proxy | Cache npm | Usage | Theo cadence ứng dụng | Web platform |
| docker-dev | Tag dev cũ | Age/usage + Docker tasks | 14–30 ngày | Container platform |
| raw-incoming | Candidate/reports tạm | Age + owner namespace | 14–30 ngày | Release engineering |
| maven-prod | Release production | Protected/exception | Theo support/audit | Product owner |
| raw-evidence | SBOM/provenance/signatures | Protected/archived | Theo audit | Security/compliance |

Các thời hạn trong bảng chỉ là điểm khởi đầu. Không apply hàng protected/exception theo Cleanup Policy xóa tự động nếu chưa có cơ chế exclude/approval được kiểm chứng.

### 9.1. Development nhanh, production chặt

- PR/dev: dọn nhanh khi merge/close hoặc hết window debug.
- UAT: giữ trong thời gian test, sign-off và incident investigation.
- Production: giữ theo rollback window, support lifecycle và audit.
- Proxy: giữ theo usage và khả năng fetch lại upstream; đối với upstream bị giới hạn hoặc có license, cần policy riêng.
- Evidence: giữ theo release lifecycle và yêu cầu security/compliance.

### 9.2. Retention có ngoại lệ

Một component có thể phải được giữ bất chấp age/usage do:

- Đang được production deploy.
- Là bản rollback được phê duyệt.
- Liên quan incident/security investigation.
- Bị legal hold hoặc audit request.
- Upstream đã xóa/không còn phân phối.
- Không thể tái tạo do source/toolchain/license biến mất.

Cần có danh sách exception có owner và expiry; không để ngoại lệ vĩnh viễn không được review.

## 10. Tránh xóa nhầm và quản lý release bất biến

### 10.1. Cleanup và redeploy policy là hai việc khác nhau

Deployment Policy của hosted repository kiểm soát upload/redeploy; Cleanup Policy kiểm soát việc chọn component cũ để dọn. Một release có Disable redeploy vẫn có thể bị cleanup nếu policy chọn nó; ngược lại, cleanup không ngăn producer overwrite path nếu redeploy được cho phép.

Release repository cần:

- Disable redeploy hoặc cơ chế immutability được kiểm chứng.
- Quyền publish chỉ cho release pipeline.
- Quyền delete tách khỏi publisher.
- Retention/exception bảo vệ production artifact.
- Manifest/digest và evidence.
- Audit cho promotion, delete và cleanup.

### 10.2. Kiểm tra dependency và consumer trước khi xóa

Trước khi dọn:

1. Tìm deployment inventory có tham chiếu version/digest.
2. Tìm build pipeline/lockfile còn resolve coordinate.
3. Kiểm tra version có được pin trong manifest/release record.
4. Kiểm tra tag Docker và reference theo digest.
5. Hỏi owner của repository/namespace.
6. Kiểm tra incident/legal hold.
7. Chỉ sau đó mới cho phép policy/exception.

Nexus last-download không đại diện đầy đủ cho dependency graph của toàn tổ chức; một deployed system có thể không pull image lại mỗi ngày.

## 11. Backup, restore và legal hold

### 11.1. Backup trước cleanup quan trọng

Trước policy mới ở production, có backup phù hợp của database và Blob Store theo topology/phiên bản. Backup phải nhất quán giữa metadata và blob; file blob đơn lẻ không có metadata tương ứng có thể khó phục hồi thành component hợp lệ.

### 11.2. Thử restore

Runbook cần có:

- RPO/RTO.
- Scope repository/Blob Store/database.
- Encryption, owner và quyền đọc backup.
- Restore vào môi trường cách ly.
- Kiểm tra repository/component browse.
- Download sample artifact và so SHA-256.
- Kiểm tra signature/provenance.
- Ghi nhận component/asset không phục hồi.

Không giả định soft-deleted component được khôi phục vô thời hạn. Sau compact/hard-delete, cần backup hoặc nguồn rebuild/upstream.

### 11.3. Legal hold và audit

Nếu artifact liên quan tranh chấp, incident hoặc nghĩa vụ compliance, tạo hold ở quy trình quản trị ngoài cleanup automation hoặc cơ chế exclude đã test. Ghi rõ scope, owner, reason, start/end date và approver. Trước khi gỡ hold, xác nhận bằng ticket. Không đặt tên tag đơn thuần rồi giả định Cleanup Policy tự hiểu đó là legal hold.

### 11.4. Replication và cleanup

Sonatype nêu Cleanup Policies không replicate deletion tới repository replica từ Content Replication; policy chạy trên instance local, remote repository cần cleanup policy riêng. Vì vậy retention architecture phải cấu hình và monitor trên từng instance/region, không giả định xóa ở primary tự động đồng bộ sang remote. (https://help.sonatype.com/en/cleanup-policies.html)

## 12. Theo dõi dung lượng và hiệu quả retention

Theo dõi ít nhất:

| Chỉ số | Ý nghĩa |
|---|---|
| Blob Store bytes used/free | Dung lượng vật lý/khả năng tiếp nhận mới |
| Components/assets count | Metadata và số đối tượng được quản lý |
| Soft-deleted component count | Kết quả cleanup chưa nhất thiết reclaim storage |
| Compact task duration/result | Hoàn thành hard-delete/reclaim |
| Cleanup task result/failures | Policy/task có chạy thành công |
| Growth rate | Tốc độ ingest so với tốc độ cleanup |
| Repository top consumers | Repo/team đang tăng nhanh |
| Backup size/duration | Ảnh hưởng tới recovery window |
| Component download/usage pattern | Xác định cache còn cần hay không |

Một cleanup policy thành công có thể làm component count giảm nhưng Blob Store bytes chưa giảm do compact chưa chạy hoặc object store có lifecycle riêng. Đọc đúng metric trước khi điều chỉnh rule.

### 12.1. Tính tốc độ tăng dung lượng

Ví dụ:

- Blob Store đầu tháng: 2.0 TB.
- Blob Store cuối tháng: 2.4 TB.
- Tăng ròng: 0.4 TB/tháng.
- Dung lượng trống: 1.2 TB.

Tăng trưởng trung bình không dự báo chính xác peak release; cần buffer cho build spikes, Docker layers, backup, task compact và khả năng scale storage. Dùng trend theo repository để tìm nguồn tăng thay vì chỉ mở rộng disk.

### 12.2. Kiểm tra task log

Sau cleanup:

1. Xác nhận task bắt đầu và kết thúc.
2. Kiểm tra số component được chọn/xóa.
3. Kiểm tra unused asset cleanup.
4. Kiểm tra compact task từng Blob Store.
5. So sánh component count và blob bytes.
6. Kiểm tra audit/task log và lỗi database/storage.
7. Đảm bảo consumer smoke test vẫn pass.

## 13. REST API và tự động hóa retention

Nexus có API quản lý repository, components, tasks và cleanup policies tùy phiên bản. Đường dẫn, request body và privilege cần lấy từ Swagger/API tab của instance.

Một automation có thể:

1. Đọc repository và cleanup policies hiện tại.
2. So desired retention configuration với actual state.
3. Kiểm tra repository format có hỗ trợ criteria cần thiết.
4. Tạo/cập nhật policy theo schema phiên bản.
5. Gắn policy vào đúng hosted/proxy repository.
6. Preview kết quả/đọc report.
7. Yêu cầu approval nếu số component hoặc namespace bị chọn vượt ngưỡng.
8. Chạy hoặc schedule task theo maintenance window.
9. Đọc task status/log và ghi audit evidence.
10. Theo dõi compact task riêng.

Không viết script SQL để xóa component metadata/blob hoặc chỉnh trực tiếp blob directory. Dùng REST API/UI/task được hỗ trợ. DELETE component API là thao tác phá hủy; phải xác định đúng component ID, repository, release hold và approval trước khi thực hiện.

### 13.1. Ví dụ plan output

~~~text
Repository: maven-pr
Policy: maven-pr-14d
Criteria:
  - Component Age > 14 days
  - Release Type = PRE-RELEASE
Preview:
  - Components selected: 1,248
  - Releases selected: 0
  - Protected namespaces: 0
Action: WAITING_FOR_APPROVAL
Owner: developer-platform
Ticket: RET-2026-041
~~~

Đây là minh họa, không phải response schema của Nexus. Automation nên lưu preview snapshot và timestamp; preview có thể khác kết quả thực thi vì component usage/upload thay đổi giữa hai thời điểm.

## 14. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Policy tạo xong nhưng không có component bị xóa | Chưa gắn vào repository, criteria không match hoặc task chưa chạy | Kiểm applied policy, format và task |
| Preview chọn quá nhiều release | Criteria quá rộng hoặc release type/matcher sai | Dừng; export preview, kiểm sample và sửa policy |
| Component biến mất nhưng disk không giảm | Chỉ soft-delete, compact chưa chạy | Kiểm unused asset và compact task |
| Disk vẫn cao sau compact | Blob được tham chiếu, task fail, object-store lifecycle hoặc metric delay | Đọc task log, blob store metrics và topology |
| Release đang dùng bị chọn | Last-download không phản ánh deployment hoặc policy scope sai | Dừng task; loại khỏi policy, bảo vệ release |
| Docker image không pull được sau cleanup | Tag/manifest/layer đã bị dọn; deployment chỉ pin digest | Phục hồi từ backup/re-push, sửa retention Docker |
| Docker disk không giảm | Orphan manifest/layer task chưa chạy hoặc layer dùng chung | Chạy task theo đúng trình tự, kiểm tag/reference |
| Cleanup replica khác nhau | Policy chỉ chạy local; deletion không replicate | Thiết lập policy riêng từng instance |
| Preview khác số lượng thực tế | Snapshot thay đổi trước thời điểm chạy | Lưu timestamp, preview lại gần thời gian apply |
| Asset upload mới bị dọn | Unused asset task chạy khi upload còn diễn ra | Kiểm delay minute/hour và task overlap |
| Task chạy quá lâu | Repository lớn, preview/query nặng, task chồng nhau | Chạy off-peak, phân vùng repo/policy, xem DB/storage |
| Retain N giữ sai version | Format/version sorter/edition/version issue | Tắt rule, kiểm release note và phục hồi nếu cần |

### 14.1. Component count giảm nhưng Blob Store không giảm

Đây thường không phải lỗi ngay lập tức. Kiểm tra component soft-delete, unused asset cleanup, compact task, object storage lifecycle và blob references. Không lặp chạy cleanup policy liên tục với kỳ vọng free disk nếu compact chưa hoàn tất.

### 14.2. Release không được phép xóa

Dừng hoặc disable task nếu vẫn đang có nguy cơ ảnh hưởng artifact quan trọng. Giữ task log, preview report và policy config. Xác định component ID/path, repository, version, consumer và backup. Sửa scope/criteria, restore nếu cần, chạy lại preview trước khi resume.

### 14.3. Retain Select Versions có hành vi bất ngờ

Tính năng này phụ thuộc version/edition/database/format. Khi nâng cấp Nexus, đọc release notes về cleanup criteria. Với môi trường Cloud, Sonatype đã thông báo ngày 4-9-2026 tạm disable Number of Versions cho một số format do nguy cơ chọn nhầm version mới hơn để xóa. Với Self-Hosted, kiểm tra release notes tương ứng; không áp suy luận Cloud trực tiếp. Nếu chưa xác minh, dùng age/usage/release criteria đã test hoặc retention thủ công có approval.

## 15. Bài tập thực hành

### Bài 1 — Phân loại dữ liệu

Một Nexus có maven-pr, maven-snapshot, maven-prod, npm-proxy, docker-dev và raw-evidence. Lập retention matrix gồm owner, consumer, criticality, cadence, khả năng tái tạo, legal hold và expiry. Giải thích vì sao maven-prod và raw-evidence không dùng policy 30 ngày.

### Bài 2 — Cleanup policy cho PR build

Tạo policy cho prerelease/SNAPSHOT trong maven-pr:

1. Chọn Component Age hoặc Component Usage.
2. Chỉ định window ngắn theo PR lifecycle.
3. Preview.
4. Xác nhận không match production release.
5. Gắn policy và chạy ở staging.
6. Theo dõi component count và blob bytes.

### Bài 3 — Proxy cache không dùng

Với maven-central-proxy, chọn Component Usage. Xác định ngưỡng dài hơn cadence build và test một package không tải trong window. Xác minh upstream còn khả dụng trước khi quyết định cache retention.

### Bài 4 — Docker cleanup

Tạo image với nhiều tag và layer dùng chung. Xóa tag test theo policy, chạy lần lượt incomplete upload, repository cleanup, unused manifests/images và compact trên staging. Kiểm tra image vẫn được deploy theo tag/digest có giữ hay không; chú ý manifest pull bằng digest.

### Bài 5 — Soft-delete và compact

Quan sát Blob Store trước cleanup, sau repository cleanup và sau compact. Ghi component count, soft-delete count, blob bytes và task duration. Giải thích vì sao disk không nhất thiết giảm ngay sau bước đầu.

### Bài 6 — Legal hold và rollback

Đánh dấu release có incident investigation vào retention hold theo quy trình tổ chức. Thử preview một policy rộng và chứng minh release bị loại khỏi tập xóa. Thực hành restore một artifact từ backup vào môi trường cách ly, tải lại và so SHA-256.

### Bài 7 — Version retention feature

Xác định Nexus version, edition, database và format. Kiểm tra Number of Versions có hỗ trợ không; đọc release notes trước khi bật. Test các version prerelease/stable trên staging và xác nhận không đánh dấu version mới sai.

## 16. Checklist nghiệm thu

- [ ] Đã phân loại production release, rollback, candidate, snapshot, proxy cache, Docker, evidence và temporary upload.
- [ ] Mỗi repository có owner, consumer, purpose và retention class.
- [ ] Có retention matrix được product/security/compliance phê duyệt.
- [ ] Không dùng last-download làm tín hiệu duy nhất cho artifact production/DR.
- [ ] Cleanup Criteria đã được xác minh theo format/version.
- [ ] Đã hiểu Component Age khác nhau giữa hosted và proxy.
- [ ] Component Usage xử lý component chưa từng tải theo tài liệu.
- [ ] Release Type, Asset Name Matcher và Retain Select Versions được test riêng.
- [ ] Hiểu criteria trong một policy được kết hợp; nhiều policy có thể overlap.
- [ ] Policy đã gắn vào đúng hosted/proxy repository; không chỉ group endpoint.
- [ ] Preview gần thời gian apply, có report và owner review.
- [ ] Không có release đang deploy/rollback/legal hold bị chọn nhầm.
- [ ] Repository cleanup task và unused asset cleanup task được theo dõi.
- [ ] Compact blob store được schedule cho từng Blob Store cần reclaim.
- [ ] Có recovery window nếu cấu hình Blobs Older Than hỗ trợ và cần thiết.
- [ ] Docker task được cấu hình đủ bước; kiểm tra tag/digest/layer references.
- [ ] Cleanup/replication được quản lý trên từng instance cần thiết.
- [ ] Backup database/blob store trước thay đổi retention quan trọng và có restore test.
- [ ] Task log, audit log, component count và physical storage được theo dõi.
- [ ] Có owner/expiry cho exception và legal hold.
- [ ] Không dùng SQL/blob-directory manipulation để xóa dữ liệu trực tiếp.
- [ ] Có negative test chứng minh release quan trọng được giữ lại.

## Tài liệu tham khảo chính thức

1. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): criteria, assign policy, preview, soft-delete, compact blob store, Docker cleanup và giới hạn theo format.
2. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): repository cleanup, unused asset blobs, compact blob store và các task bảo trì.
3. [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): retention theo component age/last download, cleanup development và proxy repositories.
4. [Sonatype — Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): lifecycle, tagging và cleanup theo build stages.
5. [Sonatype — 2026 Nexus Repository Cloud Release Notes](https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html): thay đổi Number of Versions trong Cloud ngày 4-9-2026; cần phân biệt với Self-Hosted.
6. [Sonatype — How to Restore Nexus Repository Usage](https://www.sonatype.com/hubfs/1-2025_Website-Assets/resource_files/Guide-How-to-Restore-Nexus-Repository-Usage.pdf): xử lý storage pressure, backup và cleanup policy.
