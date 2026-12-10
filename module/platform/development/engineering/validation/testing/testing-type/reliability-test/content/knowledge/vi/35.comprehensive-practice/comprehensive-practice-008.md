# Restore backup rồi kiểm chứng hành trình nghiệp vụ cùng RTO, RPO

Một bài diễn tập backup và restore chỉ có giá trị khi chứng minh được dịch vụ tiếp tục thực hiện đúng công việc sau khi dữ liệu được phục hồi. Backup file tồn tại, restore command trả mã thành công hoặc process khởi động được chưa đủ để kết luận hệ thống đã phục hồi. Người dùng cần đăng nhập, đọc dữ liệu, tạo hoặc cập nhật giao dịch, các service liên quan phải nhìn thấy cùng một trạng thái hợp lệ và công việc nền phải tiếp tục mà không làm mất hoặc nhân đôi tác dụng nghiệp vụ.

Bài thực hành này xây dựng một diễn tập khôi phục hoàn chỉnh cho hệ thống quản lý đơn hàng. Người học tạo dữ liệu đánh dấu trước và sau recovery point, xác minh backup, restore vào môi trường cô lập, khởi động dependency theo thứ tự, chạy hành trình nghiệp vụ từ đầu đến cuối, đối soát transaction và tính RTO/RPO từ bằng chứng. Cùng một quy trình có thể điều chỉnh cho hệ thống khác bằng cách thay hành trình nghiệp vụ và các invariant tương ứng.

## 1. Mục tiêu và phạm vi của bài thực hành

Sau bài thực hành, cần chứng minh được:

- Recovery point được chọn và chuỗi backup có thể sử dụng.
- Database, object/file và message state cần thiết được phục hồi hoặc tái tạo theo runbook.
- Ứng dụng khởi động với đúng version, configuration, identity và dependency.
- Một hành trình nghiệp vụ quan trọng có thể hoàn tất sau restore.
- Dữ liệu trước recovery point còn đúng; dữ liệu ngoài recovery point được phân loại theo RPO.
- Event, queue, worker và scheduler tiếp tục hoạt động theo chính sách.
- Retry hoặc replay không tạo giao dịch hay side effect trùng.
- RTO và RPO được tính theo mốc đã thống nhất, không suy ra từ trạng thái của restore job.
- Báo cáo có thể truy xuất log, metric, transaction ID và bằng chứng đối soát.

Phạm vi mẫu gồm Order API, database đơn hàng, inventory service, payment sandbox, message broker, object storage và notification worker. Không cần tất cả hệ thống có cùng kiến trúc; hãy lập dependency map của môi trường thực tế và ghi rõ thành phần nào được restore, thành phần nào provision mới, thành phần nào rebuild hoặc replay.

## 2. Phân biệt các kết quả phục hồi

| Kết quả | Điều đã được chứng minh | Điều vẫn cần kiểm tra |
|---|---|---|
| Backup thành công | Công cụ tạo artifact theo trạng thái báo cáo | Artifact có đầy đủ, giải mã được và có thể restore không |
| Restore thành công | Dữ liệu đã được ghi vào target theo quy trình | Schema, transaction, object, quyền và dependency có hợp lệ không |
| Application startup | Process đã chạy | Readiness, kết nối và luồng nghiệp vụ có hoạt động không |
| Business validation | Các hành trình đã chọn cho kết quả đúng | Các luồng ngoài phạm vi và backlog còn lại |
| Recovery được xác nhận | Tiêu chí dữ liệu, nghiệp vụ, SLI và RTO/RPO đã đạt trong phạm vi thử | Những giới hạn hoặc giả định chưa được thử phải được ghi rõ |

Một restore job có thể xanh trong khi ứng dụng không kết nối được database do thiếu secret. API có thể trả health 200 nhưng thao tác tạo đơn lỗi vì migration chưa hoàn tất. Consumer có thể chạy lại event cũ và gửi thông báo trùng. Vì vậy, trạng thái của công cụ backup/restore chỉ là một phần bằng chứng.

## 3. Định nghĩa RTO và RPO trước khi thử

### 3.1. RTO — thời gian phục hồi mục tiêu

RTO (Recovery Time Objective) là khoảng thời gian tối đa được chấp nhận để khôi phục dịch vụ theo tiêu chí đã định. Cần xác định chính xác “dịch vụ được khôi phục” nghĩa là gì.

Các mốc có thể gồm:

- Process đã khởi động.
- Readiness đã đạt.
- API đọc và ghi hoạt động.
- Hành trình nghiệp vụ chính hoàn tất.
- SLI trở lại mục tiêu.
- Backlog quan trọng được xử lý.

Nếu mục tiêu là phục vụ lại hành trình đặt hàng, không dừng đồng hồ ở thời điểm database restore hoàn tất hoặc process vừa khởi động. Chọn mốc kết thúc trước khi chạy test và áp dụng giống nhau khi so sánh các lần diễn tập.

### 3.2. RPO — điểm khôi phục mục tiêu

RPO (Recovery Point Objective) là lượng dữ liệu mất tối đa có thể chấp nhận, thường được biểu diễn thành khoảng thời gian trước sự cố. RPO phải được kiểm tra bằng dữ liệu thực tế và transaction đã được xác nhận.

Phân biệt:

- Transaction đã commit và client đã nhận xác nhận.
- Transaction đã commit nhưng response bị mất.
- Request chưa commit hoặc bị rollback.
- Message đã được nhận nhưng chưa có tác dụng bền vững.
- Event đã được phát nhưng consumer chưa xử lý.

Không coi mọi request timeout là dữ liệu mất; trạng thái có thể chưa xác định. Cần tra cứu theo transaction ID hoặc operation ID.

### 3.3. Chốt tiêu chí đo

Trước khi thử, ghi rõ:

- T0: thời điểm sự cố hoặc yêu cầu phục hồi bắt đầu.
- Mốc kết thúc RTO: thời điểm hành trình nghiệp vụ và SLI đạt tiêu chí.
- Recovery point: timestamp, log position, sequence hoặc backup chain đã chọn.
- Cách xác định transaction cuối cùng được xác nhận trước sự cố.
- Cách tính khoảng mất dữ liệu và cách xử lý transaction UNKNOWN.
- Cửa sổ ổn định cần quan sát sau khi dịch vụ hoạt động lại.

Không thay đổi định nghĩa RTO/RPO sau khi đã thấy kết quả vì sẽ làm mất khả năng so sánh.

## 4. Chuẩn bị môi trường diễn tập an toàn

### 4.1. Tách biệt môi trường

Restore vào môi trường DR hoặc test được cô lập. Xác minh:

- Database target không phải production database.
- Bucket, volume và queue dùng namespace riêng.
- DNS và service discovery trỏ đến endpoint thử.
- Payment, email, shipping và API đối tác dùng sandbox hoặc mock.
- Tài khoản và dữ liệu thử không tạo tác dụng thật cho người dùng.
- Log và telemetry có thể thu thập mà không ghi secret.

Không chạy thao tác phá hủy hoặc ghi đè trên nguồn backup duy nhất. Giữ nguyên artifact nguồn để có thể lặp lại diễn tập.

### 4.2. Lập dependency map

Ghi các thành phần và quan hệ khởi động:

| Thành phần | Vai trò | Cách phục hồi | Điều kiện sẵn sàng |
|---|---|---|---|
| DNS/network | Định tuyến đến DR | Provision hoặc cấu hình lại | Resolve đúng endpoint |
| Identity/secret | Cấp danh tính và credential | Khôi phục hoặc cấp quyền DR | Workload lấy được token/secret |
| Database | Dữ liệu giao dịch | Restore snapshot và log | Query/commit được |
| Object storage | File và chứng từ | Restore hoặc replicate | Đọc object và checksum đúng |
| Broker | Event và queue | Restore metadata/offset hoặc tạo lại | Producer/consumer truy cập được |
| Application | API và business logic | Deploy version tương thích | Readiness và smoke test đạt |
| Worker/scheduler | Công việc nền | Deploy và resume checkpoint | Job được xử lý an toàn |
| External integration | Payment/email/shipping | Sandbox hoặc endpoint DR | Contract test đạt |

Thứ tự thực tế phải theo dependency graph. Một số hệ thống cần identity trước secret; database cần encryption key; worker chỉ được chạy sau khi database và broker đã sẵn sàng. Ghi rõ điều kiện thay vì dùng một thứ tự chung cho mọi module.

### 4.3. Chuẩn bị người phụ trách và điều kiện dừng

Chỉ định người điều phối, người thực hiện restore, người xác minh dữ liệu và người theo dõi SLI. Ghi kênh liên lạc và cách dừng thử.

Dừng diễn tập nếu:

- Traffic hoặc credential có nguy cơ chạm production.
- Backup chain hoặc encryption key không thể xác minh.
- Telemetry quan trọng mất khả năng quan sát.
- Tải hoặc backlog ảnh hưởng hệ thống dùng chung.
- Dữ liệu thử tạo side effect ngoài dự kiến.
- Có sai lệch dữ liệu không kiểm soát được.

## 5. Tạo dữ liệu đánh dấu và hành trình nghiệp vụ trước backup

### 5.1. Tạo marker có thể đối chiếu

Trước khi tạo backup, tạo các bản ghi thử có ID duy nhất:

- Customer test và địa chỉ nhận hàng.
- Một sản phẩm với số lượng tồn kho đã biết.
- Một đơn hàng đã hoàn tất trước recovery point.
- Một đơn hàng đang ở trạng thái PENDING để thử xử lý trạng thái chưa hoàn tất.
- Một object/file có checksum đã biết.
- Một event có event ID và sequence rõ.

Ghi business key, transaction ID, timestamp UTC, trạng thái và kết quả xác nhận của client. Không dùng dữ liệu chỉ có timestamp mà thiếu ID ổn định; timestamp có thể bị lệch hoặc trùng.

### 5.2. Tạo transaction ở hai phía recovery point

Để đo RPO, cần có transaction trước và sau điểm phục hồi dự kiến:

1. Tạo và xác nhận transaction A trước recovery point.
2. Xác minh A đã commit theo hợp đồng và ghi transaction ID.
3. Tạo transaction B sau recovery point.
4. Nếu thử point-in-time recovery, ghi transaction B có nằm sau timestamp/sequence đã chọn hay không.
5. Khi restore, đối chiếu A và B với recovery policy.

Transaction A phải còn nếu nằm trong durability contract của recovery point. Transaction B có thể không tồn tại nếu nó nằm sau recovery point; cần ghi rõ đó là mất dữ liệu nằm trong RPO hay vi phạm cam kết.

### 5.3. Lưu kỳ vọng nghiệp vụ

Tạo một bảng kỳ vọng ngoài hệ thống được restore, hoặc một artifact test được quản lý riêng, gồm:

- ID của entity.
- Các field quan trọng.
- Trạng thái expected.
- Số lượng và tổng tiền.
- Quan hệ giữa order, payment và reservation.
- Event ID và object checksum.
- Thao tác nào client đã nhận xác nhận.

Không lấy chính dữ liệu đã restore làm nguồn duy nhất để xác định dữ liệu đúng; cần một nguồn kỳ vọng độc lập.

## 6. Chọn và xác minh backup

Trước restore, lưu:

- Backup ID và thời điểm tạo.
- Loại backup: full, incremental, snapshot hoặc log backup.
- Danh sách artifact và dependency chain.
- Database engine/version và schema version.
- Encryption key/version và quyền giải mã.
- Checksum, manifest và kích thước.
- Nguồn và failure domain.
- Transaction log position hoặc sequence nếu có.

Xác minh artifact có thể đọc, manifest hợp lệ và đủ thành phần. Nếu dùng incremental hoặc point-in-time recovery, phải xác minh toàn bộ chuỗi từ full backup đến mốc phục hồi.

Không kết luận backup có thể restore chỉ vì file tồn tại hoặc dung lượng gần giống lần trước. Cần thực hiện kiểm tra integrity theo công cụ và ghi lại kết quả.

## 7. Thực hiện restore theo runbook

### 7.1. Ghi mốc bắt đầu

Ghi T0 theo định nghĩa diễn tập, experiment ID, người điều phối và trạng thái ban đầu. Nếu T0 là lúc fault được kích hoạt, không dùng thời điểm người vận hành bắt đầu đọc runbook.

### 7.2. Phục hồi dữ liệu nền

Thực hiện theo runbook của hệ thống:

1. Chuẩn bị target và quyền truy cập.
2. Cấp encryption key hoặc quyền giải mã.
3. Restore full backup.
4. Áp dụng incremental hoặc transaction log đến recovery point.
5. Kiểm tra trạng thái recovery của database.
6. Restore object/file và xác minh checksum.
7. Khôi phục hoặc tạo lại broker metadata, topic, queue và consumer state theo thiết kế.
8. Ghi thời điểm hoàn tất từng thành phần.

Nếu dữ liệu được backup theo nhiều hệ thống, cần có cách giữ consistency giữa chúng. Có thể dùng coordinated snapshot, quiesce, sequence watermark hoặc reconciliation sau restore. Không giả định snapshot của database và object storage tự động đại diện cho cùng một thời điểm.

### 7.3. Kiểm tra dữ liệu trước khi mở traffic

Kiểm tra:

- Database mở được và schema đúng version.
- Migration phù hợp với ứng dụng.
- Transaction log được replay đến mốc đã chọn.
- Primary/replica role đúng.
- Sequence/identity counter không lùi ngoài dự kiến.
- Object có đủ và checksum khớp.
- Broker topic/queue và offset/checkpoint hợp lệ.
- Secret, certificate và service identity hoạt động.

Chưa mở traffic người dùng thật trong diễn tập. Trước hết chạy smoke test bằng tài khoản và dữ liệu thử.

## 8. Khởi động ứng dụng và xác minh dependency

### 8.1. Khởi động theo dependency graph

Một thứ tự tham khảo:

1. Network, DNS và service discovery.
2. Identity provider, secret và encryption access.
3. Database và storage.
4. Broker, queue và event infrastructure.
5. Application API.
6. Worker, scheduler và consumer.
7. Routing/load balancer trong môi trường DR.

Điều chỉnh theo dependency thực tế. Nếu worker chạy trước khi database hoặc schema sẵn sàng, nó có thể tiêu thụ message rồi thất bại giữa xử lý.

### 8.2. Readiness và health

Kiểm tra riêng:

- Process startup.
- Liveness.
- Readiness.
- Dependency probe.
- Business probe.
- Worker readiness.

Readiness phải thể hiện instance đủ điều kiện nhận loại traffic dự kiến. Một health endpoint chỉ trả 200 khi process còn sống không chứng minh database write, payment sandbox hoặc queue consumer hoạt động.

### 8.3. Xác minh cấu hình và danh tính

Kiểm tra database endpoint, bucket, broker, region, feature flag, timeout, retry policy, connection pool và phiên bản ứng dụng. Xác minh secret và certificate còn hiệu lực, service account có quyền tối thiểu cần thiết.

Không ghi secret thật vào log hoặc báo cáo. Có thể lưu config fingerprint, secret version hoặc kết quả kiểm tra quyền để chứng minh cấu hình đúng.

## 9. Chạy hành trình nghiệp vụ đầu-cuối

Hành trình mẫu cho hệ thống đơn hàng:

1. Đăng nhập bằng customer test.
2. Đọc customer và product đã tồn tại trước recovery point.
3. Tạo một order mới với business key duy nhất.
4. Kiểm tra inventory reservation.
5. Thực hiện payment authorization trên sandbox.
6. Chuyển order sang trạng thái xác nhận.
7. Phát OrderConfirmed event.
8. Consumer cập nhật read model hoặc downstream state.
9. Worker tạo shipment test hoặc ghi nhận shipment request.
10. Notification worker xử lý bản ghi thông báo trong chế độ test.
11. Đọc lại order, payment, reservation và event để đối chiếu.

### 9.1. Kiểm tra dữ liệu cũ

Đọc lại các marker đã tạo trước recovery point:

- Customer và product có đủ field quan trọng.
- Order đã hoàn tất có trạng thái và tổng tiền đúng.
- Payment record khớp order.
- Reservation khớp số lượng.
- Object/file mở được và checksum khớp.
- Event hoặc read model có sequence phù hợp.

### 9.2. Kiểm tra write path mới

Tạo một giao dịch mới sau restore, commit và đọc lại từ nguồn có thẩm quyền. Kiểm tra các constraint, transaction và event phát sinh. Dùng ID duy nhất để có thể đối soát.

### 9.3. Kiểm tra idempotency

Gửi lại cùng operation với cùng idempotency key theo hợp đồng:

- Không tạo order thứ hai.
- Không giữ hàng hai lần.
- Không tạo payment thứ hai.
- Không phát tác dụng nghiệp vụ trùng.
- Response hoặc trạng thái trả về nhất quán với operation ban đầu.

Kiểm tra này đặc biệt quan trọng khi request trước sự cố có thể đã commit nhưng client không nhận response.

## 10. Kiểm tra queue, worker và công việc nền

Sau restore, background processing có thể cần replay hoặc resume:

- Queue depth và oldest message age.
- Consumer group, partition assignment và offset.
- Outbox/inbox state.
- Job checkpoint và lease.
- Retry count và dead-letter queue.
- Scheduler và missed execution policy.

Không reset offset hoặc replay toàn bộ event chỉ để thấy consumer chạy. Chọn tập message thử có ID rõ và xác định offset/checkpoint trước khi bắt đầu.

### 10.1. Kiểm tra message đã xử lý nhưng chưa ack

Một consumer có thể commit dữ liệu rồi crash trước ack. Sau restore, message có thể được giao lại. Xác minh idempotency hoặc inbox ngăn tác dụng phụ trùng.

### 10.2. Kiểm tra job đang chạy lúc sự cố

Job PENDING hoặc IN_PROGRESS cần được phân loại:

- Chưa bắt đầu, có thể chạy.
- Đã checkpoint, có thể resume.
- Đã tạo side effect nhưng chưa ghi trạng thái hoàn tất.
- Kết quả chưa xác định, cần truy vấn nguồn có thẩm quyền.
- Đã hết hạn, cần bỏ qua hoặc chạy bù theo policy.

Không đánh dấu mọi job chưa hoàn tất là thất bại. Cần xác định kết quả thật trước retry.

### 10.3. Drain backlog có kiểm soát

Đo arrival rate, completion rate, queue depth và oldest age. Đặt concurrency cap để database hoặc dependency vừa phục hồi không bị quá tải. Xác định thứ tự ưu tiên, retry backoff và điều kiện chuyển job vào manual review.

## 11. Đối soát dữ liệu và invariant nghiệp vụ

Sau hành trình end-to-end, đối chiếu dữ liệu ở tất cả thành phần liên quan.

Các invariant mẫu:

- Mỗi order đã xác nhận có đúng payment state theo chính sách.
- Một order không có nhiều reservation active ngoài thiết kế.
- Số lượng tồn kho không âm.
- Tổng tiền order khớp line item, discount và tax.
- Transaction đã xác nhận trước recovery point còn trong dữ liệu.
- Event đã xử lý không tạo duplicate side effect.
- Object key được tham chiếu trong database có object tương ứng.
- Version hoặc sequence không lùi.
- Job đã hoàn tất có kết quả bền vững.

### 11.1. Phân loại kết quả đối soát

| Kết quả | Ý nghĩa | Xử lý |
|---|---|---|
| PRESENT_AND_VALID | Dữ liệu có và đúng | Đạt |
| MISSING_WITHIN_RPO | Dữ liệu nằm ngoài recovery point và trong RPO chấp nhận | Ghi nhận lượng mất dữ liệu |
| MISSING_BEYOND_RPO | Dữ liệu đã xác nhận bị thiếu vượt RPO | Không đạt |
| DUPLICATE | Có nhiều bản ghi hoặc side effect cùng operation | Điều tra idempotency/replay |
| UNKNOWN_OUTCOME | Chưa xác định thao tác đã commit hay chưa | Tra cứu ledger/provider/log có thẩm quyền |
| STALE | Dữ liệu tồn tại nhưng chưa hội tụ theo giới hạn | Chờ catch-up hoặc sửa recovery |
| INCONSISTENT | Các service hoặc bản ghi liên quan không khớp | Reconciliation/repair theo runbook |

Không xóa hoặc sửa bản ghi sai trước khi lưu bằng chứng. Giữ danh sách business key, transaction ID và trạng thái trước/sau để có thể giải thích kết quả.

## 12. Tính RTO từ timeline thực tế

Ghi các mốc UTC:

| Mốc | Ý nghĩa |
|---|---|
| T0 | Sự cố hoặc yêu cầu phục hồi bắt đầu |
| T1 | Backup được chọn và truy cập được |
| T2 | Restore database hoàn tất |
| T3 | Dependency thiết yếu sẵn sàng |
| T4 | Application process khởi động |
| T5 | Readiness đạt |
| T6 | Smoke test nghiệp vụ đạt |
| T7 | Hành trình nghiệp vụ chính thành công |
| T8 | SLI đạt ngưỡng trong cửa sổ xác nhận |
| T9 | Backlog và reconciliation trong phạm vi hoàn tất |

Nếu định nghĩa RTO kết thúc khi luồng nghiệp vụ chính được phục vụ ổn định, chọn T8 làm mốc kết thúc. Nếu hợp đồng RTO có định nghĩa khác, ghi rõ. Không dùng T2 hoặc T4 làm mốc thay thế khi dịch vụ chưa phục vụ được.

Công thức:

    RTO thực tế = thời điểm đạt tiêu chí phục hồi - T0

So sánh RTO thực tế với mục tiêu đã đặt. Ghi cả các duration thành phần để biết thời gian bị tiêu tốn ở backup selection, restore, dependency bootstrap, startup, validation hay backlog.

## 13. Tính RPO bằng transaction đã xác nhận

Giả sử fault bắt đầu lúc 10:10:00 UTC. Transaction cuối cùng được client xác nhận trước fault có timestamp 10:09:50. Sau restore, transaction mới nhất có thể xác minh trong nguồn dữ liệu phục hồi có timestamp 10:07:30.

Khoảng từ fault đến recovery point:

    RPO thực tế = 10:10:00 - 10:07:30 = 2 phút 30 giây

Trong ví dụ này, các transaction đã xác nhận từ sau 10:07:30 đến trước fault cần được liệt kê và đối soát. Nếu có transaction đã xác nhận bị thiếu, đó là dữ liệu mất thực tế; nếu chỉ có request timeout hoặc chưa commit, cần giữ trạng thái UNKNOWN cho đến khi tra cứu được.

Timestamp chỉ là cách trình bày dễ hiểu. Với hệ thống có transaction log, sequence hoặc offset, dùng chúng để xác định chính xác thứ tự và recovery point. Đồng hồ lệch giữa client và database có thể làm phép tính theo timestamp sai.

### 13.1. RPO không chỉ là thời điểm backup

Point-in-time recovery có thể replay log sau snapshot. Vì vậy, recovery point thực tế có thể mới hơn thời điểm backup full. Ngược lại, log chain thiếu hoặc replica lag có thể làm recovery point cũ hơn kỳ vọng.

Ghi:

- Backup timestamp.
- Log/sequence/offset cuối được replay.
- Transaction cuối đã xác nhận trước fault.
- Transaction cuối có mặt sau restore.
- Danh sách transaction thiếu hoặc UNKNOWN.
- Khoảng thời gian dữ liệu mất và RPO mục tiêu.

## 14. Timeline minh họa cho diễn tập

Các mốc dưới đây là ví dụ giả định để minh họa cách báo cáo:

| UTC | Sự kiện | Bằng chứng |
|---|---|---|
| 09:55:00 | Baseline SLI ổn định, queue thấp | Dashboard và synthetic probe |
| 10:00:00 | T0: bắt đầu diễn tập phục hồi | Experiment record |
| 10:01:00 | Xác định recovery point và backup chain | Manifest và restore plan |
| 10:04:00 | Database restore hoàn tất | Restore log |
| 10:06:00 | Object và broker state sẵn sàng | Checksum, broker metadata |
| 10:08:00 | DNS, identity và secret DR được xác minh | DNS/auth probe |
| 10:10:00 | Application process khởi động | Startup log |
| 10:11:00 | Readiness đạt | Health probe |
| 10:13:00 | Smoke test đọc/ghi thành công | Request ID và transaction ID |
| 10:16:00 | Hành trình order end-to-end thành công | Business test report |
| 10:19:00 | SLI đạt ngưỡng trong cửa sổ xác nhận | SLI dashboard |
| 10:27:00 | Backlog quan trọng được xử lý | Queue/worker metrics |
| 10:32:00 | Reconciliation hoàn tất | Reconciliation report |

Nếu RTO kết thúc tại T19 theo định nghĩa ví dụ, RTO thực tế là 19 phút. Nếu mục tiêu là 15 phút, diễn tập không đạt RTO dù restore job chỉ mất 4 phút. Kết quả này giúp xác định dependency bootstrap và validation chiếm phần thời gian đáng kể.

## 15. Kiểm tra SLI/SLO sau restore

Một request thành công đơn lẻ chưa chứng minh dịch vụ ổn định. Chọn cửa sổ xác nhận đủ dài và đủ mẫu:

- Success rate của luồng nghiệp vụ chính.
- Error rate theo endpoint và loại lỗi.
- p95/p99 latency.
- Timeout và retry rate.
- Queue depth và oldest message age.
- Consumer lag và processing rate.
- Data freshness và replication lag.
- Workflow completion rate.
- Tỷ lệ transaction UNKNOWN hoặc cần reconciliation.

Nếu traffic thấp, dùng synthetic workload có ID riêng. Ghi rõ số lượng request và giới hạn mẫu. Phân biệt API đã phục hồi với các chức năng phụ còn ở degraded mode.

## 16. Kịch bản lỗi cần thử thêm

Sau lượt cơ bản, có thể mở rộng diễn tập từng fault riêng:

| Fault | Câu hỏi cần xác minh |
|---|---|
| Backup artifact hỏng | Integrity check có phát hiện trước restore không? |
| Thiếu transaction log | Restore có dừng rõ ràng thay vì báo thành công sai không? |
| Key hoặc secret không truy cập được | Dependency bootstrap có phát hiện và báo đúng không? |
| Schema lệch version | Ứng dụng có từ chối hoặc chạy migration theo thứ tự an toàn không? |
| Broker offset cũ | Consumer có tránh replay gây duplicate không? |
| Object thiếu | Reconciliation có tìm được record tham chiếu bị thiếu không? |
| Replica lag | Recovery point có được xác minh từ dữ liệu thực tế không? |
| Response mất sau commit | UNKNOWN outcome có được tra cứu trước retry không? |
| Worker restart | Job có resume từ checkpoint và giữ idempotency không? |
| DNS hoặc endpoint cũ | Ứng dụng có kết nối đúng DR target không? |

Không kết hợp mọi fault trong lần đầu. Mỗi lượt nên có giả thuyết, phạm vi, điều kiện dừng và expected result riêng để xác định nguyên nhân nếu không đạt.

## 17. Bằng chứng phải lưu

| Nhóm | Artifact |
|---|---|
| Kế hoạch | Scope, dependency map, runbook version, RTO/RPO và điều kiện dừng |
| Backup | Backup ID, manifest, checksum, encryption key version và chain |
| Restore | Restore command/log, target, timestamp, log position và kết quả |
| Application | Version, config fingerprint, startup/readiness và dependency probe |
| Business test | Test ID, business key, request ID, expected/actual result |
| Data | Transaction ID, marker, object checksum, invariant và reconciliation |
| Async | Event ID, offset, checkpoint, queue depth, retry và DLQ |
| Observability | SLI/SLO, latency, error rate, backlog và timeline |
| RTO/RPO | T0, recovery milestone, transaction cuối và phép tính |
| Review | Kết luận, giới hạn, owner và action item |

Lưu timestamp UTC, tên môi trường, phiên bản và experiment ID. Bảo vệ dữ liệu nhạy cảm; không đưa secret, token hoặc dữ liệu cá nhân không cần thiết vào artifact.

## 18. Checklist thực hiện

| Giai đoạn | Câu hỏi xác minh |
|---|---|
| Trước thử | Scope, owner, môi trường cô lập và stop condition đã rõ chưa? |
| RTO/RPO | Định nghĩa mốc bắt đầu/kết thúc và recovery point đã chốt chưa? |
| Marker | Có transaction trước/sau recovery point với ID độc lập không? |
| Backup | Manifest, checksum, key và backup chain có hợp lệ không? |
| Restore | Database, object và broker state có phục hồi theo runbook không? |
| Dependency | DNS, network, identity, secret và certificate có đúng không? |
| Application | Version, schema, config, liveness và readiness có đạt không? |
| Business | Hành trình đọc/ghi và luồng end-to-end có thành công không? |
| Async | Queue, consumer, scheduler và job checkpoint có đúng không? |
| Idempotency | Retry/replay có tránh duplicate side effect không? |
| Data | Transaction đã xác nhận, invariant và object reference có khớp không? |
| SLI | Success rate, latency, error rate và freshness có ổn định không? |
| RTO | Mốc phục vụ thực tế có nằm trong mục tiêu không? |
| RPO | Transaction đã xác nhận bị mất có nằm trong giới hạn không? |
| Evidence | Mỗi kết luận có log, metric, trace hoặc record đối chiếu không? |

## 19. Mẫu báo cáo diễn tập

**Mục tiêu và phạm vi:** [service, dependency, region, business flow].

**Môi trường:** [DR/test target, version, config, identity và external sandbox].

**RTO/RPO mục tiêu:** [định nghĩa mốc kết thúc và recovery point].

**Backup:** [backup ID, timestamp, chain, checksum, key và integrity result].

**Restore:** [các thành phần, thời gian từng bước, log position và lỗi].

**Application readiness:** [startup, liveness, readiness, dependency probe].

**Business journey:** [các bước, business key, request ID, expected/actual].

**Async processing:** [queue, event, job, checkpoint, retry và backlog].

**Data reconciliation:** [transaction có mặt, thiếu, duplicate, UNKNOWN và invariant].

**RTO thực tế:** [T0, mốc phục vụ, duration và mục tiêu].

**RPO thực tế:** [fault time, recovery point, transaction cuối và khoảng mất dữ liệu].

**SLI/SLO:** [success rate, latency, error rate, cửa sổ ổn định].

**Giới hạn:** [sandbox/mock, dependency chưa thử, dữ liệu hoặc telemetry thiếu].

**Kết luận:** [đạt/không đạt, nguyên nhân có bằng chứng, action item, owner và hạn xử lý].

## 20. Tiêu chí kết luận

Chỉ kết luận diễn tập đạt khi:

1. Artifact và backup chain được xác minh.
2. Restore hoàn tất đến recovery point đã chọn.
3. Dependency và ứng dụng khởi động đúng cấu hình.
4. Hành trình nghiệp vụ chính thực hiện được từ đầu đến cuối.
5. Dữ liệu đã xác nhận và các invariant nằm trong giới hạn chấp nhận.
6. Queue, worker và scheduler tiếp tục an toàn.
7. SLI đạt tiêu chí trong cửa sổ ổn định.
8. RTO và RPO được tính từ bằng chứng và nằm trong mục tiêu.

Nếu một luồng nghiệp vụ chính chưa được kiểm tra, không ghi “full recovery”. Có thể kết luận phục hồi một phần và nêu rõ chức năng còn thiếu. Nếu transaction có kết quả chưa xác định, giữ trạng thái UNKNOWN và ghi kế hoạch tra cứu; không tự coi nó là thành công hoặc thất bại.

## 21. Ghi nhớ

Một diễn tập restore có ý nghĩa phải đi từ backup artifact đến hành trình nghiệp vụ thực tế. Hãy tạo marker và transaction ID trước thử nghiệm, xác minh recovery point, restore vào môi trường cô lập, khởi động dependency đúng thứ tự, kiểm tra ứng dụng và chạy luồng đọc/ghi end-to-end. Sau đó đối soát database, object, event, queue và side effect.

RTO được tính đến mốc dịch vụ đạt tiêu chí phục vụ đã định, không phải thời điểm restore command kết thúc. RPO được chứng minh bằng transaction đã xác nhận và dữ liệu còn tồn tại sau recovery, có xét log position hoặc sequence thay vì chỉ nhìn timestamp backup. Kết hợp timeline, SLI/SLO và reconciliation giúp phân biệt phục hồi kỹ thuật với phục hồi nghiệp vụ. Chỉ khi có bằng chứng độc lập cho cả dữ liệu, hành trình người dùng và mục tiêu thời gian, tổ chức mới có thể xác nhận hệ thống đã phục hồi đúng.
