# Phân biệt xóa component với xóa từng asset

> **Chương:** Chính sách lưu giữ  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** Hiểu quan hệ component–asset trong Sonatype Nexus Repository; chọn xóa cả component hay một asset, sử dụng UI/REST API đúng đối tượng, đánh giá ảnh hưởng của asset dùng chung, Trash/restore, cleanup policy, blob store compaction và quy trình xóa an toàn theo format.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt component và asset trong mô hình dữ liệu Nexus.
2. Giải thích vì sao một component có thể chứa nhiều asset.
3. Chọn thao tác xóa component hoặc asset đơn lẻ theo mục đích.
4. Dự đoán ảnh hưởng của việc xóa component lên các asset liên quan.
5. Nhận biết asset có thể được chia sẻ giữa nhiều component, đặc biệt với Docker layers.
6. Tìm đúng component ID/asset ID trước khi gọi REST DELETE.
7. Phân biệt xóa thủ công, cleanup policy, Trash, purge và blob store compaction.
8. Xác định giới hạn repository type/edition/version cho khả năng khôi phục.
9. Kiểm thử tác động với Maven, npm, Docker/OCI, Helm và Raw.
10. Thiết kế quy trình approval, audit, backup và retention để tránh xóa nhầm.

**Nguyên tắc:** component là đơn vị package/version ở mức logic; asset là một file hoặc đối tượng nội dung cụ thể thuộc component. Xóa component thường xóa các asset liên quan; xóa một asset chỉ tác động tới đúng asset đó. Phải xác định đúng đối tượng trước khi thao tác.

## 2. Component và asset khác nhau thế nào?

Trong Nexus, component đại diện một package ở mức format và tọa độ/version. Asset là file được lưu và phân phối cho component đó. Component thường tập hợp metadata và một hoặc nhiều assets.

Ví dụ Maven:

```text
Component:
  groupId: org.example
  artifactId: billing-client
  version: 2.4.1

Assets:
  billing-client-2.4.1.pom
  billing-client-2.4.1.jar
  billing-client-2.4.1-sources.jar
  billing-client-2.4.1-javadoc.jar
  checksum/metadata files (tùy format và cách publish)
```

Ví dụ npm:
- Component: package name và version.
- Asset: tarball package, ví dụ billing-client-2.4.1.tgz.

Ví dụ Docker:
- Component: image/repository reference được Nexus quản lý.
- Assets: manifest, config và layer blobs liên quan; một số blob có thể dùng chung giữa nhiều image.

Ví dụ Raw:
- Mỗi file thường là một asset.
- Không phải mọi repository format đều có cùng mức grouping component như Maven; phải xem cách Nexus biểu diễn format đó.

### 2.1. Quan hệ một component – nhiều assets

```mermaid
flowchart TD
  C["Component: billing-client 2.4.1"] --> A1["Asset: POM"]
  C --> A2["Asset: main JAR"]
  C --> A3["Asset: sources JAR"]
  C --> A4["Asset: javadoc JAR"]
  C --> A5["Asset: checksum/metadata"]
```

Nếu release Maven bị lỗi và cần loại bỏ toàn bộ version, xóa component thường phù hợp hơn xóa từng file. Nếu chỉ một file phụ bị publish nhầm và các asset khác vẫn phải phục vụ, cần đánh giá xóa asset cụ thể.

### 2.2. Asset dùng chung

Không luôn tồn tại quan hệ một-một giữa asset và component. Với một số format, một asset có thể được nhiều component tham chiếu hoặc được dùng chung. Sonatype nêu ví dụ Docker layers: xóa một Docker image component không xóa các layer còn được image khác dùng.

Vì vậy:
- Xóa component không đồng nghĩa chắc chắn mọi blob vật lý liên quan lập tức biến mất.
- Xóa một asset không có nghĩa toàn bộ package/version đã biến mất.
- Cleanup blob và reclaim dung lượng là giai đoạn riêng.
- Cần đánh giá reference và format-specific behavior trước khi suy luận dung lượng thu hồi.

## 3. Khi nào xóa component?

Xóa component phù hợp khi muốn loại bỏ toàn bộ package/version logic khỏi repository.

Ví dụ:
- Maven version bị publish sai hoặc chứa binary lỗi.
- npm version bị thu hồi khỏi hosted repository nội bộ.
- Docker image tag/component không còn được phép phân phối.
- Một release candidate bị reject và cần loại khỏi repository candidate.
- Một version cũ đáp ứng cleanup policy và không còn cần cho rollback.

Khi xóa component, Nexus xóa component record và các assets liên quan theo semantics của format. Một số asset được chia sẻ có thể vẫn tồn tại vì còn được component khác tham chiếu.

Trong UI, thao tác Delete component chỉ khả dụng với component thuộc hosted hoặc proxy repository; group repository là endpoint hợp nhất để đọc, không phải nơi quản lý/xóa component trực tiếp. Việc xóa trên proxy cũng không phải cơ chế xóa package khỏi upstream remote. Trash/restore có phạm vi hẹp hơn: chỉ áp dụng cho hosted repository đủ điều kiện theo version/entitlement.

### 3.1. Tác động của component deletion

| Hạng mục | Tác động thường gặp |
|---|---|
| Component record | Bị loại khỏi active repository view |
| Associated assets | Bị xóa cùng component theo quan hệ của format |
| Consumer resolve | Có thể không tải được version đó nữa |
| Maven metadata/index | Có thể cần thời gian/cơ chế cập nhật tùy repository/client |
| Docker layers dùng chung | Có thể tiếp tục tồn tại nếu image khác còn tham chiếu |
| Search/cache | Kết quả hoặc metadata có thể cần được cập nhật |
| Rollback | Có thể mất nguồn tải version cũ nếu không còn bản lưu |

Xóa component có blast radius lớn hơn khi component chứa nhiều classifier/assets. Trước khi chạy, kiểm tra component detail và danh sách associated assets.

### 3.2. API xóa component

Nexus REST API có endpoint:

```http
DELETE /service/rest/v1/components/{id}
```

Ví dụ dùng ID đã lấy từ API tìm kiếm hoặc component detail:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  -X DELETE \
  "https://nexus.example.com/service/rest/v1/components/COMPONENT_ID"
```

Theo Components API, endpoint này xóa một component cùng các assets liên quan; phản hồi thành công thường là HTTP 204 No Content. [Sonatype — Components API](https://help.sonatype.com/en/components-api.html)

Không đoán hoặc tự tạo component ID. Lấy ID từ Search API, component detail hoặc API Reference của đúng instance; đối chiếu repository, format, name và version trước khi DELETE.

## 4. Khi nào xóa một asset?

Xóa asset phù hợp khi chỉ một file cụ thể cần loại bỏ mà vẫn muốn giữ các asset khác của component.

Ví dụ:
- Một file phụ bị upload nhầm.
- Một classifier artifact bị sai, trong khi các file khác còn cần giữ.
- Một Raw file đơn lẻ không còn hợp lệ.
- Một asset metadata hoặc archive cần được thu hồi theo quy trình riêng.

Tuy nhiên, asset có thể là file cần thiết để package manager sử dụng component. Xóa nhầm POM, metadata, manifest hoặc tarball có thể khiến component không còn resolve/install được dù component record vẫn còn.

### 4.1. API xóa asset

Nexus REST API có endpoint:

```http
DELETE /service/rest/v1/assets/{id}
```

Ví dụ:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  -X DELETE \
  "https://nexus.example.com/service/rest/v1/assets/ASSET_ID"
```

Theo Assets API, endpoint xóa một asset cụ thể và trả HTTP 204 khi thành công. Với deployment hỗ trợ Trash, asset hosted đủ điều kiện có thể được giữ trong Trash trong thời hạn cấu hình để restore. [Sonatype — Assets API](https://help.sonatype.com/en/assets-api.html)

Asset ID phải lấy từ danh sách/detail asset; không dùng component ID thay thế. Trước khi xóa, kiểm tra path, filename, repository, format, size và checksum để chắc chắn đúng file.

### 4.2. Rủi ro xóa asset riêng lẻ

| Asset bị xóa | Rủi ro có thể gặp |
|---|---|
| Maven POM | Client không đọc được metadata/coordinates như mong đợi |
| Maven main JAR | Dependency không có binary chính |
| Sources/Javadoc JAR | Compile có thể vẫn chạy nhưng IDE/source docs thiếu |
| npm tarball | Package version có metadata nhưng không cài được |
| Docker manifest | Tag/digest có thể không resolve được |
| Docker layer dùng chung | Image phụ thuộc layer có thể bị ảnh hưởng nếu asset bị xóa sai |
| Helm chart archive | Không tải hoặc cài chart version đó |
| Raw file | URL trực tiếp trả not found |

Các hậu quả cụ thể phụ thuộc format, recipe và quan hệ reference. Đừng áp dụng cùng một quy tắc xóa asset cho mọi định dạng.

## 5. So sánh xóa component và xóa asset

| Tiêu chí | Delete component | Delete asset |
|---|---|---|
| Đơn vị | Package/version logic | File/object đơn lẻ |
| API | DELETE /components/{id} | DELETE /assets/{id} |
| Phạm vi | Component và associated assets | Một asset được chỉ định |
| Khi phù hợp | Thu hồi toàn bộ version | Loại một file cụ thể |
| Rủi ro | Mất tất cả file liên quan | Component có thể bị thiếu file bắt buộc |
| Kiểm tra trước | Coordinates, version, asset list | Path, filename, checksum |
| Reclaim storage | Không nhất thiết ngay lập tức | Không nhất thiết ngay lập tức |
| Trash/restore | Phụ thuộc entitlement/version/repository | Phụ thuộc entitlement/version/repository |

Quy tắc lựa chọn:
- Muốn loại bỏ một package version hoàn chỉnh: xem xét delete component.
- Muốn loại bỏ một file đơn lẻ và hiểu rõ component còn hoạt động: xem xét delete asset.
- Không chắc quan hệ file/package hoặc image layer: dừng lại, inspect component/asset và kiểm thử ở lab.
- Nếu mục tiêu chỉ là giảm dung lượng: dùng cleanup policy và quy trình blob-store maintenance, không xóa thủ công từng file tùy tiện.

## 6. Xác định đúng đối tượng trước khi xóa

### 6.1. Tra cứu component

Dùng Search API hoặc giao diện Browse:
1. Chọn repository chính xác.
2. Lọc format.
3. Tìm component bằng coordinates/name/version.
4. Mở component detail.
5. Ghi component ID.
6. Xem toàn bộ asset path/ID thuộc component.
7. Đối chiếu với release manifest hoặc incident ticket.

Ví dụ tìm theo repository:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  "https://nexus.example.com/service/rest/v1/search?repository=maven-releases"
```

Query cụ thể cần theo API Reference của version đang chạy. Kết quả search có thể phân trang; phải lấy đủ trang trước khi kết luận component hoặc asset không tồn tại.

### 6.2. Tra cứu asset

Asset detail thường cho biết repository, format, path, content type, file size, blob created/updated, checksum, download URL và component liên quan nếu format cung cấp association.

Các thuộc tính này giúp tránh xóa nhầm asset có tên gần giống hoặc cùng filename ở repository khác. [Sonatype — Viewing Asset Information](https://help.sonatype.com/en/viewing-asset-information.html)

### 6.3. Component ID và Asset ID không thay thế nhau

Hai loại ID có endpoint và phạm vi khác nhau. Một component có thể chứa nhiều asset ID. Nếu lấy asset ID rồi gọi endpoint component, request sẽ không đại diện đúng đối tượng; ngược lại component ID không dùng để xóa asset riêng.

Lưu mapping trước thao tác:

```text
Repository: maven-releases
Format: maven2
Component: org.example:billing-client:2.4.1
Component ID: <component-id>

Asset path                         Asset ID
------------------------------------------------
...billing-client-2.4.1.pom       <asset-id-1>
...billing-client-2.4.1.jar       <asset-id-2>
...sources.jar                    <asset-id-3>
...javadoc.jar                    <asset-id-4>
```

Đây là bảng minh họa; ID thật phải lấy từ Nexus.

## 7. Quyền xóa và repository scope

Không phải mọi user có quyền browse/read đều có quyền delete. Quyền hiệu lực phụ thuộc repository, format, action và loại endpoint.

Repository view privilege thường có dạng:

```text
nx-repository-view-<format>-<repository>-delete
```

Ví dụ minh họa:
- nx-repository-view-maven2-maven-releases-delete
- nx-repository-view-npm-npm-hosted-delete
- nx-repository-view-raw-raw-archive-delete

ID phải xác minh từ Security → Privileges hoặc API Reference của instance. Không gán delete toàn bộ repositories cho account CI nếu chỉ cần cleanup một hosted repository.

Tách nhiệm vụ:
- Consumer: read/browse.
- Publisher: add/read theo nhu cầu.
- Cleanup operator: delete trong repository được chỉ định, nếu cần.
- Administrator: cấu hình cleanup policy/task và quyền quản trị liên quan.

Một thao tác UI có thể yêu cầu quyền khác với REST endpoint; kiểm tra permission thực tế và negative test trong lab. Không cấp nx-admin chỉ để giải quyết lỗi 403 khi xóa asset.

## 8. Trash và khả năng khôi phục

### 8.1. Trash là gì?

Theo tài liệu Sonatype hiện hành, **Trash là tính năng mới trong Nexus Repository 3.99.0**, thuộc các licensed entitlements được hỗ trợ như Pro, Pro+, Enterprise Sonatype Cloud/Self-Hosted. Cần xác minh edition và version của instance.

Trash lưu hosted repository, component và asset đã xóa trong một thời hạn để administrator có thể tìm và restore:
- Delete component: component và associated assets vào Trash như một đơn vị.
- Delete asset: chỉ asset được chọn vào Trash.
- Delete hosted repository: repository được chuyển vào Trash.
- Entity không còn hiển thị trong active view bình thường trong thời gian nằm trong Trash.

Thời hạn mặc định 30 ngày; self-hosted có thể cấu hình từ 1 đến 30 ngày bằng property nexus.trash.retentionDays trong nexus.properties và cần restart. [Sonatype — Recover Deleted Entities From Trash](https://help.sonatype.com/en/trash.html)

### 8.2. Giới hạn quan trọng

- Trash áp dụng cho hosted repository và nội dung của chúng.
- Proxy và group repository không phải đối tượng có thể restore từ Trash theo mô hình này.
- Cleanup policies và các system-driven cleanup operations không đưa nội dung đã xóa vào Trash.
- Hết thời hạn, Purge task xử lý database records và soft-delete blob records.
- Blob storage có thể chưa giảm ngay; compact blob store mới giải phóng dữ liệu blob đã soft-delete.
- Upload nội dung mới vào path đang nằm trong Trash có thể khiến bản cũ không còn restore được; restore bản cũ trước khi upload thay thế nếu cần giữ dữ liệu.

Không giả định mọi DELETE trong mọi version/edition đều có Trash. Với Nexus cũ hoặc deployment không có entitlement, thao tác xóa có thể không có đường phục hồi UI tương ứng. [Sonatype — Trash](https://help.sonatype.com/en/trash.html)

### 8.3. Khác biệt giữa delete, Trash, purge và compaction

```mermaid
flowchart TD
  A["Delete component/asset trên hosted"] --> B["Trash nếu feature áp dụng"]
  B --> C{"Còn trong retention period?"}
  C -->|Có| D["Administrator có thể restore"]
  C -->|Hết hạn| E["Purge task"]
  E --> F["DB records removed; blobs soft-deleted"]
  F --> G["Blob store compaction"]
  G --> H["Physical storage reclaimed theo backend"]
```

Với cleanup policy hoặc system cleanup, dữ liệu có thể bị soft-delete theo quy trình riêng và không xuất hiện trong Trash. Cần phân biệt rõ retention của Trash với retention policy của artifact.

## 9. Cleanup policy không giống thao tác delete thủ công

Cleanup policy tự động chọn component thỏa các điều kiện như tuổi, trạng thái release, loại version, lần download hoặc tiêu chí format. Administrator tạo policy, gắn policy vào repository và cấu hình cleanup task.

Workflow tổng quát:
1. Tạo cleanup policy phù hợp format/retention.
2. Gắn policy vào hosted hoặc proxy repository phù hợp.
3. Preview kết quả để xem component dự kiến bị chọn.
4. Schedule/chạy task cleanup.
5. Cleanup task đánh dấu component để soft-delete.
6. Cleanup unused asset blobs xử lý asset mồ côi không còn cần.
7. Compact blob store trong thời điểm phù hợp để reclaim storage.

Sonatype lưu ý preview là snapshot tại một thời điểm, không phải audit bảo đảm kết quả thực thi; nội dung có thể đổi trước khi task chạy. Criteria của một policy được kết hợp để chọn component thỏa mọi điều kiện. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html)

### 9.1. Vì sao cleanup thường chọn component?

Retention thường được quyết định theo package version: giữ N bản mới nhất, xóa snapshot quá cũ hoặc loại component không được tải trong khoảng thời gian nhất định. Chọn component giữ tính nhất quán hơn so với xóa một file tùy ý.

Nếu policy xóa component, Nexus xử lý associated assets theo semantics format và sau đó cleanup asset/blob không còn được tham chiếu. Một số format cần task bổ sung để xử lý asset mồ côi; Docker có task/criteria riêng cho image/tag, manifest và layer.

### 9.2. Preview trước khi áp dụng production

Trước khi chạy:
- Chọn đúng repository và format.
- Kiểm tra release/snapshot criteria.
- Kiểm tra số version cần giữ.
- Xem danh sách component/path dự kiến bị xóa.
- Đối chiếu release list, deployment inventory và rollback window.
- Chạy thử trong repository lab hoặc giai đoạn ít rủi ro.
- Ghi policy owner, thời điểm và kết quả preview.

Không coi preview như danh sách bất biến: component mới publish/download hoặc metadata thay đổi trước khi chạy có thể làm kết quả thực tế khác.

### 9.3. Quyền quản trị cleanup

Theo tài liệu Sonatype:
- Tạo/sửa cleanup policy cần quyền admin phù hợp.
- Gắn policy vào repository cần repository admin edit privilege tương ứng.
- Thay đổi cleanup tasks cần privilege task phù hợp, ví dụ nx-tasks-update hoặc nx-tasks-all.

Tách quyền tạo policy, chỉnh repository và vận hành task; không cấp quyền rộng cho service account chỉ dùng resolve dependency.

## 10. Khác biệt theo format

| Format | Component | Asset | Lưu ý khi xóa |
|---|---|---|---|
| Maven | GAV hoặc package coordinates | POM, JAR, classifiers, metadata/checksum | Xóa component có thể loại toàn bộ classifiers; xóa POM/JAR riêng có thể làm dependency hỏng |
| npm | Package name/version | Tarball và metadata liên quan | Xóa tarball có thể làm version không cài được |
| Docker/OCI | Image/repository/tag/digest theo model Nexus | Manifest, config, layer blobs | Layers có thể dùng chung; xóa image không nhất thiết reclaim layers |
| Helm | Chart name/version | Chart archive hoặc OCI artifacts | Xóa archive/manifest có thể làm chart version không pull được |
| Raw | Thường mỗi file là asset riêng | File tại path cụ thể | Cần manifest/path convention để nhóm nhiều file của một release |
| NuGet/PyPI | Package/version | Nupkg, wheel/sdist và metadata tùy format | Xóa asset riêng có thể làm package manager resolve nhưng download thất bại |

Không suy luận từ filename. Dùng Browse/component detail/API theo format để xác định association thật trên instance.

### 10.1. Docker đặc biệt cần thận trọng

Một image có thể dùng chung layer với image khác. Xóa component/image không đảm bảo xóa layer được image khác tham chiếu. Cleanup Docker có thể cần xử lý tag/component cũ, manifest không còn tham chiếu, layer orphan và digest-only reference.

Tài liệu cleanup của Sonatype cảnh báo manifest request theo digest không có tag reference; task dọn manifest/image không còn tag có thể ảnh hưởng consumer dùng digest trực tiếp. Vì vậy chỉ chạy task Docker cleanup khi hiểu chiến lược pin digest và retention của deployment. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html)

## 11. Quy trình xóa an toàn

### 11.1. Trước khi xóa

1. Xác nhận repository, format và environment.
2. Xác định component ID hoặc asset ID từ instance.
3. Mở detail, kiểm tra coordinates/path/version và associated assets.
4. Đối chiếu release manifest, deployment inventory và rollback requirement.
5. Kiểm tra repository có phải hosted hay proxy; Trash có áp dụng không.
6. Xác định endpoint/privilege và người phê duyệt.
7. Xuất evidence: ID, path, size, checksum, publisher, thời điểm và ticket.
8. Với Docker/shared assets, đánh giá reference và image phụ thuộc.
9. Thử thao tác trong lab nếu ảnh hưởng rộng hoặc association chưa rõ.

### 11.2. Khi xóa

- Dùng component DELETE nếu muốn loại package/version hoàn chỉnh.
- Dùng asset DELETE nếu chỉ muốn loại một file cụ thể và đã đánh giá ảnh hưởng.
- Dùng cleanup policy cho retention tự động theo tiêu chí.
- Dùng Trash/restore khi feature áp dụng và cần phục hồi thao tác nhầm.
- Không dùng database SQL trực tiếp để xóa component/blob.
- Không chạy compact blob store chỉ để thử giảm dung lượng trước khi đánh giá retention và khả năng phục hồi.

### 11.3. Sau khi xóa

1. Xác minh component/asset không còn trong active search/browse.
2. Kiểm tra endpoint download trả kết quả mong đợi.
3. Nếu có Trash, xác nhận entity và thời hạn restore.
4. Kiểm tra consumer, build và deployment không phụ thuộc file vừa xóa.
5. Theo dõi cleanup, orphan blob và blob store compaction theo lịch.
6. Cập nhật release manifest/inventory và ticket.
7. Lưu người thực hiện, approval, endpoint, thời gian và kết quả.

HTTP 204 chỉ cho biết DELETE request hoàn tất thành công theo API; không chứng minh toàn bộ dung lượng vật lý đã được reclaim.

## 12. Ví dụ quyết định thực tế

### Tình huống A — Maven version lỗi

Component org.example:billing-client:2.4.1 có POM, JAR, sources và javadoc. Release bị lỗi và phải thu hồi hoàn toàn.

Hành động:
- Xác minh component coordinates/repository/ID.
- Xem toàn bộ assets.
- Kiểm tra deployment nào đã dùng version đó.
- Nếu policy yêu cầu xóa khỏi hosted, delete component.
- Nếu Trash hỗ trợ, giữ trong recovery window theo policy.
- Phát hành version mới và cập nhật consumer.
- Không xóa riêng JAR rồi để lại POM như thể release còn hợp lệ.

### Tình huống B — Maven sources JAR sai

Main JAR và POM đúng; chỉ sources classifier bị đóng gói sai.

Hành động:
- Xác nhận source asset ID chính xác.
- Kiểm tra version immutable/redeploy policy.
- Đánh giá client/IDE có phụ thuộc sources asset không.
- Xóa asset riêng nếu format/version policy cho phép; phát hành classifier/version thay thế theo release policy.
- Không xóa cả component nếu main binary vẫn được dùng và policy cho phép giữ.

### Tình huống C — Docker image tag cũ

Image tag cũ không còn được triển khai, nhưng layer có thể được image khác dùng chung.

Hành động:
- Tìm tag/component và digest.
- Xác định runtime đang dùng tag hay digest.
- Kiểm tra các image khác có dùng chung layer.
- Xóa component/tag theo policy.
- Chạy task cleanup Docker phù hợp sau khi đánh giá digest-only consumers.
- Theo dõi compaction/dung lượng thực tế; không kỳ vọng delete tag lập tức giải phóng mọi layer.

### Tình huống D — Raw release chứa một file sai

Một release bundle gồm manifest, archive và signature; chỉ archive upload nhầm.

Hành động:
- Dùng release manifest xác định path/hash.
- Xóa asset archive đúng ID.
- Xác nhận manifest/signature còn lại có còn gây hiểu nhầm hay cần cập nhật/xóa theo cùng change.
- Upload bản thay thế tại version/path mới theo immutable release policy.
- Ghi audit evidence và checksum.

### Tình huống E — Cleanup policy đánh dấu nhầm component

- Dừng hoặc điều chỉnh cleanup schedule theo change process.
- Nếu Trash hỗ trợ và đây là deletion thủ công đủ điều kiện, kiểm tra Trash; cleanup policy không đưa item vào Trash.
- Kiểm tra backup/replica và release evidence.
- Restore từ Trash nếu có; nếu không, republish từ nguồn chuẩn.
- Sửa criteria, preview và kiểm thử policy trước khi schedule lại.

## 13. Xử lý sự cố

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Component DELETE trả 403 | Thiếu delete privilege hoặc repository scope sai | Kiểm tra role, repository, format và endpoint |
| Asset DELETE trả 404 | Asset ID sai, đã xóa hoặc endpoint/repository khác | Tra lại Search/Asset detail |
| Xóa component nhưng một số blob còn tồn tại | Asset dùng chung hoặc chưa compaction | Kiểm tra reference, cleanup task và blob store |
| Xóa asset làm package resolve lỗi | Đã xóa POM/manifest/tarball cần thiết | Restore nếu có Trash; republish đúng release |
| Không thấy item trong Trash | Version/entitlement không hỗ trợ, repository không phải hosted hoặc cleanup-driven delete | Kiểm tra version, edition và delete path |
| Restore bị từ chối | Hết retention, path đã upload mới hoặc permission thiếu | Kiểm tra Trash state, write policy và admin privilege |
| Disk usage không giảm sau cleanup | Soft delete chưa compact hoặc blob còn reference | Chạy task compaction theo runbook và kiểm tra storage backend |
| Cleanup preview khác số thực tế | Preview là snapshot; nội dung thay đổi trước khi task chạy | Đối chiếu timestamp, concurrency và log |
| Docker image vẫn pull theo digest | Layer/manifest còn reference hoặc task cleanup chưa chạy | Kiểm tra tag, digest, shared layers và cleanup tasks |
| Docker digest pull fail sau cleanup | Task xóa manifest không còn tag reference | Điều tra cleanup task và digest-only deployments |
| Proxy asset bị xóa nhưng fetch lại xuất hiện | Remote upstream vẫn còn artifact và proxy fetch lại | Review proxy behavior và remote source |
| Component bị xóa khỏi một instance nhưng replica còn | Cleanup không tự propagate sang replicated repository | Cấu hình cleanup riêng trên từng instance |

Không dùng database deletion hoặc thao tác filesystem/blob store thủ công để xử lý component. Dùng UI, REST API và task được hỗ trợ để Nexus giữ đồng bộ metadata và blob references.

## 14. Lab: xóa component và asset có kiểm soát

**Bối cảnh:** repository Maven hosted lab có một component với POM, JAR và sources JAR. Tạo thêm một component Raw chứa nhiều file để so sánh asset model.

### Phần A — quan sát component/asset

1. Publish một Maven test component.
2. Mở component detail và ghi component ID.
3. Ghi ID, path, size và checksum của từng asset.
4. Dùng Components API GET để xác minh associated assets.
5. Không dùng admin credential trong script nếu role lab đủ quyền.

### Phần B — xóa một asset

1. Chọn sources JAR trong lab.
2. Đọc lại path, repository và checksum.
3. Gọi DELETE asset endpoint với đúng asset ID.
4. Xác nhận response và active search.
5. Kiểm tra main JAR/POM vẫn còn.
6. Nếu instance có Trash và asset thuộc hosted đủ điều kiện, thử restore trước khi retention hết hạn.

### Phần C — xóa component

1. Tạo component test khác có nhiều assets.
2. Lấy component ID và list tất cả asset IDs.
3. Gọi DELETE component endpoint.
4. Xác nhận component và associated assets không còn trong active browse.
5. Kiểm tra Trash nếu feature hỗ trợ.
6. Restore component để so sánh; sau restore kiểm tra lại asset list.

### Phần D — cleanup policy

1. Tạo cleanup policy dành riêng repository lab.
2. Chọn criterion có thể tạo được bằng test artifact.
3. Preview kết quả và lưu danh sách.
4. Gắn policy vào repository lab.
5. Chạy cleanup task theo change/test plan.
6. Xác định component được soft-delete.
7. Chạy blob compaction chỉ khi lab đã xác nhận không cần restore.
8. So sánh metadata view và blob storage trước/sau.

### Bảng kết quả lab

```text
Nexus version / edition: _________________________________
Repository / format: _____________________________________
Trash entitlement available: _____________________________
Component coordinates/name: ______________________________
Component ID: _____________________________________________
Asset count before delete: ________________________________
Target asset path/ID: _____________________________________
Single-asset delete result: _______________________________
Remaining component assets: _______________________________
Component delete result: __________________________________
Trash/restore result: _____________________________________
Cleanup policy / criteria: ________________________________
Preview component count: __________________________________
Actual cleanup count: _____________________________________
Blob compaction result: ___________________________________
Storage before/after: _____________________________________
Shared asset/Docker impact: ________________________________
Approval / evidence / owner: ______________________________
```

## 15. Câu hỏi tự kiểm tra

1. Component khác asset ở điểm nào?
2. Vì sao một Maven component có thể chứa nhiều asset?
3. DELETE component endpoint xóa những gì?
4. DELETE asset endpoint ảnh hưởng phạm vi nào?
5. Vì sao không được dùng component ID thay cho asset ID?
6. Khi nào xóa component phù hợp hơn xóa từng asset?
7. Trường hợp nào xóa asset riêng có thể làm package manager thất bại?
8. Vì sao Docker layer có thể còn sau khi xóa image component?
9. Trash hỗ trợ những loại entity nào?
10. Trash được giới thiệu từ Nexus version nào theo tài liệu hiện hành?
11. Cleanup policy có đưa entity vào Trash không?
12. Purge khác blob store compaction thế nào?
13. Vì sao HTTP 204 không đồng nghĩa dung lượng disk đã được reclaim?
14. Vì sao cleanup preview không phải audit cố định?
15. Cần quyền gì để tạo policy, gắn policy và thay đổi task?
16. Vì sao production cleanup phải xem deployment inventory và rollback window?
17. Trường hợp nào cần restore trước khi upload lại cùng path?
18. Cần lưu evidence gì cho một deletion change?

## 16. Tài liệu tham khảo chính thức

1. [Sonatype — Components API](https://help.sonatype.com/en/components-api.html) — lấy component detail và DELETE component cùng associated assets.
2. [Sonatype — Assets API](https://help.sonatype.com/en/assets-api.html) — lấy asset detail và DELETE asset đơn lẻ.
3. [Sonatype — Viewing Component Information](https://help.sonatype.com/en/viewing-component-information.html) — quan hệ component/assets và lưu ý asset dùng chung.
4. [Sonatype — Viewing Asset Information](https://help.sonatype.com/en/viewing-asset-information.html) — path, content type, size, blob date và checksum.
5. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) — criteria, preview, cleanup tasks, soft delete và blob compaction.
6. [Sonatype — Recover Deleted Entities From Trash](https://help.sonatype.com/en/trash.html) — Trash, retention 1–30 ngày, restore và purge; feature mới từ 3.99.0.
7. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html) — endpoint REST theo version.
8. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html) — cleanup, purge và compact blob store tasks.

> **Tiêu chí hoàn thành:** người học xác định đúng component ID và asset ID; giải thích phạm vi xóa của từng endpoint; đánh giá shared assets và format-specific impact; biết Trash có điều kiện version/entitlement và không áp dụng cho cleanup policy; phân biệt soft delete, purge và compaction; thực hiện positive/negative verification và lưu đầy đủ deletion evidence.
