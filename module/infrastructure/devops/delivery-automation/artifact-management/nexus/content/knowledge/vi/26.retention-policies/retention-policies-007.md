# Lập lịch compact hoặc thu gom theo loại blob store

## 1. Vì sao phải tách cleanup và compact?

Sonatype Nexus Repository lưu artifact trong blob store. Repository chứa component và asset; blob store giữ nội dung nhị phân cùng metadata nội bộ cần để Nexus quản lý và truy xuất chúng. Một blob store có thể được nhiều repository sử dụng, vì vậy lịch thu gom phải xét phạm vi ảnh hưởng của toàn bộ repository đang dùng chung storage.

Khi cleanup policy xác định component không còn cần giữ, Nexus thường đánh dấu component là **soft-deleted**. Thao tác này cập nhật trạng thái/metadata để component không còn xuất hiện như nội dung hoạt động, nhưng blob có thể vẫn chiếm dung lượng vật lý. Task **Admin - Compact blob store** xử lý giai đoạn hard-delete trên các backend áp dụng task này. Với object storage, việc xóa cuối cùng còn phụ thuộc cơ chế quản lý vòng đời của nhà cung cấp.

Vì thế, hai câu hỏi vận hành cần được trả lời riêng:

1. **Khi nào Nexus xác định và đánh dấu artifact không còn được giữ?** Đây là lịch cleanup policy và task format-specific.
2. **Khi nào dung lượng vật lý được thu hồi?** Đây là lịch Compact hoặc garbage collection do backend thực hiện.

Nếu chỉ chạy cleanup policy, giao diện có thể không còn hiển thị component nhưng dung lượng blob store chưa giảm. Nếu chỉ chạy compact, task cũng không tự quyết định mọi artifact còn hợp lệ phải bị xóa; nó xử lý những blob đã được đánh dấu phù hợp.

Bài học thuộc chương **Chính sách lưu giữ**, trong module vận hành Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành. Nội dung tập trung vào lập lịch compact/garbage collection theo loại blob store, thứ tự task, khung giờ, quan sát kết quả và tránh xóa dữ liệu đang được sử dụng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt cleanup policy, soft delete, compact và hard delete.
2. Xác định task phù hợp cho File, AWS S3, Azure và Docker.
3. Chọn lịch chạy theo backend, dung lượng, mức tải và thời gian retention.
4. Hiểu tác động của thuộc tính Blobs Older Than và khác biệt S3 từ Nexus 3.80.
5. Đọc task log, blob count, used size, available space và soft quota.
6. Phối hợp cleanup, compact, Docker garbage collection và các task bảo trì khác.
7. Lập lịch có preview, backup, kiểm tra advisory và rollback plan trước khi chạy production.

> **Phạm vi:** Dùng Nexus Repository 3 self-hosted làm ví dụ. Task, UI và hành vi hard-delete phụ thuộc version, edition và backend. Hãy đối chiếu tài liệu đúng release. Compact và cleanup có thể xóa không thể khôi phục từ Nexus; backup và xác nhận scope phải hoàn tất trước khi lên lịch.

## 2. Chu trình từ cleanup tới giải phóng dung lượng

~~~mermaid
flowchart TD
    A["Cleanup policy / retention criteria"] --> B["Cleanup service evaluates repository"]
    B --> C["Component is soft-deleted"]
    C --> D["Cleanup unused asset blobs"]
    D --> E{"Blob store backend"}
    E -->|"File-based"| F["Admin - Compact blob store"]
    E -->|"S3"| G["Compact task marks eligible objects; S3 deletion lifecycle"]
    E -->|"Azure"| H["Compact task marks blobs; Azure garbage collection"]
    F --> I["Physical space becomes reusable"]
    G --> I
    H --> I
    J["Docker-specific cleanup"] --> K["Delete incomplete uploads"]
    K --> L["Repository cleanup removes old tags/components"]
    L --> M["Delete unused manifests and images"]
    M --> F
~~~

Luồng tổng quát:

- Cleanup policy chọn component đáp ứng tiêu chí và đánh dấu xóa mềm.
- Cleanup unused asset blobs xử lý asset mồ côi không còn cần sau khi component bị xóa.
- Compact hoặc garbage collection của object store xử lý bước giải phóng cuối.
- Docker có task riêng cho upload tạm, tag, manifest và layer; cần chạy đúng thứ tự.

Không dùng từ “cleanup đã xong” để kết luận dung lượng filesystem/bucket đã được thu hồi. Kiểm tra số liệu của backend và task log sau mỗi giai đoạn.

### 2.1. Phân biệt bốn khái niệm

| Thuật ngữ | Điều gì xảy ra? | Có đảm bảo dung lượng vật lý giảm ngay? |
|---|---|---|
| Cleanup policy | Xác định component thỏa tiêu chí giữ/xóa | Không |
| Soft delete | Đánh dấu component/asset không còn hoạt động, có khả năng phục hồi theo trạng thái và quy trình hỗ trợ | Không |
| Compact | Xóa vĩnh viễn blob soft-deleted đủ điều kiện trên backend áp dụng task | Có thể, nhưng phụ thuộc backend và thời điểm |
| Provider garbage collection/lifecycle | Nhà cung cấp object storage hoàn tất xóa hoặc dọn object/version/delete marker theo policy | Không nhất thiết tức thì |

Soft-deleted artifact có thể vẫn chiếm dung lượng. Compact có thể làm việc xóa trở nên không thể khôi phục qua thao tác quản trị thông thường. Không chạy Compact như cách thử nghiệm trên dữ liệu production.

## 3. Task nào tham gia vào lịch thu gom?

Tên task hiển thị có thể khác đôi chút giữa Nexus UI/API release, nhưng các task chính trong tài liệu Sonatype gồm:

| Task | Vai trò | Đặc điểm vận hành |
|---|---|---|
| Admin - Cleanup repositories using their associated policies | Đánh dấu component theo cleanup policy | Task hệ thống được Nexus tự tạo; có thể reschedule hoặc chạy thủ công |
| Admin - Cleanup unused asset blobs | Đánh dấu asset mồ côi không còn cần | Nexus tạo task theo format; mặc định thường chạy định kỳ khoảng 30 phút |
| Admin - Compact blob store | Xóa vĩnh viễn blob soft-deleted đủ điều kiện | Tạo task cho từng blob store cần xử lý; lịch tùy backend |
| Docker - Delete incomplete uploads | Dọn upload Docker tạm chưa hoàn tất | Task Docker-specific |
| Docker - Delete unused manifests and images | Dọn manifest/image/layer mồ côi theo cơ chế Docker | Chạy sau các bước cleanup thích hợp |
| Admin - Remove a member from a blob store group | Chuyển blob khỏi member trước khi tháo store khỏi group | Task migration, xung đột với một số task bảo trì |
| Admin - Change repository blob store | Chuyển repository sang blob store khác | Không chạy song song với Compact/repair liên quan |

Tài liệu Tasks của Sonatype ghi cleanup service tự động được tạo lại khi Nexus khởi động nếu bị xóa và mặc định chạy theo lịch hệ thống. Cleanup unused asset blobs cũng được tạo khi có format repository mới. Vì vậy, nếu cần tạm dừng để bảo trì, disable task theo runbook và xác nhận trạng thái; không chỉ xóa task rồi giả định nó sẽ không chạy lại.

## 4. Lập lịch theo từng loại blob store

Không nên đặt một lịch cố định giống nhau cho mọi backend. Chọn thời điểm dựa trên kích thước kho, số lượng component, tốc độ upload/download, khả năng I/O, chi phí request của object storage và mức độ ảnh hưởng đến client.

| Backend | Giai đoạn thu hồi | Task chính | Điểm cần lên lịch |
|---|---|---|---|
| File-based | Compact hard-delete blob đã soft-delete | Admin - Compact blob store | Thường chạy off-peak; theo dõi I/O, disk latency và dung lượng |
| AWS S3 | Compact đánh dấu/xử lý blob đủ điều kiện; S3 thực hiện xóa theo cơ chế được cấu hình | Admin - Compact blob store + S3 behavior | Từ 3.80 dùng Blobs Older Than; theo dõi object count, delete markers/versioning và chi phí |
| Azure Blob | Compact yêu cầu đánh dấu xóa; Azure GC xử lý hard-delete | Admin - Compact blob store + Azure lifecycle/soft-delete behavior | Kiểm tra Azure soft delete/retention và độ trễ GC phía Azure |
| Docker trên các backend | Dọn upload tạm, tag/component, manifest/layer; sau đó compact nếu áp dụng | Docker cleanup tasks + Admin - Compact blob store | Thứ tự quan trọng; bảo vệ image được tham chiếu theo digest |

### 4.1. File-based blob store

Với file blob store, Nexus lưu blob trên filesystem. Sau khi component và asset được soft-delete và task xử lý blob mồ côi hoàn tất, Admin - Compact blob store thực hiện hard-delete để trả dung lượng cho filesystem.

Lịch phù hợp:
- Chạy cleanup policy trong một cửa sổ riêng.
- Chờ cleanup unused asset blobs xử lý orphaned assets.
- Chạy Compact trong khung off-peak, nhất là với store lớn.
- Theo dõi disk IOPS, latency, queue và log.
- Nếu có nhiều blob store, cân nhắc chạy theo từng store hoặc theo batch nhỏ để kiểm soát I/O.

Compact có thể thực hiện nhiều thao tác filesystem; trên volume chậm hoặc network filesystem, tải I/O có thể kéo dài. Không chạy đồng loạt tất cả store lớn trong giờ cao điểm khi chưa có kết quả đo thử.

### 4.2. AWS S3 blob store

Từ Nexus Repository 3.80.0, cơ chế cleanup S3 thay đổi:
- Task Admin - Compact blob store xử lý blob đủ điều kiện.
- Thuộc tính Blobs Older Than xác định số ngày giữ blob đã soft-delete trước khi hard-delete được yêu cầu.
- Trường Expiration Days cũ trong cấu hình S3 blob store đã bị loại bỏ; không sử dụng hướng dẫn cũ phụ thuộc trường này cho Nexus 3.80+.

Giá trị Blobs Older Than mặc định trong tài liệu là 0 ngày. Có thể đặt số ngày lớn hơn để giữ soft-deleted artifact trong khoảng thời gian recovery trước khi xóa vật lý. Giá trị thực tế phải theo retention/audit policy, không tùy tiện chọn 0 chỉ vì muốn thấy dung lượng giảm nhanh.

Lưu ý với bucket:
- Nếu bật S3 Versioning, delete marker/version cũ có thể tiếp tục chiếm storage cho tới khi lifecycle/version cleanup phía AWS xử lý.
- Kiểm tra bucket lifecycle rule không xung đột với cách Nexus quản lý blob.
- Không tự tạo lifecycle rule xóa prefix blob của Nexus khi chưa xác nhận với Sonatype; thao tác ngoài Nexus có thể làm hỏng tham chiếu metadata.
- Theo dõi request cost, object count, bytes lưu và thời gian xóa.
- Kiểm tra quyền IAM để Nexus có thể đọc/ghi/xóa theo yêu cầu của phiên bản.

**Khác biệt phiên bản:** Sonatype ghi rõ trước 3.80, Compact task không xóa component từ AWS S3 blob store như cách hiện hành. Từ 3.80.0, S3 dùng Blobs Older Than của Compact task; trường Expiration Days cũ không còn là cơ chế thay thế. Khi nâng cấp, kiểm tra task Compact đã được tạo cho các S3 blob store hiện có và xác nhận lịch/retention sau upgrade.

### 4.3. Azure Blob store

Với Azure, Compact task yêu cầu blob store đánh dấu blob đủ điều kiện để xóa. Hard-delete sau đó được thực hiện bởi Azure-side garbage collection. Thời gian và khả năng phục hồi phụ thuộc cấu hình Azure Blob soft delete/versioning và lifecycle ở storage account.

Trước khi lên lịch:
- Xác định Azure soft delete/versioning đang bật hay tắt.
- Kiểm tra retention days của Azure.
- Xác nhận Azure GC/lifecycle không xóa object quá sớm so với thời gian recovery nội bộ.
- Theo dõi số lượng blob được đánh dấu và số liệu storage account.
- Không dựa vào UI Nexus để đòi hỏi usage giảm ngay sau Compact.

Khi Nexus đã gửi yêu cầu xóa nhưng Azure còn giữ bản soft-delete, số liệu storage có thể giảm muộn hơn. Cần đối chiếu metrics từ Azure Storage.

### 4.4. Docker cleanup và blob store

Docker lưu nhiều quan hệ giữa tag, manifest và layer. Một cleanup policy xóa tag/component không đồng nghĩa layer đã được giải phóng; layer có thể còn được tag hoặc manifest khác tham chiếu.

Sonatype mô tả quy trình cleanup Docker theo các bước:
1. Docker - Delete incomplete uploads: dọn upload tạm chưa hoàn tất.
2. Admin - Cleanup repositories using their associated policies: soft-delete component/tag cũ theo policy.
3. Docker - Delete unused manifests and images: xử lý manifest/image/layer không còn được tham chiếu.
4. Admin - Compact blob store hoặc garbage collection backend tương ứng để hard-delete blob đủ điều kiện.

**Cảnh báo:** Docker manifest request theo digest không chứa tham chiếu tag. Task Docker - Delete unused manifests and images có thể xóa manifest/layer được consumer truy cập trực tiếp bằng digest nếu không còn tag tham chiếu. Nếu hệ thống deploy bằng image digest, cần kiểm tra kỹ chính sách và inventory consumer trước khi chạy task.

Không coi tất cả layer là orphan chỉ vì một tag đã bị xóa. Cùng layer có thể được nhiều image/manifest tham chiếu.

## 5. Cửa sổ chạy và thứ tự schedule

Một lịch có thể chia thành các cửa sổ như sau. Đây là ví dụ thiết kế, không phải lịch mặc định của Nexus:

| Thứ tự | Ví dụ thời điểm | Task | Mục đích |
|---|---:|---|---|
| 1 | 00:30 | Cleanup repositories using associated policies | Đánh dấu component hết hạn |
| 2 | 01:15 | Cleanup unused asset blobs | Đánh dấu asset mồ côi |
| 3 | 02:00 | Docker-specific cleanup nếu có | Dọn upload/tag/manifest theo thứ tự |
| 4 | 03:00 | Admin - Compact blob store cho File store | Thu hồi filesystem |
| 5 | Sau đó | Theo dõi provider GC cho S3/Azure | Xác nhận xóa vật lý theo backend |

Không copy lịch ví dụ nếu:
- Cleanup task còn chạy khi Compact bắt đầu.
- Store lớn và task trước chưa hoàn tất.
- Có upload/deploy release đang diễn ra.
- Có task Change repository blob store hoặc Remove member from blob store group.
- Có backup, repair hoặc database maintenance đang chạy.
- Hệ thống đang có incident về blob/database consistency.

Hãy đặt lịch theo quan hệ phụ thuộc, kiểm tra task state trước bước kế tiếp và để đủ khoảng nghỉ cho tác vụ dài. Nếu một task chưa hoàn tất, không khởi động bản thứ hai chỉ để bám lịch đồng hồ.

### 5.1. Ước lượng thời gian ban đầu

Đo thời gian thực tế trong staging hoặc maintenance window có quy mô tương đương. Ghi lại:
- Tổng blob count và dung lượng.
- Số component/asset dự kiến cleanup.
- Số blob đã soft-delete.
- Tốc độ xử lý từng task.
- CPU, I/O, network, request throttling.
- Thời gian provider GC.
- Mức ảnh hưởng tới request người dùng.

Sau một số chu kỳ, dùng dữ liệu thực tế để dự đoán cửa sổ bảo trì. Không ấn định “Compact luôn chạy 15 phút” cho mọi store.

### 5.2. Tránh task xung đột

Các hoạt động có thể tranh chấp cùng dữ liệu hoặc storage:
- Admin - Compact blob store.
- Admin - Change repository blob store.
- Admin - Remove a member from a blob store group.
- Repair - Reconcile component database from blob store.
- Các task Docker garbage collection.
- Backup/restore và migration storage.

Tài liệu Change Repository Blob Store khuyến nghị không chạy Compact cùng một số task di chuyển/repair vì có thể khiến task khác thất bại hoặc bị block. Lên lịch riêng cho migration/repair; không dùng maintenance window compact như cửa sổ tổng hợp mọi tác vụ.

Từ Nexus 3.88, release notes ghi Compact Blob Store tasks có thể chạy đồng thời trên các blob store khác nhau. Điều này không có nghĩa nên chạy không giới hạn: kiểm tra version/build cụ thể, giới hạn I/O, tài nguyên và những task khác đang chạy trước khi tận dụng concurrency.

## 6. Blobs Older Than và retention của soft-deleted data

Thuộc tính Blobs Older Than của Compact task được giới thiệu ở Nexus 3.80.0. Nó cho phép giữ blob đã soft-delete thêm số ngày chỉ định trước khi task hard-delete chúng.

Ví dụ:
- Giá trị 0: không giữ thêm khoảng ngày sau soft delete theo thuộc tính này.
- Giá trị 7: chờ blob đủ tuổi soft-delete 7 ngày mới thuộc phạm vi hard-delete.
- Giá trị 30: giữ thời gian dài hơn cho recovery/audit trước khi yêu cầu xóa cuối.

Đây là thời gian trì hoãn hard-delete của blob đã bị đánh dấu, không phải retention policy chọn component hoạt động. Cleanup policy vẫn quyết định component nào bị soft-delete.

### 6.1. Chọn giá trị theo yêu cầu

| Yêu cầu | Cách chọn |
|---|---|
| Dung lượng cần thu hồi nhanh, recovery window ngắn | Có thể chọn khoảng ngắn sau khi backup và kiểm thử |
| Cần thời gian phục hồi thao tác xóa nhầm | Đặt số ngày đủ để phát hiện và xử lý |
| Artifact chịu audit/legal hold | Không đưa vào cleanup scope; không dựa riêng vào Blobs Older Than |
| S3/Azure có soft delete/versioning riêng | Đồng bộ thời gian Nexus với retention của provider |
| Môi trường lab có thể rebuild | Giá trị ngắn hơn chỉ khi không có dữ liệu cần lưu |

Không dùng Blobs Older Than để thay thế backup. Soft-delete retention không đảm bảo phục hồi khi mất database, mất bucket, credential bị xâm phạm hoặc lỗi storage.

## 7. Preview và xác nhận phạm vi trước khi lập lịch

Cleanup Preview là bước quan trọng trước khi áp dụng policy lên production. Tài liệu Sonatype mô tả preview tạo danh sách component sẽ bị đánh dấu cleanup theo điều kiện và repository đã chọn.

Quy trình:
1. Chọn đúng cleanup policy.
2. Chọn đúng repository.
3. Chạy Preview Cleanup Policy Results.
4. Xuất CSV hoặc lưu kết quả preview nếu UI hỗ trợ.
5. Kiểm tra namespace, component, version, path.
6. Đối chiếu release hold, legal hold, version đang dùng và dependency đang phục vụ.
7. Có người owner/reviewer xác nhận trước khi enable lịch cleanup.
8. Sau lần chạy đầu, kiểm tra task log và đối chiếu kết quả thực tế.

Preview là **ảnh chụp tại một thời điểm**, không phải audit hoàn chỉnh hay cam kết danh sách xóa chính xác tuyệt đối. Component mới publish, download hoặc thay đổi metadata trước khi task thực thi có thể làm kết quả thực tế khác preview. Preview còn có timeout để hạn chế ảnh hưởng performance.

### 7.1. Bộ lọc và điều kiện

Cleanup policy có thể kết hợp nhiều criterion. Tài liệu Sonatype nói các criterion được kết hợp để chỉ chọn component thỏa tất cả điều kiện đã cấu hình. Nhiều policy có thể gắn vào cùng repository và tiêu chí giữa các policy có thể overlap.

Vì vậy:
- Kiểm tra tất cả policy đang áp dụng repository.
- Đánh giá giao của điều kiện bên trong một policy và phạm vi hợp nhất của nhiều policy.
- Không chỉ đọc tên policy; kiểm tra criterion thực tế.
- Chú ý release type, component age, component usage và asset name matching theo format.
- Dùng preview để nhận biết scope trước khi chạy.

Không giả định tiêu chí cùng tên hoạt động giống nhau cho mọi format. Mỗi format có thể có cleanup criteria riêng.

### 7.2. Preview không thay thế backup

Preview chỉ trả lời “policy có thể đánh dấu component nào tại thời điểm này?”. Nó không bảo vệ khỏi:
- Xóa nhầm trong policy/task.
- Bug ở phiên bản Nexus.
- Xóa object từ lifecycle rule ngoài Nexus.
- Database/blob store mất đồng bộ.
- Thao tác nhầm bucket/prefix hoặc filesystem path.

Trước khi cleanup production, phải có backup được kiểm tra theo runbook của tổ chức.

## 8. Kiểm tra dung lượng và sức khỏe blob store

Trong Settings → Blob Stores, các thông tin thường có:
- Name và type.
- Path (đối với file store).
- State.
- Blob Count.
- Used Size.
- Available Space.
- Soft Quota.

Ý nghĩa:
- Started: blob store đã khởi tạo và hoạt động theo trạng thái UI.
- Failed: có thể có vấn đề cấu hình/kết nối hoặc không lấy được metrics.
- Used Size của object storage có thể không tính blob đang đánh dấu expiration nhưng chưa bị xóa vật lý.
- Blob store group có thể bị đánh dấu unhealthy nếu một member không truy cập được.

UI status/metrics không phải lúc nào cập nhật tức thời khi backend bị ngắt sau startup. Kết hợp UI với log, metrics của filesystem/object store và test đọc/ghi có kiểm soát.

### 8.1. Soft quota

Soft quota giúp phát cảnh báo khi dung lượng vượt hoặc dung lượng còn lại thấp hơn ngưỡng. Đây là cảnh báo, **không chặn read/write**. Khi blob store hết chỗ, upload có thể thất bại hoặc blob bị hỏng trong lúc ghi.

Đặt quota theo:
- Dung lượng vật lý.
- Growth rate trung bình và đỉnh.
- Dung lượng cần cho backup/maintenance.
- Thời gian cần để mở rộng volume/bucket.
- Cảnh báo nhiều cấp trước ngưỡng critical.

Không xem quota là giới hạn hard capacity hoặc cơ chế tự cleanup.

### 8.2. Đánh giá sau compact

Sau khi task kết thúc:
1. Kiểm tra trạng thái Completed/Failed và thời gian thực thi.
2. Đọc task log để biết số blob xử lý và lỗi.
3. Kiểm tra Blob Count/Used Size.
4. Đối chiếu filesystem df/du hoặc cloud provider metrics.
5. Kiểm tra Azure/S3 GC nếu dùng object storage.
6. Chạy download test artifact vẫn cần giữ.
7. Theo dõi log Nexus để phát hiện missing blob hoặc consistency warning.

Nếu Blob Count giảm nhưng Used Size chưa giảm, xem backend, object versioning/soft delete, filesystem allocation và thời gian provider GC. Không chạy Compact lặp lại liên tục nếu chưa hiểu nguyên nhân.

## 9. Docker: lịch thu gom chuyên biệt

Docker registry có quan hệ tham chiếu:
- Tag trỏ tới manifest.
- Manifest tham chiếu layer/config blob.
- Một layer có thể được dùng chung bởi nhiều manifest.
- Consumer có thể pull theo tag hoặc digest.

Cleanup tag và cleanup layer là hai việc khác nhau. Phải kiểm tra consumer, retention và cách deploy trước khi chạy Docker garbage collection.

### 9.1. Chuỗi task Docker

| Thứ tự | Task | Hành động |
|---|---|---|
| 1 | Docker - Delete incomplete uploads | Xóa upload tạm chưa hoàn tất |
| 2 | Admin - Cleanup repositories using their associated policies | Soft-delete component/tag thỏa policy |
| 3 | Docker - Delete unused manifests and images | Soft-delete manifest/image không còn được tham chiếu |
| 4 | Admin - Compact blob store/backend GC | Hard-delete blob đủ điều kiện |

Task format-specific có thể được tự tạo theo repository; kiểm tra Tasks UI trên instance trước khi lập lịch.

### 9.2. Image theo digest

Docker manifest request theo digest không có tag reference. Nếu task xóa unused manifests/images đánh giá manifest không còn tag, image được deploy theo digest có thể bị xóa dù consumer vẫn dùng digest đó.

Trước khi chạy:
- Inventory image digest đang deploy.
- Thu thập Kubernetes/VM deployment manifests hoặc catalog runtime.
- Giữ tag cho các digest còn được hỗ trợ nếu policy phụ thuộc tag.
- Thiết lập retention rõ với release image và rollback image.
- Test trên repository lab và kiểm tra pull theo digest sau cleanup.

Không coi danh sách tag trong UI là toàn bộ nhu cầu của consumer.

## 10. Lập lịch mẫu theo backend

Dưới đây là một mẫu để bắt đầu thiết kế. Điều chỉnh theo tải và thời gian thực tế, không copy nguyên giờ nếu timezone, server clock hoặc cửa sổ người dùng khác.

### 10.1. File blob store

| Cửa sổ | Hoạt động |
|---|---|
| Trước maintenance | Preview, xác nhận backup, thông báo |
| 00:30 | Cleanup service đánh dấu component |
| 01:15 | Cleanup unused asset blobs |
| 02:00 | Compact một blob store hoặc batch nhỏ |
| 03:00 | Kiểm tra task logs, filesystem và sample download |

Nếu có nhiều blob store lớn, chia các ngày hoặc batch theo ưu tiên; tránh dồn mọi store vào một lúc.

### 10.2. S3 blob store (Nexus 3.80+)

| Cửa sổ | Hoạt động |
|---|---|
| Trước maintenance | Kiểm tra bucket, IAM, versioning/lifecycle và backup |
| 00:30 | Cleanup service |
| 01:15 | Cleanup unused asset blobs |
| 02:00 | Compact với Blobs Older Than theo retention đã phê duyệt |
| Sau đó | Theo dõi object deletion/version/lifecycle metrics phía AWS |

Không bật lại S3 lifecycle rule cũ dựa trên Expiration Days cho cấu hình 3.80+ nếu không có hướng dẫn được Sonatype/AWS xác nhận.

### 10.3. Azure Blob store

| Cửa sổ | Hoạt động |
|---|---|
| Trước maintenance | Kiểm tra Azure soft delete, versioning và retention |
| 00:30 | Cleanup service |
| 01:15 | Cleanup unused asset blobs |
| 02:00 | Compact yêu cầu Azure đánh dấu blob xóa |
| Sau đó | Theo dõi Azure GC và dung lượng thực tế |

Thời gian giảm storage có thể lệch với lúc Nexus task hoàn tất.

### 10.4. Docker

| Cửa sổ | Hoạt động |
|---|---|
| 00:30 | Delete incomplete uploads |
| 01:00 | Cleanup policy trên Docker hosted/proxy phù hợp |
| 01:45 | Delete unused manifests and images |
| 02:30 | Compact/backend GC |
| Sau đó | Pull test theo tag và digest được giữ lại |

Không chạy Docker manifest cleanup khi chưa kiểm kê image được tham chiếu theo digest.

## 11. Task log và quan sát sau khi chạy

Nexus lưu log riêng cho mỗi lần task chạy trong thư mục task logs dưới data directory, thường là:

~~~text
$data-dir/log/tasks
~~~

Theo tài liệu Tasks, log task được cấu hình giữ khoảng 30 ngày. Output cũng có thể ghi vào nexus.log; task dài có thể log tiến độ định kỳ trong nexus.log.

Khi kiểm tra:
- Ghi task name, task ID, blob store, start/end time.
- Kiểm tra status và số blob/asset đã xử lý nếu log cung cấp.
- Tìm WARN/ERROR và lỗi provider permission/network.
- So sánh số liệu trước/sau.
- Kiểm tra có task nào bị block do conflict.
- Lưu log quan trọng ra hệ thống observability trước khi hết hạn.

Không chỉ xem task có status Completed. Một số lỗi theo từng object có thể cần kiểm tra log hoặc metrics nhà cung cấp để biết xóa có hoàn tất hết hay không.

## 12. Cảnh báo version và an toàn trước khi schedule

### 12.1. Nexus 3.80 và S3

Nexus 3.80.0 thay đổi cách hard-delete S3 blob. Trường Expiration Days cũ bị loại bỏ và Compact task nhận thuộc tính Blobs Older Than. Kiểm tra task sau upgrade và loại bỏ cách vận hành cũ không còn phù hợp. Không tự áp dụng hướng dẫn dành cho 3.79 hoặc trước đó vào 3.80+.

### 12.2. Nexus 3.88 và chạy compact song song

Release notes 3.88.x nêu Compact Blob Store tasks có thể chạy đồng thời trên các blob store khác nhau. Khả năng này không loại bỏ giới hạn tài nguyên, xung đột với migration/repair và nguy cơ gây tải I/O lớn. Chỉ tăng concurrency sau khi đo thử và xác nhận các task khác không xung đột.

### 12.3. Critical Cleanup Policy Bug Advisory

Sonatype có advisory về bug cleanup nghiêm trọng ảnh hưởng Nexus Repository 3.31.0 đến 3.41.0 khi đồng thời:
- Dùng H2 hoặc PostgreSQL.
- Có cleanup policy áp dụng repository.
- Policy dùng Component Age hoặc Component Usage criteria.

Sonatype ghi bug được sửa ở 3.41.1. Advisory cũng có hướng dẫn phòng ngừa riêng cho deployment H2/PostgreSQL; do cleanup có thể xóa binary ngoài dự kiến, operator phải kiểm tra version/database và hướng dẫn Sonatype hiện hành trước khi bật task trên hệ thống có lịch sử nâng cấp hoặc cấu hình cleanup cũ. Không suy luận rằng chỉ nâng version là đủ để mọi hệ thống legacy có thể bật lại task mà không review.

Nếu instance nằm trong phạm vi advisory hoặc không xác định được database/version/cleanup configuration:
1. Không bật hoặc thay đổi lịch cleanup/compact theo bài lab.
2. Đối chiếu Critical Cleanup Policy Bug Advisory và hướng dẫn hiện hành.
3. Giữ backup media đã có.
4. Xác minh với Sonatype Support nếu trạng thái của instance không rõ.
5. Chỉ bật lại theo khuyến nghị cụ thể cho version/database đang dùng.

### 12.4. Task migration và repair

Không chạy Compact đồng thời với:
- Admin - Change repository blob store.
- Admin - Remove a member from a blob store group.
- Repair - Reconcile component database from blob store.
- Restore/migration hoặc những task đang thao tác trên cùng blob store.

Repair task được Sonatype khuyến nghị chỉ chạy khi có tình huống cụ thể và theo hướng dẫn support. Không dùng repair task như lịch bảo trì định kỳ.

## 13. Runbook lập lịch compact production

### Bước 1 — Inventory

Ghi nhận:
- Nexus version/edition và database backend.
- Từng blob store, loại backend, vị trí/bucket/container.
- Repository đang dùng blob store.
- Blob count, used size, available space, soft quota.
- Cleanup policy được gán cho từng repository.
- Task đang enabled, lịch và lịch sử lỗi.
- Provider lifecycle/versioning/soft-delete configuration.

### Bước 2 — Kiểm tra tương thích và advisory

- Đối chiếu version và backend với tài liệu release.
- Kiểm tra critical cleanup advisory.
- Xác nhận Compact hỗ trợ backend.
- Với S3, kiểm tra thuộc tính Blobs Older Than và migration từ cấu hình cũ.
- Với Azure, kiểm tra soft delete và GC.
- Với Docker, xác nhận retention theo tag/digest.

### Bước 3 — Thiết kế retention

- Xác định component nào được giữ, xóa mềm.
- Xác định thời gian giữ soft-deleted blob.
- Xác định lifecycle phía cloud nếu có.
- Xác định release/rollback/legal hold exclusions.
- Xác định khung off-peak và thứ tự task.
- Xác định điều kiện dừng nếu dung lượng hoặc lỗi vượt ngưỡng.

### Bước 4 — Preview và backup

- Chạy preview từng cleanup policy/repository.
- Lưu CSV/report và reviewer approval.
- Backup database và blob store theo hướng dẫn backup nhất quán của Nexus.
- Xác nhận backup có thể phục hồi và giữ bản copy tách biệt.
- Không dựa vào preview làm bằng chứng backup.

### Bước 5 — Schedule có kiểm soát

- Đặt cleanup service.
- Đặt cleanup unused asset blobs.
- Đặt Docker-specific tasks nếu repository có Docker.
- Đặt Compact cho từng blob store cần hard-delete.
- Thiết lập Blobs Older Than phù hợp.
- Không chạy task trùng lịch migration/repair/backup.
- Bắt đầu với một store hoặc một nhóm nhỏ.

### Bước 6 — Theo dõi

- Theo dõi task status/log.
- Theo dõi nexus.log và task-specific logs.
- Theo dõi filesystem/object storage metrics.
- Xác minh dung lượng giảm theo kỳ vọng backend.
- Thực hiện download test trên artifact phải còn.
- Dừng lịch tự động nếu phát hiện missing blob, unexpected deletion hoặc lỗi provider.

### Bước 7 — Ghi nhận và review

Lưu:
- Thời gian, task, store và version.
- Policy/preview được phê duyệt.
- Soft-delete count và compact count nếu có.
- Before/after capacity.
- Errors/warnings.
- Kết quả download smoke test.
- Người vận hành và reviewer.
- Hành động tiếp theo hoặc incident.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Cleanup xong nhưng ổ đĩa không giảm | Component mới soft-delete | Chạy/đợi Compact theo lịch và kiểm tra asset blob task |
| Compact hoàn tất nhưng S3 usage chưa giảm | Object version/delete marker/lifecycle delay | Kiểm tra S3 versioning, lifecycle và bucket metrics |
| Azure storage chưa giảm sau Compact | Blob chỉ được đánh dấu xóa, Azure GC chưa hard-delete | Kiểm tra Azure soft delete/versioning và garbage collection |
| Compact không có blob xử lý | Chưa có soft-deleted blobs đủ tuổi hoặc sai store | Kiểm tra cleanup logs, Blobs Older Than và task target |
| File store Compact chậm | I/O, filesystem/NFS hoặc store rất lớn | Kiểm tra latency/throughput và chia lịch theo blob store |
| Task bị blocked | Compact xung đột task migration/repair | Dừng/đổi lịch theo hướng dẫn; không chạy lặp |
| Blob store UI xanh nhưng upload lỗi | Status/metrics có thể không cập nhật reactive | Kiểm tra backend trực tiếp, nexus.log và quyền ghi |
| Soft quota vượt ngưỡng nhưng upload vẫn nhận | Soft quota chỉ cảnh báo, không chặn I/O | Mở rộng dung lượng hoặc xử lý capacity trước khi hết chỗ |
| Docker image theo digest không pull được | Manifest bị xóa khi không còn tag reference | Kiểm tra task Docker GC, digest inventory và retention |
| Docker layer vẫn chiếm chỗ | Layer còn được manifest/tag khác tham chiếu | Kiểm tra task unused manifests/images và reference |
| Một vài object báo lỗi xóa | IAM/permission, network hoặc provider transient error | Kiểm tra task log/provider audit và chạy theo runbook retry |
| Blob bị thiếu sau cleanup | Policy scope sai, bug hoặc tác động lifecycle ngoài Nexus | Dừng cleanup/compact, giữ backup và điều tra consistency |
| S3 task dùng thuộc tính cũ | Hướng dẫn Expiration Days trước 3.80 | Chuyển sang Blobs Older Than theo docs phiên bản |
| Task log không còn | Log retention đã hết hạn hoặc rotation | Export log sang observability trong mỗi maintenance cycle |

Không sửa/xóa file blob thủ công trong thư mục hoặc bucket để giải quyết lỗi. Blob store lưu tên/path đã được Nexus quản lý; thao tác ngoài Nexus có thể làm database và content mất đồng bộ.

## 15. Checklist trước và sau compact

### Trước khi schedule

- [ ] Nexus version/database/backend đã được xác định.
- [ ] Đã kiểm tra Sonatype cleanup advisory.
- [ ] Cleanup policy được preview theo từng repository.
- [ ] Owner/reviewer xác nhận các component dự kiến xóa.
- [ ] Backup database và blob storage đã kiểm tra.
- [ ] S3/Azure lifecycle, versioning và soft delete đã đối chiếu.
- [ ] Blobs Older Than đã được chọn theo recovery window.
- [ ] Docker digest/tag consumer đã được kiểm kê.
- [ ] Không có task migration/repair/backup xung đột.
- [ ] Maintenance window và điều kiện dừng đã rõ.

### Sau khi chạy

- [ ] Cleanup task hoàn tất và log được lưu.
- [ ] Cleanup unused asset blobs đã xử lý.
- [ ] Compact/GC được chạy theo backend.
- [ ] Blob count, used size, available space được đối chiếu.
- [ ] Provider-side GC/versioning được kiểm tra.
- [ ] Artifact quan trọng download thành công.
- [ ] Docker image/tag/digest cần giữ vẫn pull được.
- [ ] Không phát sinh missing blob hoặc consistency error.
- [ ] Lịch tiếp theo dựa trên số liệu thực tế.

## 16. Lab: lập lịch theo ba backend

### Điều kiện

- Nexus staging hoặc môi trường lab được phép.
- Có file-based blob store và hosted repository test.
- Nếu có thể, có S3/Azure blob store lab; không dùng bucket production.
- Có quyền xem Tasks, Blob Stores, Cleanup Policies và task logs.
- Có artifact test để đánh dấu xóa và artifact test cần giữ.

### Bước 1 — Inventory

Ghi version, database backend, store type, repository mapping, blob count, used size và lịch task hiện tại. Kiểm tra advisory và tài liệu release.

### Bước 2 — Tạo policy lab

Tạo cleanup policy có scope nhỏ, ví dụ chỉ component test cũ trong repository lab. Preview CSV, kiểm tra component được chọn và giữ artifact test mới.

### Bước 3 — Chạy cleanup service

Chạy cleanup trên repository lab. Xác minh component không còn được hiển thị và log cho thấy soft-delete. Kiểm tra dung lượng có thể chưa giảm.

### Bước 4 — Chạy cleanup unused asset blobs

Đợi task format-specific hoặc chạy theo lịch đã chọn. Ghi số asset được xử lý và log.

### Bước 5 — Chạy Compact

Với file store, chạy Admin - Compact blob store cho đúng store lab. Ghi Blobs Older Than nếu phiên bản hỗ trợ. Đối chiếu filesystem trước/sau.

Với S3 lab trên Nexus 3.80+, xác nhận task dùng Blobs Older Than và quan sát bucket behavior. Với Azure lab, theo dõi blob deletion state và Azure-side GC thay vì yêu cầu storage giảm tức thì.

### Bước 6 — Kiểm thử Docker nếu có

Tạo image test có nhiều tag/layer dùng chung; bỏ một tag, giữ một tag khác và giữ một digest consumer. Chạy task ở môi trường lab và xác minh image còn tham chiếu vẫn pull được theo tag/digest.

### Bước 7 — Ghi nhận kết quả

| Trường | File | S3 | Azure | Docker |
|---|---|---|---|---|
| Nexus version | | | | |
| Blob store ID | | | | |
| Cleanup policy | | | | |
| Soft-delete count | | | | |
| Blobs Older Than | | | | |
| Compact task result | | | | |
| Provider GC result | N/A | | | |
| Used size before/after | | | | |
| Kept artifact test | | | | |
| Deleted artifact test | | | | |
| Errors/warnings | | | | |

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao Cleanup Policy hoàn tất nhưng ổ đĩa vẫn không có thêm dung lượng?

*Gợi ý:* Cleanup chủ yếu đánh dấu component soft-deleted. Compact hoặc provider GC mới xử lý hard-delete.

**Câu 2.** Task Compact có vai trò gì với file-based blob store?

*Gợi ý:* Hard-delete blob soft-deleted đủ điều kiện để trả dung lượng filesystem.

**Câu 3.** S3 từ Nexus 3.80 dùng thuộc tính nào thay cho Expiration Days cũ?

*Gợi ý:* Blobs Older Than của Admin - Compact blob store task.

**Câu 4.** Vì sao Azure storage có thể giảm dung lượng muộn hơn thời điểm Compact hoàn tất?

*Gợi ý:* Compact yêu cầu Azure đánh dấu xóa; Azure-side garbage collection và soft-delete retention quyết định thời điểm hard-delete.

**Câu 5.** Tại sao Docker garbage collection phải kiểm tra digest ngoài tag?

*Gợi ý:* Manifest request theo digest không chứa tag reference; manifest không có tag có thể bị task dọn dù consumer vẫn truy cập bằng digest.

**Câu 6.** Cleanup Preview có phải audit đầy đủ không?

*Gợi ý:* Không. Đó là snapshot tại một thời điểm; thay đổi component trước khi task chạy có thể làm kết quả khác.

**Câu 7.** Có thể chạy Compact đồng thời với Change repository blob store task không?

*Gợi ý:* Không nên. Đây là các thao tác cùng tác động blob store; Sonatype cảnh báo conflict có thể làm task thất bại hoặc bị block.

**Câu 8.** Soft quota có chặn upload khi vượt ngưỡng không?

*Gợi ý:* Không. Nó cảnh báo dung lượng; operator vẫn phải mở rộng hoặc xử lý storage capacity.

### Ghi nhớ cuối bài

Lập lịch theo đúng **chu trình và backend**: cleanup policy đánh dấu dữ liệu; cleanup unused asset blobs xử lý asset mồ côi; Compact hoặc provider garbage collection thu hồi dung lượng vật lý. File store cần Compact để hard-delete; S3 từ Nexus 3.80 dùng Blobs Older Than trong Compact task; Azure cần tính tới Azure-side GC; Docker cần dọn upload, tag, manifest và layer theo đúng thứ tự. Preview, backup, kiểm tra advisory, tránh task xung đột, đọc task log và xác minh download sau mỗi lần chạy. Không xóa file blob thủ công và không coi status Completed là bằng chứng duy nhất cho việc dung lượng đã được giải phóng an toàn.

## 18. Tài liệu tham khảo

1. [Sonatype – Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): soft delete, Compact, Blobs Older Than, S3 và Azure behavior, Docker cleanup.
2. [Sonatype – Tasks](https://help.sonatype.com/en/tasks.html): task types, schedule, cleanup service, unused asset blobs, compact và task logs.
3. [Sonatype – Blob Stores](https://help.sonatype.com/en/blob-stores.html): blob store type/status, soft quota, file store, S3/Azure và storage management.
4. [Sonatype – Storage Guide](https://help.sonatype.com/en/storage-guide.html): quan hệ repository/blob store, binary storage và lưu ý không sửa nội dung blob ngoài Nexus.
5. [Sonatype – Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html): migration task và xung đột với Compact/repair.
6. [Sonatype – Critical Cleanup Policy Bug Advisory](https://help.sonatype.com/en/critical-cleanup-policy-bug-advisory.html): phạm vi bug cleanup cũ, database và biện pháp phòng ngừa.
7. [Sonatype – Nexus Repository 3.80.0 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-80-0-release-notes.html): thay đổi cleanup S3 và Blobs Older Than.
8. [Sonatype – Nexus Repository 3.88.0–3.88.2 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-88-0-release-notes.html): Compact tasks chạy đồng thời trên blob stores khác nhau.
9. [Sonatype – AWS Simple Storage Service (S3)](https://help.sonatype.com/en/aws-simple-storage-service--s3-.html): cấu hình S3 blob store và thay đổi Expiration Days.
