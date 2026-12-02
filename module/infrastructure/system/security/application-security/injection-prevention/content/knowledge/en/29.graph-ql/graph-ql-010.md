# GraphQL error masking: che chi tiết lỗi nội bộ mà vẫn giữ hợp đồng phản hồi

## 1. GraphQL error masking là gì?

**GraphQL error masking** là kỹ thuật kiểm soát thông tin lỗi mà GraphQL server trả về cho client: chỉ công bố **mã và thông điệp an toàn, có chủ đích**, đồng thời giữ chi tiết kỹ thuật như stack trace, câu truy vấn database, đường dẫn file, phản hồi từ service nội bộ và nguyên nhân sâu trong **hệ thống quan sát nội bộ**.

Một GraphQL resolver có thể gặp lỗi khi đọc báo cáo:

~~~graphql
query ReportScreen($id: ID!) {
  report(id: $id) {
    id
    title
  }
}
~~~

Backend sử dụng database, storage và các dịch vụ khác. Nếu một thao tác thất bại, ứng dụng **không nên** trả nguyên lỗi như:

~~~json
{
  "errors": [
    {
      "message": "Database connection failed at db-primary.internal:5432; query SELECT ...; token=...",
      "extensions": {
        "exception": {
          "stacktrace": ["...internal paths and source lines..."]
        }
      }
    }
  ]
}
~~~

Đây là **phản hồi giả định để minh họa rò rỉ**, không phải format mặc định của mọi thư viện. Vấn đề không nằm ở từ “database” mà ở việc **client không cần và thường không được phép biết** hostname nội bộ, truy vấn, token hoặc stack trace.

Phản hồi public có thể giới hạn ở:

~~~json
{
  "data": {
    "report": null
  },
  "errors": [
    {
      "message": "Không thể xử lý yêu cầu.",
      "path": ["report"],
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "requestId": "req_abc123"
      }
    }
  ]
}
~~~

Ví dụ trên giả định field `report` nullable. Với field hoặc ancestor **non-null**, việc lan truyền null có thể làm cấu trúc `data` khác; error masking **không được tự ý sửa null propagation** để tạo một phản hồi trông thành công.

Bài **“GraphQL error masking”** thuộc chương **“GraphQL”** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành câu lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Với GraphQL, masking bảo vệ **ranh giới thông tin backend → phản hồi cho caller**, bên cạnh các lớp quan trọng khác như validation, authorization, query cost và parameter binding.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cấu trúc lỗi GraphQL và phân biệt **request errors** với **field/execution errors**.
2. Xác định dữ liệu nội bộ không được đưa vào `message`, `extensions`, stack trace hoặc metadata khác.
3. Thiết kế policy **allowlist lỗi công khai** thay vì dựa trên chuỗi exception tùy ý.
4. Mask lỗi ở **đúng biên trả kết quả**, gồm parser/validator/resolver, gateway và upstream services.
5. Giữ ngữ nghĩa `data`, `errors`, `path` và **null bubbling**.
6. Biết những giới hạn của `formatError`, debug flags, introspection restriction và HTTP status.
7. Kết hợp masking với **authorization nhiều tenant**, structured logging, request correlation và tracing an toàn.
8. Viết test để xác minh lỗi nội bộ không bị rò rỉ nhưng client vẫn nhận được thông tin đủ xử lý.

## 2. GraphQL lỗi khác một API REST đơn giản ở đâu?

Trong GraphQL, client mô tả **selection set** và server thực thi một hoặc nhiều fields qua resolvers. Một operation có thể thành công ở vài fields và lỗi ở những fields khác.

Ví dụ truy vấn:

~~~graphql
query Dashboard($id: ID!) {
  viewer {
    displayName
  }
  report(id: $id) {
    title
  }
}
~~~

Nếu `viewer` thành công nhưng `report` thất bại, phản hồi có thể chứa **cả `data` và `errors`**:

~~~json
{
  "data": {
    "viewer": {
      "displayName": "Mai"
    },
    "report": null
  },
  "errors": [
    {
      "message": "Không thể truy xuất báo cáo.",
      "path": ["report"],
      "extensions": {
        "code": "REPORT_UNAVAILABLE"
      }
    }
  ]
}
~~~

GraphQL clients phải xem **cả dữ liệu và lỗi**, không mặc định rằng HTTP 200 có nghĩa mọi fields đã thành công.

### 2.1. Các thành phần lỗi GraphQL

Trong một response GraphQL thông thường, mỗi error có thể mang:

| Thuộc tính | Vai trò | Cần lưu ý bảo mật |
| --- | --- | --- |
| `message` | Diễn giải lỗi bằng text | Không echo raw exception, SQL, secrets hoặc existence info nhạy cảm |
| `locations` | Vị trí trong GraphQL document nếu xác định được | Có thể phù hợp để debug; không thay thông tin xác thực |
| `path` | Response path của field xảy ra execution error | Có thể chứa alias do client đặt và chỉ số list; nên giới hạn kích thước |
| `extensions` | Metadata do implementation/application bổ sung | Không phải vùng để dump exception object, stack hoặc internal context |
| `data` | Kết quả operation, có thể partial/null | Authorization và null bubbling quyết định dữ liệu; masking không tự sửa |

Theo GraphQL semantics, `message` là thuộc tính bắt buộc của **mỗi error object**. `locations`, `path` và `extensions` có điều kiện hoặc tùy chọn tùy loại lỗi. Những mã như `BAD_USER_INPUT`, `FORBIDDEN` hoặc `INTERNAL_SERVER_ERROR` trong `extensions.code` là **quy ước phổ biến của framework/ứng dụng**, không phải một enum mã lỗi duy nhất được GraphQL specification áp cho mọi triển khai.

### 2.2. Ba giai đoạn phát sinh lỗi

1. **Parse/syntax error:** document GraphQL không đúng cú pháp.
2. **Validation/request error:** document không hợp schema, thiếu variable bắt buộc, variable coercion sai hoặc request không thể thực thi.
3. **Execution/field error:** resolver, data source, authorization, timeout hoặc business operation thất bại khi thực thi field.

Một policy mask cần bao quát **tất cả ba**, không chỉ exceptions bị ném trong resolvers.

## 3. Threat model: những nguồn có thể làm lộ thông tin

Một lỗi có thể chứa thông tin đến từ:

- **Database:** SQL/NoSQL query, table/column names, connection strings, hostnames.
- **File system:** internal absolute paths, tên file tạm, stack locations.
- **Upstream API:** raw JSON body, bearer tokens, URL nội bộ, HTTP response headers.
- **Authentication:** thông tin user tồn tại hay không, chi tiết phiên/token.
- **Authorization:** ID/tenant của resource không được phép xem.
- **Application runtime:** stack trace, module/class names, dependency versions.
- **GraphQL schema:** tên fields, types, directives, argument suggestions hoặc introspection details.
- **User-controlled input:** alias, variable values, input text hoặc exception message do plugin/service phụ thuộc tạo ra.
- **Observability:** trace IDs, span attributes và debug metadata.

GraphQL server có thể cố ý công bố schema cho client. **Schema visibility là quyết định sản phẩm**, nhưng không đồng nghĩa việc công bố database topology hoặc stack trace là chấp nhận được.

### 3.1. Các hậu quả thường gặp

| Rủi ro | Ví dụ | Tại sao cần masking? |
| --- | --- | --- |
| Information disclosure | Hostname DB, nội dung query | Giảm thông tin hữu ích cho dò hệ thống |
| Secret leakage | Token trong upstream error | Ngăn credentials rời trust boundary |
| Account enumeration | “Email này tồn tại nhưng sai mật khẩu” | Không cho lỗi tiết lộ trạng thái account ngoài policy |
| Resource enumeration | Khác biệt lỗi giữa ID không tồn tại và ID tenant khác | Giảm khả năng suy đoán ownership |
| Schema enumeration | Validation error gợi ý field nội bộ | Hạn chế metadata nếu schema access bị giới hạn |
| Cross-tenant leakage | Lỗi nhắc tới tên/ID tenant khác | Không công bố resource metadata ngoài quyền |
| Log/HTML injection thứ cấp | Error message được ghi/hiển thị raw | Cần encoding ở sink mới, không chỉ mask |
| Operational instability | Error payload quá lớn | Giới hạn số lượng/kích thước lỗi |

**Masking chỉ giảm thông tin lỗi.** Nếu một resolver trả nhầm dữ liệu bí mật trong `data`, che `errors` không giải quyết được lỗ hổng đó.

## 4. Trust boundary trong pipeline GraphQL

~~~mermaid
flowchart TD
    A["HTTP / WebSocket / SSE request"] --> B["Authentication + request limits"]
    B --> C["Parse và validate GraphQL operation"]
    C -->|Request error| M["Public error policy"]
    C --> D["Complexity/depth + ACL checks"]
    D --> E["Resolvers"]
    E --> F["DB / filesystem / upstream services"]
    F --> E
    E -->|Execution error| M
    E -->|Data| G["GraphQL execution result"]
    M --> G
    G --> H["Mask / normalize public errors"]
    H --> I["GraphQL transport response"]
    H -.-> J["Structured internal logs/traces<br/>access-controlled, redacted"]
    K["Raw exceptions / stacks / tokens"] -. "Không trả cho client" .-> I
~~~

Điểm cần bảo vệ là **ngay trước khi lỗi được xuất ra cho caller**, nhưng không chỉ một chỗ trong code:

- Lỗi parse/validation có thể xuất hiện **trước resolver**.
- Lỗi resolver có thể là `GraphQLError` hoặc lỗi runtime thông thường.
- Federation/gateway có thể nhận `errors` từ một subgraph.
- Subscription hoặc incremental transport có thể gửi lỗi **trong nhiều payloads**, không chỉ một HTTP body.
- Một proxy/application wrapper có thể thêm thông tin debug **sau bước mask** nếu cấu hình sai.

Do đó, phải xác định **mọi đường ra công khai** của lỗi.

## 5. Error masking không phải xóa hết errors

Một cách “chữa” sai là xóa `errors` rồi chỉ trả `data`:

~~~javascript
// ANTI-PATTERN: âm thầm biến lỗi thành success giả.
delete executionResult.errors;
~~~

Hậu quả:

- Client không biết field nào thất bại.
- UX có thể coi dữ liệu null là “không có báo cáo” thay vì service lỗi.
- Monitoring phía client mất tín hiệu.
- Mutation có thể dẫn đến retry sai hoặc duplicate side effects.
- Một số GraphQL clients phụ thuộc vào `errors.path` để xử lý dữ liệu partial.

**Masking nên giữ sự kiện lỗi và phân loại hữu ích**, chỉ giảm những thông tin không phù hợp với audience công khai.

### 5.1. Phân biệt lỗi nội bộ và lỗi nghiệp vụ công khai

Một phân loại ví dụ:

| Loại | Thông điệp public minh họa | Mã public |
| --- | --- | --- |
| Input không hợp lệ do client | “Dữ liệu đầu vào không hợp lệ.” | `BAD_USER_INPUT` |
| Chưa đăng nhập | “Yêu cầu xác thực.” | `UNAUTHENTICATED` |
| Không có quyền thao tác | “Không được phép thực hiện thao tác.” | `FORBIDDEN` |
| Không tìm thấy hoặc không được phép biết sự tồn tại | “Không tìm thấy tài nguyên.” | `NOT_FOUND` |
| Rate/query budget exceeded | “Yêu cầu vượt giới hạn cho phép.” | `RESOURCE_LIMIT` |
| Service nội bộ lỗi | “Không thể xử lý yêu cầu.” | `INTERNAL_SERVER_ERROR` |
| Upstream tạm thời không khả dụng | “Dịch vụ tạm thời không khả dụng.” | `SERVICE_UNAVAILABLE` |

Đây là **quy ước minh họa, không phải mã chuẩn bắt buộc**. Phân loại chỉ công khai các trạng thái có ý nghĩa với client. Không tự map mọi error từ upstream vào mã public vì upstream có thể kiểm soát message hoặc code không đáng tin.

## 6. Tại sao không trả nguyên error.message?

Một resolver có thể viết:

~~~javascript
// ANTI-PATTERN: lỗi từ data source được gửi thẳng.
async function report(parent, args, ctx) {
  try {
    return await ctx.db.getReport(args.id);
  } catch (err) {
    throw new Error("Cannot load report: " + err.message);
  }
}
~~~

`err.message` có thể thay đổi theo dependency, chứa query params hoặc secret. Khi GraphQL serializer đưa message vào `errors[].message`, nó trở thành **public API surface**.

Một cách tốt hơn:

~~~javascript
async function report(parent, args, ctx) {
  try {
    return await ctx.db.getReport(args.id);
  } catch (err) {
    ctx.audit.recordInternalFailure({
      event: "report_lookup_failed",
      requestId: ctx.requestId,
      errorCategory: "DATA_SOURCE_FAILURE",
      // Không đưa raw query, token hay body vào fields public.
    });

    throw new Error("Internal report lookup failure");
  }
}
~~~

Vẫn phải có **centralized mask**: một thông điệp hardcoded nội bộ ở resolver có thể không còn an toàn nếu sau này code thay đổi. Mask tại biên GraphQL là một defense-in-depth, không thay kiểm soát dữ liệu trước khi log.

### 6.1. Không map bằng chuỗi lỗi

Sai:

~~~javascript
// ANTI-PATTERN: library error text không phải hợp đồng bảo mật.
if (error.message.includes("permission")) {
  return { message: "FORBIDDEN" };
}
~~~

Một message do dependency hoặc attacker ảnh hưởng có thể chứa từ `permission`, dẫn đến phân loại sai. Hãy dùng **typed domain errors** hoặc explicit server-owned status codes được xác thực nguồn.

## 7. Thiết kế allowlist public errors

Mẫu tốt là định nghĩa **tập lỗi được phép công bố**:

~~~text
INTERNAL DOMAIN ERROR
  |
  +-- KnownPublicError("BAD_USER_INPUT")
  |       -> Fixed public message + approved code
  |
  +-- KnownPublicError("NOT_FOUND")
  |       -> Fixed public message + approved code
  |
  +-- Anything else
          -> Generic message + INTERNAL_SERVER_ERROR
~~~

Các nguyên tắc:

1. **Public error codes** được định nghĩa trong code và có danh sách hữu hạn.
2. **Public messages** thường là literal, không được xây từ raw exception.
3. **Developer/private details** chỉ có ở log/trace nội bộ sau redaction.
4. **Unknown exception class/code** luôn fall back sang generic error.
5. Các trường như `requestId` phải được backend tạo hoặc xác minh.
6. Có giới hạn độ dài `path`, số errors và kích thước payload nếu workflow cần.
7. Không đưa raw stack/cause/SQL/query text vào `extensions`.
8. Chính sách áp cả ở HTTP và các GraphQL transports khác.

### 7.1. Vì sao “allowlist public” tốt hơn denylist?

Denylist phải biết trước những chuỗi nhạy cảm có thể xuất hiện. Khi thư viện đổi message, thêm field hoặc chuyển exception format, denylist có thể bị bỏ qua. Allowlist trả **chỉ những dữ liệu do ứng dụng chủ ý xây dựng**, giảm phụ thuộc vào format nội bộ của dependencies.

## 8. GraphQL.js: tự xây bộ mask kết quả

Đây là một ví dụ độc lập ở **tầng response boundary**, sử dụng GraphQL.js. Nó minh họa cách chỉ công bố các lỗi nghiệp vụ được cho phép, còn mọi lỗi khác đều trở thành generic error.

~~~javascript
import { buildSchema, graphql } from "graphql";

// Các message và code là hằng số phía server.
const PUBLIC_ERRORS = Object.freeze({
  BAD_USER_INPUT: "Dữ liệu đầu vào không hợp lệ.",
  NOT_FOUND: "Không tìm thấy tài nguyên.",
  FORBIDDEN: "Không được phép thực hiện thao tác.",
});

class PublicDomainError extends Error {
  constructor(code) {
    super("Public domain error");
    this.name = "PublicDomainError";
    this.code = code;
  }
}

function safeResponsePath(path) {
  if (!Array.isArray(path) || path.length > 12) return undefined;

  const valid = path.every((part) => {
    if (typeof part === "number") {
      return Number.isSafeInteger(part) && part >= 0;
    }
    return typeof part === "string" &&
      /^[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(part);
  });

  return valid ? [...path] : undefined;
}

function maskOneError(error, requestId) {
  const original = error.originalError;
  const recognized = original instanceof PublicDomainError &&
    Object.prototype.hasOwnProperty.call(PUBLIC_ERRORS, original.code);

  const code = recognized
    ? original.code
    : "INTERNAL_SERVER_ERROR";

  const message = recognized
    ? PUBLIC_ERRORS[code]
    : "Không thể xử lý yêu cầu.";

  // Không sao chép error.extensions, originalError, stack hay cause.
  const sanitized = {
    message,
    extensions: {
      code,
      requestId,
    },
  };

  const path = safeResponsePath(error.path);
  if (path !== undefined) sanitized.path = path;

  return sanitized;
}

function maskExecutionResult(result, requestId) {
  const publicResult = {};

  // Giữ nguyên data key nếu engine đã cung cấp.
  // "data": null và không có "data" là hai trạng thái khác nhau.
  if (Object.prototype.hasOwnProperty.call(result, "data")) {
    publicResult.data = result.data;
  }

  if (Array.isArray(result.errors) && result.errors.length > 0) {
    publicResult.errors = result.errors.map((error) =>
      maskOneError(error, requestId)
    );
  }

  return publicResult;
}

const schema = buildSchema(
  "type Report { id: ID!, title: String! }" +
  "type Query { report(id: ID!): Report }"
);

const rootValue = {
  async report({ id }, context) {
    if (typeof id !== "string" || id.length > 64) {
      throw new PublicDomainError("BAD_USER_INPUT");
    }

    const record = await context.repository.findReport(id);

    // Không tiết lộ resource có thuộc tenant khác hay không.
    if (!record || record.tenantId !== context.actor.tenantId) {
      throw new PublicDomainError("NOT_FOUND");
    }

    return { id: record.id, title: record.title };
  },
};

export async function executeGraphQL(
  source,
  variableValues,
  context
) {
  // context.actor, context.requestId và repository phải
  // được backend tạo/xác minh, không nhận từ raw request JSON.
  const result = await graphql({
    schema,
    source,
    rootValue,
    contextValue: context,
    variableValues,
  });

  return maskExecutionResult(result, context.requestId);
}
~~~

### 8.1. Điều gì được bảo vệ?

- `PublicDomainError` là **loại lỗi do server kiểm soát**, không phải string code do client chọn.
- `PUBLIC_ERRORS` là **allowlist exact keys**.
- Lỗi syntax/validation hoặc lỗi runtime không thuộc loại này nhận thông báo generic.
- Không sao chép raw `error.extensions` hoặc `originalError` ra response.
- `data` giữ nguyên trạng thái do GraphQL engine tạo, kể cả `null`.
- `path` chỉ được trả nếu có cấu trúc và kích thước phù hợp; nếu policy cần, có thể bỏ hoàn toàn.
- Resolver xác minh resource theo tenant trước khi trả data.

### 8.2. Những gì ví dụ chưa giải quyết

Đoạn code trên là ví dụ **masking**, không phải HTTP server hoàn chỉnh:

- Chưa thực hiện authentication, CSRF/security headers, rate limits hoặc query cost limits.
- Chưa ràng buộc max operation bytes, variable sizes, query depth/complexity và số lượng errors.
- Chưa xử lý GraphQL streaming/subscriptions.
- Chưa đặt HTTP status/content type theo transport contract.
- Chưa giới hạn số lượng lỗi GraphQL hoặc JSON result bytes.
- Chưa triển khai structured log/trace nội bộ cho lỗi với redaction.
- `safeResponsePath` chỉ giới hạn path; không phải authorization check.
- Chưa xác minh role đối với `report` hoặc pagination; code chỉ minh họa tenant ownership.

### 8.3. Parse/validation errors bị generic có đánh đổi gì?

Một truy vấn sai tên field cũng nhận `"Không thể xử lý yêu cầu."`. Điều này giảm schema hints, nhưng làm developer experience kém hơn. Có thể chọn chính sách cho phép **một tập thông báo validation đã được xem xét** đối với authenticated developer clients hoặc dev environment. Không đưa thông báo nội bộ vào production chỉ vì muốn tiện debug.

## 9. Apollo Server: formatError là điểm mở rộng phổ biến

Trong Apollo Server (ví dụ các phiên bản sử dụng package `@apollo/server`), có thể dùng callback `formatError` để điều chỉnh response error. Khi lỗi đến từ resolver, Apollo có helper `unwrapResolverError` trong API phù hợp để kiểm tra lỗi gốc.

Ví dụ minh họa:

~~~javascript
import { ApolloServer } from "@apollo/server";
import { unwrapResolverError } from "@apollo/server/errors";

const PUBLIC_MESSAGES = Object.freeze({
  BAD_USER_INPUT: "Dữ liệu đầu vào không hợp lệ.",
  FORBIDDEN: "Không được phép thực hiện thao tác.",
});

class PublicDomainError extends Error {
  constructor(code) {
    super("Controlled domain error");
    this.code = code;
  }
}

const server = new ApolloServer({
  typeDefs,
  resolvers,

  formatError(formattedError, rawError) {
    const original = unwrapResolverError(rawError);

    const trustedCode =
      original instanceof PublicDomainError &&
      Object.prototype.hasOwnProperty.call(
        PUBLIC_MESSAGES,
        original.code
      )
        ? original.code
        : undefined;

    return {
      message: trustedCode
        ? PUBLIC_MESSAGES[trustedCode]
        : "Không thể xử lý yêu cầu.",
      // Path có thể được giữ hoặc loại tùy policy;
      // đây là path đã được GraphQL formatter cung cấp.
      ...(formattedError.path
        ? { path: formattedError.path }
        : {}),
      extensions: {
        code: trustedCode || "INTERNAL_SERVER_ERROR",
      },
    };
  },
});
~~~

`typeDefs` và `resolvers` là cấu hình ứng dụng phải cung cấp. Ví dụ tập trung vào **không sao chép chi tiết lỗi ra public extensions**; cần kiểm tra chữ ký API theo **đúng phiên bản Apollo Server đang sử dụng**, test plugin integration và chính sách path trong hệ thống thật.

### 9.1. Điều nên tránh với formatError

~~~javascript
// ANTI-PATTERN: trả lại extensions thô từ framework/upstream.
return {
  ...formattedError,
  extensions: {
    ...formattedError.extensions,
    debug: rawError,
  },
};
~~~

`formattedError.extensions` có thể đã chứa metadata framework/dependency mà bạn không muốn công bố; `rawError` có thể mang stack hoặc original cause. **Không dùng spread tùy tiện** làm chính sách bảo mật.

### 9.2. Debug/stacktrace configuration

Frameworks có thể thay đổi hành vi hiển thị stacktrace giữa development/production và qua cờ cấu hình. Cần:

- Kiểm tra production env/settings, **không mặc định NODE_ENV luôn đúng**.
- Không công bố debug plugin hoặc exception extensions ngoài policy.
- Test từ **HTTP entrypoint thật**, không chỉ unit test của mapper.
- Kiểm tra logging/tracing plugin và reverse proxy có bổ sung thông tin lỗi sau masking không.
- Pin/version-test các thư viện và xác định behavior khi upgrade.

### 9.3. Public domain error không có nghĩa public arbitrary message

Ngay cả `PublicDomainError` cũng nên mang **mã ổn định** thay vì message do client gửi. Code ví dụ cố ý sử dụng fixed message map, không trả `original.message`.

## 10. Mask lỗi parse, validation và variable coercion

Một số GraphQL lỗi xảy ra **trước khi resolver được gọi**:

~~~graphql
query {
  report(id: ) {
    title
  }
}
~~~

Hoặc client gửi field không tồn tại:

~~~graphql
query {
  report(secretInternalField: "x") {
    title
  }
}
~~~

Một GraphQL implementation có thể trả thông báo parser hoặc validation chi tiết, có khi kèm **gợi ý tên field/type gần đúng**. Những thông báo đó có ích cho developer nhưng có thể làm lộ thêm schema information khi endpoint dự kiến hạn chế metadata.

### 10.1. Tại sao resolver-level catch không đủ?

Nếu chỉ bọc try/catch trong `report` resolver, lỗi syntax và validation đã được xử lý ở GraphQL parser/validator và **không đi qua code resolver**. Cần masking tại **execution-result boundary** hoặc hook/framework error formatting bao trùm cả pipeline.

### 10.2. Policy có thể khác theo audience

| Audience | Policy minh họa |
| --- | --- |
| Anonymous public endpoint | Thông báo generic cho lỗi syntax/schema ngoài một tập code ổn định |
| Authenticated regular client | Một số lỗi input có message cố định theo contract |
| Internal developer sandbox | Có thể mở thêm thông tin schema/validation theo quyền và môi trường |
| Administrator production | Xem chi tiết qua observability riêng, không qua public GraphQL error |
| Automated service client | Mã lỗi ổn định + correlation ID, không cần stack/query text |

**Không dùng tên header `X-Debug: true` do client tự gửi để bật stack trace.** Nếu cần dev diagnostics, sử dụng kênh riêng có xác thực/phân quyền và logging nội bộ.

### 10.3. Masking không thay request validation

Một query sai cần bị từ chối đúng, không được thử tự sửa tên field hoặc mở rộng schema vì muốn “giúp client”. Che thông báo lỗi không làm query được phép thực thi. Cần áp parser/validation đúng spec và limits trước execution.

## 11. Error masking và schema introspection

GraphQL hỗ trợ introspection để client/dev tools khám phá schema. Một hệ thống có thể cho phép hoặc hạn chế introspection tùy mô hình sản phẩm.

Điều cần phân biệt:

1. **Schema introspection policy:** ai được hỏi schema có types/fields nào?
2. **Validation error policy:** có trả suggestions và type names khi query sai?
3. **Resolver error policy:** có trả stack/DB details khi field thất bại?
4. **Authorization:** caller có được truy cập dữ liệu và thực thi mutations không?

**Tắt introspection không phải cơ chế authorization.** Nếu field tồn tại và resolver không kiểm quyền, attacker vẫn có thể gọi field đó nếu biết tên hoặc đoán được.

### 11.1. Tránh schema enumeration qua lỗi

Nếu endpoint chủ trương không công bố schema cho anonymous callers, validation errors dạng `"Did you mean secretAdminField?"` có thể tiết lộ metadata trái policy. Thay bằng thông báo công khai chung hoặc subset validation info đã duyệt, đồng thời vẫn cần **query validation** đầy đủ.

### 11.2. Không mask quá mức để che một schema sai

Nếu một field nội bộ không được phép xuất hiện trong API công khai, việc chỉ ẩn thông báo lỗi **không loại field khỏi schema**. Cần thiết kế schema exposure và resolver auth đúng.

## 12. Authorization errors: cẩn trọng với resource existence

Giả sử một tenant A gọi:

~~~graphql
query {
  report(id: "tenant_b_report") {
    id
    title
  }
}
~~~

Nếu server trả:

~~~text
Report exists but belongs to tenant B.
~~~

thì thông báo đã tiết lộ **sự tồn tại và chủ sở hữu** của tài nguyên ngoài quyền.

Một policy có thể dùng chung thông báo:

~~~text
Không tìm thấy tài nguyên.
~~~

cho cả **không tồn tại** và **không được phép biết sự tồn tại**, tùy threat model. Trong log nội bộ, server vẫn có thể phân loại nguyên nhân để điều tra nếu phù hợp privacy policy.

### 12.1. Phân biệt authentication và authorization

- Chưa có phiên xác thực: `UNAUTHENTICATED`.
- Có phiên nhưng không được dùng operation: `FORBIDDEN`.
- Resource ID có thể lộ sự tồn tại: `NOT_FOUND` hoặc thông báo hợp nhất.
- Có quyền operation nhưng data source lỗi: `INTERNAL_SERVER_ERROR`.

Không có một mapping phù hợp cho mọi API: quan trọng là **trạng thái public không làm lộ thông tin mà actor không được phép biết**.

### 12.2. Masking phải đồng nhất với data

Dù lỗi public nói `NOT_FOUND`, resolver vẫn không được trả metadata của object tenant khác trong `data` hoặc trong sibling fields. Không sao chép exception data vào GraphQL extensions.

### 12.3. Timing và side channels

Gộp thông báo error không tự loại mọi kênh suy đoán: khác biệt thời gian xử lý, response size, cache status hoặc error path vẫn có thể tiết lộ thông tin. Cần đánh giá theo mức rủi ro và quyền. Không khẳng định “message giống nhau” là bảo đảm chống enumeration tuyệt đối.

## 13. Partial data và null bubbling

GraphQL có cơ chế xử lý null theo schema:

~~~graphql
type Query {
  report(id: ID!): Report
  viewer: Viewer!
}

type Report {
  id: ID!
  title: String!
}

type Viewer {
  displayName: String!
}
~~~

Nếu `report` nullable bị lỗi, `data.report` có thể là `null` trong khi `viewer` vẫn có dữ liệu. Nếu một field `Non-Null` bị lỗi hoặc trả null không hợp lệ, GraphQL executor có thể **lan truyền null lên parent** cho đến khi gặp một field nullable; đôi khi `data` ở top-level thành `null`.

### 13.1. Mask error không sửa non-null violation

Nếu chỉ thay `errors[].message` nhưng **tự ý tạo default data giả** để tránh null bubbling, ứng dụng có thể làm sai business semantics.

Ví dụ anti-pattern:

~~~javascript
// Không nên tự thêm dữ liệu giả chỉ để trông thành công.
result.data.report = {
  id: requestedId,
  title: "Unknown"
};
~~~

Nếu report là tài nguyên không có quyền hoặc service lỗi, tạo object giả có thể khiến client sử dụng dữ liệu không đáng tin.

### 13.2. Giữ `data` và `errors` đúng nguyên nhân

Bộ mask nên thay các **error objects**, không xóa error/không tự chế data. Một client xử lý partial data cần biết field nào có lỗi thông qua `path` hoặc error code đã duyệt.

### 13.3. Path chứa alias do client chọn

Query:

~~~graphql
query {
  customAlias: report(id: "rpt_123") {
    title
  }
}
~~~

Error path có thể là `["customAlias"]` thay vì `["report"]`. Alias là **thành phần do client quyết định**. Không ghi raw path vào log key/metric label với kích thước không giới hạn; nếu trả cho client, xác định policy về độ dài và format. Nếu cần path để render partial results, hãy **preserve bounded path**, không dùng path như chứng cứ quyền.

## 14. Extensions: metadata không được dùng làm exception dump

GraphQL `extensions` là vị trí thuận tiện cho machine-readable error metadata. Tuy nhiên nó có thể trở thành một kênh rò rỉ nếu code tùy tiện copy object.

Không nên:

~~~json
{
  "errors": [
    {
      "message": "Operation failed",
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "dbQuery": "SELECT ...",
        "connectionString": "...",
        "stacktrace": ["..."],
        "upstreamResponse": {"authorization": "..."}
      }
    }
  ]
}
~~~

Nên:

~~~json
{
  "errors": [
    {
      "message": "Không thể xử lý yêu cầu.",
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "requestId": "req_abc123"
      }
    }
  ]
}
~~~

### 14.1. Metadata public nên ít và ổn định

Có thể cân nhắc:

- `code`: một mã từ allowlist.
- `requestId`: correlation ID do server tạo/xác thực.
- `retryable`: Boolean do server xác định cho một số lỗi retry an toàn.
- `retryAfterSeconds`: giá trị bounded nếu policy/throttling quy định.
- `field`: tên field nghiệp vụ cố định, không nhận raw user text nếu không cần.

Không công bố:

- `stack`, `cause`, `exception`, runtime classpath.
- SQL query, connection string, token, cookie, raw headers.
- Full GraphQL variables có secret/PII.
- Nội dung lỗi gốc từ microservices không kiểm soát.
- Internal security decision details như tenant owner của resource bị từ chối.

### 14.2. GraphQL extensions.code không phải standard authorization oracle

Các GraphQL client/frameworks có thể dùng code theo convention khác nhau. Không xây security logic chỉ dựa vào một code do **client hoặc subgraph không đáng tin** gửi; server có quyền thực thi phải tự kiểm authorization.

## 15. Request ID: tra cứu nội bộ mà không rò stack

Một mã tương quan giúp support/incident responders tìm log chi tiết mà không cần gửi stack trace cho client:

~~~json
{
  "message": "Không thể xử lý yêu cầu.",
  "extensions": {
    "code": "INTERNAL_SERVER_ERROR",
    "requestId": "req_abc123"
  }
}
~~~

### 15.1. Nguồn request ID

- Ưu tiên server/gateway trusted tạo ID.
- Nếu chấp nhận một header correlation từ client, **validate schema và độ dài**, phân biệt nó với internal trusted trace ID.
- Không coi request ID là authorization token.
- Không đưa raw user-provided ID làm dynamic metric label.
- Không chèn request ID chưa validate vào HTTP header hoặc plaintext log.

### 15.2. Không gắn PII vào ID

Tránh ID chứa email, tên người dùng, access token hoặc tenant secret. Correlation ID thường nên là giá trị opaque có kiểm soát kích thước, không tiết lộ cấu trúc nội bộ ngoài cần thiết.

### 15.3. Support workflow

Client cung cấp `requestId` cho support → support có quyền tra cứu **log/trace private** → hệ thống kiểm tra scope/role trước khi hiển thị stack/diagnostic. Public API không cung cấp endpoint “gửi requestId để lấy full stack trace” cho mọi người.

## 16. Structured logging: lỗi chi tiết ở đúng nơi

Masking không có nghĩa bỏ mọi thông tin vận hành. Kỹ sư cần xác định nguyên nhân để sửa lỗi, nhưng **log là một sink riêng và có dữ liệu nhạy cảm riêng**.

Ví dụ log event nội bộ:

~~~json
{
  "event": "graphql_execution_failed",
  "service": "report-api",
  "request_id": "req_abc123",
  "operation_type": "query",
  "error_category": "DATA_SOURCE_FAILURE",
  "public_error_code": "INTERNAL_SERVER_ERROR",
  "duration_ms": 128,
  "resolver": "Query.report"
}
~~~

Log này là **minh họa**, không phải sự kiện thực. Những nguyên tắc nên áp:

1. Tên field cố định và structured serializer.
2. Chỉ ghi nguyên nhân đủ dùng và có kiểm soát redaction.
3. Hạn chế log full query/variables; có thể chứa credentials/PII.
4. Không tạo metric label từ user alias, query text hoặc input raw.
5. Giới hạn exception stack và stack frames.
6. Thiết lập RBAC/retention cho log storage.
7. Không để người dùng/tenant khác tra cứu log chi tiết ngoài quyền.
8. Ghi `requestId` để nối public error với private diagnostics.

### 16.1. Vì sao không log mọi GraphQL variables?

GraphQL mutations thường nhận passwords, tokens, PII hoặc payment metadata qua variables. Raw variable logging có thể lộ thông tin dù error masking hoạt động đúng. Nếu cần quan sát request shape, ghi **operation type, persisted-operation ID, variables keys được allowlist và kích thước**, không ghi toàn bộ values.

### 16.2. Log injection

Một message từ downstream có thể chứa newline hoặc terminal control characters. Log phải được serialize bằng JSON/logfmt serializer theo đúng grammar; **không nối raw `error.message` vào dòng text log**. Masking public response không thay log field encoding.

## 17. Tracing và observability: tránh lộ thông tin qua span attributes

Một APM/tracing tool có thể tự thu thập exception:

~~~text
exception.type
exception.message
exception.stacktrace
db.statement
http.url
graphql.operation.name
graphql.variables
~~~

Các fields trên có thể chứa secrets hoặc data user, tùy SDK/instrumentation.

### 17.1. Hai policy khác nhau

- **Public response policy:** cực kỳ hạn chế; code + message cố định + correlation ID.
- **Internal trace policy:** đủ chẩn đoán, nhưng redacted, có retention và access control.

Không cho phép debug toggles của SDK làm stack xuất hiện trong GraphQL `extensions` trên production. Cấu hình tracing phải được review cùng với HTTP response formatter.

### 17.2. Operation name do client cung cấp

GraphQL `operationName` có thể do client chọn. Nếu dùng làm metric label, cần hạn chế cardinality, kiểm tra định dạng và dùng allowlist/persisted operation IDs khi thích hợp. Một operation name tự khai không đáng tin để xác định security principal.

## 18. Federation/gateway: subgraph errors phải qua trust boundary

Trong GraphQL federation, gateway có thể ghép dữ liệu từ nhiều **subgraphs**. Mỗi subgraph có thể trả `errors` với `message`, `path`, `locations` và `extensions`.

Một sai lầm:

~~~javascript
// ANTI-PATTERN: gateway copy upstream errors nguyên vẹn.
response.errors.push(...subgraphResponse.errors);
~~~

Subgraph có thể chứa:

- Internal service names và URLs.
- SQL/ORM errors.
- Stack trace từ framework khác.
- Extensions code được định nghĩa không thống nhất.
- Metadata tenant hoặc arguments nhạy cảm.
- Upstream correlation IDs không phù hợp công bố.

### 18.1. Mask ở từng lớp

1. **Subgraph:** giảm thông tin nhạy cảm ngay khi trả ra khỏi service boundary.
2. **Gateway:** áp thêm public error policy thống nhất và không blindly forward.
3. **Client-facing edge:** không thêm debug data sau masking.
4. **Logs/traces:** có correlation giữa gateway và subgraphs, nhưng chỉ user/role được phép xem nội bộ.

Không nhất thiết phải mask subgraph nội bộ y hệt gateway nếu chúng giao tiếp trusted, nhưng **gateway vẫn là ranh giới public cuối**.

### 18.2. Không tin upstream extensions.code như quyền quyết định

Một subgraph có thể trả `FORBIDDEN` hoặc `NOT_FOUND`, nhưng gateway cần policy phân loại đáng tin theo service contract, không cho arbitrary upstream text/code lựa chọn public semantics không kiểm chứng.

### 18.3. Giữ path/location khi phù hợp

Gateway có thể remap error path theo selection set client. Khi cần giữ path để client xử lý partial data, giới hạn và kiểm tra format; không leak internal federation service paths hoặc subgraph routing details qua extensions.

## 19. GraphQL subscriptions và incremental responses

GraphQL không phải lúc nào cũng trả **một JSON response duy nhất**. Có thể có:

- Subscription over WebSocket.
- GraphQL over Server-Sent Events (SSE).
- Incremental delivery với defer/stream trong những implementations hỗ trợ.
- Long-running operations, streaming hoặc live queries.

Khi trả dữ liệu theo **nhiều payloads**, một lỗi có thể phát sinh **sau khi HTTP headers đã được gửi**. Chỉ mask ở đoạn code `res.json(finalResult)` có thể bỏ sót các error chunks về sau.

### 19.1. Chính sách cần áp cho mỗi payload

- Mỗi error object/patch đều đi qua sanitizer.
- Không đưa upstream raw error vào WebSocket close reason hoặc SSE comment.
- Không log secret payload raw để “debug stream”.
- Có cách báo kết thúc operation hoặc lỗi terminal theo transport contract.
- Áp authentication, authorization và rate limits khi subscription còn sống.
- Đóng/cleanup resources khi client disconnect.

**Đừng giả định HTTP status có thể sửa sau khi stream đã bắt đầu.** Error semantics phải được thiết kế theo đúng transport.

## 20. HTTP status code và GraphQL errors

Một lỗi GraphQL **không tương đương** với việc HTTP request thất bại ở transport layer.

Ví dụ thường gặp:

- Request malformed, JSON body không hợp lệ hoặc content type không được hỗ trợ: có thể là **HTTP 4xx**.
- GraphQL document syntax/validation failure: mã transport phụ thuộc GraphQL-over-HTTP media type và server contract.
- Resolver field error với một `data` response: thường vẫn là HTTP 200 cùng `errors`.
- Authentication ở HTTP middleware có thể trả 401/403 trước GraphQL execution.
- Upstream/proxy outage có thể trả 502/503/504 ngoài định dạng GraphQL JSON.

### 20.1. Không gắn cứng “mọi GraphQL error phải HTTP 500”

Nếu `report` bị business error nhưng query có partial data, HTTP 500 cho toàn request có thể không phù hợp với transport contract/client behavior. Ngược lại, không nên ép mọi invalid HTTP request thành 200 nếu server/network requirements quy định 4xx.

### 20.2. Content-Type và transport spec

Một số GraphQL-over-HTTP deployments hỗ trợ `application/graphql-response+json`; cách chọn HTTP status cho request errors có thể khác cách triển khai cũ dùng `application/json`. Cần kiểm tra version của transport spec, negotiation và client library.

**Masking là policy của GraphQL error objects**, còn HTTP status là quyết định của **transport/protocol contract**. Hai cơ chế cần nhất quán nhưng không thay thế nhau.

## 21. Error codes cho retry và idempotency

Không phải lỗi nào cũng nên retry:

| Lỗi public | Retry tự động? | Ghi chú |
| --- | --- | --- |
| `BAD_USER_INPUT` | Không, trừ khi input đổi | Client cần sửa input |
| `UNAUTHENTICATED` | Có thể sau khi refresh/auth flow | Không retry vô hạn |
| `FORBIDDEN` | Không | Quyền không thay đổi chỉ bằng retry |
| `NOT_FOUND` | Tùy nghiệp vụ | Không tự suy resource sẽ xuất hiện |
| `RESOURCE_LIMIT` | Có thể sau backoff/quota reset | Dùng policy và `retryAfter` an toàn |
| `SERVICE_UNAVAILABLE` | Có thể với backoff | Chỉ nếu operation idempotent hoặc có idempotency key |
| `INTERNAL_SERVER_ERROR` | Không mặc định | Có thể mutation đã có side effects trước khi lỗi |

### 21.1. Mutation có side effects: cẩn trọng

Nếu `createPayment` ghi database thành công rồi lỗi khi xây response, client thấy generic error. Nếu retry không có idempotency, có thể tạo giao dịch trùng. **Masking không xác nhận mutation rollback**.

Public errors nên mô tả khả năng retry chỉ khi backend có semantics rõ; không để client suy `INTERNAL_SERVER_ERROR` luôn là “chưa thực hiện”.

### 21.2. Đừng công bố error details làm “retry hint”

Không trả raw transaction ID, SQL deadlock details hoặc upstream token để giải thích retry. Nếu muốn công bố khả năng retry, dùng Boolean/code ổn định và bounded delay được backend quyết định.

## 22. Security errors và user enumeration

Hai thông điệp sau có thể lộ trạng thái nhạy cảm:

~~~text
Email có trong hệ thống nhưng mật khẩu sai.
Không tìm thấy tài khoản cho email này.
~~~

Trong authentication, password reset hoặc invite flows, cần thiết kế public messages theo policy chống enumeration:

~~~text
Nếu thông tin hợp lệ, hướng dẫn tiếp theo sẽ được gửi.
~~~

Tùy tính năng, thậm chí việc GraphQL `extensions.code` phân biệt `USER_NOT_FOUND` với `WRONG_PASSWORD` cũng là kênh lộ tương tự message.

### 22.1. Mask cả code, không chỉ message

Một phản hồi có message chung nhưng code khác nhau:

~~~json
{
  "message": "Không thể xác thực.",
  "extensions": {
    "code": "EMAIL_EXISTS"
  }
}
~~~

vẫn tiết lộ điều muốn ẩn. Do đó cần review **toàn bộ cấu trúc public error**, kể cả HTTP status, error code, path, response size và timing.

### 22.2. Rate limit và audit

Chống enumeration cần thêm rate limiting, anti-automation, abuse monitoring và quy trình xác thực phù hợp. Error masking không thay những biện pháp đó.

## 23. GraphQL error masking không chữa injection ở resolver

Một ứng dụng có thể nhận GraphQL variable:

~~~graphql
query Search($term: String!) {
  searchReports(term: $term) {
    id
    title
  }
}
~~~

Nếu resolver tự nối `term` vào SQL:

~~~python
# ANTI-PATTERN: GraphQL variable vẫn là untrusted data.
sql = "SELECT id, title FROM reports WHERE title LIKE '%" + term + "%'"
~~~

thì **SQL injection** vẫn có thể xảy ra dù toàn bộ errors được mask thành `INTERNAL_SERVER_ERROR`. Lỗi chỉ bị ẩn, lỗ hổng thực thi query vẫn tồn tại.

### 23.1. Bảo vệ theo sink

- SQL/NoSQL: parameterized queries/typed query builders.
- OS command: API trực tiếp hoặc argv, không shell interpolation.
- Template: trusted template source, untrusted variables chỉ là data.
- HTML: contextual output encoding và safe DOM APIs.
- URL/path: canonicalization, allowlist, authorization và filesystem-safe APIs.
- Regex: literal escaping và resource limits.
- GraphQL: field/argument schema validation, resolvers authorization, query cost controls.
- **GraphQL errors:** public allowlist, sanitization, tracing/logging policy.

Masking là **một lớp thông tin**, không phải một substitute cho bảo vệ logic sâu hơn.

## 24. Query complexity, depth và batching

Một attacker có thể gửi query GraphQL có nhiều nested fields, aliases hoặc nhiều operations để làm tốn tài nguyên.

Ví dụ minh họa query có hai aliases:

~~~graphql
query {
  first: report(id: "rpt_1") { title }
  second: report(id: "rpt_2") { title }
}
~~~

Lỗi tại cả hai fields có thể tạo nhiều error objects. Trong những query lớn, số lượng errors và error payloads có thể tăng đáng kể.

### 24.1. Resource controls bổ sung

- Giới hạn request body/variables bytes.
- Query depth và complexity/cost budget.
- Max aliases, selections, directives hoặc field counts theo nhu cầu.
- Resolver batching/caching với DataLoader đúng scope.
- Pagination limits và query/DB timeouts có cancellation.
- Subscription concurrency và event rate.
- Max public error count/bytes **theo contract**, không tự làm mất thông tin âm thầm.
- Rate limit/circuit breakers per actor/tenant.

### 24.2. Vì sao error masking không thay complexity limits?

Ngay cả nếu chỉ trả một generic message, server có thể đã thực thi hàng nghìn resolvers và đụng database nhiều lần. DoS xảy ra **trước** response masking.

### 24.3. Lỗi quá nhiều phải xử lý thế nào?

Nếu hệ thống đặt trần error count, cần có policy rõ để client biết kết quả không đầy đủ; không được xóa phần lớn lỗi rồi giả thành success. Với request bị từ chối do query budget, có thể trả **một lỗi có mã `RESOURCE_LIMIT`** trước execution.

## 25. Sự khác nhau giữa public GraphQL error và private exception

Một cách tổ chức code:

~~~text
Domain / infrastructure exception
    - type: DatabaseUnavailable
    - stack/cause: private
    - retry semantics: internal
               |
               v
         Error classifier
               |
               +--> PublicDomainError, known code
               |
               +--> Generic internal error
               |
               v
    GraphQL public error serializer
               |
               v
    message + approved extensions + optional path
~~~

### 25.1. Exception gốc không phải hợp đồng API

Các thư viện database, cloud SDK và framework có thể đổi message/stack tùy version. Không dùng chúng như public API. Định nghĩa mã lỗi theo **business semantics do server kiểm soát**.

### 25.2. Giữ cause chain nội bộ theo chính sách

Một số ngôn ngữ hỗ trợ `cause`. Nó hữu ích cho logs/traces nội bộ, nhưng không tự gửi `cause` hoặc `stack` vào `errors[].extensions`. Khi log cần redaction, thậm chí một nested cause cũng có thể chứa secret.

### 25.3. Không tạo public error từ raw upstream JSON

Một upstream service có thể trả:

~~~json
{"error":{"message":"Internal DB URL ...","code":"FORBIDDEN"}}
~~~

Không nên chỉ copy `message` và `code` ra GraphQL. Hãy map **upstream response status/contract** sang lỗi nội bộ được xác minh, rồi đến public allowlist. Cần phân biệt upstream nào trusted và dữ liệu có thể bị attacker ảnh hưởng.

## 26. Case study: dashboard báo cáo cho nhiều tenant

Một nền tảng cho tenant A và B xem báo cáo. GraphQL schema:

~~~graphql
type Query {
  report(id: ID!): Report
}

type Report {
  id: ID!
  title: String!
  downloadUrl: String
}
~~~

### 26.1. Thiết kế có vấn đề

~~~javascript
async function report(_, { id }, ctx) {
  try {
    return await ctx.db.reportById(id);
  } catch (err) {
    throw new GraphQLError(err.message, {
      extensions: {
        code: err.code,
        query: err.sql,
        stack: err.stack,
      },
    });
  }
}
~~~

Những vấn đề:

1. DB error message và query có thể đi thẳng tới client.
2. `err.code` từ thư viện bị dùng như public code không qua policy.
3. Không có check actor có quyền xem report của tenant nào.
4. `downloadUrl` có thể là signed URL nhạy cảm nếu trả sai actor.
5. GraphQL formatter có thể thêm stack/exception metadata nếu debug configuration sai.
6. Mutation hoặc report generation tương tự có thể đã có side effects trước khi error.
7. Error masking ở gateway khác có thể không áp cho subscriptions/streaming.

### 26.2. Thiết kế tốt hơn

Resolver:

~~~javascript
async function report(_, { id }, ctx) {
  if (typeof id !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(id)) {
    throw new PublicDomainError("BAD_USER_INPUT");
  }

  // Repo tự scope theo actor. Không truy vấn global rồi trả metadata.
  const record = await ctx.repository.findAuthorizedReport(
    ctx.actor,
    id
  );

  if (!record) {
    throw new PublicDomainError("NOT_FOUND");
  }

  return {
    id: record.id,
    title: record.title,
    // download URL được cấp theo quyền tại resolver riêng.
  };
}
~~~

Server:

- Authenticate và tạo trusted actor context.
- Validate variables và query budget.
- Resolver dùng authorization-aware repository.
- Generic error được central mask, không copy raw exceptions.
- Log internal failures với `requestId`, redaction và quyền.
- Client chỉ nhận thông điệp/code cố định.
- Artifact download endpoint tiếp tục xác minh quyền.

`PublicDomainError` và `ctx.repository.findAuthorizedReport` trong ví dụ là **interfaces của ứng dụng**, không phải hàm GraphQL built-in. Sự an toàn phụ thuộc vào implementation quyền cụ thể và khả năng chống race/caching.

### 26.3. Tiêu chí chấp nhận

- Không có stack/SQL/connection string/token trong `errors`.
- User thuộc tenant A không biết tên/ID private report của tenant B qua `data` hoặc `errors`.
- Lỗi resource ngoài quyền có public message phù hợp chống enumeration.
- Lỗi DB và lỗi upstream đều có generic public message.
- Request ID public kết nối được với private log mà không cấp quyền truy cập log.
- Partial data và null bubbling tuân theo schema.
- HTTP/client xử lý errors kể cả khi có `data`.
- Gateway/subgraph không reintroduce debug fields.
- Test được cả parse, validation, execution, subscription nếu hỗ trợ.
- Query cost và rate limits không phụ thuộc vào masking.

## 27. Unit test: không rò lỗi nội bộ

Ví dụ Node.js `node:test` kiểm tra mapper ở mục 8:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("unknown error becomes generic", () => {
  const raw = {
    message: "SELECT private_token FROM users",
    path: ["report"],
    extensions: {
      stacktrace: ["internal.js:42"],
      dbHost: "db.internal",
    },
    originalError: new Error("secret connection string"),
  };

  const safe = maskOneError(raw, "req_test123");

  assert.equal(safe.message, "Không thể xử lý yêu cầu.");
  assert.equal(
    safe.extensions.code,
    "INTERNAL_SERVER_ERROR"
  );
  assert.equal(safe.extensions.requestId, "req_test123");

  const serialized = JSON.stringify(safe);
  assert.equal(serialized.includes("private_token"), false);
  assert.equal(serialized.includes("db.internal"), false);
  assert.equal(serialized.includes("connection string"), false);
  assert.equal(serialized.includes("stacktrace"), false);
});

test("known domain error uses fixed message", () => {
  const raw = {
    message: "Sensitive original message",
    originalError: new PublicDomainError("NOT_FOUND"),
    path: ["report"],
  };

  const safe = maskOneError(raw, "req_test123");

  assert.equal(safe.extensions.code, "NOT_FOUND");
  assert.equal(safe.message, "Không tìm thấy tài nguyên.");
  assert.equal(
    JSON.stringify(safe).includes("Sensitive original"),
    false
  );
});

test("unrecognized public error code is rejected", () => {
  const raw = {
    originalError: new PublicDomainError("LEAK_SECRET"),
    message: "Sensitive",
  };

  const safe = maskOneError(raw, "req_test123");
  assert.equal(safe.extensions.code, "INTERNAL_SERVER_ERROR");
});

test("unsafe or oversized path is dropped", () => {
  const raw = {
    originalError: new Error("private"),
    path: ["x".repeat(1000), "report"],
  };

  const safe = maskOneError(raw, "req_test123");
  assert.equal("path" in safe, false);
});
~~~

Các đoạn test giả định đã import `maskOneError`/`PublicDomainError` từ module ví dụ. **Chúng chỉ là minh họa kiến thức, không phải test đã chạy trong nhiệm vụ viết bài.**

### 27.1. Test không có raw extensions

Một kiểm tra quan trọng là **không dùng spread** raw GraphQLError metadata. Thêm một field bí mật giả vào `extensions` trong test; assert output không chứa nó.

### 27.2. Test public code không bị user chọn

Nếu backend có một field user-controlled giống `code`, phải chứng minh nó không được dùng làm public `extensions.code`. Một exception hoặc raw upstream response có `code="FORBIDDEN"` chưa chắc là một lỗi quyền thực; chỉ classifier được tin cậy quyết định.

## 28. Integration test với GraphQL execution thực

Unit test mapper chưa đủ nếu route HTTP còn trả `error.stack` ở một tầng khác. Cần integration test qua GraphQL API hoặc GraphQL.js execution boundary.

Ví dụ:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import { buildSchema, graphql } from "graphql";

const schema = buildSchema(
  "type Query { report(id: ID!): String }"
);

test("resolver error is masked, data semantics preserved", async () => {
  const result = await graphql({
    schema,
    source: '{ report(id: "rpt_123") }',
    rootValue: {
      report: () => {
        throw new Error("DB hostname and private SQL");
      },
    },
  });

  const safe = maskExecutionResult(result, "req_test123");

  assert.equal(safe.data.report, null);
  assert.equal(safe.errors.length, 1);
  assert.equal(
    safe.errors[0].extensions.code,
    "INTERNAL_SERVER_ERROR"
  );
  assert.equal(
    JSON.stringify(safe).includes("private SQL"),
    false
  );
});

test("validation errors are also masked", async () => {
  const result = await graphql({
    schema,
    source: "{ unknownField }",
  });

  const safe = maskExecutionResult(result, "req_test123");
  assert.equal(Array.isArray(safe.errors), true);
  assert.equal(
    JSON.stringify(safe).includes("Did you mean"),
    false
  );
});
~~~

`result.data.report` là `null` vì schema minh họa định nghĩa `report` nullable. Nếu field là `String!`, null bubbling có thể làm `data` thay đổi; test phải theo schema thực.

### 28.1. Kiểm tra cả response body và headers

Một route có thể mask JSON body nhưng vẫn đưa raw exception vào custom HTTP header, log gửi ngược hoặc proxy error page. Integration test nên kiểm tra **HTTP status, content type, headers, JSON body và CORS/error middleware**.

### 28.2. Không gửi raw exception trong WebSocket close reason

Nếu triển khai GraphQL subscriptions, test thêm error payload qua transport. Không dựa vào integration test HTTP query duy nhất để khẳng định mọi đường lỗi đều được che.

## 29. Ma trận kiểm thử GraphQL error masking

| Tình huống | Kỳ vọng |
| --- | --- |
| GraphQL syntax invalid | Error public bounded, không lộ parser internals ngoài policy |
| Unknown field/type | Không lộ gợi ý schema nếu schema discovery bị giới hạn |
| Variable coercion invalid | Public validation code phù hợp, không echo secret variable |
| Resolver ném Error thường | Generic message/code |
| Resolver ném PublicDomainError hợp lệ | Fixed public message, known code |
| Resolver ném public code không thuộc allowlist | Generic error |
| Error có `extensions.stacktrace` | Không xuất hiện public |
| Error có SQL/DB host/secret | Không xuất hiện public |
| Upstream trả raw body có token | Không copy vào public extensions |
| Error path có alias dài | Được giới hạn hoặc bỏ theo policy |
| Partial data | Giữ field data hợp lệ và errors |
| Non-null field failure | Giữ null propagation đúng schema |
| Nhiều errors | Số lượng/kích thước theo contract, không giả thành success |
| Authentication missing | Public state đúng, không lộ session internals |
| Cross-tenant report ID | Không tiết lộ resource metadata ngoài quyền |
| Account enumeration | Messages/codes không phân biệt ngoài policy |
| Gateway/subgraph error | Public gateway mask, không lộ subgraph internals |
| WebSocket subscription error | Error payload/close reason không có private cause |
| SSE/incremental error | Mọi chunks được mask |
| Production debug setting | Stacktrace và developer diagnostics không xuất hiện |
| HTTP transport error | Status/content type đúng contract |
| Trace/log events | Có correlation, redaction, role-based access |
| Query complexity exceeded | Reject sớm, không để resolver tiêu tải lớn |
| Mutation failed after side effect | Retry policy/idempotency được kiểm thử |
| Library upgrade | Regression error serializer và plugins |
| Client UI | Không render error message raw thành HTML/JS |
| Multi-tenant log access | Tenant khác không xem private diagnostics |
| Persisted queries | Unknown operation ID xử lý công khai có kiểm soát |

## 30. Error masking ở client và giao diện người dùng

Client cũng cần xử lý errors có trách nhiệm:

~~~javascript
function renderGraphQLError(container, error) {
  const code = error?.extensions?.code;

  const displayText =
    code === "BAD_USER_INPUT"
      ? "Vui lòng kiểm tra dữ liệu đã nhập."
      : "Có lỗi xảy ra. Vui lòng thử lại.";

  // Không chèn error.message vào HTML source.
  container.textContent = displayText;
}
~~~

### 30.1. Client không thể là nơi duy nhất mask lỗi

Nếu server trả stack trace rồi client UI chỉ hiển thị generic message, dữ liệu **đã rời server** và vẫn nằm trong network response/devtools. Vì vậy masking phải ở **server boundary**, không chỉ ở frontend.

### 30.2. Không dùng innerHTML với raw error

Một thông báo lỗi có thể chứa dữ liệu người dùng, đặc biệt nếu server hoặc upstream echo input. Khi UI render text, dùng safe text binding/`textContent`. Nếu cần liên kết tới trang trợ giúp, URL được chọn từ mapping do code kiểm soát, không lấy raw URL trong error extensions.

### 30.3. UX có thể cho phép copy request ID

Cho phép client hiển thị `requestId` được server tạo/xác minh và copy cho support. Không biến request ID thành endpoint cho phép đọc private log/stack khi không xác thực.

## 31. Phân loại lỗi trong mutation nhạy cảm

Một GraphQL mutation có thể thay đổi dữ liệu quan trọng:

~~~graphql
mutation CreateExport($id: ID!) {
  createExport(reportId: $id) {
    jobId
    status
  }
}
~~~

Giả sử backend:

1. Ghi một export job thành công.
2. Service queue trả timeout.
3. Resolver ném exception.
4. Mask trả generic error.

Client có thể không biết job đã được tạo. Nếu retry không có idempotency, có thể tạo hai jobs. Vì vậy:

- Domain model cần **idempotency key** hoặc dedup logic nếu operation dễ bị retry.
- Kiểm tra trạng thái transaction/queue consistency.
- Public code không hứa “chưa có side effects” khi chưa chắc chắn.
- Dùng mutation result/status querying theo quyền actor khi phù hợp.
- Không gửi raw queue exception chỉ để giải thích trạng thái.

Masking bảo vệ private diagnostics, **không thể thay transactional correctness**.

## 32. Error masking và persisted operations

Một hệ thống có thể dùng **persisted queries/allowlisted operations** để giới hạn những truy vấn client được phép gửi. Điều này có thể giúp giảm bề mặt schema exploration và query-cost abuse.

Tuy nhiên:

- Operation allowlist không thay authorization ở resolver.
- Unknown persisted-operation ID cần public error có kiểm soát.
- Không công bố toàn bộ danh sách operations qua error.
- Hash/operation IDs do client gửi phải được validate, không dùng làm raw log labels.
- Nếu còn endpoint cho arbitrary operations, policy vẫn phải áp.
- Lỗi từ resolver của persisted query vẫn cần mask.

### 32.1. Không coi operation hash là secret capability

Hash của query thường dùng để định danh operation; không mặc định nó là chứng cứ actor được phép truy cập dữ liệu. Authentication và tenant/resource authorization vẫn bắt buộc.

## 33. Những ngộ nhận thường gặp

**“GraphQL errors chỉ xuất hiện khi HTTP status là 500.”** Không. Resolver errors có thể nằm trong một response có `data` partial và HTTP 200.

**“Chỉ cần catch trong mọi resolver là đủ.”** Không. Parser/validation errors, gateway/subgraph, subscription errors và framework plugins vẫn có đường ra khác.

**“Chỉ cần xóa `errors` thì hết leak.”** Không. Client mất tín hiệu lỗi và có thể hiểu sai partial/null data.

**“Đã bật production mode thì không cần test.”** Không. Config/plugin/version có thể vẫn lộ stack hoặc extensions; phải kiểm chứng trên runtime thật.

**“`extensions` không phải message nên có thể bỏ stack vào.”** Sai. Nó là dữ liệu client đọc được.

**“Exception message của database đã được thư viện sanitize.”** Không có bảo đảm rằng message được thiết kế để công bố cho caller công khai.

**“Chỉ cần thay `message` bằng generic là đủ.”** Không nếu `extensions`, error codes, path, response headers hoặc data vẫn tiết lộ thông tin.

**“Cứ trả `FORBIDDEN` cho resource không thuộc tenant là an toàn.”** Có thể lộ existence; cần chọn public classification theo threat model.

**“Tắt introspection là authorization.”** Không. Resolver/resource ACL vẫn phải thực thi độc lập.

**“Mask lỗi SQL nghĩa là SQL injection được sửa.”** Không. Parameter binding và query construction vẫn phải được kiểm tra.

**“Mọi error code trong extensions đều là GraphQL standard.”** Không. Mã và semantics thường thuộc framework/ứng dụng.

**“Apollo formatError luôn xử lý mọi lỗi ngoài GraphQL.”** Không. HTTP middleware, proxy-generated errors và streaming paths có thể nằm ngoài callback.

**“Đã mask ở subgraph thì gateway khỏi cần.”** Không nên mặc định. Gateway là public boundary và có thể thêm/biến đổi metadata.

**“Request ID có thể nhận tùy ý từ client.”** Không. Giá trị phải do server tạo hoặc được xác minh, giới hạn kích thước và không làm log/header injection.

**“Log lỗi đầy đủ luôn an toàn vì ở nội bộ.”** Không. Log chứa PII/secrets và có rủi ro log injection, quyền truy cập và retention.

**“Client chỉ hiển thị generic text nên server có thể trả stack.”** Không. Network response vẫn chứa dữ liệu.

**“GraphQL `data=null` là giống không có `data` field.”** Không. Request error và execution result có ngữ nghĩa khác nhau; masking không được phá.

**“Masking càng ít lỗi càng an toàn.”** Nếu xóa lỗi làm hỏng contract và tạo success giả, đó là một lỗi nghiệp vụ mới.

**“Public error retryable nghĩa là mutation chắc chắn chưa chạy.”** Không. Cần idempotency/transaction semantics.

**“GraphQL chỉ có HTTP JSON.”** Không. Subscriptions/incremental delivery có thể có lỗi qua WebSocket/SSE/streaming.

## 34. Checklist code review — GraphQL error masking

1. Server đang dùng GraphQL engine/framework/transport phiên bản nào?
2. Có xác định **mọi public error emission paths**: parse, validate, execute, gateway, subscriptions?
3. `message` public được tạo từ fixed allowlist hay copy raw exception?
4. Có chặn stack, cause, DB query, connection string, hostname, token và source paths khỏi response?
5. Có kiểm soát toàn bộ `extensions`, không spread raw error metadata?
6. Public error code có do backend classifier xác định, không nhận trực tiếp từ upstream/client?
7. Unknown exceptions/codes có fallback generic nhất quán?
8. Có phân biệt trusted domain error với arbitrary `GraphQLError` do library/plugin ném?
9. Client errors được chọn thông điệp phù hợp, không echo secrets/PII?
10. Unknown field validation suggestions có phù hợp schema discovery policy?
11. Introspection controls có được tách khỏi authorization không?
12. Có kiểm resolver, object, field và tenant/resource ACL độc lập với masking?
13. Not found/forbidden có tránh resource/account enumeration khi cần?
14. `data` và `errors` có được giữ theo GraphQL execution semantics?
15. Nullable/non-null fields có null bubbling đúng, không chế data giả?
16. `path`/`locations` có chính sách giữ/bỏ và giới hạn kích thước?
17. Alias/path và operationName do client chọn có bị đưa vào logs/metrics labels tự do không?
18. `requestId` có trusted source, schema, không chứa PII hoặc secret?
19. Có structured logging/trace private với redaction và access control?
20. Có giới hạn query text/variables logging, kể cả password/token?
21. Gateway có mask subgraph errors và tránh forward raw `extensions`?
22. Có kiểm WebSocket close reasons, SSE/incremental payload errors?
23. HTTP status/content type có đúng GraphQL transport contract và media type?
24. Query depth/complexity, alias counts, request size, rate và error size có giới hạn?
25. Resolver SQL/NoSQL/shell/template/URL có phòng injection độc lập?
26. Mutations có idempotency/retry policy khi lỗi sau side effects?
27. Lỗi `SERVICE_UNAVAILABLE`/`RESOURCE_LIMIT` có retry semantics do server quyết định?
28. Client UI có safe text rendering, không dùng raw `innerHTML`?
29. Có tests unknown error, known error, raw extensions, parse/validation, null bubbling và partial data?
30. Có integration tests qua route thật, gateway và transports được hỗ trợ?
31. Có kiểm production debug settings và plugin behavior sau upgrade?
32. Có tài liệu error code contract dành cho clients và kế hoạch deprecation/migration?
33. Có audit cho security-sensitive failures nhưng không lộ tenant metadata vào client?
34. Có incident support workflow bằng request ID, không mở public diagnostics endpoint?

## 35. Bài tập thực hành

### Bài 1 — Phân loại errors

Một response chứa một lỗi SQL trong `message` và `extensions.exception.stacktrace`.

**Yêu cầu:** xác định thông tin cần che, thiết kế public error với code `INTERNAL_SERVER_ERROR` và request ID, nêu nơi lưu chi tiết gốc an toàn.

### Bài 2 — Request error vs execution error

Một query sai tên field, một query khác parse đúng nhưng resolver ném exception.

**Yêu cầu:** phân biệt thời điểm phát sinh, vì sao resolver-level try/catch không đủ và cách kiểm tra formatError/result sanitizer cho cả hai.

### Bài 3 — Partial data

Query có `viewer` và `report`, trong đó `report` nullable gặp lỗi.

**Yêu cầu:** tạo phản hồi có viewer data hợp lệ, report null và một error được mask; giải thích vì sao không nên xóa errors.

### Bài 4 — Null bubbling

Schema có `viewer: Viewer!` và `displayName: String!`. Resolver `displayName` lỗi.

**Yêu cầu:** mô tả null propagation tới nullable boundary hoặc top-level data; nêu vì sao mask không được điền giả `displayName`.

### Bài 5 — Account enumeration

Mutation đăng ký email trả `EMAIL_ALREADY_EXISTS` hoặc `EMAIL_NOT_FOUND` tùy input, dù message chung.

**Yêu cầu:** thiết kế public code/message policy tránh lộ thông tin và rate limiting/abuse monitoring độc lập.

### Bài 6 — Apollo extension leakage

Một `formatError` callback thay `message` bằng generic nhưng giữ nguyên `...formattedError.extensions`.

**Yêu cầu:** sửa theo allowlist approved extensions; test `stacktrace`/`dbHost` bị loại.

### Bài 7 — Federation

Gateway nhận raw errors từ subgraph, với `extensions.serviceName` và `extensions.sql`.

**Yêu cầu:** thiết kế policy mask ở subgraph/gateway, log correlation và test không lộ topology.

### Bài 8 — GraphQL mutation idempotency

Mutation tạo job thành công nhưng phản hồi lỗi do queue timeout.

**Yêu cầu:** xác định vì sao generic error không chứng minh chưa có side effects; đề xuất idempotency key, status query và retry policy.

### Bài 9 — Multi-tenant report

Tenant A yêu cầu ID của tenant B; server trả “Tài nguyên thuộc tenant B”.

**Yêu cầu:** sửa resolver authorization và error classification để hạn chế resource enumeration, đồng thời không tiết lộ dữ liệu qua sibling fields.

### Bài 10 — GraphQL subscription

Một subscription gửi event thành công nhiều lần, sau đó một upstream resolver ném lỗi có stack.

**Yêu cầu:** mô tả masking cho từng payload/close reason, quyền/cleanup và cách giữ correlation ID.

## 36. Tổng kết

**GraphQL error masking** kiểm soát **những gì client được biết khi một operation thất bại**, không phải tìm cách biến lỗi thành thành công. Một thiết kế tốt giữ đúng GraphQL semantics: lỗi parse/validation và execution, `data` có thể partial/null, `errors` với thông điệp cần thiết và `path` khi phù hợp. Trong khi đó, stack trace, SQL/DB details, internal hostnames, access tokens, nguyên nhân sâu và metadata tenant nhạy cảm **không rời khỏi hệ thống quan sát nội bộ được bảo vệ**.

Trọng tâm là **allowlist public error codes/messages**, một lớp mask tại **mọi đường xuất lỗi** gồm parser, validators, resolvers, gateways và streaming; request ID tin cậy cho việc tra cứu; structured logging/tracing có redaction và quyền. Đừng sao chép raw `extensions` hoặc dựa vào string matching của exception, và đừng xem một framework production flag là bằng chứng bảo mật khi chưa test.

Cuối cùng, **masking không thay các lớp bảo vệ khác**: resolver authorization theo actor/tenant, parameterized SQL/NoSQL, input validation, query complexity/rate limits, idempotent mutations và encoding riêng ở HTML/CSV/log sinks. Nguyên tắc xuyên suốt module phòng chống injection là **giữ dữ liệu ngoài khỏi quyền quyết định cú pháp hoặc đặc quyền của các interpreter**, đồng thời chỉ công bố thông tin phù hợp với người nhận ở mỗi ranh giới tin cậy.
