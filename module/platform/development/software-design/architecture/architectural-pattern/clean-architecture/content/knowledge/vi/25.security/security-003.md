# Giữ token, security context và chi tiết thư viện bảo mật ngoài use case

Một API cho phép khách hàng xem đơn hàng. Request gửi kèm access token; framework xác thực token rồi đặt principal vào request. Nếu use case nhận trực tiếp `Request`, `ClaimsPrincipal`, `Authentication` hoặc token JWT, chính sách ứng dụng sẽ phụ thuộc HTTP framework và thư viện bảo mật. Nếu use case nhận raw token rồi tự giải mã, domain/application phải biết issuer, audience, chữ ký, key rotation và quy tắc OAuth.

Trong **Clean Architecture**, access token là credential ở ranh giới ngoài. Security adapter xác minh credential bằng thư viện phù hợp, sau đó chuyển kết quả thành **security context tối thiểu, đã xác minh**. Application nhận context này qua input boundary và quyết định quyền thực hiện use case. Domain giữ các invariant nghiệp vụ. Khi gọi dịch vụ ngoài, infrastructure dùng credential của chính integration đó; use case không cần biết token hay cách lấy secret.

Bài thuộc chương **Bảo mật** của module Clean Architecture: tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule. Trọng tâm là giữ token, security context và chi tiết thư viện bảo mật ngoài use case.

Sau bài học, bạn có thể:

- Phân biệt authentication, authorization và domain invariant.
- Xác minh token tại security adapter và chỉ đưa actor context cần thiết vào application.
- Tránh đưa raw token, framework principal, JWT claims hoặc security-library type vào use case.
- Thực hiện authorization theo actor, tenant và resource ở application boundary.
- Quản lý credential khi gọi dịch vụ ngoài mà không chuyển tiếp token tùy tiện.
- Bảo vệ secret, log, cache và background job khỏi rò rỉ security context.
- Kiểm thử token adapter, use case authorization và dependency direction độc lập.

## 1. Ba khái niệm cần tách biệt

| Khái niệm | Câu hỏi | Ví dụ | Trách nhiệm chính |
| --- | --- | --- | --- |
| **Authentication** | Caller là ai và credential có hợp lệ không? | Xác minh chữ ký, issuer, audience, thời hạn và trạng thái token. | Security/input adapter. |
| **Authorization** | Caller đã xác thực có được thực hiện hành động trên resource này không? | Actor có quyền xem đơn thuộc tenant của mình không? | Application/use case và policy port. |
| **Domain invariant** | Hành vi có giữ trạng thái nghiệp vụ hợp lệ không? | Đơn đã hủy không thể xác nhận; tổng tiền phải nhất quán. | Entity, value object, aggregate. |

Một token hợp lệ không có nghĩa caller được phép làm mọi việc. Claim `role=admin` cũng không tự động thay thế policy kiểm tra resource, tenant, trạng thái và quyền hiện tại.

## 2. Đường đi của credential và security context

~~~mermaid
flowchart TD
  A["HTTP Authorization header"] --> B["Security adapter"]
  B --> C["JWT / OAuth library verifies credential"]
  C --> D["Map trusted claims to VerifiedActor"]
  D --> E["HTTP input adapter builds use-case input"]
  E --> F["Application authorization and workflow"]
  F --> G["Domain behavior and invariants"]
  G --> H["Output port / presenter"]
  X["Secret manager / key provider"] --> C
  Y["Partner credential provider"] --> Z["Outbound gateway"]
  F --> Z
~~~

**Raw token chỉ cần tồn tại trong adapter đang xác minh nó.** Sau khi xác minh, adapter bỏ token khỏi luồng xử lý nghiệp vụ và tạo một context nhỏ gồm subject, tenant, quyền hoặc assurance level thật sự cần thiết.

Trong sơ đồ, `VerifiedActor` là dữ liệu application hiểu. Nó không phải JWT claims object, không phải `HttpContext.User`, không phải `Authentication` của Spring Security và không phải một token mới.

### 2.1. Luồng phụ thuộc

- Domain không import package JWT/OAuth, HTTP framework, cookie parser hay security middleware.
- Application định nghĩa input contract và các policy/ports cần thiết.
- Security adapter phụ thuộc vào application contract để tạo context.
- Composition root nối verifier, adapter, use case và presenter.
- Infrastructure adapter quản lý credential riêng khi gọi hệ thống ngoài.

Nếu thay JWT bằng opaque token/introspection, thay Passport bằng Spring Security hoặc chuyển từ HTTP sang message consumer, use case vẫn nhận cùng một application contract.

## 3. Xác minh token ở security adapter

Không tự viết thuật toán kiểm tra chữ ký hoặc tự giải mã JWT rồi coi payload là đáng tin. Hãy dùng thư viện được duy trì và cấu hình rõ các điều kiện cần xác minh.

### 3.1. Những điều kiện verifier cần kiểm tra

Với JWT access token, adapter thường cần xác minh:

- **Chữ ký** bằng public key hoặc secret đúng với issuer.
- **Algorithm allowlist** được cấu hình phía server; không chọn thuật toán chỉ dựa trên header không đáng tin của token.
- **Issuer (`iss`)** đúng issuer đã cấu hình.
- **Audience (`aud`)** đúng API/service đang nhận token.
- **Expiry (`exp`)** chưa hết hạn; kiểm tra `nbf` nếu có.
- **Token purpose/type** phù hợp access token, tránh dùng nhầm ID token hoặc token dành cho API khác.
- **Key ID (`kid`) và rotation** được xử lý qua key provider/JWKS đã tin cậy, có cache và refresh hợp lý.
- Claim bắt buộc như `sub`, tenant hoặc scope có đúng kiểu và nằm trong miền được hỗ trợ.

JWT thường chỉ được ký, không mặc nhiên được mã hóa. Payload có thể đọc được bởi người cầm token; không đặt secret, mật khẩu hoặc dữ liệu nhạy cảm vào claim với giả định chúng được giấu kín.

Nếu hệ thống chấp nhận nhiều issuer, `sub` chỉ có ý nghĩa trong namespace của issuer. Adapter cần ánh xạ cặp issuer/subject sang internal user ID ổn định hoặc giữ namespace issuer trong actor context; không giả định hai issuer không thể phát cùng một `sub`.

Với **opaque access token**, adapter có thể gọi introspection endpoint hoặc token service. Khi đó cần xác minh trạng thái active, audience/resource, expiry, scope và xử lý timeout/outage. Không được coi lỗi mạng tới introspection service là token hợp lệ.

### 3.2. Ví dụ adapter ánh xạ token sang actor

Đoạn sau mô tả ranh giới; `JwtLibrary` đại diện thư viện cụ thể được import và cấu hình trong file adapter. Trong dự án thật, dùng đúng API và kiểu dữ liệu của package đang chọn.

~~~ts
// adapters/security/jwt-actor-verifier.ts
import type { VerifiedActor } from "../../application/security/verified-actor";

type VerifiedClaims = Readonly<{
  subject: string;
  tenantId: string;
  permissions: readonly string[];
  expiresAtEpochSeconds: number;
  tokenUse: "access";
  authenticationMethod: "PASSWORD" | "MFA" | "SERVICE";
}>;

function extractBearerToken(
  header: string | undefined,
): string | null {
  if (!header || header.length > 17000) return null;
  const match = /^Bearer\s+([^\s]+)$/i.exec(header);
  return match?.[1] ?? null;
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) &&
    value.every((item): item is string => typeof item === "string");
}

function mapRequiredClaims(
  claims: Record<string, unknown>,
): VerifiedClaims | null {
  const subject = claims.sub;
  const tenantId = claims.tenant_id;
  const permissions = claims.permissions;
  const expiresAt = claims.exp;
  const tokenUse = claims.token_use;
  const method = claims.auth_method;

  if (typeof subject !== "string" || !subject || subject.length > 200 ||
      typeof tenantId !== "string" || !tenantId || tenantId.length > 128 ||
      !isStringArray(permissions) ||
      permissions.length > 100 ||
      permissions.some((permission) => permission.length > 128) ||
      typeof expiresAt !== "number" || !Number.isFinite(expiresAt) ||
      tokenUse !== "access") {
    return null;
  }
  if (method !== "PASSWORD" && method !== "MFA" && method !== "SERVICE") {
    return null;
  }

  return {
    subject,
    tenantId,
    permissions: [...permissions],
    expiresAtEpochSeconds: expiresAt,
    tokenUse: "access",
    authenticationMethod: method,
  };
}

function toVerifiedActor(claims: VerifiedClaims): VerifiedActor {
  return Object.freeze({
    subjectId: claims.subject,
    tenantId: claims.tenantId,
    permissions: Object.freeze([...claims.permissions]),
    authenticationMethod: claims.authenticationMethod,
  });
}

interface JwtLibrary {
  verify(
    rawToken: string,
    options: {
      algorithms: readonly ["RS256"];
      issuer: string;
      audience: string;
      clockToleranceSeconds: number;
    },
  ): Promise<Record<string, unknown>>;
}

export type AuthenticationResult =
  | Readonly<{ ok: true; actor: VerifiedActor }>
  | Readonly<{
      ok: false;
      code: "MISSING_CREDENTIAL" | "INVALID_CREDENTIAL" | "VERIFIER_UNAVAILABLE";
    }>;

export class VerifierDependencyUnavailable extends Error {}

export class JwtActorVerifier {
  constructor(
    private readonly jwt: JwtLibrary,
    private readonly issuer: string,
    private readonly audience: string,
  ) {}

  async authenticate(
    authorizationHeader: string | undefined,
  ): Promise<AuthenticationResult> {
    const rawToken = extractBearerToken(authorizationHeader);
    if (!rawToken) {
      return { ok: false, code: "MISSING_CREDENTIAL" };
    }

    try {
      const claims = await this.jwt.verify(rawToken, {
        algorithms: ["RS256"],
        issuer: this.issuer,
        audience: this.audience,
        clockToleranceSeconds: 5,
      });
      const verified = mapRequiredClaims(claims);
      if (!verified) {
        return { ok: false, code: "INVALID_CREDENTIAL" };
      }
      return {
        ok: true,
        actor: toVerifiedActor(verified),
      };
    } catch (error) {
      if (error instanceof VerifierDependencyUnavailable) {
        return { ok: false, code: "VERIFIER_UNAVAILABLE" };
      }
      // Không trả chi tiết chữ ký/claim cho caller.
      return { ok: false, code: "INVALID_CREDENTIAL" };
    }
  }
}
~~~

`extractBearerToken`, `mapRequiredClaims` và `toVerifiedActor` là helper thuộc cùng adapter. `mapRequiredClaims` phải kiểm tra runtime type, giới hạn độ dài và chỉ lấy claim được cho phép; không ép kiểu `claims as VerifiedClaims`. Adapter cũng không ghi raw token hoặc toàn bộ claims vào log.

Ví dụ cấu hình `RS256` chỉ phù hợp khi issuer và key infrastructure thực sự dùng thuật toán đó. Không sao chép allowlist ví dụ sang hệ thống dùng thuật toán khác mà không xác minh contract của issuer. Key rotation cần được hỗ trợ bởi key provider/JWKS cache, không hard-code một public key bất biến nếu issuer có kế hoạch xoay key.

JWKS URI nên lấy từ cấu hình issuer đã tin cậy hoặc discovery document được xác minh; không tải key từ URL tùy ý nằm trong header token. Cache key theo `kid` có giới hạn và refresh có kiểm soát để tránh request ngẫu nhiên kích hoạt tải key liên tục.

Nếu thư viện báo lỗi do JWKS/key provider không truy cập được, wrapper adapter nên chuyển lỗi mạng đó thành `VerifierDependencyUnavailable`. Lỗi chữ ký/claim sai vẫn là `INVALID_CREDENTIAL`; outage của hệ thống xác minh là `VERIFIER_UNAVAILABLE` và được map thành 503.

### 3.3. Không tự tin vào payload chỉ vì decode thành công

Sai:

~~~ts
const claims = decodeJwt(token); // Chỉ decode, không xác minh chữ ký.
const actor = {
  subject: claims.sub,
  tenantId: claims.tenant_id,
};
return useCase.execute({ actor });
~~~

Decode chỉ đọc nội dung. Kẻ gửi có thể tự tạo payload nếu không xác minh chữ ký và các điều kiện liên quan. Chỉ tạo `VerifiedActor` từ kết quả verifier đã xác minh.

### 3.4. Xử lý token lỗi an toàn

- Token thiếu, sai định dạng, hết hạn, sai issuer/audience hoặc chữ ký sai → authentication failure.
- Verifier/introspection service không truy cập được → dependency/system failure, thường trả lỗi tạm thời; không đổi thành “token hợp lệ”.
- Claim bắt buộc sai kiểu hoặc thiếu → từ chối credential.
- Không tiết lộ cho caller token sai vì `exp`, `kid`, signature hay claim nào; chi tiết kỹ thuật chỉ ghi ở telemetry an toàn nếu cần.

## 4. Security context tối thiểu cho application

Application cần biết caller và ngữ cảnh ủy quyền, không cần biết credential được ký thế nào.

~~~ts
// application/security/verified-actor.ts
export type VerifiedActor = Readonly<{
  subjectId: string;
  tenantId: string;
  permissions: readonly string[];
  authenticationMethod: "PASSWORD" | "MFA" | "SERVICE";
}>;

export type GetOrderInput = Readonly<{
  actor: VerifiedActor;
  orderId: string;
}>;
~~~

Context chỉ chứa dữ liệu cần cho use case. Tùy hệ thống có thể thêm `sessionId`, `clientId`, `assuranceLevel` hoặc `issuedAt`, nhưng cần xác định lý do sử dụng và thời hạn tin cậy. Không copy toàn bộ JWT claims chỉ vì chúng có sẵn.

Chỉ lấy tenant từ claim nếu issuer thực sự xác nhận tenant đó. Nếu người dùng có thể chọn tenant đang hoạt động qua header/path, adapter phải kiểm tra membership/authorization cho tenant được chọn trước khi tạo actor context; không sao chép giá trị do client gửi thành `VerifiedActor.tenantId`.

### 4.1. Không đưa các dữ liệu sau vào use case

- Raw access token, refresh token, API key, cookie hoặc Authorization header.
- Password, client secret, private key hoặc nội dung secret manager.
- JWT library token object, `ClaimsPrincipal`, `HttpContext`, `SecurityContextHolder` hoặc framework principal.
- Toàn bộ request headers/cookies.
- Claim không liên quan tới use case.

Token là credential để xác minh; `VerifiedActor` là context đã được adapter chọn lọc. Hai loại dữ liệu có vòng đời và quyền truy cập khác nhau.

### 4.2. Security context không phải global mutable state

Không lưu `currentUser`, `currentTenant` hoặc token trong singleton, static field hay shared service:

~~~ts
// Sai: hai request có thể ghi đè actor của nhau.
class CurrentSecurityContext {
  currentActor?: VerifiedActor;
}
~~~

Truyền context theo invocation:

~~~ts
await getOrder.execute({
  actor: verifiedActorForThisRequest,
  orderId,
});
~~~

`Readonly` giúp thể hiện ý định bất biến ở compile time, nhưng TypeScript `readonly` không tự bảo vệ runtime khỏi mutation qua alias. Có thể tạo bản sao/freeze ở adapter và chỉ đưa primitive/readonly collection đã kiểm soát vào context.

### 4.3. Kiểu `VerifiedActor` không phải bằng chứng mật mã

TypeScript có structural typing; code nội bộ vẫn có thể tự dựng object cùng shape. Quyền tin cậy đến từ kiến trúc: chỉ security adapter được nối từ public input boundary vào use case; không expose endpoint nội bộ cho caller không xác thực; test và review bảo vệ đường gọi. Branded type hoặc private factory có thể giảm việc tạo nhầm ở compile time, nhưng không thay xác minh token và không tạo ranh giới bảo mật runtime.

## 5. Authorization nằm trong application boundary

Middleware có thể xác thực token, nhưng use case vẫn phải kiểm tra quyền và resource scope. Đừng chỉ ẩn nút trên UI hoặc dựa vào route guard; caller có thể gọi API trực tiếp, và cùng use case có thể được gọi từ message/CLI.

### 5.1. Policy port không phụ thuộc thư viện bảo mật

~~~ts
// application/orders/order-access-policy.ts
import type { VerifiedActor } from "../security/verified-actor";

export type OrderAccessFacts = Readonly<{
  tenantId: string;
  customerId: string;
  visibility: "PRIVATE" | "TENANT";
}>;

export interface OrderAccessPolicy {
  canRead(
    actor: VerifiedActor,
    order: OrderAccessFacts,
  ): Promise<boolean>;
}
~~~

Policy có thể là quy tắc thuần trong application, hoặc gọi port đến permission service khi quyền cần dữ liệu ngoài. Không import JWT package hoặc framework principal vào interface này.

### 5.2. Use case kiểm tra actor và resource

~~~ts
// application/orders/get-order.ts
import type { VerifiedActor } from "../security/verified-actor";
import type { OrderAccessPolicy, OrderAccessFacts } from "./order-access-policy";

export interface OrderReader {
  findByIdInTenant(
    orderId: string,
    tenantId: string,
  ): Promise<OrderRecordForAccess | null>;
}

export type OrderDetails = Readonly<{
  id: string;
  total: string;
}>;

export type OrderRecordForAccess = Readonly<
  OrderAccessFacts & { details: OrderDetails }
>;

export type GetOrderResult =
  | Readonly<{ ok: true; order: OrderDetails }>
  | Readonly<{ ok: false; code: "NOT_FOUND" | "FORBIDDEN" }>;

export class GetOrder {
  constructor(
    private readonly orders: OrderReader,
    private readonly access: OrderAccessPolicy,
  ) {}

  async execute(input: {
    actor: VerifiedActor;
    orderId: string;
  }): Promise<GetOrderResult> {
    if (!input.actor.permissions.includes("orders:read")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    const facts = await this.orders.findByIdInTenant(
      input.orderId,
      input.actor.tenantId,
    );
    if (!facts) return { ok: false, code: "NOT_FOUND" };

    if (!await this.access.canRead(input.actor, facts)) {
      return { ok: false, code: "FORBIDDEN" };
    }

    return { ok: true, order: facts.details };
  }
}
~~~

Điểm quan trọng là `findByIdInTenant` nhận tenant đã xác minh. Query có tenant scope giảm nguy cơ truy cập chéo tenant ngay từ persistence adapter. Policy tiếp tục quyết định owner/visibility. Tùy API, resource không tồn tại và resource ngoài tenant có thể cùng trả `NOT_FOUND` để tránh enumeration.

### 5.3. Token scope không thay authorization theo resource

Scope `orders:read` thường nói client có capability gọi nhóm API. Nó chưa chắc cho biết caller được xem **mọi** order. Use case cần áp dụng rule như:

- Resource thuộc tenant nào?
- Actor có phải customer/owner của order không?
- Order có được chia sẻ trong tenant không?
- Permission đã bị thu hồi hoặc thay đổi chưa?
- Hành động có phụ thuộc trạng thái nghiệp vụ không?

Không coi claim role/scope là kết luận cuối cho mọi resource.

Permission trong token là snapshot tại thời điểm token được cấp và có thể cũ trước khi token hết hạn. Với thao tác nhạy cảm hoặc quyền cần thu hồi nhanh, application nên hỏi policy/permission port hoặc dùng token lifetime/revocation strategy phù hợp; không giả định claim luôn phản ánh quyền hiện tại.

## 6. Giữ chi tiết thư viện bảo mật ở adapter

Các framework có cách biểu diễn principal khác nhau. Hãy chuyển đổi tại adapter thành application contract.

| Framework/thư viện ngoài | Kiểu không nên đưa vào use case | Kiểu application nhận |
| --- | --- | --- |
| Express + Passport | `Request`, `req.user`, strategy object | `VerifiedActor` |
| ASP.NET Core | `ClaimsPrincipal`, `HttpContext`, `IIdentity` | `VerifiedActor` |
| Spring Security | `Authentication`, `SecurityContextHolder` | `VerifiedActor` |
| OAuth/OIDC SDK | token response, JWT claims object, SDK credential | `VerifiedActor` hoặc kết quả xác minh tối thiểu |
| Message broker | message headers, broker principal | actor/service context sau khi xác minh producer |

### 6.1. Adapter chuyển framework principal

~~~ts
// adapters/http/passport-actor-mapper.ts
import type { VerifiedActor } from "../../application/security/verified-actor";

type PassportPrincipal = {
  id?: unknown;
  tenant?: unknown;
  permissions?: unknown;
  authMethod?: unknown;
};

export function toVerifiedActor(
  principal: PassportPrincipal,
): VerifiedActor | null {
  if (typeof principal.id !== "string" || !principal.id ||
      principal.id.length > 200 ||
      typeof principal.tenant !== "string" || !principal.tenant ||
      principal.tenant.length > 128 ||
      !Array.isArray(principal.permissions) ||
      principal.permissions.length > 100 ||
      !principal.permissions.every(
        (p) => typeof p === "string" && p.length <= 128,
      )) {
    return null;
  }

  const method = principal.authMethod;
  if (method !== "PASSWORD" && method !== "MFA" && method !== "SERVICE") {
    return null;
  }

  return Object.freeze({
    subjectId: principal.id,
    tenantId: principal.tenant,
    permissions: Object.freeze([...principal.permissions]),
    authenticationMethod: method,
  });
}
~~~

Mapper này chỉ dùng sau khi Passport strategy đã xác thực request. Không nhận một object `principal` tùy ý từ body hoặc header rồi gọi mapper. Với framework khác, tạo mapper tương ứng ở outer adapter; application contract vẫn ổn định.

### 6.2. Composition root nối adapter với use case

~~~ts
const verifier = new JwtActorVerifier(
  jwtLibrary,
  config.auth.issuer,
  config.auth.audience,
);
const getOrder = new GetOrder(orderReader, orderAccessPolicy);

const httpController = new GetOrderController({
  verifier,
  useCase: getOrder,
});
~~~

Composition root biết concrete verifier và controller. `GetOrder` chỉ biết `VerifiedActor`, `OrderReader` (trả `OrderRecordForAccess`) và `OrderAccessPolicy`. Không truyền container/service locator vào use case để nó tự resolve security service.

## 7. Outbound token và credential của dịch vụ ngoài

Một use case có thể yêu cầu gửi hóa đơn tới đối tác hoặc gọi payment provider. Không nên mặc định chuyển tiếp access token của người dùng tới mọi API mà use case gọi.

### 7.1. Dùng credential theo đúng audience và principal

- **Service-to-service:** gateway dùng workload identity, client credentials hoặc credential do secret manager cấp.
- **Delegated access / on-behalf-of:** chỉ dùng khi nghiệp vụ thực sự cần đối tác hành động dưới quyền user; thực hiện token exchange theo issuer/audience/scope được cấu hình.
- **API key đối tác:** lưu và xoay trong secret manager; không đặt trong source code hoặc DTO.

Token có audience dành cho API A không tự hợp lệ ở API B. Forward token tùy tiện có thể mở rộng quyền, làm lộ credential hoặc khiến service nhận nhầm principal.

### 7.2. Gateway tự lấy credential

~~~ts
// application/billing/receipt-gateway.ts
export interface ReceiptGateway {
  submitReceipt(input: {
    orderId: string;
    totalMinorUnits: bigint;
    currency: string;
  }): Promise<void>;
}

// adapters/outbound/partner-receipt-gateway.ts
interface PartnerCredentialProvider {
  getAccessToken(): Promise<string>;
}

interface PartnerHttpClient {
  post(
    path: string,
    body: unknown,
    headers: Readonly<Record<string, string>>,
  ): Promise<void>;
}

export class PartnerReceiptGateway implements ReceiptGateway {
  constructor(
    private readonly credentials: PartnerCredentialProvider,
    private readonly http: PartnerHttpClient,
  ) {}

  async submitReceipt(input: {
    orderId: string;
    totalMinorUnits: bigint;
    currency: string;
  }): Promise<void> {
    const token = await this.credentials.getAccessToken();
    await this.http.post(
      "/receipts",
      {
        orderId: input.orderId,
        totalMinorUnits: input.totalMinorUnits.toString(),
        currency: input.currency,
      },
      { Authorization: "Bearer " + token },
    );
  }
}
~~~

Use case gọi `ReceiptGateway` bằng dữ liệu nghiệp vụ; gateway sở hữu HTTP client và token của đối tác. Nếu token provider lỗi, adapter trả lỗi dependency đã phân loại; use case không đọc secret hoặc tự refresh token.

### 7.3. Cache token an toàn

Nếu credential provider cache access token để tránh lấy token liên tục, cache cần:

- Key theo issuer, client identity, audience và scope; không dùng một token cho mọi đối tác.
- Refresh trước `expiresAt` một khoảng an toàn để tránh token hết hạn giữa request.
- Đồng bộ refresh đồng thời (single-flight) để tránh nhiều request cùng lấy token.
- Không cache quá thời gian hiệu lực và xử lý revoke/rotation theo contract.
- Không ghi token vào logs, metrics, exception, cache key hoặc tracing baggage.

Token cache là infrastructure state, không phải domain service hay application singleton chứa credential.

## 8. Secret, log và dữ liệu nhạy cảm

Access token, refresh token, client secret, private key, cookie session và API key đều là credential. Bảo vệ chúng theo vòng đời:

- Lấy secret từ secret manager/workload identity; tránh hard-code trong repository, image, config commit hoặc test fixture dùng chung.
- Cấp quyền tối thiểu cho process và từng integration; tách credential theo môi trường và service.
- Xoay/revoke khi lộ hoặc hết vòng đời; hỗ trợ key rotation không làm dừng toàn hệ thống.
- Không log Authorization header, Cookie, raw token, secret hoặc toàn bộ JWT claims.
- Redact dữ liệu nhạy cảm ở proxy, APM, exception reporter và HTTP client debug logging.
- Không đưa token vào URL/query string; URL dễ lọt vào browser history, access log và referrer.
- Không đưa token vào event payload, queue message hoặc audit record.

Audit log nên ghi **sự kiện và danh tính đã chuẩn hóa** (ví dụ actor ID, action, resource ID, kết quả, correlation ID) theo chính sách retention; không ghi credential để “dễ debug”.

### 8.1. Cookie và bearer token

Nếu browser dùng cookie session, cần cấu hình `Secure`, `HttpOnly`, `SameSite` phù hợp và có biện pháp CSRF theo threat model. Nếu dùng bearer token trong Authorization header, cần bảo vệ token khỏi XSS và storage không an toàn. CORS không thay authorization; ẩn nút trên UI cũng không bảo vệ endpoint.

Không có một lựa chọn storage phù hợp cho mọi ứng dụng. Hãy chọn theo loại client, threat model, OAuth/OIDC flow và khả năng kiểm soát XSS/CSRF.

## 9. Tenant, service identity và background job

### 9.1. Tenant phải đến từ context đã xác minh

Không dùng `tenantId` trong body để quyết định phạm vi query:

~~~ts
// Sai: caller có thể sửa tenantId.
await orders.findById(input.orderId, request.body.tenantId);
~~~

Dùng tenant từ actor do adapter tạo:

~~~ts
await orders.findByIdInTenant(
  input.orderId,
  input.actor.tenantId,
);
~~~

Database có thể bổ sung row-level security hoặc composite key/foreign key. Dù có RLS, application vẫn phải truyền đúng tenant scope; RLS là lớp phòng vệ bổ sung, không phải lý do bỏ authorization.

### 9.2. Không serialize user access token vào job

Request tạo một job chạy sau vài phút. Không đưa raw user token vào queue để worker sử dụng lại:

- Token có thể hết hạn trước lúc job chạy.
- Queue, retry log hoặc dead-letter queue có thể giữ credential lâu hơn dự kiến.
- Worker có thể có quyền rộng hơn hoặc khác audience so với user.

Thay vào đó, message lưu `jobId`, resource ID, tenant ID đã được kiểm tra theo contract, correlation ID và thông tin actor/audit cần thiết. Worker xác minh producer/message theo trust boundary của broker, rồi dùng **service identity** riêng và kiểm tra policy khi thực thi. Nếu nghiệp vụ cần quyền user tại thời điểm chạy, thiết kế delegated authorization/token exchange có expiry và revocation semantics rõ ràng; không tái sử dụng token thô một cách ngầm định.

## 10. Error mapping ở outer boundary

Application trả kết quả trung lập, presenter/controller chuyển sang protocol:

| Kết quả | HTTP thường dùng | Ghi chú |
| --- | ---: | --- |
| Không có credential hoặc token không hợp lệ | 401 | Có thể trả `WWW-Authenticate` phù hợp. |
| Actor hợp lệ nhưng không có quyền | 403 | Có thể dùng 404 nếu cần che sự tồn tại resource. |
| Resource không tồn tại trong tenant scope | 404 | Tránh xác nhận resource của tenant khác. |
| Verifier/introspection service tạm không khả dụng | 503 | `VERIFIER_UNAVAILABLE`; không hạ cấp thành anonymous hoặc accept token. |
| Lỗi nội bộ không dự kiến | 500 | Không trả chi tiết thư viện hoặc stack trace. |

Không trả cho caller thông tin như “signature key không tồn tại”, “issuer đúng nhưng audience sai” nếu điều đó giúp dò cấu hình. Telemetry nội bộ có thể phân loại lỗi, nhưng không ghi token hoặc secret.

## 11. Kiểm thử security boundary và use case

Không dùng một unit test giả verifier để kết luận thư viện JWT đã xác minh chữ ký đúng. Cần kiểm thử riêng adapter với thư viện/config thực tế và use case với actor đã được xác minh.

### 11.1. Security adapter tests

Kiểm thử các trường hợp:

- Không có Authorization header hoặc scheme không phải Bearer.
- Token hỏng định dạng, chữ ký sai hoặc hết hạn.
- Issuer/audience sai.
- Algorithm ngoài allowlist.
- Claim `sub`, tenant hoặc permission thiếu/sai kiểu.
- Token có `nbf` trong tương lai.
- Key rotation: token ký bằng key mới được chấp nhận sau khi key provider refresh; key cũ được xử lý theo policy.
- Introspection timeout/outage không biến thành authentication success.
- Response/log không chứa raw token hoặc full claims.

Integration test phải tạo token test bằng key test và xác minh bằng đúng thư viện/config được triển khai. Không dùng token production hoặc secret production trong test.

### 11.2. Application authorization tests

~~~ts
import { strict as assert } from "node:assert";
import { GetOrder } from "./get-order";
import type { VerifiedActor } from "../security/verified-actor";
import type { OrderAccessFacts } from "./order-access-policy";

let reads = 0;
const reader = {
  async findByIdInTenant(orderId: string, tenantId: string) {
    reads++;
    assert.equal(tenantId, "TENANT-A");
    return {
      tenantId,
      customerId: "CUSTOMER-A",
      visibility: "PRIVATE" as const,
      details: { id: orderId, total: "150000" },
    };
  },
};
const access = {
  async canRead(actor: VerifiedActor, order: OrderAccessFacts) {
    return actor.subjectId === order.customerId &&
      actor.tenantId === order.tenantId;
  },
};
const useCase = new GetOrder(reader, access);

const denied = await useCase.execute({
  actor: {
    subjectId: "CUSTOMER-B",
    tenantId: "TENANT-A",
    permissions: ["orders:read"],
    authenticationMethod: "MFA",
  },
  orderId: "ORDER-1",
});

assert.deepEqual(denied, { ok: false, code: "FORBIDDEN" });
assert.equal(reads, 1);

const allowed = await useCase.execute({
  actor: {
    subjectId: "CUSTOMER-A",
    tenantId: "TENANT-A",
    permissions: ["orders:read"],
    authenticationMethod: "MFA",
  },
  orderId: "ORDER-1",
});
assert.deepEqual(allowed, {
  ok: true,
  order: { id: "ORDER-1", total: "150000" },
});
assert.equal(reads, 2);
~~~

Test xác minh actor đã xác thực nhưng không phải owner bị từ chối. Bổ sung test permission thiếu, tenant khác, order không tồn tại và policy cho phép. Không cần dựng JWT library trong test use case; actor là input context đã được adapter xác minh.

### 11.3. Outbound credential tests

Dùng fake `PartnerCredentialProvider` và HTTP client để xác minh:

- Gateway lấy credential đúng integration.
- Header Authorization được gắn vào request đối tác.
- Payload không chứa raw user token hoặc secret.
- Token provider lỗi thì request không được gửi.
- Token refresh/cache tôn trọng expiry, audience và scope.
- Log khi HTTP lỗi không ghi Authorization header.

### 11.4. Architecture tests

Kiểm tra dependency graph/import rules:

- `domain/**` không import `jsonwebtoken`, OAuth SDK, `express`, ASP.NET/Spring types hoặc secret manager SDK.
- `application/**` không nhận raw token, request, cookie hay framework principal.
- Security adapter được phép import thư viện bảo mật và phụ thuộc application contract.
- Outbound gateway/credential provider thuộc infrastructure.
- Composition root là nơi nối concrete implementation.

Một bài test architecture có thể dùng dependency rule/linter của dự án hoặc script kiểm tra import. Điều quan trọng là kiểm tra **hướng phụ thuộc**, không chỉ tên folder.

## 12. Các anti-pattern và checklist review

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| Use case nhận raw JWT. | Application phải biết token format, key và issuer. | Security adapter xác minh, truyền `VerifiedActor`. |
| Decode token rồi tin claims. | Payload chưa được xác minh chữ ký/audience. | Dùng verifier có cấu hình rõ. |
| Use case import framework principal. | Business policy gắn với framework. | Mapper tại adapter. |
| Lưu token trong singleton/security context global. | Rò token/actor giữa request. | Credential chỉ sống ở adapter; actor truyền theo invocation. |
| Tin role/scope mà không kiểm tra resource. | Có thể truy cập chéo tenant hoặc order của người khác. | Authorization theo actor + resource trong use case. |
| Dùng tenant ID từ request body. | Caller tự chọn phạm vi dữ liệu. | Lấy tenant từ verified actor. |
| Forward user token tới mọi downstream. | Sai audience, quyền quá rộng và credential leakage. | Credential riêng hoặc on-behalf-of có chủ đích. |
| Ghi Authorization header vào log. | Lộ bearer credential. | Redaction ở app, proxy và APM. |
| Đưa raw token vào queue. | Token tồn tại lâu, dễ lọt vào retry/dead-letter. | Service identity và job context tối thiểu. |
| Xem introspection outage là token hợp lệ. | Fail-open khi hệ thống xác minh lỗi. | Fail closed và trả dependency failure. |

Checklist:

- [ ] Token chỉ được đọc/xử lý ở security adapter.
- [ ] Verifier kiểm tra signature, issuer, audience, expiry, algorithm và token purpose.
- [ ] Claim bắt buộc được kiểm tra runtime trước khi map.
- [ ] Opaque token introspection có timeout và xử lý outage an toàn.
- [ ] `VerifiedActor` chỉ chứa thông tin application cần.
- [ ] Raw token, secret, cookie và framework principal không xuất hiện trong domain/application contract.
- [ ] Actor/tenant được truyền tường minh theo invocation, không lưu global mutable state.
- [ ] Authorization kiểm tra cả permission và resource/tenant scope.
- [ ] Repository query được scope theo tenant đã xác minh.
- [ ] Downstream gateway dùng credential đúng audience và least privilege.
- [ ] User token chỉ được exchange/forward khi flow delegated access yêu cầu rõ.
- [ ] Token/secret được redacted khỏi logs, traces, exceptions và URLs.
- [ ] Background job không giữ raw user token; worker xác minh message và dùng service identity phù hợp.
- [ ] Authentication failure, authorization denial và dependency outage được phân loại riêng.
- [ ] Unit/integration tests bao phủ verifier, authorization, credential provider và import boundaries.

## Kết luận

Trong Clean Architecture, **token là credential ở ranh giới ngoài; security context là dữ liệu đã xác minh mà application cần để ra quyết định**. Security adapter dùng thư viện JWT/OAuth/framework để xác minh credential và ánh xạ thành `VerifiedActor`. Use case nhận actor qua input boundary, kiểm tra quyền và resource scope, rồi gọi domain behavior. Domain không giải mã token và không phụ thuộc security framework.

Khi gọi dịch vụ ngoài, gateway tự lấy credential phù hợp với audience và principal của integration. Secret và raw token không đi vào entity, DTO nghiệp vụ, queue hay log. Giữ ranh giới này giúp thay thư viện bảo mật, framework hoặc cơ chế xác thực mà không phải sửa chính sách nghiệp vụ; đồng thời làm authorization, tenant isolation và credential lifecycle dễ kiểm thử hơn.
