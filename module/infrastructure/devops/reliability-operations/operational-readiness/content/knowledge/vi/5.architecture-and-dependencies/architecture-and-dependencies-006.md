# Xác định ranh giới đồng bộ, bất đồng bộ và giao dịch

Khi đánh giá một dịch vụ trước khi đưa vào production, nhóm cần biết chính xác phần nào của một hành vi nghiệp vụ diễn ra ngay trong request, phần nào được chuyển sang xử lý nền và dữ liệu được bảo vệ bởi giao dịch ở đâu. Ba khái niệm này có liên quan nhưng không đồng nhất: đồng bộ mô tả cách các thành phần phối hợp và thời điểm bên gọi nhận kết quả; bất đồng bộ mô tả việc tách thời điểm tiếp nhận khỏi thời điểm xử lý hoàn tất; giao dịch xác định phạm vi thay đổi dữ liệu phải được bảo đảm theo một tập quy tắc nhất quán.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, việc xác định các ranh giới này giúp đánh giá khả năng vận hành của dịch vụ trước production. Module tập trung vào quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy hồ sơ kiến trúc cần chỉ ra ai chịu trách nhiệm với từng bước, khi nào một thao tác được coi là hoàn tất, điều gì xảy ra khi một phụ thuộc lỗi và cách khôi phục dữ liệu hoặc tiếp tục công việc. Đây cũng là đầu vào quan trọng cho Operational Readiness Review (ORR) dựa trên bằng chứng.

Một thiết kế có thể trả lời request nhanh nhưng vẫn để công việc phía sau bị kẹt. Một message có thể được broker xác nhận nhưng chưa được xử lý. Một request có thể hết thời gian chờ ở client trong khi giao dịch ở server đã commit. Nếu không phân biệt các trạng thái này, nhóm dễ thiết lập SLI sai, retry gây tác dụng phụ lặp, hoặc đưa dịch vụ vào production mà chưa có phương án phục hồi phù hợp.

## 1. Phân biệt ba loại ranh giới

### 1.1. Ranh giới đồng bộ

Trong giao tiếp đồng bộ, bên gọi chờ phản hồi của thao tác đang yêu cầu. Ví dụ phổ biến là một HTTP request gọi API và nhận response, hoặc một service gọi gRPC method. Bên gọi thường cần kết quả để tiếp tục bước tiếp theo.

Đặc điểm vận hành:

- Thời gian chờ của bên gọi gắn trực tiếp với thời gian phản hồi của chuỗi phụ thuộc.
- Timeout, lỗi kết nối và giới hạn tài nguyên có thể lan truyền giữa các thành phần.
- Khi một dependency chậm, thread, connection hoặc request slot có thể bị giữ lâu hơn dự kiến.
- Response có thể xác nhận kết quả nghiệp vụ đã hoàn tất, hoặc chỉ xác nhận một bước trung gian; hợp đồng phải nói rõ.

### 1.2. Ranh giới bất đồng bộ

Trong giao tiếp bất đồng bộ, bên gọi gửi một công việc hoặc sự kiện và không cần chờ toàn bộ xử lý phía sau hoàn tất. Việc trao đổi thường đi qua queue, topic, event broker, scheduler hoặc một cơ chế lưu trữ công việc. Bên gọi nhận một xác nhận tiếp nhận, một mã công việc hoặc một kết quả trung gian.

Đặc điểm vận hành:

- Thời điểm tiếp nhận và thời điểm hoàn tất tách biệt nhau.
- Công việc có thể chờ trong queue, được thử lại hoặc xử lý sau khi thành phần tạm thời ngừng hoạt động.
- Cần theo dõi backlog, tuổi message, processing lag, tỷ lệ hoàn tất và DLQ.
- Message có thể được giao lại; consumer phải xử lý duplicate và tình huống một phần công việc đã hoàn tất.
- Người gọi cần một cách tra cứu trạng thái hoặc nhận kết quả cuối cùng nếu nghiệp vụ yêu cầu.

### 1.3. Ranh giới giao dịch

Giao dịch (transaction) xác định một nhóm thay đổi dữ liệu cần tuân theo các bảo đảm nhất quán. Trong một cơ sở dữ liệu quan hệ, giao dịch thường có các thuộc tính ACID: tính nguyên tử (Atomicity), nhất quán (Consistency), cô lập (Isolation) và bền vững (Durability). Các hệ thống khác có mô hình giao dịch và mức bảo đảm riêng; cần đọc đúng semantics của datastore hoặc broker đang dùng.

Giao dịch không nhất thiết trùng với một request HTTP hay một message. Một request có thể thực hiện nhiều giao dịch cục bộ; một quy trình nghiệp vụ có thể kéo dài qua nhiều request, service và message. Một giao dịch database có thể kết thúc trước khi worker bất đồng bộ chạy. Vì vậy cần xác định cả:

- **Transaction boundary:** dữ liệu nào được commit hoặc rollback cùng nhau.
- **Business process boundary:** khi nào nghiệp vụ được coi là hoàn tất.
- **Communication boundary:** thành phần nào gọi thành phần nào, theo kiểu đồng bộ hay bất đồng bộ.

Ví dụ, API tạo đơn có thể commit bản ghi đơn hàng và bản ghi outbox trong cùng một transaction database. Một relay riêng đọc outbox rồi publish event. Consumer nhận event và mở transaction khác để cập nhật trạng thái xử lý. Toàn bộ quy trình là một business process, nhưng có nhiều transaction cục bộ và một ranh giới bất đồng bộ.

## 2. Vẽ luồng trước khi quyết định ranh giới

Trước khi chọn đồng bộ hay bất đồng bộ, hãy mô tả hành vi nghiệp vụ từ đầu đến cuối. Xác định bên khởi tạo, các thành phần tham gia, dữ liệu được đọc/ghi, phản hồi người dùng cần nhận và thời điểm nghiệp vụ được coi là hoàn tất.

Với mỗi bước, ghi nhận:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Trigger | Request, event, lịch chạy hay thao tác thủ công bắt đầu bước này? |
| Caller và callee | Thành phần nào khởi tạo và thành phần nào nhận xử lý? |
| Kiểu giao tiếp | Đồng bộ, bất đồng bộ, streaming hay batch? |
| Kết quả trả về | Kết quả cuối cùng, xác nhận tiếp nhận hay trạng thái trung gian? |
| Dữ liệu thay đổi | Bản ghi nào được tạo, cập nhật hoặc xóa? |
| Transaction | Những thay đổi nào phải commit/rollback cùng nhau? |
| Failure behavior | Timeout, retry, duplicate, partial failure và compensation được xử lý ra sao? |
| Ownership | Nhóm nào sở hữu API, message contract, dữ liệu và vận hành? |
| Observability | Metric, log, trace và alert nào cho biết bước này đã thành công? |

Đánh dấu rõ các trạng thái nghiệp vụ, ví dụ `RECEIVED`, `ACCEPTED`, `PROCESSING`, `COMPLETED`, `FAILED` hoặc `CANCELLED`. Chỉ sử dụng các trạng thái có ý nghĩa trong domain và định nghĩa điều kiện chuyển trạng thái. Không coi một status HTTP hoặc ACK của broker là trạng thái hoàn tất nghiệp vụ nếu chúng chỉ xác nhận việc tiếp nhận.

## 3. Khi nào nên giữ xử lý đồng bộ

Đồng bộ phù hợp khi bên gọi cần kết quả ngay để tiếp tục, thao tác ngắn và có giới hạn thời gian rõ ràng, hoặc khi hợp đồng nghiệp vụ yêu cầu phản hồi tức thời.

Các tình huống thường phù hợp:

- Đọc dữ liệu có độ trễ thấp và không cần chạy tác vụ kéo dài.
- Xác thực hoặc kiểm tra điều kiện trước khi tiếp nhận một thao tác.
- Cập nhật nhỏ có thể hoàn tất trong một request với transaction cục bộ.
- Lấy kết quả từ một dependency có latency và availability phù hợp với ngân sách của request.
- Kiểm tra tính hợp lệ để quyết định có thể tiếp nhận công việc hay không.

Đồng bộ có lợi thế về mô hình tương tác đơn giản: caller nhận kết quả ngay, lỗi thường được truyền trực tiếp và ít cần cơ chế tra cứu trạng thái công việc. Tuy nhiên, chuỗi gọi dài làm tăng latency và tạo phụ thuộc runtime giữa các dịch vụ. Mỗi hop bổ sung thêm một điểm có thể timeout, lỗi hoặc làm cạn tài nguyên.

### 3.1. Ngân sách timeout và deadline

Xác định timeout theo toàn bộ đường đi, không đặt độc lập cho từng client và dependency. Nếu client chỉ chờ 2 giây, gateway chờ 5 giây và service chờ dependency 10 giây, các lớp đang có kỳ vọng không nhất quán. Client có thể bỏ cuộc trong khi service vẫn tiếp tục giữ tài nguyên hoặc commit thay đổi.

Một cách thiết kế thường dùng là truyền deadline hoặc ngân sách thời gian còn lại xuống các hop. Mỗi thành phần phải dừng hoặc chuyển sang xử lý phù hợp khi deadline hết hạn. Timeout của dependency cần nằm trong ngân sách của request cha và có thời gian dự phòng cho serialize response, ghi log và cleanup.

Không phải timeout nào cũng có nghĩa thao tác thất bại. Nếu kết nối bị ngắt sau khi server commit nhưng trước khi response đến client, caller không biết kết quả cuối cùng. Với thao tác ghi, cần idempotency key hoặc API tra cứu trạng thái để caller có thể xác định kết quả mà không tạo giao dịch trùng.

### 3.2. Tránh chuỗi gọi đồng bộ kéo dài

Một luồng như API A gọi B, B gọi C, C gọi D sẽ cộng dồn latency và liên kết availability. Nếu mỗi dependency có thể chậm hoặc lỗi, request đầu cuối có thể bị ảnh hưởng ngay cả khi từng thành phần vẫn đang chạy.

Khi giữ đồng bộ, hãy xem xét:

- Giới hạn số hop và thời gian chờ tổng thể.
- Timeout ở từng dependency và cancellation khi caller không còn chờ.
- Connection pool, thread pool, concurrency limit và bulkhead.
- Circuit breaker hoặc cơ chế ngắt tạm thời khi dependency liên tục lỗi.
- Rate limit để tránh quá tải lan truyền.
- Fallback chỉ khi kết quả thay thế có ý nghĩa nghiệp vụ và không làm sai dữ liệu.
- Tracing để xác định hop nào chiếm latency hoặc phát sinh lỗi.

Không dùng fallback trả dữ liệu cũ cho thao tác tài chính hoặc trạng thái cần tính đúng tuyệt đối nếu nghiệp vụ chưa cho phép. Fallback cần có hợp đồng và được kiểm thử; một response mặc định có thể che giấu lỗi nghiêm trọng.

## 4. Khi nào nên tách xử lý bất đồng bộ

Bất đồng bộ phù hợp khi công việc có thể hoàn tất sau thời điểm caller nhận xác nhận, có thời lượng không ổn định, cần hấp thụ burst traffic hoặc cần tách biệt vòng đời của producer và consumer.

Các trường hợp thường phù hợp:

- Gửi email, SMS, push notification hoặc tác vụ phụ sau khi giao dịch chính đã hoàn tất.
- Tạo báo cáo, xử lý file lớn, export/import và batch.
- Xử lý event để cập nhật nhiều read model hoặc tích hợp hệ thống khác.
- Công việc cần retry khi dependency tạm thời không sẵn sàng.
- Tác vụ có thể xếp hàng để điều tiết tải theo năng lực consumer.
- Quy trình nghiệp vụ kéo dài và cần theo dõi trạng thái qua nhiều bước.

Tách bất đồng bộ giúp producer không phải giữ request trong suốt thời gian consumer xử lý. Broker hoặc durable queue có thể hấp thụ tải trong giới hạn cấu hình. Tuy nhiên, queue không loại bỏ giới hạn năng lực; nó chỉ chuyển thời điểm chịu tải và có thể tích lũy backlog nếu tốc độ đến lớn hơn tốc độ xử lý trong thời gian dài.

### 4.1. Hợp đồng tiếp nhận và kết quả cuối cùng

API tiếp nhận bất đồng bộ cần nói rõ điều gì đã được bảo đảm khi trả response. Ví dụ, `202 Accepted` thường cho biết yêu cầu đã được chấp nhận xử lý; nó không tự khẳng định công việc sẽ thành công. Hợp đồng nên cung cấp:

- Mã định danh công việc hoặc giao dịch.
- Trạng thái ban đầu và ý nghĩa của trạng thái đó.
- Cách tra cứu trạng thái hoặc nhận callback/event kết quả.
- Thời hạn dự kiến hoặc chính sách hết hạn nếu có.
- Quy tắc hủy công việc nếu nghiệp vụ hỗ trợ.
- Cách xử lý request trùng và idempotency key.
- Ý nghĩa của lỗi đồng bộ khi không thể tiếp nhận, ví dụ queue unavailable hoặc request không hợp lệ.

Phải phân biệt lỗi không tiếp nhận được với lỗi xảy ra sau khi đã tiếp nhận. Nếu queue đã lưu công việc bền vững, response có thể xác nhận accepted; nếu producer không xác định được broker đã lưu message hay chưa, caller cần khả năng retry an toàn bằng cùng một idempotency key.

### 4.2. Backpressure và năng lực xử lý

Producer có thể tạo message nhanh hơn consumer xử lý. Thiết kế phải xác định giới hạn queue, retention, tốc độ publish, concurrency consumer, kích thước batch và chính sách khi chạm ngưỡng.

Các lựa chọn có thể gồm:

- Từ chối hoặc throttle request mới khi không còn năng lực tiếp nhận.
- Giới hạn concurrency và tốc độ consumer để bảo vệ database/downstream.
- Tăng consumer theo partition hoặc mức song song có thể hỗ trợ.
- Tách queue theo loại công việc hoặc mức độ ưu tiên.
- Đặt TTL/expiry cho công việc không còn giá trị sau một thời điểm.
- Dùng quota theo tenant hoặc producer để một nguồn không chiếm hết năng lực.

Không chỉ theo dõi queue depth. Hãy đo tốc độ đến, tốc độ xử lý, tuổi message cũ nhất, thời gian dự kiến để drain backlog và số lượng message trong DLQ. Một queue có độ sâu ổn định nhưng message đã quá hạn vẫn là dấu hiệu suy giảm.

## 5. Phân biệt transaction database và business transaction

### 5.1. Transaction cục bộ

Transaction database cục bộ gom những thay đổi cần cùng commit hoặc cùng rollback trong một datastore hỗ trợ giao dịch. Ví dụ, tạo đơn hàng và ghi các dòng chi tiết đơn trong cùng transaction để tránh đơn chỉ có header mà thiếu item.

```sql
BEGIN;

INSERT INTO orders (order_id, status, total_amount)
VALUES ('ORD-1001', 'PENDING', 1250000);

INSERT INTO order_items (order_id, sku, quantity)
VALUES ('ORD-1001', 'SKU-01', 2);

COMMIT;
```

Ví dụ minh họa này giả định hai bảng nằm trong cùng database transaction. Trong hệ thống thật cần dùng parameterized query, định danh do ứng dụng tạo theo quy tắc và xử lý lỗi/rollback phù hợp. Không mở transaction lâu trong lúc gọi network hoặc chờ người dùng; transaction dài giữ lock, tăng contention và làm giảm throughput.

### 5.2. Transaction không tự bao phủ nhiều dịch vụ

Một transaction SQL không thể tự bảo đảm nguyên tử cho thay đổi ở database A, lời gọi payment provider, publish message vào broker và cập nhật database B. Mỗi hệ thống có ranh giới commit riêng. Nếu một bước thành công và bước kế tiếp thất bại, quy trình có thể ở trạng thái một phần.

Ví dụ: dịch vụ tạo đơn commit đơn hàng, gọi payment provider thành công nhưng không ghi được trạng thái thanh toán do database lỗi. Khi khởi động lại, dịch vụ cần biết payment đã được tạo hay chưa. Một lần retry mù có thể tạo khoản thanh toán thứ hai. Phải có idempotency key, truy vấn trạng thái provider hoặc quy trình đối soát để giải quyết kết quả không chắc chắn.

### 5.3. Business transaction kéo dài

Business transaction là một đơn vị nghiệp vụ có thể trải qua nhiều bước và nhiều hệ thống. Nó có thể tồn tại trong vài mili giây hoặc kéo dài nhiều giờ. Không nên giữ một database transaction mở suốt toàn bộ quy trình kéo dài. Thay vào đó, dùng các transaction cục bộ cho từng bước và mô hình điều phối như saga khi cần quản lý tiến trình.

Một business process cần định nghĩa:

- Trạng thái hợp lệ và chuyển trạng thái được phép.
- Bước nào phải hoàn tất trước bước tiếp theo.
- Bước nào có thể chạy song song.
- Điều kiện timeout, retry và dừng quy trình.
- Cách xử lý khi một bước đã thành công nhưng bước sau thất bại.
- Cách hoàn tác nghiệp vụ bằng compensation nếu có thể.
- Cách đối soát và can thiệp thủ công khi không thể tự phục hồi.

## 6. Chọn mức nhất quán phù hợp

Đồng bộ/bất đồng bộ và strong/eventual consistency là hai trục khác nhau. Một request đồng bộ có thể đọc dữ liệu eventual consistency; một message bất đồng bộ có thể kích hoạt transaction cục bộ với tính nhất quán mạnh trong một database.

### 6.1. Nhất quán mạnh trong một ranh giới

Strong consistency thường có nghĩa một thao tác đọc sau khi ghi thành công nhìn thấy giá trị mới theo semantics của hệ thống. Mức bảo đảm cụ thể phụ thuộc datastore, transaction isolation, replica topology và cách đọc/ghi được định tuyến.

Dùng khi nghiệp vụ cần thấy ngay trạng thái mới, ví dụ kiểm tra số dư trước khi chấp nhận một giao dịch hoặc bảo vệ invariant không cho tạo hai tài nguyên có cùng định danh. Cần hiểu chi phí latency, lock, contention và khả năng mở rộng.

### 6.2. Eventual consistency

Eventual consistency cho phép các bản sao hoặc thành phần cập nhật lệch nhau trong một khoảng thời gian, với giả định hệ thống cuối cùng hội tụ nếu không có lỗi kéo dài. Mô hình này phù hợp với read model, tìm kiếm, dashboard, thông báo hoặc tích hợp không yêu cầu kết quả đồng thời.

Nếu dùng eventual consistency, phải định nghĩa:

- Mức trễ chấp nhận được đối với người dùng/nghiệp vụ.
- Trạng thái trung gian mà API hoặc UI hiển thị.
- Cách người dùng biết dữ liệu đang được cập nhật.
- Cách xử lý khi sự kiện đến muộn, trùng hoặc sai thứ tự.
- Cách phát hiện và sửa sai lệch nếu hệ thống không hội tụ.

### 6.3. Read-your-writes và thứ tự

Một trải nghiệm phổ biến là người dùng vừa cập nhật dữ liệu nhưng đọc lại ngay vẫn thấy giá trị cũ do truy vấn đi đến replica chưa đồng bộ. Nếu nghiệp vụ cần read-your-writes, có thể trả lại trạng thái từ write path, định tuyến đọc tạm thời về nguồn chính, dùng version token hoặc chờ đến khi replica đạt watermark phù hợp.

Với event, thứ tự chỉ được bảo đảm trong phạm vi mà broker và cấu hình partition hỗ trợ. Không giả định mọi message trên nhiều partition hoặc nhiều producer sẽ đến đúng thứ tự toàn cục. Nếu thứ tự quan trọng, xác định khóa partition, version/sequence number và quy tắc từ chối hoặc bỏ qua event cũ.

## 7. Các mẫu thiết kế để nối transaction với message

### 7.1. Transactional outbox

Một lỗi thường gặp là cập nhật database rồi publish event bằng hai thao tác độc lập. Nếu database commit thành công nhưng publish thất bại, trạng thái dữ liệu đã đổi nhưng consumer không nhận event. Nếu publish thành công rồi database rollback, consumer có thể xử lý một sự kiện không phản ánh trạng thái đã commit.

Transactional outbox giải quyết khoảng trống này bằng cách ghi thay đổi nghiệp vụ và một bản ghi outbox trong cùng transaction database. Một relay đọc các bản ghi outbox chưa gửi và publish chúng đến broker.

```mermaid
flowchart LR
    API[Order API] --> TX[Database transaction]
    TX --> O[(Orders table)]
    TX --> OB[(Outbox table)]
    OB --> R[Outbox relay]
    R --> B[(Message broker)]
    B --> C[Consumer]
```

Outbox bảo đảm thay đổi nghiệp vụ và ý định phát event được commit cùng nhau trong database. Nó không tự bảo đảm publish đúng một lần đến consumer. Relay có thể publish rồi gặp lỗi trước khi đánh dấu outbox đã gửi, dẫn đến publish lại. Vì vậy consumer vẫn cần idempotency hoặc inbox/deduplication.

Các trường outbox thường gồm event ID, aggregate ID, event type, schema version, payload hoặc tham chiếu payload, thời điểm tạo, trạng thái gửi và số lần thử. Cần định nghĩa retention, cleanup, retry, poison event và cảnh báo khi bản ghi chờ quá lâu.

### 7.2. Inbox và deduplication ở consumer

Consumer có thể ghi nhận event ID đã xử lý trong bảng inbox hoặc kho deduplication. Việc ghi dấu đã xử lý và cập nhật dữ liệu nghiệp vụ nên nằm trong cùng transaction cục bộ để tránh hai trạng thái lệch nhau.

Luồng tham khảo:

1. Consumer nhận message có event ID ổn định.
2. Mở transaction database.
3. Kiểm tra event ID đã được xử lý chưa.
4. Nếu chưa, áp dụng thay đổi nghiệp vụ và ghi event ID vào inbox.
5. Commit transaction.
6. ACK message sau khi commit thành công.

Nếu consumer crash sau commit nhưng trước ACK, broker có thể giao lại message. Inbox giúp lần xử lý sau nhận ra event đã áp dụng và không lặp side effect. Nếu ACK trước khi commit, crash có thể khiến message bị mất khỏi queue trong khi dữ liệu chưa được cập nhật. Thứ tự ACK và commit cần theo semantics của broker và transaction mechanism thực tế.

Deduplication chỉ có hiệu lực trong phạm vi khóa và thời gian lưu dấu đã thiết kế. Nếu bản ghi inbox bị xóa quá sớm trong khi broker còn có thể replay event cũ, side effect có thể xảy ra lần nữa. Hãy chọn retention dựa trên retry window, replay policy và yêu cầu nghiệp vụ.

### 7.3. Saga và compensation

Saga chia một business transaction kéo dài thành chuỗi transaction cục bộ. Mỗi bước commit riêng. Nếu bước sau thất bại, quy trình chạy các hành động bù (compensation) để đưa nghiệp vụ về trạng thái được chấp nhận.

Ví dụ tạo đơn hàng:

1. Tạo đơn ở trạng thái `PENDING`.
2. Giữ hàng trong kho.
3. Yêu cầu payment provider authorize khoản thanh toán.
4. Xác nhận đơn và phát sự kiện hoàn tất.

Nếu thanh toán thất bại sau khi giữ hàng, hệ thống có thể giải phóng hàng và đánh dấu đơn thất bại. Nếu bước giải phóng hàng cũng thất bại, saga cần retry, phát cảnh báo và có cách can thiệp thủ công.

Compensation không phải rollback vật lý của các hệ thống đã commit. Ví dụ, hoàn tiền là một giao dịch mới và có thể mất thời gian; email đã gửi không thể thu hồi. Vì vậy cần định nghĩa trạng thái trung gian, tính idempotent của từng bước và cách xử lý compensation thất bại.

Saga có thể được điều phối bởi một orchestrator lưu trạng thái quy trình hoặc triển khai theo choreography qua event. Orchestration dễ nhìn thấy trạng thái và thứ tự điều khiển nhưng tạo thêm thành phần điều phối. Choreography giảm phụ thuộc trực tiếp nhưng luồng nghiệp vụ có thể phân tán và khó theo dõi hơn. Chọn theo độ phức tạp, yêu cầu kiểm soát và năng lực vận hành.

```mermaid
flowchart TD
    S[Start order saga] --> A[Create pending order]
    A --> I[Reserve inventory]
    I --> P[Authorize payment]
    P -->|Success| C[Confirm order]
    P -->|Failure| R[Release inventory]
    R --> F[Mark order failed]
    C --> D[Publish order confirmed]
```

### 7.4. Hai pha commit và giới hạn thực tế

Two-phase commit (2PC) có thể phối hợp commit giữa các resource manager có hỗ trợ giao thức, nhưng tạo ra phụ thuộc vào coordinator và có thể giữ resource/lock trong thời gian chờ. Nhiều API bên ngoài, broker và datastore không tham gia cùng một giao thức 2PC. Không nên giả định có thể tạo một transaction ACID duy nhất xuyên qua mọi microservice.

Nếu cân nhắc 2PC, phải xác nhận datastore/driver/broker thực sự hỗ trợ, đánh giá trạng thái in-doubt, phục hồi coordinator, timeout và ảnh hưởng khi participant mất kết nối. Với nhiều workflow nghiệp vụ, transaction cục bộ kết hợp outbox, idempotency, saga và reconciliation thường thực tế hơn.

## 8. Idempotency, retry và delivery semantics

### 8.1. Idempotency

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng định danh/đầu vào mà không tạo thêm tác dụng phụ ngoài kết quả đã định nghĩa. Đây là cơ chế quan trọng khi client retry request, broker giao lại message hoặc worker được chạy lại.

Với API ghi, có thể dùng idempotency key do caller tạo hoặc được tạo theo quy tắc nghiệp vụ. Server cần lưu key, phạm vi áp dụng, trạng thái xử lý và kết quả gắn với key. Nếu cùng key được gửi lại, trả kết quả nhất quán hoặc trạng thái đang xử lý. Nếu cùng key nhưng payload khác, phải từ chối hoặc xử lý theo hợp đồng rõ ràng.

Với consumer, dùng event ID hoặc business transaction ID để deduplicate. Đảm bảo việc ghi dấu đã xử lý và cập nhật domain state có tính nguyên tử trong transaction cục bộ. Với thao tác gọi provider, dùng idempotency key mà provider hỗ trợ hoặc cơ chế tra cứu kết quả trước khi thử lại.

### 8.2. Retry có kiểm soát

Retry hữu ích với lỗi tạm thời như network interruption, rate limit có hướng dẫn retry hoặc dependency unavailable trong thời gian ngắn. Retry không sửa được lỗi nghiệp vụ vĩnh viễn như dữ liệu không hợp lệ, quyền bị từ chối hoặc schema không tương thích.

Một chính sách retry cần ghi:

- Loại lỗi được retry và loại lỗi phải dừng.
- Số lần thử tối đa hoặc deadline tổng.
- Backoff, thường tăng dần và có jitter để tránh nhiều client retry cùng lúc.
- Retry budget và giới hạn concurrency.
- Nơi lưu công việc chờ retry và cách quan sát số lần thử.
- Hành vi khi hết retry: DLQ, trạng thái failed, cảnh báo hoặc thao tác thủ công.
- Điều kiện idempotency bảo vệ side effect.

Tránh retry ở nhiều tầng cùng lúc mà không có ngân sách chung. Ví dụ client thử 3 lần, gateway thử 3 lần và service thử dependency 3 lần có thể tạo ra số lần gọi lớn hơn dự kiến. Khi dependency quá tải, retry đồng loạt có thể khuếch đại sự cố. Dùng deadline, jitter, circuit breaker và retry budget để kiểm soát.

### 8.3. At-most-once, at-least-once và effectively-once

Delivery semantics phụ thuộc broker, producer configuration, consumer acknowledgment, transaction integration và failure mode. Nói chung:

- **At-most-once:** message có thể bị mất nhưng không được giao lại; phù hợp chỉ khi mất một sự kiện được chấp nhận.
- **At-least-once:** message không bị bỏ qua trong điều kiện bảo đảm của hệ thống nhưng có thể được giao nhiều lần; consumer cần idempotency.
- **Exactly-once:** một số nền tảng cung cấp bảo đảm xử lý trong phạm vi hẹp hoặc khi tích hợp transaction nhất định. Không nên suy rộng thành exactly-once end-to-end cho side effect tùy ý ở nhiều hệ thống.
- **Effectively-once:** đạt kết quả nghiệp vụ tương đương xử lý một lần bằng deduplication, idempotency, transaction cục bộ và reconciliation, dù message có thể được giao nhiều lần.

Hồ sơ kiến trúc cần ghi đúng semantics được cấu hình và phạm vi bảo đảm. Không dùng cụm “exactly once” nếu chưa chỉ rõ nó áp dụng cho producer, broker, consumer state hay toàn bộ nghiệp vụ.

## 9. Xử lý lỗi một phần và kết quả không chắc chắn

Các lỗi khó nhất thường xảy ra khi một thành phần đã commit nhưng bên gọi không nhận được xác nhận, hoặc khi một workflow đã thực hiện một số bước rồi mới thất bại.

| Tình huống | Nguy cơ | Cách xử lý cần xác định |
|---|---|---|
| Client timeout sau khi server commit | Client retry tạo thao tác trùng | Idempotency key, truy vấn trạng thái hoặc kết quả theo request ID |
| Database commit nhưng publish event lỗi | Consumer không biết thay đổi đã xảy ra | Transactional outbox và alert backlog outbox |
| Publish thành công nhưng relay chưa ghi dấu | Event được publish lặp | Event ID ổn định và consumer deduplication |
| Consumer commit rồi crash trước ACK | Message được giao lại | Inbox/idempotency trong transaction consumer |
| ACK trước khi commit dữ liệu | Message mất dù nghiệp vụ chưa cập nhật | Commit dữ liệu trước ACK theo semantics phù hợp |
| Payment provider trả timeout không rõ kết quả | Không biết giao dịch đã được tạo chưa | Idempotency key phía provider, query/reconciliation |
| Saga compensation thất bại | Quy trình ở trạng thái một phần | Retry compensation, alert, trạng thái chờ xử lý và runbook |
| Message poison | Consumer lặp lỗi và backlog tăng | Giới hạn retry, DLQ, quarantine và quy trình sửa/replay |
| Event đến sai thứ tự | Trạng thái cũ ghi đè trạng thái mới | Sequence/version, partition key và kiểm tra chuyển trạng thái |
| Dependency mất kết nối kéo dài | Retry tạo tải và backlog không kiểm soát | Circuit breaker, backpressure, quota và phương án suy giảm |

Không nên che giấu trạng thái không chắc chắn bằng cách tự đánh dấu thất bại ngay. Nếu kết quả provider chưa rõ, trạng thái nên thể hiện `UNKNOWN` hoặc `PENDING_RECONCILIATION` theo domain để tránh thực hiện lại thao tác nguy hiểm. Cần có quy trình đối soát để xác định kết quả thực tế và sửa sai lệch.

## 10. Thiết kế trạng thái và vòng đời công việc

Với workflow bất đồng bộ, trạng thái công việc phải đủ rõ để người dùng, vận hành và hệ thống tự động biết điều gì đang xảy ra.

Một mô hình tham khảo:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> PROCESSING
    PROCESSING --> COMPLETED
    PROCESSING --> RETRY_WAIT
    RETRY_WAIT --> PROCESSING
    PROCESSING --> FAILED
    PROCESSING --> COMPENSATING
    COMPENSATING --> CANCELLED
    COMPENSATING --> MANUAL_REVIEW
    RETRY_WAIT --> MANUAL_REVIEW
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Đây là ví dụ khái niệm. Trạng thái thật cần phản ánh domain và phải định nghĩa các chuyển trạng thái hợp lệ. Với mỗi trạng thái, ghi:

- Điều kiện đi vào và điều kiện rời khỏi trạng thái.
- Thành phần được phép thực hiện chuyển trạng thái.
- Timestamp, version và correlation identifier cần lưu.
- Hành vi khi cùng một transition được gửi nhiều lần.
- Deadline hoặc timeout của trạng thái.
- Cách hiển thị với người dùng và cách cảnh báo cho vận hành.

Không để một công việc ở `PROCESSING` vô thời hạn. Cần lease, heartbeat, timeout hoặc watchdog để phát hiện worker chết. Tuy nhiên, timeout không tự chứng minh worker chưa tạo side effect; trước khi chạy lại cần có idempotency hoặc kiểm tra trạng thái thực tế.

## 11. Quan sát các ranh giới đồng bộ và bất đồng bộ

Observability phải giúp người trực lần theo một hành vi từ đầu đến cuối và phân biệt tiếp nhận, xử lý, commit, publish, ACK và hoàn tất nghiệp vụ.

### 11.1. Metrics

Các metric thường hữu ích:

| Vị trí | Metric gợi ý | Ý nghĩa |
|---|---|---|
| API đồng bộ | Request rate, success/error rate, latency histogram, timeout count | Chất lượng request/response |
| Dependency call | Call rate, latency, error, retry, circuit breaker state | Mức ảnh hưởng của phụ thuộc |
| Database transaction | Commit/rollback, transaction duration, lock wait, deadlock | Khả năng hoàn tất thay đổi dữ liệu |
| Outbox | Pending count, oldest unpublished age, publish failure, retry count | Sự kiện đã commit có được chuyển đi không |
| Broker | Publish/consume rate, queue depth, message age, retention usage | Khả năng tiếp nhận và lưu message |
| Consumer | Processing duration, success/failure, retry, DLQ, in-flight | Năng lực xử lý và lỗi consumer |
| Saga/workflow | Active workflow, age by state, compensation failure, completion time | Quy trình nghiệp vụ có tiến triển không |

Metric thành phần cần được kết nối với SLI nghiệp vụ. Ví dụ queue depth tăng có thể là dấu hiệu backlog, nhưng SLI completion latency hoặc tỷ lệ hoàn tất đúng hạn mới cho biết người dùng có bị ảnh hưởng hay không.

### 11.2. Logs và traces

Log nên có correlation ID, request ID, business transaction ID, event ID và workflow ID phù hợp. Không đưa secret hoặc dữ liệu cá nhân nhạy cảm vào log. Trace nên thể hiện span cho các lời gọi đồng bộ, publish, consume và bước xử lý quan trọng; với luồng bất đồng bộ, có thể dùng trace context propagation hoặc liên kết span theo cơ chế của nền tảng.

Không giả định một trace duy nhất sẽ luôn nối được mọi bước khi message được xử lý sau nhiều phút hoặc qua nhiều service. Hãy lưu correlation identifier bền vững trong message và business record để có thể tra cứu khi trace hết retention.

### 11.3. Cảnh báo

Alert nên tập trung vào tình trạng cần hành động:

- Request timeout hoặc error budget burn vượt ngưỡng.
- Dependency liên tục lỗi hoặc circuit breaker mở quá lâu.
- Outbox có bản ghi cũ chưa publish.
- Queue message age hoặc processing lag vượt deadline.
- Consumer lag tăng liên tục hoặc DLQ vượt ngưỡng.
- Workflow mắc kẹt ở một trạng thái quá lâu.
- Compensation hoặc reconciliation thất bại.
- Transaction rollback, deadlock hoặc lock wait tăng bất thường.

Mỗi alert quan trọng cần có owner, severity, dashboard, runbook và tiêu chí xác nhận đã phục hồi. Cảnh báo chỉ dựa trên queue depth hoặc CPU mà không gắn với tác động có thể tạo nhiều noise hoặc bỏ sót lỗi nghiệp vụ.

## 12. Liên kết ranh giới với SLI/SLO

Mỗi ranh giới có thể cần một SLI riêng. Đừng gộp “đã tiếp nhận” và “đã hoàn tất” thành một tỷ lệ duy nhất nếu hai trạng thái có cam kết khác nhau.

| Hành vi | SLI tại ranh giới | SLI end-to-end có thể cần |
|---|---|---|
| API đồng bộ | Tỷ lệ request trả kết quả đúng hợp đồng và latency | Tỷ lệ nghiệp vụ hoàn tất đúng nếu response chưa bao phủ toàn bộ quy trình |
| API tiếp nhận async | Tỷ lệ công việc được lưu/tiếp nhận bền vững | Tỷ lệ công việc hoàn tất trước deadline |
| Outbox relay | Tỷ lệ event publish và tuổi bản ghi chờ | Thời gian từ commit đến khi downstream nhìn thấy thay đổi |
| Consumer | Tỷ lệ message xử lý thành công theo transaction cục bộ | Tỷ lệ workflow hoàn tất đúng và đúng hạn |
| Saga | Tỷ lệ workflow đi đến trạng thái cuối hợp lệ | Thời gian hoàn tất, tỷ lệ compensation và manual intervention |
| Data replication | Replication lag | Tỷ lệ truy vấn đọc dữ liệu đủ mới |

SLI cần định nghĩa mẫu số đúng. Ví dụ, tỷ lệ consumer xử lý thành công không nên loại message đã hết retry khỏi mẫu số nếu chúng vẫn là công việc chưa hoàn tất. Với workflow có deadline, phải tính cả công việc đến hạn nhưng chưa được kích hoạt hoặc đang mắc kẹt.

SLO được chọn theo mức quan trọng nghiệp vụ và khả năng kỹ thuật. Một API có thể có mục tiêu latency thấp, trong khi job đối soát có mục tiêu hoàn tất trước một giờ cụ thể. Các con số và cửa sổ thời gian cần được thống nhất với Product/Business Owner và được đo bằng telemetry đã kiểm chứng.

## 13. Bảng quyết định chọn đồng bộ, bất đồng bộ và giao dịch

| Tiêu chí | Đồng bộ | Bất đồng bộ | Câu hỏi về giao dịch |
|---|---|---|---|
| Caller cần kết quả ngay | Phù hợp | Chỉ phù hợp nếu xác nhận tiếp nhận là đủ | Kết quả nào cần được commit trước response? |
| Thời lượng xử lý | Ngắn, dự đoán được | Dài hoặc biến động | Transaction có bị mở quá lâu không? |
| Burst traffic | Có thể gây cạn request slot | Queue có thể hấp thụ trong giới hạn | Tài nguyên ghi/lock có chịu được tốc độ tiêu thụ? |
| Retry | Caller/dependency cần retry có kiểm soát | Broker/worker có thể giao lại | Side effect có idempotent không? |
| Tính nhất quán | Có thể đọc kết quả ngay theo ranh giới đã chọn | Có thể có trạng thái trung gian/eventual consistency | Invariant nào phải được bảo vệ nguyên tử? |
| Phụ thuộc | Caller gắn với availability của callee | Producer và consumer tách thời điểm | Nếu một bước thành công, bước sau lỗi thì sao? |
| Quan sát | Request latency/error | Backlog, age, completion và DLQ | Có thể truy vết transaction/workflow không? |
| Phục hồi | Retry/query trạng thái hoặc rollback cục bộ | Replay, DLQ, compensation, reconciliation | Có thể khôi phục mà không tạo side effect trùng không? |

Không có một kiểu giao tiếp tốt cho mọi tình huống. Có thể kết hợp hai kiểu: API đồng bộ xác thực và tiếp nhận công việc, sau đó worker bất đồng bộ thực hiện bước dài. Điều quan trọng là hợp đồng, trạng thái, transaction boundary và trách nhiệm vận hành phải rõ ở cả hai phía.

## 14. Ví dụ end-to-end: tạo đơn và xử lý thanh toán

Giả sử một dịch vụ thương mại điện tử tiếp nhận yêu cầu tạo đơn. Hệ thống cần lưu đơn, giữ hàng, authorize thanh toán, gửi thông báo và cập nhật trạng thái cho người dùng.

Một cách chia ranh giới có thể là:

1. Client gọi `POST /orders` đồng bộ. API kiểm tra request, idempotency key và điều kiện cơ bản.
2. API mở transaction database, tạo đơn ở trạng thái `PENDING` và ghi event `OrderRequested` vào outbox, sau đó commit.
3. API trả `202 Accepted` cùng `order_id` và URL tra cứu trạng thái. Hợp đồng nói rõ đơn đã được tiếp nhận, chưa đồng nghĩa thanh toán và đơn hàng đã hoàn tất.
4. Outbox relay publish event. Consumer bắt đầu saga để giữ hàng và authorize thanh toán qua provider.
5. Mỗi bước cập nhật trạng thái bằng transaction cục bộ; event ID và idempotency key bảo vệ retry.
6. Khi tất cả bước cần thiết thành công, saga xác nhận đơn và phát `OrderConfirmed`. Nếu thanh toán thất bại, saga giải phóng hàng và chuyển đơn sang trạng thái thất bại hoặc cần xử lý.
7. Worker gửi thông báo; lỗi gửi thông báo không nhất thiết đảo ngược đơn đã xác nhận, nhưng cần retry và theo dõi riêng.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Order API
    participant D as Order DB + Outbox
    participant B as Broker
    participant W as Workflow Worker
    participant I as Inventory
    participant P as Payment Provider
    U->>A: POST /orders + idempotency key
    A->>D: Transaction: create pending order + outbox
    D-->>A: Commit
    A-->>U: 202 Accepted + order_id
    D->>B: Publish OrderRequested
    B->>W: Deliver event
    W->>I: Reserve inventory
    I-->>W: Reservation result
    W->>P: Authorize payment
    P-->>W: Payment result
    W->>D: Commit workflow/order state
    W-->>B: ACK after local commit
```

Sơ đồ là ví dụ khái niệm; một triển khai thật có thể dùng nhiều database, queue hoặc service hơn. Reviewer cần xác minh từng lời gọi, schema, transaction và owner bằng cấu hình thực tế.

Các SLI tương ứng có thể gồm:

- Tỷ lệ yêu cầu hợp lệ được tiếp nhận và lưu bền vững.
- Tỷ lệ workflow tạo đơn hoàn tất trong deadline.
- Tỷ lệ thanh toán được authorize đúng theo hợp đồng.
- Tuổi event cũ nhất trong queue và tuổi bản ghi outbox chưa publish.
- Tỷ lệ consumer xử lý thành công và tỷ lệ message vào DLQ.
- Tỷ lệ đơn có trạng thái cuối phù hợp với kết quả payment/inventory sau đối soát.

Nếu client timeout sau khi database commit, cùng idempotency key cho phép tra cứu lại đơn đã tạo. Nếu relay publish event lặp, consumer deduplication ngăn giữ hàng hoặc authorize thanh toán lặp. Nếu provider timeout không rõ kết quả, workflow chuyển sang trạng thái cần truy vấn/đối soát trước khi thử lại. Nếu thông báo lỗi, đơn vẫn có thể hoàn tất nhưng alert notification cần được xử lý theo owner riêng.

## 15. Các quyết định kiến trúc cần ghi vào hồ sơ

Với mỗi luồng quan trọng, lưu một bản ghi có cấu trúc:

| Trường | Nội dung |
|---|---|
| `flow_id` | Mã định danh luồng nghiệp vụ |
| Mục đích | Kết quả nghiệp vụ mà luồng cần đạt |
| Initiator | Người dùng, API, scheduler hoặc producer |
| Các bước | Danh sách thành phần theo thứ tự hoặc quan hệ song song |
| Communication mode | Sync, async, streaming hoặc batch cho từng hop |
| Contract | API/event schema, version và semantics của response/ACK |
| State model | Trạng thái, transition và điều kiện kết thúc |
| Transaction boundary | Datastore, dữ liệu commit cùng nhau và isolation cần thiết |
| Consistency | Strong, eventual, read-your-writes, ordering requirement |
| Idempotency | Key, scope, retention và deduplication mechanism |
| Retry/failure | Retryable errors, backoff, deadline, DLQ, compensation |
| Capacity | Timeout, concurrency, rate, queue limit và retention |
| Owner | Owner dịch vụ, API, event, dữ liệu và dependency |
| Observability | SLI, metric, trace, log, dashboard, alert và runbook |
| Recovery | Replay, reconciliation, rollback hoặc manual repair |

### 15.1. Mẫu YAML tham khảo

```yaml
flow:
  id: ORDER-CREATION-001
  name: Create and confirm order
  owner: "[service owner]"
  initiator: customer_api
  steps:
    - id: accept-request
      mode: synchronous
      contract: "POST /orders"
      result: accepted_with_order_id
      transaction: order_db_create_order_and_outbox
    - id: publish-requested-event
      mode: asynchronous
      mechanism: transactional_outbox
      event: OrderRequested
    - id: reserve-and-authorize
      mode: asynchronous
      mechanism: saga
      idempotency: event_id_and_provider_idempotency_key
    - id: notify-customer
      mode: asynchronous
      retry_policy: bounded_exponential_backoff
  business_completion:
    state: CONFIRMED
    deadline: "[agreed business deadline]"
  consistency:
    order_state: strong_within_order_database
    downstream_views: eventual
  recovery:
    duplicate_event: inbox_deduplication
    publish_failure: outbox_retry_and_alert
    uncertain_payment: query_and_reconciliation
  observability:
    correlation_id: required
    sli: "[link to SLI definitions]"
    dashboard: "[link to dashboard]"
    runbook: "[link to runbook]"
```

Đây là mẫu mô tả, không phải cấu hình runtime. Thay các giá trị giả định bằng hợp đồng và cơ chế thực tế. Không ghi credential, secret hoặc dữ liệu cá nhân vào hồ sơ.

## 16. Đưa ranh giới vào Operational Readiness Review

ORR cần kiểm tra thiết kế có thể vận hành khi có lỗi và có bằng chứng rằng các cơ chế được mô tả thực sự hoạt động.

| Câu hỏi review | Bằng chứng nên có |
|---|---|
| Ranh giới đồng bộ có timeout và deadline nhất quán? | Client/gateway/service config, dependency timeout, trace và test timeout |
| API async có nói rõ accepted so với completed? | API contract, state model, status endpoint hoặc callback contract |
| Queue có giới hạn và backpressure? | Broker config, retention, quota, capacity test và alert |
| Transaction boundary có bảo vệ invariant? | Schema, transaction code/config, isolation level và test cạnh tranh |
| Database và publish event có thể lệch trạng thái? | Outbox design, relay monitoring và failure test |
| Consumer xử lý duplicate an toàn? | Inbox/deduplication design, idempotency test và replay exercise |
| Retry có giới hạn và tránh khuếch đại tải? | Retry policy, deadline, jitter, circuit breaker và retry metrics |
| Workflow nhiều bước có cách xử lý partial failure? | Saga state model, compensation test và manual recovery runbook |
| Eventual consistency có được chấp nhận rõ? | Business requirement, freshness SLI, UI state và reconciliation |
| Có thể truy vết end-to-end? | Correlation ID, trace/log mẫu, workflow dashboard |
| Owner có thể xử lý sự cố? | Service catalog, on-call, escalation, quyền truy cập và runbook |

Các tình huống thử nghiệm quan trọng gồm: client timeout sau commit, broker ngừng hoạt động, relay publish lặp, consumer crash giữa commit và ACK, message đến sai thứ tự, provider trả kết quả không xác định, backlog tăng và compensation thất bại. Kết quả cần chỉ rõ trạng thái dữ liệu cuối cùng, alert phát ra, người nhận và cách khôi phục.

Nếu thiết kế không thể bảo đảm tính đúng đắn của dữ liệu hoặc không có cách xử lý kết quả không chắc chắn, đây có thể là rủi ro chặn phát hành. Việc chấp nhận ngoại lệ phải do người có thẩm quyền thực hiện, có biện pháp giảm thiểu, owner và thời hạn rõ ràng.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi response 202 là hoàn tất | Người dùng nghĩ nghiệp vụ xong trong khi worker chưa xử lý | Định nghĩa accepted/completed và cung cấp status contract |
| Gọi nhiều dependency đồng bộ không giới hạn | Latency và lỗi lan truyền, cạn connection/thread | Deadline, timeout, bulkhead, circuit breaker và giới hạn hop |
| Giữ database transaction khi gọi network | Lock lâu, contention và transaction timeout | Commit transaction cục bộ ngắn; tách workflow dài |
| Ghi database và publish message riêng rẽ | Dữ liệu và event có thể không khớp | Transactional outbox hoặc cơ chế tích hợp transaction được hỗ trợ |
| Giả định broker exactly-once end-to-end | Side effect vẫn có thể lặp ở hệ thống ngoài | Idempotency, inbox, reconciliation và ghi rõ phạm vi semantics |
| ACK trước khi commit dữ liệu | Message có thể mất khi consumer crash | Commit local state trước ACK theo semantics broker |
| Retry không giới hạn | Tạo tải khuếch đại và backlog | Retry budget, deadline, backoff, jitter và DLQ |
| Không có trạng thái workflow trung gian | Không biết công việc đang chờ, chạy hay bị kẹt | State machine, timeout, heartbeat và status query |
| Saga compensation không được kiểm thử | Dữ liệu ở trạng thái một phần | Diễn tập compensation failure và manual recovery |
| Chỉ đo queue depth | Không thấy tuổi message và deadline bị lỡ | Đo age, lag, completion và oldest pending item |
| Không có đối soát | Sai lệch giữa các hệ thống kéo dài | Reconciliation job, owner, alert và quy trình sửa sai |

## 18. Tiêu chí hoàn thành hồ sơ ranh giới

Hồ sơ có thể đưa ra ORR khi đáp ứng các điều kiện sau:

1. Các luồng nghiệp vụ quan trọng có sơ đồ từ trigger đến trạng thái cuối.
2. Mỗi hop được xác định rõ kiểu giao tiếp, caller/callee, contract và owner.
3. Phân biệt được response xác nhận tiếp nhận với kết quả hoàn tất nghiệp vụ.
4. Transaction boundary, dữ liệu commit cùng nhau và invariant cần bảo vệ được ghi rõ.
5. Mức consistency, ordering và freshness phù hợp với yêu cầu nghiệp vụ.
6. Retry, timeout, idempotency, duplicate, DLQ và kết quả không chắc chắn có chính sách cụ thể.
7. Các workflow nhiều bước có state model, compensation hoặc quy trình reconciliation phù hợp.
8. Queue, worker và dependency có giới hạn năng lực, backpressure và cảnh báo.
9. SLI/SLO phản ánh được tiếp nhận, hoàn tất, latency, lag hoặc correctness theo hành vi cần bảo vệ.
10. Có bằng chứng thử nghiệm lỗi và runbook để người trực phục hồi an toàn.

Khi các ranh giới đồng bộ, bất đồng bộ và giao dịch được xác định đúng, nhóm có thể dự đoán nơi lỗi lan truyền, bảo vệ dữ liệu khi retry và đo được thời gian hoàn tất nghiệp vụ. Hồ sơ rõ ràng giúp reviewer ORR đánh giá thiết kế dựa trên bằng chứng, đồng thời giúp nhóm phát triển và vận hành thống nhất trách nhiệm trước khi dịch vụ đi vào production.
