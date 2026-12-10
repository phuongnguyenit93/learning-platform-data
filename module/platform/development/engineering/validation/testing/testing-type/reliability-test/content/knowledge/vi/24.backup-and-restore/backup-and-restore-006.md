# Đối chiếu trạng thái phục hồi với dữ liệu đã xác nhận

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định tập giao dịch và sự kiện đã được hệ thống xác nhận trước sự cố để làm mốc đối chiếu sau restore.
- Phân biệt dữ liệu đã commit và được xác nhận với request mới gửi, request chưa rõ kết quả và dữ liệu chỉ tồn tại trên replica bất đồng bộ.
- Xây dựng watermark, transaction ledger và truy vấn đối soát để xác định dữ liệu thiếu, thừa, trùng hoặc sai thứ tự.
- Đo RPO thực tế bằng bằng chứng từ thời điểm ghi nhận và trạng thái phục hồi.
- Kiểm tra tính nhất quán giữa database, object storage, message broker và các dịch vụ liên quan.
- Xác minh dữ liệu sau restore trước khi mở traffic, replay event hoặc tiếp tục xử lý nghiệp vụ.

## 1. Vì sao phải đối chiếu với dữ liệu đã xác nhận

Một quy trình restore có thể hoàn tất mà dữ liệu được phục hồi vẫn thiếu các giao dịch đã được xác nhận trước sự cố. Database có thể khởi động bình thường, bảng và index đều tồn tại, nhưng một số bản ghi mới nhất chưa được ghi vào backup hoặc transaction log. Nếu chỉ kiểm tra trạng thái dịch vụ hoặc số lượng bảng, ta có thể bỏ qua mất mát dữ liệu có ảnh hưởng trực tiếp tới người dùng.

Để đánh giá khả năng khôi phục, cần một tập bằng chứng độc lập về những gì hệ thống đã xác nhận trước sự cố. Sau restore, so sánh tập dữ liệu đó với trạng thái phục hồi để trả lời:

- Giao dịch nào đã được xác nhận nhưng không còn trong hệ thống phục hồi?
- Giao dịch nào xuất hiện nhiều lần hoặc được áp dụng sai thứ tự?
- Giao dịch nào đã được gửi nhưng chưa có xác nhận cuối cùng tại thời điểm sự cố?
- Các bản ghi trong database có còn khớp với object, event và trạng thái ở dịch vụ phụ thuộc không?
- Điểm phục hồi thực tế có nằm trong RPO đã cam kết không?

Điểm quan trọng là phải định nghĩa chính xác “đã xác nhận”. Một request được gửi tới server chưa chắc đã được commit. Một server trả HTTP `200` cũng chưa chắc dữ liệu đã được ghi bền vững nếu hợp đồng API chỉ xác nhận đã nhận request hoặc đã đưa request vào hàng đợi. Ngược lại, một transaction có thể đã commit nhưng response bị mất trên mạng, khiến client không biết kết quả.

Do đó, phép đối chiếu cần dựa trên hợp đồng xác nhận của từng luồng nghiệp vụ, bằng chứng commit hoặc durable acknowledgment, và định danh giao dịch có thể truy vết.

## 2. Định nghĩa tập dữ liệu đã xác nhận

### 2.1 Phân biệt các trạng thái của một yêu cầu

Trước khi lập danh sách đối chiếu, hãy mô tả vòng đời request. Ví dụ với thao tác tạo đơn:

```text
CLIENT SENDS REQUEST
        |
        v
SERVER RECEIVES REQUEST
        |
        v
VALIDATION / BUSINESS PROCESSING
        |
        v
DATABASE COMMIT OR DURABLE ACCEPTANCE
        |
        v
SERVER RETURNS ACKNOWLEDGMENT
        |
        v
CLIENT RECORDS SUCCESS
```

Các bước thực tế có thể khác nhau. Hợp đồng của dịch vụ phải chỉ rõ acknowledgment được gửi ở bước nào. Nếu API trả `202 Accepted` khi mới đưa message vào queue, đó là xác nhận tiếp nhận chứ chưa chắc là xác nhận hoàn tất nghiệp vụ. Nếu API trả thành công sau khi database commit bền vững, có thể dùng acknowledgment đó làm bằng chứng mạnh hơn cho giao dịch đã xác nhận.

Nên phân loại request thành các nhóm:

| Nhóm | Ý nghĩa tại thời điểm sự cố | Cách xử lý khi đối chiếu |
| --- | --- | --- |
| Confirmed / durable | Có bằng chứng hệ thống đã commit hoặc đã lưu bền vững theo hợp đồng và xác nhận thành công. | Phải xuất hiện trong trạng thái phục hồi, trừ phần mất mát được RPO cho phép và đã được báo cáo. |
| Accepted / pending | Hệ thống đã nhận request hoặc message nhưng công việc nghiệp vụ chưa hoàn tất. | Kiểm tra queue, outbox, checkpoint và quy tắc tiếp tục xử lý. |
| In-flight / unknown | Request đang xử lý hoặc kết quả commit không đến được client. | Đối soát bằng transaction ID/idempotency key trước khi retry hoặc kết luận thất bại. |
| Rejected / failed | Hệ thống đã từ chối hoặc xác nhận thất bại theo hợp đồng. | Không được xuất hiện như một giao dịch thành công; kiểm tra tác dụng phụ đã được bù trừ. |
| Unacknowledged write | Dữ liệu có thể đã ghi nhưng chưa có acknowledgment cho client. | Không tự động xóa hoặc tính là mất; xác minh trạng thái commit và quy tắc nghiệp vụ. |

### 2.2 Nguồn bằng chứng cho giao dịch đã xác nhận

Không nên dựa vào một nguồn duy nhất nếu nguồn đó cũng có thể bị mất trong cùng sự cố. Có thể kết hợp:

- Client receipt hoặc response đã được lưu trong hệ thống kiểm thử.
- Transaction ledger hoặc audit log độc lập.
- Database commit record, transaction log position, WAL/binlog hoặc LSN tương ứng.
- Message broker acknowledgment, producer sequence, partition/offset và consumer checkpoint.
- Outbox record cùng trạng thái publish.
- Event log hoặc hệ thống đối soát của bên thứ ba.
- Correlation ID, transaction ID, idempotency key và timestamp có nguồn thời gian xác định.

Mỗi nguồn có mức tin cậy khác nhau. Ví dụ, log ứng dụng có thể ghi “success” trước commit nếu code đặt log sai vị trí. Một broker acknowledgment có thể chỉ xác nhận message được nhận theo durability setting cụ thể. Hãy xác định semantics của acknowledgment từ database, broker và API trước khi dùng làm bằng chứng.

### 2.3 Dùng transaction ID và idempotency key

Mỗi thao tác nghiệp vụ cần một định danh có thể truy vết xuyên suốt các thành phần. Transaction ID định danh một giao dịch; idempotency key giúp nhận diện các lần gửi lại cùng một yêu cầu logic. Correlation ID nối log/trace của nhiều service.

Không nên dùng timestamp làm định danh duy nhất vì nhiều giao dịch có thể xảy ra cùng thời điểm, đồng hồ giữa các node có thể lệch và timestamp có thể được tạo trước hoặc sau commit. Dùng khóa duy nhất hoặc sequence có semantics rõ ràng; timestamp là thuộc tính bổ trợ.

## 3. Tạo mốc đối chiếu trước khi thử nghiệm phục hồi

### 3.1 Transaction ledger hoặc danh sách receipt

Trong bài kiểm thử, nên tạo một ledger độc lập ghi lại mỗi giao dịch đã được xác nhận. Ledger có thể ở phía test harness hoặc một hệ thống quan sát riêng, miễn là nó không phụ thuộc hoàn toàn vào cùng database đang được thử nghiệm khôi phục.

Một record đối chiếu có thể gồm:

| Trường | Mục đích |
| --- | --- |
| `transaction_id` | Định danh duy nhất của giao dịch. |
| `idempotency_key` | Nhận diện lần gửi lại cùng một thao tác logic. |
| `business_key` | Khóa nghiệp vụ như order ID hoặc payment reference. |
| `ack_status` | Phân biệt durable success, accepted, rejected và unknown. |
| `acknowledged_at` | Thời điểm nhận xác nhận, kèm timezone/nguồn thời gian. |
| `commit_position` | LSN, WAL position, sequence hoặc offset nếu hệ thống cung cấp. |
| `payload_hash` | Hash dữ liệu nghiệp vụ chuẩn hóa để so sánh nội dung. |
| `expected_side_effects` | Các bản ghi, event hoặc object cần xuất hiện sau giao dịch. |
| `source` | Nguồn tạo receipt và phiên bản công cụ kiểm thử. |

Không lưu dữ liệu nhạy cảm không cần thiết trong ledger. Có thể lưu hash của payload đã chuẩn hóa thay vì toàn bộ nội dung; phải cố định quy tắc canonicalization để hash trước và sau restore có thể so sánh được.

### 3.2 Watermark và điểm nhất quán

Watermark là một mốc cho biết dữ liệu đã được xử lý hoặc xác nhận tới đâu. Tùy hệ thống, watermark có thể là:

- Database LSN hoặc vị trí transaction log.
- Sequence number tăng đơn điệu trong một partition.
- Broker offset đã được xác nhận.
- Timestamp commit kèm transaction ID.
- Checkpoint của batch hoặc stream processor.

Không phải watermark nào cũng có thể so sánh trực tiếp. Offset của hai partition khác nhau không tạo thành một thứ tự toàn cục. Timestamp của hai database không đảm bảo cùng clock. Nếu hệ thống phân tán, hãy giữ watermark theo từng nguồn/partition và dùng correlation ID hoặc transaction boundary để liên kết.

Trước khi tạo backup hoặc mô phỏng sự cố, ghi lại:

1. Thời điểm bắt đầu và kết thúc backup.
2. Snapshot consistency point hoặc transaction log position tương ứng.
3. Danh sách giao dịch đã được xác nhận trước mốc sự cố.
4. Giao dịch in-flight hoặc chưa rõ kết quả.
5. Event offset, outbox sequence và checkpoint của các consumer liên quan.

Mốc snapshot và danh sách receipt phải dùng cùng semantics. Một receipt được tạo trước commit hoặc một snapshot không nhất quán với transaction log có thể tạo ra kết quả đối chiếu sai.

## 4. Đối chiếu dữ liệu sau restore

### 4.1 So sánh theo định danh

Với mỗi giao dịch đã xác nhận, tìm bản ghi tương ứng trong trạng thái phục hồi theo transaction ID hoặc business key. Phân loại:

- **Present once:** xuất hiện đúng một lần và có trạng thái phù hợp.
- **Missing:** không tìm thấy bản ghi đã xác nhận.
- **Duplicate:** xuất hiện nhiều hơn một lần hoặc có nhiều tác dụng phụ cho cùng một idempotency key.
- **State mismatch:** có bản ghi nhưng trạng thái, số tiền, số lượng hoặc quan hệ không khớp.
- **Out of order:** event hoặc trạng thái được áp dụng sai thứ tự nghiệp vụ.
- **Uncertain:** không đủ bằng chứng để quyết định; cần truy vấn nguồn có thẩm quyền hoặc đối soát bên ngoài.

Một báo cáo đối chiếu cần có số lượng từng nhóm và danh sách ID để truy vết. Không chỉ đưa ra tỷ lệ tổng hợp; một giao dịch thanh toán bị mất có thể nghiêm trọng dù tỷ lệ sai lệch tổng thể rất nhỏ.

### 4.2 Hash, count và tổng kiểm tra nghiệp vụ

Có thể kết hợp nhiều phép kiểm tra:

- Đếm số giao dịch theo khoảng sequence hoặc thời gian.
- Tính hash của payload đã canonicalize.
- So sánh tổng số tiền, tổng số lượng hoặc số dư theo nhóm.
- Kiểm tra foreign key và quan hệ giữa bản ghi.
- So sánh event count, offset, outbox sequence và trạng thái consumer.
- Kiểm tra object tồn tại, version và checksum.

Count bằng nhau không chứng minh nội dung giống nhau. Tổng giá trị bằng nhau cũng có thể che giấu hai sai lệch bù trừ. Hash toàn bộ dataset có thể hữu ích nhưng cần chia partition hoặc nhóm để tìm vị trí khác biệt. Chọn nhiều phép kiểm tra bổ trợ và giữ danh sách transaction ID để xác minh chi tiết.

### 4.3 Truy vấn đối chiếu minh họa

Ví dụ SQL khái niệm để tìm giao dịch đã xác nhận nhưng không có trong database phục hồi:

```sql
SELECT l.transaction_id
FROM recovery_ledger AS l
LEFT JOIN restored_orders AS r
  ON r.transaction_id = l.transaction_id
WHERE l.ack_status = 'DURABLE_SUCCESS'
  AND r.transaction_id IS NULL;
```

Tìm giao dịch trùng theo idempotency key:

```sql
SELECT idempotency_key, COUNT(*) AS row_count
FROM restored_orders
GROUP BY idempotency_key
HAVING COUNT(*) > 1;
```

Các truy vấn chỉ minh họa ý tưởng. Tên bảng, trạng thái, schema và cách xử lý soft delete phải theo hệ thống thực tế. Nếu ledger nằm trong database đang phục hồi, phép đối chiếu không độc lập; nên lấy ledger từ nguồn kiểm thử hoặc audit store tách biệt.

## 5. Đo RPO thực tế từ dữ liệu đã xác nhận

RPO là mức mất dữ liệu tối đa có thể chấp nhận, thường được biểu diễn bằng thời gian. Để xác minh, không nên chỉ so sánh timestamp backup với timestamp sự cố. Cần xác định giao dịch đã xác nhận gần nhất còn tồn tại sau restore và giao dịch đã xác nhận gần nhất trước sự cố.

Một cách đo thực tế:

1. Ghi thời điểm sự cố hoặc mốc dừng ghi theo đồng hồ đã đồng bộ.
2. Xác định tập giao dịch đã được xác nhận trước sự cố từ ledger/audit evidence.
3. Sau restore, tìm giao dịch đã xác nhận mới nhất còn tồn tại và hợp lệ.
4. Xác định khoảng cách thời gian giữa mốc dữ liệu đã xác nhận bị mất cuối cùng và mốc phục hồi được hỗ trợ.
5. Đối chiếu số lượng/sequence giao dịch mất với transaction log position và RPO đã cam kết.

Ví dụ, sự cố được mô phỏng lúc 10:00. Giao dịch đã xác nhận gần nhất trước sự cố có commit lúc 09:59:58, nhưng trạng thái phục hồi chỉ chứa dữ liệu nhất quán đến 09:57:30. Khoảng dữ liệu đã xác nhận bị mất xấp xỉ 2 phút 28 giây. Nếu RPO là 5 phút, kết quả này nằm trong giới hạn thời gian, nhưng vẫn cần báo số giao dịch cụ thể bị mất và xác minh tác động nghiệp vụ.

Không nên tính RPO bằng cách lấy timestamp của bản ghi mới nhất nếu timestamp đó có thể được ghi trước commit hoặc đồng hồ không đồng bộ. Ưu tiên commit position hoặc sequence có semantics rõ, rồi liên kết với timestamp để báo cáo.

RPO theo thời gian cũng không phải lúc nào phản ánh đầy đủ mức mất dữ liệu. Với workload burst, 30 giây có thể chứa hàng nghìn giao dịch; với workload thấp, 5 phút có thể chỉ có một giao dịch. Báo cáo nên có cả khoảng thời gian và số lượng/định danh giao dịch đã xác nhận bị thiếu.

## 6. Xử lý giao dịch in-flight và kết quả chưa rõ

Một sự cố có thể xảy ra giữa commit và response. Khi đó, client timeout nhưng database có thể đã commit. Nếu restore sau đó không chứa transaction, không thể kết luận chỉ từ timeout rằng giao dịch chưa thành công.

Hãy dùng một quy trình phân loại:

1. Tìm transaction ID hoặc idempotency key trong database phục hồi.
2. Kiểm tra transaction log/audit record và trạng thái tại dependency có thẩm quyền.
3. Kiểm tra outbox/event hoặc payment reference liên quan.
4. Nếu đã commit, phục hồi hoặc replay tác dụng phụ theo quy tắc idempotent.
5. Nếu chắc chắn chưa commit, cho phép retry theo hợp đồng.
6. Nếu chưa đủ bằng chứng, giữ trạng thái unknown/pending và tiếp tục reconciliation; không tự chuyển thành success hoặc failure.

Không retry mù các thao tác tạo tác dụng phụ như thu tiền, cấp quyền, gửi hàng hoặc phát hành hóa đơn. Retry cần cùng idempotency key hoặc có cơ chế deduplication. Nếu không, có thể biến một giao dịch chưa rõ kết quả thành giao dịch trùng.

## 7. Đối chiếu nhiều hệ thống và tính nhất quán nghiệp vụ

Một nghiệp vụ thường đi qua nhiều thành phần. Ví dụ tạo đơn có thể ghi order vào database, giữ tồn kho, gọi payment provider, phát event và tạo object hóa đơn. Restore từng thành phần ở các thời điểm khác nhau có thể tạo trạng thái không nhất quán.

Hãy xác định bất biến và quan hệ cho từng luồng:

| Luồng | Điều cần đối chiếu | Sai lệch cần phát hiện |
| --- | --- | --- |
| Đơn hàng và thanh toán | Order ID, payment reference, amount và trạng thái cuối | Đơn `PAID` nhưng không có giao dịch thanh toán; hoặc charge thành công nhưng order bị mất. |
| Đơn hàng và tồn kho | Số lượng giữ/bán, reservation ID và order state | Đơn bị mất nhưng tồn kho vẫn bị giữ; hoặc đơn trùng làm giảm tồn kho hai lần. |
| Database và object storage | Object key, version, checksum và record tham chiếu | Record tồn tại nhưng file thiếu; file tồn tại nhưng record không còn tham chiếu. |
| Database và event broker | Outbox ID, event ID, partition/offset và consumer checkpoint | Event mất, phát trùng hoặc consumer đã checkpoint trước khi ghi kết quả nghiệp vụ. |
| User và authorization | User ID, role, policy và trạng thái account | Người dùng mất quyền hợp lệ hoặc được cấp quyền không đúng sau restore. |
| Workflow và scheduler | Job ID, checkpoint, trạng thái bước và thời điểm chạy | Job bị bỏ, chạy trùng hoặc chuyển trạng thái sai thứ tự. |

Nếu dùng transactional outbox, kiểm tra database record và outbox record có cùng transaction boundary. Nếu dùng saga, kiểm tra trạng thái từng bước và compensation đã hoàn tất hoặc còn pending. Không giả định một giao dịch phân tán là atomic nếu kiến trúc không cung cấp bảo đảm đó.

## 8. Replay và reconciliation sau restore

Sau khi xác định điểm phục hồi, có thể cần phát lại transaction log, event hoặc message để đưa hệ thống đến trạng thái mong muốn. Replay phải có giới hạn và có thể kiểm soát:

- Xác định rõ starting offset/sequence và ending watermark.
- Dùng consumer group hoặc môi trường cô lập phù hợp.
- Bảo đảm handler idempotent hoặc có deduplication key.
- Không phát side effect thật ra bên ngoài trong lúc kiểm tra nếu chưa được cho phép.
- Theo dõi số event đọc, xử lý, bỏ qua, retry và dead-letter.
- Sau replay, chạy reconciliation lần nữa để tìm missing/duplicate/state mismatch.

Không replay từ đầu chỉ vì không biết checkpoint. Trước tiên, xác định nguồn có thẩm quyền và khoảng event chưa được áp dụng. Replay quá rộng có thể gửi lại email, thu tiền, tạo shipment hoặc kích hoạt webhook trùng.

## 9. Quy trình đối chiếu trong một bài diễn tập restore

Một quy trình có thể thực hiện theo các bước sau:

1. **Chuẩn bị ledger:** tạo dữ liệu kiểm thử có ID duy nhất, lưu receipt và trạng thái xác nhận độc lập.
2. **Tạo tải đại diện:** thực hiện các giao dịch đọc/ghi và ghi lại commit position hoặc offset nếu có.
3. **Chụp mốc trước sự cố:** lưu watermark theo từng nguồn dữ liệu, transaction ID gần nhất và tập giao dịch in-flight.
4. **Mô phỏng sự cố:** dừng ghi hoặc gây lỗi theo kế hoạch; ghi timestamp và phạm vi tác động.
5. **Khôi phục:** restore backup/log tới điểm đã chọn và giữ hệ thống trong môi trường cô lập.
6. **Đối chiếu:** chạy truy vấn missing/duplicate/state mismatch, kiểm tra hash, count, tổng nghiệp vụ và quan hệ cross-system.
7. **Xử lý unknown:** tra transaction log, audit và dependency có thẩm quyền; quyết định replay, retry hoặc giữ pending.
8. **Đo RPO:** tính khoảng dữ liệu đã xác nhận bị thiếu theo sequence/commit position và thời gian.
9. **Đo RTO:** ghi thời điểm luồng nghiệp vụ quan trọng hoàn tất đúng sau restore và reconciliation.
10. **Mở traffic có kiểm soát:** chỉ chuyển sang phục vụ khi bất biến, dữ liệu và dependency đạt tiêu chí; theo dõi SLI sau cutover.
11. **Lưu bằng chứng:** giữ ledger, manifest, query result, checksum, log, trace, thời gian và kết luận.

## 10. Ví dụ: đối chiếu đơn hàng sau PITR

Giả sử một bài diễn tập tạo 1.000 đơn hàng trong khoảng 09:00 đến 10:00. Mỗi đơn có `order_id`, `idempotency_key`, trạng thái và receipt được test harness lưu độc lập khi API trả xác nhận durable success. Sự cố được mô phỏng lúc 10:00 và database được khôi phục tới một điểm PITR trước đó.

Sau restore, chạy đối chiếu theo từng `order_id`:

- Đếm đơn đã xác nhận trong ledger.
- Đếm đơn tương ứng trong database phục hồi.
- Tìm ID bị thiếu, ID xuất hiện nhiều lần và trạng thái không khớp.
- Đối chiếu payment reference và inventory reservation.
- Kiểm tra event ID trong outbox/broker và checkpoint consumer.
- Đối chiếu giao dịch mới nhất còn tồn tại với commit position của database.

Ví dụ báo cáo minh họa:

| Kết quả | Số lượng | Cách xử lý |
| --- | ---: | --- |
| Confirmed và present once | 970 | Đạt đối chiếu cơ bản; vẫn kiểm tra side effect. |
| Confirmed nhưng missing | 20 | Xác định RPO, kiểm tra WAL/backup point và phục hồi hoặc ghi nhận mất mát. |
| Duplicate | 3 | Kiểm tra retry/replay và idempotency. |
| State mismatch | 4 | Đối chiếu payment/inventory và sửa theo quy trình nghiệp vụ. |
| Unknown/in-flight | 3 | Tra audit và nguồn có thẩm quyền trước khi retry. |

Các con số chỉ minh họa. Không cộng nhóm theo cách gây đếm trùng: một giao dịch có thể vừa thiếu trong order DB vừa có payment record bên ngoài. Báo cáo nên phân loại theo transaction ID chính và ghi riêng các sai lệch ở từng hệ thống.

Nếu 20 giao dịch missing đều nằm trong khoảng dữ liệu gần nhất trước điểm PITR, có thể dùng sequence/commit timestamp để tính RPO thực tế. Nhưng nếu có giao dịch cũ hơn bị thiếu do corruption hoặc backup chain lỗi, đó không đơn thuần là mất dữ liệu trong cửa sổ RPO; cần báo riêng vì nó cho thấy lỗi toàn vẹn dữ liệu.

## 11. Điều kiện mở lại traffic

Không nên mở traffic chỉ vì database đã online. Trước cutover, xác nhận:

- Các giao dịch đã xác nhận được tìm thấy hoặc được phân loại rõ theo RPO và quyết định nghiệp vụ.
- Không còn duplicate hoặc state mismatch chưa được xử lý trong luồng quan trọng.
- Giao dịch unknown đã được reconciliation hoặc vẫn bị chặn ở trạng thái an toàn.
- Database, object storage, broker, checkpoint và schema tương thích.
- Consumer không replay quá watermark và không phát side effect trùng.
- Khóa, credential, certificate và endpoint của môi trường phục hồi hoạt động.
- Synthetic transaction hoàn tất đúng và các SLI quan trọng nằm trong ngưỡng.
- Có kế hoạch cutover, fencing nguồn cũ và rollback nếu phát hiện sai lệch sau mở traffic.

Fencing rất quan trọng khi hệ thống cũ có thể vẫn ghi trong lúc môi trường phục hồi được dựng lên. Cần ngăn hai nguồn cùng nhận ghi cho một phạm vi dữ liệu nếu kiến trúc không hỗ trợ multi-writer có kiểm soát. Nếu không, dữ liệu mới có thể phân nhánh và việc reconciliation trở nên khó khăn hơn.

## 12. Bằng chứng và báo cáo kết quả

Một báo cáo phục hồi có thể kiểm chứng cần giữ:

- Recovery point, backup ID, transaction log range và thời điểm sự cố.
- Ledger hoặc receipt của giao dịch đã xác nhận, cùng nguồn tạo bằng chứng.
- Watermark/sequence trước sự cố và sau restore theo từng nguồn.
- Danh sách missing, duplicate, state mismatch, out-of-order và unknown.
- Kết quả checksum, count, tổng nghiệp vụ và reconciliation cross-system.
- Thời gian bắt đầu/kết thúc restore, thời điểm giao dịch đầu tiên thành công và RTO thực tế.
- RPO thực tế theo thời gian và số giao dịch đã xác nhận bị thiếu.
- Replay/retry đã thực hiện, số lượng event và kết quả idempotency.
- Người thực hiện, phiên bản ứng dụng/cấu hình và các giới hạn của phép đo.

Kết luận nên nêu rõ pass, fail hoặc inconclusive. Pass chỉ khi dữ liệu đã xác nhận được đối chiếu theo hợp đồng, sai lệch nằm trong giới hạn được chấp nhận, bất biến nghiệp vụ được giữ và luồng quan trọng phục hồi trong RTO. Nếu không có ledger độc lập hoặc semantics acknowledgment chưa rõ, kết quả phải ghi rõ giới hạn bằng chứng thay vì khẳng định không mất dữ liệu.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng request đã gửi làm bằng chứng giao dịch thành công | Tính nhầm request chưa commit là dữ liệu bị mất. | Dùng durable acknowledgment, commit evidence và trạng thái nghiệp vụ. |
| Chỉ so sánh row count | Bỏ sót nội dung sai, duplicate bù trừ hoặc quan hệ bị hỏng. | So sánh ID, hash, tổng nghiệp vụ và quan hệ cross-system. |
| Dựa vào timestamp không đồng bộ | Tính sai watermark và RPO. | Dùng sequence/commit position, ghi timezone và nguồn thời gian. |
| Đặt ledger trong cùng database đang restore | Bằng chứng đối chiếu có thể mất cùng dữ liệu. | Dùng test harness hoặc audit source độc lập. |
| Retry mọi giao dịch không tìm thấy | Có thể tạo giao dịch trùng khi commit đã xảy ra nhưng response bị mất. | Phân loại unknown, dùng idempotency và reconciliation. |
| Replay toàn bộ event từ đầu | Gửi lại side effect hoặc xử lý sai thứ tự. | Replay theo offset/watermark, handler idempotent và kiểm soát side effect. |
| Chỉ kiểm tra database online | Không phát hiện object thiếu, event sai hoặc credential không dùng được. | Chạy kiểm tra end-to-end và đối soát nhiều hệ thống. |
| Mở traffic trước khi fencing nguồn cũ | Hai môi trường cùng ghi và tạo phân nhánh dữ liệu. | Chặn writer cũ, xác nhận quyền ghi duy nhất trước cutover. |

## 14. Checklist trước khi chấp nhận trạng thái phục hồi

- [ ] Hợp đồng “đã xác nhận” được định nghĩa rõ cho từng luồng nghiệp vụ.
- [ ] Ledger/receipt độc lập có transaction ID, idempotency key và trạng thái acknowledgment.
- [ ] Watermark, commit position, offset và timestamp trước sự cố được ghi lại.
- [ ] Tập giao dịch in-flight/unknown được phân loại riêng.
- [ ] Dữ liệu sau restore được đối chiếu theo ID, hash, count và tổng nghiệp vụ.
- [ ] Missing, duplicate, state mismatch và out-of-order được liệt kê và xử lý.
- [ ] Database, object, event, payment, inventory và checkpoint được reconciliation theo quan hệ nghiệp vụ.
- [ ] RPO được đo bằng dữ liệu đã xác nhận bị thiếu, không chỉ bằng thời điểm backup.
- [ ] RTO kết thúc tại thời điểm luồng nghiệp vụ quan trọng hoạt động đúng.
- [ ] Replay/retry có giới hạn, idempotent và không phát side effect ngoài ý muốn.
- [ ] Nguồn ghi cũ đã được fencing trước cutover.
- [ ] Bằng chứng, giới hạn đo và quyết định mở traffic được lưu lại.

## Kết luận

Đối chiếu trạng thái phục hồi với dữ liệu đã xác nhận là bước chứng minh dữ liệu thực sự được bảo toàn sau backup/restore. Cần có ledger hoặc receipt độc lập, watermark có semantics rõ và định danh giao dịch xuyên suốt. Sau restore, hãy tìm dữ liệu thiếu, trùng, sai trạng thái và sai thứ tự; reconciliation cả database lẫn object, event và dịch vụ liên quan; sau đó đo RPO theo giao dịch đã xác nhận bị thiếu và RTO theo thời điểm luồng nghiệp vụ hoạt động đúng. Chỉ mở traffic khi dữ liệu, bất biến và quyền ghi đã được xác minh.
