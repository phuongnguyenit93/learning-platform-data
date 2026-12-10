# Kiểm tra ứng dụng hoạt động sau restore thay vì chỉ xét job thành công

Một backup job có thể kết thúc với trạng thái SUCCESS, file backup có thể tồn tại và thao tác restore có thể trả về exit code 0, nhưng ứng dụng sau restore vẫn không sử dụng được. Database có thể thiếu transaction log, schema có thể không tương thích, secret hoặc certificate có thể không truy cập được, DNS có thể trỏ về môi trường cũ, message consumer có thể đọc lại event gây tác dụng phụ trùng hoặc dữ liệu có thể thiếu những quan hệ cần thiết cho nghiệp vụ.

Vì vậy, kiểm thử backup và restore phải xác minh kết quả ở cấp ứng dụng. Câu hỏi cuối cùng không chỉ là “job có chạy xong không?” mà là “dịch vụ có khởi động được, kết nối đúng dependency, đọc và ghi đúng dữ liệu, thực hiện được các luồng nghiệp vụ quan trọng và đáp ứng mục tiêu phục hồi hay không?”.

Bài học này trình bày cách xây dựng kiểm thử sau restore theo từng lớp: tính toàn vẹn của backup, khả năng khởi động, cấu hình và dependency, kiểm tra dữ liệu, smoke test, kiểm thử nghiệp vụ đầu-cuối, background processing, bảo mật, quan sát SLI/SLO và bằng chứng RTO/RPO.

## 1. Phân biệt backup job, restore job và application recovery

Ba kết quả này có liên quan nhưng không thay thế nhau.

| Giai đoạn | Điều được xác nhận | Điều chưa được chứng minh |
|---|---|---|
| Backup job thành công | Công cụ backup hoàn tất theo trạng thái và mã thoát của nó | Backup có thể giải mã, restore và chứa đủ dữ liệu ứng dụng cần |
| Restore job thành công | Công cụ đã ghi hoặc phục hồi dữ liệu theo quy trình | Database mở được, schema đúng, dependency sẵn sàng và ứng dụng phục vụ được |
| Application recovery thành công | Ứng dụng khởi động, thực hiện các luồng nghiệp vụ cần thiết và đạt tiêu chí | Mọi dữ liệu lịch sử hoặc mọi chức năng phụ đều đúng nếu chưa được kiểm tra |
| Full recovery được xác nhận | Các tiêu chí ứng dụng, dữ liệu, dependency và backlog thuộc phạm vi đã đạt | Các rủi ro ngoài phạm vi thử nghiệm vẫn cần được nêu rõ |

Ví dụ, database restore có thể thành công nhưng ứng dụng không kết nối được vì credential đã xoay vòng sau thời điểm backup. Hoặc ứng dụng khởi động và health endpoint trả 200, nhưng bảng migration chưa đầy đủ nên thao tác tạo đơn hàng thất bại. Một message consumer có thể chạy lại toàn bộ event từ đầu và tạo email hoặc thanh toán lặp nếu thiếu checkpoint hoặc idempotency.

Do đó, trạng thái của backup tool chỉ là một đầu vào. Kết luận phục hồi phải dựa trên kiểm tra độc lập từ góc nhìn của ứng dụng và nghiệp vụ.

## 2. Xác định mục tiêu phục hồi trước khi chạy test

### 2.1. Chọn phạm vi ứng dụng

Liệt kê những thành phần cần để dịch vụ hoạt động:

- Binary, container image hoặc package ứng dụng.
- Database và schema.
- Object storage, file store hoặc volume.
- Message broker, queue và event log.
- Cache hoặc search index nếu cần để phục vụ nghiệp vụ.
- Secret, certificate, encryption key và trust store.
- DNS, service discovery, routing và load balancer.
- Identity provider, IAM role và service account.
- Scheduler, worker và background job.
- Cấu hình runtime, feature flag và tham số môi trường.
- External integration như payment, email, shipping hoặc API đối tác.

Không phải mọi thành phần đều phải được restore từ backup. Một số thành phần có thể được tạo lại từ cấu hình hoặc rebuild từ nguồn dữ liệu có thẩm quyền. Tuy nhiên, runbook cần chỉ rõ thành phần nào restore, thành phần nào provision mới, thành phần nào replay và thành phần nào phải kiểm tra thủ công.

### 2.2. Xác định luồng nghiệp vụ quan trọng

Chọn các luồng chứng minh ứng dụng thực sự hoạt động. Ví dụ với một hệ thống thương mại:

1. Người dùng đăng nhập hoặc lấy được phiên hợp lệ.
2. Đọc được danh mục hoặc dữ liệu cần thiết.
3. Tạo một đơn thử nghiệm.
4. Kiểm tra reservation hoặc trạng thái tồn kho.
5. Thực hiện thao tác thanh toán sandbox hoặc mô phỏng an toàn.
6. Đọc lại đơn hàng và kiểm tra trạng thái.
7. Phát và nhận event liên quan.
8. Xác minh worker xử lý công việc nền.

Chọn luồng đại diện cho các dependency và dữ liệu quan trọng, không chỉ chọn endpoint đơn giản nhất. Nếu dịch vụ có nhiều tenant, region hoặc loại tài khoản, cần bao phủ các nhóm có cấu hình hoặc quyền khác nhau.

### 2.3. Đặt tiêu chí chấp nhận

Trước khi restore, xác định:

- Ứng dụng phải đạt trạng thái readiness trong thời gian bao lâu.
- Các thao tác nghiệp vụ bắt buộc nào phải thành công.
- SLI nào phải đạt: success rate, latency, error rate hoặc freshness.
- Dữ liệu nào phải tồn tại và bất biến nào phải được giữ.
- Replication lag hoặc indexing lag tối đa được chấp nhận.
- Background job nào phải tiếp tục hoặc chạy bù.
- Các external integration nào được phép mock/sandbox.
- RTO/RPO được tính đến mốc nào.
- Những chức năng nào có thể hoạt động ở degraded mode.

Tiêu chí phải đo được. “Ứng dụng chạy bình thường” quá mơ hồ nếu không nêu route, thao tác, dữ liệu, latency và cửa sổ quan sát.

## 3. Chọn recovery point và tạo dữ liệu kiểm chứng

### 3.1. Recovery point phải đại diện

Chọn một backup có metadata rõ:

- Backup ID và thời điểm tạo.
- Loại backup: full, incremental, snapshot hoặc log backup.
- Chuỗi phụ thuộc cần để restore.
- Phiên bản ứng dụng và schema tương ứng.
- Encryption key version và phương thức giải mã.
- Nguồn dữ liệu và failure domain.
- Checksum hoặc thông tin xác minh integrity.

Một bản backup gần đây chưa chắc phù hợp nếu thiếu transaction log hoặc phụ thuộc vào snapshot khác. Hãy xác minh toàn bộ chuỗi restore theo hướng dẫn của công cụ.

### 3.2. Tạo canary record trước backup

Để biết dữ liệu được phục hồi đến đâu, tạo một số bản ghi thử có định danh duy nhất trước khi backup:

- Một bản ghi được commit trước recovery point.
- Một bản ghi được commit sau recovery point.
- Một giao dịch có nhiều bước liên quan.
- Một object/file có checksum đã biết.
- Một event có event ID và sequence rõ.

Sau restore, truy vấn các bản ghi này để xác minh mốc dữ liệu. Ghi nhận thao tác đã được client xác nhận và timestamp/sequence tương ứng. Không dùng dữ liệu thử gây tác dụng phụ thật như charge tiền hoặc gửi thông báo đến người dùng thật.

### 3.3. Tách dữ liệu thử khỏi production

Restore nên chạy trong môi trường cách ly hoặc một target đã được phê duyệt. Dùng tenant, account, bucket, network và external endpoint thử nghiệm. Nếu dữ liệu production được dùng để kiểm tra, phải áp dụng chính sách bảo vệ dữ liệu và tránh gửi request có tác dụng phụ đến hệ thống thật.

Kiểm tra cấu hình để chắc chắn ứng dụng không trỏ nhầm production database, payment endpoint, email gateway hoặc queue đang phục vụ người dùng. Một smoke test có thể tạo dữ liệu thật nếu môi trường chưa được cô lập.

## 4. Xác minh tính toàn vẹn của dữ liệu trước khi khởi động ứng dụng

### 4.1. Kiểm tra file và cấu trúc backup

Trước khi start service:

- Xác minh checksum hoặc signature.
- Xác minh manifest và metadata đọc được.
- Xác minh đủ các phần full/incremental/log cần thiết.
- Xác minh file không bị cắt cụt hoặc thiếu object.
- Xác minh khóa và quyền giải mã.
- Ghi nhận kích thước, số object và thời gian tải.

Việc file tồn tại hoặc dung lượng gần bằng lần trước không chứng minh nội dung hợp lệ.

### 4.2. Kiểm tra database sau restore

Tùy database, có thể kiểm tra:

- Database mở được và không ở trạng thái recovery lỗi.
- Schema, table, index và constraint cần thiết tồn tại.
- Migration version khớp với ứng dụng dự kiến chạy.
- Transaction log đã được replay đến recovery point.
- Referential integrity và constraint cơ bản hợp lệ.
- Sequence/identity counter không lùi dưới giá trị đã sử dụng.
- Các bảng quan trọng có số lượng và range dữ liệu hợp lý.
- Index có thể được sử dụng hoặc rebuild theo kế hoạch.

Không nên chỉ đếm số dòng. Cần chọn các business key hoặc transaction ID đã biết để kiểm tra nội dung và quan hệ.

### 4.3. Kiểm tra object storage và file

Với object/file:

- Xác minh object key, version và metadata.
- Kiểm tra checksum hoặc content hash.
- Mở được file bằng ứng dụng hoặc parser dự kiến.
- Kiểm tra quyền đọc/ghi theo service identity.
- Kiểm tra liên kết giữa database record và object.
- Xác minh retention, lifecycle và encryption metadata nếu có.

Một database record có thể tồn tại nhưng file đính kèm không được restore; ngược lại, file có thể được phục hồi nhưng database không còn tham chiếu.

### 4.4. Kiểm tra message và event

Nếu hệ thống dùng broker hoặc event log:

- Xác minh topic/queue/partition tồn tại.
- Kiểm tra offset hoặc checkpoint được khôi phục đúng.
- Kiểm tra retention đủ để replay phần dữ liệu cần thiết.
- Xác minh consumer group và subscription.
- Kiểm tra message không bị bỏ qua hoặc xử lý lặp ngoài chính sách.
- Xác minh outbox/inbox và deduplication state.

Không tự ý reset offset về đầu topic để “thử xem consumer có chạy”. Điều đó có thể phát lại event cũ và tạo tác dụng phụ. Hãy dùng topic hoặc consumer group thử nghiệm, hoặc xác định chính xác offset cần kiểm tra.

## 5. Khởi động ứng dụng theo thứ tự dependency

### 5.1. Dependency readiness

Ứng dụng có thể khởi động process nhưng chưa sẵn sàng phục vụ. Trước khi start hoặc đưa traffic vào, xác minh:

- DNS và service discovery phân giải endpoint đúng.
- Network route, firewall và private endpoint cho phép kết nối.
- Secret và certificate có thể truy cập, chưa hết hạn và đúng môi trường.
- Identity provider hoặc workload identity cấp được token.
- Database primary/replica đã sẵn sàng theo vai trò dự kiến.
- Broker, object storage và dependency bắt buộc có thể truy cập.
- Đồng hồ hệ thống đủ đồng bộ cho token, certificate và timestamp.

Các dependency bootstrap phải được xử lý trước. Ví dụ, ứng dụng cần secret từ vault nhưng vault lại cần identity provider; nếu identity provider chỉ có ở site bị mất, runbook phải có bootstrap path đã được kiểm chứng.

### 5.2. Thứ tự khởi động

Thứ tự tùy kiến trúc, nhưng thường cần phân biệt:

1. Network, DNS, identity và secret.
2. Storage, database và các thành phần dữ liệu nền.
3. Broker và các dịch vụ điều phối.
4. API và application service.
5. Worker, scheduler và consumer.
6. Load balancer, routing và traffic người dùng.

Không phải lúc nào broker phải khởi động trước database hoặc ngược lại; cần dùng dependency graph và runbook thật. Điều quan trọng là không cho worker xử lý event trước khi database hoặc schema tương ứng đã sẵn sàng.

### 5.3. Readiness khác liveness

Liveness cho biết process còn sống và có thể tiếp tục chạy. Readiness cho biết instance đủ điều kiện nhận traffic. Một health endpoint có thể chỉ kiểm tra process hoặc một dependency nhỏ.

Sau restore, readiness nên phản ánh những dependency bắt buộc cho luồng phục vụ. Không nên làm readiness phụ thuộc vào mọi hệ thống phụ nếu ứng dụng có thể phục vụ an toàn ở degraded mode. Cần phân loại dependency bắt buộc và tùy chọn.

Kiểm tra cả:

- Process startup.
- Liveness.
- Readiness.
- Dependency health.
- Business probe.
- Background worker readiness.

## 6. Kiểm tra cấu hình, secret và phiên bản ứng dụng

### 6.1. Cấu hình phải khớp recovery target

Xác minh:

- Database endpoint và tên database.
- Broker, queue, topic và consumer group.
- Object storage bucket/container.
- DNS name và service discovery.
- Region/account/project.
- Feature flag và chế độ degraded.
- Connection pool, timeout, retry và circuit breaker.
- Time zone, locale và clock synchronization.
- Schema migration compatibility.

Một ứng dụng có thể khởi động thành công nhưng trỏ đến nhầm môi trường. Kiểm tra config bằng giá trị đã chuẩn hóa hoặc fingerprint an toàn; không ghi secret thật vào log.

### 6.2. Secret, certificate và encryption key

Restore dữ liệu có thể cần key version cũ, trong khi ứng dụng sau restore cần secret hiện hành. Phân biệt:

- Key dùng giải mã backup.
- Key mã hóa dữ liệu đang lưu.
- Secret dùng kết nối database và broker.
- Certificate dùng TLS/mTLS.
- Token hoặc credential của workload identity.

Kiểm tra ứng dụng có thể lấy credential bằng đúng danh tính DR, certificate chain còn hiệu lực và key policy cho phép thao tác cần thiết. Nếu secret đã rotate, cần xác minh phiên bản ứng dụng và dữ liệu có tương thích.

### 6.3. Phiên bản ứng dụng và schema

Không mặc định backup database luôn tương thích với bản ứng dụng mới nhất. Kiểm tra:

- Version ứng dụng được dùng trong restore exercise.
- Schema version trong database.
- Migration đã chạy đến đâu.
- Có migration một chiều không thể rollback không.
- Phiên bản worker và API có cùng contract không.
- Message cũ có tương thích với consumer mới không.

Một số hệ thống cần restore cùng version ứng dụng tại thời điểm backup rồi mới nâng cấp theo quy trình. Kịch bản phải mô tả rõ version được khởi động và thứ tự migration.

## 7. Smoke test sau khi ứng dụng khởi động

Smoke test là tập kiểm tra ngắn nhằm xác minh các chức năng quan trọng có hoạt động sau restore. Smoke test không thay thế full regression hoặc kiểm thử hiệu năng, nhưng phải kiểm tra đủ sâu để tránh kết luận dựa trên process startup.

Một bộ smoke test có thể gồm:

| Lớp | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Process | Service khởi động và không crash loop | Process ổn định |
| Readiness | Endpoint readiness | Instance đủ điều kiện nhận traffic |
| Identity | Workload lấy được token | Danh tính và quyền đúng |
| Database | Query dữ liệu canary | Đọc đúng bản ghi đã biết |
| Write path | Ghi bản ghi thử trong transaction an toàn | Commit và đọc lại đúng |
| Object storage | Đọc object đã restore | Nội dung/checksum khớp |
| Broker | Publish/consume event thử | Event được xử lý đúng một lần về mặt nghiệp vụ |
| External dependency | Gọi sandbox hoặc mock | Kết nối và hợp đồng đúng |
| Cache/search | Đọc dữ liệu và kiểm tra freshness | Kết quả phù hợp nguồn có thẩm quyền |
| Background worker | Xử lý một job thử | Job hoàn tất và checkpoint được cập nhật |
| Observability | Metric/log/trace được phát | Có thể theo dõi lỗi và SLI |

Mỗi kiểm tra cần ghi request ID, test ID, timestamp và expected/actual result. Không chỉ ghi “PASS” mà không lưu bằng chứng.

## 8. Kiểm thử nghiệp vụ đầu-cuối

### 8.1. Chọn transaction đại diện

Một luồng end-to-end nên đi qua nhiều thành phần đã restore:

- Xác thực người dùng thử.
- Đọc dữ liệu đã tồn tại trước backup.
- Tạo hoặc cập nhật một thực thể thử.
- Ghi dữ liệu vào database.
- Phát event hoặc message.
- Consumer nhận và cập nhật read model.
- Worker xử lý tác vụ nền.
- Đọc lại trạng thái cuối và đối soát.

Nếu luồng cần payment, email hoặc shipping, sử dụng sandbox hoặc stub có contract tương đương. Ghi rõ phần nào là thật, phần nào được mô phỏng.

### 8.2. Kiểm tra read-after-restore

Đọc các bản ghi canary đã tạo trước recovery point:

- Bản ghi trước recovery point phải tồn tại nếu thuộc phạm vi backup.
- Bản ghi sau recovery point có thể không tồn tại nếu nằm ngoài RPO; cần đối chiếu chính sách.
- Quan hệ giữa các bảng phải hợp lệ.
- Version và sequence không được lùi ngoài điều kiện đã chấp nhận.
- Các index hoặc read model phải phản ánh dữ liệu theo giới hạn freshness.

### 8.3. Kiểm tra write-after-restore

Sau khi xác minh read path, thực hiện một ghi thử:

1. Tạo entity có ID duy nhất.
2. Commit transaction.
3. Đọc lại từ write source.
4. Đọc từ read replica hoặc projection nếu có.
5. Kiểm tra event được phát và consumer xử lý.
6. Kiểm tra không tạo duplicate khi gửi lại cùng idempotency key.

Ghi thử giúp xác minh ứng dụng không chỉ đọc được dữ liệu backup mà còn có thể tiếp tục hoạt động. Thực hiện trong môi trường cách ly để tránh ghi vào production.

### 8.4. Kiểm tra quyền và phân tách tenant

Restore có thể làm thay đổi hoặc thiếu policy, role mapping và tenant metadata. Kiểm tra:

- Người dùng hợp lệ truy cập đúng dữ liệu.
- Người dùng không có quyền bị từ chối.
- Tenant A không đọc được dữ liệu tenant B.
- Admin và service account có đúng quyền.
- Quyền khẩn cấp hoặc tạm thời không còn rộng hơn chính sách.

Không chỉ kiểm tra một tài khoản admin; kiểm tra cả một số vai trò đại diện.

## 9. Background jobs, scheduler và consumer sau restore

### 9.1. Tránh chạy trùng công việc

Sau restore, scheduler có thể thấy các job cũ chưa hoàn tất và chạy lại. Consumer có thể đọc lại message đã xử lý nhưng checkpoint không được restore đúng. Một job gửi email hoặc charge payment có thể tạo tác dụng phụ trùng.

Kiểm tra:

- Job ID và idempotency key.
- Last successful checkpoint.
- Lease/lock và trạng thái in-flight.
- Retry count và next attempt.
- Consumer offset và deduplication store.
- Outbox/inbox state.
- TTL và chính sách xử lý job hết hạn.

### 9.2. Catch-up backlog có kiểm soát

Nếu có backlog sau restore, đo arrival rate, completion rate, oldest job age và drain rate. Tăng worker không giới hạn có thể làm database hoặc dependency vừa phục hồi quá tải.

Đặt concurrency cap, rate limit và retry backoff. Ưu tiên công việc theo giá trị nghiệp vụ và deadline. Xác định job nào cần replay, job nào đã hết hạn và job nào cần reconciliation.

### 9.3. Kiểm tra lịch chạy bị bỏ lỡ

Với cron hoặc scheduler:

- Xác định job nào bị bỏ lỡ trong thời gian outage.
- Quy định chạy bù một lần hay bỏ qua.
- Xử lý timezone và daylight saving nếu có.
- Tránh hai scheduler cùng chạy một job sau failover.
- Dùng lock hoặc leader election theo thiết kế.
- Đối chiếu kết quả sau khi chạy bù.

## 10. Kiểm tra cache, search index và dữ liệu dẫn xuất

Cache và search index có thể không nằm trong backup hoặc có thể được rebuild từ nguồn dữ liệu chính. Sau restore:

- Xác định cache được restore hay cold start.
- Xác minh cache không giữ dữ liệu cũ sai phiên bản.
- Kiểm tra cache invalidation và TTL.
- Kiểm tra search index version và indexing lag.
- Rebuild index theo đúng snapshot/sequence.
- So sánh kết quả tìm kiếm với nguồn dữ liệu có thẩm quyền.

Một ứng dụng có thể khởi động nhưng trả kết quả thiếu vì index chưa rebuild xong. Nếu index được rebuild bất đồng bộ, readiness và SLI cần thể hiện giới hạn này. Không coi search index là nguồn dữ liệu chính nếu nó chỉ là projection.

## 11. Đo RTO, RPO và thời điểm ứng dụng thực sự phục vụ

### 11.1. Các mốc thời gian

Ghi riêng:

- T0: thời điểm sự cố hoặc yêu cầu phục hồi bắt đầu.
- T1: backup được chọn và có thể truy cập.
- T2: restore data hoàn tất.
- T3: dependency thiết yếu sẵn sàng.
- T4: application process khởi động.
- T5: readiness đạt.
- T6: smoke test nghiệp vụ đạt.
- T7: SLI/SLO đạt trong cửa sổ xác nhận.
- T8: backlog và reconciliation thuộc phạm vi hoàn tất.

Nếu RTO được định nghĩa là thời gian đến khi dịch vụ đạt mức phục vụ cam kết, mốc T7 thường phù hợp hơn T2 hoặc T4. Tổ chức có thể có định nghĩa khác, nhưng phải ghi rõ trước khi chạy.

### 11.2. RPO

RPO là mức mất dữ liệu tối đa có thể chấp nhận, thường đo bằng khoảng thời gian dữ liệu. Để xác minh:

1. Ghi lại transaction cuối cùng được client xác nhận trước sự cố.
2. Sau restore, tìm transaction đó trong nguồn dữ liệu có thẩm quyền.
3. Xác định transaction đã xác nhận nào bị thiếu.
4. Phân biệt dữ liệu chưa xác nhận với dữ liệu đã xác nhận nhưng mất.
5. Đối chiếu timestamp/sequence và khoảng thời gian dữ liệu thiếu.

Không suy ra RPO chỉ từ timestamp của backup file. Cần kiểm tra dữ liệu nghiệp vụ thực tế và semantics của acknowledgment.

### 11.3. Cửa sổ ổn định

Một request thành công ngay sau startup chưa chứng minh SLI đã phục hồi. Xác định cửa sổ quan sát, ví dụ một số phút hoặc một số lượng request đủ lớn, và điều kiện:

- Success rate đạt mục tiêu.
- p95/p99 nằm trong giới hạn.
- Error rate và retry không tăng.
- Queue không tiếp tục tích lũy.
- Dependency health ổn định.
- Dữ liệu ghi/đọc và event hội tụ theo hợp đồng.

Chọn cửa sổ phù hợp với tần suất traffic. Nếu traffic thấp, cần synthetic probe hoặc workload kiểm thử để có đủ quan sát.

## 12. Kịch bản thực hành: restore dịch vụ đơn hàng

Giả sử hệ thống gồm Order API, database, inventory service, payment sandbox, broker và notification worker. Backup được tạo lúc 02:00 UTC; recovery exercise bắt đầu lúc 10:00 UTC.

### Chuẩn bị

- Chọn backup ID và xác minh manifest/checksum.
- Ghi transaction canary trước 02:00.
- Ghi transaction thử sau 02:00 để xác định ranh giới RPO.
- Chuẩn bị database, broker, bucket và secret trong môi trường DR.
- Cấu hình external integrations sang sandbox.
- Chuẩn bị tài khoản test theo nhiều role.
- Đặt SLI, RTO/RPO và điều kiện dừng.

### Thực hiện

1. Restore database và kiểm tra schema, migration, transaction log.
2. Restore object storage và kiểm tra checksum.
3. Khởi động DNS, identity, secret và dependency theo runbook.
4. Khởi động Order API và xác minh liveness/readiness.
5. Đọc canary record và kiểm tra quan hệ dữ liệu.
6. Tạo đơn thử với idempotency key duy nhất.
7. Giữ inventory trong sandbox và xác minh trạng thái reservation.
8. Phát event OrderCreated, kiểm tra consumer và read model.
9. Chạy notification worker ở chế độ test, không gửi ra người dùng thật.
10. Đối soát order, inventory, payment sandbox, event và notification record.
11. Đo success rate, latency, retry, queue lag và thời điểm SLI đạt.

### Tiêu chí đạt

- Database và object có integrity.
- Ứng dụng khởi động và readiness đạt.
- Tài khoản hợp lệ có quyền đúng; tài khoản không hợp lệ bị từ chối.
- Luồng tạo đơn hoàn tất trong sandbox.
- Retry cùng idempotency key không tạo đơn hoặc reservation trùng.
- Event và consumer xử lý đúng.
- Background worker không phát lại tác dụng phụ ngoài phạm vi.
- SLI đạt trong cửa sổ xác nhận.
- RTO/RPO được tính theo các mốc và transaction đã xác định.

### Kết quả chưa đạt có thể gặp

- Restore job xanh nhưng database không mở do thiếu log segment.
- API readiness xanh nhưng ghi lỗi vì migration chưa chạy.
- Order API hoạt động nhưng worker không lấy được token từ identity provider.
- Event consumer đọc lại message cũ và tạo notification trùng.
- Search index chưa rebuild nên truy vấn trả dữ liệu thiếu.
- Payment sandbox hoạt động nhưng cấu hình production endpoint vẫn còn trong một worker.

Mỗi lỗi cần được ghi với bước phát hiện, bằng chứng, phạm vi ảnh hưởng và hành động khắc phục. Không chỉnh sửa dữ liệu để làm test xanh trước khi lưu bằng chứng ban đầu.

## 13. Tiêu chí chấp nhận theo từng lớp

| Lớp | Tiêu chí đạt | Bằng chứng |
|---|---|---|
| Backup artifact | Manifest, checksum, key và chuỗi backup hợp lệ | Backup ID, checksum, restore log |
| Data store | Database/object mở được và integrity đạt | Query, schema version, checksum, transaction IDs |
| Configuration | Endpoint và version đúng recovery target | Config fingerprint, deployment metadata |
| Identity/security | Secret, certificate và role hoạt động đúng | Auth result, policy check, certificate validation |
| Network/dependency | DNS, route và dependency truy cập được | DNS result, connection test, dependency probe |
| Application startup | Process ổn định, readiness đạt | Startup log, readiness probe |
| Business smoke | Luồng đọc/ghi nghiệp vụ đại diện thành công | Request ID, business key, expected/actual |
| Async processing | Event/job được xử lý đúng và checkpoint hợp lệ | Consumer lag, job ledger, event ID |
| Data correctness | Không mất, trùng hoặc vi phạm invariant ngoài phạm vi chấp nhận | Reconciliation report |
| Performance | SLI/SLO đạt trong cửa sổ xác nhận | p95/p99, success rate, error rate |
| Recovery objective | RTO/RPO đáp ứng mục tiêu | Timeline và transaction comparison |

Không đánh dấu đạt nếu chỉ có log “restore completed”. Mỗi lớp cần bằng chứng phù hợp với điều nó tuyên bố.

## 14. Các lỗi đánh giá thường gặp

- **Chỉ kiểm tra exit code:** công cụ hoàn tất nhưng ứng dụng không sử dụng được dữ liệu.
- **Chỉ kiểm tra liveness:** process còn sống nhưng dependency hoặc nghiệp vụ chưa sẵn sàng.
- **Không chạy write test:** đọc được dữ liệu nhưng write path hoặc transaction log có vấn đề.
- **Không kiểm tra schema:** ứng dụng và database lệch version.
- **Bỏ qua secret/certificate:** service không kết nối được hoặc TLS thất bại.
- **Trỏ nhầm production:** test tạo tác dụng phụ thật ngoài ý muốn.
- **Không kiểm tra role:** admin hoạt động nhưng người dùng hoặc workload identity không có quyền.
- **Không kiểm tra background worker:** API xanh nhưng job và event bị kẹt.
- **Không đối soát transaction:** thao tác timeout trước sự cố có thể đã commit.
- **Không kiểm tra idempotency:** replay tạo đơn, payment hoặc event trùng.
- **Không chờ SLI ổn định:** một vài request thành công bị coi là phục hồi.
- **Tính RTO từ restore job:** bỏ qua thời gian dependency, startup và business validation.
- **Không ghi giới hạn test:** sandbox/mock khác production nhưng báo cáo không nêu.

## 15. Checklist cho báo cáo restore

| Nhóm | Câu hỏi xác minh |
|---|---|
| Phạm vi | Ứng dụng, service, dependency, vùng và luồng nghiệp vụ nào được restore? |
| Recovery point | Backup ID, timestamp, chain, manifest và key version đã xác minh chưa? |
| Data integrity | Schema, transaction log, object checksum và quan hệ dữ liệu có hợp lệ không? |
| Configuration | Endpoint, version, feature flag, DNS và region có đúng môi trường DR không? |
| Identity | Secret, certificate, role và workload identity có hoạt động không? |
| Startup | Process, liveness và readiness có đạt không? |
| Smoke test | Các thao tác đọc/ghi và dependency thiết yếu có thành công không? |
| Business flow | Luồng nghiệp vụ đầu-cuối có đạt expected result không? |
| Async work | Queue, consumer, scheduler, checkpoint và DLQ có đúng không? |
| Data correctness | Có đối soát transaction đã xác nhận, request chưa rõ kết quả và invariant không? |
| Performance | Success rate, latency, retry và backlog có đạt tiêu chí không? |
| RTO/RPO | Mốc phục vụ và dữ liệu có được đo theo định nghĩa đã thống nhất không? |
| Isolation | Test có gọi nhầm production hoặc tạo tác dụng phụ thật không? |
| Evidence | Log, trace, query, timestamp, request ID và kết quả đã được lưu chưa? |

## 16. Mẫu kết luận

**Phạm vi phục hồi:** [ứng dụng, service, dependency, môi trường và recovery point].

**Backup/restore:** [backup ID, checksum, chain, restore result và thời gian].

**Data integrity:** [schema, transaction, object, canary record và reconciliation].

**Dependency/configuration:** [DNS, network, identity, secret, certificate, endpoint và version].

**Application startup:** [process, liveness, readiness và thời điểm đạt].

**Business validation:** [smoke test, luồng end-to-end, expected/actual và request ID].

**Background processing:** [queue, event, job, checkpoint, retry và DLQ].

**SLI/SLO:** [success rate, latency, error rate, cửa sổ xác nhận].

**RTO/RPO:** [định nghĩa mốc, kết quả thực tế và transaction đã xác nhận].

**Giới hạn:** [mock/sandbox, loại dữ liệu hoặc dependency chưa được thử].

**Kết luận:** [ứng dụng đã phục vụ được, còn chức năng nào chưa đạt, backlog/sai lệch và hành động tiếp theo].

## 17. Ghi nhớ

Backup job thành công chỉ chứng minh công cụ hoàn tất công việc theo trạng thái của nó. Restore job thành công chỉ chứng minh dữ liệu đã được ghi hoặc phục hồi theo quy trình. Để xác nhận phục hồi, phải khởi động ứng dụng, kiểm tra dependency và identity, xác minh dữ liệu, chạy smoke test và luồng nghiệp vụ đầu-cuối, kiểm tra worker/consumer cùng đối soát giao dịch.

RTO nên được đo đến mốc dịch vụ thực sự đạt tiêu chí phục vụ đã định; RPO cần được xác minh bằng các giao dịch đã xác nhận và dữ liệu còn tồn tại sau restore. Báo cáo phải tách rõ các bước kỹ thuật, trạng thái ứng dụng, tính đúng đắn dữ liệu và giới hạn của môi trường thử nghiệm. Chỉ khi có bằng chứng độc lập từ góc nhìn ứng dụng và nghiệp vụ, tổ chức mới có thể kết luận rằng hệ thống đã phục hồi sau restore thay vì chỉ có một job chạy thành công.
