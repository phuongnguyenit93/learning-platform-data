# Thiết kế port theo nhu cầu nghiệp vụ của bên sử dụng

Trong Clean Architecture, **port** là hợp đồng mô tả một khả năng mà một thành phần cần từ bên ngoài, hoặc cách một thành phần cho phép bên ngoài yêu cầu nó thực hiện công việc. Một port tốt được thiết kế theo **mục tiêu và ngôn ngữ của bên sử dụng hợp đồng**. Nó diễn tả điều bên sử dụng cần hoàn thành, không sao chép API, cấu trúc dữ liệu hay cách tổ chức của công nghệ sẽ cung cấp khả năng đó.

Bài thuộc chương **Ranh giới kiến trúc** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng đến việc tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

**Nguyên tắc cốt lõi:** bên cần một khả năng nên sở hữu hợp đồng mô tả nhu cầu của mình; bên cung cấp khả năng viết adapter để thực hiện hợp đồng đó. Nhờ vậy, chính sách phía trong kiểm soát ngôn ngữ của ranh giới, còn công nghệ phía ngoài có thể thay đổi sau adapter.

## 1. Port là hợp đồng tại ranh giới

Port không đơn thuần là một interface có nhiều phương thức. Nó xác định **điều gì được yêu cầu, dữ liệu nào có ý nghĩa, kết quả nào có thể xảy ra và trách nhiệm nào thuộc về mỗi bên**.

Trong Clean Architecture thường có hai hướng giao tiếp:

- **Input port (primary port):** hợp đồng mà application cung cấp để một tác nhân bên ngoài yêu cầu thực hiện mục tiêu. Ví dụ: `RequestRefund.execute(command)` hoặc `RegisterLearner.execute(command)`. Controller, CLI handler hay message consumer là adapter gọi input port.
- **Output port (secondary port):** hợp đồng mà application cần một khả năng bên ngoài cung cấp. Ví dụ: đọc khoản thanh toán, yêu cầu hoàn tiền, lấy thời gian hoặc gửi thông báo. Persistence adapter hay API adapter triển khai output port.

~~~mermaid
flowchart LR
    ACTOR["HTTP / CLI / Message"] --> IN["Input port<br/>RequestRefund"]
    IN --> UC["Application Use Case"]
    UC --> OUT["Output port<br/>RefundProcessor"]
    ADAPTER["Payment provider adapter"] --> OUT
    ADAPTER --> PROVIDER["Payment SDK / API"]
~~~

Sơ đồ biểu diễn hai loại boundary. Input adapter gọi vào application qua input port; application gọi ra ngoài qua output port. Adapter phía ngoài phụ thuộc vào hợp đồng do application sở hữu, tuân theo **Dependency Rule**.

Port có thể là interface, abstract class, function type hoặc một hợp đồng message tùy ngôn ngữ. Tên gọi và cú pháp không quan trọng bằng ba điều:

1. Hợp đồng thể hiện đúng nhu cầu của bên sử dụng.
2. Hợp đồng không làm lộ chi tiết chỉ thuộc bên cung cấp.
3. Các bên hiểu cùng một ngữ nghĩa về kết quả, lỗi, tính nhất quán và vòng đời thao tác.

## 2. “Bên sử dụng” là ai và vì sao họ nên sở hữu port?

Khi thiết kế output port, **consumer** thường là Use Case hoặc chính sách phía trong đang cần một dịch vụ. Provider là database, dịch vụ thanh toán, hệ thống file, message broker hoặc API bên ngoài có khả năng đáp ứng yêu cầu đó.

Ví dụ, Use Case hoàn tiền cần yêu cầu một khoản hoàn tiền. Nhà cung cấp hiện tại là Stripe. Nếu đặt interface theo API Stripe, application sẽ phải hiểu những khái niệm như PaymentIntent, RefundCreateParams hoặc SDK exception. Khi thay provider, mã chính sách có thể bị ảnh hưởng.

Nếu application sở hữu port, nó diễn đạt nhu cầu của tác vụ:

~~~typescript
// application/ports/RefundProcessor.ts
export type RefundRequest = {
  paymentId: string;
  amountMinor: number;
  currency: string;
  reason: "DUPLICATE" | "CUSTOMER_REQUEST" | "OTHER";
  idempotencyKey: string;
};

export type RefundDecision =
  | { kind: "ACCEPTED"; processorReference: string }
  | { kind: "PENDING"; processorReference: string }
  | { kind: "REJECTED"; reason: "NOT_REFUNDABLE" | "DECLINED" };

export interface RefundProcessor {
  requestRefund(request: RefundRequest): Promise<RefundDecision>;
}
~~~

Port sử dụng ngôn ngữ của quy trình hoàn tiền: `paymentId`, số tiền, lý do và khóa chống lặp. Nó không yêu cầu Use Case biết endpoint, tên SDK hay kiểu đối tượng của nhà cung cấp.

### Sở hữu hợp đồng không có nghĩa là một bên được độc quyền sửa nó

Consumer định nghĩa hợp đồng dựa trên trách nhiệm của nó. Khi nhu cầu của consumer thay đổi, port có thể thay đổi; adapter và các implementation cần được cập nhật để tiếp tục đáp ứng hợp đồng. Đây là một thay đổi có chủ đích tại boundary.

Nếu provider có API mới nhưng nhu cầu nghiệp vụ không đổi, adapter hấp thụ thay đổi đó và giữ nguyên port. Đây là lợi ích quan trọng của việc để consumer sở hữu hợp đồng.

## 3. Bắt đầu từ nhu cầu, không bắt đầu từ công nghệ

Trước khi viết interface, hãy mô tả tác vụ bằng ngôn ngữ của nghiệp vụ:

> “Use Case hoàn tiền cần gửi một yêu cầu hoàn tiền cho khoản thanh toán, nhận biết yêu cầu được chấp nhận, đang chờ hay bị từ chối, và có thể gửi lại an toàn khi xảy ra timeout.”

Từ câu này, có thể rút ra các yêu cầu của port:

- Nhận **ID khoản thanh toán nội bộ**, không bắt Use Case biết ID riêng của provider.
- Nhận số tiền và đơn vị tiền tệ theo mô hình ứng dụng/domain.
- Nhận lý do hoàn tiền thuộc ngôn ngữ nghiệp vụ.
- Có khóa idempotency để retry không tạo hai khoản hoàn tiền.
- Trả về các trạng thái ổn định mà Use Case có thể xử lý.
- Không làm rò rỉ exception, response hoặc object SDK.

Một quy trình thiết kế thực tế:

1. Xác định **consumer**: Use Case, domain service hay adapter nào đang cần khả năng?
2. Viết rõ **mục tiêu** mà consumer cần hoàn thành.
3. Liệt kê **thông tin đầu vào tối thiểu** và những kết quả mà consumer cần phân biệt.
4. Chọn tên phương thức bằng **ngôn ngữ nghiệp vụ**.
5. Xác định các bảo đảm của hợp đồng: nguyên tử, idempotency, timeout, retry, thứ tự và tính nhất quán.
6. Kiểm tra chữ ký có lộ kiểu dữ liệu hoặc lỗi của provider không.
7. Viết fake implementation để xem Use Case có thể kiểm thử độc lập không.
8. Sau cùng mới viết adapter ánh xạ hợp đồng sang công nghệ cụ thể.

Không nên thiết kế port bằng cách mở tài liệu SDK trước rồi sao chép nguyên chữ ký vào application. Hãy xác định nhu cầu trước, sau đó mới xem provider có thể đáp ứng bằng cách nào.

## 4. Port nên nói ngôn ngữ nghiệp vụ thay vì CRUD chung chung

Một port được thiết kế theo nhu cầu thường có thao tác mang ý nghĩa cụ thể của Use Case.

| Thiết kế phản ánh consumer | Thiết kế phản ánh cơ chế/provider |
| --- | --- |
| `requestRefund(paymentId, amount, reason)` | `post("/v1/refunds", payload)` |
| `reserveSeatForEnrollment(courseId, learnerId)` | `updateCourseRow(id, fields)` |
| `findEligibleCoursesForLearner(learnerId)` | `select(table, where, joins)` |
| `sendEnrollmentConfirmation(learner, course)` | `send(templateId, variables, providerOptions)` |
| `recordSuccessfulPayment(orderId, receipt)` | `insert("payments", row)` |

Các thao tác CRUD không sai trong mọi trường hợp. Chúng phù hợp khi consumer thật sự cần một abstraction lưu trữ tổng quát và ngữ nghĩa CRUD là đủ. Tuy nhiên, nếu Use Case phải ghép nhiều lệnh chung để diễn tả một mục tiêu nghiệp vụ, port có thể đang đặt ở sai mức trừu tượng.

Ví dụ, `PaymentRepository.updateStatus("REFUNDED")` chỉ thay một trường dữ liệu, không nói rõ liệu provider đã chấp nhận hoàn tiền hay chưa, thao tác có idempotent không và khoản hoàn tiền nào đang được xử lý. Một port `requestRefund(...)` thể hiện rõ hơn mục tiêu và hợp đồng.

### Tránh biến port thành bản sao của API bên ngoài

~~~typescript
// Không nên: application bị buộc phải biết API của provider
export interface StripeRefundClient {
  refunds: {
    create(
      params: Stripe.RefundCreateParams,
      options?: Stripe.RequestOptions
    ): Promise<Stripe.Response<Stripe.Refund>>;
  };
}
~~~

Use Case giờ phải biết kiểu của Stripe SDK, cấu trúc request và response của Stripe. Khi đổi provider hoặc phiên bản SDK, thay đổi có thể lan vào application.

Thiết kế port theo nhu cầu:

~~~typescript
// Nên: hợp đồng do application sở hữu
export interface RefundProcessor {
  requestRefund(request: RefundRequest): Promise<RefundDecision>;
}
~~~

Adapter sẽ chuyển đổi yêu cầu này sang SDK cụ thể. Provider có thể thay đổi endpoint hoặc cấu trúc response mà Use Case không cần biết.

## 5. Ví dụ xuyên suốt: Use Case yêu cầu hoàn tiền

Giả sử nền tảng học tập cần hỗ trợ hoàn lại phí đăng ký khóa học. Use Case `RequestRefund` phải:

1. Nhận yêu cầu hoàn tiền từ nhân viên hoặc quy trình được cấp quyền.
2. Tìm khoản thanh toán và kiểm tra trạng thái có thể hoàn.
3. Xác nhận số tiền yêu cầu không vượt quá phần còn được hoàn.
4. Gửi yêu cầu đến hệ thống thanh toán.
5. Ghi nhận kết quả hoàn tiền.
6. Trả kết quả cho adapter trình bày.

Mục tiêu của ví dụ là thể hiện cách **Use Case định nghĩa các port mà nó cần**, còn adapter thực hiện giao tiếp với hệ thống lưu trữ và nhà cung cấp thanh toán.

### 5.1. Domain giữ quy tắc hoàn tiền

~~~typescript
// domain/Payment.ts
export type Money = {
  minorUnits: number;
  currency: string;
};

export class RefundNotAllowed extends Error {
  constructor(readonly code: "PAYMENT_NOT_CAPTURED" | "INVALID_AMOUNT" | "CURRENCY_MISMATCH" | "EXCEEDS_REMAINING") {
    super(code);
  }
}

export class Payment {
  constructor(
    readonly id: string,
    readonly amount: Money,
    readonly refundedMinorUnits: number,
    readonly captured: boolean
  ) {}

  assertCanRefund(request: Money): void {
    if (!this.captured) {
      throw new RefundNotAllowed("PAYMENT_NOT_CAPTURED");
    }
    if (request.currency !== this.amount.currency) {
      throw new RefundNotAllowed("CURRENCY_MISMATCH");
    }
    if (!Number.isInteger(request.minorUnits) || request.minorUnits <= 0) {
      throw new RefundNotAllowed("INVALID_AMOUNT");
    }

    const remaining = this.amount.minorUnits - this.refundedMinorUnits;
    if (request.minorUnits > remaining) {
      throw new RefundNotAllowed("EXCEEDS_REMAINING");
    }
  }
}
~~~

Entity biết khoản thanh toán đã được thu tiền chưa, tổng số tiền và số tiền đã hoàn. Nó không biết provider là Stripe, Adyen hay hệ thống nội bộ. Các quy tắc như số tiền phải dương, đúng loại tiền và không vượt phần còn lại thuộc chính sách miền.

### 5.2. Application định nghĩa các port theo mục tiêu của Use Case

~~~typescript
// application/RequestRefund.ts
import { Money, Payment } from "../domain/Payment";

export type RefundReason =
  | "DUPLICATE"
  | "CUSTOMER_REQUEST"
  | "OTHER";

export type RefundRequest = {
  paymentId: string;
  amount: Money;
  reason: RefundReason;
  idempotencyKey: string;
};

export type RefundDecision =
  | { kind: "ACCEPTED"; processorReference: string }
  | { kind: "PENDING"; processorReference: string }
  | { kind: "REJECTED"; reason: "NOT_REFUNDABLE" | "DECLINED" };

export interface RefundablePaymentReader {
  findById(paymentId: string): Promise<Payment | null>;
}

export interface RefundProcessor {
  requestRefund(request: RefundRequest): Promise<RefundDecision>;
}

export type RefundRecord = {
  id: string;
  paymentId: string;
  amount: Money;
  reason: RefundReason;
  status: "ACCEPTED" | "PENDING";
  processorReference: string;
};

export interface RefundRecordWriter {
  record(refund: RefundRecord): Promise<void>;
}

export type RequestRefundInput = {
  // Giữ nguyên requestId khi retry cùng một thao tác hoàn tiền.
  requestId: string;
  paymentId: string;
  amount: Money;
  reason: RefundReason;
};

export type RequestRefundOutput = {
  refundId: string;
  status: "ACCEPTED" | "PENDING";
};

export class RequestRefund {
  constructor(
    private readonly payments: RefundablePaymentReader,
    private readonly processor: RefundProcessor,
    private readonly refunds: RefundRecordWriter
  ) {}

  async execute(input: RequestRefundInput): Promise<RequestRefundOutput> {
    if (!input.requestId.trim()) {
      throw new Error("INVALID_REQUEST_ID");
    }

    const payment = await this.payments.findById(input.paymentId);
    if (!payment) {
      throw new Error("PAYMENT_NOT_FOUND");
    }

    payment.assertCanRefund(input.amount);

    const refundId = input.requestId;
    const decision = await this.processor.requestRefund({
      paymentId: payment.id,
      amount: input.amount,
      reason: input.reason,
      idempotencyKey: refundId
    });

    if (decision.kind === "REJECTED") {
      throw new Error(decision.reason);
    }

    await this.refunds.record({
      id: refundId,
      paymentId: payment.id,
      amount: input.amount,
      reason: input.reason,
      status: decision.kind,
      processorReference: decision.processorReference
    });

    return { refundId, status: decision.kind };
  }
}
~~~

Nhìn vào các interface, có thể thấy mỗi port biểu đạt một nhu cầu riêng:

- `RefundablePaymentReader`: Use Case cần biết khoản thanh toán có tồn tại và trạng thái miền của nó.
- `RefundProcessor`: Use Case cần yêu cầu hoàn tiền và phân biệt kết quả được chấp nhận, đang chờ hoặc bị từ chối.
- `RefundRecordWriter`: Use Case cần lưu lại kết quả nghiệp vụ của yêu cầu.
- `requestId`: input boundary cung cấp một định danh ổn định cho cùng thao tác; consumer phải giữ nguyên giá trị này khi retry.

Không port nào yêu cầu application biết SQL, HTTP, SDK thanh toán hoặc cấu trúc bảng. Các DTO và kiểu kết quả được định nghĩa theo ngữ nghĩa của application.

**Giới hạn của ví dụ:** thao tác gọi provider rồi ghi bản ghi hoàn tiền là một quy trình có thể gặp lỗi một phần. Trong hệ thống thật, cần thiết kế idempotency bền vững, trạng thái yêu cầu, đối soát và cơ chế khôi phục nếu provider đã chấp nhận nhưng việc ghi nội bộ thất bại. Đoạn mã tập trung vào cách thiết kế port; nó chưa phải một workflow tài chính hoàn chỉnh.

## 6. Adapter chuyển đổi giữa port và công nghệ

Adapter là bên biết cả hợp đồng phía trong lẫn API của provider. Nó chuyển dữ liệu, gọi công nghệ cụ thể và ánh xạ kết quả về kiểu mà application hiểu.

~~~mermaid
flowchart TB
    U["RequestRefund<br/>Use Case"]
    P["RefundProcessor<br/>Port do application sở hữu"]
    A["StripeRefundAdapter<br/>Adapter"]
    SDK["Stripe SDK / API"]
    U -->|"gọi qua port"| P
    A -->|"implements"| P
    A --> SDK
~~~

Ví dụ adapter được rút gọn:

~~~typescript
// adapters/payment/StripeRefundAdapter.ts
import {
  RefundProcessor,
  RefundRequest,
  RefundDecision
} from "../../application/RequestRefund";

type StripeRefund = {
  id: string;
  status: "succeeded" | "pending" | "failed";
};

interface StripeClient {
  refunds: {
    create(
      input: {
        payment_intent: string;
        amount: number;
        reason?: "duplicate" | "requested_by_customer";
      },
      options: { idempotencyKey: string }
    ): Promise<StripeRefund>;
  };
}

interface ProviderPaymentReferenceLookup {
  findReference(paymentId: string): Promise<string>;
}

export class StripeRefundAdapter implements RefundProcessor {
  constructor(
    private readonly stripe: StripeClient,
    private readonly references: ProviderPaymentReferenceLookup
  ) {}

  async requestRefund(request: RefundRequest): Promise<RefundDecision> {
    const paymentReference = await this.references.findReference(request.paymentId);
    const providerReason =
      request.reason === "DUPLICATE" ? "duplicate" :
      request.reason === "CUSTOMER_REQUEST" ? "requested_by_customer" :
      undefined;

    const result = await this.stripe.refunds.create(
      {
        payment_intent: paymentReference,
        amount: request.amount.minorUnits,
        reason: providerReason
      },
      { idempotencyKey: request.idempotencyKey }
    );

    if (result.status === "succeeded") {
      return { kind: "ACCEPTED", processorReference: result.id };
    }

    if (result.status === "pending") {
      return { kind: "PENDING", processorReference: result.id };
    }

    return { kind: "REJECTED", reason: "DECLINED" };
  }
}
~~~

`StripeClient` ở đây là kiểu thu gọn để minh họa, không phải định nghĩa SDK chính thức. Adapter có thể phải ánh xạ thêm đơn vị tiền, lý do, lỗi mạng, timeout, trạng thái chưa xác định và các mã lỗi thực tế. `ProviderPaymentReferenceLookup` là một dependency nội bộ của adapter để tìm mã tham chiếu provider; Use Case không cần biết nó tồn tại.

Nếu chuyển sang provider khác, ta viết adapter mới triển khai cùng `RefundProcessor`. Application giữ nguyên nếu ngữ nghĩa hoàn tiền mà nó cần không thay đổi.

### Adapter có thể ghép nhiều API để đáp ứng một port

Một port có thể được hiện thực bằng một lệnh gọi, nhiều lệnh gọi hoặc nhiều hệ thống phối hợp. Ngược lại, một adapter có thể triển khai nhiều port. Ranh giới được thiết kế theo nhu cầu consumer, không theo số endpoint của provider.

Ví dụ, một adapter thanh toán có thể triển khai hai port:

~~~typescript
export interface PaymentAuthorizer {
  authorize(input: AuthorizePaymentInput): Promise<AuthorizationResult>;
}

export interface RefundProcessor {
  requestRefund(input: RefundRequest): Promise<RefundDecision>;
}

export class PaymentProviderAdapter
  implements PaymentAuthorizer, RefundProcessor {
  // Hai nhóm phương thức ánh xạ sang cùng SDK,
  // nhưng mỗi port vẫn giữ hợp đồng riêng của consumer.
}
~~~

Đây là một ví dụ rút gọn về cấu trúc. Không nên gộp hai port thành một interface lớn chỉ vì chúng dùng chung một SDK.

## 7. Thiết kế port hẹp theo Interface Segregation Principle

**Interface Segregation Principle (ISP)** khuyên rằng client không nên bị buộc phụ thuộc vào các phương thức mà nó không sử dụng. Trong thiết kế port, điều đó có nghĩa mỗi consumer chỉ nên nhận những khả năng cần thiết cho vai trò của nó.

Một repository quá rộng:

~~~typescript
// Interface quá rộng cho nhiều use case
export interface PaymentRepository {
  findById(id: string): Promise<Payment | null>;
  save(payment: Payment): Promise<void>;
  delete(id: string): Promise<void>;
  listAll(): Promise<Payment[]>;
  exportCsv(): Promise<string>;
  requestRefund(id: string, amount: number): Promise<void>;
  reconcile(): Promise<void>;
}
~~~

Use Case hoàn tiền chỉ cần đọc khoản thanh toán; nó không cần xóa, xuất CSV, liệt kê toàn bộ hay đối soát. Một interface lớn buộc consumer phụ thuộc vào các năng lực không liên quan và làm implementation giả trong test phải triển khai nhiều phương thức thừa.

Có thể tách theo nhu cầu:

~~~typescript
export interface RefundablePaymentReader {
  findById(id: string): Promise<Payment | null>;
}

export interface RefundRecordWriter {
  record(refund: RefundRecord): Promise<void>;
}

export interface PaymentReportReader {
  listForReport(range: DateRange): Promise<PaymentReportRow[]>;
}
~~~

Một adapter database có thể triển khai cả ba interface nếu đó là cách tổ chức phù hợp. Điều quan trọng là **consumer phụ thuộc vào port nhỏ của mình**, không phải một hợp đồng tổng hợp chỉ vì các thao tác dùng cùng bảng.

### Không cần tạo một interface cho mọi phương thức

Tách port quá mức cũng có chi phí: nhiều file, nhiều abstraction, nhiều lần chuyển đổi không cần thiết. Một port có thể chứa vài thao tác nếu chúng phục vụ cùng một mục tiêu và có cùng lý do thay đổi.

Tiêu chí hữu ích:

- Các phương thức có cùng consumer và cùng mục đích không?
- Một consumer có thể cần phương thức này nhưng không cần phương thức kia không?
- Các phương thức có cùng ngữ nghĩa về quyền, vòng đời, transaction và lỗi không?
- Khi thay đổi một phương thức, những consumer nào bị buộc phải sửa?
- Fake implementation có đơn giản và tập trung vào hành vi đang kiểm thử không?

Nếu hai nhóm thao tác phục vụ hai Use Case khác nhau và thay đổi độc lập, tách port thường làm ranh giới rõ hơn.

## 8. Một provider, nhiều consumer: không ép mọi bên dùng chung một port

Giả sử cùng một hệ thống thanh toán được dùng bởi hai Use Case:

- `CheckoutOrder` cần **ủy quyền thanh toán** và nhận biết được chấp nhận hay bị từ chối.
- `RequestRefund` cần **yêu cầu hoàn tiền** và nhận biết được chấp nhận, đang chờ hay bị từ chối.

Hai consumer có nhu cầu khác nhau. Không nên tạo một interface theo toàn bộ API của provider rồi để cả hai phụ thuộc vào nó.

~~~mermaid
flowchart TB
    C["CheckoutOrder Use Case"] --> PA["PaymentAuthorizer port"]
    R["RequestRefund Use Case"] --> PR["RefundProcessor port"]
    AD["PaymentProviderAdapter"] --> PA
    AD --> PR
    AD --> SDK["Payment SDK"]
~~~

Adapter có thể triển khai cả `PaymentAuthorizer` và `RefundProcessor`. Mỗi port vẫn được thiết kế theo mục tiêu của consumer tương ứng. Nếu sau này Use Case hoàn tiền chuyển sang dịch vụ khác, chỉ adapter được ghép vào port đó cần thay đổi.

### Khi nhiều consumer có vẻ cần cùng một interface

Hãy xác minh chúng có thực sự chia sẻ cùng ngữ nghĩa. Hai Use Case đều gọi `findById` không có nghĩa chúng nhất thiết cần một interface chung:

- Một Use Case cần tìm **khoản thanh toán có thể hoàn tiền**, có thể yêu cầu dữ liệu hoặc trạng thái chuyên biệt.
- Một Use Case cần tìm **thông tin để lập báo cáo**, có thể cần projection nhẹ và phạm vi truy vấn khác.
- Một Use Case cần **xác minh giao dịch**, có thể cần kết quả từ nhiều nguồn.

Nếu cùng chia sẻ một port khiến một consumer nhận thêm dữ liệu hoặc phương thức không cần, hãy tách port theo vai trò. Nếu nhu cầu, ngữ nghĩa và lý do thay đổi thật sự giống nhau, dùng chung một abstraction là hợp lý.

## 9. Định nghĩa rõ dữ liệu, kết quả và lỗi của port

Một port tốt không dừng ở tên phương thức. Hợp đồng cần trả lời được các câu hỏi sau:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Input** | Consumer cung cấp dữ liệu nào, theo ngôn ngữ nào? | `paymentId`, số tiền, đơn vị tiền, lý do |
| **Output** | Consumer cần phân biệt những kết quả nào? | `ACCEPTED`, `PENDING`, `REJECTED` |
| **Lỗi** | Lỗi nào là kết quả nghiệp vụ, lỗi nào là lỗi kỹ thuật? | `NOT_REFUNDABLE` so với timeout |
| **Idempotency** | Gọi lại cùng yêu cầu có tạo tác dụng phụ lặp không? | Dùng khóa ổn định cho cùng refund |
| **Consistency** | Kết quả được ghi bền vững ở thời điểm nào? | Provider accepted không đồng nghĩa local record đã lưu |
| **Concurrency** | Hai yêu cầu đồng thời được xử lý ra sao? | Ngăn hoàn vượt quá số tiền còn lại |
| **Time/Retry** | Ai chịu trách nhiệm timeout và retry? | Adapter quản lý timeout; Use Case điều phối retry có giới hạn |

### Dùng kết quả có ý nghĩa thay vì boolean mơ hồ

Một port như `refund(...): Promise<boolean>` thường không đủ thông tin. `false` có thể là bị từ chối, đang xử lý, timeout hoặc không tìm thấy giao dịch. Consumer không biết phải trả kết quả gì hay có nên thử lại.

Một union type diễn tả kết quả rõ hơn:

~~~typescript
type RefundDecision =
  | { kind: "ACCEPTED"; processorReference: string }
  | { kind: "PENDING"; processorReference: string }
  | { kind: "REJECTED"; reason: "NOT_REFUNDABLE" | "DECLINED" };
~~~

Không nhất thiết mọi lỗi kỹ thuật đều trở thành một nhánh trong kết quả. Timeout hoặc lỗi kết nối có thể được biểu diễn bằng exception/typed error của application boundary, miễn là hợp đồng xác định rõ cách consumer xử lý và adapter không làm rò rỉ exception riêng của SDK.

### Không đưa transaction object của provider vào port

Thiết kế dễ gây coupling:

~~~typescript
// Không nên
export interface RefundRecordWriter {
  record(refund: RefundRecord, tx: Prisma.TransactionClient): Promise<void>;
}
~~~

Application đã biết Prisma. Nếu Use Case cần một thao tác nguyên tử, hãy định nghĩa ngữ nghĩa ở phía trong, ví dụ `recordRefundAndUpdatePayment(...)` hoặc một abstraction Unit of Work do application sở hữu. Adapter chịu trách nhiệm hiện thực transaction bằng ORM/database cụ thể.

## 10. Port cho truy vấn và port cho thay đổi trạng thái

Không phải mọi port đều phải có cùng dạng. Có thể phân biệt theo nhu cầu:

- **Query port:** trả về thông tin để quyết định hoặc trình bày, không tạo thay đổi trạng thái nghiệp vụ.
- **Command port:** yêu cầu một hành động hoặc thay đổi trạng thái có ý nghĩa nghiệp vụ.

Ví dụ:

~~~typescript
export interface RefundablePaymentReader {
  findById(paymentId: string): Promise<Payment | null>;
}

export interface RefundProcessor {
  requestRefund(request: RefundRequest): Promise<RefundDecision>;
}

export interface RefundRecordWriter {
  record(refund: RefundRecord): Promise<void>;
}
~~~

Phân tách query và command giúp kiểm thử, quyền truy cập và transaction rõ hơn. Tuy nhiên, đây là lựa chọn thiết kế, không phải yêu cầu bắt buộc phải tạo ba interface cho mọi Use Case. Nếu một hợp đồng nhỏ có cùng consumer và ngữ nghĩa, có thể nhóm chúng.

### CQRS có liên quan nhưng không đồng nghĩa với port

**Command Query Responsibility Segregation (CQRS)** phân biệt mô hình đọc và mô hình thay đổi trạng thái. Thiết kế query port và command port có thể hỗ trợ CQRS, nhưng không cần áp dụng CQRS đầy đủ mới tuân thủ Dependency Rule. Hãy dùng mức phân tách phù hợp với nhu cầu và độ phức tạp của hệ thống.

## 11. Kiểm thử port và adapter

Port là hợp đồng nên cần kiểm tra cả hai phía:

1. **Use Case test với fake port:** xác nhận consumer gọi đúng thao tác, truyền đúng dữ liệu và xử lý các kết quả đã định nghĩa.
2. **Adapter test:** xác nhận adapter chuyển đổi input/output đúng và ánh xạ lỗi provider sang kết quả của port.
3. **Contract test:** chạy cùng một bộ kiểm tra hành vi trên các implementation khác nhau để xác nhận chúng tuân thủ ngữ nghĩa hợp đồng.
4. **Integration test:** kiểm tra các bảo đảm phụ thuộc vào hệ thống thật như transaction, idempotency, timeout hoặc unique constraint.

Ví dụ fake cho port hoàn tiền:

~~~typescript
class FakeRefundProcessor implements RefundProcessor {
  readonly requests: RefundRequest[] = [];

  constructor(private readonly decision: RefundDecision) {}

  async requestRefund(request: RefundRequest): Promise<RefundDecision> {
    this.requests.push(request);
    return this.decision;
  }
}
~~~

Một test cho Use Case có thể kiểm tra:

~~~typescript
import test from "node:test";
import assert from "node:assert/strict";

test("Use Case gửi yêu cầu hoàn đúng số tiền và khóa idempotency", async () => {
  const processor = new FakeRefundProcessor({
    kind: "ACCEPTED",
    processorReference: "processor-ref-1"
  });

  // payments, refunds và keys là fake theo port tương ứng.
  const useCase = new RequestRefund(
    fakeRefundablePaymentReader,
    processor,
    fakeRefundRecordWriter
  );

  const output = await useCase.execute({
    requestId: "refund-key-1",
    paymentId: "payment-1",
    amount: { minorUnits: 2500, currency: "VND" },
    reason: "CUSTOMER_REQUEST"
  });

  assert.equal(output.status, "ACCEPTED");
  assert.equal(processor.requests.length, 1);
  assert.equal(processor.requests[0].paymentId, "payment-1");
  assert.equal(processor.requests[0].idempotencyKey, "refund-key-1");
});
~~~

Các biến fake trong ví dụ là fixture cần khai báo trong test thực tế; đoạn mã minh họa cách quan sát hợp đồng được consumer sử dụng.

### Contract test bảo vệ ý nghĩa, không chỉ chữ ký

Hai class cùng `implements RefundProcessor` về mặt TypeScript nhưng chưa chắc có cùng hành vi. Một implementation có thể tạo hai refund khi retry; implementation khác trả `PENDING` thành `REJECTED`. Vì vậy contract test cần kiểm tra ngữ nghĩa:

- Cùng idempotency key không tạo nhiều tác dụng phụ.
- Số tiền và đơn vị tiền được giữ nguyên khi chuyển qua adapter.
- Provider pending được ánh xạ thành `PENDING`.
- Provider từ chối được ánh xạ thành `REJECTED` với lý do đã thống nhất.
- Lỗi kết nối/timeout không bị giả thành thành công.

Contract test có thể chạy với fake provider hoặc sandbox của nhà cung cấp tùy bảo đảm cần xác minh.

## 12. Những dấu hiệu port được thiết kế sai

| Dấu hiệu | Vấn đề | Hướng điều chỉnh |
| --- | --- | --- |
| Tên interface có tiền tố của công nghệ như `StripeRefundClient` trong application | Application biết provider | Đổi sang tên theo nhu cầu như `RefundProcessor` |
| Port nhận `Request`, `Response` hoặc ORM model | Rò rỉ framework/persistence | Dùng DTO và kiểu miền/ứng dụng |
| Một interface có hàng chục phương thức cho nhiều Use Case | Consumer phụ thuộc thừa | Tách port theo vai trò và mục tiêu |
| Phương thức chỉ là `get/save/delete` nhưng Use Case phải ghép nhiều bước để diễn tả nghiệp vụ | Abstraction ở mức cơ chế | Đặt tên theo hành động và kết quả nghiệp vụ |
| Kết quả chỉ là boolean dù có nhiều trạng thái | Consumer không thể quyết định chính xác | Dùng result type có ý nghĩa |
| Port bắt truyền SDK transaction/session | Chi tiết ngoài lọt vào trong | Định nghĩa transaction semantics trung lập |
| Một adapter buộc phải trả dữ liệu giả cho phương thức không dùng | Interface quá rộng | Tách hợp đồng nhỏ hơn |
| Mọi thao tác đều tạo một interface riêng dù không có ranh giới cần bảo vệ | Over-abstraction | Nhóm phương thức có cùng consumer và lý do thay đổi |

### Cẩn thận với port “tổng quát hóa quá sớm”

Không nên tạo `IRepository<T>` với mọi thao tác CRUD chỉ vì nhiều module cùng lưu dữ liệu. Những entity khác nhau có quy tắc vòng đời, quyền và tính nhất quán khác nhau. Một repository tổng quát có thể che giấu các khác biệt đó và làm Use Case phụ thuộc vào abstraction không diễn tả được mục tiêu.

Mặt khác, một interface tổng quát vẫn có thể hợp lý nếu các consumer thực sự cần cùng một hợp đồng ổn định, chẳng hạn một abstraction đọc file theo đường dẫn và trả nội dung byte. Quyết định dựa trên **ngữ nghĩa và nhu cầu thực**, không dựa vào việc generic có vẻ đẹp hơn.

## 13. Composition root kết nối port với adapter

Application định nghĩa port nhưng không tự chọn implementation. **Composition root** ở phía ngoài tạo các adapter và inject chúng vào Use Case.

~~~typescript
// main/bootstrap.ts — pseudocode wiring
const paymentProvider = createStripeClient(configuration.payment);
const paymentReferences = new SqlPaymentReferenceLookup(database);

const refundProcessor = new StripeRefundAdapter(
  paymentProvider,
  paymentReferences
);

const paymentReader = new SqlRefundablePaymentReader(database);
const refundWriter = new SqlRefundRecordWriter(database);

const requestRefund = new RequestRefund(
  paymentReader,
  refundProcessor,
  refundWriter
);

registerRefundRoute(new RefundController(requestRefund));
~~~

Các hàm và class chưa được định nghĩa trong đoạn trên là placeholder minh họa. Composition root được phép biết provider, database, adapter và Use Case vì nó có trách nhiệm lắp ghép. Use Case chỉ nhận các port mà nó cần.

Khi thay Stripe bằng một provider khác:

1. Viết adapter mới triển khai `RefundProcessor`.
2. Cập nhật composition root để inject adapter mới.
3. Chạy lại contract/integration test để xác nhận ngữ nghĩa hoàn tiền.
4. Giữ nguyên Use Case nếu hợp đồng và yêu cầu nghiệp vụ không đổi.

Nếu provider mới không hỗ trợ một bảo đảm quan trọng của port, chẳng hạn idempotency hoặc trạng thái pending, phải giải quyết khác biệt trong adapter/workflow hoặc xem lại yêu cầu nghiệp vụ. Không được giả vờ rằng hai provider tương đương chỉ vì chúng có cùng tên phương thức.

## 14. Quy trình thiết kế port trong một dự án

Khi thêm một tích hợp hoặc tái cấu trúc một phụ thuộc hiện tại, có thể áp dụng checklist sau:

- [ ] Xác định consumer cụ thể và mục tiêu nó đang thực hiện.
- [ ] Viết nhu cầu bằng ngôn ngữ nghiệp vụ, không dùng tên endpoint/SDK.
- [ ] Chỉ đưa vào input các dữ liệu consumer thực sự cần.
- [ ] Định nghĩa các kết quả thành công, đang chờ, từ chối và lỗi có ý nghĩa.
- [ ] Xác định idempotency, transaction, timeout, retry và concurrency nếu liên quan.
- [ ] Đặt port ở phía sở hữu nhu cầu, thường là application đối với output port của Use Case.
- [ ] Tách interface theo vai trò consumer; không bắt consumer phụ thuộc phương thức không dùng.
- [ ] Viết fake để kiểm tra Use Case mà không cần provider thật.
- [ ] Viết adapter ánh xạ sang API/database cụ thể.
- [ ] Kiểm tra import để bảo đảm application không phụ thuộc ngược vào adapter/provider.
- [ ] Thêm contract/integration test cho những bảo đảm mà fake không thể xác nhận.

### Ví dụ đánh giá nhanh một port

Giả sử có interface:

~~~typescript
export interface PaymentGateway {
  createPaymentIntent(input: Stripe.PaymentIntentCreateParams):
    Promise<Stripe.PaymentIntent>;
}
~~~

Đánh giá:

- Consumer là Use Case nào? Nếu là Checkout, hợp đồng nên diễn tả nhu cầu **ủy quyền hoặc khởi tạo thanh toán cho đơn hàng**.
- Tại sao kiểu Stripe xuất hiện ở application? Đây là dấu hiệu rò rỉ provider.
- Kết quả nào thật sự cần? Có thể là `AUTHORIZED`, `REQUIRES_ACTION` hoặc `DECLINED` cùng reference ổn định.
- Khóa chống lặp và số tiền/đơn vị tiền được quy định ra sao?
- Adapter nào chuyển hợp đồng ứng dụng thành PaymentIntent và ánh xạ kết quả trở lại?

Một hợp đồng hướng consumer có thể là:

~~~typescript
export type AuthorizePaymentInput = {
  orderId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
};

export type AuthorizationResult =
  | { kind: "AUTHORIZED"; authorizationId: string }
  | { kind: "REQUIRES_ACTION"; actionToken: string }
  | { kind: "DECLINED"; reason: "INSUFFICIENT_FUNDS" | "NOT_ALLOWED" };

export interface PaymentAuthorizer {
  authorize(input: AuthorizePaymentInput): Promise<AuthorizationResult>;
}
~~~

`actionToken` ở đây là một giá trị ổn định mà ứng dụng cần chuyển cho bước xác thực tiếp theo; nếu token mang cấu trúc riêng của SDK, adapter nên chuyển nó thành kiểu/giá trị phù hợp với boundary và bảo vệ thông tin nhạy cảm.

## 15. Câu hỏi vận dụng

**Tình huống A.** Use Case tạo báo cáo cần danh sách giao dịch trong một khoảng thời gian; Use Case hoàn tiền chỉ cần một giao dịch theo ID. Có nên dùng chung một port `PaymentRepository` có `findById`, `listByRange`, `delete` và `save`?

**Gợi ý:** Hãy xác định nhu cầu của từng consumer. Một port đọc báo cáo và một port đọc khoản thanh toán để hoàn tiền có thể diễn đạt projection, quyền và lý do thay đổi khác nhau. Không đưa `delete` vào hợp đồng hoàn tiền nếu consumer không cần.

**Tình huống B.** Provider thay tên trường từ `payment_intent` sang `payment_reference` nhưng Use Case vẫn cần yêu cầu hoàn tiền như cũ. Nơi nào chịu thay đổi?

**Đáp án:** Adapter chuyển đổi request sang API mới. Port và Use Case giữ nguyên nếu ngữ nghĩa không đổi.

**Tình huống C.** Một port hoàn tiền trả `false` khi provider timeout. Use Case nên làm gì?

**Đáp án:** Hợp đồng chưa đủ rõ. Timeout không đồng nghĩa bị từ chối; có thể provider đã nhận yêu cầu nhưng response thất lạc. Cần biểu diễn trạng thái chưa xác định/pending và dùng idempotency hoặc tra cứu để xác định kết quả trước khi retry.

**Tình huống D.** Hai Use Case thanh toán và hoàn tiền dùng chung một SDK. Có nên tạo một interface duy nhất với tất cả phương thức của SDK?

**Đáp án:** Không có lý do phải làm vậy. Mỗi Use Case định nghĩa port theo nhu cầu; một adapter có thể triển khai nhiều port.

**Tình huống E.** Interface có đúng một phương thức thì có phải port tốt?

**Đáp án:** Chưa chắc. Một phương thức vẫn có thể nhận kiểu SDK, tên theo endpoint hoặc trả exception của provider. Độ nhỏ không thay thế ngữ nghĩa đúng.

## 16. Ghi nhớ

- **Port là hợp đồng tại boundary**, được thiết kế theo mục tiêu và ngôn ngữ của consumer.
- **Consumer sở hữu hợp đồng cần thiết**; adapter/provider phụ thuộc vào hợp đồng đó để hiện thực.
- **Input port** cho phép tác nhân bên ngoài gọi Use Case; **output port** mô tả khả năng Use Case cần từ bên ngoài.
- Tên phương thức, DTO, kết quả và lỗi nên diễn tả **ý nghĩa nghiệp vụ**, không sao chép CRUD hoặc API của provider.
- **Interface Segregation Principle** giúp mỗi consumer chỉ phụ thuộc vào những khả năng nó sử dụng.
- Adapter chuyển đổi giữa port và công nghệ; composition root lắp ghép implementation.
- Kiểm thử fake port xác nhận hành vi consumer; contract/integration test xác nhận adapter giữ đúng ngữ nghĩa, idempotency và tính nhất quán.

Khi thiết kế một port, hãy hỏi: **“Bên sử dụng muốn hoàn thành việc gì, nó cần biết những kết quả nào, và hợp đồng này có còn đúng nếu provider hoặc framework thay đổi không?”**
