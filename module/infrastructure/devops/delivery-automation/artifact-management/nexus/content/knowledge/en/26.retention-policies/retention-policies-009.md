# Theo dõi kết quả tác vụ và tốc độ tăng dung lượng

## 1. Vì sao phải theo dõi cả task lẫn dung lượng?

Nexus Repository vận hành nhiều tác vụ nền: cleanup component theo policy, dọn blob không còn được tham chiếu, compact blob store, backup database, rebuild index và bảo trì repository. Một task hiển thị đã chạy không đồng nghĩa dung lượng đã giảm; task báo thành công cũng không chứng minh policy đang chọn đúng artifact cần giữ/xóa.

Ví dụ, Cleanup Policy đánh dấu component cũ để xóa mềm. Component biến mất khỏi Browse/Search nhưng blob vẫn nằm trên storage. Task compact blob store mới giải phóng dữ liệu vật lý theo cơ chế lưu trữ. Nếu chỉ theo dõi kết quả task cleanup đầu tiên, đội vận hành có thể kết luận sai rằng đã thu hồi dung lượng.

Bài học thuộc chương **Chính sách lưu giữ** của module vận hành Sonatype Nexus Repository. Mục tiêu là xây dựng quy trình quan sát task, đánh giá cleanup, theo dõi xu hướng dung lượng và phát hiện sớm rủi ro đầy storage.

Sau bài này, bạn có thể:

1. Đọc trạng thái, lịch chạy, lần chạy gần nhất và kết quả task.
2. Phân biệt cleanup policy, soft delete, unused-asset cleanup và compact blob store.
3. Đối chiếu số component/blob với Used Size và Available Space.
4. Tính tốc độ tăng dung lượng, dự báo thời gian còn lại và xác định repository gây tăng.
5. Phát hiện task chạy chồng lấn, thất bại lặp lại hoặc không tạo ra kết quả mong đợi.
6. Xác minh policy preview trước khi bật cleanup production.
7. Thiết kế dashboard, alert, báo cáo và runbook theo từng blob store.
8. Xác định khi nào cần tăng capacity, điều chỉnh retention hoặc chuyển repository sang storage khác.

> **Nguyên tắc:** Theo dõi toàn bộ chuỗi từ policy → component soft delete → unused asset cleanup → blob compaction → số liệu storage. Không coi “component đã biến mất khỏi UI” là bằng chứng dung lượng vật lý đã được thu hồi.

## 2. Mô hình lifecycle của cleanup và storage

Nexus lưu file artifact trong blob store. Repository và component metadata tham chiếu tới blobs. Cleanup policy quyết định component nào phù hợp tiêu chí loại bỏ; task cleanup đánh dấu xóa mềm để Nexus không còn phục vụ component trong repository. Các task tiếp theo xử lý asset/blob không còn được dùng và compact blob store để thu hồi storage.

~~~mermaid
flowchart TD
  A["Component / asset được publish hoặc cache"] --> B["Cleanup Policy criteria"]
  B --> C["Admin - Cleanup repositories"]
  C --> D["Soft-deleted components"]
  D --> E["Admin - Cleanup unused asset blobs"]
  E --> F["Orphaned / unused blobs"]
  F --> G["Admin - Compact blob store"]
  G --> H["Blob bytes được hard-delete / reclaim"]
  H --> I["Đo lại Used Size / Available Space"]
  I --> J["Dashboard và capacity forecast"]
~~~

| Giai đoạn | Tác động metadata | Tác động dung lượng |
|---|---|---|
| Cleanup Policy preview | Chỉ ước lượng thành phần khớp điều kiện | Không thay đổi storage |
| Cleanup repositories | Đánh dấu component xóa mềm | Thường chưa giảm blob bytes |
| Cleanup unused asset blobs | Đánh dấu asset/blob không còn cần | Có thể chưa giải phóng vật lý ngay |
| Compact blob store | Xóa vĩnh viễn blob đủ điều kiện | Thu hồi dung lượng theo backend |
| Storage backend garbage collection | Xử lý phần còn lại tùy object-store policy | Có thể trễ thêm sau task Nexus |

Nexus cho phép phục hồi một số component trong giai đoạn soft-delete trước khi compact. Sau khi compact hard-delete đã xảy ra, không giả định UI có thể khôi phục; cần backup/restore hoặc nguồn upstream khác.

## 3. Đọc Task Monitor đúng cách

Trong Settings → System → Tasks, bảng task hiển thị các trường vận hành quan trọng:

| Trường | Ý nghĩa | Cách dùng |
|---|---|---|
| Name | Tên task hiển thị trong UI/log | Đối chiếu runbook và owner |
| Type | Loại task | Nhóm theo cleanup, backup, index, maintenance |
| Status | Disabled, waiting, running hoặc progress hiện tại | Phát hiện task chưa chạy, đang chạy quá lâu |
| Schedule | Lịch được cấu hình | Kiểm tra frequency/CRON thực tế |
| Next run | Thời điểm dự kiến chạy tiếp | Kiểm tra lịch có bị bỏ lỡ |
| Last run | Thời điểm chạy gần nhất | Theo dõi freshness |
| Last result | Kết quả lần chạy gần nhất | Phát hiện failure và xu hướng lỗi |

Nexus cũng cho phép cấu hình notification email cho task, với điều kiện gửi khi thất bại hoặc cả khi thành công/thất bại. Tùy task type, có thể cấu hình Manual, Once, Hourly, Daily, Weekly, Monthly hoặc Advanced CRON.

### 3.1. Không chỉ nhìn Last result

Một task có Last result = OK chưa chắc đã đạt mục tiêu vận hành:
- Cleanup task chạy thành công nhưng policy không khớp component nào.
- Compact task chạy thành công nhưng không có blob đủ điều kiện hard-delete.
- Task chỉ xử lý một blob store trong khi các blob store khác không có task.
- Task hoàn tất nhưng storage backend vẫn chờ garbage collection.
- Số liệu Used Size chưa cập nhật hoặc không bao gồm vùng storage đang pending expiration.

Khi đánh giá task, phải so sánh ít nhất bốn thứ: trạng thái, thời điểm, số lượng đối tượng tác động và biến động storage sau task.

### 3.2. Lịch mặc định cần xác minh tại instance

Tài liệu Sonatype hiện hành mô tả lịch mặc định của cleanup service không đồng nhất giữa các trang:
- Trang Cleanup Policies mô tả task cleanup repositories mặc định chạy mỗi giờ.
- Trang Tasks mô tả task repository cleanup được schedule hằng ngày lúc 1 giờ sáng theo server time.

Vì vậy, không sao chép một lịch mặc định vào runbook mà chưa kiểm tra instance. Mở task cụ thể, ghi Schedule, Next run, timezone/server time và trạng thái Enabled; ghi lại mọi thay đổi từ lịch gốc.

### 3.3. Quyền truy cập task

Người dùng cần privilege phù hợp để xem/cấu hình task. Tài liệu Sonatype mô tả quyền task bằng nexus-tasks; việc cập nhật task cần nx-tasks-update hoặc nx-tasks-all tùy hành động. Không cấp quyền chỉnh task cho mọi developer chỉ để họ xem dashboard storage.

## 4. Những task cần quan sát trong lifecycle cleanup

### 4.1. Admin - Cleanup repositories using their associated policies

Task này áp dụng Cleanup Policies đã gắn vào repository để soft-delete component đáp ứng tất cả tiêu chí. Theo tài liệu, đây là task hệ thống được tự tạo và có thể reschedule hoặc chạy thủ công.

Theo dõi:
- Task có Enabled không.
- Schedule và Next run.
- Last run/Last result.
- Repository có policy nào gắn vào.
- Số component dự kiến theo preview.
- Số component thực tế được đánh dấu.
- Thời gian chạy và log lỗi.
- Repository nào không được task xử lý.

### 4.2. Admin - Cleanup unused asset blobs

Task này dọn các asset blob không còn được cần sau khi component đã bị loại bỏ. Nexus có task theo format; tài liệu mô tả chúng thường được tạo khi thêm repository format mới và mặc định chạy định kỳ khoảng 30 phút.

Task có delay để tránh đánh dấu blob chưa hoàn tất upload hoặc asset vừa tạo. Khi kiểm tra, ghi:
- Format/task instance.
- Schedule và delay.
- Last run/result.
- Số blob/asset bị đánh dấu.
- Task có chạy đồng thời upload lớn hay không.
- Log về blob không tìm thấy hoặc repository inconsistency.

Không tự giảm delay xuống quá thấp khi upload lớn hoặc có publisher chạy lâu; điều đó có thể tạo rủi ro với asset đang được ghi.

### 4.3. Admin - Compact blob store

Compact blob store hard-delete các component/blob đã soft-delete đủ điều kiện và thu hồi storage. Task phải được lên lịch cho từng blob store cần compact trên self-hosted deployment.

Theo dõi riêng từng blob store:
- Task nào target blob store nào.
- Task có overlap với backup, repair, migration hoặc blob-store move không.
- Số bytes/components được giải phóng.
- Thời lượng chạy.
- Kết quả cuối và error count.
- Storage Used Size trước/sau.
- Backend có bước garbage collection riêng hay không.

Trên Nexus Repository Cloud, compact task được quản lý/schedule tự động. Tài liệu hiện hành mô tả task chạy hàng ngày, xử lý blobs soft-deleted ít nhất 3 ngày; underlying storage có thể giữ blob đã compact thêm tới 45 ngày trước khi xóa vĩnh viễn. Không áp dụng lịch Cloud này cho self-hosted.

### 4.4. Task khác có ảnh hưởng tới storage

| Task | Vai trò | Lưu ý giám sát |
|---|---|---|
| Admin - Cleanup Tags | Dọn tag và component liên quan theo maintenance criteria | Xem Pro feature, xác định tag/build có còn được tham chiếu |
| Docker - Delete incomplete uploads | Dọn upload Docker chưa hoàn tất | Theo dõi upload timeout và temporary storage |
| Docker - Delete unused manifests and images | Dọn orphaned manifests/layers | Cẩn thận image pull theo digest |
| Repository - Delete unused components | Task cũ được thay bằng Cleanup Policies | Kiểm tra task legacy còn tồn tại không |
| Admin - Backup H2 Database / Export databases | Backup database | Không backup blob contents; không coi backup DB là storage backup đầy đủ |
| Repair / Reconcile database from blob store | Đồng bộ/phục hồi metadata | Tránh chạy trùng với task maintenance xung đột |

Với Docker, cleanup tag và image/layer là các bước khác nhau. Request pull theo digest không tham chiếu tag; task dọn manifest/image có thể dọn image chỉ được pin bằng digest. Không bật cleanup Docker chỉ dựa vào số tag mà chưa kiểm kê deployment manifests.

## 5. Đo dung lượng tại Blob Store

Settings → Blob Stores cho biết các trường:

| Metric | Ý nghĩa | Hạn chế |
|---|---|---|
| State | Started/Failed | Trạng thái UI không nhất thiết cập nhật realtime |
| Blob Count | Số blob/file hiện lưu | Không tương đương component count |
| Used Size | Dung lượng dùng xấp xỉ | Với object storage, không bao gồm blob đã đánh dấu expiration nhưng chưa xóa |
| Available Space | Capacity còn lại | Có thể không có/không đại diện theo cùng cách với mọi object backend |
| Path | Đường dẫn filesystem nếu là file-based | Không phải mọi backend đều có filesystem path |
| Type | Loại backend | Cần biết file system, network hoặc cloud object storage |

### 5.1. Đừng nhầm component count với blob count

Một component có thể gồm nhiều asset; một asset có thể tham chiếu blob riêng hoặc dùng chung theo cơ chế lưu trữ. Vì vậy:
- Component count giảm không nhất thiết blob count giảm cùng tỷ lệ.
- Blob count giảm không đồng nghĩa Used Size giảm nhiều.
- Một image Docker có thể chứa layers dùng chung với nhiều tags/images.
- Metadata, index và checksum cũng tiêu thụ storage.
- Blob store group có thể phân bổ dữ liệu qua nhiều storage member.

Phân tích dung lượng cần theo dõi cả số lượng lẫn byte. Nếu chỉ nhìn component count, một repository có ít file lớn có thể nguy hiểm hơn repository có hàng triệu file nhỏ.

### 5.2. Blob Store status có thể stale

Tài liệu Sonatype lưu ý trạng thái và metrics trên UI không cập nhật reactive. Khi blob store trở nên unreachable sau startup, UI không nhất thiết phản ánh ngay; trạng thái/metrics được cập nhật ở thời điểm startup theo mô tả hiện tại.

Kết hợp UI với:
- Filesystem/object-store metrics.
- Cloud bucket metrics và lifecycle status.
- OS volume free space/inode.
- Monitoring storage của nền tảng.
- Nexus logs và task logs.
- Health checks/network errors.

Không coi icon xanh ở UI là bằng chứng backend đang khả dụng ở thời điểm hiện tại.

## 6. Tính tốc độ tăng dung lượng

Một snapshot đơn lẻ cho biết trạng thái hiện tại, không cho biết tốc độ tăng. Lưu số liệu theo chu kỳ cố định (ví dụ mỗi 15 phút hoặc mỗi giờ) và tính delta theo từng blob store/repository.

### 6.1. Công thức cơ bản

Với hai lần đo:
- Used_t0: dung lượng tại thời điểm đầu.
- Used_t1: dung lượng tại thời điểm sau.
- DeltaTime: thời gian giữa hai lần đo.

~~~text
GrowthRate = (Used_t1 - Used_t0) / DeltaTime
~~~

Nếu đo theo GiB và giờ:

~~~text
GrowthGiBPerHour = (UsedGiB_t1 - UsedGiB_t0) / HoursElapsed
GrowthGiBPerDay  = GrowthGiBPerHour * 24
~~~

Dự báo thời gian còn lại tới ngưỡng cảnh báo:

~~~text
RemainingGiB = CapacityGiB * AlertThreshold - UsedGiB
ETA_hours   = RemainingGiB / GrowthGiBPerHour
~~~

Công thức này chỉ có ý nghĩa nếu tốc độ tăng dương và tương đối ổn định. Nếu tốc độ âm vì cleanup/compaction, ETA không áp dụng.

### 6.2. Ví dụ

Giả sử blob store file-based có:
- Capacity hữu dụng: 1,000 GiB.
- Used Size lúc 08:00: 620 GiB.
- Used Size lúc 20:00: 668 GiB.
- Alert threshold: 85%.

Tốc độ tăng:

~~~text
(668 - 620) / 12 = 4 GiB/hour
4 * 24 = 96 GiB/day
~~~

Dung lượng tại ngưỡng 85%:

~~~text
1,000 * 0.85 = 850 GiB
850 - 668 = 182 GiB remaining
182 / 4 = 45.5 hours
~~~

Dự báo này là đường thẳng đơn giản. Production nên dùng trend 7/14/30 ngày và phân tách giờ cao điểm, ngày release, lịch cleanup, upload batch và compaction.

### 6.3. Dùng median/percentile thay một delta duy nhất

Artifact uploads có thể tăng theo đợt. Một ngày release lớn không nên trở thành tốc độ “bình thường” cho cả tháng. Theo dõi median growth/day trong 7 ngày, P90/P95 growth/day trong 30 ngày, peak usage, tốc độ tăng trong giờ cao điểm, net growth trước/sau cleanup và số ngày compaction chạy.

Dự báo bằng P90 có thể phù hợp để capacity planning thận trọng; ghi rõ giả định và không trình bày ETA như cam kết chính xác.

## 7. Xác định repository nào đang làm tăng storage

Nexus repository sử dụng một blob store hoặc blob store group. Nhiều repository có thể dùng chung storage; do đó tổng Used Size của blob store không tự chỉ ra repository nào tăng.

Một quy trình phân tích:

1. Snapshot Blob Store metrics theo thời gian.
2. Lấy repository list và mapping repository → blob store.
3. Lấy repository size/metrics nếu instance hỗ trợ và số liệu đã được tính.
4. So sánh component/asset count theo repository.
5. Phân nhóm theo format, hosted/proxy/group và growth window.
6. Kiểm tra task cleanup/compact có chạy trong khoảng đo không.
7. Đối chiếu access/download/upload logs nếu cần.
8. Chọn repository có contribution lớn nhất để phân tích.

### 7.1. Ví dụ bảng contribution

| Repository | Format/type | Used trước | Used sau | Net growth |
|---|---|---:|---:|---:|
| maven-central | Maven proxy | 180 GiB | 205 GiB | +25 GiB |
| maven-releases | Maven hosted | 90 GiB | 96 GiB | +6 GiB |
| npm-group | npm group | 4 GiB | 4 GiB | 0 GiB |
| docker-hosted | Docker hosted | 280 GiB | 312 GiB | +32 GiB |
| raw-releases | Raw hosted | 22 GiB | 25 GiB | +3 GiB |

Các con số chỉ minh họa. Group endpoint không phải lúc nào cũng là nơi lưu bytes riêng; không cộng size của group với member nếu chúng cùng tham chiếu storage. Dùng blob store mapping và số liệu repository theo đúng semantics của version.

### 7.2. Tách gross growth và net growth

- Gross growth: tổng bytes mới được ghi trong kỳ.
- Soft-deleted bytes: đã đánh dấu xóa nhưng chưa hard-delete.
- Compacted bytes: bytes đã được xóa khỏi blob store.
- Net growth: thay đổi cuối kỳ của Used Size.

~~~text
NetGrowth = UploadGrowth - ReclaimedBytes + OtherStorageChanges
~~~

Nếu net growth vẫn dương dù cleanup task chạy thành công, có thể upload mới lớn hơn lượng compact hoặc storage metric chưa phản ánh backend deletion. Không kết luận policy vô hiệu chỉ từ một snapshot.

## 8. Dashboard và bộ chỉ số vận hành

Thiết kế dashboard theo blob store trước, sau đó drill-down repository/task. Đừng gộp mọi số liệu thành một biểu đồ tổng.

### 8.1. Storage dashboard

| Metric | Tần suất gợi ý | Mục tiêu |
|---|---|---|
| Used Size / Capacity | 5–15 phút | Nhận diện đầy storage |
| Available Space | 5–15 phút | Cảnh báo capacity còn lại |
| Blob Count | 15–60 phút | Phát hiện số file tăng bất thường |
| Growth GiB/day | 1 giờ | Đánh giá xu hướng |
| Forecast to threshold | 1 giờ/ngày | Dự báo ngày chạm ngưỡng |
| Component/Asset Count | 1–6 giờ | Tìm repository tăng object |
| Upload bytes by format/repository | Theo log/telemetry | Tìm nguồn tăng |
| Soft-deleted backlog | Theo task/report có thể lấy | Phát hiện chưa compaction |
| Compacted/reclaimed bytes | Sau mỗi task | Đánh giá hiệu quả cleanup |
| Blob store state/error | Liên tục nếu backend monitor hỗ trợ | Phát hiện backend lỗi |

### 8.2. Task dashboard

| Metric | Cách đọc |
|---|---|
| Task enabled | Task cần chạy có đang bật? |
| Last result | Thành công/thất bại/không rõ? |
| Last run age | Bao lâu từ lần chạy gần nhất? |
| Next run delay | Có lịch chạy tiếp không? |
| Duration | Có tăng bất thường không? |
| Failure count | Có lỗi lặp qua nhiều kỳ không? |
| Processed count | Có dữ liệu chứng minh task đã xử lý? |
| Reclaimed bytes | Có cải thiện storage sau compaction? |
| Task overlap | Có chạy trùng backup/repair/migration không? |

### 8.3. Alert gợi ý

Ngưỡng phải tùy capacity và growth pattern. Ví dụ:

| Mức | Trigger minh họa | Hành động |
|---|---|---|
| Info | Used vượt 70% | Xem trend và dự báo |
| Warning | Used vượt 80% hoặc ETA < 14 ngày | Xác định repository tăng nhanh |
| Critical | Used vượt 90% hoặc ETA < 72 giờ | Incident/capacity action |
| Task failure | Cleanup/compact thất bại 2 kỳ liên tiếp | Điều tra task/log/backend |
| Task stale | Last run cũ hơn 2 chu kỳ lịch | Kiểm tra scheduler/disabled |
| Backlog | Soft-delete tăng nhưng compact không giảm | Kiểm tra compact task/retention delay |
| Backend unhealthy | Blob store Failed hoặc I/O error | Kiểm tra storage/network ngay |

Ngưỡng 70/80/90% là ví dụ minh họa, không phải default Sonatype. Xét free space tuyệt đối, thời gian cấp thêm storage, filesystem reserve, burst upload và khả năng tăng capacity.

## 9. Preview policy và kiểm tra kết quả thực tế

Cleanup Policy cho phép chọn format, release type và tiêu chí như Component Age, Component Usage, Asset Name Matcher hoặc số version giữ lại khi format/version hỗ trợ.

Các điều kiện trong cùng một policy được kết hợp theo logic **AND**: component phải thỏa mọi tiêu chí mới bị chọn. Có thể áp dụng nhiều policy vào một repository; các policy có thể overlap.

Trước khi schedule:
1. Chọn format đúng.
2. Xác nhận repository áp dụng.
3. Đọc định nghĩa age/usage theo hosted hay proxy.
4. Xác nhận release/snapshot classification cho format.
5. Preview kết quả.
6. Export CSV nếu UI/version cung cấp.
7. Kiểm tra component quan trọng cần giữ.
8. So với release inventory và deployment references.
9. Review bởi owner repository/security.
10. Chạy trên lab hoặc cửa sổ kiểm soát trước rollout.

**Preview là snapshot tại thời điểm tạo**, không phải audit hoặc cam kết chính xác số component sẽ xóa. Component mới publish hoặc download trước lần cleanup có thể làm kết quả thực tế khác preview.

### 9.1. Định nghĩa age/usage

- Component Age: proxy thường tính từ lần đầu được download; hosted tính từ lần upload/update.
- Component Usage: tính từ lần download cuối; component chưa từng download dùng ngày publish/update làm mốc.
- Release Type: cách xác định prerelease khác nhau theo format.
- Retain Select Versions: phụ thuộc format, Nexus version, entitlement và database.

Không áp dụng một số ngày chung cho tất cả repository. Proxy dependency cache có thể cần cache dài; incoming candidates có thể cleanup sớm; release hosted cần giữ theo thời hạn support/rollback.

### 9.2. Thận trọng với Number of Versions

Tính năng giữ một số version gần nhất phụ thuộc format, Nexus version, entitlement và PostgreSQL. Không giả định mọi format hỗ trợ cùng thuật toán so sánh version.

Đặc biệt, release notes Nexus Repository Cloud ngày **4-9-2026** thông báo tạm vô hiệu hóa tiêu chí Number of Versions cho Apt, Go, Helm, npm, NuGet, Pub, PyPI, RubyGems, Swift, Terraform và Yum do một issue có thể đánh dấu nhầm version mới hơn để xóa trong khi giữ version cũ. Với policy đã cấu hình trước đó trên Cloud, Sonatype hướng dẫn tắt Admin - Compact blob store để bảo toàn khả năng phục hồi các blob có thể đã bị đánh dấu/xóa ngoài ý muốn.

Đây là thông báo cho Nexus Repository Cloud và danh sách format cụ thể; không tự suy rộng thành mọi self-hosted deployment. Trước khi bật tiêu chí này, kiểm tra release notes, known issues và support advisory đúng edition/version. Nếu đã chịu ảnh hưởng, dừng compaction và liên hệ support/incident owner để đánh giá khả năng phục hồi.

## 10. Đọc log và điều tra task thất bại

Khi task thất bại hoặc chạy lâu bất thường:

1. Ghi task name/type, task ID nếu có và blob store/repository liên quan.
2. Ghi Last run, schedule, timezone, Last result.
3. Mở log task hoặc nexus.log quanh timestamp.
4. Tìm exception, timeout, permission, backend unavailable và blob reference errors.
5. Kiểm tra task có chạy trùng task khác không.
6. Kiểm tra dung lượng disk, inode, object-store quota và latency.
7. Xác định task có hoàn tất một phần hay không.
8. So sánh state/metrics trước và sau.
9. Chỉ chạy lại sau khi biết lỗi đã được xử lý và thao tác có thể retry an toàn.
10. Ghi incident, kết quả và action follow-up.

Không xóa file blob hoặc sửa database để “làm sạch” lỗi task. Blob metadata và storage reference được Nexus quản lý; thao tác ngoài ứng dụng có thể gây mất dữ liệu hoặc inconsistency.

### 10.1. Các pattern lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Cleanup thành công, Used Size không giảm | Soft delete chưa compact | Task cleanup-unused-blobs và compact |
| Compact không giải phóng bytes | Không có eligible blobs hoặc backend pending deletion | Soft-delete backlog, blob-store backend |
| Task không chạy | Disabled, schedule/timezone hoặc scheduler | Status, Next run, server logs |
| Task chạy lâu | Nhiều component, DB/storage latency, policy query phức tạp | Duration trend, query/task logs |
| Task lỗi disk full | Filesystem/object quota hết | Available space và backend metrics |
| Blob Count giảm nhưng Used Size giữ nguyên | Các blobs lớn vẫn còn hoặc shared layers | Size distribution, Docker reference |
| Used Size giảm nhưng bucket bill không giảm | Object storage expiration/GC trễ | Provider metrics/lifecycle |
| UI báo blob store Started nhưng request lỗi | UI health metric stale hoặc lỗi phát sinh sau startup | Backend health/logs |
| Repository size thiếu/trống | Metrics chưa tính hoặc lỗi size copy/task | Repository metrics/repair instructions |
| Replicated remote vẫn còn component | Cleanup local không replicate deletion | Policy riêng ở từng remote instance |

## 11. Task scheduling và tránh xung đột

Cleanup, compact, backup, repair, blob-store migration và repository indexing đều dùng chung database/storage resources. Lịch chạy chồng lấn có thể tăng latency hoặc làm task thất bại.

Thiết kế lịch:
- Cleanup policy chạy thường xuyên vừa đủ với tốc độ publish.
- Cleanup unused asset blobs chạy sau delay đủ cho upload dài.
- Compact chạy ngoài giờ cao điểm.
- Backup chạy theo backup window và không trùng task có conflict.
- Repair/reconcile và blob-store migration có maintenance window riêng.
- Không chạy nhiều compact task đồng thời trên cùng blob store.
- Theo dõi duration để nhận biết backlog vượt chu kỳ kế tiếp.

Ví dụ lịch tham khảo cho self-hosted cần xác nhận trên instance:

~~~text
00:30  Backup database/config theo backup plan
02:00  Cleanup repositories
02:30  Cleanup unused asset blobs theo format
03:30  Compact blob store theo từng blob store
05:00  Thu thập storage metrics và báo cáo
~~~

Đây là lịch minh họa; task defaults thay đổi theo version/deployment và các tài liệu Sonatype có thể mô tả khác nhau. Ưu tiên xem schedule thực tế, resource capacity, task conflict và thời lượng đã đo.

## 12. Capacity planning: biết khi nào cần mở rộng

Retention giúp kiểm soát tăng trưởng nhưng không thay thế capacity planning. Nếu net growth cao hơn lượng có thể dọn hợp lệ, cần thêm storage hoặc thay đổi kiến trúc.

### 12.1. Phân loại nhu cầu

- Tăng do cache hợp lệ: proxy mới được nhiều team dùng; tăng capacity hoặc cache policy theo nhu cầu.
- Tăng do release: nhiều version phải giữ để rollback/support; không xóa chỉ để đạt quota.
- Tăng do artifact trùng: build publish lặp hoặc naming strategy kém; cải thiện release workflow.
- Tăng do Docker layers: nhiều tag, image base khác nhau, dangling manifests; đánh giá Docker cleanup theo digest/reference.
- Tăng do upload không hoàn chỉnh: kiểm tra task Docker incomplete uploads và proxy/network.
- Tăng do orphaned/soft-deleted backlog: kiểm tra cleanup-unused-asset và compact.
- Tăng do blob-store group: phân tích member-level capacity và fill policy.

### 12.2. Quyết định mở rộng

Cân nhắc thêm filesystem volume/object-store capacity, tách repository lớn sang blob store khác, chuyển repository bằng task hỗ trợ thay đổi blob store, dùng blob-store group khi phù hợp, điều chỉnh proxy cache và hosted retention hoặc nâng throughput database/storage nếu task duration tăng.

Blob store path không nên chỉnh trực tiếp sau khi tạo. Sonatype khuyến nghị tạo blob store mới và dùng task chuyển/migrate theo quy trình, có backup và kiểm soát task conflict.

## 13. Báo cáo dung lượng định kỳ

Báo cáo hàng tuần/tháng nên có:

~~~yaml
storageReport:
  generatedAt: "2026-11-30T06:00:00+07:00"
  instance: "nexus-prod"
  blobStores:
    - name: "default"
      state: "Started"
      capacityGiB: 1000
      usedGiB: 668
      availableGiB: 332
      usedPercent: 66.8
      growthGiBPerDay7d: 96
      etaTo85PercentHours: 45.5
  cleanup:
    repositoryCleanup:
      lastRun: "2026-11-30T02:00:00+07:00"
      lastResult: "OK"
      softDeletedComponents: 1240
    unusedAssetBlobs:
      lastRun: "2026-11-30T02:30:00+07:00"
      lastResult: "OK"
      softDeletedBlobs: 1312
    compact:
      lastRun: "2026-11-30T03:30:00+07:00"
      lastResult: "OK"
      reclaimedGiB: 41
  findings:
    - "docker-hosted tăng nhanh hơn 7 ngày trước"
    - "maven-proxy có cache growth ổn định"
~~~

Các giá trị là dữ liệu giả định để minh họa format báo cáo. Nếu blob store là object storage, phân biệt Nexus Used Size với bucket usage/billing; hai số có thể lệch nhau do blob expiration/garbage collection.

### 13.1. Dashboard review meeting

Trong buổi review, trả lời:

1. Blob store nào có Used/Capacity cao nhất?
2. Tốc độ tăng 7 ngày và 30 ngày đang thay đổi ra sao?
3. ETA chạm ngưỡng cảnh báo là bao lâu?
4. Repository/format nào đóng góp phần lớn growth?
5. Cleanup policy đã chạy đúng lịch chưa?
6. Có backlog component/blob soft-deleted không?
7. Compact đã thu hồi được bao nhiêu bytes?
8. Backend object store còn bytes pending deletion không?
9. Có task fail hoặc chạy vượt chu kỳ không?
10. Policy có nguy cơ xóa release đang được deploy/rollback không?
11. Cần điều chỉnh retention hay cấp thêm capacity?
12. Ai chịu trách nhiệm và deadline follow-up?

## 14. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Hành động |
|---|---|---|
| Last run cũ, Next run trống | Task disabled hoặc scheduler/lịch lỗi | Kiểm tra Enabled, Schedule và log |
| Last result Failed lặp lại | Backend/permission/DB/storage error | Xem task log và nexus.log |
| Cleanup policy không chọn component nào | Criteria không khớp hoặc sai format/release type | Preview và kiểm tra điều kiện AND |
| Preview khác actual cleanup | Snapshot thay đổi bởi publish/download đồng thời | So timestamp và query results |
| UI component biến mất nhưng disk không giảm | Soft-delete chưa compact | Theo dõi asset cleanup/compact |
| Compact không giảm dung lượng | Không có blob eligible hoặc storage GC trễ | Kiểm tra task/backend metrics |
| Used Size tăng dù cleanup chạy | Growth lớn hơn reclaim hoặc metric chưa cập nhật | Tính gross/net growth theo thời gian |
| Blob store Started nhưng request lỗi | UI metrics stale hoặc network/storage lỗi sau startup | Kiểm tra backend health và logs |
| S3/Azure bill khác Nexus Used Size | Pending expiration và provider GC | So provider metrics/lifecycle |
| Docker image theo digest bị mất | Cleanup manifest có thể dọn image không còn tag | Kiểm tra deployment digest inventory |
| Repo size trống | Metrics chưa tính hoặc task repair/version issue | Dùng support workflow đúng version |
| Cleanup local, replica vẫn còn | Cleanup không xóa remote replicated copy | Cấu hình policy ở từng instance |
| Task conflict khi compact/migrate | Nhiều maintenance task overlap | Dừng lịch xung đột theo maintenance plan |
| Number of Versions chọn sai version | Format/version comparator issue hoặc advisory | Dừng compact và rà release notes/support |

### 14.1. Runbook điều tra tăng dung lượng đột biến

1. Chụp snapshot Used Size/Available Space/Blob Count.
2. So sánh với 24 giờ, 7 ngày và 30 ngày trước.
3. Xác định blob store tăng và repository dùng blob store đó.
4. Phân nhóm gross uploads theo format/repository nếu telemetry có.
5. Kiểm tra release batch, Docker tags/layers, proxy cache và Raw uploads.
6. Kiểm tra cleanup policy preview và task results.
7. Xác định soft-delete backlog và compact eligibility.
8. Kiểm tra backend quota, filesystem/inode và storage latency.
9. Tính ETA tới threshold bằng P50/P90 trend.
10. Quyết định tăng capacity, điều chỉnh retention hoặc điều tra publish anomaly.
11. Ghi owner, action, deadline và số liệu sau can thiệp.

## 15. Bài thực hành: theo dõi task và storage growth

### Bài A — Inventory task

1. Mở Settings → System → Tasks.
2. Liệt kê task cleanup repositories, unused asset blobs và compact.
3. Ghi Type, Status, Schedule, Next run, Last run và Last result.
4. Ghi task nào tự tạo và task nào do quản trị viên cấu hình.
5. Đối chiếu timezone/server time.
6. Tạo cảnh báo khi task fail hoặc stale.

**Kết quả:** inventory có owner và lịch chạy thực tế của instance.

### Bài B — Theo dõi cleanup lifecycle

1. Chọn repository lab có component test cũ.
2. Tạo Cleanup Policy và gắn vào repository.
3. Preview danh sách component.
4. Chạy task repository cleanup.
5. Xác nhận component soft-deleted khỏi Browse/Search.
6. Theo dõi cleanup unused asset blobs.
7. Chạy compact blob store ở maintenance window.
8. Đo Used Size/Blob Count trước và sau.

**Kết quả:** phân biệt được component cleanup với physical storage reclamation.

### Bài C — Tính tốc độ tăng

1. Thu thập Used Size mỗi giờ trong ít nhất 7 ngày ở môi trường lab/monitoring.
2. Tính delta GiB/hour và GiB/day.
3. Tính median và P90 growth.
4. Dự báo ETA tới 80% và 90%.
5. Đối chiếu thời gian cleanup/compaction.
6. Ghi sai số và giả định.

**Kết quả:** dashboard có trend thay vì chỉ có một giá trị hiện tại.

### Bài D — Tìm repository gây tăng

1. Mapping repository tới blob store.
2. Thu repository/component/asset metrics.
3. Xác định format tăng nhanh nhất.
4. So upload/download và task activity.
5. Xác định nguyên nhân: proxy cache, release build, Docker layers hay orphaned blobs.
6. Đề xuất retention/capacity action và owner.

**Kết quả:** chỉ ra contributor lớn nhất với bằng chứng.

### Bài E — Cảnh báo cleanup policy

1. Tạo policy có tiêu chí age/usage trong repository lab.
2. Preview component được chọn.
3. So với release inventory.
4. Chạy cleanup và theo dõi soft-deleted count.
5. Xác minh task compact có target blob store.
6. Nếu format có Number of Versions, xác minh known issues/entitlement trước khi thử.
7. Tạo recovery plan và test trong lab.

**Kết quả:** policy có scope được xác minh, task có kết quả và có số liệu storage sau cùng.

### Tiêu chí PASS

| Tiêu chí | PASS khi... |
|---|---|
| Task inventory | Có trạng thái, lịch, lần chạy/result và owner |
| Cleanup workflow | Phân biệt policy, soft-delete, unused-asset cleanup và compact |
| Preview | Có review trước production |
| Storage metrics | Đo Used, Available, Blob Count theo blob store |
| Growth rate | Có delta, median/P90 và ETA |
| Attribution | Xác định repository/format đóng góp growth |
| Alerts | Có ngưỡng storage/task/backend |
| Recovery | Biết giai đoạn nào còn recoverable |
| Capacity | Có phương án mở rộng khi growth vượt retention |
| Audit | Có evidence trước/sau task và owner/action |

## 16. Câu hỏi tự kiểm tra

1. **Last result khác Status thế nào?** Status mô tả trạng thái/lịch hiện tại; Last result là kết quả lần chạy gần nhất.
2. **Cleanup Policy có xóa blob ngay không?** Không; policy task soft-delete component trước.
3. **Task nào xử lý unused asset blobs?** Admin - Cleanup unused asset blobs.
4. **Task nào reclaim storage vật lý?** Admin - Compact blob store.
5. **Vì sao cleanup thành công mà Used Size không giảm?** Chưa compact, không có blob đủ điều kiện hoặc backend GC chưa hoàn tất.
6. **Blob Count có bằng component count không?** Không; component và asset/blob có quan hệ một-nhiều/chia sẻ.
7. **Used Size object storage có thể thiếu phần nào?** Blob đã đánh dấu expiration nhưng chưa bị xóa vật lý.
8. **Blob Store status UI có realtime không?** Không nhất thiết; tài liệu lưu ý metrics không cập nhật reactive sau startup.
9. **Component Usage tính thế nào với component chưa từng download?** Dùng ngày publish/update làm mốc.
10. **Các criteria trong một Cleanup Policy kết hợp thế nào?** Tất cả điều kiện phải đúng.
11. **Preview policy là audit không?** Không; là snapshot và kết quả có thể thay đổi trước khi task chạy.
12. **Vì sao phải kiểm tra lịch task tại instance?** Tài liệu có mô tả lịch mặc định khác nhau theo trang/version/deployment.
13. **Docker cleanup có rủi ro gì với digest-only image?** Manifest không có tag reference có thể bị cleanup task chọn.
14. **Tốc độ tăng dung lượng tính ra sao?** Delta Used Size chia cho thời gian giữa hai lần đo.
15. **Khi nào cần mở rộng blob store?** Khi dự báo growth vượt capacity trước thời gian có thể cấp thêm storage, ngay cả sau retention hợp lệ.

## Tài liệu tham khảo chính thức

- [Sonatype – Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): criteria, preview, task soft-delete, unused asset blobs, compaction, Docker cleanup và Number of Versions.
- [Sonatype – Tasks](https://help.sonatype.com/en/tasks.html): task status, schedule, Next run, Last run/Last result, notifications và task catalog.
- [Sonatype – Blob Stores](https://help.sonatype.com/en/blob-stores.html): Blob Count, Used Size, Available Space, state và backend caveats.
- [Sonatype – Storage Guide](https://help.sonatype.com/en/storage-guide.html): quan hệ repository/blob store và storage layout.
- [Sonatype – Cleanup Performance Data](https://help.sonatype.com/en/cleanup-performance-data.html): số liệu hiệu năng cleanup.
- [Sonatype – Repository Size Calculation Performance Data](https://help.sonatype.com/en/repository-size-calculation-performance-data.html): performance của repository size calculation.
- [Sonatype – Investigating Blob Store and Repository Size and Space Usage](https://support.sonatype.com/hc/en-us/articles/115009857008-Investigating-Blob-Store-and-Repository-Size-and-Space-Usage): điều tra mức dùng storage.
- [Sonatype – Nexus Repository Cloud Release Notes](https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html): cảnh báo ngày 4-9-2026 về Number of Versions cleanup cho một số format Cloud.

*Lịch task, cleanup criteria, entitlement, backend metric và compact behavior phụ thuộc Nexus version, edition, database và loại blob store. Số liệu/ngưỡng trong ví dụ chỉ minh họa. Trước khi bật cleanup production, preview và review release inventory; theo dõi soft delete, compaction và storage backend riêng biệt.*
