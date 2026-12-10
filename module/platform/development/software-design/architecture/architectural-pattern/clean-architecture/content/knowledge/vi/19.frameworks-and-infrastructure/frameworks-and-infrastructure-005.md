# Bọc thư viện bên thứ ba theo khả năng cần dùng thay vì toàn bộ bề mặt API

Một SDK có thể cung cấp hàng trăm phương thức: tạo email template, quản lý contact, gửi thông báo, thống kê chiến dịch, cấu hình webhook, tìm message và thay đổi tài khoản. Nhưng Use Case của nền tảng học tập có thể chỉ cần **xếp hàng gửi thông báo chứng chỉ vừa được cấp**. Nếu đưa cả SDK vào Application, Use Case sẽ biết quá nhiều thứ mà nghiệp vụ không cần. Mỗi lần SDK đổi phiên bản, những thay đổi ở vòng ngoài sẽ lan vào phần chính sách đáng lẽ ổn định.

Trong **Clean Architecture**, framework và thư viện bên thứ ba thường là **chi tiết ở vòng ngoài**. **Dependency Rule** yêu cầu mã nguồn phụ thuộc hướng vào những chính sách phía trong. Domain và Application không nên import client, request DTO, exception hoặc enum của một nhà cung cấp email, thanh toán, lưu trữ hay tìm kiếm.

Giải pháp là định nghĩa **port theo khả năng thực sự được bên sử dụng yêu cầu (consumer-owned capability)**, rồi xây **adapter/anti-corruption layer** chuyển đổi giữa hợp đồng ứng dụng và API nhà cung cấp. “Bọc thư viện” không có nghĩa sao chép mọi phương thức SDK dưới tên interface mới.

Bài thuộc chương **Framework và hạ tầng** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Theo mô tả module, người học áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo Dependency Rule; thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc để tái cấu trúc hệ thống dễ thay đổi hơn. Chủ đề bài là **“Bọc thư viện bên thứ ba theo khả năng cần dùng thay vì toàn bộ bề mặt API”**.

**Mục tiêu:** phân biệt wrapper kỹ thuật và capability port; thiết kế API nội bộ theo mục tiêu Use Case; chuyển đổi request/response/lỗi nhà cung cấp; đặt config và credentials ở vòng ngoài; xử lý idempotency, trạng thái chưa xác định và bảo mật; kiểm thử SDK adapter và giới hạn mức độ trừu tượng hóa.

## 1. Vấn đề: interface đổi tên SDK nhưng không che được công nghệ

Giả sử hệ thống gửi email thông báo sau khi cấp chứng chỉ. Một nhóm định nghĩa:

~~~typescript
// PHẢN VÍ DỤ: wrapper gần như mirror SDK.
interface EmailSdkWrapper {
  request(
    method: "GET" | "POST" | "DELETE",
    path: string,
    headers: Record<string, string>,
    body?: unknown
  ): Promise<{ statusCode: number; data: unknown }>;

  createTemplate(args: unknown): Promise<unknown>;
  updateContact(args: unknown): Promise<unknown>;
  listMessages(args: unknown): Promise<unknown>;
  updateWebhook(args: unknown): Promise<unknown>;
}
~~~

Use Case vẫn phải gọi:

~~~typescript
// PHẢN VÍ DỤ: Application biết route, headers, template.
const result = await email.request(
  "POST",
  "/v3/messages",
  { "X-Provider-Tenant": tenantId },
  {
    template_key: "certificate-issued-v7",
    recipient: learner.email,
    parameters: {
      recipient_name: learner.name,
      verification_url: verificationUrl
    }
  }
);

if (result.statusCode === 202) {
  // Dễ nhầm 202 Accepted thành email đã được giao.
}
~~~

Vấn đề không nằm ở số dòng. Đây là **SDK-shaped abstraction**: thay provider thì Application phải sửa route, header, trạng thái và payload.

Hậu quả:

1. Application học ngôn ngữ của nhà cung cấp thay vì ngôn ngữ nghiệp vụ.
2. Unit tests phải mock HTTP/SDK response chi tiết.
3. Thay SDK/version hoặc thêm nhà cung cấp khác gây sửa dây chuyền.
4. Một wrapper đa năng có nhiều phương thức không liên quan tới consumer.
5. Trạng thái provider dễ bị hiểu sai, chẳng hạn “đã nhận yêu cầu” thành “đã giao email”.
6. Exception mạng, lỗi cấu hình và từ chối nghiệp vụ bị trộn lẫn.
7. Chi tiết token, template và dữ liệu cá nhân dễ rò vào logs/Output Model.

**Câu hỏi đúng:** Use Case cần **khả năng gì**, không phải muốn sử dụng những method nào của SDK.

## 2. “Khả năng cần dùng” là một hợp đồng có nghĩa với phía sử dụng

Capability thể hiện hành động hoặc thông tin được yêu cầu bởi Use Case, với input/output đủ cho quyết định ứng dụng.

| Nhu cầu phía trong | Port nên diễn đạt | Không cần đưa qua port |
| --- | --- | --- |
| Gửi thông báo chứng chỉ | `CertificateNoticeSender.queueIssuedCertificate(...)` | HTTP endpoint, template key, SDK message object |
| Thu khoản thanh toán được phê duyệt | `PaymentCaptureGateway.capture(...)` | Provider SDK charge args |
| Kiểm tra nội dung trước công bố | `ContentReviewGateway.reviewForPublication(...)` | Raw moderation JSON |
| Lưu file chứng chỉ | `CertificateArchive.save(...)` | Bucket SDK object, ACL-specific request |
| Tra cứu tỷ giá | `ExchangeRateReader.getRate(...)` | Provider API query schema |
| Tạo link tải có giới hạn | `DownloadLinkIssuer.issueForDocument(...)` | Cloud signer SDK và credentials |

Một port tốt thường:

- Có tên mô tả **nhiệm vụ**, không chỉ kỹ thuật.
- Chỉ nhận trường cần dùng, có định danh, đơn vị và ngữ nghĩa rõ.
- Trả trạng thái mà bên sử dụng cần phân biệt.
- Không yêu cầu caller biết version SDK hoặc provider-specific exception.
- Có bảo đảm đúng mức: “accepted”, “committed”, “delivered” không bị dùng lẫn.
- Có thể fake trong unit test mà không tạo network/SDK client.

Không phải cứ interface chỉ có một method là tốt. **Độ kết dính theo năng lực và người tiêu thụ** quan trọng hơn số method.

## 3. Wrapper, Adapter và Anti-Corruption Layer

Ba tên gọi thường bị lẫn:

**Wrapper** là lớp bao thư viện để đơn giản hóa việc gọi, gắn logging hoặc quản lý vòng đời. Wrapper có thể mirror SDK mà không hề đảo ngược phụ thuộc.

**Adapter** triển khai interface do phía trong sở hữu bằng cách gọi thư viện hoặc hệ thống ở phía ngoài. Nó dịch input/output theo hai chiều.

**Anti-Corruption Layer (ACL)** là nhóm translator/adapter bảo vệ mô hình ứng dụng khỏi những khái niệm của một hệ thống bên ngoài. Nó có thể bao gồm parser, enum mapper, error translator và policy phiên bản API.

Vì thế:

- `UniversalEmailClient` dùng **nội bộ hạ tầng** để chia sẻ connection/logging có thể phù hợp.
- `CertificateNoticeSender` thuộc Application phải được thiết kế theo mục tiêu gửi thông báo chứng chỉ.
- `SdkCertificateNoticeSender` nằm tại adapter, gọi provider client và trả kết quả ứng dụng.

**Không nên biến tên “Adapter” thành vật trang trí.** Nếu Application vẫn phải nhập `templateId`, `path` và `headers`, ranh giới chưa giải quyết vấn đề cốt lõi.

## 4. Sơ đồ phụ thuộc mã nguồn

~~~mermaid
flowchart TB
    WORKER["Outbox Worker<br/>Input Adapter"] --> UC["DispatchCertificateNotice<br/>Use Case"]
    UC --> DOMAIN["Certificate<br/>Domain Entity"]
    UC --> READ["CertificateReader<br/>Application Port"]
    UC --> PORT["CertificateNoticeSender<br/>Application Port"]
    DB["SQL Certificate Reader<br/>Persistence Adapter"] --> READ
    DB --> DOMAIN
    ADAPTER["SdkCertificateNoticeSender<br/>Integration Adapter"] --> PORT
    ADAPTER --> TRANS["Provider Translator"]
    TRANS --> SDK["Email Provider SDK"]
    ROOT["Composition Root"] --> UC
    ROOT --> DB
    ROOT --> ADAPTER
~~~

Mũi tên diễn đạt **phụ thuộc source code**, không phải thứ tự thực thi. Use Case gọi output port ở runtime, nhưng không import implementation của nó.

- Domain biết chứng chỉ đã được cấp hay chưa.
- Application quyết định khi nào cần gửi thông báo và xử lý kết quả.
- Adapter chuyển các kiểu và lỗi provider thành contract phía trong.
- Composition root tạo SDK client, kiểm tra cấu hình và inject adapter.
- Worker điều phối event đã commit, ack, retry hoặc reconciliation.
- Presenter không tự gọi SDK để “hoàn tất” nghiệp vụ.

### Syntactic leakage và semantic leakage

**Rò import trực tiếp:**

~~~typescript
// PHẢN VÍ DỤ: Application tham chiếu kiểu của vendor SDK.
import type { VendorQueueRequest } from "email-provider-sdk";

interface CertificateNoticeSender {
  queue(request: VendorQueueRequest): Promise<unknown>;
}
~~~

**Rò ngữ nghĩa dù không import SDK:**

~~~typescript
// VẪN ĐÁNG NGỜ: một bản sao giao thức provider.
interface EmailGateway {
  post(input: {
    endpoint: string;
    headers: Record<string, string>;
    templateId: string;
    variables: Record<string, unknown>;
  }): Promise<{ vendorStatus: string; code: number }>;
}
~~~

Code review cần đọc **chữ ký và trách nhiệm** của port, không chỉ kiểm tra hướng import bằng linter.

## 5. Tình huống xuyên suốt: thông báo chứng chỉ đã cấp

Sau khi học viên hoàn thành khóa học:

1. Transaction cấp chứng chỉ đánh dấu Certificate là **ISSUED**.
2. Trong cùng transaction, hệ thống ghi một outbox event `CertificateIssued`.
3. Outbox worker nhận event đã commit với `deliveryId` ổn định.
4. Worker gọi `DispatchCertificateNotice`, Use Case đọc Certificate và xác nhận đủ điều kiện.
5. Application port yêu cầu provider xếp hàng thông báo, không tự tạo HTTP request.
6. Adapter chọn template, tạo URL xác minh trên hostname tin cậy và gọi SDK.
7. Worker quyết định ack, reschedule hoặc đối soát theo kết quả.

Ngữ nghĩa kết quả:

- Provider **ACCEPTED** nghĩa là đã nhận yêu cầu để xử lý; chưa chứng minh email đã được giao.
- Provider xác nhận recipient invalid là một từ chối xác định.
- Throttling xác định khác timeout mất phản hồi.
- Nếu kết quả chưa biết, không tự tạo gửi lại với delivery ID mới.
- Provider schema/code mới cần đánh giá, không được mặc định thành thành công.

**Giới hạn ví dụ:** email provider và các field response trong bài là **giả định để minh họa**. Không có khẳng định một nhà cung cấp thực tế dùng chính xác template key, `dedupe_key` hoặc `queued`. Khi triển khai phải kiểm tra tài liệu và sandbox.

## 6. Domain Entity bảo vệ trạng thái chứng chỉ

~~~typescript
// domain/Certificate.ts
export type CertificateStatus = "DRAFT" | "ISSUED";

export type IssuedCertificateDetails = Readonly<{
  certificateId: string;
  recipientEmail: string;
  recipientName: string;
  courseTitle: string;
  verificationCode: string;
}>;

export class Certificate {
  constructor(
    readonly id: string,
    readonly status: CertificateStatus,
    readonly learnerEmail: string,
    readonly learnerName: string,
    readonly courseTitle: string,
    readonly verificationCode: string | null
  ) {
    if (!id.trim() ||
        !learnerEmail.trim() ||
        !learnerName.trim() ||
        !courseTitle.trim()) {
      throw new Error("INVALID_CERTIFICATE_DATA");
    }

    if (status !== "DRAFT" && status !== "ISSUED") {
      throw new Error("INVALID_CERTIFICATE_STATUS");
    }

    if (status === "ISSUED" &&
        (verificationCode === null ||
         !verificationCode.trim())) {
      throw new Error("ISSUED_CERTIFICATE_NEEDS_VERIFICATION_CODE");
    }
  }

  detailsForNotification(): IssuedCertificateDetails | null {
    if (this.status !== "ISSUED" ||
        this.verificationCode === null) {
      return null;
    }

    return Object.freeze({
      certificateId: this.id,
      recipientEmail: this.learnerEmail,
      recipientName: this.learnerName,
      courseTitle: this.courseTitle,
      verificationCode: this.verificationCode
    });
  }
}
~~~

Đây là Domain Entity minh họa. Nó biết trạng thái chứng chỉ, không biết SDK, template, SMTP, HTTP 202 hay API key.

Verification code là dữ liệu để tra chứng chỉ. Việc chuyển thành URL của kênh email thuộc adapter/biên trình bày; origin phải đáng tin cậy. Trong hệ thống thật, cần thêm chính sách về thu hồi, bảo vệ verification code, data privacy và trạng thái giao chứng chỉ.

## 7. Capability port: yêu cầu một hành động có nghĩa

~~~typescript
// application/ports/CertificateNoticeSender.ts
export type IssueNoticeCommand = Readonly<{
  deliveryId: string;
  certificateId: string;
  recipientEmail: string;
  recipientName: string;
  courseTitle: string;
  verificationCode: string;
}>;

export type CertificateNoticeOutcome =
  | Readonly<{ kind: "ACCEPTED"; receiptId: string }>
  | Readonly<{
      kind: "PERMANENT_REJECTION";
      reason: "INVALID_RECIPIENT" | "PROVIDER_POLICY";
    }>
  | Readonly<{
      kind: "RETRYABLE_REJECTION";
      reason: "THROTTLED";
      retryAfterSeconds?: number;
    }>
  | Readonly<{ kind: "UNKNOWN" }>;

export interface CertificateNoticeSender {
  queueIssuedCertificate(
    command: IssueNoticeCommand
  ): Promise<CertificateNoticeOutcome>;
}
~~~

Port này **không** có method quản lý campaign, webhook, template, contact hoặc toàn bộ SDK. Nó chỉ trả những kết quả mà Use Case/worker thực sự cần.

| Outcome | Ý nghĩa | Không được suy diễn |
| --- | --- | --- |
| `ACCEPTED` | Provider xác nhận đã nhận để xử lý và có receipt | Email đã được giao/đọc |
| `PERMANENT_REJECTION` | Provider trả từ chối xác định, không nên retry vô điều kiện | Certificate không hợp lệ |
| `RETRYABLE_REJECTION` | Provider xác nhận từ chối tạm thời | Retry tùy tiện không có giới hạn |
| `UNKNOWN` | Không biết request đã được nhận hay chưa | Chắc chắn chưa gửi |

**Trách nhiệm bảo đảm của port phải được viết rõ.** Nếu consumer cần delivery confirmation, đó là một capability bổ sung, không thể chỉ đổi tên ACCEPTED thành DELIVERED.

## 8. Use Case chỉ phụ thuộc Domain và port

~~~typescript
// application/DispatchCertificateNotice.ts
import { Certificate } from "../domain/Certificate";
import {
  CertificateNoticeSender,
  CertificateNoticeOutcome
} from "./ports/CertificateNoticeSender";

export interface CertificateReader {
  findById(certificateId: string): Promise<Certificate | null>;
}

export type DispatchCertificateNoticeInput = Readonly<{
  certificateId: string;
  deliveryId: string;
}>;

export type DispatchCertificateNoticeResult =
  | Readonly<{ kind: "QUEUED"; receiptId: string }>
  | Readonly<{
      kind: "NOT_SENT";
      reason:
        | "INVALID_JOB"
        | "CERTIFICATE_NOT_FOUND"
        | "CERTIFICATE_NOT_ISSUED"
        | "INVALID_RECIPIENT"
        | "PROVIDER_POLICY";
    }>
  | Readonly<{
      kind: "RETRY_LATER";
      retryAfterSeconds?: number;
    }>
  | Readonly<{ kind: "RECONCILE_PROVIDER_OUTCOME" }>;

function unreachable(value: never): never {
  throw new Error("UNHANDLED_SEND_RESULT: " + value);
}

export class DispatchCertificateNotice {
  constructor(
    private readonly certificates: CertificateReader,
    private readonly sender: CertificateNoticeSender
  ) {}

  async execute(
    input: DispatchCertificateNoticeInput
  ): Promise<DispatchCertificateNoticeResult> {
    if (typeof input.certificateId !== "string" ||
        !input.certificateId.trim() ||
        typeof input.deliveryId !== "string" ||
        !input.deliveryId.trim()) {
      return { kind: "NOT_SENT", reason: "INVALID_JOB" };
    }

    const certificate = await this.certificates.findById(
      input.certificateId
    );
    if (!certificate) {
      return { kind: "NOT_SENT", reason: "CERTIFICATE_NOT_FOUND" };
    }

    const details = certificate.detailsForNotification();
    if (!details) {
      return { kind: "NOT_SENT", reason: "CERTIFICATE_NOT_ISSUED" };
    }

    const outcome: CertificateNoticeOutcome =
      await this.sender.queueIssuedCertificate({
        deliveryId: input.deliveryId,
        ...details
      });

    switch (outcome.kind) {
      case "ACCEPTED":
        return { kind: "QUEUED", receiptId: outcome.receiptId };
      case "PERMANENT_REJECTION":
        return { kind: "NOT_SENT", reason: outcome.reason };
      case "RETRYABLE_REJECTION":
        return {
          kind: "RETRY_LATER",
          retryAfterSeconds: outcome.retryAfterSeconds
        };
      case "UNKNOWN":
        return { kind: "RECONCILE_PROVIDER_OUTCOME" };
      default:
        return unreachable(outcome);
    }
  }
}
~~~

Use Case không tạo SDK client, không đặt HTTP header, không chọn template key. Có thể đổi provider mà không làm thay đổi quy tắc “chỉ gửi thông báo khi chứng chỉ đã cấp”.

**Bảo mật input job:** `deliveryId` phải là định danh ổn định từ event được xác thực hoặc kho outbox, không phải giá trị client ngoài tự do chọn để gửi thư tới người bất kỳ. Nếu có multi-tenant, cần xác định tenant và owner theo nguồn đáng tin cậy.

**Lỗi kỹ thuật khác kết quả nghiệp vụ:** database mất kết nối, credential hỏng hoặc provider trả schema mới không nên bị biến thành `NOT_SENT: INVALID_RECIPIENT`. Những lỗi đó đi qua error boundary/worker failure handling.

## 9. Adapter có nhiệm vụ dịch chứ không quyết định chính sách

SDK adapter được phép:

- Tạo request theo version API của provider.
- Chọn email template từ cấu hình đã kiểm tra.
- Tạo verification URL trên origin tin cậy.
- Chuyển enum/field qua lại, không đưa DTO provider vào lõi.
- Xác thực runtime response từ provider.
- Phân loại known SDK errors và unknown outcome.
- Quản lý timeout, connection reuse, tracing, rate limit và retry an toàn.
- Kiểm soát PII trong logs và hạn chế quyền credentials.

SDK adapter không được:

- Tự quyết định Certificate DRAFT cũng được gửi.
- Tự cập nhật Domain Entity hoặc tính điều kiện cấp chứng chỉ.
- Tự query DB để lấy thêm dữ liệu ngoài contract.
- Trả raw SDK response cho Use Case.
- Mặc định lỗi timeout là từ chối nghiệp vụ hoặc success.

**Adapter có thể phức tạp về kỹ thuật, nhưng hợp đồng với Use Case phải đơn giản và ổn định về ngữ nghĩa.**

## 10. Provider-specific request và outcome giả định

Provider giả định nhận:

~~~json
{
  "recipient": "learner@example.edu",
  "template_key": "certificate-v2",
  "parameters": {
    "recipient_name": "Minh",
    "course_title": "Clean Architecture",
    "verification_url": "https://verify.example.edu/certificates/VERIFY123"
  },
  "dedupe_key": "delivery-1"
}
~~~

Một response xác nhận đã queue:

~~~json
{
  "status": "queued",
  "message_id": "msg-8821"
}
~~~

Các trạng thái khác **theo hợp đồng giả định**:

| Provider | Application outcome | Nghĩa cần giữ |
| --- | --- | --- |
| `queued + message_id` | `ACCEPTED + receiptId` | Đã nhận, chưa chắc đã giao |
| `rejected + invalid_recipient` | `PERMANENT_REJECTION: INVALID_RECIPIENT` | Từ chối xác định |
| `rejected + policy_blocked` | `PERMANENT_REJECTION: PROVIDER_POLICY` | Provider policy |
| `rate_limited` | `RETRYABLE_REJECTION: THROTTLED` | Có thể lên lịch lại |
| Timeout mất phản hồi sau gửi | `UNKNOWN` | Cần đối soát hoặc idempotent retry |
| Unknown status hoặc thiếu field | Lỗi contract | Không suy đoán thành công |

Đây không phải chuẩn chung cho các email SDK. **Phải kiểm tra tài liệu và sandbox provider thật** trước khi áp dụng mapping.

## 11. Translator tách request/response SDK khỏi port

~~~typescript
// adapters/email/ProviderTranslator.ts
import {
  CertificateNoticeOutcome,
  IssueNoticeCommand
} from "../../application/ports/CertificateNoticeSender";

export type VendorQueueRequest = Readonly<{
  recipient: string;
  template_key: string;
  parameters: Readonly<{
    recipient_name: string;
    course_title: string;
    verification_url: string;
  }>;
  dedupe_key: string;
}>;

export class ProviderContractError extends Error {
  constructor() {
    super("UNRECOGNIZED_EMAIL_PROVIDER_RESPONSE");
  }
}

function record(value: unknown): Record<string, unknown> {
  if (value === null ||
      typeof value !== "object" ||
      Array.isArray(value)) {
    throw new ProviderContractError();
  }
  return value as Record<string, unknown>;
}

export function toVendorQueueRequest(
  input: IssueNoticeCommand,
  templateKey: string,
  verifiedOrigin: string
): VendorQueueRequest {
  return {
    recipient: input.recipientEmail,
    template_key: templateKey,
    parameters: {
      recipient_name: input.recipientName,
      course_title: input.courseTitle,
      verification_url:
        verifiedOrigin + "/certificates/" +
        encodeURIComponent(input.verificationCode)
    },
    dedupe_key: input.deliveryId
  };
}

export function fromVendorQueueResponse(
  response: unknown
): CertificateNoticeOutcome {
  const row = record(response);

  if (row.status === "queued") {
    if (typeof row.message_id !== "string" ||
        !row.message_id.trim()) {
      throw new ProviderContractError();
    }
    return { kind: "ACCEPTED", receiptId: row.message_id };
  }

  if (row.status === "rejected") {
    if (row.reason_code === "invalid_recipient") {
      return {
        kind: "PERMANENT_REJECTION",
        reason: "INVALID_RECIPIENT"
      };
    }
    if (row.reason_code === "policy_blocked") {
      return {
        kind: "PERMANENT_REJECTION",
        reason: "PROVIDER_POLICY"
      };
    }
    throw new ProviderContractError();
  }

  if (row.status === "rate_limited") {
    const retryAfter = row.retry_after_seconds;
    if (retryAfter === undefined) {
      return {
        kind: "RETRYABLE_REJECTION",
        reason: "THROTTLED"
      };
    }

    if (typeof retryAfter !== "number" ||
        !Number.isSafeInteger(retryAfter) ||
        retryAfter < 0 || retryAfter > 86_400) {
      throw new ProviderContractError();
    }

    return {
      kind: "RETRYABLE_REJECTION",
      reason: "THROTTLED",
      retryAfterSeconds: retryAfter
    };
  }

  throw new ProviderContractError();
}
~~~

Điểm then chốt:

- Translator nhận input do Application sở hữu và trả Application outcome.
- `template_key`, `dedupe_key` và `message_id` chỉ xuất hiện trong adapter.
- Response dùng `unknown` vì dữ liệu runtime từ provider chưa được xác minh.
- Mã chưa nhận diện **không bị tự động map thành ACCEPTED**.
- RetryAfter được xác thực đúng kiểu, hữu hạn và giới hạn.
- Error message không chứa raw payload/PII.

`verifiedOrigin` phải được xác thực là HTTPS hostname tin cậy trong bootstrap/adapter, không lấy từ Host header hoặc URL tùy ý do client truyền.

## 12. SDK adapter triển khai đúng một capability

~~~typescript
// adapters/email/SdkCertificateNoticeSender.ts
import {
  CertificateNoticeSender,
  CertificateNoticeOutcome,
  IssueNoticeCommand
} from "../../application/ports/CertificateNoticeSender";
import {
  VendorQueueRequest,
  toVendorQueueRequest,
  fromVendorQueueResponse
} from "./ProviderTranslator";

// Interface kỹ thuật này chỉ thuộc ADAPTER.
interface VendorMessageClient {
  queueMessage(request: VendorQueueRequest): Promise<unknown>;
}

// Ví dụ lỗi đã được tầng tích hợp thấp hơn phân loại.
// Triển khai thật cần map từ error classes của SDK cụ thể.
export class ProviderTransportFailure extends Error {}

export class SdkCertificateNoticeSender
  implements CertificateNoticeSender {
  private readonly verifiedOrigin: string;

  constructor(
    private readonly sdk: VendorMessageClient,
    private readonly templateKey: string,
    verificationBaseUrl: string
  ) {
    if (!templateKey.trim()) {
      throw new Error("EMAIL_TEMPLATE_KEY_NOT_CONFIGURED");
    }

    const url = new URL(verificationBaseUrl);
    if (url.protocol !== "https:" ||
        url.username || url.password ||
        url.search || url.hash ||
        url.pathname !== "/") {
      throw new Error("INVALID_VERIFICATION_ORIGIN");
    }

    this.verifiedOrigin = url.origin;
  }

  async queueIssuedCertificate(
    command: IssueNoticeCommand
  ): Promise<CertificateNoticeOutcome> {
    const request = toVendorQueueRequest(
      command,
      this.templateKey,
      this.verifiedOrigin
    );

    let response: unknown;
    try {
      response = await this.sdk.queueMessage(request);
    } catch (error) {
      if (error instanceof ProviderTransportFailure) {
        // Request có thể đã được provider nhận.
        return { kind: "UNKNOWN" };
      }
      // Lỗi config/programming/unauthorized không bị che.
      throw error;
    }

    return fromVendorQueueResponse(response);
  }
}
~~~

Use Case không hề biết SDK client có bao nhiêu method. Adapter chỉ đưa ra một capability port nhỏ, với trạng thái có ý nghĩa.

**Tại sao không catch mọi exception thành UNKNOWN?** Vì API key hỏng, bug validation hoặc exception do sai cấu hình không giống mất kết nối sau khi gửi. Catch-all có thể che lỗi lập trình và tạo vòng retry không bao giờ kết thúc. Chỉ phân loại những SDK errors đã được kiểm chứng.

**Về idempotency:** request có `dedupe_key` trong ví dụ, nhưng điều đó **không bảo đảm** provider thực sự deduplicate. Phải kiểm tra đặc tả provider về phạm vi key, thời hạn lưu, xử lý payload trùng và lỗi timeout.

## 13. Composition root sở hữu cấu hình provider

~~~typescript
// main/compositionRoot.ts — minh họa, không phải file chạy độc lập.
import { DispatchCertificateNotice }
  from "../application/DispatchCertificateNotice";
import { SdkCertificateNoticeSender }
  from "../adapters/email/SdkCertificateNoticeSender";
import { SqlCertificateReader }
  from "../adapters/persistence/SqlCertificateReader";

// Factory, configuration và dbConnection do bootstrap cung cấp.
const sdk = createEmailProviderSdk({
  apiKey: configuration.email.apiKey,
  timeoutMs: configuration.email.timeoutMs
});

const sender = new SdkCertificateNoticeSender(
  { queueMessage: request => sdk.messages.queue(request) },
  configuration.email.certificateTemplateKey,
  configuration.application.verificationOrigin
);

export const dispatchCertificateNotice =
  new DispatchCertificateNotice(
    new SqlCertificateReader(dbConnection),
    sender
  );
~~~

Những factory, `configuration` và `dbConnection` là phụ thuộc giả định của bootstrap. Composition root được phép biết cả adapter và SDK.

Nhiệm vụ của bootstrap:

- Kiểm tra API key/template/origin trước khi nhận traffic.
- Cấp quyền SDK theo nguyên tắc **least privilege**.
- Cấu hình timeout, connection reuse, retry policy có kiểm chứng.
- Quản lý credential bằng secret management, không đưa vào Use Case input.
- Chọn sandbox/fake/production implementation theo môi trường.
- Gắn tracing, metrics và giới hạn concurrency cho provider.
- Không log secrets hoặc toàn bộ request chứa dữ liệu người học.

Một Use Case không nên sửa khi email provider đổi SDK version mà capability vẫn giữ nguyên nghĩa.

## 14. Accepted, Delivered và Outcome Unknown là ba khái niệm khác nhau

Ví dụ provider trả `queued` ngay khi đưa message vào hệ thống của họ. Người nhận có thể vẫn chưa nhận thư vì:

- Provider xử lý bất đồng bộ.
- Email bị bounce/spam filter chặn.
- Quota hoặc chính sách phía người nhận.
- Mailbox bị khóa hoặc địa chỉ đã không còn hợp lệ.
- Có độ trễ giữa queue và delivery.

**ACCEPTED** nghĩa là provider **đã nhận yêu cầu**. **DELIVERED** cần một cơ chế xác minh khác: provider status query, webhook hoặc một quy trình đối soát có độ tin cậy phù hợp.

**UNKNOWN** thường xảy ra khi mất kết nối sau khi gửi request. Có hai khả năng: provider đã nhận nhưng phản hồi mất, hoặc chưa nhận. Không nên mặc định chọn một trong hai.

Nếu UI hoặc worker cần biết “thư đã giao”, nên thiết kế một capability bổ sung:

~~~typescript
export type DeliveryStatus =
  | Readonly<{ kind: "IN_TRANSIT" }>
  | Readonly<{ kind: "DELIVERED"; deliveredAtEpochMs: number }>
  | Readonly<{ kind: "BOUNCED" }>
  | Readonly<{ kind: "UNKNOWN" }>;

export interface CertificateDeliveryStatusReader {
  queryByDeliveryId(deliveryId: string): Promise<DeliveryStatus>;
}
~~~

Đây là **contract bổ sung khi có nhu cầu**, không bắt buộc tạo từ đầu. Provider thật có thể không hỗ trợ truy vấn bằng deliveryId; nếu vậy phải thay cách đối soát, không hứa một năng lực không tồn tại.

## 15. Side effect ngoài database: dùng outbox khi phù hợp

Một DB transaction cấp Certificate **không rollback được email**. Nếu gửi trước COMMIT, học viên có thể nhận thư cho Certificate chưa thực sự tồn tại.

Luồng phù hợp:

~~~mermaid
sequenceDiagram
    participant U as IssueCertificate Use Case
    participant DB as Database
    participant W as Outbox Worker
    participant G as CertificateNoticeSender
    participant P as Email Provider

    U->>DB: BEGIN
    U->>DB: INSERT / UPDATE Certificate ISSUED
    U->>DB: INSERT Outbox CertificateIssued
    U->>DB: COMMIT
    DB-->>U: Commit confirmed
    W->>DB: Claim pending outbox event
    W->>G: queueIssuedCertificate(deliveryId)
    G->>P: SDK-specific queue request
    P-->>G: queued / rejected / unknown
    G-->>W: Capability result
    W->>DB: Ack / retry / reconcile
~~~

Outbox bảo vệ rằng **event và thay đổi Certificate được ghi cùng transaction DB**. Worker xử lý các side effects **sau commit**.

Giới hạn: worker có thể gửi thành công rồi chết trước khi ack; chạy lại sẽ có nguy cơ gửi trùng. Stable delivery ID và idempotency của provider (nếu có) giúp giảm rủi ro, nhưng **không mặc định exactly-once delivery**.

Port `CertificateNoticeSender` không cần import Outbox table hoặc Unit of Work của database. Worker và persistence adapter giữ trách nhiệm claim/retry/event state riêng.

## 16. Idempotency key không tự bảo đảm gửi đúng một lần

Trong ví dụ, `deliveryId` được đưa vào `dedupe_key`. Đây chỉ là **một trường trong request** nếu provider thật không công bố cam kết deduplication.

Ba trường hợp cần phân biệt:

| Khả năng nhà cung cấp | Hướng xử lý | Không được khẳng định |
| --- | --- | --- |
| Hỗ trợ idempotency key có hợp đồng rõ | Retry cùng key và payload theo thời hạn được công bố | Email được giao đúng một lần |
| Chỉ lưu reference/metadata ID | Dùng ID để tìm kiếm/đối soát khi có API | Metadata tự ngăn request trùng |
| Không hỗ trợ dedupe/tra cứu đáng tin | Giữ trạng thái UNKNOWN, giới hạn retry hoặc có đối soát thủ công | Retry mù là an toàn |

Cần kiểm tra:

1. Key có hiệu lực trong phạm vi account, tenant hay endpoint?
2. Cùng key nhưng payload khác có bị từ chối không?
3. Provider lưu key bao lâu?
4. Khi request timeout, có API truy vấn kết quả bằng key không?
5. Khi retry, SDK có tự sinh một request ID mới không?
6. Provider dedupe **lời gọi queue**, hay bảo đảm không có **hai lần delivery**?
7. Webhook có thể đến nhiều lần hoặc không theo thứ tự không?

Một retry an toàn không chỉ là “gọi lại cùng method”. Nó phải tuân thủ contract của provider, mô hình outcome và state machine của worker.

### Một outbox event không nhất thiết tương đương một email đã được giao

Outbox có thể bảo vệ **event phát sinh tương ứng với thay đổi DB**. Nó thường kéo theo xử lý ít nhất một lần (at-least-once), không giải quyết hoàn toàn side effect ngoài DB. Dùng eventId/deliveryId ổn định, bản ghi attempt, policy retry và deduplication của consumer/provider khi thực sự có.

## 17. Phân loại lỗi theo nhu cầu quyết định của Application

Một SDK có thể ném exception cho HTTP 400, 401, 403, 429, 5xx, timeout, kết nối bị cắt hoặc response schema không hợp lệ. Đừng chuyển tất cả thành cùng một boolean.

| Tình huống | Xử lý ở đâu? | Hợp đồng phù hợp |
| --- | --- | --- |
| Certificate chưa ISSUED | Domain/Application | NOT_SENT: CERTIFICATE_NOT_ISSUED |
| Provider xác nhận recipient invalid | Adapter → Application outcome | PERMANENT_REJECTION |
| Provider xác nhận throttle | Adapter → Application outcome | RETRYABLE_REJECTION |
| Timeout sau khi request có thể đã đi | Adapter | UNKNOWN, cần reconciliation |
| Provider trả trạng thái lạ | Translator | ProviderContractError |
| API key hết hạn/hỏng | Bootstrap/Adapter | Lỗi cấu hình/operational, cảnh báo |
| Database không thể tải Certificate | Persistence adapter | Lỗi hạ tầng, không giả NOT_FOUND |
| SDK lỗi logic do caller sử dụng sai schema | Adapter và kiểm thử tích hợp | Lỗi kỹ thuật, không giả recipient invalid |
| Webhook sai signature | Webhook input adapter | Từ chối xử lý sự kiện ngoài |

**Đừng tự động map HTTP 5xx thành “chưa gửi”.** Nếu provider nhận request rồi response lỗi, có thể có side effect. Cần dùng kiến thức về API cụ thể để phân loại.

Adapter có thể trả union outcome cho những trường hợp Application thực sự phải quyết định. Các lỗi cấu hình/lập trình có thể ném exception để error boundary vận hành xử lý. Không cần biến mọi HTTP error code thành một enum Domain lớn.

### Không catch-all rồi trả từ chối nghiệp vụ

~~~typescript
// PHẢN VÍ DỤ: timeout, provider bug và config error bị che.
try {
  await sdk.queueMessage(request);
  return { kind: "ACCEPTED" as const, receiptId: "unknown" };
} catch {
  return {
    kind: "PERMANENT_REJECTION" as const,
    reason: "INVALID_RECIPIENT" as const
  };
}
~~~

Trong bản đúng, `ACCEPTED` phải có receipt hợp lệ, và `UNKNOWN` khác `PERMANENT_REJECTION`.

## 18. Ranh giới dữ liệu: luôn coi response provider là untrusted

TypeScript types của SDK chỉ giúp kiểm tra lúc biên dịch, không xác nhận payload runtime. Một API ngoài có thể:

- Đưa ra enum/trạng thái mới.
- Trả response rỗng khi rate limit.
- Thay tên field khi API version thay đổi.
- Trả JSON schema lỗi trong trường hợp 5xx.
- Bọc payload trong object khác qua một phiên bản SDK.
- Có bản ghi null hoặc số được serialize thành string.
- Bị mock/test double sai contract.

Một ép kiểu không xác minh dữ liệu:

~~~typescript
// PHẢN VÍ DỤ: compile được nhưng không có runtime validation.
const response = await sdk.queueMessage(request)
  as { status: "queued"; message_id: string };

return {
  kind: "ACCEPTED" as const,
  receiptId: response.message_id
};
~~~

Translator ở mục 11 nhận `unknown`, kiểm tra type, enum và các trường bắt buộc. Nếu provider trả `status: "deferred"` chưa được xác minh, **không âm thầm coi đó là thành công**.

**Fail closed** ở đây nghĩa là không suy diễn một kết quả quan trọng khi contract không rõ. Không đồng nghĩa “mọi lỗi provider đều là từ chối nghiệp vụ”. Với status mới, cần cảnh báo contract drift, xem lại tài liệu và quyết định migration có kiểm soát.

## 19. Cân bằng giữa port hẹp và trừu tượng quá vụn

Một lỗi đối nghịch với “bao toàn bộ SDK” là tạo một interface cho từng bước kỹ thuật:

~~~typescript
// PHẢN VÍ DỤ: caller phải điều khiển SDK như một state machine.
interface TemplateSetter {
  setTemplate(templateKey: string): void;
}

interface RecipientSetter {
  setRecipient(email: string): void;
}

interface MessageFlusher {
  flush(): Promise<unknown>;
}
~~~

Use Case vẫn biết template và thứ tự thao tác của provider. Số interface tăng nhưng ranh giới không tốt hơn.

Một capability port có thể gồm nhiều method nếu thực sự kết dính:

~~~typescript
export interface CertificateNotificationGateway {
  queueIssuedCertificate(
    input: IssueNoticeCommand
  ): Promise<CertificateNoticeOutcome>;

  // Chỉ thêm khi consumer có nhu cầu đối soát:
  // queryDeliveryStatus(deliveryId: string):
  //   Promise<CertificateDeliveryStatus>;
}
~~~

**Tiêu chí cohesion:**

- Cùng consumer cần các thao tác đó?
- Chúng cùng mô hình kết quả/bảo đảm không?
- Thay nhà cung cấp có khiến chúng cần đổi cùng nhau?
- Có phá Interface Segregation khi một caller phải biết nhiều việc không liên quan?
- Có ràng buộc vendor config/endpoint mà consumer không cần không?

Một thư viện HTTP chung, SDK retry helper hoặc logger có thể nằm trong **infrastructure internals** để tái sử dụng kỹ thuật; không nhất thiết trở thành application port.

## 20. Khi có nhiều Use Case dùng cùng nhà cung cấp

Nền tảng học tập còn có thể gửi email ghi danh, nhắc lịch học và xác nhận yêu cầu hỗ trợ. Có hai cách cực đoan nên tránh:

**Cực đoan A:** mỗi Use Case import SDK và tự format request, dẫn đến trùng code và coupling.

**Cực đoan B:** một `UniversalNotificationProvider` trong Application có 80 phương thức của marketing/email SDK, khiến tất cả consumer phụ thuộc vào một interface rộng.

Phương án cân bằng:

- Các port theo **nghiệp vụ thực** như `CertificateNoticeSender`, `EnrollmentConfirmationSender` và `ReminderScheduler` nếu chúng có contract khác biệt.
- Có thể dùng port chung nếu kết quả/bảo đảm thật sự thống nhất.
- Dùng chung client authentication, retry helper, observability, JSON parser và connection pool **trong adapter**.
- Chỉ tái sử dụng template mapping khi có lý do thay đổi giống nhau.
- Không đưa arbitrary `templateId + Record<string, unknown>` vào Use Case chỉ để làm một endpoint “linh hoạt”.

**Tái sử dụng ngữ nghĩa tốt hơn tái sử dụng chữ ký kỹ thuật.**

## 21. Nếu thay nhà cung cấp, phần nào nên đổi?

Giả sử thay Provider A bằng Provider B. Hợp đồng `CertificateNoticeSender` vẫn có thể giữ khi hai provider cung cấp cùng khả năng với ngữ nghĩa tương đương.

**Phần dự kiến thay:**

1. SDK client factory.
2. Provider request/response translator.
3. Loại error và giới hạn rate limit/timeout.
4. Cơ chế idempotency/tra cứu nếu provider hỗ trợ khác.
5. Test fixture và sandbox contract tests.
6. Cấu hình token, template và webhook.
7. Adapter triển khai concrete.

**Phần nên giữ nếu nghiệp vụ không đổi:**

- Domain Certificate cùng trạng thái ISSUED.
- Use Case kiểm tra Certificate đã được cấp.
- Hợp đồng capability theo nghĩa “xếp hàng gửi thông báo”.
- Các unit tests chính sách dùng fake sender.
- Các mã outcome ứng dụng, **nếu** provider mới hỗ trợ bảo đảm tương đương.

Không thể hứa thay provider **không tốn công** trong mọi trường hợp. Nếu provider B không hỗ trợ đối soát hoặc chỉ trả “request received” không có receipt, cần xem lại contract, lựa chọn provider hay thiết kế workflow. Chính lợi ích của adapter là **làm lộ khoảng cách ngữ nghĩa tại một ranh giới rõ ràng**, thay vì để nó lan vào mọi Use Case.

## 22. Unit test Use Case bằng fake capability

Một port hẹp cho phép test logic Use Case mà không cần network hay SDK.

~~~typescript
// tests/DispatchCertificateNotice.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Certificate } from "../domain/Certificate";
import {
  DispatchCertificateNotice
} from "../application/DispatchCertificateNotice";
import {
  CertificateNoticeSender
} from "../application/ports/CertificateNoticeSender";

function issued(): Certificate {
  return new Certificate(
    "cert-1", "ISSUED", "learner@example.edu", "Minh",
    "Clean Architecture", "VERIFY123"
  );
}

test("Certificate DRAFT không gọi provider port", async () => {
  const calls: string[] = [];

  const sender: CertificateNoticeSender = {
    queueIssuedCertificate: async () => {
      calls.push("send");
      return { kind: "ACCEPTED", receiptId: "msg-1" };
    }
  };

  const useCase = new DispatchCertificateNotice(
    {
      findById: async () => new Certificate(
        "cert-1", "DRAFT", "learner@example.edu",
        "Minh", "Clean Architecture", null
      )
    },
    sender
  );

  assert.deepEqual(
    await useCase.execute({
      certificateId: "cert-1",
      deliveryId: "delivery-1"
    }),
    {
      kind: "NOT_SENT",
      reason: "CERTIFICATE_NOT_ISSUED"
    }
  );
  assert.deepEqual(calls, []);
});

test("Use Case truyền deliveryId cố định và nhận QUEUED", async () => {
  const received: string[] = [];

  const sender: CertificateNoticeSender = {
    queueIssuedCertificate: async command => {
      received.push(command.deliveryId);
      assert.equal(command.certificateId, "cert-1");
      return { kind: "ACCEPTED", receiptId: "msg-1" };
    }
  };

  const useCase = new DispatchCertificateNotice(
    { findById: async () => issued() },
    sender
  );

  assert.deepEqual(
    await useCase.execute({
      certificateId: "cert-1",
      deliveryId: "delivery-1"
    }),
    { kind: "QUEUED", receiptId: "msg-1" }
  );
  assert.deepEqual(received, ["delivery-1"]);
});

test("UNKNOWN không được hiểu thành email đã được giao", async () => {
  const useCase = new DispatchCertificateNotice(
    { findById: async () => issued() },
    {
      queueIssuedCertificate: async () => ({
        kind: "UNKNOWN"
      })
    }
  );

  assert.deepEqual(
    await useCase.execute({
      certificateId: "cert-1",
      deliveryId: "delivery-1"
    }),
    { kind: "RECONCILE_PROVIDER_OUTCOME" }
  );
});
~~~

Các test trên **không** cần API key, internet hoặc mock toàn bộ SDK. Chúng chứng minh Use Case chỉ yêu cầu capability và xử lý outcome đúng.

**Giới hạn:** fake test không chứng minh provider thật có những enum hoặc contract idempotency như ta giả định. Cần adapter tests và sandbox contract tests riêng.

## 23. Adapter unit tests kiểm tra request và translator

~~~typescript
// tests/SdkCertificateNoticeSender.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  SdkCertificateNoticeSender,
  ProviderTransportFailure
} from "../adapters/email/SdkCertificateNoticeSender";
import {
  ProviderContractError
} from "../adapters/email/ProviderTranslator";

const command = {
  deliveryId: "delivery-1",
  certificateId: "cert-1",
  recipientEmail: "learner@example.edu",
  recipientName: "Minh",
  courseTitle: "Clean Architecture",
  verificationCode: "VERIFY123"
};

test("provider queued được chuyển thành ACCEPTED", async () => {
  let requestSent: unknown;

  const sender = new SdkCertificateNoticeSender(
    {
      queueMessage: async request => {
        requestSent = request;
        return { status: "queued", message_id: "msg-1" };
      }
    },
    "certificate-v2",
    "https://verify.example.edu"
  );

  assert.deepEqual(
    await sender.queueIssuedCertificate(command),
    { kind: "ACCEPTED", receiptId: "msg-1" }
  );

  assert.deepEqual(requestSent, {
    recipient: "learner@example.edu",
    template_key: "certificate-v2",
    parameters: {
      recipient_name: "Minh",
      course_title: "Clean Architecture",
      verification_url:
        "https://verify.example.edu/certificates/VERIFY123"
    },
    dedupe_key: "delivery-1"
  });
});

test("provider có status lạ gây lỗi contract", async () => {
  const sender = new SdkCertificateNoticeSender(
    { queueMessage: async () => ({ status: "deferred" }) },
    "certificate-v2",
    "https://verify.example.edu"
  );

  await assert.rejects(
    () => sender.queueIssuedCertificate(command),
    ProviderContractError
  );
});

test("mất phản hồi mạng trả UNKNOWN", async () => {
  const sender = new SdkCertificateNoticeSender(
    {
      queueMessage: async () => {
        throw new ProviderTransportFailure("network disconnected");
      }
    },
    "certificate-v2",
    "https://verify.example.edu"
  );

  assert.deepEqual(
    await sender.queueIssuedCertificate(command),
    { kind: "UNKNOWN" }
  );
});
~~~

**Những case bổ sung nên có:** `invalid_recipient`, `policy_blocked`, `rate_limited`, retryAfter âm/không nguyên/quá lớn, missing message_id, null response, API key lỗi, hostname không HTTPS và template ID rỗng.

Lưu ý: fake client kiểm tra logic translator **theo giả định của ta**. Nó chưa xác minh SDK thật dùng field `queueMessage` hoặc trả status như mong đợi.

## 24. Contract/sandbox tests xác nhận giả định về SDK thật

Một thư viện bên thứ ba có thể đổi API và behavior ngay cả khi TypeScript type vẫn biên dịch. Cần kiểm tra tại ranh giới tích hợp.

| Điều muốn xác minh | Cách tiếp cận |
| --- | --- |
| Request format đã đúng | Contract fixture + test với SDK/sandbox |
| `queued` có nghĩa gì | Tài liệu provider + thử sandbox |
| Các trạng thái từ chối | Test response/exception theo hợp đồng |
| API key thiếu quyền | Controlled integration test |
| RetryAfter được trả ở đâu | Inspect SDK error/response được tài liệu hóa |
| Idempotency key hoạt động thế nào | Retry cùng key và payload trong sandbox |
| Request timeout có thể đã được nhận chưa | Fault injection, provider docs |
| Webhook signature/duplicate | Verify signed test webhooks |
| Một lần gửi có thể sinh nhiều event không | Test state transition, dedupe |
| Nâng version SDK | Pin version, đọc changelog, chạy regression |
| PII có lọt vào logs không | Inspect structured logs với dữ liệu thử |
| Client tự retry ngầm không | Cấu hình SDK + instrumentation |

Một quy trình nâng SDK:

1. Ghi rõ version đang dùng và contract quan trọng.
2. Nâng version trong môi trường cô lập, đọc breaking changes.
3. Chạy unit/adapter/contract tests.
4. Kiểm tra retry/timeout semantics và bất kỳ default nào thay đổi.
5. Dùng sandbox với quota và test credentials phù hợp.
6. Triển khai có giám sát accepted/rejected/unknown outcome.
7. Có khả năng rollback adapter nếu provider không giữ hợp đồng.

**Không dùng email production của học viên làm dữ liệu thử hàng loạt.** Ưu tiên sandbox, test accounts và dữ liệu giả.

## 25. Bảo mật tại boundary thư viện bên thứ ba

Vòng ngoài kết nối hệ thống với một nhà cung cấp có credentials và dữ liệu người dùng, nên rất cần kiểm soát:

**Data minimization:** chỉ truyền email, tên, tên khóa học, verification link cần thiết. Không gửi toàn bộ Certificate Entity, ORM row, token phiên đăng nhập hoặc dữ liệu điểm học tập không liên quan.

**Least privilege:** API key để queue message không cần quyền xóa contacts, export người nhận hoặc quản trị tài khoản nếu provider hỗ trợ scope hẹp.

**Trusted verification origin:** đường dẫn xác minh được dựng từ config HTTPS do hệ thống sở hữu, không dùng Host header hoặc hostname tùy ý từ request (nguy cơ phishing).

**Template escaping:** không chèn raw HTML chưa được kiểm soát vào provider template; kiểm tra quy tắc escape của engine provider.

**Tenant isolation:** khi có nhiều tổ chức, adapter phải chọn credentials/scope từ ngữ cảnh đáng tin cậy, không cho client tự truyền tenant ID và đặc quyền hạ tầng.

**Webhook security:** các status callback từ provider phải xác minh chữ ký/timestamp/replay/idempotency; không tin payload POST ẩn danh.

**Supply chain:** quản lý phiên bản, quét lỗ hổng, hạn chế transitive dependencies và kiểm tra package provenance khi thích hợp.

**PII logging:** tránh log nguyên request/response hoặc verificationCode. Dùng correlationId, deliveryId đã bảo vệ và mã trạng thái tổng quát thay vì chép raw email body.

Bọc SDK không tự giải quyết authorization. Use Case và input boundary vẫn phải bảo vệ ai được phép phát thông báo đến địa chỉ nào.

## 26. Hiệu năng, timeout và retry nên nằm ở đâu?

Tách trách nhiệm theo ý nghĩa:

- **SDK adapter:** timeout kỹ thuật, connection reuse, serialization, request validation, metric low-level, mapping response.
- **Application/worker:** deadline toàn công việc, retry policy dựa trên outcome, số lần thử, đối soát và xử lý event bị lỗi.
- **Domain:** điều kiện đủ để thông báo, không biết socket timeout.
- **Composition root:** config môi trường, credential, rate limit và cấu hình client.

Một số lưu ý:

1. Không giữ DB transaction mở khi chờ email provider.
2. Không để SDK tự retry vô hạn đối với lệnh có thể tạo side effect.
3. Khi worker gọi lại, giữ **cùng deliveryId** cho cùng ý định và kiểm tra idempotency contract.
4. Nếu provider xác nhận rate limit, backoff/jitter có giới hạn.
5. Nếu mất phản hồi, ưu tiên tra trạng thái nếu có trước khi gửi lại.
6. Khi có nhiều message, giới hạn concurrency để không vượt quota.
7. Không dùng một mutable SDK request builder dùng chung giữa các request, vì dễ trộn người nhận.

**Port có nên nhận timeoutMs?** Chỉ khi deadline có ý nghĩa với chính sách của bên dùng. Tham số socket/SDK timeout thường không nên đi xuyên vào Application. Có thể dùng một abstraction về deadline/cancellation độc lập framework nếu Use Case thực sự cần hủy công việc.

## 27. Khi nào KHÔNG cần capability wrapper riêng?

Không phải mọi package bên ngoài đều cần một class/interface. Tránh chi phí trừu tượng hóa không tạo giá trị.

Các trường hợp có thể cân nhắc dùng trực tiếp:

- **Thư viện thuần, deterministic, không I/O** như thuật toán chuỗi nhỏ và ổn định.
- **Thư viện số học/decimal** khi đội ngũ chủ động chấp nhận kiểu library là một phần core model.
- **Script migration chạy một lần** trong infrastructure, không có Use Case lâu dài bị phụ thuộc.
- **Pure helper sử dụng nội bộ adapter**, không rò vào Domain/Application.
- Một thư viện có API nhỏ và phù hợp miền, chi phí đổi thấp hơn chi phí duy trì adapter.

Ngược lại, wrapper thường giá trị cao khi:

- Thư viện cần network, secrets và có side effect.
- API rộng hoặc provider-specific, có nhiều enum/DTO lạ.
- Cần fake test cho Use Case mà không khởi tạo SDK.
- Các lỗi timeout/retry có thể gây tác dụng phụ lặp lại.
- Có khả năng đổi provider hoặc nâng phiên bản gây breaking change.
- Cần một ranh giới bảo vệ PII, tenant scope hoặc dữ liệu nhạy cảm.

**Không áp dụng tiêu chuẩn “mọi import package ngoài trong Domain đều sai” một cách tuyệt đối.** Cần đánh giá chức năng, quyền sở hữu và độ ổn định của phụ thuộc. Một quyết định được ghi rõ và kiểm thử thường tốt hơn một adapter vô ích chỉ đổi tên phương thức.

## 28. Lộ trình refactor SDK trực tiếp trong Use Case

Nếu hệ thống hiện tại đã sử dụng SDK trực tiếp, có thể chuyển đổi theo từng Use Case mà không viết lại toàn bộ:

1. **Liệt kê những phương thức SDK thực sự đang được gọi**, payload và lỗi quan trọng.
2. **Xác định capability của consumer**, không bắt đầu từ danh sách API vendor.
3. **Viết characterization tests** để ghi nhận kết quả hiện tại.
4. **Định nghĩa port hẹp trong Application** với input/output có nghĩa.
5. **Tạo adapter và translator** bao SDK đang dùng.
6. **Thay lời gọi SDK trong Use Case bằng port injection**.
7. **Chuyển config, API key, template, hostname, timeout ra composition root/adapter**.
8. **Kiểm tra tác dụng phụ**: tách external call khỏi DB transaction, thêm outbox/idempotency nếu cần.
9. **Viết unit tests** cho Use Case với fake port.
10. **Viết adapter/contract tests** với fake client và SDK sandbox.
11. **Chuyển các entry points khác** sang cùng ranh giới, tránh một luồng vẫn gọi SDK trực tiếp.
12. **Đặt architecture rule** và theo dõi SDK migration bằng metrics.
13. **Chỉ mở rộng port khi có nhu cầu cụ thể**, không clone phần còn lại của SDK “phòng tương lai”.

~~~mermaid
flowchart LR
    OLD["Use Case import SDK"] --> NEED["Nhận diện capability thực"]
    NEED --> PORT["CertificateNoticeSender port"]
    PORT --> CORE["Use Case thuần"]
    EXT["Sdk Adapter + Translator"] --> PORT
    EXT --> SDK["Vendor SDK"]
    ROOT["Composition Root"] --> EXT
    ROOT --> CORE
    CORE --> UNIT["Unit tests bằng fake"]
    EXT --> CONTRACT["Adapter / Sandbox contract tests"]
~~~

Chủ đích là **giảm phạm vi ảnh hưởng của thay đổi**, không tăng số file hay thay tên namespace cho đẹp.

## 29. Architecture tests chặn import ngược

Quy tắc tham khảo:

~~~text
domain/
  ALLOW: domain/
  FORBID: application/, adapters/, provider_sdk/, http/, orm/

application/
  ALLOW: application/, domain/
  FORBID: adapters/, provider_sdk/, http/, orm/

adapters/email/
  ALLOW: application ports, provider SDK, translator

adapters/persistence/
  ALLOW: application ports, domain, ORM / SQL

main/
  ALLOW: application/, adapters/, provider SDK, framework
~~~

Ví dụ các import **không nên** xuất hiện trong Domain hoặc Application:

~~~typescript
import { EmailClient } from "email-provider-sdk";
import { ProviderSendRequest } from "email-provider-sdk";
import {
  SdkCertificateNoticeSender
} from "../adapters/email/SdkCertificateNoticeSender";
~~~

Có thể dùng dependency-cruiser, ESLint import restrictions, ArchUnit hoặc công cụ phù hợp stack. Cần bổ sung **review semantic leakage**, vì port có `post(path, headers, body)` vẫn có thể qua linter dù không import SDK.

## 30. Ma trận lựa chọn thiết kế

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Use Case chỉ cần thông báo chứng chỉ | `CertificateNoticeSender` hẹp | Gắn với khả năng cần dùng |
| Nhiều Use Case gửi thông báo khác nhau | Ports theo capability, chia sẻ SDK client ở adapter | Không ép chung một universal interface |
| Provider response thay enum/field | Translator/contract tests | Cô lập contract drift |
| SDK trả dữ liệu untrusted | Runtime parser từ `unknown` | Tránh success giả |
| Provider timeout sau khi gửi | UNKNOWN + reconciliation | Không khẳng định chưa gửi |
| Email sau DB commit | Outbox + worker | Tránh side effect khi transaction rollback |
| Thư viện thuần ổn định | Cân nhắc dùng trực tiếp | Không cần abstraction vô ích |
| SDK dùng trong script migration một lần | Dùng trực tiếp trong infrastructure có thể hợp lý | Không có policy core lâu dài |
| Thay Provider A sang B | Đổi adapter/config và kiểm chứng semantic gap | Giảm blast radius, không hứa miễn phí |
| Port trả nguyên SDK object | Tạo DTO/outcome do Application sở hữu | Không rò provider model |
| Test Use Case cần gọi mạng thật | Inject fake capability port | Tách policy khỏi hạ tầng |
| Quota và retry phức tạp | Adapter + worker retry policy có kiểm chứng | Không retry vô hạn tạo side effect trùng |

## 31. Anti-pattern hay gặp

| Dấu hiệu | Rủi ro | Cách sửa |
| --- | --- | --- |
| `IEmailSdkWrapper` có toàn bộ SDK methods | Interface pollution, upgrade lan vào core | Consumer-owned capability port |
| Use Case truyền `template_id` và URL provider | Coupling kỹ thuật | Config/translator ở adapter |
| Gateway chỉ có `post(path, headers, body)` | Semantic leakage | Method theo mục tiêu nghiệp vụ |
| Port trả `VendorResponse` hoặc exception SDK | Core phải biết SDK | Outcome và lỗi có nghĩa phía trong |
| Bắt mọi lỗi thành `false` | Mất khác biệt timeout/permission/config | Typed outcomes + technical errors |
| `queued` được đổi thành `delivered` | Báo kết quả sai | Phân biệt receipt và delivery |
| Retry với deliveryId mới | Gửi trùng | Stable key + contract idempotency |
| Gửi email trước khi commit chứng chỉ | Email cho chứng chỉ chưa tồn tại | Transactional outbox |
| Ép kiểu raw response `as DomainType` | Schema drift không phát hiện | Runtime validation |
| API key đi từ HTTP request vào Use Case | Credential leak/abuse | Secret và bootstrap |
| Verification URL dựa vào Host header | Phishing/link manipulation | HTTPS trusted origin |
| Dùng mutable client state chứa recipient chung | Lẫn dữ liệu giữa request | Immutable per-operation request |
| Tạo interface cho từng SDK method | Boilerplate không giảm coupling | Gom theo capability |
| Bỏ qua sandbox contract tests | Không biết provider có bảo đảm giả định | Contract/integration tests |
| Nâng SDK không kiểm tra retry defaults | Side effect có thể lặp | Pin version + regression |
| “Bọc hết” cả pure library ổn định | Overengineering | Chọn abstraction có giá trị thật |

## 32. Bài tập vận dụng

**A.** Một wrapper trong Application có 50 method tương ứng 50 endpoint email SDK. Use Case chỉ dùng một method để gửi chứng chỉ. Nên cải tiến ra sao?

*Đáp án:* Định nghĩa một port hẹp theo capability gửi thông báo chứng chỉ; giữ SDK/wrapper kỹ thuật trong integration adapter.

**B.** Nhóm đổi tên `VendorEmailArgs` thành `EmailInput` nhưng vẫn giữ `template_id`, `headers` và `endpoint`. Đã đảo ngược phụ thuộc thật chưa?

*Đáp án:* Chưa hẳn. Không import vendor type nhưng vẫn mirror ngữ nghĩa SDK. Cần thiết kế input theo nhu cầu Use Case.

**C.** Provider trả `queued` nhưng thiếu message ID mà contract yêu cầu. Adapter nên làm gì?

*Đáp án:* Báo lỗi contract/invalid response, không tự tạo receiptId hoặc giả thành công.

**D.** Timeout xảy ra sau khi request gửi email được phát đi. Có thể trả permanent failure và retry với ID mới không?

*Đáp án:* Không. Provider có thể đã nhận lệnh. Cần UNKNOWN, reconciliation hoặc retry cùng idempotency key theo hợp đồng đã xác minh.

**E.** Có 12 loại email với 12 template. Có nên đưa một `send(templateId, variables)` chung vào Domain không?

*Gợi ý:* Xem xét ngữ nghĩa và sự kết dính của các capability. Có thể dùng ports theo tác vụ và chia sẻ SDK/helper ở adapter, không cần đẩy provider template vào Domain.

**F.** Client gửi thư chỉ cần quyền send nhưng API key có quyền xóa contacts và xuất toàn bộ danh sách người nhận. Có hợp lý không?

*Đáp án:* Không nếu provider hỗ trợ scope hẹp. Áp least privilege và bảo vệ secrets trong infrastructure.

**G.** Outbox worker gửi thành công nhưng chết trước khi ack. Có thể có email trùng không?

*Đáp án:* Có. Outbox thường cho at-least-once processing; cần idempotency/deduplication/đối soát theo event ID.

**H.** Một thư viện xử lý chuỗi thuần được Domain dùng một nơi, có ổn định và không I/O. Có bắt buộc tạo `StringGateway` không?

*Đáp án:* Không. Cần đánh giá thực tế lợi ích tách phụ thuộc so với boilerplate.

**I.** Provider thêm status mới `deferred`. Adapter mặc định thành ACCEPTED. Đúng không?

*Đáp án:* Không. Phải xem ý nghĩa status, cập nhật translator và contract test có chủ đích; không tự tạo success.

**J.** Unit test Use Case dùng fake port đều pass; đã đủ để nâng SDK major version chưa?

*Đáp án:* Chưa. Cần adapter tests, sandbox contract tests và xem xét thay đổi error/retry/idempotency semantics.

**K.** Worker cần biết email đã tới mailbox, nhưng port chỉ trả ACCEPTED. Có thể đổi tên ACCEPTED thành DELIVERED không?

*Đáp án:* Không. Cần capability query/webhook để xác minh delivery và xử lý trạng thái riêng.

**L.** Hai SDK đều có method `send()`. Điều đó có chứng minh hai nhà cung cấp hoàn toàn thay thế nhau không?

*Đáp án:* Không. Request schema, timeout, delivery, retry, quota và idempotency có thể khác nhau. Adapter bảo vệ khác biệt nhưng không bịa cam kết.

**M.** API key được truyền từ HTTP request xuống Use Case để tạo SDK. Ranh giới nào sai?

*Đáp án:* Credentials thuộc infrastructure/configuration, không do client cung cấp tùy ý và không nên là input nghiệp vụ.

**N.** Generic SDK HTTP helper chỉ nằm trong infrastructure, không lộ sang Application. Nó có phải anti-pattern không?

*Đáp án:* Không tự động. Đây có thể là tái sử dụng kỹ thuật hợp lý nếu application ports vẫn theo năng lực thực.

## 33. Checklist code review

- [ ] Có thể gọi tên năng lực Use Case cần mà không nhắc SDK/HTTP endpoint.
- [ ] Port thuộc phía sử dụng, dùng kiểu input/output do Application sở hữu.
- [ ] Domain/Application không import provider SDK hoặc DTO bên ngoài.
- [ ] Interface không chứa method thừa chỉ vì SDK có chúng.
- [ ] Adapter map runtime response từ `unknown` và từ chối trạng thái không hiểu.
- [ ] Enum/error mới không mặc định thành thành công hay permanent rejection.
- [ ] Accepted, delivered, rejected và unknown outcome có nghĩa rõ.
- [ ] Retry/idempotency dựa trên contract đã được kiểm chứng, không chỉ có requestId.
- [ ] Credentials, template, endpoint và timeout kỹ thuật nằm ở cấu hình vòng ngoài.
- [ ] Verification URL và tenant context có nguồn tin cậy.
- [ ] Adapter không tự quyết định authorization/chính sách cấp chứng chỉ.
- [ ] Side effects ngoài được tách khỏi DB transaction; dùng outbox khi phù hợp.
- [ ] Không đưa raw Entity, ORM row hoặc dữ liệu cá nhân dư thừa tới provider.
- [ ] Logs không chứa API key, verification code hoặc payload nhạy cảm.
- [ ] Unit test Use Case dùng fake port, không cần network.
- [ ] Adapter tests bao phủ mapping và các trạng thái lỗi bất thường.
- [ ] Contract/sandbox tests kiểm tra API thật và cơ chế idempotency.
- [ ] Architecture rules chặn import sai chiều và review semantic leakage.
- [ ] SDK upgrade có kiểm tra error classes, retry defaults và response schema.
- [ ] Không tạo wrapper vô ích cho pure library nhỏ nếu không cần.

## 34. Tổng kết

**Bọc thư viện bên thứ ba theo khả năng cần dùng** là cách biến một phụ thuộc công nghệ rộng thành hợp đồng nhỏ, ổn định và có nghĩa đối với consumer:

- **Domain** bảo vệ invariant; không biết SDK hoặc provider-specific field.
- **Application** định nghĩa capability port như `CertificateNoticeSender.queueIssuedCertificate()` và xử lý các kết quả cần thiết.
- **Integration adapter** chuyển request/response, status và lỗi nhà cung cấp thành hợp đồng phía trong.
- **Composition root** giữ credentials, client lifecycle, template config, HTTPS origin, timeout và wiring.
- **Không mirror toàn bộ SDK** vào một interface khiến Application vẫn phải biết route, header hay enum provider.
- **Không coi queued là delivered**, không coi timeout là từ chối nghiệp vụ và không giả định idempotency vì có request ID.
- **Outbox, retry và reconciliation** cần được thiết kế nếu side effect ngoài database phải tin cậy.
- **Kiểm thử theo ranh giới:** fake port cho Use Case, translator/adapter tests cho mapping, sandbox contract tests cho giả định provider và architecture tests cho Dependency Rule.
- **Không overengineer:** pure deterministic library ổn định hoặc generic helper chỉ ở infrastructure có thể không cần port riêng.

Trước khi tạo wrapper, hãy tự hỏi: **“Nếu thay SDK ngày mai, Use Case có vẫn diễn đạt chính xác cùng một năng lực nghiệp vụ không? Nếu provider trả kết quả mơ hồ, adapter có bảo toàn đúng ý nghĩa thay vì để lỗi SDK lan vào lõi không?”** Nếu có, abstraction thực sự giúp cô lập thay đổi thay vì chỉ đổi tên một SDK.
