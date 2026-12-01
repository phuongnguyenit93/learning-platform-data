# Theo dõi lỗi sao lưu, bản quá hạn và trách nhiệm xử lý

Một hệ thống có thể hiển thị trạng thái backup job là `Success` nhưng vẫn không có bản sao dùng được để khôi phục. Job có thể chỉ sao lưu một phần dữ liệu, bản sao có thể chưa được chuyển sang vùng dự phòng, chuỗi incremental có thể thiếu một mắt xích hoặc khóa giải mã có thể không còn truy cập được. Ngược lại, một job thất bại chưa chắc đã làm mất khả năng khôi phục nếu vẫn còn restore point khác nằm trong giới hạn RPO. Đội vận hành cần theo dõi khả năng khôi phục thực tế, tuổi của bản sao và trách nhiệm xử lý khi một chính sách backup không còn được đáp ứng.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, theo dõi lỗi sao lưu và bản quá hạn là một phần của việc chứng minh dịch vụ có thể phục hồi sau mất dữ liệu, lỗi hạ tầng hoặc thao tác sai. Mỗi workload cần có owner, chính sách RPO/RTO, lịch backup, phạm vi dữ liệu, thời hạn lưu, tiêu chí xác định bản hợp lệ, cảnh báo và runbook. Operational Readiness Review (ORR) cần kiểm tra bằng chứng từ job, restore point, bản sao lưu trữ và diễn tập restore; đồng thời xác định ai tiếp nhận cảnh báo, ai khắc phục và ai chấp nhận rủi ro khi không thể đáp ứng mục tiêu.

## 1. Theo dõi backup để bảo đảm khả năng khôi phục

Backup monitoring không chỉ đếm số job thành công. Nó phải trả lời được các câu hỏi vận hành:

- Workload nào phải được sao lưu và dữ liệu nào nằm trong phạm vi?
- Restore point gần nhất có thể sử dụng được được tạo lúc nào?
- Bản sao có đầy đủ, nhất quán, mã hóa và được lưu ở vị trí phù hợp không?
- Chuỗi full/incremental/log backup có liên tục không?
- Bản sao đã được chuyển đến vùng hoặc tài khoản độc lập theo chính sách chưa?
- Lần restore gần nhất có thành công và đáp ứng RTO/RPO không?
- Khi job thất bại hoặc bản sao quá hạn, ai nhận cảnh báo và thời hạn xử lý là bao lâu?

Một backup job thành công chỉ là một sự kiện trong chuỗi bảo vệ dữ liệu. Khả năng phục hồi còn phụ thuộc vào tính toàn vẹn của dữ liệu, metadata, catalog, khóa mã hóa, quyền truy cập, phần mềm tương thích và quy trình restore.

### 1.1. Phân biệt các trạng thái

| Trạng thái | Ý nghĩa | Cách diễn giải vận hành |
|---|---|---|
| Job succeeded | Công cụ báo thao tác backup hoàn tất | Cần kiểm tra phạm vi, kích thước, vị trí và tính hợp lệ của restore point |
| Job failed | Job kết thúc với lỗi | Xác định có restore point trước đó còn trong RPO hay không và có retry an toàn không |
| Partial success | Chỉ một phần tài nguyên hoặc dữ liệu được sao lưu | Không coi toàn workload đã được bảo vệ; xác định phần thiếu |
| Skipped | Job không chạy do lịch, điều kiện hoặc cấu hình | Kiểm tra đây là hành vi được duyệt hay một lần bỏ lỡ ngoài dự kiến |
| Delayed/running too long | Job chưa hoàn tất trong thời gian bình thường | Theo dõi tiến độ, throughput, lock, quota và ảnh hưởng lên workload |
| Replication pending | Bản sao chưa đến đích dự phòng | Bản local có thể tồn tại nhưng yêu cầu offsite/cross-account chưa đạt |
| Validation failed | Bản sao tồn tại nhưng kiểm tra tính toàn vẹn hoặc catalog thất bại | Không tính là restore point đã được xác minh |
| Restore test failed | Thử khôi phục không thành công hoặc không đạt tiêu chí | Mở hành động khắc phục; đánh giá ảnh hưởng tới readiness |
| Overdue/stale | Không có restore point hợp lệ mới trong thời hạn quy định | Đánh giá mức vi phạm RPO và chuyển cấp theo mức độ quan trọng |

Tên trạng thái cụ thể phụ thuộc công cụ. Tổ chức cần ánh xạ trạng thái từ từng nền tảng về một mô hình chung để dashboard, alert và báo cáo ORR không hiểu khác nhau giữa các workload.

### 1.2. Job thành công và restore point có thể khôi phục là hai khái niệm khác nhau

Một job có thể hoàn tất nhưng tạo ra bản sao không đáp ứng mục tiêu khôi phục, ví dụ:

- Một database hoặc volume quan trọng bị loại khỏi selection.
- Snapshot được tạo nhưng application-consistent hook không chạy.
- Incremental backup tham chiếu đến một full backup đã bị xóa hoặc hết hạn.
- Transaction log backup bị gián đoạn, khiến không thể khôi phục đến thời điểm mong muốn.
- Bản sao chưa được copy ra vùng độc lập.
- Catalog hoặc metadata cần để tìm và ghép các phần backup bị thiếu.
- Encryption key hoặc credential không thể truy cập trong môi trường recovery.
- Bản sao bị corruption nhưng chưa có integrity check hoặc restore test phát hiện.

Do đó, dashboard nên hiển thị riêng job status, restore-point status, replication status và restore-validation status. Một workload chỉ được coi là có backup khỏe khi có restore point hợp lệ, còn trong retention, nằm ở vị trí yêu cầu và có các thành phần cần thiết để khôi phục.

## 2. Xác định chính sách và mục tiêu cần giám sát

Không thể cảnh báo bản sao quá hạn nếu chưa biết hạn nào là phù hợp. Chính sách backup phải bắt đầu từ yêu cầu nghiệp vụ và phân loại dữ liệu.

### 2.1. RPO và RTO

**Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian trước sự cố. Nếu RPO là 4 giờ, quy trình bảo vệ phải giữ được một restore point có thể khôi phục sao cho khoảng dữ liệu có nguy cơ mất không vượt quá 4 giờ theo định nghĩa của workload.

**Recovery Time Objective (RTO)** là thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động được xác định. RTO không chỉ là thời gian chạy lệnh restore; nó có thể gồm phát hiện, phê duyệt, cấp hạ tầng, lấy backup, khôi phục dữ liệu, kiểm tra tính nhất quán, chuyển traffic và xác nhận nghiệp vụ.

RPO/RTO cần được Service Owner và chủ sở hữu dữ liệu xác nhận theo tác động kinh doanh. Không nên tự đặt mục tiêu chỉ dựa trên khả năng của công cụ backup.

### 2.2. Xác định restore-point freshness

Một chỉ số hữu ích là tuổi của restore point hợp lệ gần nhất:

\[
BackupAge = Now - Timestamp(LastValidatedRecoverablePoint)
\]

`LastValidatedRecoverablePoint` phải là điểm khôi phục đáp ứng phạm vi dữ liệu, chuỗi phụ thuộc, integrity check và yêu cầu vị trí lưu trữ. Không dùng thời điểm job bắt đầu hoặc job thành công gần nhất nếu restore point đó chưa được xác minh.

Có thể theo dõi thêm:

- **Backup completion lag:** độ trễ từ thời điểm dự kiến đến lúc job hoàn tất.
- **Replication lag:** độ trễ giữa bản sao nguồn và bản sao ở vị trí dự phòng.
- **Log backup gap:** khoảng trống giữa các transaction log hoặc journal backup.
- **Restore validation age:** thời gian từ lần kiểm tra restore thành công gần nhất.
- **Retention coverage:** thời gian lịch sử dữ liệu thực tế còn có thể khôi phục.
- **Recovery test duration:** thời gian thực tế để hoàn thành một lần phục hồi thử.

Một workload có job chạy đều nhưng validation đã quá cũ vẫn có rủi ro. Tương tự, bản sao mới có thể tồn tại nhưng bản sao ở tài khoản độc lập chưa được chuyển xong.

### 2.3. Thiết lập ngưỡng theo RPO và lịch backup

Giả sử workload có RPO 4 giờ và backup định kỳ mỗi giờ. Ngưỡng cảnh báo phải tính đến thời gian job, thời gian copy, validation và khoảng dự phòng trước khi restore point vượt RPO. Không nên đợi đến khi tuổi backup đúng 4 giờ mới gửi cảnh báo, vì lúc đó có thể không còn đủ thời gian khắc phục.

Một mô hình tham khảo:

| Mức | Điều kiện ví dụ | Hành động |
|---|---|---|
| Healthy | Restore point hợp lệ còn mới hơn ngưỡng cảnh báo sớm | Theo dõi bình thường |
| Warning | Job trễ hoặc backup age gần ngưỡng nội bộ | Tạo ticket, thông báo owner, kiểm tra nguyên nhân |
| Critical | Backup age hoặc log gap có nguy cơ/vượt RPO | Gọi on-call, đánh giá incident và khôi phục backup pipeline |
| Unprotected | Không có restore point hợp lệ hoặc thiếu chuỗi/khóa quan trọng | Kích hoạt xử lý khẩn cấp, thông báo Service Owner và người có thẩm quyền |
| Recovery unverified | Bản sao có nhưng restore validation quá hạn hoặc thất bại | Tạm coi khả năng phục hồi chưa được chứng minh; ưu tiên restore test và khắc phục |

Các ngưỡng phải được tính theo tần suất job, thời gian chạy dài nhất, thời gian replication và mức độ quan trọng. Với workload cần RPO gần bằng không, backup định kỳ có thể không đủ; cần kết hợp replication, log shipping hoặc cơ chế bảo vệ liên tục và vẫn phải kiểm thử phục hồi.

## 3. Lập inventory và gắn owner cho từng workload

Một hệ thống backup có thể bảo vệ hàng trăm database, volume, object store và ứng dụng. Nếu inventory không đầy đủ, dashboard xanh chỉ phản ánh những gì công cụ biết đến; workload chưa được đăng ký có thể hoàn toàn không được giám sát.

### 3.1. Trường thông tin tối thiểu

Mỗi workload hoặc tập dữ liệu cần có hồ sơ gồm:

- Service name, environment, account/subscription, region và resource identifier.
- Service Owner, Data Owner, technical owner và đội trực hỗ trợ.
- Phân loại dữ liệu, mức độ quan trọng và yêu cầu retention.
- RPO, RTO, lịch backup và thời gian hoàn tất dự kiến.
- Phương pháp backup: full, incremental, differential, snapshot, log/journal hoặc continuous protection.
- Phạm vi được bảo vệ và các tài nguyên bị loại trừ có phê duyệt.
- Backup repository, vùng lưu trữ, tài khoản độc lập và trạng thái replication.
- Encryption key, catalog, credential và các dependency cần cho restore.
- Chính sách immutability/retention lock nếu áp dụng.
- Restore runbook, lần restore test gần nhất và kết quả.
- Alert route, escalation contact và ticket queue.

Inventory có thể được quản lý trong CMDB, backup catalog hoặc hệ thống asset management. Cần đồng bộ với service ownership và có cơ chế phát hiện tài nguyên mới chưa được đưa vào policy.

### 3.2. Tránh workload mồ côi

Workload mồ côi là tài nguyên không có owner rõ ràng hoặc không được liên kết với một chính sách backup. Những workload này thường xuất hiện sau migration, đổi tên service, tạo môi trường tạm hoặc chuyển giao giữa các đội.

Có thể phát hiện bằng cách đối chiếu:

- Inventory tài nguyên đang hoạt động với danh sách backup policy.
- Tag owner/environment/service với backup catalog.
- Database, volume và storage mới được tạo với danh sách đã đăng ký.
- Tài nguyên có backup nhưng không còn service owner.
- Service có trong danh mục nhưng không có restore point gần đây.

Tài nguyên chưa có owner cần được chuyển cấp cho đội quản lý nền tảng hoặc người phụ trách danh mục dịch vụ. Không tự ý bỏ qua cảnh báo chỉ vì không tìm được người nhận.

### 3.3. Phân tầng theo mức độ quan trọng

Không nhất thiết mọi dữ liệu có cùng lịch backup. Có thể phân tầng:

| Tier tham khảo | Ví dụ | Cách bảo vệ thường cần |
|---|---|---|
| Tier 0 / Critical | Ledger, identity, dữ liệu giao dịch cốt lõi | RPO/RTO chặt, nhiều lớp bảo vệ, bản sao độc lập, kiểm thử restore thường xuyên |
| Tier 1 / High | Database nghiệp vụ chính, cấu hình production | Backup định kỳ, log backup/replication phù hợp, immutable/offsite copy |
| Tier 2 / Standard | Dữ liệu tham chiếu, báo cáo, file nghiệp vụ | Lịch backup và retention theo nhu cầu phục hồi đã duyệt |
| Tier 3 / Rebuildable | Cache có thể tái tạo, artifact có nguồn chuẩn | Có thể không cần backup truyền thống; phải chứng minh khả năng dựng lại |

Tên tier chỉ là ví dụ. Mỗi tier cần được ánh xạ tới RPO/RTO, retention, tần suất restore test và mức cảnh báo cụ thể. Không mặc định cache hoặc dữ liệu có thể tái tạo là không cần quản lý; cần có bằng chứng rằng nguồn chuẩn và quy trình rebuild thực sự tồn tại.

## 4. Theo dõi lịch backup và phát hiện job thất bại

Job backup có nhiều trạng thái và nguyên nhân lỗi. Theo dõi cần nhận biết cả job thất bại rõ ràng lẫn job không chạy, chạy quá lâu hoặc hoàn tất một phần.

### 4.1. Các kiểu lỗi thường gặp

| Nhóm lỗi | Ví dụ nguyên nhân | Tín hiệu cần thu thập |
|---|---|---|
| Scheduler | Lịch không kích hoạt, timezone sai, job bị disable | Expected start, actual start, missed-run count |
| Authentication/authorization | Credential hết hạn, role bị thu hồi, policy đổi | Auth error, principal, resource scope |
| Capacity/quota | Repository đầy, API quota, concurrency limit | Free capacity, quota usage, queue time |
| Network | Timeout, DNS, route hoặc firewall | Connection error, retry, transfer rate |
| Source workload | Database lock, snapshot hook thất bại, workload bận | Snapshot status, lock wait, application hook result |
| Data/integrity | Corrupt block, checksum mismatch, catalog lỗi | Validation result, checksum, catalog status |
| Dependency | KMS, storage, backup coordinator hoặc agent lỗi | Dependency health, service status, version |
| Retention/replication | Copy bị trễ, lifecycle xóa sai, object lock không áp dụng | Destination status, replication lag, retention metadata |
| Configuration | Sai selection, exclude nhầm, lịch hoặc retention sai | Policy version, resource coverage, config diff |

Phân loại nguyên nhân giúp route ticket đúng đội. Ví dụ, lỗi quyền trên backup repository có thể thuộc Platform/Security; lỗi application-consistent snapshot có thể cần Database Owner; dung lượng đích có thể thuộc Storage/Backup Operations.

### 4.2. Theo dõi job dự kiến và job thực tế

Chỉ nhận event thất bại là chưa đủ. Nếu scheduler không chạy, sẽ không có job event để báo lỗi. Với mỗi policy, hệ thống monitoring cần biết:

- Lần chạy kế tiếp được lên lịch lúc nào.
- Job phải bắt đầu trong khoảng thời gian nào.
- Thời gian chạy bình thường và giới hạn tối đa.
- Khi nào job được coi là missed hoặc stuck.
- Khi nào job retry và retry tối đa bao nhiêu lần.
- Restore point phải sẵn sàng trước thời hạn nào để giữ RPO.

Một watchdog có thể đối chiếu lịch kỳ vọng với heartbeat hoặc job execution record. Khi quá thời gian cho phép mà không có lần chạy tương ứng, tạo cảnh báo missed backup.

### 4.3. Kiểm tra backup một phần

Với workload có nhiều database, volume hoặc thành phần, job tổng thể có thể báo thành công dù một phần tài nguyên thất bại. Theo dõi ở cấp resource hoặc dataset:

- Số lượng tài nguyên dự kiến và số lượng được bảo vệ.
- Số lượng snapshot/backup point tạo thành công.
- Thành phần bị skip hoặc exclude.
- Kích thước dữ liệu và biến động bất thường.
- Kết quả consistency hook và validation.

Nếu một database quan trọng bị bỏ qua, trạng thái toàn workload phải phản ánh thiếu bảo vệ. Không lấy trung bình tỷ lệ thành công để che một thành phần critical thất bại.

### 4.4. Kiểm tra chuỗi backup

Với incremental, differential hoặc transaction log backup, cần xác minh chuỗi phụ thuộc. Một điểm restore có thể cần full backup nền, một số incremental và log liên tục đến thời điểm đích.

Theo dõi:

- Full backup nền còn tồn tại và còn trong retention.
- Incremental/differential tham chiếu đúng chain và không thiếu segment.
- Transaction log/journal không có gap vượt chính sách.
- Metadata/catalog có thể tìm và ghép đúng các thành phần.
- Các bản sao đã được copy tới destination yêu cầu.
- Công cụ và phiên bản cần thiết để restore vẫn khả dụng.

Không đánh dấu một chuỗi là khỏe chỉ vì mỗi job riêng lẻ đều xanh. Cần xác minh có thể dựng được restore point tại thời điểm mong muốn.

## 5. Nhận diện bản sao quá hạn và không còn đủ khả năng bảo vệ

“Bản sao quá hạn” cần được định nghĩa theo chính sách và mục tiêu phục hồi. Một file backup cũ không nhất thiết là lỗi nếu retention yêu cầu giữ lịch sử dài; điều cần cảnh báo là thiếu restore point mới trong giới hạn RPO hoặc thiếu bản sao ở vị trí cần thiết.

### 5.1. Các dạng stale/overdue

- **Freshness overdue:** restore point hợp lệ gần nhất quá cũ so với ngưỡng của workload.
- **Schedule overdue:** một hoặc nhiều kỳ backup dự kiến đã bị bỏ lỡ.
- **Log-chain gap:** log backup không liên tục, làm giảm thời điểm có thể phục hồi.
- **Offsite overdue:** bản local mới nhưng bản sao độc lập/cross-region chưa cập nhật.
- **Validation overdue:** restore point chưa được kiểm tra integrity hoặc restore trong khoảng thời gian yêu cầu.
- **Retention gap:** bản sao lịch sử bị xóa sớm hoặc không còn đủ số ngày/phiên bản theo policy.
- **Key/catalog overdue:** khóa, metadata hoặc công cụ cần để restore không còn sẵn sàng.

Dashboard nên phân biệt các dạng này. Một chỉ số “last backup age” duy nhất không thể diễn tả toàn bộ khả năng phục hồi.

### 5.2. Tính tuổi backup có thể khôi phục

Ví dụ, database có RPO 4 giờ. Job full chạy mỗi ngày, log backup mỗi 15 phút và bản sao log được copy ra tài khoản recovery. Restore point hợp lệ gần nhất có thể phụ thuộc vào full gần nhất cùng toàn bộ log chain sau đó. Nếu log copy bị dừng 90 phút, tuổi restore point có thể tăng dù full backup hôm qua vẫn tồn tại.

Vì vậy, cần xác định timestamp của điểm khôi phục thực sự có thể dựng được, không chỉ timestamp của file mới nhất. Với một số nền tảng, công cụ backup có thể cung cấp `latest_recoverable_time`; nếu không, cần logic tổng hợp dựa trên chain và validation.

### 5.3. Phân biệt quá hạn với bản sao hết retention

Hai khái niệm khác nhau:

- **Overdue:** không tạo được restore point mới đúng lịch hoặc trong giới hạn freshness.
- **Expired/retention removed:** bản sao cũ bị xóa theo chính sách vòng đời.

Việc xóa bản sao cũ là bình thường nếu vẫn giữ đủ coverage. Nhưng nếu retention policy hoặc lifecycle rule xóa nhầm full backup nền trong khi incremental vẫn còn, chuỗi restore có thể bị phá vỡ. Cần giám sát retention coverage và dependency, không chỉ số lượng object.

### 5.4. Theo dõi bản sao độc lập và bất biến

Đối với workload quan trọng, bản sao có thể cần được lưu ở tài khoản, subscription, region hoặc hệ thống có ranh giới quyền riêng biệt. Theo dõi riêng:

- Copy/replication hoàn tất và timestamp ở destination.
- Quyền xóa hoặc sửa object có bị giới hạn theo chính sách không.
- Immutability, retention lock hoặc cơ chế chống sửa/xóa có hiệu lực không.
- Bản sao có thể truy cập khi tài khoản production bị khóa hoặc bị xâm phạm không.
- Khóa giải mã và quyền recovery có thể dùng độc lập không.
- Bản sao có bị lifecycle rule hoặc administrator ngoài dự kiến xóa không.

Một bản sao trong cùng account và cùng quyền quản trị có thể không bảo vệ được trước sự cố compromise toàn account. Cần đánh giá failure domain và threat model thực tế.

## 6. Xác minh tính toàn vẹn và khả năng restore

Backup chỉ có giá trị khi có thể khôi phục dữ liệu đúng. Xác minh nên có nhiều lớp vì mỗi lớp phát hiện một loại lỗi khác nhau.

### 6.1. Integrity check

Integrity check có thể bao gồm checksum, manifest, metadata validation, catalog consistency hoặc công cụ verify của nhà cung cấp. Nó giúp phát hiện corruption hoặc thiếu thành phần, nhưng không chứng minh ứng dụng sau restore hoạt động đúng.

Kết quả cần lưu timestamp, restore point ID, phạm vi dữ liệu, công cụ/phiên bản, kết quả và lỗi. Nếu integrity check chỉ chạy trên một phần dữ liệu, báo cáo cần ghi rõ phạm vi.

### 6.2. Restore test

Restore test đưa dữ liệu về một môi trường tách biệt và xác minh có thể đọc hoặc khởi động thành công. Một bài test tốt cần:

- Chọn restore point theo policy và một số điểm bất thường hoặc ngẫu nhiên.
- Khôi phục đầy đủ các thành phần phụ thuộc.
- Xác minh checksum, row count, schema, object count hoặc đối soát nghiệp vụ.
- Kiểm tra quyền, khóa mã hóa, catalog và công cụ restore.
- Đo thời gian từng giai đoạn so với RTO.
- Xác định timestamp dữ liệu sau restore so với RPO.
- Ghi lại lỗi, workaround và hành động khắc phục.

Không nên restore đè lên production để kiểm tra định kỳ. Dùng sandbox hoặc recovery environment được kiểm soát, có giới hạn quyền và dữ liệu phù hợp.

### 6.3. Restore test không thay thế DR exercise

Restore một database đơn lẻ xác minh một phần quy trình. Diễn tập disaster recovery có thể cần phục hồi cả network, identity, secrets, application runtime, DNS, dependency và traffic routing. ORR cần phân biệt bằng chứng restore test với bằng chứng khôi phục dịch vụ end-to-end.

### 6.4. Xác minh sau restore

Kiểm tra kỹ thuật có thể gồm database mở được, schema hợp lệ, object đọc được và transaction log replay hoàn tất. Kiểm tra nghiệp vụ có thể gồm đối chiếu tổng tiền, số lượng đơn, trạng thái giao dịch hoặc tính liên tục của dữ liệu theo một quy tắc được Data Owner xác nhận.

Với dữ liệu có tính nhất quán giữa nhiều hệ thống, cần kiểm tra quan hệ tham chiếu và thứ tự khôi phục. Khôi phục database đơn hàng mà không khôi phục hoặc đối soát payment ledger có thể tạo trạng thái không nhất quán dù cả hai bản backup đều restore thành công riêng lẻ.

## 7. Thiết kế dashboard và chỉ số backup health

Dashboard cần hiển thị được trạng thái theo service, workload, environment, policy và mức độ quan trọng. Tránh chỉ hiển thị một tổng số job thành công cho toàn tổ chức.

### 7.1. Chỉ số nên theo dõi

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Coverage | Protected workload ratio, unprotected resource count | Có bao nhiêu workload trong inventory được gắn policy hợp lệ |
| Execution | Job success/failure/partial/missed, duration | Job có chạy và hoàn tất theo lịch không |
| Freshness | Age of latest validated recoverable point | Restore point gần nhất còn dùng được mới đến đâu |
| Chain | Log gap, missing segment, chain validation | Có thể dựng điểm khôi phục cần thiết không |
| Replication | Destination lag, copy failure, offsite point age | Bản sao độc lập có theo kịp không |
| Retention | Recovery coverage days, expired/early-deleted points | Lịch sử cần thiết có còn không |
| Integrity | Checksum/verification failure | Dữ liệu backup có dấu hiệu corruption không |
| Restore | Restore test pass rate, restore duration, last test age | Có chứng minh được khả năng khôi phục không |
| Capacity | Repository free space, growth, quota, throughput | Hệ thống backup có đủ năng lực tiếp tục chạy không |
| Security | Encryption status, immutable copy status, access audit | Bản sao có được bảo vệ theo policy không |

Metric phải có nhãn workload/service và mức độ quan trọng nhưng không đưa dữ liệu nhạy cảm hoặc credential vào label. Dashboard cần cho phép drill down từ trạng thái tổng thể đến job, restore point, resource và lỗi cụ thể.

### 7.2. Theo dõi xu hướng thay vì chỉ trạng thái tức thời

Một job thành công hôm nay không xóa được rủi ro của ba lần thất bại trước đó nếu restore point gần nhất vẫn quá cũ. Theo dõi chuỗi thời gian:

- Số lần backup liên tiếp thất bại.
- Backup age và log gap qua các cửa sổ.
- Tốc độ tăng repository và thời gian còn lại trước khi đầy.
- Replication lag và thời gian copy trung bình.
- Restore test age và tỷ lệ thất bại theo workload.
- Tỷ lệ workload không có owner hoặc không có policy.

Một repository tăng dung lượng bất thường có thể làm job chậm dần và cuối cùng thất bại. Theo dõi capacity trend giúp xử lý trước khi backup window bị vượt.

### 7.3. Định nghĩa backup SLI/SLO

Có thể xác định SLI cho:

- Tỷ lệ workload critical có restore point hợp lệ trong RPO.
- Tỷ lệ job hoàn tất trong backup window.
- Tỷ lệ restore test đạt tiêu chí trong kỳ.
- Tỷ lệ bản sao offsite/immutable hoàn tất trong thời hạn.
- Tỷ lệ workload có owner và runbook đầy đủ.

Ví dụ SLO nội bộ có thể yêu cầu 99% số ngày trong tháng, mỗi workload Tier 1 có ít nhất một restore point hợp lệ với tuổi nhỏ hơn RPO đã phê duyệt. Mẫu số, cách tính ngày có maintenance, xử lý workload mới và ngoại lệ cần được định nghĩa. Không dùng một SLO tổng hợp để che workload critical bị vi phạm.

## 8. Thiết kế cảnh báo, ticket và chuyển cấp

Alert cần giúp người nhận biết điều gì đang bị đe dọa, workload nào bị ảnh hưởng và hành động đầu tiên là gì. Cảnh báo chung như “backup failed” không đủ để phân công xử lý.

### 8.1. Nguyên tắc alert

Một alert nên chứa:

- Service/workload, environment, resource ID và backup policy.
- Loại lỗi: job failed, missed, partial, chain gap, replication lag, stale point hoặc restore validation failed.
- RPO/RTO liên quan và mức backup age hiện tại.
- Restore point hợp lệ gần nhất và thời điểm expected next run.
- Tác động dự kiến nếu không xử lý trước deadline.
- Owner, on-call route, ticket queue và runbook link.
- Job/run ID, error code và liên kết log an toàn.

Không đưa password, token, encryption key hoặc dữ liệu nhạy cảm vào alert payload. Alert cần cung cấp định danh và link đến hệ thống có quyền truy cập phù hợp.

### 8.2. Cấp độ cảnh báo

| Mức | Tình huống tham khảo | Người nhận và hành động |
|---|---|---|
| Info | Job hoàn tất và restore point được xác minh | Lưu trạng thái, cập nhật dashboard |
| Warning | Job trễ một kỳ nhưng vẫn còn restore point trong RPO | Ticket cho Backup Operations và workload owner |
| High | Nhiều lần thất bại, replication lag hoặc freshness gần vi phạm RPO | On-call xử lý trong thời hạn ưu tiên, thông báo Service Owner |
| Critical | Không còn restore point hợp lệ trong RPO hoặc thiếu bản sao độc lập bắt buộc | Kích hoạt incident, điều phối Platform/Storage/Data Owner và quản lý rủi ro |
| Recovery blocked | Restore test thất bại, thiếu key/catalog hoặc không đạt RTO | Chuyển cấp tới incident/recovery lead, ưu tiên khôi phục khả năng restore |

Mức cụ thể phải phù hợp quy trình incident của tổ chức. Một lỗi backup có thể trở thành incident dù chưa có outage sản phẩm, vì khả năng phục hồi của dữ liệu đang bị suy giảm.

### 8.3. Tránh alert fatigue

Gộp các lỗi retry thuộc cùng một job, nhưng không gộp mất các workload khác nhau hoặc vi phạm RPO độc lập. Dùng deduplication theo workload/policy/run ID; tự đóng cảnh báo khi restore point hợp lệ mới được xác minh, không chỉ khi job mới báo success.

Nếu lỗi kéo dài, alert phải được nhắc lại hoặc escalated theo thời gian. Không tự động resolve khi job retry thành công nếu chain, replication hoặc validation vẫn chưa đạt.

### 8.4. Ticket cần có điều kiện đóng rõ

Ticket backup incident nên ghi:

- Workload và restore point bị ảnh hưởng.
- Nguyên nhân đã xác định hoặc giả thuyết đang kiểm tra.
- Mức độ vi phạm RPO/retention/replication.
- Biện pháp khắc phục và người thực hiện.
- Kết quả job mới, integrity check và restore-point validation.
- Có cần restore test bổ sung hay không.
- Rủi ro còn lại, owner chấp nhận và thời hạn.

Không đóng ticket chỉ vì job chạy lại thành công. Cần chứng minh trạng thái bảo vệ đã trở lại đúng policy.

## 9. Quy trình xử lý lỗi backup và bản quá hạn

Runbook cần có trình tự giúp đội trực khôi phục bảo vệ dữ liệu mà không vô tình làm hỏng chain hoặc xóa bản sao còn cần thiết.

### Bước 1: Xác định phạm vi và mức độ ảnh hưởng

Xác định workload, dataset, tier, RPO/RTO, policy, job ID và thời điểm restore point hợp lệ gần nhất. Kiểm tra lỗi ảnh hưởng một resource, toàn policy, repository hay dịch vụ backup chung.

### Bước 2: Kiểm tra chuỗi khôi phục còn sử dụng được

Xác minh full/incremental/log chain, catalog, integrity, encryption key, destination copy và retention. Ghi nhận điểm khôi phục cuối cùng có thể dựng được. Tránh xóa, ghi đè hoặc khởi tạo lại chain trước khi hiểu tác động.

### Bước 3: Phân loại nguyên nhân

Kiểm tra scheduler, agent, credential, permission, network, quota, storage capacity, source workload, consistency hook, KMS, catalog và thay đổi cấu hình gần đây. Dùng error code và log từ đúng job/run; không phỏng đoán chỉ dựa trên trạng thái tổng quát.

### Bước 4: Khôi phục pipeline theo cách an toàn

Tùy nguyên nhân, có thể sửa credential, cấp lại quyền, giải phóng dung lượng theo chính sách, tăng quota, khắc phục network, restart agent hoặc điều chỉnh backup window. Nếu cần chạy lại, xác nhận job có thể retry an toàn và không làm hỏng chain hoặc gây tải quá mức lên production.

### Bước 5: Xác minh restore point mới

Sau khi job hoàn tất, kiểm tra phạm vi, timestamp, chain, checksum/validation và replication destination. Nếu policy yêu cầu, chạy restore test trong recovery environment. Chỉ khi đạt các điều kiện mới cập nhật trạng thái workload thành healthy.

### Bước 6: Đánh giá rủi ro còn lại và thông báo

Nếu RPO đã bị vi phạm hoặc không còn bản sao độc lập, thông báo Service Owner, Data Owner và người có thẩm quyền. Ghi rõ khoảng dữ liệu có nguy cơ mất, phương án bảo vệ tạm thời và thời điểm dự kiến trở lại trạng thái an toàn.

### Bước 7: Ngăn tái diễn

Tạo action cho nguyên nhân gốc: alert missed job, capacity planning, credential lifecycle, policy validation, automation hoặc sửa runbook. Theo dõi action đến khi có bằng chứng đã khắc phục.

```mermaid
flowchart TD
    A[Backup alert hoặc overdue] --> B[Xác định workload, RPO và restore point gần nhất]
    B --> C[Kiểm tra chain, catalog, key và destination]
    C --> D[Phân loại nguyên nhân]
    D --> E[Khắc phục scheduler, quyền, network, quota hoặc storage]
    E --> F[Chạy backup/retry có kiểm soát]
    F --> G[Validate integrity, chain và replication]
    G --> H{Restore point đáp ứng policy?}
    H -->|Không| I[Escalate incident và tiếp tục recovery]
    H -->|Có| J[Restore test nếu policy yêu cầu]
    J --> K[Cập nhật dashboard, ticket và owner]
    I --> L[Thông báo rủi ro và theo dõi action]
    K --> L
```

## 10. Phân công trách nhiệm và quyền quyết định

Backup là trách nhiệm liên đội. Backup Operations có thể sở hữu nền tảng và job scheduler, nhưng Service Owner vẫn chịu trách nhiệm về yêu cầu phục hồi của dịch vụ; Data Owner quyết định yêu cầu bảo vệ và retention của dữ liệu; Platform/Storage/Security quản lý các thành phần nền tảng tương ứng.

### 10.1. Vai trò thường gặp

| Vai trò | Trách nhiệm chính |
|---|---|
| Service Owner | Xác nhận mức độ quan trọng, RPO/RTO, chấp nhận rủi ro và điều phối giữa các đội |
| Data Owner | Xác định phạm vi dữ liệu, retention, tính nhất quán và tiêu chí kiểm tra sau restore |
| Backup Operations | Quản lý policy/job, theo dõi execution, xử lý lỗi nền tảng và duy trì dashboard |
| Platform/Infrastructure Owner | Bảo đảm storage, network, account, compute và quyền phục vụ backup/restore |
| Database/Application Owner | Chuẩn bị application-consistent backup, kiểm tra dữ liệu và khắc phục lỗi ở workload |
| Security/IAM/KMS Owner | Quản lý quyền, encryption key, immutable policy và audit |
| Operations/SRE On-call | Tiếp nhận alert, điều phối xử lý, cập nhật incident và xác minh service health |
| Recovery Lead | Điều phối restore/DR exercise khi cần phục hồi dịch vụ hoặc dữ liệu quan trọng |

### 10.2. Ma trận RACI tham khảo

`R` là người thực hiện, `A` là người chịu trách nhiệm cuối cùng, `C` là người được tham vấn và `I` là người cần được thông báo. Tổ chức cần chỉ định một `A` duy nhất cho từng hoạt động.

| Hoạt động | Service Owner | Data Owner | Backup Ops | Platform | Security/KMS | Operations |
|---|---:|---:|---:|---:|---:|---:|
| Xác định RPO/RTO | A | C | C | C | I | C |
| Đăng ký workload và phạm vi dữ liệu | A | R | R | C | C | I |
| Thiết kế backup policy | C | A | R | C | C | I |
| Vận hành scheduler và job | I | I | A/R | C | C | R |
| Khắc phục lỗi storage/network | I | I | R | A/R | C | C |
| Xử lý lỗi quyền hoặc key | I | C | R | C | A/R | C |
| Xác minh dữ liệu sau restore | C | A/R | C | C | C | R |
| Diễn tập restore/DR | A | R | R | R | C | R |
| Chấp nhận rủi ro vi phạm RPO | A | C | C | C | C | I |
| Cập nhật runbook và action | A | C | R | R | C | R |

Ma trận cần được điều chỉnh theo cơ cấu thật. Không nên để “đội backup” trở thành owner mặc định của mọi quyết định dữ liệu hoặc chấp nhận rủi ro nghiệp vụ. Khi không rõ ai là `A`, ticket phải được chuyển cấp cho Service Owner hoặc người quản lý danh mục dịch vụ để chỉ định.

### 10.3. SLA xử lý và escalation

Mỗi tier cần thời hạn tiếp nhận và xử lý khác nhau. Ví dụ, một workload Tier 0 không có restore point hợp lệ trong RPO cần escalation ngay; một workload Tier 3 có thể dùng hàng đợi hỗ trợ thông thường nếu đã có phương án rebuild được chứng minh.

SLA nội bộ cần định nghĩa:

- Thời gian acknowledge alert.
- Thời gian bắt đầu điều tra và thời gian cập nhật trạng thái.
- Điều kiện chuyển từ ticket sang incident.
- Người có quyền phê duyệt thay đổi khẩn cấp hoặc restore.
- Thời gian thông báo cho Service Owner/Data Owner.
- Điều kiện chấp nhận rủi ro tạm thời và thời hạn phải khắc phục.

Không dùng một SLA chung cho mọi workload. Mức ưu tiên phải dựa trên RPO/RTO, dữ liệu bị ảnh hưởng, restore point còn lại và failure domain của nền tảng backup.

## 11. Quản lý retention và dung lượng repository

Backup monitoring cần phát hiện cả rủi ro không tạo được bản sao mới và rủi ro bản sao cũ bị xóa sai hoặc không đủ dung lượng để duy trì lịch.

### 11.1. Theo dõi retention coverage

Retention policy có thể gồm số ngày, số phiên bản, lịch giữ bản daily/weekly/monthly hoặc yêu cầu lưu lâu hơn theo chính sách dữ liệu. Theo dõi:

- Số restore point còn lại theo từng workload.
- Khoảng thời gian lịch sử có thể khôi phục.
- Bản full nền và các incremental/log phụ thuộc.
- Bản sao immutable và thời hạn lock.
- Lịch lifecycle deletion và các ngoại lệ được duyệt.
- Trạng thái legal hold hoặc yêu cầu giữ dữ liệu đặc biệt.

Không xóa thủ công bản sao để giải phóng dung lượng nếu chưa đánh giá dependency và retention. Một bản full cũ có thể là nền cho nhiều incremental; xóa nó có thể làm hỏng nhiều điểm khôi phục.

### 11.2. Capacity planning

Repository đầy có thể khiến nhiều workload cùng thất bại. Dự báo dung lượng cần tính đến:

- Dung lượng nguồn và tốc độ tăng dữ liệu.
- Tỷ lệ thay đổi block/object giữa các lần backup.
- Compression và deduplication thực tế.
- Số bản full, incremental, log và bản sao ở destination.
- Retention, immutable lock và thời gian overlap khi migration.
- Tăng trưởng workload, backup window và throughput mạng.

Theo dõi free capacity, tốc độ tăng, throughput, thời gian còn lại trước khi đầy và quota. Cảnh báo sớm cần đủ thời gian mở rộng storage hoặc điều chỉnh lịch có phê duyệt.

### 11.3. Thay đổi retention có kiểm soát

Rút ngắn retention có thể làm mất khả năng phục hồi về một mốc lịch sử cần thiết; kéo dài retention làm tăng chi phí và bề mặt dữ liệu nhạy cảm. Mọi thay đổi cần có lý do, owner, phê duyệt, đánh giá pháp lý/bảo mật nếu liên quan và kiểm tra tác động lên chain.

Nếu policy được thay đổi, dashboard phải cho biết phiên bản policy và thời điểm có hiệu lực. Không đánh giá một workload theo retention cũ khi policy mới đã được áp dụng.

## 12. Ví dụ: xử lý backup database checkout quá hạn

Giả sử database checkout thuộc Tier 1, có RPO 4 giờ và RTO 2 giờ. Backup full chạy hàng ngày, transaction log backup chạy mỗi 15 phút và bản sao được replicate sang một account recovery riêng. Monitoring phát hiện log backup không được copy sang destination trong 75 phút.

**Phát hiện:** dashboard cho thấy job tạo log ở nguồn vẫn thành công nhưng replication lag tăng. Restore point có thể khôi phục ở account recovery cũ dần; cảnh báo High được gửi cho Backup Operations và Database Owner trước khi chạm ngưỡng RPO.

**Điều tra:** Backup Operations kiểm tra job ID, destination error và throughput. Platform xác định credential của replication role hết hạn sau một thay đổi IAM. Security/IAM xác nhận principal và cấp lại quyền đúng phạm vi theo quy trình. Nhóm kiểm tra full backup nền, log chain và catalog để bảo đảm các segment chưa bị mất.

**Khắc phục:** sau khi quyền được sửa, replication tiếp tục copy các segment còn thiếu theo thứ tự. Nhóm theo dõi lag đến khi destination có đầy đủ log và công cụ báo một latest recoverable point nằm trong RPO. Không xóa hoặc tạo lại chain trước khi xác minh các segment hiện có.

**Xác minh:** Backup Operations chạy integrity check; Database Owner và Operations thực hiện restore test theo policy trong recovery environment, đo thời gian restore và đối chiếu dữ liệu. Service Owner nhận kết quả và xác nhận mức rủi ro đã trở về trạng thái chấp nhận được.

**Ngăn tái diễn:** IAM Owner bổ sung cảnh báo credential/permission sắp hết hạn; Backup Operations thêm kiểm tra replication heartbeat và overdue threshold; runbook ghi rõ cách xác minh chain sau khi replication gián đoạn. Ticket chỉ đóng khi destination và restore point được xác minh, không chỉ khi replication job chuyển sang success.

Ví dụ này cho thấy một job thành công ở nguồn không chứng minh bản sao recovery đã sẵn sàng. Theo dõi cần bao phủ cả chuỗi từ tạo backup đến copy, validation và restore.

### Ví dụ cấu hình giám sát

```yaml
backup_monitoring:
  workload: checkout-database
  tier: 1
  owner:
    service: checkout-service-owner
    data: checkout-data-owner
    operations: backup-operations-oncall
  objectives:
    rpo_minutes: 240
    rto_minutes: 120
  policy:
    full_backup_interval_hours: 24
    transaction_log_interval_minutes: 15
    offsite_replication_required: true
    immutable_copy_required: true
    retention_days: 35
  health_checks:
    - latest_recoverable_point_age
    - transaction_log_chain_continuity
    - destination_replication_lag
    - integrity_validation
    - restore_test_age
  alerts:
    warning_age_minutes: 150
    critical_age_minutes: 210
    replication_lag_warning_minutes: 45
    route: backup-operations-oncall
    escalate_to: checkout-service-owner
  ticket_close_conditions:
    - "Recoverable point is within approved RPO"
    - "Required destination copy is validated"
    - "Chain and catalog checks pass"
    - "Restore test passes when required by policy"
```

Đây là cấu hình minh họa, không phải schema của một sản phẩm cụ thể. Các ngưỡng 150 và 210 phút cần được tính theo thời gian chạy job, copy, validation và thời gian khắc phục thực tế để giữ đủ safety margin trước RPO 240 phút. Với workload khác, phải dùng chính sách đã được phê duyệt.

## 13. Bằng chứng backup trong Operational Readiness Review

ORR cần đánh giá liệu dịch vụ có thể phục hồi theo mục tiêu đã cam kết và liệu quy trình giám sát có phát hiện sớm khi khả năng bảo vệ suy giảm hay không.

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Inventory và ownership | Danh sách workload, owner, tier và phạm vi dữ liệu | Có workload production nào chưa được đăng ký hoặc không có owner không? |
| RPO/RTO | Yêu cầu được Service Owner/Data Owner phê duyệt | Mục tiêu có phù hợp với tác động nghiệp vụ không? |
| Backup policy | Lịch, loại backup, retention, exclusion và policy version | Dữ liệu cần thiết có được bảo vệ đầy đủ không? |
| Job monitoring | Job history, missed-run detector, partial status và error routing | Job thất bại hoặc không chạy có được phát hiện không? |
| Restore-point freshness | Latest validated recoverable point và log gap | Restore point có còn trong RPO không? |
| Destination protection | Replication, account/region separation, immutability | Bản sao có tồn tại ngoài failure domain production không? |
| Integrity | Checksum, catalog validation và chain check | Có bằng chứng bản sao không bị thiếu hoặc corruption không? |
| Restore test | Kết quả restore, data validation, thời gian và lần thử gần nhất | Có thực sự khôi phục được và đạt RTO/RPO không? |
| Alert và escalation | Alert payload, on-call route, ticket và SLA | Ai nhận cảnh báo và ai quyết định khi vi phạm RPO? |
| Runbook | Hướng dẫn job failure, overdue, chain gap, KMS và restore | Đội trực có thể xử lý mà không làm hỏng bản sao không? |
| Capacity/retention | Repository trend, free space, retention coverage | Có đủ dung lượng và lịch sử theo chính sách không? |
| Action tracking | Ticket, owner, deadline và bằng chứng đóng | Vấn đề backup cũ đã được xử lý và ngăn tái diễn chưa? |

### Checklist readiness

- [ ] Tất cả workload production quan trọng có trong inventory và có owner.
- [ ] RPO/RTO và retention được Service Owner/Data Owner phê duyệt.
- [ ] Lịch backup, phạm vi dữ liệu và các exclusion được kiểm tra.
- [ ] Monitoring phát hiện job failed, partial, missed, stuck và replication delayed.
- [ ] Restore-point freshness được tính từ điểm khôi phục hợp lệ, không chỉ từ job success.
- [ ] Full/incremental/log chain, catalog và encryption key có thể truy cập.
- [ ] Bản sao offsite/cross-account và immutable đáp ứng yêu cầu failure domain.
- [ ] Integrity check và restore test được chạy theo tần suất quy định.
- [ ] Dashboard thể hiện coverage, age, chain, replication, retention và restore test age.
- [ ] Alert có owner, mức độ, runbook, ticket và escalation route.
- [ ] Ticket chỉ đóng sau khi restore point mới được xác minh.
- [ ] Repository có capacity headroom và retention coverage phù hợp.
- [ ] Quy trình xử lý rủi ro vi phạm RPO và chấp nhận ngoại lệ đã rõ.
- [ ] Có bằng chứng diễn tập restore/DR phù hợp với mức độ quan trọng của dịch vụ.

Nếu một tiêu chí chưa đạt, ghi rõ workload, dữ liệu có nguy cơ, khoảng RPO bị ảnh hưởng, owner và hạn khắc phục. Nếu không có restore point hợp lệ hoặc restore chưa được chứng minh, trạng thái readiness cần phản ánh rủi ro đó để người có thẩm quyền quyết định triển khai, giới hạn rollout hoặc bổ sung biện pháp bảo vệ.

## 14. Những sai lầm thường gặp

- **Chỉ theo dõi job success:** bỏ sót bản sao partial, chain gap, replication lag hoặc khóa không truy cập được. Theo dõi restore point hợp lệ và validation riêng.
- **Không phát hiện job không chạy:** scheduler lỗi có thể không phát ra failure event. Dùng expected-run watchdog hoặc heartbeat.
- **Dùng timestamp job thay cho restore-point age:** job mới có thể không tạo được điểm khôi phục mới. Tính tuổi từ điểm có thể phục hồi.
- **Không giám sát từng resource:** một volume hoặc database quan trọng có thể bị skip trong job tổng. Theo dõi coverage ở cấp workload/resource.
- **Coi bản local là bản sao độc lập:** sự cố hoặc compromise account có thể xóa cả dữ liệu gốc và backup. Đánh giá separation và immutability.
- **Không kiểm tra chuỗi incremental/log:** từng job xanh nhưng chain không thể dựng. Validate dependency và log continuity.
- **Để retention tự xóa bản nền:** lifecycle rule có thể làm mất các điểm khôi phục phụ thuộc. Theo dõi chain và retention coverage trước khi xóa.
- **Không thử restore:** backup có thể hỏng hoặc thiếu key/catalog mà không ai biết. Chạy restore test định kỳ.
- **Không tính thời gian xử lý vào ngưỡng alert:** cảnh báo đến khi RPO đã bị vi phạm. Tạo warning sớm với safety margin.
- **Đổ mọi lỗi cho Backup Operations:** nguyên nhân có thể thuộc workload, IAM, KMS, network hoặc storage. Route theo error category và chỉ định owner.
- **Đóng ticket khi retry thành công:** trạng thái destination, chain hoặc validation có thể vẫn lỗi. Dùng điều kiện đóng dựa trên restore point.
- **Không theo dõi dung lượng:** repository đầy gây lỗi đồng loạt. Dự báo growth và mở rộng trước backup window.
- **Không có người chấp nhận rủi ro:** vi phạm RPO kéo dài nhưng không ai quyết định ưu tiên. Service Owner và Data Owner phải tham gia theo thẩm quyền.

Theo dõi lỗi sao lưu và bản quá hạn có hiệu quả khi inventory, chính sách, restore point, chuỗi backup, destination và trách nhiệm xử lý được liên kết với nhau. Khi cảnh báo được phát trước khi vi phạm RPO, ticket có owner và điều kiện đóng rõ, còn restore test chứng minh dữ liệu thực sự dùng được, đội vận hành có thể nhận biết sớm rủi ro và duy trì khả năng phục hồi. Những bằng chứng đó giúp ORR đánh giá readiness dựa trên khả năng khôi phục đã được xác minh thay vì chỉ dựa vào trạng thái xanh của một backup job.
