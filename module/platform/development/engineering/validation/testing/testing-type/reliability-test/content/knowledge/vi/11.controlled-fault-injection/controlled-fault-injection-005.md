# Kích hoạt lỗi đúng thời điểm trong một luồng nghiệp vụ

Một lỗi được tiêm vào hệ thống chỉ tạo ra bằng chứng hữu ích khi nó xuất hiện tại đúng trạng thái mà kịch bản muốn kiểm tra. Cùng một lỗi mất kết nối cơ sở dữ liệu có thể tạo ra kết quả rất khác nếu xảy ra trước khi ghi đơn hàng, sau khi ghi đơn nhưng trước khi phát sự kiện, hoặc sau khi hệ thống đã xác nhận giao dịch với người dùng. Nếu chỉ đặt bộ hẹn giờ rồi gây lỗi sau một số giây cố định, nhóm kiểm thử không biết luồng nghiệp vụ đã đi đến đâu khi lỗi xuất hiện.

Kiểm thử độ tin cậy cần liên kết fault injection với sự kiện và trạng thái nghiệp vụ có thể quan sát. Bài học này trình bày cách xác định điểm tiêm lỗi trong một luồng, đồng bộ bộ điều phối với các mốc xử lý, xác minh lỗi đã tác động đúng thành phần, và kiểm tra kết quả cuối cùng của giao dịch. Mục tiêu là tạo ra kịch bản có thể lặp lại, có phạm vi tác động rõ ràng và đủ bằng chứng để xác định hệ thống đã xử lý sự cố đúng cam kết hay chưa.

## 1. Vì sao thời điểm tiêm lỗi phải gắn với luồng nghiệp vụ

Một luồng nghiệp vụ thường đi qua nhiều bước và nhiều thành phần. Ví dụ tạo đơn hàng có thể gồm xác thực yêu cầu, giữ tồn kho, ủy quyền thanh toán, ghi đơn, phát sự kiện và gửi thông báo. Lỗi xuất hiện ở mỗi bước có thể để lại trạng thái khác nhau.

Nếu lỗi được tiêm quá sớm, bài thử có thể chỉ kiểm tra khả năng từ chối yêu cầu. Nếu lỗi xuất hiện quá muộn, giao dịch có thể đã hoàn tất và không còn kiểm tra được hành vi phục hồi tại ranh giới quan trọng. Nếu lỗi xảy ra trong lúc một bước chưa hoàn thành, kết quả có thể phụ thuộc vào tốc độ máy, lịch chạy thread hoặc độ trễ mạng và trở nên khó tái lập.

Hãy bắt đầu bằng câu hỏi nghiệp vụ: **trạng thái nào cần được kiểm tra khi lỗi xảy ra?** Sau đó xác định sự kiện hoặc điều kiện chứng minh luồng đã tới trạng thái đó.

Ví dụ với luồng đặt hàng:

| Điểm trong luồng | Trạng thái cần đạt trước khi tiêm lỗi | Rủi ro cần kiểm tra |
|---|---|---|
| Trước khi giữ tồn kho | Yêu cầu hợp lệ đã được tiếp nhận | Lỗi đầu vào hoặc phụ thuộc có làm yêu cầu bị xử lý một phần không |
| Sau khi giữ tồn kho | Số lượng hàng đã được giữ cho mã đơn | Có giải phóng giữ chỗ khi giao dịch thất bại không |
| Sau khi thanh toán được ủy quyền | Nhà cung cấp thanh toán đã xác nhận authorization | Có thể tránh thu tiền hai lần khi client thử lại không |
| Sau khi ghi đơn, trước khi phát sự kiện | Bản ghi đơn đã commit nhưng sự kiện chưa được xác nhận phát | Outbox hoặc cơ chế phát lại có bảo đảm sự kiện cuối cùng được phát không |
| Sau khi phát sự kiện, trước khi phản hồi client | Sự kiện đã được broker chấp nhận nhưng client chưa nhận phản hồi | Retry có tạo đơn hoặc sự kiện trùng không |
| Trong khi hoàn tác | Một bước bù trừ đang chạy | Saga có tiếp tục hoặc phục hồi được sau lỗi không |

Một kịch bản tốt không chỉ nói “ngắt database ở giây thứ 10”. Nó nói rõ “sau khi đơn hàng chuyển sang trạng thái PAYMENT_AUTHORIZED và trước khi ORDER_COMMITTED, làm cho lần ghi tiếp theo tới database thất bại; sau đó xác minh không có đơn ở trạng thái nửa hoàn tất và thao tác thử lại không thu tiền hai lần”.

## 2. Mô hình hóa luồng bằng trạng thái và sự kiện

Trước khi viết kịch bản, hãy mô tả luồng nghiệp vụ như một máy trạng thái. Mỗi trạng thái biểu diễn điều kiện nghiệp vụ có ý nghĩa; mỗi chuyển trạng thái phải có điều kiện và tác động rõ ràng.

Ví dụ đơn giản:

~~~text
RECEIVED
   |
   v
VALIDATED
   |
   v
INVENTORY_RESERVED
   |
   v
PAYMENT_AUTHORIZED
   |
   v
ORDER_COMMITTED
   |
   v
EVENT_PUBLISHED
   |
   v
COMPLETED
~~~

Luồng thực tế có thể có nhánh thất bại, timeout, retry và bù trừ:

~~~text
PAYMENT_AUTHORIZED
   | ghi đơn thành công
   v
ORDER_COMMITTED ------> EVENT_PENDING
   |                         |
   | lỗi trước commit        | broker tạm lỗi
   v                         v
COMPENSATION_REQUIRED     RETRY_PENDING
   |                         |
   v                         v
INVENTORY_RELEASED        EVENT_PUBLISHED
   |
   v
FAILED_COMPENSATED
~~~

Các tên trạng thái trên chỉ là ví dụ. Khi kiểm thử hệ thống thật, dùng đúng trạng thái và sự kiện mà ứng dụng công bố hoặc có thể quan sát bằng log, trace, event store hay API kiểm tra.

### Phân biệt trạng thái kỹ thuật và trạng thái nghiệp vụ

Một HTTP response 200, một transaction commit hoặc một message acknowledgment là tín hiệu kỹ thuật. Chúng không luôn đồng nghĩa với việc luồng nghiệp vụ đã hoàn tất.

Ví dụ, broker xác nhận nhận message chỉ chứng minh broker đã chấp nhận message theo cơ chế xác nhận của nó. Consumer có thể chưa xử lý. Tương tự, API trả 202 có thể chỉ cho biết công việc đã được đưa vào hàng đợi. Kịch bản phải xác định chính xác trạng thái cần đạt và nguồn bằng chứng tương ứng.

Nên lập bảng ánh xạ:

| Trạng thái nghiệp vụ | Sự kiện quan sát | Nguồn bằng chứng | Điều kiện được xem là đạt |
|---|---|---|---|
| Đã giữ tồn kho | INVENTORY_RESERVED | Event store hoặc inventory API | Reservation ID gắn đúng order ID |
| Đã ủy quyền thanh toán | PAYMENT_AUTHORIZED | Payment sandbox hoặc payment ledger | Có authorization ID, chưa có capture ngoài dự kiến |
| Đã ghi đơn | ORDER_COMMITTED | Order API hoặc database read model | Order ID tồn tại với version phù hợp |
| Đã phát sự kiện | ORDER_EVENT_ACCEPTED | Broker acknowledgment và event log | Event ID được chấp nhận đúng topic/partition |
| Đã hoàn tất | ORDER_COMPLETED | API truy vấn hoặc read model | Trạng thái cuối và bất biến nghiệp vụ đều đúng |

Nếu sự kiện được xử lý bất đồng bộ, cần phân biệt thời điểm message được gửi, broker nhận, consumer bắt đầu xử lý và consumer hoàn tất. Không dùng một mốc acknowledgment để đại diện cho tất cả các bước.

## 3. Chọn điểm tiêm lỗi theo giả thuyết kiểm thử

Một điểm tiêm lỗi (fault point) nên gắn với giả thuyết có thể kiểm chứng. Cấu trúc giả thuyết hữu ích gồm:

- **Trạng thái trước lỗi:** luồng đã đạt điều kiện gì.
- **Điểm tác động:** thành phần, thao tác hoặc đường phụ thuộc nào bị lỗi.
- **Loại lỗi:** timeout, connection reset, từ chối ghi, độ trễ, process crash hoặc message delivery failure.
- **Cửa sổ tác động:** lỗi kéo dài bao lâu hoặc áp dụng cho bao nhiêu lần thao tác.
- **Hành vi mong đợi:** hệ thống phải retry, rollback, bù trừ, chuyển dự phòng hoặc trả lỗi nào.
- **Bất biến cần giữ:** điều gì tuyệt đối không được sai, chẳng hạn không thu tiền hai lần.
- **Bằng chứng kết thúc:** trạng thái cuối, giao dịch, log, trace và thời gian phục hồi.

Ví dụ:

> Khi luồng đã ghi nhận PAYMENT_AUTHORIZED nhưng chưa ghi ORDER_COMMITTED, làm lần ghi đơn kế tiếp thất bại một lần. Dịch vụ phải xử lý kết quả không chắc chắn, không tạo đơn trùng, không capture thanh toán ngoài quy tắc và phải đưa reservation về trạng thái hợp lệ.

Một giả thuyết khác:

> Khi consumer đã nhận ORDER_CREATED nhưng chưa hoàn tất cập nhật read model, dừng consumer trong thời gian ngắn. Sau khi khởi động lại, consumer phải xử lý lại message an toàn, không nhân đôi tác động nghiệp vụ và cuối cùng đưa read model về trạng thái hội tụ.

Hãy ưu tiên điểm có ý nghĩa với tính nhất quán, giao dịch, tính bền vững hoặc khả năng phục hồi. Không cần tiêm lỗi ở mọi dòng code. Một điểm tiêm lỗi quá chi tiết có thể phụ thuộc vào cách triển khai và dễ hỏng khi refactor, trong khi một điểm dựa trên sự kiện nghiệp vụ ổn định thường bền vững hơn.

## 4. Dùng sự kiện làm điều kiện kích hoạt thay cho sleep cố định

Cách đơn giản nhưng mong manh là bắt đầu luồng rồi chờ một khoảng thời gian:

~~~text
start_order()
sleep(5 seconds)
inject_fault()
~~~

Cách này giả định bước nghiệp vụ luôn hoàn tất trong năm giây. Khi máy chậm, luồng có thể chưa tới điểm cần thử; khi máy nhanh, bước đó có thể đã đi qua. Thời gian chờ cũng không chứng minh trạng thái đã đạt.

Thay vào đó, bộ điều phối nên chờ một điều kiện có ý nghĩa:

~~~text
run_id = create_test_run()
order_id = submit_order(run_id)

wait_until_event(
    name = "PAYMENT_AUTHORIZED",
    correlation_id = order_id,
    timeout = 30 seconds
)

assert_business_state(order_id, "PAYMENT_AUTHORIZED")
arm_fault(
    target = "order-database",
    operation = "next-order-write",
    mode = "connection-reset",
    count = 1
)

continue_workflow(order_id)
~~~

Ví dụ trên mô tả ý tưởng, không phải API của một công cụ cụ thể. Điều quan trọng là bộ điều phối chỉ kích hoạt lỗi sau khi nhận đúng sự kiện gắn với đúng giao dịch và xác nhận trạng thái nghiệp vụ.

Nếu ứng dụng không phát sự kiện nội bộ, có thể dùng một trong các cách sau:

- Poll API trạng thái có giới hạn tần suất và timeout.
- Theo dõi event store hoặc audit log.
- Dùng trace span hoặc metric có nhãn correlation ID nếu nguồn đó đủ tin cậy.
- Thêm test hook ở ranh giới nghiệp vụ trong môi trường kiểm thử.
- Dùng barrier hoặc callback do thành phần thử nghiệm kiểm soát.

Không nên truy vấn trực tiếp bảng nội bộ tùy tiện nếu điều đó làm thay đổi trạng thái hoặc bỏ qua giao diện nghiệp vụ. Nếu cần đọc database để xác minh, dùng truy vấn chỉ đọc và ghi rõ đó là bằng chứng phụ trợ.

## 5. Thiết kế barrier và test hook ổn định

**Barrier** là điểm đồng bộ để một phần của luồng tạm dừng cho đến khi bộ điều phối cho phép tiếp tục. **Test hook** là giao diện có chủ đích giúp bài kiểm thử quan sát hoặc điều khiển một điểm trong luồng.

Một barrier có thể hoạt động theo trình tự:

1. Worker xử lý giao dịch đạt tới điểm đã đánh dấu.
2. Worker phát sự kiện ARRIVED_AT_BARRIER kèm run ID, transaction ID và tên barrier.
3. Worker chờ tín hiệu RELEASE hoặc hết thời hạn an toàn.
4. Bộ điều phối xác minh đúng giao dịch đã đến barrier.
5. Bộ điều phối kích hoạt lỗi và xác nhận lỗi có hiệu lực.
6. Bộ điều phối phát RELEASE để worker tiếp tục.
7. Hệ thống ghi nhận kết quả và dọn trạng thái barrier.

Barrier giúp kiểm tra các cửa sổ hẹp như sau khi commit nhưng trước khi publish, hoặc sau khi nhận message nhưng trước khi acknowledge. Tuy nhiên, barrier có thể làm thay đổi timing và tăng thời gian giữ lock. Chỉ dùng nó trong môi trường kiểm thử, với thời gian chờ giới hạn và theo dõi tác động.

Test hook cần có các đặc tính:

- Chỉ bật trong môi trường và run ID được cho phép.
- Có tên ổn định gắn với ranh giới nghiệp vụ.
- Không thay đổi kết quả nghiệp vụ khi không được kích hoạt.
- Có timeout, trạng thái cleanup và cơ chế tự giải phóng.
- Ghi lại ai hoặc thành phần nào đã kích hoạt hook.
- Không cho phép request tùy ý kích hoạt lỗi trên giao dịch khác.
- Có thể vô hiệu hóa sau khi bài thử kết thúc.

Một hook tốt mô tả điểm nghiệp vụ như AFTER_PAYMENT_AUTHORIZED hoặc BEFORE_ORDER_COMMIT. Hook dựa trên số thứ tự hàm hoặc vị trí dòng code thường khó duy trì khi code thay đổi.

## 6. Ràng buộc fault vào đúng giao dịch

Trong hệ thống có nhiều giao dịch đồng thời, điều kiện “chờ PAYMENT_AUTHORIZED” là chưa đủ nếu có nhiều đơn đang chạy. Fault có thể bị áp dụng vào một giao dịch khác.

Mỗi luồng thử nên có định danh tương quan riêng:

- Run ID: định danh lượt kiểm thử.
- Scenario ID: định danh kịch bản.
- Business transaction ID: order ID, transfer ID hoặc workflow ID.
- Correlation ID: nối các yêu cầu và sự kiện trong cùng luồng.
- Fault ID: định danh lần tiêm lỗi.
- Attempt ID hoặc idempotency key: phân biệt lần thử và bảo đảm retry an toàn.

Bộ điều phối chỉ được kích hoạt khi tất cả điều kiện định danh phù hợp. Ví dụ, event PAYMENT_AUTHORIZED phải có đúng order ID, run ID và scenario ID. Nếu chỉ có một tên sự kiện chung, có nguy cơ kích hoạt lỗi dựa trên sự kiện của giao dịch khác.

Với workload nhiều người dùng, hãy dùng dữ liệu thử được gắn nhãn và không chia sẻ định danh với traffic khác. Nếu một fault rule tác động tới mọi kết nối database, nó có thể làm hỏng các giao dịch ngoài phạm vi. Ưu tiên fault rule có phạm vi hẹp theo request, connection, tenant thử nghiệm hoặc một instance cô lập, nếu công cụ hỗ trợ.

## 7. Kiểm soát cửa sổ tác động và xác nhận lỗi

Có ba thời điểm cần phân biệt:

1. **Fault requested:** bộ điều phối yêu cầu công cụ áp dụng lỗi.
2. **Fault effective:** có bằng chứng lỗi thực sự tác động lên thành phần hoặc thao tác mục tiêu.
3. **Fault removed:** lỗi đã được gỡ và trạng thái môi trường được xác minh trở lại bình thường.

Lệnh điều khiển thành công không tự động chứng minh fault effective. Ví dụ, công cụ trả về accepted nhưng rule chưa được áp dụng do target không tồn tại hoặc selector không khớp. Cần một tín hiệu xác nhận từ injector hoặc từ đường tác động độc lập.

Một fault rule nên có giới hạn:

- Target chính xác và điều kiện khớp giao dịch.
- Thời điểm bắt đầu theo event hoặc barrier.
- Số lần tác động hoặc thời lượng tối đa.
- Timeout tự hết hiệu lực (TTL) nếu có thể.
- Hành động khi bộ điều phối mất heartbeat.
- Cách gỡ lỗi và xác minh cleanup.
- Điều kiện dừng khẩn cấp.

Nếu mục tiêu là lỗi một lần, dùng bộ đếm one-shot để lỗi không lặp lại ở các giao dịch khác. Nếu mục tiêu là lỗi kéo dài, xác định cửa sổ tác động và tiêu chí kết thúc rõ ràng. Không dùng fault không giới hạn trong khi bài thử không có watchdog độc lập.

## 8. Ví dụ: tiêm lỗi giữa authorization và commit đơn hàng

Giả sử luồng đặt hàng gồm các bước:

1. Nhận yêu cầu và kiểm tra dữ liệu.
2. Giữ tồn kho.
3. Gửi yêu cầu authorization tới nhà cung cấp thanh toán.
4. Ghi đơn hàng vào database.
5. Phát sự kiện ORDER_CREATED qua outbox.
6. Consumer cập nhật read model và gửi thông báo.

Một rủi ro quan trọng là thanh toán đã được ủy quyền nhưng bước ghi đơn hàng thất bại. Kịch bản cần kiểm tra hệ thống có xử lý trạng thái dở dang đúng cách không.

### Chuẩn bị

- Dùng môi trường staging và payment sandbox.
- Tạo một order ID duy nhất và idempotency key riêng.
- Ghi nhận số lượng tồn kho trước thử.
- Xác nhận chưa có đơn hàng hoặc payment capture cho ID đó.
- Bật event log, trace và công cụ đối chiếu giao dịch.
- Định nghĩa trạng thái cuối hợp lệ: đơn được tạo đúng một lần hoặc authorization được hủy/giải phóng theo quy tắc.

### Kích hoạt lỗi

~~~text
1. Submit order with unique order_id and idempotency_key.
2. Wait for PAYMENT_AUTHORIZED(order_id).
3. Verify authorization_id and current inventory reservation.
4. Arm one-shot database connection reset for the next order commit.
5. Verify fault rule is effective.
6. Release the workflow barrier.
7. Observe commit attempt, retry and compensation events.
8. Remove the fault and verify the database connection pool recovers.
~~~

### Xác minh kết quả

Kiểm tra các điều kiện:

- Có tối đa một đơn hàng hợp lệ cho order ID.
- Không có payment capture trùng.
- Authorization được giữ hoặc hủy theo chính sách đã định.
- Reservation tồn kho được giữ cho đơn hợp lệ hoặc được giải phóng khi thất bại.
- Outbox không chứa sự kiện trùng có tác động nghiệp vụ.
- Retry không tạo giao dịch thứ hai.
- Trạng thái cuối cùng có thể truy vấn và nhất quán giữa order, inventory và payment ledger.
- Dịch vụ trở lại SLI/SLO sau khi lỗi được gỡ.

Nếu API trả timeout, client có thể không biết commit đã thành công hay chưa. Kịch bản cần gửi lại cùng idempotency key và xác minh hệ thống trả lại kết quả của giao dịch ban đầu thay vì tạo đơn mới. Đây là cách kiểm tra trường hợp kết quả thao tác không chắc chắn.

## 9. Kiểm tra lỗi ở các ranh giới giao dịch và message

Hệ thống phân tán thường có các ranh giới giữa commit dữ liệu và gửi message. Một số điểm cần cân nhắc:

| Điểm kích hoạt | Fault có thể mô phỏng | Điều cần xác minh |
|---|---|---|
| Trước database commit | Connection reset, timeout, process crash | Không có trạng thái ghi dở hoặc dữ liệu sai |
| Sau commit, trước publish | Dừng process hoặc broker unavailable | Outbox/event relay phát lại được sự kiện |
| Sau broker accept, trước client acknowledgment | Mất phản hồi hoặc reset kết nối | Producer retry không tạo tác động trùng ngoài thiết kế |
| Sau consumer nhận, trước xử lý | Dừng consumer | Message được giao lại theo semantics của broker |
| Sau xử lý, trước ack | Consumer crash | Xử lý lại an toàn, idempotent |
| Trong lúc cập nhật read model | Database timeout | Retry hội tụ và không mất cập nhật |
| Trong bước bù trừ của saga | Dependency failure | Compensation có thể tiếp tục hoặc được vận hành viên phục hồi |

Cần ghi rõ semantics giao nhận message của nền tảng. At-most-once, at-least-once và exactly-once (nếu được cung cấp trong phạm vi cụ thể) có ý nghĩa khác nhau. Không giả định broker bảo đảm exactly-once cho toàn bộ tác động nghiệp vụ xuyên nhiều dịch vụ.

Với transactional outbox, kiểm tra bản ghi nghiệp vụ và outbox được commit trong cùng transaction; sau đó relay có thể phát lại message khi broker phục hồi. Với consumer idempotent, xử lý lại cùng event ID không được nhân đôi tác động. Kịch bản nên kiểm tra cả message trùng, message đến trễ và thứ tự sự kiện nếu thứ tự có ý nghĩa.

## 10. Đồng bộ nhiều bước trong saga và quy trình bù trừ

Saga chia một giao dịch dài thành nhiều giao dịch cục bộ. Khi một bước thất bại, hệ thống có thể chạy các hành động bù trừ (compensation) để đưa trạng thái về một kết quả nghiệp vụ hợp lệ.

Ví dụ chuyển tiền:

~~~text
TRANSFER_REQUESTED
   |
   v
DEBIT_SOURCE
   |
   v
CREDIT_DESTINATION
   |
   v
TRANSFER_COMPLETED
~~~

Nếu CREDIT_DESTINATION thất bại sau khi DEBIT_SOURCE đã thành công, hệ thống có thể chạy REFUND_SOURCE hoặc một bước bù trừ tương đương. Hãy tiêm lỗi sau khi bước ghi nợ được xác nhận và trước khi bước ghi có hoàn tất để kiểm tra:

- Saga ghi lại tiến độ đủ bền vững để tiếp tục sau khi process restart.
- Compensation được thực hiện đúng một lần về mặt nghiệp vụ.
- Retry không làm số dư thay đổi lặp.
- Trạng thái transfer không báo COMPLETED khi mới chỉ ghi nợ.
- Nếu compensation thất bại, hệ thống thể hiện trạng thái cần can thiệp và có thể tiếp tục phục hồi.

Không phải mọi thao tác đều có thể đảo ngược hoàn toàn. Gửi email, phát thông báo hoặc gọi một API bên ngoài có thể đã tạo tác động không thể thu hồi. Với những bước này, thiết kế cần dùng idempotency, trạng thái pending, hành động sửa sai hoặc quy trình xử lý thủ công. Kịch bản phải kiểm tra đúng semantics của nghiệp vụ thay vì mặc định rollback sẽ xóa mọi dấu vết.

## 11. Kiểm tra race condition và lỗi phụ thuộc thứ tự

Một số lỗi chỉ xuất hiện khi hai hoạt động diễn ra gần nhau. Ví dụ, timeout xảy ra cùng lúc với retry; failover diễn ra trong lúc consumer đang acknowledge; hoặc cancellation đến sau khi tác vụ đã commit.

Để kiểm tra các race condition, cần tạo điểm đồng bộ có kiểm soát thay vì hy vọng hai thread tình cờ trùng thời điểm. Có thể dùng barrier cho hai luồng, điều phối release theo thứ tự và ghi lại event sequence.

Ví dụ: kiểm tra client retry khi phản hồi đầu tiên bị mất sau khi server commit.

1. Client gửi request với idempotency key K.
2. Server hoàn tất commit và ghi kết quả.
3. Test hook chặn phản hồi trước khi gửi về client.
4. Client timeout và gửi lại request cùng key K.
5. Server trả lại kết quả đã lưu hoặc xác định request đã xử lý.
6. Đối chiếu database và payment ledger để chứng minh chỉ có một tác động nghiệp vụ.

Kịch bản này kiểm tra một khoảng rất cụ thể: commit đã xảy ra nhưng client chưa biết kết quả. Nếu chỉ ngắt kết nối trước khi server nhận request, bài thử sẽ kiểm tra một trường hợp khác.

Hãy lưu thứ tự sự kiện và các mốc thời gian cho mỗi attempt. Timestamp có thể giống nhau do độ phân giải đồng hồ; sequence number hoặc event ID có quan hệ nhân quả thường hữu ích hơn để xác định thứ tự.

## 12. Đo thời điểm và cửa sổ tác động

Với fault injection theo sự kiện, ghi ít nhất:

- Thời điểm sự kiện điều kiện được phát ra.
- Thời điểm bộ điều phối nhận sự kiện.
- Thời điểm trạng thái được xác minh.
- Thời điểm gửi lệnh tiêm lỗi.
- Thời điểm injector xác nhận áp dụng.
- Thời điểm lỗi thực sự quan sát được trên target.
- Thời điểm luồng tiếp tục.
- Thời điểm yêu cầu gỡ lỗi.
- Thời điểm cleanup được xác nhận.
- Thời điểm nghiệp vụ và SLI/SLO trở lại trạng thái đạt.

Các mốc này cho phép phân biệt độ trễ điều phối với độ trễ áp dụng lỗi và thời gian phục hồi của SUT. Khi đo RTO hoặc thời gian gián đoạn, phải định nghĩa điểm bắt đầu và điểm kết thúc theo tiêu chí dịch vụ. Không lấy thời điểm gửi lệnh làm thời điểm lỗi có hiệu lực nếu chưa có xác nhận.

Dùng UTC đồng bộ để đối chiếu nhiều máy và monotonic clock để đo elapsed time trong một tiến trình. Gắn run ID, scenario ID, transaction ID và fault ID vào sự kiện, log và trace.

## 13. Giới hạn phạm vi và bảo vệ môi trường

Fault injection có thể gây ảnh hưởng rộng nếu selector sai, rule không hết hạn hoặc công cụ mất điều khiển. Trước khi chạy:

- Chọn môi trường và dữ liệu thử phù hợp.
- Giới hạn target theo instance, request, tenant thử nghiệm hoặc luồng có định danh.
- Xác định điều kiện dừng khi lỗi vượt phạm vi, tỷ lệ lỗi tăng quá ngưỡng hoặc mất khả năng quan sát.
- Dùng one-shot, TTL hoặc lease để tránh fault tồn tại vô hạn.
- Chuẩn bị kill switch và đường cleanup độc lập.
- Ghi trạng thái môi trường trước và sau bài thử.
- Xác nhận không có traffic hoặc giao dịch ngoài phạm vi bị tác động.

Nếu thử trên hệ thống đang phục vụ, phải có quy trình vận hành được phê duyệt, phạm vi nhỏ và người chịu trách nhiệm theo dõi. Bài học này tập trung vào thiết kế kiểm thử; việc lựa chọn môi trường phải theo quyền hạn và quy trình của tổ chức.

Không để barrier giữ transaction hoặc lock quá lâu. Nếu worker chờ tại barrier vượt timeout, cần giải phóng theo hành vi an toàn và ghi nhận test aborted. Một barrier bị bỏ quên có thể gây nghẽn thật trong môi trường thử nghiệm.

## 14. Xử lý khi điểm kích hoạt không xuất hiện

Không phải mọi luồng đều tới được điểm tiêm lỗi. Có thể yêu cầu đầu vào không hợp lệ, phụ thuộc lỗi từ trước, trạng thái dữ liệu không phù hợp hoặc event bị mất.

Đặt timeout cho mỗi điều kiện chờ và phân biệt các kết quả:

- **PRECONDITION_NOT_MET:** điều kiện nghiệp vụ trước lỗi không đạt.
- **TRIGGER_TIMEOUT:** sự kiện dự kiến không xuất hiện trong thời hạn.
- **FAULT_NOT_CONFIRMED:** đã gửi yêu cầu nhưng không xác nhận được lỗi có hiệu lực.
- **FAULT_APPLIED_WRONG_SCOPE:** lỗi có hiệu lực nhưng không đúng target hoặc giao dịch.
- **WORKFLOW_ABORTED:** luồng dừng trước khi đạt trạng thái cuối.
- **CLEANUP_FAILED:** không xác nhận được lỗi đã gỡ.
- **COMPLETED:** kịch bản và mọi xác minh đã hoàn tất.

Không ghi nhận “SUT vượt qua fault” khi fault chưa được xác nhận. Nếu precondition không đạt, hãy lưu bằng chứng nguyên nhân và phân loại bài thử không đủ điều kiện. Sau khi sửa nguyên nhân, chạy lại với một run ID mới để không trộn dữ liệu của hai lần thử.

Nếu fault áp dụng sai giao dịch, dừng kịch bản, gỡ lỗi và xác định phạm vi tác động trước khi tiếp tục. Không cố diễn giải kết quả như thể fault đã xảy ra đúng điểm.

## 15. Thu thập bằng chứng và báo cáo kịch bản

Một gói bằng chứng cho fault theo luồng nghiệp vụ nên có:

- Mô tả luồng, sơ đồ trạng thái và điểm tiêm lỗi.
- Giả thuyết, precondition, điều kiện kích hoạt và tiêu chí chấp nhận.
- Run ID, scenario ID, transaction ID, correlation ID và fault ID.
- Phiên bản ứng dụng, cấu hình, dữ liệu thử và trạng thái phụ thuộc.
- Event timeline trước, trong và sau fault.
- Lệnh điều khiển, xác nhận fault effective và xác nhận cleanup.
- Log, metric, trace và trạng thái từng bước nghiệp vụ.
- Kết quả đối chiếu dữ liệu, idempotency, compensation và bất biến.
- Thời gian phục hồi và SLI/SLO sau khi gỡ lỗi.
- Các khoảng trống telemetry, timeout và giới hạn của phép thử.

Báo cáo nên trình bày riêng ba nhóm kết quả:

1. **Điều kiện kích hoạt:** luồng có đến đúng trạng thái và đúng giao dịch không?
2. **Tác động của fault:** lỗi có được áp dụng đúng target, đúng loại và đúng cửa sổ không?
3. **Kết quả nghiệp vụ:** giao dịch có kết thúc ở trạng thái hợp lệ, dữ liệu có nhất quán và dịch vụ có phục hồi không?

Cách tách này giúp xác định bài thử thất bại do precondition, bộ điều phối, fault injector hay SUT.

## 16. Checklist hoàn tất một kịch bản

- [ ] Luồng nghiệp vụ và các trạng thái chuyển tiếp đã được mô tả.
- [ ] Điểm tiêm lỗi gắn với một sự kiện hoặc barrier có thể quan sát.
- [ ] Precondition xác nhận đúng trạng thái và đúng transaction ID.
- [ ] Run ID, scenario ID, correlation ID và fault ID được liên kết.
- [ ] Fault rule có target, phạm vi, số lần hoặc TTL rõ ràng.
- [ ] Có xác nhận độc lập rằng fault đã có hiệu lực.
- [ ] Hành vi retry, rollback hoặc compensation có tiêu chí kiểm tra.
- [ ] Các bất biến nghiệp vụ và trạng thái dữ liệu cuối được đối chiếu.
- [ ] Có watchdog, kill switch và quy trình cleanup.
- [ ] Timeout và kết quả khi trigger không xuất hiện được định nghĩa.
- [ ] Dòng thời gian, log, metric, trace và bằng chứng dữ liệu được lưu.
- [ ] Kết luận chỉ dựa trên fault đã xác nhận và luồng đã đạt precondition.

Kích hoạt lỗi đúng thời điểm biến fault injection từ một thao tác ngẫu nhiên thành một phép thử có giả thuyết và có thể tái lập. Khi điểm lỗi được gắn với trạng thái nghiệp vụ, đúng giao dịch được nhận diện, cửa sổ tác động được xác nhận và kết quả cuối được đối chiếu theo bất biến, nhóm có thể chứng minh hệ thống xử lý được tình huống cụ thể nào và còn giới hạn nào cần kiểm tra tiếp.
