# Tránh chạy tác vụ bảo trì nặng vào thời điểm tải cao

## 1. Bài toán vận hành

Một Nexus Repository instance phục vụ hàng trăm pipeline trong giờ làm việc. Developer tải dependency, CI publish package, proxy repository lấy dữ liệu từ upstream và Docker registry phân phối image. Đội vận hành đồng thời cần chạy cleanup, compact blob store, rebuild search index, backup database và các tác vụ sửa chữa.

Nếu các tác vụ này chạy đồng thời vào giờ build cao điểm, chúng có thể tranh chấp CPU, memory, disk I/O, database connection, network bandwidth và object storage API quota. Hậu quả có thể là dependency resolution chậm, upload timeout, queue tăng, proxy auto-block do upstream timeout, hoặc tác vụ bảo trì kéo dài hơn dự kiến.

Đội vận hành cần xác định:
- Tác vụ nào tiêu thụ nhiều tài nguyên?
- Tác vụ nào chỉ cần chạy theo sự kiện hoặc khi có lỗi?
- Có thể chạy hai compact task đồng thời không?
- Backup database và blob store cần phối hợp thế nào?
- Khi nào nên rebuild repository search index?
- Vì sao không chạy reconcile component database từ blob store theo lịch định kỳ?
- Làm sao xác định maintenance window phù hợp với traffic thực tế?
- Khi latency tăng hoặc disk queue cao, nên hoãn, dừng hay để tác vụ chạy tiếp?
- Làm sao xác minh task thành công mà không chỉ nhìn status Success?

Bài tập trung vào nguyên tắc **xếp lịch bảo trì theo mức độ tác động và tải thực tế**. Một lịch tốt tách task thường kỳ khỏi repair task, tránh chồng nhiều tác vụ I/O/database nặng, có giới hạn đồng thời theo Nexus version/backend, theo dõi trước-trong-sau maintenance và chuẩn bị điều kiện dừng/rollback.

Bài thuộc chương **Hiệu năng** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Đề bài trực tiếp là **tránh chạy tác vụ bảo trì nặng vào thời điểm tải cao**.

Sau bài này, bạn có thể:
1. Nhận diện nguồn tranh chấp tài nguyên khi Nexus chạy maintenance tasks.
2. Phân biệt routine cleanup, compaction, backup, indexing và repair tasks.
3. Đặt maintenance window dựa trên request rate, latency, CPU, memory, disk và database.
4. Không chạy repair task định kỳ nếu không có điều kiện phục hồi cụ thể.
5. Lập lịch cleanup và compact blob store theo từng blob store.
6. Kiểm tra concurrency constraint theo Nexus version và repository format.
7. Phối hợp backup database và blob store để giảm sai khác khi restore.
8. Xử lý H2 backup task có thời gian tạm ngưng database writes.
9. Theo dõi task queue, task log và SLO trong maintenance.
10. Thiết kế runbook hoãn, dừng và phục hồi task an toàn.

> Endpoint, task name, concurrency behavior và UI phụ thuộc Nexus Repository version, edition, database và blob store backend. Tài liệu Sonatype hiện hành được tham khảo ngày 30/11/2026. Ví dụ maintenance window và ngưỡng cảnh báo trong bài là mẫu để xây dựng theo SLO nội bộ, không phải giá trị mặc định của Sonatype.

## 2. Vì sao maintenance tasks ảnh hưởng hiệu năng?

### 2.1. Nexus có nhiều loại tải cùng sử dụng tài nguyên

Trong thời gian bình thường, Nexus xử lý đồng thời:
- Request metadata và dependency từ Maven/npm/NuGet/PyPI.
- Pull manifest, layer và image từ Docker registry.
- Upload artifact từ CI.
- Proxy fetch và cache dữ liệu từ upstream.
- Search, Browse và REST API.
- Cleanup, compaction và metadata/index operations.
- Backup và telemetry.

Các công việc dùng chung CPU, heap, garbage collector, thread pool, database, filesystem, network và blob store. Một task có thể không tạo nhiều HTTP request nhưng vẫn tiêu thụ I/O hoặc database resources đáng kể.

### 2.2. Những điểm tranh chấp thường gặp

| Tài nguyên | Tác vụ có thể gây tải | Dấu hiệu |
| --- | --- | --- |
| CPU | Search index rebuild, checksum/metadata processing, compression | CPU cao, request latency tăng |
| Heap/memory | Indexing, nhiều task song song, request burst | GC pause, heap pressure, OOM |
| Disk I/O | Compact blob store, cleanup, backup, index rebuild | I/O wait, queue depth, storage latency |
| Database | Component/asset metadata operations, backup, reconciliation | Query latency, connection saturation, lock/wait |
| Network | Backup ra remote storage, blob access, proxy fetch | Throughput tăng, timeout hoặc packet loss |
| Object storage API | S3/Azure compaction, backup, restore | Throttling, 429/5xx, request latency |
| Thread pool | Nhiều request cộng maintenance worker | Queueing, rejected/slow requests |

Một task nặng không nhất thiết làm CPU lên cao. Với storage latency, Nexus có thể chậm dù CPU còn thấp vì worker đang đợi disk hoặc object store.

### 2.3. Tác động không chỉ xuất hiện trên Nexus

Khi Nexus phản hồi chậm, hệ thống downstream có thể khuếch đại tải:
- Nhiều pipeline retry cùng dependency.
- Build job bị kéo dài và chiếm runner lâu hơn.
- Upstream bị nhận nhiều request lặp.
- Proxy auto-block nếu remote không reachable.
- Developer tăng số lần refresh hoặc retry.
- CI queue tăng vì job không kết thúc.

Vì vậy, maintenance planning cần xem cả Nexus SLO lẫn build queue, upstream rate limit và thời gian phát hành.

## 3. Phân loại task trước khi lập lịch

### 3.1. Routine maintenance

Đây là những tác vụ có thể được lập lịch sau khi hiểu policy và tải:
- Cleanup repositories using their associated policies.
- Cleanup unused asset blobs theo format/repository.
- Compact blob store.
- Các tác vụ metadata định kỳ được format yêu cầu.
- Backup theo chiến lược backup đã được kiểm thử.

Không phải tất cả đều phải chạy mỗi ngày. Tần suất phụ thuộc repository growth, retention, I/O capacity, database và yêu cầu phục hồi.

### 3.2. Repair tasks

Repair task giải quyết sự cố hoặc trạng thái không nhất quán. Không dùng chúng như lịch bảo trì thông thường chỉ vì task xuất hiện trong danh sách.

Ví dụ:
- Repair - Rebuild repository search: rebuild index tìm kiếm cho repository; tác vụ có thể kéo dài. Nếu bị cancel, search index có thể mới chỉ được rebuild một phần.
- Repair - Rebuild repository browse: tái tạo dữ liệu browse tree từ database.
- Repair - Recalculate blob store storage: tác vụ chạy lâu để sửa số liệu storage size không chính xác; Sonatype khuyến nghị dùng thận trọng.
- Repair - Reconcile component database from blob store: phục hồi component metadata bị mất từ blob store trong tình huống recovery; không chạy trong hoạt động bình thường.
- Rebuild metadata của format: chỉ dùng khi metadata tương ứng bị hỏng hoặc có điều kiện phục hồi cụ thể.

Nguồn: [Sonatype Tasks](https://help.sonatype.com/en/tasks.html).

### 3.3. Không schedule repair task để “phòng ngừa”

Ví dụ, không nên:
- Rebuild search index hằng đêm nếu index đang hoạt động bình thường.
- Reconcile component DB mỗi tuần.
- Recalculate blob storage size mỗi giờ.
- Clear proxy cache theo lịch để làm cache “sạch”.
- Chạy nhiều repair tasks cùng lúc mà chưa xác định dependency.

Các tác vụ repair có thể làm tăng tải và khiến trạng thái cần phục hồi trở nên phức tạp hơn. Dùng đúng task cho đúng sự cố, giữ nguyên log và điều tra nguyên nhân trước.

### 3.4. Ma trận phân loại tham khảo

| Task/nhóm task | Mục tiêu | Lịch khuyến nghị về nguyên tắc | Mức tác động cần lưu ý |
| --- | --- | --- | --- |
| Cleanup policy | Soft-delete component đủ điều kiện | Theo retention và tốc độ tăng trưởng | Database/metadata |
| Cleanup unused asset blobs | Xử lý asset blob không còn cần | Theo format/task và cleanup workflow | Blob metadata/storage |
| Compact blob store | Hard-delete blob đã soft-delete | Sau cleanup, theo từng blob store | Disk/object storage I/O |
| H2 database backup task | Backup H2 database | Ngoài giờ cao điểm | Tạm dừng database writes trong lúc export |
| Backup DB/blob store khác | Tạo bản backup nhất quán | Theo RPO và dung lượng | I/O, network, storage |
| Rebuild search index | Phục hồi index | Chỉ khi cần repair | Có thể dài, ảnh hưởng search |
| Rebuild browse tree | Phục hồi browse data | Chỉ khi cần | Database/CPU |
| Recalculate blob store storage | Sửa số liệu storage size | Chỉ khi số liệu sai và cần sửa | Slow-running |
| Reconcile component DB from blob store | Phục hồi metadata sau restore | Recovery window có kiểm soát | Không chạy routine |
| Docker garbage collection | Dọn manifest/layer không dùng | Theo cleanup và format | Chỉ một task trên repository tại một thời điểm theo giới hạn hiện hành |

Đây là khung phân loại, không phải lịch schedule áp dụng cho mọi instance.

## 4. Xác định maintenance window

### 4.1. Đo tải trước khi chọn giờ

Thu thập ít nhất một chu kỳ workload đại diện:
- Request rate theo giờ/ngày.
- p50/p95/p99 response latency.
- Số upload/download đồng thời.
- CI job count và queue duration.
- Proxy outbound requests và upstream latency.
- CPU, heap, GC pause và thread usage.
- Disk latency, IOPS, throughput và queue depth.
- Database connections, query latency và storage usage.
- Blob store growth và object storage throttling.

Không chỉ nhìn dashboard tổng hợp. Phân tích riêng giờ chạy release, giờ developer bắt đầu làm việc, batch build ban đêm và ngày cuối sprint.

### 4.2. Chọn giờ theo tác động, không theo timezone tiện cho operator

Maintenance window nên là khoảng tải repository thấp nhất có thể xác định từ dữ liệu. Với tổ chức toàn cầu, giờ thấp điểm của một khu vực có thể là giờ cao điểm của khu vực khác.

Ví dụ:
- Pipeline build ở châu Á chạy cao điểm 08:00–11:00.
- Team châu Âu bắt đầu build khi châu Á gần kết thúc ngày.
- Nightly integration test chạy 23:00–02:00.
- Release deployment diễn ra cuối tuần.

Cần chọn window dựa trên toàn bộ workload, không giả định 02:00 là giờ thấp điểm.

### 4.3. Dành khoảng đệm

Đừng đặt cleanup, compaction, backup và index repair nối tiếp sát nhau nếu task trước có thể kéo dài vượt dự kiến. Tạo khoảng đệm để:
- Task kết thúc và storage queue ổn định.
- Xác minh log/status.
- Dừng lịch task tiếp theo nếu SLO đã xấu.
- Cho on-call xử lý trước khi bắt đầu job nặng khác.

### 4.4. Có maintenance calendar

Calendar nên gồm:
- Task name và repository/blob store scope.
- Frequency, start time và timezone.
- Estimated duration từ lịch sử.
- Resource class.
- Dependency/ordering.
- Owner/on-call.
- Change window và blackout windows.
- Điều kiện hoãn và điều kiện abort.
- Liên kết runbook, dashboard, backup reference.

Không chỉ dựa vào tên hiển thị của task; ghi task ID/configuration và Nexus version vì các version có thể thay đổi task behavior.

## 5. Lập lịch cleanup và compaction

### 5.1. Cleanup và compaction là hai giai đoạn

Cleanup Policy đánh dấu component/asset đủ điều kiện soft-delete. Compact blob store xử lý blob đã soft-delete để hard-delete và thu hồi dung lượng. Vì vậy, compaction cần được đặt lịch sau cleanup và có thời gian giữ đủ theo retention policy.

Nguồn: [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html).

### 5.2. Theo từng blob store

Một Nexus instance có thể có nhiều repository dùng chung một blob store. Compaction task được cấu hình cho blob store cụ thể. Tạo task cho đúng từng blob store cần cleanup; đừng nghĩ một task compact mặc nhiên xử lý mọi blob store.

Nexus documentation cũng lưu ý có nhiều blob store làm các query, cleanup và indexing tasks phân tán theo blob store, ảnh hưởng hiệu năng vận hành.

Nguồn: [Storage Guide](https://help.sonatype.com/en/storage-guide.html).

### 5.3. Không chồng compaction trên cùng resource nếu chưa xác minh support

Compaction tiêu thụ disk/object-storage I/O. Mặc định vận hành nên tránh cho hai compact task cùng tranh chấp một blob store hoặc storage backend nếu chưa kiểm tra version có hỗ trợ concurrency và đã đo tải.

Release notes Nexus 3.88.0–3.88.2 ghi nhận compact blob store tasks có thể chạy đồng thời trên các blob store khác nhau. Đây là khả năng có version cụ thể; không suy ra mọi Nexus version cho phép nhiều compact task đồng thời, và không có nghĩa hai task trên cùng blob store luôn an toàn.

Với Docker, chỉ một Docker garbage collection task có thể chạy tại một repository tại một thời điểm theo release notes hiện hành.

Nguồn: [Nexus Repository 3.88.0–3.88.2 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-88-0-release-notes.html).

### 5.4. Thiết kế thứ tự

Một chuỗi có kiểm soát:

~~~text
Preview cleanup policy
        |
        v
Cleanup repository components
        |
        v
Wait / verify soft-delete state
        |
        v
Compact blob store (eligible blobs only)
        |
        v
Check task log and storage metrics
        |
        v
Verify consumer downloads and SLO
~~~

Nếu cleanup policy chạy trong ngày, compaction có thể chạy ở maintenance window sau đó. Không cần ép cả hai vào một khung nếu Blobs Older Than hoặc backend retention yêu cầu chờ lâu hơn.

### 5.5. Đo trước và sau

Ghi:
- Component/asset count trước cleanup.
- Số component được policy chọn và soft-delete.
- Blob store used size trước/sau.
- Compact task duration và log.
- Storage backend bytes/requests.
- Repository request latency trong window.
- Số download lỗi hoặc timeout.

Dung lượng object storage có thể cập nhật trễ so với Nexus task; so sánh đúng metric và timestamp.

## 6. Backup không được làm lệch database và blob store

### 6.1. Database và repository data là hai phần của backup

Nexus lưu repository content trong blob stores và metadata/configuration trong database. Backup cần có cả hai. Sonatype khuyến nghị database và repository/blob store backups được thực hiện xấp xỉ cùng thời điểm để giảm khác biệt giữa trạng thái database và blob storage khi restore.

Nguồn: [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html).

### 6.2. Backup có thể cạnh tranh I/O

Backup file-based blob store lớn hoặc object storage có thể tạo throughput cao, đọc nhiều file và network traffic. Database export/backup cũng dùng CPU, disk và locks/snapshot resources. Nếu chạy cùng compaction hoặc search rebuild trong giờ cao điểm, tổng tải có thể tăng đáng kể.

Lập lịch:
1. Chọn window tải thấp.
2. Đo dung lượng và thời gian backup các lần trước.
3. Đồng bộ thời điểm database và blob store backup.
4. Tránh chạy với compaction/index rebuild nặng trừ khi backup architecture đã được kiểm chứng.
5. Xác minh backup xong và kiểm tra restore định kỳ.

### 6.3. H2 backup task có thể tạm dừng ghi

Với Nexus deployment dùng H2, Admin - Backup H2 Database task có thể tạm ngưng database writes trong lúc tạo backup. Sonatype khuyến nghị schedule ngoài giờ khi phù hợp. Một phương án khác là offline backup database files khi Nexus đã dừng; không copy database file đang thay đổi rồi coi là backup nhất quán.

Nguồn: [Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html).

### 6.4. Test restore là một phần của backup

Chỉ có file backup không đủ. Định kỳ:
- Restore database và blob store trong environment cô lập.
- Kiểm tra repository browse/search.
- Download component/asset đại diện.
- Xác minh checksum.
- Kiểm tra cấu hình, security realms và certificates theo quy trình.
- Ghi RPO/RTO thực tế.

Sonatype Infrastructure Best Practices khuyến nghị kiểm thử backup/recovery ít nhất hằng năm và quarterly là mức nên hướng tới.

Nguồn: [Infrastructure-based Best Practices](https://help.sonatype.com/en/infrastructure-based-best-practices.html).

## 7. Search/index tasks: chỉ rebuild khi cần

### 7.1. Rebuild search index có thể kéo dài

Repair - Rebuild repository search task kiểm tra component và asset thật trong repository để tái tạo search index. Task có thể mất thời gian với repository lớn. Nếu task bị cancel, index có thể chỉ mới được rebuild một phần.

Do đó:
- Không schedule rebuild hàng đêm khi search hoạt động bình thường.
- Xác định phạm vi repository cần repair.
- Thực hiện ngoài giờ cao điểm.
- Không chạy một loạt repository rebuild cùng lúc nếu chưa đo tải.
- Không cancel chỉ vì task mất thời gian mà chưa kiểm tra impact; nếu buộc dừng, chấp nhận cần đánh giá index state và kế hoạch chạy lại.

Nguồn: [Sonatype Tasks](https://help.sonatype.com/en/tasks.html).

### 7.2. Rebuild browse tree khác rebuild search index

Repair - Rebuild repository browse tạo lại browsing tree data từ database. Đây cũng là repair task; không dùng thay cho search index rebuild hoặc schedule định kỳ theo thói quen.

Xác định triệu chứng:
- Browse UI mất cấu trúc nhưng search vẫn hoạt động: xem browse task.
- Search không trả kết quả đúng: xem search/index condition.
- Artifact không resolve qua direct path: có thể không phải index issue.

Không dùng repair task để giải quyết mọi triệu chứng repository.

### 7.3. Recalculate blob store storage

Repair - Recalculate blob store storage là tác vụ slow-running dùng để sửa số liệu storage size không chính xác. Sonatype khuyến nghị dùng thận trọng.

Trước khi chạy:
1. Xác định metric sai và mức sai lệch.
2. Xác minh task áp dụng cho blob store nào.
3. Thu thập support data.
4. Chọn maintenance window.
5. Chạy một phạm vi có kiểm soát.
6. So kết quả với filesystem/object-storage provider.

Không chạy task này theo cron để “refresh” số liệu.

### 7.4. Reconcile component database from blob store là recovery task

Repair - Reconcile component database from blob store dùng để phục hồi component metadata bị mất từ blob store khi restore làm database và blob store không đồng bộ. Sonatype nói rõ không chạy task này trong hoạt động bình thường.

Đây không phải task tối ưu hiệu năng hoặc check định kỳ. Chạy sai thời điểm có thể thay đổi metadata lớn và gây tác động đáng kể tới database. Chỉ dùng theo runbook recovery/vendor guidance khi đã xác định database metadata cần phục hồi.

## 8. Đặt concurrency và thứ tự tác vụ

### 8.1. Không chạy mọi task cùng lúc

Một lịch sai thường gom tất cả công việc vào 01:00:
- Cleanup policy.
- Compact blob store.
- Search index rebuild.
- H2 backup.
- Docker garbage collection.
- Blob storage reconciliation.

Các task có thể cùng quét metadata hoặc đọc/ghi storage. Dù từng task riêng lẻ hoàn tất nhanh, chạy đồng thời có thể làm latency tăng và kéo dài toàn bộ maintenance window.

### 8.2. Nhóm task theo resource

| Resource class | Task ví dụ | Lưu ý |
| --- | --- | --- |
| Database/metadata write | Cleanup, metadata repair, H2 backup | Theo dõi DB latency và write availability |
| Blob store I/O | Compact, blob cleanup, backup | Không chồng trên cùng backend nếu chưa kiểm chứng |
| Search/index CPU + I/O | Rebuild search/browse | Chạy riêng, ngoài giờ cao điểm |
| Object storage/API | S3/Azure backup/compact | Theo dõi throttling và request latency |
| Docker registry maintenance | Docker garbage collection | Tôn trọng giới hạn một task/repository |
| Recovery/repair | Reconcile database from blob store | Change window riêng, không routine |

### 8.3. Giới hạn đồng thời ban đầu

Một nguyên tắc triển khai an toàn là bắt đầu với:
- Một task I/O nặng trên mỗi storage backend.
- Một repair/index rebuild trên mỗi instance trừ khi có test chứng minh khả năng chạy đồng thời.
- Không chạy database repair cùng backup.
- Không chạy compaction khi đang migration/restore/repair trên cùng blob store.
- Không chạy nhiều Docker GC cho cùng repository.
- Chỉ tăng concurrency sau benchmark trên staging hoặc maintenance rehearsal.

Đây là baseline vận hành thận trọng, không phải giới hạn sản phẩm bắt buộc. Các khả năng concurrency có thể thay đổi theo release.

### 8.4. Dependency giữa task

Thứ tự phổ biến:
- Cleanup policy trước compact.
- Component metadata repair trước index rebuild nếu repair làm thay đổi metadata và vendor runbook yêu cầu.
- Backup database và blob store theo một kế hoạch đồng bộ.
- Không compact trước khi backup/recovery window yêu cầu giữ soft-deleted blobs kết thúc.
- Chỉ chạy validation sau khi task trước hoàn tất và dữ liệu ổn định.

Với task repair, thứ tự cần dựa trên triệu chứng và hướng dẫn của Sonatype, không áp dụng một chuỗi cố định cho mọi lỗi.

## 9. Performance baseline và điều kiện hoãn

### 9.1. Baseline cần ghi

Trước maintenance, chụp:
- HTTP request rate và p95/p99 latency.
- Số request 4xx/5xx và timeout.
- CI queue và build duration.
- CPU/memory/heap/GC pause.
- Thread pool/connection pool.
- Database latency/connections.
- Disk IOPS, throughput, latency và queue.
- Blob store used size.
- Object storage requests/throttling.
- Proxy outbound requests và remote latency.

### 9.2. Điều kiện không bắt đầu task nặng

Hoãn maintenance khi:
- Nexus đang có incident hoặc degradation.
- CI backlog đang cao bất thường.
- Upstream quan trọng đang lỗi.
- Disk space quá sát capacity hoặc I/O latency đã cao.
- Database connection pool gần bão hòa.
- Blob store đang unhealthy.
- Backup gần nhất chưa xác minh được.
- Có migration, upgrade, restore hoặc repair khác đang chạy.
- Không có on-call/owner cho change.

### 9.3. Điều kiện tạm dừng hoặc rollback

Trong quá trình chạy, đánh giá:
- p95/p99 vượt SLO trong nhiều cửa sổ liên tiếp.
- 5xx/timeout tăng vượt error budget.
- Disk latency/queue tăng đến mức request bị ảnh hưởng.
- Heap/GC hoặc thread saturation.
- Database lock/wait kéo dài.
- Object storage throttling.
- Task log có lỗi lặp hoặc tiến độ không thay đổi.

Không đặt ngưỡng số tùy tiện. Dùng SLO, baseline và capacity plan của instance. Với task không thể cancel an toàn hoặc cancel gây index partial, cần tham khảo semantics của task trước khi quyết định dừng.

## 10. Lập lịch mẫu

### 10.1. Mô hình theo workload

| Nhóm workload | Cửa sổ gợi ý | Lý do |
| --- | --- | --- |
| Cleanup policy | Cửa sổ tải thấp, theo retention | Giảm metadata load khi ít build |
| Compact blob store | Sau cleanup và khi blob đủ tuổi | Hạn chế I/O cạnh tranh |
| Backup DB/blob store | Maintenance window riêng, phối hợp gần nhau | Bảo đảm nhất quán và giảm contention |
| Search/browse repair | Khi có triệu chứng, window riêng | Repair task có thể kéo dài |
| Recalculate storage metrics | Khi phát hiện số liệu sai | Slow-running |
| Reconcile component DB | Recovery window có approval | Chỉ dùng khi DB/blob metadata lệch |
| Docker garbage collection | Sau cleanup policy, ít Docker pulls | Tránh contention ở registry |

### 10.2. Lịch tuần minh họa

Giả sử tải thấp vào khoảng 01:00–05:00 UTC và release freeze từ thứ Năm:
- Hằng ngày: thu metrics/logs; task cleanup nhẹ nếu policy và growth yêu cầu.
- Một hoặc hai window trong tuần: compact blob store theo backend và age criteria.
- Cuối tuần: backup theo RPO/RTO, đồng bộ DB/blob store.
- Khi có sự cố: repair task được change riêng, không thêm vào lịch thường kỳ.
- Trước release peak: freeze maintenance nặng và xác minh storage capacity.

Các mốc chỉ là ví dụ. Chọn thời gian theo telemetry thật, timezone của toàn bộ consumer và thời hạn retention.

### 10.3. Tránh backup và compaction chồng nhau

Backup đọc blob store trong khi compaction có thể xóa blob đủ điều kiện. Nếu backup và compaction chạy đồng thời, kết quả phụ thuộc kiến trúc backup, snapshot consistency và backend.

Lập lịch tuần tự để:
1. Chốt trạng thái cleanup/retention.
2. Hoàn tất backup theo chiến lược nhất quán.
3. Thực hiện compaction theo policy và backup window đã thiết kế.
4. Kiểm tra restore assumptions.

Nếu kiến trúc backup dùng snapshot phối hợp/quiesce được hỗ trợ, tài liệu hóa rõ và test trước.

## 11. Sizing và kiến trúc hỗ trợ hiệu năng

### 11.1. Storage latency quan trọng

Sonatype khuyến nghị dùng storage nhanh, hiệu năng cao cho sonatype-work directory; blob stores có thể nằm trên network hoặc object storage chậm hơn tùy workload. Vị trí blob store nên có latency thấp nhất có thể cho nhu cầu của instance.

Đừng coi dung lượng trống là chỉ số storage duy nhất. Một volume đủ dung lượng nhưng latency cao có thể làm cleanup/index/upload chậm.

Nguồn: [Infrastructure-based Best Practices](https://help.sonatype.com/en/infrastructure-based-best-practices.html), [Storage Guide](https://help.sonatype.com/en/storage-guide.html).

### 11.2. Không tạo quá nhiều blob store tùy tiện

Storage Guide lưu ý số lượng blob store lớn ảnh hưởng hiệu năng vì query, cleanup và indexing tasks có phạm vi theo blob store. Thiết kế blob store cần cân bằng:
- Separation theo retention/security.
- Backend performance/cost.
- Số lượng repository.
- Task scheduling.
- Backup/restore complexity.
- Growth và quota.

Không tạo blob store mới cho từng repository nhỏ nếu không có lý do vận hành rõ.

### 11.3. Scale read traffic bằng proxy nodes

Nếu read load lớn, kiến trúc proxy nodes có thể offload read requests khỏi primary. Load balancer phân phối traffic tới proxy nodes; repository structure tương ứng cần được duy trì.

Proxy node mới có cache trống nên cache miss tăng trong giai đoạn warm-up. Việc thêm node không tự động làm latency giảm ngay. Có phương án clone proxy node đã warm qua backup/restore hoặc VM/storage snapshot, nhưng cloud blob store cần bucket riêng và cấu hình override phù hợp để hai instance không cùng dùng một bucket ngoài thiết kế.

Nguồn: [Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html).

### 11.4. Tách workload theo vai trò

Tùy kiến trúc, cân nhắc:
- Primary xử lý hosted writes/administration.
- Proxy nodes nhận read-heavy traffic.
- Reverse proxy/load balancer xử lý TLS termination và phân phối request.
- Blob store đặt ở backend có latency phù hợp.
- Prometheus/log platform thu thập metrics ngoài giờ maintenance.

Không áp dụng kiến trúc phân tán nếu chưa có backup/restore, repository consistency và failover design đã được kiểm chứng.

## 12. Troubleshooting khi maintenance ảnh hưởng hiệu năng

| Triệu chứng | Khả năng | Cách xác minh và xử lý |
| --- | --- | --- |
| Build chậm đúng giờ cleanup | Cleanup tạo database/metadata load | Đối chiếu task start, repository latency và DB metrics |
| Download chậm trong compaction | Blob store I/O contention | Kiểm tra disk/object latency, giảm concurrent task |
| Search chậm sau khi cancel rebuild | Index có thể chỉ rebuild một phần | Kiểm tra search/browse và lên kế hoạch rebuild hoàn chỉnh |
| Backup H2 làm upload tạm dừng | Database writes tạm suspend | Chuyển task sang off-hours, kiểm tra H2 task log |
| Compact task kéo dài | Blob store lớn hoặc backend throttle | Kiểm tra task log, IOPS, object storage API |
| Search index rebuild chạy mãi | Dataset lớn hoặc storage/CPU chậm | Kiểm tra progress/log, không tạo thêm rebuild cùng repository |
| Component database mất metadata | Inconsistent restore hoặc data issue | Dùng recovery runbook; không schedule reconcile thường kỳ |
| Storage size metric sai | Blob store metrics stale/inaccurate | Cân nhắc recalculate task có kiểm soát |
| Docker GC không bắt đầu | Task khác đang chạy trên repository | Xác minh chỉ một GC task/repository |
| Hai compact task gây queue | Version/backend không hỗ trợ concurrency đó | Giảm concurrency, xem release notes |
| Nexus vẫn chậm sau task success | Disk queue, GC hoặc request backlog chưa hồi phục | Theo dõi metric sau task; không kết luận chỉ từ task state |
| Disk usage không giảm | Soft delete chưa compact hoặc backend retention | Kiểm tra cleanup state, Blobs Older Than, storage provider |
| Proxy auto-block trong maintenance | Upstream/network hoặc worker contention | Phân biệt remote failure với Nexus resource pressure |
| Task bị cancel để giảm tải nhưng lỗi phụ | Task không hỗ trợ cancel sạch; index partial | Đọc task semantics và chạy repair theo hướng dẫn |

### 12.1. Runbook xử lý task gây degradation

1. Xác định task ID, type, repository/blob store scope, start time và owner.
2. So sánh latency/throughput trước và sau thời điểm task bắt đầu.
3. Kiểm tra CPU, heap/GC, database, disk và object storage.
4. Kiểm tra request.log, nexus.log và task log.
5. Xác định task có thể cancel an toàn không theo tài liệu task.
6. Nếu task không cần thiết và có thể hoãn, dừng/hoãn theo change procedure.
7. Không bắt đầu thêm repair/compact task để “chữa” task đang chậm.
8. Xác minh Nexus SLO và CI queue hồi phục.
9. Ghi incident timeline, task state và dữ liệu bị ảnh hưởng.
10. Điều chỉnh maintenance calendar/concurrency sau postmortem.

### 12.2. Sau task bị lỗi hoặc cancel

- Search index rebuild bị cancel có thể để index partial; xác minh search behavior.
- Backup lỗi phải được đánh dấu unusable cho đến khi xác minh file và thử restore.
- Compaction lỗi cần xem task log và blob store health trước khi chạy lại.
- Repair/reconcile không chạy lại mù quáng; lưu output và yêu cầu support nếu dữ liệu không nhất quán.
- Nếu database/blob store có dấu hiệu lệch, ngừng các maintenance task khác cho đến khi có kế hoạch recovery.

## 13. Bài thực hành: xây maintenance calendar và chạy rehearsal

### 13.1. Bối cảnh lab

Một Nexus lab có:
- Maven hosted/proxy/group.
- npm proxy.
- Docker hosted/proxy.
- Hai blob store với backend khác nhau.
- Prometheus/Grafana và access tới task logs.
- Database phù hợp với deployment.

Có lịch build giả lập và một maintenance window thấp điểm.

### 13.2. Phần A — Xây baseline

1. Thu thập request rate và p95/p99 latency qua một chu kỳ workload.
2. Ghi CPU, memory, GC, database latency/connections.
3. Ghi disk latency/IOPS và blob store size.
4. Ghi CI queue và upstream traffic.
5. Xác định các khoảng cao điểm/thấp điểm.
6. Đặt SLO và ngưỡng hoãn maintenance.

### 13.3. Phần B — Phân loại task

Lập inventory task:
- Cleanup policy.
- Cleanup unused asset blobs.
- Compact blob store.
- Backup database/blob store.
- Rebuild search/browse index.
- Recalculate blob store storage.
- Reconcile component DB.
- Docker garbage collection.

Gán mỗi task vào routine, conditional repair hoặc recovery-only. Ghi impact, owner, scope, dependency và concurrency rule.

### 13.4. Phần C — Rehearsal cleanup/compact

1. Tạo artifact lab đủ tuổi và policy match.
2. Preview trước khi cleanup.
3. Chạy cleanup trong window giả lập thấp điểm.
4. Xác minh soft-delete.
5. Đợi Blobs Older Than nếu cấu hình.
6. Chạy compact blob store phù hợp.
7. Theo dõi disk I/O, task duration và consumer latency.
8. So dung lượng trước/sau.

### 13.5. Phần D — Backup window

1. Xác định database type.
2. Với H2, đọc tác động write suspension và chọn window riêng.
3. Phối hợp database backup và blob store backup gần cùng thời điểm theo backup plan.
4. Không chồng compaction trong rehearsal ban đầu.
5. Kiểm tra backup artifact và metadata.
6. Restore vào environment cô lập.
7. Download component và verify checksum.

### 13.6. Phần E — Repair task tabletop

Không cần cố ý làm hỏng index/database production. Trong lab hoặc tabletop:
- Phân tích khi nào rebuild search index được phép.
- Mô phỏng task bị cancel và kế hoạch xác minh partial index.
- Xác định điều kiện duy nhất cho phép reconcile component database.
- Viết change approval và backup requirement cho repair.
- Chỉ ra task nào tuyệt đối không đưa vào daily cron.

### 13.7. Phần F — Đánh giá concurrency

1. Xem Nexus version và release notes.
2. Kiểm tra compact concurrency theo blob store.
3. Xác nhận chỉ một Docker GC task/repository.
4. Đo một task nặng riêng lẻ.
5. Chỉ thử concurrency ở staging/lab.
6. So latency, I/O, DB và task duration.
7. Chọn mức đồng thời có SLO còn đảm bảo.

### 13.8. Phiếu bằng chứng

~~~text
Nexus version/edition/deployment:
Database type:
Blob store names/types:
Repository scope:
Peak traffic window:
Maintenance window/timezone:
Baseline request rate:
Baseline p95/p99:
CPU/heap/GC:
DB latency/connections:
Disk latency/IOPS:
Object storage metrics:
Task inventory:
Routine tasks:
Conditional repair tasks:
Recovery-only tasks:
Concurrency limits:
Cleanup policy result:
Compact task result:
Backup start/end:
Database/blob backup references:
Restore verification:
SLO before/during/after:
Task errors/cancel decisions:
Revised calendar:
Owner/on-call:
Reviewer:
~~~

### 13.9. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Baseline tải | Có request, latency, CPU, DB, disk và CI queue |
| Maintenance window | Dựa dữ liệu và timezone consumer |
| Task classification | Routine/repair/recovery-only rõ ràng |
| Cleanup/compact | Có thứ tự và blob store scope |
| Concurrency | Có version-specific evidence |
| Backup | Database/blob store coordinated |
| H2 | Write suspension được đưa vào lịch nếu dùng H2 |
| Search repair | Không chạy định kỳ khi không cần |
| Reconcile | Chỉ dùng trong recovery |
| Docker GC | Một task/repository tại một thời điểm |
| SLO guardrail | Có điều kiện hoãn/dừng |
| Observability | Có task log, metrics và dashboard |
| Restore test | Có evidence tải artifact và checksum |
| Runbook | Có owner, stop/abort và escalation |
| Calendar | Có lịch, dependency và change blackout |

## 14. Câu hỏi tự đánh giá

1. Vì sao maintenance task có thể làm dependency resolution chậm?
2. Những tài nguyên nào thường tranh chấp khi compact blob store?
3. Cleanup Policy và Compact blob store khác nhau thế nào về tác động?
4. Vì sao phải xác định đúng blob store trước khi tạo compact task?
5. Rebuild search index có nên chạy hằng đêm không? Vì sao?
6. Nếu rebuild search bị cancel, trạng thái index có thể ra sao?
7. Reconcile component database from blob store được dùng trong trường hợp nào?
8. Vì sao không schedule reconcile như routine maintenance?
9. H2 backup task có thể ảnh hưởng database writes thế nào?
10. Database và blob store backup cần phối hợp thời điểm ra sao?
11. Vì sao hai compact task đồng thời có thể phụ thuộc Nexus version?
12. Docker garbage collection có giới hạn concurrency nào theo repository?
13. Vì sao proxy node mới làm cache miss tăng tạm thời?
14. Dữ liệu nào cần dùng để chọn maintenance window?
15. Những điều kiện nào khiến on-call nên hoãn hoặc tạm dừng maintenance?

**Tiêu chí hoàn thành:** người học phân loại đúng routine/repair/recovery tasks, lập maintenance window dựa trên telemetry và SLO, xếp lịch cleanup–compact–backup theo dependency, tôn trọng concurrency theo version/backend, tránh chạy repair task định kỳ, và chứng minh hệ thống vẫn phục vụ trong maintenance rehearsal bằng metrics, logs, task output cùng restore evidence.
