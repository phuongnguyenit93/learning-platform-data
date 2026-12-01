# Trusted internal API

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **Trusted internal API** theo kiến trúc phòng chống injection: một API nội bộ có **danh tính gọi được xác thực, giao diện có hợp đồng chặt, kiểm quyền theo hành động/tài nguyên và dữ liệu không được nâng thành cú pháp thực thi**. “Internal” là nơi triển khai, **không phải một mức độ tin cậy tự động**.
- Phân biệt **workload identity** (service nào đang gọi), **end-user principal** (yêu cầu gốc của ai), **resource authorization** (được thao tác đối tượng nào) và **runtime capabilities** (DB role, OS process, tool credentials đang làm được gì).
- Thiết kế **fixed business operations**, DTO/JSON Schema có kiểu, enum/allowlist cho cấu trúc động, parameter binding và data-only rendering thay cho những endpoint dạng `runSQL`, `execCommand`, `renderTemplateSource` hoặc `invokeAnyTool`.
- Áp dụng mTLS/OAuth2-style workload credentials hoặc cơ chế tương đương **mà không nhầm xác thực transport với ủy quyền nghiệp vụ**; nhận diện nguy cơ giả mạo các header về danh tính, token forwarding, confused deputy và cross-tenant escalation.
- Bảo vệ đường đi SQL/NoSQL, OS command, LDAP/XPath, template, XSS/DOM, deserialization, GraphQL và prompt-injection/tool executor khi hệ thống chia thành nhiều dịch vụ.
- Đánh giá trust boundary tại gateway, service mesh, queue, worker, database, cache và tool integrations; quản lý deadlines, idempotency, retry, privilege separation, resource budgets và failure/error mapping.
- Viết unit, integration, API contract và security tests với hai service principals, nhiều tenants và dữ liệu thử vô hại để xác minh **không query/command injection, không vượt quyền và không có side effects ngoài ý định**.
- Review API surface bằng checklist: loại bỏ generic interpreter endpoints, chỉ cấp các capabilities tối thiểu, không log raw data nhạy cảm và kiểm tra được ranh giới quyền từ ingress đến sink.

Bài thuộc chương **Architecture**, module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Phạm vi module là hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection và kỹ thuật tham số hóa, output encoding, kiểm thử/phòng vệ theo ngữ cảnh. Chủ đề này nghiên cứu cách xây **API nội bộ làm ranh giới năng lực đáng kiểm chứng**, không phải tuyên bố mọi dữ liệu trong mạng nội bộ đều tin cậy. `SPECIAL_NOTE` được cung cấp rỗng, không có yêu cầu bổ sung.

## 1. Tình huống mở đầu: “API chỉ dùng nội bộ” có đủ an toàn?

Giả sử web service gọi report service:

~~~http
POST /internal/reports/run
Content-Type: application/json

{
  "query": "SELECT * FROM reports WHERE tenant_id = '...'"
}
~~~

Đội phát triển có thể nghĩ: report service nằm trong VPC, không công khai internet, nên nhận chuỗi SQL tùy ý là được. Nhưng web service lại nhận yêu cầu từ user, còn background jobs, support tools, log exports, webhook handlers và agent tools có thể gọi API này.

Nếu một input hoặc một service bị chiếm quyền làm xuất hiện một SQL string ngoài dự kiến, report service sẽ **thực thi nó bằng database credential của chính mình**. “Chỉ internal” không ngăn việc chuyển dữ liệu thiếu tin cậy thành cú pháp ở database interpreter.

Thay vì nhận câu lệnh, report service nên công khai **một nghiệp vụ**:

~~~http
POST /internal/reports/preview
Content-Type: application/json

{
  "reportId": "r_205",
  "format": "SUMMARY",
  "includeCharts": false
}
~~~

Service nhận verified caller identity, xác định end-user/resource scope, kiểm quyền `REPORT_PREVIEW`, rồi gọi repository bằng **query cố định và bound parameters**. Nó không chấp nhận `sql`, `templateSource`, `filesystemPath` hay một chuỗi diễn giải tùy ý.

## 2. Định nghĩa “trusted” theo bất biến kiểm được

Một internal API đáng tin có thể được mô tả bằng những bất biến:

1. **Caller identity được xác minh:** bên gọi không thể tự nhận tên service khác qua header tùy ý.
2. **Purpose/operation được giới hạn:** API cung cấp hành động nghiệp vụ cụ thể, không cấp generic executor.
3. **Input schema rõ ràng:** types, enums, sizes, defaults, unknown fields, encoding được định nghĩa.
4. **Authorization ở resource boundary:** mỗi action được phép với principal, tenant/resource và trạng thái hiện tại.
5. **Data/syntax separation:** values không trở thành SQL, NoSQL operators, shell, template, XPath/LDAP, HTML hoặc tool commands ngoài contract.
6. **Capability được giới hạn:** implementation chỉ có DB/file/network/secret privileges cần thiết.
7. **Side effects có kiểm soát:** transaction, idempotency, retries, timeout và audit không để một request thay đổi nhiều hơn contract.
8. **Output/error được cấu trúc:** không phản chiếu raw exception, secrets hoặc nội dung nhạy cảm.
9. **Có tests và telemetry thích hợp:** chứng minh hành vi ở đúng gateway/service/DB/tool boundary, không chỉ unit test mock.

Một API nội bộ **không mặc nhiên tin mọi bytes** chỉ vì người gọi có certificate hợp lệ. Mọi string, JSON object, document, file path và tool result vẫn phải xử lý theo ý nghĩa và authority đã cho phép.

## 3. Ba ranh giới: network, identity, semantics

~~~mermaid
flowchart LR
  USER["User / external integration"] --> EDGE["Edge API: authn + validation"]
  EDGE --> SVC["Internal service: workload authn"]
  SVC --> POLICY["End-user/resource/action authorization"]
  POLICY --> OP["Typed business operation"]
  OP --> DATA["Repository / renderer / tool adapter"]
  DATA --> SINK["DB / filesystem / template / external API"]
  SVC -. "Network membership không chứng minh business authority" .-> POLICY
  EDGE -. "Không truyền raw query/command thành API quyền cao" .-> SINK
~~~

**Network boundary** xác định điều kiện kết nối (ingress rules, TLS, routing). **Identity boundary** xác định ai/ứng dụng nào gửi yêu cầu, credential có đúng audience/scope không. **Semantic/capability boundary** xác định hành động nào được phép tác động lên dữ liệu nào.

Nếu chỉ có private IP nhưng endpoint nhận arbitrary SQL thì ranh giới semantics yếu. Nếu có mTLS nhưng service dùng admin role để truy cập mọi tenant mà không kiểm user scope, ranh giới authorization yếu. Nếu có DTO và authz nhưng worker chạy shell từ một trường `filename`, ranh giới data/syntax vẫn yếu.

## 4. “Internal” khác “trusted”

Các nguồn bên trong có thể vẫn không tin cậy về nội dung:

- Service A truyền lại dữ liệu user hoặc field lấy từ một email.
- Database chứa tên, ghi chú, nội dung Markdown do khách hàng nhập.
- Queue có message từ các producers ở nhiều trust levels.
- Search index hoặc cache chứa dữ liệu được nhập từ internet.
- Monitoring event/ticket hỗ trợ có nội dung tự do.
- LLM agent đọc web/document/tool response và đề xuất action.
- Một internal service có thể bị lỗi logic, bị compromise hoặc bị cấu hình sai.
- Gateway/proxy có thể giữ nguyên headers do client tự gửi nếu chưa làm sạch.

**Workload đáng tin để gọi một số API không làm payload của nó trở thành code đáng tin.** Tin cậy phải gắn với **identity, operation, resource và dữ liệu cụ thể**, không gắn với toàn bộ mạng.

## 5. Capability API thay vì generic interpreter API

| Generic endpoint dễ rủi ro | API nghiệp vụ nên ưu tiên | Lợi ích |
| --- | --- | --- |
| `POST /runSql {sql}` | `GET /orders/{id}` hoặc `POST /orders/search` | Query structure được code quản lý |
| `POST /runCommand {command}` | `POST /images/{id}/thumbnail` | Executable/options cố định |
| `POST /render {source}` | `POST /receipts/{id}/preview` | Template ID được registry kiểm |
| `POST /invoke {class,method,args}` | `POST /exports` với DTO được duyệt | Không cho raw dynamic invocation |
| `POST /search {mongoFilter}` | `POST /search` với filter schema/enum | Không đưa raw operators xuống DB |
| `POST /file {path}` | `GET /files/{opaqueId}` | Storage scope/ownership |
| `POST /tool {name,params}` | `POST /reports/{id}/share` qua policy gate | Action/resource authorization |
| `POST /evaluate {expression}` | `POST /formula/calculate` với DSL hạn chế | Syntax/cost được kiểm soát |

Không phải mỗi hệ thống cần một URL cho từng thao tác; vấn đề là **hợp đồng không trao quyền viết ngôn ngữ thực thi cho người gọi**. Một API chỉ có hai actions nhưng thực thi dưới quyền admin vẫn cần kiểm resource scope.

## 6. Danh tính service và danh tính user không giống nhau

Một luồng thường thấy:

~~~text
User A
  └─> Web API (workload: frontend-api)
        └─> Report API (workload: report-service)
              └─> DB (role: report_app)
~~~

Có ít nhất ba identity:

- **User principal:** `user_A` của tenant A, có quyền xem/export những reports nhất định.
- **Caller workload:** `frontend-api`, được phép gọi một số endpoints report service.
- **Runtime principal:** DB role `report_app`, có grants đủ cho repository thực hiện công việc.

Nếu report service thấy `frontend-api` được mTLS xác thực, nó vẫn cần biết **user nào yêu cầu báo cáo nào** và kiểm quyền. Nếu DB role đọc mọi tenant, chỉ kiểm “request đến từ frontend-api” là chưa đủ.

Với service-to-service workload không thay mặt user (cron/system job), cần **system principal** và action scope riêng; không giả lập `user=admin` bằng string tự khai.

## 7. End-user context được truyền như thế nào?

Có một số lựa chọn tùy hạ tầng và threat model:

- **Token delegation/OAuth-style on-behalf-of:** downstream xác minh signed token với issuer, audience, expiry, scopes và user identity phù hợp.
- **Gateway-signed identity context:** boundary tin cậy tạo assertion, downstream xác minh signature/provenance và audience/expiry.
- **Service-specific authenticated call + resource lookup:** downstream xác minh workload và dùng approved user/resource context để tra cứu quyền.
- **Scoped capability token:** chứng thực một hành động cụ thể trên resource cụ thể, ngắn hạn, có audience và chống replay nếu cần.

Không nên chỉ nhận:

~~~http
X-User-Id: user_admin
X-Tenant-Id: tenant_B
X-Is-Admin: true
~~~

và xem đó là authority. Headers do client hoặc service trung gian không đáng tin có thể được sửa. Nếu kiến trúc dùng trusted forwarded headers, gateway phải **strip/overwrite mọi header do caller tự gửi cùng tên**, hạn chế đường bypass gateway và downstream phải chỉ nhận từ source được xác thực.

**Workload authentication và user authorization là hai bước khác nhau**, không tự thay thế nhau.

## 8. Xác thực service: mTLS không giải quyết mọi vấn đề

mTLS có thể xác nhận phía client và server dựa trên chứng chỉ trong trust domain. Service mesh hoặc gateway có thể map certificate/service identity thành policy.

Review:

1. Certificate identity có gắn đúng workload/service account và namespace không?
2. Có kiểm server identity/audience, không chỉ “kết nối được bằng TLS”?
3. Có cơ chế issuance, expiry, rotation và revocation?
4. Ingress có bắt buộc mTLS trên mọi route, kể cả debug/admin port?
5. Có thể bypass sidecar/proxy và gọi trực tiếp ứng dụng mà không có xác minh tương đương không?
6. Endpoint có chỉ cho đúng caller services, không “mọi service trong mesh”?
7. Có kiểm quyền theo **operation** và **resource** sau transport authentication?
8. Logs/traces có làm lộ certificates hoặc bearer tokens không?

mTLS chứng minh **một workload identity**, không chứng minh người dùng cuối được phép gọi `DELETE` trên resource X. Một process hợp lệ nhưng bị lỗi cũng có thể gửi payload trái schema.

## 9. JWT/token dành cho API nội bộ: scope đúng và chống nhầm audience

Nếu dùng signed access token, downstream cần kiểm theo thư viện/issuer thật:

- Chữ ký/algorithm được chấp nhận và key được tin cậy.
- `iss` là issuer dự kiến.
- `aud` là **chính service/API đích**, không token dành cho dịch vụ khác.
- `exp`, `nbf` và giới hạn clock skew phù hợp.
- Các scopes/roles gắn với action cụ thể; không suy chung từ một claim tự do.
- Subject/principal nào đang được xác thực: workload, user hay capability?
- Resource/tenant binding được xử lý đúng, không tin raw `tenant_id` claim từ nguồn chưa xác minh.
- Không forward token có quyền rộng vào tool/renderer không cần thiết.
- Không ghi raw bearer token vào exception/log/trace.

Một token được xác minh chữ ký **vẫn có thể có scope quá rộng** cho operation hiện tại. Tách claims dành cho authentication, delegation và authorization; khi quyền tài nguyên thay đổi nhanh, có thể cần lookup/revalidation tại thời điểm action.

## 10. API contract: từ JSON bytes đến DTO có kiểu

Ví dụ request tìm đơn hàng:

~~~json
{
  "status": "PAID",
  "sort": "NEWEST",
  "limit": 20
}
~~~

Một contract có thể yêu cầu:

- `status` thuộc enum `DRAFT`, `PAID`.
- `sort` thuộc `NEWEST`, `TOTAL_ASC`, `TOTAL_DESC`.
- `limit` là integer trong khoảng 1–100.
- Không chấp nhận unknown keys hoặc xử lý theo compatibility policy rõ.
- Không chấp nhận nested object/array nơi cần string.
- Nội dung tối đa, depth và số lượng filters được giới hạn.
- Principal/resource context đến từ authentication, **không phải body**.

Ví dụ JSON Schema dạng rút gọn:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "status": {
      "type": "string",
      "enum": ["DRAFT", "PAID"]
    },
    "sort": {
      "type": "string",
      "enum": ["NEWEST", "TOTAL_ASC", "TOTAL_DESC"]
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    }
  },
  "required": ["sort", "limit"]
}
~~~

Schema validator phải được chạy **ở runtime** trên JSON đã parse, không chỉ dựa vào TypeScript types. Nó không tự cho phép đọc bất kỳ tenant nào; authorization được áp ở service/repository.

## 11. TypeScript: tạo DTO mới thay vì spread raw object

Một pattern nguy hiểm:

~~~ts
// KHÔNG NÊN: raw body có thể mang tenantId, role, isAdmin...
const record = await db.invoice.create({
  data: {...req.body}
});
~~~

Hướng đúng là tạo server-owned object:

~~~ts
type NewReportBody = {
  title: string;
  format: "SUMMARY" | "DETAIL";
};

function createReportRecord(
  principal: Principal,
  body: NewReportBody
) {
  return {
    title: body.title,
    format: body.format,
    tenantId: principal.tenantId,
    ownerId: principal.userId,
    status: "DRAFT" as const
  };
}
~~~

`NewReportBody` cần được validate thực bằng parser/schema trước khi gọi hàm; `Principal` lấy từ trusted authentication context. Việc tạo object mới ngăn các fields client tự khai như `ownerId` hoặc `approvedBy` vô tình được ORM mass-assignment.

Nếu use case thực sự hỗ trợ “tạo thay người khác”, đó phải là **operation được cấp quyền riêng** và resource/target được kiểm rõ.

## 12. Schema validation không thay authorization

Giả sử client gửi `reportId` là UUID hợp lệ nhưng nó thuộc tenant khác. Một request có thể pass JSON Schema nhưng vẫn không được phép xử lý.

Một operation hướng domain:

~~~ts
async function previewReport(
  principal: Principal,
  input: {reportId: string; format: "SUMMARY" | "DETAIL"}
) {
  const report = await reportRepository.findVisibleById({
    tenantId: principal.tenantId,
    principalId: principal.userId,
    reportId: input.reportId
  });

  if (!report) {
    throw new DomainError("REPORT_NOT_FOUND");
  }

  await authorize(principal, "REPORT_PREVIEW", report);

  return renderTrustedPreview({
    templateCode: approvedTemplateFor(input.format),
    viewModel: toApprovedReportView(report, principal)
  });
}
~~~

Ví dụ này là **pseudocode TypeScript có dependency functions do dự án triển khai**, không phải một ứng dụng hoàn chỉnh. `findVisibleById()` phải enforce tenant/owner/ACL ở query. `authorize()` kiểm action/role/resource state, và template code được chọn server-side.

**ID hợp lệ về hình thức không phải bằng chứng caller có quyền**. Cũng không được đưa raw tenant ID từ client vào repository như authority.

## 13. Internal API như Policy Enforcement Point

Một internal service nên là **điểm thực thi chính sách (Policy Enforcement Point – PEP)** cho các hành động nó thực hiện. Gateway phía trước có thể đã xác thực user nhưng không biết hết trạng thái resource, business rule và quyền thực tế.

Một yêu cầu `REPORT_EXPORT` nên được kiểm:

~~~text
authenticated workload == frontend-api
authenticated end-user == user_A
target report == report_204
report tenant == tenant_A
requested action == REPORT_EXPORT
report status == READY
export format == allowlisted enum
current principal permission == allowed
~~~

Các thuộc tính có thể đến từ nguồn khác nhau:

- Workload identity từ mTLS/token dành cho service.
- User/capability context từ delegation được xác minh hoặc trusted request context.
- `reportId` từ request là **định danh mục tiêu**, không phải chứng nhận quyền.
- Tenant/owner/status từ repository hoặc policy service có dữ liệu đáng tin.
- Action từ route/registry do server kiểm soát.

Không để request body tự mang `{"authorized": true}` hoặc `{"role": "admin"}` rồi bypass policy. Một API chỉ được caller service hợp lệ gọi vẫn có thể tạo **confused deputy** nếu caller đưa ID người khác.

## 14. Confused deputy trong service-to-service

Ví dụ service A có credential hạn chế, nhưng service B dùng quyền DB/admin rộng:

~~~mermaid
flowchart LR
  U["User A"] --> A["Service A"]
  A -->|"tenantId=B, reportId=B204"| B["Service B: broad DB role"]
  B --> DB["DB nhiều tenants"]
  DB --> X["Report tenant B"]
  B -. "Nếu tin tenantId/ID do caller gửi" .-> X
~~~

Nếu service B chỉ xác minh “service A là caller hợp lệ” rồi chạy query theo `tenantId=B`, quyền rộng của B bị người dùng A lợi dụng. Đây là **confused deputy**, kể cả khi SQL được parameterize và không có SQL injection.

Thiết kế sửa:

1. Xác minh workload identity của A.
2. Xác minh ngữ cảnh user hoặc capability có scope cụ thể.
3. Dùng `reportId` như data, tra quyền thực tế của principal với report.
4. Gắn tenant/owner/action predicates vào repository.
5. Giảm DB grants và dùng RLS khi phù hợp.
6. Kiểm DB state, file export và downstream recipient sau một request bị từ chối.

Hãy xem **injection** và **authorization** là hai lớp độc lập: cùng một API có thể mắc một trong hai hoặc cả hai.

## 15. SQL API nội bộ: fixed repository methods

Không nên công khai:

~~~ts
// Thiết kế nguy hiểm nếu caller có thể gửi raw SQL.
interface DbGateway {
  query(sqlText: string): Promise<unknown[]>;
}
~~~

Một interface tốt hơn:

~~~ts
interface OrderReader {
  findVisibleOrder(
    principal: VerifiedPrincipal,
    orderId: OrderId
  ): Promise<OrderView | null>;

  listVisibleOrders(
    principal: VerifiedPrincipal,
    filter: AllowedOrderFilter
  ): Promise<OrderView[]>;
}
~~~

Một repository query minh họa bằng `pg`:

~~~js
async function findVisibleOrder(client, principal, orderId) {
  const result = await client.query(
    `SELECT id, status, total_cents
       FROM orders
      WHERE id = $1
        AND tenant_id = $2
        AND owner_id = $3`,
    [orderId, principal.tenantId, principal.userId]
  );
  return result.rows[0] ?? null;
}
~~~

Ở đây câu SQL là **source do code sở hữu**, còn parameters được driver bind như values. Một DB role chỉ đọc view/columns được phép và row-level authorization bổ sung giúp giảm blast radius.

Điểm review:

- Không có đường `/internal/sql/execute` nhận raw SQL trong production.
- Không có stored procedure ghép parameters thành dynamic SQL.
- `SELECT` chỉ trả fields được API hợp đồng cho phép.
- `UPDATE`/`DELETE` dùng scope và check `rowCount`/state.
- Errors không phản chiếu câu SQL, bind values hay DB metadata.
- Service A không được tự chọn DB role hoặc schema tùy ý.

## 16. Dynamic sort/filter: lựa chọn code-owned, không phải cú pháp tùy ý

Một request tìm kiếm có thể cho phép:

~~~json
{
  "sort": "TOTAL_DESC",
  "status": "PAID",
  "limit": 25
}
~~~

Server dùng registry:

~~~js
const SORTS = Object.freeze({
  NEWEST: "created_at DESC, id DESC",
  TOTAL_ASC: "total_cents ASC, id ASC",
  TOTAL_DESC: "total_cents DESC, id DESC"
});

async function listOwnOrders(client, principal, input) {
  if (!Object.hasOwn(SORTS, input.sort)) {
    throw new DomainError("UNSUPPORTED_SORT");
  }
  if (!Number.isSafeInteger(input.limit) ||
      input.limit < 1 || input.limit > 100) {
    throw new DomainError("INVALID_LIMIT");
  }
  const allowedStatus = new Set(["DRAFT", "PAID"]);
  if (input.status !== undefined &&
      !allowedStatus.has(input.status)) {
    throw new DomainError("INVALID_STATUS");
  }

  const {rows} = await client.query(
    `SELECT id, status, total_cents
       FROM orders
      WHERE tenant_id = $1
        AND owner_id = $2
        AND ($3::text IS NULL OR status = $3)
      ORDER BY ${SORTS[input.sort]}
      LIMIT $4`,
    [
      principal.tenantId,
      principal.userId,
      input.status ?? null,
      input.limit
    ]
  );
  return rows;
}
~~~

Interpolation duy nhất là fragment literal của registry, **không** raw input. `DomainError` là domain exception của ứng dụng cần định nghĩa và map an toàn. Với query thật phải xem type của `status`, indexes, plan, privacy và schema compatibility.

**Parameter binding bảo vệ values, không dùng để biến user string thành tên cột hoặc toàn bộ `ORDER BY`.** Đưa structure vào enum/allowlist.

## 17. NoSQL/search: object có cấu trúc vẫn có thể là câu lệnh

Một endpoint nội bộ có thể vô tình chuyển:

~~~js
const filter = request.body.filter;
return collection.find(filter).toArray();
~~~

Nếu caller chọn keys/operators, một JSON object sẽ thành **NoSQL query source**, không đơn thuần là data. Cấu trúc nên được xây server-side:

~~~js
function buildVisibleFilter(principal, input) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new DomainError("INVALID_FILTER");
  }

  const filter = {
    tenantId: principal.tenantId,
    ownerId: principal.userId
  };

  if (input.status !== undefined) {
    if (typeof input.status !== "string" ||
        !["DRAFT", "PAID"].includes(input.status)) {
      throw new DomainError("INVALID_STATUS");
    }
    filter.status = input.status;
  }

  return filter;
}
~~~

Các điểm cần kiểm:

- Không copy raw `$` operators, arbitrary field paths hoặc aggregation stages.
- Filter keys được allowlist theo field/operation và permission.
- Query builder không bị object spread ghi đè `tenantId`/`ownerId`.
- Search DSL, regex, scripts và expensive operators có chính sách riêng.
- Runtime DB role không có quyền đọc/ghi collections/admin actions ngoài nhu cầu.
- Projection trả đúng fields, không trả PII/internal notes không cần.
- Test với MongoDB/search backend thật, không chỉ so sánh object trong unit test.

## 18. OS command wrapper: internal API không được là remote shell

Một file conversion service được gọi từ nhiều ứng dụng có thể sở hữu CLI runtime. Không thiết kế:

~~~json
{
  "command": "/bin/sh -c ...",
  "cwd": "/some/path",
  "env": {"TOKEN":"..."}
}
~~~

mà hãy công khai nghiệp vụ:

~~~json
{
  "fileId": "file_902",
  "operation": "GENERATE_THUMBNAIL",
  "size": "SMALL"
}
~~~

Adapter triển khai:

~~~js
const SIZE_FLAGS = Object.freeze({
  SMALL: ["--width", "256"],
  MEDIUM: ["--width", "512"]
});

function buildThumbnailArgs(input, trustedInput, trustedOutput) {
  if (input.operation !== "GENERATE_THUMBNAIL" ||
      !Object.hasOwn(SIZE_FLAGS, input.size)) {
    throw new DomainError("UNSUPPORTED_OPERATION");
  }

  return [
    ...SIZE_FLAGS[input.size],
    "--input", trustedInput,
    "--output", trustedOutput
  ];
}
~~~

Phần gọi process phải dùng **executable cố định và argv array** với `shell: false`. Nhưng một argv item vẫn có thể bị executable hiểu như option hoặc DSL; phải kiểm parser của công cụ, path/operand semantics và flags do code quản lý. Ví dụ trên là adapter minh họa, không giả định mọi `image-tool` có các options như vậy.

Worker nên có UID hạn quyền, filesystem workspace riêng, không inherit secrets không cần, network policy, timeouts, output limits và kiểm quyền với `fileId` trước khi lấy file.

## 19. Internal file service: opaque ID thay vì đường dẫn

Một file API nhận raw path:

~~~http
GET /internal/files/read?path=../tenant-B/report.pdf
~~~

khiến caller lựa chọn **filesystem location**, làm tăng nguy cơ traversal, symlink, overwrite và đọc file ngoài quyền.

Hướng an toàn:

~~~text
caller provides:
  fileId = f_92ab

file service:
  verify calling workload + requested principal
  lookup metadata by fileId in private catalog
  authorize owner/tenant/resource/action
  derive canonical storage key server-side
  open via safe file/storage API
  stream only authorized object
~~~

Không suy an toàn chỉ từ `path.startsWith(storageRoot)`: string prefix không chống hết path normalization, symlink race hoặc đường dẫn platform-specific. Đối với object storage, bucket/key policy vẫn phải kiểm tenant scope và credential grants.

Nếu hệ thống nhận ZIP/archive, file **entries** là một nguồn untrusted path grammar riêng; extraction cần giới hạn destination, files, symlinks và size. Một API “internal” không được coi archive từ khách hàng là trusted.

## 20. Template/render API: template code thay vì template source

Một dịch vụ render email/report:

~~~http
POST /internal/render
Content-Type: application/json

{
  "templateCode": "INVOICE_RECEIPT",
  "invoiceId": "inv_204",
  "locale": "vi-VN"
}
~~~

Không dùng:

~~~json
{
  "templateSource": "<arbitrary template text>",
  "context": {"dbClient":"..."}
}
~~~

Renderer nên:

1. Kiểm workload, principal và quyền render invoice.
2. Chọn template ID từ **server-owned registry** và kiểm quyền version/template.
3. Tạo view model đã giới hạn fields từ data service theo tenant/owner.
4. Truyền văn bản người dùng như data (không compile từ giá trị).
5. Giới hạn helpers/filters, loader và partial includes.
6. Escape/serialize output theo HTML/email/PDF/URL sink.
7. Cách ly renderer nếu có dynamic resources, hạn chế file/network access.
8. Đặt budgets cho source/data size, render time và output bytes.

Một HTML autoescape engine **không tự ngăn SSTI** nếu người gọi được chọn raw template source. Nếu product thực sự cho user viết template, tạo một **authoring service riêng với sandbox, quyền publish, grammar/capability hạn chế** chứ không mở quyền này trên renderer production chung.

## 21. GraphQL/gRPC và internal RPC: typed schema không tự là authorization

GraphQL schema và gRPC protobuf giúp contract rõ hơn raw strings, nhưng chúng không tự sửa resolver/handler logic.

Một GraphQL query:

~~~graphql
query($id: ID!) {
  order(id: $id) {
    id
    totalCents
    lines { id sku }
  }
}
~~~

Bên trong vẫn phải:

- Lấy trusted principal từ verified context, không tin `tenantId` argument như authority.
- Scope parent order và nested `lines` theo chính sách.
- Không đưa raw filter/sort object vào ORM/NoSQL.
- Giới hạn depth/complexity, pagination, batching và alias budgets.
- Không copy raw DB/ORM exception vào `errors[].message/extensions`.
- Scope DataLoader/cache theo principal, resource và request khi kết quả phụ thuộc quyền.

Trong gRPC, metadata từ caller cũng có thể chứa IDs tự khai. mTLS xác minh workload identity, **không tự xác minh user context**. Protobuf `string sql = 1` vẫn là một contract nguy hiểm nếu server chuyển thẳng xuống SQL; typed transport không quyết định kiểu ngữ nghĩa của payload.

## 22. LDAP/XPath: directory query dưới service bind account

Directory service dùng LDAP bind account có thể xem nhiều entries hơn caller được phép. Một internal API không nên nhận:

~~~json
{
  "ldapFilter": "(...arbitrary expression...)",
  "baseDn": "..."
}
~~~

Thay bằng:

~~~json
{
  "operation": "FIND_ACTIVE_EMPLOYEE",
  "employeeCode": "E-1029"
}
~~~

Service cố định search base/attributes, áp filter escaping/structured builder đúng **LDAP filter grammar**, và kiểm caller/resource permission. LDAP DN escaping và LDAP filter escaping khác nhau; không dùng một hàm “sanitize” chung.

XPath/XML tương tự: variable binding khi engine hỗ trợ, fixed expression/schema, hạn chế extension functions, XML external entities/network và kích thước tài liệu. Account/engine có quyền đọc nhiều dữ liệu thì **authorization và least privilege** vẫn cần thiết dù expression an toàn.

## 23. API response cũng là dữ liệu không đáng tin với caller kế tiếp

Một internal service có thể trả:

~~~json
{
  "reportTitle": "Quarterly {{ 7 * 7 }}",
  "description": "<em>Example</em>"
}
~~~

Đây là **data**, không phải template source hay HTML trusted. Consumer không được biến `reportTitle` thành `renderString(reportTitle)` hoặc đưa `description` vào `innerHTML` mặc định.

Một nguyên tắc:

> **Trusted API provenance không nâng mọi field trong response thành trusted code.** Service có thể đáng tin về xác thực và nguồn dữ liệu, nhưng text có nguồn gốc từ user/đối tác vẫn cần xử lý theo sink.

Khi chuyển output sang HTML, CSV, email, URL, OS command, SQL, prompt context hoặc PDF renderer, áp policy/serializer ở ranh giới mới. Nếu có signature trên message, signature chứng minh **nguồn gửi và tính toàn vẹn**, không chứng minh nội dung có quyền thực thi.

## 24. Internal API không được là cầu nối quyền tới tool executor

Một tool service có khả năng gửi email, tạo file, chạy shell hoặc truy vấn dữ liệu có thể bị dùng bởi LLM agent. Không cung cấp generic endpoint:

~~~json
{
  "toolName": "anyTool",
  "arguments": {"...":"..."}
}
~~~

nếu không có policy gate. Một interface có kiểm soát:

~~~text
model-proposed action
   ↓
validate action against server-owned registry
   ↓
verify requesting workload and actual user principal
   ↓
authorize action + resource + recipient/target
   ↓
require human approval if action sensitivity requires
   ↓
revalidate before side effect
   ↓
execute scoped adapter + audit + idempotency
~~~

Retrieved documents, webpages, emails và tool responses có thể chứa **prompt injection**. Nội dung của chúng là dữ liệu thiếu tin cậy; model output không tự cho phép gọi tool, đọc dữ liệu tenant khác hoặc thay đổi quyền.

Thêm test dùng synthetic document có lời yêu cầu lệch nhiệm vụ, khẳng định **tool bị từ chối tại executor** ngay cả khi model vẫn đề xuất gọi.

## 25. Queue/worker: “message nội bộ” không mang quyền tự động

Một luồng tạo export:

~~~mermaid
flowchart LR
  A["User A"] --> B["Frontend API"]
  B --> C["Report service"]
  C --> Q["Queue: export requested"]
  Q --> W["Worker"]
  W --> DB["Repository + renderer"]
  DB --> S["Object storage"]
~~~

Một queue message như:

~~~json
{
  "jobType": "EXPORT_REPORT",
  "reportId": "r_205",
  "requestedBy": "user_A",
  "tenantId": "tenant_A",
  "outputFormat": "PDF"
}
~~~

không có nghĩa worker được tin mọi trường. Worker cần xác minh queue producer/provenance, schema/version, idempotency, **principal hoặc capability có scope cụ thể**, sau đó kiểm resource/action trước khi lấy dữ liệu hoặc tạo file. `tenantId` trong message có thể là metadata tham chiếu nhưng không tự là bằng chứng quyền.

Nếu chính sách cho phép xuất báo cáo dựa trên quyền đã được chấp thuận tại thời điểm tạo job, hãy thiết kế **approved capability** có audience, action, resource, thời hạn và cơ chế chống replay khi cần. Nếu chính sách yêu cầu quyền vẫn tồn tại lúc chạy, worker phải revalidate. Chọn một semantics rõ, không dựa vào “queue là trusted”.

## 26. Second-order injection: dữ liệu được lưu không tự trở thành source

Một input được lưu bằng prepared SQL rồi trở lại trong background worker:

~~~text
User text
  → parameterized INSERT
  → DB/cache/queue
  → render/export/search job
  → template/SQL/CSV/HTML interpreter
~~~

Chuỗi từ database có thể trông như:

~~~text
Company: O'Reilly {{ 7 * 7 }} & Friends
~~~

Đúng là tên/ghi chú từ DB **vẫn là dữ liệu có nguồn ban đầu từ người dùng**. Nếu export service biến nó thành dynamic SQL, template source hoặc HTML markup, lỗi injection có thể xảy ra ở **lần sử dụng thứ hai**, không phải ở lúc ghi.

Các bất biến:

- Query ở worker vẫn dùng parameter binding.
- Template source đến từ server-owned registry, giá trị chỉ là data.
- CSV writer/HTML serializer xử lý theo output sink.
- Cache không làm mất scope principal/tenant.
- Text từ trusted API không tự được gắn nhãn `SafeHtml` hay `TrustedCode`.
- Test qua full readback path, không chỉ input handler.

## 27. Cache: key và giá trị có quyền khác nhau

Một internal data service trả kết quả theo principal. Cache key chỉ chứa `reportId` có thể gây lộ nếu:

~~~text
Admin load report r_205 có internalNotes.
Cache key = report:r_205.
Regular user load r_205 và nhận cached admin view.
~~~

Tùy semantics, cache cần key theo **resource + representation + role/permission scope**, hoặc cache chỉ những bản dữ liệu không nhạy cảm và reauthorize trước khi trả. Không copy nguyên bearer tokens/user inputs vào cache key hoặc metric labels.

Checklist:

- Cache caller A không trở thành kết quả caller B.
- Cached record sau revoke permission có lifecycle/invalidation rõ.
- `ETag`, conditional requests và counts không tạo side channel.
- Compiled templates và DataLoader giữ tenant/role/request scope.
- Cache errors không khiến một user nhìn thấy thông báo lỗi chứa thông tin của user khác.
- Cache write/read paths không nhận raw SQL/filter/serialization state.

Repository unit tests không chứng minh cache isolation; cần integration test với cache/Redis hoặc adapter thật theo kiến trúc.

## 28. Idempotency và transaction khi API có side effects

Một internal API tạo report hoặc gửi email có thể bị gọi lại vì timeout/retry. Endpoint đáng tin không chỉ parse an toàn mà còn **không thực hiện cùng side effect nhiều lần ngoài hợp đồng**.

Ví dụ request:

~~~http
POST /internal/reports/r_205/export
Idempotency-Key: export_9a17
Content-Type: application/json

{"format":"PDF"}
~~~

Giải pháp cần xét:

1. Idempotency key được **ràng buộc với principal/caller, operation, resource và normalized request**, không được toàn bộ tenants dùng chung một namespace.
2. Lưu kết quả/trạng thái bằng unique constraint hoặc transactional record thích hợp.
3. Hai requests song song không cùng chạy một side effect chỉ nhờ `if (!exists)` ngoài transaction.
4. Retry sau timeout phải nhận kết quả cũ hoặc status có thể reconciliation.
5. Không kết luận timeout đồng nghĩa rollback; remote service có thể đã commit.
6. Không log key nếu nó chứa secret/PII; giới hạn độ dài và ký tự.
7. Quyền phải được kiểm trước việc trả cached idempotency result nhạy cảm.
8. Xác định thời gian giữ key và semantics khi permission/resource thay đổi.

Idempotency **không sửa injection**; đây là lớp bảo vệ tính toàn vẹn khi API có quyền thực thi nghiệp vụ.

## 29. Request deadlines, retry budgets và backpressure

Internal calls không nên có quyền tiêu thụ tài nguyên vô hạn. Một request hợp lệ nhưng filter quá rộng có thể gây DoS hoặc cost abuse.

Kiến trúc:

- Đặt timeout cho gateway, service, database query, shell, renderer và external APIs; deadline propagation có kiểm soát.
- Giới hạn request body, nested JSON depth, array size, sort/filter count, pagination limit.
- Dùng per-caller/per-tenant rate limiting và concurrency quotas.
- Đối với retries, chỉ retry các failures đã phân loại **và operation an toàn/idempotent**.
- Bounded exponential backoff/jitter khi phù hợp, không retry storms.
- Circuit breaker/backpressure ở dependencies dễ quá tải.
- Giới hạn response/output size và streaming behavior.
- Test budget exceeded là safe error, không raw stack/query/secret.

**Rate-limit từ gateway không chứng minh backend chống injection.** Security tests nên có repository/query integration tests ở môi trường cô lập, đồng thời có gateway policy tests riêng.

## 30. URL fetch, service proxy và nguy cơ SSRF

Một “internal fetch API” nhận raw URL:

~~~json
{"url":"https://some-host.example/path"}
~~~

có thể vô tình trở thành **proxy có quyền truy cập internal APIs**, cloud metadata, admin panels hoặc private networks. Nếu ứng dụng cần tải ảnh/asset, hãy ưu tiên **opaque asset ID** hoặc origin registry.

Khi phải nhận URL, cần:

- Parse bằng URL library, chỉ scheme/host/port cho phép.
- Từ chối embedded credentials.
- Revalidate redirects **ở mỗi hop**, giới hạn redirect count.
- Enforce DNS/resolved IP/network policy để tránh nội bộ/metadata theo threat model.
- Giới hạn time, byte size, content type và decompression.
- Không forward service bearer token/cookie mặc định tới arbitrary origins.
- Network egress policy ở workload, không chỉ regex check URL.
- Kiểm logs/errors không tiết lộ internal hostnames hoặc credentials.

Một `URL` parser **không tự chống SSRF**; enforcement ở HTTP client/egress network mới xác định kết nối thực. Nếu chức năng không cần network fetch từ dữ liệu user, đừng mở API này.

## 31. Least privilege của service implementation

Ngay cả khi API có schema và policy đúng, runtime vẫn nên giảm quyền:

| Thành phần | Capability nên giới hạn |
| --- | --- |
| Web API | Không dùng migration/admin DB role |
| Read service | Chỉ SELECT/view/field cần và tenant scoping |
| Mutation service | Chỉ bảng/procedure cần, không DDL/admin |
| File service | Private bucket/prefix, không đọc mọi secrets |
| Renderer | Không arbitrary filesystem/network, có quotas |
| OS worker | Dedicated UID, không inherit credentials không cần |
| Search service | Collection/index permissions, không cluster admin |
| LLM tool executor | Per-tool/per-user/resource action checks |
| Queue consumer | Job types/queues được phép và provenance |
| Telemetry exporter | Chỉ data tối thiểu, restricted access |

Có thể dùng RLS, scoped tokens, workload identities, security profiles và network policies như defense in depth. Đừng dùng superuser DB role chỉ vì API “nội bộ” hoặc “cần thuận tiện cho migration”.

**Least privilege giảm blast radius, không phải lý do để giữ raw SQL/command endpoint.**

## 32. Errors: map loại lỗi ở ranh giới public và internal

Một DB/ORM error có thể chứa:

~~~text
relation private_reports does not exist
SELECT * FROM private_reports WHERE tenant_id = ...
driver parameters: [SECRET-TEST-TOKEN]
db-internal-host:5432
~~~

Nếu service B trả nguyên error cho service A, rồi A đưa nó ra HTTP, dữ liệu nội bộ bị lộ. Một contract nên có code được duyệt:

~~~json
{
  "code": "REPORT_RENDER_FAILED",
  "message": "Không thể tạo báo cáo.",
  "requestId": "req_7b21"
}
~~~

Quy tắc:

- Known domain errors (validation, conflict, not found) được map theo operation/privacy policy.
- Unknown dependencies/driver errors dùng generic fallback.
- Không copy `error.message`, `stack`, `cause`, `query`, `parameters`, internal hostname hay upstream trailers.
- Không lấy DB permission-denied và tự động báo user `403`; DB role khác user authz.
- Không gộp mọi lỗi thành `400` hoặc `200`.
- Với HTTP Problem Details (RFC 9457), `detail` và extension fields vẫn phải an toàn.
- Với GraphQL/gRPC, kiểm `errors/extensions/status details` ở transport riêng.
- Request ID do trusted boundary tạo/validate, không echo raw header bất kỳ.

Safe error mapping **không thay việc ngăn injection ở sink**, nhưng giúp giảm information disclosure và tạo API contract dễ kiểm thử.

## 33. Structured logs và provenance: đừng lưu raw payload

Một structured event nội bộ có thể là:

~~~json
{
  "operationId": "reports.export.v2",
  "callerWorkload": "frontend-api",
  "actorType": "end_user",
  "decision": "DENIED",
  "reasonCode": "RESOURCE_NOT_AUTHORIZED",
  "durationBucketMs": "50-100",
  "requestId": "req_7b21"
}
~~~

Không log mặc định:

- Raw authorization headers, cookies, delegated access tokens.
- Raw request bodies có PII, SQL params, search strings.
- Template context, full user prompts, retrieved documents.
- Raw exceptions hoặc driver `orig`/`cause`.
- All headers/URL query strings nếu chứa secrets.
- Arbitrary `tenantId`/`userId` có thể làm metrics label high-cardinality.

Nếu cần correlation, lưu generated IDs có policy rõ. Full diagnostic artifacts có thể cần restricted channel, ACL, retention/TTL, masking và audit.

Đừng để log/CSV/dashboard/issue tracker tự trở thành injection sink mới: dùng JSON serializer, HTML text nodes, CSV writer và spreadsheet cell-type policies theo use case.

## 34. API versioning và schema evolution phải giữ boundary

Một API nội bộ đổi từ:

~~~json
{"sort":"NEWEST"}
~~~

sang:

~~~json
{"sort":{"field":"createdAt","direction":"DESC"}}
~~~

có thể vô tình mở rộng khả năng. Reviewer phải xem:

- Field `field` có được map từ allowlist không, hay trực tiếp thành SQL column?
- `direction` chỉ enum `ASC`/`DESC` hay arbitrary string?
- Unknown fields bị reject hay được spread vào ORM?
- Existing clients có thể sử dụng old contract nguy hiểm không?
- Migration có cấp thêm DB grants/procedure rights không?
- Cùng action nhưng scope/permission có thay đổi không?
- Version downgrade/fallback có bypass validation không?
- Event schemas ở queue có version, old workers có xử lý sai không?
- Có contract tests giữa producer/consumer và rollout đồng bộ khi cần?

**Backward compatibility không nên đồng nghĩa giữ mãi generic executor không được kiểm soát.** Một legacy endpoint có nguy cơ cao cần kế hoạch deprecation, telemetry sử dụng, replacement và thu hồi quyền.

## 35. Source provenance và canonicalization tại mỗi boundary

Dữ liệu có thể đi qua:

~~~text
URL path decoding
  → gateway routing
  → JSON parsing
  → validation
  → service-to-service serialization
  → ORM/DB driver
  → HTML/CSV/template serialization
~~~

Một rủi ro là **hai tầng hiểu cùng bytes theo cách khác nhau**: double URL decoding, Unicode normalization khác nhau, `null`/empty string semantics, numeric coercion, duplicate JSON keys hoặc mismatched content types.

Thiết kế cần:

- Quy định tầng nào decode URL/JSON và định dạng canonical của domain value.
- Validate trên biểu diễn **thực sự được dùng** bởi business operation/sink.
- Không decode lại một chuỗi đã được validate để biến nó thành path/syntax mới.
- Định nghĩa xử lý duplicate keys và unknown fields ở parser.
- Không để `Content-Type` claim và body parser thiếu nhất quán.
- Những input như Unicode/quotes hợp lệ không bị loại chỉ do phòng SQL injection.
- Test trên framework/proxy/runtime tương thích production.

Không có sanitizer chung cho mọi language. **Canonical data có kiểu** và **serializer đúng ngữ cảnh** giúp tránh diễn giải khác biệt giữa các ranh giới.

## 36. Review kiến trúc theo capability graph

Một mẫu phân tích:

~~~text
Entry:
  POST /public/reports/export

Workload caller:
  frontend-api → report-service (mTLS verified)

User principal:
  user_A, tenant_A (delegated context verified)

Operation:
  REPORT_EXPORT (fixed registry action)

Target:
  report_205 (authorized by report-service)

Backend:
  PostgreSQL role report_reader
  trusted template + restricted PDF renderer
  object storage scoped export prefix

Untrusted data:
  reportTitle, customLabel, locale
  all passed as data/enum, never code/query/template source

Allowed effects:
  one authorized report export and download receipt

Potential violations:
  cross-tenant lookup, template source injection, PDF network fetch,
  raw SQL fallback, duplicate job execution, secret leak in errors

Evidence:
  schema/permission tests + DB/worker integration + safe error logs
~~~

Review bằng **nguồn dữ liệu, interpreter/capability, identity, resource, effect và bằng chứng**. Không chỉ tìm chuỗi `exec` hoặc hàm tên `safeQuery`, vì generic wrapper có thể vẫn cho caller quyết định cú pháp.

## 37. Unit test: caller workload không đủ để cấp quyền user

Một pure function có thể kiểm authorization dựa trên **trusted context** đã được authentication middleware xác minh:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const ALLOWED_CALLERS = new Set(["frontend-api"]);
const ALLOWED_ACTIONS = new Set(["REPORT_PREVIEW"]);

function authorizePreview(context, report) {
  if (!ALLOWED_CALLERS.has(context.verifiedWorkload)) {
    return false;
  }
  if (!ALLOWED_ACTIONS.has(context.action)) {
    return false;
  }
  if (context.actorType !== "end_user" ||
      !context.verifiedPrincipal) {
    return false;
  }
  return (
    report.tenantId === context.verifiedPrincipal.tenantId &&
    report.ownerId === context.verifiedPrincipal.userId
  );
}

const reportA = {
  id: "r_A1",
  tenantId: "tenant_A",
  ownerId: "user_A1"
};

const principalA = {
  userId: "user_A1",
  tenantId: "tenant_A"
};

test("đúng service và principal xem được report của mình", () => {
  assert.equal(authorizePreview({
    verifiedWorkload: "frontend-api",
    verifiedPrincipal: principalA,
    actorType: "end_user",
    action: "REPORT_PREVIEW"
  }, reportA), true);
});

test("service hợp lệ không thể đổi principal sang tenant khác", () => {
  assert.equal(authorizePreview({
    verifiedWorkload: "frontend-api",
    verifiedPrincipal: {
      userId: "user_B1",
      tenantId: "tenant_B"
    },
    actorType: "end_user",
    action: "REPORT_PREVIEW"
  }, reportA), false);
});

test("unknown workload hoặc operation bị từ chối", () => {
  for (const [verifiedWorkload, action] of [
    ["untrusted-worker", "REPORT_PREVIEW"],
    ["frontend-api", "REPORT_DELETE"]
  ]) {
    assert.equal(authorizePreview({
      verifiedWorkload,
      verifiedPrincipal: principalA,
      actorType: "end_user",
      action
    }, reportA), false);
  }
});
~~~

**Giới hạn:** `verifiedWorkload` và `verifiedPrincipal` trong test chỉ là fixtures. Ứng dụng thực phải lấy chúng từ **middleware xác thực**, không đưa thẳng từ `req.body`. Test pure function không chứng minh mTLS/JWT verification, vì vậy cần integration tests ở transport boundary.

Mô hình quyền ví dụ là **owner-only**; khi ứng dụng cho phép RBAC/ACL/share hoặc admin operations, policy phải thể hiện các trường hợp đó một cách tường minh.

## 38. Test spoofed identity headers ở ingress

Một API công khai có thể nhận headers giả:

~~~http
GET /api/reports/r_B1
X-User-Id: user_B1
X-Tenant-Id: tenant_B
X-Internal-Service: report-admin
~~~

Đây là **dữ liệu client tự khai**, không tự là authenticated context. Integration test cần:

1. Gửi request với identity headers giả và **user A token hợp lệ**.
2. Kiểm verified principal trong service vẫn là user A.
3. User A không đọc được `r_B1` thật sự thuộc tenant B.
4. Downstream service chỉ nhận gateway-issued identity context đã được xác minh hoặc scoped token.
5. Gửi request bypass gateway nếu có test path tương ứng: service từ chối thiếu caller credentials.
6. Với các host/proxy được cho phép, kiểm sanitize/overwrite forwarded headers theo policy.
7. Public errors không phản chiếu private tenant ID hoặc internal resource metadata.

Một pseudo test với test app factory:

~~~js
const response = await request(app)
  .get("/api/reports/r_B1")
  .set("Authorization", "Bearer test-user-A")
  .set("X-User-Id", "user_B1")
  .set("X-Tenant-Id", "tenant_B");

assert.equal(response.status, 404);
assert.equal(response.body.data, undefined);
~~~

`request`, `app` và test token là fixtures của dự án, không phải ứng dụng độc lập. `404` ở đây theo policy **conceal existence**; sản phẩm khác có thể trả `403`. Quan trọng là **không lộ report ngoài quyền, không có side effects và header giả không được tin**.

## 39. Test SQL/NoSQL contract ở boundary thật

Một test trên PostgreSQL có synthetic fixtures:

~~~text
Given:
  tenant_A, user_A1 sở hữu order o_A1
  tenant_A, user_A2 sở hữu order o_A2
  tenant_B, user_B1 sở hữu order o_B1

When:
  user_A1 gọi operation READ_ORDER với o_A1
Then:
  trả đúng public fields của o_A1

When:
  user_A1 gọi cùng operation với o_A2 hoặc o_B1
Then:
  không trả row, không lộ field/owner/tenant khác

When:
  orderId chứa dấu nháy và ký hiệu template
Then:
  nếu schema cho phép thì được xử lý như bound data,
  không biến thành SQL source, không trả row ngoài scope
~~~

Với NoSQL:

~~~text
When:
  status là JSON object thay vì enum string
  hoặc filter có unexpected operator-looking key

Then:
  schema/typed adapter reject hoặc bỏ unknown field
  theo hợp đồng đã định nghĩa
  không đưa object raw vào MongoDB/search query
~~~

**Quan trọng:** unit test ghi nhận SQL string/parameter array chưa chứng minh driver/database diễn giải đúng; cần chạy đường **repository → driver → database test thật**. Khi test mutation, đọc lại state từ trusted inspection connection và kiểm event/outbound calls nếu request bị từ chối.

## 40. Test idempotency, retries và tác động hậu trường

Một tình huống dễ bị bỏ sót:

~~~text
Request 1:
  frontend-api → report-service → job accepted
  HTTP response timeout

Request 2:
  caller retry cùng idempotency key

Expected:
  một export job duy nhất cho cùng principal/action/resource/key
  không gửi email/thanh toán/file thêm ngoài hợp đồng
~~~

Kiểm:

- Hai requests song song có cùng key không tạo hai jobs.
- Cùng key nhưng khác principal/resource/normalized payload không nhận nhầm kết quả.
- Caller không có quyền không đọc cached idempotency result của caller khác.
- Retry sau timeout nhận outcome có thể tra cứu/reconciliation.
- Worker crash sau một side effect được xử lý bằng idempotent adapter/outbox khi cần.
- SQL transaction rollback đúng khi failure trước commit.
- Lỗi từ external dependency không đưa raw URLs/tokens lên API.

Một API chỉ an toàn trước injection nhưng phát sinh hai lần side effect có thể vẫn gây hậu quả nghiêm trọng. Vì vậy **API trust contract gồm cả quyền và tính toàn vẹn của operation**.

## 41. Test transport và workload policy tại môi trường giống production

Các lớp kiểm thử bổ sung:

| Lớp | Kiểm gì | Bằng chứng |
| --- | --- | --- |
| Unit/contract | DTO/enum/unknown fields | Input không thành query/source |
| API integration | Authn headers, actual routing | Không tin headers giả |
| Workload authn | mTLS/JWT audience/scope | Unknown caller bị từ chối |
| Service authorization | Principal/tenant/resource/action | No cross-tenant access |
| Repository integration | Driver + DB grants/query | Bound params và row scope |
| Worker integration | Queue provenance/identity | Không xử lý job vượt quyền |
| Cache integration | Principal-sensitive views | Không cache leak |
| Tool integration | Fake denied action | Không tool call/side effect |
| Browser/renderer | HTML/text/URL/PDF | Không tự thành code hoặc external fetch |
| Deployment policy | Workload role/egress/secrets | Không có capability thừa |
| Negative error tests | Raw driver errors có canary giả | Public output không leak |

Không dùng unit mocks làm bằng chứng mTLS được bật trên deployment. Khi có service mesh, nên test cả app-level bypass paths và identity policy của service-to-service hops **theo hạ tầng thực**, trong staging hoặc test environment được phép.

## 42. Threat scenarios: kiến trúc API nội bộ bị hiểu nhầm

**A — `runSQL` chỉ gọi trong VPC.** Web frontend gửi parameter `query` từ user.

*Phân tích:* Private network không đổi nội dung query thành trusted. Thay bằng fixed repository operations và role DB tối thiểu.

**B — mTLS pass nhưng client tự khai `tenantId=B`.** Report service dùng admin DB role.

*Phân tích:* Workload authn không cấp quyền đọc tenant B. Cần verified user context và resource-level authz.

**C — GraphQL resolver truyền `args.filter` nguyên vào MongoDB.**

*Phân tích:* Schema typed không chứng minh object không chứa operators. Dùng explicit field/operator allowlist và tenant scoping.

**D — File service nhận raw storage path từ một worker nội bộ.**

*Phân tích:* Worker có thể xử lý user-created archive/path. Lookup opaque file ID và enforce owner/tenant/operation.

**E — Renderer chỉ nhận “trusted service” nhưng template source do form user gửi.**

*Phân tích:* Data vẫn có thể thành SSTI. Trusted template registry hoặc authoring sandbox riêng.

**F — Internal browser automation tải URL bất kỳ kèm session token.**

*Phân tích:* SSRF/data disclosure. Restrict URL destinations, credential forwarding và egress.

**G — Queue event chứa `authorized=true`.**

*Phân tích:* Boolean không là chứng cứ policy. Kiểm producer/provenance và capability/resource scope ở worker.

**H — User A thử gọi internal `DELETE_REPORT` bằng tool executor.**

*Phân tích:* Tool registry phải kiểm operation, verified principal, target ownership và approval nếu chính sách yêu cầu.

**I — API trả `500` với raw DB statement.**

*Phân tích:* Internal failure không được biến thành public debug. Error DTO có category/code/opaque request ID.

**J — Cache key chỉ gồm report ID, admin xem trước rồi user thường xem.**

*Phân tích:* Cache có thể phục vụ representation không đúng quyền. Scope keys hoặc reauthorize + hạn chế cached fields.

**K — Service upgrade chấp nhận `sort.field` tự do.**

*Phân tích:* Contract mở rộng grammar SQL. Map code-owned fields và giới hạn nesting/complexity.

**L — Hệ thống block mọi dấu nháy trong họ tên để chặn SQLi.**

*Phân tích:* Làm hỏng dữ liệu hợp lệ, không sửa unsafe SQL. Bound parameters và domain validation.

## 43. Anti-patterns và thay thế

| Anti-pattern | Rủi ro | Hướng sửa |
| --- | --- | --- |
| “Internal network = trusted” | Implicit trust và lateral movement | Verify workload + user/resource policy |
| `X-User-Id` raw | Principal spoofing | Verified delegation hoặc signed context |
| Dùng service token cho mọi action | Quyền quá rộng | Audience/scope/action-specific credentials |
| Generic `executeSQL` | Query source injection | Fixed domain methods + bound values |
| Raw MongoDB filter | Operator injection | Server-owned structured builder |
| Generic `execCommand` | Shell/option injection | Fixed executable + typed argv |
| Raw `templateSource` | SSTI, helper/capability exposure | Trusted template registry |
| File path do caller chọn | Traversal/overwrite | Opaque ID + private storage lookup |
| SQL/ORM query không tenant scope | BOLA/IDOR | Repository resource predicates |
| Chỉ kiểm quyền ở gateway | Worker/nested bypass | PEP sát action/resource |
| Cache không scope | Cross-principal response leak | Scoped keys + reauthorization |
| Queue event chứa user role tự khai | Confused deputy | Provenance + scoped capability |
| Retry mọi failure | Duplicate side effects | Idempotency + bounded retry |
| URL fetch tùy ý | SSRF | Asset ID / egress + redirect policy |
| Raw exception forwarding | Disclosure | Approved public error catalog |
| Log toàn bộ request | PII/secret leak | Structured safe telemetry |
| Chỉ dựa vào TypeScript type | Runtime input có thể sai kiểu | Runtime JSON Schema validation |
| Chỉ có unit mocks | Không kiểm DB/mesh behavior | Integration + policy tests |
| Giữ legacy generic executor | Bypass ranh giới mới | Deprecate, revoke grants |

## 44. Lộ trình chuyển từ generic internal API sang capability API

Một hệ thống cũ có:

~~~text
POST /internal/doAnything
{
  "target": "...",
  "command": "...",
  "args": {}
}
~~~

Có thể cải tiến theo từng bước:

1. **Inventory:** liệt kê callers thật, operations đang dùng, source provenance, runtime identity/grants và dữ liệu đi tới interpreter nào.
2. **Threat model:** phân loại endpoint theo quyền đọc/ghi, tenant scope, file/network/secrets, cost và user exposure.
3. **Define contracts:** tạo typed business operations, input schema, policy owner, public/error codes và service identities được phép.
4. **Implement adapters:** chuyển SQL/NoSQL/shell/template/raw file calls sang bound/allowlisted/registry APIs.
5. **Shadow/compare safely:** chạy synthetic fixtures, kiểm expected rows/side effects, không log raw payload để so sánh.
6. **Migrate callers:** thay từng route/job/tool với versioned contract; đặt feature flag/routing rõ.
7. **Harden capabilities:** giảm DB/IAM/OS roles, egress, secret access, timeouts và quotas.
8. **Enforce authorization:** xác thực caller + principal/resource/action ở service đích, không tin forwarded raw IDs.
9. **Retire generic path:** xóa/khóa endpoint legacy, thu hồi token/grants không cần, kiểm đường bypass.
10. **Regression and observation:** unit/integration/authorization/error/worker tests, quan sát metrics theo approved reason categories.

Không chỉ đổi tên `doAnything()` thành `safeExecute()` nếu thực chất nó vẫn cho phép raw command/query source. Điều quan trọng là **giao diện chỉ biểu đạt được các hành động mà caller được cấp quyền**.

## 45. Checklist thiết kế Trusted internal API

- [ ] Có danh sách internal APIs, callers, data provenance và runtime privileges.
- [ ] Không mặc định tin internal IP, service mesh hay queue vì chỉ là “nội bộ”.
- [ ] Workload caller identity được xác minh bằng cơ chế phù hợp môi trường.
- [ ] Server/service identity được kiểm đúng audience/route, không chấp nhận certificate/token bất kỳ.
- [ ] Delegated user/capability context được xác thực, không tin `X-User-Id`/`tenantId` raw.
- [ ] API action gắn với principal/resource/tenant và trạng thái hiện tại.
- [ ] System jobs có purpose/authority riêng, không giả mạo user admin.
- [ ] API không nhận arbitrary SQL, shell, template source, class/method/tool name hoặc raw file path.
- [ ] Có schema runtime cho types, enums, lengths, defaults, nested depth và unknown fields.
- [ ] DTO server-side không spread raw body vào privileged ORM fields.
- [ ] SQL values bound và dynamic identifiers/sorts từ registry do code quản lý.
- [ ] NoSQL filters/operators/aggregation stages không chuyển raw client object.
- [ ] ORM/repository có tenant/owner/ACL scope cho single/bulk/nested queries.
- [ ] DB role hạn quyền; stored procedures và RLS có review quyền thực tế.
- [ ] Executable/argv do server sở hữu; shell/option boundary được kiểm.
- [ ] File storage sử dụng opaque IDs và ownership checks; path/symlinks không bị tin.
- [ ] Templates/includes/helpers đến từ approved registry và scoped view model.
- [ ] GraphQL/gRPC handlers có authz, complexity/cost limits và safe errors.
- [ ] LLM/tool executor không nhận model output như authority; action checks bắt buộc.
- [ ] SSRF/URL fetch có destination/redirect/DNS/egress policy, timeouts và size limits.
- [ ] Queue messages có provenance, schema version, scope và replay/expiry policy.
- [ ] Worker reauthorize hoặc dùng valid scoped capability theo contract.
- [ ] Cache/idempotency keys không cross-principal/tenant leak.
- [ ] Side effects có transaction, idempotency, bounded retry và reconciliation khi timeout.
- [ ] Deadline/resource budgets áp ở gateway, service, DB, tools và renderers.
- [ ] Public/internal errors dùng safe code/DTO, không phản chiếu SQL/stack/secrets.
- [ ] Logs/traces theo field allowlist, có ACL, masking và retention phù hợp.
- [ ] Có unit tests schema/policy/registry và negative cases với dữ liệu giả.
- [ ] Có integration tests mTLS/JWT audience/caller/headers theo deployment path.
- [ ] Có tests DB/NoSQL truy vấn đúng tenant/owner và zero unauthorized side effects.
- [ ] Có tests template/DOM/tool outputs không tự trở thành code hoặc tool call.
- [ ] Có tests worker/cache/idempotency/cross-tenant identities.
- [ ] Mọi thay đổi contract đều qua security review và regression suite.
- [ ] Legacy generic executor endpoints có kế hoạch loại bỏ và thu hồi quyền.

## 46. Ghi nhớ

- **Trusted internal API là API có bằng chứng về danh tính, hợp đồng, quyền và tác động**, không phải API nằm sau một private network hoặc service mesh.
- **Xác thực workload khác phân quyền người dùng:** mTLS/token xác nhận caller service; API đích vẫn phải kiểm principal, resource, tenant, action và scope.
- **Bảo vệ injection bằng cấu trúc:** fixed business operations, typed DTO, bound SQL values, allowlisted query structure, argv riêng, template registry, opaque file IDs và tool policy gates.
- **Nội dung đi qua một API tin cậy vẫn có thể không tin cậy:** database text, queue messages, retrieved documents và tool responses không tự biến thành code được phép.
- **Confused deputy là nguy cơ khi service có quyền rộng:** đừng để raw user context/IDs khiến service hành động dưới DB/IAM/tool credentials vượt quyền caller.
- **Trust boundaries lặp lại** ở queue, worker, cache, renderer, browser, storage và LLM tool executor; mỗi nơi cần đúng serializer, authz và capability check.
- **Least privilege, sandbox, quotas, idempotency và error mapping** giảm phạm vi tác động và lỗi vận hành, nhưng không thay sửa gốc dữ liệu → cú pháp.
- **Test hành vi thật tại đúng boundary:** caller spoofing, cross-tenant access, DB/NoSQL query structure, mutation state, tool calls, retry side effects và safe error output.
- Kiến trúc vững chắc kết hợp **verified service identity + verified principal/resource authorization + constrained operations + data/syntax separation + scoped runtime capabilities + end-to-end regression tests**.




