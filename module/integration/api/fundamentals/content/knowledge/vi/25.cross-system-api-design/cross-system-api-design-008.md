# Bù trừ và khôi phục nghiệp vụ khi không có giao dịch chung giữa các hệ thống

Một khách hàng đặt hàng trực tuyến. **Order Service** ghi nhận đơn, **Inventory Service** giữ hàng, **Payment Service** gọi cổng thanh toán và **Shipping Service** tạo vận đơn. Nếu tất cả diễn ra trong một database và một transaction, hệ thống có thể commit hoặc rollback các thay đổi theo ranh giới giao dịch đó. Nhưng ở đây, mỗi hệ thống có database, quyền sở hữu và thời điểm phản hồi riêng. Khi Payment Service đã thu tiền còn Shipping Service lỗi, không có một lệnh **ROLLBACK** duy nhất làm mọi hệ thống trở về đúng trạng thái ban đầu.

Trong chương **Thiết kế API tại ranh giới nhiều hệ thống**, thuộc module **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, HTTP, định dạng dữ liệu tới bảo mật, lỗi, độ tin cậy và hiệu năng. Bài học này tập trung vào câu hỏi thiết kế: **Nếu một quy trình nghiệp vụ đi qua nhiều dịch vụ, phần trước đã thành công nhưng phần sau thất bại hoặc không rõ kết quả, làm thế nào để bù trừ, tiếp tục, đối soát và phục hồi an toàn?**

Mục tiêu không phải gắn một thư viện Saga vào hệ thống rồi coi mọi lỗi đã biến mất. Người thiết kế cần xác định **bất biến nghiệp vụ**, **điểm commit cục bộ**, **hành động nào có thể đảo ngược**, **hành động bù trừ có thể thất bại**, **điều kiện retry**, **bằng chứng hoàn tất** và **trạng thái mà client phải nhìn thấy**.

## 1. Vì sao không có giao dịch chung là một bài toán nghiệp vụ?

Hãy xét một quy trình checkout:

~~~mermaid
flowchart LR
    C[Client] --> O[Order Service]
    O --> I[Inventory Service]
    O --> P[Payment Service]
    O --> S[Shipping Service]
    O --> OD[(Order DB)]
    I --> ID[(Inventory DB)]
    P --> PD[(Payment DB / Provider)]
    S --> SD[(Shipping DB / Carrier)]
~~~

Giả sử:

1. Order Service tạo đơn **ord_901** ở trạng thái **pending** trong Order DB.
2. Inventory Service giữ hai sản phẩm **sku_101**, tạo reservation **res_901**.
3. Payment Service xác nhận khoản thanh toán **pay_901**.
4. Shipping Service tạo vận đơn; bước này thất bại.

Hai hệ thống đầu đã có những tác động bền vững. Một HTTP **500** ở bước tạo vận đơn **không xóa reservation** và **không hoàn lại tiền**. Trả ngay **“Đơn hàng thất bại”** cho client mà không xử lý phần đã xảy ra có thể khiến khách hàng bị thu tiền nhưng không có đơn hoàn tất; thậm chí retry bừa có thể tạo vận đơn hoặc khoản thu trùng.

### 1.1. Phân biệt các phạm vi giao dịch

| Phạm vi | Cơ chế có thể có | Điều cơ chế **không** tự bảo đảm |
| --- | --- | --- |
| **Một transaction trong Order DB** | ACID commit/rollback của các bản ghi thuộc cùng database transaction | Không rollback được Payment Provider |
| **Một transaction trong Inventory DB** | Cập nhật số lượng/reservation nguyên tử cục bộ | Không tự xác nhận đơn trong Order DB |
| **HTTP call từ Order sang Payment** | Request, timeout, HTTP response, idempotency theo contract | Không có commit nguyên tử chung với DB của caller |
| **Thông điệp qua broker** | Producer publish và consumer xử lý theo delivery semantics | Không tự đồng bộ commit tất cả database của producer/consumer |
| **Workflow đa hệ thống** | Chuỗi local transaction, lệnh bù trừ, trạng thái điều phối, đối soát | Không có tính nguyên tử toàn cục trừ khi có giao thức và hạ tầng chuyên biệt bảo đảm |

**Transaction cục bộ thành công** và **workflow nghiệp vụ thành công** là hai mệnh đề khác nhau. Tương tự, một bước HTTP trả **200/201/202** chỉ xác nhận điều được quy định ở bước đó; nó không có nghĩa tất cả bước còn lại đã thành công.

### 1.2. Từ ACID sang bất biến và tính nhất quán cuối cùng

Không có transaction chung không đồng nghĩa chấp nhận dữ liệu tùy tiện. Hệ thống vẫn cần các **bất biến** quan trọng:

- Một đơn có hiệu lực không được **thu tiền quá số tiền đã được chấp thuận**.
- Một reservation không được vượt quá số lượng còn có thể bán theo chính sách tồn kho.
- Với cùng ý định thanh toán, retry không được tạo **hai khoản thu thực tế**.
- Đơn không được báo **completed** nếu điều kiện giao hàng/thanh toán bắt buộc chưa được xác minh.
- Mọi khoản tiền đã thu nhưng đơn không thể thực hiện phải được **hoàn, đối soát hoặc chuyển quy trình xử lý ngoại lệ** theo nghiệp vụ.
- Không được điều chỉnh dữ liệu của tenant hoặc khách hàng khác trong khi bù trừ.

Các bất biến này có thể được bảo vệ bằng **local transaction**, unique constraint, idempotency, state machine, reservation, đối soát và quy trình bù trừ. Trong khoảng trung gian, các hệ thống có thể đang ở các trạng thái khác nhau; điều cần có là **trạng thái được mô tả rõ, có đường tiến triển và không vi phạm bất biến an toàn**.

### 1.3. “Không dùng giao dịch chung” không có nghĩa mọi hệ thống đều giống nhau

Cơ chế giao dịch phân tán như two-phase commit có thể tồn tại trong một số môi trường, nhưng yêu cầu các bên tham gia hỗ trợ giao thức, có chi phí phối hợp, blocking/availability tradeoff và giới hạn vận hành riêng. Payment Provider, dịch vụ SaaS hoặc API đối tác thường **không** cho caller gộp thay đổi của họ vào cùng transaction database.

Khi không có khả năng commit nguyên tử toàn cục đáng tin cậy, một giải pháp thường dùng là phối hợp **các giao dịch cục bộ** với **hành động khôi phục/bù trừ**. Không hứa có atomicity toàn cục nếu kiến trúc thực tế chỉ có eventual consistency và các bước bù trừ.

## 2. Bù trừ không phải “undo” kỹ thuật

**Compensation** là một hành động nghiệp vụ mới nhằm xử lý tác động của bước đã commit trước đó. Nó có thể làm thay đổi trạng thái sang một trạng thái chấp nhận được, **nhưng không xóa lịch sử và không bảo đảm khôi phục chính xác thế giới như trước**.

Ví dụ một khoản thanh toán đã capture:

~~~text
T0: Chưa có khoản thu
T1: Capture 500.000 VND -> SUCCESS
T2: Tạo vận đơn -> FAILED
T3: Gửi refund 500.000 VND -> PENDING
T4: Refund được xác nhận -> SUCCEEDED
~~~

Hành động **refund** tại T3/T4 không phải lệnh rollback của capture T1. Hệ thống thanh toán, sổ cái, phí, thời gian ngân hàng xử lý và bản ghi audit vẫn có thể ghi nhận **cả khoản thu và khoản hoàn**. Nếu refund thất bại, nghĩa vụ cần xử lý **vẫn còn tồn tại**.

### 2.1. Chia hành động theo khả năng đảo ngược

| Hành động ban đầu | Cách khôi phục có thể có | Điều cần thận trọng |
| --- | --- | --- |
| Giữ tồn kho có thời hạn | **Release reservation** | Không release nhầm reservation đã commit/giao hàng; tránh giải phóng hai lần |
| Authorization thanh toán chưa capture | **Void/cancel authorization** nếu provider hỗ trợ | Authorization có thể hết hạn hoặc đã được capture ở thời điểm khác |
| Capture tiền đã hoàn tất | **Refund** có kiểm soát | Refund có thể chậm, lỗi hoặc không hoàn phí; cần đối soát |
| Tạo đơn draft | Mark **cancelled** hoặc **compensation_pending** | Không xóa audit, không báo cancelled khi tiền chưa xử lý xong |
| Tạo vận đơn chưa giao carrier | Cancel label/shipment nếu được phép | Một số bước không hủy được sau khi hàng đã bàn giao |
| Gửi email/thông báo | Gửi thông báo đính chính | Không thể “thu hồi” thông tin người nhận đã đọc |
| Gửi hàng vật lý | Return/recall hoặc hỗ trợ khách hàng | Không thể rollback trạng thái thế giới vật lý tức thời |
| Cấp quyền hoặc voucher | Thu hồi/quy đổi hoặc tạo adjustment | Quyền/voucher có thể đã được sử dụng |

**Tên “compensate” không bảo đảm thao tác làm mọi thứ biến mất.** Trước khi viết workflow, phải phân loại rõ mỗi hành động: hoàn nguyên được, chỉ bù trừ về kinh tế, không thể đảo ngược, hoặc yêu cầu xử lý thủ công.

### 2.2. Forward action, compensation và điều kiện tiền đề

Một bảng thiết kế thực tế nên có:

| Bước | Forward action | Điều kiện thành công | Compensation | Điều kiện có thể bù trừ |
| --- | --- | --- | --- | --- |
| A | Create draft order | Order ID được lưu bền | Cancel draft | Chưa có nghĩa vụ khác chưa xử lý |
| B | Reserve stock | Reservation ID, trạng thái held | Release stock | Reservation còn held, chưa consumed |
| C | Authorize payment | Provider authorization ID | Void authorization | Chưa capture/settle theo chính sách |
| D | Capture payment | Capture ID và xác nhận có thẩm quyền | Refund | Có capture hợp lệ và hoàn được theo policy |
| E | Create shipment | Shipment ID được xác nhận | Cancel shipment | Shipment chưa bàn giao/không bị carrier từ chối hủy |

**Điều kiện tiền đề của compensation là một phần contract.** Nếu release reservation trong khi đơn đã được đóng gói và trừ tồn kho thực, thao tác có thể phá bất biến tồn kho. Nếu refund tiền mà không đối chiếu capture ID, có thể hoàn nhầm hoặc vượt số được hoàn.

### 2.3. Bù trừ thường theo thứ tự ngược, nhưng không phải máy móc

Giả sử các bước A → B → C đã commit, D thất bại. Có thể bù trừ **C → B → A**, tức là hủy authorization trước, trả hàng về khả dụng rồi hủy đơn. Đây là cách giảm phụ thuộc khi hậu quả của bước sau dựa vào bước trước.

Nhưng nếu có ràng buộc riêng như **phải chờ xác nhận hoàn tiền trước khi hủy reservation**, hoặc shipment đã được giao cho carrier, thứ tự và điều kiện cần khác. **Đừng gọi compensation ngược theo thứ tự chỉ vì một sơ đồ Saga mẫu**; hãy xác minh bất biến và tính khả thi của từng bước.

### 2.4. Không “rollback” cả những thành công đã có quyền tồn tại

Một đơn gồm nhiều shipment có thể đã giao thành công một phần và chỉ một shipment thất bại. Có hai mô hình nghiệp vụ khác nhau:

- **All-or-nothing checkout:** Nếu một phần không thể thực hiện, toàn ý định phải được bù trừ theo hợp đồng.
- **Partial fulfillment:** Những shipment thành công vẫn được giữ; phần còn lại bị hủy/hoàn tiền tương ứng.

Không thể chỉ nhìn HTTP **500** rồi tự chọn “hoàn lại toàn bộ đơn”. Tài liệu API phải công bố có hỗ trợ **partial success**, mức bù trừ, cách tính số tiền và trạng thái cuối theo từng item hay không.

## 3. Saga: phối hợp các local transaction thành một quy trình

**Saga** là một cách tổ chức workflow qua nhiều local transaction; mỗi bước có trạng thái riêng và có thể được gắn với hành động bù trừ khi cần. Saga không phải một distributed database transaction tự động cung cấp atomic commit trên mọi dịch vụ.

~~~mermaid
flowchart LR
    A[Order: create pending] --> B[Inventory: reserve]
    B --> C[Payment: authorize/capture]
    C --> D[Shipping: create]
    D --> E[Order: confirmed]
    C -. nếu bước sau không thể tiếp tục .-> R[Compensation workflow]
    R --> R1[Refund/void nếu cần]
    R1 --> R2[Release inventory]
    R2 --> R3[Mark order cancelled / recovery]
~~~

Không phải mọi hệ thống đều cần đủ bốn bước trên hoặc theo đúng thứ tự. Ví dụ **capture sau khi shipment được chấp thuận** có thể giảm rủi ro phải refund; ngược lại, giữ hàng lâu trước khi thanh toán có thể làm hao hụt tồn kho có thể bán. Lựa chọn thứ tự là **quyết định nghiệp vụ có đánh đổi**, không chỉ quyết định kỹ thuật.

### 3.1. Hai hình thức phối hợp Saga

| Tiêu chí | **Orchestration** | **Choreography** |
| --- | --- | --- |
| Cơ chế | Một coordinator/process manager điều hành bước tiếp theo | Các service phản ứng theo event và tự quyết định hành động liên quan |
| Nơi biết toàn cảnh | Coordinator giữ saga state và các transition | Phân tán giữa các service, cần correlation và quan sát tốt |
| Phù hợp | Workflow nhiều bước, điều kiện phức tạp, cần bù trừ có thứ tự và audit | Sự kiện domain đơn giản, các bên ít ràng buộc chéo |
| Rủi ro | Coordinator thành điểm tập trung cần bền vững và phục hồi | Khó lần theo trạng thái toàn cục, coupling ẩn, event loop/cycle |
| Compensation | Coordinator phát lệnh bù trừ theo state | Các service phát/nhận event bù trừ và phải điều phối quy tắc |
| Khả năng mở rộng | Dễ thấy luồng nhưng cần thiết kế throughput/coordinator HA | Giảm điều phối trung tâm nhưng tăng độ phức tạp phân tán |

Hai hướng có thể kết hợp. Ví dụ một **Checkout Orchestrator** điều phối reserve/capture/ship, trong khi các service phát domain event thông báo trạng thái của chúng. Điều quan trọng là có **một nguồn trạng thái đáng tin** cho việc workflow cần làm tiếp và **không có hai coordinator cùng điều khiển một saga mà không có rào chống race**.

### 3.2. Ví dụ orchestration từng bước

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Checkout Orchestrator
    participant I as Inventory
    participant P as Payment
    participant S as Shipping
    C->>O: POST checkout (Idempotency-Key K)
    O-->>C: 202 + operation_id op_901
    O->>I: Reserve(saga_id, step_id)
    I-->>O: Reserved res_901
    O->>P: Capture(saga_id, step_id)
    P-->>O: Captured pay_901
    O->>S: Create shipment
    S-->>O: Definitive failure
    O->>P: Refund(pay_901, compensation_key)
    P-->>O: Refund pending
    O->>I: Release(res_901)
    I-->>O: Released
    Note over O: Saga RECOVERY_PENDING until refund verified
    C->>O: GET /operations/op_901
    O-->>C: 200 + recovery_pending
~~~

Sơ đồ chỉ minh họa một trường hợp **Shipping trả thất bại được xác minh là không tạo shipment**. Nếu request Shipping **timeout và chưa rõ kết quả**, orchestrator **không được ngay lập tức giả định chưa có vận đơn**: cần kiểm tra shipment theo reference/idempotency key hoặc dùng bước reconcile trước khi tạo lệnh bù trừ tiếp.

### 3.3. Ví dụ choreography

~~~text
OrderCreated
  -> Inventory service: Reserve
  -> InventoryReserved
  -> Payment service: Capture
  -> PaymentCaptured
  -> Shipping service: Create
  -> ShipmentCreationFailed
  -> Payment service: Refund
  -> Inventory service: Release
  -> Order service: Mark recovery outcome
~~~

Một event phải mang **event_id, saga/correlation ID, aggregate ID, tenant context đáng tin và schema/version**, kèm quy tắc dedup. Cần cẩn trọng với event đến **trùng, trễ hoặc sai thứ tự**. Nếu mỗi service tự phát lệnh bù trừ mà không thống nhất state machine, có thể xuất hiện **hai refund** hoặc release reservation khi một nhánh khác đã confirm.

## 4. State machine: thiết kế rõ “đang làm”, “chưa rõ” và “đang khôi phục”

Điểm yếu của nhiều workflow là chỉ có hai trạng thái **SUCCESS/FAILED**, trong khi thực tế giữa hai trạng thái này có nhiều bước đã commit, chưa nhận phản hồi hoặc đang bù trừ. Một state machine rõ ràng giúp tránh việc đánh dấu đơn **failed** khi tiền vẫn đang bị giữ hoặc giao vận vẫn có thể hoàn tất.

### 4.1. Phân biệt trạng thái của Saga và trạng thái của từng bước

Một Saga có thể có:

| Trạng thái Saga | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| **ACCEPTED** | Đã ghi nhận bền vững một intent hợp lệ | Bắt đầu bước nghiệp vụ |
| **RUNNING** | Đang thực hiện forward actions | Đánh giá bước và điều kiện chuyển tiếp |
| **WAITING_EXTERNAL** | Đang chờ kết quả từ bên ngoài | Poll/callback/reconciliation theo deadline |
| **OUTCOME_UNKNOWN** | Một lệnh có thể đã commit nhưng chưa có bằng chứng cuối | Không phát lệnh đối nghịch tùy tiện; tra cứu theo reference |
| **COMPENSATING** | Đã quyết định dừng đường forward và thực hiện bù trừ | Chạy từng compensation đủ điều kiện |
| **RECOVERY_PENDING** | Một bù trừ đã nhận nhưng chưa xác nhận hoàn tất | Retry/reconcile với ngân sách và lịch theo dõi |
| **MANUAL_REVIEW** | Không thể tự khôi phục an toàn | Giao ca vận hành với bằng chứng và thẩm quyền |
| **SUCCEEDED** | Tất cả điều kiện thành công của quy trình đã đạt | Cung cấp kết quả có thẩm quyền |
| **CANCELLED_COMPENSATED** | Dừng quy trình và các nghĩa vụ bắt buộc đã được xử lý xong | Ghi nhận trạng thái cuối và audit |

Đây là **bộ trạng thái minh họa**; hệ thống thật có thể có tên khác hoặc chia nhỏ hơn. Đặc biệt, **MANUAL_REVIEW** không nên được xem là “đã hủy thành công” nếu còn nghĩa vụ hoàn tiền hoặc giải phóng hàng.

Trạng thái từng bước cần độc lập:

~~~json
{
  "saga_id": "saga_901",
  "status": "RECOVERY_PENDING",
  "steps": [
    {
      "name": "inventory.reserve",
      "state": "SUCCEEDED",
      "resource_id": "res_901"
    },
    {
      "name": "payment.capture",
      "state": "SUCCEEDED",
      "resource_id": "pay_901"
    },
    {
      "name": "shipping.create",
      "state": "FAILED_DEFINITIVE"
    },
    {
      "name": "payment.refund",
      "state": "PENDING",
      "resource_id": "refund_901"
    },
    {
      "name": "inventory.release",
      "state": "SUCCEEDED"
    }
  ]
}
~~~

JSON trên minh họa **trạng thái nội bộ/được lọc theo quyền**, không phải response mặc định công khai toàn bộ chi tiết payment và hạ tầng. Trạng thái Saga **RECOVERY_PENDING** thể hiện chính xác rằng release đã xong nhưng refund chưa có bằng chứng cuối.

### 4.2. Không chuyển trạng thái chỉ dựa vào HTTP status

Ví dụ Payment Service gọi provider và nhận:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "payment_id": "pay_901",
  "status": "processing"
}
~~~

**202** cho biết yêu cầu đã được tiếp nhận để xử lý theo hợp đồng, không xác nhận tiền đã được capture. Nếu Orchestrator chuyển ngay Saga sang **payment.captured**, hệ thống có thể tạo shipment khi chưa có khoản thanh toán hợp lệ. Phải chờ **payment status cuối có thẩm quyền** hoặc callback/event được xác minh và đối soát.

Tương tự, một **HTTP 200** của **GET /payments/pay_901** có thể chứa **status: failed**, vì 200 chỉ xác nhận request tra cứu thành công. Điều cần quan sát là cả **transport outcome** và **business outcome**.

### 4.3. Sơ đồ vòng đời khôi phục

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> RUNNING
    RUNNING --> WAITING_EXTERNAL: Đã phát lệnh, đang chờ
    WAITING_EXTERNAL --> RUNNING: Có kết quả hợp lệ để tiếp tục
    WAITING_EXTERNAL --> OUTCOME_UNKNOWN: Quá hạn nhưng chưa biết kết quả
    OUTCOME_UNKNOWN --> RUNNING: Xác minh bước đã hoàn tất
    OUTCOME_UNKNOWN --> COMPENSATING: Xác minh không thể tiếp tục
    RUNNING --> COMPENSATING: Thất bại đã xác định
    RUNNING --> SUCCEEDED: Đủ điều kiện hoàn tất
    COMPENSATING --> RECOVERY_PENDING: Bù trừ còn pending
    RECOVERY_PENDING --> CANCELLED_COMPENSATED: Đã xác nhận mọi nghĩa vụ
    RECOVERY_PENDING --> MANUAL_REVIEW: Không tự khôi phục được
    COMPENSATING --> CANCELLED_COMPENSATED: Bù trừ xong
    SUCCEEDED --> [*]
    CANCELLED_COMPENSATED --> [*]
~~~

State machine minh họa một nhánh phổ biến, **không bao phủ mọi chuyển tiếp**. Ví dụ từ MANUAL_REVIEW có thể quay lại RECOVERY_PENDING khi nhân viên được ủy quyền khởi động đối soát. Trạng thái **SUCCEEDED** không đồng nghĩa hết mọi nghĩa vụ hậu giao dịch (đổi trả, chargeback hoặc bảo hành).

### 4.4. Mọi transition nên có bằng chứng và điều kiện

Một transition đáng tin cậy nên chỉ xảy ra khi có:

- **Saga ID** và **step ID** xác định duy nhất.
- Trạng thái trước hợp lệ, được so khớp có điều kiện để không có hai worker cùng chuyển tiếp.
- Bằng chứng bước hoàn tất: response có giá trị cuối, event được xác minh hoặc kết quả tra cứu có thẩm quyền.
- Tác dụng phụ đã được ghi nhận và thông điệp cần phát tiếp theo đã được lưu đủ bền vững.
- Quyền và tenant phù hợp với nghiệp vụ đang được thực hiện.
- Dấu vết thời gian, attempt, nguyên nhân lỗi và event correlation phục vụ đối soát.

**Không dùng một boolean “payment_done=true” không có reference/nguồn bằng chứng** để quyết định hoàn tiền.

## 5. Contract API cho một Saga bất đồng bộ

Client không nên phải kết nối trực tiếp với từng service hoặc hiểu database internal step. API có thể cung cấp một giao diện rõ để **gửi intent, tra cứu operation và nhận kết quả cuối**.

### 5.1. Gửi intent checkout

~~~http
POST /v1/checkouts HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-client42-901

{
  "order_id": "ord_901",
  "payment_method_id": "pm_test_901",
  "shipping_address_id": "addr_901"
}
~~~

Giả định trước: caller có quyền checkout đơn **ord_901** trong tenant đã xác thực; order ở trạng thái có thể checkout; server tự xác minh giá, tồn kho và tổng tiền có thẩm quyền. **Đừng nhận một amount do client tự khai rồi cho phép thu tiền tùy ý**.

### 5.2. Trả 202 sau khi intent được ghi bền

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Retry-After: 3
Cache-Control: no-store

{
  "operation_id": "op_901",
  "order_id": "ord_901",
  "status": "accepted",
  "submitted_at": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v1/operations/op_901",
    "order": "/v1/orders/ord_901"
  }
}
~~~

Ví dụ này giả định hệ thống **đã ghi intent/operation bền vững** trước khi trả 202. Đây là cam kết ứng dụng cần triển khai, **không phải tính năng mà HTTP 202 tự động bảo đảm**. Response 202 không có nghĩa thanh toán và vận chuyển đã hoàn tất.

Nếu idempotency key đã được sử dụng cho **cùng intent và cùng phạm vi caller**, API có thể trả lại cùng operation/result theo chính sách. Nếu key trùng nhưng body hoặc ý định khác, phải công bố lỗi như **409 Conflict**, không ghi đè operation cũ.

### 5.3. Tra cứu kết quả, kể cả khi bù trừ

~~~http
GET /v1/operations/op_901 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operation_id": "op_901",
  "order_id": "ord_901",
  "status": "recovery_pending",
  "phase": "refund_processing",
  "updated_at": "2026-11-27T08:02:00Z",
  "retry_after_seconds": 10,
  "message": "Đơn không thể tiếp tục và hệ thống đang xác minh việc hoàn tiền."
}
~~~

**200** ở đây là thành công khi **tra cứu operation**, không phải checkout thành công. Client không nên hiển thị “đơn đã hủy và hoàn tiền xong” khi **status: recovery_pending**.

Một kết quả cuối có thể:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_901",
  "order_id": "ord_901",
  "status": "cancelled_compensated",
  "completed_at": "2026-11-27T08:07:00Z",
  "outcome": {
    "order_status": "cancelled",
    "inventory_reservation": "released",
    "payment_refund": "succeeded"
  }
}
~~~

Đây là kết quả giả định **đã xác minh hoàn tiền thành công theo cơ chế provider**. Với một số phương thức thanh toán, “refund succeeded” tại hệ thống provider có thể chưa đồng nghĩa tiền đã về tài khoản khách hàng tại cùng thời điểm; tài liệu cần dùng **đúng định nghĩa outcome và thời hạn thanh toán thực tế**.

### 5.4. Những response lỗi cần được phân biệt

| Tình huống | HTTP status có thể dùng | Hành vi caller nên có |
| --- | --- | --- |
| Request thiếu trường/JSON sai | 400 | Sửa cú pháp hoặc định dạng |
| Ý định đúng cú pháp nhưng vi phạm validation | 422 | Sửa input, không retry nguyên dạng |
| Thiếu authentication | 401 kèm challenge phù hợp | Xác thực lại |
| Không có quyền với order/operation | 403 hoặc 404 theo policy | Không thử đoán ID; yêu cầu quyền |
| Order đang checkout bởi intent khác | 409 | Tra cứu trạng thái hiện tại; không tạo payment trùng |
| Idempotency key trùng khác intent | 409 theo contract ví dụ | Tạo key mới cho ý định nghiệp vụ thực sự khác |
| Hết quota hoặc request quá dày | 429 | Tôn trọng Retry-After/backoff |
| Hệ thống không thể nhận intent bền vững | 503 | Không giả định đã hoặc chưa commit chỉ từ timeout |
| GET operation trả failed/recovery_pending | 200 với business status riêng | Đọc mã/trạng thái; xử lý theo workflow |

HTTP status là một lớp của contract. **Business state** và **error code** là lớp khác; không gộp chúng vào một phép kiểm tra “status nằm trong 2xx”.

### 5.5. Hợp đồng retry và retention là bắt buộc

Tài liệu của một API có Saga nên công bố:

- **Idempotency-Key** được yêu cầu hay tùy chọn; phạm vi theo client/tenant/operation.
- Cùng key và cùng payload được xử lý thế nào; cùng key nhưng payload khác bị từ chối ra sao.
- Khoảng thời gian giữ idempotency record, cách đối chiếu sau khi hết hạn.
- Operation ID được lưu bao lâu, trạng thái cuối tồn tại bao lâu và lỗi khi hết thời hạn tra cứu.
- Client nên poll với tần suất, deadline và backoff thế nào.
- Khi có timeout/mất response sau POST, client tra cứu hoặc retry ra sao để không tạo intent mới.
- Cơ chế thông báo kết quả cuối nếu có webhook; webhook lặp/trễ được xử lý ra sao.
- Hệ thống có thể trả **manual_review/recovery_pending** trong bao lâu và kênh hỗ trợ/đối soát nào được cung cấp.

### 5.6. Không trả trạng thái nội bộ nhạy cảm cho mọi caller

Operation status thường chứa payment reference, địa chỉ nhận hàng và logic provider. Chỉ trả trường cần thiết theo **role và tenant**. Nếu dùng một operation URL dễ đoán như **/v1/operations/op_901**, server vẫn phải **authorization mỗi lần GET**; ID không phải credential. Với shared cache, response chứa trạng thái giao dịch riêng thường nên áp dụng **no-store** hoặc chính sách bảo vệ được kiểm chứng.

## 6. Timeout và kết quả chưa rõ: vấn đề quan trọng hơn “thử lại”

Trong hệ thống phân tán, caller có thể không phân biệt được:

~~~text
Case A: Request chưa đến Payment Provider.
Case B: Provider nhận request nhưng chưa xử lý.
Case C: Provider đã capture, response mất trên mạng.
Case D: Provider trả lỗi sau khi một side effect đã xảy ra một phần.
Case E: Request được nhận nhưng kết quả cuối đến qua webhook sau timeout.
~~~

Một **HTTP timeout, 502, 503 hoặc 504** không tự nói Case A đã xảy ra. Nếu server “thử capture lần nữa” bằng request ID mới, có nguy cơ thu trùng. Nếu server “refund ngay” khi capture còn chưa rõ, có thể hoàn sai hoặc tạo yêu cầu không có giao dịch gốc.

### 6.1. Trường hợp capture đã commit nhưng response mất

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant P as Payment Service / Provider
    participant L as Ledger
    O->>P: Capture(pay-intent-901, key capture-901)
    P->>L: Commit charge pay_901
    L-->>P: COMMIT thành công
    Note over P,O: Response bị mất hoặc kết nối timeout
    O--xP: Timeout, outcome UNKNOWN
    O->>P: Query by key / payment reference
    P-->>O: pay_901 CAPTURED
    O->>O: Ghi kết quả đã xác minh, quyết định bước tiếp
~~~

Ở đây hành động đúng là **truy vấn kết quả theo reference/idempotency key được provider hỗ trợ**, đối chiếu webhook/ledger rồi mới quyết định. Không mặc định gửi refund khi chưa biết capture xảy ra hay chưa.

### 6.2. “At-least-once” và idempotency không đồng nghĩa exactly-once

Khi request hoặc message có thể được gửi lại, hệ thống thường đạt **at-least-once delivery** hoặc retry có giới hạn. Để tránh tác dụng phụ trùng, cần **idempotency ở bên thực hiện side effect**:

~~~text
Caller:      gửi capture với stable intent key
Provider:    kiểm tra key trong scope phù hợp
Provider:    atomically liên kết key với một kết quả/operation
Caller:      retry cùng key khi outcome chưa rõ
Provider:    trả kết quả cùng ý định, không capture thêm
~~~

Điều này đòi hỏi provider thực sự hỗ trợ contract idempotency và lưu key đủ lâu. Chỉ gửi header **Idempotency-Key** không chứng minh đã có exactly-once effect; nếu bên nhận không thực thi hoặc key hết hạn, retry vẫn có nguy cơ tạo side effect mới.

### 6.3. Một bảng quyết định khi mất kết quả

| Bằng chứng hiện có | Không nên làm | Hành động an toàn hơn |
| --- | --- | --- |
| Timeout, không có response, không có payment ID | Gửi capture mới với key khác | Dùng reference/key cũ để query hoặc retry đúng contract |
| Provider xác nhận capture succeeded | Giả định chưa thu tiền | Ghi bằng chứng, quyết định tiếp tục hoặc refund nếu có lý do |
| Provider xác nhận capture không tồn tại theo cơ chế có thẩm quyền | Đánh dấu đã thu tiền | Quyết định retry sau khi hiểu consistency của truy vấn |
| Webhook nói succeeded nhưng chưa xác minh chữ ký | Tin event và chuyển trạng thái | Xác minh proof, tenant, ID, amount, currency và liên hệ giao dịch |
| Kết quả hai nguồn mâu thuẫn | Chọn nguồn có timestamp mới hơn tùy tiện | Đối soát theo nguồn ưu tiên/quy tắc version có thẩm quyền |
| Refund đang pending | Đánh dấu refunded thành công ngay | Tiếp tục theo dõi/refund reconciliation |
| Đã hết khả năng retry tự động | Bỏ mặc Saga hoặc gọi thao tác mới không kiểm soát | Chuyển recovery queue/manual review có owner và bằng chứng |

### 6.4. Timeout là tín hiệu quan sát, không phải kết luận nghiệp vụ

Trong hợp đồng API, nên tách:

- **transport_timeout**: không nhận đủ response trong deadline.
- **operation_pending**: hệ thống đã ghi nhận việc nhưng chưa có kết quả.
- **definitive_failure**: có bằng chứng rằng bước không được thực hiện hoặc bị từ chối theo chính sách.
- **unknown_outcome**: chưa biết bước đã commit chưa.
- **compensation_pending**: đã quyết định bù trừ nhưng việc bù trừ chưa xác nhận.

Nếu chỉ dùng một mã **FAILED** cho tất cả các trường hợp, client và worker có thể retry hoặc hoàn tiền sai.

## 7. Ghi trạng thái Saga bền vững và phát lệnh đáng tin cậy

Một Orchestrator chỉ giữ danh sách bước trong bộ nhớ RAM có thể mất toàn bộ tiến trình khi pod bị restart. Khi khởi động lại, nó có thể **chạy lại từ đầu** dù Payment Provider đã xử lý một số bước. Vì vậy một Saga cần **durable state** và cơ chế đảm bảo mọi bước có thể được **phát lại an toàn** từ trạng thái đã lưu.

### 7.1. Thông tin cần lưu ở Saga log

| Thuộc tính | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| **saga_id** | saga_901 | Định danh một workflow |
| **business_intent_id** | checkout-client42-901 | Ràng buộc một ý định của client |
| **tenant_id / actor context** | org_sun | Phân vùng và kiểm tra quyền |
| **aggregate_id** | ord_901 | Liên hệ tài nguyên nghiệp vụ |
| **saga_state / state_version** | RECOVERY_PENDING / 9 | Chống transition đua và khôi phục |
| **step_id / attempt / state** | payment.capture / 2 / OUTCOME_UNKNOWN | Biết bước nào cần tra cứu hoặc retry |
| **external_reference** | pay_901 | Đối soát với provider |
| **idempotency_key per step** | capture-saga901-v1 | Đảm bảo retry cùng bước không tạo side effect mới |
| **last_error / retry_after** | PROVIDER_TIMEOUT / timestamp | Lên lịch thử lại, không loop vô hạn |
| **compensation obligation** | refund 500000 VND | Theo dõi nghĩa vụ còn mở |
| **created_at / updated_at** | RFC 3339 timestamp | Quan sát thời gian và deadline |

Không nhất thiết lưu nguyên **access token, thẻ thanh toán, private key hoặc payload nhạy cảm** trong Saga log. Chỉ lưu thông tin đủ để phục hồi và đối soát, mã hóa/phân quyền dữ liệu nhạy cảm khi cần.

### 7.2. Claim/transition nguyên tử tránh hai worker cùng phát lệnh

Giả sử hai worker đồng thời nhìn thấy Saga ở state **PAYMENT_READY** và cùng định gửi capture. Một **SELECT rồi UPDATE** không có khóa/điều kiện có thể để cả hai chạy:

~~~sql
-- Minh họa một bước claim có optimistic concurrency.
UPDATE saga_instances
SET state = 'CAPTURE_DISPATCH_PENDING',
    version = version + 1
WHERE saga_id = :saga_id
  AND state = 'PAYMENT_READY'
  AND version = :expected_version;
~~~

Chỉ worker nào thấy **đúng một row được cập nhật** mới được coi là đã claim transition. Trong hệ thống có worker lease, còn cần expiry, fencing token hoặc cơ chế tương ứng để tránh worker cũ quay lại sau khi lease hết và phát lệnh không hợp lệ. **Claim không thay thế idempotency của Payment Provider**: message có thể được phát lặp sau crash và transaction commit.

### 7.3. Transactional outbox giải quyết khe hở “ghi DB rồi publish”

Một lỗi kinh điển:

~~~text
1. Order DB COMMIT: Saga chuyển INVENTORY_RESERVED.
2. Process crash.
3. Event/command PaymentCaptureRequested chưa được publish.
4. Saga kẹt mãi, dù DB chứa trạng thái đúng.
~~~

Nếu service ghi **trạng thái Saga và outbox event** trong **cùng một local database transaction**, sẽ không có trạng thái “DB đã commit transition nhưng không có dấu vết lệnh cần phát” vì crash giữa hai lần ghi ở cùng transaction.

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant D as Saga DB + Outbox
    participant R as Outbox Relay
    participant B as Broker
    participant W as Payment Worker
    O->>D: Local transaction: update saga + insert outbox
    D-->>O: COMMIT
    R->>D: Load unpublished outbox rows
    R->>B: Publish CaptureRequested
    B-->>R: ACK publish
    R->>D: Mark published
    B->>W: Deliver command/event
    W->>W: Dedup + execute with stable key
~~~

Outbox giải quyết **atomicity giữa việc lưu state và yêu cầu phát message trong cùng database**. Nó **không cung cấp exactly-once delivery**: relay có thể publish xong nhưng crash trước khi đánh dấu published, khiến message được gửi lại. Vì vậy consumer phải **deduplicate và xử lý idempotent**.

### 7.4. Inbox cho consumer xử lý trùng

Một consumer có thể lưu:

~~~text
inbox key:
  (source_system, message_id)

inbox record:
  received_at
  payload_schema_version
  processing_state
  business_result_reference
~~~

Với thao tác chỉ tác động tới **cùng một local database**, consumer có thể transactionally ghi inbox + thay đổi nghiệp vụ + outbox phản hồi, giúp giảm rủi ro xử lý trùng. Nếu side effect nằm ở **dịch vụ thanh toán bên ngoài**, inbox local không tự tạo atomicity với provider: vẫn phải dùng stable provider idempotency key và cơ chế query/reconcile.

Khi inbox đã ghi **PROCESSING** nhưng worker crash, cần có lease/timeout/claim retry an toàn; không coi mọi message ID đã tồn tại là **đã xử lý nghiệp vụ thành công**. **Dedup delivery** khác với **commit business effect**.

### 7.5. Khôi phục sau restart

Sau khi worker/coordinator khởi động lại:

1. Quét Saga chưa terminal, hoặc đọc từ scheduler/outbox bền vững.
2. Kiểm tra **state/version**, quyền của worker và trạng thái lease.
3. Với step **OUTCOME_UNKNOWN**, query theo reference trước khi phát side effect mới.
4. Với step **RETRYABLE**, thử lại cùng key theo budget/backoff.
5. Với compensation **PENDING**, tra cứu kết quả trước rồi mới retry.
6. Commit transition và phát sự kiện tiếp theo bằng cơ chế nhất quán.
7. Các trường hợp không thể khôi phục tự động được đưa vào **manual review** kèm bằng chứng và trách nhiệm xử lý.

Một workflow đáng tin phải chứng minh được **restart ở mọi điểm giữa transaction, message publish, HTTP call và response** vẫn không vi phạm những bất biến cốt lõi.

## 8. Idempotency cho cả hành động tiến và hành động bù trừ

Một lỗi thiết kế phổ biến là đặt Idempotency-Key cho **POST checkout** ở gateway nhưng không đặt key ổn định ở **capture, refund, release stock và create shipment**. Khi Saga retry, các service con vẫn có thể tạo tác dụng phụ trùng.

### 8.1. Ba lớp idempotency

| Lớp | Khóa nên đại diện cho | Rủi ro nếu thiếu |
| --- | --- | --- |
| **API intent** | Một ý định checkout của caller trong tenant/scope | Client timeout rồi tạo hai Saga |
| **Saga step** | Một bước cụ thể của một Saga | Worker crash rồi phát cùng lệnh hai lần |
| **External provider operation** | Một capture/refund/shipment có side effect | Provider thực hiện hành động trùng vì nhiều HTTP call |

Ví dụ key minh họa:

~~~text
Checkout intent: checkout-client42-901
Reserve stock:   saga901:inventory:reserve:1
Capture payment: saga901:payment:capture:1
Refund payment:  saga901:payment:refund:1
Release stock:   saga901:inventory:release:1
Create shipment: saga901:shipping:create:1
~~~

Key phải có **scope và tính duy nhất** phù hợp với bên nhận; không dùng một chuỗi có thể va chạm giữa hai tenant hoặc hai provider. Với retry cùng hành động, **không tự sinh key mới theo attempt** nếu điều đó sẽ tạo giao dịch mới ở provider. Nếu business thực sự cần lần refund **thứ hai cho một phần tiền khác**, đó là một **intent mới có ràng buộc số tiền còn được hoàn**, không phải retry bước refund cũ.

### 8.2. Điều kiện cho một hành động lũy đẳng

Với **ReleaseReservation(res_901)**, một contract có thể quy định:

~~~text
Nếu reservation đang HELD:
  atomically chuyển HELD -> RELEASED và trả kết quả.

Nếu reservation đã RELEASED bởi cùng intent:
  trả trạng thái đã release, không cộng tồn kho lần thứ hai.

Nếu reservation đã CONSUMED:
  từ chối release và báo cần quy trình return/adjustment.
~~~

**Không implement release bằng cách “inventory.available += quantity” vô điều kiện**. Nếu request đến hai lần, tồn kho sẽ tăng gấp đôi. Tốt hơn là dùng **reservation state transition có điều kiện** và ràng buộc duy nhất.

### 8.3. Điều kiện cho refund an toàn

Refund phải tham chiếu **capture/payment cụ thể** và số tiền được phép hoàn. Ví dụ:

~~~http
POST /internal/payments/pay_901/refunds HTTP/1.1
Idempotency-Key: saga901-payment-refund-1
Content-Type: application/json

{
  "amount_minor_units": 500000,
  "currency": "VND",
  "reason_code": "CHECKOUT_SHIPPING_FAILED",
  "saga_id": "saga_901"
}
~~~

Payment Service phải:

- Xác minh caller là service được ủy quyền, saga/tenant/payment reference hợp lệ.
- Kiểm tra capture tồn tại và số tiền **chưa hoàn** đủ điều kiện.
- Gắn stable intent key với một refund result/operation.
- Không hoàn vượt số tiền có thể hoàn khi hai Saga/worker cùng yêu cầu.
- Trả **pending/unknown/succeeded/failed** đúng semantics provider, không tự suy từ 2xx.
- Lưu bằng chứng phục vụ đối soát và audit.

Nếu Payment Provider cho phép refund bất đồng bộ, API **202** cho refund chỉ có nghĩa yêu cầu đã được nhận. Saga không được chuyển thẳng sang **CANCELLED_COMPENSATED** trước khi hoàn tất nghĩa vụ hoàn tiền theo contract.

### 8.4. Retry giống intent và intent mới là hai tình huống khác

~~~text
Retry:
  Cùng saga_id + step + payload semantics + idempotency key.
  Mục đích: xác minh/hoàn tất cùng một tác vụ.

New business intent:
  Có quyết định nghiệp vụ mới và các điều kiện/giới hạn mới.
  Có key mới, audit riêng, không xóa kết quả intent cũ.
~~~

Tài liệu cần công bố thời hạn lưu key của từng provider. Khi key hết hạn hoặc dữ liệu đã rời hệ thống, không tự giả định retry cũ vẫn an toàn; có thể phải **reconcile bằng resource reference hoặc chuyển manual review**.

## 9. Reservation, TCC và điểm không thể quay lại

Không phải Saga nào cũng bắt buộc **capture trước rồi refund**. Nếu nghiệp vụ và các provider hỗ trợ, có thể thiết kế các bước chuẩn bị trước khi commit giá trị thật.

### 9.1. Reserve–confirm–release

Inventory Service thường hỗ trợ:

~~~text
AVAILABLE -> HELD (reservation có TTL)
HELD -> CONSUMED (confirm/capture inventory)
HELD -> RELEASED (cancel reservation)
HELD -> EXPIRED (hết TTL theo quy tắc)
~~~

Điểm cốt lõi là reservation có **ID và trạng thái**, không chỉ trừ số tồn kho rồi hy vọng cộng lại đúng sau sự cố. Cần xác định:

- TTL reservation và điều gì xảy ra khi Saga xử lý chậm.
- Khi confirm và expire xảy ra đồng thời, bước nào thắng theo transaction/constraint.
- Điều gì xảy ra nếu stock được giải phóng nhưng payment đã capture.
- Cách xử lý khi cùng một SKU được đặt đồng thời bởi nhiều checkout.
- Có phân biệt **tồn kho vật lý, tồn kho khả dụng và hàng đã giữ** không.

### 9.2. TCC (Try–Confirm–Cancel) so với Saga compensation

**Try–Confirm–Cancel** là kiểu phối hợp nơi dịch vụ hỗ trợ **giữ/chuẩn bị**, sau đó **confirm** hoặc **cancel** một tài nguyên đã giữ. Nó không giống việc thực hiện xong side effect rồi mới cố hoàn nguyên bằng một hành động khác.

| Tiêu chí | Try–Confirm–Cancel | Saga compensation sau commit |
| --- | --- | --- |
| Bước đầu | Try/hold nguồn lực | Thực hiện local business transaction |
| Bước hoàn tất | Confirm tài nguyên đã giữ | Tiếp tục bước kế tiếp |
| Khi không tiếp tục | Cancel phần chưa commit cuối | Thực hiện bù trừ cho tác động đã commit |
| Điều kiện | Các service phải hỗ trợ resource reservation/hold semantics | Có forward và compensation phù hợp |
| Rủi ro | Hold hết hạn, confirm/cancel race, capacity bị giữ | Compensation có thể thất bại hoặc không đảo ngược hết |

TCC có thể giảm nhu cầu refund nếu payment hỗ trợ **authorize rồi capture khi đủ điều kiện**. Nhưng authorization có thể hết hạn, bị provider từ chối capture hoặc có giới hạn nghiệp vụ; nó **không biến mọi bước thành một transaction nguyên tử**.

### 9.3. Đặt “pivot” ở bước ít đảo ngược nhất

Trong một số workflow có thể phân biệt:

- **Các bước chuẩn bị/bù trừ được:** giữ hàng, xác minh giá, tạo draft.
- **Bước cam kết khó đảo ngược:** capture tiền, giao hàng cho carrier, phát chứng từ không thể thu hồi.
- **Các bước hoàn tất có thể retry:** ghi nhận trạng thái/đồng bộ thông tin sau khi đã có quyết định chắc chắn.

Một thiết kế có thể trì hoãn **capture hoặc bàn giao hàng** đến khi các điều kiện cần có đã được xác minh. Tuy nhiên, nếu business yêu cầu thu tiền trước mới bắt đầu chuẩn bị giao hàng, không thể tránh hoàn toàn refund. Phải **chọn điểm cam kết** theo chi phí rủi ro thực tế và công bố trạng thái chuyển tiếp.

### 9.4. Sau điểm không thể quay lại, recovery có thể là “tiếp tục” chứ không phải “hủy”

Nếu kiện hàng đã bàn giao cho carrier, lệnh **cancel shipment** có thể bị từ chối. Trạng thái đúng có thể là **shipment_in_transit**, **return_requested**, **return_pending** hoặc **manual_review**, không thể quay về “chưa tạo đơn”.

Nhiều workflow có bước mà sau khi thành công, phương án an toàn nhất là **forward recovery**: sửa lỗi ở bước sau hoặc đối soát để hoàn tất, thay vì cố rollback phần đã trở nên không đảo ngược. Hệ thống phải có chính sách rõ để không tự phát refund và tiếp tục giao hàng theo hai nhánh mâu thuẫn.

## 10. Retry, backoff, circuit breaker và dead-letter

Một bước thất bại không nhất thiết phải được bù trừ ngay. Cần phân biệt **lỗi có thể thử lại** với **lỗi nghiệp vụ cuối** và **kết quả chưa rõ**:

| Loại | Ví dụ | Hành vi thường phù hợp |
| --- | --- | --- |
| **Transient transport failure** | 503, connection reset, 429 | Retry có giới hạn/backoff nếu hành động an toàn theo idempotency |
| **Unknown commit outcome** | Timeout sau khi gửi capture | Query/reconcile hoặc retry cùng key theo contract |
| **Definitive business rejection** | Không đủ tồn kho; card declined có bằng chứng | Không retry y nguyên; chuyển nhánh xử lý theo nghiệp vụ |
| **State conflict** | Reservation đã consumed; đơn đã cancelled | Đọc lại trạng thái, áp dụng transition hợp lệ |
| **Permanent authorization error** | Service account thiếu scope | Sửa cấu hình/quyền; không lặp request vô hạn |
| **Compensation pending** | Refund nhận 202 | Theo dõi operation/ledger; chưa kết luận đã hoàn tiền |
| **Compensation rejected** | Refund bị provider từ chối vĩnh viễn | Chuyển đối soát, can thiệp được ủy quyền |

### 10.1. Ngân sách retry và lịch thử lại

Một chính sách retry thường cần:

- Số lần tối đa hoặc **deadline tổng** cho từng bước.
- **Exponential backoff có jitter**, tôn trọng Retry-After khi có và phù hợp.
- Giới hạn request đồng thời, rate limit và circuit breaker.
- Cùng idempotency key cho cùng side effect, không tạo key mới theo attempt.
- Thời hạn giữ pending/unknown trước khi chuyển đối soát.
- Cách xử lý khi provider unavailable lâu hơn retention của key.

Không nên đặt nhiều lớp **client → gateway → orchestrator → payment service** đều retry vô hạn hoặc có cùng budget độc lập; các lớp có thể **nhân số request lên rất lớn**, gây retry storm. Nên phân định rõ **tầng nào sở hữu retry** và observability theo saga/step.

### 10.2. Dead-letter queue không có nghĩa công việc đã được xử lý

Một event bị đẩy vào **DLQ** sau nhiều lần xử lý lỗi vẫn có thể mang **nghĩa vụ nghiệp vụ chưa hoàn tất**. Với yêu cầu hoàn tiền, sự tồn tại của DLQ record không cho phép đánh dấu Saga thành **CANCELLED_COMPENSATED**.

Một DLQ/runbook cần xác định:

- Ai nhận thông báo, mức độ ưu tiên và thời hạn xử lý.
- Dữ liệu tối thiểu để replay: saga ID, step ID, event ID, reference, attempts và lỗi.
- Cách kiểm tra side effect đã xảy ra trước khi phát lại.
- Cách redrive không gây trùng hoặc làm đảo thứ tự.
- Tiêu chí đóng nghĩa vụ và dấu vết quyết định manual override.

### 10.3. Không có “chỉ cần retry đủ lâu”

Nếu payment refund bị từ chối do ràng buộc nghiệp vụ, retry 100 lần không sửa được nguyên nhân. Nếu provider đã capture nhưng không hỗ trợ query/idempotency sau khi key hết hạn, retry có thể nguy hiểm. **Hệ thống phải có đường chuyển sang trạng thái có người chịu trách nhiệm** và quy trình đối soát, thay vì giả định mọi lỗi đều tự lành.

## 11. Reconciliation: khôi phục dựa trên bằng chứng, không dựa trên giả định

**Reconciliation (đối soát)** là quá trình so sánh trạng thái giữa các hệ thống hoặc giữa sổ trạng thái workflow với nguồn có thẩm quyền, phát hiện sai lệch rồi quyết định điều chỉnh an toàn. Nó đặc biệt quan trọng khi response có thể mất, webhook có thể trễ/trùng và side effect không cùng transaction.

### 11.1. Những câu hỏi đối soát phải trả lời

Với một Saga checkout chưa terminal:

1. Trong Order DB, ý định và số tiền/currency được chấp thuận là gì?
2. Inventory có reservation nào tương ứng và trạng thái **held/consumed/released/expired**?
3. Provider có **authorization, capture, refund** nào theo stable business reference?
4. Có shipment nào đã được tạo hoặc bàn giao cho carrier chưa?
5. Event/callback nào đã nhận, đã xác minh nguồn và đã được xử lý?
6. Trạng thái ghi trong Saga log có khớp các bằng chứng trên không?
7. Nghĩa vụ còn mở là gì: giao hàng, void, refund, release hay liên hệ khách hàng?
8. Hành động tiếp theo có thể gây tác dụng phụ trùng hoặc trái quyền không?

**Không dùng “không thấy webhook” làm bằng chứng chưa capture**. Webhook có thể thất lạc tạm thời, đến muộn hoặc không được gửi khi tích hợp sai. Tương tự, trạng thái “payment_unknown” không được tự tính là số tiền đã hoàn.

### 11.2. Bảng các nguồn bằng chứng

| Trạng thái cần xác minh | Nguồn có thể dùng | Giới hạn |
| --- | --- | --- |
| Order đã tạo | Order DB/contract của Order Service | Không chứng minh Payment Provider đã nhận tiền |
| Inventory đã reserve | Inventory reservation API/DB | Không chứng minh hàng vật lý đã giao |
| Payment đã capture | Payment Provider query/ledger và event xác minh | Một event pending/authorized không đồng nghĩa captured |
| Refund đã thành công | Provider refund state và reconciliation theo kỳ | Thành công kỹ thuật có thể khác thời điểm tiền về ngân hàng |
| Shipment đã bàn giao | Shipping/Carrier status có thẩm quyền | Label created không đồng nghĩa package shipped |
| Saga đã hoàn tất | Saga state + bằng chứng các bước | Cần bảo đảm state không được ghi terminal quá sớm |

Thứ tự ưu tiên nguồn dữ liệu và độ trễ cập nhật phải được **quy định cho từng tích hợp**. Nếu API provider trả eventual consistency và lookup chưa thấy capture ngay sau timeout, **“not found” trong một thời điểm** có thể chưa đủ kết luận request chưa bao giờ xảy ra.

### 11.3. Ví dụ đối soát refund sau timeout

~~~text
Saga: saga_901
Expected obligation: refund 500.000 VND cho capture pay_901
Local refund command: refund-intent-901
Provider response: timeout
Saga state: REFUND_OUTCOME_UNKNOWN

Reconciler:
  1. Query provider bằng refund-intent-901 / capture reference.
  2. Nếu provider xác nhận refund succeeded:
       ghi bằng chứng, mark refund complete.
  3. Nếu provider trả processing/pending:
       giữ recovery pending, lên lịch kiểm tra tiếp.
  4. Nếu provider xác nhận definitive failure:
       phân loại retryable/permanent theo nguyên nhân.
  5. Nếu provider không có cách xác minh:
       không tạo refund mới tùy tiện; chuyển manual review.
~~~

Một lệnh refund có thể đã được gửi hai lần qua network, nhưng provider có idempotency theo cùng key giúp cả hai lượt cùng ánh xạ tới một refund intent. Reconciler phải dùng đúng key/scope của bước đã phát, không tự tạo một refund mới mà không biết refund trước đã commit chưa.

### 11.4. Đối soát định kỳ và đối soát theo sự kiện

Có hai cách bổ sung:

- **Theo sự kiện:** khi nhận webhook/event, cập nhật trạng thái dựa trên proof hợp lệ và invariant, rồi đánh thức Saga.
- **Định kỳ:** quét Saga stuck/unknown, payment/refund pending quá hạn hoặc dữ liệu sai lệch để tự chữa hoặc chuyển xử lý thủ công.

Chỉ dựa vào event có thể bỏ sót trường hợp event không đến; chỉ polling liên tục có thể đắt và chậm. Một thiết kế thường kết hợp hai cách và định nghĩa **deadline, retention và chi phí query provider**. Cần metric cho **tuổi nghĩa vụ chưa hoàn tất**, không chỉ độ dài queue.

### 11.5. Manual reconciliation cũng phải có contract

Một nhân viên vận hành không nên được trao một nút **“Mark success”** vô điều kiện. Quy trình thủ công cần:

- Phân quyền theo vai trò và tách nhiệm vụ khi liên quan tiền.
- Hiển thị các bằng chứng từ nguồn có thẩm quyền, trạng thái trước và số tiền còn phải hoàn.
- Kiểm tra điều kiện nghiệp vụ trước khi tạo hành động điều chỉnh.
- Ghi người phê duyệt, lý do, ticket/reference và thời gian.
- Dùng cùng cơ chế idempotency/conditional transition như hệ thống tự động.
- Có đường rollback/điều chỉnh nếu kết quả thủ công sai.

**Manual review là một trạng thái được quản trị, không phải nơi chôn những Saga không thể tự phục hồi.**

## 12. Đồng thời và cạnh tranh: hai Saga cùng chạm một tài nguyên

Khôi phục không chỉ là một chuỗi theo thời gian. Nhiều Saga có thể cùng dùng một **SKU**, một **payment**, một **order** hoặc một **voucher**; đồng thời một worker cũ có thể thức dậy sau khi lease hết hạn.

### 12.1. Hai checkout cùng giữ đơn vị tồn kho cuối cùng

Nếu Inventory Service thực hiện:

~~~text
READ available = 1
Saga A: reserve 1
Saga B: reserve 1
WRITE available = 0 từ cả hai luồng
~~~

thì cả hai có thể tưởng đã giữ hàng, dẫn tới oversell nếu thiếu transaction/constraint. Cần **reservation nguyên tử cục bộ**, ví dụ dùng row locking, conditional update hoặc cơ chế phù hợp với kho dữ liệu:

~~~sql
-- Minh họa một phần cập nhật nguyên tử cục bộ.
UPDATE inventory
SET available = available - :quantity,
    reserved = reserved + :quantity
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :quantity;
~~~

Chỉ khi **số row được cập nhật** đáp ứng kỳ vọng và reservation record được lưu **cùng transaction** mới coi reserve thành công. Cần xử lý invariant khi release/confirm và không cộng lại nhiều lần. Ví dụ SQL chưa bao quát warehouse, lô hàng, nhiều SKU và các ràng buộc phức tạp.

### 12.2. Hai hành động refund cùng một capture

Giả sử hai tiến trình cùng thấy capture **500.000 VND** chưa được refund:

~~~text
Saga A: refund 500.000
Saga B: refund 500.000
~~~

Nếu kiểm tra số tiền còn có thể hoàn rồi gửi provider mà không có điều phối hoặc ràng buộc, cả hai có thể cùng phát lệnh. **Idempotency key khác nhau** có thể khiến provider coi đây là hai refund khác nhau.

Payment Service cần bảo vệ **tổng amount đã refund/đang reserve để refund không vượt amount captured**, có ràng buộc transaction/ledger và chính sách xử lý refund pending. Trạng thái pending có thể phải **giữ ngân sách hoàn tiền** cho đến khi kết quả được xác nhận hoặc được release an toàn.

### 12.3. Cancel và confirm xảy ra đồng thời

Một user nhấn hủy trong khi Orchestrator đang confirm order:

~~~text
Worker A: nhận lệnh confirm order
Worker B: nhận lệnh cancel order
~~~

Nếu cả hai đọc **status=pending**, rồi ghi **confirmed** và **cancelled** không có điều kiện, trạng thái cuối phụ thuộc thứ tự commit ngẫu nhiên và side effect có thể mâu thuẫn. Cần state machine có transition nguyên tử:

~~~text
PENDING -> CONFIRMING -> CONFIRMED
PENDING -> CANCELLING -> CANCELLED_COMPENSATED
CONFIRMING -> CANCELLING? chỉ nếu policy cho phép và có cơ chế bù trừ
CONFIRMED -> CANCELLING? có thể cần return/refund workflow riêng
~~~

**Không được đồng thời chạy forward và compensation cho cùng bước mà không có cơ chế đồng bộ/phân xử rõ ràng.** Có thể dùng version column, compare-and-swap, per-order workflow lock hoặc serialized command processing, tùy kiến trúc. Khóa chỉ có ý nghĩa nếu mọi writer liên quan tuân thủ nó.

### 12.4. Worker lease, fencing và “zombie worker”

Giả sử worker A claim Saga, gặp pause dài. Lease hết hạn, worker B tiếp tục. Worker A tỉnh lại và phát lệnh capture cũ.

Để giảm nguy cơ:

- Mỗi claim có **lease/version/fencing token** nếu storage và downstream hỗ trợ.
- Transition Saga dùng **expected state/version** trước khi ghi kết quả.
- Lệnh downstream có **stable step ID/idempotency key** để worker cũ không tạo side effect mới.
- Các kết quả tới trễ phải được so khớp với **step instance và attempt semantics**, không ghi đè trạng thái mới.
- Không giữ khóa phân tán rồi giả định khóa ấy tự bảo vệ mọi side effect bên ngoài.

Một fencing token chỉ có hiệu lực nếu **bên nhận thật sự từ chối token cũ**. Nếu provider bên ngoài không hỗ trợ fencing, idempotency và reconciliation vẫn là lớp bảo vệ cần thiết.

### 12.5. Event đến trễ hoặc sai thứ tự

Một event **PaymentFailed** có thể đến sau **PaymentSucceeded** vì broker, retry hoặc nguồn dữ liệu có độ trễ. Không cập nhật Saga theo luật “event nào đến cuối cùng thì thắng” mà không xem **event ID, provider transaction, sequence/occurred_at có thẩm quyền và state transition**.

Ví dụ:

~~~text
Event A: payment.processing
Event B: payment.succeeded
Event A bị redeliver sau B
~~~

Nếu handler chỉ ghi **payment.status = event.status**, payment có thể bị kéo lùi từ succeeded về processing. Cần **monotonic state transition** nơi thích hợp và cơ chế xử lý các trường hợp đảo ngược hợp lệ như refund/chargeback bằng **event type/trạng thái mới**, không giả vờ capture chưa từng thành công.

## 13. Bảo mật tại ranh giới hệ thống và trong bù trừ

Compensation có thể thực hiện các thao tác nhạy cảm hơn request đầu: **hoàn tiền, giải phóng tồn kho, hủy vận đơn, thu hồi quyền**. Vì vậy các lệnh bù trừ phải được xác thực, phân quyền và ghi audit như hành động nghiệp vụ bình thường.

### 13.1. Không tin tenant ID do caller tự khai

Ví dụ client gửi:

~~~http
POST /v1/checkouts HTTP/1.1
Authorization: Bearer <access-token-of-org-sun>
Content-Type: application/json

{
  "order_id": "ord_901",
  "tenant_id": "org_moon"
}
~~~

Order Service **không được tin trường tenant_id tự khai** để điều phối Saga của org_moon. Phải kiểm tra caller được quyền tác động tới order cụ thể và xác lập **trusted tenant context** từ cơ chế xác thực/ủy quyền. Khi phát lệnh tới Inventory/Payment, identity và scope phải được truyền qua một ranh giới được bảo vệ.

### 13.2. Quyền của service không thay thế kiểm tra nghiệp vụ

Payment Service có thể cho Checkout Orchestrator quyền gọi refund, nhưng vẫn cần kiểm tra:

- Saga thực sự liên quan tới capture ID đó.
- Tenant/customer và currency của capture khớp.
- Amount còn đủ để refund.
- Refund chưa được thực hiện cho cùng intent.
- Lý do/cấp phê duyệt phù hợp chính sách.
- Operation không bị vô hiệu hóa do workflow đã chuyển sang trạng thái khác.

Không cho phép một service có credential rộng **hoàn tiền cho bất kỳ capture ID nào** chỉ vì request được gửi từ mạng nội bộ.

### 13.3. Webhook là bằng chứng chỉ khi được xác minh

Một webhook PaymentSucceeded phải được xác minh theo profile provider: chữ ký/HMAC hoặc cơ chế xác thực được hỗ trợ, raw body/canonicalization, timestamp/replay protection khi có và quan hệ event–transaction. **Chữ ký hợp lệ không tự chứng minh event thuộc đúng order/tenant/số tiền**; vẫn phải đối chiếu các trường này với saga intent và source of truth.

### 13.4. Secret và PII trong Saga log

Saga log giúp phục hồi nhưng có thể giữ lại thông tin nhạy cảm lâu hơn request thông thường. Nên:

- Lưu reference/tokenization thay vì raw thông tin thanh toán và địa chỉ khi có thể.
- Bảo vệ quyền đọc/ghi ở kho Saga, outbox/inbox và DLQ.
- Không log Authorization, API key, chữ ký webhook, CVV hoặc access token.
- Có retention, redaction, encryption và audit theo yêu cầu dữ liệu.
- Không dùng saga ID, customer ID hoặc payment ID làm metric label độ biến thiên cao.

Trong tài liệu mẫu, dùng ID/token giả. Một **correlation ID** giúp điều tra nhưng không phải chứng cứ quyền truy cập; API tra cứu operation vẫn cần authorization mỗi lần gọi.

### 13.5. Manual override và phân quyền tách nhiệm vụ

Một nút “force complete” có thể giúp vận hành thoát một Saga bị kẹt nhưng cũng có thể che khoản tiền còn chưa hoàn. Với hành động không thể phục hồi hoặc có giá trị cao, cần **phê duyệt phù hợp, hiển thị bằng chứng, giới hạn số tiền và audit bất biến**. Không nên cho cùng một người vừa tạo yêu cầu refund, vừa tự xác nhận refund succeeded mà không có bằng chứng provider.

## 14. Observability: nhìn thấy nghĩa vụ chưa hoàn tất

Một API trả 202 đều đặn và có 99,9% HTTP success có thể vẫn có hàng nghìn Saga kẹt ở **REFUND_OUTCOME_UNKNOWN**. Vì vậy observability phải đo cả **transport**, **workflow state** và **business outcome**.

### 14.1. Các chỉ số hữu ích

| Metric/SLI | Câu hỏi |
| --- | --- |
| **saga_started_total** | Bao nhiêu workflow mới được chấp nhận? |
| **saga_terminal_success_total** | Bao nhiêu workflow đạt kết quả cuối thành công? |
| **saga_compensation_started_total** | Bao nhiêu workflow cần bù trừ và vì sao? |
| **saga_compensation_completed_total** | Bao nhiêu workflow bù trừ thật sự hoàn tất? |
| **saga_recovery_pending_age** | Nghĩa vụ lâu nhất chưa giải quyết tồn tại bao lâu? |
| **saga_unknown_outcome_count** | Bao nhiêu bước chưa biết đã commit chưa? |
| **reconciliation_lag / mismatch_count** | Trạng thái Saga lệch nguồn có thẩm quyền trong bao lâu? |
| **outbox_backlog_age** | Lệnh/event đã ghi nhưng chưa được publish bao lâu? |
| **inbox_duplicate_count** | Bao nhiêu message trùng đã được xử lý an toàn? |
| **payment_refund_pending_amount** | Giá trị nghĩa vụ hoàn tiền còn pending theo currency |
| **retry_attempts / DLQ depth** | Hệ thống có đang mắc retry storm hoặc lỗi dai dẳng không? |
| **time_to_terminal_outcome** | Từ 202 tới kết quả cuối mất bao lâu? |

Không gộp số tiền khác currency vào một số không có đơn vị/điều kiện quy đổi; báo cáo VND và USD cần tách hoặc quy đổi theo chính sách tài chính rõ ràng. Không chỉ đo **queue length**; một job kẹt 2 ngày trong queue chỉ có một phần tử vẫn rất nghiêm trọng.

### 14.2. Correlation và trace qua nhiều hệ thống

Một trace logic minh họa:

~~~text
trace_id: trace_abc
saga_id: saga_901
intent_id: checkout-client42-901
order_id: ord_901

span A: POST /v1/checkouts accepted
span B: inventory.reserve res_901 succeeded
span C: payment.capture pay_901 outcome_unknown
span D: payment.lookup pay_901 captured
span E: shipping.create failed_definitive
span F: payment.refund refund_901 pending
span G: inventory.release res_901 succeeded
span H: reconciliation refund_901 succeeded
span I: saga cancelled_compensated
~~~

Không hứa một distributed trace duy nhất luôn sống xuyên suốt quy trình nhiều ngày; có thể liên kết bằng **saga ID, operation ID, causation ID và business reference** trong logs/spans/events. Cần truyền trace context qua HTTP/message theo hạ tầng, nhưng không để một traceparent do client tự khai trở thành bằng chứng ủy quyền.

### 14.3. Alert theo tác động nghiệp vụ

Một cảnh báo thực tế nên phân biệt:

- **Infrastructure/transient:** một worker restart nhưng Saga được lease lại và tiếp tục.
- **Service degraded:** provider timeout tăng, latency completion vượt SLO.
- **Business obligation:** nhiều refund pending quá deadline, payment_unknown không đối soát được.
- **Integrity/security:** refund vượt amount, capture trùng, cross-tenant access hoặc trạng thái đơn sai bất biến.

Lỗi **integrity/security** có thể yêu cầu chặn luồng phát hành hoặc cô lập chức năng ngay dù volume nhỏ. Một pod khỏe không làm biến mất nghĩa vụ tiền của khách hàng.

### 14.4. SLO cần đo kết quả cuối theo cohort

Ví dụ:

~~~text
Checkout completion SLI:
  Số checkout hợp lệ đã nhận và đạt SUCCEEDED trong 3 phút
  --------------------------------------------------------
  Số checkout hợp lệ đã nhận, đã đủ thời gian đánh giá deadline

Compensation completion SLI:
  Số workflow cần bù trừ hoàn tất nghĩa vụ trong 30 phút
  -----------------------------------------------------
  Số workflow đã vào COMPENSATING và đủ thời gian đánh giá
~~~

Các ngưỡng 3/30 phút là **ví dụ để minh họa cách định nghĩa**, không phải cam kết áp dụng cho mọi cổng thanh toán. Đối với refund về tài khoản ngân hàng, có thể cần nhiều mốc: provider refund accepted, provider refund settled và thời gian tiền về ngân hàng; không gộp chúng thành một trạng thái mơ hồ.

## 15. Ma trận sự cố: bước nào lỗi thì trạng thái nào đúng?

Trước khi triển khai một Saga, hãy lập **failure matrix** cho từng bước. Với mỗi lỗi, ghi lại điều đã chắc chắn commit, điều còn nghi ngờ và lệnh khôi phục được phép phát.

### 15.1. Ví dụ checkout với inventory, payment và shipment

| Thời điểm lỗi | Bằng chứng đã có | Không nên kết luận | Hành động ưu tiên |
| --- | --- | --- | --- |
| Trước khi tạo Saga record | Chưa có ACK; có thể chưa ghi | “Chắc chắn chưa ghi” chỉ từ timeout | Query/retry cùng intent key theo contract |
| Sau Saga commit, trước trả 202 | Operation đã được lưu bền | Client sẽ tự biết operation ID | Retry cùng key, trả cùng operation |
| Reserve bị từ chối chắc chắn do hết hàng | Chưa có reservation | Payment đã diễn ra | Dừng forward, trả business outcome phù hợp |
| Reserve timeout | Chưa rõ reservation có tồn tại | Reserve thất bại và có thể tạo cái khác | Query reservation theo key; reconcile |
| Reserve thành công, capture bị từ chối chắc chắn | Reservation held; chưa capture | Có nghĩa vụ refund | Release reservation, kết thúc khi release xác nhận |
| Capture timeout | Reservation held; capture unknown | Chưa bị thu tiền | Query payment, giữ trạng thái chưa rõ |
| Capture confirmed, shipment definitively failed | Đã có capture + reservation | “Rollback” được tiền tức thì | Refund/void theo khả năng; release; theo dõi |
| Shipment timeout sau capture | Capture có; shipment outcome unknown | Không có shipment | Query shipment trước khi quyết định bù trừ |
| Refund request trả 202 | Refund được nhận, chưa chắc settled | Khách đã nhận lại tiền | Đánh dấu recovery pending và poll/reconcile |
| Refund response timeout | Không rõ đã tạo refund chưa | Có thể gửi refund key mới | Query/retry cùng refund key |
| Release reservation response mất | Không rõ release đã commit | Có thể cộng hàng thêm lần nữa | Query/retry idempotent release theo reservation |
| Outbox publish thành công rồi process crash | Broker có thể có event | Chỉ phát đúng một lần | Consumer dedup; outbox relay tiếp tục |
| Worker xử lý xong rồi crash trước ACK broker | Side effect có thể đã commit | Message mới đến là việc mới | Dedup theo message/step, trả cùng kết quả |
| Lease worker A hết và B takeover | Hai worker có thể cùng chạy | Chỉ B có quyền gây side effect theo mặc định | Conditional transitions + stable downstream idempotency |
| Một bước bù trừ bị từ chối vĩnh viễn | Nghĩa vụ chưa hoàn tất | Saga đã cancelled_compensated | Manual review/reconciliation với owner |

**Điểm quan trọng:** Không có hàng nào trong bảng cho phép dùng **status HTTP của một hop** để mặc định xác nhận trạng thái mọi hệ thống còn lại. Kết quả phải gắn với bằng chứng tại ranh giới nghiệp vụ.

### 15.2. Những bất biến cần kiểm thử qua lỗi

Giả sử:

~~~text
captured_amount_minor_units = 500000 VND
refunded_success_amount = 0..500000 VND
refunded_pending_amount = 0..500000 VND
~~~

Bất biến minh họa:

- **Không hoàn nhiều hơn capture hợp lệ**, kể cả nhiều request refund đồng thời.
- Không cho cùng một **step intent** capture hai lần do retry.
- Reservation không thể đồng thời ở hai trạng thái terminal mâu thuẫn **RELEASED** và **CONSUMED** theo cùng bản ghi trạng thái.
- Một Order không được coi **SUCCEEDED** và **CANCELLED_COMPENSATED** cùng lúc theo một saga version.
- Nếu payment đã captured mà shipment không thể tiếp tục, hệ thống phải còn **một nghĩa vụ phục hồi được theo dõi** cho tới khi xử lý xong.
- Không trả trạng thái hoàn tiền thành công nếu chỉ có refund request accepted.
- Không nhận event/payment/shipment thuộc tenant khác vào Saga hiện tại.

Với nhiều currency, phải kiểm tra đơn vị của từng phép cộng/so sánh; không cộng số USD với số VND bằng integer thuần.

### 15.3. Phân biệt “không thất thoát” và “không có trạng thái trung gian”

Một hệ thống Saga có thể có trạng thái:

~~~text
Order: cancellation_pending
Inventory: released
Payment: refund_processing
Shipping: not_created
~~~

Đây **không nhất thiết là lỗi dữ liệu** nếu nó là trạng thái trung gian được công bố, được giám sát và có deadline phục hồi. Lỗi nghiêm trọng là **mất dấu nghĩa vụ**, thông báo kết quả sai hoặc trạng thái trung gian kéo dài không có owner/đường recovery.

## 16. Pseudocode orchestrator có khả năng khôi phục

Ví dụ TypeScript sau mô tả **cấu trúc thuật toán và các guard**, không phải chương trình production có thể chạy độc lập. Các helper như **store**, **inventory**, **payments**, **shipping** phải được triển khai với transaction, authentication, idempotency và contract riêng; không nên sao chép một bản pseudocode rồi tin rằng nó tự giải quyết distributed consistency.

~~~typescript
type StepState =
  | "NOT_STARTED"
  | "DISPATCH_PENDING"
  | "SUCCEEDED"
  | "FAILED_DEFINITIVE"
  | "OUTCOME_UNKNOWN"
  | "COMPENSATION_PENDING"
  | "COMPENSATED";

type SagaState =
  | "RUNNING"
  | "OUTCOME_UNKNOWN"
  | "COMPENSATING"
  | "RECOVERY_PENDING"
  | "MANUAL_REVIEW"
  | "SUCCEEDED"
  | "CANCELLED_COMPENSATED";

type Saga = {
  id: string;
  tenantId: string;
  orderId: string;
  version: number;
  state: SagaState;
  reserve: StepState;
  capture: StepState;
  shipment: StepState;
  refund: StepState;
  release: StepState;
  reservationId?: string;
  paymentId?: string;
  shipmentId?: string;
};

function stepKey(sagaId: string, step: string): string {
  // Stable across retry of the SAME business step.
  return sagaId + ":" + step + ":v1";
}

interface SagaStore {
  load(sagaId: string): Promise<Saga>;
  // Transaction: guarded transition + outbox command in the same DB.
  transitionAndEnqueue(
    sagaId: string,
    expectedVersion: number,
    next: Partial<Saga>,
    command?: { type: string; idempotencyKey: string }
  ): Promise<boolean>;
}

async function requestCapture(s: Saga, db: SagaStore): Promise<void> {
  if (s.reserve !== "SUCCEEDED" || s.capture !== "NOT_STARTED") {
    return;
  }
  const accepted = await db.transitionAndEnqueue(
    s.id,
    s.version,
    { capture: "DISPATCH_PENDING", state: "RUNNING" },
    {
      type: "payment.capture",
      idempotencyKey: stepKey(s.id, "payment.capture")
    }
  );
  if (!accepted) {
    // Someone else changed the saga; reload instead of sending twice.
    return;
  }
  // An outbox relay publishes the command; no direct provider call here.
}

async function handleCaptureTimeout(sagaId: string, db: SagaStore) {
  const saga = await db.load(sagaId);
  if (saga.capture !== "DISPATCH_PENDING") return;

  await db.transitionAndEnqueue(
    saga.id,
    saga.version,
    { capture: "OUTCOME_UNKNOWN", state: "OUTCOME_UNKNOWN" },
    {
      type: "payment.reconcile",
      idempotencyKey: stepKey(saga.id, "payment.capture")
    }
  );
  // Do NOT issue a fresh capture intent with a new key.
}

async function beginCompensationAfterDefinitiveShippingFailure(
  saga: Saga,
  db: SagaStore
): Promise<void> {
  if (saga.shipment !== "FAILED_DEFINITIVE") return;
  if (saga.capture !== "SUCCEEDED") {
    // Unknown capture outcome must be resolved first.
    return;
  }

  await db.transitionAndEnqueue(
    saga.id,
    saga.version,
    { state: "COMPENSATING", refund: "COMPENSATION_PENDING" },
    {
      type: "payment.refund",
      idempotencyKey: stepKey(saga.id, "payment.refund")
    }
  );
  // Another transition schedules inventory release when appropriate.
  // Completion requires verified refund and release outcomes.
}
~~~

### 16.1. Giới hạn cố ý của pseudocode

Đoạn mã chỉ biểu diễn **cách lên lịch lệnh**; nó chưa xử lý:

- Kiểm tra caller/tenant và quyền truy cập.
- Cơ chế claim/lease/fencing thực tế của outbox relay.
- Kết quả payment provider và các error semantics.
- Atomicity/dedup ở service nhận.
- Retry/backoff và lịch reconcile.
- Các bước shipment thuộc nhánh không hủy được.
- Quản lý nhiều payment/refund một phần và nhiều item inventory.
- Race giữa cancel và confirm.
- Audit, retention, encryption và manual override.

**Một state enum và một lệnh UPDATE đơn thuần không thay thế thiết kế distributed workflow.** Chúng chỉ là nền tảng để thể hiện ranh giới quyết định.

### 16.2. Guard khi nhận kết quả bất đồng bộ

Giả sử Payment Service gửi một kết quả capture đến chậm:

~~~typescript
type CaptureResult = {
  sagaId: string;
  stepId: string;
  idempotencyKey: string;
  paymentId: string;
  status: "CAPTURED" | "DECLINED" | "PROCESSING";
};

async function onCaptureResult(
  msg: CaptureResult,
  db: SagaStore
): Promise<void> {
  const s = await db.load(msg.sagaId);

  // Pseudocode: verify event source, tenant, payment/order references
  // and message dedup before this branch.
  if (msg.stepId !== "payment.capture") return;
  if (msg.idempotencyKey !== stepKey(s.id, "payment.capture")) return;

  if (msg.status === "PROCESSING") {
    // Still not a definitive capture.
    return;
  }

  if (msg.status === "CAPTURED") {
    // Must verify amount/currency and provider reference before state change.
    await db.transitionAndEnqueue(
      s.id,
      s.version,
      { capture: "SUCCEEDED", paymentId: msg.paymentId },
      { type: "workflow.advance", idempotencyKey: stepKey(s.id, "advance") }
    );
  } else {
    await db.transitionAndEnqueue(
      s.id,
      s.version,
      { capture: "FAILED_DEFINITIVE", state: "COMPENSATING" },
      { type: "inventory.release", idempotencyKey: stepKey(s.id, "inventory.release") }
    );
  }
}
~~~

Ví dụ chưa đủ để phân xử mọi event đến muộn: trong triển khai thật, trước khi cập nhật capture phải xác minh **trạng thái hiện tại, transition hợp lệ, nguồn bằng chứng và phiên bản event**. Nếu Saga đã vào một nhánh compensation khác, không thể chỉ cập nhật capture rồi gửi **workflow.advance** vô điều kiện. Vì vậy **transitionAndEnqueue** phải enforce luật state machine ở tầng lưu trữ, không chỉ so version.

## 17. Ma trận kiểm thử lỗi ở đúng ranh giới commit

Kiểm thử một Saga không thể chỉ gọi happy path một lần và xác nhận response JSON. Cần **failure injection ở các cửa sổ quan trọng**, quan sát kết quả của toàn bộ workflow và cả **tác dụng phụ không được xảy ra**.

| Test ID | Điểm tiêm lỗi | Expected behavior |
| --- | --- | --- |
| **SG-01** | Tất cả service thành công | Saga SUCCEEDED, order state đúng, một capture, một shipment |
| **SG-02** | Client timeout trước POST 202 | Retry cùng intent key tìm lại cùng Saga hoặc tạo đúng một Saga |
| **SG-03** | Commit Saga rồi crash trước trả 202 | Intent không mất; client retry nhận cùng operation |
| **SG-04** | Order DB commit nhưng outbox chưa publish | Relay tiếp tục sau restart, không mất command |
| **SG-05** | Outbox publish xong rồi crash trước mark published | Command có thể được gửi lại; consumer không gây side effect trùng |
| **SG-06** | Inventory hết hàng, trả definitive failure | Không capture tiền; trả business outcome đúng |
| **SG-07** | Reserve thành công, payment declined | Reservation được release, Saga kết thúc theo policy |
| **SG-08** | Reserve timeout sau commit | Query/retry cùng key, không tạo hai reservation |
| **SG-09** | Hai Saga giữ SKU cuối cùng | Không oversell, một hoặc cả hai bị từ chối theo dữ liệu thực |
| **SG-10** | Capture timeout sau provider commit | Reconcile tìm capture cũ, không tạo khoản thu thứ hai |
| **SG-11** | Payment trả 202 processing | Không tự đánh dấu captured, chờ kết quả |
| **SG-12** | Provider webhook captured đến hai lần | Dedup và không advance Saga hai lần |
| **SG-13** | Webhook cũ processing đến sau captured | Không ghi lùi trạng thái terminal |
| **SG-14** | Shipping definitive failure sau capture | Lên kế hoạch refund + release, theo dõi nghĩa vụ |
| **SG-15** | Shipping timeout nhưng thực tế tạo shipment | Tra cứu trước khi refund/cancel; không tạo shipment trùng |
| **SG-16** | Refund request timeout sau commit | Retry/query cùng key, không hoàn hai lần |
| **SG-17** | Refund trả 202 pending | Saga RECOVERY_PENDING; không nói tiền đã hoàn |
| **SG-18** | Refund rejected vĩnh viễn | MANUAL_REVIEW có owner/evidence, nghĩa vụ không biến mất |
| **SG-19** | Release gọi hai lần | Inventory không tăng hai lần, state RELEASED ổn định |
| **SG-20** | Reservation đã consumed rồi release đến muộn | Không release sai; chuyển nhánh điều chỉnh phù hợp |
| **SG-21** | Consumer xử lý xong rồi crash trước ACK | Redelivery an toàn, side effect không nhân đôi |
| **SG-22** | Worker A pause quá lease, B takeover | Fencing/guard và idempotency chặn tác dụng phụ trùng |
| **SG-23** | User cancel song song với confirm | Chỉ một transition hợp lệ thắng, không có forward/compensation mâu thuẫn |
| **SG-24** | Service rollback sang build cũ giữa Saga | Có compatibility cho state/event version; không bỏ nghĩa vụ |
| **SG-25** | Message event schema cũ được replay | Decoder/adapters xử lý đúng hoặc đưa vào remediation có dấu vết |
| **SG-26** | Payment amount/currency không khớp order | Không đánh dấu completed; cảnh báo integrity và đối soát |
| **SG-27** | Saga của tenant A gửi request truy cập tenant B | Từ chối, không đọc/ghi/bù trừ dữ liệu ngoài quyền |
| **SG-28** | Restart toàn bộ orchestrator trong compensation | Đọc saga log, tiếp tục đúng bước với key cũ |
| **SG-29** | Provider unavailable lâu hơn idempotency retention | Không retry mù, reconcile/manual policy theo contract |
| **SG-30** | DLQ redrive cùng event nhiều lần | Không tạo side effect trùng; không tự đóng Saga |
| **SG-31** | Outbox relay chậm hàng giờ | Alert backlog age, intent vẫn bền vững, không mất command |
| **SG-32** | 20 Saga đồng thời refund cùng capture sai | Không hoàn quá số tiền captured, phát hiện conflict |
| **SG-33** | Queue consumer cùng xử lý một step song song | Conditional state transition thắng một lần |
| **SG-34** | Saga đi vào manual review rồi operator retry | Có authorization, audit, stable key và bằng chứng |
| **SG-35** | Operation GET khi refund pending | HTTP 200 nhưng business status recovery_pending chính xác |
| **SG-36** | Khách hàng retry checkout với key khác | Chính sách phát hiện double-intent/order lock ngăn thu trùng nếu contract yêu cầu |

### 17.1. Kiểm thử happy path chưa đủ: xác minh âm tính

Với mỗi test, cần quan sát **những điều không được xảy ra**:

~~~text
Không có hai capture cho một intent.
Không có hai refund cho cùng compensation intent.
Không release reservation đang CONSUMED.
Không có order SUCCEEDED khi payment chưa được xác minh.
Không có Saga CANCELLED_COMPENSATED khi refund còn pending.
Không có event nào của tenant khác cập nhật Saga.
Không có nghĩa vụ bị mất chỉ vì worker restart hoặc DLQ.
~~~

Một test thấy **HTTP 409 đúng** nhưng hệ thống đã gửi capture trước khi trả lỗi vẫn không đạt. Cần kiểm tra dữ liệu tại nguồn có thẩm quyền, inbox/outbox, số side effect và trạng thái cuối sau recovery.

### 17.2. Kiểm thử bằng barrier thay vì sleep ngẫu nhiên

Hãy đặt các hook ở môi trường test:

~~~text
pause_after_order_commit
pause_after_outbox_publish
pause_before_provider_response
pause_after_capture_commit
pause_before_compensation
pause_after_refund_requested
pause_before_worker_ack
pause_after_worker_lease_expiry
~~~

Tại từng hook, test runner chủ động **kill process, cắt network hoặc phát message trùng**, sau đó cho hệ thống tiếp tục và quan sát kết quả. Các hook chỉ dùng trong môi trường có kiểm soát, không đưa vào đường public để bên ngoài điều khiển.

Một test dựa vào **sleep 500 ms rồi hy vọng crash đúng lúc** sẽ dễ flaky và khó tái hiện. Kết hợp fixture riêng, fake clock, test provider hỗ trợ idempotency và API kiểm tra side effect giúp đánh giá đáng tin hơn.

### 17.3. Kiểm tra eventual consistency đúng mức cam kết

Nếu contract cho phép refund mất thời gian, test không nên assert **refunded** ngay khi HTTP trả 202. Hãy assert:

1. Saga đã vào trạng thái có thể quan sát như **RECOVERY_PENDING**.
2. Nghĩa vụ hoàn tiền có reference và thời hạn được ghi bền.
3. Khi provider chuyển sang **succeeded**, Saga cập nhật đến kết quả cuối.
4. Nếu provider bị lỗi dai dẳng, Saga chuyển manual review và giữ nghĩa vụ.
5. Không trạng thái trung gian nào bị hiểu là hoàn tất bởi client hoặc báo cáo kế toán.

Điều này kiểm tra **safety trong khi chờ** và **liveness của quy trình khôi phục**, không đòi mọi hệ thống phải nhất quán tức thời.

## 18. Quy trình thiết kế một Saga từ bất biến đến cách vận hành

Trước khi chọn thư viện workflow hoặc broker, hãy viết **bản đồ quyết định nghiệp vụ**. Một quy trình triển khai có thể đi theo các bước sau:

1. **Xác định intent và trạng thái cuối:** người dùng muốn điều gì, khi nào được thông báo thành công, khi nào phải bù trừ?
2. **Liệt kê các hệ thống sở hữu dữ liệu:** Order, Inventory, Payment, Shipping, CRM, Accounting. Mỗi hệ thống sở hữu transaction nào?
3. **Xác định bất biến:** không thu trùng, không bán vượt tồn, không báo completed khi chưa xác minh, không hoàn quá số tiền.
4. **Phân loại side effect:** có thể retry, có thể bù trừ, cần reservation, không thể đảo ngược hoặc cần manual intervention.
5. **Sắp xếp forward actions** để giảm chi phí compensation; xác định điểm cam kết/pivot và điều kiện thành công từng bước.
6. **Thiết kế state machine:** running, waiting, unknown, compensating, recovery_pending, terminal và các transition hợp lệ.
7. **Thiết kế API contract:** 202/operation ID hoặc response đồng bộ đúng semantics, lỗi, idempotency, timeout/retry và quyền tra cứu.
8. **Thiết kế local transactions:** schema Saga, outbox/inbox, unique constraint, reservation state, conditional transition, lease/fencing nếu cần.
9. **Thiết kế hợp đồng của từng service:** request key/reference, trạng thái async, query outcome, cancel/refund semantics, thời hạn idempotency.
10. **Thiết kế đường đối soát:** hệ thống nào là nguồn có thẩm quyền, khi nào poll, khi nào nhận webhook, khi nào manual review.
11. **Định nghĩa failure matrix:** lỗi trước/sau commit, duplicate/delay/out-of-order, rollback build, crash và timeout.
12. **Gắn observability và runbook:** alert cho pending quá hạn, reconciliation gap, refund obligation và lỗi bảo mật.
13. **Thử trong môi trường có kiểm soát:** tiêm lỗi tại từng điểm commit và kiểm tra cả tác dụng phụ không được phép.
14. **Rollout thận trọng:** kiểm tra tương thích event/state schema với worker cũ; có đường ngừng nhận intent mới nhưng vẫn phục hồi intent đã nhận.

### 18.1. Bản thiết kế tối thiểu cho từng bước

| Câu hỏi thiết kế | Ví dụ với payment capture |
| --- | --- |
| Ai sở hữu dữ liệu? | Payment Service/Provider |
| Input nào xác định intent? | order ID, amount, currency, stable capture key |
| Bằng chứng thành công? | Capture ID + trạng thái captured từ nguồn có thẩm quyền |
| Lỗi xác định? | Provider từ chối có kết quả cuối đáng tin |
| Khi timeout? | OUTCOME_UNKNOWN; query theo key/reference |
| Side effect được retry không? | Chỉ cùng intent key trong thời hạn provider cho phép |
| Có compensation không? | Refund theo capture ID, amount và policy |
| Compensation khi nào được coi xong? | Refund đạt trạng thái cuối theo định nghĩa nghiệp vụ |
| Event có trùng/sai thứ tự không? | Có thể; dedup/transition guard |
| Ai xử lý khi kẹt? | Payment reconciliation worker, sau đó manual review |
| Client nhìn thấy gì? | Operation status và kết quả cuối được lọc theo quyền |

**Một bảng như vậy cho từng bước có giá trị hơn việc chỉ vẽ một sơ đồ A → B → C.** Nó làm lộ các khoảng trống thiết kế như “không có API query outcome”, “không biết refund có thể hủy được không”, hoặc “không có ai chịu trách nhiệm khi compensation thất bại”.

### 18.2. Lưu ý về ranh giới hợp đồng và phiên bản

Mỗi service có thể triển khai code mới khi Saga còn chạy theo hợp đồng cũ. Ví dụ:

~~~text
Saga bắt đầu với Payment API contract v1
Payment Service được deploy build mới hỗ trợ v1/v2
Saga tiếp tục dùng provider reference/key theo v1
Inventory event schema được bổ sung field tùy chọn
Outbox chứa message từ trước rollout
~~~

Không nên thay đổi semantics của một event hoặc cách hiểu step state **ngay giữa Saga đang chạy** nếu worker cũ hoặc dữ liệu lịch sử không đọc được. Cần chiến lược versioning của **workflow state, command/event schema và adapter**, cùng bài test replay outbox/inbox/Saga log từ phiên bản trước. **Phiên bản triển khai** không nhất thiết đồng nghĩa **phiên bản API contract hoặc data schema**.

### 18.3. Ngừng nhận intent mới khác với ngừng phục hồi intent cũ

Khi Payment Provider outage, có thể cần:

- Tạm từ chối **checkout mới** hoặc giới hạn khả năng tiếp nhận theo policy.
- Tiếp tục cho client **GET operation status**.
- Duy trì worker **reconciliation và compensation** với rate limit an toàn.
- Cho phép operator được ủy quyền xử lý các nghĩa vụ còn tồn đọng.

**Tắt toàn bộ worker** vì muốn “ngừng checkout” có thể khiến refund pending không bao giờ được hoàn tất. Cần tách capability **admission** với **recovery**.

## 19. Bài tập tình huống: đã thu tiền nhưng chưa biết có vận đơn hay không

Một nền tảng bán lẻ có Order, Inventory, Payment và Shipping Service. Cả bốn service dùng database riêng, gọi nhau qua HTTP/message broker và **không tham gia một distributed transaction chung**.

Giả sử:

~~~text
order_id:          ord_901
saga_id:           saga_901
tenant:            org_sun
amount:            500000 VND
inventory:         sku_101 x 2
checkout intent:   checkout-client42-901
~~~

### 19.1. Chuỗi sự kiện

| Thời điểm | Sự kiện | Dấu vết có thẩm quyền |
| --- | --- | --- |
| T0 | Client POST checkout, dùng Idempotency-Key K | Order Service lưu op_901 và Saga |
| T1 | Inventory reserve thành công | res_901 ở trạng thái HELD |
| T2 | Payment capture được gửi với key C1 | Provider xử lý pay_901 |
| T3 | HTTP từ provider timeout | Saga ghi OUTCOME_UNKNOWN |
| T4 | Webhook PaymentCaptured tới, chữ ký được xác minh | Provider xác nhận pay_901 captured 500000 VND |
| T5 | Shipping create gửi với key S1 | Carrier tạo shipment_901 nhưng response bị mất |
| T6 | Orchestrator nhìn thấy timeout của Shipping | Saga ghi shipment OUTCOME_UNKNOWN |
| T7 | Một worker cũ định gửi **refund mới với key R2** | Chưa có bằng chứng shipment thực sự thất bại |
| T8 | Client retry POST checkout bằng **key K mới** | Có nguy cơ tạo intent khác và payment trùng |
| T9 | Carrier query cho thấy shipment_901 đã tạo | Bằng chứng shipment không thất bại |
| T10 | Một event PaymentProcessing cũ tới sau PaymentCaptured | Event out-of-order |

### 19.2. Câu hỏi phân tích

1. Vì sao timeout ở T3 không chứng minh capture thất bại? Hệ thống phải làm gì trước T4?
2. Tại T4, điều kiện nào cần kiểm tra ngoài **chữ ký webhook hợp lệ** trước khi chuyển capture sang succeeded?
3. Tại T6, có nên refund ngay vì Shipping timeout không? Vì sao?
4. Ở T7, nếu worker tạo refund với key R2 mà không kiểm tra reference cũ, có thể phát sinh vấn đề gì?
5. Tại T8, làm sao client retry an toàn khi response của POST checkout trước đó có thể mất?
6. Ở T9, Saga nên chuyển tiếp theo nhánh nào nếu shipment còn hợp lệ và chưa bàn giao? Điều gì thay đổi nếu carrier xác nhận đã giao hàng?
7. Tại T10, hệ thống cần bảo vệ điều gì khi event cũ đến sau event thành công?
8. Saga log cần lưu ít nhất những định danh và trạng thái nào để khôi phục sau khi Orchestrator restart?
9. Hãy thiết kế ba lệnh bù trừ với **precondition, idempotency key và điều kiện terminal**.
10. Nếu refund đã được phát nhưng còn pending, API GET operation phải trả trạng thái gì cho client?
11. Hãy chỉ ra ít nhất hai điểm nơi **local transaction + outbox** hữu ích và hai điểm nơi **outbox không đủ**.
12. Xây dựng một bộ test gồm ít nhất mười ca, trong đó có duplicate event, crash trước/ sau publish, two-worker race, cross-tenant request và refund không thể hoàn tất.

### 19.3. Hướng giải tham khảo

**Câu 1:** Provider có thể đã commit pay_901 rồi mất response; phải giữ OUTCOME_UNKNOWN, query theo stable payment reference/key và/hoặc chờ event xác minh. Không phát capture key mới chỉ vì network timeout.

**Câu 2:** Ngoài proof của webhook, cần đối chiếu **provider transaction ID, saga/order reference, tenant, amount/currency, event ID, schema version và trạng thái hiện tại**. Một chữ ký đúng không tự chứng minh event thuộc đúng đơn.

**Câu 3:** Không. Shipping timeout chưa chứng minh không tạo shipment. Phải query theo shipment intent/reference; nếu đã tạo, có thể tiếp tục forward workflow hoặc áp dụng quy trình cancel shipment nếu có lý do khác. Refund trước khi biết shipment tồn tại có thể khiến hệ thống vừa hoàn tiền vừa giao hàng.

**Câu 4:** Key R2 có thể bị provider coi là một refund intent khác. Cần tạo một **compensation intent có key ổn định** chỉ sau khi xác định bù trừ phù hợp, và retry cùng key; Payment Service kiểm tra tổng số tiền còn được hoàn.

**Câu 5:** Client dùng lại **K** và cùng payload theo contract hoặc tra cứu operation bằng reference đã biết. Nếu key K mới được hiểu là intent mới, hệ thống phải có ràng buộc nghiệp vụ chống double checkout nếu không cho phép hai checkout đồng thời trên cùng order.

**Câu 6:** Nếu shipment_901 hợp lệ, Orchestrator có thể tiếp tục xác nhận order theo rule đã định, không tự bù trừ chỉ vì timeout. Nếu hàng đã giao, **cancel label** không còn là rollback đủ; có thể cần return/đối soát/điều chỉnh theo quy trình hậu giao hàng.

**Câu 7:** Event PaymentProcessing cũ không được kéo state **CAPTURED** về **PROCESSING**. Dùng event identity, source reference, state transition và sequence/nguồn có thẩm quyền theo contract.

**Câu 8:** Tối thiểu saga ID, tenant/actor context, order ID, intent key, step IDs, version/state, provider references, retry attempts, outbox/inbox linkage, compensation obligations và timestamps.

**Câu 9:** Có thể chọn **release inventory** khi reservation còn HELD, **void authorization** khi chưa capture, và **refund capture** khi đã capture. Mỗi lệnh cần stable key, điều kiện trạng thái và cách xác nhận terminal riêng; nếu không còn điều kiện bù trừ phải chuyển nhánh khác.

**Câu 10:** **RECOVERY_PENDING/refund_processing**, không báo CANCELLED_COMPENSATED cho tới khi refund thật sự đạt điều kiện hoàn tất đã định nghĩa.

**Câu 11:** Outbox hữu ích khi lưu saga transition và yêu cầu gửi capture/refund, hoặc khi Inventory Service commit reservation rồi phát **InventoryReserved**. Nhưng outbox **không tự đảm bảo atomic commit với Payment Provider hoặc Carrier**, và cũng không chống trùng side effect nếu consumer thiếu idempotency.

**Câu 12:** Có thể chọn SG-03/04/05/08/10/12/13/15/16/18/21/22/27/28/32 từ ma trận; cần kiểm tra cả state cuối, số tiền, inventory, shipment và ranh giới quyền.

### 19.4. Tiêu chí chấm bài

Một lời giải tốt không chỉ nêu “dùng Saga” mà phải:

- Định nghĩa rõ **bước đã commit**, **bước chưa biết kết quả** và **nghĩa vụ cần xử lý**.
- Không tự suy thất bại nghiệp vụ từ timeout hay HTTP 202.
- Có **stable idempotency key** tại từng ranh giới có side effect.
- Không coi refund/void/release là rollback nguyên tử.
- Mỗi compensation có precondition, kết quả cuối và đường xử lý khi compensation thất bại.
- Giữ đúng số tiền, currency, tenant, capture/shipment reference.
- Có Saga log và outbox/inbox đủ để phục hồi khi crash.
- Có kiểm tra cạnh tranh, event trùng/trễ và worker lease.
- Có API trạng thái để client không phải đoán checkout đã hoàn tất hay chưa.
- Có reconciliation và trách nhiệm vận hành khi workflow không tự khôi phục được.

## 20. Checklist trước khi triển khai quy trình đa hệ thống

### 20.1. Hợp đồng và mô hình trạng thái

- [ ] Mỗi service sở hữu dữ liệu và transaction nào đã được định nghĩa.
- [ ] Hợp đồng checkout nêu **thế nào là thành công cuối**.
- [ ] Không dùng 2xx/202 làm bằng chứng mọi service đã hoàn tất.
- [ ] Có trạng thái **pending, unknown, compensating, recovery_pending và terminal** phù hợp.
- [ ] Các transition hợp lệ được mô tả bằng state machine, có guard.
- [ ] Client có operation/status endpoint hoặc cơ chế tra cứu kết quả bền vững.
- [ ] Idempotency scope/TTL và hành vi key mismatch được công bố.
- [ ] Phiên bản của API, event, state schema được quản lý khi rollout.

### 20.2. Bù trừ và an toàn dữ liệu

- [ ] Mỗi forward step có **bằng chứng commit** và reference.
- [ ] Mỗi compensation có **precondition**, key ổn định, side effect và điều kiện hoàn tất.
- [ ] Đã nhận diện bước không thể rollback, bước cần refund/return/manual review.
- [ ] Không hoàn tiền vượt capture hoặc giải phóng tồn kho hai lần.
- [ ] Không đồng thời confirm và cancel cùng tài nguyên sai state machine.
- [ ] Timeout không bị xem là chưa commit.
- [ ] Worker restart không mất ý định hoặc lặp side effect.
- [ ] Có transaction cục bộ, conditional updates, outbox/inbox và dedup ở các nơi cần.
- [ ] Có đường query/reconciliation khi event thiếu/trễ/sai thứ tự.
- [ ] DLQ có owner và không tự biến nghĩa vụ thành resolved.

### 20.3. Vận hành và bảo mật

- [ ] Internal commands có service authentication và authorization đủ hẹp.
- [ ] Tenant, order, payment, reservation references được kiểm tra chéo.
- [ ] Webhook xác minh nguồn, replay protection và event dedup theo contract.
- [ ] Saga log, outbox/inbox, DLQ có retention, quyền truy cập và redaction.
- [ ] Retry budget, backoff/jitter và circuit breaker được sở hữu rõ.
- [ ] Có cảnh báo **unknown outcome, refund pending quá hạn, outbox lag, reconciliation mismatch**.
- [ ] Có runbook manual review với audit/phê duyệt phù hợp.
- [ ] Test có failure injection ở mọi khe commit/publish/ACK và hai worker tranh quyền.
- [ ] Rollout/rollback code không làm worker cũ hiểu sai Saga/event còn tồn tại.
- [ ] Không đóng sự cố chỉ vì API pod ready, còn các nghĩa vụ tài chính chưa được đối soát.

## 21. Tổng kết: thiết kế một đường phục hồi, không hứa một rollback không tồn tại

Khi không có giao dịch chung giữa các hệ thống, điều cần xây không phải là một lệnh “undo” thần kỳ, mà là **một quy trình có trạng thái, bằng chứng và nghĩa vụ phục hồi rõ ràng**.

| Điều cần nhớ | Hệ quả thiết kế |
| --- | --- |
| **Local transaction không có phạm vi toàn cục** | Commit Order DB không đồng nghĩa Payment và Shipping đã commit |
| **Compensation là hành động nghiệp vụ mới** | Refund/return/void có thể chậm, lỗi hoặc không đảo ngược hoàn toàn |
| **Saga phối hợp các bước cục bộ** | Cần state machine, durable log, coordinator hoặc event choreography |
| **Timeout không xác định commit outcome** | Query/reconcile hoặc retry cùng stable key, không tạo intent mới |
| **Outbox xử lý khe ghi DB–publish** | Vẫn cần inbox, dedup và idempotency phía consumer/provider |
| **Bù trừ cũng cần bù trừ lỗi của chính nó** | Theo dõi RECOVERY_PENDING, manual review và nghĩa vụ tồn đọng |
| **Reservation/TCC có thể giảm rủi ro** | Phải xét TTL, confirm/cancel race và điểm commit thực sự |
| **Nhiều worker có thể chạy đồng thời** | Conditional state transition, fencing và ràng buộc nghiệp vụ |
| **HTTP 202 không phải kết quả cuối** | Client cần operation ID/status, deadline và error contract |
| **Observability phải đo kết quả nghiệp vụ** | Theo dõi pending age, reconciliation, completed outcome và side effect |

Các bước tự kiểm tra trước khi tuyên bố workflow **đã hoàn tất**:

1. **Công việc được chấp nhận** và tất cả bước bắt buộc đã có kết quả có thẩm quyền?
2. Nếu đường forward không đạt, **mọi nghĩa vụ bù trừ bắt buộc** đã được xác minh kết thúc hay còn pending/unknown?
3. Có **capture, refund, reservation hoặc shipment trùng** do retry, race hoặc replay không?
4. Quyền, tenant và reference có khớp xuyên suốt các hệ thống không?
5. Có bằng chứng/audit đủ để **đối soát sau này** và giải quyết tranh chấp không?
6. Client đã được thông báo **đúng trạng thái**, không nhầm accepted với succeeded hoặc compensation pending với cancelled?

**Nguyên tắc cốt lõi:** Trong API đa hệ thống, **an toàn** là không tạo tác dụng phụ sai hoặc làm mất nghĩa vụ; **khả năng phục hồi** là có thể tiếp tục hoặc bù trừ từ mọi điểm crash/timeout; **tính minh bạch** là người dùng và vận hành biết trạng thái nào đã được xác minh, trạng thái nào còn chưa rõ. Thiết kế được cả ba điều này mới tạo ra một hợp đồng tích hợp đáng tin khi không có transaction chung.
