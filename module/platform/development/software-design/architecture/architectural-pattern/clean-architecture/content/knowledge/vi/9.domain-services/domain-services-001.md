# Nhận diện quy tắc nghiệp vụ không thuộc tự nhiên về một entity

## 1. Khi nào cần một domain service?

Một nền tảng học tập cung cấp chính sách hoàn tiền: học viên được yêu cầu hoàn **80% số tiền thực trả** khi lượt ghi danh vẫn đang hoạt động, yêu cầu được gửi trong **7 ngày kể từ lúc mua**, và học viên đã hoàn thành **dưới 20%** nội dung khóa học. Nếu vi phạm một trong ba điều kiện, yêu cầu bị từ chối.

Quyết định này cần kết hợp ba nhóm thông tin:

1. **Lượt ghi danh (Enrollment):** trạng thái, ngày bắt đầu được tính chính sách, tiến độ học.
2. **Khoản thanh toán đã thu (Captured Payment):** số tiền thực trả; dữ liệu này có vòng đời, quyền sở hữu và bất biến riêng.
3. **Điều khoản hoàn tiền (Refund Terms):** thời hạn, ngưỡng tiến độ và tỷ lệ hoàn.

Đặt phép tính hoàn tiền vào `Enrollment` sẽ khiến entity này có nguy cơ biết quá nhiều về tiền thanh toán. Đặt vào `Payment` lại buộc payment hiểu tiến độ học. Đặt trong HTTP controller hoặc SQL repository khiến chính sách bị trộn với giao thức và cơ chế lưu trữ.

Trường hợp đó là một **ứng viên cho domain service**: một hành vi hoặc quy tắc có ý nghĩa nghiệp vụ rõ ràng, phải phối hợp các khái niệm domain, nhưng **không có một entity hay value object nào là chủ sở hữu tự nhiên** của toàn bộ quy tắc.

Trong Clean Architecture, domain service nằm ở phía **chính sách nghiệp vụ**. Nó phải được bảo vệ khỏi sự phụ thuộc trực tiếp vào giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**. Application use case chịu trách nhiệm lấy dữ liệu, gọi domain service và điều phối tác dụng phụ; adapter hiện thực các giao tiếp với SQL, SDK, API hoặc message broker.

> **Mục tiêu:** Nhận diện chính xác chỗ nên dùng domain service, đồng thời tránh hai cực đoan: nhồi mọi chính sách vào một entity không phù hợp hoặc tạo `DomainService` cho mọi hàm chỉ để tăng số lớp.

## 2. Trách nhiệm của entity, value object, domain service và application service

Tất cả các thành phần sau có thể tham gia cùng một use case nhưng không đảm nhận cùng một trách nhiệm.

| Thành phần | Câu hỏi nó trả lời | Ví dụ trong hệ thống học tập |
| --- | --- | --- |
| **Entity / aggregate root** | Trạng thái và bất biến **của đối tượng này** được bảo vệ như thế nào? | `Enrollment.cancel()` không cho hủy lượt đã hoàn tất; `Payment.markCaptured()` bảo vệ trạng thái thanh toán |
| **Value object** | Một giá trị hợp lệ được biểu diễn và tính toán thế nào? | `Money`, `RefundRate`, `EnrollmentPeriod` |
| **Domain service** | Quy tắc nghiệp vụ **kết hợp nhiều khái niệm** được đánh giá ra sao khi không có chủ sở hữu tự nhiên duy nhất? | `RefundEligibilityPolicy.assess(...)` tính khả năng và số tiền hoàn |
| **Application service / use case** | Cần gọi những thành phần nào, theo thứ tự nào, để hoàn thành mục tiêu của người dùng? | `RequestCourseRefund` đọc dữ liệu, gọi chính sách, ghi yêu cầu hoàn tiền |
| **Infrastructure service / adapter** | Tương tác với công nghệ cụ thể bằng cách nào? | Adapter truy vấn SQL, gọi payment gateway, ghi outbox |

**Lưu ý:** Từ “service” không tự quyết định một lớp thuộc tầng nào. Một lớp tên `RefundService` vừa chứa chính sách hoàn tiền, vừa gọi database và SDK thanh toán đang trộn nhiều lý do thay đổi; đổi tên thành `DomainRefundService` không làm nó trở thành domain service đúng nghĩa.

### 2.1. Phép thử quyền sở hữu tự nhiên

Hãy hỏi: **“Nếu quy tắc thay đổi, entity nào là nơi có trách nhiệm bảo vệ quy tắc đó trong mọi thao tác?”**

Nếu quy tắc là *“lượt ghi danh đã hủy không thể ghi nhận thêm bài hoàn thành”*, `Enrollment` có đủ dữ liệu và thẩm quyền để bảo vệ bất biến này. Đó là hành vi tự nhiên của entity.

Nếu quy tắc là *“tiền hoàn được tính từ khoản đã thu, trạng thái ghi danh, tiến độ học và điều khoản hoàn tiền”*, không có một entity duy nhất sở hữu tất cả dữ liệu. Domain service là lựa chọn đáng cân nhắc.

Nếu thao tác chỉ *“đọc hai nguồn dữ liệu rồi gọi cổng thanh toán và lưu kết quả”* mà không chứa quyết định nghiệp vụ riêng, đó là **điều phối của use case**, không phải lý do để tạo domain service.

### 2.2. Domain service không đồng nghĩa mọi logic liên entity

Một use case có thể lấy thông tin từ nhiều aggregate để phục vụ **một quyết định do một aggregate tự sở hữu**. Khi đó, application có thể cung cấp các sự kiện hoặc giá trị cần thiết cho hành vi của aggregate, thay vì chuyển mọi quyết định thành domain service.

Ví dụ, entity `CourseSessionCapacity` đã sở hữu bất biến không vượt quá số ghế. Dù application phải đọc học viên, quyền truy cập và lịch học, lệnh giữ chỗ vẫn nên được bảo vệ tại root có quyền quản lý sức chứa và tại điểm commit.

**Tiêu chí quyết định là nơi cư trú tự nhiên của bất biến**, không phải cứ hai đối tượng xuất hiện trong chữ ký hàm thì phải có một domain service.

## 3. Các dấu hiệu giúp nhận diện domain service

### 3.1. Có một câu quy tắc trong ngôn ngữ nghiệp vụ

Một domain service tốt thường diễn đạt được bằng câu độc lập với công nghệ:

- “Xét điều kiện và số tiền được hoàn từ lượt ghi danh, thanh toán và điều khoản.”
- “Phân bổ một khoản ưu đãi chung theo các dòng hàng và giới hạn của chiến dịch.”
- “Đối chiếu điều kiện chuyển đổi tín chỉ giữa kết quả học tập và quy định của chương trình.”

Nếu tên chỉ là `DataManager`, `HelperService` hoặc `ProcessUtils`, cần xem lại: nó có thực sự là chính sách trong ngôn ngữ miền hay chỉ gom những hàm chưa biết đặt ở đâu?

### 3.2. Quy tắc thuộc về nhiều đối tượng nhưng không làm chúng cùng một aggregate

Lượt ghi danh và khoản thanh toán có thể được duy trì bởi hai module hoặc hai aggregate khác nhau. Sự tồn tại của quy tắc hoàn tiền **không có nghĩa** phải đưa toàn bộ payment vào aggregate `Enrollment`. Chúng vẫn có vòng đời và bất biến riêng.

Domain service có thể đánh giá một quyết định dựa trên **những thông tin được cung cấp** từ cả hai, còn use case chịu trách nhiệm thu thập thông tin đó và xử lý việc lưu/truyền yêu cầu sang hệ thống ngoài.

### 3.3. Cần mô hình hóa một chính sách có tên riêng

Khi tổ chức có một thuật ngữ như *chính sách hoàn tiền*, *chính sách chuyển tín chỉ* hoặc *phân bổ chiết khấu*, việc đặt tên riêng giúp người đọc tìm thấy quy tắc và trao đổi với chuyên gia nghiệp vụ. Domain service đặc biệt có ích khi có nhiều điều kiện, công thức và trường hợp biên cần kiểm thử độc lập.

Tuy nhiên, một phép tính nhỏ có thể được biểu diễn bằng **hàm thuần túy** trong domain. Không cần tạo interface, dependency injection hay class chỉ để gọi phép cộng hoặc kiểm tra `quantity > 0`.

### 3.4. Kết quả có ý nghĩa nghiệp vụ, không phải response kỹ thuật

Hợp đồng trả về `ELIGIBLE`/`INELIGIBLE` và số tiền hoàn có ý nghĩa hơn `Promise<HttpResponse>` hoặc `PrismaRefundRecord`. Điều đó cho thấy chính sách được định nghĩa độc lập khỏi adapter.

## 4. Sơ đồ phân định trách nhiệm trong Clean Architecture

```mermaid
flowchart LR
    IN["HTTP / Event adapter"] --> APP["Application<br/>RequestCourseRefund"]
    EN["Enrollment reader adapter"] --> APP
    PAY["Payment reader adapter"] --> APP
    SAVE["Refund request / Outbox adapter"] --> APP
    APP --> POL["Domain service<br/>RefundEligibilityPolicy"]
    POL --> VALUE["Domain types<br/>Enrollment facts, Paid amount, Terms"]
    ROOT["Composition root"] --> IN
    ROOT --> EN
    ROOT --> PAY
    ROOT --> SAVE
    ROOT --> APP
```

Các mũi tên thể hiện **phụ thuộc mã nguồn**. Outbound adapter phụ thuộc vào port do application định nghĩa; application phụ thuộc vào các kiểu và domain service của domain. Một lời gọi trong lúc chạy từ use case đến SQL adapter qua port không làm application phụ thuộc mã nguồn vào SQL.

Trong ví dụ, domain service **không tự đọc database, gọi đồng hồ hệ thống hay phát lệnh hoàn tiền**. Nó nhận dữ kiện đã được chuẩn hóa và trả ra một quyết định. Đây là thiết kế thuận tiện để kiểm thử độc lập và giữ Dependency Rule.

Domain-Driven Design không cấm tuyệt đối domain service dùng một hợp đồng repository có ý nghĩa domain. Tuy nhiên, nếu domain service bắt đầu biết transaction, ORM, network retry, HTTP hoặc SDK, đó là dấu hiệu có trách nhiệm application/infrastructure đang bị đưa vào domain. Hãy ưu tiên cung cấp những dữ kiện cần thiết từ use case khi phù hợp.

## 5. Phân tích nghiệp vụ: chính sách hoàn tiền khóa học

Để ví dụ nhất quán, chúng ta **giả định** những yêu cầu sau đã được xác nhận:

1. Chỉ xét yêu cầu hoàn tiền cho một lượt ghi danh **đang hoạt động (ACTIVE)**.
2. Thời hạn tính bằng **7 × 24 giờ** kể từ thời điểm ghi danh có thanh toán, không dùng cách đếm ngày theo lịch.
3. Tiến độ hoàn thành phải **nhỏ hơn 20%**; đúng 20% sẽ không đủ điều kiện.
4. Tiền hoàn bằng **80% số VND đã thu thành công**, làm tròn xuống đơn vị VND.
5. Khi đủ điều kiện, use case chỉ **ghi nhận yêu cầu hoàn tiền để xử lý**; tiền chưa được hoàn ngay tại thời điểm đánh giá.
6. Các lần gửi lại cùng mã yêu cầu phải được xử lý theo một chính sách idempotency rõ ràng.

Đây là chính sách minh họa, không phải quy định chung của thương mại điện tử hoặc luật hoàn tiền. Một hệ thống thực phải làm rõ trường hợp thanh toán nhiều lần, voucher, thuế, nhiều tiền tệ, hoàn một phần, tranh chấp thanh toán và điều kiện hoàn tiền theo hợp đồng.

### 5.1. Dữ kiện cần cho quyết định

| Dữ kiện | Ý nghĩa domain | Nguồn thông tin, nhưng không do domain service tự truy xuất |
| --- | --- | --- |
| `enrollment.status` | Lượt đang hoạt động, hoàn tất hay đã hủy | Enrollment aggregate hoặc read port |
| `enrollment.purchasedAtEpochMs` | Mốc bắt đầu tính thời hạn | Bản ghi thanh toán/ghi danh được nghiệp vụ chọn làm nguồn sự thật |
| `enrollment.completedPercent` | Mức học viên đã hoàn thành | Policy domain hoặc kết quả tính từ tiến độ |
| `payment.capturedAmountVnd` | Số tiền đã thu thành công theo VND | Payment records/adapter |
| `requestedAtEpochMs` | Thời điểm đánh giá theo nguồn thời gian tin cậy | Clock port do application sử dụng |
| `terms` | Thời hạn, ngưỡng tiến độ, tỷ lệ hoàn | Cấu hình chính sách đã được nghiệp vụ xác nhận |

Đặc biệt, **thời điểm đánh giá** nên được cung cấp như một tham số để test được các điều kiện biên. Nếu domain service gọi trực tiếp `Date.now()`, kết quả sẽ phụ thuộc vào thời gian chạy; unit test dễ trở nên không ổn định.

### 5.2. Bảng quyết định

| Trạng thái | Thời gian từ mua | Tiến độ | Quyết định |
| --- | --- | --- | --- |
| ACTIVE | 3 ngày | 10% | Đủ điều kiện; hoàn 80% tiền đã thu |
| ACTIVE | Đúng 7 × 24 giờ | 19% | Đủ điều kiện; biên thời hạn được tính **bao gồm** |
| ACTIVE | Quá 7 × 24 giờ | 10% | Từ chối: quá hạn |
| ACTIVE | 2 ngày | Đúng 20% | Từ chối: tiến độ đã tới ngưỡng |
| COMPLETED | 1 ngày | 100% | Từ chối: trạng thái không được phép |
| CANCELLED | 1 ngày | 0% | Từ chối theo chính sách hiện tại |

Bảng này cần được xác nhận với người sở hữu nghiệp vụ: **dấu so sánh** `<=`/`<`, ý nghĩa thời điểm mua và quy tắc làm tròn có thể ảnh hưởng tiền thực trả. Không để adapter SQL hoặc controller tự suy đoán các trường hợp biên.

## 6. Hiện thực domain service bằng TypeScript

### 6.1. Kiểu dữ liệu thuần domain

Chúng ta chỉ đưa vào service những dữ kiện phục vụ quyết định. Các kiểu này **không** phải ORM entity hoặc SDK response.

```ts
// refund/domain/refund-policy.ts
export type EnrollmentStatus = "ACTIVE" | "COMPLETED" | "CANCELLED";

export type EnrollmentRefundFacts = Readonly<{
  enrollmentId: string;
  status: EnrollmentStatus;
  purchasedAtEpochMs: number;
  completedPercent: number;
}>;

export type CapturedPaymentFacts = Readonly<{
  enrollmentId: string;
  capturedAmountVnd: number;
}>;

export type RefundTerms = Readonly<{
  eligibilityWindowMs: number;
  progressLimitExclusivePercent: number;
  refundPercent: number;
}>;

export type RefundDecision =
  | Readonly<{ kind: "ELIGIBLE"; refundAmountVnd: number }>
  | Readonly<{
      kind: "INELIGIBLE";
      reason: "NOT_ACTIVE" | "WINDOW_EXPIRED" | "PROGRESS_LIMIT";
    }>;
```

Mỗi tên đều thể hiện ngữ nghĩa nghiệp vụ: trạng thái, số tiền đã thu, điều khoản và quyết định. Không có các khái niệm `PaymentSdkResponse`, `SqlRow` hay `HttpStatus`.

### 6.2. Domain service thực hiện quyết định, không gây side effect

```ts
// refund/domain/refund-policy.ts (tiếp)
export class RefundEligibilityPolicy {
  constructor(private readonly terms: RefundTerms) {
    if (
      !Number.isSafeInteger(terms.eligibilityWindowMs) ||
      terms.eligibilityWindowMs < 0 ||
      !Number.isSafeInteger(terms.progressLimitExclusivePercent) ||
      terms.progressLimitExclusivePercent < 0 ||
      terms.progressLimitExclusivePercent > 100 ||
      !Number.isSafeInteger(terms.refundPercent) ||
      terms.refundPercent < 0 ||
      terms.refundPercent > 100
    ) {
      throw new Error("Invalid refund terms");
    }
  }

  assess(input: Readonly<{
    enrollment: EnrollmentRefundFacts;
    payment: CapturedPaymentFacts;
    requestedAtEpochMs: number;
  }>): RefundDecision {
    const { enrollment, payment, requestedAtEpochMs } = input;

    if (payment.enrollmentId !== enrollment.enrollmentId) {
      throw new Error("Payment and enrollment do not match");
    }
    if (
      !Number.isSafeInteger(enrollment.purchasedAtEpochMs) ||
      !Number.isSafeInteger(requestedAtEpochMs) ||
      requestedAtEpochMs < enrollment.purchasedAtEpochMs ||
      !Number.isSafeInteger(enrollment.completedPercent) ||
      enrollment.completedPercent < 0 ||
      enrollment.completedPercent > 100 ||
      !Number.isSafeInteger(payment.capturedAmountVnd) ||
      payment.capturedAmountVnd <= 0
    ) {
      throw new Error("Invalid refund assessment facts");
    }

    if (enrollment.status !== "ACTIVE") {
      return { kind: "INELIGIBLE", reason: "NOT_ACTIVE" };
    }

    const elapsedMs =
      requestedAtEpochMs - enrollment.purchasedAtEpochMs;
    if (elapsedMs > this.terms.eligibilityWindowMs) {
      return { kind: "INELIGIBLE", reason: "WINDOW_EXPIRED" };
    }

    if (
      enrollment.completedPercent >=
      this.terms.progressLimitExclusivePercent
    ) {
      return { kind: "INELIGIBLE", reason: "PROGRESS_LIMIT" };
    }

    // Dùng số nguyên BigInt khi nhân tỷ lệ để tránh mất độ chính xác.
    const refundAsBigInt =
      BigInt(payment.capturedAmountVnd) *
      BigInt(this.terms.refundPercent) / 100n;
    const refundAmountVnd = Number(refundAsBigInt);
    if (!Number.isSafeInteger(refundAmountVnd)) {
      throw new Error("Refund amount is out of range");
    }

    return { kind: "ELIGIBLE", refundAmountVnd };
  }
}

// Một chính sách được phiên bản sản phẩm này xác nhận:
export const STANDARD_REFUND_TERMS: RefundTerms = {
  eligibilityWindowMs: 7 * 24 * 60 * 60 * 1000,
  progressLimitExclusivePercent: 20,
  refundPercent: 80
};
```

**Vì sao đây là domain service?** Lớp `RefundEligibilityPolicy` mô hình hóa một quy tắc hoàn tiền có tên trong nghiệp vụ; nó kết hợp thông tin từ `Enrollment`, `Payment` và điều khoản hoàn tiền; không entity nào sở hữu tự nhiên toàn bộ dữ liệu. Hàm `assess` không đọc I/O, không lưu dữ liệu, không tạo transaction và không gọi cổng thanh toán. Với cùng dữ kiện, kết quả không thay đổi.

**Vì sao không gọi là application service?** Nó không điều phối việc tải Enrollment, thanh toán hoặc ghi yêu cầu hoàn tiền. Nó chỉ đưa ra quyết định: *có đủ điều kiện không và số tiền là bao nhiêu?*

**Vì sao không bắt buộc phải có interface `IRefundPolicy`?** Ở đây chỉ có một chính sách đang được xác nhận. Use case có thể gọi class domain trực tiếp; tạo interface cho một phép tính thuần túy không tự cải thiện Dependency Rule. Khi xuất hiện các chính sách thật sự khác nhau, có thể cân nhắc strategy hoặc phân lớp theo năng lực và vòng đời thay đổi.

Ví dụ sử dụng cú pháp `BigInt` của JavaScript/TypeScript, vì vậy môi trường biên dịch phải hỗ trợ ES2020 hoặc mới hơn. Trong sản phẩm thực, nên có một mô hình `Money` nhất quán về tiền tệ, đơn vị và cách làm tròn thay vì truyền số tiền tùy ý.

### 6.3. Trường hợp lỗi dữ liệu khác với từ chối nghiệp vụ

`NOT_ACTIVE` hoặc `WINDOW_EXPIRED` là **kết quả nghiệp vụ** với dữ liệu hợp lệ. Trái lại, payment không thuộc enrollment, timestamp đảo chiều hoặc số tiền không hợp lệ là **vi phạm tiền điều kiện hoặc dữ liệu bất thường**. Trả “không đủ điều kiện” cho dữ liệu hỏng sẽ che giấu lỗi có thể cần điều tra.

Trong thực tế, nơi chịu trách nhiệm ánh xạ dữ liệu từ SQL/API phải xác nhận thông tin cơ bản; domain vẫn có thể bảo vệ tiền điều kiện của hàm. Exception ở domain cần được application/adapter chuyển thành lỗi phù hợp, không để lộ stack trace cho người dùng.

## 7. Application use case chịu trách nhiệm lấy dữ liệu và ghi yêu cầu

Ta cần phân biệt hai thời điểm:

1. **Đánh giá tính đủ điều kiện:** domain service chỉ tính toán trên các dữ kiện.
2. **Yêu cầu hoàn tiền:** use case tải dữ liệu, dùng domain service, lưu yêu cầu hoàn tiền cùng dấu vết xử lý và khởi động một workflow ngoài sau commit.

Để tránh việc application nhập trực tiếp SQL SDK hoặc cổng thanh toán, nó định nghĩa các **port tối thiểu**.

### 7.1. Các outbound port theo nhu cầu use case

```ts
// refund/application/request-course-refund.ts
import {
  RefundEligibilityPolicy,
  type EnrollmentRefundFacts,
  type CapturedPaymentFacts,
  type RefundDecision
} from "../domain/refund-policy";

export type VersionedEnrollmentFacts = Readonly<{
  facts: EnrollmentRefundFacts;
  version: number;
}>;

export interface EnrollmentRefundReader {
  findForRefund(enrollmentId: string):
    Promise<VersionedEnrollmentFacts | null>;
}

export interface CapturedPaymentReader {
  findCapturedForEnrollment(enrollmentId: string):
    Promise<CapturedPaymentFacts | null>;
}

export interface TrustedClock {
  nowEpochMs(): number;
}

export type StoredRefundRequest = Readonly<{
  requestId: string;
  enrollmentId: string;
  refundAmountVnd: number;
}>;

export interface RefundRequestStore {
  findByRequestId(requestId: string):
    Promise<StoredRefundRequest | null>;

  // Kiểm tra lại version và tính duy nhất của requestId khi commit.
  // Nếu RECORDED, lưu yêu cầu + outbox event trong cùng transaction.
  // Nếu ALREADY_RECORDED, trả đúng số tiền đã lưu cho requestId
  // và chỉ chấp nhận khi enrollmentId trùng với bản ghi cũ.
  submitOnce(input: Readonly<{
    requestId: string;
    enrollmentId: string;
    expectedEnrollmentVersion: number;
    refundAmountVnd: number;
  }>): Promise<
    | Readonly<{ kind: "RECORDED"; refundAmountVnd: number }>
    | Readonly<{ kind: "ALREADY_RECORDED"; refundAmountVnd: number }>
    | Readonly<{ kind: "STALE_ENROLLMENT" }>
  >;
}

export type RefundRequestResult =
  | Readonly<{ kind: "NOT_FOUND" | "PAYMENT_NOT_FOUND" }>
  | Readonly<{ kind: "REJECTED"; reason:
      Extract<RefundDecision, { kind: "INELIGIBLE" }>["reason"] }>
  | Readonly<{ kind: "REQUESTED" | "ALREADY_REQUESTED";
      refundAmountVnd: number }>
  | Readonly<{ kind: "RETRY_REQUIRED" }>;
```

Reader chỉ trả những dữ kiện cần để chính sách quyết định; use case không biết tên bảng hoặc hình dạng HTTP response. `TrustedClock` giúp kiểm thử thời gian và tránh lấy timestamp bất kỳ từ client. `RefundRequestStore` định nghĩa những cam kết cụ thể của điểm ghi, bao gồm version, idempotency và outbox.

**Giới hạn minh họa:** Giả sử `EnrollmentRefundReader` và `RefundRequestStore` có cách kiểm tra cùng version ghi danh tại thời điểm commit. Nếu dữ liệu thuộc nhiều kho độc lập, cơ chế kiểm tra nhất quán xuyên kho cần được thiết kế riêng; không thể bảo đảm chỉ bằng việc truyền một số version trong hợp đồng.

### 7.2. Code use case không lặp lại công thức hoàn tiền

```ts
// refund/application/request-course-refund.ts (tiếp)
export class RequestCourseRefund {
  constructor(
    private readonly enrollments: EnrollmentRefundReader,
    private readonly payments: CapturedPaymentReader,
    private readonly requests: RefundRequestStore,
    private readonly clock: TrustedClock,
    private readonly policy: RefundEligibilityPolicy
  ) {}

  async execute(input: Readonly<{
    requestId: string;
    enrollmentId: string;
  }>): Promise<RefundRequestResult> {
    // Tra trước để các lần gửi lại cùng requestId trả kết quả đã lưu.
    const previous = await this.requests.findByRequestId(input.requestId);
    if (previous !== null) {
      if (previous.enrollmentId !== input.enrollmentId) {
        throw new Error("Request ID reused for a different enrollment");
      }
      return {
        kind: "ALREADY_REQUESTED",
        refundAmountVnd: previous.refundAmountVnd
      };
    }

    const loaded = await this.enrollments.findForRefund(input.enrollmentId);
    if (loaded === null) return { kind: "NOT_FOUND" };

    const payment = await this.payments.findCapturedForEnrollment(
      input.enrollmentId
    );
    if (payment === null) return { kind: "PAYMENT_NOT_FOUND" };

    const decision = this.policy.assess({
      enrollment: loaded.facts,
      payment,
      requestedAtEpochMs: this.clock.nowEpochMs()
    });
    if (decision.kind === "INELIGIBLE") {
      return { kind: "REJECTED", reason: decision.reason };
    }

    const saved = await this.requests.submitOnce({
      requestId: input.requestId,
      enrollmentId: input.enrollmentId,
      expectedEnrollmentVersion: loaded.version,
      refundAmountVnd: decision.refundAmountVnd
    });

    if (saved.kind === "STALE_ENROLLMENT") {
      return { kind: "RETRY_REQUIRED" };
    }
    return {
      kind: saved.kind === "RECORDED" ? "REQUESTED" : "ALREADY_REQUESTED",
      refundAmountVnd: saved.refundAmountVnd
    };
  }
}
```

Use case quyết định **trình tự thực hiện** và trạng thái của một yêu cầu. Domain service quyết định **điều kiện và tiền hoàn**. Adapter chịu trách nhiệm dùng các cơ chế giao dịch có thật và ghi nhận event để worker xử lý hoàn tiền.

Trong một hệ thống tài chính thực tế, khi có `ALREADY_RECORDED` từ một request đồng thời, adapter phải bảo đảm dữ liệu đã lưu khớp mã yêu cầu và enrollment, đồng thời trả **số tiền đã ghi nhận**, không lấy số tiền mới tính trên snapshot có thể đã cũ. Vì vậy, hợp đồng `submitOnce` trả một receipt chứa tiền hoàn đã lưu cho cả `RECORDED` và `ALREADY_RECORDED`. Việc tái sử dụng request ID cho enrollment khác là lỗi xung đột, không được âm thầm trả kết quả của yêu cầu cũ.

**Đặc biệt:** sự kiện yêu cầu hoàn tiền không có nghĩa tiền đã tới tài khoản người dùng. Một payment worker sau commit gọi cổng thanh toán, ghi kết quả thành công/đang xử lý/thất bại và đối chiếu timeout theo chính sách riêng. Không nên để domain service gọi payment SDK.

### 7.3. Adapter và composition root

```ts
// refund/bootstrap/main.ts — đoạn wiring minh họa
const policy = new RefundEligibilityPolicy(STANDARD_REFUND_TERMS);
const useCase = new RequestCourseRefund(
  new SqlEnrollmentRefundReader(enrollmentDb),
  new SqlCapturedPaymentReader(paymentDb),
  new SqlRefundRequestStore(refundDb),
  new SystemClock(),
  policy
);
const controller = new RefundHttpController(useCase);
```

Các class `Sql...`, `SystemClock`, `RefundHttpController` và biến kết nối DB được định nghĩa ở vùng adapter/bootstrap trong một hệ thống thực, không thuộc domain. Các lệnh `new` minh họa nơi nối các dependency; chưa phải một chương trình đầy đủ có thể chạy khi thiếu implementation.

Một outbound adapter có thể trích thông tin từ nhiều bảng, nhưng trả về `EnrollmentRefundFacts` hoặc `CapturedPaymentFacts` theo hợp đồng của phía trong. Khi thay công nghệ lưu trữ, domain service và công thức tiền hoàn không phải thay đổi chỉ vì đổi SQL driver.

## 8. Transaction, concurrency và ranh giới aggregate

Domain service làm việc trên dữ kiện được cung cấp. Dữ kiện đó có thể **cũ** khi use case chuẩn bị ghi.

Ví dụ: tại T1, tiến độ học là 19% nên chính sách trả `ELIGIBLE`. Tại T2, một request khác ghi thêm bài học khiến tiến độ thành 25%. Tại T3, use case hoàn tiền dựa trên ảnh chụp từ T1. Nếu nghiệp vụ yêu cầu đánh giá theo trạng thái **tại thời điểm cam kết**, việc không kiểm tra lại có thể vi phạm chính sách.

```mermaid
sequenceDiagram
    participant U as RequestCourseRefund
    participant R as Enrollment Reader
    participant P as RefundEligibilityPolicy
    participant S as RefundRequestStore
    participant L as Request cập nhật tiến độ
    U->>R: findForRefund(E1)
    R-->>U: 19%, version 5
    U->>P: assess(facts)
    P-->>U: ELIGIBLE
    L->>R: cập nhật tiến độ E1 thành 25%, version 6
    U->>S: submitOnce(expectedVersion=5)
    S-->>U: STALE_ENROLLMENT
    Note over U,S: Tải lại và đánh giá lại nếu retry được cho phép
```

**Bài học:** Domain service không thể thay thế cơ chế nhất quán của aggregate và persistence. Cần kết hợp:

- **Quy tắc domain:** đánh giá trên dữ kiện hợp lệ, có ý nghĩa.
- **Quyền sở hữu dữ liệu:** enrollment chịu trách nhiệm tiến độ và version của nó.
- **Điểm ghi:** kiểm tra version hoặc khóa phù hợp, ràng buộc idempotency và transaction.
- **Workflow ngoại vi:** dùng outbox hoặc cơ chế đảm bảo phát yêu cầu hoàn tiền sau commit, không giả định transaction SQL bao trùm payment gateway.

Nếu chính sách nghiệp vụ cho phép đánh giá tại **thời điểm người dùng gửi yêu cầu** chứ không phải thời điểm commit, cách chọn snapshot, thời điểm đóng dấu và xử lý dữ liệu trễ sẽ khác. Đó là quyết định cần hỏi rõ trước khi triển khai; không có giải pháp khóa/version chung cho mọi loại quy tắc.

### 8.1. Domain service không phải aggregate root

Domain service không sở hữu trạng thái dài hạn của enrollment hoặc payment; nó không cho phép bỏ qua các phương thức bảo vệ bất biến của từng aggregate. Nếu một lệnh cần cập nhật state của `Enrollment`, dùng hành vi hợp lệ của root đó và lưu qua repository. Nếu cần phát hành một `RefundRequest` với vòng đời riêng, đối tượng yêu cầu hoàn tiền có thể là một aggregate riêng.

Việc kết hợp nhiều dữ liệu trong một domain service **không bắt buộc** nhập chúng thành một aggregate. Aggregate boundary được quyết định bởi **bất biến phải giữ nhất quán trong một đơn vị cập nhật**, không phải chữ ký của phép tính.

## 9. Kiểm thử domain service tách khỏi I/O

Một ưu điểm rõ của domain service thuần túy là test điều kiện nghiệp vụ không cần ORM, HTTP server, payment gateway hoặc fake network.

### 9.1. Unit test các đường quyết định và điều kiện biên

```ts
// refund/domain/refund-policy.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  RefundEligibilityPolicy,
  STANDARD_REFUND_TERMS,
  type EnrollmentRefundFacts,
  type CapturedPaymentFacts
} from "./refund-policy";

const policy = new RefundEligibilityPolicy(STANDARD_REFUND_TERMS);
const dayMs = 24 * 60 * 60 * 1000;

const enrollment: EnrollmentRefundFacts = {
  enrollmentId: "enr-1",
  status: "ACTIVE",
  purchasedAtEpochMs: 0,
  completedPercent: 19
};
const payment: CapturedPaymentFacts = {
  enrollmentId: "enr-1",
  capturedAmountVnd: 250_001
};

test("đúng ngày thứ 7, tiến độ 19% vẫn hoàn 80%", () => {
  const decision = policy.assess({
    enrollment,
    payment,
    requestedAtEpochMs: 7 * dayMs
  });
  assert.deepEqual(decision, {
    kind: "ELIGIBLE",
    refundAmountVnd: 200_000
  });
});

test("vượt thời hạn 1 mili giây bị từ chối", () => {
  assert.deepEqual(policy.assess({
    enrollment,
    payment,
    requestedAtEpochMs: 7 * dayMs + 1
  }), { kind: "INELIGIBLE", reason: "WINDOW_EXPIRED" });
});

test("đúng 20% tiến độ không đủ điều kiện", () => {
  assert.deepEqual(policy.assess({
    enrollment: { ...enrollment, completedPercent: 20 },
    payment,
    requestedAtEpochMs: 2 * dayMs
  }), { kind: "INELIGIBLE", reason: "PROGRESS_LIMIT" });
});

test("lượt đã hoàn thành không đủ điều kiện", () => {
  assert.deepEqual(policy.assess({
    enrollment: { ...enrollment, status: "COMPLETED" },
    payment,
    requestedAtEpochMs: dayMs
  }), { kind: "INELIGIBLE", reason: "NOT_ACTIVE" });
});

test("không dùng số tiền của lượt ghi danh khác", () => {
  assert.throws(() => policy.assess({
    enrollment,
    payment: { ...payment, enrollmentId: "enr-other" },
    requestedAtEpochMs: dayMs
  }), /do not match/);
});
```

Các test kiểm tra cả điều kiện biên lẫn tiền đề về tính nhất quán dữ liệu. Ví dụ `250_001 × 80% = 200_000,8` VND, làm tròn xuống thành 200.000 VND. Không có SQL/SDK được khởi tạo.

### 9.2. Unit test use case với fake port

```ts
// refund/application/request-course-refund.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  RefundEligibilityPolicy,
  STANDARD_REFUND_TERMS
} from "../domain/refund-policy";
import {
  RequestCourseRefund,
  type EnrollmentRefundReader,
  type CapturedPaymentReader,
  type RefundRequestStore,
  type TrustedClock
} from "./request-course-refund";

test("đủ điều kiện thì chỉ ghi nhận yêu cầu hoàn tiền", async () => {
  const enrollments: EnrollmentRefundReader = {
    findForRefund: async (enrollmentId) => ({
      facts: {
        enrollmentId,
        status: "ACTIVE",
        purchasedAtEpochMs: 0,
        completedPercent: 10
      },
      version: 4
    })
  };
  const payments: CapturedPaymentReader = {
    findCapturedForEnrollment: async (enrollmentId) => ({
      enrollmentId,
      capturedAmountVnd: 100_000
    })
  };
  const clock: TrustedClock = {
    nowEpochMs: () => 2 * 24 * 60 * 60 * 1000
  };
  let stored = 0;
  const requests: RefundRequestStore = {
    findByRequestId: async () => null,
    submitOnce: async (input) => {
      stored++;
      assert.equal(input.expectedEnrollmentVersion, 4);
      assert.equal(input.refundAmountVnd, 80_000);
      return { kind: "RECORDED", refundAmountVnd: input.refundAmountVnd };
    }
  };

  const useCase = new RequestCourseRefund(
    enrollments,
    payments,
    requests,
    clock,
    new RefundEligibilityPolicy(STANDARD_REFUND_TERMS)
  );
  const result = await useCase.execute({
    requestId: "refund-1",
    enrollmentId: "enr-1"
  });

  assert.deepEqual(result, {
    kind: "REQUESTED",
    refundAmountVnd: 80_000
  });
  assert.equal(stored, 1);
});
```

Test này kiểm chứng cách use case **sử dụng** chính sách và port. Nó chưa chứng minh `SqlRefundRequestStore` có transaction đúng, kiểm tra version chính xác hoặc ghi outbox nguyên tử. Những cam kết đó cần integration test với persistence adapter.

### 9.3. Những integration test quan trọng

- Hai yêu cầu hoàn tiền dùng cùng `requestId` đến đồng thời: chỉ có một request được ghi, không tạo hai lệnh hoàn tiền.
- Version enrollment đổi giữa lúc đọc và lúc commit: adapter từ chối snapshot cũ theo hợp đồng đã chọn.
- Outbox event và bản ghi yêu cầu hoàn tiền được ghi cùng transaction; khi transaction rollback không có event giả.
- Khi payment gateway timeout sau khi nhận lệnh, worker dùng idempotency key/đối soát thay vì tự phát hành lệnh thứ hai không kiểm soát.
- Dữ liệu payment adapter trả về đúng số tiền **đã thu** và đơn vị tiền; không nhầm số tiền niêm yết, điểm thưởng hoặc trạng thái thanh toán chờ xử lý.

Đó là các kiểm tra thuộc boundary công nghệ. Chúng bổ sung cho unit test domain, không thay thế nhau.

## 10. Những ví dụ khác về quy tắc có thể thuộc domain service

Domain service không giới hạn ở phép tính tiền. Cách nhận diện vẫn là **quy tắc có ý nghĩa nghiệp vụ + không có entity sở hữu tự nhiên + có thể tách khỏi cơ chế ngoại vi**.

| Tình huống | Domain service ứng viên | Vì sao không mặc định đặt trên một entity? |
| --- | --- | --- |
| Xét tín chỉ tương đương khi chuyển chương trình học | `CreditTransferPolicy` | Cần đối chiếu hồ sơ học tập, chuẩn đầu ra và quy định chương trình |
| Phân bổ một mức ưu đãi chung qua nhiều hạng mục đơn hàng | `PromotionAllocationPolicy` | Quy tắc kết hợp mức ưu đãi, dòng hàng và giới hạn chiến dịch |
| Xác định phí hủy đặt lịch theo nhiều điều khoản | `CancellationFeePolicy` | Dựa trên lịch hẹn, hợp đồng, thời điểm hủy và chính sách |
| Đánh giá điều kiện chuyển cấp hội viên | `MembershipQualificationPolicy` | Có thể cần thông tin tích lũy từ nhiều nguồn có vòng đời độc lập |
| Định giá theo hợp đồng và phân loại khách | `ContractPricingPolicy` | Kết hợp báo giá, điều khoản hợp đồng và loại khách |

Danh sách chỉ gợi ý. Nếu ở một hệ thống cụ thể, `Order` đã sở hữu toàn bộ quy tắc phân bổ khuyến mãi và các giá trị cần thiết, đưa phương thức đó vào `Order` có thể đúng hơn việc tạo `PromotionAllocationPolicy` riêng. Cần đặt logic ở **chủ sở hữu tự nhiên**, không máy móc theo tên ví dụ.

### 10.1. Quy tắc chuyển tín chỉ

Giả sử cần kiểm tra một học phần đã hoàn thành có tương đương với học phần bắt buộc trong chương trình mới không. Dữ liệu gồm kết quả học tập đã xác nhận, chuẩn năng lực học phần và bảng quy đổi do hội đồng học thuật phê duyệt.

Nếu việc xác định tương đương là một **quy tắc học thuật độc lập**, domain service `CreditTransferPolicy` có thể nhận các value object tương ứng và trả kết quả như `ACCEPTED`, `NEEDS_REVIEW` hoặc `REJECTED`. Application lấy hồ sơ, tải bảng quy đổi, gọi chính sách và lưu quyết định; adapter làm việc với hệ thống quản lý học tập.

Ngược lại, gọi một API học vụ bên ngoài để lấy quyết định đã được hệ thống kia phê duyệt chỉ là **tương tác qua port**. Không nên gọi adapter đó là domain service chỉ vì kết quả của API có liên quan đến nghiệp vụ.

## 11. Khi nào **không** tạo domain service?

### 11.1. Quy tắc chỉ phụ thuộc trạng thái của một entity

Nếu `Enrollment` biết trạng thái hiện tại và lệnh `cancel()` phải từ chối khi đã hoàn tất, phương thức trên entity là nơi tự nhiên:

```ts
// enrollment/domain/enrollment.ts
export class Enrollment {
  constructor(
    readonly id: string,
    private status: "ACTIVE" | "COMPLETED" | "CANCELLED"
  ) {}

  cancel(): void {
    if (this.status === "COMPLETED") {
      throw new Error("Completed enrollment cannot be cancelled");
    }
    this.status = "CANCELLED";
  }

  getStatus() {
    return this.status;
  }
}
```

Đưa logic này sang `EnrollmentDomainService.cancel(enrollment)` mà chỉ sửa trường trạng thái của entity có thể làm entity trở thành **anemic model**: dữ liệu và bất biến bị tách khỏi nơi sở hữu. Domain service không nên dùng để vượt qua encapsulation của aggregate root.

### 11.2. Chỉ có thao tác CRUD hoặc điều phối I/O

Một lớp thực hiện `repository.findById()` rồi `repository.save()`, không có quy tắc nghiệp vụ riêng, thường là application service hoặc một phần của use case. Nếu nó chỉ bọc `PrismaClient`, nó có thể là adapter. Đặt nó trong `domain/` không thay đổi bản chất.

### 11.3. Có một hàm tính toán nhỏ gọn, không cần trạng thái

Một hàm `isPassingScore(score, threshold)` có thể nằm trong value object hoặc module domain thuần túy. Không cần class service chỉ để chứa một hàm không có chính sách độc lập. Với domain service, **hàm thuần túy có tên rõ** cũng là một cách biểu diễn hợp lệ; không có quy tắc “phải có class”.

### 11.4. Tạo service chỉ vì nhiều entity cùng xuất hiện trong một use case

Use case đăng ký khóa học phải đọc học viên, khóa học và gói học không có nghĩa cần một `RegistrationDomainService` làm toàn bộ quy trình. Nếu các entity tự bảo vệ bất biến, application có thể điều phối các bước, còn domain service chỉ được tạo cho một **quy tắc liên miền cụ thể** chưa có chủ sở hữu rõ.

### 11.5. Đưa mọi chính sách vào một “God service”

Một `BusinessRulesService` chứa hoàn tiền, giảm giá, ghi danh, phân quyền và gửi thông báo có cohesion thấp. Hãy chia theo **năng lực và lý do thay đổi**, tránh một nơi tổng hợp mọi hành vi khó phân loại. Hợp đồng nhỏ, tên nghiệp vụ rõ giúp code dễ tìm và dễ kiểm thử.

## 12. Quy trình xác định đúng vị trí quy tắc

### Bước 1. Viết quy tắc thành một câu có thể kiểm chứng

Ví dụ: “Lượt ACTIVE, yêu cầu trong 7 ngày và tiến độ dưới 20% được hoàn 80% số tiền đã thu.” Tránh bắt đầu từ tên class như `RefundManager`. Câu nghiệp vụ cho thấy dữ kiện cần, kết quả và các ngưỡng cần test.

### Bước 2. Liệt kê những entity/value object tham gia

Ghi rõ ai sở hữu trạng thái, ai sở hữu khoản tiền và ai ban hành điều khoản. Phân biệt **dữ liệu cần để đánh giá** với **thao tác cần chạy để lấy dữ liệu**.

### Bước 3. Thử đặt quy tắc vào từng chủ thể tự nhiên

Hỏi `Enrollment` có nên hiểu số tiền đã thu hay không; `Payment` có nên hiểu tiến độ khóa học hay không. Nếu việc đặt quy tắc vào một chủ thể làm nó phụ thuộc vào thông tin của nhiều vòng đời độc lập, xem xét domain service.

### Bước 4. Phân biệt quyết định và quy trình

Chính sách hoàn tiền thuộc domain. Tra dữ liệu, kiểm tra quyền người gọi, bắt đầu transaction, lưu yêu cầu và phát outbox thuộc use case/adapter theo quyền sở hữu. Không trộn cả hai chỉ vì cùng phục vụ một nút “Yêu cầu hoàn tiền”.

### Bước 5. Định nghĩa hợp đồng domain bằng kiểu và kết quả có nghĩa

Ưu tiên dữ kiện cần thiết và các kiểu domain như `RefundTerms`, `CapturedPaymentFacts`, `RefundDecision`. Không truyền `HttpRequest`, ORM entity hay provider response vào domain.

### Bước 6. Kiểm thử các trường hợp biên trước khi nối hạ tầng

Đặc biệt kiểm tra đúng/ngay sau thời hạn, ngưỡng tiến độ, làm tròn tiền và dữ liệu mâu thuẫn. Khi test cần khởi động SQL hoặc mạng chỉ để xác nhận một phép tính hoàn tiền, boundary có thể chưa đúng.

### Bước 7. Bảo đảm bất biến tại điểm ghi

Khi quyết định dẫn đến state change, xác định transaction, version, idempotency và xử lý request đồng thời. Domain service tính trên snapshot; nó không tự bảo đảm rằng snapshot còn mới khi commit.

### Bước 8. Rà soát Dependency Rule

Kiểm tra domain không import application/adapter/SDK; application gọi domain và port do phía trong sở hữu; outbound adapter hiện thực port và ánh xạ dữ liệu; composition root nối các implementation cụ thể.

## 13. Bài tập áp dụng: chính sách xét điều kiện chuyển học phần

Một nền tảng đào tạo cho phép học viên **chuyển kết quả học phần** từ chương trình A sang chương trình B. Quy tắc được xác nhận:

- Học phần nguồn phải có kết quả đạt.
- Số tín chỉ nguồn phải **không ít hơn** số tín chỉ đích.
- Mã chuẩn đầu ra của hai học phần phải có trong danh sách tương đương được hội đồng học thuật phê duyệt.
- Kết quả chỉ cho biết có đủ điều kiện chuyển tín chỉ hay không và lý do; việc ghi nhận tín chỉ được thực hiện ở một bước riêng.
- Hồ sơ kết quả, danh mục học phần và bảng tương đương có các chủ sở hữu dữ liệu khác nhau.

**Nhiệm vụ:**

1. Xác định entity hoặc value object nào sở hữu từng dữ kiện.
2. Có entity nào là nơi tự nhiên sở hữu toàn bộ quy tắc này không?
3. Đề xuất tên domain service cùng input/output, không dùng kiểu database.
4. Phân biệt việc **đánh giá điều kiện** với việc **đọc các nguồn dữ liệu và lưu quyết định**.
5. Nêu ít nhất bốn unit test và hai integration test cần thực hiện.

### 13.1. Gợi ý lời giải

Có thể định nghĩa `CreditTransferPolicy` nhận:

```ts
type CompletedCourse = Readonly<{
  passed: boolean;
  credits: number;
  outcomeCode: string;
}>;

type TargetCourse = Readonly<{
  requiredCredits: number;
  outcomeCode: string;
}>;

type ApprovedEquivalence = Readonly<{
  sourceOutcomeCode: string;
  targetOutcomeCode: string;
}>;

type TransferDecision =
  | Readonly<{ kind: "ACCEPTED" }>
  | Readonly<{
      kind: "REJECTED";
      reason: "NOT_PASSED" | "NOT_ENOUGH_CREDITS" | "NO_EQUIVALENCE";
    }>;

function assessCreditTransfer(
  completed: CompletedCourse,
  target: TargetCourse,
  equivalences: readonly ApprovedEquivalence[]
): TransferDecision {
  if (!completed.passed) {
    return { kind: "REJECTED", reason: "NOT_PASSED" };
  }
  if (completed.credits < target.requiredCredits) {
    return { kind: "REJECTED", reason: "NOT_ENOUGH_CREDITS" };
  }
  const matched = equivalences.some(
    (item) =>
      item.sourceOutcomeCode === completed.outcomeCode &&
      item.targetOutcomeCode === target.outcomeCode
  );
  return matched
    ? { kind: "ACCEPTED" }
    : { kind: "REJECTED", reason: "NO_EQUIVALENCE" };
}
```

Đây là **hàm domain service**, không phải interface SDK. Trong hệ thống thật, các input cần được chuẩn hóa/kiểm tra tính hợp lệ (số tín chỉ dương, mã chuẩn đầu ra hợp lệ, phiên bản bảng quy đổi). Application đọc hồ sơ, danh mục và bảng tương đương qua các reader port, gọi hàm rồi lưu quyết định hoặc yêu cầu chuyển tín chỉ qua repository; adapter hiện thực I/O.

Unit test nên có: học phần không đạt, thiếu tín chỉ, đủ tín chỉ nhưng không tương đương, vừa đủ tín chỉ và tương đương được chấp nhận. Integration test nên xác minh adapter nạp đúng **phiên bản quy định đã phê duyệt**, đồng thời việc lưu quyết định và xử lý trùng lặp được thực hiện theo hợp đồng đã chọn.

Một điều kiện còn cần làm rõ là **thời điểm hiệu lực** của bảng tương đương. Nếu bảng thay đổi giữa lúc tra cứu và ghi nhận, use case có thể phải giữ phiên bản chính sách đã dùng trong quyết định để phục vụ kiểm toán. Bài toán này là ranh giới nhất quán/lưu trữ, không làm thay đổi bản chất thuần domain của hàm đánh giá.

## 14. Những sai lầm phổ biến khi triển khai domain service

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| `RefundDomainService` gọi trực tiếp payment SDK | Policy phụ thuộc provider, khó test và đổi nhà cung cấp | Domain service tính toán; application/adapter thực hiện hoàn tiền |
| Mọi method của entity được chuyển sang `EntityService` | Entity mất vai trò bảo vệ bất biến, xuất hiện anemic model | Đưa hành vi thuộc một entity về entity/aggregate root |
| Domain service import `HttpRequest` hoặc ORM model | Phụ thuộc hướng ra ngoài, trái Dependency Rule | Ánh xạ dữ kiện sang kiểu domain tại adapter |
| Domain service vừa tra DB vừa tính tiền vừa ghi outbox | Nhiều lý do thay đổi, ranh giới transaction khó nhìn | Tách quyết định và workflow; tạo port I/O ở application |
| Domain service dựa vào `Date.now()` hoặc biến toàn cục | Test khó lặp lại, kết quả phụ thuộc môi trường | Truyền thời điểm và cấu hình chính sách tường minh |
| Kết quả chỉ là `boolean` dù có nhiều lý do từ chối | Application phải đoán lỗi; UX và kiểm toán kém | Dùng decision type có trạng thái và lý do rõ |
| Kết hợp nhiều aggregate thành một aggregate khổng lồ | Coupling, lock contention và chi phí tải tăng | Dùng dữ kiện cần thiết và phối hợp qua use case |
| Đánh giá một lần rồi ghi mà không kiểm soát cạnh tranh | Quyết định dựa trên snapshot cũ, có thể sai tại điểm commit | Version/lock/transaction và chính sách retry phù hợp |
| Tạo `IDomainPolicy` cho mọi hàm thuần túy | Tăng lớp gián tiếp mà không giảm phụ thuộc | Dùng hàm/class domain trực tiếp khi đủ rõ |
| Nhầm lẫn `APPROVED` với “đã hoàn tiền” | Báo sai kết quả và bỏ qua lỗi sau commit | Tách quyết định, yêu cầu hoàn tiền, xử lý và đối soát |

## 15. Checklist để review một domain service

1. **Quy tắc được diễn đạt bằng câu nghiệp vụ rõ ràng chưa?** Có thể nêu input, output và điều kiện biên mà không nhắc ORM, HTTP hay SDK không?
2. **Đã thử đặt quy tắc ở entity/value object sở hữu tự nhiên chưa?** Nếu chỉ sửa state của một entity, vì sao không dùng method trên entity đó?
3. **Domain service có đang tạo ra quyết định thực sự?** Hay chỉ đọc/ghi dữ liệu và forward lời gọi?
4. **Các dữ kiện đến từ nhiều chủ thể độc lập phải không?** Có lý do rõ để không gộp chúng vào một aggregate không?
5. **Hợp đồng có nhỏ, có ngữ nghĩa và đủ kết quả lỗi không?** Có đang đưa quá nhiều DTO kỹ thuật vào miền không?
6. **Tính toán có thể kiểm thử độc lập không?** Các test có cần database, network hoặc đồng hồ thực không?
7. **Quyền sở hữu I/O có rõ không?** Use case lấy dữ liệu và lưu kết quả; adapter hiện thực persistence/external API; composition root lắp ghép.
8. **Điều kiện nhất quán đã được định nghĩa chưa?** Quyết định dựa trên snapshot nào, kiểm tra thế nào nếu dữ liệu thay đổi trước khi commit?
9. **Có tránh trừu tượng hóa suy đoán không?** Class/strategy/interface mới có giải quyết lý do thay đổi thật không?
10. **Dependency Rule có được giữ không?** Domain không import các cơ chế ở vòng ngoài; chỉ application và adapter phối hợp những phụ thuộc cụ thể.

## 16. Kết luận

**Domain service** là công cụ đặt một quy tắc nghiệp vụ ở đúng vị trí khi quy tắc có ý nghĩa rõ ràng nhưng **không thuộc tự nhiên về một entity hoặc value object duy nhất**. Nó giúp chính sách được diễn đạt và kiểm thử độc lập, tránh ép entity biết dữ liệu thuộc aggregate khác và tránh đặt công thức nghiệp vụ trong controller, repository hoặc SDK adapter.

Đặt hành vi thuộc một entity vào **entity**; đặt quyết định liên khái niệm không có chủ thể tự nhiên vào **domain service**; đặt trình tự tải dữ liệu, gọi policy và ghi kết quả vào **application use case**; đặt I/O cụ thể vào **adapter** và lắp ghép trong **composition root**. Cách chia này giữ đúng tinh thần Clean Architecture: chính sách nghiệp vụ độc lập với giao diện, cơ sở dữ liệu và framework theo Dependency Rule.

Khi phân vân, hãy tự hỏi: **“Ai thật sự sở hữu bất biến này? Nếu không có một entity nào sở hữu nó, liệu đây có phải một quyết định nghiệp vụ có thể đánh giá trên các dữ kiện domain, độc lập với I/O hay không?”**
