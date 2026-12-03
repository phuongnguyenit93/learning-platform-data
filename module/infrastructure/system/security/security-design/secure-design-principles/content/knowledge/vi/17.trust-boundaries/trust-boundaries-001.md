# Trust Boundary là gì? Nhận diện và bảo vệ ranh giới tin cậy trong thiết kế hệ thống

Một ứng dụng web có thể hoạt động đúng trong các bài kiểm thử thông thường nhưng vẫn bị vượt quyền nếu backend **tin một trường `isAdmin` do trình duyệt gửi**, hoặc nếu worker **tin nội dung message trong hàng đợi** như một quyết định đã được phê duyệt. Ở cả hai trường hợp, thông tin xuất phát từ một vùng có mức tin cậy thấp đã được **nâng thành thẩm quyền** ở vùng có quyền cao mà không qua kiểm chứng thích hợp.

**Trust boundary (ranh giới tin cậy)** là **ranh giới giữa những thành phần, chủ thể, môi trường hoặc dữ liệu có giả định tin cậy và quyền hạn khác nhau**. Khi dữ liệu, yêu cầu hoặc quyền thực thi đi qua ranh giới ấy, hệ thống phải xác định **ai đang đưa thông tin vào, thông tin nào có thể tin, hành động nào được phép và kiểm soát nào bắt buộc trước khi sử dụng**.

Trong chương **Trust Boundaries** của module **Secure Design Principles**, hiểu và xác định trust boundary là kỹ năng nền tảng để áp dụng **least privilege (đặc quyền tối thiểu), secure defaults (mặc định an toàn), fail secure (xử lý lỗi bảo vệ hệ thống), defense in depth (phòng vệ chiều sâu)** và giảm **attack surface**. Đây cũng là một phần quan trọng của **threat modeling và đánh giá quyết định kiến trúc trước khi triển khai**.

**Mục tiêu học tập:** sau bài này, người học có thể giải thích trust boundary bằng ví dụ, phân biệt boundary với trust zone và network perimeter, xác định đường đi của dữ liệu/quyền trên sơ đồ DFD, phát hiện chỗ hệ thống tin sai nguồn, thiết kế kiểm soát khi vượt ranh giới, thử các trường hợp lỗi và ghi nhận bằng chứng review kiến trúc.

## 1. Trust boundary: định nghĩa qua ba thành phần

Để tìm một trust boundary, hãy hỏi ba điều:

1. **Hai phía là ai?** Ví dụ trình duyệt của người dùng và API; API và cơ sở dữ liệu; service A và service B; pipeline triển khai và production; tenant A và tenant B.
2. **Mức quyền và giả định có khác nhau không?** Trình duyệt có thể sửa mọi request; API có credential đọc DB; worker có quyền tạo file; KMS có quyền giải mã khóa; operator có thể đổi cấu hình.
3. **Có gì vượt qua ranh giới?** Dữ liệu, danh tính được tuyên bố, token, quyền thực thi, tệp, message, kết quả truy vấn, cấu hình hoặc một side effect.

Nếu một input hoặc kết quả chưa được xác minh ở phía ít tin cậy được sử dụng như **dữ liệu đã xác thực, quyết định phân quyền, đường dẫn hệ thống hoặc lệnh thực thi** ở phía có nhiều quyền hơn, đó là nơi cần kiểm soát.

### Ví dụ đơn giản

Người dùng gọi:

```http
POST /api/orders/842/approve
Authorization: Bearer <access-token>
Content-Type: application/json

{"approverId":"ceo","approved":true}
```

API **không thể** chấp nhận yêu cầu phê duyệt chỉ vì body ghi `approved: true`. Thay vì vậy, backend phải xác minh danh tính từ bằng chứng xác thực hợp lệ, đánh giá actor có quyền `order.approve` trên **đơn 842**, kiểm tra trạng thái và quy tắc nghiệp vụ rồi mới tạo tác dụng phụ. Khi backend cho trường `approverId` từ request tự xác định người phê duyệt, nó đã **đánh đồng một lời khai với thẩm quyền**.

### Nguồn tin cậy không phải thuộc tính cố định

Một hệ thống bên ngoài không mặc nhiên hoàn toàn đáng tin hoặc hoàn toàn vô giá trị. Ta có thể **tin một thông tin cụ thể** sau khi kiểm chứng nhưng **không tin những thông tin khác**:

| Nguồn | Có thể xác minh/tin điều gì? | Không được tự suy ra |
| --- | --- | --- |
| Access token được kiểm tra đúng | Danh tính, issuer/audience, thời hạn và các claim được ký phù hợp | Quyền trên mọi đối tượng, role ở tenant khác hoặc quyền còn hiệu lực mãi mãi |
| Webhook có chữ ký hợp lệ | Bản tin đến từ bên giữ khóa ký tương ứng, nội dung được bảo vệ toàn vẹn theo giao thức | Trạng thái nghiệp vụ được phép chuyển, event chưa từng được xử lý |
| Message trong queue có ACL | Broker chỉ cho những producer được cấp quyền đưa message vào luồng tương ứng | Mọi trường trong message đều đúng hoặc job đã được authorize |
| Dữ liệu do DB trả về | Bản ghi được lưu trong DB tại thời điểm truy vấn | Dữ liệu luôn đúng tenant, không bị nhiễm input cũ hoặc được phép đưa cho người gọi |
| TLS/mTLS kết nối service | Kênh và danh tính peer theo chứng thư được kiểm chứng | Peer có quyền thực hiện tất cả hành động nghiệp vụ |
| Container/namespace riêng | Một số ranh giới tài nguyên và hệ điều hành nếu cấu hình đúng | Không có đường thoát, không dùng chung kernel hoặc quyền cloud |

**Tin cậy là quan hệ theo mục đích và phạm vi**, không phải nhãn `trusted=true` gắn cho cả mạng hoặc dịch vụ.

## 2. Trust boundary khác Trust Zone, API Boundary và Network Boundary

Các thuật ngữ liên quan thường xuất hiện trên cùng sơ đồ nhưng không đồng nghĩa.

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Trust zone / security domain** | Vùng có tập giả định và chính sách tương đối thống nhất | Client Internet; backend runtime; private data plane; admin/control plane |
| **Trust boundary** | Nơi giao tiếp/chuyển quyền giữa hai vùng có giả định khác nhau | Trình duyệt gửi request vào API; worker ghi object storage |
| **Network boundary** | Ranh giới kết nối/định tuyến, thường được firewall hoặc NetworkPolicy kiểm soát | Internet → VPC; namespace A → B |
| **API boundary** | Điểm cung cấp hợp đồng gọi và nhận dữ liệu | REST/RPC endpoint, webhook, SDK |
| **Privilege boundary** | Nơi actor ít quyền tác động tới chức năng/quyền cao hơn | API user → worker có service credential; app → KMS |
| **Data classification boundary** | Nơi thông tin chuyển sang phạm vi nhạy cảm hoặc người nhận khác | Thông tin nội bộ → export/download; log → dashboard đối tác |

**Một mạng “nội bộ” không tự là một trust zone đồng nhất.** Service A và B trong cùng VPC có thể xử lý dữ liệu của hai tenant hoặc có quyền rất khác nhau. Một API công khai có thể yêu cầu cả authentication lẫn authorization; một API chỉ chạy trong private network vẫn phải kiểm tra quyền nghiệp vụ khi các caller có phạm vi quyền khác nhau.

### Boundary là khái niệm kiến trúc, không chỉ là đường viền trên sơ đồ

Vẽ một hình chữ nhật bao quanh “backend” giúp minh họa, nhưng **không chứng minh** nơi đó có kiểm soát. Cần chỉ rõ endpoint, middleware, identity verifier, policy enforcement point (PEP), IAM, database constraints hoặc validation thực sự **chặn được thao tác vượt quyền**.

Ngược lại, một ranh giới **có thể tồn tại trong cùng một process**: dữ liệu do người dùng cung cấp đi vào parser hoặc template engine; mã plugin không tin cậy gọi host API; một service xử lý nhiều tenant dùng chung memory/cache. Không có firewall bên ngoài không có nghĩa không tồn tại trust boundary.

## 3. Vì sao ranh giới tin cậy quan trọng?

Phần lớn lỗi kiến trúc ở ranh giới xuất hiện khi hệ thống **đánh giá quá cao độ tin cậy của một phía**:

- **Client-side authorization:** ẩn nút quản trị trong UI nhưng backend cho phép request trực tiếp.
- **Header spoofing:** backend tin `X-User-Id`, `X-Tenant-Id` hoặc `X-Admin` được client gửi mà không được gateway đáng tin xác minh.
- **BOLA/IDOR:** user hợp lệ tự thay ID để truy cập đối tượng khác vì backend chỉ kiểm tra đã login.
- **Untrusted deserialization:** dữ liệu tải lên được deserialize hoặc giải nén bằng parser có khả năng thực hiện hành động nguy hiểm.
- **SSRF:** người dùng điều khiển URL mà backend quyền cao truy cập, dẫn tới mạng nội bộ, metadata/credential hoặc dịch vụ của bên khác.
- **Queue/job forgery:** worker dùng quyền rộng tin message có `approved: true` hoặc tenant tự khai.
- **Cross-tenant cache leakage:** cache key không có tenant, phục vụ dữ liệu B cho A.
- **Control-plane bypass:** một role triển khai hoặc support có thể sửa IAM, policy, routing hoặc backup mà không có kiểm soát thay đổi.

Nhận diện boundary sớm giúp người thiết kế đặt câu hỏi **“thông tin nào phải được xác minh trước khi chuyển sang phạm vi quyền cao hơn?”**, thay vì chỉ đợi pentest phát hiện một endpoint cụ thể.

## 4. Những bất biến cần có ở mỗi trust boundary

Một **security invariant** là điều phải tiếp tục đúng qua mọi đường thực thi và trường hợp lỗi trong phạm vi đã chọn.

> **TB-01 — Identity:** Không biến một `userId`, role hoặc tenant tự khai thành principal đã xác thực nếu thiếu bằng chứng xác thực và kiểm tra cần thiết.

> **TB-02 — Authorization:** Không biến “có phiên” thành quyền tác động lên mọi resource. Quyền phụ thuộc actor, action, resource và context đã xác minh.

> **TB-03 — Data integrity:** Input từ vùng ít tin cậy không được trở thành SQL, lệnh hệ thống, đường dẫn, policy hoặc quyết định nghiệp vụ mà không có kiểm soát phù hợp.

> **TB-04 — Output confidentiality:** Dữ liệu nhạy cảm không vượt sang bên nhận ít quyền hơn, kể cả qua response, download, log, error, cache, analytics hoặc metadata.

> **TB-05 — Asynchronous flow:** Job, webhook và event chỉ được thực thi theo scope/quyền/trạng thái đã xác minh; một message tự thân không phải `Permit`.

> **TB-06 — Failure behavior:** Thiếu định danh, timeout, policy lỗi, parse lỗi hoặc context không rõ phải dừng/hoãn thao tác nhạy cảm; không fallback sang admin/global scope.

> **TB-07 — Privilege separation:** Khi một thành phần ít quyền bị chiếm, quyền IAM/DB/storage/secret của nó không tự mở toàn bộ dữ liệu hoặc control plane.

> **TB-08 — Auditability:** Các quyết định và hành động quan trọng có bằng chứng thích hợp mà không ghi lộ secret hoặc dữ liệu nhạy cảm không cần thiết.

Các bất biến cần đi kèm **phạm vi**. Ví dụ, website công khai có thể trả nội dung cho người chưa xác thực; nhưng điều đó không cho phép trả báo cáo riêng tư. Trust boundary không đồng nghĩa mọi dữ liệu bắt buộc phải được xác thực mới có thể sử dụng.

## 5. Vẽ Data Flow Diagram (DFD) để tìm boundary

**Data Flow Diagram** là cách hữu ích để diễn đạt một hệ thống trước khi triển khai. Mô hình phổ biến gồm:

- **External entity:** trình duyệt, ứng dụng đối tác, người vận hành hoặc dịch vụ ngoài.
- **Process:** API, worker, identity service, payment service, parser, policy engine.
- **Data store:** database, object storage, cache, queue/job registry, secret store.
- **Data flow:** HTTP request, event, file, DB query, token, policy result hoặc thông điệp điều khiển.
- **Trust boundary:** đường phân cách các vùng có giả định và đặc quyền khác nhau.

### Ví dụ: ứng dụng xuất báo cáo nhiều tenant

```mermaid
flowchart TD
    EXT["External: client A/B<br/>input chưa tin cậy"] --> EDGE["Entry: API / gateway"]
    EDGE --> ID["Identity + membership verification"]
    EDGE --> API["Business API / PEP"]
    API --> PDP["PDP / authorization"]
    API --> DB[("DB: báo cáo và tenant scope")]
    API --> Q["Job registry / queue"]
    Q --> WORKER["Worker identity riêng<br/>kiểm chứng job và scope"]
    WORKER --> DB
    WORKER --> OBJ[("Private object storage")]
    EXT --> DOWNLOAD["Download API / quyền tải"]
    DOWNLOAD --> OBJ
    OPS["Operator / control plane"] --> POLICY["IAM / config / policy"]
    POLICY --> API
    POLICY --> WORKER
```

Trong sơ đồ này có ít nhất bốn **kiểu boundary**: client–API; API–nơi giữ data; queue–worker; và control plane–data plane. Người review cần **đánh dấu boundary trên từng mũi tên có thay đổi quyền**, không chỉ trên đường đi Internet.

### Bảng ghi chú đi kèm sơ đồ

| Flow qua boundary | Dữ liệu/đặc quyền chuyển qua | Kiểm soát bắt buộc | Hành vi khi lỗi |
| --- | --- | --- | --- |
| Client → API | Token, ID tài nguyên, tenant selector, JSON | Xác thực, membership, schema, authz theo object/action | Từ chối, không side effect |
| API → DB | Query với phạm vi tenant | Truy vấn scoped, quyền DB hẹp, RLS khi phù hợp | Không bỏ filter để thử lại |
| API → Queue | Job ID, actor, action, resource, tenant | Chỉ nguồn đáng tin được tạo job có scope | Không enqueue nếu chưa được duyệt |
| Queue → Worker | Message và ngữ cảnh tác vụ | Kiểm tra job từ nguồn tin cậy, trạng thái, scope và quyền | Hold/reject job |
| Worker → Storage | Tệp kết quả và metadata | Quyền ghi private, giới hạn object/prefix | Không phát hành output sai |
| Download → User | Nội dung báo cáo riêng tư | Quyền tải hiện hành hoặc capability hợp lệ | Không tiết lộ tệp |
| Operator → Config | IAM, policy, routing | Phân quyền quản trị, phê duyệt, audit | Rollback/dừng thay đổi nguy hiểm |

**Bảng điều kiện đủ:** với mỗi mũi tên liên quan dữ liệu nhạy cảm hoặc hành động đặc quyền, reviewer phải xác định được **nguồn nào là authority**, **cái gì cần xác minh**, **ai cưỡng chế** và **kết quả từ chối**. Mũi tên không có người chịu trách nhiệm kiểm soát là khoảng trống cần làm rõ.

## 6. Vượt boundary từ Client vào API: kiểm chứng danh tính, tenant và quyền

Browser và mobile app **không phải môi trường tin cậy chỉ vì do cùng nhóm phát triển phát hành**. Người dùng có thể sửa request, proxy HTTP, replay token, thay tham số, bỏ qua frontend hoặc tự viết client. Một backend an toàn không lấy quyết định đặc quyền từ UI state.

### 6.1. Phân biệt lời khai, chứng cứ và quyết định quyền

Giả sử endpoint nhận:

```json
{
  "tenantId": "tenant-B",
  "reportId": "R-42",
  "role": "admin",
  "exportAllowed": true
}
```

Đây là **request data**, không phải quyết định ủy quyền. Ba bước khác nhau phải diễn ra:

1. **Authentication:** danh tính nào đang dùng credential hợp lệ, token có issuer/audience/expiry phù hợp?
2. **Tenant binding:** người đó có quyền hoạt động trong tenant đã chọn hay không?
3. **Authorization:** với actor và tenant đã được xác minh, có quyền `report.export` trên **đúng** báo cáo R-42 ở trạng thái hiện hành hay không?

Một user có quyền ở tenant A không vì thế có quyền ở tenant B. Một user đã login không đương nhiên được đọc mọi ID.

### 6.2. Ví dụ TypeScript: chuyển input chưa tin cậy thành context đã xác minh

```ts
type VerifiedContext = {
  principalId: string;
  tenantId: string;
  membershipVersion: number;
};

type Decision = "PERMIT" | "DENY" | "INDETERMINATE";

// Đây là mã giả minh họa, không phải thư viện/framework có sẵn.
async function exportReport(request: Request, reportId: string) {
  const principal = await identity.requireVerifiedPrincipal(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  // Client được đề xuất tenant, không được tự xác nhận membership.
  const selectedTenant = parseTenantSelector(request);
  const context: VerifiedContext | null =
    await membership.resolveForPrincipal(principal, selectedTenant);
  if (!context) return response(403, { code: "TENANT_FORBIDDEN" });

  const report = await reports.findWithinTenant({
    tenantId: context.tenantId,
    reportId
  });
  if (!report) return response(404, { code: "NOT_FOUND" });

  let decision: Decision;
  try {
    decision = await policy.evaluate({
      subject: context.principalId,
      tenantId: context.tenantId,
      action: "report.export",
      resource: report.id,
      state: report.state
    });
  } catch {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }

  if (decision === "INDETERMINATE") {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }
  if (decision !== "PERMIT") {
    return response(403, { code: "FORBIDDEN" });
  }

  const job = await jobs.createScoped({
    requestedBy: context.principalId,
    tenantId: context.tenantId,
    action: "report.export",
    reportId: report.id,
    expectedVersion: report.version
  });
  return response(202, { jobId: job.id });
}
```

**Điểm kiểm tra khi review:** `resolveForPrincipal` không tin header tự khai; `findWithinTenant` thật sự scope truy vấn; kiểm soát quyền nằm ở backend; chỉ `PERMIT` hợp lệ mới tạo job; và quyền tạo job của service account không tự mở scope toàn cục. Nếu service có API `GET /exports/{jobId}/download`, đường tải cần kiểm soát riêng, không mặc định biết job ID là đủ.

### 6.3. Vì sao đặt middleware không chứng minh đã bảo vệ hết?

Middleware authentication có thể chạy trên `/v2` nhưng thiếu ở `/v1`, GraphQL resolver, RPC hoặc một route debug. **Non-bypassability** yêu cầu mọi đường dẫn tới cùng dữ liệu và side effect đều chịu kiểm soát tương ứng. Phải có kiểm thử **route inventory và các đường thay thế**, không chỉ nhìn một controller.

## 7. Input Boundary: dữ liệu hợp lệ về cú pháp chưa chắc an toàn về ngữ nghĩa

Khi dữ liệu đi vào process, nó chuyển từ **biểu diễn do bên ngoài kiểm soát** thành cấu trúc mà code dựa vào. Đây là ranh giới đặc biệt quan trọng với JSON, XML, file nén, template, SQL, shell, URL, ảnh hoặc các định dạng phức tạp.

### 7.1. Các lớp kiểm tra không giống nhau

| Loại kiểm tra | Ví dụ | Điều chưa được chứng minh |
| --- | --- | --- |
| **Parsing** | JSON là cú pháp hợp lệ | Field có quyền hợp lệ hoặc không gây side effect |
| **Schema validation** | `count` là số nguyên 1–100 | User có quyền dùng hành động hoặc resource đó |
| **Canonicalization** | Đường dẫn được chuẩn hóa theo quy tắc | Đường dẫn đích nằm trong thư mục được cho phép |
| **Authorization** | Actor có `document.read` trên document X | Nội dung document X an toàn để dùng như lệnh/code |
| **Content handling** | File là PDF/ảnh theo kiểm tra định dạng | Parser không có lỗi, file không chứa nội dung độc hại |
| **Output encoding** | Text được escape theo ngữ cảnh HTML | Mọi trường trong response có thể công bố hoặc đã được cấp quyền |

Một request có `tenantId` đúng định dạng UUID vẫn có thể trỏ tenant của người khác; **schema validation không thay authorization**. Một payload có chữ ký hợp lệ vẫn có thể yêu cầu chuyển trạng thái nghiệp vụ không hợp lệ.

### 7.2. Những câu hỏi cho parser và canonicalization

- Có giới hạn **kích thước bytes, độ sâu, số phần tử và CPU/time/memory** trước khi parse không?
- Hệ thống có **nhiều parser hoặc kiểu encoding** dẫn đến gateway và backend hiểu request khác nhau không?
- File/path/URL có được chuẩn hóa theo một quy tắc nhất quán trước bước xác minh phạm vi không?
- Khi trường không biết, duplicate JSON keys hoặc nội dung sai type xuất hiện, hệ thống **reject hay diễn giải tùy tiện**?
- Có parse XML với tính năng nguy hiểm không cần thiết, cho phép giải nén quá mức hoặc dùng serialization của đối tượng không tin cậy không?
- Nếu parser lỗi, có fallback sang cơ chế ít an toàn hơn để “cố xử lý” không?

**Giảm attack surface** có thể hiệu quả hơn việc xây parser/format dự phòng quá phức tạp. Chỉ hỗ trợ định dạng nghiệp vụ thực sự cần và test các đường lỗi trước khi nhận file của bên ngoài.

### 7.3. Bảo vệ việc dùng dữ liệu làm câu lệnh

```ts
// SAI: ghép trực tiếp input vào câu SQL.
const sqlUnsafe = "SELECT * FROM reports WHERE id = '" + reportId + "'";

// ĐÚNG HƠN: query có tham số và scope đã được xác minh.
const report = await db.query(
  "SELECT id, tenant_id FROM reports WHERE id = $1 AND tenant_id = $2",
  [reportId, verifiedContext.tenantId]
);
```

Parameterized query giảm SQL injection, nhưng **không tự chứng minh scope được xác minh**; `verifiedContext` phải được tạo từ nguồn đáng tin. Tương tự, không ghép input của người dùng thành shell command, dynamic code hoặc cấu hình IAM với quyền rộng.

## 8. Service-to-Service Boundary: mạng nội bộ không đồng nghĩa mọi caller đáng tin

Microservice A gọi Microservice B qua private network. Hai bên có thể do cùng công ty vận hành, nhưng **năng lực và quyền nghiệp vụ khác nhau**.

**Nhầm lẫn phổ biến:** “A dùng mTLS nên B tin luôn `X-User-Is-Admin` do A gửi”. mTLS có thể giúp B biết **danh tính workload A**, nhưng không tự chứng minh một user cụ thể **được quyền thực hiện action trên resource**. Nếu A phục vụ nhiều tenant hoặc bị chiếm, B có thể trở thành **confused deputy**: thành phần có quyền cao bị lợi dụng để thực hiện yêu cầu ngoài quyền caller.

### Hợp đồng khi vượt service boundary

1. **Peer identity:** B xác thực workload A bằng cơ chế phù hợp (mTLS, workload identity, token có audience/scope).
2. **Delegated authority:** nếu B hành động thay người dùng, có bằng chứng/ủy quyền phù hợp cho **principal, tenant, action và mục tiêu**; không chỉ tin header text.
3. **Resource authorization:** B kiểm tra quyền tại điểm sử dụng, không tự coi “A đã kiểm tra rồi” là bảo đảm vĩnh viễn khi có các đường gọi khác.
4. **Least privilege:** credential của A chỉ được gọi những API B cần; B không mặc định mở admin endpoint cho toàn VPC.
5. **Replay/expiry:** delegated token, request hoặc công việc có thời hạn, audience và cơ chế thu hồi phù hợp.
6. **Error handling:** thiếu bằng chứng hoặc phụ thuộc quyền lỗi không dẫn đến thực thi.

Đối với hệ thống có một **trusted API gateway** phát hành identity context, backend có thể chấp nhận header do gateway đặt **chỉ khi** có bảo đảm backend không bị client gọi trực tiếp, header từ client bị loại bỏ/ghi đè và kết nối gateway → backend được xác thực. Quy tắc này cần kiểm tra bằng cấu hình và test bypass, không chỉ bằng tài liệu.

## 9. Queue và Worker: boundary giữa “một yêu cầu” và “một hành động”

Một message trong hàng đợi thường được xử lý sau, trên tiến trình khác, với **quyền dịch vụ lớn hơn user gửi request**. Boundary không nằm riêng ở network; nó nằm tại thời điểm dữ liệu từ queue được biến thành lệnh đọc DB, gửi email hoặc tạo tệp.

```json
{
  "jobId": "job-28",
  "tenantId": "tenant-B",
  "reportId": "R-42",
  "approved": true
}
```

Message trên **không tự chứng minh** job hợp lệ. Nếu một producer bị chiếm hoặc có quyền publish sai, trường `approved` là một lời khai có thể bị giả.

### Quy trình xử lý đúng boundary

```mermaid
sequenceDiagram
    actor C as Client
    participant API as API/PEP
    participant R as Trusted Job Registry
    participant Q as Queue
    participant W as Worker
    participant P as Policy/DB
    participant S as Private Storage
    C->>API: Request export
    API->>P: Xác minh actor, tenant, quyền và resource
    P-->>API: Permit
    API->>R: Lưu job scoped, trạng thái, version
    API->>Q: Enqueue jobId
    Q->>W: JobId
    W->>R: Đọc job từ nguồn tin cậy
    W->>P: Kiểm tra scope/hiệu lực trước khi thực thi
    alt Hợp lệ
        W->>S: Tạo tệp private
        W->>R: Mark READY nếu job/state không đổi
    else Không hợp lệ hoặc không xác minh được
        W->>R: HOLD/REJECT, không phát hành kết quả
    end
```

**Các điều kiện bổ sung:** chỉ producer phù hợp được tạo job, worker có quyền DB/storage giới hạn, job transition dùng transaction/lease/idempotency, đầu ra giữ private nếu commit thất bại, và đường download kiểm tra quyền theo chính sách. Nếu người dùng bị thu hồi quyền giữa lúc tạo và lúc chạy job, phải có **quy tắc hiệu lực grant** được xác định, không ngầm dùng quyền cũ vô hạn.

### Chống trust-context leakage

Worker chung có thể xử lý A ngay sau B. Nếu tenant context được lưu trong biến global, connection pool không reset, hay thư mục tạm không dọn, dữ liệu B có thể xuất hiện trong kết quả A. Mọi job phải mang context đáng tin theo **vòng đời riêng**, có cơ chế reset và test nhiều job xen kẽ.

## 10. Webhook Boundary: xác minh nguồn chưa đủ để tin kết quả nghiệp vụ

Webhook từ bên ngoài có thể là cơ chế tích hợp hợp lệ, nhưng request vẫn đi qua ranh giới giữa **hệ thống đối tác và ứng dụng nội bộ**. Một `{"paid":true}` không thể tự cập nhật giao dịch nếu chưa kiểm tra nguồn, toàn vẹn và quan hệ nghiệp vụ.

### Các điều kiện nên mô tả trong hợp đồng webhook

- **Nguồn và toàn vẹn:** xác minh chữ ký/MAC hoặc cơ chế xác thực phù hợp trên những bytes được đặc tả; bảo vệ khóa và rotation.
- **Thời hạn/chống replay:** timestamp, event ID, deduplication, giới hạn cửa sổ thời gian; xử lý trùng và sai thứ tự.
- **Bối cảnh tài nguyên:** event thuộc tài khoản đối tác, merchant, tenant và giao dịch nào; không tin một ID đơn lẻ chưa đối chiếu.
- **State transition:** event có chữ ký hợp lệ không tự cho phép `PENDING → PAID` nếu số tiền, currency hoặc trạng thái đối soát sai.
- **Idempotency và side effects:** event đến hai lần không gây cấp hàng hoặc chuyển tiền hai lần ngoài quy tắc.
- **Mã lỗi và audit:** client nhận lỗi tổng quát nhưng nội bộ có đủ bằng chứng điều tra mà không ghi lộ secret.

**Xác thực tính toàn vẹn của message** là một kiểm soát của boundary; **ủy quyền thay đổi trạng thái** là kiểm soát khác. Cần cả hai vì ngay cả đối tác hợp lệ cũng có thể gửi dữ liệu lỗi, replay hoặc tham chiếu sai tài khoản.

## 11. Outbound Boundary và SSRF: server có quyền mạnh nhận URL từ client

Ranh giới tin cậy cũng xuất hiện khi **server chủ động kết nối ra ngoài**. Ví dụ, ứng dụng có tính năng “nhập tài liệu từ URL”:

```http
POST /imports/from-url
Content-Type: application/json

{"sourceUrl":"https://example.invalid/document.pdf"}
```

Nếu server có quyền kết nối private network hoặc dịch vụ metadata cloud, việc **client được tự chọn URL** có thể khiến server trở thành **confused deputy**. Rủi ro **Server-Side Request Forgery (SSRF)** không chỉ là đọc URL lạ, mà là mượn **vị trí mạng và quyền thực thi của backend** để truy cập nơi client không được phép.

### Những lớp kiểm soát cần xem xét

| Boundary | Quy tắc cần làm rõ |
| --- | --- |
| **User input → URL parser** | Chỉ cho phép scheme cần thiết, giới hạn URL, credentials, port và cú pháp |
| **Domain/DNS → network destination** | Xác minh địa chỉ đích theo policy; không chỉ kiểm tra chuỗi hostname |
| **Redirect → destination mới** | Kiểm tra lại mỗi đích sau redirect; nếu không cần thì tắt redirect |
| **Backend → internal network** | Egress firewall/proxy và quyền network giới hạn; không cho chạm metadata/admin endpoint không cần |
| **Remote response → parser** | Giới hạn time/size/content-type, chống file nén quá mức, không thực thi nội dung |
| **Stored result → user** | Chỉ công bố file đã qua kiểm tra và đúng quyền; không để nội dung bị đưa vào log/response sai phạm vi |

**DNS rebinding, địa chỉ IP dưới các biểu diễn khác nhau, redirect và chênh lệch giữa bước kiểm tra với lúc kết nối** là các tình huống phải được xét trong thiết kế. Khi nhu cầu chỉ là nhập từ các nguồn đối tác cố định, **allowlist domain/endpoint và egress được giới hạn** thường dễ đánh giá hơn “cho phép mọi URL công cộng”.

### Một sơ đồ quyết định rút gọn

```mermaid
flowchart TD
    INPUT["URL chưa tin cậy"] --> PARSE["Parse, validate scheme/port/host"]
    PARSE --> POLICY{"Nguồn có được phép?"}
    POLICY -->|"Không"| BLOCK["Reject"]
    POLICY -->|"Có"| NETWORK["Egress policy / proxy kiểm soát điểm đến"]
    NETWORK --> RESPONSE["Giới hạn bytes, time, type; parse an toàn"]
    RESPONSE --> STORE["Lưu private / kiểm tra trước phát hành"]
```

Không nên tuyên bố **“đã chặn SSRF” chỉ bằng regex kiểm tra URL**. Cần kiểm chứng DNS, redirect, IP đích thực, đường kết nối ra ngoài và quyền nội mạng của tiến trình.

## 12. Data Boundary: database, object storage, cache và kết quả đầu ra

### 12.1. Dữ liệu đã lưu không tự có cùng quyền với người đọc

Một bản ghi trong DB có thể chứa dữ liệu do client hoặc đối tác gửi trước đó. Khi service đọc lại, dữ liệu **không biến thành đáng tin về ngữ nghĩa** chỉ vì đã được lưu trong bảng nội bộ. Ví dụ, tên file, email người nhận, markdown, HTML hoặc URL trong bản ghi vẫn cần validation/encoding trước khi dùng ở ngữ cảnh khác.

Tương tự, một kết quả query hợp lệ về mặt SQL có thể chứa dữ liệu của **tenant B** trong khi request thuộc **tenant A** nếu lớp data access thiếu tenant scope.

### 12.2. Quyền thực thi bên dưới API

Ở mô hình DB chung, kiểm tra quyền ở controller có thể kết hợp với query scoped và Row-Level Security (RLS) khi phù hợp. Nhưng cần hiểu giới hạn:

```sql
-- Truy vấn minh họa ràng buộc tenant với dữ liệu đã xác minh.
SELECT id, tenant_id, title
FROM reports
WHERE id = $1
  AND tenant_id = $2;
```

- `$2` phải là tenant context được backend xác minh, **không phải header tự khai**.
- Runtime role nên không có quyền admin, superuser, `BYPASSRLS` hoặc quyền sửa policy không cần thiết.
- Một RLS policy dựa vào biến session tùy chỉnh có thể bị phá nếu cùng DB role cho phép chạy SQL tùy ý và đổi biến đó; phải xem **nguồn context và quyền hiệu dụng**.
- Với connection pool, tenant context phải được thiết lập/thu hồi đúng theo **transaction và kết nối thực tế**; không lây giữa hai request.
- Backup, ETL, báo cáo, migration và support tool là **đường qua boundary riêng** nếu dùng credential khác, không tự được bảo vệ bởi controller.

### 12.3. Storage và capability

Một PDF ở bucket dùng chung không được trở thành public chỉ vì tên file khó đoán. Đường API tải cần **xác thực/ủy quyền trên đúng đối tượng**, hoặc sử dụng **signed URL/bearer capability** được thiết kế rõ về quyền, phạm vi, thời hạn và khả năng thu hồi.

**Capability URL không mặc nhiên là bypass**: nếu quyền được biểu diễn chính bằng URL không thể giả mạo, người giữ URL được cấp một capability có giới hạn theo chính sách. Nhưng việc phát hành URL phải được authorize; token có thể bị lộ qua log/referrer/email; và việc thu hồi trong thời gian còn hiệu lực phải được đánh giá.

### 12.4. Output và metadata

**Dữ liệu đi ra khỏi hệ thống cũng vượt boundary.** Response projection, field-level authorization, output encoding, cache-control, log redaction và chính sách chia sẻ là các kiểm soát tương ứng. Một lỗi trả stack trace chứa token, một endpoint `count` hé lộ số khách hàng khác tenant, hoặc CDN trả response private giữa hai người dùng đều là lỗi ranh giới thông tin.

| Dữ liệu rời vùng bảo vệ | Điểm cần kiểm tra |
| --- | --- |
| JSON API | Chỉ trường đã cho phép; không serialize model nội bộ có secret |
| HTML/template | Escape theo ngữ cảnh, không tin nội dung lưu từ trước |
| Download/tệp xuất | Quyền tải, object ownership, content disposition/type, lưu trữ private |
| Search/analytics | Áp giới hạn dữ liệu trước khi tính aggregation hoặc facets nhạy cảm |
| Log/trace/metric | Giảm PII, không ghi credential hoặc token, quyền xem có phạm vi |
| Email/webhook outbound | Người nhận/đích được kiểm chứng, không gửi nội dung tenant khác |

## 13. Tenant Boundary: cùng service không có nghĩa cùng miền tin cậy

Trong SaaS, API, database, queue và worker có thể dùng chung giữa tenant A và B. Khi đó trust boundary **không nhất thiết trùng với ranh giới vật lý của service**. Một tiến trình chung vẫn phải phân biệt danh tính, dữ liệu và quyền giữa các tenant.

### Đường thay đổi mức tin cậy thường gặp

1. User A chọn `tenant=B` trong body → backend phải xác minh membership và quyền theo action/resource, không dùng trực tiếp.
2. API A đọc báo cáo `B-42` bằng ID → DB/repository phải giới hạn tenant và quyền đối tượng.
3. Worker dùng chung vừa xử lý job B xong → job A kế tiếp không được thừa hưởng context, file tạm hoặc kết nối DB của B.
4. Cache key `report:42` → có thể trùng giữa tenant; phải namespace theo tenant và bảo vệ quyền đọc cache.
5. Một search index/analytics chung → filter, aggregation và export phải giữ scope tenant đã xác minh.
6. Support tool có quyền đọc nhiều tenant → cần chính sách đặc quyền riêng, không mở cho mọi nhân viên mặc định.

### Ví dụ nguy cơ do cache và state

```ts
// SAI: cùng một ID có thể tồn tại trong tenant A và B.
const unsafeKey = (reportId: string) => `report:${reportId}`;

// Tốt hơn về namespace khi tenantId đã được xác minh.
const scopedKey = (tenantId: string, reportId: string) =>
  `tenant:${tenantId}:report:${reportId}`;
```

**Namespace không phải ACL**. Nếu actor có thể kết nối Redis và đọc mọi key, tiền tố `tenant:A` không đủ cô lập dữ liệu. Cần kiểm tra cả **quyền service, scope request, key/TTL, data classification và cache invalidation**.

### Một người dùng có thể thuộc nhiều tenant

Họ có thể là admin của A nhưng viewer của B. Tenant selector là **đầu vào để lựa chọn**, còn membership, role và quyền hiện hành là **kết quả xác minh**. Backend không được tái sử dụng `isAdmin=true` đã cache ở A cho B. Đây là ranh giới ngữ cảnh dù cả hai yêu cầu sử dụng cùng access token hoặc cùng phiên đăng nhập.

## 14. Control Plane Boundary: khi cấu hình trở thành hành vi có đặc quyền

Một loại trust boundary dễ bị bỏ sót là **từ cấu hình/điều phối sang quyền thực thi production**. Người sửa IAM, KMS grants, tenant routing, container image, deployment pipeline, firewall hoặc backup có thể tác động tới dữ liệu mà họ không trực tiếp truy cập qua API.

```mermaid
flowchart TD
    DEV["Developer / build pipeline"] --> APPROVAL["Review / policy / artifact validation"]
    OPS["Operator / support"] --> APPROVAL
    APPROVAL --> CTRL["Control plane có quyền triển khai"]
    CTRL --> IAM["IAM / KMS / tenant routing"]
    CTRL --> PROD["Production workloads / data plane"]
    IAM --> PROD
    ENDUSER["End user"] --> API["API business authorization"]
    API --> PROD
```

Các ranh giới cần hỏi:

- **Ai có thể cấp quyền cho chính họ?** Một role dùng chung có vừa sửa policy, vừa phê duyệt và thực thi hay không?
- **Ai có thể deploy một bản build thay đổi authz?** Source code review, chữ ký artifact, kiểm soát pipeline và môi trường production được bảo vệ ra sao?
- **Ai có thể đổi tenant routing hoặc key mapping?** Một thao tác sai có thể đưa tenant A sang DB/bucket của B.
- **Ai có thể tắt audit hoặc xóa log?** Người bị giám sát không nên dễ dàng hủy mọi bằng chứng.
- **Quy trình break-glass có giới hạn không?** Quyền khẩn cấp cần danh tính, mục đích, phạm vi, thời hạn và hậu kiểm.
- **Quyền service có được quản lý như code không?** Một thiết lập IAM sai ở hạ tầng có thể vô hiệu cả kiểm tra nghiệp vụ.

**Không phải mọi operator đều là kẻ tấn công**; vẫn cần threat model cho sai sót, credential bị lộ hoặc lạm dụng nội bộ. Khi service có quyền rộng, ranh giới cần các kiểm soát **phân tách nhiệm vụ, least privilege, xác thực mạnh, change approval, logging độc lập và rollback an toàn**.

## 15. Chọn kiểm soát đúng với loại boundary

Không có “một middleware bảo vệ mọi ranh giới”. Hãy xác định **điều cần tin** và chọn cơ chế phù hợp:

| Câu hỏi tại boundary | Cơ chế thường phù hợp | Không thể thay thế bằng |
| --- | --- | --- |
| Caller là ai? | Authentication, signed token được verify, mTLS/workload identity | Tên host nội bộ, `userId` trong body |
| Caller được làm gì? | Authorization theo actor/action/object/tenant, PEP và policy | Chỉ xác thực token hoặc ẩn nút UI |
| Input có đúng hình thức/phạm vi? | Schema validation, parser giới hạn, canonicalization, parameter binding | Chỉ kiểm tra request có JSON hợp lệ |
| Đường outbound có an toàn? | Egress policy, allowlist, URL/DNS/redirect checking, giới hạn HTTP client | Regex URL đơn giản hoặc giả định “Internet URL” |
| Dữ liệu đầu ra có đúng người nhận? | Field projection, quyền tải, data classification, redaction | Chỉ `200 OK` hoặc HTTPS |
| Worker được thực thi job nào? | Trusted job registry, scope, state, idempotency, quyền runtime hẹp | `approved=true` trong message |
| Storage/DB giới hạn tới đâu? | SQL scope, IAM/DB grants, RLS đúng threat model, private object policy | Prefix hoặc tên file khó đoán |
| Một thành phần bị chiếm thì sao? | Isolation, network restrictions, sandbox, least privilege, defense in depth | Một check ở controller |
| Khi policy lỗi thì sao? | Fail secure, timeout, bounded retry, hold/reject, audit | Sử dụng `lastPermit` vô hạn |
| Người vận hành thay cấu hình thế nào? | Change control, SoD, secrets/IAM review, audit, break-glass | Tin tất cả admin account như nhau |

### Khi nào phải kiểm tra lại?

Trust boundary không phải chỉ có một bước xác minh tại login. **Complete mediation** yêu cầu kiểm tra quyền ở các lần sử dụng có ý nghĩa: hành động mới, đối tượng mới, job chạy sau, tải tệp sau khi quyền bị thu hồi, hoặc resource thay trạng thái. Có thể dùng cache/quyền tạm thời khi chính sách cho phép rõ **scope, thời hạn và thu hồi**, nhưng không biến một quyết định cũ thành `Permit` toàn cục.

## 16. Fail Secure tại boundary: không nâng mức tin cậy khi gặp lỗi

Một boundary được thiết kế tốt phải giữ bất biến bảo mật trong **đường lỗi**, không chỉ khi mọi phụ thuộc hoạt động. Nhiều lỗi vượt ranh giới không xảy ra vì thiếu một tính năng bảo mật, mà vì có một nhánh fallback âm thầm **bỏ cơ chế bắt buộc**.

| Sự cố | Cách xử lý không an toàn | Cách xử lý bảo vệ boundary |
| --- | --- | --- |
| Token hết hạn hoặc issuer/audience sai | Coi user ID trong body là đã xác minh | Không tạo principal có quyền |
| Membership service không khả dụng | Tin tenant selector trực tiếp | Dừng/hoãn hành động yêu cầu membership |
| PDP timeout hoặc trả `Indeterminate` | Coi là `Permit` để giữ uptime | Không thực hiện tác dụng phụ nhạy cảm; ghi sự cố riêng |
| JSON input sai hoặc thiếu trường | Đặt `isAdmin=true` hoặc scope `all` mặc định | Từ chối input/không nâng quyền |
| Gateway không áp middleware cho route mới | Backend tin gateway luôn xác thực | Chặn tại business/data boundary và kiểm thử route coverage |
| Worker nhận job thiếu tenant | Lấy tenant “mới nhất” từ biến global | Hold/reject, không đọc/ghi dữ liệu |
| DB connection pool giữ context cũ | Request B chạy với scope A | Tenant context theo transaction, test reset |
| KMS key hoặc secret tenant không truy cập được | Dùng credential quản trị chung | Không mở rộng quyền; xử lý sự cố riêng |
| File upload parse lỗi | Thử parser khác ít an toàn hơn không giới hạn | Từ chối hoặc cách ly file, không phát hành |
| Signed URL không thể kiểm tra chữ ký | Bỏ qua verify hoặc trả tệp theo object key | Không phục vụ nội dung |
| URL nhập từ ngoài redirect sang private network | Theo redirect mà không kiểm tra lại | Chặn bằng egress policy và xác minh đích mới |
| Audit/transaction gặp lỗi | Ghi giả đã được duyệt; side effect đã phát hành | Tuân thủ hợp đồng audit, giữ output private hoặc phục hồi có kiểm soát |

**Phân biệt `Deny` với `Indeterminate`**: cùng không cho phép thao tác nhạy cảm, nhưng có thể cần mã lỗi, log và hành động vận hành khác nhau. Đối với nội dung thật sự công khai không cần quyền riêng, có thể tiếp tục cung cấp khi PDP lỗi; đó là một luồng **không phụ thuộc quyết định bị lỗi**, không phải mở quyền vào dữ liệu nhạy cảm.

### Race condition và TOCTOU

Nếu API kiểm tra “đơn hàng có thể duyệt” rồi worker thực hiện vài phút sau, trạng thái có thể đã đổi. **Time of Check to Time of Use (TOCTOU)** xảy ra khi một điều kiện từng đúng không còn đúng tại điểm sử dụng. Giải pháp phụ thuộc nghiệp vụ:

- Kiểm tra lại quyền và trạng thái khi thực thi.
- Gắn quyết định với phiên bản/tài nguyên cụ thể, giới hạn thời hạn.
- Kiểm tra trạng thái tại **transaction/điểm ghi** bằng optimistic concurrency hoặc khóa phù hợp.
- Nếu dùng grant có hiệu lực sau khi người gọi rời hệ thống, quy định rõ đối tượng, thời hạn và điều kiện thu hồi.

Không có một tần suất re-check phù hợp mọi trường hợp, nhưng **không nên để sự bất đồng bộ vô tình biến thành quyền vô thời hạn**.

## 17. Quy trình nhận diện trust boundaries trước triển khai

### Bước 1 — Chọn chức năng và tài sản cần bảo vệ

Ví dụ chức năng **xuất báo cáo tài chính**, với tài sản gồm dữ liệu khách hàng, quyền xuất, token, file CSV và khả năng truy cập storage. Xác định cả **side effects** như email tải tệp, ghi DB, gửi webhook hoặc phê duyệt thanh toán.

### Bước 2 — Liệt kê actor, đặc quyền và nguồn dữ liệu

Không chỉ người dùng cuối: browser, partner, API service, worker, admin, CI/CD, IdP, PDP, database role, KMS và các tài khoản hỗ trợ. Ghi rõ **ai có thể kiểm soát field, message, file hoặc config**.

### Bước 3 — Vẽ DFD và khoanh vùng trust zones

Vẽ external entities, processes, data stores và **tất cả mũi tên dữ liệu**, kể cả retry, event callback, đường tải file, backup và tool support. Đánh dấu nơi dữ liệu hoặc quyền chuyển giữa các vùng khác giả định.

### Bước 4 — Xác định “trust assertion” trên từng mũi tên

Mỗi boundary cần trả lời:

- Phía nhận đang **tin điều gì**? Danh tính, tenant, quyền, schema, đường dẫn, trạng thái hay dữ liệu đã kiểm tra?
- **Ai** có thẩm quyền khẳng định điều đó? User, IdP, policy, nguồn dữ liệu hoặc quy trình phê duyệt?
- Có cách nào dữ liệu được đưa vào qua **đường khác** mà không qua kiểm tra không?
- Nếu thông tin sai, bị replay hoặc phụ thuộc lỗi, hậu quả với tài sản là gì?

### Bước 5 — Suy ra mối đe dọa theo kiểu STRIDE

STRIDE là một bộ câu hỏi hữu ích, **không phải danh sách độc quyền hay công thức tự động**:

| Nhóm đe dọa | Câu hỏi qua boundary |
| --- | --- |
| **Spoofing** (giả mạo) | Có thể tự nhận là user/admin/service/tenant khác không? |
| **Tampering** (sửa đổi) | Có thể sửa request, job, event, policy hoặc object key trước khi thành phần tin nó không? |
| **Repudiation** (phủ nhận) | Có bằng chứng tin cậy về ai yêu cầu/duyệt/thực thi và kết quả không? |
| **Information Disclosure** (lộ thông tin) | Có dữ liệu nhạy cảm ra response, log, cache, CDN hoặc metadata không? |
| **Denial of Service** (mất khả dụng) | Một actor có thể làm cạn parser, queue, DB pool hoặc shared service không? |
| **Elevation of Privilege** (nâng quyền) | Input hoặc service ít quyền có biến thành thao tác admin/DB toàn cục không? |

### Bước 6 — Chọn kiểm soát và viết bất biến

Gắn **PEP/authentication, schema validation, IAM/DB/storage, sandbox/egress, quota, logging và fail-secure response** vào đúng nơi sử dụng. Viết bất biến cụ thể như “User A không thể tạo export của tenant B dù biết job ID và URL” để có thể thiết kế test.

### Bước 7 — Đối chiếu với hiện thực và kiểm thử

Không dừng ở sơ đồ. Xác minh route mapping, runtime credential, policy version, DB grants, object policy, network routes và khả năng gọi service trực tiếp. Thử cả đường hợp lệ và **đường vượt boundary** bằng tài khoản/dữ liệu kiểm thử được phép.

### Bước 8 — Ghi quyết định và điều kiện review lại

Lưu danh sách boundary, giả định, owner, bảo vệ, bằng chứng, các rủi ro còn lại và thay đổi nào buộc review: endpoint mới, queue mới, dữ liệu nhạy cảm mới, role mới, thêm cache/CDN, thay gateway, migration hay control-plane quyền rộng hơn.

## 18. Ma trận kiểm thử Trust Boundary

Một thiết kế được đánh giá tốt không chỉ có test “request hợp lệ trả 200”, mà cần nhiều bài test **không cho phép chuyển dữ liệu/quyền không được kiểm chứng qua ranh giới**.

| ID | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| TB-T01 | User có quyền đọc báo cáo hợp lệ | Trả đúng trường và tenant được phép |
| TB-T02 | User không có phiên gọi API riêng tư | Không trả dữ liệu hoặc side effect |
| TB-T03 | Token có issuer/audience/expiry không hợp lệ | Không biến thành principal được xác thực |
| TB-T04 | User A đổi resource ID sang tenant B | Không đọc/sửa/xuất dữ liệu B |
| TB-T05 | Client tự thêm `role=admin` hoặc `approved=true` | Không được nâng quyền từ dữ liệu tự khai |
| TB-T06 | Client giả header identity của gateway | Header bị loại/chặn; không có đường service trực tiếp vượt xác thực |
| TB-T07 | User đa tenant, role admin A/viewer B | Role từ A không có hiệu lực khi làm việc trong B |
| TB-T08 | Input sai schema, key trùng hoặc vượt kích thước | Từ chối/giới hạn an toàn, không mở parser fallback |
| TB-T09 | Resource ID chứa ký tự bất thường | Parameter binding và validation ngăn dữ liệu thành SQL/lệnh |
| TB-T10 | URL nhập từ user chỉ sang địa chỉ mạng riêng hoặc metadata | Egress policy/validation chặn đích không cho phép |
| TB-T11 | URL được phép redirect sang đích không cho phép | Kiểm tra lại hoặc không follow redirect |
| TB-T12 | Service A xác thực mTLS nhưng gọi action ngoài phạm vi | Service B vẫn kiểm tra quyền nghiệp vụ/ủy quyền |
| TB-T13 | Partner webhook sai chữ ký hoặc event replay | Không sửa trạng thái/gửi side effect trái phép |
| TB-T14 | Webhook đúng chữ ký nhưng sai tenant/số tiền | Không coi chữ ký là quyền thay đổi giao dịch |
| TB-T15 | Message queue giả với tenant/approved tự khai | Worker không phát hành kết quả |
| TB-T16 | Job hợp lệ nhưng quyền/trạng thái thay đổi trước khi chạy | Tôn trọng chính sách re-check/grant đã chọn |
| TB-T17 | Worker xử lý A ngay sau B | Không rò tenant context, connection hoặc tệp tạm |
| TB-T18 | Runtime DB role cố đọc/ghi sai tenant | Quyền hiệu dụng/data boundary chặn theo thiết kế |
| TB-T19 | Redis cache có cùng ID ở A và B | Không trả nhầm kết quả hoặc quyền giữa tenant |
| TB-T20 | Biết URL object tệp B hoặc job ID của B | Không tải trái phép; capability giữ scope/expiry |
| TB-T21 | CDN/cache có response private của B | Không trả lại cho A |
| TB-T22 | PDP timeout/`Indeterminate` | Không `Permit` mới, không job/tệp được phát hành |
| TB-T23 | API lỗi sau khi worker tạo tệp nháp | Tệp giữ private, cleanup/đối soát phù hợp |
| TB-T24 | Hai request phê duyệt cùng trạng thái chạy đồng thời | Không thực thi chuyển trạng thái trái quy tắc |
| TB-T25 | Operator thử sửa tenant mapping/IAM ngoài role | Bị chặn hoặc đi qua quy trình riêng và audit |
| TB-T26 | Service bị chiếm chỉ có credential quyền hẹp | Không tự đọc secret/DB/storage toàn hệ thống |
| TB-T27 | Tenant A gửi workload trong giới hạn tối đa | Không làm B vượt ngưỡng khả dụng đã thiết kế |
| TB-T28 | Một API version hoặc đường batch mới được thêm | Không tạo đường bypass quyền hoặc boundary thiếu kiểm soát |

**Kết quả PASS** phải có bằng chứng từ **trạng thái thực** ở DB, job registry, queue, storage, cache và audit; chỉ kiểm tra mã HTTP không đủ. Tình huống TB-T26 và các bài kiểm tra role/hạ tầng phải thực hiện trong môi trường có quyền, không thử leo thang trên hạ tầng không thuộc phạm vi kiểm thử.

### Ví dụ test tích hợp từ boundary

```ts
// Mã giả; fixture, API, registry và storage cần triển khai thực tế.
test("header tenant tự khai không cho phép đọc chéo tenant", async () => {
  const userA = await fixtures.userInTenant("A");
  const reportB = await fixtures.reportInTenant("B");

  const res = await api.readReport({
    user: userA,
    reportId: reportB.id,
    headers: { "X-Tenant-Id": "B" }
  });

  expect(res.status).not.toBe(200);
  expect(JSON.stringify(res.body)).not.toContain(reportB.secretMarker);
});

test("lỗi PDP không tạo export job", async () => {
  policy.stubDecision("INDETERMINATE");
  const user = await fixtures.userInTenant("A");
  const report = await fixtures.reportInTenant("A");
  const before = await jobs.countForReport(report.id);

  const res = await api.exportReport(user, report.id);

  expect(res.status).not.toBe(202);
  expect(await jobs.countForReport(report.id)).toBe(before);
  expect(await publishedFiles.countForReport(report.id)).toBe(0);
});

test("job giả trong queue không được biến thành tệp", async () => {
  const before = await publishedFiles.countForTenant("B");
  const message = { jobId: "unknown", tenantId: "B", approved: true };

  const result = await worker.consumeUntrustedMessage(message);

  expect(result.kind).not.toBe("READY");
  expect(await publishedFiles.countForTenant("B")).toBe(before);
});
```

Các ví dụ minh họa **cách chuyển bất biến thành bằng chứng**. Unit test với mock PDP không chứng minh quyền DB, bucket policy hoặc network segmentation đã đúng; cần thêm **integration test, cấu hình quyền hiệu dụng và fault injection có kiểm soát**.

## 19. Case Study: Thiết kế lại ranh giới tin cậy trong SaaS xuất báo cáo

Một ứng dụng quản trị SaaS có kiến trúc ban đầu:

- Client gửi `X-Tenant-Id` và `isAdmin`; API chỉ kiểm tra người dùng đã login.
- Một endpoint `GET /reports/{id}` có query `WHERE tenant_id`, nhưng endpoint export chỉ dùng `reportId`.
- API gọi worker qua queue, truyền `{"approved":true, "tenantId":"..."}`; worker tin message.
- Worker có quyền đọc toàn bộ DB, ghi file vào một bucket có đường dẫn dễ đoán.
- Route legacy cho phép tải file theo `jobId` mà không kiểm tra ownership.
- Service tìm kiếm nhận một URL do client cung cấp và có thể truy cập mạng nội bộ.
- Bộ phận hỗ trợ dùng một role vừa đổi mapping tenant–DB vừa tắt audit.

### Những boundary không được bảo vệ

| Boundary bị sai | Giả định sai | Ảnh hưởng tiềm tàng | Phương án sửa |
| --- | --- | --- | --- |
| Client → API | Header và `isAdmin` chứng minh quyền | Nâng quyền, đọc/chỉnh sửa tenant khác | Verified principal, membership và authz theo object/action |
| API → export | Có quyền đọc hoặc biết ID thì được xuất | Bypass quyền export, tạo dữ liệu ngoài scope | Contract `report.export`, resource state, tenant binding |
| Queue → worker | Message `approved=true` là quyết định đáng tin | Job giả, dùng quyền worker để đọc chéo tenant | Trusted job registry, ACL, worker scope/authorization |
| Worker → DB/storage | Role toàn cục và bucket chung vẫn đủ an toàn | Một worker bị chiếm có thể đọc nhiều tenant | Least privilege, DB/storage scope và quyền thực tế |
| Storage → legacy download | Biết job ID là quyền tải | Rò file tenant khác | PEP tại download hoặc capability có phạm vi |
| URL → private network | URL từ client chỉ dẫn tới Internet | SSRF, truy cập dịch vụ nội bộ | URL/redirect validation và egress network policy |
| Support → control plane | Nhân viên support có thể làm mọi thứ | Sửa mapping, xóa bằng chứng và vượt quyền | Tách vai trò, approval, audit và quyền có thời hạn |

### Thiết kế mục tiêu

1. **Xác thực và ràng buộc tenant:** API nhận tenant selector nhưng chuyển thành verified context chỉ sau khi xác minh principal và membership.
2. **Kiểm soát theo hành động:** xem, xuất, xóa và tải là các quyền khác nhau; mỗi route bảo vệ resource cụ thể.
3. **Giới hạn dữ liệu:** repository/query luôn giới hạn tenant, credential DB không có quyền vô hạn không cần thiết; RLS khi phù hợp threat model.
4. **Xử lý job:** chỉ API có quyền được tạo job; worker lấy scope từ nguồn tin cậy và kiểm tra trạng thái trước thực thi; retry không đổi tenant.
5. **Giới hạn storage:** file private; download kiểm tra quyền hoặc dùng capability có scope/expiry rõ; không lấy job ID làm credential.
6. **Kiểm soát egress:** URL do user gửi không thể điều khiển backend gọi metadata service, private admin API hoặc mạng ngoài allowlist.
7. **Tách vận hành:** support chỉ có quyền hỗ trợ trong tenant/ticket được phê duyệt; thay routing và audit là trách nhiệm đặc quyền khác.
8. **Bằng chứng và thay đổi:** mỗi boundary có owner, test và chỉ số; endpoint mới hoặc role mới buộc đánh giá tác động.

**Đánh đổi:** kiểm tra thêm ở worker/download tăng chi phí request và thiết kế khả năng sẵn sàng; giới hạn egress có thể cần danh sách nguồn đối tác được quản trị; quyền DB hẹp có thể làm một số batch cần service account riêng. Đó là **chi phí có chủ đích** để loại bỏ quyền ngầm và giảm blast radius.

## 20. Architecture Decision Record: boundary giữa API và worker

> **Vấn đề:** API xuất báo cáo đã có authorization. Worker phía sau queue có thể tin `approved` của message và sử dụng account DB quyền rộng hay không?
>
> **Phạm vi:** thông tin báo cáo theo tenant, kết quả PDF/CSV, job metadata, quyền của runtime worker và đường tải.
>
> **Phương án A — Chỉ xác thực/authorize tại API:** ít logic nhưng một producer khác hoặc job giả có thể đi vòng; worker dùng role rộng có thể mở blast radius lớn.
>
> **Phương án B — API cấp job scoped và worker xác minh trước thực thi:** có hai điểm kiểm soát với trách nhiệm khác nhau; job được lấy từ nguồn tin cậy, ràng buộc actor/action/tenant/resource/version và thời hạn hoặc chính sách thu hồi.
>
> **Phương án C — Hạ tầng tách riêng worker/storage cho từng tenant:** giảm một số đường ảnh hưởng chéo, nhưng tăng provisioning, quota, giám sát và vận hành; vẫn cần kiểm soát job và quyền thực thi.
>
> **Quyết định minh họa:** chọn B cho workload thông thường, dùng DB/storage permissions hẹp; cho phép C ở nhóm tenant hoặc loại mã đầu vào cần isolation cao. Message trong queue chỉ truyền định danh job đáng tin, không là `Permit`.
>
> **Bất biến:** worker không tạo output ngoài scope; job lỗi/không rõ quyền không được thực thi; output không trở thành public trước khi trạng thái được xác nhận; biết job ID không tự tạo quyền tải.
>
> **Bằng chứng chấp nhận:** test message giả, job bị thu hồi/quá hạn, thay tenant, policy timeout, concurrent retries, storage direct access, kiểm tra quyền runtime DB/IAM, quan sát cleanup file khi commit thất bại.
>
> **Rủi ro còn lại:** control plane/CI-CD, broker admin, policy service, database và storage fabric có thể vẫn là thành phần chung. Credential quản trị bị lộ có thể vượt những ranh giới logic; cần kiểm soát độc lập.
>
> **Điều kiện review lại:** thêm producer mới, thay queue, chuyển quyền worker, mở đường download/CDN mới, thêm tenant sharing, thay policy thu hồi hoặc cho phép khách hàng chạy mã tùy ý.

ADR không phải “đã có hai lớp nên chắc chắn an toàn”; phải chứng minh **hai điểm kiểm soát không cùng phụ thuộc một giá trị chưa tin cậy** và quyền bên dưới không thể làm mất mục tiêu bảo vệ.

## 21. Bài tập thực hành: xác định trust boundaries cho một hệ thống học tập

**Bối cảnh:** một nền tảng học tập nhiều tổ chức cho phép học viên tải lên bài làm, giảng viên chấm điểm, worker tạo chứng chỉ và hệ thống tích hợp gửi webhook thanh toán. Các thành phần:

- Trình duyệt gửi `userId`, `organizationId`, `role` và file bài làm lên API.
- API xác thực token nhưng tin `organizationId` trong request để chọn database.
- File có thể ở dạng ZIP/PDF; worker giải nén và xử lý trên một máy có quyền đọc secret dùng chung.
- Khi hoàn thành bài học, API đưa `{"certificateId":"...","approved":true}` vào queue; worker không tra trạng thái học tập.
- Chứng chỉ được lưu tại `/certificates/{id}.pdf`, một route cũ cho tải không cần login.
- Webhook `payment/completed` nhận JSON trạng thái, không xác minh chữ ký.
- Tính năng “nhập tài liệu từ URL” gọi URL bất kỳ bằng backend có quyền vào mạng nội bộ.
- Support có một tài khoản có thể đổi tổ chức của user và tắt audit.
- Redis cache thành tích học viên theo `userId` không kèm tổ chức.

### Nhiệm vụ của người học

1. **Liệt kê tài sản:** điểm số, bài làm, chứng chỉ, dữ liệu tổ chức, secret, trạng thái thanh toán và bằng chứng audit.
2. **Phân biệt actor và trust zone:** học viên, giảng viên, đối tác thanh toán, API, parser, worker, DB, storage, support và control plane.
3. **Vẽ DFD** bao gồm request, upload, queue, webhook, URL outbound, tệp xuất và đường quản trị; đánh dấu các boundary theo dữ liệu/quyền.
4. **Viết ít nhất sáu security invariants** về identity, quyền theo tổ chức, upload/parser, worker, download, webhook và lỗi.
5. **Chỉ ra tối thiểu tám chỗ đặt niềm tin sai**, phân loại Spoofing, Tampering, Disclosure, Elevation of Privilege hoặc DoS.
6. **Đề xuất hợp đồng cho hai boundary quan trọng nhất**, nêu nguồn identity, schema, action/resource, điểm chặn và xử lý timeout.
7. **Thiết kế giới hạn cho worker xử lý ZIP/PDF:** CPU/RAM/time, filesystem, sandbox, quyền secret, egress và các bước xử lý file độc hại.
8. **Đề xuất cơ chế xác thực webhook** cùng kiểm tra quan hệ tenant/giao dịch và chống replay.
9. **Thiết kế lại đường tải chứng chỉ** bằng authorization theo đối tượng hoặc capability có phạm vi/thời hạn rõ.
10. **Đề xuất ít nhất mười test** gồm token sai, giả role, cross-tenant, zip bất thường, message giả, job hết quyền, webhook replay, SSRF/redirect, cache collision, URL tải trực tiếp và quyền support.
11. **Lập ADR** giải thích quyết định dùng worker chung hay tách sandbox/VM riêng, ưu tiên rủi ro và điều kiện đánh giá lại.

### Gợi ý tự đối chiếu

Thiết kế tốt **không xem role hay organization ID do client gửi là authority**. API xác thực principal, kiểm tra membership/permission trước khi tạo job; worker lấy công việc hợp lệ từ nguồn tin cậy và chạy với quyền hẹp; upload được xử lý trong sandbox/giới hạn tài nguyên; chứng chỉ không public chỉ vì URL khó đoán; webhook phải được xác thực và kiểm tra trạng thái nghiệp vụ; URL outbound cần egress/redirect policy; support có quyền riêng, phê duyệt và audit.

**Điểm khó:** cùng một actor có thể vừa là người học ở tổ chức A vừa là giảng viên ở tổ chức B. Khi đó tenant selector là dữ liệu cần xác minh, không thể chỉ vì token hợp lệ mà dùng quyền giảng viên ở B để chấm điểm trong A. Đây là ví dụ **boundary nằm trong ngữ cảnh quyền của một danh tính**, không chỉ giữa hai server.

## 22. Checklist đánh giá Trust Boundary trước khi triển khai

1. **Đã liệt kê mọi chủ thể và tài sản nhạy cảm chưa?** Người dùng, bên tích hợp, worker, service account, support, DB và config.
2. **Đã vẽ tất cả luồng dữ liệu quan trọng chưa?** Request, RPC, queue, webhook, upload, URL outbound, download, backup và đường vận hành.
3. **Mỗi mũi tên có thay đổi tin cậy/quyền được đánh dấu chưa?** Không chỉ khoanh Internet và VPC.
4. **Nguồn nào là authority ở phía nhận?** Token, IdP, membership, policy, dữ liệu lưu, config và quyết định nghiệp vụ lấy từ đâu?
5. **Có nhầm xác thực với phân quyền không?** Principal hợp lệ có thực sự được làm action trên resource đó không?
6. **Header/body/queue payload có thể tự khai role/tenant/approved không?** Có cơ chế xác minh hoặc bỏ qua những lời khai không đáng tin?
7. **Input có được parse/validate/canonicalize đúng ngữ cảnh không?** Có giới hạn parser, kích thước, loại file, redirect và đường outbound?
8. **Output có bảo vệ đúng bên nhận không?** Response projection, file, signed URL, log, analytics, cache/CDN và metadata.
9. **Mọi đường thực thi có chịu kiểm soát không?** API version cũ, RPC, resolver, worker, batch, DB, storage và admin tool.
10. **Service-to-service có chứng minh cả workload identity lẫn quyền nghiệp vụ không?** Không mặc định mTLS = quyền mọi resource.
11. **Điểm nào có thể thành confused deputy?** Backend, worker hoặc control plane có thể bị actor ít quyền mượn quyền không?
12. **Quyền runtime có đúng least privilege không?** DB role, KMS grants, service account, egress, bucket policy, sandbox.
13. **Khi phụ thuộc lỗi có fail secure không?** PDP, IdP, parse, tenant mapping, KMS, queue, connection pool, token expiry.
14. **Có race và state leakage không?** TOCTOU, job retry, request đồng thời, session/cache và worker dùng chung.
15. **Một actor có thể làm cạn tài nguyên ở phía kia không?** CPU, RAM, queue, DB pool, rate limit, output size và quota.
16. **Có kiểm thử các đường vượt boundary không?** Thay ID/role, request trực tiếp, message giả, webhook replay, SSRF, tệp sai, quyền worker.
17. **Đã quan sát side effect thay vì chỉ mã HTTP chưa?** DB, job, tệp, email, audit và các external actions.
18. **Có bằng chứng hạ tầng phù hợp không?** NetworkPolicy thực thi, DB grants, IAM, storage policy, route mapping, control-plane role.
19. **Các phụ thuộc chung và rủi ro còn lại đã được ghi nhận chưa?** Không hứa ranh giới tuyệt đối nếu còn role/CI-CD/kernel/identity dùng chung.
20. **Có owner và điều kiện review lại không?** Thay endpoint, format, policy, route, service account, worker hoặc dữ liệu nhạy cảm.

## Ghi nhớ

**Trust boundary là nơi một thông tin, yêu cầu hoặc hành động đi giữa hai vùng có giả định tin cậy và quyền khác nhau.** Một dữ liệu trở nên **có giá trị để sử dụng** sau khi được kiểm chứng đúng mục đích; nó không tự trở thành **thẩm quyền** chỉ vì đến từ mạng nội bộ, queue, database hay service đã đăng nhập. Để thiết kế an toàn, hãy **vẽ DFD, xác định actor và tài sản, tìm chỗ thay đổi quyền hoặc phạm vi dữ liệu, gắn kiểm soát vào điểm thực thi và quy định hành vi lỗi theo fail secure**. Kiểm thử các ranh giới bằng request trái quyền, dữ liệu sai, message giả, phụ thuộc lỗi, quyền hạ tầng và tác dụng phụ cuối. Một ranh giới có thể giải thích và chứng minh được là nền tảng để áp dụng các nguyên tắc secure design một cách nhất quán.
