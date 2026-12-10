# Đo RTO, RPO trên hành trình nghiệp vụ hoàn chỉnh

## Mục tiêu

Một hệ thống có thể báo tất cả instance đã chạy, database đã mở kết nối và load balancer đã có endpoint, nhưng khách hàng vẫn chưa hoàn tất được một giao dịch. Một đơn hàng có thể đã được tạo nhưng chưa trừ tồn kho; payment provider có thể đã thu tiền nhưng trạng thái đơn chưa được cập nhật; message có thể nằm trong queue nhưng chưa được consumer xử lý. Vì vậy, đo khả năng khôi phục thảm họa phải đi theo hành trình nghiệp vụ hoàn chỉnh, từ lúc một thao tác được chấp nhận tới khi kết quả cuối cùng được xác nhận và dữ liệu liên quan nhất quán.

**Recovery Time Objective (RTO)** là khoảng thời gian mục tiêu để khôi phục một dịch vụ hoặc năng lực nghiệp vụ sau gián đoạn. **Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu có nguy cơ mất trước thời điểm sự cố. Hai mục tiêu liên quan nhưng không thay thế nhau: dịch vụ có thể hoạt động trở lại nhanh nhưng mất các giao dịch đã xác nhận; hoặc dữ liệu được giữ đầy đủ nhưng thời gian khôi phục quá lâu.

Bài học này thuộc chương **Khôi phục thảm họa** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách xác định RTO/RPO theo hành trình nghiệp vụ, đặt mốc thời gian đo, tạo giao dịch thử có thể truy nguyên, kiểm thử failover/restore, đối soát dữ liệu, xử lý giao dịch chưa rõ và xác nhận phục hồi thực tế. Mục tiêu là tạo bằng chứng cho thấy các chức năng quan trọng trở lại trong thời hạn yêu cầu và dữ liệu được phục hồi trong giới hạn đã cam kết.

## 1. RTO và RPO trả lời hai câu hỏi khác nhau

RTO trả lời: **Sau sự cố, mất bao lâu để khôi phục chức năng cần thiết?**

RPO trả lời: **Sau khi phục hồi, dữ liệu cũ nhất có thể chấp nhận là tới thời điểm nào, và lượng dữ liệu nào có thể bị mất?**

| Mục tiêu | Đại lượng | Cách hiểu | Bằng chứng chính |
|---|---|---|---|
| RTO | Thời gian | Thời gian từ mốc gián đoạn được định nghĩa tới khi năng lực nghiệp vụ phục hồi theo tiêu chí | Timeline, synthetic journey, SLI |
| RPO | Điểm dữ liệu | Khoảng dữ liệu có thể mất giữa trạng thái phục hồi và trạng thái ngay trước sự cố | Transaction ID, commit time, log position, reconciliation |

Ví dụ, một hành trình thanh toán có RTO 30 phút và RPO 5 phút:
- Hành trình phải có thể hoàn tất giao dịch hợp lệ trở lại trong 30 phút theo định nghĩa đã thống nhất.
- Dữ liệu đã xác nhận có thể mất tối đa trong giới hạn tương đương 5 phút theo semantics lưu trữ và cam kết nghiệp vụ.
- Nếu API trả success cho một khoản thanh toán nhưng khoản đó biến mất sau restore, cần tính vào kiểm tra RPO và tính đúng đắn nghiệp vụ, dù endpoint đã hoạt động trở lại.

Không lấy thời điểm process khởi động làm RTO nếu người dùng vẫn chưa thể hoàn tất công việc. Không lấy replication lag trung bình làm bằng chứng duy nhất rằng RPO đạt.

## 2. Đo theo hành trình nghiệp vụ hoàn chỉnh

Hành trình nghiệp vụ là chuỗi bước cần thiết để hoàn tất một kết quả mà người dùng hoặc hệ thống khác dựa vào. Nó có thể đi qua nhiều service, database, message broker và nhà cung cấp bên ngoài.

Ví dụ hành trình đặt hàng:

~~~text
Người dùng gửi yêu cầu đặt hàng
            |
            v
Order API xác thực và tạo order
            |
            v
Inventory giữ hàng
            |
            v
Payment provider xác nhận thanh toán
            |
            v
Order service cập nhật trạng thái
            |
            v
Event được phát và consumer xử lý
            |
            v
Thông báo / downstream projection cập nhật
            |
            v
Đối soát trạng thái cuối của đơn hàng
            |
            v
Hành trình hoàn tất
~~~

Nếu chỉ kiểm tra Order API trả HTTP 200, nhóm chưa biết inventory đã giữ hàng hay payment đã thành công. Nếu payment đã thành công nhưng order chưa cập nhật, hệ thống chưa phục hồi đầy đủ cho hành trình này.

### Chọn các hành trình quan trọng

Liệt kê các journey có tác động trực tiếp tới hoạt động:
- Đăng nhập và xác thực.
- Tạo đơn và thanh toán.
- Đọc hoặc cập nhật hồ sơ.
- Ghi nhận giao dịch tài chính.
- Tiếp nhận và xử lý message.
- Tra cứu dữ liệu đã cam kết.
- Hoàn tất tác vụ nền có deadline.
- Khôi phục quyền quản trị hoặc điều phối.

Mỗi journey cần có:
- Trigger và kết quả cuối.
- Các service/dependency bắt buộc.
- Các bước đồng bộ và bất đồng bộ.
- Định nghĩa thành công, thất bại và trạng thái chưa rõ.
- SLO/RTO/RPO tương ứng.
- Dữ liệu cần đối soát.
- Cách chạy synthetic test an toàn.

Không nhất thiết mọi bước phụ như gửi email phải chặn việc công nhận hành trình cốt lõi đã phục hồi. Phải xác định rõ bước nào là bắt buộc, bước nào được phép xử lý sau và deadline của phần xử lý sau.

## 3. Định nghĩa điểm bắt đầu và kết thúc của RTO

Một phép đo RTO chỉ có ý nghĩa khi mốc bắt đầu và điều kiện kết thúc được định nghĩa trước.

### Mốc bắt đầu

Có thể chọn một trong các mốc:
- Sự cố bắt đầu theo fault controller.
- Người dùng đầu tiên không thể hoàn tất journey.
- Monitoring phát hiện lỗi.
- Incident được xác nhận.
- Disaster recovery được kích hoạt.

Các mốc này không giống nhau. Nếu RTO theo hợp đồng tính từ lúc service thực sự mất chức năng, không được thay bằng thời điểm đội vận hành bắt đầu xử lý vì phát hiện muộn.

Nên lưu đồng thời:
- T_fault: fault thực sự bắt đầu.
- T_impact: hành trình đầu tiên bị ảnh hưởng.
- T_detect: hệ thống phát hiện.
- T_declared: sự cố được tuyên bố.
- T_recovery_start: hành động phục hồi bắt đầu.

### Mốc kết thúc

Không kết thúc RTO chỉ vì:
- Container đã Running.
- Database đã mở cổng.
- DNS đã trỏ sang region mới.
- Dashboard chuyển màu xanh.
- Một health check trả success.

Chọn một tiêu chí kết thúc ở cấp journey, ví dụ:
- Synthetic transaction mới hoàn tất từ đầu tới cuối.
- Kết quả được lưu bền vững và đọc lại từ nguồn có thẩm quyền.
- Các bước downstream bắt buộc đã hoàn tất.
- Error ratio và latency nằm trong giới hạn yêu cầu.
- Trạng thái này được duy trì liên tục trong settling window đã định.

Khi đó:

\[
T_{\mathrm{RTO,actual}} = T_{\mathrm{journey\ recovered}} - T_{\mathrm{impact\ start}}
\]

Công thức là khung đo; hợp đồng có thể quy định mốc bắt đầu khác. Báo cáo phải nêu chính xác định nghĩa đã dùng.

### Phân biệt service recovery và business recovery

Có thể ghi hai mốc riêng:
- **Technical recovery:** hạ tầng và các service thành phần hoạt động.
- **Business recovery:** hành trình nghiệp vụ có thể hoàn tất đúng và dữ liệu được xác minh.

Khoảng cách giữa hai mốc là thông tin quan trọng. Nếu technical recovery đạt sau 12 phút nhưng business recovery đạt sau 27 phút do queue drain và reconciliation, RTO theo journey là 27 phút nếu đó là định nghĩa mục tiêu.

## 4. Định nghĩa RPO bằng dữ liệu có thể truy nguyên

RPO không chỉ là cấu hình backup chạy mỗi 5 phút hoặc replication lag dưới 5 phút. Cần chứng minh điểm dữ liệu thực tế có thể phục hồi sau sự cố.

### Transaction ledger cho bài thử

Tạo các giao dịch thử có:
- Logical transaction ID duy nhất.
- Thời điểm tạo và thời điểm caller nhận xác nhận.
- Thời điểm commit hoặc durable acknowledgement.
- Sequence/version hoặc log position nếu có.
- Journey ID và correlation ID.
- Kết quả cuối ở từng dependency.
- Trạng thái sau khi restore/failover.

Lưu một manifest độc lập ở phía workload generator hoặc hệ thống kiểm soát thử để biết những giao dịch nào đã được gửi và những giao dịch nào đã nhận xác nhận.

### Tính RPO thực tế

Cách diễn giải thực tế phụ thuộc semantics của dữ liệu và mục tiêu. Với dữ liệu có thứ tự thời gian rõ, có thể so sánh thời điểm của điểm phục hồi cuối cùng với thời điểm sự cố:

\[
RPO_{\mathrm{actual}} =
T_{\mathrm{incident}} - T_{\mathrm{latest\ recoverable\ point}}
\]

Với dữ liệu giao dịch, cần bổ sung kiểm tra theo ID:
- Những transaction nào đã được caller xác nhận?
- Những transaction nào tồn tại sau recovery?
- Transaction nào mất, trùng hoặc có kết quả chưa rõ?
- Có transaction nào được commit sau điểm phục hồi nhưng vẫn được xem là durable theo contract?
- Có transaction nào tồn tại ở một dependency nhưng thiếu ở dependency khác?

Nếu timestamp không đủ chính xác hoặc các hệ thống có clock skew, dùng sequence, commit log position, transaction ID hoặc watermark có thẩm quyền thay cho phép trừ timestamp đơn giản.

### Không đánh đồng RPO với replication lag

Replication lag cho biết chênh lệch cập nhật giữa các bản sao tại một thời điểm. RPO là lượng dữ liệu có thể mất theo kịch bản phục hồi. Một hệ thống có replication lag thấp trước sự cố nhưng vẫn có thể mất dữ liệu do:
- Replica không được promote đúng.
- Backup hoặc snapshot không nhất quán.
- Transaction chưa được flush bền vững.
- Control plane chọn nhầm restore point.
- Dữ liệu phụ thuộc nằm ở một hệ thống khác chưa được khôi phục.
- Caller nhận success trước khi mức durability đã cam kết đạt được.

Replication lag là tín hiệu hữu ích, nhưng RPO cần được kiểm chứng bằng dữ liệu phục hồi.

## 5. Xác định RTO/RPO theo từng dữ liệu và journey

Một tổ chức thường có nhiều mục tiêu khác nhau. Không nên gán một RTO/RPO chung cho toàn bộ hệ thống nếu các loại dữ liệu và nghiệp vụ có mức quan trọng khác nhau.

| Journey/dữ liệu | RTO mục tiêu | RPO mục tiêu | Lý do cần phân biệt |
|---|---|---|---|
| Đăng nhập | Ngắn | Có thể chấp nhận một số cache/session được tạo lại | Khôi phục khả năng truy cập |
| Catalog/read model | Theo nhu cầu nghiệp vụ | Có thể cho phép dữ liệu trễ | Có thể tái tạo từ nguồn |
| Đơn hàng | Theo SLA nghiệp vụ | Thấp, cần giữ giao dịch đã xác nhận | Tránh mất đơn |
| Ledger/payment | Rất nghiêm ngặt | Có thể yêu cầu không mất giao dịch đã xác nhận | Tác động tài chính |
| Analytics batch | Có thể dài hơn | Theo checkpoint hoặc batch window | Có thể chạy lại |
| Audit/event history | Theo quy định và nghiệp vụ | Cần bảo toàn lịch sử | Truy nguyên và đối soát |

Các giá trị cụ thể phải do chủ sở hữu nghiệp vụ và kiến trúc xác định. Ví dụ trong bảng chỉ thể hiện cách phân loại, không phải mặc định cho mọi hệ thống.

### Ma trận phụ thuộc

Với mỗi journey, liệt kê:
- Service bắt buộc.
- Datastore và replication mode.
- Message broker và consumer.
- External provider.
- Identity/secrets/config service.
- DNS, routing và control plane.
- Data recovery order.
- Mục tiêu RTO/RPO thành phần.
- Mục tiêu end-to-end.

RTO của journey thường bị chi phối bởi dependency chậm nhất hoặc bước đối soát cuối. Không cộng đơn giản RTO của mọi thành phần nếu các bước phục hồi chạy song song; hãy đo timeline thực tế và critical path.

## 6. Chuẩn bị dữ liệu và synthetic journey an toàn

Synthetic transaction giúp kiểm tra hành trình end-to-end mà không phụ thuộc vào người dùng thật. Dữ liệu thử cần được đánh dấu rõ, có thể truy nguyên và có thể dọn theo quy trình.

### Quy tắc cho synthetic data

- Dùng tenant, account hoặc namespace dành cho thử nghiệm.
- Dùng ID duy nhất cho mỗi transaction.
- Không dùng thông tin cá nhân thật nếu không cần.
- Tạo expected result và invariant trước khi chạy.
- Ghi nhận side effect ở các hệ thống ngoài.
- Có cách truy vấn trạng thái cuối.
- Có cleanup hoặc compensation được kiểm soát.
- Không để test data bị tính nhầm vào báo cáo nghiệp vụ thật.

### Journey probe

Một probe end-to-end có thể:
1. Tạo một yêu cầu thử.
2. Theo dõi các bước xử lý bắt buộc.
3. Tra cứu kết quả từ nguồn có thẩm quyền.
4. Xác minh các side effect.
5. Đo thời gian hoàn tất.
6. Ghi RTO marker và evidence reference.

Probe phải tránh tạo giao dịch tài chính hoặc side effect thật ngoài phạm vi được phép. Với external provider, dùng sandbox hoặc test mode khi có thể. Nếu một bước chỉ có thể kiểm tra bằng synthetic read-only, ghi rõ giới hạn bằng chứng.

## 7. Thiết kế các giai đoạn của bài thử DR

Một bài thử có thể chia thành các giai đoạn:

~~~text
Chuẩn bị và xác minh điều kiện an toàn
               |
               v
Ghi baseline và transaction watermark
               |
               v
Chạy journey liên tục
               |
               v
Kích hoạt disaster/fault scenario
               |
               v
Phát hiện và tuyên bố recovery
               |
               v
Failover hoặc restore dữ liệu
               |
               v
Chạy lại synthetic journey
               |
               v
Reconcile giao dịch và dữ liệu
               |
               v
Xác nhận RTO/RPO thực tế
               |
               v
Failback (nếu trong phạm vi) và cleanup
~~~

Mỗi giai đoạn cần Run ID, timestamp, owner và trạng thái. Không thay đổi workload, cấu hình hoặc topology mà không ghi lại vì điều đó có thể làm kết quả không so sánh được.

### Chọn scenario

Có thể thử:
- Mất một zone hoặc region.
- Database primary không khả dụng.
- Mất kết nối giữa application và datastore.
- Hỏng hoặc mất volume.
- Xóa nhầm dữ liệu thử trong môi trường cô lập.
- Backup restore từ snapshot đã chọn.
- Broker hoặc consumer mất khả năng phục vụ.
- Control plane hoặc DNS/routing gặp sự cố.
- Mất một external dependency.
- Kết hợp nhiều fault theo kịch bản đã phê duyệt.

Bắt đầu bằng fault có phạm vi hẹp và có thể rollback. Kịch bản càng rộng càng cần stop condition và xác minh kill switch.

## 8. Đo RTO trong failover

Failover chuyển traffic hoặc quyền xử lý sang thành phần thay thế. RTO thực tế bao gồm nhiều bước:
- Phát hiện lỗi.
- Ra quyết định failover.
- Fence hoặc vô hiệu hóa primary cũ.
- Promote replica hoặc khởi tạo capacity thay thế.
- Cập nhật routing/service discovery.
- Kết nối lại client.
- Khôi phục queue consumer và background worker.
- Chạy synthetic journey và xác minh dữ liệu.

### Timeline mẫu

| Mốc | Sự kiện | Bằng chứng |
|---|---|---|
| T0 | Journey bắt đầu bị lỗi | Synthetic transaction và SLI |
| T1 | Fault được phát hiện | Alert/event |
| T2 | DR/failover được kích hoạt | Operator/controller log |
| T3 | Primary cũ được fence | Epoch/token hoặc control event |
| T4 | Replica mới được promote | Database/cluster state |
| T5 | Routing cập nhật | DNS/proxy/endpoint state |
| T6 | Service nhận request | Request metrics |
| T7 | Journey hoàn tất và dữ liệu được xác minh | Transaction ledger và synthetic result |

Nếu chỉ đo T4 hoặc T6, đó là thời gian phục hồi thành phần hoặc traffic, không nhất thiết là RTO nghiệp vụ. RTO end-to-end nên dừng ở T7 nếu tiêu chí journey yêu cầu toàn bộ bước hoàn tất.

### Nhiều journey có thể phục hồi ở thời điểm khác nhau

Báo cáo nên thể hiện RTO theo từng journey. Một dịch vụ đọc có thể phục hồi trước chức năng ghi; một hành trình tạo đơn có thể phục hồi trước báo cáo analytics. Dùng một mốc “system recovered” duy nhất sẽ che khác biệt.

## 9. Đo RPO sau failover hoặc restore

Sau khi hệ thống hoạt động ở nơi mới, cần xác minh dữ liệu nào đã được phục hồi.

### Quy trình đối soát

1. Lấy manifest các transaction đã gửi.
2. Tách transaction được caller xác nhận, chưa xác nhận và bị từ chối.
3. Truy vấn dữ liệu phục hồi từ nguồn có thẩm quyền.
4. So sánh ID, sequence, commit time và trạng thái cuối.
5. Kiểm tra transaction thiếu, trùng và unresolved.
6. Kiểm tra consistency giữa các dependency.
7. Tính điểm phục hồi thực tế theo định nghĩa RPO.
8. Ghi rõ transaction nào nằm ngoài điểm phục hồi và vì sao.
9. Kiểm tra compensation hoặc replay có tạo side effect trùng không.

### Giao dịch chưa rõ kết quả

Một timeout ở caller không chứng minh transaction thất bại. Có thể database đã commit nhưng response bị mất. Khi phục hồi:
- Tra cứu theo idempotency key/transaction ID.
- Kiểm tra ledger hoặc nguồn có thẩm quyền.
- Không retry mù operation có side effect.
- Phân loại committed, rejected, pending, compensated hoặc unresolved.
- Reconcile trước khi cho phép replay.

Nếu không thể xác định kết quả của một giao dịch, báo cáo phải ghi unresolved thay vì tự coi là mất hoặc thành công.

## 10. RPO cho hệ thống có nhiều datastore

Một journey có thể ghi dữ liệu ở nhiều nơi:
- Order database.
- Payment provider.
- Inventory service.
- Message broker.
- Search index.
- Audit log.
- Data warehouse.

Các datastore có thể có replication và backup policy khác nhau. Sau DR, một order có thể tồn tại nhưng payment record thiếu; hoặc payment đã được thực hiện nhưng order state chưa được khôi phục.

### Xác minh consistency xuyên hệ thống

Với mỗi logical transaction, đối chiếu:
- Order ID và trạng thái.
- Payment transaction ID và trạng thái.
- Inventory reservation ID.
- Event ID và broker offset/sequence.
- Audit record.
- Downstream projection hoặc read model.

Kiểm tra invariant nghiệp vụ như:
- Đơn đã thanh toán phải có payment reference.
- Không có hai payment effect cho cùng logical order.
- Reservation không vượt số lượng hợp lệ.
- Event đã xác nhận xử lý phải có business effect.
- Các bước compensation phải có trạng thái cuối.

### Không lấy RPO của database làm RPO của journey

Database có thể đạt RPO 0 nhưng event broker hoặc external provider có thể chưa đồng bộ. RPO end-to-end phụ thuộc semantics của tất cả bước quan trọng. Nếu một dependency không thể phục hồi theo cùng cách, cần có quy trình replay/reconciliation hoặc nêu giới hạn rõ.

## 11. Khôi phục từ backup và snapshot

Backup restore khác với failover. Failover thường chuyển sang replica đang được duy trì; restore phải tạo lại dữ liệu từ backup/snapshot và có thể cần replay log.

### Các bước cần kiểm thử

- Xác định backup phù hợp với scenario và retention.
- Xác minh backup có thể đọc và checksum hợp lệ.
- Khôi phục vào môi trường mục tiêu.
- Replay transaction log hoặc event sau snapshot nếu kiến trúc hỗ trợ.
- Kiểm tra schema, key, index và encryption key.
- Khôi phục quyền truy cập, secret reference và cấu hình.
- Chạy data integrity checks.
- Chạy synthetic journey.
- Đo thời gian restore và thời gian business recovery.
- Đối soát RPO thực tế.

Một backup job báo success không chứng minh restore thành công. Bằng chứng quan trọng là dữ liệu có thể được khôi phục và dùng để hoàn tất journey.

### Consistent backup

Nếu một journey cập nhật nhiều datastore, snapshot từng datastore tại các thời điểm khác nhau có thể tạo trạng thái không tương thích. Cần xác định:
- Snapshot consistency point.
- Transaction/log sequence.
- Quiesce hoặc checkpoint.
- Thứ tự restore.
- Replay/compensation.
- Cách xử lý external side effect.

Không tuyên bố application-consistent backup nếu chỉ có các snapshot độc lập mà không có cơ chế đồng bộ.

## 12. Queue, event và backlog trong phục hồi DR

Sau failover, service có thể sẵn sàng nhận request nhưng consumer vẫn chưa xử lý hết backlog. Cần phân biệt:
- Queue được khôi phục.
- Consumer đã chạy.
- Message đã được nhận.
- Business effect đã commit.
- Journey đã hoàn tất.

### Các chỉ số cần theo dõi

- Queue depth và oldest message age.
- Consumer lag và partition assignment.
- Enqueue rate và verified completion rate.
- Retry và dead-letter count.
- In-flight message.
- Event sequence/watermark.
- Backlog drain time.
- Goodput của logical transaction.

Backlog có thể được xử lý sau khi RTO cho journey đồng bộ đã đạt, nếu hợp đồng nghiệp vụ cho phép phần bất đồng bộ hoàn tất sau. Khi đó cần định nghĩa riêng mục tiêu phục hồi cho asynchronous workflow. Không được che giấu một bước bắt buộc bằng cách gọi journey là complete quá sớm.

### Tính thời gian drain

Nếu backlog ban đầu là \(Q_0\), tốc độ công việc mới đến là \(\lambda\) và verified completion rate là \(\mu\), khi \(\mu>\lambda\):

\[
T_{\mathrm{drain}} \approx \frac{Q_0}{\mu-\lambda}
\]

Đây là ước lượng dưới giả định tốc độ tương đối ổn định. Đo thực tế bằng queue age, backlog và goodput; attempt throughput không đủ vì retry có thể làm số lần xử lý tăng mà số logical operation hoàn tất không tăng.

## 13. Kiểm tra tính đúng đắn và durability sau recovery

Sau khi service hoạt động trở lại, kiểm tra không chỉ số lượng bản ghi mà cả quan hệ và trạng thái.

### Kiểm tra dữ liệu

- Transaction ID duy nhất.
- Không có acknowledged write bị mất ngoài RPO.
- Không có duplicate side effect.
- Foreign key/reference hợp lệ.
- Version không lùi.
- Ledger cân bằng.
- State transition hợp lệ.
- Không có record orphan hoặc tombstone bị bỏ qua.
- Event đã ACK có kết quả bền vững theo contract.
- Unresolved transaction có owner và kế hoạch xử lý.

### Kiểm tra durability

Chọn một tập transaction được xác nhận trước sự cố và xác minh chúng vẫn tồn tại sau:
- Database restart.
- Replica promotion.
- Region failover.
- Backup restore.
- Log replay.
- Failback về topology ban đầu.

Nếu durability contract chỉ bảo đảm sau quorum commit hoặc sau một mức replication cụ thể, phải kiểm tra đúng mức đó. Không coi response success là durable nếu semantics API không cam kết như vậy.

## 14. Thiết kế test case end-to-end

Mỗi test case cần có business journey, RTO/RPO target, transaction manifest, fault, mốc đo và expected result.

### Test case mẫu

**ID:** DR-JOURNEY-RTO-RPO-01

**Mục tiêu:** đo RTO và RPO của hành trình đặt hàng và thanh toán sau khi mất region chính.

**Tiền điều kiện:**
- Journey đặt hàng đã được mô tả từ đầu tới trạng thái cuối.
- Có môi trường DR và quy trình failover được chuẩn bị.
- Có synthetic account và payment sandbox.
- Mỗi logical transaction có ID duy nhất.
- Manifest độc lập lưu transaction được gửi và response đã xác nhận.
- Có thể truy vấn order, payment, inventory và event state.
- RTO/RPO target và stop condition được phê duyệt.

**Thực hiện:**
1. Chạy synthetic journey ổn định và ghi baseline.
2. Tạo các transaction có ID và sequence tăng dần.
3. Ghi timestamp khi gửi, nhận response và xác nhận commit nếu có.
4. Kích hoạt fault làm region chính không thể phục vụ theo scenario.
5. Ghi thời điểm impact, detection và failover.
6. Xác minh fencing của primary cũ.
7. Chờ region DR nhận traffic.
8. Chạy synthetic journey mới từ đầu tới cuối.
9. Đọc lại kết quả từ nguồn có thẩm quyền và ghi thời điểm business recovery.
10. Đối soát transaction manifest với dữ liệu phục hồi.
11. Phân loại missing, duplicate, unresolved và compensated transaction.
12. Tính RTO/RPO thực tế và so với mục tiêu.
13. Thực hiện failback nếu thuộc scope và lặp lại kiểm tra consistency.

**Tiêu chí đạt:**
- Business journey hoàn tất đúng trong RTO mục tiêu.
- Dữ liệu được phục hồi trong giới hạn RPO.
- Không có acknowledged transaction bị mất ngoài policy.
- Không có duplicate payment/order effect.
- Invariant xuyên order, payment, inventory và event được giữ.
- Primary cũ bị fence trước khi nhận ghi trở lại.
- Backlog và unresolved operation có trạng thái rõ.
- Evidence đủ để tái dựng timeline và kết quả.

## 15. Đo các loại thời gian phục hồi riêng biệt

Để tránh một con số RTO che giấu bottleneck, nên báo các mốc:

| Đại lượng | Định nghĩa |
|---|---|
| Detection time | T_detect - T_impact |
| Decision time | T_DR_decision - T_detect |
| Failover time | T_new_endpoint_ready - T_failover_start |
| Traffic restoration time | T_first_valid_request - T_impact |
| Business recovery time | T_journey_verified - T_impact |
| Data catch-up time | T_replication_caught_up - T_recovery_start |
| Reconciliation time | T_reconciliation_complete - T_recovery_start |
| Backlog drain time | T_backlog_target - T_drain_start |
| Failback time | T_original_topology_verified - T_failback_start |

Các mốc có thể chồng lấn nếu nhiều công việc chạy song song. Ghi timeline thay vì cộng thời gian thành phần một cách máy móc.

RTO thực tế cần so với mục tiêu được định nghĩa cho đúng journey. Nếu một journey có các bước bất đồng bộ được phép hoàn tất sau, báo riêng thời gian phục hồi phần synchronous và thời gian hoàn tất toàn bộ workflow.

## 16. Thiết kế ma trận DR và fault injection

| Scenario | Hành động | RTO/RPO cần xác minh |
|---|---|---|
| Mất một instance | Dừng instance | Routing và journey tiếp tục |
| Mất một zone | Cô lập zone | Failover capacity, replica state |
| Mất primary database | Ngăn primary phục vụ | Promote replica, acknowledged writes |
| Region outage | Cô lập region | End-to-end journey và data loss |
| Broker outage | Ngừng broker hoặc consumer | Event durability và backlog |
| Corrupt dataset thử | Tạo corruption có kiểm soát | Restore point và integrity |
| Backup restore | Phục hồi snapshot | Restore duration và data point |
| External provider outage | Làm provider unavailable | Pending/unknown transaction, replay |
| Control plane outage | Hạn chế điều phối | Manual/automated recovery path |
| DNS/routing issue | Thay đổi route thử | Propagation và stale client |
| Failback | Chuyển về primary | Fencing, replication và consistency |
| Partial recovery | Chỉ một dependency phục hồi | Journey gating và degraded behavior |

Mỗi scenario phải có phạm vi, người chịu trách nhiệm, kill switch, giới hạn an toàn và cleanup. Chỉ thử trên môi trường được phép, với dữ liệu synthetic và dependency đã xác định.

## 17. Quan sát và bằng chứng cần lưu

### Timeline

- Experiment ID và Run ID.
- Scenario/Fault ID.
- T_fault, T_impact, T_detect, T_DR_start.
- Failover/promote/restore timestamps.
- T_first_valid_request.
- T_journey_verified.
- T_reconciliation_complete.
- T_failback_complete nếu có.

### Dữ liệu giao dịch

- Logical transaction ID.
- Journey ID.
- Request/response result.
- Commit/durable acknowledgement time.
- Database sequence/log position.
- Event ID và broker offset.
- Dependency transaction reference.
- Recovered state.
- Reconciliation classification.

### Telemetry

- SLI và error budget.
- Latency và throughput.
- Replica lag, quorum và leader state.
- Queue depth, oldest age và goodput.
- Error/retry/dead-letter.
- Resource saturation.
- Synthetic journey success.
- Data integrity checks.

Mỗi artifact cần liên kết với Experiment ID, Run ID, build, config, topology và scenario. Ghi rõ sampling, missing telemetry và clock offset. Nếu một nguồn không có dữ liệu trong thời gian sự cố, đánh dấu limitation thay vì giả định không có lỗi.

## 18. Tiêu chí đạt/rớt tổng hợp

| Nhóm | Đạt | Không đạt |
|---|---|---|
| RTO | Journey bắt buộc được xác minh trong thời hạn | Chỉ component healthy nhưng journey chưa hoàn tất |
| RPO | Điểm dữ liệu phục hồi nằm trong giới hạn | Acknowledged data mất vượt ngưỡng |
| Durability | Giao dịch đã xác nhận tồn tại sau recovery theo contract | Dữ liệu đã cam kết bị mất |
| Consistency | Invariant xuyên dependency đúng | Trạng thái order/payment/inventory không khớp |
| Idempotency | Retry/replay không tạo side effect trùng | Duplicate transaction |
| Backlog | Task bắt buộc được drain trong deadline | Queue tồn đọng hoặc task quá hạn không có owner |
| Security/access | Quyền và secret reference được phục hồi đúng | Khôi phục mở quyền ngoài ý muốn |
| Observability | Timeline và transaction có thể truy nguyên | Thiếu bằng chứng để xác nhận |
| Failback | Chuyển quyền và dữ liệu an toàn | Split brain hoặc stale write |
| Repeatability | Runbook và dữ liệu đủ để lặp lại | Phục hồi phụ thuộc thao tác không được ghi nhận |

Acceptance criteria phải được thống nhất với owner nghiệp vụ, vận hành và dữ liệu trước khi thử. Một bài thử chỉ đạt khi cả RTO, RPO và correctness đều đạt theo contract; không bù việc vượt RPO bằng RTO tốt hoặc ngược lại.

## 19. Những sai lầm thường gặp

**Dùng thời điểm container Running làm RTO.** Người dùng có thể vẫn không hoàn tất được journey. Đo business recovery.

**Dùng replication lag làm RPO.** Lag không cho biết transaction nào thực sự mất sau restore. Đối soát transaction ID và watermark.

**Chỉ kiểm tra một API health endpoint.** Các bước payment, inventory hoặc event có thể chưa phục hồi. Chạy synthetic journey end-to-end.

**Không ghi nhận giao dịch đã xác nhận trước sự cố.** Không thể chứng minh dữ liệu có bị mất hay không. Dùng transaction manifest độc lập.

**Coi timeout là thất bại chắc chắn.** Operation có thể đã commit. Tra cứu bằng idempotency key trước retry.

**Chỉ đối chiếu row count.** Record mất và record trùng có thể bù nhau. Đối chiếu ID, version, invariant và side effect.

**Gộp RTO của mọi thành phần.** Các bước có thể chạy song song và journey có critical path riêng. Đo timeline end-to-end.

**Bỏ qua queue và workflow bất đồng bộ.** API có thể hoạt động nhưng công việc nền chưa hoàn tất. Đặt mục tiêu riêng cho async completion.

**Không kiểm tra primary cũ.** Failover có thể tạo split brain nếu primary cũ vẫn ghi. Fencing trước promote/rejoin.

**Không thử restore thực tế.** Backup job thành công không chứng minh dữ liệu khôi phục được. Thực hiện restore và kiểm tra journey.

**Không phân biệt dữ liệu provisional và durable.** Caller có thể nhận response trước mức replication đã cam kết. Xác định semantics acknowledgement.

**Thay đổi mục tiêu sau khi chạy.** Làm mất khả năng đánh giá khách quan. Chốt RTO/RPO và stop condition trước run.

## 20. Checklist đo RTO/RPO trên hành trình nghiệp vụ

### Trước khi chạy

- [ ] Journey quan trọng và kết quả cuối được định nghĩa.
- [ ] Dependency bắt buộc và bước bất đồng bộ được phân loại.
- [ ] RTO/RPO mục tiêu được phê duyệt theo journey/dataset.
- [ ] Mốc bắt đầu và kết thúc RTO được chốt.
- [ ] RPO có semantics dữ liệu, watermark và transaction identity rõ.
- [ ] Synthetic data, transaction manifest và nguồn truth sẵn sàng.
- [ ] Build, config, topology và backup/replication mode được ghi.
- [ ] Fault scenario, stop condition, owner và kill switch được chuẩn bị.

### Trong khi thử

- [ ] Journey probe chạy trước, trong và sau sự cố.
- [ ] Fault, impact, detection và recovery timestamps được ghi.
- [ ] Failover/fencing và routing được xác minh.
- [ ] Technical recovery và business recovery được đo riêng.
- [ ] Transaction đã xác nhận được theo dõi xuyên datastore.
- [ ] Queue, consumer lag, retry và backlog được quan sát.
- [ ] Telemetry có correlation ID và clock quality được kiểm tra.

### Sau khi phục hồi

- [ ] Synthetic journey hoàn tất và kết quả được đọc lại từ nguồn có thẩm quyền.
- [ ] Transaction manifest được đối soát với dữ liệu phục hồi.
- [ ] Missing, duplicate, unresolved và compensated transaction được phân loại.
- [ ] Invariant xuyên order/payment/inventory/event được xác minh.
- [ ] RTO/RPO thực tế được tính theo định nghĩa trước run.
- [ ] Backup restore hoặc replica catch-up có bằng chứng.
- [ ] Backlog và workflow bất đồng bộ đạt deadline.
- [ ] Failback không tạo stale writer hoặc split brain.
- [ ] Evidence, limitation và runbook được lưu theo Experiment ID/Run ID.

Đo RTO, RPO trên hành trình nghiệp vụ hoàn chỉnh giúp nhóm xác nhận điều người dùng thực sự cần: có thể hoàn tất công việc trở lại trong thời hạn và dữ liệu đã xác nhận được bảo toàn trong giới hạn cho phép. Khi mốc đo được định nghĩa ở cấp journey, transaction có ID để đối soát, failover/restore được kiểm tra bằng synthetic workflow và invariant được xác minh xuyên dependency, báo cáo DR sẽ phản ánh khả năng phục hồi thực tế thay vì chỉ trạng thái xanh của hạ tầng.
