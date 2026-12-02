# Giữ đủ artifact để dựng lại và quay về bản phát hành cần thiết

## 1. Mục tiêu và phạm vi

Nexus Repository có thể chứa hàng triệu component và asset được tạo bởi build, release, proxy cache và pipeline triển khai. Nếu giữ mọi thứ vô thời hạn, dung lượng và chi phí backup tăng liên tục; nếu xóa quá sớm, tổ chức có thể mất dependency để dựng lại phần mềm, không còn artifact đã được phê duyệt để rollback hoặc không đáp ứng yêu cầu audit và incident response.

Bài học thuộc chương **Chính sách lưu giữ**, tập trung **giữ đủ artifact để dựng lại và quay về bản phát hành cần thiết**. Nội dung mô tả cách thiết kế retention theo vòng đời phần mềm: giữ release đang chạy và các phiên bản rollback, giữ dependency cần cho build tái lập, làm sạch snapshot/prerelease và proxy cache ít được dùng, bảo vệ bằng chứng phát hành, rồi thu hồi dung lượng theo quy trình có thể kiểm soát.

Sau bài học, bạn có thể:

1. Xác định artifact cần giữ để build, deploy, audit và rollback.
2. Thiết lập retention horizon theo môi trường, format và mức độ quan trọng.
3. Phân biệt Component Age, Component Usage, Release Type, Asset Name Matcher và Retain Select Versions.
4. Thiết kế Cleanup Policy cho Hosted và Proxy repository.
5. Dùng preview/CSV và canary cleanup trước khi chạy rộng.
6. Phân biệt soft delete, Trash, purge và blob store compaction.
7. Giữ release manifest, signature, SBOM, provenance và dependency closure.
8. Xử lý replication, backup, restore và yêu cầu legal/security hold.
9. Đo hiệu quả cleanup và chứng minh vẫn khôi phục được release cần thiết.

> **Nguyên tắc:** retention được thiết kế theo khả năng tái dựng và thời gian cần rollback. Dung lượng tiết kiệm chỉ là một phần của quyết định; artifact đã phát hành phải được giữ đủ lâu, định danh bất biến và có bằng chứng để khôi phục.

## 2. Artifact retention phục vụ điều gì?

Retention không đồng nghĩa chỉ giữ package vừa được download gần đây. Nexus là một phần của chuỗi cung ứng phần mềm; artifact có thể cần thiết dù không còn request tải trong vài tháng:

- **Build reproducibility:** dựng lại release từ source commit, plugin, dependency và parent POM đã dùng.
- **Deployment recovery:** triển khai lại đúng binary/image đã chạy trước incident.
- **Rollback:** quay về một trong các release đã xác minh là ổn định.
- **Security response:** điều tra package có lỗ hổng, xác định version và nơi đã sử dụng.
- **Audit/compliance:** lưu manifest, checksum, signature, SBOM, provenance và approval.
- **Disaster recovery:** tái tạo dịch vụ sau mất node, storage hoặc site.

Một proxy dependency có thể không được dùng gần đây nhưng vẫn cần cho build tái lập release cũ. Một release production có thể ít được tải vì image đang chạy trong cluster, nhưng phải được giữ để rollback. Do đó, không áp dụng một ngưỡng last-downloaded giống nhau cho toàn bộ Nexus.

### 2.1. Phân loại artifact theo vòng đời

| Nhóm | Ví dụ | Mục tiêu lưu giữ |
|---|---|---|
| Release production hiện hành | JAR, npm package, Docker image đang chạy | Giữ trong thời gian triển khai hoặc support |
| Rollback candidates | Một số release trước đã xác minh | Giữ theo rollback window và RTO |
| Release đã hết support | Version cũ không còn triển khai | Chuyển sang archive/retention theo policy |
| Snapshot/prerelease | Maven SNAPSHOT, npm prerelease, CI build | Giữ ngắn hơn, chọn build có giá trị |
| Proxy cache | Dependency upstream được cache | Giữ theo build frequency và reproducibility |
| Build-only/transient | Test fixtures, ephemeral package | Xóa sau khi hết thời hạn cần thiết |
| Evidence | POM, checksum, signature, SBOM, provenance, manifest | Giữ cùng vòng đời release hoặc lâu hơn |
| Security/legal hold | Artifact đang điều tra hoặc thuộc yêu cầu pháp lý | Không cleanup cho tới khi hold được gỡ |

### 2.2. Recovery horizon

Trước khi đặt policy, xác định:

- **Rollback window:** cần quay lại được bao nhiêu release trước?
- **Build reproducibility window:** cần dựng lại release cũ trong bao lâu?
- **Support lifetime:** version còn được hỗ trợ đến ngày nào?
- **Audit/legal retention:** bằng chứng phải được giữ bao lâu?
- **RTO/RPO:** thời gian phục hồi và mức mất dữ liệu chấp nhận được.
- **Dependency closure:** release cần những component, plugin, base image và metadata nào?

Ví dụ, nếu mỗi tháng phát hành một lần và yêu cầu rollback về ba release trước, chỉ giữ hai tuần last-downloaded là không đủ: một release không được tải trực tiếp trong hai tháng vẫn có thể là bản rollback bắt buộc.

## 3. Xây dựng retention matrix

Không bắt đầu bằng một Cleanup Policy toàn cục. Lập ma trận theo repository và vai trò của nội dung:

| Repository | Nội dung | Policy gợi ý | Ngoại lệ |
|---|---|---|---|
| maven-releases | Release Maven nội bộ | Giữ version còn support và N release gần nhất | Legal/security hold, LTS |
| maven-snapshots | Snapshot build | Tuổi ngắn, cleanup theo last download | Snapshot dùng trong hotfix đang mở |
| maven-public-proxy | Dependency upstream | Giữ lâu hơn build/recovery horizon | Dependency cần dựng release lịch sử |
| npm-releases | Package version đã phát hành | Giữ release theo support window | Package được nhiều ứng dụng pin |
| npm-proxy | npm cache | Cleanup package ít dùng sau horizon | Lockfile của release được hỗ trợ |
| docker-release | Image production | Giữ digest đang chạy và các digest rollback | Image long-lived |
| docker-proxy | Base image cache | Giữ theo base image/build horizon | Base image của release cần tái lập |
| pypi-internal | Wheel/sdist nội bộ | Giữ release được hỗ trợ và versions cần audit | Package lớn, khó dựng lại |
| raw-release-evidence | SBOM, signature, manifest | Gắn với release record, retention dài | Compliance/incident hold |

Các con số cụ thể phải được xác định từ release cadence, support policy, storage capacity, số version cần rollback và khả năng tái tải upstream. Không coi 30/90/365 ngày là mặc định phù hợp cho mọi repository.

### 3.1. Ba lớp retention

~~~mermaid
flowchart TD
    A["Artifact được publish hoặc cache"] --> B["Active retention"]
    B --> C{"Còn được deploy, build hoặc rollback?"}
    C -->|Có| D["Giữ trong repository active"]
    C -->|Không| E["Archive / extended retention"]
    E --> F{"Còn audit, legal hoặc recovery hold?"}
    F -->|Có| G["Giữ evidence và artifact cần thiết"]
    F -->|Không| H["Cleanup policy preview"]
    H --> I["Soft delete"]
    I --> J["Recovery observation window"]
    J --> K["Compact blob store theo lịch"]
    K --> L["Hard deletion / reclaim storage"]
~~~

Active retention là phần consumer còn cần. Extended retention lưu release lịch sử và evidence. Cleanup/reclaim là giai đoạn cuối, thực hiện sau khi mọi hold và recovery need được kiểm tra.

## 4. Hiểu Cleanup Policy trong Nexus

Cleanup Policies giúp quản lý storage bằng cách đánh dấu component cũ, không còn dùng hoặc không phù hợp tiêu chí để cleanup. Policy không được cấu hình sẵn cho mọi repository; quản trị viên cần tạo policy, gắn vào repository và lên lịch cleanup task.

Tài liệu Sonatype hiện hành mô tả workflow:

1. Admin tạo một hoặc nhiều Cleanup Policies theo nhu cầu.
2. Gắn policy vào Hosted hoặc Proxy repository.
3. Lập lịch cleanup task để áp dụng policy.
4. Cleanup task soft-delete component phù hợp.
5. Chạy Admin - Compact blob store ở off-peak để reclaim dung lượng.

Một repository có thể gắn nhiều policy. Các điều kiện trong cùng policy được kết hợp để chỉ cleanup component đáp ứng tất cả điều kiện đã chọn. Nhiều policy có thể overlap và cùng nhắm tới một component; phải xem tổng hợp kết quả trước khi áp dụng.

### 4.1. Hosted và Proxy có ngữ nghĩa tuổi khác nhau

| Tiêu chí | Hosted repository | Proxy repository |
|---|---|---|
| Component Age | Thời điểm component được upload hoặc update | Thời điểm component được download lần đầu |
| Component Usage | Thời điểm component được download gần nhất | Thời điểm component được download gần nhất |
| Ý nghĩa vận hành | Tuổi artifact nội bộ đã publish | Tuổi cache tại proxy |
| Rủi ro | Xóa release cũ nhưng còn cần rollback | Xóa dependency cần dựng lại build |

Component age không phải lúc nào cũng là thời điểm tạo artifact upstream. Với Proxy, age phản ánh lúc Nexus cache component lần đầu. Việc upstream phát hành artifact từ nhiều năm trước không có nghĩa cache đó đã cũ trong Nexus nhiều năm.

### 4.2. Component Usage và Last Downloaded

Component Usage (Days) đánh giá thời gian từ lần download gần nhất. Nếu component chưa từng được tải, ngày publish/update được dùng làm mốc.

Các thuộc tính Blob Created, Blob Updated và Last Downloaded được dùng trong cleanup logic:

- **Blob Created:** thời điểm asset được tạo trong blob store.
- **Blob Updated:** lần cập nhật gần nhất của blob; ban đầu thường trùng Blob Created.
- **Last Downloaded:** thời điểm asset được tải hoặc update theo cơ chế theo dõi download.

Sonatype Support ghi Last Downloaded mặc định bị hạn chế cập nhật quá thường xuyên vì hiệu năng; thường chỉ cập nhật một lần trong khoảng 12 giờ. Vì vậy, không dùng timestamp này như log request thời gian thực hoặc bằng chứng chính xác rằng chưa có consumer sử dụng.

## 5. Các cleanup criteria

Criterion có thể có trên UI/API phụ thuộc format, database, edition và version:

| Criterion | Ý nghĩa | Dùng khi |
|---|---|---|
| Component Age (Days) | Tuổi component theo repository semantics | Xóa snapshot/cache quá cũ |
| Component Usage (Days) | Thời gian kể từ lần download gần nhất | Giữ nội dung consumer đang dùng |
| Release Type | Phân biệt Release với Prerelease/Snapshot theo format | Chỉ cleanup snapshot/prerelease |
| Asset Name Matcher | Lọc asset/component theo tên/path và regex | Bỏ asset test, metadata hoặc artifact không cần |
| Retain Select Versions / Number of Versions | Giữ số version mới nhất theo format hỗ trợ | Repository publish version thường xuyên |

Không phải tất cả criteria áp dụng cho mọi format. Trước khi cấu hình, xem bảng support của version và runtime API/UI của instance.

### 5.1. Component Age

Dùng để giữ component trong một số ngày kể từ mốc age Nexus áp dụng. Ví dụ, snapshot Hosted có thể xóa component đã quá 45 ngày nếu không còn trong active build. Với Proxy, component age bắt đầu từ lần cache đầu tiên; việc upstream phát hành artifact nhiều năm trước không có nghĩa cache đó đã cũ trong Nexus nhiều năm.

Không đặt age ngắn cho release Hosted chỉ dựa trên dung lượng. Artifact không được download gần đây vẫn có thể là rollback candidate.

### 5.2. Component Usage

Dùng khi muốn giữ nội dung được consumer sử dụng thường xuyên. Ví dụ proxy Maven có thể giữ dependency được tải trong 120 ngày nếu build cadence và recovery policy cho phép.

Hãy đặt horizon dài hơn khoảng cách tối đa giữa các lần build của ứng dụng. Với ứng dụng seasonal, batch hoặc release ít lần, last-download ngắn có thể xóa dependency trước mùa tiếp theo.

### 5.3. Release Type

Release Type phân loại prerelease/release theo semantics từng format. Ví dụ:

- Maven: version chứa chuỗi SNAPSHOT là prerelease.
- npm: semver prerelease có dấu gạch nối.
- Yum: thuộc tính release trong RPM header có thể chứa alpha, beta, rc, pre, prerelease hoặc snapshot.

Đừng tự viết regex thay cho Release Type khi format có criterion chuyên biệt. Các format khác có quy tắc version riêng; xác minh trong Cleanup Criteria by Format.

### 5.4. Retain Select Versions

Tính năng giữ số version mới nhất chỉ hỗ trợ một số format, edition, database và version. Tài liệu Sonatype hiện hành nêu:

- Maven: retain theo version number cho release repositories; khả năng được giới thiệu từ 3.70.
- Docker: retain theo tuổi manifest.
- Từ 3.95: UI mới bổ sung các format như npm, APT và PyPI trong các điều kiện triển khai được hỗ trợ.
- Tính năng này yêu cầu Nexus Repository Pro và PostgreSQL trong các trường hợp được tài liệu mô tả; kiểm tra đúng build/format trước khi dựa vào nó.

Giữ 5 version Maven mới nhất không có nghĩa mọi asset quan trọng khác đều được giữ. Release LTS, release được pin, image digest đang chạy và legal hold vẫn cần exception hoặc archive strategy riêng.

## 6. Asset Name Matcher và rủi ro regex

Asset Name Matcher lọc theo component name, namespace hoặc path. Cú pháp regex phụ thuộc database và lịch sử migration:

| Database | Regex semantics | Lưu ý |
|---|---|---|
| OrientDB legacy | Apache Lucene regular expression query syntax | Không tương thích trực tiếp Java Pattern/PCRE |
| PostgreSQL/H2 | Java regular expressions | Pattern có thể match ở bất kỳ vị trí nào trong path |

Khi migrate OrientDB sang PostgreSQL/H2, policy cũ có thể match nhiều asset hơn hoặc ít hơn mong đợi. Sonatype lưu ý cần xem lại leading slash trong asset matcher khi chuyển sang PostgreSQL; thiếu slash có thể khiến match/cleanup khác kỳ vọng. Test regex với fixture path đại diện trước khi gắn policy production.

### 6.1. Quy trình test matcher

1. Thu thập path đại diện: package cần giữ, package cần xóa, path gần giống và nested namespace.
2. Chạy matcher trên bản sao dữ liệu hoặc script kiểm tra riêng theo đúng regex engine.
3. Kiểm tra positive và negative cases.
4. So preview CSV với danh sách kỳ vọng.
5. Chỉ sau approval mới gắn policy vào repository production.

## 7. Gắn policy và preview trước khi cleanup

### 7.1. Tạo Cleanup Policy

Trong Nexus One UI, thường vào Settings → Cleanup Policies. Trong Classic UI, thường vào Settings → Repository → Cleanup Policies. Tên menu có thể thay đổi theo version/build.

Khi tạo policy:

1. Đặt tên duy nhất, rõ mục tiêu và format.
2. Chọn format phù hợp; dùng All formats chỉ khi criterion thực sự phù hợp.
3. Chọn release type nếu cần.
4. Chọn criteria đủ cụ thể.
5. Với UI/version hỗ trợ, giới hạn policy cho repository được chọn.
6. Kiểm tra Number of Versions nếu có support và cần giữ phiên bản gần nhất.
7. Dùng Preview Cleanup Policy Results.
8. Lưu policy sau khi review.

### 7.2. Gắn policy vào repository

Policy có thể gắn cho Hosted và Proxy repository. Việc add/edit policy trên repository yêu cầu repository admin edit privilege phù hợp.

1. Chọn repository.
2. Mở phần Cleanup.
3. Chọn policy trong Available.
4. Chuyển vào Applied.
5. Xem lại tất cả policy đã áp dụng.
6. Save và ghi change reference.

Một component có thể bị nhiều policy cùng nhắm tới. Review tổng hợp tác động của các policy trước khi chạy.

### 7.3. Preview là snapshot, không phải audit tuyệt đối

Preview giúp xem component nào hiện đang thỏa điều kiện. Trong PostgreSQL UI, có thể xem danh sách trực tiếp hoặc tạo CSV; Classic UI có thể yêu cầu Generate CSV Report.

CSV preview có thể chứa namespace, name, version và path. Dùng nó để review:

- Có release đang chạy hoặc rollback candidate không?
- Có asset evidence cần giữ không?
- Có component ít download nhưng vẫn cần tái dựng không?
- Có package bị nhiều ứng dụng pin không?
- Có component đang trong security/legal hold không?
- Có pattern matcher match quá rộng không?

Preview chỉ là snapshot tại thời điểm truy vấn. Consumer có thể download artifact, build có thể publish component mới hoặc metadata thay đổi trước lúc cleanup chạy. Sonatype ghi preview có timeout để hạn chế tác động hiệu năng; với repository rất lớn, thời gian tạo CSV phụ thuộc quy mô.

Preview không thay backup, approval hoặc audit record. Lưu CSV cùng change ticket và chạy preview lại ngay trước cleanup.

## 8. Cleanup lifecycle: soft delete, Trash và compaction

### 8.1. Cleanup Policy thực hiện soft delete

Cleanup service đánh dấu component để loại bỏ khỏi view bình thường. Component đã soft-delete không xuất hiện như nội dung active, nhưng blob vẫn dùng storage. Soft delete cho phép recovery trong một số trường hợp trước khi compact task hard-delete dữ liệu.

Các system tasks liên quan:

| Task | Vai trò |
|---|---|
| Admin - Cleanup repositories using their associated policies | Chạy policy và soft-delete component phù hợp |
| Admin - Cleanup unused asset blobs | Soft-delete blob/asset orphan sau khi component được loại bỏ |
| Admin - Compact blob store | Xóa blob đã soft-delete khỏi storage và reclaim dung lượng |

Cleanup service task có lịch mặc định phụ thuộc version/cấu hình. Kiểm tra Tasks UI/task schedule của instance. Cleanup task hệ thống được tài liệu mô tả là tự tạo và được khôi phục khi service restart nếu bị xóa.

### 8.2. Compact blob store là bước phá hủy cuối

Sau soft delete, dung lượng chưa được trả lại ngay. Task Admin - Compact blob store loại blob đã soft-delete khỏi storage. Tạo/lên lịch task cho từng blob store cần reclaim theo hướng dẫn deployment.

Từ Nexus 3.80, task compact có property Blobs Older Than để giữ blob đã xóa mềm thêm số ngày trước khi xóa hẳn; giá trị mặc định được tài liệu mô tả là 0 ngày. Chọn observation/recovery window đủ để phát hiện deletion ngoài ý muốn trước compaction.

Với Nexus Repository Cloud, compact được quản lý tự động; tài liệu hiện hành mô tả lịch hằng ngày và blob soft-deleted tối thiểu 3 ngày mới được compact, sau đó underlying storage có thể giữ thêm một thời gian trước khi xóa vĩnh viễn. Không áp dụng thông số Cloud cho self-hosted.

### 8.3. Trash khác với Cleanup

Trash được dùng cho thao tác xóa thủ công đối với entity đủ điều kiện như repository, component hoặc asset:

- Entity được chuyển vào Trash và không còn ở active view.
- Admin có thể restore khi retention period chưa hết.
- Khi hết retention period, Purge task xóa database records và đánh dấu blob records để xóa mềm.
- Blob storage chỉ được reclaim ở bước compaction sau đó.

**Cleanup Policies và các system-driven cleanup operations không đưa nội dung đã cleanup vào Trash.** Không dựa vào Trash để khôi phục component bị cleanup theo policy. Muốn giữ khả năng phục hồi, phải thiết kế soft-delete/compact delay, backup và retention trước đó.

## 9. Giữ đủ dependency closure để dựng lại release

Giữ một JAR/image nhưng xóa dependency mà build cần thì release vẫn không thể tái dựng từ source. Hãy lập dependency closure cho release được hỗ trợ:

- Maven parent POM, BOM, plugins, JAR và classifier assets.
- Gradle plugin artifacts và dependencies.
- npm package phiên bản được lockfile tham chiếu.
- Python wheel/sdist và dependency đã pin.
- Docker base image digest và image layers.
- Toolchain, compiler, build image và build plugins.
- Checksum/signature, SBOM và provenance.

Một số dependency đến từ Proxy repository. Nếu upstream xóa package, đổi metadata hoặc không còn truy cập được, cache trong Nexus có thể là bản duy nhất giúp dựng lại release. Với critical release, cân nhắc copy/vendor dependency closure vào Hosted archive hoặc giữ Proxy cache đủ lâu.

### 9.1. Release archive

1. Chọn release manifest được approved.
2. Xác định toàn bộ direct/transitive dependencies và toolchain cần thiết.
3. Copy/preserve artifact và evidence theo khả năng format/công cụ được hỗ trợ.
4. Verify checksum sau archive.
5. Ghi nguồn gốc, thời điểm, policy và restore procedure.
6. Áp retention dài hơn repository cache thông thường.

Không xóa artifact nguồn chỉ vì archive job báo thành công; phải kiểm tra bản archive thực sự tải/restore được.

### 9.2. Lưu source và artifact cùng lineage

~~~yaml
release:
  name: payment-service
  version: 4.2.1
  git_commit: "0123456789abcdef"
  git_tag: "v4.2.1"
  nexus:
    repository: maven-releases
    group_id: com.acme.payments
    artifact_id: payment-service
    version: 4.2.1
    sha256: "REAL_SHA256_VALUE"
  build:
    workflow_run: "release-20841"
    toolchain: "temurin-21"
  dependencies:
    lockfile_digest: "REAL_LOCKFILE_DIGEST"
  evidence:
    sbom: "sbom-reference"
    provenance: "attestation-reference"
~~~

Đây là manifest minh họa của tổ chức, không phải schema Nexus. Giá trị digest phải là giá trị thật, lưu trong hệ thống có integrity và backup.

## 10. Retention theo format

### 10.1. Maven

- Tách Release và Snapshot Hosted.
- Snapshot/prerelease có thể dùng Component Age + Release Type hoặc usage criteria.
- Release Hosted giữ version còn support, rollback candidates và LTS.
- Retain selected versions chỉ áp dụng khi đúng edition/database/version; kiểm tra hỗ trợ trên instance.
- Giữ POM, main JAR, classifier, signature và metadata cần cho dependency resolution.

Không cleanup release chỉ vì không còn download gần đây; Maven metadata có thể được dùng trong build reproducibility.

### 10.2. npm

- Release package version đã publish nên bất biến.
- Prerelease/CI package có thể cleanup theo tuổi hoặc usage.
- Dist-tag không đại diện cho version content; giữ các version mà consumer lockfile tham chiếu.
- Retain selected versions phụ thuộc hỗ trợ format/version/DB.
- Kiểm tra tarball, metadata và evidence liên quan.

### 10.3. Docker

- Giữ digest đang chạy production và các digest rollback đã chọn.
- Tag là alias có thể thay đổi; retention phải dựa trên digest/manifest cần bảo tồn.
- Component Age/manifest age và Retain Select Versions có semantics riêng.
- Layer có thể được dùng chung bởi nhiều manifest; cleanup phải theo component/asset model của Nexus.
- Base image cache có thể cần cho build tái lập.

Không coi latest là bản cần giữ duy nhất. Lưu digest trong deployment manifest và kiểm tra image multi-architecture index.

### 10.4. PyPI, NuGet và các format khác

Kiểm tra criterion được hỗ trợ trên từng format. Python có thể cần wheel phù hợp platform/Python ABI cùng sdist; NuGet package có thể có symbol assets; APT/Yum metadata và signature có dependency riêng. Raw repository có thể chứa installer, checksum, manifest hoặc file phát hành không có metadata semantic như Maven.

Không mặc định giữ một số version theo tên nếu API/edition không hỗ trợ format đó. Với artifact evidence, dùng repository archive hoặc policy không cleanup nếu cần.

### 10.5. Proxy cache

- Giữ cache lâu hơn khoảng cách giữa các lần build ứng dụng.
- Tìm component ít download nhưng được lockfile/version cũ tham chiếu.
- Ưu tiên loại bỏ cache không còn được dùng thay vì mọi component cũ.
- Với upstream dễ thay đổi hoặc không bảo đảm availability, mirror critical dependencies vào Hosted archive.
- Theo dõi cache miss/re-download và build failure sau cleanup.

## 11. Replication và nhiều Nexus instance

Cleanup policy chỉ tác động instance/repository nơi policy được chạy. Sonatype lưu ý Content Replication không replicate việc component bị xóa ở remote repository. Do đó, mỗi remote instance cần policy và retention riêng.

Trong multi-site design:

1. Xác định repository nào authoritative.
2. Ghi rõ replication direction và deletion behavior.
3. Đồng bộ retention matrix nhưng điều chỉnh theo vai trò từng site.
4. Kiểm tra remote vẫn giữ release cần thiết.
5. Xác minh restore từ từng site, không chỉ node primary.
6. Không cho cleanup local phá hủy bản sao duy nhất của release.

Nếu secondary site là disaster-recovery copy, policy trên site đó có thể phải giữ lâu hơn production cache. Bản sao không thay thế backup độc lập.

## 12. Backup, restore và retention

Retention policy không thay thế backup. Trước khi cleanup diện rộng:

- Có backup nhất quán của database và blob stores theo hướng dẫn version/deployment.
- Biết backup point và recovery point có chứa artifact nào.
- Kiểm tra restore trong môi trường isolated.
- Bảo toàn cấu hình repository, blob store, task/policy và secret/certificate liên quan.
- Có runbook restore và owner chịu trách nhiệm.

Nexus metadata database và blob content phải nhất quán. Chỉ backup database hoặc chỉ copy một blob directory không đủ chứng minh có thể restore repository hoàn chỉnh. Dùng phương pháp backup/restore được Sonatype hỗ trợ cho loại database, blob store và HA/Cloud deployment.

### 12.1. Retention của backup

| Bản backup | Mục tiêu | Lưu giữ |
|---|---|---|
| Frequent recovery point | Khôi phục sau lỗi vận hành gần đây | Theo RPO/RTO |
| Daily/weekly | Phục hồi lỗi phát hiện muộn | Theo incident detection window |
| Monthly/quarterly | Audit, compliance, long-tail recovery | Theo policy |
| Release archive | Tái dựng release lịch sử | Theo support/legal lifetime |

Không cleanup artifact active rồi tin rằng backup hiện có chắc chắn chứa đầy đủ dependency closure. Phải restore thử và kiểm tra release thực tế.

### 12.2. Restore test định kỳ

1. Chọn một release đã deploy.
2. Lấy release manifest và danh sách asset/dependency.
3. Restore Nexus backup vào môi trường test theo tài liệu chính thức.
4. Download lại artifact từ repository đã restore.
5. Verify checksum/digest.
6. Dựng lại hoặc deploy canary ứng dụng.
7. Chạy smoke test.
8. Ghi thời gian và kết quả so với RTO/RPO.

Một backup chỉ được xem là hữu ích khi restore được database, blob và artifact cần thiết.

## 13. Thiết kế Cleanup Policy theo giai đoạn

### 13.1. Inventory

Thu thập repository format/type, component count, storage usage, publish rate, download rate, release cadence, consumers và dependency retention requirements. Xác định repository nào chứa production releases hoặc archive evidence.

### 13.2. Policy ở staging

Tạo policy có criteria rõ, gắn vào staging repository hoặc bản sao thử nghiệm. Chạy preview, so kết quả với expected components và kiểm tra matcher.

### 13.3. Preview production

Tạo CSV preview cho repository production. Review cùng artifact owner, release manager, build team và security/compliance owner khi có hold. Ghi số component, dung lượng ước tính và danh sách excluded assets.

### 13.4. Canary cleanup

Chạy trên repository rủi ro thấp hoặc scope nhỏ. Theo dõi cleanup task, soft-delete count, component search và consumer build. Không chạy compact ngay khi cleanup đầu tiên vừa hoàn tất nếu recovery window chưa qua.

### 13.5. Mở rộng và compaction

1. Áp policy lên repository tiếp theo.
2. Lặp preview và approval.
3. Chạy cleanup theo lịch off-peak.
4. Quan sát soft-delete window.
5. Compact theo từng blob store sau khi xác nhận không cần restore.
6. So storage metrics trước/sau và cập nhật retention record.

## 14. Ví dụ retention profile

Đây là ví dụ chính sách để bắt đầu thảo luận, không phải giá trị mặc định của Sonatype:

| Profile | Nội dung | Ví dụ horizon | Quy tắc |
|---|---|---:|---|
| Active releases | Production | Trong support lifetime | Giữ manifest/digest và asset |
| Rollback releases | Bản known-good trước đó | 5-10 release hoặc 180-365 ngày | Giữ tối thiểu số version rollback |
| Snapshots | CI development | 30-60 ngày | Cleanup theo tuổi và usage |
| Prereleases | RC/beta | 60-120 ngày | Giữ prerelease gắn release candidate đang xét |
| Proxy cache | Dependency upstream | 120-365 ngày tùy build cadence | Xóa cache ít dùng, giữ closure cho release |
| Build transient | Ephemeral package | 7-30 ngày | Cleanup sau khi build hoàn tất |
| Evidence/archive | Manifest, SBOM, signatures | Theo audit/support/legal | Tách khỏi cleanup cache |

Điều chỉnh theo khối lượng artifact, tốc độ tăng storage, business criticality, support horizon, chi phí rebuild và khả năng upstream. Với release LTS hoặc phần mềm có yêu cầu lưu trữ dài hạn, horizon có thể dài hơn nhiều.

## 15. Automation và API cho cleanup

Nexus cung cấp Cleanup Policies API và task operations. API/schema có thể thay đổi theo version, nên tải OpenAPI từ đúng instance trước khi tự động hóa.

API Reference hiện hành mô tả các field cleanup policy như:

~~~text
name
format
notes
criteriaLastBlobUpdated
criteriaLastDownloaded
criteriaReleaseType
criteriaAssetRegex
retain
~~~

Trường retain và format support phụ thuộc database/edition/version. Không gửi payload đoán từ tài liệu latest tới production.

Workflow automation an toàn:

1. GET policy/repository/task inventory.
2. So cấu hình hiện tại với desired state.
3. Tạo/update policy trong staging.
4. Chạy preview và lưu CSV.
5. Yêu cầu approval trước destructive schedule/run.
6. Chạy cleanup task theo API contract.
7. Poll task status và ghi result.
8. Chờ recovery window.
9. Chỉ chạy compact sau approval riêng.
10. Báo cáo storage và component count trước/sau.

Không cho CI publisher account chạy cleanup/delete. Dùng retention operator account riêng, có privilege quản lý policy/task cần thiết và audit.

## 16. Theo dõi hiệu quả và cảnh báo

Theo dõi theo repository/blob store:

- Total components/assets và tăng trưởng theo ngày/tuần.
- Blob store usage, free capacity và storage growth rate.
- Cleanup preview count so với actual soft-deleted count.
- Compact task duration và bytes reclaimed.
- Repository cache hit/miss và upstream download volume.
- Build failures hoặc missing dependency sau cleanup.
- Release recovery test success.
- Component bị giữ bởi legal/security exception.
- Replication lag và chênh lệch artifact giữa site.

### 16.1. SLO cho retention

Có thể định nghĩa:

- 100% release production đang support có release manifest và checksum/digest.
- Số lượng rollback candidates tối thiểu theo service tier.
- Tỷ lệ restore test thành công.
- RTO khôi phục artifact từ Nexus backup.
- Không có cleanup action xóa component thuộc active/legal hold.
- Không để storage vượt cảnh báo critical mà không có kế hoạch.

Đây là các SLO nội bộ; đặt ngưỡng cụ thể theo service tier và capacity.

## 17. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Policy không cleanup component nào | Chưa gắn policy, filter quá hẹp hoặc task chưa chạy | Kiểm tra repository assignment, criteria và task schedule |
| Cleanup xóa nhiều hơn dự kiến | Nhiều policy overlap hoặc regex semantics sai | Tắt schedule, giữ compaction dừng, review preview/matcher |
| Preview khác actual | Preview là snapshot; consumer/publish thay đổi trước run | Chạy preview lại ngay trước execution, ghi timestamp |
| Component biến mất nhưng disk không giảm | Soft delete chưa compact | Kiểm tra compact task theo blob store và recovery window |
| Component không ở Trash | Cleanup system không dùng Trash | Dùng soft-delete recovery/backup theo version; không tìm trong Trash |
| Last Downloaded không khớp log | Timestamp update được throttle | Không coi attribute là request log; tham chiếu logs/consumer inventory |
| Proxy cache xóa dependency cần thiết | Usage horizon ngắn hoặc build thưa | Tăng horizon, giữ dependency closure/archive |
| Maven release bị xóa do age | Policy áp nhầm Hosted Release | Tách repository/policy; exclude active/rollback/LTS release |
| Docker rollback image không còn | Tag bị cleanup hoặc manifest/layers đã compact | Giữ digest/manifest và retention cho deployed images |
| Policy regex hoạt động khác sau migration DB | OrientDB Lucene expression khác Java regex | Viết lại, test fixture và preview trên PostgreSQL/H2 |
| Retain versions không hiển thị | Format/edition/database/version không hỗ trợ | Kiểm tra entitlement và support matrix của instance |
| Secondary site vẫn còn component đã xóa | Deletion không replicated qua Content Replication | Cấu hình retention riêng ở remote repository |
| Compact không reclaim dung lượng | Blob store còn reference, task chưa chạy hoặc storage backend behavior | Kiểm tra task result, DB/blob consistency và storage metrics |
| Restore thiếu asset | Backup không nhất quán hoặc chỉ backup DB/blob | Thực hiện backup/restore theo supported procedure |

## 18. Bài thực hành: giữ khả năng rollback cho ứng dụng production

**Bối cảnh:** Nexus có Maven Release Hosted, Maven Snapshot Hosted, Maven Proxy, Docker Release Hosted và Docker Proxy. Ứng dụng payment-service phát hành hằng tuần, cần rollback ít nhất 5 release gần nhất và dựng lại release đã hỗ trợ trong 12 tháng. Snapshot build tăng nhanh; Proxy cache chiếm phần lớn dung lượng.

### Nhiệm vụ A — inventory và recovery horizon

1. Liệt kê repository, format, component count và storage usage.
2. Ghi release cadence và support period.
3. Lấy manifest/digest của 5 release production gần nhất.
4. Xác định dependency closure cho release trong 12 tháng.
5. Phân loại artifact phải giữ dài hạn, snapshot và cache.

### Nhiệm vụ B — thiết kế policy

1. Maven Snapshot: cleanup component cũ hơn horizon đã duyệt và không còn được dùng.
2. Maven Release: giữ tối thiểu 5 version rollback và release còn support.
3. Maven Proxy: chọn usage horizon dài hơn khoảng cách build tối đa; archive dependencies critical.
4. Docker Release: giữ digest production/rollback; không dựa vào tag latest.
5. Docker Proxy: giữ base image cần tái dựng các release được hỗ trợ.
6. Evidence repository: không cleanup manifest, SBOM, signature và provenance thuộc release hold.

### Nhiệm vụ C — preview và canary

1. Tạo Cleanup Policy cho Snapshot Hosted.
2. Preview và export CSV.
3. Review package cần giữ và regex matcher.
4. Gắn policy vào repository và chạy canary cleanup.
5. Kiểm tra component soft-delete và consumer build.
6. Chưa compact cho tới khi recovery window kết thúc và approval đạt.

### Nhiệm vụ D — recovery proof

1. Chọn một release trong 5 release rollback.
2. Tải Maven component hoặc Docker image theo digest.
3. Verify SHA-256/digest/signature.
4. Dựng lại ở staging từ dependency closure đã giữ.
5. Deploy canary và chạy smoke tests.
6. Ghi RTO, kết quả và danh sách artifact thiếu nếu có.

### Kết quả cần nộp

| Bằng chứng | Yêu cầu |
|---|---|
| Retention matrix | Repository, owner, horizon, exception |
| Release inventory | 5 rollback releases + manifest/digest |
| Dependency closure | Lockfile/POM/base images/plugins |
| Cleanup policy | Criteria, format, matcher và repository assignment |
| Preview report | CSV, review và approval |
| Cleanup evidence | Task result, soft-delete count |
| Compaction evidence | Blob store, thời điểm và reclaimed bytes |
| Restore proof | Download, checksum, deploy, smoke test và RTO |

**Tiêu chí đạt:** policy giảm tăng trưởng snapshot/cache nhưng vẫn giữ artifact của release được support và rollback; preview không chứa package thuộc hold; cleanup/compaction có approval; ít nhất một release cũ được phục hồi và xác minh thành công.

## 19. Checklist production

- [ ] Có owner cho từng repository và retention policy.
- [ ] Đã xác định rollback, build reproducibility, support và audit horizon.
- [ ] Release production có manifest, source/build identity và checksum/digest.
- [ ] Dependency closure và base image/toolchain cần thiết được giữ.
- [ ] Release Hosted tách khỏi Snapshot/CI transient repository.
- [ ] Proxy cache horizon dài hơn khoảng cách giữa các lần build cần hỗ trợ.
- [ ] Component Age và Component Usage được hiểu đúng theo Hosted/Proxy.
- [ ] Release Type và Retain Select Versions chỉ dùng ở format/edition/database hỗ trợ.
- [ ] Asset Name Matcher được test với đúng regex engine/database.
- [ ] Policy đã gắn đúng repository; không có scope wildcard vô ý.
- [ ] Preview/CSV được review và lưu cùng change ticket.
- [ ] Có canary cleanup trước khi mở rộng.
- [ ] Soft-delete recovery window được xác định.
- [ ] Trash không bị nhầm với cleanup soft delete.
- [ ] Compact blob store có approval/lịch riêng và chạy theo từng blob store cần thiết.
- [ ] Replica/remote repository có retention riêng.
- [ ] Backup gồm database và blob storage theo supported procedure.
- [ ] Restore test thực tế chứng minh tải được artifact và dựng lại ứng dụng.
- [ ] Legal/security hold loại khỏi cleanup.
- [ ] Metrics component/storage/reclaimed bytes/build failures được theo dõi.
- [ ] Có quy trình rollback khi cleanup preview/result bất thường.

## 20. Tài liệu tham khảo chính thức

1. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): criteria, repository assignment, preview, soft delete, compact blob store và format support.
2. [Sonatype — Cleanup Policies API](https://help.sonatype.com/en/cleanup-policies-api.html): policy fields, format và retain criteria qua REST API.
3. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): cleanup, unused asset blobs và compact task.
4. [Sonatype — Trash](https://help.sonatype.com/en/trash.html): restore entity bị xóa thủ công, purge và retention period.
5. [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): cleanup strategy theo usage, growth và repository activity.
6. [Sonatype Support — Blob Created, Blob Updated and Last Downloaded](https://support.sonatype.com/hc/en-us/articles/34029452416275-Repository-What-do-the-Blob-Created-Blob-Updated-and-Last-Downloaded-attribute-means): timestamp semantics và update interval.
7. [Sonatype — Search for Components](https://help.sonatype.com/en/searching-for-components.html): component/asset metadata và download attributes.
8. [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): backup/restore Nexus theo deployment.

**Ghi nhớ:** Giữ artifact theo khả năng build lại, support và rollback; đừng chỉ dựa vào tuổi hoặc lần download gần nhất. Tách release, snapshot, proxy cache và evidence; preview policy trước khi chạy; nhớ cleanup là soft delete, còn compact blob store mới reclaim storage. Trash là cơ chế khác và cleanup tự động không đi vào Trash. Bảo vệ dependency closure, replica và backup; chỉ compact sau recovery window/approval; định kỳ restore thử một release thực tế để chứng minh retention policy vẫn đáp ứng mục tiêu phục hồi.
