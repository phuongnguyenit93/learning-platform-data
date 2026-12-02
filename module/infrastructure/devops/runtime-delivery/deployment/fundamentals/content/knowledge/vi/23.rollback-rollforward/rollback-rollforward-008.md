# Khôi phục tác dụng phụ ngoài ứng dụng bằng hành động bù phù hợp

Một lần phát hành hoặc một quy trình nghiệp vụ có thể tác động đến nhiều hệ thống bên ngoài ứng dụng: cổng thanh toán, kho hàng, email/SMS provider, message broker, đối tác vận chuyển hoặc hệ thống kế toán. Khi một bước sau đó thất bại, việc đưa code về phiên bản trước không tự động đảo ngược những tác động đã xảy ra ở các hệ thống này. Một khoản thanh toán đã được capture, một kiện hàng đã được tạo vận đơn hoặc một email đã gửi đi vẫn tồn tại dù ứng dụng đã rollback.

Để khôi phục đúng, cần phân biệt rollback kỹ thuật với hành động bù nghiệp vụ. Rollback khôi phục phiên bản hoặc cấu hình của ứng dụng. Hành động bù (compensating action) tạo ra một thao tác mới nhằm đưa trạng thái nghiệp vụ về kết quả chấp nhận được sau khi một tác động trước đó đã xảy ra. Hành động bù không nhất thiết xóa lịch sử hoặc đảo ngược vật lý mọi việc; nó phải tuân theo quy tắc của hệ thống sở hữu dữ liệu và của nghiệp vụ.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này giúp đội triển khai chuẩn bị phương án khôi phục cho các side effect ngoài ứng dụng. Khi rollout, migration hoặc workflow đa dịch vụ gặp lỗi, nhóm cần biết tác động nào có thể hoàn tác, tác động nào phải bù, tác động nào không thể đảo ngược và cách xác minh trạng thái cuối cùng.

## 1. Rollback và compensation giải quyết hai vấn đề khác nhau

**Rollback** thường đưa ứng dụng, cấu hình hoặc tài nguyên triển khai về một phiên bản/trạng thái trước đó. Ví dụ: khôi phục image digest trước, revert commit cấu hình hoặc đưa traffic về phiên bản ổn định.

**Compensation** là hành động nghiệp vụ mới để xử lý tác động đã phát sinh. Ví dụ: hoàn tiền một khoản đã capture, giải phóng lượng hàng đã reserve hoặc gửi thông báo đính chính sau một thông báo sai.

Hai hành động có thể cần phối hợp:

1. Dừng rollout để ngăn phiên bản mới tạo thêm tác động.
2. Khôi phục code/config nếu phiên bản mới gây lỗi.
3. Đối chiếu các side effect đã xảy ra.
4. Thực hiện compensation phù hợp với từng hệ thống sở hữu tác động.
5. Xác minh trạng thái cuối cùng và ghi nhận kết quả.

Rollback ứng dụng không thay thế compensation. Ngược lại, compensation cũng không nhất thiết yêu cầu rollback code. Một workflow có thể tiếp tục chạy phiên bản mới sau khi đã bù một bước nghiệp vụ, hoặc phải roll-forward để sửa dữ liệu trong khi ứng dụng vẫn giữ phiên bản hiện tại.

## 2. Nhận diện side effect ngoài ứng dụng

Side effect là thay đổi có thể quan sát được bên ngoài phạm vi xử lý nội bộ của một request hoặc một transaction. Những tác động thường gặp:

| Hệ thống | Side effect | Hành động bù có thể có |
| --- | --- | --- |
| Payment provider | Authorize hoặc capture khoản tiền | Void authorization hoặc refund theo trạng thái giao dịch |
| Inventory service | Reserve hoặc giảm số lượng hàng | Release reservation hoặc tạo điều chỉnh tồn kho |
| Shipping provider | Tạo shipment/label | Hủy shipment nếu còn cho phép; nếu đã gửi thì quy trình trả hàng |
| Email/SMS provider | Gửi thông báo | Gửi thông báo đính chính; không thể thu hồi tin đã nhận |
| Message broker | Publish event | Publish event bù hoặc event sửa trạng thái |
| Partner API | Tạo yêu cầu ở hệ thống đối tác | Gọi API hủy/sửa theo hợp đồng đối tác |
| Accounting system | Ghi bút toán | Ghi bút toán đảo/điều chỉnh theo quy tắc kế toán |
| Access management | Cấp quyền hoặc credential | Thu hồi quyền hoặc credential, kiểm tra phiên đang hoạt động |

Không phải mọi side effect đều có thể đảo ngược. Một email đã gửi không thể được “xóa khỏi hộp thư” bằng rollback. Một kiện hàng đã rời kho có thể cần quy trình trả hàng thay vì hủy shipment. Compensation phải mô tả kết quả nghiệp vụ mong muốn, không chỉ gọi một API có tên cancel.

### Lập bản đồ tác động

Với mỗi bước có side effect, ghi lại:

- Hệ thống sở hữu trạng thái.
- Operation ID hoặc business ID.
- Thời điểm yêu cầu và thời điểm xác nhận.
- Trạng thái trước/sau nếu provider cung cấp.
- Tính đảo ngược và giới hạn thời gian.
- Hành động bù được hỗ trợ.
- Điều kiện không được bù tự động.
- Người hoặc nhóm chịu trách nhiệm khi compensation thất bại.

Bản đồ này cần được chuẩn bị trước khi triển khai hoặc vận hành workflow quan trọng. Khi sự cố xảy ra, đội trực không nên phải suy đoán hệ thống nào đã nhận yêu cầu.

## 3. Compensation trong quy trình nhiều dịch vụ

Trong hệ thống phân tán, một quy trình nghiệp vụ có thể gồm nhiều local transaction ở các dịch vụ khác nhau. Không có một database transaction duy nhất bao trùm payment provider, inventory service và shipping provider.

Một mô hình phổ biến là **Saga**. Saga chia quy trình thành các bước cục bộ; mỗi bước có thể có một hành động bù tương ứng. Nếu một bước thất bại, workflow thực hiện các compensation theo thứ tự được thiết kế để đưa nghiệp vụ về trạng thái chấp nhận được.

Ví dụ đặt hàng:

1. Tạo order ở trạng thái Pending.
2. Reserve hàng trong inventory.
3. Authorize thanh toán.
4. Tạo shipment.
5. Xác nhận order.

Nếu tạo shipment thất bại sau khi đã reserve hàng và authorize thanh toán, hệ thống có thể release reservation và void authorization. Order chuyển sang trạng thái Cancelled hoặc CompensationPending tùy kết quả. Việc hoàn tác không chỉ là xóa order record.

~~~mermaid
flowchart TD
    A["Tạo order Pending"] --> B["Reserve inventory"]
    B --> C["Authorize payment"]
    C --> D["Create shipment"]
    D --> E["Confirm order"]
    D -. "Thất bại" .-> F["Bắt đầu compensation"]
    F --> G["Void payment authorization"]
    G --> H["Release inventory reservation"]
    H --> I["Đánh dấu order Cancelled"]
    I --> J["Đối chiếu và ghi audit"]
~~~

Thứ tự compensation thường đi ngược thứ tự các bước đã hoàn tất, nhưng không phải lúc nào cũng chỉ là đảo ngược danh sách. Quy tắc nghiệp vụ, dependency và trạng thái thực tế của từng hệ thống quyết định thứ tự an toàn.

## 4. Orchestration và choreography

Saga có thể được điều phối theo hai cách chính:

**Orchestration:** một coordinator quản lý trạng thái workflow, gọi từng service và quyết định bước tiếp theo hoặc compensation. Cách này giúp nhìn rõ tiến độ, timeout và trạng thái toàn quy trình. Coordinator cần được thiết kế có khả năng lưu state bền vững và phục hồi sau lỗi.

**Choreography:** các service phát và nhận event, mỗi service tự thực hiện phần việc của mình. Cách này giảm phụ thuộc vào một coordinator trung tâm nhưng có thể khó theo dõi toàn bộ quy trình và thứ tự compensation khi nhiều event tương tác.

| Khía cạnh | Orchestration | Choreography |
| --- | --- | --- |
| Điều khiển luồng | Coordinator quyết định bước tiếp | Service phản ứng theo event |
| Quan sát tiến độ | Tập trung tại workflow state | Cần correlation và tổng hợp event |
| Phụ thuộc | Các participant phụ thuộc hợp đồng với coordinator | Các participant phụ thuộc event contract |
| Xử lý compensation | Coordinator có thể điều phối thứ tự | Mỗi participant cần quy tắc event bù |
| Phù hợp | Luồng có nhiều bước, điều kiện và quyết định rõ | Luồng event đơn giản, participant ít phụ thuộc |

Không có lựa chọn đúng cho mọi hệ thống. Luồng tài chính hoặc đơn hàng nhiều bước thường cần khả năng truy vết trạng thái rất rõ. Dù chọn mô hình nào, phải xác định owner của saga, correlation ID, trạng thái cuối và cách khôi phục khi event bị trễ hoặc lặp.

## 5. Thiết kế hành động bù theo nghiệp vụ

Một compensation cần có hợp đồng rõ ràng:

- **Operation gốc:** tác động nào đang được bù.
- **Điều kiện đủ:** trạng thái nào cho phép thực hiện compensation.
- **Kết quả mong muốn:** trạng thái nghiệp vụ sau khi bù.
- **Phạm vi:** đúng account, order, reservation hoặc transaction nào.
- **Tính lặp an toàn:** cách nhận diện request bù đã xử lý.
- **Giới hạn thời gian:** compensation có thể thực hiện đến khi nào.
- **Kết quả trung gian:** Pending, Accepted, Rejected, Completed hoặc ManualReview.
- **Bằng chứng:** mã giao dịch, provider response và audit event.
- **Ngoại lệ:** trường hợp không thể tự động bù hoặc cần người phê duyệt.

Không nên thiết kế compensation như một lệnh xóa dữ liệu chung chung. Với hệ thống tài chính, thường phải giữ bản ghi giao dịch ban đầu và ghi thêm giao dịch đảo/hoàn tiền. Với inventory, cần tham chiếu reservation cụ thể để không giải phóng nhầm lượng hàng đã được sử dụng bởi một order khác.

### Compensation không phải luôn là phép đảo toán học

Một hành động bù có thể không đưa hệ thống về đúng trạng thái vật lý ban đầu:

- Refund không xóa khoản capture; nó tạo giao dịch hoàn tiền mới.
- Hủy shipment trước khi lấy hàng khác với trả hàng sau khi giao.
- Gửi thông báo đính chính không xóa được email đầu tiên.
- Release reservation chỉ hợp lệ nếu hàng chưa được phân bổ cho một đơn khác.
- Thu hồi quyền không đảm bảo dữ liệu đã bị truy cập trước đó được thu hồi.

Vì vậy, cần xác định “trạng thái chấp nhận được” theo nghiệp vụ, không giả định compensation làm thời gian quay ngược.

## 6. Phân biệt authorize, capture, void và refund

Thanh toán là ví dụ rõ về compensation phụ thuộc trạng thái:

- **Authorize:** nhà cung cấp xác nhận có thể giữ khoản tiền; tiền có thể chưa được capture.
- **Capture:** yêu cầu thu tiền thực tế theo authorization.
- **Void:** hủy authorization khi giao dịch chưa được capture hoặc provider còn cho phép.
- **Refund:** hoàn lại một khoản đã capture theo chính sách và trạng thái provider.

Nếu một bước sau authorize thất bại, void có thể phù hợp hơn refund. Nếu đã capture, hệ thống thường cần refund thay vì gọi void. Một số provider có trạng thái trung gian hoặc giới hạn thời gian, do đó phải đọc trạng thái giao dịch authoritative trước khi chọn thao tác.

Không gọi refund chỉ vì client timeout sau capture. Provider có thể đã xử lý giao dịch và response bị mất; cần truy vấn transaction ID hoặc idempotency key để đối chiếu trước khi gửi thao tác mới.

## 7. Idempotency cho hành động gốc và hành động bù

Mạng có thể làm mất response dù hệ thống đích đã thực hiện request. Retry mù có thể tạo side effect trùng, ví dụ capture hai lần hoặc release inventory nhiều lần.

Mỗi operation nên có một định danh ổn định:

- Saga ID: định danh toàn quy trình nghiệp vụ.
- Step ID: định danh bước trong saga.
- Operation ID: định danh tác động ở hệ thống đích.
- Idempotency key: khóa để provider nhận diện lần gọi lặp.
- Correlation ID: liên kết log, trace và event giữa các dịch vụ.

Ví dụ:

~~~text
Saga-ID: order-saga-9032
Operation-ID: order-9032-payment-authorize
Idempotency-Key: order-9032-payment-authorize-v1
Correlation-ID: trace-7a81d2
~~~

Compensation cũng cần idempotency key riêng, gắn với operation gốc:

~~~text
Idempotency-Key: order-9032-payment-void-v1
Compensates-Operation: order-9032-payment-authorize
~~~

Server hoặc provider cần lưu kết quả theo key và định nghĩa thời hạn deduplication. Client phải dùng lại cùng key cho retry của cùng một thao tác, không tạo key mới mỗi lần timeout. Nếu provider không hỗ trợ idempotency, cần truy vấn trạng thái trước khi retry và có cơ chế reconciliation.

## 8. Xử lý timeout và kết quả không xác định

Timeout chỉ cho biết caller không nhận được kết quả trong thời hạn; nó không chứng minh hệ thống đích chưa thực hiện thao tác.

Ví dụ, payment provider đã authorize nhưng response bị mất. Nếu saga lập tức gửi yêu cầu authorize mới với key khác, có thể tạo hai authorization. Cách xử lý:

1. Ghi operation ở trạng thái OutcomeUnknown.
2. Dùng operation ID hoặc idempotency key truy vấn provider.
3. Nếu provider xác nhận đã authorize, ghi nhận thành công và tiếp tục workflow.
4. Nếu provider xác nhận chưa nhận hoặc chưa thực hiện, retry cùng key theo hợp đồng.
5. Nếu provider không thể xác định, giữ workflow ở trạng thái cần đối chiếu hoặc chuyển người xử lý.

Không nên bắt đầu compensation cho một tác động chưa biết có xảy ra hay không. Trước tiên phải xác định trạng thái thực tế, sau đó chọn hành động phù hợp.

## 9. Thứ tự compensation và dependency

Compensation thường đi theo thứ tự ngược với các bước đã hoàn tất để giải phóng dependency. Nhưng thứ tự cần được xác định theo quy tắc nghiệp vụ.

Ví dụ:

- Không release inventory nếu shipment đã được bàn giao cho hãng vận chuyển và hàng đã rời kho.
- Không void payment nếu giao dịch đã capture; cần refund.
- Không xóa order trước khi các dịch vụ downstream đã ghi nhận trạng thái hủy.
- Không gửi event OrderCancelled trước khi xác định order thực sự không thể tiếp tục.

Một số compensation có thể chạy song song nếu độc lập. Những bước có dependency phải chờ bước trước đạt trạng thái phù hợp. Workflow cần lưu dependency graph hoặc thứ tự bù rõ ràng, không chỉ chạy tất cả request bù đồng thời.

### Partial compensation

Có thể một compensation thành công trong khi compensation khác thất bại. Ví dụ payment đã void nhưng inventory release timeout. Khi đó saga chưa được xem là hoàn tất bù. Cần giữ trạng thái PartialCompensation hoặc CompensationPending, tiếp tục đối chiếu và retry bước còn lại.

Không được đánh dấu order Cancelled hoàn toàn nếu còn reservation hoặc giao dịch đang ở trạng thái chưa xác định mà nghiệp vụ yêu cầu phải giải quyết.

## 10. State machine cho compensation

Mỗi hành động bù nên có trạng thái riêng để tránh nhầm lẫn:

| Trạng thái | Ý nghĩa |
| --- | --- |
| NotRequired | Không cần bù vì tác động chưa xảy ra hoặc nghiệp vụ không yêu cầu |
| Pending | Đã lên kế hoạch nhưng chưa gửi request |
| Requested | Request bù đã được gửi |
| Accepted | Hệ thống đích đã nhận và chấp nhận xử lý |
| InProgress | Provider đang xử lý |
| Succeeded | Kết quả bù đã được xác minh |
| Failed | Provider trả lỗi xác định hoặc thao tác bị từ chối |
| OutcomeUnknown | Không biết thao tác đã được thực hiện hay chưa |
| ManualReview | Cần người có thẩm quyền quyết định |

Chỉ chuyển sang Succeeded khi có bằng chứng từ hệ thống sở hữu trạng thái. HTTP 202 hoặc response “accepted” thường chỉ xác nhận đã nhận yêu cầu, không nhất thiết chứng minh tiền đã hoàn hoặc hàng đã release.

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Requested
    Requested --> Accepted
    Accepted --> InProgress
    InProgress --> Succeeded
    Requested --> OutcomeUnknown
    InProgress --> OutcomeUnknown
    OutcomeUnknown --> InProgress: Reconcile confirms pending
    OutcomeUnknown --> Succeeded: Reconcile confirms completed
    OutcomeUnknown --> ManualReview
    Requested --> Failed
    InProgress --> Failed
    Failed --> Pending: Retry allowed
    Failed --> ManualReview
    Succeeded --> [*]
    ManualReview --> Pending: Approved retry
    ManualReview --> [*]: Resolved externally
~~~

Trạng thái saga tổng thể nên phản ánh các bước bù còn tồn tại. Có thể dùng Compensating, PartiallyCompensated, Compensated hoặc ManualInterventionRequired tùy mô hình. Không gộp tất cả thành Cancelled nếu các side effect chưa được giải quyết.

## 11. Retry, backoff và dead-letter handling

Compensation có thể thất bại tạm thời do rate limit, network, provider outage hoặc service unavailable. Retry cần:

- Phân loại transient và permanent error.
- Giới hạn số lần thử và tổng thời gian.
- Dùng exponential backoff và jitter.
- Giữ nguyên idempotency key cho cùng một operation.
- Theo dõi provider rate limit và retry-after.
- Không retry lỗi nghiệp vụ như giao dịch đã ở trạng thái không thể void.
- Đưa operation không thể tự xử lý vào hàng đợi hoặc trạng thái ManualReview.

Nếu hết retry, lưu đầy đủ operation ID, provider, request metadata đã redacted, response/error, attempt history và trạng thái cuối. Dead-letter queue (DLQ) hoặc reconciliation queue cần có owner và cảnh báo; không để compensation thất bại nằm im mà không ai xử lý.

## 12. Event bù và thứ tự event

Trong kiến trúc event-driven, một side effect có thể được phát tán qua event. Khi cần sửa trạng thái, hệ thống thường phát event mới thay vì xóa event cũ.

Ví dụ:

- OrderCreated
- InventoryReserved
- PaymentAuthorized
- OrderCancelled
- InventoryReservationReleased
- PaymentAuthorizationVoided

Consumer có thể nhận event trùng hoặc sai thứ tự. Vì vậy:

- Mỗi event có event ID duy nhất.
- Có aggregate ID hoặc saga ID.
- Có sequence/version hoặc causation ID khi cần.
- Consumer xử lý idempotent và lưu event đã xử lý.
- Consumer kiểm tra trạng thái hiện tại trước khi áp dụng event cũ.
- Event bù tham chiếu operation gốc mà nó điều chỉnh.

Không xóa event gốc khỏi lịch sử để làm như tác động chưa từng xảy ra. Event bù bổ sung sự thật mới và giúp audit toàn bộ chuỗi.

## 13. Bảo đảm nhất quán giữa ứng dụng và hệ thống ngoài

Ứng dụng có thể ghi trạng thái local nhưng thất bại trước khi publish event hoặc gọi provider. Transactional outbox là một mẫu thiết kế giúp lưu thay đổi nghiệp vụ và event cần phát trong cùng local database transaction; một publisher riêng gửi event sau đó.

Outbox giảm nguy cơ commit dữ liệu local nhưng mất event. Tuy nhiên, consumer vẫn có thể nhận event lặp, nên cần idempotency và inbox/deduplication ở phía nhận.

Với provider bên ngoài không tham gia transaction, không thể tạo atomic transaction thực sự giữa hai hệ thống. Cần thiết kế saga, trạng thái trung gian, timeout, reconciliation và compensation.

Không nên tuyên bố “exactly once” chỉ vì broker có cơ chế exactly-once trong một phạm vi nhất định. Tác động nghiệp vụ qua nhiều hệ thống vẫn cần operation ID và chống trùng ở ranh giới từng hệ thống.

## 14. Khi nào không nên compensation tự động?

Một số tình huống cần người có thẩm quyền hoặc quy trình nghiệp vụ riêng:

- Hàng đã được giao cho hãng vận chuyển hoặc khách hàng.
- Giao dịch tài chính có tranh chấp hoặc đang settlement.
- Dữ liệu đã được downstream sử dụng hoặc xuất báo cáo pháp lý.
- Quyền truy cập đã bị sử dụng để đọc hoặc tải dữ liệu.
- Thông báo đã đến người nhận và có thể cần thông tin đính chính.
- Compensation có thể gây tác động lớn hơn lỗi ban đầu.
- Provider không thể xác định trạng thái operation.

Trong các trường hợp này, tự động chạy lệnh bù có thể tạo thêm thiệt hại. Workflow nên chuyển sang ManualReview, khóa các hành động tiếp theo có nguy cơ và cung cấp bằng chứng cho người xử lý.

### Compensation có thể gây side effect mới

Refund có thể phát sinh phí; hủy vận chuyển có thể tạo phí hủy; gửi email đính chính có thể làm người dùng lo lắng; release inventory có thể ảnh hưởng đơn hàng khác nếu trạng thái không được kiểm tra. Mỗi compensation cần được đánh giá rủi ro như một thao tác nghiệp vụ riêng.

## 15. Ví dụ: order thất bại sau khi đã authorize payment

Một quy trình tạo đơn hàng gồm:

1. Order service tạo order Pending với ID O-9032.
2. Inventory service reserve hai sản phẩm.
3. Payment provider authorize khoản tiền.
4. Shipping provider từ chối tạo shipment vì địa chỉ không hợp lệ.

Workflow không thể hoàn tất. Hệ thống xử lý:

1. Dừng các bước tiếp theo và ghi saga ở trạng thái Compensating.
2. Kiểm tra shipment provider xác nhận chưa tạo shipment.
3. Truy vấn payment provider bằng transaction ID để xác nhận authorization còn hiệu lực và chưa capture.
4. Gửi void authorization với idempotency key gắn với order O-9032.
5. Đọc lại trạng thái payment để xác minh authorization đã void.
6. Gửi yêu cầu release đúng inventory reservation ID.
7. Đọc lại inventory để xác minh số lượng đã được giải phóng.
8. Chuyển order sang Cancelled với reason code và liên kết các operation bù.
9. Ghi audit, phát event OrderCancelled và thông báo phù hợp theo chính sách.

Nếu payment đã capture, workflow phải chọn refund theo chính sách thay vì void. Nếu inventory release timeout, order giữ trạng thái CompensationPending cho đến khi đối chiếu xong; không giả định hàng đã được trả lại.

Ví dụ cho thấy mỗi hệ thống có trạng thái và API riêng. Compensation cần dựa trên dữ liệu authoritative, không chỉ dựa vào kết quả của request trước.

## 16. Ví dụ execution record cho saga

~~~yaml
saga:
  id: order-saga-9032
  businessId: O-9032
  status: compensating
  failure:
    step: create-shipment
    reason: invalid-destination
  completedSteps:
    - create-order
    - reserve-inventory
    - authorize-payment
  compensations:
    - id: void-payment
      compensates: authorize-payment
      operationId: payment-void-O-9032
      status: succeeded
      evidenceRef: evidence/payment-void.json
    - id: release-inventory
      compensates: reserve-inventory
      operationId: inventory-release-O-9032
      status: outcome_unknown
      evidenceRef: evidence/inventory-release-attempt.json
  nextAction: reconcile-inventory-release
~~~

Ví dụ cho thấy payment đã được bù thành công nhưng inventory còn chưa xác định. Saga vẫn ở trạng thái compensating và nextAction là reconciliation. Không đánh dấu Compensated cho đến khi mọi compensation bắt buộc được xác minh hoặc có quyết định nghiệp vụ được ghi nhận.

Không lưu thông tin thẻ, token hoặc secret trong execution record. Chỉ lưu reference đến evidence đã được redacted và quyền truy cập được kiểm soát.

## 17. Audit và khả năng truy vết

Mỗi hành động gốc và hành động bù cần có audit record riêng:

- Saga ID và business ID.
- Step ID và operation ID.
- Hệ thống đích và provider transaction ID.
- Actor hoặc service identity.
- Idempotency key reference, không ghi secret.
- Thời điểm gửi, nhận và xác minh.
- Trạng thái trước/sau.
- Lý do thất bại và lý do compensation.
- Correlation ID, trace ID và release ID nếu liên quan.
- Approval hoặc manual decision.
- Evidence reference.

Audit log nên được bảo vệ khỏi sửa/xóa trái phép và không chứa dữ liệu nhạy cảm không cần thiết. Khi điều tra, đội vận hành phải dựng được chuỗi: tác động gốc nào đã xảy ra, ai/điều gì kích hoạt compensation, provider trả trạng thái gì và hệ thống đã xác minh kết quả cuối ra sao.

## 18. Kiểm thử compensation trước khi production

Không chỉ kiểm thử đường thành công. Cần mô phỏng lỗi tại từng ranh giới:

- Provider nhận request nhưng response timeout.
- Provider trả 5xx hoặc rate limit.
- Request bị gửi lặp.
- Event bị gửi lặp hoặc đến sai thứ tự.
- Compensation thất bại sau khi một compensation khác đã thành công.
- Workflow worker restart giữa lúc ghi state.
- Provider không hỗ trợ void/cancel ở trạng thái hiện tại.
- Hết thời hạn compensation.
- Người dùng hoặc hệ thống khác đã thay đổi đối tượng sau tác động gốc.
- DLQ hoặc reconciliation queue tích tụ.

Test nên xác nhận cả state machine, idempotency, thứ tự compensation, audit và cảnh báo. Với payment/shipping provider, dùng sandbox hoặc mock có hợp đồng tương ứng; không tạo giao dịch thật chỉ để thử rollback.

### Chaos và fault injection có kiểm soát

Có thể chủ động tạo timeout hoặc lỗi dependency trong môi trường thử nghiệm để kiểm tra recovery. Phạm vi, dữ liệu và provider phải được cô lập. Không inject lỗi vào giao dịch thật hoặc hệ thống đối tác production nếu chưa có quy trình và phê duyệt riêng.

## 19. Những sai lầm thường gặp

**Cho rằng rollback code sẽ đảo ngược giao dịch bên ngoài:** payment, shipment hoặc email đã xảy ra vẫn tồn tại. Cần compensation theo nghiệp vụ.

**Dùng một lệnh cancel cho mọi trạng thái:** payment authorize cần void, payment captured cần refund; shipment đã gửi có thể cần return.

**Compensate khi operation gốc còn outcome unknown:** có thể tạo tác động sai hoặc bù nhầm. Reconcile với hệ thống authoritative trước.

**Không dùng idempotency key cho compensation:** retry có thể tạo refund hoặc release lặp. Gắn operation ID và key ổn định.

**Chạy mọi compensation song song:** có thể vi phạm dependency và thứ tự nghiệp vụ. Thiết kế thứ tự hoặc dependency graph rõ ràng.

**Đánh dấu saga hoàn tất khi một compensation còn pending:** trạng thái tổng thể sẽ không phản ánh sự thật. Theo dõi partial compensation và manual review.

**Xóa record gốc để làm như chưa xảy ra:** mất audit và có thể vi phạm quy tắc kế toán. Ghi hành động điều chỉnh riêng.

**Không xử lý event trùng hoặc sai thứ tự:** consumer có thể áp dụng trạng thái cũ sau trạng thái bù. Dùng event ID, version và idempotent consumer.

**Không có owner cho DLQ:** compensation thất bại có thể tồn tại vô thời hạn. Cần alert, runbook và người chịu trách nhiệm.

**Tự động bù tác động không thể đảo ngược:** có thể gây thiệt hại lớn hơn. Chuyển ManualReview và yêu cầu quyết định nghiệp vụ.

## 20. Checklist khôi phục side effect ngoài ứng dụng

- [ ] Đã lập bản đồ mọi side effect và hệ thống sở hữu trạng thái.
- [ ] Mỗi tác động có operation ID, business ID và correlation ID.
- [ ] Phân biệt rollback ứng dụng với compensation nghiệp vụ.
- [ ] Mỗi compensation có điều kiện, kết quả mong muốn và giới hạn rõ.
- [ ] Compensation được chọn theo trạng thái authoritative của provider.
- [ ] Void, refund, cancel, release và correction được phân biệt đúng.
- [ ] Hành động gốc và hành động bù có idempotency key ổn định.
- [ ] Timeout được xử lý bằng outcome unknown và reconciliation.
- [ ] Thứ tự bù tuân thủ dependency và quy tắc nghiệp vụ.
- [ ] Partial compensation có trạng thái và người chịu trách nhiệm.
- [ ] Retry có backoff, giới hạn và phân loại lỗi.
- [ ] DLQ/reconciliation queue có alert, owner và runbook.
- [ ] Event bù tham chiếu event/operation gốc và consumer xử lý idempotent.
- [ ] Side effect không thể đảo ngược có quy trình manual review.
- [ ] Audit lưu actor, before/after, provider result và evidence.
- [ ] Compensation được kiểm thử trong sandbox với lỗi timeout, duplicate và partial failure.
- [ ] Trạng thái cuối được xác minh ở hệ thống sở hữu dữ liệu.

## Kết luận

Rollback khôi phục phiên bản hoặc cấu hình ứng dụng, còn compensation xử lý những tác động nghiệp vụ đã xảy ra ở hệ thống bên ngoài. Một compensation đúng phải dựa trên trạng thái authoritative, tuân thủ quy tắc nghiệp vụ, có operation ID và idempotency, được thực hiện theo dependency phù hợp và xác minh bằng evidence. Khi một bước bù thất bại hoặc trạng thái chưa rõ, workflow cần giữ trạng thái partial/unknown và chuyển sang reconciliation hoặc manual review. Cách tiếp cận này bảo toàn lịch sử, tránh lặp side effect và đưa hệ thống về trạng thái nghiệp vụ có thể chấp nhận được.
