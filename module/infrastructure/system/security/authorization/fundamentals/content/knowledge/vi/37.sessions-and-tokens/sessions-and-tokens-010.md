# Không tin claim chưa xác minh

Một request có thể mang theo JWT, session cookie, header hoặc tham số chứa những thông tin như `sub` (người dùng), `role` (vai trò), `scope` (phạm vi), `tenant_id` (đơn vị thuê) và `exp` (hạn sử dụng). Những giá trị này thường được gọi là **claim**: lời khẳng định về một chủ thể hoặc một phiên. Claim chỉ trở thành dữ liệu đầu vào đáng tin cho hệ thống sau khi server xác minh đúng nguồn phát hành, tính toàn vẹn, mục đích sử dụng và trạng thái hiệu lực của nó.

Trong phân quyền, phải phân biệt hai bước:

- **Xác thực token/session:** Request có thực sự đại diện cho chủ thể được khai báo hay không?
- **Quyết định cấp quyền:** Chủ thể đã xác thực có được thực hiện **hành động cụ thể** trên **tài nguyên cụ thể**, trong **tenant và ngữ cảnh hiện tại** hay không?

Một JWT có chữ ký hợp lệ vẫn có thể chứa vai trò đã bị thu hồi, thuộc về tenant khác hoặc chỉ dành cho một API khác. Vì vậy, **giải mã claim không phải xác minh claim; xác minh claim cũng không tự động đồng nghĩa với cấp quyền**.

## 1. Hiểu ranh giới tin cậy của claim

JWT thường có ba phần dạng `header.payload.signature`, ngăn cách bằng dấu chấm. Phần payload được mã hóa Base64URL để truyền tải; **Base64URL không phải mã hóa bí mật và cũng không chứng minh tính xác thực**. Bất kỳ ai nhận token đều có thể đọc payload và tự tạo chuỗi payload mới. Chỉ kiểm tra chữ ký theo một chính sách khóa và thuật toán đáng tin mới phát hiện được việc sửa dữ liệu đã ký.

Ví dụ một payload trông có vẻ hợp lệ:

~~~json
{
  "iss": "https://id.example.test/",
  "sub": "user-42",
  "aud": "https://api.example.test",
  "exp": 1893456000,
  "role": "admin",
  "tenant_id": "tenant-a"
}
~~~

Chỉ nhìn JSON trên **không thể** kết luận người gọi là quản trị viên. Cần biết token có được nhà phát hành mà API tin cậy ký hay không, có dành cho API này không, còn hiệu lực không, và vai trò/tenant có còn phù hợp với chính sách truy cập hiện hành không.

| Nguồn dữ liệu | Mức độ tin cậy ban đầu | Cách sử dụng an toàn |
| --- | --- | --- |
| Body, query, header `X-User-Id`, `X-Role`, `X-Tenant-Id` | Do client kiểm soát | Chỉ coi là yêu cầu hoặc tham số tra cứu; xác minh trên server |
| Payload JWT được *decode* nhưng chưa kiểm chữ ký | Không đáng tin | Chỉ dùng cho chẩn đoán hạn chế; không dùng để xác thực hay phân quyền |
| Claim từ access token đã xác minh đầy đủ | Đã xác nhận nguồn phát hành, tính toàn vẹn và điều kiện token | Có thể dùng làm danh tính/phạm vi đầu vào đúng theo hợp đồng với issuer |
| Vai trò, membership, trạng thái tài khoản/tài nguyên từ kho dữ liệu có kiểm soát | Đáng tin theo độ mới và tính nhất quán của nguồn | Dùng để đánh giá chính sách RBAC, ABAC, quyền cấp đối tượng và tenant |
| Session ID tra cứu thành công trong kho phiên server | Xác thực được phiên theo chính sách hệ thống | Lấy danh tính từ phiên đã kiểm tra, rồi đánh giá quyền hiện hành |

**Nguyên tắc nguồn gốc:** Client được phép *nêu* `tenant_id` hay `resource_id` muốn truy cập; client không được tự *chứng nhận* rằng mình thuộc tenant đó hoặc sở hữu tài nguyên đó.

## 2. Tình huống lỗi: tin vào payload hoặc header do client gửi

Giả sử API đọc báo cáo dùng đoạn code sau:

~~~ts
// SAI: JWT decode chỉ đọc payload, không xác minh chữ ký.
const payload = decodeJwt(accessToken);
if (payload.role === "admin") {
  return exportReport(request.params.reportId);
}
~~~

Kẻ tấn công có thể sửa payload để đặt `role = "admin"` và chuyển token mới đến server. Nếu hệ thống chỉ decode, giá trị sửa sẽ được tin như dữ liệu xác thực.

Một biến thể khác không cần JWT:

~~~http
GET /tenants/tenant-b/reports/report-99
X-User-Id: user-42
X-Role: admin
X-Tenant-Id: tenant-b
~~~

Các header đó có thể được client tự điền. Ngay cả khi request đi qua gateway, backend chỉ được tin thông tin định danh từ gateway nếu có **ranh giới tin cậy được thực thi**: backend không nhận trực tiếp header giả mạo từ bên ngoài, gateway loại bỏ header do client tự đặt trước khi thêm danh tính và kênh nội bộ được xác thực/bảo vệ. Nếu không có các bảo đảm ấy, backend phải tự kiểm token và quyền.

Một tình huống khó nhận ra hơn: JWT thật, còn hạn, chữ ký hợp lệ, có `role: "manager"`. Sau khi token phát hành, quản trị viên đã thu hồi vai trò hoặc xóa membership tenant. Nếu API coi claim cũ là quyền có hiệu lực vĩnh viễn, người dùng vẫn đọc được dữ liệu không còn được phép truy cập.

## 3. Chuỗi kiểm tra từ request đến quyết định cấp quyền

~~~mermaid
flowchart TD
    A["Request: Bearer token / session cookie"] --> B["Trích xuất credential<br/>đầu vào chưa đáng tin"]
    B --> C{"Token hoặc phiên<br/>được xác minh?"}
    C -->|Không| D["401 Unauthorized"]
    C -->|Có| E["Principal được xác thực<br/>issuer + subject + phiên"]
    E --> F["Tra membership, vai trò hiện hành<br/>và tài nguyên theo tenant"]
    F --> G{"Policy cho phép<br/>action trên resource?"}
    G -->|Không| H["403 Forbidden<br/>hoặc 404 theo chính sách"]
    G -->|Có| I["Thực hiện thao tác"]
~~~

Ba câu hỏi phải được trả lời theo thứ tự:

1. **Ai bảo đảm claim này?** Chữ ký JWT hoặc session server có hợp lệ và thuộc nguồn được tin cậy hay không?
2. **Claim có phù hợp request này?** Issuer, audience, loại token, thời gian hiệu lực và các ràng buộc khác có đúng với API không?
3. **Chủ thể hiện được làm gì?** Có membership đang hoạt động, role/scope đúng, tài nguyên thuộc đúng tenant, và các điều kiện ABAC như người sở hữu, trạng thái tài liệu, thời gian hay quy trình phê duyệt có được thỏa mãn không?

Hai câu đầu tạo *authenticated principal* (danh tính đã xác thực). Câu thứ ba mới tạo *authorization decision* (quyết định cấp quyền).

## 4. Kiểm tra access token JWT trên server

Server phải dùng thư viện xác minh JWT được duy trì và cấu hình theo hợp đồng với identity provider/authorization server. Một quy trình hợp lý gồm:

1. **Lấy token từ nguồn quy định.** Với API dùng Bearer token, phân tích header `Authorization: Bearer ...` chặt chẽ; không âm thầm lấy credential từ vị trí khác khi ứng dụng không hỗ trợ. Không ghi token nguyên văn vào log.
2. **Xác định issuer và tập khóa tin cậy từ cấu hình server.** Chỉ chấp nhận nhà phát hành đã được phê duyệt. JWKS endpoint phải cấu hình hoặc discovery từ issuer được kiểm soát; không tải khóa từ `jku`/`x5u` do header token tự chỉ định.
3. **Xác minh chữ ký bằng thuật toán được cho phép.** Ghim danh sách thuật toán tương thích với issuer (ví dụ `RS256`); từ chối `alg: none` và thuật toán ngoài danh sách. `kid` chỉ hỗ trợ chọn *khóa trong nguồn đã tin*, không tự biến một nguồn khóa mới thành đáng tin.
4. **Kiểm tra các claim chuẩn.** `iss` phải đúng issuer; `aud` phải bao gồm API nhận token; `exp` bắt buộc theo profile và chưa hết hạn; `nbf` (nếu có) chưa nằm trong tương lai vượt ngưỡng cho phép; `iat` và tuổi token được kiểm khi profile yêu cầu. Dung sai lệch đồng hồ chỉ nên nhỏ và có lý do.
5. **Kiểm tra loại token và ràng buộc ứng dụng.** Phân biệt *access token* với *ID token* và *refresh token*. Nếu profile dùng `typ: at+jwt`, kiểm tra đúng giá trị này. Kiểm thêm client/subject, scope, tenant hoặc token binding khi thiết kế yêu cầu.
6. **Kiểm tra tình trạng phiên/quyền khi cần.** Chữ ký không tự phản ánh việc logout, thu hồi token, khóa tài khoản, xóa tenant membership hoặc thay đổi role sau lúc phát hành. Dùng thời hạn access token ngắn kết hợp kiểm trạng thái server, phiên bản quyền, danh sách thu hồi `jti` hoặc introspection phù hợp với rủi ro.

Một token do đúng issuer ký nhưng có `aud` dành cho dịch vụ khác vẫn phải bị từ chối. Tương tự, **ID token dùng để cho client biết người dùng đã đăng nhập**, không được dùng như access token để gọi API, trừ khi giao thức/thiết kế cụ thể xác định rõ một cơ chế riêng tương đương.

### Ví dụ TypeScript: tạo principal từ JWT đã kiểm tra

Ví dụ sau giả định authorization server phát hành **JWT access token theo profile có `typ: at+jwt`**, ký bằng `RS256`, bắt buộc có `sub` và `exp`. Địa chỉ issuer, JWKS và audience là cấu hình server minh họa; triển khai thực tế phải lấy giá trị đáng tin từ môi trường vận hành.

~~~ts
import { createRemoteJWKSet, jwtVerify } from "jose";

const ISSUER = "https://id.example.test/";
const AUDIENCE = "https://api.example.test";
const JWKS = createRemoteJWKSet(
  new URL("https://id.example.test/.well-known/jwks.json")
);

type Principal = {
  subject: string;
  issuer: string;
  tokenId?: string;
};

class UnauthenticatedError extends Error {}

export async function authenticateAccessToken(
  authorization: string | undefined
): Promise<Principal> {
  const match = /^Bearer\s+(\S+)$/i.exec(authorization ?? "");
  if (!match) throw new UnauthenticatedError("Missing Bearer token");

  // jwtVerify xác minh chữ ký cùng iss, aud, exp/nbf khi có.
  // Chỉ chấp nhận key thuộc JWKS đã cấu hình và thuật toán RS256.
  const { payload, protectedHeader } = await jwtVerify(match[1], JWKS, {
    issuer: ISSUER,
    audience: AUDIENCE,
    algorithms: ["RS256"],
    clockTolerance: "5s",
  });

  if (protectedHeader.typ !== "at+jwt") {
    throw new UnauthenticatedError("Unexpected token type");
  }
  if (
    typeof payload.sub !== "string" ||
    payload.sub.length === 0 ||
    typeof payload.exp !== "number"
  ) {
    throw new UnauthenticatedError("Missing required claims");
  }

  return {
    subject: payload.sub,
    issuer: ISSUER,
    tokenId: typeof payload.jti === "string" ? payload.jti : undefined,
  };
}
~~~

Điểm cần hiểu trong ví dụ:

- Hàm `jwtVerify` là chốt xác thực; việc đọc payload trước đó bằng `decodeJwt` hoặc tự tách chuỗi là **không đủ**. Nếu chữ ký, issuer, audience, thuật toán hoặc các điều kiện thời gian đã có trong JWT không đạt, thư viện ném lỗi.
- `exp` được kiểm tra thời gian khi có; code còn **bắt buộc** claim này phải tồn tại theo profile. Kiểm tra `typ` dựa trên hợp đồng token mà ví dụ giả định; một issuer không sử dụng profile đó cần cấu hình kiểm tra loại token tương ứng, không tùy tiện bỏ qua việc phân biệt ID/access token.
- Lỗi xác minh được xử lý ở tầng HTTP thành **401** với thông báo an toàn; không trả JWT, chi tiết chữ ký hay thông tin nội bộ ra client. Khả năng truy cập JWKS cần được quản lý bằng cache, xoay khóa và chính sách fail closed.
- `Principal` chỉ chứa danh tính đã xác thực. Code cố ý **chưa** gán quyền quản trị hay tenant từ payload. Nếu có nhiều issuer, phải định danh chủ thể bằng cặp `(iss, sub)` phù hợp, vì `sub` có thể trùng giữa các issuer.

### Từ principal đến quyền trên tài nguyên

Giả sử người dùng muốn đọc `report-99` trong `tenant-b`. Tenant lấy từ URL vẫn là đầu vào do client chọn. Server phải kiểm tra người dùng có membership hiệu lực trong tenant ấy, báo cáo đúng thuộc tenant ấy, và chính sách cho phép đọc.

~~~ts
// Giả mã tầng service: memberships, reports, policy là các
// service/repository nội bộ đã được triển khai và kiểm soát truy cập.
async function canReadReport(
  principal: Principal,
  requestedTenantId: string,
  reportId: string
): Promise<boolean> {
  const membership = await memberships.findActive({
    issuer: principal.issuer,
    subject: principal.subject,
    tenantId: requestedTenantId,
  });
  if (!membership) return false;

  const report = await reports.findByIdAndTenant({
    id: reportId,
    tenantId: requestedTenantId,
  });
  if (!report) return false;

  return policy.allows({
    actor: { subject: principal.subject, roles: membership.roles },
    action: "report:read",
    resource: report,
    context: { tenantId: requestedTenantId },
  });
}
~~~

Thực tế, các truy vấn và thao tác đọc/ghi phải luôn được **ràng buộc tenant ở server**. Việc giao diện đã ẩn nút hoặc access token mang `tenant_id` không thay thế kiểm tra cấp đối tượng. Một người có thể là admin của `tenant-a` nhưng hoàn toàn không có quyền với `tenant-b`. Khi quyền yêu cầu tính tức thời, đọc membership/policy từ nguồn hiện hành hoặc dùng cache có giới hạn và cơ chế vô hiệu hóa phù hợp. Với tác vụ ghi có cạnh tranh, cần đánh giá quyền gần thời điểm cập nhật và bảo đảm điều kiện tenant được áp dụng ngay tại truy vấn cập nhật.

## 5. JWT hợp lệ nhưng claim vẫn chưa đủ để cấp quyền

Có ít nhất bốn mức độ đúng khác nhau:

| Tình huống | Kết luận |
| --- | --- |
| Payload tự khai `role: admin`, chữ ký sai | Từ chối xác thực: không có principal đáng tin |
| Chữ ký đúng nhưng `aud` dành cho API khác, token đã hết hạn hoặc sai issuer | Từ chối xác thực: token không hợp lệ cho request hiện tại |
| Token hợp lệ có `role: manager` nhưng role đã bị thu hồi | Chỉ biết issuer từng khẳng định role; phải áp dụng chính sách độ mới/thu hồi trước khi cấp quyền |
| Token và membership hợp lệ nhưng báo cáo thuộc tenant khác | Từ chối phân quyền trên tài nguyên cụ thể |
| Token, membership, tài nguyên và điều kiện policy đều hợp lệ | Cho phép đúng hành động được yêu cầu |

**RBAC** dùng vai trò đã được hệ thống công nhận (ví dụ `reviewer`, `admin`); **ABAC** bổ sung thuộc tính như trạng thái tài liệu, bộ phận, người sở hữu hay thời điểm. Quyền cấp đối tượng kiểm tra quan hệ giữa chủ thể và bản ghi. Cả ba phải được đánh giá trong **tenant và ngữ cảnh hiện tại**. Nếu role/scope trong token được ứng dụng chấp nhận như nguồn quyền, cần một hợp đồng rõ ràng về người phát hành, quyền nào token đại diện, độ trễ thu hồi và thời gian sống tối đa; không mặc định mọi claim đã ký là quyền đủ để truy cập mọi tài nguyên.

Kể cả token hoàn toàn hợp lệ cũng có thể bị đánh cắp. Việc xác minh chữ ký không chứng minh người gửi request đang nắm giữ thiết bị của người dùng; Bearer token được dùng bởi bất kỳ bên nào sở hữu nó. HTTPS, bảo vệ kho token, TTL hợp lý, thu hồi và cơ chế ràng buộc người nắm giữ token khi cần là các lớp bảo vệ bổ sung.

## 6. Session cookie và opaque token cũng theo nguyên tắc này

Không phải credential nào cũng là JWT:

- **Server-side session:** Cookie thường chứa session ID ngẫu nhiên. Server tra cứu session ID trong kho phiên, kiểm tra hạn, thu hồi, trạng thái người dùng và các điều kiện cần thiết. Không coi ID tự gửi hoặc cookie JSON chưa xác thực là bằng chứng quyền.
- **Signed/encrypted cookie:** Nếu cookie mang dữ liệu trạng thái, server phải xác thực MAC/chữ ký hoặc cơ chế mã hóa có xác thực, kiểm thời hạn và chính sách xoay khóa. Mã hóa đơn thuần không thay thế yêu cầu xác thực tính toàn vẹn. Giá trị trạng thái có thể cũ dù chữ ký hợp lệ.
- **Opaque access token:** API không đọc claim từ chuỗi token. API xác minh qua authorization server/introspection endpoint đáng tin, hoặc session/token store nội bộ; kiểm tra `active`, issuer/client/audience/scope và thời hạn theo giao thức. Kết quả introspection vẫn cần đi qua quyết định quyền trên tài nguyên.

Với ứng dụng dùng cookie trình duyệt, còn phải thiết lập `Secure`, `HttpOnly`, `SameSite` phù hợp và phòng chống CSRF cho request thay đổi trạng thái. Các thuộc tính cookie giúp giảm rủi ro ở trình duyệt nhưng **không thay thế** xác minh phiên và phân quyền server-side.

## 7. Lỗi triển khai thường gặp và cách sửa

| Sai lầm | Rủi ro | Cách sửa |
| --- | --- | --- |
| `JSON.parse` payload JWT rồi đọc `isAdmin` | Client tự sửa claim | Bắt buộc xác minh JWT trước khi tạo principal |
| Chỉ kiểm chữ ký, bỏ `iss`/`aud`/loại token | Dùng token từ nguồn khác hoặc nhầm ID token thành access token | Cấu hình issuer, audience, algorithm và profile token cố định |
| Chấp nhận `alg` hoặc URL JWKS do token đề xuất | Nhầm thuật toán hoặc lấy khóa không đáng tin | Danh sách thuật toán và nguồn khóa nằm trong cấu hình server |
| Dùng `tenant_id` từ URL/header làm bằng chứng membership | Truy cập chéo tenant (IDOR/BOLA) | Kiểm membership và truy vấn tài nguyên theo tenant |
| Coi vai trò trong JWT là luôn hiện hành | Tiếp tục có quyền sau thu hồi | Chính sách TTL, kiểm quyền hiện hành, introspection/revocation hoặc version phù hợp |
| Chỉ khóa nút trên frontend | Gọi API trực tiếp vượt quyền | Kiểm policy ở server trên mọi đường truy cập |
| Gateway thêm `X-User` nhưng backend vẫn nhận header từ Internet | Giả mạo danh tính trong header | Chặn truy cập trực tiếp, loại header client, bảo vệ kênh gateway-backend |
| Khi JWKS hoặc kho phiên lỗi thì bỏ qua xác minh | Fail open và vượt kiểm soát | Từ chối request hoặc trả lỗi tạm thời, giám sát sự cố |
| Ghi access token/refresh token vào log | Rò rỉ credential có thể tái sử dụng | Ghi mã lỗi, request ID và metadata an toàn, không ghi token thô |

## 8. Kiểm thử: hãy cố tình đưa claim sai

Các tình huống dưới đây là test bắt buộc cho một endpoint yêu cầu đăng nhập và phân quyền theo tenant:

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Không có token, token bị sửa payload, token sai chữ ký hoặc `alg: none` | **401** |
| Token hết hạn, chưa đến `nbf`, sai issuer hoặc sai audience | **401** |
| ID token/refresh token được gửi vào endpoint chỉ chấp nhận access token | **401** |
| Access token hợp lệ nhưng chủ thể đã bị vô hiệu hóa, phiên/token bị thu hồi theo chính sách | Từ chối; thường **401** tùy hợp đồng xác thực |
| Token hợp lệ, user không còn membership tenant | **403** hoặc **404** theo chính sách chống lộ thông tin |
| User là admin của tenant A nhưng gọi báo cáo tenant B | **403/404**, không trả dữ liệu B |
| User có quyền đọc báo cáo nhưng gọi hành động xóa | **403** |
| Client tự thêm `X-Role: admin` hoặc đổi `tenant_id` | Không thay đổi kết quả kiểm tra server |
| User có membership, tài nguyên cùng tenant và policy cho phép hành động | Thành công, đúng phạm vi dữ liệu |

Cần kiểm cả HTTP endpoint, job nền, GraphQL resolver, export, search và các đường truy cập đến cùng một tài nguyên. Đặc biệt kiểm trường hợp role/tenant thay đổi giữa hai request, cache quyền chưa hết hạn, khóa ký xoay vòng, cũng như hệ thống không truy cập được issuer/JWKS. Giá trị trả về không được làm lộ tài nguyên xuyên tenant, kể cả thông qua thông báo lỗi chi tiết.

## 9. Bài tập áp dụng

**Tình huống:** Token có chữ ký hợp lệ, `sub = user-42`, `role = editor`, `tenant_id = tenant-a`, `exp` còn hiệu lực. Client gọi `PATCH /tenants/tenant-b/documents/doc-7` và gửi thêm `X-Role: admin`. Trong cơ sở dữ liệu, `user-42` chỉ là editor của tenant A; `doc-7` thuộc tenant B.

1. Server có được lấy `X-Role` để cho phép cập nhật không?
2. Việc token hợp lệ có đủ để cập nhật `doc-7` không?
3. Tối thiểu server phải kiểm tra những dữ liệu nào?

**Đáp án gợi ý:** (1) Không, header do client tự đặt không chứng minh vai trò. (2) Không, token chỉ giúp xác thực danh tính và những claim thuộc hợp đồng issuer. (3) Xác minh credential, xác định principal; kiểm tra membership của principal trong tenant B; truy vấn tài liệu theo `id + tenant B`; kiểm quyền `document:update` và các điều kiện ABAC hiện hành. Do thiếu membership tenant B, request phải bị từ chối trước khi cập nhật.

**Quy tắc dùng khi review code:** Mọi đường đi từ `claim` đến `allow` phải trả lời được: *claim đến từ nguồn nào, đã được xác minh ra sao, phù hợp với API nào, còn mới đến đâu, và policy nào xác nhận quyền trên đúng tài nguyên/tenant?* Nếu còn mắt xích chưa được chứng minh, chưa được cấp quyền.
