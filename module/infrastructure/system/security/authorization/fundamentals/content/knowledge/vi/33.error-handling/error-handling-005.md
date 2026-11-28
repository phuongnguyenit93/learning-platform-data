# Central error handler trong hệ thống phân quyền

Một API có thể từ chối yêu cầu ở nhiều nơi: middleware xác thực token, lớp tải tài nguyên, bộ kiểm tra RBAC/ABAC, service nghiệp vụ hoặc dịch vụ chính sách bên ngoài. Nếu mỗi nơi tự tạo phản hồi lỗi, cùng một tình huống có thể trả các mã HTTP và thông điệp khác nhau; nguy hiểm hơn, một nhánh có thể vô tình trả về thông tin tài nguyên hoặc chi tiết nội bộ. **Central error handler** (bộ xử lý lỗi tập trung) tạo một điểm chung để chuyển lỗi thành phản hồi an toàn, nhất quán và có thể quan sát được.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, kỹ thuật này hỗ trợ nền tảng phân quyền theo **chủ thể (subject) – hành động (action) – tài nguyên (resource) – ngữ cảnh (context)**. Nó đi cùng việc xác thực, kiểm tra RBAC/ABAC, quyền theo đối tượng và tenant, thực thi quyền tại server, kiểm toán và kiểm thử lỗ hổng truy cập. **Bộ xử lý lỗi không tự quyết định ai có quyền**: quyết định vẫn phải được thực hiện tại điểm bảo vệ thao tác (policy enforcement point) dựa trên chính sách phù hợp. Handler chịu trách nhiệm nhận lỗi, ánh xạ mã lỗi và ngăn rò rỉ dữ liệu trong phản hồi.

## 1. Vị trí trong luồng xử lý request

```mermaid
flowchart TD
    A[HTTP request] --> B[Xác thực chủ thể]
    B -->|Không hợp lệ| H[Central error handler]
    B -->|Hợp lệ| C[Tải tài nguyên trong phạm vi tenant]
    C -->|Không thấy hoặc không được tiết lộ| H
    C -->|Tìm thấy| D{Kiểm tra quyền theo chính sách}
    D -->|Deny| E[Ghi nhận quyết định từ chối]
    E --> H
    D -->|Allow| F[Thực thi nghiệp vụ]
    F -->|Thành công| G[HTTP success response]
    F -->|Phát sinh lỗi| H
    H --> I[Ánh xạ mã, lọc thông tin, gắn requestId]
    I --> J[HTTP error response]
```

Các thành phần có vai trò khác nhau:

| Thành phần | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| Authentication | Xác minh danh tính hoặc phiên truy cập | Token thiếu, hết hạn hoặc không hợp lệ → lỗi xác thực |
| Resource loader | Tải đúng đối tượng, có ràng buộc tenant | Chỉ truy vấn tài liệu thuộc tenant của chủ thể |
| Authorization / policy engine | Quyết định `allow` hay `deny` cho `subject + action + resource + context` | Vai trò `viewer` không được xóa tài liệu |
| Audit / observability | Lưu thông tin cần thiết để truy vết quyết định | `subjectId`, `action`, `resourceId`, `decision`, `policyVersion`, `requestId` |
| Central error handler | Chuẩn hóa lỗi thành mã HTTP và thông điệp công khai an toàn | `ACCESS_DENIED` → HTTP 403, không lộ biểu thức chính sách |

Điểm bảo vệ quyền phải nằm **trước mọi thao tác có tác dụng** như sửa dữ liệu, gửi sự kiện, xuất báo cáo hoặc gọi dịch vụ thay mặt người dùng. Handler có thể bắt lỗi phát sinh sau đó, nhưng không thể hoàn tác tác động đã xảy ra vì thiếu kiểm tra quyền.

## 2. Phân loại lỗi: đúng mã HTTP, đúng mức thông tin

| Tình huống | HTTP | Mã ứng dụng gợi ý | Cách diễn giải |
| --- | --- | --- | --- |
| Request sai định dạng, tham số không hợp lệ | `400 Bad Request` | `INVALID_REQUEST` | Client cần sửa dữ liệu gửi lên; không tiết lộ nội dung nội bộ |
| Chưa đăng nhập, token hết hạn/không hợp lệ | `401 Unauthorized` | `UNAUTHENTICATED` | Chưa có danh tính được xác thực để tiếp tục; với Bearer API, trả `WWW-Authenticate` phù hợp |
| Đã xác thực nhưng không đủ quyền cho hành động | `403 Forbidden` | `ACCESS_DENIED` | Chủ thể không được thực hiện hành động trên tài nguyên này |
| Không tìm thấy tài nguyên hoặc chủ ý che giấu sự tồn tại của tài nguyên | `404 Not Found` | `NOT_FOUND` | Không xác nhận tài nguyên ngoài phạm vi nhìn thấy của chủ thể có tồn tại |
| Xung đột trạng thái nghiệp vụ hợp lệ | `409 Conflict` | `CONFLICT` | Ví dụ tài nguyên đã thay đổi phiên bản; không dùng để thay thế lỗi phân quyền |
| Vượt giới hạn request | `429 Too Many Requests` | `RATE_LIMITED` | Trả chính sách giới hạn thích hợp, có thể kèm `Retry-After` |
| Lỗi lập trình, lỗi phụ thuộc không được phân loại | `500 Internal Server Error` | `INTERNAL_ERROR` | Không trả stack trace, SQL, token, đường dẫn nội bộ cho client |
| Dịch vụ phụ thuộc tạm thời không sẵn sàng | `503 Service Unavailable` | `SERVICE_UNAVAILABLE` | Có thể dùng khi bộ quyết định chính sách bị gián đoạn; phải từ chối thực thi trong lúc không xác định được quyền |

**Phân biệt 401 và 403:** 401 dành cho vấn đề xác thực; 403 dành cho yêu cầu có danh tính hợp lệ nhưng không được phép. Không nên trả `401` cho mọi lần thất bại của phép kiểm tra role vì client có thể hiểu sai rằng chỉ cần đăng nhập lại.

**Phân biệt 403 và 404:** giả sử tài liệu `doc-900` thuộc tenant B, còn người dùng thuộc tenant A. Nếu API trả `403` chỉ khi ID tồn tại, nhưng trả `404` khi ID không tồn tại, kẻ tấn công có thể dò được ID của tenant khác. Cách đơn giản là truy vấn tài liệu với điều kiện `id = ? AND tenant_id = ?`; nếu không tìm thấy trong phạm vi tenant, trả `404` giống như tài liệu không tồn tại. Với tài liệu thuộc cùng tenant nhưng bị chặn theo vai trò, có thể trả `403`; nếu chính sách yêu cầu che giấu cả sự tồn tại, trả `404` một cách nhất quán. Quy tắc này phải được áp dụng đồng bộ cho endpoint đọc, cập nhật, xóa, tìm kiếm và xuất dữ liệu.

**Lỗi của policy engine:** timeout hoặc không lấy được chính sách là trạng thái *không xác định quyền*, không phải `allow`. Không được biến ngoại lệ hoặc trạng thái `undefined` thành quyền truy cập mặc định. Có thể trả `503` khi nhận diện được lỗi phụ thuộc tạm thời, hoặc `500` nếu chưa phân loại; trong cả hai trường hợp, thao tác được bảo vệ phải dừng lại.

## 3. Thiết kế hợp đồng lỗi cho API

Một hợp đồng phản hồi ổn định giúp frontend hiển thị thông báo phù hợp và giúp vận hành tra cứu sự cố. Ví dụ phản hồi HTTP `403`:

```json
{
  "error": {
    "code": "ACCESS_DENIED",
    "message": "Bạn không có quyền thực hiện thao tác này.",
    "requestId": "f3ee7af4-67eb-4f0a-a389-dc1ce557609a"
  }
}
```

- `code` là giá trị máy có thể xử lý, được chọn từ tập mã cho phép; không lấy trực tiếp thông báo lỗi từ thư viện hoặc database.
- `message` là nội dung công khai đã kiểm soát, có thể địa phương hóa; không chứa role còn thiếu, biểu thức ABAC, ID của tenant khác, thông tin về token, SQL hay stack trace.
- `requestId` cho phép đối chiếu với log và audit phía server. Máy chủ tự sinh hoặc chỉ tin cậy giá trị từ proxy nội bộ có kiểm soát; không dùng bừa một header do client gửi để làm khóa ghi log.
- Duy trì cùng một cấu trúc lỗi giữa các route. Không đưa `status: 200` vào response cho một yêu cầu bị từ chối chỉ vì body có `success: false`.

Nếu cần thêm trường phục vụ sửa lỗi validation, chỉ công khai thông tin đã qua lọc, chẳng hạn tên field hợp lệ; không trả thông tin bí mật hoặc chi tiết chính sách phân quyền.

## 4. Ví dụ TypeScript với Express 5

Ví dụ minh họa một API đọc tài liệu có phân quyền theo chủ thể, hành động, tài nguyên và tenant. Các cổng `authenticate`, `findDocumentInTenant`, `decide` và `auditDenied` được truyền từ tầng nghiệp vụ; khi đưa vào dự án thực tế, cần hiện thực chúng bằng hệ thống danh tính, repository, policy engine và kho audit tương ứng. **Express 5** tự chuyển lỗi ném từ `async` route sang error middleware; với Express 4 cần bao route async bằng wrapper gọi `next(error)`.

```ts
import express, {
  type Express, type NextFunction, type Request, type Response
} from "express";
import { randomUUID } from "node:crypto";

type ErrorCode =
  | "INVALID_REQUEST"
  | "UNAUTHENTICATED"
  | "ACCESS_DENIED"
  | "NOT_FOUND"
  | "INTERNAL_ERROR";

const publicErrors: Record<ErrorCode, { status: number; message: string }> = {
  INVALID_REQUEST: { status: 400, message: "Yêu cầu không hợp lệ." },
  UNAUTHENTICATED: { status: 401, message: "Cần xác thực để tiếp tục." },
  ACCESS_DENIED: { status: 403, message: "Bạn không có quyền thực hiện thao tác này." },
  NOT_FOUND: { status: 404, message: "Không tìm thấy tài nguyên." },
  INTERNAL_ERROR: { status: 500, message: "Hệ thống gặp lỗi. Vui lòng thử lại." }
};

class ApiError extends Error {
  constructor(readonly code: Exclude<ErrorCode, "INTERNAL_ERROR">) {
    super(code);
  }
}

type Subject = { id: string; tenantId: string; roles: string[] };
type Document = { id: string; tenantId: string; ownerId: string; title: string };
type Decision = { allowed: boolean; reasonCode: string; policyVersion: string };

type Ports = {
  authenticate(authorization: string | undefined): Promise<Subject | null>;
  findDocumentInTenant(id: string, tenantId: string): Promise<Document | null>;
  decide(input: {
    subject: Subject;
    action: "document:read";
    resource: Document;
    context: { requestId: string };
  }): Promise<Decision>;
  auditDenied(event: {
    subjectId: string; tenantId: string; resourceId: string;
    action: string; reasonCode: string; policyVersion: string;
    requestId: string;
  }): Promise<void>;
  logUnexpected(event: { requestId: string; errorName: string }): void;
};

export function installDocumentApi(app: Express, ports: Ports): void {
  // Đăng ký sớm để cả lỗi xác thực và lỗi nghiệp vụ có requestId.
  app.use((_req, res, next) => {
    res.locals.requestId = randomUUID();
    next();
  });

  app.get("/api/documents/:id", async (req, res) => {
    const requestId = res.locals.requestId as string;
    const subject = await ports.authenticate(req.headers.authorization);
    if (!subject) throw new ApiError("UNAUTHENTICATED");

    // Repository phải thực sự ràng buộc tenant trong truy vấn dữ liệu.
    const doc = await ports.findDocumentInTenant(req.params.id, subject.tenantId);
    if (!doc) throw new ApiError("NOT_FOUND");

    const decision = await ports.decide({
      subject,
      action: "document:read",
      resource: doc,
      context: { requestId }
    });

    if (!decision.allowed) {
      // Ghi nhận quyết định tại nơi kiểm quyền, kèm lý do nội bộ.
      await ports.auditDenied({
        subjectId: subject.id,
        tenantId: subject.tenantId,
        resourceId: doc.id,
        action: "document:read",
        reasonCode: decision.reasonCode,
        policyVersion: decision.policyVersion,
        requestId
      });
      throw new ApiError("ACCESS_DENIED");
    }

    // Chỉ trả dữ liệu sau khi được cho phép.
    res.status(200).json({ id: doc.id, title: doc.title });
  });

  // Đặt sau các route nghiệp vụ; định nghĩa thêm route trước handler này.
  app.use((_req, _res, next) => next(new ApiError("NOT_FOUND")));

  // Error middleware phải có đủ 4 tham số và đặt cuối chuỗi middleware.
  app.use((err: unknown, _req: Request, res: Response, next: NextFunction) => {
    if (res.headersSent) return next(err);

    const code: ErrorCode = err instanceof ApiError ? err.code : "INTERNAL_ERROR";
    const requestId = res.locals.requestId as string;
    const { status, message } = publicErrors[code];

    if (code === "UNAUTHENTICATED") {
      res.setHeader("WWW-Authenticate", "Bearer");
    }
    if (code === "INTERNAL_ERROR") {
      ports.logUnexpected({
        requestId,
        errorName: err instanceof Error ? err.name : "UnknownError"
      });
    }

    res.status(status).json({ error: { code, message, requestId } });
  });
}
```

Các điểm cần chú ý khi hiện thực:

1. `findDocumentInTenant` phải lọc tenant ở **lớp truy vấn thực**. Nếu tải tài liệu bằng ID trước rồi mới kiểm tra tenant, dữ liệu có thể đã bị ghi log, cache, hoặc chuyển qua một thành phần không phù hợp.
2. `ports.decide` phải xét đủ chủ thể, hành động, tài nguyên và ngữ cảnh theo chính sách thực tế. Trường `roles` chỉ là một thuộc tính của chủ thể; riêng việc đăng nhập thành công hoặc sở hữu role không chứng minh mọi quyền đối tượng.
3. Nếu `auditDenied` bị lỗi, `await` sẽ khiến ví dụ trả `500` và **không trả dữ liệu**. Với hành động rủi ro cao cần yêu cầu audit bền vững hoặc chính sách xử lý sự cố audit rõ ràng; không lặng lẽ bỏ qua lỗi ghi audit rồi tiếp tục hành động nhạy cảm.
4. `logUnexpected` ghi thông tin định danh lỗi đã lọc. Muốn lưu stack trace để điều tra, phải dùng hệ thống log nội bộ có phân quyền và cơ chế loại bỏ token, cookie, mật khẩu, dữ liệu cá nhân; tuyệt đối không đưa stack trace ra API.
5. Nếu có các route khác, central error handler phải được đăng ký **sau tất cả route đó**. Phản hồi đã bắt đầu gửi (`headersSent`) phải chuyển tiếp cho cơ chế xử lý lỗi của framework; không cố ghi thêm JSON gây lỗi kép.

## 5. Những tình huống cần xử lý nhất quán

**Tình huống A — token hết hạn.** Client gọi `GET /api/documents/doc-101` với Bearer token đã hết hạn. Middleware xác thực trả lỗi `UNAUTHENTICATED`; central handler tạo HTTP `401` và thông điệp chung. Không tiết lộ token nào thất bại, secret xác thực, hay chi tiết thuật toán kiểm tra chữ ký.

**Tình huống B — truy cập chéo tenant.** Chủ thể thuộc tenant A yêu cầu `doc-900` thuộc tenant B. Repository truy vấn theo cả `id` và `tenantId`; tài liệu không thuộc tập nhìn thấy nên trả `NOT_FOUND` với HTTP `404`. Audit an ninh có thể ghi lại hành vi dò ID ở lớp phù hợp, nhưng response không xác nhận ID thuộc tenant khác.

**Tình huống C — không có quyền hành động.** Chủ thể đã xác thực và nhìn thấy tài liệu cùng tenant, nhưng chính sách không cho phép xóa. Policy engine quyết định `deny`, điểm thực thi quyền ghi audit và ném `ACCESS_DENIED`; handler trả HTTP `403`. Không được trả chi tiết như “bạn thiếu role `finance_admin`” nếu điều đó tiết lộ cấu trúc phân quyền nội bộ.

**Tình huống D — bộ chính sách gặp sự cố.** Yêu cầu xuất hàng loạt dữ liệu cần quyền `report:export`, nhưng policy engine bị timeout. Service phải dừng xuất, đưa lỗi vào luồng xử lý chung và trả `503` nếu ứng dụng có phân loại riêng cho lỗi phụ thuộc tạm thời (hoặc `500` khi chưa có). Không tiếp tục theo quyền đã đoán từ frontend.

**Tình huống E — lỗi database.** Truy vấn phát sinh exception chứa tên bảng, câu SQL hoặc chuỗi kết nối. Handler chỉ trả `INTERNAL_ERROR` và `requestId`; log nội bộ được lọc để truy vết. Client không nhận nguyên văn `err.message`.

## 6. Kiểm toán và quan sát hệ thống

Handler tập trung hỗ trợ chuẩn hóa trường `requestId`, nhưng **không thay thế audit quyết định phân quyền**. Một request bị từ chối có thể được xử lý bằng phản hồi trực tiếp ở middleware, hoặc bị chặn trong một worker không có HTTP request. Do đó việc ghi quyết định `allow/deny`, phiên bản chính sách và lý do nội bộ nên nằm tại điểm thực thi quyền hoặc cơ chế audit chung của policy engine.

Một bản ghi audit từ chối có thể chứa:

```json
{
  "eventType": "authorization.decision",
  "requestId": "f3ee7af4-67eb-4f0a-a389-dc1ce557609a",
  "subjectId": "user-42",
  "tenantId": "tenant-A",
  "action": "document:delete",
  "resourceType": "document",
  "resourceId": "doc-101",
  "decision": "deny",
  "reasonCode": "POLICY_NOT_SATISFIED",
  "policyVersion": "2026-11"
}
```

Đây là sự kiện **nội bộ**, không phải response gửi cho client. Áp dụng phân quyền đọc log, thời gian lưu giữ, che/mã hóa định danh khi cần, và hạn chế ghi dữ liệu nhạy cảm. Có thể theo dõi tỷ lệ `401`, `403`, `404`, `5xx` theo endpoint/tenant ở mức tổng hợp để phát hiện lỗi cấu hình hoặc dò quét; tránh gắn nhãn metric bằng token, email hoặc ID có số lượng giá trị quá lớn.

Trong kiến trúc microservices, mỗi HTTP boundary cần chuẩn hóa lỗi của chính nó; timeout, gRPC status và lỗi từ message consumer phải được ánh xạ có chủ đích. Worker xử lý sự kiện cần cơ chế retry/dead-letter phù hợp, vì HTTP central handler không tự bắt lỗi phát sinh sau khi request kết thúc. Quyền vẫn phải được thực thi tại service sở hữu tài nguyên, kể cả khi API gateway đã xác thực hoặc kiểm tra sơ bộ.

## 7. Kiểm thử bắt buộc cho điểm xử lý lỗi

| Ca kiểm thử | Kỳ vọng đối với response và dữ liệu |
| --- | --- |
| Không gửi token / token hết hạn | HTTP `401`, mã `UNAUTHENTICATED`; không gọi thao tác nghiệp vụ cần bảo vệ |
| Token hợp lệ, quyền bị từ chối | HTTP `403` hoặc `404` theo chính sách che giấu; không phát sinh tác động thay đổi dữ liệu |
| Tài nguyên nằm ngoài tenant | HTTP `404` đồng nhất với ID không tồn tại; không rò rỉ metadata hoặc số bản ghi |
| Quyền đủ, tài nguyên đúng tenant | Thành công với đúng dữ liệu được phép; không lộ trường nhạy cảm không cần thiết |
| Policy engine timeout / trả lỗi | Không có quyền mặc định; không thực thi thao tác; response `500`/`503` đã chuẩn hóa |
| Repository ném lỗi chứa SQL hoặc secret | HTTP `500`, response không chứa câu SQL, stack trace, token, connection string |
| Các nhánh ném lỗi tại middleware/route/service | Cùng schema `error.code`, `error.message`, `error.requestId` |
| Lỗi ghi audit tại hành động yêu cầu audit bắt buộc | Hành động bị dừng; không coi thao tác đã được cho phép khi thiếu audit |

Nên kiểm tra cả **trạng thái dữ liệu và tác dụng phụ** sau lỗi, chẳng hạn không có bản ghi bị xóa, không có file export được tạo, không phát sự kiện công việc. Chỉ kiểm tra `status === 403` là chưa đủ để xác nhận hệ thống thực sự đã chặn truy cập.

## 8. Những sai lầm thường gặp

- Trả `200 OK` kèm `{ "error": "forbidden" }`: khiến SDK, cache, giám sát và client hiểu sai kết quả.
- Bắt mọi ngoại lệ rồi chuyển thành `403`: che giấu lỗi hệ thống, gây khó khôi phục và có thể khiến vận hành bỏ sót sự cố.
- Trả trực tiếp `error.message` hoặc `error.stack` ra client: có nguy cơ lộ SQL, cấu hình, dữ liệu cá nhân và tên chính sách.
- Trả `403` cho ID tồn tại ở tenant khác nhưng `404` cho ID không tồn tại: tạo kênh dò tài nguyên.
- Chỉ đặt authorization middleware ở một route mà bỏ qua route cập nhật, export, endpoint nội bộ hoặc message consumer: tạo đường đi vòng qua kiểm tra quyền.
- Ghi audit chỉ trong central handler: bỏ sót trường hợp bị từ chối bằng phản hồi trực tiếp hoặc xử lý ngoài HTTP.
- `catch` lỗi policy engine rồi trả `true` để hệ thống vẫn chạy: phá vỡ nguyên tắc **fail closed**.

## 9. Checklist áp dụng

Trước khi hoàn thiện một API có phân quyền, xác nhận: mọi điểm thay đổi/đọc dữ liệu nhạy cảm đều kiểm tra quyền tại server; tất cả lỗi đi qua một schema công khai; `401`, `403`, `404` có ngữ nghĩa nhất quán; che giấu tài nguyên chéo tenant theo chính sách; lỗi chưa xác định không cấp quyền mặc định; thông tin nội bộ chỉ vào log/audit được kiểm soát; và bài kiểm thử xác minh cả phản hồi lẫn việc **không phát sinh tác động trái phép**.

Central error handler là lớp bảo vệ đầu ra của luồng phân quyền. Kết hợp với thực thi chính sách tại server, truy vấn có ràng buộc tenant, audit quyết định và kiểm thử đường đi bị từ chối, nó giúp API vừa nhất quán cho client vừa an toàn trước rò rỉ thông tin về quyền và tài nguyên.
