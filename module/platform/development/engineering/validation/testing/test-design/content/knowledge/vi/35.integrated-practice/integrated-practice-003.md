# Mô hình hóa vòng đời đơn hàng và sinh test chuyển trạng thái

Trong **VALIDATION_TESTING_TEST_DESIGN**, thiết kế test chuyển trạng thái bắt đầu từ việc mô tả hệ thống được phép đi từ trạng thái nào sang trạng thái nào, bởi sự kiện hoặc hành động nào, với điều kiện gì và tạo ra tác dụng phụ nào. Khi mô hình được xác định rõ, nhóm có thể sinh test case có hệ thống, truy vết từng test về quy tắc nghiệp vụ và phát hiện cả chuyển tiếp hợp lệ lẫn chuyển tiếp bị cấm.

Bài thực hành này xây dựng một mô hình minh họa cho vòng đời đơn hàng. Từ mô hình, ta tạo ma trận chuyển trạng thái, xác định guard và invariant, sinh test cho từng chuyển tiếp, kiểm tra chuỗi trạng thái, xử lý event bất đồng bộ, duplicate, retry và cạnh tranh, rồi tổ chức bằng chứng theo requirement và rủi ro.

Mô hình trạng thái dưới đây là ví dụ học tập. Trước khi áp dụng vào sản phẩm, phải xác nhận chính sách thực tế về thanh toán, hủy đơn, hoàn tiền, kho, giao hàng và quyền của từng actor.

## 1. Bài toán và phạm vi mô hình

Một hệ thống đặt hàng cần theo dõi đơn từ lúc người dùng tạo giỏ/đơn đến khi giao hàng hoặc hủy. Trong quá trình đó, payment provider, inventory service, fulfillment service và carrier có thể gửi sự kiện không đồng bộ.

Các rủi ro cần kiểm tra:
- Đơn chuyển sang trạng thái không hợp lệ.
- Thanh toán được ghi nhận hai lần khi event bị giao lại.
- Đơn bị hủy sau khi đã giao.
- Tồn kho bị trừ hoặc giải phóng sai.
- Giao hàng bắt đầu trước khi thanh toán thành công.
- Hoàn tiền thành công nhưng trạng thái đơn không được cập nhật.
- Hai thao tác đồng thời ghi đè trạng thái của nhau.
- Event cũ hoặc sai đơn làm thay đổi aggregate.

Mục tiêu của mô hình là xác định:
- Tập trạng thái hợp lệ.
- Các trigger hoặc command.
- Guard/precondition cho từng chuyển tiếp.
- Trạng thái đích.
- Side effect và domain event.
- Invariant phải giữ trước và sau chuyển tiếp.
- Test case cần thiết để bao phủ mô hình.

## 2. Phân biệt trạng thái, sự kiện và hành động

Ba khái niệm không nên bị trộn lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| State | Trạng thái hiện tại của đơn | PENDING_PAYMENT |
| Command/action | Yêu cầu có chủ đích từ actor hoặc hệ thống | CancelOrder |
| Event | Điều đã xảy ra, có thể được phát từ thành phần khác | PaymentCaptured |

Command có thể bị từ chối vì guard không thỏa. Event biểu thị sự kiện đã xảy ra ở nguồn phát; consumer phải xác minh event có đúng aggregate, đúng phiên bản và có thể áp dụng trong state hiện tại hay không.

Ví dụ, người mua gửi CancelOrder là một yêu cầu. PaymentCaptured là thông báo từ payment provider. Hai loại đầu vào có nguồn tin cậy, quyền hạn và quy tắc xử lý khác nhau.

## 3. Xác định tập trạng thái

Mô hình minh họa sử dụng các trạng thái:

| State | Ý nghĩa |
|---|---|
| DRAFT | Đơn đang được tạo, chưa gửi thanh toán |
| PENDING_PAYMENT | Đơn đã gửi, đang chờ kết quả thanh toán |
| PAYMENT_FAILED | Lần thanh toán gần nhất bị từ chối hoặc thất bại |
| PAID | Thanh toán đã được xác nhận |
| PROCESSING | Đơn đang được chuẩn bị thực hiện |
| SHIPPED | Đơn đã bàn giao cho đơn vị vận chuyển |
| DELIVERED | Đơn đã được xác nhận giao thành công |
| CANCELLED | Đơn đã hủy trước khi có nghĩa vụ hoàn tiền |
| REFUND_PENDING | Đang thực hiện hoàn tiền |
| REFUND_FAILED | Lần hoàn tiền gần nhất thất bại, cần xử lý lại |
| REFUNDED | Hoàn tiền đã được xác nhận |

Không tạo state chỉ để phản ánh mọi thao tác kỹ thuật. Ví dụ, việc gửi email xác nhận thường là side effect hoặc trạng thái notification riêng, không nhất thiết làm thay đổi lifecycle của order.

## 4. Xác định state ban đầu và state kết thúc

Trong mô hình minh họa:
- DRAFT là state khởi đầu.
- DELIVERED, CANCELLED và REFUNDED là state kết thúc của các nhánh tương ứng.
- REFUND_FAILED không phải terminal vì có thể retry hoàn tiền.
- PAYMENT_FAILED không phải terminal vì có thể thử thanh toán lại hoặc hủy.

Một state terminal không có nghĩa dữ liệu không bao giờ thay đổi. Có thể vẫn cập nhật metadata, ghi nhận audit hoặc xử lý yêu cầu hỗ trợ. Điều quan trọng là không cho phép lifecycle transition trái với policy.

Nếu sản phẩm có dispute, chargeback, return hoặc exchange, cần mở rộng model bằng các trạng thái hoặc aggregate riêng sau khi xác định rõ ownership và quy tắc.

## 5. Sơ đồ vòng đời đơn hàng

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: SubmitOrder
    DRAFT --> CANCELLED: AbandonDraft
    PENDING_PAYMENT --> PAID: PaymentCaptured
    PENDING_PAYMENT --> PAYMENT_FAILED: PaymentDeclined
    PENDING_PAYMENT --> CANCELLED: CancelOrExpire
    PAYMENT_FAILED --> PENDING_PAYMENT: RetryPayment
    PAYMENT_FAILED --> CANCELLED: CancelOrder
    PAID --> PROCESSING: StartFulfillment
    PAID --> REFUND_PENDING: CancelBeforeFulfillment
    PROCESSING --> SHIPPED: DispatchOrder
    PROCESSING --> REFUND_PENDING: CancelBeforeDispatch
    SHIPPED --> DELIVERED: ConfirmDelivery
    REFUND_PENDING --> REFUNDED: RefundSucceeded
    REFUND_PENDING --> REFUND_FAILED: RefundFailed
    REFUND_FAILED --> REFUND_PENDING: RetryRefund
    CANCELLED --> [*]
    DELIVERED --> [*]
    REFUNDED --> [*]
~~~

Sơ đồ cho thấy các chuyển tiếp chính. Nó chưa mô tả hết guard, actor, side effect, phiên bản dữ liệu hoặc event duplicate. Những nội dung đó phải được ghi trong transition specification và test case.

## 6. Transition specification

Mỗi chuyển tiếp cần có tối thiểu:
- Transition ID.
- Source state.
- Trigger/command/event.
- Actor hoặc nguồn event.
- Guard.
- Target state.
- Side effect.
- Domain event phát ra.
- Expected result khi guard không thỏa.

Mẫu:

~~~text
Transition ID: ORD-TR-004
From: PENDING_PAYMENT
Trigger: PaymentCaptured
Guard: orderId, currency, amount and payment reference match
To: PAID
Effects: confirm payment, retain stock reservation
Emitted event: OrderPaid
Rejected when: event is invalid, stale or already processed
~~~

Không để guard chỉ nằm trong code. Viết rõ guard giúp test designer biết phải tạo input nào để kiểm tra cả trường hợp đúng và sai.

## 7. Ma trận chuyển trạng thái chính

| From | Trigger | Guard chính | To | Side effect chính |
|---|---|---|---|---|
| DRAFT | SubmitOrder | Có dòng hàng, địa chỉ và dữ liệu hợp lệ; giữ được tồn kho | PENDING_PAYMENT | Tạo payment intent, giữ reservation |
| DRAFT | AbandonDraft | Người tạo có quyền | CANCELLED | Giải phóng dữ liệu tạm |
| PENDING_PAYMENT | PaymentCaptured | Payment khớp order, amount, currency và operation | PAID | Ghi payment, phát OrderPaid |
| PENDING_PAYMENT | PaymentDeclined | Event hợp lệ và đúng payment attempt | PAYMENT_FAILED | Ghi kết quả thất bại |
| PENDING_PAYMENT | CancelOrder/Expire | Chưa capture; quyền và deadline hợp lệ | CANCELLED | Hủy payment intent, giải phóng reservation |
| PAYMENT_FAILED | RetryPayment | Còn thời hạn, số lần thử cho phép | PENDING_PAYMENT | Tạo attempt mới |
| PAYMENT_FAILED | CancelOrder | Actor có quyền | CANCELLED | Giải phóng reservation |
| PAID | StartFulfillment | Payment đã xác nhận, reservation còn hiệu lực | PROCESSING | Tạo fulfillment request |
| PAID | CancelBeforeFulfillment | Chưa bắt đầu fulfillment, policy cho phép | REFUND_PENDING | Tạo refund request |
| PROCESSING | DispatchOrder | Hàng đã đóng gói, carrier/tracking hợp lệ | SHIPPED | Ghi shipment, phát OrderShipped |
| PROCESSING | CancelBeforeDispatch | Chưa bàn giao carrier, có thể dừng fulfillment | REFUND_PENDING | Dừng fulfillment, tạo refund request |
| SHIPPED | ConfirmDelivery | Event giao hàng hợp lệ, đúng shipment | DELIVERED | Ghi thời điểm giao |
| REFUND_PENDING | RefundSucceeded | Provider xác nhận refund đúng operation | REFUNDED | Ghi refund, phát OrderRefunded |
| REFUND_PENDING | RefundFailed | Kết quả thất bại xác thực | REFUND_FAILED | Ghi lỗi và lịch sử retry |
| REFUND_FAILED | RetryRefund | Policy retry còn cho phép | REFUND_PENDING | Tạo refund attempt mới |

Ma trận là hợp đồng cần review với nghiệp vụ. Nếu policy cho phép hủy sau khi SHIPPED hoặc có quy trình return, bổ sung nhánh riêng thay vì tùy tiện cho phép SHIPPED chuyển về CANCELLED.

## 8. Chuyển tiếp không hợp lệ

Không phải mọi cặp state đều có transition. Ví dụ:
- DRAFT không thể chuyển trực tiếp sang SHIPPED.
- PENDING_PAYMENT không thể chuyển sang DELIVERED.
- PAYMENT_FAILED không thể chuyển trực tiếp sang PAID nếu chưa có PaymentCaptured hợp lệ.
- SHIPPED không thể chuyển về CANCELLED bằng command hủy thông thường.
- DELIVERED không thể chuyển sang CANCELLED.
- REFUNDED không thể gửi thêm refund cho cùng operation.
- CANCELLED không thể quay lại PENDING_PAYMENT.

Test invalid transition cần xác minh:
- Command/event bị từ chối hoặc bỏ qua theo contract.
- State không đổi.
- Không tạo side effect không được phép.
- Không phát domain event sai.
- Lỗi có code hoặc classification ổn định.

Chỉ assert rằng hàm ném exception là chưa đủ nếu code có thể cập nhật state hoặc phát event trước khi ném lỗi.

## 9. Guard và điều kiện của chuyển tiếp

Guard là điều kiện phải đúng để transition được chấp nhận.

Ví dụ guard cho SubmitOrder:
- Có ít nhất một dòng hàng.
- Quantity mỗi dòng lớn hơn 0.
- Product có thể bán.
- Địa chỉ giao hàng hợp lệ.
- Giá và currency được xác định.
- Reservation thành công.

Guard cho PaymentCaptured:
- Event thuộc đúng order.
- Payment operation ID khớp attempt đang chờ.
- Amount và currency khớp tổng cần thu.
- Provider reference hợp lệ.
- Event chưa được áp dụng.
- Event không cũ hơn trạng thái/sequence đã ghi nhận.

Guard cho DispatchOrder:
- State hiện tại là PROCESSING.
- Fulfillment đã chuẩn bị xong.
- Shipment có carrier và tracking ID hợp lệ.
- Chưa có shipment đang hoạt động cho cùng lần giao.

Mỗi guard nên có test true, false và boundary khi phù hợp.

## 10. Phân biệt guard, invariant và side effect

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Guard | Điều kiện để cho phép một transition cụ thể | Chỉ Dispatch khi fulfillment ready |
| Invariant | Điều kiện luôn phải đúng với aggregate hoặc hệ thống | Không ghi nhận hai payment cho cùng operation |
| Side effect | Hành động phát sinh khi transition thành công | Ghi shipment và phát OrderShipped |

Một guard có thể chỉ áp dụng cho một transition. Invariant phải giữ qua nhiều transition. Side effect có thể thành công, thất bại hoặc cần retry; vì vậy phải xác định ranh giới transaction và trạng thái xử lý riêng.

## 11. Invariant của vòng đời đơn hàng

Các invariant minh họa:

1. DELIVERED chỉ đạt được sau khi có shipment hợp lệ.
2. PAID hoặc các state sau PAID phải có payment capture hợp lệ.
3. Mỗi payment operation chỉ được áp dụng một lần.
4. CANCELLED không có shipment đã bàn giao.
5. REFUNDED có refund confirmation hợp lệ.
6. Tổng số lượng reservation không vượt tồn kho khả dụng theo quy tắc kho.
7. Order state version chỉ tăng khi có transition được chấp nhận.
8. Mọi domain event phát ra phải phản ánh state đã commit.
9. Một event đã xử lý không được áp dụng lại.
10. Không thể chuyển từ terminal state sang lifecycle state khác nếu không có quy trình riêng được công bố.

Invariant phải phù hợp với policy thực tế. Ví dụ, một hệ thống có thể cho phép partial shipment hoặc partial refund; khi đó cần model số lượng và amount theo từng fulfillment/refund thay vì áp dụng invariant đơn giản cho toàn order.

## 12. Quy tắc actor và quyền thực hiện

Transition có thể được kích hoạt bởi actor khác nhau:

| Trigger | Actor/nguồn | Quy tắc quyền |
|---|---|---|
| SubmitOrder | Buyer | Chỉ tạo đơn cho chính account/tenant |
| CancelOrder | Buyer hoặc support role | Kiểm tra ownership và policy hủy |
| PaymentCaptured | Payment provider event | Xác minh chữ ký/nguồn và operation |
| StartFulfillment | Fulfillment service | Chỉ xử lý đơn đủ điều kiện |
| DispatchOrder | Warehouse/fulfillment | Actor được phép bàn giao |
| ConfirmDelivery | Carrier event hoặc support | Xác minh shipment và nguồn event |
| RefundSucceeded | Payment provider event | Xác minh refund operation |

Test chuyển trạng thái phải kiểm tra cả quyền và state guard. Một buyer có quyền sở hữu order vẫn không thể hủy nếu state không cho phép. Một event hợp lệ về chữ ký vẫn có thể bị từ chối nếu payment operation không thuộc order.

## 13. State version và optimistic concurrency

Khi nhiều request cùng cập nhật một order, nên có version hoặc cơ chế concurrency tương đương.

Ví dụ:

~~~text
Order ID: ORD-100
State: PENDING_PAYMENT
Version: 7

Request A reads version 7 and attempts CancelOrder.
Request B reads version 7 and applies PaymentCaptured.

Only one transition may commit against version 7.
The other request must reload and evaluate the new state.
~~~

Kết quả phụ thuộc policy và thứ tự commit, nhưng hệ thống không được âm thầm ghi đè một transition hợp lệ bằng state cũ. Test cần xác định outcome hợp lệ cho từng interleaving và kiểm tra invariant sau cùng.

## 14. Xây dựng test model độc lập

Test model là mô hình tham chiếu dùng để tính state mong đợi sau một chuỗi command/event. Model cần đủ đơn giản và độc lập với production implementation.

Không import trực tiếp state transition function của production để tính expected. Nếu model gọi cùng logic, một defect có thể xuất hiện ở cả hai phía.

Một model có thể biểu diễn:
- Current state.
- State version.
- Payment operation đã áp dụng.
- Shipment/refund reference.
- Các invariant cần giữ.
- Hàm quyết định transition hợp lệ.

Model không nhất thiết mô phỏng toàn bộ database hoặc network. Nó tập trung vào semantics cần kiểm tra.

## 15. Pseudocode cho transition model

~~~ts
type OrderState =
  | "DRAFT"
  | "PENDING_PAYMENT"
  | "PAYMENT_FAILED"
  | "PAID"
  | "PROCESSING"
  | "SHIPPED"
  | "DELIVERED"
  | "CANCELLED"
  | "REFUND_PENDING"
  | "REFUND_FAILED"
  | "REFUNDED";

type Command =
  | { type: "SUBMIT" }
  | { type: "PAYMENT_CAPTURED"; operationId: string }
  | { type: "PAYMENT_DECLINED"; operationId: string }
  | { type: "RETRY_PAYMENT" }
  | { type: "CANCEL" }
  | { type: "START_FULFILLMENT" }
  | { type: "DISPATCH"; trackingId: string }
  | { type: "DELIVERED"; trackingId: string }
  | { type: "REQUEST_REFUND" }
  | { type: "REFUND_SUCCEEDED"; refundId: string }
  | { type: "REFUND_FAILED"; refundId: string }
  | { type: "RETRY_REFUND" };

type Model = {
  state: OrderState;
  processedPaymentOperations: Set<string>;
  shipmentTrackingId?: string;
  refundId?: string;
};

function modelStep(model: Model, command: Command): Model {
  switch (command.type) {
    case "SUBMIT":
      if (model.state !== "DRAFT") return model;
      return { ...model, state: "PENDING_PAYMENT" };

    case "PAYMENT_CAPTURED":
      if (model.state !== "PENDING_PAYMENT") return model;
      if (model.processedPaymentOperations.has(command.operationId)) return model;
      return {
        ...model,
        state: "PAID",
        processedPaymentOperations: new Set([
          ...model.processedPaymentOperations,
          command.operationId
        ])
      };

    case "PAYMENT_DECLINED":
      if (model.state !== "PENDING_PAYMENT") return model;
      return { ...model, state: "PAYMENT_FAILED" };

    case "RETRY_PAYMENT":
      if (model.state !== "PAYMENT_FAILED") return model;
      return { ...model, state: "PENDING_PAYMENT" };

    case "CANCEL":
      if (!["DRAFT", "PENDING_PAYMENT", "PAYMENT_FAILED"].includes(model.state)) return model;
      return { ...model, state: "CANCELLED" };

    case "START_FULFILLMENT":
      if (model.state !== "PAID") return model;
      return { ...model, state: "PROCESSING" };

    case "DISPATCH":
      if (model.state !== "PROCESSING" || !command.trackingId) return model;
      return {
        ...model,
        state: "SHIPPED",
        shipmentTrackingId: command.trackingId
      };

    case "DELIVERED":
      if (model.state !== "SHIPPED") return model;
      if (model.shipmentTrackingId !== command.trackingId) return model;
      return { ...model, state: "DELIVERED" };

    case "REQUEST_REFUND":
      if (model.state !== "PAID" && model.state !== "PROCESSING") return model;
      return { ...model, state: "REFUND_PENDING" };

    case "REFUND_SUCCEEDED":
      if (model.state !== "REFUND_PENDING") return model;
      return { ...model, state: "REFUNDED", refundId: command.refundId };

    case "REFUND_FAILED":
      if (model.state !== "REFUND_PENDING") return model;
      return { ...model, state: "REFUND_FAILED", refundId: command.refundId };

    case "RETRY_REFUND":
      if (model.state !== "REFUND_FAILED") return model;
      return { ...model, state: "REFUND_PENDING" };
  }
}
~~~

Đây là model giản lược để minh họa kỹ thuật. Production policy có thể cần thêm actor, amount, currency, payment attempt, inventory reservation, partial fulfillment, refund amount và version. Model phải được review độc lập trước khi dùng làm oracle.

## 16. Sinh test từ transition specification

Với mỗi dòng trong transition table:

1. Tạo state ban đầu bằng source state.
2. Chuẩn bị dữ liệu thỏa guard.
3. Thực hiện trigger.
4. Xác minh target state.
5. Xác minh side effect và event.
6. Xác minh invariant.
7. Tạo các biến thể guard không thỏa.

Một transition thường sinh nhiều test:
- Happy path: tất cả guard đúng.
- Mỗi guard quan trọng sai.
- Boundary của guard.
- Actor không có quyền.
- Event sai aggregate hoặc operation.
- Duplicate hoặc stale event nếu trigger bất đồng bộ.

Không giới hạn một transition chỉ có một test. Mục tiêu là bao phủ điều kiện quyết định và rủi ro của transition đó.

## 17. Transition coverage

Transition coverage đo tỷ lệ chuyển tiếp hợp lệ đã được thực thi trong test.

~~~text
Transition coverage =
  số transition hợp lệ đã được test thực thi
  ------------------------------------------ x 100%
  tổng số transition trong model
~~~

Ví dụ, nếu model có 15 transition và test thực thi 12 transition, transition coverage là 80%.

Coverage này không cho biết guard đã được kiểm tra đủ hay side effect có đúng không. Một test happy path cho mỗi transition có thể đạt transition coverage nhưng vẫn bỏ qua invalid transition và boundary.

## 18. State coverage

State coverage đo tỷ lệ state đã được test đưa tới và quan sát.

~~~text
State coverage =
  số state được quan sát trong test
  -------------------------------- x 100%
  tổng số state trong model
~~~

State coverage hữu ích để phát hiện state bị bỏ quên. Nhưng một state có thể được tạo trực tiếp trong fixture mà không có transition nào dẫn tới nó. Khi đó state coverage đạt nhưng transition chưa được kiểm tra.

Ghi rõ test đã đi vào state bằng transition thực hay dựng fixture trực tiếp.

## 19. Transition pair và path coverage

Transition pair coverage kiểm tra các cặp transition liền kề có thể xảy ra:
- SubmitOrder → PaymentCaptured.
- PaymentDeclined → RetryPayment.
- PaymentCaptured → StartFulfillment.
- StartFulfillment → DispatchOrder.
- DispatchOrder → ConfirmDelivery.
- RefundFailed → RetryRefund → RefundSucceeded.

Path coverage đầy đủ thường không khả thi vì chuỗi có thể dài, có vòng lặp retry và nhiều tổ hợp. Thay vào đó, chọn:
- Transition coverage.
- Transition pair coverage cho chuỗi quan trọng.
- Bounded path coverage với độ dài giới hạn.
- Risk-based path cho các luồng có side effect lớn.

Không coi mọi hoán vị command là path hợp lệ. Model phải lọc chuỗi theo transition và guard.

## 20. Invalid transition coverage

Invalid transition coverage kiểm tra các command/event bị cấm trong state hiện tại.

Ví dụ:
- DRAFT + DispatchOrder.
- PENDING_PAYMENT + ConfirmDelivery.
- PAYMENT_FAILED + StartFulfillment.
- SHIPPED + CancelOrder thông thường.
- DELIVERED + CancelOrder.
- CANCELLED + PaymentCaptured.
- REFUNDED + RetryRefund.

Không cần test mọi cặp state × mọi command nếu số lượng lớn. Ưu tiên các cặp dễ xảy ra do retry, UI stale, event đến muộn hoặc quyền actor.

## 21. Guard coverage

Với mỗi guard quan trọng, cần có:
- Case guard đúng, transition được chấp nhận.
- Case guard sai, transition bị từ chối.
- Boundary hoặc giá trị đặc biệt nếu guard dùng ngưỡng.

Ví dụ guard amount/currency của PaymentCaptured:

| Trường hợp | Amount | Currency | Expected |
|---|---:|---|---|
| Khớp | 125000 | VND | Chấp nhận |
| Amount thấp hơn | 124999 | VND | Từ chối/cách ly event |
| Amount cao hơn | 125001 | VND | Từ chối/cách ly event |
| Sai currency | 125000 | USD | Từ chối/cách ly event |
| Thiếu operation ID | 125000 | VND | Từ chối/cách ly event |

Quy tắc cụ thể khi event sai có thể là reject, quarantine hoặc manual review. Không tự động bỏ qua event nếu điều đó làm mất khả năng điều tra thanh toán.

## 22. Decision table cho command hủy

Ví dụ policy minh họa:
- Chỉ buyer sở hữu đơn hoặc support role được gửi yêu cầu hủy.
- Đơn ở DRAFT, PENDING_PAYMENT hoặc PAYMENT_FAILED có thể hủy.
- Đơn đã PAID chỉ có thể chuyển sang REFUND_PENDING nếu chưa bắt đầu fulfillment.
- Đơn PROCESSING chỉ có thể hủy nếu fulfillment xác nhận chưa dispatch.
- SHIPPED/DELIVERED không dùng command hủy thông thường.

| State | Actor authorized | Fulfillment started | Shipped | Expected |
|---|---|---|---|---|
| DRAFT | Yes | No | No | CANCELLED |
| PENDING_PAYMENT | Yes | No | No | CANCELLED |
| PAYMENT_FAILED | Yes | No | No | CANCELLED |
| PAID | Yes | No | No | REFUND_PENDING |
| PROCESSING | Yes | Yes, not dispatched | No | REFUND_PENDING if stop confirmed |
| PROCESSING | Yes | Unknown | No | Reject or manual review |
| SHIPPED | Yes | Yes | Yes | Reject normal cancellation |
| DELIVERED | Yes | Yes | Yes | Reject normal cancellation |
| PAID | No | No | No | Authorization failure |

Decision table giúp tách quyền actor khỏi điều kiện state và fulfillment. Nếu chỉ test một case “buyer hủy đơn”, nhiều nhánh quan trọng vẫn chưa được kiểm tra.

## 23. Test case cho các chuyển tiếp hợp lệ

| Test ID | Initial state | Trigger | Expected state | Assertion chính |
|---|---|---|---|---|
| ORD-SUB-001 | DRAFT | SubmitOrder hợp lệ | PENDING_PAYMENT | Payment intent và reservation được tạo đúng |
| ORD-PAY-002 | PENDING_PAYMENT | PaymentCaptured hợp lệ | PAID | Một payment record và OrderPaid event |
| ORD-PAY-003 | PENDING_PAYMENT | PaymentDeclined | PAYMENT_FAILED | Không tạo payment record thành công |
| ORD-RETRY-004 | PAYMENT_FAILED | RetryPayment | PENDING_PAYMENT | Payment attempt mới được tạo |
| ORD-FUL-005 | PAID | StartFulfillment | PROCESSING | Fulfillment request được tạo một lần |
| ORD-SHIP-006 | PROCESSING | DispatchOrder hợp lệ | SHIPPED | Shipment và tracking được lưu |
| ORD-DEL-007 | SHIPPED | ConfirmDelivery hợp lệ | DELIVERED | Delivered timestamp và event được ghi |
| ORD-REF-008 | PAID | CancelBeforeFulfillment | REFUND_PENDING | Refund request được tạo |
| ORD-REF-009 | REFUND_PENDING | RefundSucceeded | REFUNDED | Refund record và OrderRefunded event |
| ORD-REF-010 | REFUND_PENDING | RefundFailed | REFUND_FAILED | Failure metadata được lưu |
| ORD-REF-011 | REFUND_FAILED | RetryRefund | REFUND_PENDING | Refund attempt mới được tạo |

Mỗi test case trong bảng là điểm bắt đầu. Cần thêm test guard, quyền, boundary và side effect theo độ rủi ro.

## 24. Test case cho chuyển tiếp bị cấm

| Test ID | Initial state | Trigger không hợp lệ | Expected |
|---|---|---|---|
| ORD-INV-001 | DRAFT | DispatchOrder | State giữ DRAFT, không tạo shipment |
| ORD-INV-002 | PENDING_PAYMENT | ConfirmDelivery | State giữ nguyên, không ghi delivered |
| ORD-INV-003 | PAYMENT_FAILED | StartFulfillment | Không tạo fulfillment |
| ORD-INV-004 | SHIPPED | CancelOrder | Không chuyển CANCELLED |
| ORD-INV-005 | DELIVERED | CancelOrder | State vẫn DELIVERED |
| ORD-INV-006 | CANCELLED | PaymentCaptured | Không ghi nhận payment cho order đã hủy |
| ORD-INV-007 | REFUNDED | RetryRefund | Không tạo refund operation mới |

Với event bất đồng bộ, “không thay đổi state” có thể đi cùng việc ghi nhận event bị từ chối hoặc đưa vào quarantine. Expected phải bao gồm hành vi vận hành này nếu contract yêu cầu.

## 25. Sinh test từ guard của SubmitOrder

Giả sử SubmitOrder yêu cầu:
- Ít nhất một order line.
- Mỗi quantity từ 1 trở lên.
- Product đang bán.
- Address hợp lệ.
- Inventory đủ để reserve.

Test matrix:

| Test ID | Dữ liệu | Expected |
|---|---|---|
| ORD-SUB-G01 | Một line hợp lệ, stock đủ | PENDING_PAYMENT |
| ORD-SUB-G02 | Không có line | Validation error, không tạo order |
| ORD-SUB-G03 | Quantity = 0 | INVALID_QUANTITY |
| ORD-SUB-G04 | Quantity âm | INVALID_QUANTITY |
| ORD-SUB-G05 | Product ngừng bán | PRODUCT_UNAVAILABLE |
| ORD-SUB-G06 | Stock thấp hơn quantity | INSUFFICIENT_STOCK |
| ORD-SUB-G07 | Address thiếu trường bắt buộc | INVALID_ADDRESS |

Mỗi test negative chỉ nên làm sai một điều kiện nếu mục tiêu là kiểm tra guard cụ thể. Test nhiều điều kiện sai cùng lúc chỉ phù hợp khi đang kiểm tra error aggregation hoặc precedence.

## 26. Sinh test cho PaymentCaptured

PaymentCaptured có rủi ro cao vì liên quan tiền và event bất đồng bộ.

Các chiều cần kiểm tra:
- Order ID đúng/sai.
- Payment operation ID đúng/sai.
- Amount khớp/thấp/cao.
- Currency khớp/sai.
- Event mới/trùng/cũ.
- Chữ ký nguồn hợp lệ/không hợp lệ.
- State hiện tại đang chờ/đã hủy/đã trả tiền.

Test cần xác minh:
- State chỉ chuyển sang PAID khi event hợp lệ.
- Payment record được tạo đúng một lần.
- OrderPaid được phát sau khi transaction commit.
- Reservation không bị giải phóng nhầm.
- Event không hợp lệ được reject/quarantine theo policy.

## 27. Sinh test cho RetryPayment

Retry là transition có thể tạo vòng lặp. Guard thường gồm:
- Order đang PAYMENT_FAILED.
- Chưa vượt retry limit.
- Payment window còn hiệu lực.
- Không có payment attempt đang pending.
- Actor hoặc scheduler có quyền.

Test:
- Retry đầu tiên được chấp nhận.
- Retry khi state không phải PAYMENT_FAILED bị từ chối.
- Retry vượt limit bị từ chối.
- Retry sau deadline bị từ chối hoặc chuyển sang policy xử lý hết hạn.
- Hai retry đồng thời chỉ tạo một attempt hợp lệ.
- Retry không dùng lại operation ID theo cách gây duplicate charge nếu policy yêu cầu attempt mới.

Không chỉ kiểm tra số lần gọi provider. Cần kiểm tra attempt ID, operation ID và trạng thái order.

## 28. Sinh test cho DispatchOrder và ConfirmDelivery

DispatchOrder:
- Chỉ từ PROCESSING.
- Có tracking ID và carrier hợp lệ.
- Không dispatch hai lần cho cùng shipment.
- Không dispatch nếu fulfillment chưa hoàn tất.

ConfirmDelivery:
- Chỉ từ SHIPPED.
- Event phải tham chiếu đúng tracking/shipment.
- Event phải thuộc đúng order.
- Duplicate delivery event không tạo thêm side effect.
- Event cũ không làm thay đổi state sau một transition mới hơn.

Test negative nên kiểm tra cả state lẫn shipment record. Một tracking ID sai không được phép đánh dấu order khác là DELIVERED.

## 29. Sinh test cho refund lifecycle

Refund có thể thất bại độc lập với order. Mô hình cần tách:
- Yêu cầu refund.
- Provider nhận refund operation.
- Refund thành công.
- Refund thất bại.
- Retry refund.

Test:
- Refund chỉ được yêu cầu khi state và policy cho phép.
- Refund amount không vượt amount đã capture trừ các refund trước.
- RefundSucceeded phải khớp refund operation.
- RefundFailed ghi nhận error category.
- RetryRefund tạo attempt mới theo policy.
- Duplicate RefundSucceeded không ghi refund hai lần.
- Order không được coi là REFUNDED trước khi provider xác nhận.

Nếu hỗ trợ partial refund, model nên có refund amount cumulative và invariant tổng refund không vượt số tiền đã capture.

## 30. Event duplicate và idempotency

Event delivery thường có thể lặp lại. Với mỗi event quan trọng, xác định idempotency key hoặc event ID.

Test duplicate nên:
1. Tạo order ở source state.
2. Gửi event hợp lệ lần đầu.
3. Xác minh transition và side effect.
4. Gửi lại đúng event ID và payload.
5. Xác minh state không đổi thêm và side effect không nhân đôi.

Thêm biến thể:
- Cùng event ID nhưng payload khác.
- Cùng payment operation ID nhưng event ID khác.
- Event ID mới nhưng operation ID cũ.
- Duplicate đến đồng thời.

Các trường hợp này có thể cần conflict/quarantine thay vì xử lý như duplicate hợp lệ. Expected phải dựa trên idempotency contract.

## 31. Event đến sai thứ tự hoặc đến muộn

Event có thể tới sau khi aggregate đã chuyển state:
- PaymentDeclined tới sau PaymentCaptured.
- PaymentCaptured tới sau khi order đã CANCELLED.
- ConfirmDelivery tới trước DispatchOrder do event ordering sai.
- RefundSucceeded tới sau khi refund đã được ghi nhận.

Test cần xác định:
- Có sequence/version để phát hiện event cũ không?
- Event bị bỏ qua, retry, quarantine hay đưa manual review?
- State có được giữ nguyên không?
- Có audit record để điều tra không?
- Có side effect nào bị cấm không?

Không giả định broker luôn giao event đúng thứ tự nếu hệ thống không bảo đảm điều đó.

## 32. Timeout và kết quả thanh toán không xác định

Một timeout không chứng minh payment thất bại. Provider có thể đã capture nhưng response bị mất.

Test scenario:
- Order ở PENDING_PAYMENT.
- Client gửi capture request.
- Provider thực hiện capture.
- Response bị timeout trước khi ứng dụng nhận.
- Client retry cùng idempotency key hoặc hệ thống reconcile.

Expected:
- Không capture lần hai.
- Order chỉ ghi một payment.
- Hệ thống truy vấn hoặc reconcile trạng thái provider.
- Order không chuyển CANCELLED chỉ vì timeout chưa rõ kết quả.

Đây là test quan trọng để kiểm tra unknown outcome và idempotency. Cần mô phỏng provider theo trạng thái thực tế, không chỉ trả timeout trước khi có side effect.

## 33. Race giữa PaymentCaptured và CancelOrder

Hai thao tác có thể đến gần như đồng thời:
- Buyer yêu cầu hủy khi order đang PENDING_PAYMENT.
- Provider gửi PaymentCaptured cho cùng order.

Kết quả phải tuân theo serialization/version policy. Có thể:
- Cancel commit trước, payment event sau bị reconcile/refund theo policy.
- PaymentCaptured commit trước, cancel phải chuyển sang refund flow hoặc bị từ chối.

Không được:
- Order CANCELLED nhưng payment đã capture mà không có quy trình hoàn tiền.
- Payment record được tạo hai lần.
- Inventory reservation vừa release vừa được fulfillment dùng.

Test cần điều khiển hai thao tác cùng đọc một version và tạo interleaving lặp lại. Xác minh invariant cuối cùng, không chỉ kết quả HTTP của một request.

## 34. Transaction, outbox và domain event

Transition state và domain event thường phải nhất quán:
- Cập nhật order state.
- Ghi payment/refund/shipment record.
- Ghi outbox event trong cùng transaction.
- Commit.
- Publisher phát event sau commit.

Test cần mô phỏng lỗi:
- Transaction rollback trước commit.
- Commit thành công nhưng publisher chưa chạy.
- Publisher gửi event rồi crash trước khi đánh dấu đã gửi.
- Consumer nhận event duplicate.

Expected:
- Không có event công bố cho state chưa commit.
- Outbox không mất event sau commit.
- Publish lại không tạo side effect duplicate ở consumer.
- State và event payload phản ánh cùng version/amount.

Không chỉ assert mock publisher được gọi. Integration test cần kiểm tra transaction và outbox thật nếu đó là semantics của hệ thống.

## 35. Kiểm tra inventory qua lifecycle

Order lifecycle có thể tác động inventory:
- SubmitOrder giữ reservation.
- Cancel trước fulfillment giải phóng reservation.
- PaymentDeclined giữ hoặc giải phóng reservation theo policy.
- StartFulfillment chuyển reservation sang allocated.
- Dispatch giảm allocated/on-hand theo quy tắc kho.
- Refund không tự động cộng lại tồn kho nếu hàng chưa được return và kiểm nhận.

Không suy luận rằng REFUNDED đồng nghĩa inventory được hoàn lại. Refund tiền và restock hàng là hai quy trình có điều kiện khác nhau.

Test cần kiểm tra quantity và reservation ledger sau từng transition có side effect kho. Dùng invariant như tổng reserved không vượt available và một reservation chỉ được release một lần.

## 36. Test state path với chuỗi hợp lệ

Một happy path xuyên suốt:

~~~text
DRAFT
  --SubmitOrder-->
PENDING_PAYMENT
  --PaymentCaptured-->
PAID
  --StartFulfillment-->
PROCESSING
  --DispatchOrder-->
SHIPPED
  --ConfirmDelivery-->
DELIVERED
~~~

Test path này xác minh các thành phần tích hợp, nhưng không thay thế test riêng từng transition. Khi fail, ghi state trace để xác định bước đầu tiên sai.

Một path khác:

~~~text
DRAFT
  --SubmitOrder-->
PENDING_PAYMENT
  --PaymentDeclined-->
PAYMENT_FAILED
  --RetryPayment-->
PENDING_PAYMENT
  --PaymentCaptured-->
PAID
~~~

Path refund:

~~~text
PAID
  --CancelBeforeFulfillment-->
REFUND_PENDING
  --RefundFailed-->
REFUND_FAILED
  --RetryRefund-->
REFUND_PENDING
  --RefundSucceeded-->
REFUNDED
~~~

## 37. Sinh chuỗi command có kiểm soát

Model-based testing có thể sinh chuỗi command:
- SubmitOrder.
- PaymentCaptured.
- PaymentDeclined.
- RetryPayment.
- CancelOrder.
- StartFulfillment.
- DispatchOrder.
- ConfirmDelivery.
- RequestRefund.
- RetryRefund.

Sau mỗi command:
1. Áp dụng command lên model tham chiếu.
2. Gửi command tương ứng tới system under test.
3. Đọc state thực tế.
4. So sánh state model và state thực tế.
5. Kiểm tra invariant.
6. Ghi lại sequence nếu sai lệch.

Generator phải tạo cả command hợp lệ và không hợp lệ. Nếu chỉ sinh command hợp lệ, test không kiểm tra được khả năng từ chối transition sai.

## 38. Shrinking chuỗi thất bại

Khi chuỗi dài làm test fail, rút gọn để tìm sequence tối thiểu:
- Bỏ command không ảnh hưởng.
- Giảm số lần retry.
- Bỏ entity không liên quan.
- Giữ lại event order/concurrency cần thiết.
- Giữ state và version làm phát sinh lỗi.

Ví dụ chuỗi 20 command có thể rút còn:

~~~text
SubmitOrder
PaymentCaptured(eventId=E1)
PaymentCaptured(eventId=E1)
~~~

Nếu duplicate event làm payment record tăng lên hai, sequence tối thiểu này đủ để mô tả defect. Không bỏ event thứ hai hoặc đổi ID khi shrink.

## 39. Bảng test tổng hợp theo transition và rủi ro

| Nhóm | Test đại diện | Rủi ro được phát hiện |
|---|---|---|
| Submit | Input hợp lệ/invalid, stock boundary | Tạo đơn sai hoặc giữ hàng quá mức |
| Payment | Capture, decline, amount/currency mismatch | Ghi nhận tiền sai |
| Retry | Retry limit, concurrent retry | Tạo nhiều payment attempt |
| Cancel | Hủy theo state/actor | Hủy đơn đã fulfillment hoặc đã giao |
| Fulfillment | Start, dispatch guard | Giao hàng trước thanh toán |
| Delivery | Tracking mismatch, duplicate, stale event | Đánh dấu nhầm đơn đã giao |
| Refund | Success/failure/retry/duplicate | Hoàn tiền sai hoặc lặp |
| Concurrency | Capture và cancel cùng lúc | State/payment/inventory không nhất quán |
| Messaging | Outbox, redelivery, out-of-order | Mất hoặc áp dụng event nhiều lần |

## 40. Traceability từ requirement tới test

Mỗi test cần có liên kết:

| Requirement | Transition/Invariant | Test ID | Evidence |
|---|---|---|---|
| ORD-LIFE-01 | DRAFT → PENDING_PAYMENT | ORD-SUB-001 | Order state + reservation |
| PAY-IDEMP-02 | PaymentCaptured idempotent | ORD-PAY-012 | Payment count + outbox |
| ORD-CANCEL-04 | DELIVERED không thể hủy | ORD-INV-005 | State remains DELIVERED |
| SHIP-STATE-03 | Chỉ PROCESSING mới dispatch | ORD-SHIP-INV-002 | Không có shipment |
| REFUND-05 | Refund success xác nhận REFUNDED | ORD-REF-009 | Refund ledger + event |
| ORD-CONC-02 | Không mất transition khi cạnh tranh | ORD-RACE-001 | Version + final invariants |

Traceability phải thể hiện cả transition đã test và transition/guard còn thiếu. Không dùng tổng số test làm đại diện cho coverage.

## 41. Chọn test theo rủi ro

Ưu tiên cao:
- Payment capture và refund.
- Idempotency và unknown outcome.
- Authorization và tenant ownership.
- Cancel/payment race.
- Inventory reservation/release.
- Outbox/transaction consistency.
- Dispatch/delivery event sai đơn hoặc sai thứ tự.

Ưu tiên tiếp theo:
- Retry limit.
- Validation field.
- State transition ít side effect.
- Metadata và notification.

Rủi ro nên được đánh giá theo tác động, khả năng xảy ra, mức độ khó phát hiện và khả năng phục hồi. Một transition ít xảy ra nhưng có thể gây double charge vẫn có thể ưu tiên cao.

## 42. Phân tầng test theo mục tiêu

| Tầng | Test phù hợp |
|---|---|
| Unit | Transition function, guard, state model và invariant thuần |
| Component | Order service, authorization, orchestration và side effect qua fake |
| Integration | Database transaction, optimistic locking, outbox, broker và provider adapter |
| Contract | Payment, carrier, fulfillment event và API schema/semantics |
| End-to-end | Submit, pay, fulfill, ship, deliver và refund path trọng yếu |

Unit test nên bao phủ nhiều biến thể state/guard với tốc độ nhanh. Integration test xác minh semantics của persistence và messaging. E2E tập trung vào số ít path quan trọng.

## 43. Test data và fixture cho lifecycle

Fixture cần thể hiện rõ:
- Order ID và tenant/customer.
- Current state và version.
- Order lines, total và currency.
- Inventory reservation.
- Payment attempt/operation.
- Shipment/tracking.
- Refund operation.
- Processed event IDs.

Không để builder tự tạo một payment hoặc shipment ngầm nếu test không cần. Fixture mặc định nên hợp lệ, còn trạng thái quan trọng phải khai báo rõ trong test.

Với test event duplicate, cố định event ID. Với test race, tạo cùng version ban đầu và điều khiển barrier. Với test thời hạn, inject clock.

## 44. Expected result và oracle

Expected result cần kiểm tra hơn một state label:
- State đích.
- State version.
- Record/ledger đã ghi.
- Inventory quantity/reservation.
- Domain event/outbox.
- Không có side effect bị cấm.
- Error code hoặc quarantine result nếu reject.

Oracle nên độc lập với production transition function. Có thể dùng transition table được review, test model riêng hoặc expected examples được nghiệp vụ xác nhận.

Không tính expected bằng cách gọi cùng function chuyển trạng thái của production rồi so sánh với chính output của nó.

## 45. Test tính nhất quán sau transition bị từ chối

Với invalid transition, kiểm tra:
- State không đổi.
- Version không tăng nếu contract chỉ tăng khi transition commit.
- Không tạo payment/refund/shipment record.
- Không phát event thành công.
- Audit/rejection record được ghi nếu policy yêu cầu.
- Event bị reject/quarantine có thể truy vết.

Một transition bị từ chối có thể vẫn tạo audit event. Phân biệt audit/rejection record với domain event thể hiện thay đổi state.

## 46. Quan sát và chẩn đoán state trace

Khi test path thất bại, ghi trace có cấu trúc:

~~~text
Order: ORD-TEST-17
Initial state: DRAFT, version=1
Step 1: SubmitOrder
Expected: PENDING_PAYMENT, actual: PENDING_PAYMENT
Step 2: PaymentCaptured(EVT-9)
Expected: PAID, actual: PAYMENT_FAILED
First divergence: Step 2
Payment operation: PAY-3
Correlation ID: CORR-TEST-22
~~~

Trace nên nêu bước đầu tiên lệch khỏi model. Không chỉ in state cuối vì nhiều transition trước đó có thể đã sai.

Không ghi token, payment credential hoặc dữ liệu cá nhân thật vào log test. Dùng ID giả lập và dữ liệu đã làm sạch.

## 47. Kiểm tra terminal state

Terminal state cần test:
- DELIVERED không nhận CancelOrder thông thường.
- CANCELLED không nhận PaymentCaptured để chuyển thành PAID.
- REFUNDED không nhận RefundSucceeded duplicate để tạo thêm ledger.

Nếu sản phẩm có quy trình hậu giao hàng như return/refund, không mở lại lifecycle transition thông thường. Tạo return aggregate hoặc quy trình riêng với trạng thái và contract riêng.

Test terminal state cần xác minh cả state lẫn side effect. Một event cũ có thể tới sau terminal state; hệ thống cần bỏ qua hoặc quarantine mà không làm sai ledger.

## 48. Kiểm tra transition pair và chuỗi retry

Một số cặp transition quan trọng:
- PAYMENT_FAILED → PENDING_PAYMENT → PAID.
- REFUND_FAILED → REFUND_PENDING → REFUNDED.
- PAID → PROCESSING → SHIPPED.
- SHIPPED → DELIVERED.

Test retry cần kiểm tra:
- Attempt ID mới hay operation ID được giữ theo contract.
- Retry count và backoff.
- Không có hai attempt đồng thời ngoài ý muốn.
- Lỗi permanent không bị retry.
- Lỗi transient có thể retry.
- Hết retry limit thì state/queue được xử lý rõ.

Không sinh chuỗi retry vô hạn trong test. Đặt giới hạn và virtual clock để kiểm tra chính xác.

## 49. Kiểm tra rollback và compensation

Transition có nhiều side effect có thể thất bại một phần. Ví dụ:
- Order chuyển state nhưng reservation release thất bại.
- Payment capture thành công nhưng ghi order state thất bại.
- Refund request được gửi nhưng provider timeout.
- Dispatch được ghi nhưng outbox publish thất bại.

Xác định side effect nào nằm trong transaction và side effect nào cần compensation. Test:
- Transaction rollback giữ state cũ.
- Outbox giữ event sau commit để publish lại.
- Compensation idempotent.
- Unknown provider outcome được reconcile.
- Không đánh dấu hoàn tất trước khi có confirmation.

Không giả định mọi external side effect có thể rollback. Với provider đã capture tiền, hệ thống thường cần refund/compensation hoặc reconciliation.

## 50. Thay đổi mô hình và tác động tới test

Khi thêm/bỏ state hoặc transition:
1. Cập nhật state model.
2. Cập nhật transition table và guard.
3. Xác định transition cũ bị ảnh hưởng.
4. Bổ sung invalid transition và terminal-state test.
5. Cập nhật model-based generator.
6. Cập nhật traceability.
7. Chạy regression cho path và side effect liên quan.

Không chỉ sửa sơ đồ. Mô hình, test data, expected result và contract event phải đồng bộ.

## 51. Các lỗi thường gặp khi mô hình hóa lifecycle

1. **State và event bị trộn lẫn.** Ví dụ coi PaymentCaptured là state.
2. **Không định nghĩa terminal state.** Đơn đã giao vẫn nhận lệnh hủy thông thường.
3. **Thiếu guard.** Event đúng tên nhưng sai amount vẫn được áp dụng.
4. **Chỉ test happy path.** Không có invalid transition.
5. **Chỉ test state coverage.** State được dựng trực tiếp nhưng transition không được kiểm tra.
6. **Không test duplicate.** Side effect có thể chạy nhiều lần.
7. **Giả định event luôn đúng thứ tự.** Event cũ có thể ghi đè state mới.
8. **Không kiểm tra version/concurrency.** Hai transition ghi đè nhau.
9. **Chỉ assert exception.** State hoặc ledger vẫn có thể bị thay đổi.
10. **Trộn refund và restock.** Hoàn tiền không đồng nghĩa hàng đã được nhập lại kho.
11. **Model dùng chung production logic.** Oracle lặp lại cùng defect.
12. **Sinh mọi path vô hạn.** Chi phí test tăng mà không có tiêu chí rủi ro.
13. **Không ghi trace.** Khó tìm bước đầu tiên sai.
14. **Không truy vết requirement.** Không biết transition nào còn thiếu bằng chứng.

## 52. Checklist xây dựng state model

- [ ] Tập state được định nghĩa và có ý nghĩa nghiệp vụ.
- [ ] State ban đầu và terminal state rõ ràng.
- [ ] Command và event được phân biệt.
- [ ] Mỗi transition có source, trigger và target.
- [ ] Actor/nguồn event được xác định.
- [ ] Guard và precondition được mô tả.
- [ ] Side effect và domain event được liệt kê.
- [ ] Invalid transition quan trọng được xác định.
- [ ] Invariant được viết rõ.
- [ ] Version/concurrency policy được xác định.
- [ ] Refund, return và partial fulfillment được phân biệt khi cần.

## 53. Checklist sinh test

- [ ] Mỗi transition hợp lệ có test happy path.
- [ ] Guard quan trọng có case true/false.
- [ ] Boundary của guard được kiểm tra.
- [ ] Invalid transition có test.
- [ ] State coverage và transition coverage được báo riêng.
- [ ] Transition pair/path quan trọng được kiểm tra.
- [ ] Duplicate và stale event được kiểm tra.
- [ ] Actor không có quyền bị từ chối.
- [ ] State, version và side effect được xác minh.
- [ ] Test concurrency điều khiển được interleaving.
- [ ] Expected result đến từ model độc lập.
- [ ] Requirement/transition/test có traceability.

## 54. Checklist chất lượng test và vận hành

- [ ] Fixture khai báo rõ state ban đầu.
- [ ] Event ID/operation ID ổn định trong test duplicate.
- [ ] Clock được điều khiển cho deadline/retry.
- [ ] Database/outbox/broker được kiểm tra ở tầng phù hợp.
- [ ] Test không phụ thuộc thứ tự chạy.
- [ ] Cleanup không xóa dữ liệu ngoài test.
- [ ] Failure report có state trace và correlation ID.
- [ ] Không ghi secret hoặc dữ liệu cá nhân vào log.
- [ ] Model thay đổi kéo theo test và traceability update.

## 55. Bài tập áp dụng

Một cửa hàng trực tuyến cần hỗ trợ:
- Đặt đơn và chờ thanh toán.
- Thanh toán có thể thành công, thất bại hoặc timeout chưa rõ kết quả.
- Người mua có thể hủy trước khi fulfillment bắt đầu.
- Kho giữ hàng khi đơn được gửi.
- Fulfillment đóng gói và bàn giao carrier.
- Carrier gửi event giao hàng.
- Đơn đã thanh toán có thể yêu cầu hoàn tiền trước khi giao.

Hãy thực hiện:

1. Xác định tập state, state ban đầu và terminal state.
2. Vẽ sơ đồ state transition.
3. Viết transition table gồm trigger, actor, guard, target và side effect.
4. Xác định ít nhất tám invalid transition.
5. Viết invariant cho payment, inventory, shipment và refund.
6. Sinh test case cho từng transition hợp lệ.
7. Sinh test guard boundary và decision table cho CancelOrder.
8. Thiết kế test duplicate PaymentCaptured và RefundSucceeded.
9. Thiết kế race test giữa PaymentCaptured và CancelOrder.
10. Tạo một model tham chiếu độc lập và sinh chuỗi command có giới hạn.
11. Tính state/transition coverage và nêu giới hạn của từng số đo.
12. Viết traceability matrix từ requirement tới transition và test.

**Tiêu chí tự đánh giá:** Mô hình có state/transition rõ; guard và invariant nhất quán; test bao phủ transition hợp lệ và invalid; dữ liệu kích hoạt đúng điều kiện; oracle độc lập; duplicate, stale event và concurrency được xử lý; side effect được kiểm tra; coverage và traceability có thể giải thích.

Mô hình hóa vòng đời đơn hàng biến các quy tắc rời rạc thành một hệ thống trạng thái có thể kiểm tra. Khi mỗi transition có trigger, guard, target, side effect và invariant rõ ràng, nhóm có thể sinh test một cách có hệ thống, ưu tiên các đường đi rủi ro cao và duy trì bằng chứng khi quy trình nghiệp vụ thay đổi.
