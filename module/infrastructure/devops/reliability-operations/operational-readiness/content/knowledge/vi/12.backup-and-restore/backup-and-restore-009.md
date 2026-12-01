# Xác minh tính toàn vẹn và khả năng phục vụ sau khôi phục

Một bản sao lưu chỉ có giá trị khi tổ chức có thể khôi phục nó thành dữ liệu đúng và đưa dịch vụ trở lại trạng thái phục vụ nghiệp vụ. File backup được tạo thành công, job báo trạng thái xanh hoặc object đã xuất hiện trong bucket chưa chứng minh rằng dữ liệu có thể đọc, có thể phục hồi đến thời điểm cần thiết hay ứng dụng có thể hoạt động sau khi restore.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, nhóm cần xác minh cả hai khía cạnh sau khôi phục: **tính toàn vẹn của dữ liệu** và **khả năng phục vụ của dịch vụ**. Tính toàn vẹn trả lời dữ liệu, cấu trúc và quan hệ giữa các thành phần có đúng như mong đợi không. Khả năng phục vụ trả lời ứng dụng, dependency, quyền truy cập, luồng nghiệp vụ và giám sát đã hoạt động đủ để tiếp nhận người dùng chưa.

Một quy trình restore đáng tin cậy phải có tiêu chí thành công, bằng chứng, người xác nhận và phương án xử lý khi kiểm tra thất bại. Operational Readiness Review (ORR) cần xem kết quả diễn tập restore, thời gian thực tế, mức dữ liệu mất có thể có, các lỗi phát hiện và hành động khắc phục. Không nên coi một backup là đạt yêu cầu chỉ vì hệ thống lưu trữ đã nhận file.

## Phân biệt backup thành công với restore thành công

Quy trình bảo vệ dữ liệu có nhiều bước:

~~~text
Production data
      |
      v
Backup / Snapshot / Export
      |
      v
Transfer and storage
      |
      v
Retention, catalog and protection
      |
      v
Restore to isolated target
      |
      v
Integrity and consistency checks
      |
      v
Application and service validation
      |
      v
Owner acceptance and controlled cutover
~~~

Mỗi bước có thể thất bại theo cách khác nhau. Job backup có thể hoàn tất nhưng bỏ sót một volume, transaction log hoặc encryption key. File có thể được truyền đầy đủ nhưng hỏng do lỗi lưu trữ. Snapshot có thể tồn tại nhưng phụ thuộc vào một key đã bị xóa. Database có thể khởi động sau restore nhưng thiếu bảng, index hoặc transaction gần nhất. Ứng dụng có thể kết nối được database nhưng dữ liệu giữa các bảng và hệ thống liên quan không nhất quán.

Vì vậy, cần phân biệt:

- **Backup completion:** quy trình tạo bản sao đã kết thúc theo trạng thái kỹ thuật.
- **Backup integrity:** artifact, manifest, metadata và các thành phần cần thiết còn nguyên vẹn, có thể đọc và xác minh.
- **Restore completion:** dữ liệu đã được đưa về môi trường đích theo đúng trình tự.
- **Restore integrity:** dữ liệu sau restore vượt qua các kiểm tra cấu trúc, checksum, transaction và quy tắc nghiệp vụ đã định.
- **Service recovery:** ứng dụng và các dependency cần thiết có thể phục vụ luồng nghiệp vụ trong giới hạn đã thống nhất.

Một job có trạng thái Completed chỉ chứng minh bước backup hoàn tất theo định nghĩa của công cụ. Restore test mới cung cấp bằng chứng trực tiếp rằng artifact có thể được sử dụng để khôi phục.

## Xác định phạm vi và tiêu chí trước khi restore

Trước khi chạy restore, hãy xác định dữ liệu và dịch vụ cần phục hồi. Phạm vi có thể gồm database, object storage, file system, cấu hình, secret, certificate, message queue, search index và metadata của nền tảng.

Một kế hoạch restore cần nêu:

- Dịch vụ, môi trường, tenant hoặc phạm vi dữ liệu được khôi phục.
- Backup set, snapshot, log archive và thời điểm dữ liệu cần phục hồi.
- Target restore, vùng, tài khoản và network isolation.
- Phiên bản database engine, ứng dụng, schema và công cụ tương thích.
- Encryption key, credential, certificate và quyền cần để đọc backup.
- Thứ tự phục hồi giữa database, object, queue và các dependency.
- RPO, RTO và freshness objective liên quan.
- Tiêu chí integrity, consistency và serviceability.
- Người thực hiện, người xác nhận dữ liệu và người phê duyệt cutover.
- Kế hoạch rollback hoặc quay lại môi trường trước khi chuyển traffic.

Không khôi phục đè lên production đang hoạt động chỉ để kiểm tra backup. Ưu tiên môi trường cô lập hoặc target được chuẩn bị riêng, có kiểm soát truy cập và giới hạn kết nối ra ngoài. Nếu diễn tập trên môi trường có dữ liệu thật, cần tuân thủ chính sách dữ liệu, quyền truy cập và quy trình thay đổi của tổ chức.

## Xác minh backup artifact trước khi restore

Trước khi nạp dữ liệu, xác minh rằng bộ backup được chọn đầy đủ và có thể đọc.

### Manifest và catalog

Manifest hoặc catalog mô tả các thành phần của một backup set. Tùy công cụ, thông tin có thể gồm:

- Backup ID, loại backup và thời điểm tạo.
- Database, schema, volume, bucket, tenant hoặc partition được bao phủ.
- Quan hệ giữa full backup, incremental backup và transaction log.
- Thứ tự áp dụng log hoặc snapshot.
- Phiên bản công cụ, engine, format và compression.
- Kích thước, số lượng file, object hoặc block.
- Encryption metadata và key identifier.
- Trạng thái upload, replication, retention và immutability.
- Checksum hoặc hash của từng thành phần.

Kiểm tra manifest giúp phát hiện thiếu file, sai backup ID, nhầm môi trường hoặc thiếu một incremental segment. Một chuỗi incremental backup thường cần full backup nền và toàn bộ phần tăng dần liên quan; thiếu một mắt xích có thể khiến điểm restore không sử dụng được.

### Checksum và hash

Checksum giúp phát hiện dữ liệu bị thay đổi ngoài dự kiến trong quá trình tạo, truyền hoặc lưu trữ. Có thể dùng SHA-256 hoặc thuật toán được nền tảng backup quy định.

Ví dụ trên Linux:

~~~bash
# Tạo hash cho một file backup
sha256sum backup-2026-12-01.dump

# Kiểm tra hash từ manifest đã được lưu an toàn
sha256sum -c backup-2026-12-01.sha256
~~~

Ví dụ trên Windows PowerShell:

~~~powershell
# Tính SHA-256 của file
Get-FileHash -Algorithm SHA256 -LiteralPath .\backup-2026-12-01.dump
~~~

Checksum cần được đối chiếu với giá trị được tạo và lưu trong một manifest đáng tin cậy. Nếu attacker có thể thay cả file backup lẫn file checksum ở cùng nơi, checksum đơn thuần không chứng minh nguồn gốc. Với yêu cầu cao hơn, cần bảo vệ manifest bằng chữ ký số, quyền ghi tách biệt, object lock hoặc cơ chế integrity của nền tảng.

Checksum chứng minh nội dung file khớp với giá trị tham chiếu; nó không chứng minh backup chứa đúng dữ liệu nghiệp vụ, có đủ transaction hay restore được bằng phiên bản phần mềm hiện tại. Những điều đó cần kiểm tra ở các bước tiếp theo.

### Encryption, key và quyền truy cập

Một backup được mã hóa có thể không sử dụng được nếu key hoặc quyền giải mã không còn. Trước khi restore, xác nhận:

- Key identifier và phiên bản key cần thiết vẫn tồn tại.
- Người hoặc service account thực hiện restore có quyền decrypt.
- Key không bị thu hồi hoặc hết hiệu lực theo chính sách.
- KMS/HSM hoặc dịch vụ quản lý key có thể truy cập trong môi trường phục hồi.
- Secret, certificate và credential cần thiết được khôi phục từ nguồn tin cậy.
- Việc cấp quyền tạm thời có thời hạn và được ghi nhận.

Không lưu key giải mã bên cạnh bản backup theo cách khiến một sự cố hoặc truy cập trái phép lấy được cả hai. Không đưa secret, token hoặc private key vào log kiểm tra restore.

### Kiểm tra khả năng đọc

Với database dump, archive hoặc backup format riêng, dùng công cụ kiểm tra/catalog của chính engine hoặc nhà cung cấp để xác nhận cấu trúc có thể đọc. Với object storage, xác minh object count, version, metadata và quyền đọc. Với filesystem, kiểm tra archive listing, file count và khả năng giải nén thử trong thư mục tạm.

Không coi thao tác list object hoặc đọc header là kiểm tra toàn bộ nội dung. Khi phù hợp, đọc toàn bộ artifact hoặc dùng tính năng verify của công cụ backup, nhưng cân nhắc chi phí I/O, thời gian và tác động đến storage.

## Xác minh dữ liệu sau khi restore

Sau khi restore hoàn tất, cần kiểm tra ở nhiều cấp. Không có một phép kiểm tra duy nhất phù hợp cho mọi hệ thống.

### 1. Kiểm tra cấu trúc

Xác nhận database, schema, bảng, partition, index, constraint, sequence, view, stored procedure và object cần thiết có tồn tại. Với filesystem hoặc object store, kiểm tra cây thư mục, object key, metadata và quyền truy cập.

Các câu hỏi cần trả lời:

- Tất cả database/schema/volume trong phạm vi có được khôi phục không?
- Số lượng bảng, partition, collection hoặc object có hợp lý không?
- Index và constraint có được tạo hoặc rebuild thành công không?
- Sequence/identity có ở giá trị an toàn để tránh trùng ID không?
- Owner, role, grant và policy truy cập có đúng không?
- Có lỗi tương thích giữa phiên bản engine hoặc format backup không?

### 2. Kiểm tra checksum và số lượng bản ghi

Nếu có checksum theo file, block, object hoặc partition, so sánh với manifest. Với dữ liệu có thể đếm được, so sánh row count, object count, file count hoặc tổng kích thước với baseline phù hợp.

Số lượng giống nhau không bảo đảm nội dung giống nhau. Hai bảng có cùng số hàng vẫn có thể thiếu bản ghi quan trọng hoặc chứa giá trị sai. Ngược lại, số lượng có thể khác một cách hợp lệ nếu restore đến thời điểm trước một số giao dịch hoặc dữ liệu được tạo sau điểm khôi phục. Cần so sánh theo snapshot/timepoint và quy tắc nghiệp vụ đã xác định.

### 3. Kiểm tra tính toàn vẹn quan hệ

Đối với relational database, kiểm tra:

- Foreign key có trỏ đến bản ghi tồn tại không?
- Unique constraint và primary key có bị vi phạm không?
- Quan hệ giữa header/detail, order/payment, account/ledger có đúng không?
- Tổng số tiền, số dư hoặc số lượng tồn có khớp quy tắc đối soát không?
- Sequence, identity và ID generator có tiếp tục từ giá trị an toàn không?
- Các bảng partition có đầy đủ phạm vi ngày hoặc khóa cần thiết không?

Với hệ thống event-driven, kiểm tra event ID, aggregate version, thứ tự event trong phạm vi cần bảo đảm, duplicate và message chưa xử lý. Với object store, kiểm tra metadata, content type, version ID và liên kết từ database đến object có trỏ đến object tồn tại không.

### 4. Kiểm tra tính nhất quán giữa các thành phần

Một dịch vụ thường lưu dữ liệu ở nhiều nơi. Database có thể chứa metadata của file, trong khi nội dung file nằm ở object storage. Một hệ thống khác có thể lưu đơn hàng trong database, sự kiện trong message broker và bản sao tìm kiếm trong search index.

Restore từng thành phần độc lập có thể tạo ra trạng thái không nhất quán:

- Database trỏ đến object chưa được khôi phục.
- Object đã được khôi phục nhưng database không còn metadata tương ứng.
- Search index chứa dữ liệu mới hơn database.
- Queue chứa message đã được xử lý trước thời điểm database restore.
- Cache còn trạng thái trước restore và ghi đè hoặc che khuất dữ liệu vừa phục hồi.
- Hai dịch vụ được restore về hai thời điểm khác nhau, làm sai quan hệ nghiệp vụ.

Hãy xác định dependency graph và thứ tự phục hồi. Có thể cần khôi phục database trước, sau đó object storage, queue và search index; hoặc xây dựng lại cache/index từ nguồn dữ liệu chuẩn. Thứ tự chính xác phụ thuộc kiến trúc và cách các thành phần tạo ra side effect.

### 5. Kiểm tra transaction và điểm thời gian

Với point-in-time recovery (PITR), xác minh database được phục hồi đến đúng thời điểm hoặc transaction boundary đã chọn. Cần biết:

- Timestamp được hiểu theo timezone nào và nguồn đồng hồ nào?
- Transaction đang mở tại thời điểm backup được xử lý ra sao?
- Log liên tục đến thời điểm mục tiêu có đầy đủ không?
- Có khoảng trống hoặc segment log bị hỏng không?
- Giao dịch được commit trước thời điểm mục tiêu có xuất hiện không?
- Giao dịch sau thời điểm mục tiêu có bị loại bỏ đúng không?
- Các hệ thống liên quan có cùng mốc khôi phục hoặc có quy trình đối soát không?

Không chỉ kiểm tra timestamp trên tên file. Cần dùng metadata và log position của công cụ backup/database để xác nhận điểm phục hồi thực tế.

## Kiểm tra khả năng phục vụ của ứng dụng

Database khởi động thành công mới là bước đầu. Dịch vụ chỉ được coi là phục vụ được khi các luồng nghiệp vụ quan trọng hoạt động đúng với dữ liệu đã khôi phục.

### Health check và readiness

Kiểm tra process, endpoint health, readiness probe và trạng thái dependency. Liveness cho biết process có còn hoạt động; readiness cho biết instance có đủ điều kiện nhận traffic. Không đưa instance vào load balancer hoặc service endpoint chỉ vì process đã chạy.

Health check cần phản ánh chức năng cốt lõi. Nếu health endpoint trả 200 trong khi database chưa hoàn tất recovery hoặc schema migration, traffic có thể được gửi đến một instance chưa sẵn sàng.

### Smoke test nghiệp vụ

Chọn một tập thao tác nhỏ, đại diện và an toàn:

- Đăng nhập bằng tài khoản kiểm thử và xác minh quyền.
- Đọc một số bản ghi đã biết, bao gồm dữ liệu cũ và dữ liệu gần điểm restore.
- Tra cứu quan hệ giữa các bản ghi.
- Tạo một giao dịch thử có định danh riêng trong môi trường restore.
- Cập nhật một đối tượng thử và xác minh thay đổi được lưu đúng.
- Đọc hoặc tải một object/file đã khôi phục.
- Gọi một dependency cần thiết hoặc kiểm tra chế độ degraded nếu dependency chưa bật.
- Xác minh log, audit trail và correlation ID hoạt động.

Không dùng dữ liệu production để tạo giao dịch thử có thể gửi email, thu tiền, phát thông báo, gọi webhook hoặc kích hoạt hành động bên ngoài. Trong môi trường restore, tắt hoặc mô phỏng side effect không cần thiết và sử dụng tài khoản, tenant, network cùng dữ liệu thử được phê duyệt.

### Kiểm tra quyền và bảo mật

Restore có thể làm mất hoặc thay đổi owner, ACL, role, grant, secret reference và policy. Xác minh:

- Service account có quyền tối thiểu cần thiết.
- Người dùng không được cấp quyền vượt quá trước khi sự cố xảy ra.
- Role, group, tenant boundary và row-level security còn đúng.
- Secret và certificate được nạp từ nguồn quản lý tin cậy.
- Audit log tiếp tục ghi nhận truy cập và thay đổi.
- Endpoint, bucket hoặc database không bị mở công khai ngoài dự kiến.
- Môi trường restore không thể gửi dữ liệu nhạy cảm ra hệ thống bên ngoài trái phép.

Không khôi phục quyền truy cập một cách mù quáng nếu backup có thể chứa policy cũ hoặc quyền đã bị thu hồi sau thời điểm backup. Một số cấu hình bảo mật cần lấy từ nguồn chuẩn hiện tại thay vì bản backup dữ liệu.

### Kiểm tra hiệu năng sau khôi phục

Restore có thể làm thay đổi cache, index, statistics, connection pool, query plan hoặc cấu hình storage. Trước khi mở traffic, đo:

- Thời gian khởi động và thời gian hoàn tất recovery.
- Latency truy vấn quan trọng ở p50/p95/p99.
- Throughput và tỷ lệ lỗi của các endpoint nghiệp vụ.
- CPU, memory, disk I/O, connection pool và lock contention.
- Index rebuild, cache warm-up và background job backlog.
- Tốc độ đồng bộ với replica hoặc hệ thống downstream.

Không so sánh một lần chạy smoke test với tải production rồi kết luận đã đạt capacity. Cần có workload đại diện, giới hạn tải và tiêu chí phù hợp với SLO. Nếu restore target nhỏ hơn production, phải ghi rõ giới hạn của kết quả diễn tập.

## Đối chiếu RPO và RTO thực tế

Hai chỉ số quan trọng để đánh giá khả năng khôi phục:

- **Recovery Point Objective (RPO):** mức dữ liệu tối đa tổ chức chấp nhận mất, thường biểu diễn bằng thời gian hoặc phạm vi giao dịch.
- **Recovery Time Objective (RTO):** thời gian mục tiêu để khôi phục dịch vụ đến trạng thái có thể phục vụ ở mức đã định.

RPO/RTO là mục tiêu cần được đo trong diễn tập. Không thể suy ra RPO chỉ từ lịch backup, vì log shipping, replication và điểm restore có thể làm thay đổi lượng dữ liệu có thể phục hồi. Không thể suy ra RTO chỉ từ thời gian giải nén hoặc nạp database; còn có xác minh, cấu hình, mở network, khởi động dependency, smoke test và cutover.

Ví dụ một timeline:

~~~text
T0       Sự cố được xác nhận
T0+10m   Chọn backup và điểm PITR
T0+25m   Bắt đầu restore dữ liệu
T0+70m   Restore hoàn tất
T0+85m   Integrity và consistency checks PASS
T0+100m  Smoke test và security checks PASS
T0+115m  Owner chấp nhận và cutover hoàn tất
~~~

Trong ví dụ, RTO thực tế phải được tính theo mốc định nghĩa của tổ chức, thường từ thời điểm gián đoạn bắt đầu hoặc được xác nhận đến khi dịch vụ phục hồi ở mức chấp nhận. Không được chỉ lấy thời gian restore database 45 phút làm RTO nếu dịch vụ chỉ phục vụ trở lại sau 115 phút.

RPO thực tế cần so sánh điểm dữ liệu cuối cùng có thể phục hồi với thời điểm sự cố hoặc thời điểm mục tiêu. Ghi rõ transaction cuối cùng được xác nhận và transaction nào có thể thiếu hoặc cần đối soát.

## Quy trình restore verification từng bước

Một quy trình có thể áp dụng cho diễn tập định kỳ:

### Bước 1: Chuẩn bị và cô lập

1. Mở change/restore exercise record và xác định người điều phối.
2. Chọn backup set, điểm PITR và phạm vi dữ liệu.
3. Xác minh manifest, checksum, encryption key và quyền truy cập.
4. Chuẩn bị target có đủ dung lượng, phiên bản và network isolation.
5. Tắt các integration có thể tạo side effect bên ngoài.
6. Ghi nhận tiêu chí integrity, serviceability, RPO và RTO.

### Bước 2: Thực hiện restore

1. Khôi phục full backup hoặc snapshot nền.
2. Áp dụng incremental backup và transaction log theo đúng thứ tự nếu cần.
3. Khôi phục các thành phần phụ thuộc như object, file, configuration và metadata.
4. Ghi thời gian bắt đầu/kết thúc từng thành phần, log và lỗi.
5. Xác nhận công cụ báo hoàn tất và target không có lỗi recovery chưa xử lý.

### Bước 3: Kiểm tra tính toàn vẹn

1. Kiểm tra checksum hoặc integrity report.
2. Xác minh database/schema/table/partition/object có đủ.
3. Kiểm tra constraint, quan hệ, count và các invariant nghiệp vụ.
4. Xác minh transaction boundary và điểm PITR.
5. Đối chiếu database với object storage, queue và index.
6. Ghi nhận mọi sai lệch, dữ liệu thiếu hoặc phần chưa thể xác minh.

### Bước 4: Kiểm tra ứng dụng và bảo mật

1. Khởi động service theo đúng thứ tự dependency.
2. Kiểm tra health và readiness.
3. Chạy smoke test cho luồng nghiệp vụ critical.
4. Xác minh quyền, secret, certificate và audit log.
5. Kiểm tra side effect đã được cô lập.
6. Chạy workload đại diện và quan sát latency, error rate, saturation.

### Bước 5: Đánh giá mục tiêu khôi phục

1. Tính RPO thực tế theo transaction hoặc thời điểm dữ liệu.
2. Tính RTO thực tế đến mốc serviceable đã định nghĩa.
3. So sánh với mục tiêu được phê duyệt.
4. Ghi nhận giới hạn do môi trường thử nghiệm hoặc dữ liệu mẫu.
5. Xác định điều kiện cần hoàn tất trước khi có thể cutover production.

### Bước 6: Xác nhận và đóng diễn tập

1. Service owner xác nhận dữ liệu và hành trình nghiệp vụ.
2. Data owner hoặc business owner xác nhận invariant và đối soát.
3. Security/platform xác nhận quyền và môi trường.
4. Incident/operations owner xác nhận runbook và escalation.
5. Lưu bằng chứng, phát hiện, action item, owner và due date.
6. Xóa hoặc bảo vệ môi trường restore theo chính sách dữ liệu.

Không đánh dấu restore exercise PASS nếu chỉ có bước 2 thành công. Các tiêu chí bắt buộc phải được xác minh hoặc ghi rõ là chưa thực hiện.

## Ví dụ: khôi phục dịch vụ đơn hàng và tệp đính kèm

Giả sử dịch vụ quản lý đơn hàng lưu dữ liệu giao dịch trong PostgreSQL, tệp đính kèm trong object storage và sự kiện xử lý trong message broker. Database được backup hằng ngày, WAL được lưu liên tục; object storage có versioning và replication. Nhóm cần khôi phục về thời điểm ngay trước khi một thao tác xóa nhầm dữ liệu được xác nhận.

### Xác định phạm vi

- Chọn full backup gần nhất và WAL đến timestamp mục tiêu.
- Khôi phục database sang một cluster cô lập.
- Khôi phục object version phù hợp với thời điểm đó.
- Không cho consumer kết nối broker production để tránh xử lý lại message hoặc gửi thông báo.
- Tắt payment provider, email và webhook integration trong môi trường thử.

### Kiểm tra dữ liệu

Nhóm xác nhận database đã replay WAL đến điểm mục tiêu, kiểm tra transaction cuối cùng, số lượng đơn hàng và các quan hệ order-item-payment. Với object storage, nhóm kiểm tra object version và metadata được database tham chiếu. Những object bị xóa sau thời điểm khôi phục phải có mặt trong target; object được tạo sau thời điểm mục tiêu không được đưa vào nếu chính sách PITR yêu cầu trạng thái đồng thời.

Nhóm chạy truy vấn đối soát: số dòng order detail phải khớp với các đơn tương ứng; tổng tiền theo đơn phải khớp với tổng các dòng theo quy tắc làm tròn; mọi attachment reference phải trỏ đến object tồn tại. Họ cũng kiểm tra ID sequence để giao dịch thử không tạo ID trùng.

### Kiểm tra khả năng phục vụ

Ứng dụng được cấu hình trỏ đến cluster và bucket restore. Nhóm kiểm tra đăng nhập bằng tài khoản thử, tra cứu đơn, tải attachment và tạo một đơn thử trong tenant test. Payment, email và webhook được mock để không tạo giao dịch thật. Health/readiness chuyển sang trạng thái sẵn sàng sau khi migration và cache initialization hoàn tất.

Kết quả diễn tập ghi nhận thời gian restore database, thời gian khôi phục object, thời gian integrity checks, smoke test và thời điểm serviceable. Nếu tổng thời gian vượt RTO hoặc một số object không thể khôi phục, nhóm tạo action item cho retention, versioning, backup frequency hoặc công cụ đối soát.

Ví dụ này cho thấy restore nhiều thành phần phải được đánh giá theo cùng một mốc dữ liệu. Database hợp lệ nhưng object thiếu hoặc message queue phát lại không kiểm soát vẫn có thể khiến dịch vụ phục hồi sai.

## Bằng chứng cần lưu cho mỗi lần restore

Một hồ sơ diễn tập hoặc khôi phục nên có:

| Nhóm bằng chứng | Nội dung |
|---|---|
| Backup selection | Backup ID, loại, thời điểm, phạm vi và điểm PITR |
| Artifact integrity | Manifest, checksum/hash, verify report và encryption metadata |
| Restore execution | Tool/version, target, log, thời gian từng bước và lỗi |
| Data integrity | Cấu trúc, counts, constraints, checksums, invariants và reconciliation |
| Cross-system consistency | Database-object references, queue/event position, index/cache status |
| Application validation | Health/readiness, smoke test, luồng nghiệp vụ và kết quả |
| Security validation | Role/grant, secret, certificate, audit log và network isolation |
| Performance | Latency, throughput, error rate, saturation và giới hạn target |
| Recovery objectives | RPO/RTO thực tế, điểm dữ liệu cuối cùng và thời điểm serviceable |
| Acceptance | Người xác nhận, vai trò, quyết định, phát hiện và action owner |

Bằng chứng cần có timestamp, môi trường, phiên bản và người thực hiện để có thể tái hiện hoặc kiểm tra độc lập. Tránh chỉ lưu ảnh chụp dashboard mà không có truy vấn, log hoặc report có thể đối chiếu.

## Tiêu chí PASS, CONDITIONAL PASS và FAIL

Tổ chức nên định nghĩa tiêu chí cụ thể trước khi diễn tập. Một cách phân loại minh họa:

| Kết quả | Điều kiện |
|---|---|
| PASS | Artifact xác minh được; dữ liệu và quan hệ quan trọng đúng; smoke test critical thành công; quyền và bảo mật đạt; RPO/RTO trong mục tiêu |
| CONDITIONAL PASS | Các luồng critical và integrity bắt buộc đạt, nhưng còn giới hạn đã biết có owner, biện pháp tạm thời, thời hạn và phê duyệt |
| FAIL | Backup không đọc/giải mã được; thiếu dữ liệu critical; consistency không đạt; ứng dụng không phục vụ được; hoặc RPO/RTO vượt giới hạn không được chấp nhận |

Không dùng Conditional Pass để che giấu thiếu sót ảnh hưởng đến tính đúng đắn hoặc an toàn dữ liệu. Người có thẩm quyền phải chấp nhận rõ ràng các rủi ro còn lại, và điều kiện tạm thời phải có giới hạn cùng kế hoạch hoàn tất.

## Những lỗi thường gặp khi xác minh restore

- **Chỉ kiểm tra job backup:** không có restore test nên chưa chứng minh được khả năng phục hồi.
- **Chỉ kiểm tra file tồn tại:** file có thể thiếu block, hỏng, sai phiên bản hoặc không giải mã được.
- **Dùng checksum nhưng không có nguồn tin cậy:** checksum và artifact cùng bị thay đổi thì phép so sánh không còn ý nghĩa.
- **Chỉ so sánh row count:** bỏ sót nội dung sai, quan hệ thiếu hoặc transaction mất.
- **Bỏ qua object và queue:** database có thể tham chiếu đến file không tồn tại hoặc message bị xử lý lặp.
- **Khôi phục các thành phần ở thời điểm khác nhau:** tạo trạng thái không nhất quán giữa các hệ thống.
- **Không kiểm tra sequence/identity:** giao dịch sau restore có thể tạo ID trùng.
- **Mở traffic trước readiness:** request đến khi database recovery, migration hoặc cache warm-up chưa hoàn tất.
- **Để integration gửi side effect thật:** diễn tập có thể gửi email, gọi webhook hoặc tạo giao dịch thật.
- **Không xác minh quyền:** restore có thể làm mất grant hoặc phục hồi quyền đã bị thu hồi.
- **Đo RTO chỉ bằng thời gian nạp backup:** bỏ qua kiểm tra, khởi động, cutover và xác nhận.
- **Không lưu action item:** lỗi được phát hiện nhưng không có owner và thời hạn khắc phục.

## Duy trì khả năng khôi phục sau khi triển khai

Restore verification cần được lặp lại theo lịch và sau các thay đổi có ảnh hưởng đến khả năng phục hồi: đổi database engine, nâng cấp công cụ backup, thay encryption key, thay schema, chuyển storage, thay retention hoặc bổ sung dependency. Tần suất phải dựa trên mức độ quan trọng của dữ liệu, RPO/RTO và chính sách tổ chức.

Service owner chịu trách nhiệm về khả năng phục vụ sau khôi phục. Data owner xác nhận tính đúng đắn và quy tắc đối soát. Database/platform team duy trì backup chain, restore tooling và năng lực storage. Security team xác nhận key, quyền và audit. SRE/operations điều phối diễn tập, đo RTO/RPO, duy trì runbook và theo dõi action item.

Sau mỗi lần restore, so sánh kết quả với lần trước: thời gian, dung lượng, lỗi, dữ liệu không khớp, thời gian xác minh và điểm nghẽn. Nếu backup tăng nhanh hơn năng lực phục hồi, cần cập nhật capacity và quy trình trước khi RTO bị đe dọa. Nếu một bước phụ thuộc vào một cá nhân hoặc thao tác thủ công khó tái hiện, cần chuẩn hóa runbook và phân quyền dự phòng.

Xác minh tính toàn vẹn và khả năng phục vụ sau khôi phục chứng minh rằng tổ chức có thể đưa dữ liệu về trạng thái đúng và vận hành dịch vụ trở lại trong giới hạn đã cam kết. Khi artifact, dữ liệu, quan hệ giữa các hệ thống, ứng dụng, bảo mật và RPO/RTO đều có bằng chứng, ORR có cơ sở để đánh giá mức sẵn sàng và chấp nhận bàn giao.
