# Trust boundary: ranh giới tin cậy khi phân tích mối đe dọa phân quyền

## 1. Trust boundary là gì và vì sao quan trọng với authorization?

**Trust boundary (ranh giới tin cậy)** là nơi dữ liệu, lệnh gọi hoặc quyền điều khiển đi từ một vùng có **mức bảo đảm và quyền hạn khác** sang vùng khác. Khi đi qua ranh giới này, thành phần tiếp nhận phải xác định lại những giả định nào còn đáng tin, những dữ liệu nào cần xác minh và thành phần nào có trách nhiệm thực thi quyền.

Ví dụ: trình duyệt gửi `GET /documents/doc-42?tenantId=tenant-A` đến API. Backend **không thể tin** `tenantId` trong query chỉ vì request sử dụng HTTPS, người dùng đã đăng nhập hoặc frontend đã ẩn nút tải tài liệu. Backend phải xác định chủ thể từ credential đã kiểm tra, xác minh tenant mà chủ thể được phép sử dụng, lấy tenant thật của tài liệu từ nguồn dữ liệu tin cậy và đánh giá quyền trước khi trả nội dung.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, mỗi quyết định phân quyền xét **subject (chủ thể), action (hành động), resource (tài nguyên), context (ngữ cảnh)**. **Threat modeling** giúp tìm ra nơi bốn thành phần này được tạo, truyền, biến đổi và dùng để quyết định `ALLOW`/`DENY`; **trust boundary** cho biết tại bước nào dữ liệu từ một bên có thể bị giả mạo, thay đổi hoặc mang quyền hạn không được phép.

Điều cần nhớ:

- **Authentication** chứng minh danh tính/credential theo cơ chế đã kiểm tra; **authorization** quyết định chủ thể được làm gì trên tài nguyên nào, trong ngữ cảnh nào. Một identity hợp lệ không tự có quyền trên mọi resource.
- **Internal network không mặc nhiên đáng tin:** service nội bộ, job, event consumer, proxy và thư viện chung vẫn có thể xử lý dữ liệu đến từ nguồn ít tin cậy hơn.
- **Ranh giới tenant** là ranh giới quyền truy cập logic, ngay cả khi nhiều tenant dùng chung process, queue, cache hoặc database.
- **Mỗi ranh giới phải có hợp đồng bảo đảm:** bên gửi có thể được tin về điều gì, bên nhận xác minh lại điều gì, bằng chứng nào được truyền và ai chặn thao tác nếu không đạt.

## 2. Phân biệt trust boundary với network boundary

Một firewall hoặc VPC phân chia **vùng mạng**. Một trust boundary có thể nằm ở mạng, nhưng cũng có thể nằm **ngay trong một service**, khi handler nhận JSON của client rồi dùng nó để truy vấn tài liệu, hoặc khi code chuyển từ metadata người dùng có thể cập nhật sang quyết định phân quyền.

| Vị trí ranh giới | Dữ liệu cần xem xét | Giả định sai thường gặp |
|---|---|---|
| Browser/mobile → API | Cookie/token, resource ID, tenant ID, action, request body | “Frontend đã kiểm tra quyền nên server có thể tin input.” |
| Gateway → backend | Identity context, header, route, kết quả xác thực token | “Có header `X-User-Id` nghĩa là user đã được xác thực.” |
| API → service nội bộ | Caller identity, delegated user, scope, object ID | “Service gọi từ mạng nội bộ nên có mọi quyền.” |
| Service → Policy Decision Point (PDP) | Subject, action, resource, thuộc tính, tenant, context | “PDP nhận một `ownerId` từ caller thì đó là owner thật.” |
| Service → database | Truy vấn theo ID, predicate tenant/owner, transaction | “Đã check quyền trước đó nên `SELECT WHERE id = ?` là đủ.” |
| Worker/queue → nghiệp vụ | Message actor, target resource, sự kiện, thời hạn, quyền | “Thông điệp trong queue luôn do producer đáng tin tạo.” |
| Service → cache/search/CDN/export | Decision cache, index, dữ liệu đã kết xuất | “Response đã cache có thể dùng lại cho mọi requester.” |
| Admin UI → policy registry | Role/permission rules, policy version, rollout | “Trang quản trị chỉ cho admin nhìn thấy nên API không cần check.” |

Một hệ thống có thể dùng **TLS/mTLS** để xác thực kết nối nhưng vẫn cần kiểm tra **authorization của hành động cụ thể**. Ngược lại, một service được phép gọi API không có nghĩa nó được tự đặt `onBehalfOf=admin`. Khi vẽ threat model, cần đánh dấu rõ *định danh caller*, *chủ thể được đại diện* và *quyền được ủy quyền*.

## 3. Vẽ data flow diagram (DFD) với ranh giới tin cậy

Để phân tích mối đe dọa, hãy vẽ nơi dữ liệu chảy, kho dữ liệu và vị trí có quyết định quyền. Sơ đồ sau minh họa một hệ thống tài liệu đa tenant. Đường giữa các khối biểu thị các lần **vượt trust boundary**; tên vùng không tự chứng minh các bên bên trong có thể tin tuyệt đối lẫn nhau.

```mermaid
flowchart LR
    subgraph Z1[Thiết bị / Internet - nguồn dữ liệu chưa tin]
        C[Browser / mobile client]
    end
    subgraph Z2[Edge - vùng tiếp nhận]
        G[API gateway / token validation]
    end
    subgraph Z3[Application - vùng thực thi]
        P[Document API / PEP]
        S[Authorization service / PDP]
        W[Export worker / PEP riêng]
    end
    subgraph Z4[State - kho dữ liệu và sự kiện]
        DB[(Document DB + tenant/owner)]
        Q[(Job queue)]
        K[(Authorization cache)]
    end
    C -->|Token, ID, tenant do client chọn| G
    G -->|Identity assertion đã kiểm tra?| P
    P -->|Subject/action/resource/context| S
    S -->|Decision + policy version| P
    P -->|Truy vấn có predicate tenant/owner| DB
    P -->|Khóa cache gắn quyền và phiên bản| K
    P -->|Job request với context xác minh| Q
    Q -->|Message cần xác thực/authorize lại| W
    W -->|Đánh giá quyền và đọc có giới hạn| DB
```

DFD phải được chú thích thêm: **ai có thể khởi tạo mỗi luồng**, giao thức/credential dùng để xác thực, dữ liệu nào do client kiểm soát, policy nào phải kiểm tra, và dữ liệu nhạy cảm nào có thể chảy ra. Nếu hệ thống còn search index, object storage hoặc CDN, đưa chúng vào sơ đồ vì chúng thường là đường truy xuất dữ liệu thay thế DB chính.

### Những tài sản và mục tiêu cần bảo vệ

Đừng bắt đầu threat model bằng danh sách công nghệ. Hãy nêu rõ mục tiêu an toàn:

1. **Bảo mật dữ liệu:** người dùng không đọc được tài liệu, bản export hoặc kết quả search ngoài phạm vi.
2. **Toàn vẹn nghiệp vụ:** không thể phê duyệt hóa đơn, đổi owner, sửa ACL hoặc xóa tài nguyên khi thiếu quyền.
3. **Tách tenant:** không có hành động hoặc dữ liệu của tenant B bị truy cập bằng danh tính/quyền chỉ có ở tenant A.
4. **Toàn vẹn chính sách:** không thể giả mạo hoặc hạ phiên bản policy, bỏ qua rule `deny`, hay thao túng thuộc tính quyền.
5. **Khả năng kiểm toán:** quyết định và sự thay đổi quyền có thể được đối chiếu; log không tự làm rò rỉ thông tin nhạy cảm.

Mục tiêu này quyết định mức nghiêm trọng của một ranh giới. Ví dụ, một đường `export-worker → object storage` có thể tạo rò rỉ hàng nghìn bản ghi nếu quyền chỉ được kiểm tra trên API tạo job, nên rủi ro khác với một endpoint trả metadata công khai.

## 4. Một phương pháp tìm trust boundary có hệ thống

Với mỗi entry point (HTTP, GraphQL, gRPC, WebSocket, scheduled job, queue, webhook, CLI quản trị), thực hiện các bước sau:

1. **Liệt kê data flow và tài sản:** ai gửi request, dữ liệu/đối tượng nào được đọc, sửa, xóa, xuất hay chia sẻ?
2. **Vẽ ranh giới:** dữ liệu vượt từ vùng nào sang vùng nào; phạm vi user, service, tenant, tổ chức và môi trường nào thay đổi?
3. **Gắn nguồn gốc thuộc tính:** `subject.id` có đến từ token đã verify, `resource.ownerId` có đến từ DB, `tenantId` có được kiểm tra membership, `mfaLevel` có phải thông tin hiện hành không?
4. **Xác định PEP/PDP:** thành phần nào đánh giá policy, thành phần nào **thực sự chặn** thao tác và nơi nào còn đường vào khác?
5. **Giả định kẻ tấn công:** nếu client sửa ID, role, tenant, header hoặc replay message, chuyện gì xảy ra? Nếu một service/token/queue bị lạm dụng, phạm vi tác động đến đâu?
6. **Chỉ rõ biện pháp và bằng chứng:** xác thực, authorization tại server, predicate data access, tenant isolation, retry/fail-closed, audit và test tương ứng.
7. **Đánh giá rủi ro còn lại:** mức độ nghiêm trọng dựa trên tác động, khả năng xảy ra và độ tin cậy của biện pháp; ghi chủ sở hữu và điều kiện chấp nhận rủi ro.

Đừng chỉ hỏi *“request có authentication không?”*. Hãy hỏi: **“Bằng chứng nào cho phép chủ thể này thực hiện action này trên resource này trong context hiện tại, và bằng chứng đó còn đúng sau khi đi qua ranh giới tiếp theo không?”**

## 5. Các ranh giới thường bị bỏ sót trong phân quyền

### 5.1. Client → API: mọi ID và thuộc tính đến từ client cần được xem là dữ liệu đầu vào

Client có thể sửa `documentId`, `tenantId`, `ownerId`, `role`, `isAdmin`, `mfaLevel` trong request. Một trường trong JWT đã được ký cũng không tự chứng minh quyền còn hiệu lực nếu role/tenant đã bị thu hồi và hệ thống yêu cầu tra cứu quyền hiện hành.

**Kiểm soát:** xác minh token/session đúng issuer, audience, chữ ký, thời hạn và loại token; lấy principal từ middleware đáng tin cậy; tính quyền tại server theo RBAC/ABAC và resource thật. Khi token không hợp lệ thì phản hồi theo authentication failure (thường `401`); khi token hợp lệ nhưng thiếu quyền thì `DENY` (thường `403`, hoặc `404` nếu API cố tình không tiết lộ resource).

### 5.2. Gateway → backend: identity header và ranh giới tin gateway

Gateway có thể chuyển một assertion nội bộ về user đã xác thực. Nếu backend chấp nhận `X-User-Id: admin` từ bất kỳ kết nối nào, client có thể gọi thẳng backend hoặc qua proxy thiếu lọc header. Đó là **spoofing ở trust boundary**.

**Kiểm soát:** backend chỉ nhận identity assertion từ gateway được xác thực, qua mTLS, token nội bộ ký số hoặc cơ chế chống giả mạo tương đương. Gateway phải **loại bỏ/ghi đè** các header identity do client gửi. Giới hạn đường gọi trực tiếp; khi backend có đường vào khác, nó cần xác minh lại credential phù hợp. Ngay cả khi tin thông tin identity, backend vẫn phải kiểm tra **action, resource và tenant**.

### 5.3. API → service/PDP: ai được ủy quyền quyết định và gọi downstream?

Một API gọi `billing-service` thay người dùng có thể chuyển tiếp access token chỉ dành cho `document-api`. Billing service không được bỏ qua audience vì request xuất phát từ nội bộ. Cần token dành cho đúng audience, token exchange/on-behalf-of có scope rõ ràng hoặc service credential riêng và chính sách ủy quyền minh bạch.

**Kiểm soát:** xác thực cả **calling service** và **end-user/delegation context** khi cần; kiểm tra token `aud`, `iss`, scope; tại PDP chỉ sử dụng subject/resource/context đã được chuẩn hóa từ nguồn đáng tin cậy. PDP remote trả `ALLOW` phải được gắn với chính request/context và nguồn PDP xác thực, tránh dùng quyết định cũ hoặc của request khác. Nếu PDP không thể đánh giá, PEP phải xử lý **fail closed**.

### 5.4. PDP → PEP → database: decision không thay thế kiểm soát lúc dùng dữ liệu

Giả sử policy cho `ALLOW` vì `user-A` là owner của `doc-42`. Giữa lúc đánh giá và lúc repository đọc, tài liệu đã chuyển owner sang `user-B`. Nếu câu SQL chỉ `WHERE id = 'doc-42'`, dữ liệu có thể bị đọc với quyền cũ: đây là **time-of-check/time-of-use (TOCTOU)**.

**Kiểm soát:** đặt PEP ở service/repository thích hợp, dùng truy vấn có predicate tenant/owner/trạng thái, kiểm tra `resource_authz_version` hoặc transaction/isolation phù hợp. Với quyền phức tạp, cần bảo đảm các điều kiện DB phản ánh **đầy đủ nhánh chính sách**; không tự thay policy nhiều rule bằng một predicate đơn giản thiếu điều kiện.

### 5.5. Cùng database nhưng khác tenant vẫn là một trust boundary

Kẻ tấn công có thể đoán ID hợp lệ thuộc tenant B. Nếu repository tìm `WHERE id = ?` rồi chỉ kiểm tra user có role `viewer`, server có thể trả dữ liệu B cho user A. Đây là lỗi object-level authorization (BOLA/IDOR) và tenant isolation.

**Kiểm soát:** xác định tenant hiện hành từ chủ thể và membership đã kiểm tra, lấy tenant resource từ nguồn authoritative, áp dụng `WHERE tenant_id = :authorized_tenant` hoặc row-level security có kiểm tra context đáng tin cậy. Các ngoại lệ xuyên tenant phải là quyền riêng có kiểm toán, không tự suy ra từ vai trò chung.

### 5.6. Queue/worker: kiểm tra quyền ở lúc tạo job chưa đủ cho mọi trường hợp

Một user được phép export lúc 10:00, nhưng đến 10:05 role bị thu hồi; job còn chờ và worker bắt đầu lúc 10:06. Hoặc một producer bị xâm nhập đưa message `exportTenant=tenant-B` vào queue. Queue chỉ là phương tiện chuyển việc, **không tự biến payload thành nguồn quyền đáng tin**.

**Kiểm soát:** xác thực producer, kiểm soát quyền ghi queue, validate schema và nguồn gốc message, hạn chế replay/idempotency, xác định rõ thời điểm quyền phải còn hiệu lực (lúc tạo job, lúc chạy hoặc cả hai). Với xuất dữ liệu nhạy cảm, thường phải **đánh giá lại quyền tại lúc chạy** và ràng buộc truy vấn tenant. File export và URL tải xuống cũng cần kiểm soát quyền, thời hạn và phạm vi truy cập.

### 5.7. Cache/search/CDN: dữ liệu có thể đi vòng qua PEP

Một quyết định `ALLOW` được cache chỉ theo `resourceId` có thể bị tái sử dụng bởi user khác. Search index có thể chứa tài liệu từ nhiều tenant; CDN có thể trả response dành cho user A cho user B nếu key/cache policy thiếu phạm vi.

**Kiểm soát:** key và invalidation phản ánh subject, action, resource, tenant, policy version và các dependency thực tế; không dùng `ALLOW` stale sau khi quyền thay đổi. Với search, lọc quyền **trước khi trả kết quả**, không chỉ lọc trên UI. Response mang dữ liệu riêng tư cần caching policy thích hợp, không được public cache ngoài ý muốn; đường tải blob cũng phải có authorization riêng.

### 5.8. Policy management và audit: nơi điều khiển quyền cũng là tài nguyên cần bảo vệ

Nếu một user có thể chỉnh sửa policy, gán role admin hoặc hạ phiên bản chính sách mà không được kiểm tra quyền, mọi PEP còn lại có thể trở nên vô nghĩa. Tương tự, log chứa `subject`, resource ID và tenant cũng có nguy cơ lộ thông tin nếu API tìm kiếm log không có kiểm soát.

**Kiểm soát:** authorization tách nhiệm vụ khi soạn/duyệt/kích hoạt policy; artifact bất biến có phiên bản và dấu vết, registry cập nhật có kiểm soát, audit cả hành động quản trị. Với log, giới hạn quyền xem/export theo vai trò và tenant, tránh ghi token/raw secret và bảo vệ tính toàn vẹn.

## 6. Phân tích mối đe dọa theo STRIDE tại các ranh giới

**STRIDE** là một khung gợi ý tìm mối đe dọa; không nhất thiết mọi hệ thống đều có đầy đủ sáu loại. Dưới đây là ví dụ gắn với ranh giới authorization:

| Loại | Kịch bản tại trust boundary | Biện pháp / cách kiểm chứng |
|---|---|---|
| **S – Spoofing** (giả mạo) | Giả `X-User-Id`, dùng token sai audience hoặc giả caller service. | Verify identity và issuer/audience, chống giả mạo header, xác thực service; test gọi trực tiếp backend. |
| **T – Tampering** (sửa dữ liệu) | Sửa `tenantId`/`ownerId` từ client hoặc chỉnh payload queue; đổi policy artifact. | Trusted resolver, validation, chữ ký/integrity và quyền ghi; test input bị sửa. |
| **R – Repudiation** (phủ nhận) | Không có dấu vết ai đã duyệt policy hoặc export dữ liệu. | Audit có actor, action, resource, tenant, policy version, correlation ID; hạn chế sửa/xóa. |
| **I – Information disclosure** (rò rỉ) | BOLA/IDOR, search lộ tiêu đề tài liệu, cache/CDN trả dữ liệu tenant khác. | Object/tenant authorization tại server và nguồn dữ liệu, cache partition; test truy cập chéo user/tenant. |
| **D – Denial of service** (gián đoạn) | Tấn công khiến PDP/cache/metadata lookup quá tải hoặc timeout. | Giới hạn tải, timeout, giám sát; lỗi quyền phải fail closed và không làm rơi bỏ kiểm tra. |
| **E – Elevation of privilege** (leo thang quyền) | Viewer tự đặt `role=admin`, service nội bộ dùng quyền đặc biệt, tenant override mở quyền. | Quyền từ nguồn tin cậy, least privilege, policy review/deny invariant; test BFLA và quyền đặc biệt. |

Nên đánh giá **rủi ro cụ thể** cho từng cặp kịch bản–ranh giới. Ví dụ, “một viewer đọc được dữ liệu tenant khác” thường có tác động cao vì phá vỡ cô lập dữ liệu. Đánh giá dựa trên dữ liệu thực tế của hệ thống, độ nhạy tài sản và biện pháp hiện có; không gán mức “critical” tự động cho mọi lỗi thiếu kiểm tra.

## 7. Ví dụ code: kiểm soát trust boundary tại server

Giả sử ứng dụng chỉ cho **owner của tài liệu trong tenant hiện hành** đọc tài liệu đang `ACTIVE`, và tài liệu `RESTRICTED` phải có MFA mức 2. Đoạn TypeScript sau minh họa cách tách dữ liệu chưa tin cậy, quyết định quyền và truy vấn dữ liệu. Các hàm `tokenVerifier`, `principalResolver`, `repository`, `policyEngine`, `audit` và exception là adapter giả định.

```ts
type TrustedPrincipal = {
  subjectId: string;
  activeTenantId: string;
  mfaLevel: number;
};

type DocumentSnapshot = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "ACTIVE" | "ARCHIVED";
  classification: "INTERNAL" | "RESTRICTED";
  authzVersion: number;
};

type PolicyDecision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyVersion: string;
};

async function readDocument(
  bearerToken: string,
  documentIdFromRoute: string,
  tenantIdFromQuery: string | undefined
) {
  // Trust boundary #1: xác minh credential cho đúng API.
  const claims = await tokenVerifier.verify(bearerToken, {
    issuer: "https://id.example.test/",
    audience: "urn:api:documents"
  });

  // Quyền và tenant chỉ lấy từ nguồn đã xác thực/ủy quyền ở server.
  // Không dùng tenantIdFromQuery để quyết định tenant được phép.
  const principal: TrustedPrincipal =
    await principalResolver.resolveVerifiedPrincipal(claims);
  void tenantIdFromQuery; // Chỉ là dữ liệu client, không dùng cho authorization.

  // Trust boundary #2: ID client có thể đoán; metadata từ repository tin cậy.
  const doc: DocumentSnapshot | null =
    await repository.readAuthorizationSnapshot(documentIdFromRoute);
  if (!doc) throw new NotFoundError();

  let decision: PolicyDecision;
  try {
    decision = await policyEngine.evaluate({
      subjectId: principal.subjectId,
      subjectTenantId: principal.activeTenantId,
      mfaLevel: principal.mfaLevel,
      action: "document:read",
      resource: doc
    });
  } catch {
    decision = {
      effect: "ERROR",
      reasonCode: "POLICY_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  await audit.recordAuthorizationDecision({
    subjectId: principal.subjectId,
    action: "document:read",
    resourceId: doc.id,
    resourceTenantId: doc.tenantId,
    decision: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion
  });

  // Trust boundary #3: PEP chặn cả DENY và ERROR.
  if (decision.effect === "ERROR") throw new ServiceUnavailableError();
  if (decision.effect !== "ALLOW") throw new NotFoundError();

  // Trust boundary #4: DB phải bảo vệ lúc dùng dữ liệu (TOCTOU).
  // Policy trong ví dụ chỉ cho owner trong tenant, status ACTIVE;
  // version guard bảo vệ các thuộc tính còn lại (gồm classification).
  const content = await repository.readWithPredicates({
    id: doc.id,
    tenantId: principal.activeTenantId,
    ownerId: principal.subjectId,
    status: "ACTIVE",
    authzVersion: doc.authzVersion
  });
  if (!content) throw new NotFoundError();
  return content;
}
```

Ví dụ trên **không phải mã production đầy đủ**. `policyEngine.evaluate` phải được ràng buộc vào logic thực tế đã công bố: cùng tenant, đúng owner, `ACTIVE`, và MFA đủ cho `RESTRICTED`. `readWithPredicates` chỉ an toàn nếu DB kiểm tra mọi predicate được truyền và `authzVersion` tăng nguyên tử **mỗi khi thuộc tính ảnh hưởng quyền đổi**. Nếu role/entitlement của subject đổi hoặc MFA/session bị thu hồi trong khi request chạy, phải bổ sung cơ chế consistency/kiểm tra tại lúc dùng dữ liệu phù hợp. Không thể dùng một snapshot cũ làm bảo đảm tuyệt đối cho mọi thời điểm.

Nếu backend bị gọi khi thiếu token, token sai audience hoặc issuer, lỗi phải được xử lý ở bước xác thực (thường `401`) và **không cho vào business logic**. Nếu resource bị từ chối, API có thể trả `404` để tránh tiết lộ sự tồn tại; audit nội bộ vẫn ghi `DENY` với reason code phù hợp. Bất kỳ `ERROR` tại PDP/metadata lookup nào phải chặn truy cập thay vì chuyển thành `ALLOW`.

### SQL chống cross-tenant và TOCTOU

Một implementation repository có thể dùng truy vấn có điều kiện trong cùng thời điểm đọc:

```sql
SELECT id, title, body
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :verified_subject_id
  AND status = 'ACTIVE'
  AND authz_version = :checked_version;
```

Query không lấy tenant/owner từ client. Nếu owner hoặc trạng thái tài liệu đổi sau khi PDP tính `ALLOW`, bản ghi không khớp version/điều kiện và không được trả về. Đối với policy có nhánh `viewer`/ACL hoặc quyền quản trị, câu SQL này **phải được điều chỉnh để phản ánh chính xác chính sách**; không mặc định mọi reader đều là owner. Ngoài ra, cần xem xét tính nhất quán khi đọc từ replica bị trễ và đường truy cập khác qua cache, search hay object storage.

## 8. Trust boundary và threat scenario: bản ghi có thể hành động được

Threat model chỉ hữu ích khi chuyển các lo ngại thành **kịch bản, biện pháp và test có thể kiểm chứng**. Một threat record nên có:

```yaml
threat_id: AUTHZ-TB-01
asset: document content
boundary: Client -> Document API -> Document DB
entry_point: GET /documents/{id}
attacker_capability: user hợp lệ của tenant-A có thể đổi id trong URL
precondition: tài liệu của tenant-B tồn tại và ID có thể đoán/thu thập
threat: API dùng role viewer nhưng bỏ qua tenant và quyền trên object
impact: rò rỉ nội dung tài liệu xuyên tenant
control:
  - resolve subject và tenant membership từ server
  - authorize action + object + tenant trước khi trả dữ liệu
  - enforce tenant/owner predicate tại data access
verification:
  - gọi API với tài khoản tenant-A và documentId của tenant-B
  - kiểm tra response không có dữ liệu và DB không bị thay đổi
  - xác minh DENY/audit với policy version
owner: document-api team
```

Đây là **mẫu threat record để học**, không phải bằng chứng có lỗ hổng trong một ứng dụng cụ thể. Những thông tin còn thiếu khi vận hành thực tế có thể gồm mức độ ưu tiên, khả năng khai thác, thời hạn xử lý, trạng thái remediation và bằng chứng kiểm thử.

Một số kịch bản cần chủ động tìm:

| Threat scenario | Ranh giới | Bằng chứng bảo vệ cần thu thập |
|---|---|---|
| User A đổi ID để xem tài liệu user B | Client → API → DB | Negative test object-level, query có điều kiện, không lộ body. |
| User tenant A gửi `tenantId=tenant-B` | Client → tenant resolver → repository | Kiểm tra membership, tenant lấy từ server, dữ liệu trả về đúng scope. |
| Header `X-User-Id: admin` tự khai báo | Client/gateway → backend | Xác thực gateway/assertion, lọc header, gọi trực tiếp backend bị chặn. |
| Access token audience của API A gửi tới API B | Client/service → resource server | API B verify `aud` và từ chối token sai mục đích. |
| Role bị thu hồi nhưng decision cache còn `ALLOW` | IAM/role store → cache → PEP | Invalidation/entitlement version, test sau thu hồi. |
| Worker xử lý job export sau khi quyền bị thu hồi | API → queue → worker → storage | Policy thời điểm chạy, producer auth, predicate tenant, kiểm tra link tải. |
| Service nhận `ALLOW` của request khác | PDP → PEP | Ràng buộc request ID/decision với subject/action/resource/context, kênh PDP xác thực. |
| Policy admin hạ phiên bản hoặc bật rule rộng | Admin UI → policy registry → PDP | Quyền quản trị, approval, immutable version, audit và test diff. |
| Search/CSV export lộ dữ liệu dù detail API chặn | API → index/worker → client | PEP áp dụng cả search/export, lọc tenant/object tại nguồn. |
| Audit log cho phép xem/xuất tenant khác | Auditor API → log store | Authorization trên chính audit API, phân quyền truy vấn và export. |

## 9. Kiểm thử ranh giới bằng cả positive và negative tests

Một bộ test đáng tin cậy cần xác minh **quyết định quyền** cùng **tác động thực tế**. Test trả `403` vẫn có thể thất bại nếu hệ thống đã xuất file hoặc cập nhật DB trước khi chặn.

| Test | Kỳ vọng cần kiểm tra |
|---|---|
| Đúng user, action, tenant, object và context | `ALLOW` và thao tác thành công; audit dùng đúng policy version. |
| User không có vai trò RBAC cần thiết | `DENY`; không sửa/xuất dữ liệu. |
| User có role hợp lệ nhưng khác tenant | `DENY`; không có dữ liệu tenant khác trong body, search, cache hoặc file export. |
| Chủ tài liệu đổi từ A sang B khi A còn cache `ALLOW` | A không tiếp tục đọc được sau thời điểm thu hồi hiệu lực; kiểm tra TOCTOU. |
| Tài liệu chuyển `INTERNAL -> RESTRICTED` và user thiếu MFA | Đánh giá lại ABAC, `DENY` dù session còn hợp lệ. |
| API được gọi trực tiếp, bỏ gateway | Vẫn chỉ nhận credential/assertion đáng tin; không tin header giả. |
| Token hợp lệ nhưng sai `aud` hoặc `iss` | Bị từ chối ở authentication boundary; không thực hiện thao tác. |
| Job bị replay hoặc queue nhận message từ producer không hợp lệ | Worker kiểm tra nguồn và quyền, xử lý idempotency/expiry theo thiết kế. |
| PDP timeout, lỗi registry hoặc metadata lookup | Fail closed, có `ERROR`/metric phù hợp; không dùng default allow. |
| User bình thường gọi endpoint đổi role/policy | API từ chối dù frontend ẩn chức năng; có audit phù hợp. |

Ngoài test API đơn lẻ, dùng **hai tài khoản/tenant có dữ liệu tương tự nhưng ID khác nhau**, thử mọi đường vào liên quan: detail, list, search, batch, download, export, job, gRPC và WebSocket. Khi test tenant isolation, cần kiểm tra cả các trường phụ như `totalCount`, autocomplete, tên file, thông báo lỗi hoặc timing có thể tiết lộ sự tồn tại của resource.

### Bài thực hành: đánh dấu trust boundary

Một hệ thống xuất báo cáo có luồng sau:

```text
Browser -> POST /exports { tenantId, reportId }
      -> API kiểm tra token đăng nhập
      -> API gửi { userId, tenantId, reportId } vào queue
      -> Worker đọc reportId từ DB và ghi CSV lên object storage
      -> Browser tải CSV bằng URL trả về
```

**Yêu cầu:** nêu ít nhất bốn ranh giới cần bảo vệ và đề xuất cách kiểm chứng chúng.

**Gợi ý lời giải:** (1) Browser → API: `tenantId/reportId` là input không tin; API phải xác minh tenant membership và quyền `report:export` trên report. (2) API → queue: producer cần quyền ghi, message có nguồn gốc và schema kiểm tra được; `userId` không được tin chỉ vì có trong payload. (3) Queue → worker: worker phải xác minh quyền theo chính sách về thời điểm thực thi, giới hạn tenant trong truy vấn DB và xử lý replay/idempotency. (4) Worker → object storage: bucket/key/prefix, quyền ghi và URL tải phải theo đúng tenant/user; tránh file công khai không giới hạn. (5) Browser → download: thời hạn URL và phạm vi được cấp phải phù hợp, có cơ chế thu hồi khi yêu cầu bảo mật cần. Test bằng user tenant A cố xuất report tenant B, sau đó xác minh không có CSV chứa dữ liệu B và không có URL tải được sử dụng trái quyền.

## 10. Checklist threat modeling trước khi triển khai

1. **Có DFD thực tế:** liệt kê entry point, dịch vụ, queue, cache, search, DB, object storage và policy service; gắn nhãn từng trust boundary.
2. **Biết nguồn gốc mọi thuộc tính quyền:** subject từ authentication, action từ endpoint nghiệp vụ, resource từ nguồn tin cậy, context từ cơ chế xác minh phù hợp.
3. **Xác định PEP/PDP cho từng đường thực thi:** API, background job, service-to-service, search, export và tầng dữ liệu; không dựa vào kiểm tra UI.
4. **Kiểm soát tenant và object:** truy vấn/data access giữ ranh giới tenant, ownership/ACL và xử lý TOCTOU, cache stale.
5. **Xác thực quan hệ giữa dịch vụ:** gateway header không giả mạo được, token đúng issuer/audience, delegation và service identity được ràng buộc scope.
6. **Chủ động phân tích lỗi:** PDP/cache/queue/metadata lỗi phải không mở quyền; có quy định consistency và độ trễ thu hồi.
7. **Bảo vệ đường quản trị và audit:** thay policy/role, xem log, tải export đều có authorization và dấu vết.
8. **Có threat record và test thực tế:** mỗi rủi ro quan trọng có kịch bản, chủ sở hữu, biện pháp, kiểm thử phủ định và cách xác nhận không rò rỉ/tác động dữ liệu.

**Trust boundary** giúp biến sơ đồ kiến trúc thành một bản đồ về **những giả định bảo mật cần được kiểm chứng**. Trong phân quyền, mỗi lần dữ liệu hoặc quyền hạn vượt qua ranh giới phải có bằng chứng rõ ràng về subject, action, resource và context, có PEP chặn đúng lúc, và có kiểm thử chứng minh các đường truy cập trái quyền không thể vượt qua.
