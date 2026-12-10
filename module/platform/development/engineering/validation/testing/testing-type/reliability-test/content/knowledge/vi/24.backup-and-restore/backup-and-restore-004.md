# Point-in-time recovery theo khả năng của hệ thống

## Mục tiêu bài học

Point-in-time recovery (PITR) là khả năng khôi phục dữ liệu về một thời điểm đã chọn trong quá khứ, thường bằng cách phục hồi một bản backup nền rồi phát lại transaction log hoặc nhật ký thay đổi đến điểm đích. PITR hữu ích khi dữ liệu bị xóa nhầm, ghi sai, ứng dụng tạo ra thay đổi lỗi hoặc một sự cố logic làm hỏng dữ liệu sau một thời điểm xác định.

Không phải hệ thống nào cũng hỗ trợ PITR với cùng độ chính xác hoặc cùng cơ chế. Khả năng thực tế phụ thuộc vào loại database, cấu hình backup, việc lưu trữ transaction log, thời gian retention, tính liên tục của log chain, độ phân giải của recovery target và các dependency nằm ngoài database. Vì vậy, kiểm thử cần bắt đầu bằng việc xác định hệ thống thực sự có thể phục hồi đến đâu, sau đó chứng minh bằng một lần restore và đối soát dữ liệu.

Sau bài học, bạn có thể:

- Giải thích PITR và phân biệt nó với full backup, snapshot, replication và failover.
- Xác định điều kiện kỹ thuật để phục hồi đến timestamp hoặc transaction-log position.
- Chọn recovery target phù hợp với sự cố và semantics của hệ quản trị dữ liệu.
- Đánh giá backup chain, log continuity, retention và khả năng truy cập bản backup.
- Thực hiện kiểm thử PITR trong môi trường cô lập và xác minh tính nhất quán sau restore.
- Đo RPO/RTO thực tế, ghi bằng chứng và nhận diện giới hạn của PITR đối với side effect bên ngoài.

## 1. PITR giải quyết vấn đề gì?

Một bản backup thông thường khôi phục dữ liệu về thời điểm bản backup được tạo. Nếu backup gần nhất được tạo lúc 01:00 nhưng dữ liệu bị xóa nhầm lúc 10:37, restore nguyên bản backup có thể làm mất toàn bộ thay đổi hợp lệ phát sinh từ 01:00 đến trước sự cố.

PITR bổ sung khả năng phát lại các thay đổi đã ghi nhận sau backup nền, rồi dừng tại một thời điểm hoặc vị trí log được chọn. Ví dụ, hệ thống có full backup lúc 01:00 và lưu transaction log liên tục. Khi phát hiện thao tác xóa nhầm lúc 10:37, nhóm có thể phục hồi bản backup nền và replay log đến ngay trước transaction gây lỗi, nếu engine và cấu hình cho phép xác định điểm đó.

PITR thường được dùng để:

- Khôi phục sau thao tác xóa hoặc cập nhật nhầm.
- Quay lại trước một migration hoặc batch job làm sai dữ liệu.
- Khôi phục dữ liệu sau lỗi ứng dụng ghi sai trong một khoảng thời gian.
- Điều tra và tái tạo trạng thái dữ liệu tại một mốc lịch sử.
- Giảm lượng dữ liệu mất so với việc chỉ restore backup định kỳ.

PITR không tự động sửa logic ứng dụng, không bảo đảm mọi hệ thống phụ thuộc quay lại cùng thời điểm và không thay thế quy trình xử lý sự cố. Nó cung cấp một cách tái tạo trạng thái dữ liệu theo khả năng ghi nhận và lưu giữ của hệ thống.

## 2. Phân biệt PITR với các cơ chế liên quan

| Cơ chế | Mục đích chính | Điểm khôi phục điển hình | Giới hạn cần hiểu |
|---|---|---|---|
| Full backup | Tạo bản sao dữ liệu tại một thời điểm | Thời điểm backup hoàn tất hoặc snapshot nhất quán | Thay đổi sau backup không có trong bản sao |
| Incremental/differential backup | Lưu phần thay đổi kể từ mốc backup | Kết hợp chuỗi backup theo quy tắc của sản phẩm | Cần đủ các thành phần trong chain |
| Transaction log/WAL/binlog replay | Phát lại thay đổi sau backup | Timestamp, log sequence hoặc transaction boundary được hỗ trợ | Log phải đầy đủ, liên tục và còn trong retention |
| Snapshot | Chụp trạng thái volume/database tại một thời điểm | Mốc snapshot | Tính nhất quán phụ thuộc cách snapshot và phối hợp với ứng dụng |
| Replication | Duy trì bản sao gần thời gian thực | Trạng thái replica hiện tại hoặc gần hiện tại | Lỗi logic/xóa nhầm có thể được replicate sang replica |
| Failover | Chuyển phục vụ sang instance/region khác | Trạng thái đã replicate đến đích | Không nhất thiết quay về trước thao tác lỗi |
| PITR | Tạo lại trạng thái dữ liệu tại một điểm trong quá khứ | Thời điểm hoặc vị trí log được hỗ trợ | Có thể không khôi phục được side effect ngoài phạm vi dữ liệu được bảo vệ |

Replication giúp tăng khả năng sẵn sàng nhưng không phải backup lịch sử. Nếu lệnh xóa nhầm được replicate ngay lập tức, replica có thể chứa cùng trạng thái sai. PITR cần một lịch sử thay đổi đủ để dừng trước thao tác gây lỗi.

Snapshot cũng không đồng nghĩa PITR. Một snapshot mỗi giờ chỉ cho phép khôi phục đến các mốc snapshot nếu không có log replay hoặc cơ chế tương đương.

## 3. PITR hoạt động dựa trên những thành phần nào?

Nhiều hệ quản trị dữ liệu thực hiện PITR bằng cách kết hợp một backup nền với nhật ký thay đổi. Tên gọi, cách lưu và semantics cụ thể khác nhau theo sản phẩm.

### 3.1. Backup nền

Backup nền có thể là full backup, base backup, snapshot nhất quán hoặc một tập backup theo chuỗi. Nó cung cấp trạng thái bắt đầu để engine dựng lại database.

Backup cần:

- Hoàn tất và được đánh dấu thành công theo tiêu chí của sản phẩm.
- Có metadata để xác định database, cluster, version và thời điểm.
- Có đủ file, manifest, encryption key reference và dependency để restore.
- Được lưu ở nơi vẫn truy cập được khi môi trường nguồn gặp sự cố.
- Được kiểm tra tính toàn vẹn và khả năng đọc.

Một job backup báo thành công chưa chứng minh có thể restore. Chỉ một lần phục hồi thực tế mới kiểm tra được đầy đủ file, metadata, quyền truy cập và quy trình giải mã.

### 3.2. Transaction log hoặc nhật ký thay đổi

Database có thể ghi lại thay đổi vào Write-Ahead Log (WAL), binary log (binlog), transaction log hoặc cơ chế tương đương. Log được lưu sau backup nền và phát lại khi restore để tái tạo các thay đổi theo thứ tự.

Các yêu cầu thường gặp:

- Log được tạo và lưu liên tục theo cấu hình.
- Các segment/sequence cần thiết không bị thiếu hoặc hỏng.
- Log được chuyển đến kho lưu trữ bền vững trong thời gian đáp ứng RPO.
- Có metadata liên kết log với đúng backup nền và database incarnation.
- Retention đủ dài để bao phủ khoảng thời gian cần phục hồi.

Nếu một đoạn log bị mất, chain bị đứt hoặc log không tương thích với backup nền, recovery có thể chỉ đi đến điểm trước khoảng trống hoặc thất bại hoàn toàn.

### 3.3. Log sequence và transaction boundary

Một số engine cho phép chỉ định recovery target bằng timestamp; một số hỗ trợ log sequence number (LSN), log sequence, transaction ID, restore marker hoặc transaction boundary. Timestamp dễ hiểu với người vận hành nhưng không nhất thiết phân biệt được hai transaction gần nhau hoặc nhiều transaction có cùng timestamp hiển thị.

Khi cần dừng chính xác trước một thay đổi cụ thể, vị trí log hoặc transaction marker có thể đáng tin cậy hơn timestamp, nếu engine hỗ trợ. Cần hiểu target được diễn giải là trước hay sau transaction tại vị trí đó.

### 3.4. Log shipping và archive

Log có thể được archive tại nguồn, ship sang object storage hoặc chuyển đến một hệ thống backup chuyên dụng. Độ trễ giữa lúc transaction commit và lúc log an toàn ở kho lưu trữ ảnh hưởng trực tiếp đến RPO.

Theo dõi:

- Thời điểm segment được tạo.
- Thời điểm archive/ship bắt đầu và hoàn tất.
- Sequence cuối cùng được lưu bền vững.
- Khoảng trễ archive và số segment đang chờ.
- Lỗi upload, checksum mismatch hoặc thiếu segment.

Không dùng thời điểm log được tạo làm bằng chứng log đã được bảo vệ. Cần xác nhận log đã đến kho lưu trữ và có thể đọc lại.

## 4. PITR phụ thuộc vào khả năng của từng hệ thống

Không nên giả định mọi database, storage engine hoặc dịch vụ managed đều hỗ trợ PITR giống nhau. Có hệ thống cho phép chọn timestamp theo giây; có hệ thống chỉ cho chọn một mốc gần nhất; có hệ thống cần restore sang instance mới; có hệ thống không hỗ trợ khôi phục một bảng riêng bằng PITR trực tiếp.

Trước khi thiết kế bài test, tra cứu tài liệu và cấu hình của đúng sản phẩm/version đang sử dụng. Ghi lại các khả năng đã xác minh:

| Khía cạnh | Câu hỏi cần xác minh |
|---|---|
| Phạm vi | PITR áp dụng cho database, cluster, volume, schema hay toàn bộ instance? |
| Target | Có hỗ trợ timestamp, LSN, transaction ID hay chỉ mốc restore có sẵn? |
| Granularity | Độ chính xác tối thiểu là giây, phút, transaction hay segment? |
| Restore destination | Có thể restore sang instance mới hay phải ghi đè nguồn? |
| Log chain | Cần full/base backup, incremental và loại log nào? |
| Retention | Backup và log được giữ trong bao lâu? |
| Encryption | Cần key hoặc quyền nào để đọc backup và log? |
| Consistency | Backup có nhất quán transaction và phối hợp với replica/extension không? |
| Limit | Có giới hạn dung lượng, số lần restore, thời gian replay hoặc quota không? |
| Cutoff semantics | Target timestamp được hiểu là trước hay sau transaction ở mốc đó? |
| Cross-resource | Có hỗ trợ khôi phục đồng bộ nhiều database hoặc storage không? |

Nếu sản phẩm chỉ cho phép khôi phục đến một snapshot gần nhất, hãy ghi đúng khả năng đó và đánh giá RPO theo snapshot interval. Không gọi đó là PITR chính xác đến từng transaction nếu hệ thống không hỗ trợ.

## 5. Chọn recovery target

Recovery target là mốc mà nhóm muốn database được dựng lại. Chọn sai target có thể khôi phục cả dữ liệu lỗi hoặc loại bỏ những giao dịch hợp lệ sau mốc đó.

### 5.1. Chọn mốc trước sự kiện gây lỗi

Quy trình chọn mốc nên bắt đầu bằng timeline:

1. Xác định thời điểm thay đổi lỗi được phát sinh.
2. Xác định thời điểm thay đổi đó được commit hoặc có hiệu lực.
3. Xác định thời điểm sự cố được phát hiện.
4. Tìm transaction/log position tương ứng nếu có.
5. Chọn target an toàn ngay trước thay đổi lỗi, theo semantics của engine.
6. Ghi rõ các giao dịch hợp lệ sau target sẽ cần tái tạo hoặc nhập lại như thế nào.

Thời điểm phát hiện sự cố thường muộn hơn thời điểm dữ liệu bị hỏng. Không chọn target chỉ dựa trên lúc cảnh báo được gửi.

### 5.2. Timestamp và timezone

Ghi timestamp theo định dạng thống nhất, ưu tiên UTC và ISO 8601. Xác minh timezone của database, backup tool, ứng dụng và hệ thống quan sát. Nếu một công cụ nhận timestamp local còn công cụ khác ghi UTC, có thể chọn sai target nhiều giờ.

Đồng hồ các máy có thể lệch nhau. Với các transaction sát nhau, dùng log sequence hoặc transaction marker nếu được hỗ trợ. Ghi độ lệch đồng hồ và nguồn timestamp khi đối chiếu timeline.

### 5.3. Target trước hay sau transaction?

Một recovery target timestamp có thể được engine hiểu theo quy tắc riêng: bao gồm transaction tại mốc, dừng trước transaction đó hoặc chọn điểm gần nhất có thể khôi phục. Không suy đoán từ tên tham số.

Kiểm thử bằng các transaction đánh dấu có thứ tự:

- Transaction A trước target.
- Transaction B tại hoặc rất gần target.
- Transaction C sau target.

Sau restore, kiểm tra transaction nào xuất hiện. Điều này chứng minh semantics thực tế của công cụ và giúp tránh mất hoặc giữ nhầm thay đổi.

### 5.4. Lựa chọn target khi chưa biết chính xác thời điểm lỗi

Nếu không biết transaction gây lỗi, có thể restore nhiều bản sao thử nghiệm ở các mốc khác nhau để điều tra. Giữ nguyên backup nguồn và thực hiện restore sang các destination cô lập. Dùng log ứng dụng, audit event, transaction history và kiểm tra dữ liệu để khoanh vùng khoảng thời gian.

Không thử nhiều target liên tiếp bằng cách ghi đè cùng một database phục vụ nghiệp vụ. Mỗi lần restore cần có môi trường hoặc snapshot độc lập để kết quả có thể so sánh và rollback.

## 6. Điều kiện tiên quyết và các nguyên nhân PITR thất bại

### 6.1. Backup nền hợp lệ

Xác minh backup nền tồn tại, đúng database/cluster, đúng version và có thể đọc. Kiểm tra manifest, checksum, encryption key reference, quyền truy cập và dependency cần thiết.

Nếu dùng incremental backup, cần xác minh toàn bộ chuỗi từ full backup đến điểm cần restore. Thiếu một incremental hoặc manifest có thể làm chain không sử dụng được.

### 6.2. Log chain liên tục

Xác minh log bao phủ từ backup nền đến recovery target. Kiểm tra sequence liên tục, segment không bị thiếu, không có lỗi checksum và log đã được archive đến kho bền vững.

Một backup gần thời điểm lỗi nhưng log archive bị trễ có thể không khôi phục được đến mốc mong muốn. Cần đo log shipping lag thực tế, không chỉ xem trạng thái job backup gần nhất.

### 6.3. Retention đủ dài

Retention của backup và log phải bao phủ khoảng thời gian mà tổ chức cần phục hồi. Nếu log chỉ được giữ 24 giờ nhưng sự cố được phát hiện sau 3 ngày, PITR có thể không còn target phù hợp dù backup nền vẫn tồn tại.

Kiểm tra chính sách retention của cả nguồn và kho lưu trữ. Đừng giả định retention của backup tự động áp dụng cho transaction log.

### 6.4. Quyền truy cập và encryption key

Restore có thể thất bại nếu tài khoản phục hồi không đọc được bucket, snapshot, log archive hoặc key mã hóa. Xác minh quyền trước khi xảy ra sự cố và kiểm tra key còn khả dụng trong toàn bộ thời gian retention.

Không ghi secret hoặc key material vào runbook. Lưu tham chiếu an toàn và hướng dẫn quy trình cấp quyền khẩn cấp theo chính sách.

### 6.5. Phiên bản và tương thích

Backup, log và công cụ restore có thể bị ràng buộc bởi version database, extension, storage format hoặc cấu hình mã hóa. Ghi lại version nguồn và kiểm tra đường nâng cấp/hạ cấp được hỗ trợ. Không giả định backup của phiên bản mới có thể restore trực tiếp vào phiên bản cũ.

### 6.6. Dung lượng và tài nguyên phục hồi

Restore cần dung lượng cho data files, log replay, temporary files và có thể cần thêm dung lượng cho index rebuild hoặc validation. Đảm bảo CPU, memory, IOPS, network và quota đủ để hoàn thành trong RTO.

Nếu restore destination thiếu dung lượng, quá trình có thể dừng giữa chừng. Hãy ước lượng kích thước và kiểm tra capacity trước khi bắt đầu.

## 7. Quy trình PITR an toàn

Quy trình cụ thể tùy engine, nhưng có thể tổ chức theo các bước chung dưới đây.

### 7.1. Bước 1 — Bảo vệ hiện trạng và xác định phạm vi

- Xác định database/cluster và dữ liệu bị ảnh hưởng.
- Dừng hoặc hạn chế ghi mới nếu tiếp tục ghi có thể làm phức tạp việc phục hồi.
- Ghi lại mốc sự cố, transaction ID, log sequence và audit evidence.
- Bảo toàn dữ liệu hiện tại để điều tra; không ghi đè ngay nguồn duy nhất.
- Xác định dependency và side effect ngoài database.

### 7.2. Bước 2 — Chọn backup nền và kiểm tra log chain

- Chọn backup nền phù hợp trước recovery target.
- Kiểm tra backup manifest và checksum.
- Xác minh toàn bộ incremental/log cần thiết.
- Kiểm tra log sequence cuối cùng đã được archive.
- Xác nhận key, quyền và capacity của destination.

### 7.3. Bước 3 — Restore sang destination cô lập

Ưu tiên restore sang instance, database hoặc namespace mới khi kiến trúc hỗ trợ. Giữ nguồn hiện tại ở trạng thái có thể điều tra. Destination phải được cô lập khỏi traffic ghi nghiệp vụ và các job tự động có thể phát side effect.

Nếu sản phẩm chỉ hỗ trợ restore tại chỗ hoặc quy trình có downtime, cần có kế hoạch chuyển đổi, backup bổ sung và rollback được phê duyệt. Không tự ý ghi đè nguồn đang phục vụ.

### 7.4. Bước 4 — Replay log đến target

Áp dụng log theo thứ tự và dừng ở target đã chọn. Ghi lại:

- Backup ID và thời điểm backup nền.
- Log range/sequence đã phát lại.
- Recovery target và semantics được dùng.
- Thời điểm bắt đầu/kết thúc replay.
- Lỗi, cảnh báo hoặc segment bị bỏ qua.

Nếu engine báo log gap hoặc không thể áp dụng segment, không đánh dấu restore thành công. Ghi nhận điểm cuối có thể phục hồi và đánh giá tác động lên RPO.

### 7.5. Bước 5 — Kiểm tra database sau restore

Kiểm tra trạng thái mở database, schema, index, constraint, transaction recovery và các công cụ validation của engine. Xác minh số lượng record, khóa duy nhất, quan hệ tham chiếu và dữ liệu trọng yếu.

Không chỉ dựa vào thông báo “restore completed”. Chạy truy vấn kiểm tra và giao dịch thử chỉ đọc hoặc giao dịch cô lập để xác minh ứng dụng có thể sử dụng dữ liệu.

### 7.6. Bước 6 — Đối soát dependency và side effect

Nếu database có liên kết với broker, object storage, search index, cache hoặc service khác, xác định trạng thái của các hệ thống đó. Restore một database về quá khứ không tự động đưa message đã publish, email đã gửi, thanh toán bên ngoài hoặc file object về cùng thời điểm.

Chọn chiến lược phù hợp:

- Replay event từ outbox hoặc event log có thể tái tạo.
- Rebuild read model/search index từ nguồn dữ liệu chuẩn.
- Invalidate hoặc làm mới cache.
- Đối soát và xử lý bù trừ side effect đã phát sinh sau target.
- Giữ một số hệ thống ở chế độ read-only cho đến khi consistency đạt.

### 7.7. Bước 7 — Chuyển traffic và xác minh ổn định

Chỉ chuyển traffic khi dữ liệu và dependency đạt tiêu chí. Có thể bắt đầu bằng smoke test, read-only validation hoặc một tỷ lệ traffic kiểm soát nếu kiến trúc hỗ trợ.

Theo dõi error rate, latency, goodput, replication lag, queue depth và consistency sau chuyển đổi. Ghi thời điểm chức năng đầu-cuối phục hồi ổn định để tính RTO.

## 8. Kiểm thử PITR trong môi trường cô lập

PITR cần được kiểm thử định kỳ vì backup có thể tồn tại nhưng restore không thực hiện được. Bài test phải chứng minh cả khả năng chọn đúng target lẫn dữ liệu sau phục hồi.

### 8.1. Chuẩn bị dữ liệu đánh dấu

Tạo tập dữ liệu thử có transaction ID và timestamp dễ nhận diện:

1. Tạo backup nền.
2. Ghi transaction A và xác nhận commit.
3. Ghi transaction B và xác nhận commit.
4. Ghi một thay đổi mô phỏng lỗi (transaction C), ví dụ cập nhật sai một tập record test.
5. Ghi transaction D sau sự kiện lỗi.
6. Chọn recovery target trước C hoặc theo mốc đã quy định.

Sau restore, xác minh A/B còn, C/D không xuất hiện nếu target được chọn trước C. Nếu engine có semantics khác, điều chỉnh test để kiểm tra đúng hành vi được tài liệu hóa.

### 8.2. Ma trận kiểm thử

| Kịch bản | Điều kiện | Kết quả cần xác minh |
|---|---|---|
| Restore đến target hợp lệ | Backup nền và log chain đầy đủ | Database được dựng đến đúng target |
| Target sát transaction boundary | Có marker trước/tại/sau mốc | Xác nhận semantics bao gồm/loại trừ transaction |
| Log archive bị trễ | Một số log chưa đến kho lưu trữ | RPO thực tế phản ánh điểm log bền vững cuối |
| Log segment bị thiếu | Mô phỏng chain không liên tục trong bản sao test | Restore báo lỗi hoặc dừng tại điểm hợp lệ; không báo thành công giả |
| Backup nền lỗi | Dùng bản backup test không hợp lệ | Validation phát hiện lỗi trước khi chuyển traffic |
| Retention hết hạn | Chọn target ngoài cửa sổ log còn giữ | Hệ thống từ chối hoặc chỉ ra giới hạn có thể phục hồi |
| Thiếu quyền/key | Restore identity không đọc được artifact | Lỗi được phát hiện và có hướng xử lý rõ |
| Destination thiếu dung lượng | Giới hạn dung lượng ở môi trường test | Preflight phát hiện hoặc restore thất bại có kiểm soát |
| Restore database có side effect ngoài | Message/file/cache có thay đổi sau target | Có kế hoạch đối soát, replay hoặc compensation |
| Restore lặp lại | Thực hiện nhiều run từ cùng backup | Kết quả có thể tái lập và artifact được phân biệt theo Run ID |

Chỉ tạo fault như thiếu log hoặc backup hỏng trên bản sao/môi trường thử nghiệm. Không làm hỏng chuỗi backup production để kiểm tra hành vi lỗi.

### 8.3. Tiêu chí đạt

- Backup nền và log chain được nhận diện đúng.
- Recovery target được diễn giải theo đúng semantics của engine.
- Dữ liệu trước target có mặt và dữ liệu sau target được xử lý đúng kỳ vọng.
- Constraint, invariant và dữ liệu trọng yếu đạt kiểm tra.
- Side effect ngoài database được đối soát hoặc có kế hoạch phục hồi.
- RPO/RTO đo được và nằm trong mục tiêu đã thống nhất.
- Bằng chứng restore có thể truy xuất và run có thể tái lập.

## 9. RPO và RTO trong PITR

### 9.1. RPO

Recovery Point Objective (RPO) là lượng dữ liệu tối đa có thể mất, thường được biểu diễn bằng thời gian giữa mốc dữ liệu cần bảo vệ và điểm dữ liệu cuối cùng có thể phục hồi hợp lệ.

Trong PITR, RPO thực tế phụ thuộc vào:

- Tần suất và độ trễ tạo/ship transaction log.
- Thời điểm log được lưu bền vững ở kho backup.
- Khoảng trống hoặc lỗi trong log chain.
- Recovery target có thể chọn và semantics của engine.
- Dữ liệu hoặc side effect không nằm trong phạm vi log được bảo vệ.

Không lấy timestamp của transaction commit làm bằng chứng dữ liệu đã được bảo vệ. Hãy xác định log/sequence cuối cùng đã archive và có thể restore.

### 9.2. RTO

Recovery Time Objective (RTO) là thời gian tối đa nghiệp vụ chấp nhận để chức năng được khôi phục. RTO thực tế không chỉ là thời gian database replay log.

Một timeline có thể gồm:

- Phát hiện và xác định sự cố.
- Chọn target và backup nền.
- Cấp quyền, chuẩn bị capacity và destination.
- Restore backup và replay log.
- Validate dữ liệu và dependency.
- Chuyển traffic và xác minh chức năng đầu-cuối ổn định.

Ghi cả thời gian từng giai đoạn để tìm bottleneck. Không dừng đồng hồ RTO khi database vừa mở nếu người dùng vẫn chưa thể hoàn thành nghiệp vụ.

### 9.3. Ví dụ tính RPO

Giả sử thay đổi lỗi xảy ra lúc 10:37:20 UTC. Log cuối cùng đã được archive và xác minh có thể đọc là 10:36:50 UTC. Nếu restore chỉ có thể tái tạo dữ liệu đến mốc này, khoảng mất dữ liệu so với sự kiện là 30 giây.

Đây là cách tính minh họa. Khi target dựa trên LSN hoặc transaction boundary, cần quy đổi sang mốc thời gian có căn cứ và ghi rõ độ chính xác. Nếu có transaction commit sau 10:36:50 nhưng log chưa archive, không được coi nó đã được bảo vệ.

## 10. PITR trong hệ thống nhiều thành phần

PITR một database có thể làm trạng thái của hệ thống tổng thể không nhất quán nếu các thành phần khác tiếp tục tiến về phía trước.

### 10.1. Database và message broker

Giả sử database được restore về 10:00 nhưng broker vẫn giữ event phát lúc 10:05. Khi consumer xử lý lại event, nó có thể tạo side effect không phù hợp với trạng thái database đã quay về quá khứ.

Cần xác định event nào đã được publish/consume sau recovery target, offset của consumer và chính sách replay. Có thể cần rebuild consumer state hoặc lọc event theo operation ID và sequence.

### 10.2. Database và object storage

Database có thể chứa metadata trỏ đến file object. Nếu object storage không được khôi phục cùng mốc, metadata có thể trỏ đến file đã xóa hoặc file mới hơn target. Kiểm tra versioning, snapshot và timestamp của object; xây dựng quy trình đối chiếu metadata với object thực tế.

### 10.3. Cache và read model

Cache hoặc search index thường là dữ liệu dẫn xuất. Sau PITR, có thể cần invalidation hoặc rebuild từ nguồn chuẩn. Nếu cache giữ giá trị mới hơn target, người dùng có thể nhìn thấy trạng thái không tồn tại trong database đã phục hồi.

### 10.4. Side effect bên ngoài

PITR database không thu hồi email, SMS, webhook, thanh toán hoặc lệnh gửi đến hệ thống bên ngoài đã thực hiện sau target. Các side effect này cần được ghi nhận bằng outbox/event history và xử lý theo nghiệp vụ: đối soát, bù trừ, thông báo hoặc giữ nguyên nếu không thể đảo ngược.

### 10.5. Nhiều database

Nếu một nghiệp vụ ghi vào nhiều database, khôi phục từng database đến timestamp giống nhau chưa chắc tạo ra một trạng thái nhất quán. Đồng hồ, log sequence và transaction boundary có thể khác nhau. Cần có checkpoint chung, global transaction marker hoặc quy trình đối soát/compensation để dựng lại trạng thái hợp lệ.

## 11. Bằng chứng và hồ sơ của một lần PITR

Mỗi lần restore cần có Run ID và artifact manifest để có thể truy vết. Ghi tối thiểu:

- Database/cluster, engine version và phạm vi dữ liệu.
- Backup ID, backup type, thời điểm tạo và checksum.
- Log range, sequence đầu/cuối và trạng thái archive.
- Recovery target, timezone và semantics đã xác minh.
- Restore destination và cấu hình tài nguyên.
- Thời điểm bắt đầu/kết thúc restore, replay và validation.
- Các lỗi, cảnh báo, retry hoặc log segment bị bỏ qua.
- Kết quả kiểm tra schema, constraint, record và invariant.
- Kết quả đối soát message, object, cache và side effect.
- RPO/RTO mục tiêu và thực tế.
- Người thực hiện, người xác minh và quyết định chuyển traffic.

### 11.1. Mẫu manifest

```yaml
experiment_id: PITR-REL-001
run_id: RUN-20261210-024
source:
  database: orders_test
  engine: database-engine-and-version
  environment: isolated-recovery-test
backup:
  base_backup_id: BACKUP-20261210-0100
  created_at: "2026-12-10T01:00:00Z"
  checksum_verified: true
logs:
  first_sequence: "000000A1"
  last_archived_sequence: "000000F8"
  continuity_verified: true
recovery_target:
  type: timestamp
  value: "2026-12-10T10:37:00Z"
  timezone: UTC
  semantics_verified: true
restore:
  destination: orders-pitr-run-024
  started_at: "2026-12-10T11:00:00Z"
  completed_at: "2026-12-10T11:24:00Z"
validation:
  schema_check: PASS
  integrity_check: PASS
  transaction_markers: PASS
  downstream_reconciliation: PASS
recovery_objectives:
  rpo_target_seconds: 60
  rpo_actual_seconds: 30
  rto_target_seconds: 1800
  rto_actual_seconds: 2700
decision: HOLD_FOR_REVIEW
```

Các giá trị là ví dụ giả lập. `decision` phải dựa trên kết quả thực tế và tiêu chí được phê duyệt. Nếu RTO thực tế vượt mục tiêu, không đánh dấu đạt chỉ vì database restore thành công.

## 12. Những sai lầm thường gặp

- **Đồng nhất replication với backup:** lỗi logic hoặc xóa nhầm có thể được replicate.
- **Cho rằng có full backup là đủ:** không có log chain thì không thể replay đến target sau backup.
- **Không kiểm tra log archive lag:** transaction đã commit nhưng log chưa được bảo vệ có thể nằm ngoài recovery point.
- **Chọn target theo thời điểm phát hiện:** sự kiện gây lỗi có thể xảy ra sớm hơn.
- **Không xác minh timezone:** target bị lệch giờ và phục hồi sai dữ liệu.
- **Không hiểu target semantics:** transaction tại mốc có thể được bao gồm hoặc loại trừ ngoài dự kiến.
- **Chỉ tin trạng thái backup job:** backup có thể không restore được do file, key, quyền hoặc manifest.
- **Restore ghi đè nguồn quá sớm:** mất dữ liệu hiện tại phục vụ điều tra hoặc rollback.
- **Chỉ kiểm tra database mở được:** bỏ sót constraint, invariant và dependency không nhất quán.
- **Không xử lý message và side effect sau target:** hệ thống tổng thể ở trạng thái không đồng bộ.
- **Đo RTO đến lúc database mở:** chức năng nghiệp vụ có thể chưa phục hồi.
- **Không kiểm thử định kỳ:** phát hiện thiếu backup/log/key khi sự cố thật xảy ra.

## 13. Checklist hoàn thành

- [ ] Đã xác minh sản phẩm/version thực sự hỗ trợ PITR và ghi rõ phạm vi.
- [ ] Đã xác định backup nền, incremental chain và transaction log cần thiết.
- [ ] Đã kiểm tra log continuity, archive lag, checksum và retention.
- [ ] Đã xác minh quyền truy cập, encryption key, version và capacity restore.
- [ ] Đã xác định recovery target, timezone và semantics trước/sau transaction.
- [ ] Đã bảo toàn hiện trạng và ưu tiên restore sang destination cô lập.
- [ ] Đã ghi lại backup ID, log range, target và timeline replay.
- [ ] Đã kiểm tra schema, constraint, record và invariant sau restore.
- [ ] Đã đối soát broker, object storage, cache, read model và side effect bên ngoài.
- [ ] Đã xác định dữ liệu hoặc operation cần replay/compensation.
- [ ] Đã đo RPO theo điểm dữ liệu cuối cùng được bảo vệ và khôi phục hợp lệ.
- [ ] Đã đo RTO đến khi chức năng đầu-cuối ổn định.
- [ ] Đã lưu manifest, log, metric, kết quả validation và người xác minh.
- [ ] Đã lặp lại bài test định kỳ và cập nhật giới hạn thực tế của hệ thống.

PITR chỉ đáng tin khi backup nền, log chain, recovery target và các dependency đều được hiểu rõ và kiểm chứng bằng restore thực tế. Xác định đúng giới hạn của engine, chọn target có căn cứ, khôi phục trong môi trường cô lập và đối soát toàn bộ side effect giúp nhóm biết chính xác dữ liệu nào có thể phục hồi, mất bao nhiêu dữ liệu và mất bao lâu để chức năng hoạt động trở lại.
