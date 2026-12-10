# Giữ controller mỏng nhưng vẫn sở hữu trách nhiệm của tầng giao tiếp

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích đúng ý nghĩa của **thin controller** trong Clean Architecture: ít quyết định nghiệp vụ, nhưng không bỏ trống các trách nhiệm của giao thức và ranh giới tin cậy.
2. Phân chia rõ xác thực, kiểm tra cấu trúc request, chuyển đổi input, phân quyền nghiệp vụ, áp dụng chính sách miền, lưu trữ và trình bày kết quả.
3. Xây dựng controller chuyển **HTTP request → input boundary của use case**, rồi chuyển **application result → HTTP response** thông qua presenter/response mapper.
4. Thiết kế cách xử lý mã HTTP, lỗi định dạng, lỗi nghiệp vụ, lỗi hạ tầng, định danh tác nhân, logging và yêu cầu bảo mật mà không làm lộ framework vào lõi.
5. Kiểm thử controller độc lập use case, kiểm thử use case độc lập HTTP và xác minh Dependency Rule bằng các bài kiểm thử kiến trúc.

## 1. “Mỏng” là ít trách nhiệm nghiệp vụ, không phải ít dòng mã

Controller là **inbound interface adapter**: nó tiếp nhận một tương tác từ thế giới bên ngoài và chuyển tương tác đó thành **ý định mà ứng dụng hiểu được**. Trong ứng dụng HTTP, controller thường nhận URL, method, header, body, danh tính đã xác thực, rồi gọi một use case.

Hai cách hiểu sai thường xuất hiện:

- **Controller mỏng nghĩa là không làm gì:** truyền nguyên request vào use case rồi để use case tự parse JSON, đọc header, kiểm tra token, chọn mã HTTP. Cách này làm chi tiết giao thức tràn vào application.
- **Controller có thể làm mọi việc miễn ít dòng:** một controller gọi trực tiếp ORM và payment SDK rồi return JSON trong 15 dòng vẫn đang trộn nghiệp vụ, tích hợp và trình bày.

Độ mỏng nên được đo bằng **loại quyết định mà controller sở hữu**, không bằng số dòng. Controller có thể cần một số nhánh để kiểm tra content type, route parameter, cấu trúc request hoặc principal. Những nhánh đó vẫn thuộc **tầng giao tiếp** nếu chúng không quyết định chính sách của đơn hàng.

Trong module Clean Architecture này, mục tiêu là tách chính sách nghiệp vụ khỏi UI, cơ sở dữ liệu và framework theo **Dependency Rule**: code từ vòng ngoài có thể phụ thuộc vào vòng trong, nhưng entity và use case không import controller, Express, Spring MVC, HTTP response, ORM hay SDK.

### Quy tắc phân biệt nhanh

Hãy đặt câu hỏi:

> Nếu đổi REST thành CLI hoặc message consumer, kiểm tra hay phép chuyển đổi này còn phải giữ nguyên không?

- Nếu chỉ tồn tại vì **HTTP, JSON, header, status code hoặc cookie**, thường thuộc controller/transport adapter.
- Nếu mọi kênh đều phải tuân thủ **quy tắc nghiệp vụ** như “đơn đã giao không được hủy”, thường thuộc entity/use case.
- Nếu phụ thuộc **schema, transaction, SQL hoặc dịch vụ bên thứ ba**, nằm sau output port và do outbound adapter đảm trách.
- Nếu biến **kết quả use case** thành một response/view model, nên đặt ở presenter hoặc response mapper của interface adapter.

Đây là cách đánh giá thực dụng, không phải công thức tuyệt đối. Một yêu cầu pháp lý hoặc bảo mật có thể ảnh hưởng nhiều tầng; điều cần làm là xác định nơi sở hữu quy tắc và cách bảo đảm nó nhất quán.

## 2. Ma trận trách nhiệm: controller phải làm và không nên làm

| Công việc | Controller hoặc middleware giao tiếp | Use case/domain | Adapter khác |
| --- | --- | --- | --- |
| Chọn route/method HTTP | **Có** | Không | Router/framework hỗ trợ |
| Parse JSON, kiểm tra Content-Type, Accept | **Có** | Không | JSON parser, middleware |
| Kiểm tra field thiếu, sai kiểu, kích thước payload | **Có** | Có thể phòng thủ thêm ở boundary | Schema validator |
| Xác minh token/session/cookie | Ủy thác middleware xác thực, dùng principal tin cậy | Không đọc token thô | Identity provider/auth adapter |
| Kiểm tra người đang gọi **có quyền hủy đơn này** | Cung cấp danh tính tin cậy | **Có** | Chính sách/port cung cấp dữ liệu cần thiết |
| Kiểm tra trạng thái đơn còn được hủy | Không | **Entity/use case** | Persistence bảo vệ điều kiện khi ghi |
| Truy vấn đơn và lưu thay đổi | Không | Gọi repository port | **Persistence adapter** |
| Gọi thanh toán, email, kho hàng | Không | Gọi port nếu nghiệp vụ yêu cầu | **Integration adapter** |
| Chọn mã HTTP, tên trường JSON, định dạng lỗi | Controller/presenter | Không | Presenter/exception middleware |
| CORS, CSRF, request-size limit, rate limiting | Tầng giao tiếp hoặc middleware | Quy định hạn chế nghiệp vụ nếu có | Reverse proxy/API gateway |
| Transaction, optimistic locking | Không | Khai báo bảo đảm cần có qua port | **Persistence adapter** |
| Tracing, correlation ID, log an toàn | Khởi tạo/chuyển tiếp ngữ cảnh giao tiếp | Có thể dùng cổng quan sát trừu tượng nếu cần | Middleware/observability |

Một số trách nhiệm như xác thực, rate limiting hoặc xử lý lỗi có thể được thực hiện **trước khi vào controller** bởi middleware/API gateway. Điều đó không có nghĩa chúng thuộc domain; chúng vẫn là trách nhiệm của **vòng giao tiếp**. Một controller mỏng hoạt động tốt cùng những thành phần đó, thay vì tự viết lại mọi chức năng.

## 3. Ví dụ xuyên suốt: hủy một đơn hàng chưa thanh toán

Xét use case **CancelOrder** của một hệ thống bán hàng. Để tập trung vào kiến trúc, ta chọn các quy tắc **giả định** sau:

1. Khách hàng đã xác thực chỉ được tự hủy đơn hàng mà họ sở hữu.
2. Chỉ đơn ở trạng thái **DRAFT** hoặc **AWAITING_PAYMENT** được hủy qua use case này.
3. Đơn đã **PAID**, **SHIPPED** hoặc **CANCELLED** không được hủy theo luồng này; những nghiệp vụ hoàn tiền/trả hàng là use case riêng.
4. Khách hàng phải chọn một lý do: **CHANGED_MIND** hoặc **ORDERED_BY_MISTAKE**.
5. Một lần hủy thành công làm trạng thái thành **CANCELLED** và lưu lý do. Nếu không thỏa quy tắc, không thay đổi đơn.
6. Không báo thành công trước khi việc lưu thay đổi được xác nhận.
7. Nếu hai yêu cầu sửa cùng một đơn đồng thời, chỉ thao tác có dữ liệu/phần kiểm tra commit hợp lệ mới được chấp nhận.

API được chọn để minh họa:

~~~http
POST /v1/orders/O-100/cancel
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "reason": "CHANGED_MIND"
}
~~~

Một phản hồi thành công:

~~~json
{
  "orderId": "O-100",
  "status": "CANCELLED",
  "reason": "CHANGED_MIND"
}
~~~

Việc dùng POST với một hành động nghiệp vụ là **quyết định API**. Có hệ thống dùng DELETE hoặc PATCH; lựa chọn phương thức phụ thuộc hợp đồng và hành vi idempotency đã xác định. Không suy ra chính sách hủy đơn từ tên HTTP method.

### Tách câu hỏi kỹ thuật khỏi câu hỏi nghiệp vụ

| Câu hỏi | Loại quyết định | Người sở hữu chính |
| --- | --- | --- |
| Body phải là JSON object hay không? | Giao thức | Controller/parser |
| Token người gọi hợp lệ không? | Xác thực | Middleware/auth adapter |
| orderId route có định dạng chấp nhận được không? | Cú pháp input | Controller hoặc value-object factory |
| Đơn có thuộc khách hàng này không? | Quyền trong ca sử dụng | Use case/domain policy |
| Đơn PAID có được hủy không? | Quy tắc nghiệp vụ | Domain |
| Ghi hủy có xung đột phiên bản không? | Nhất quán dữ liệu | Repository contract + adapter |
| Trả 409, 404 hay 422 cho tình huống từ chối? | Hợp đồng HTTP | Presenter |
| Có cần gửi sự kiện hủy đơn không? | Yêu cầu quy trình | Use case, output port và adapter |

## 4. Nhìn kiến trúc trước khi viết controller

~~~mermaid
flowchart LR
    CLIENT["Web / mobile"] --> ROUTER["Router + auth + JSON middleware"]
    ROUTER --> CTRL["CancelOrderController"]
    CTRL --> UC["CancelOrder input boundary / interactor"]
    UC --> DOMAIN["Order domain policy"]
    UC --> PORT["OrderRepository port"]
    REPO["SQL / ORM adapter"] -.->|implements| PORT
    REPO --> DB[("Orders database")]
    UC --> RESULT["CancelOrder result"]
    RESULT --> PRES["CancelOrderHttpPresenter"]
    PRES --> CLIENT
~~~

**Luồng thực thi** trong sơ đồ có thể đi từ use case đến repository adapter. Tuy nhiên, **phụ thuộc mã nguồn** vẫn hướng vào trong:

~~~text
domain/*         không import HTTP, application hoặc database
application/*    có thể import domain/*; không import adapters/*
adapters/http/*  import application/* và domain types nếu cần mapping
adapters/db/*    triển khai port được application định nghĩa
bootstrap/*      biết concrete adapters để lắp ghép
~~~

Use case không nhận **HttpRequest**, không trả **ResponseEntity**, không gọi **res.status(409)**, và không biết câu lệnh SQL. Controller không cần biết database dùng PostgreSQL, ORM hay một dịch vụ lưu trữ từ xa.

Nếu codebase dùng kiểu Clean Architecture có **output boundary interface** và presenter được interactor gọi trực tiếp, vòng phụ thuộc cũng giữ nguyên. Trong ví dụ này, use case **trả application result thuần** để presenter ở vòng ngoài ánh xạ thành HTTP response. Cả hai cách đều có thể giữ Dependency Rule; không nên tạo một interface presenter chỉ để tăng số tầng hình thức.

## 5. Bước 1: chính sách hủy nằm trong domain

Một domain model tối giản có thể dùng TypeScript và object bất biến. Ví dụ dưới đây cố ý không dùng framework:

~~~typescript
// domain/Order.ts
export type OrderStatus =
  | "DRAFT"
  | "AWAITING_PAYMENT"
  | "PAID"
  | "SHIPPED"
  | "CANCELLED";

export type CancelReason =
  | "CHANGED_MIND"
  | "ORDERED_BY_MISTAKE";

export type Order = Readonly<{
  id: string;
  ownerId: string;
  status: OrderStatus;
  version: number;
  cancelReason?: CancelReason;
}>;

export type CancelViolationCode =
  | "ALREADY_CANCELLED"
  | "NOT_CANCELLABLE";

export class CancelViolation extends Error {
  constructor(public readonly code: CancelViolationCode) {
    super(code);
  }
}

export function cancelOrder(
  order: Order,
  reason: CancelReason
): Order {
  if (order.status === "CANCELLED") {
    throw new CancelViolation("ALREADY_CANCELLED");
  }
  if (
    order.status !== "DRAFT" &&
    order.status !== "AWAITING_PAYMENT"
  ) {
    throw new CancelViolation("NOT_CANCELLABLE");
  }
  return {
    ...order,
    status: "CANCELLED",
    cancelReason: reason
  };
}
~~~

Hàm **cancelOrder** diễn đạt chuyển trạng thái hợp lệ và không sửa trực tiếp object ban đầu. Đây là mô hình miền đơn giản cho bài học; hệ thống phức tạp có thể dùng entity class, value object và domain event.

**Lưu ý về tin cậy đầu vào:** TypeScript type chỉ kiểm tra tại thời điểm biên dịch. Runtime vẫn cần xác thực giá trị reason nhận từ JSON. Domain trong sản phẩm thật cũng nên bảo vệ bất biến tại factory/boundary, tránh giả định dữ liệu từ database hay message queue luôn hợp lệ.

Nếu chính sách đổi thành “PAID có thể hủy nếu chưa xuất kho và phải hoàn tiền”, nhóm phải phân tích quy trình và tính nhất quán trước khi sửa use case/domain. Không nên thêm nhánh gọi payment SDK trực tiếp trong HTTP controller.

## 6. Bước 2: use case định nghĩa input/output không gắn HTTP

Application diễn đạt **lệnh hủy đơn**, kết quả dự kiến và năng lực cần từ bên ngoài:

~~~typescript
// application/CancelOrder.ts
import {
  cancelOrder,
  CancelViolation,
  type Order,
  type CancelReason
} from "../domain/Order";

export type CancelOrderInput = Readonly<{
  orderId: string;
  actorCustomerId: string;
  reason: CancelReason;
}>;

export type CancelOrderProblem =
  | "ORDER_NOT_FOUND"
  | "NOT_OWNER"
  | "ALREADY_CANCELLED"
  | "NOT_CANCELLABLE"
  | "CONCURRENT_CHANGE";

export type CancelOrderResult =
  | Readonly<{
      kind: "CANCELLED";
      orderId: string;
      reason: CancelReason;
    }>
  | Readonly<{
      kind: "REJECTED";
      code: CancelOrderProblem;
    }>;

export interface CancelOrderInputBoundary {
  execute(input: CancelOrderInput): Promise<CancelOrderResult>;
}

export interface OrderRepository {
  findById(orderId: string): Promise<Order | null>;

  // True chỉ khi cập nhật hủy thực sự được commit.
  saveCancellationIfUnchanged(
    cancelled: Order,
    expectedVersion: number
  ): Promise<boolean>;
}

export class CancelOrder implements CancelOrderInputBoundary {
  constructor(private readonly orders: OrderRepository) {}

  async execute(input: CancelOrderInput): Promise<CancelOrderResult> {
    const order = await this.orders.findById(input.orderId);
    if (!order) {
      return { kind: "REJECTED", code: "ORDER_NOT_FOUND" };
    }
    if (order.ownerId !== input.actorCustomerId) {
      return { kind: "REJECTED", code: "NOT_OWNER" };
    }

    let cancelled: Order;
    try {
      cancelled = cancelOrder(order, input.reason);
    } catch (error) {
      if (error instanceof CancelViolation) {
        return { kind: "REJECTED", code: error.code };
      }
      throw error;
    }

    const saved = await this.orders.saveCancellationIfUnchanged(
      cancelled, order.version
    );
    if (!saved) {
      return { kind: "REJECTED", code: "CONCURRENT_CHANGE" };
    }

    return {
      kind: "CANCELLED",
      orderId: cancelled.id,
      reason: cancelled.cancelReason!
    };
  }
}
~~~

**Use case sở hữu:** đọc đơn, kiểm tra quyền sở hữu, gọi chính sách hủy, yêu cầu ghi với điều kiện phiên bản và chọn kết quả ứng dụng. Nó không tự xác thực JWT và không chọn HTTP 404/409.

**Repository port sở hữu hợp đồng:** việc ghi hủy phải có điều kiện theo version và trạng thái; chỉ trả true sau commit. SQL/ORM adapter ở vòng ngoài chịu trách nhiệm thực hiện những bảo đảm này.

Với quyền truy cập, use case có thể trả **NOT_OWNER** để phân biệt nguyên nhân nội bộ; presenter quyết định có che trường hợp đó thành ORDER_NOT_FOUND ở bên ngoài để tránh làm lộ sự tồn tại của đơn hàng.

Ví dụ cố ý chưa đưa cancellation request ID hoặc idempotency key. Nếu hợp đồng yêu cầu retry cùng một thao tác phải trả lại kết quả gốc, cần phân tích và mở rộng cả input ứng dụng lẫn cơ chế lưu trữ; không chỉ thêm một header rồi bỏ qua.

## 7. Bước 3: controller nhận trách nhiệm của giao tiếp

Controller nhận một **request đã được middleware JSON parsing và authentication xử lý**. Trách nhiệm của controller là:

1. Đảm bảo principal tồn tại từ nguồn xác thực **đáng tin cậy**.
2. Đọc route parameter, kiểm tra cú pháp tối thiểu và chuyển thành orderId.
3. Kiểm tra Content-Type và cấu trúc body theo hợp đồng của endpoint.
4. Chỉ cho phép giá trị reason thuộc tập đã định nghĩa, không truyền dữ liệu tùy ý.
5. Xây CancelOrderInput từ thông tin đã kiểm tra và **principal được xác thực**, không lấy ownerId tự khai trong JSON.
6. Gọi input boundary và giao application result cho presenter.

### Request DTO không phải domain entity

Body bên ngoài trong ví dụ:

~~~json
{
  "reason": "CHANGED_MIND"
}
~~~

Nó **không** được phép có các field như status, ownerId, isAdmin hoặc version để tự sửa đơn. Nếu client gửi chúng, controller phải xử lý theo chính sách schema (ví dụ từ chối field lạ). Đây là một cách phòng tránh **mass assignment/overposting** khi dữ liệu client bị bind trực tiếp lên entity hoặc ORM model.

### Controller minh họa bằng TypeScript thuần

~~~typescript
// adapters/http/CancelOrderController.ts
import type {
  CancelOrderInputBoundary
} from "../../application/CancelOrder";
import type { CancelReason } from "../../domain/Order";
import {
  CancelOrderHttpPresenter,
  type HttpReply
} from "./CancelOrderHttpPresenter";

// Principal do middleware/auth adapter tạo sau khi xác minh.
export type HttpCancelRequest = Readonly<{
  params: { orderId: unknown };
  headers: Readonly<Record<string, string | undefined>>;
  body: unknown; // JSON parser đã chuyển sang dữ liệu JavaScript
  principal?: Readonly<{ customerId: string }>;
}>;

function isRecord(value: unknown):
    value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null
    && !Array.isArray(value);
}

function isCancelReason(value: unknown):
    value is CancelReason {
  return value === "CHANGED_MIND"
    || value === "ORDERED_BY_MISTAKE";
}

export class CancelOrderController {
  constructor(
    private readonly useCase: CancelOrderInputBoundary,
    private readonly presenter: CancelOrderHttpPresenter
  ) {}

  async handle(request: HttpCancelRequest): Promise<HttpReply> {
    if (!request.principal) {
      return {
        status: 401,
        body: { code: "UNAUTHENTICATED" }
      };
    }

    const id = request.params.orderId;
    if (
      typeof id !== "string" ||
      id.length > 64 ||
      id.trim().length === 0
    ) {
      return {
        status: 400,
        body: { code: "INVALID_ORDER_ID" }
      };
    }

    const contentType = (request.headers["content-type"] || "")
      .split(";")[0].trim().toLowerCase();
    if (contentType !== "application/json") {
      return {
        status: 415,
        body: { code: "UNSUPPORTED_MEDIA_TYPE" }
      };
    }

    if (
      !isRecord(request.body) ||
      !isCancelReason(request.body.reason) ||
      Object.keys(request.body).some(key => key !== "reason")
    ) {
      return {
        status: 400,
        body: { code: "INVALID_CANCEL_REQUEST" }
      };
    }

    const result = await this.useCase.execute({
      orderId: id,
      actorCustomerId: request.principal.customerId,
      reason: request.body.reason
    });
    return this.presenter.toHttp(result);
  }
}
~~~

Đoạn controller có nhiều nhánh **nhưng không quyết định đơn nào được hủy**. Nó sở hữu những nhánh do **hợp đồng HTTP và ranh giới tin cậy** yêu cầu. Mỗi nhánh có thể được kiểm thử riêng mà không cần database, ORM hoặc thanh toán thực tế.

**Giới hạn mẫu code:** request.headers được giả định đã chuẩn hóa tên header thành chữ thường; JSON parser đã phân biệt JSON sai cú pháp và body lớn quá giới hạn; middleware đã xác minh principal. Với Express, Fastify hoặc Spring, phần nhận request thực tế và cơ chế truyền principal sẽ khác, nhưng controller vẫn thực hiện cùng vai trò.

Lựa chọn từ chối tất cả field lạ là **quy ước API của ví dụ**. Một hệ thống cần tương thích thuận với client mới có thể bỏ qua field lạ thay vì trả 400, miễn là không bind chúng vào domain và đã thống nhất chính sách versioning.

### Điều gì xảy ra với malformed JSON?

Nếu body là chuỗi JSON sai cú pháp, parser của framework thường từ chối **trước khi gọi handle**. Tầng giao tiếp nên chuyển lỗi này thành HTTP 400 có mã lỗi công khai nhất quán; đừng đưa chuỗi JSON thô vào use case để tự parse.

Tương tự, body vượt giới hạn có thể bị middleware/proxy chặn bằng HTTP 413. Route không tồn tại trả 404, method không được hỗ trợ có thể trả 405 kèm Allow header theo framework/API. Không cần đặt tất cả điều đó vào từng controller method.

## 8. Bước 4: presenter sở hữu định dạng HTTP, không sở hữu chính sách hủy

Application result có thể được biểu diễn khác nhau khi dùng HTTP, CLI hoặc message consumer. Presenter chuyển **kết quả use case** thành status và body theo hợp đồng API.

~~~typescript
// adapters/http/CancelOrderHttpPresenter.ts
import type {
  CancelOrderProblem,
  CancelOrderResult
} from "../../application/CancelOrder";

export type HttpReply = Readonly<{
  status: number;
  body: unknown;
  headers?: Readonly<Record<string, string>>;
}>;

const statusByCode: Record<CancelOrderProblem, number> = {
  ORDER_NOT_FOUND: 404,
  NOT_OWNER: 404,
  ALREADY_CANCELLED: 409,
  NOT_CANCELLABLE: 409,
  CONCURRENT_CHANGE: 409
};

export class CancelOrderHttpPresenter {
  toHttp(result: CancelOrderResult): HttpReply {
    if (result.kind === "CANCELLED") {
      return {
        status: 200,
        body: {
          orderId: result.orderId,
          status: "CANCELLED",
          reason: result.reason
        }
      };
    }

    const publicCode = result.code === "NOT_OWNER"
      ? "ORDER_NOT_FOUND"
      : result.code;

    return {
      status: statusByCode[result.code],
      body: { code: publicCode }
    };
  }
}
~~~

Presenter quyết định **404 để che sự tồn tại của đơn không thuộc quyền truy cập**, 409 cho xung đột trạng thái, và 200 khi hủy đã được commit. Các mã đó **không** xuất hiện trong Order entity hoặc CancelOrder use case.

Trong API thực tế, presenter còn có thể bổ sung:

- Header Content-Type/Cache-Control phù hợp.
- Dạng lỗi thống nhất theo chuẩn API của tổ chức, chẳng hạn một error object có code, message và requestId.
- Trường hiển thị được phép tiết lộ theo vai trò người gọi.
- Ngôn ngữ và định dạng thông báo, nếu hợp đồng yêu cầu.

**Không để presenter tự kiểm tra trạng thái đơn bằng repository.** Nếu presenter cần đọc database để quyết định có hủy được hay không, chính sách đang bị phân tán ra ngoài use case.

Với dự án sử dụng output boundary interface kiểu interactor → presenter, interface nhận CancelOrderResult vẫn nên do application định nghĩa. Presenter ở adapter implements interface đó; các chức năng ánh xạ HTTP tương tự như trên.

## 9. Repository adapter bảo đảm hậu điều kiện ghi

Một controller mỏng không tự gọi SQL, nhưng cần biết **kết quả của use case chỉ thành công khi thao tác ghi thành công**. Để minh họa, repository port ở application có thể được cài bằng cập nhật có điều kiện:

~~~sql
-- SQL minh họa. Tùy DBMS, placeholder và cơ chế transaction khác nhau.
UPDATE orders
SET status = 'CANCELLED',
    cancel_reason = :reason,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version
  AND status IN ('DRAFT', 'AWAITING_PAYMENT');
~~~

Adapter kiểm tra số hàng bị ảnh hưởng:

- **Một hàng:** lưu hủy thành công, trả true sau khi commit.
- **Không hàng:** dữ liệu đã thay đổi hoặc không còn thỏa điều kiện, trả false để use case công bố CONCURRENT_CHANGE hoặc tải lại nếu chính sách yêu cầu.
- **Lỗi kết nối/transaction:** trả lỗi hạ tầng, không ngụy trang thành ORDER_NOT_FOUND hay NOT_CANCELLABLE.

Kiểm tra điều kiện trạng thái ở SQL **không thay thế domain policy**. Đây là lớp bảo đảm nhất quán ở thời điểm ghi khi nhiều request có thể xử lý song song. Các writer khác thay trạng thái/version của đơn cũng phải tuân thủ cơ chế nhất quán đã thống nhất.

**Không thực hiện “SELECT trạng thái; nếu hợp lệ thì UPDATE” mà không có cơ chế kiểm soát đồng thời.** Giữa hai lệnh, một tác nhân khác có thể đã thanh toán hoặc thay đổi đơn.

Nếu hủy đơn cần hoàn tiền hoặc cập nhật nhiều tài nguyên, phải bổ sung chính sách và port tương ứng; việc gọi payment SDK ở controller để “tiện xử lý” sẽ làm hỏng ranh giới và có nguy cơ tạo trạng thái không nhất quán.

## 10. Ai sở hữu authentication và authorization?

Hai khái niệm phải được tách rõ:

- **Authentication (xác thực):** ai đang gửi request? Token/session có hợp lệ không? Hệ thống có nhận diện được một principal đáng tin cậy không?
- **Authorization (ủy quyền):** principal đó **có quyền thực hiện hành vi cụ thể lên đơn hàng này** không?

Trong ví dụ:

1. Middleware xác minh chữ ký, hạn dùng và các điều kiện cần của token.
2. Controller nhận principal từ middleware, **không** lấy customerId tự khai trong body.
3. Use case tải đơn và so sánh ownerId với actorCustomerId, hoặc gọi một policy/port phù hợp nếu quyền phức tạp hơn.
4. Presenter có thể che NOT_OWNER thành ORDER_NOT_FOUND để không tiết lộ đơn hàng của người khác.

### Một anti-pattern thường gặp

~~~typescript
// Sai: client tự quyết định tác nhân được dùng trong use case.
const command = {
  orderId: req.params.orderId,
  actorCustomerId: req.body.customerId,
  reason: req.body.reason
};
~~~

Kẻ tấn công có thể thay customerId. Chỉ kiểm tra JSON schema không biến dữ liệu tự khai thành danh tính đáng tin cậy.

Ngoài ra, **xác thực xong không có nghĩa đã được ủy quyền**. Một route có guard đăng nhập vẫn phải bảo vệ quyền thao tác trên tài nguyên cụ thể. Nếu dùng RBAC, ABAC hoặc policy engine bên ngoài, use case vẫn cần có cách áp dụng chính sách theo đúng hành vi và ngữ cảnh.

Đối với quyền rất đơn giản hoặc thuộc hợp đồng của API gateway, có thể chặn trước một số request ở middleware để giảm tải. Nhưng bất biến/quyền sở hữu quan trọng vẫn cần được bảo vệ ở lớp ứng dụng khi có nhiều đường gọi use case.

## 11. Controller cần kiểm tra những loại input nào?

Kiểm tra đầu vào không phải một việc duy nhất. Có ít nhất bốn nhóm với **nguồn chân lý khác nhau**.

| Nhóm | Ví dụ | Nơi kiểm tra |
| --- | --- | --- |
| **Cú pháp transport** | Body là JSON hợp lệ, Content-Type đúng, request không quá lớn | Parser/controller/middleware |
| **Schema của API** | reason là một trong hai mã được công bố; orderId không trống | Controller/schema validator |
| **Giá trị và bất biến miền** | OrderId hợp lệ theo domain; không hủy đơn đã PAID | Domain/value object/entity |
| **Điều kiện theo trạng thái hệ thống** | Đơn tồn tại, thuộc người yêu cầu, version còn đúng | Use case + repository port |

Một controller có thể kiểm tra reason thuộc enum để bảo vệ runtime input; domain cũng có thể kiểm tra lại reason nếu khởi tạo từ nhiều nguồn hoặc ngôn ngữ không bảo đảm type ở runtime. **Phòng thủ ở nhiều tầng không đồng nghĩa nhân bản toàn bộ chính sách nghiệp vụ**.

### Không bind request lên entity

Một mẫu nguy hiểm là tạo object từ tất cả field JSON rồi lưu thẳng:

~~~typescript
// Sai: mass assignment có thể cho phép sửa status/owner/total.
const order = { ...req.body };
await repository.save(order);
~~~

Hãy tạo một **input DTO rõ trường được phép**, rồi chuyển vào command của use case. DTO transport có thể khác domain model hoàn toàn; sự khác nhau đó là lợi ích của một ranh giới tốt.

### Kiểu thời gian và tiền bạc

Nếu API nhận ngày hoặc số tiền, controller phải nhận diện định dạng và chuyển đổi một cách an toàn:

- ISO 8601, timezone, ngày lịch so với timestamp cần được diễn đạt rõ.
- JSON number có thể làm mất chính xác số nguyên lớn trong một số runtime; tiền tệ nên dùng dạng biểu diễn exact phù hợp và được kiểm tra.
- Không dùng Date.now() trong controller để thay thế chính sách thời gian của use case; nếu thời gian có ý nghĩa nghiệp vụ, sử dụng Clock port hoặc context tin cậy.
- Lỗi parse không giống điều kiện nghiệp vụ như “không còn thời hạn hủy”.

## 12. HTTP semantics vẫn là trách nhiệm quan trọng

Đưa nghiệp vụ vào use case **không đồng nghĩa bỏ qua HTTP**. Một controller/HTTP presenter có trách nhiệm tạo một API dễ hiểu và nhất quán.

### Ma trận phản hồi minh họa

| Tình huống | HTTP status gợi ý | Nguồn quyết định |
| --- | --- | --- |
| Hủy thành công và trả body | 200 OK | Presenter dựa trên application result |
| Hủy thành công, không trả body | 204 No Content | Lựa chọn hợp đồng API khác |
| Chưa đăng nhập hoặc token không hợp lệ | 401 Unauthorized | Authentication middleware |
| Method không được phép | 405 Method Not Allowed | Router/framework |
| Media type không hỗ trợ | 415 Unsupported Media Type | Controller/middleware |
| JSON sai cú pháp, schema body không đúng | 400 Bad Request | Parser/controller |
| Không có quyền với đơn và cần che tồn tại | 404 Not Found | Presenter theo chính sách bảo mật |
| Đơn không tồn tại | 404 Not Found | Use case → presenter |
| Đơn đã hủy hoặc trạng thái không cho hủy | 409 Conflict | Use case → presenter |
| Version thay đổi trước khi ghi | 409 Conflict | Repository → use case → presenter |
| Database tạm không khả dụng | 503 hoặc 5xx phù hợp | Outer error handler |
| Lỗi lập trình hoặc dữ liệu hỏng | 500 Internal Server Error | Outer error handler và quan sát |

Đây là **phương án hợp đồng minh họa**, không phải quy tắc bắt buộc. Có hệ thống dùng 422 cho một số lỗi nghiệp vụ, hoặc làm cho lệnh hủy lặp lại thành idempotent success. Quan trọng là chốt nghĩa và duy trì nhất quán, không để mỗi controller tự phát minh một mã khác nhau.

### Không nhầm 401 và 403

- **401** phù hợp khi thiếu hoặc không có thông tin xác thực hợp lệ; thường kèm thử thách xác thực phù hợp nếu dùng HTTP authentication scheme.
- **403** phù hợp khi đã xác thực nhưng không đủ quyền.
- **404 thay 403** có thể là lựa chọn bảo vệ thông tin tồn tại tài nguyên. Chính sách này phải được thống nhất, không áp dụng tùy tiện khiến client khó chẩn đoán.

### Các header không nên bị quên

Controller hoặc middleware cần cân nhắc **Content-Type**, **Cache-Control**, **ETag/If-Match**, **Retry-After**, **Location**, **Allow**, CORS và các header bảo mật theo loại endpoint.

Với request thay đổi trạng thái nhạy cảm, response thường không nên được cache một cách ngoài ý muốn. Nếu API hỗ trợ **If-Match**, controller kiểm tra cú pháp ETag và chuyển một token/version có ý nghĩa cho hợp đồng application; không đưa chuỗi header thô vào entity để tự xử lý HTTP.

## 13. Xử lý lỗi: phân loại ở đúng tầng

Một lỗi có thể được phát hiện ở nhiều điểm khác nhau:

~~~mermaid
flowchart TD
    REQ["HTTP request"] --> PARSE{"Transport hợp lệ?"}
    PARSE -- "Không" --> HTTPERR["400 / 415 / 413"]
    PARSE -- "Có" --> AUTH{"Principal đáng tin cậy?"}
    AUTH -- "Không" --> UNAUTH["401"]
    AUTH -- "Có" --> UC["CancelOrder use case"]
    UC --> DOMAIN{"Điều kiện nghiệp vụ?"}
    DOMAIN -- "Từ chối" --> PRES1["Application code → Presenter → 4xx"]
    DOMAIN -- "Cho phép" --> DB{"Commit?"}
    DB -- "Xung đột" --> PRES2["CONCURRENT_CHANGE → 409"]
    DB -- "Thành công" --> OK["CANCELLED → 200"]
    DB -- "Lỗi kỹ thuật" --> ERROR["Outer error handler → 5xx"]
~~~

Đừng viết một catch-all trong controller biến mọi exception thành lỗi nghiệp vụ:

~~~typescript
// Sai: database không kết nối được bị giả thành lỗi của người dùng.
try {
  return await cancelOrderUseCase.execute(input);
} catch {
  return { status: 409, body: { code: "NOT_CANCELLABLE" } };
}
~~~

Lỗi **NOT_CANCELLABLE** là kết quả dự kiến do chính sách; lỗi **database timeout** là sự cố hạ tầng. Khi bị trộn, client có thể không biết cần thử lại và nhóm vận hành mất tín hiệu sự cố.

Thiết kế hợp lý:

- Parser và middleware xử lý input/transport error.
- Use case trả application result cho trường hợp nghiệp vụ từ chối có thể dự kiến.
- Presenter ánh xạ application result sang status/JSON công khai.
- Outer error middleware bắt exception hạ tầng không dự kiến, ghi log/trace an toàn và trả mã lỗi chung phù hợp.
- Không gửi stack trace, SQL, token, connection string hoặc nội dung bí mật trong response.

Nếu một thao tác có side effect từ xa và response timeout, không được tự kết luận chắc chắn nó chưa commit. Cần thiết kế idempotency, truy vấn trạng thái hoặc đối soát theo yêu cầu.

## 14. Idempotency và tranh chấp: controller tham gia ở mức hợp đồng

Controller có thể nhận header **Idempotency-Key** và kiểm tra định dạng, độ dài, nhưng **không tự lưu cờ đã xử lý trong một biến của server** để cam kết chống thao tác lặp.

Một chính sách idempotency đầy đủ thường cần:

1. Khóa được gắn với tác nhân, loại thao tác và nội dung request.
2. Backend lưu kết quả hoặc trạng thái của một yêu cầu theo khóa trong cơ chế đủ nhất quán.
3. Hai request cùng khóa không được tạo hai side effect trái chính sách.
4. Cùng khóa nhưng payload khác phải bị từ chối.
5. Có thời gian lưu khóa, xử lý hết hạn và chiến lược khôi phục khi timeout.

Trong ví dụ này, **ALREADY_CANCELLED** được trả 409 theo quy ước đã chọn. Nếu sản phẩm muốn cùng một lệnh hủy gửi lại nhận 200 với kết quả hủy gốc, phải thay **hợp đồng nghiệp vụ/idempotency**, không chỉ chỉnh presenter trả 200 cho mọi ALREADY_CANCELLED: người gọi mới và một lần retry của chính thao tác cũ không nhất thiết là cùng ý định.

Tương tự, **optimistic locking** thuộc hợp đồng repository và persistence adapter. Controller có thể tham gia vào If-Match hoặc trả 409/412 theo API, nhưng không thể tự bảo vệ tranh chấp bằng cách đọc version ở controller rồi kiểm tra trước khi lưu.

## 15. Middleware, filter, controller, presenter: chia việc để dễ thay đổi

Một API thường có nhiều trách nhiệm transport lặp lại giữa các route. Không nhất thiết dồn hết vào controller method.

| Tầng giao tiếp | Ví dụ trách nhiệm | Ghi chú |
| --- | --- | --- |
| **API gateway / reverse proxy** | TLS termination, giới hạn kích thước, rate limiting chung | Không thay thế business authorization |
| **Authentication middleware** | Xác minh token, tạo principal đáng tin cậy | Không lấy userId trực tiếp từ body |
| **JSON parser / schema validator** | Body syntax, content type, required fields | Có thể gắn ở route để giảm boilerplate |
| **Controller** | Map route/body/principal sang command, gọi use case | Giữ transport concerns, tránh policy miền |
| **Presenter/response mapper** | Application result sang HTTP status và body | Không truy cập DB để quyết định nghiệp vụ |
| **Global error handler** | Phân loại lỗi hạ tầng, trace, response 5xx | Tránh tiết lộ chi tiết nội bộ |
| **Composition root** | Cấu hình adapter, tạo use case, inject port | Không chứa chính sách hủy đơn |

Một controller có thể chỉ còn vài dòng sau khi framework/middleware đã xử lý validation. Nhưng **việc phần lớn trách nhiệm nằm trong middleware không làm ranh giới đó biến mất**: cả team vẫn cần sở hữu và kiểm thử hợp đồng giao tiếp.

### Không lạm dụng “generic base controller”

Tạo một BaseController chung tự động nhận mọi entity, build query và persist để giảm số dòng thường dẫn đến:

- Bind thẳng request vào model lưu trữ.
- Tránh được các quy tắc use case vì mọi action chỉ là CRUD tổng quát.
- Khó thiết kế quyền truy cập khác nhau cho mỗi hành vi.
- Khó thay đổi transport vì application và ORM bị trói vào controller base class.

Nên tái sử dụng các thành phần **thật sự có ngữ nghĩa transport chung**, như schema validation, error formatting hoặc authentication; còn các thao tác nghiệp vụ nên được biểu diễn bằng use case có tên rõ ràng.

## 16. Kiểm thử controller: xác minh giao thức, không chạy lại domain test

Kiểm thử controller chủ yếu xác nhận **đầu vào hợp lệ đi đến đúng input boundary**, đầu vào không hợp lệ bị chặn và application result được biểu diễn đúng.

### Test độc lập bằng fake input boundary

~~~typescript
// adapters/http/CancelOrderController.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import type {
  CancelOrderInputBoundary,
  CancelOrderInput,
  CancelOrderResult
} from "../../application/CancelOrder";
import { CancelOrderController }
  from "./CancelOrderController";
import { CancelOrderHttpPresenter }
  from "./CancelOrderHttpPresenter";

class FakeCancelUseCase implements CancelOrderInputBoundary {
  readonly inputs: CancelOrderInput[] = [];
  result: CancelOrderResult = {
    kind: "CANCELLED",
    orderId: "O-100",
    reason: "CHANGED_MIND"
  };

  async execute(input: CancelOrderInput):
      Promise<CancelOrderResult> {
    this.inputs.push(input);
    return this.result;
  }
}

function validRequest() {
  return {
    params: { orderId: "O-100" },
    headers: { "content-type": "application/json" },
    principal: { customerId: "CUSTOMER-7" },
    body: { reason: "CHANGED_MIND" }
  };
}

test("controller lấy danh tính từ principal tin cậy", async () => {
  const fake = new FakeCancelUseCase();
  const controller = new CancelOrderController(
    fake, new CancelOrderHttpPresenter()
  );

  const response = await controller.handle(validRequest());
  assert.equal(response.status, 200);
  assert.deepEqual(fake.inputs, [{
    orderId: "O-100",
    actorCustomerId: "CUSTOMER-7",
    reason: "CHANGED_MIND"
  }]);
});

test("không xác thực thì không gọi use case", async () => {
  const fake = new FakeCancelUseCase();
  const controller = new CancelOrderController(
    fake, new CancelOrderHttpPresenter()
  );
  const { principal, ...withoutAuth } = validRequest();

  const response = await controller.handle(withoutAuth);
  assert.equal(response.status, 401);
  assert.equal(fake.inputs.length, 0);
});

test("field lạ không được truyền vào use case", async () => {
  const fake = new FakeCancelUseCase();
  const controller = new CancelOrderController(
    fake, new CancelOrderHttpPresenter()
  );
  const response = await controller.handle({
    ...validRequest(),
    body: { reason: "CHANGED_MIND", status: "SHIPPED" }
  });

  assert.equal(response.status, 400);
  assert.equal(fake.inputs.length, 0);
});

test("media type không hỗ trợ trả 415", async () => {
  const fake = new FakeCancelUseCase();
  const controller = new CancelOrderController(
    fake, new CancelOrderHttpPresenter()
  );
  const response = await controller.handle({
    ...validRequest(),
    headers: { "content-type": "text/plain" }
  });

  assert.equal(response.status, 415);
  assert.equal(fake.inputs.length, 0);
});
~~~

Test này không dùng database và không cần thực thi logic hủy thật. Nó chứng minh **controller sở hữu đúng boundary**, chứ không chứng minh chính sách đơn đã giao không được hủy. Phần đó cần **domain/use case unit test**.

### Test presenter độc lập

~~~typescript
// adapters/http/CancelOrderHttpPresenter.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { CancelOrderHttpPresenter }
  from "./CancelOrderHttpPresenter";

test("che NOT_OWNER thành 404 công khai", () => {
  const presenter = new CancelOrderHttpPresenter();
  assert.deepEqual(
    presenter.toHttp({
      kind: "REJECTED", code: "NOT_OWNER"
    }),
    {
      status: 404,
      body: { code: "ORDER_NOT_FOUND" }
    }
  );
});

test("xung đột trả 409", () => {
  const presenter = new CancelOrderHttpPresenter();
  assert.equal(
    presenter.toHttp({
      kind: "REJECTED", code: "CONCURRENT_CHANGE"
    }).status,
    409
  );
});
~~~

### Bộ kiểm thử nên có những tầng nào?

| Tầng kiểm thử | Trường hợp trọng tâm | Không cần những gì? |
| --- | --- | --- |
| **Domain test** | DRAFT/AWAITING_PAYMENT được hủy; PAID/SHIPPED bị từ chối | HTTP, SQL, framework |
| **Use case test** | Đúng quyền; đúng nhánh kết quả; xung đột version | HTTP server, DB thật |
| **Controller test** | Auth principal, body/schema, content type, route, gọi use case | Domain policy, payment SDK |
| **Presenter test** | Map 200/404/409; che thông tin; định dạng JSON | Database |
| **Repository integration test** | Conditional update, commit, version và race condition | HTTP controller |
| **HTTP integration test** | Router, middleware, parser, content negotiation, error handler | Provider thật nếu có fake/fixture phù hợp |
| **Architecture test** | Domain/application không import adapters/framework | Ứng dụng đang chạy |

**Quan trọng:** fake repository không thể chứng minh một SQL update an toàn khi có hai request đồng thời. Phải có integration test cho transaction/locking ở persistence adapter. Tương tự, test controller thuần không chứng minh middleware xác thực JWT đúng: cần test riêng cho auth adapter và cấu hình route.

## 17. Chặn phụ thuộc ngược bằng kiểm thử kiến trúc

Một controller có thể mỏng về số dòng nhưng vẫn khiến application phụ thuộc framework nếu hợp đồng đầu vào định nghĩa như sau:

~~~typescript
// Sai: application bị khóa vào kiểu framework.
interface CancelOrderInputBoundary {
  execute(request: Express.Request): Promise<Express.Response>;
}
~~~

Hợp đồng đúng nên dùng dữ liệu nghiệp vụ ứng dụng:

~~~typescript
// Đúng hướng: application không biết HTTP.
interface CancelOrderInputBoundary {
  execute(input: CancelOrderInput): Promise<CancelOrderResult>;
}
~~~

Có thể dùng ESLint import rules hoặc dependency-cruiser để kiểm soát import:

~~~text
domain/*        KHÔNG import application/* hoặc adapters/*
application/*   KHÔNG import adapters/*, express, nestjs, spring types
adapters/http/* ĐƯỢC import application/* và domain/*
adapters/db/*   ĐƯỢC import application/*, domain/*, ORM và SQL driver
bootstrap/*     ĐƯỢC import concrete implementation để ghép phụ thuộc
~~~

Một quy tắc kiến trúc cần được kiểm tra cùng sơ đồ dependency của codebase thực tế. Không chỉ tin vào tên thư mục controller/service/repository: **hướng import và trách nhiệm thật** mới quyết định có tuân thủ Dependency Rule hay không.

## 18. Checklist khi review một controller

| Câu hỏi review | Dấu hiệu tốt | Dấu hiệu cần sửa |
| --- | --- | --- |
| Controller có nhận đúng input đã parse/validate chưa? | Parse/DTO rõ ràng, giới hạn kích thước | Dữ liệu unknown truyền thẳng vào domain |
| Danh tính lấy từ đâu? | Principal do middleware xác thực | customerId lấy từ body/header tự khai |
| Kiểm tra quyền sở hữu ở đâu? | Use case/domain policy | Chỉ dựa vào việc route có auth guard |
| Có logic nghiệp vụ nào trong controller không? | Chỉ mapping, phối hợp transport | Điều kiện trạng thái/giá/khuyến mãi nằm ở controller |
| Controller có truy cập ORM/SQL không? | Chỉ gọi input boundary | Dùng transaction/EntityManager trong endpoint |
| Có gọi SDK bên thứ ba trực tiếp không? | Use case sử dụng output port | Controller gọi payment/stock/carrier SDK |
| Có quyết định HTTP status tập trung không? | Presenter/response mapper nhất quán | Mỗi nhánh tự chọn status tùy tiện |
| Có che lỗi kỹ thuật và dữ liệu nhạy cảm không? | Error handler, log/trace an toàn | Trả stack trace, SQL, token cho client |
| Có tránh overposting/mass assignment không? | DTO whitelist trường được phép | Bind body trực tiếp lên entity |
| Có kiểm soát retry và phiên bản không? | Contract idempotency/If-Match khi cần | Dùng biến in-memory trong controller để chống trùng |
| Có kiểm thử riêng boundary không? | Controller fake use case; integration parser/auth | Chỉ chạy end-to-end, khó định vị lỗi |
| Use case dùng được từ kênh khác không? | Không biết HTTP và controller | Import request object hoặc trả ResponseEntity |

### Một quy trình refactor an toàn

1. **Liệt kê công việc controller hiện tại:** phân loại transport, authentication, policy, SQL, integration, presentation.
2. **Viết lại đặc tả use case:** input, kết quả, tiền điều kiện, hậu điều kiện và luồng thay thế theo ngôn ngữ nghiệp vụ.
3. **Tách domain policy** khỏi controller, giữ bất biến gần entity/value object.
4. **Tạo input boundary và repository/integration port** do application sở hữu; chuyển orchestration vào use case.
5. **Giữ controller thực hiện parsing, validation, identity mapping** và chỉ gọi input boundary.
6. **Tạo presenter/response mapper** cho mọi kết quả ứng dụng, áp dụng quy ước lỗi công khai.
7. **Lắp ghép qua composition root**, không new concrete SQL/payment adapter bên trong application.
8. **Chuyển từng endpoint và thêm test**: domain, use case, controller, presenter, integration và architecture test.
9. **Thử thay kênh:** viết một CLI adapter nhỏ gọi cùng input boundary. Nếu phải sửa logic hủy trong use case chỉ vì CLI không có HTTP request, ranh giới chưa tốt.

Đừng đồng thời thay toàn bộ ORM, API version và domain policy chỉ để làm controller ngắn lại. Refactor theo từng luồng có kiểm thử giúp giảm rủi ro.

## 19. Bài tập vận dụng: controller duyệt đề nghị nghỉ phép

Một hệ thống nhân sự có endpoint:

~~~http
POST /v1/leave-requests/L-21/approve
Content-Type: application/json

{ "approverId": "M-9", "status": "APPROVED" }
~~~

Controller cũ truy cập database, xác nhận số ngày nghỉ còn đủ, kiểm tra người duyệt là quản lý trực tiếp, cập nhật trạng thái và gọi email API gửi thông báo. Trong code còn dùng approverId và status **do client tự khai**.

Chính sách giả định: chỉ quản lý trực tiếp có quyền duyệt; đề nghị phải PENDING; số ngày nghỉ còn đủ; duyệt thành công tạo một bản ghi quyết định và cập nhật trạng thái; email có thể được gửi sau khi thay đổi đã commit.

**Yêu cầu thực hành:**

1. Phân loại từng trách nhiệm của controller cũ vào controller/middleware, use case, domain, persistence adapter, integration adapter hoặc presenter.
2. Thiết kế **ApproveLeaveRequestInput** không chứa HTTP request, ORM entity hoặc status tùy ý từ client.
3. Chỉ ra cách lấy approverId đáng tin cậy và chống giả mạo quyền quản lý.
4. Viết bốn luồng từ chối: chưa xác thực, không phải quản lý, đề nghị không còn PENDING, số ngày nghỉ không đủ.
5. Đề xuất response model và mapping HTTP cho thành công, xung đột phiên bản, lỗi định dạng và lỗi email service.
6. Nêu cách bảo đảm không gửi “đã duyệt” khi transaction còn chưa commit; cân nhắc outbox khi cần xử lý thông báo bất đồng bộ.
7. Đề xuất các test để chứng minh controller không gọi SQL/email trực tiếp, và quy tắc duyệt đúng ở nhiều kênh.

### Gợi ý đáp án

**Controller/middleware** xác thực principal, nhận leaveRequestId từ route, kiểm tra body có đúng schema không và tạo ApproveLeaveRequestInput. Nó **không** tin approverId/status do client gửi; use case áp dụng quyền theo principal và trạng thái đề nghị, có thể truy vấn thông tin quản lý qua port phù hợp.

**Domain/use case** bảo vệ trạng thái PENDING, số ngày nghỉ còn lại, hậu điều kiện ghi; **persistence adapter** lưu quyết định và trạng thái trong một giao dịch có kiểm soát đồng thời; **integration adapter** triển khai notification port. **Presenter** ánh xạ kết quả application sang JSON/status; nếu thông báo phải chắc chắn được gửi sau commit, cân nhắc lưu outbox event cùng transaction rồi phát bất đồng bộ.

Các test controller dùng fake use case để xác nhận không truyền approverId từ JSON; use case test dùng fake repository/policy; integration test xác nhận transaction và tránh duyệt trùng; notification adapter test xác minh retry và không gửi lặp khi có yêu cầu idempotency.

## Ghi nhớ

**Controller mỏng không phải controller vô trách nhiệm.** Nó sở hữu hợp đồng giao tiếp: nhận request đã được xác thực, kiểm tra cú pháp/schema, ánh xạ thông tin tin cậy sang input của use case, gọi input boundary và phối hợp trình bày kết quả theo HTTP/CLI. Nó **không sở hữu chính sách nghiệp vụ**, không trực tiếp quyết định trạng thái entity, không truy vấn SQL hoặc gọi SDK để làm thay use case. Đặt domain policy, output port và persistence/integration adapter đúng chỗ; dùng presenter và middleware cho lỗi, response và bảo mật. Khi các phụ thuộc mã nguồn tuân thủ **Dependency Rule**, có thể thay UI, framework hoặc database mà không phải viết lại logic nghiệp vụ.
