# Xem trước phạm vi khi tính năng hỗ trợ và kiểm tra trước khi áp dụng

> **Chương:** Chính sách lưu giữ
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Thiết kế và kiểm tra preview của Nexus Cleanup Policies trước khi thực thi trên hosted/proxy repositories; hiểu giới hạn theo version, UI, database và format; xác nhận phạm vi xóa, đánh giá sai lệch và triển khai an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Giải thích preview cleanup policy dùng để làm gì và dữ liệu preview thể hiện điều gì.
2. Xác định preview có khả dụng trên Nexus version, UI, database và repository format đang dùng hay không.
3. Kiểm tra policy criteria, repository scope, component/asset sample và số lượng dự kiến bị đánh dấu.
4. Phân biệt preview snapshot với audit log hoặc cam kết kết quả thực thi.
5. Phát hiện policy quá rộng, điều kiện chồng lấn và component quan trọng có nguy cơ bị cleanup.
6. Áp dụng dry-run, approval, rollout theo phạm vi nhỏ và theo dõi task.
7. Phân biệt soft delete, unused asset cleanup và blob compaction.
8. Xây dựng evidence trước/sau và quy trình rollback/restore.

**Nguyên tắc:** chỉ chạy cleanup khi đã hiểu policy áp dụng cho repository nào, criteria được kết hợp ra sao và component nào sẽ bị đánh dấu. Preview là công cụ hỗ trợ quyết định tại một thời điểm; không phải bảo đảm tuyệt đối về danh sách bị xóa khi task thực thi.

## 2. Preview cleanup policy là gì?

Nexus Cleanup Policies xác định component nào đủ điều kiện được đánh dấu để loại bỏ theo criteria. Administrator tạo policy, gán policy vào hosted hoặc proxy repository, rồi task cleanup đánh giá policy và soft-delete những component phù hợp.

Preview cho phép chọn một repository và xem danh sách component mà policy sẽ nhắm tới trước khi bật/chạy cleanup trên repository đó. Tùy phiên bản/UI/database, kết quả có thể hiển thị trực tiếp hoặc xuất CSV.

Preview giúp trả lời:

- Policy có nhắm tới repository mong muốn không?
- Criteria có quá rộng hoặc quá hẹp không?
- Component/version nào đang đủ điều kiện?
- Có release, dependency hoặc package đang được dùng nhưng bị match không?
- Số lượng/path có hợp lý so với mục tiêu retention không?
- Có cần sửa criteria, repository scope hoặc thời gian giữ lại không?

Preview không thay thế backup, approval hoặc audit. Kết quả có thể khác khi task chạy vì repository vẫn nhận upload/download trong khoảng thời gian giữa preview và execution.

### 2.1. Phân biệt preview với execution

| Hoạt động | Kết quả | Có thay đổi component không? |
| --- | --- | --- |
| Mở policy và xem criteria | Cấu hình policy hiện tại | Không |
| Preview | Danh sách/ước lượng component matching tại thời điểm query | Không |
| Cleanup task | Đánh dấu component matching theo policy | Có, soft delete |
| Cleanup unused asset blobs | Soft-delete các asset blob không còn được component tham chiếu | Có |
| Compact blob store | Xóa vĩnh viễn blob đã soft-delete đủ điều kiện, thu hồi dung lượng | Có, destructive |

Không gộp ba task cleanup vào một khái niệm “xóa ngay”. Mỗi bước có semantics, thời điểm và khả năng phục hồi khác nhau.

## 3. Xác minh tính năng preview trước khi sử dụng

Trước khi viết policy, xác minh instance cụ thể. Tính năng UI và tiêu chí cleanup có thể khác theo Nexus version, edition, database, format và deployment model.

### 3.1. UI và version

Tài liệu Sonatype hiện hành nêu:

- Trong Nexus One UI, preview có thể hiển thị danh sách component được đánh dấu trong màn hình policy.
- Trong Classic UI, chọn repository ở mục Preview Cleanup Policy Results rồi dùng **Generate CSV Report** để tạo danh sách component.
- Các lựa chọn gán policy cho repository được chọn trực tiếp từ form và **Retain Select Versions** chỉ có trong New UI của Nexus Repository 3.95 trở lên theo tài liệu hiện hành.

Không suy luận rằng mọi khả năng của New UI đều có trong Classic UI hoặc bản Nexus cũ. Xác minh trên đúng instance; nếu không thấy preview control, kiểm tra version/UI/documentation thay vì tự gọi endpoint nội bộ.

### 3.2. Database và điều kiện preview

Tài liệu Cleanup Policies có phần **PostgreSQL Cleanup Preview**, mô tả danh sách component theo policy và CSV trong Classic UI. Hành vi, hiệu năng và khả năng preview phụ thuộc database/version. Ghi nhận database đang dùng (PostgreSQL, H2 hoặc cấu hình legacy) cùng Nexus build trước khi đánh giá preview.

Preview có timeout một phút theo tài liệu Sonatype hiện hành để hạn chế ảnh hưởng performance. Một repository lớn có thể không trả đầy đủ danh sách trong giới hạn này; xử lý bằng cách chọn scope phù hợp, xem xét query performance và hỏi Sonatype Support khi cần. Không coi timeout hoặc CSV rỗng là kết quả “không có component nào bị ảnh hưởng”.

### 3.3. Format và criteria support

Không phải mọi format đều có cùng cleanup criteria. Trang Cleanup Policies có bảng criteria theo format, ví dụ:

| Criterion | Ý nghĩa | Điều cần xác minh |
| --- | --- | --- |
| Component Age | Tuổi component trong repository | Cách tính age và format có hỗ trợ không |
| Component Usage | Thời gian từ lần download gần nhất hoặc chưa từng tải | Log/usage tracking và semantics của format |
| Release Type | Lọc theo release/snapshot hoặc type tương ứng | Format có khái niệm release type không |
| Retain Select Versions | Giữ lại một số version mới nhất | Nexus UI/version, edition/database và format support |
| Asset Name Matcher | Lọc theo tên asset/pattern | Regex semantics và format |

Chỉ chọn criteria mà UI/API của đúng instance hỗ trợ. Đừng áp dụng một policy mẫu Maven sang Docker/npm mà không kiểm tra bảng criteria theo format.

### 3.4. Kiểm tra entitlement

Cleanup Policies có thể phụ thuộc edition/feature cho một số năng lực, chẳng hạn Retain Select Versions. Xác nhận Nexus edition/license và feature matrix trước khi thiết kế retention dựa vào tính năng Pro. Các thao tác quản trị policy/task cũng cần privilege phù hợp.

## 4. Hiểu cách criteria được kết hợp

Tài liệu Sonatype nêu các criteria được kết hợp để chỉ loại component thỏa **mọi điều kiện** đã khai báo trong policy. Nói cách khác, nhiều criteria thường tạo tập matching hẹp hơn vì component phải đồng thời thỏa các điều kiện.

Ví dụ policy có:

- Component Age lớn hơn 180 ngày;
- Component Usage không được download trong 90 ngày;
- Asset Name Matcher chỉ match file test.

Component chỉ được match khi thỏa tất cả các điều kiện áp dụng. Không giả định các criteria được kết hợp theo OR.

### 4.1. Ví dụ logic

Giả sử:

```text
Age >= 180 days
AND
Last downloaded >= 90 days ago (or never downloaded, per criterion semantics)
AND
Asset name matches the configured expression
```

Policy có thể bỏ sót các component cũ nhưng vừa được tải gần đây; đây là hành vi có thể đúng nếu mục tiêu là giữ component đang được dùng.

### 4.2. Nhiều policy trên một repository

Nexus cho phép gán nhiều cleanup policies vào cùng repository. Criteria có thể chồng lấn và nhắm cùng component. Vì vậy, cần xem toàn bộ policies gán vào repository, không chỉ policy đang mở preview.

Trước khi áp dụng:

1. Liệt kê tất cả policy liên quan repository.
2. Kiểm tra criteria và format từng policy.
3. Xác định component overlap.
4. Kiểm tra thứ tự/tần suất task và tác động kết hợp.
5. Xác nhận policy mới không phá mục tiêu của policy retention khác.

### 4.3. Hosted và proxy

Cleanup Policies có thể gán vào cả hosted và proxy repositories. Mục đích thường khác:

| Repository | Mục tiêu retention thường gặp | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Hosted snapshots | Loại snapshot/build tạm đã cũ | Xóa component vẫn dùng cho nhánh đang hỗ trợ |
| Hosted releases | Giữ release theo support/rollback/legal policy | Xóa version production hoặc legal hold |
| Proxy | Loại package upstream không còn được tải | Build cũ cần dependency đã cache nhưng upstream không còn |
| Internal raw | Dọn file tạm theo manifest/owner | Xóa evidence, installer hoặc backup cần giữ |

Không dùng một policy duy nhất cho mọi repository nếu lifecycle và retention requirement khác nhau.

## 5. Chuẩn bị trước khi tạo preview

### 5.1. Lập mục tiêu retention

Viết rõ mục đích bằng con số và điều kiện:

- Giữ snapshot trong bao lâu?
- Proxy package không sử dụng bao lâu mới đủ điều kiện cleanup?
- Release cần giữ bao nhiêu version hoặc bao nhiêu năm?
- Artifact nào phải giữ theo rollback/support window?
- Có legal hold hoặc regulatory retention không?
- Repository nào chứa package dùng cho build legacy/offline?
- Ai là owner duyệt ngoại lệ?

Không đặt “dọn các component cũ” mà không định nghĩa tuổi, usage và nhóm artifact được miễn trừ.

### 5.2. Kiểm kê repository

Trước preview, ghi:

| Trường | Giá trị |
| --- | --- |
| Repository name | Tên chính xác |
| Format/type | Maven/npm/Docker/raw/... và hosted/proxy |
| Blob store | Tên blob store |
| Nexus version/edition | Build và license |
| Database | PostgreSQL/H2/legacy |
| Existing cleanup policies | Danh sách policy đang gán |
| Component/asset count | Mốc baseline |
| Owner/consumers | Team và pipeline sử dụng |
| Backup/restore status | Backup gần nhất và restore test |

### 5.3. Backup và khả năng phục hồi

Trước lần cleanup production đầu tiên hoặc policy có phạm vi lớn:

1. Tạo backup nhất quán theo deployment architecture.
2. Backup database và blob store cùng snapshot/point-in-time phù hợp.
3. Bảo toàn cấu hình repository, policy, task, security và certificate cần thiết.
4. Xác nhận backup hoàn tất và có checksum/retention.
5. Thử restore trong môi trường phục hồi phù hợp.
6. Xác nhận component quan trọng sau restore có thể browse/download.

Không coi việc có file backup là đủ. Restore chưa được thử không chứng minh khả năng phục hồi.

## 6. Tạo policy và xem preview

Đường dẫn UI khác theo phiên bản. Trong Nexus One UI, Cleanup Policies nằm trong Settings → Cleanup Policies; Classic UI thường ở Settings → Repository → Cleanup Policies.

### 6.1. Quy trình chung

1. Chọn Create Cleanup Policy.
2. Đặt tên duy nhất, mô tả purpose và owner.
3. Chọn format phù hợp.
4. Chọn release type nếu format/criteria hỗ trợ.
5. Chọn một hoặc nhiều cleanup criteria có semantics rõ.
6. Nếu New UI/version hỗ trợ, giới hạn danh sách repository được áp dụng ngay tại form.
7. Chọn repository cụ thể trong Preview Cleanup Policy Results.
8. Sinh preview/list/CSV nếu chức năng khả dụng.
9. Review component sample, count, path và owner trước khi Save/Apply.

Trong Classic UI, preview thường cần chọn repository rồi Generate CSV Report. Trong New UI, danh sách có thể hiển thị trực tiếp. Làm theo hướng dẫn đúng UI; không giả định nút hoặc schema giống nhau.

### 6.2. Tạo policy ở phạm vi hẹp

Ví dụ policy lab cho Maven snapshots:

```text
Policy name: maven-snapshot-lab-older-than-60d
Format: Maven
Repository: maven-snapshots-lab
Release type: Snapshot (if offered)
Criteria: Component Age >= 60 days
Owner: build-platform
Purpose: Remove abandoned snapshots from lab only
```

Đây là ví dụ minh họa. Cần kiểm tra version, release type semantics và format criteria trước khi sử dụng.

### 6.3. Gán policy cho repository

Trong repository configuration, tìm mục Cleanup và chuyển policy từ Available sang Applied theo UI. Việc gán policy cần repository admin edit privilege. Tạo policy thường cần admin privilege theo hướng dẫn Sonatype.

Không nhầm việc lưu policy với việc task đã chạy. Policy được tạo/gán chỉ định nghĩa tiêu chí; cleanup task mới thực hiện soft delete.

## 7. Đọc preview một cách có trách nhiệm

### 7.1. Review tổng quan

Khi preview có kết quả, xem:

- Repository được chọn có đúng không;
- Tên policy và criteria có đúng bản vừa chỉnh không;
- Tổng count có hợp lý so với baseline;
- Component/asset sample có thuộc nhóm dự kiến;
- Version mới nhất có bị match ngoài ý muốn;
- Package được production hoặc build legacy tham chiếu có nằm trong danh sách;
- Component có legal hold hoặc owner cần miễn trừ không.

### 7.2. Review CSV

Trong Classic UI, CSV preview của PostgreSQL có thể có các trường như namespace, name, version và path. Dùng những trường này để:

1. Nhóm theo namespace/project.
2. Tìm version mới nhất hoặc release đang dùng.
3. So sánh với dependency manifest/lockfile.
4. Xác định owner và pipeline consumer.
5. Lưu report theo run ID, policy, repository và timestamp.

Không sửa CSV rồi dùng nó làm đầu vào cleanup nếu API/task không hỗ trợ workflow đó. CSV là evidence để review, không phải lệnh thực thi.

### 7.3. Timeout và dữ liệu lớn

Preview có timeout một phút theo tài liệu hiện hành. Với repository lớn, CSV generation có thể mất thời gian đáng kể; tài liệu Sonatype công bố số liệu ước tính trên một cấu hình AWS/PostgreSQL cụ thể, không thể dùng như SLA cho mọi deployment.

Nếu preview timeout:

- Không kết luận policy match zero component;
- Kiểm tra logs/response để phân biệt timeout với empty result;
- Thu hẹp repository scope hoặc test trong cửa sổ phù hợp;
- Kiểm tra database/query performance;
- Tham khảo Cleanup Performance Data hoặc Sonatype Support.

Không tăng timeout hoặc gọi internal cleanup endpoint không được công bố chỉ để ép preview chạy.

## 8. Preview là snapshot, không phải audit guarantee

Sonatype ghi rõ preview không phải audit guarantee. Danh sách component matching có thể thay đổi giữa lúc preview và lúc cleanup chạy.

Nguyên nhân:

- Component mới được publish sau preview;
- Existing component được download, làm thay đổi usage timestamp;
- Repository metadata thay đổi;
- Một policy khác được sửa hoặc gán thêm;
- Task được chạy ở thời điểm khác;
- Có hoạt động đồng thời từ nhiều CI/client.

Vì vậy:

1. Ghi timestamp của preview.
2. Lưu policy definition/repository scope cùng report.
3. Chạy preview gần thời điểm execution.
4. Hạn chế thay đổi policy trong change window.
5. Thông báo owner/consumer nếu cleanup có thể ảnh hưởng.
6. Review task logs và audit sau execution.
7. So sánh actual result với preview và giải thích chênh lệch.

Không dùng preview count làm con số chính xác để cam kết dung lượng sẽ được giải phóng.

### 8.1. Ví dụ chênh lệch

| Thời điểm | Sự kiện | Tác động có thể có |
| --- | --- | --- |
| 09:00 | Preview có 120 component matching | Baseline snapshot |
| 09:10 | CI publish thêm 5 snapshot cũ theo criteria | Actual match có thể tăng |
| 09:15 | Một build tải lại 8 component | Usage criteria có thể đổi |
| 10:00 | Cleanup task chạy | Actual soft-delete count khác 120 |

Đây là tình huống minh họa. Kết quả thực tế phụ thuộc criteria, format và timing.

## 9. Kiểm tra trước khi Apply/Run

### 9.1. Checklist phạm vi

- [ ] Policy đúng tên, format và owner.
- [ ] Repository được chọn đúng; không áp dụng nhầm group hoặc repository khác.
- [ ] Hiểu tất cả cleanup policies đang gán vào repository.
- [ ] Criteria được kết hợp đúng theo semantics AND/format.
- [ ] Preview được tạo từ đúng policy/repository.
- [ ] Component sample phù hợp mục tiêu.
- [ ] Release mới nhất/production dependency không bị đánh dấu ngoài ý muốn.
- [ ] Legal hold, rollback window và support window được tôn trọng.
- [ ] Component chưa từng download được đánh giá đúng.
- [ ] Docker tag, manifest và digest được đánh giá theo format-specific guidance.

### 9.2. Checklist vận hành

- [ ] Backup đã hoàn tất và restore path được xác nhận.
- [ ] Owner repository đã review preview.
- [ ] Security/release owner đã duyệt nếu scope ảnh hưởng release.
- [ ] Change window và notification đã chuẩn bị.
- [ ] Cleanup task schedule/enable state được kiểm tra.
- [ ] Blob cleanup và compact tasks được hiểu riêng.
- [ ] Monitoring/storage baseline được ghi.
- [ ] Có cách disable/reschedule task nếu phát hiện lỗi.
- [ ] Có người giám sát task log và kết quả.

### 9.3. Decision record

Ghi một record:

```text
Change ID:
Nexus version / edition:
Database / blob store:
Policy name and criteria:
Repository scope:
Preview timestamp:
Preview count:
Sample reviewed by:
Backup reference:
Approver:
Execution window:
Rollback / restore owner:
Decision: APPLY / REVISE / REJECT
```

## 10. Rollout an toàn

Không triển khai một policy mới cho toàn bộ repositories cùng lúc nếu chưa có baseline.

### 10.1. Các giai đoạn

1. **Lab:** tạo repository nhỏ và thử criteria.
2. **Canary:** áp dụng cho một hosted/proxy ít rủi ro có owner rõ.
3. **Observe:** chạy preview và theo dõi result qua ít nhất một chu kỳ sử dụng phù hợp.
4. **Controlled execution:** bật/running task trong change window.
5. **Expand:** mở rộng từng repository sau khi actual result hợp lý.
6. **Review:** kiểm tra component count, storage, consumer build failures và exceptions.

### 10.2. Cấu hình lịch task

Cleanup Policies và associated tasks không nhất thiết được cấu hình sẵn theo nhu cầu tổ chức. Nexus có task hệ thống để chạy policy và task dọn unused blobs; lịch mặc định có thể khác theo release/configuration. Xác minh lịch hiện tại trong Admin → System → Tasks thay vì dựa vào lịch ví dụ trong bài.

Task cleanup policy thường soft-delete component phù hợp; task cleanup unused asset blobs xử lý blob không còn được tham chiếu. Compact blob store task là bước reclaim storage riêng.

### 10.3. Theo dõi sau execution

Kiểm tra:

- Task status và log;
- Component count trước/sau;
- Components soft-deleted;
- Errors/warnings theo repository/format;
- Consumer/CI download failures;
- Blob store size và thời gian compaction;
- Storage metrics sau khi compact hoàn tất;
- Các asset/component thiết yếu có còn đọc được không.

Không kết luận cleanup không hoạt động chỉ vì disk usage chưa giảm ngay; soft-deleted blobs có thể vẫn chiếm dung lượng trước compact.

## 11. Soft delete, recover và blob compaction

### 11.1. Soft delete

Cleanup Policies đánh dấu component để xóa bằng metadata. Component không còn xuất hiện như nội dung bình thường trong UI, nhưng blob có thể còn trên storage. Cơ chế này cho phép recover trong một số tình huống trước khi compact xóa vĩnh viễn.

### 11.2. Cleanup unused asset blobs

Task này xử lý các asset blobs không còn cần thiết sau khi component bị xóa. Task có delay/interval nhằm tránh xử lý file upload còn đang diễn ra. Cần giữ lịch task theo hướng dẫn của đúng version.

### 11.3. Compact blob store

`Admin - Compact blob store` reclaim dung lượng bằng cách xóa vật lý blobs đã soft-delete đủ điều kiện. Sau khi compact, khả năng recover từ Nexus có thể không còn; cần dựa vào backup/restore nếu cần phục hồi.

Đặt `Blobs Older Than` nếu version hỗ trợ và cần khoảng giữ mềm trước khi hard delete. Default/property behavior theo phiên bản cần kiểm tra.

### 11.4. Cloud object storage

Với S3/Azure blob stores, cơ chế soft delete, lifecycle rule và garbage collection phía cloud provider có thể tương tác với Nexus compact. Kiểm tra cả lifecycle configuration ở cloud. Không giả định compact task đồng nghĩa bytes bị xóa tức thì khỏi mọi storage tier.

## 12. Những trường hợp cần đặc biệt cẩn trọng

### 12.1. Docker

Docker cleanup có các task riêng:

- Delete incomplete uploads;
- Cleanup components theo policy, có thể xử lý tag/component;
- Delete unused manifests/images hoặc garbage collect dữ liệu không còn được tag tham chiếu.

Manifest request theo digest không bao gồm reference tới tag; task dọn manifest có thể tác động image mà consumer truy cập theo digest nếu không được đánh giá cẩn thận. Xem Docker cleanup guidance và inventory deployment digest.

### 12.2. Component chưa từng được download

Criterion Component Usage có thể tính component chưa từng được tải theo ngày publish, tùy format/behavior. Đây là nhóm dễ bị hiểu sai: “không có download event” không chứng minh package vô dụng. Có thể artifact chỉ được dùng theo lịch quý, release hiếm hoặc offline build.

Trước khi chọn criterion này, so với build cadence, support window và dependency inventories.

### 12.3. Replication

Cleanup policy chạy trên instance hiện tại không nhất thiết replicate hành động delete sang remote replicated repositories. Mỗi instance/repository cần policy và lifecycle review riêng theo hướng dẫn Content Replication.

### 12.4. Legacy database và advisory lịch sử

Sonatype từng công bố Critical Cleanup Policy Bug Advisory cho Nexus Repository 3.31.0–3.41.0 dùng H2/PostgreSQL và có cleanup policies áp dụng Component Age hoặc Component Usage; advisory nêu lỗi đã được sửa ở 3.41.1.

Đây là advisory lịch sử, không có nghĩa các bản hiện hành mặc định mắc lỗi. Khi vận hành instance legacy, cần đối chiếu version/database/criteria với advisory và upgrade path. Không chạy cleanup trên bản nằm trong affected range chỉ dựa vào preview; làm theo advisory và Sonatype Support.

## 13. Troubleshooting preview và cleanup

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không thấy nút Preview | UI/version/edition khác | Đối chiếu One UI/Classic UI docs và version |
| CSV rỗng | Không match hoặc lỗi preview/encoding | Kiểm tra policy, sample, logs và release notes |
| Preview timeout | Repository lớn hoặc query chậm | Ghi timeout, xem database/performance, scope |
| Preview count khác cleanup count | Snapshot thay đổi hoặc component usage/update | So timestamp, task logs và changes |
| Policy không dọn component dự kiến | Sai repository assignment, format hoặc criteria | Kiểm tra repository Cleanup section và criteria support |
| Quá nhiều component bị match | Policy quá rộng hoặc AND logic chưa hiểu | Xem CSV sample, thu hẹp criteria, chưa run |
| Component biến mất nhưng dung lượng không giảm | Soft delete chưa compact | Kiểm tra blob cleanup và compact tasks |
| Compact làm mất khả năng recover | Hard delete đã hoàn tất | Phục hồi từ backup nếu cần |
| Docker image pull theo digest lỗi sau cleanup | Manifest/layer đã bị garbage collection | Kiểm tra tag/reference và Docker cleanup task |
| Replica vẫn còn component | Cleanup cục bộ không replicate delete | Cấu hình cleanup riêng cho instance khác |
| 403 khi tạo/gán policy | Thiếu admin/repository edit privilege | Kiểm tra quyền cần thiết |

### 13.1. Asset matcher regex và preview

CSV preview có thể chịu ảnh hưởng URL encoding khi regex chứa ký tự đặc biệt. Sonatype Support đã ghi nhận trường hợp `+` trong asset matcher bị xử lý không đúng ở URL CSV preview; release notes 3.88.0–3.88.2 nêu các sửa lỗi cleanup preview cho regex ký tự đặc biệt.

Nếu regex preview bất thường:

1. Xác nhận chính xác regex và format.
2. Kiểm tra Nexus version/release notes.
3. So sánh preview UI với task/log trong môi trường test.
4. Không tự chỉnh internal endpoint trên production nếu chưa có hướng dẫn hỗ trợ.
5. Nâng cấp bản đã sửa hoặc mở support case theo quy trình.

### 13.2. Quy trình xử lý khi actual scope bất thường

1. Dừng/disable task tiếp theo theo runbook.
2. Ghi lại policy definition, repository và task log.
3. Xác định component bị soft-delete hay đã hard-delete.
4. Không chạy compact thêm khi đang điều tra.
5. Xác định backup/restore point.
6. Phục hồi theo hướng dẫn Nexus nếu cần.
7. Sửa policy trên lab, tạo preview mới và review độc lập.
8. Chỉ bật lại sau approval và regression test.

## 14. Bài thực hành: preview một cleanup policy trước khi áp dụng

### Điều kiện lab

- Nexus Repository lab hoặc staging;
- Một Maven hosted/proxy repository không chứa release production;
- Admin có quyền tạo policy và repository operator có quyền gán policy;
- Component test có độ tuổi/usage khác nhau;
- Backup/restore point của lab;
- Có thể xem task log và blob store metrics.

### Bước A — Tạo fixture

1. Publish một component mới.
2. Publish một component cũ hơn ngưỡng dự kiến.
3. Download một component cũ để thay đổi usage timestamp nếu format hỗ trợ.
4. Tạo package lab không còn được dùng.
5. Ghi component coordinates và timestamps vào fixture manifest.

### Bước B — Tạo policy

1. Chọn format và repository lab.
2. Chọn criterion phù hợp, ví dụ Component Age.
3. Nếu dùng nhiều criteria, ghi logic kết hợp.
4. Đặt tên/mô tả/owner.
5. Không gán policy vào production.

### Bước C — Preview

1. Mở Cleanup Policies trong UI của lab.
2. Chọn repository lab ở Preview Cleanup Policy Results.
3. Generate preview hoặc CSV nếu UI hỗ trợ.
4. Kiểm tra component cũ dự kiến có trong danh sách.
5. Kiểm tra component mới/đang sử dụng không match ngoài ý muốn.
6. Ghi count, sample, timestamp và policy version.

### Bước D — Thử snapshot thay đổi

1. Sau preview, tải một component đang nằm trong danh sách.
2. Thêm một component mới đủ điều kiện theo criteria.
3. Tạo preview lần hai.
4. So sánh count/list và giải thích chênh lệch.
5. Ghi nhận preview là snapshot, không phải audit guarantee.

### Bước E — Review và quyết định

1. Cho repository owner review danh sách.
2. Đối chiếu fixture manifest/lockfiles.
3. Điều chỉnh criteria nếu package cần giữ bị match.
4. Xác nhận backup/restore và approval.
5. Chọn APPLY/REVISE/REJECT.

### Bước F — Chạy cleanup trong lab

1. Gán policy cho repository lab.
2. Chạy/schedule cleanup task theo quy trình.
3. Kiểm tra task logs và soft-deleted components.
4. Chưa chạy compact cho tới khi đã kiểm tra khả năng recover.
5. Thử recovery theo lab procedure nếu có fixture bị đánh dấu nhầm.
6. Sau cùng mới chạy compact lab và quan sát storage reclamation.

### Phiếu kết quả

| Kiểm tra | Kết quả | Evidence |
| --- | --- | --- |
| Version/UI/database/format support | PASS/FAIL | Version inventory |
| Policy criteria và owner | PASS/FAIL | Policy definition |
| Preview generated | PASS/FAIL/BLOCKED | Preview/CSV reference |
| Component sample reviewed | PASS/FAIL | Review record |
| Snapshot difference understood | PASS/FAIL | Before/after report |
| Backup/restore available | PASS/FAIL | Backup reference |
| Cleanup soft delete | PASS/FAIL | Task log |
| Blob cleanup/compact | PASS/FAIL/NOT RUN | Task/storage metrics |
| Component recovery test | PASS/FAIL | Recovery evidence |

**Tiêu chí đạt:** xác định đúng khả năng preview; đọc được scope hoặc ghi rõ lý do không khả dụng; không nhầm timeout với empty result; review component sample; hiểu snapshot drift; backup/approval hoàn tất trước khi execution; phân biệt soft delete với hard delete.

## 15. Checklist production trước khi Apply

- [ ] Nexus version, edition, database và UI được xác minh.
- [ ] Repository format hỗ trợ criteria được chọn.
- [ ] Policy purpose, owner và retention requirement được ghi.
- [ ] Repository scope đúng hosted/proxy cần xử lý.
- [ ] Tất cả cleanup policies đang gán đã được review.
- [ ] Hiểu criteria được kết hợp theo logic AND.
- [ ] Preview thực hiện trên đúng repository và đúng policy revision.
- [ ] Timeout/CSV empty đã được phân biệt với zero-match.
- [ ] Preview count/sample đã được owner review.
- [ ] Release, rollback, legal hold và build legacy đã được kiểm tra.
- [ ] Component chưa từng download đã được xem xét riêng.
- [ ] Docker digest/tag cleanup đã được review nếu áp dụng.
- [ ] Backup database và blob store có thể restore.
- [ ] Change approval và execution window được xác nhận.
- [ ] Cleanup task schedule/enable state được kiểm tra.
- [ ] Soft delete, unused blob cleanup và compaction được phân biệt.
- [ ] Có người theo dõi task logs, component count và storage metrics.
- [ ] Có quy trình dừng task và phục hồi.
- [ ] Policy được rollout theo lab/canary trước khi mở rộng.
- [ ] Actual cleanup result được đối chiếu với preview snapshot.

## 16. Tài liệu tham khảo

Đối chiếu tài liệu Sonatype theo đúng Nexus Repository release:

1. [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): policy creation, criteria, assignment, preview, task flow và soft/hard delete.
2. [Tasks](https://help.sonatype.com/en/tasks.html): cleanup repositories, unused asset blobs và task scheduling.
3. [Cleanup Performance Data](https://help.sonatype.com/en/cleanup-performance-data.html): hiệu năng cleanup theo database/deployment.
4. [Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): retention, usage-based cleanup và repository hygiene.
5. [Critical Cleanup Policy Bug Advisory](https://help.sonatype.com/en/critical-cleanup-policy-bug-advisory.html): lỗi cleanup lịch sử ở Nexus 3.31.0–3.41.0 với H2/PostgreSQL; fixed in 3.41.1.
6. [Nexus Repository 3.88.0–3.88.2 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-88-0-release-notes.html): sửa lỗi cleanup preview với regex special characters và task logging.
7. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): repository configuration và các policy fields.
8. [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): backup/restore Nexus deployment.

## 17. Tổng kết

Preview là bước kiểm tra quan trọng trước khi áp dụng Cleanup Policy, nhưng chỉ có giá trị khi đúng version/UI/database/format hỗ trợ và người vận hành hiểu criteria. Các điều kiện thường được kết hợp theo AND; nhiều policy có thể chồng lấn trên cùng repository. Hãy xem danh sách component/path, kiểm tra release và dependency đang dùng, xác nhận repository scope và giữ lại báo cáo cùng timestamp.

Preview là snapshot chứ không phải audit guarantee: upload/download hoặc thay đổi policy trước lúc task chạy có thể làm actual result khác. Sau approval, cleanup task thường soft-delete metadata; unused asset cleanup và compact blob store là các bước riêng để xử lý blob và thu hồi storage. Với mọi thay đổi production, cần backup/restore được xác minh, rollout hẹp, theo dõi task logs và có quy trình dừng/phục hồi. Khi không có preview hoặc preview timeout, ghi rõ giới hạn và kiểm tra trên lab/support; không diễn giải trạng thái không có kết quả thành không có component bị ảnh hưởng.
