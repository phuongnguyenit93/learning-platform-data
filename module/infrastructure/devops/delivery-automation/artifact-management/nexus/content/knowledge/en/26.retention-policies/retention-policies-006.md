# Hiểu soft delete và việc chưa thu hồi dung lượng ngay

## 1. Bài toán: vì sao xóa artifact mà dung lượng vẫn không giảm?

Một Nexus Repository instance lưu nhiều năm Maven package, npm tarball, Docker image và file Raw. Nhóm vận hành áp dụng Cleanup Policy để loại bỏ component cũ. Sau khi task chạy thành công, component biến mất khỏi Browse và số lượng package giảm. Tuy nhiên, dung lượng blob store trên đĩa hoặc object storage gần như không đổi.

Nhóm cần trả lời: component đã bị xóa khỏi repository chưa; file binary có bị xóa khỏi blob store ngay không; soft delete khác hard delete ở điểm nào; task nào thực sự thu hồi dung lượng; Trash có giống Cleanup Policy không; thời gian giữ soft-deleted blobs có cấu hình được không; file-based, S3, Azure và Nexus Cloud có cùng hành vi không; và với Docker, vì sao xóa tag chưa đồng nghĩa các layer được giải phóng?

Điểm cốt lõi: **Nexus tách việc xóa component khỏi metadata khỏi việc xóa blob vật lý**. Cleanup Policy và một số thao tác xóa đánh dấu metadata/blob là soft deleted. Thành phần có thể không còn xuất hiện trong repository view, nhưng binary vẫn chiếm chỗ cho đến khi compact/garbage collection hoặc lifecycle storage tương ứng xử lý.

Bài thuộc chương **Chính sách lưu giữ** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Đề bài trực tiếp là **hiểu soft delete và việc chưa thu hồi dung lượng ngay**.

Sau bài này, bạn có thể:
1. Phân biệt component metadata, asset, blob và blob store.
2. Giải thích soft delete và hard delete.
3. Hiểu vì sao cleanup policy không lập tức làm giảm dung lượng.
4. Phân biệt Cleanup Policy với Trash và Purge.
5. Lập lịch Admin - Compact blob store theo từng blob store.
6. Cấu hình thời gian giữ soft-deleted blob bằng Blobs Older Than khi phiên bản hỗ trợ.
7. Nhận diện khác biệt với file-based, S3, Azure và Cloud.
8. Thiết kế Docker cleanup theo tags, manifests và layers.
9. Theo dõi dung lượng và kiểm chứng sau cleanup.
10. Tránh mất dữ liệu hoặc outage khi chạy purge/compact đồng thời với task khác.

> Bài dựa trên tài liệu Sonatype hiện hành được kiểm tra ngày 30/11/2026. Tên task, lịch mặc định, UI và khả năng cấu hình thay đổi theo Nexus version, edition và loại blob store. Với production, xác nhận tài liệu của đúng phiên bản/deployment trước khi chạy cleanup hoặc compaction. Không thao tác trực tiếp lên file blob do Nexus quản lý.

## 2. Mô hình lưu trữ: repository, component, asset và blob

### 2.1. Repository là lớp logic

Repository là endpoint theo format để client publish hoặc download. Repository có thể là hosted, proxy hoặc group. Repository không nhất thiết có vùng vật lý riêng; nhiều repository có thể cùng sử dụng một blob store.

### 2.2. Component và asset là metadata nội dung

Component mô tả một package/version theo format, ví dụ Maven groupId/artifactId/version hoặc npm name/version. Component có thể có nhiều asset:

~~~text
com.acme:payment-core:4.2.0
  payment-core-4.2.0.pom
  payment-core-4.2.0.jar
  payment-core-4.2.0-sources.jar
  payment-core-4.2.0.jar.sha256
~~~

Asset là file được phục vụ qua repository path. Metadata của component/asset giúp Nexus tìm kiếm, browse, authorization và liên kết với nội dung lưu trữ.

### 2.3. Blob là nội dung vật lý trong blob store

Blob store là cơ chế lưu binary object của component/asset cùng metadata và dữ liệu liên quan. Nexus có thể lưu blob trên filesystem, network storage hoặc cloud object storage.

Một asset được liên kết với blob record. Khi content bị xóa khỏi logical repository, Nexus cập nhật metadata và đánh dấu blob tương ứng. Vì vậy, trạng thái metadata và dung lượng vật lý có thể khác nhau trong một khoảng thời gian.

### 2.4. Mối quan hệ khái quát

~~~mermaid
flowchart TD
  R["Repository"] --> C["Component metadata"]
  C --> A["Asset metadata"]
  A --> B["Blob record"]
  B --> S["Blob store: filesystem / object storage"]
  X["Cleanup Policy"] --> M["Mark component for deletion"]
  M --> A
  M --> B
  B -->|"Compact / storage GC"| D["Blob bytes permanently removed"]
~~~

Nexus quản lý nội dung và metadata. File bên trong blob store có thể được rename/obfuscate và layout nội bộ. **Không tự xóa, đổi tên hoặc di chuyển file blob bằng filesystem/script bên ngoài Nexus**, vì có thể làm database và blob store lệch nhau.

Nguồn: [Sonatype Storage Guide](https://help.sonatype.com/en/storage-guide.html), [Blob Stores](https://help.sonatype.com/en/blob-stores.html).

## 3. Soft delete là gì?

### 3.1. Định nghĩa

Soft delete là thao tác đánh dấu một nội dung đã được chọn để xóa. Trong cleanup của Nexus, metadata được cập nhật bằng marker cho biết component/blob đã soft-deleted. Nội dung không còn xuất hiện như component active trong UI/repository view thông thường, nhưng blob vẫn nằm trong blob store và tiếp tục chiếm dung lượng.

Mục đích:
- Giảm chi phí xử lý ngay trong cleanup task.
- Cho phép Nexus trì hoãn xóa vật lý.
- Tạo cơ hội khôi phục trong các luồng có hỗ trợ restore.
- Tách metadata cleanup khỏi compaction nặng trên storage.
- Tránh cleanup định kỳ tạo I/O lớn vào giờ cao điểm.

### 3.2. Những gì thay đổi sau soft delete?

| Thành phần | Trạng thái sau soft delete |
| --- | --- |
| Component trong Browse | Không còn hiển thị như component active |
| Asset metadata | Được đánh dấu/xử lý theo cleanup flow |
| Blob record | Được đánh dấu để xóa sau |
| Blob bytes | Vẫn có thể tồn tại trong blob store |
| Disk/object storage usage | Chưa chắc giảm |
| Khả năng phục hồi | Phụ thuộc luồng xóa và thời điểm compaction/purge |
| Repository consumer | Không nên còn resolve component đã cleanup qua logical view |

Một lệnh cleanup thành công vì vậy không có nghĩa filesystem đã trả lại dung lượng.

### 3.3. Hard delete là gì?

Hard delete là giai đoạn loại bỏ blob đã soft-deleted khỏi blob store để giải phóng storage. Với blob store file-based, Admin - Compact blob store task xử lý các blob đã được đánh dấu xóa.

~~~text
Active
  |
  | Cleanup Policy / delete operation
  v
Soft deleted
  |
  | Compact blob store
  v
Hard deleted
  |
  v
Storage bytes can be reclaimed
~~~

Hard delete thường không thể phục hồi bằng Restore trong Nexus. Vì vậy, compaction là bước bảo trì có tác động và cần lịch, retention window, backup/recovery plan phù hợp.

### 3.4. Vì sao không hard delete ngay?

Nexus có thể phải xử lý rất nhiều asset và blob. Nếu mọi cleanup lập tức xóa vật lý:
- Job cleanup tạo tải I/O cao và kéo dài.
- Một thao tác nhầm có thể không có khoảng phục hồi.
- Storage backend có thể yêu cầu garbage collection riêng.
- Cloud/object storage có thể bất đồng bộ việc xóa vật lý.
- Các task khác có thể đang đọc hoặc di chuyển dữ liệu.

Soft delete tạo giai đoạn trung gian giúp kiểm soát timing và tách các công việc.

## 4. Cleanup Policy và task cleanup

### 4.1. Cleanup Policy chọn nội dung nào?

Cleanup Policy xác định component/asset đủ điều kiện dọn, ví dụ:
- Component không được tải trong một khoảng thời gian.
- Component được tạo trước một thời điểm.
- Snapshot hoặc version cũ.
- Asset trùng hoặc không còn cần theo điều kiện format.
- Package theo tên/path pattern được policy hỗ trợ.

Điều kiện cụ thể phụ thuộc format và version. Preview policy trước khi gắn vào repository để xác nhận phạm vi match.

### 4.2. Repository gắn policy

Một cleanup policy được gắn với repository phù hợp. Nexus tạo task hệ thống để áp dụng các policy liên quan. Theo tài liệu hiện hành, task Admin - Cleanup repositories using their associated policies được tự động tạo lại khi service khởi động nếu bị xóa; lịch mặc định được mô tả trên trang Cleanup Policies/Tasks và có thể reschedule theo nhu cầu/version.

Luồng cơ bản:
1. Tạo Cleanup Policy.
2. Preview kết quả.
3. Gắn policy vào repository.
4. Đợi task định kỳ hoặc chạy task theo change.
5. Kiểm tra component bị soft-delete.
6. Lên lịch compact blob store riêng.

Nguồn: [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html), [Tasks](https://help.sonatype.com/en/tasks.html).

### 4.3. Cleanup unused asset blobs

Nexus cũng có task Admin - Cleanup unused asset blobs. Task này xử lý asset blob không còn được tham chiếu hoặc không còn cần sau khi component bị loại bỏ. Tài liệu nêu task được tạo theo format/repository phù hợp và chạy định kỳ; delay có thể được cấu hình để tránh soft-delete file vẫn đang upload.

Đây vẫn là soft delete. Task không đồng nghĩa blob bytes đã bị hard delete khỏi storage.

### 4.4. Cleanup policy không dùng Trash

Điểm cần phân biệt:
- Cleanup Policies và system-driven cleanup đánh dấu content để cleanup; chúng không đưa các entity bị dọn vào Trash.
- Trash là luồng cho entity bị xóa thủ công/hành động được hỗ trợ, để administrator có thể restore trong thời gian retention.
- Sau Purge hoặc khi retention của Trash hết hạn, database record được xóa và blob được đánh dấu xóa; compaction tiếp tục xử lý blob.

Không tìm component do cleanup policy xử lý trong Trash rồi kết luận task đã bỏ qua nội dung.

## 5. Admin - Compact blob store

### 5.1. Task làm gì?

Admin - Compact blob store tìm blob đã soft-deleted và loại bỏ chúng khỏi blob store theo cơ chế được hỗ trợ cho backend. Với file-based blob store, đây là bước cần thiết để Nexus thu hồi dung lượng đã đánh dấu xóa.

Cleanup Policy xác định và đánh dấu dữ liệu. Compact task xử lý giai đoạn hard delete.

### 5.2. Chạy cho từng blob store

Các repository có thể chia sẻ một blob store; nhiều blob store có thể tồn tại trong cùng instance. Cần xác định đúng blob store được dùng bởi repository có cleanup.

Quy trình:
1. Mở Settings → Blob Stores để kiểm tra blob store và health.
2. Xác định repository nào đang dùng blob store đó.
3. Mở Settings → Tasks.
4. Tạo hoặc kiểm tra task Admin - Compact blob store cho blob store cần xử lý.
5. Chọn thời gian giữ soft-deleted blob nếu version hỗ trợ.
6. Lên lịch ngoài peak hours.
7. Theo dõi task state và task log.
8. Kiểm tra used size sau khi task hoàn tất.

Không giả định tạo một task cho blob store A sẽ compact blob store B. Tài liệu hướng dẫn tạo/schedule task cho từng blob store cần cleanup.

### 5.3. Tham số Blobs Older Than

Từ Nexus Repository **3.80.0**, task Admin - Compact blob store có thuộc tính Blobs Older Than để giữ blob đã soft-delete trong một số ngày trước khi hard-delete. Default được tài liệu mô tả là 0 ngày.

Ví dụ:
- 0 ngày: không yêu cầu thêm thời gian giữ qua thuộc tính này; blob đủ điều kiện có thể bị hard-delete trong lần compaction.
- 3 ngày: giữ soft-deleted blob ít nhất 3 ngày trước khi compact.
- 14 ngày: tạo cửa sổ phục hồi/đối soát dài hơn trước hard delete.

Đây là số ngày tối thiểu theo cấu hình task, không phải bảo đảm bytes sẽ bị xóa đúng vào ngày thứ N. Task schedule, backend và thời gian garbage collection của storage provider vẫn ảnh hưởng thời điểm dung lượng thực sự giảm.

### 5.4. Chọn thời gian giữ thế nào?

Cần cân bằng:
- Khả năng khôi phục sau cleanup nhầm.
- Dung lượng và growth rate.
- Mục tiêu RPO/RTO và retention nội bộ.
- Chi phí object storage.
- Lịch backup và mức độ xác minh backup.
- Tần suất cleanup và compaction.
- Mức độ quan trọng của release artifacts.

Không chọn 0 ngày chỉ để disk usage giảm nhanh. Với artifact production, cần retention/backup đủ để đáp ứng rollback và audit.

### 5.5. Task log và kết quả

Theo dõi task start/end, blob được xử lý, lỗi backend, blob store state, số lượng/dung lượng reclaim nếu log/version có, retry/backoff và xung đột với task khác.

Không đánh giá chỉ bằng trạng thái task success. So used size, blob count và log. Một blob có thể được đánh dấu ở metadata nhưng object storage giữ bản vật lý lâu hơn.

## 6. Trash và Purge: luồng khác Cleanup Policy

### 6.1. Trash là gì?

Trash quản lý entity bị xóa theo luồng hỗ trợ của Nexus. Các entity có thể gồm hosted repository, component cùng asset, hoặc asset riêng lẻ.

Khi entity đủ điều kiện bị xóa:
1. Nexus chuyển entity vào Trash.
2. Entity không còn xuất hiện trong active view.
3. Entity vẫn có thể khôi phục trong thời gian retention.
4. Administrator có thể restore trong thời gian đó.
5. Khi retention hết hạn, Purge task xóa database records và đánh dấu blob record để xóa.
6. Blob bytes được compaction xử lý sau đó.

### 6.2. Purge không đồng nghĩa reclaim storage tức thời

Sau Purge, database record có thể đã bị xóa khỏi Trash, nhưng blob vẫn còn trong blob store ở trạng thái soft-deleted. Compact blob store mới là bước tiếp theo để xóa blob vật lý theo backend.

Hai mốc riêng:
- Purge: loại bỏ entity record và đánh dấu blob.
- Compact: hard-delete blob và giải phóng storage theo cơ chế backend.

### 6.3. Restore và Purge

| Hành động | Mục đích | Khả năng phục hồi |
| --- | --- | --- |
| Delete entity vào Trash | Tạm loại entity khỏi active repository | Có trong retention window |
| Restore | Đưa entity từ Trash trở lại | Có thể nếu entity chưa bị Purge/compaction |
| Purge | Xóa vĩnh viễn entity record khỏi Trash | Không thể Restore qua Trash |
| Compact blob store | Hard-delete soft-deleted blobs | Không thể phục hồi bằng Restore thông thường |

Không purge khi chưa xác nhận owner, retention và yêu cầu audit. Với bulk purge, kiểm tra giới hạn số entity và xác nhận scope.

Nguồn: [Recover Deleted Entities From Trash](https://help.sonatype.com/en/trash.html).

### 6.4. Repository trùng tên

Một repository còn nằm trong Trash có thể ngăn tạo repository mới cùng tên cho đến khi được restore hoặc purge theo quy tắc. Khi cần tái tạo repository, kiểm tra Trash trước khi kết luận tên đã tự do.

### 6.5. Cleanup system không thêm nội dung vào Trash

Cleanup Policies và system-driven cleanup không dùng Trash như vùng tạm. Nếu cần quy trình restore cho một nội dung, kiểm tra chính xác thao tác xóa đó có đi qua Trash hay chỉ soft-delete theo cleanup.

## 7. Khác biệt theo blob store backend

### 7.1. File-based blob store

Với file-based blob store:
- Cleanup Policy đánh dấu component/blob.
- Compact task loại bỏ blob đã soft-deleted.
- Filesystem có thể báo dung lượng giảm sau khi file bị unlink, nhưng snapshot, filesystem reserve hoặc quota có thể khiến số hiển thị khác ngay.
- Chạy compaction ngoài peak và theo dõi disk I/O.

Không chạy rm trực tiếp trên thư mục blob store. Nexus quản lý index, metadata và đường dẫn nội bộ.

### 7.2. AWS S3 blob store

Nexus Repository 3.80.0 thay đổi quy trình hard delete cho S3:
- Trước 3.80.0, Admin - Compact blob store không xóa component khỏi AWS S3 blob store theo cơ chế mới.
- Từ 3.80.0, S3 blob store dùng Blobs Older Than trong Compact task để quản lý file trong bucket.
- Trường Expiration Days cũ trong cấu hình S3 blob store không còn dùng cho lifecycle policy của Nexus theo hướng dẫn 3.80.0+.
- Với cấu hình cũ, upgrade có thể tự tạo task compact cho S3 blob store hiện hữu.

Không copy runbook S3 trước 3.80.0 sang bản mới. Kiểm tra release notes, task settings và bucket lifecycle policy. Tránh để hai cơ chế lifecycle không tương thích cùng xóa dữ liệu.

Nguồn: [Nexus Repository 3.80.0 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-80-0-release-notes.html).

### 7.3. Azure Blob Store

Compact task có thể yêu cầu Azure blob store đánh dấu blob để xóa. Việc hard delete ở tầng Azure sau đó phụ thuộc cấu hình soft delete/versioning và garbage collection/lifecycle của Azure.

Nexus task completed không nhất thiết có nghĩa mọi bản vật lý đã biến mất khỏi tài khoản Azure ngay. Kiểm tra cấu hình Azure storage retention và chi phí thực tế.

### 7.4. Nexus Repository Cloud

Sonatype Nexus Repository Cloud quản lý compact task và lịch chạy tự động. Tài liệu hiện hành nêu task chạy hàng ngày, xóa blob đã soft-deleted ít nhất 3 ngày; sau khi blob bị xóa ở bước Nexus, storage underlying có thể còn giữ đến 45 ngày trước khi loại bỏ vĩnh viễn.

Đây là hành vi Cloud được quản lý; không áp dụng con số đó cho self-hosted file-based hoặc S3 deployments. Cloud customer nên kiểm tra usage dashboard/billing và support documentation tương ứng.

## 8. Docker cleanup có các bước riêng

### 8.1. Docker image không đơn giản là một file

Một image thường gồm tag, manifest hoặc manifest list, layers và metadata/asset liên quan.

Nhiều tag có thể tham chiếu cùng manifest/layers. Một layer có thể được chia sẻ giữa nhiều image. Vì vậy, xóa một tag không đồng nghĩa xóa tất cả layer của image; layer chỉ có thể bị loại bỏ khi không còn reference hợp lệ.

### 8.2. Các task Docker

Tài liệu Cleanup Policies mô tả các nhóm task:
1. Docker - Delete incomplete uploads: soft-delete upload tạm chưa hoàn tất.
2. Admin - Cleanup repositories using their associated policies: soft-delete component Docker cũ/đã publish hoặc download, ví dụ tag; không xóa layer/manifest ngay.
3. Docker - Delete unused manifests and images: soft-delete manifest/layer mồ côi không còn được tag tham chiếu, có thể bị mồ côi sau cleanup policy.

Sau các bước này, task compaction/backend garbage collection tiếp tục xử lý blob.

### 8.3. Pull theo digest cần đặc biệt thận trọng

Docker manifest request theo digest không mang reference tới tag. Vì vậy, task xóa manifest/image không được tham chiếu có thể dọn content dù consumer đang dùng direct digest reference.

Ví dụ client pull:

~~~bash
docker pull registry.example.internal/team/app@sha256:REPLACE_WITH_DIGEST
~~~

Nếu production pin image theo digest thay vì tag, đưa dependency đó vào retention design. Không giả định task nhìn thấy tag reference sẽ giữ mọi manifest được pull bằng digest.

### 8.4. Thứ tự cleanup Docker

Một luồng tham khảo:
1. Xác định tag/version đủ điều kiện cleanup.
2. Cleanup Policy soft-delete tag/component cũ.
3. Docker task tìm manifest/layers không còn được tham chiếu.
4. Compact blob store xử lý soft-deleted blobs theo backend.
5. Kiểm tra digest, image pull và used size.

Thứ tự task, dependency và hỗ trợ format có thể khác theo version. Chạy trong lab và đọc task documentation trước khi lập lịch production.

Nguồn: [Cleanup Policies - Docker Cleanup Strategies](https://help.sonatype.com/en/cleanup-policies.html), [Tasks](https://help.sonatype.com/en/tasks.html).

## 9. Vì sao dung lượng vẫn chưa giảm?

### 9.1. Chỉ cleanup policy đã chạy

Đây là nguyên nhân phổ biến: component biến mất khỏi Browse nhưng chưa có compact task. Kiểm tra Admin - Compact blob store trên đúng blob store.

### 9.2. Compact task chưa đến lịch hoặc đang chạy

Task có thể được schedule ngoài giờ cao điểm. Kiểm tra run status, next run, task log, blob store health, lỗi lần chạy gần nhất và task có bị disable/reschedule không.

### 9.3. Blobs Older Than chưa đủ tuổi

Nếu task đặt Blobs Older Than 14 ngày, blob mới soft-delete 2 ngày chưa đủ điều kiện hard-delete. Dung lượng sẽ giảm sau những kỳ compaction đủ điều kiện tiếp theo.

### 9.4. Object storage có retention riêng

S3/Azure và Cloud có lifecycle/versioning/soft-delete riêng. Nexus có thể đã xóa logical blob nhưng backend giữ phiên bản vật lý trong khoảng thời gian configured. Kiểm tra billing/usage bằng công cụ storage provider và quy tắc retention.

### 9.5. Blob được chia sẻ hoặc chưa orphan

Một layer hoặc blob có thể còn được asset/component khác tham chiếu. Cleanup một component không đồng nghĩa mọi blob liên quan được xóa. Với Docker, cùng layer có thể được nhiều image dùng.

### 9.6. Metric đo khác nhau

Phân biệt:
- Repository component count.
- Asset count.
- Blob count/used size trong Nexus.
- Filesystem free space.
- Object storage billable bytes.
- Snapshot/versioned bytes trong cloud storage.

Các chỉ số không nhất thiết cập nhật đồng thời. Đối chiếu cùng timestamp và cùng storage scope trước khi kết luận.

## 10. Quy trình vận hành an toàn

### 10.1. Trước cleanup

1. Xác định owner của repository và blob store.
2. Review Cleanup Policy criteria.
3. Preview các component sẽ match.
4. Kiểm tra repository có candidate/release cần giữ không.
5. Xác nhận backup và khả năng restore.
6. Xác định Trash retention hoặc Blobs Older Than.
7. Kiểm tra task schedule và tải hệ thống.
8. Thông báo consumer nếu có ảnh hưởng.

### 10.2. Chạy cleanup policy

1. Chọn cửa sổ phù hợp.
2. Chạy task cleanup gắn với repository.
3. Theo dõi log/status.
4. Kiểm tra component không còn trong active Browse.
5. Xác nhận số lượng match và số lượng bị soft-delete.
6. Không kỳ vọng disk usage giảm ngay.
7. Lưu task log/audit reference.

### 10.3. Chạy compaction

1. Kiểm tra đúng blob store.
2. Xác nhận Blobs Older Than.
3. Kiểm tra không có task xung đột.
4. Schedule ngoài peak.
5. Theo dõi task log và backend state.
6. Đợi compaction hoàn tất.
7. Đo lại blob count/used size và backend usage.
8. Đối chiếu dự kiến và lưu kết quả.

### 10.4. Sau cleanup

- Xác nhận artifact đang được sử dụng vẫn resolve.
- Xác nhận artifact đủ điều kiện đã biến mất khỏi active repository.
- Kiểm tra group/proxy consumers.
- Kiểm tra blob store health.
- Xác minh dung lượng theo backend.
- Ghi thay đổi cleanup và người thực hiện.
- Nếu chênh lệch lớn, điều tra references, retention và task failures trước khi chạy lại.

## 11. Backup, restore và rủi ro khi compaction

### 11.1. Backup trước hard delete

Soft delete có thể tạo cơ hội khôi phục trong một số luồng. Hard delete làm mất bản blob trong Nexus storage và không thể restore qua chức năng Trash/soft-delete thông thường.

Trước compaction có tác động lớn:
- Kiểm tra database backup.
- Kiểm tra blob store backup/snapshot.
- Đảm bảo backup đồng nhất theo quy trình Sonatype.
- Test restore trong môi trường tách biệt.
- Xác nhận backup retention và quyền truy cập.
- Lưu release evidence cần thiết ở nơi phù hợp.

Không coi snapshot chưa được kiểm chứng là backup có thể phục hồi.

### 11.2. Không sửa blob store bằng tay

Không xóa file trong blob directory bằng shell, sửa blob properties, di chuyển blob giữa folder/bucket thủ công, dùng lifecycle rule bên ngoài để xóa object mà Nexus còn tham chiếu, hoặc khôi phục một phần object từ backup mà không đồng bộ metadata/database.

Những thao tác này có thể tạo missing blob, checksum mismatch hoặc database/blobstore inconsistency.

### 11.3. Task xung đột

Một số task như compact, reconcile database from blob store, change repository blob store hoặc remove blob store group member có thể không tương thích khi chạy đồng thời. Tài liệu change blob store yêu cầu chú ý task xung đột và khuyến nghị compact trước khi di chuyển nội dung trong một số trường hợp.

Không chạy compaction đồng thời với maintenance task có thể sửa cùng blob store. Lập lịch và xác nhận trạng thái task trước khi bắt đầu.

Nguồn: [Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html).

## 12. Troubleshooting soft delete và dung lượng

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Component biến mất nhưng disk không giảm | Mới soft-delete | Chạy/kiểm tra Compact blob store |
| Compact task không tồn tại | Chưa tạo cho blob store đó | Tạo task đúng blob store theo version |
| Task success nhưng usage không đổi | Không có blob đủ điều kiện hoặc metric chưa cập nhật | Xem task log, soft-delete age và backend metric |
| Blobs Older Than ngăn xóa | Blob chưa đủ số ngày | Chờ retention hoặc điều chỉnh theo policy |
| S3 bucket vẫn còn object | Lifecycle/compaction version hoặc object versioning | Kiểm tra Nexus 3.80+ và bucket settings |
| Azure usage giảm chậm | Azure soft delete/version retention | Kiểm tra Azure lifecycle/retention |
| Cloud usage chưa giảm | Managed compaction/storage retention | Đối chiếu lịch daily, 3-day eligibility và up to 45-day backend retention |
| Trash đã purge nhưng blob còn | Purge chỉ đánh dấu blob soft-delete | Compact blob store và kiểm tra backend |
| Cleanup không đưa item vào Trash | Đúng hành vi system cleanup | Dùng audit/task result, không tìm trong Trash |
| Docker tag mất nhưng storage còn cao | Layer/manifest còn reference hoặc chưa GC | Chạy Docker unused manifest/image task theo quy trình |
| Docker digest pull hỏng sau cleanup | Manifest digest không có tag reference và bị cleanup | Restore từ backup hoặc republish; sửa retention |
| Blob store health failed | Backend/storage permission/capacity/network | Kiểm tra blob store logs và backend |
| Compaction chạy lâu | Blob store lớn, I/O thấp hoặc object API throttle | Theo dõi task/metrics; chạy off-peak |
| Database và blob store lệch nhau | Sửa file/blob ngoài Nexus hoặc task lỗi | Dừng thao tác thủ công, dùng repair procedure hỗ trợ |
| Cleanup xóa nhầm release | Policy criteria quá rộng hoặc retention sai | Dừng cleanup tiếp, restore nếu còn khả năng, phục hồi backup nếu hard-deleted |

### 12.1. Runbook điều tra nhanh

1. Xác định thao tác là Cleanup Policy, component delete, Trash Purge hay Docker cleanup.
2. Kiểm tra component còn trong Browse hay Trash.
3. Xác định blob store chứa repository.
4. Kiểm tra soft-delete state và thời điểm.
5. Kiểm tra Blobs Older Than nếu phiên bản hỗ trợ.
6. Kiểm tra compact task đúng blob store và lịch chạy.
7. Kiểm tra task log/error.
8. Kiểm tra backend file/S3/Azure/Cloud lifecycle.
9. Đối chiếu blob count, used size và physical usage.
10. Kiểm tra task khác có đang thao tác cùng blob store.
11. Không tự xóa object/file.
12. Ghi kết quả và change/incident reference.

## 13. Bài thực hành: cleanup có kiểm soát và kiểm chứng dung lượng

### 13.1. Bối cảnh lab

Có một Nexus lab với Maven hosted chứa release cũ và candidate test, Raw hosted chứa file test, một file-based blob store riêng để quan sát dung lượng, và nếu có thể một S3/Azure lab để so sánh backend.

Tạo component test không được dùng production. Ghi used size, blob count và component count trước khi chạy.

### 13.2. Phần A — Tạo policy

1. Tạo Cleanup Policy nhắm component test cũ.
2. Preview điều kiện match.
3. Xác nhận không match release cần giữ.
4. Gắn policy vào repository lab.
5. Chạy cleanup task.
6. Kiểm tra component biến mất khỏi Browse/active search.
7. Kiểm tra used size chưa nhất thiết giảm.

### 13.3. Phần B — Quan sát soft delete

1. Ghi task log và thời điểm component bị cleanup.
2. Xác nhận blob chưa bị hard-delete nếu có công cụ/metric phù hợp.
3. Thử tải component qua active repository và xác nhận không còn được phân phối.
4. Ghi trạng thái component, asset và storage.
5. Nếu cần recovery, dừng trước compaction và kiểm tra cơ chế restore/backup phù hợp.

Không dùng thao tác filesystem để xác nhận bằng cách sửa/xóa file blob.

### 13.4. Phần C — Compaction

1. Tạo Admin - Compact blob store cho blob store lab.
2. Chọn Blobs Older Than theo policy lab nếu Nexus version hỗ trợ.
3. Lên lịch ngoài peak hoặc chạy manual trong lab.
4. Chờ task hoàn tất.
5. Ghi task log.
6. Đo lại used size/blob count.
7. So với trước cleanup và sau soft delete.

Nếu blob chưa đủ tuổi, kết quả không giảm ngay là dự kiến.

### 13.5. Phần D — Trash và Purge

1. Tạo asset test riêng.
2. Xóa asset theo UI/API hỗ trợ để đưa vào Trash.
3. Restore asset trong retention period.
4. Tạo lại asset test khác, xóa và Purge có chủ ý.
5. Quan sát blob được đánh dấu soft-delete.
6. Chạy compact task trong lab.
7. Ghi sự khác nhau giữa Cleanup Policy và Trash/Purge.

### 13.6. Phần E — Docker (nếu có entitlement/repository)

1. Push image lab có nhiều tag và layer.
2. Ghi image digest và layer usage.
3. Xóa tag test theo policy.
4. Chạy Docker unused manifest/image task trong lab.
5. Kiểm tra digest-only pull và tag-based pull.
6. Chạy compact blob store.
7. Ghi các layer còn được image khác tham chiếu.

Không thực hiện trên image production hoặc digest đang được workload sử dụng.

### 13.7. Phiếu bằng chứng

~~~text
Nexus version/edition/deployment:
Repository:
Blob store name/type:
Cleanup policy:
Policy preview count:
Cleanup task start/end:
Components soft-deleted:
Trash entities:
Purge action/time:
Compact task name:
Blobs Older Than:
Compact task status/log:
Component count before/after:
Asset count before/after:
Blob count before/after:
Used size before:
Used size after soft delete:
Used size after compaction:
Backend storage usage:
S3/Azure/Cloud lifecycle:
Docker tag/manifest/layer results:
Backup reference:
Known limitations:
Reviewer/owner:
~~~

### 13.8. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Mô hình storage | Phân biệt repository/component/asset/blob/blob store |
| Soft delete | Component biến mất khỏi active view nhưng blob còn |
| Hard delete | Compact task xử lý soft-deleted blob |
| Cleanup Policy | Preview và repository scope được xác nhận |
| Trash khác Cleanup | System cleanup không vào Trash |
| Purge khác Compact | Purge đánh dấu blob; compaction thu hồi bytes |
| Blobs Older Than | Cấu hình phù hợp với Nexus version |
| Backend | File/S3/Azure/Cloud behavior được phân biệt |
| Docker | Tags/manifests/layers/incomplete uploads được xử lý đúng |
| Disk usage | Đo trước/sau ở cùng metric/scope |
| Backup/recovery | Có backup reference và restore plan |
| Task safety | Không chạy task xung đột |
| Audit | Có policy, task log, thời gian và owner |

## 14. Câu hỏi tự đánh giá

1. Soft delete và hard delete khác nhau thế nào?
2. Vì sao Cleanup Policy chạy xong nhưng disk usage chưa giảm?
3. Component, asset và blob có quan hệ ra sao?
4. Task nào xử lý hard delete của blob đã soft-deleted?
5. Vì sao cần tạo compact task cho từng blob store liên quan?
6. Blobs Older Than được giới thiệu từ Nexus Repository phiên bản nào?
7. Giá trị 0 ngày có ý nghĩa gì trong cấu hình task?
8. Cleanup Policy khác Trash ở điểm nào?
9. Purge có lập tức xóa blob bytes không?
10. Vì sao S3 cleanup từ Nexus 3.80.0 khác phiên bản trước?
11. Azure/Cloud có thể giữ object vật lý sau khi Nexus task hoàn thành vì sao?
12. Docker tag, manifest và layer khác nhau thế nào?
13. Vì sao digest-only pull có thể bị ảnh hưởng bởi Docker cleanup?
14. Những metric nào cần đối chiếu để kết luận dung lượng đã được thu hồi?
15. Vì sao không được xóa file trực tiếp trong blob store?

**Tiêu chí hoàn thành:** người học giải thích được soft delete/hard delete, phân biệt Cleanup Policy với Trash/Purge, xác định đúng compact task và backend behavior, cấu hình thời gian giữ phù hợp, xử lý Docker cleanup thận trọng, đồng thời chứng minh dung lượng được thu hồi qua task log và storage metrics mà không làm lệch database/blob store.
