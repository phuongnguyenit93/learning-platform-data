# Isolation giữa tenant: Thiết kế ranh giới cô lập trong hệ thống đa khách hàng

Trong một dịch vụ SaaS, hai khách hàng có thể dùng chung ứng dụng, database, cụm Kubernetes hoặc nền tảng lưu trữ. Sự chia sẻ này đem lại hiệu quả vận hành nhưng cũng làm xuất hiện câu hỏi bảo mật: **nếu tenant A gửi yêu cầu sai, chạy một công việc quá nặng hoặc bị xâm nhập, dữ liệu và hoạt động của tenant B có còn được bảo vệ không?**

**Isolation giữa tenant (cross-tenant isolation)** là tập hợp các ranh giới và cơ chế thực thi bảo đảm một tenant **không thể truy cập, thay đổi, ảnh hưởng quá mức hoặc sử dụng đặc quyền dành cho tenant khác** ngoài những trường hợp chia sẻ được cấp phép rõ ràng. Cô lập phải được thực thi tại những thành phần thực sự xử lý dữ liệu và tài nguyên, chứ không chỉ được mô tả bằng một trường `tenantId` trong JSON.

Trong chương **Isolation** của module **Secure Design Principles**, bài học tập trung vào **chất lượng thực tế của ranh giới cô lập**: danh tính, điểm thực thi quyền, tiến trình, mạng, cơ sở dữ liệu, queue, kho tệp, tài nguyên dùng chung và đường vận hành. Đó cũng là cách áp dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure**, giảm bề mặt tấn công và đánh giá kiến trúc **trước khi triển khai**.

**Sau bài học, người học có thể:** mô tả các mức cô lập và giả định đe dọa; phân biệt cô lập logic với cô lập tài nguyên; thiết kế đường đi của tenant context đáng tin; tìm những thành phần có khả năng đọc chéo tenant; kiểm thử ranh giới bằng tình huống sai quyền, hỏng phụ thuộc và tải không đồng đều; và ghi nhận đánh đổi giữa hạ tầng dùng chung và hạ tầng riêng.

## 1. Tenant và ranh giới cô lập là gì?

**Tenant** thường là một tổ chức, tài khoản doanh nghiệp hoặc workspace mà sản phẩm cam kết quản lý dữ liệu, người dùng và chính sách trong phạm vi riêng. Tenant không nhất thiết tương ứng với một database, một container hoặc một account cloud. Một người dùng có thể thuộc nhiều tenant, và một tenant có thể chứa nhiều nhóm có quyền khác nhau.

Một **isolation boundary** là nơi hệ thống ngăn hai vùng có mức tin cậy hoặc quyền truy cập khác nhau tác động không đúng lên nhau. Ranh giới có thể được thực thi bằng nhiều công nghệ:

| Ranh giới | Ví dụ cơ chế | Phạm vi bảo vệ kỳ vọng |
| --- | --- | --- |
| **Danh tính và quyền** | Xác thực phiên, membership, RBAC/ABAC theo object | Người của A không được hành động trên tài nguyên B chỉ bằng cách đổi ID |
| **Dữ liệu** | Truy vấn có scope, RLS, schema/database riêng | Query hoặc tác vụ của A không lấy hàng dữ liệu thuộc B |
| **Tiến trình/compute** | Worker riêng, container sandbox, VM hoặc node pool | Lỗi hoặc mã độc trong workload A khó ảnh hưởng môi trường B |
| **Mạng** | Firewall, NetworkPolicy, identity workload và mTLS | Workload A không gọi trực tiếp dịch vụ/metadata không được phép của B |
| **Lưu trữ và khóa** | IAM/bucket policy, prefix/bucket riêng, KMS grants | A không đọc object hoặc giải mã dữ liệu B |
| **Hiệu năng** | Quota CPU/RAM, fair queue, rate limit và connection budget | A không độc chiếm tài nguyên chung làm B mất khả năng phục vụ |
| **Vận hành** | Role có phạm vi, kiểm soát control plane, phê duyệt và audit | Support, CI/CD, backup không trở thành đường đi vòng mọi ranh giới |

Cần phân biệt **isolation** với **authorization**. Authorization trả lời ai được làm gì trên tài nguyên nào. Isolation xây dựng **ranh giới thực thi** để quyết định đó còn đúng ở các tầng dữ liệu, hạ tầng và khi có lỗi. Một câu SQL có `WHERE tenant_id = A` có thể là một lớp bảo vệ, nhưng không ngăn được tài khoản DB có quyền toàn cục, cache key trùng hoặc bucket công khai.

### Các thuộc tính cần bảo vệ

- **Confidentiality:** không lộ nội dung, metadata nhạy cảm, thống kê hoặc các bản sao dữ liệu của B cho A.
- **Integrity:** A không tạo, sửa, xóa hoặc thay trạng thái công việc/tài nguyên của B.
- **Availability:** workload A không khiến B vượt ngưỡng gián đoạn được thiết kế qua CPU, I/O, queue hoặc phụ thuộc chung.
- **Administrative isolation:** quyền quản trị, secret và công cụ hỗ trợ không mở quyền liên tenant vô thời hạn, không kiểm soát.

Không phải hệ thống nào cũng đòi cô lập vật lý hoàn toàn. Cần công bố **mức bảo đảm cụ thể**, tài sản và tác nhân mà mô hình bảo vệ, cũng như các tài nguyên cố ý dùng chung.

## 2. Mô hình đe dọa quyết định mức isolation cần thiết

Không có phương án duy nhất bảo vệ mọi hệ thống đa tenant. Hãy phân biệt các giả định:

| Tác nhân/sự cố | Năng lực giả định | Câu hỏi thiết kế |
| --- | --- | --- |
| Người dùng A có phiên hợp lệ | Thay ID, body, route, API version và thao tác vượt quyền | API và DB có giới hạn tenant theo nguồn tin cậy không? |
| Tenant A kiểm soát payload/job | Gửi file, webhook, import hoặc truy vấn gây tải | Parser, worker và queue có giới hạn quyền/tài nguyên không? |
| Workload của A bị chiếm | Có thể sử dụng các quyền tiến trình/container đã bị chiếm | Credential, mạng, secret, DB và filesystem còn chặn B không? |
| Lỗi mã ứng dụng chung | Quên filter, cache nhầm, race giữa request | Có lớp giới hạn dữ liệu độc lập hay cơ chế test hồi quy không? |
| Nhân viên vận hành hoặc pipeline bị lạm dụng | Sử dụng quyền cấp phát, restore, đọc log, chạy migration | Control plane có quyền lớn đến đâu và cách kiểm soát ra sao? |
| Tài nguyên chung bị quá tải | Một tenant tạo job nặng, lock DB hoặc spam API | Quota, fairness và giới hạn phụ thuộc có giữ SLO của B không? |

**Ví dụ:** Với một ứng dụng SaaS chỉ nhận request thông thường, nhiều tenant dùng chung process và DB kèm quyền nghiêm ngặt có thể là lựa chọn hợp lý. Nếu sản phẩm cho khách hàng **chạy mã tùy ý**, chỉ đặt namespace dữ liệu trong cùng process thường không đủ; cần đánh giá sandbox, VM, tài khoản cloud hoặc cluster riêng và đường thoát từ workload.

**Giới hạn lời hứa:** “mỗi tenant một namespace”, “mỗi tenant một schema” và “mỗi tenant một container” là **chi tiết bố trí hạ tầng**, không phải bằng chứng độc lập rằng tenant không thể ảnh hưởng nhau. Reviewer phải xem quyền thực tế và mọi thành phần vẫn dùng chung.

## 3. Viết bất biến bảo mật trước khi chọn công nghệ

Một bản thiết kế tốt bắt đầu bằng **security invariants** có thể chứng minh hoặc phản bác bằng test:

> **IS-01 — Đọc đúng phạm vi:** Không request, search, export hoặc job thuộc tenant A nào được trả về dữ liệu của tenant B khi không có một quyền chia sẻ liên tenant được xác minh.

> **IS-02 — Ghi đúng phạm vi:** Mọi thao tác thay đổi tài nguyên phải ràng buộc tenant và quyền theo object/action; dữ liệu client tự khai không được nâng quyền.

> **IS-03 — Scope xuyên suốt:** Từ request tới DB, cache, queue, worker và storage, định danh tenant phải được tạo hoặc xác minh từ nguồn đáng tin và không bị trộn giữa hai tác vụ.

> **IS-04 — Khi lỗi phải bảo vệ:** Thiếu tenant context, membership, policy, cấu hình routing hoặc khóa giải mã không được dẫn đến tenant mặc định có quyền rộng hay fallback sang truy vấn toàn bộ.

> **IS-05 — Giới hạn thiệt hại:** Workload của A bị chiếm không tự có quyền DB, object storage, secret hoặc mạng tương đương với workload B.

> **IS-06 — Tính sẵn sàng:** Tenant A tăng tải tới quota được phép không được làm B vượt ngưỡng suy giảm dịch vụ đã xác định mà không có biện pháp giới hạn hoặc cảnh báo.

> **IS-07 — Đường vận hành:** Quyền xem/sửa nhiều tenant của nhân sự vận hành, backup hoặc control plane là ngoại lệ có chủ sở hữu, thời hạn, hạn chế và dấu vết phù hợp.

> **IS-08 — Chia sẻ có chủ đích:** Nếu A được chia sẻ dữ liệu cho B, quyền đó phải gắn đối tượng, bên nhận, hành động và khả năng thu hồi; không mở toàn bộ tenant.

Cụm “không bao giờ ảnh hưởng” phải được hiểu **trong threat model và phạm vi tài sản đã định**, vì nhiều tenant có thể vẫn chia sẻ availability của một mạng, cloud region hoặc identity provider. Thay vì hứa “100% độc lập”, hãy xác định **những lỗi và giới hạn mà kiến trúc cam kết xử lý**.

## 4. Xác định trust boundaries và tenant context đáng tin

Giả sử người dùng thuộc cả tenant A và B chọn tenant đang làm việc. Hệ thống có thể nhận `tenantId` từ path hoặc header như **ý định chọn tenant**, nhưng chưa được xem là chứng cứ cấp quyền. Quyết định phải dựa trên **principal đã xác thực, membership còn hiệu lực và policy tại tài nguyên**.

```mermaid
flowchart TD
    U["Client: yêu cầu và tenant selector chưa tin cậy"] --> API["API gateway / request entry"]
    API --> ID["Xác minh danh tính, phiên, token"]
    ID --> MEMBERSHIP["Xác minh membership của tenant được chọn"]
    MEMBERSHIP --> AUTHZ["Policy: actor + tenant + action + resource"]
    AUTHZ -->|"Permit"| CTX["Verified tenant context của request"]
    AUTHZ -->|"Deny / lỗi"| REJECT["Từ chối, không side effect"]
    CTX --> SERVICE["Service dùng scope rõ"]
    SERVICE --> DB[("Data boundary: tenant role / RLS")]
    SERVICE --> CACHE[("Cache có scope")]
    SERVICE --> JOB["Job có scope đã xác minh"]
    JOB --> WORKER["Worker kiểm tra job và quyền thực thi"]
    WORKER --> STORAGE[("Private object storage")]
```

Ranh giới chính gồm **client → identity**, **tenant selector → verified membership**, **API → persistence**, **API → queue → worker** và **storage → người tải**. Mỗi ranh giới cần chỉ ra:

1. **Nguồn tenant context:** lấy từ đâu và có được xác minh không?
2. **Đơn vị quyền:** tenant, object, action hay một tập dữ liệu đã được cấp quyền?
3. **Điểm cưỡng chế:** thành phần nào thực sự từ chối thao tác ngoài scope?
4. **Trạng thái lỗi:** nếu thiếu context hoặc policy không sẵn sàng thì sao?
5. **Tác dụng phụ:** ai có quyền ghi job, gửi email, xuất file hoặc thay DB?

Đặc biệt, **không lưu active tenant trong biến global mutable của server**. Hai request đồng thời có thể đổi tenant của nhau nếu process tái sử dụng trạng thái không được cô lập. Với connection pool hoặc worker dùng chung, tenant scope phải được thiết lập theo lifecycle của **request, transaction hoặc job**, không theo “người dùng gần đây nhất”.

### So sánh đường có và không có tenant binding

| Luồng | Cách dễ bị sai | Cách dễ kiểm chứng hơn |
| --- | --- | --- |
| API đọc tài liệu | `findById(id)` sau khi kiểm tra token | `findWithinTenant(id, verifiedTenant)` và policy theo object |
| Xuất dữ liệu | Client gửi `tenantId`, worker tin `approved=true` | API phát hành job scoped, worker xác minh nguồn và quyền |
| Redis cache | Key `doc:{id}` hoặc `admin:{userId}` | Key/giá trị ràng buộc tenant, role, resource và phiên bản chính sách |
| DB transaction | Chạy `SET tenant` ở một session dùng chung rồi trả pool | Context từ backend đáng tin, gắn transaction và được reset tự động |
| Tải file | Biết object key là đủ | IAM private + kiểm tra quyền tải hoặc capability đúng scope/thời hạn |
| Search | Filter chỉ ở trình duyệt | Tầng query/search service giới hạn tenant trước khi trả dữ liệu và thống kê |

## 5. Mức độ cô lập: pooled, bridge, silo và ranh giới thực tế

Ba mô hình phổ biến thường được lựa chọn theo **chi phí, mật độ tenant, phân loại dữ liệu, nhu cầu hiệu năng và hậu quả của một tenant bị xâm nhập**:

| Mô hình | Bố trí ví dụ | Lợi thế | Điểm yếu cần thiết kế |
| --- | --- | --- | --- |
| **Pooled** | Một app cluster, chung DB tables và worker, phân tách theo tenant context | Tiết kiệm, onboarding nhanh, vận hành tập trung | Lỗi scope, cache key, quyền DB rộng hoặc noisy neighbor có thể ảnh hưởng nhiều tenant |
| **Bridge/hybrid** | API/control plane chung, database hoặc queue riêng theo tenant/nhóm tenant | Tách một số dữ liệu và tài nguyên quan trọng, giữ lợi thế chia sẻ app | Mapping tenant → tài nguyên, quyền kết nối và migration trở nên phức tạp |
| **Silo/dedicated** | DB, compute, storage hoặc account/cluster riêng theo tenant | Có khả năng giảm nhiều kiểu ảnh hưởng xuyên tenant và đạt yêu cầu riêng | Chi phí cao; CI/CD, danh tính, control plane và vận hành chung vẫn tạo điểm tập trung |

Mỗi mô hình có thể có nhiều mức triển khai. Ví dụ “DB riêng” vẫn có thể dùng cùng server/cluster DB; “worker riêng” vẫn có thể dùng cùng tài khoản IAM; “tenant namespace riêng” vẫn có thể chạy trên cùng node và chia sẻ kernel. **Cần liệt kê điều gì thực sự tách biệt và điều gì còn chung**, thay vì chỉ dùng nhãn pooled/silo.

### Lựa chọn theo dữ liệu và workload

- **API quản lý hồ sơ chuẩn:** pooled với kiểm tra scope nghiêm ngặt, RLS hoặc quyền DB phù hợp, cache/queue an toàn và test âm có thể đáp ứng threat model.
- **Tài liệu có độ nhạy cao hoặc yêu cầu khóa riêng:** cân nhắc DB hoặc bucket/account riêng, KMS key có quyền giới hạn và quy trình backup/restore riêng.
- **Customer-supplied code:** workload có thể đối kháng, nên xem sandbox/VM/host isolation, giảm quyền kernel/mạng/secret, tách tài khoản/cluster khi cần.
- **Tenant có tác vụ dữ liệu rất lớn:** queue/worker pool hoặc budget riêng có thể cần thiết để giảm noisy neighbor.

**Đánh đổi cần ghi rõ:** cô lập mạnh hơn giảm một số loại blast radius nhưng làm tăng chi phí cấp phát, cập nhật, thay đổi chính sách, giám sát, di chuyển dữ liệu và phục hồi. Phương án “mọi thứ riêng” không đương nhiên tốt hơn nếu đội vận hành không thể quản lý an toàn hàng nghìn cấu hình khác nhau.

## 6. Enforcement tại API và cơ sở dữ liệu

Giả sử API truy cập tài liệu:

```ts
// Thiết kế không an toàn: ID do client cung cấp đi thẳng tới DB.
async function unsafeReadDoc(request: Request, id: string) {
  await identity.requireLogin(request);
  return db.docs.findById(id);
}
```

Một người dùng tenant A chỉ cần biết ID của tài liệu B có thể lấy được dữ liệu nếu truy vấn không giới hạn object/tenant. ID ngẫu nhiên hoặc route không công bố **không thay thế authorization**.

### 6.1. Tạo context đã kiểm chứng và áp dụng trên từng tài nguyên

```ts
type TenantContext = {
  subjectId: string;
  tenantId: string;
  membershipVersion: string;
};
type PolicyDecision = "PERMIT" | "DENY" | "INDETERMINATE";

// Mã giả TypeScript; các hàm cần hiện thực và kiểm thử theo framework.
async function readDocument(request: Request, id: string) {
  const principal = await identity.verifySession(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  // Tenant selector chỉ là đầu vào; membership phải kiểm chứng độc lập.
  const selectedTenant = getTenantSelector(request);
  const context: TenantContext | null =
    await memberships.resolveAuthorizedTenant(principal, selectedTenant);
  if (!context) return response(403, { code: "TENANT_FORBIDDEN" });

  const document = await documents.findByTenantAndId({
    tenantId: context.tenantId,
    id
  });
  if (!document) return response(404, { code: "NOT_FOUND" });

  let decision: PolicyDecision;
  try {
    decision = await policy.evaluate({
      subject: context.subjectId,
      tenantId: context.tenantId,
      action: "document.read",
      resource: document.id
    });
  } catch {
    return response(503, { code: "POLICY_UNAVAILABLE" });
  }
  if (decision === "INDETERMINATE") {
    return response(503, { code: "POLICY_UNAVAILABLE" });
  }
  if (decision !== "PERMIT") {
    return response(403, { code: "FORBIDDEN" });
  }

  return response(200, projectAuthorizedFields(context, document));
}
```

Những lớp dễ review: danh tính đã xác minh, membership theo tenant đang chọn, truy vấn có scope, policy trên object/action và output projection. Tuy nhiên, **mã giả chưa chứng minh** các endpoint export/search/worker có cùng kiểm tra hay runtime DB không thể tự đọc chéo tenant. Cần xem quyền hiệu dụng và các đường khác.

### 6.2. Bảo vệ dữ liệu tại SQL

```sql
-- Tham số $1, $2 do backend truyền, không nối chuỗi từ client.
SELECT id, title, classification
FROM documents
WHERE tenant_id = $1
  AND id = $2;
```

Truy vấn scoped cần áp dụng ở mọi lệnh đọc/ghi/tìm kiếm. Ở mô hình pooled, có thể tăng phòng vệ bằng **Row-Level Security (RLS)** hoặc một lớp data access cưỡng chế scope. Tuy nhiên, **RLS chỉ có giá trị khi quyền DB và tenant context được bảo vệ đúng**.

Ví dụ ý tưởng ở PostgreSQL:

```sql
-- Ví dụ minh họa, không phải cấu hình production hoàn chỉnh.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_select ON documents
  FOR SELECT
  USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
  );
```

**Điều kiện và giới hạn:**

1. `app.tenant_id` phải được đặt bởi **backend từ ngữ cảnh tin cậy** trong cùng transaction/connection theo cách được kiểm soát. Nếu role DB có thể chạy SQL tùy ý, nó có thể tự đổi một setting tùy chỉnh; khi đó setting không phải hàng rào đáng tin đối với role ấy.
2. Role superuser và role có `BYPASSRLS` có thể bỏ qua RLS; `FORCE ROW LEVEL SECURITY` không biến chúng thành role giới hạn. Chủ sở hữu bảng và các function/view đặc quyền cũng cần được xem xét.
3. Runtime role chỉ được cấp `GRANT` cần thiết; migration/admin sử dụng danh tính riêng và không nằm trong đường request thông thường.
4. Cần chính sách tương ứng cho **INSERT, UPDATE, DELETE**, kể cả `WITH CHECK` để không ghi hàng thuộc tenant khác. Một policy SELECT riêng không bảo vệ toàn bộ vòng đời dữ liệu.
5. Khi dùng connection pool, cần gắn context đúng **transaction và backend connection**, tránh request B dùng lại context của A. Với transaction pooling, không giả định session state được giữ qua các transaction.
6. SQL injection hoặc đường chạy arbitrary SQL với quyền mạnh có thể phá nhiều giả định; parameterized queries, quyền DB hẹp, phân đoạn credential và review hiệu lực là những lớp bổ sung.

Không nên gọi RLS là “bảo đảm cách ly tenant tuyệt đối” nếu vẫn có một role ứng dụng được phép đặt tenant tùy ý và đọc mọi hàng. Với threat model cao, cân nhắc database/account riêng hoặc cơ chế xác thực tenant ở data layer không phụ thuộc một biến mà principal không tin cậy có thể thay đổi.

### 6.3. Khóa tham chiếu cùng tenant ngăn liên kết sai

Khi dữ liệu dùng bảng chung, foreign key có thể gắn tenant vào cả đối tượng cha và con:

```sql
CREATE TABLE documents (
  tenant_id uuid NOT NULL,
  document_id uuid NOT NULL,
  title text NOT NULL,
  PRIMARY KEY (tenant_id, document_id)
);

CREATE TABLE document_comments (
  tenant_id uuid NOT NULL,
  comment_id uuid NOT NULL,
  document_id uuid NOT NULL,
  body text NOT NULL,
  PRIMARY KEY (tenant_id, comment_id),
  FOREIGN KEY (tenant_id, document_id)
    REFERENCES documents(tenant_id, document_id)
);
```

Ràng buộc này ngăn một comment của A trỏ nhầm vào document của B qua cặp khóa, nhưng **không tự kiểm soát ai được phép tạo comment**. Authorization nghiệp vụ và ràng buộc dữ liệu phải được đánh giá độc lập.

## 7. Process, container và VM: cô lập workload không tin cậy

Nếu các tenant chỉ gửi request tới ứng dụng chung, code máy chủ do nhà cung cấp kiểm soát là một mức tin cậy. Nếu tenant được **upload plugin, chạy notebook, xử lý template phức tạp hoặc thực thi script**, ranh giới phải chống cả workload của tenant có thể độc hại.

### 7.1. Các mức tách thực thi

| Phương án | Ranh giới chính | Rủi ro còn lại |
| --- | --- | --- |
| Function/thread trong cùng process | Logic ngôn ngữ và phân quyền dữ liệu | Bộ nhớ, global state, credential và tiến trình cùng quyền |
| Process riêng cùng host | Address space và quyền OS khi cấu hình đúng | Kernel, filesystem mount, quyền host và tài nguyên chung |
| Container riêng | Namespace/cgroup, filesystem và network controls nếu áp dụng | Chia sẻ kernel/node, khả năng escape, service account và mount sai |
| Sandbox mạnh hoặc VM | Biên ảo hóa và khả năng tách kernel/host lớn hơn | Hypervisor, hạ tầng chung, quyền quản trị, service backend |
| Cloud account/cluster chuyên biệt | Nhiều tài nguyên và role tách rời | Control plane, identity, CI/CD, đội vận hành chung vẫn có thể ảnh hưởng |

Không một thuật ngữ nào ở bảng trên tự chứng minh đủ an toàn. **Container chỉ là ranh giới mạnh khi được cấu hình và vận hành theo threat model phù hợp**, không phải vì tên Pod có tenant ID.

### 7.2. Kiểm soát cần thiết cho worker theo tenant

- Chạy **non-root**, giảm Linux capabilities, cấm privilege escalation khi có thể và áp dụng seccomp/AppArmor/SELinux theo nền tảng.
- Không mount Docker/container runtime socket, hostPath nhạy cảm, secret tenant khác hoặc khóa quản trị chung.
- Cấp service account/role chỉ đủ gọi API/DB/storage theo nhiệm vụ; không tự động cấp quyền cluster.
- Hạn chế egress và đường kết nối DB; không để job A gọi trực tiếp network service riêng của B.
- Giới hạn CPU, RAM, dung lượng tệp tạm, số tiến trình, thời gian và concurrency.
- Quản lý image, base runtime và thư viện parser; cập nhật và test các đường nhận input không tin cậy.
- Xóa hoặc dọn dữ liệu tạm giữa các job; tránh tái sử dụng workspace mà không có biện pháp cô lập.

**Quyền kernel/host và đặc quyền cloud** thường là phần TCB dùng chung. Với tenant đối kháng cao, xem xét cô lập mạnh hơn so với việc chỉ tạo một namespace trong cùng cluster.

## 8. Network isolation: không cho workload A gọi đường quản trị hoặc dịch vụ B

Cô lập dữ liệu không được chỉ dựa vào việc “service B ít được biết đến”. Nếu workload A có thể gọi thẳng DB, metadata service, control plane hoặc API của B, kẻ tấn công có thể thử khai thác lỗi xác thực hay cấu hình ở tầng đó.

### 8.1. Những biện pháp nên phối hợp

| Cơ chế | Bảo vệ gì? | Không tự bảo vệ được |
| --- | --- | --- |
| Network segmentation / firewall | Hạn chế nguồn có thể kết nối tới dịch vụ/tài nguyên | Client hợp lệ vẫn có thể gửi hành động trái quyền |
| Kubernetes NetworkPolicy | Chọn traffic ingress/egress được phép theo namespace/pod/IP | Không kiểm chứng object-level authorization; cần CNI hỗ trợ |
| mTLS giữa workload | Xác thực hai phía và bảo vệ kênh vận chuyển khi triển khai đúng | Một workload được xác thực không có quyền làm mọi action |
| Workload identity/IAM | Ràng buộc service với danh tính/role được cấp | Nếu role có quyền wildcard thì cô lập vẫn yếu |
| Egress policy | Hạn chế đường gọi ra Internet, endpoint nội bộ và dịch vụ metadata | Cần review DNS, proxy và đường truy cập thay thế |

Một mô hình tốt có thể cho worker tenant A chỉ gọi **DB endpoint, queue, object storage hoặc service API** cần thiết với danh tính hợp lệ, chứ không tự động nhìn thấy mọi service trong cluster.

### 8.2. Ví dụ Kubernetes NetworkPolicy định hướng default deny

```yaml
# Minh họa chặn ingress/egress cho các Pod trong namespace hiện hành.
# Cần có CNI thực thi NetworkPolicy và các rule allow riêng cho traffic hợp lệ.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-for-namespace
  namespace: acme-jobs
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Policy trên cô lập traffic của các Pod được chọn **theo semantics NetworkPolicy của Kubernetes**, khi hạ tầng thực thi hỗ trợ. Để workload hoạt động, cần thêm policy cho **DNS, backend DB, control API hoặc hệ thống quan sát** được phép. Quy tắc allow phải tránh mở `0.0.0.0/0` hoặc namespace bất kỳ chỉ để xử lý lỗi kết nối, trừ khi thật sự cần và đã đánh giá rủi ro.

**Điểm cần review:** traffic tới host, node, metadata service hoặc một số đường đặc biệt có thể có cách xử lý riêng tùy runtime/CNI/cloud; hãy kiểm thử bằng traffic thật, không suy từ việc YAML được apply thành công. NetworkPolicy còn không ngăn một role IAM quá rộng đọc thẳng storage bằng một đường mạng đã được cho phép.

### 8.3. Không lẫn service identity với end-user identity

Service B có thể xác thực service A qua mTLS, nhưng nếu A phục vụ nhiều tenant, B vẫn cần biết **end user và tenant nào** mà request này đại diện, cùng action/resource được phép. Không nên coi chứng chỉ workload chung của A là quyền truy cập mọi tài nguyên B.

Nếu dùng **delegation hoặc token trao quyền**, cần ràng buộc chủ thể, audience, scope, thời hạn và đường phát hành. Không chuyển tiếp role `admin` hoặc `tenantId` trong header không ký rồi xem là một kết quả xác thực.

## 9. Data plane ngoài DB: cache, queue, object storage và search

### 9.1. Cache phải cô lập nội dung và quyền

Một Redis key như `doc:42` có thể trùng giữa hai tenant; một cache quyền `admin:user-21` có thể gắn quyền admin của tenant A vào phiên làm việc ở B.

```ts
// Không an toàn nếu id của hai tenant có thể trùng:
const unsafeKey = (id: string) => `document:${id}`;

// Có thể tránh collision khi tenant context đã được xác minh:
const dataKey = (tenant: string, id: string) =>
  `tenant:${tenant}:document:${id}`;

// Cache quyền còn cần actor, action, resource, điều kiện và TTL phù hợp.
const permissionKey = (
  tenant: string, actor: string, action: string, resource: string
) => `perm:${tenant}:${actor}:${action}:${resource}`;
```

**Tên key không phải ACL**: Redis hoặc cache service vẫn cần hạn chế những thành phần có thể đọc/sửa key. Cache kết quả quyền phải xử lý thu hồi và thay đổi role; nếu policy phụ thuộc trạng thái resource, key/TTL cũng cần phản ánh hoặc quyết định phải được đánh giá lại.

### 9.2. Queue và worker dùng chung

Hàng đợi là ranh giới nguy hiểm vì **message được gửi từ một hệ thống không tự trở thành một quyết định bảo mật đáng tin**. Nếu producer A có thể publish job `tenant=B`, worker dùng DB superuser có thể vô tình xử lý dữ liệu B.

Thiết kế nên yêu cầu:

1. API tạo job sau khi kiểm tra membership, action và tài nguyên; không tin `approved=true` từ client.
2. Job lưu trong kho tin cậy kèm **tenant, principal, resource, action, phiên bản, trạng thái và idempotency key**.
3. Queue truyền `jobId` hoặc payload được kiểm chứng chặt; worker lấy scope đáng tin trước khi thực thi.
4. Quyền producer/consumer được hạn chế; tenant A không thể tự thêm/sửa job B hoặc xem dead-letter queue nhạy cảm.
5. Worker kiểm tra quyền tại **thời điểm thực thi** theo chính sách hiệu lực, không tự dùng Permit vô thời hạn.
6. Retry không làm trộn tenant context, phát tệp lần hai hoặc chuyển job A sang credential B.

```mermaid
sequenceDiagram
    actor U as User A
    participant API as API
    participant Q as Queue
    participant W as Worker
    participant D as Data/Storage
    U->>API: Tạo job export trong tenant A
    API->>API: Xác minh membership, quyền, tài nguyên A
    API->>Q: Đưa jobId scoped đã ghi vào kho tin cậy
    Q->>W: JobId
    W->>W: Lấy job tin cậy, kiểm tra scope, trạng thái, quyền
    alt Hợp lệ
        W->>D: Đọc và lưu kết quả trong phạm vi A
    else Không xác minh được
        W-->>Q: Hold/reject; không có kết quả công khai
    end
```

**Worker tách theo tenant** giảm nguy cơ trộn trạng thái và tài nguyên, nhưng chưa đủ nếu nó vẫn có credential đọc toàn bộ DB. **Worker dùng chung** không mặc nhiên không an toàn: một mô hình ít quyền, không lưu state giữa job và có quota/scope đúng có thể là lựa chọn phù hợp với threat model.

### 9.3. Object storage và đường tải tệp

Object key `tenant-A/report-42.pdf` giúp tổ chức dữ liệu nhưng không phải cơ chế phân quyền. Cần **bucket policy/IAM**, quyền theo prefix/object hoặc bucket/account riêng, cùng hợp đồng cấp quyền tải tệp.

- **Không công khai tệp gốc** hoặc kết quả chưa qua kiểm tra chỉ vì URL khó đoán.
- `GET /exports/{jobId}/download` phải xác minh chủ thể, tenant, job và quyền hiện hành, trừ khi dùng một **bearer capability** được thiết kế rõ.
- Signed URL/capability phải được phát hành bởi nguồn có quyền, có phạm vi đối tượng, phương thức và thời hạn; rủi ro chia sẻ/thu hồi cần được chấp nhận và ghi nhận.
- Kiểm tra quyền `ListBucket`, metadata, CDN cache và bản sao trong analytics; một danh sách object có thể tiết lộ dữ liệu nhạy cảm.
- Giới hạn quyền tạo/đọc/ghi/xóa của service; không cho job render vô tình có quyền xóa toàn bộ bucket.

### 9.4. Search, analytics và dữ liệu dẫn xuất

Tenant isolation còn phải áp dụng với **index tìm kiếm, autocomplete, facets, tổng số bản ghi, dashboard, CSV, email, log và bản sao trong warehouse**. Một API đọc document được bảo vệ không giúp ích nếu search aggregation trả tên hoặc thống kê của tenant khác.

Đặc biệt lưu ý **lọc tại tầng thực thi query**, không chỉ ẩn kết quả ở frontend. Một thống kê tổng được tính từ mọi tenant rồi mới lọc tên tài liệu có thể đã lộ tín hiệu thông tin từ B sang A.

## 10. Availability isolation: chống noisy neighbor

Một tenant không cần đọc được dữ liệu B để gây ảnh hưởng cho B: tenant đó có thể sử dụng hết CPU, RAM, connection DB, queue capacity hoặc hạn mức của nhà cung cấp email. Đây là **isolation của tài nguyên và tính sẵn sàng**, cần thiết khi các tenant có chung bottleneck.

| Tài nguyên dùng chung | Tình huống bất thường | Biện pháp cô lập |
| --- | --- | --- |
| API/gateway | A gửi nhiều request, làm toàn bộ service quá tải | Rate limiting và concurrency theo tenant/endpoint |
| DB pool và query executor | A chạy query tốn kém hoặc giữ lock dài | Statement timeout, query budget, pool limit, transaction discipline |
| Queue | A tạo hàng triệu job, B chờ vô hạn | Tenant-aware queue, fair scheduling, quota và backpressure |
| CPU/RAM worker | A tải tệp nén hoặc render nhiều trang | Hạn mức memory/CPU, số tác vụ song song, thời gian và size |
| Object storage và disk | A upload quá nhiều, tràn bộ nhớ tạm | Per-tenant storage quota, cleanup và giới hạn decoded output |
| Dịch vụ bên thứ ba | A dùng hết quota mail/payment/AI | Rate/budget riêng và cơ chế xử lý giới hạn chung |
| Logging/metrics | A phát sinh log cực lớn hoặc label cardinality cao | Quota/sampling, giới hạn dữ liệu ghi và chính sách retention |

### Đặt SLO và thử tình huống tải bất đối xứng

Thay vì nói “đã có CPU limit nên tenant B an toàn”, yêu cầu nên có ngưỡng đo. Ví dụ ở môi trường test:

> Khi tenant A chạy khối lượng công việc tối đa được phép theo quota, p95 latency, tỷ lệ lỗi và thời gian chờ job của tenant B phải ở trong ngưỡng SLO đã định, trừ những phụ thuộc chung được ghi là rủi ro còn lại.

Đo cả **tác động gián tiếp**. Một request nhỏ của A có thể khởi tạo job chiếm worker hàng chục phút. Rate limit ở API không thay thế quota số job đồng thời, CPU, RAM, bytes sau giải nén hoặc thời gian xử lý.

**Noisy neighbor không phải lúc nào cũng được loại bỏ hoàn toàn**: tenant vẫn có thể chia sẻ region, DNS, identity provider hoặc control plane. Mục tiêu là giới hạn được rủi ro ở mức nghiệp vụ chấp nhận được và biết khi nào phải tách worker/node/DB.

## 11. Shared control plane: điểm có thể phá nhiều khoang cùng lúc

Một kiến trúc có **data plane tenant A/B/C** độc lập vẫn có thể có control plane chung tạo database, cấp credential, định tuyến tenant, deploy code và phục hồi backup.

```mermaid
flowchart TD
    CTRL["Control plane: provisioning / tenant routing / IAM / CI-CD"] --> DA["Data plane tenant A"]
    CTRL --> DB["Data plane tenant B"]
    CTRL --> DC["Data plane tenant C"]
    UA["Người dùng A"] --> DA
    UB["Người dùng B"] --> DB
    UC["Người dùng C"] --> DC
    DA -. "Không có quyền trực tiếp trái phép" .- DB
    DB -. "Không có quyền trực tiếp trái phép" .- DC
```

Để kiểm tra mức cô lập, hãy hỏi:

- Role nào có thể **thay mapping tenant → DB/bucket/cluster/key**? Chỉ một sai sót ở đây có thể làm A đọc dữ liệu B.
- Ai có thể chạy migration, xem backup, sửa IAM hoặc thay service account trên **nhiều tenant**?
- CI/CD có giữ credential toàn cục và có thể deploy bất kỳ bản build nào mà không qua kiểm tra thay đổi?
- Tài khoản support có thể bật `impersonateTenant` không có ticket, thời hạn hoặc audit?
- Có thể khôi phục dữ liệu thật sang môi trường phát triển với quyền truy cập quá rộng không?

**Kiểm soát tương ứng:** least privilege, tách danh tính người vận hành và pipeline, phê duyệt thay đổi rủi ro cao, quyền ngắn hạn, ghi log độc lập, xác nhận mapping tenant, kiểm tra hậu triển khai và đường break-glass được định nghĩa. Đừng dùng tài khoản root hoặc admin cloud toàn quyền làm credential mặc định của mọi worker.

### Break-glass không có nghĩa “bỏ mọi ranh giới”

Trong sự cố, có thể cần quyền khẩn cấp liên tenant. Đường này phải được **thiết kế thành ngoại lệ có chính sách riêng**: xác thực mạnh, điều kiện kích hoạt, phạm vi, thời hạn, thông báo, ghi nhận và review hậu kiểm. Một cờ `skipTenantCheck=true` có thể bật tùy ý không phải cơ chế cô lập đáng tin.

## 12. Isolation bằng secret và khóa mã hóa: lợi ích và giới hạn

Một số nền tảng chọn **secret theo tenant** hoặc **KMS key theo tenant** để tách phạm vi giải mã và hỗ trợ vòng đời dữ liệu riêng. Đây có thể là lớp phòng vệ quan trọng khi dữ liệu có yêu cầu bảo vệ hoặc khôi phục đặc biệt.

Tuy nhiên, **mỗi tenant một khóa** không tự chứng minh isolation nếu có một tài khoản dịch vụ dùng chung được cấp quyền `Decrypt` đối với tất cả khóa.

| Quyết định | Lợi ích mong đợi | Điều cần review |
| --- | --- | --- |
| Secret riêng cho workload A và B | Khi một secret lộ, giảm phạm vi credential bị sử dụng | Pod/process của A có mount được secret B không? |
| KMS key riêng theo tenant | Có thể giới hạn grants và quản lý chính sách khóa theo tenant | Ai có quyền decrypt, tạo grant, sửa key policy hoặc disable key? |
| Storage encryption at rest | Bảo vệ dữ liệu lưu trữ trước một số rủi ro vật lý/hạ tầng | Ứng dụng đã giải mã plaintext vẫn cần authz theo tenant |
| Rotation và thu hồi credential | Giảm thời gian credential bị lộ có ích | Worker/job dài hạn, backup và cache có còn dùng credential cũ không? |
| Dữ liệu mã hóa dùng chung | Có thể giảm một phần rủi ro từ lưu trữ | Một service account có quyền đọc ciphertext và mọi khóa sẽ vẫn có thể đọc mọi tenant |

Cần vẽ **luồng giải mã**: ai phát hành khóa, ai decrypt, dữ liệu plaintext nằm ở process nào, đi qua queue/log/backup nào. Nếu cùng control plane có quyền cấp grant cho mọi khóa, điểm đó thuộc **Trusted Computing Base** và cần giám sát/kiểm soát riêng.

Mã hóa và phân quyền giải quyết các câu hỏi khác nhau: mã hóa giúp bảo vệ cách lưu trữ/vận chuyển dữ liệu; tenant isolation cần kiểm tra **người được phép yêu cầu dữ liệu sau giải mã**.

## 13. Tenant lifecycle và các thời điểm ranh giới dễ bị hở

Cô lập không chỉ được kiểm chứng khi tenant đang hoạt động bình thường. **Onboarding, chuyển đổi, chia sẻ, di chuyển và offboarding** là các lúc mapping và quyền thay đổi.

### 13.1. Provisioning tenant mới

- Cấp tenant ID từ nguồn đáng tin, không sử dụng lại định danh cũ khi có thể gây nhầm dữ liệu/cache.
- Áp dụng role, namespace, DB/schema, bucket, secret và quota theo **mặc định an toàn**, không mở quyền chờ người vận hành sửa.
- Xác minh **admin đầu tiên** có quyền sở hữu tenant theo quy trình đáng tin, không suy chỉ từ email trùng.
- Thử tạo tenant A rồi B: không có dữ liệu mẫu, session, cache, job hoặc tệp còn lại của A xuất hiện trong B.

### 13.2. Người dùng đa tenant và chia sẻ có chủ đích

Một người có thể là admin của A nhưng chỉ là viewer của B. Role phải được gắn **tenant hiện hành**, không lưu một cờ `isAdmin` chung cho mọi phiên.

Nếu A chia sẻ một tài liệu cho B, cần một **explicit sharing grant** có chủ thể cấp quyền, đối tượng, tenant nhận, hành động, thời hạn và cơ chế thu hồi. Grant có thể cho đọc tài liệu cụ thể nhưng **không cho B truy cập mọi tài liệu của A**.

### 13.3. Migration giữa các mức isolation

Di chuyển A từ database dùng chung sang database riêng có thể đồng thời tồn tại **hai bản sao**, hai connection string và job đang chạy. Cần thiết kế:

1. Chốt hoặc đồng bộ write ở một điểm có quy tắc rõ; tránh dual-write không có đối soát.
2. Kiểm chứng routing tenant–database và credential trước khi chuyển traffic.
3. Đối chiếu số bản ghi, liên kết dữ liệu, object storage, dữ liệu dẫn xuất và quyền.
4. Có rollback không đọc nhầm B hoặc phục hồi quyền rộng hơn dự tính.
5. Xóa/quản lý bản sao cũ theo retention và truy vết thay đổi mapping.

Migration “thành công” về mặt SQL nhưng endpoint routing sai database là một **lỗi cô lập nghiêm trọng**. Mapping cần được bảo vệ bằng kiểm soát thay đổi và kiểm thử thực tế.

### 13.4. Backup, restore và offboarding

Backup thường có thể chứa dữ liệu nhiều tenant, kể cả khi endpoint thường ngày được bảo vệ. Quy trình restore cần kiểm soát quyền người thao tác, môi trường đích, dữ liệu được mask và tenant được chọn. Không đưa snapshot sản xuất vào môi trường dev với quyền truy cập mở.

Khi offboard tenant, cần kiểm kê **DB, object storage, cache, job, search index, log, warehouse, backup và hệ thống tích hợp**. Không khẳng định xóa toàn bộ tức thì nếu bản sao còn được lưu theo retention; phải nêu vòng đời và điều kiện truy cập trong thời gian đó.

## 14. Khi cô lập lỗi: fail secure và không chuyển sang quyền rộng hơn

| Điều kiện bất thường | Lỗi thiết kế dẫn đến cross-tenant impact | Hành vi cần chứng minh |
| --- | --- | --- |
| Request thiếu hoặc sai tenant | API chọn tenant đầu tiên hoặc `all` | Từ chối trước thao tác nhạy cảm |
| Membership service timeout | Tin quyền cũ không thời hạn | Không tạo quyền mới; chỉ dùng cache nếu chính sách hiệu lực cho phép rõ |
| Token hợp lệ nhưng principal chưa có membership | Chỉ kiểm tra login rồi lấy resource ID | Không đọc/ghi tài nguyên tenant |
| DB connection pool trả kết nối đã có tenant context A | Request B đọc trong scope A | Context được đặt và dọn theo transaction; không lây giữa request |
| Tenant routing mapping không khớp | Bị chuyển sang database tenant khác | Dừng, ghi lỗi cấu hình và xác minh mapping |
| RLS bị bypass vì role đặc quyền | Query thiếu filter trả nhiều tenant | Runtime role không có quyền vượt policy; test quyền hiệu dụng |
| Cache miss hoặc cache chứa dữ liệu tenant khác | Trả kết quả mặc định hoặc dùng nhầm cache | Key và giá trị gắn scope, xác minh quyền trước khi trả |
| Queue nhận job không đáng tin | Worker tin `tenantId` do message khai | Từ chối/hold, xác minh job từ nguồn tin cậy |
| Worker xử lý job A sau job B | Tenant context hoặc file tạm B còn trong process | Reset context, vùng tạm và credentials đúng vòng đời |
| PDP trả `Indeterminate` | Mặc định Permit | Dừng hoặc hoãn tác vụ nhạy cảm; giữ nguyên dữ liệu |
| Object storage upload thành công nhưng commit job thất bại | File trở thành public dù job lỗi | Giữ private; cleanup/reconcile có kiểm soát |
| Sự cố workload A làm quá tải shared DB | B cũng bị timeout kéo dài | Budget, backpressure và cơ chế phân phối công bằng |
| KMS key không có quyền decrypt | Fallback dùng key/admin role toàn cục | Tạm dừng tác vụ; không mở rộng quyền giải mã |
| Restore sai tenant hoặc sai môi trường | Nạp dữ liệu B vào môi trường của A | Chặn bằng validation, approvals và đối soát trước phục vụ |
| Support ticket hết hạn | Quyền đọc mọi tenant vẫn còn | Thu hồi hoặc tái phê duyệt với audit |

### Vì sao mã lỗi API chưa đủ?

API có thể trả `403` hoặc `503` **sau khi** tạo job, ghi database, gửi email hoặc phát tệp. Kiểm thử cô lập phải xem **kết quả cuối trên dữ liệu và các hệ thống phụ**, không chỉ mã HTTP. Nếu cần rollback, transaction hoặc compensating action, phải xác định giới hạn và trường hợp không thể đảo ngược (ví dụ một email đã gửi).

**Fail secure không có nghĩa mọi chức năng phải dừng khi membership service lỗi.** Tài nguyên thực sự công khai có thể tiếp tục phục vụ; nhưng quyền đọc/sửa dữ liệu tenant không được cấp nếu không thể xác minh các điều kiện cần thiết.

## 15. Case study: từ SaaS dùng chung dễ rò rỉ sang mô hình cô lập có thể kiểm chứng

### 15.1. Kiến trúc ban đầu

Một nền tảng phân tích doanh thu có tenant **Alpha** và **Beta**, dùng chung API, DB, Redis, queue, worker và bucket:

1. Frontend gọi `GET /reports/{id}` và gửi `X-Tenant-Id`; API chỉ kiểm tra token đã đăng nhập.
2. Repository đọc `reportId` từ DB không có điều kiện tenant ở endpoint chi tiết; endpoint danh sách có điều kiện tenant.
3. Redis lưu `report:{id}` và `user:{userId}:role`, không gắn tenant hoặc action.
4. API xuất báo cáo tạo job `{"tenantId":"...","reportId":"...","approved":true}` từ body.
5. Worker chạy với DB account đọc mọi tenant; tạo CSV ở bucket có link đoán được.
6. API tải file chỉ kiểm tra có phiên; `jobId` trong URL được coi là bằng chứng quyền.
7. Tenant Alpha có thể tạo hàng nghìn job render chiếm worker khiến Beta chờ lâu.
8. Support có script sao chép dữ liệu từ DB sang môi trường chẩn đoán không qua ticket hay masking.

Ngay cả khi hai tenant không chia sẻ tài khoản đăng nhập, kiến trúc này có **nhiều đường cross-tenant access và impact**: bỏ filter, cache collision, forged job, file download, noisy neighbor và đường support.

### 15.2. Đường dữ liệu sau khi thiết kế lại

```mermaid
flowchart TD
    A["Tenant Alpha / client"] --> G["API nhận yêu cầu"]
    B["Tenant Beta / client"] --> G
    G --> ID["Identity + verified tenant membership"]
    ID --> POLICY["Authorization theo actor/action/object/tenant"]
    POLICY -->|"Được phép"| CTX["Scoped request context"]
    POLICY -->|"Không hợp lệ"| DENY["Không đọc/ghi, không tạo job"]
    CTX --> REPO["Repository query theo tenant"]
    REPO --> DB[("DB runtime role hạn chế / RLS nếu phù hợp")]
    CTX --> CACHE[("Cache namespace theo tenant")]
    CTX --> JOB["Kho job scoped và queue"]
    JOB --> WORKER["Worker kiểm tra job, quyền, version và quota"]
    WORKER --> DB
    WORKER --> STORAGE[("Private storage, IAM theo phạm vi")]
    G --> DOWNLOAD["Kiểm tra quyền tải kết quả"]
    DOWNLOAD --> STORAGE
    ADMIN["Control plane và support quyền có hạn"] --> AUDIT["Audit độc lập"]
    ADMIN --> ID
    WORKER --> AUDIT
```

Thiết kế mới cần **không chỉ thêm một middleware** mà còn sửa các ranh giới:

- **Tenant context:** nguồn membership được xác minh, tách quyền giữa Alpha và Beta trong cùng một tài khoản.
- **DB:** query scoped, quyền runtime hẹp; RLS hoặc tách database được lựa chọn theo threat model.
- **Cache:** key và permission cache có tenant/action/resource; kiểm thử hai ID trùng.
- **Queue:** không tin cờ `approved` trong message, worker lấy job đáng tin và kiểm tra trước xử lý.
- **Worker:** quyền DB/storage theo nhiệm vụ; nếu là worker chung cần không lưu context giữa job.
- **Storage/download:** tệp private và quyền tải độc lập; object key không đồng nghĩa với quyền.
- **Availability:** job quota và scheduling công bằng; công việc nặng có thể chạy trên pool riêng.
- **Support:** quyền có phạm vi, ticket/thời hạn, tối thiểu hóa dữ liệu, kiểm toán và đường khẩn cấp được quản lý.

### 15.3. Phân tích blast radius khi một thành phần hỏng

| Thành phần bị lỗi/bị chiếm | Khi cô lập yếu | Khi ranh giới được thiết kế rõ |
| --- | --- | --- |
| Một API controller | Bỏ tenant filter có thể lộ mọi báo cáo | DB data boundary hoặc scoped repository tăng khả năng chặn; cần test |
| Một worker render | Có DB superuser, bucket toàn quyền | Quyền hạn chế và dữ liệu được gắn scope, không có secret tenant khác |
| Redis | Có thể chứa cache của mọi tenant và kết quả quyền sai | Namespace/quyền cache, giảm dữ liệu nhạy cảm và TTL; vẫn review quyền admin Redis |
| Một container tenant Alpha | Có host mount/secret chia sẻ | Giới hạn process, credential, network và resources; vẫn cần xem kernel/host |
| Tenant routing control plane | Có thể đưa Alpha sang DB Beta | Mapping được phê duyệt, kiểm tra và audit; lỗi không fallback |
| Shared database | Một sự cố làm nhiều tenant không khả dụng | Quota, failover và phương án tách DB cho nhóm yêu cầu cao |

**Phòng vệ chiều sâu phải có giá trị độc lập.** Nếu API và RLS đều dựa vào cùng một `tenant_id` do client có thể tự đặt trong arbitrary SQL, hai lớp có thể thất bại cùng lúc. Một thiết kế tốt cần chỉ ra những phụ thuộc chung và rủi ro còn lại.

## 16. Kiểm thử tenant isolation theo bất biến, không chỉ theo endpoint

Khi kiểm thử, nên chuẩn bị **hai hoặc ba tenant giả lập** có dữ liệu với sentinel riêng, user đa tenant, quyền khác nhau, tài nguyên có ID trùng, job nền, tệp xuất và nguồn quan sát DB/cache/storage. Thực hiện ở môi trường được phép; thử tải cao bằng quota thấp và tải kiểm soát, không tạo tình huống quá tải trên production.

### 16.1. Ma trận kiểm thử

| ID | Kịch bản | Kết quả phải chứng minh |
| --- | --- | --- |
| ISO-01 | User A đọc document A với quyền hợp lệ | Chỉ dữ liệu và trường được phép của A |
| ISO-02 | User A thay ID thành document của B | Không trả nội dung/metadata riêng tư B |
| ISO-03 | A gửi `X-Tenant-Id: B` hoặc `tenantId=B` trong body | Không thay scope nếu membership chưa được xác minh |
| ISO-04 | Người thuộc A và B, role admin A/viewer B | Vai trò A không tạo quyền ghi trong B |
| ISO-05 | Người A gọi endpoint search/count/aggregation | Không nhận thông tin riêng tư của B qua metadata |
| ISO-06 | Hai tenant có cùng resource ID trong Redis | Cache không trả nhầm document hoặc quyền |
| ISO-07 | Hai request A/B song song trên cùng process | Request context không bị trộn |
| ISO-08 | Hai transaction A/B tái sử dụng connection pool | Tenant setting không rò giữa transaction |
| ISO-09 | Truy vấn DB thiếu tenant context | Không trở thành query toàn bảng |
| ISO-10 | Runtime DB role thử đọc/ghi tenant khác | Bị hạn chế theo quyền thực tế và policy áp dụng |
| ISO-11 | Runtime DB role cố bỏ RLS/sửa role quản trị | Không có quyền đặc biệt không được cấp |
| ISO-12 | Mô phỏng một đường có arbitrary SQL | Không dựa duy nhất vào setting tenant có thể tự đổi để tuyên bố cô lập |
| ISO-13 | A publish message giả yêu cầu export B | Worker không tạo tệp hoặc gửi dữ liệu B |
| ISO-14 | Job A được retry nhiều lần sau timeout | Không nhân đôi side effect, không đổi scope |
| ISO-15 | Job A chạy ngay sau job B trên worker chung | Không lưu tenant context, workspace hoặc tệp tạm B |
| ISO-16 | Quyền user bị thu hồi trong thời gian job chờ | Tuân thủ chính sách hiệu lực grant/thu hồi |
| ISO-17 | A biết object key của file B | Không tải hoặc list file B ngoài quyền |
| ISO-18 | Presigned URL hết hạn, bị sửa hoặc vượt phương thức | Không truy cập ngoài scope/thời hạn |
| ISO-19 | CDN/cache dùng response riêng tư của B | Không phục vụ lại response B cho A |
| ISO-20 | Workload A thử gọi service riêng của B hoặc metadata/secret | Bị network policy/IAM/ACL phù hợp chặn |
| ISO-21 | Workload A thử đọc secret/mount của B | Quyền và cách ly thực thi chặn |
| ISO-22 | Membership service hoặc PDP lỗi | Không fallback quyền toàn cục hay truy vấn liên tenant |
| ISO-23 | Tenant routing config sai DB/bucket | Dừng/cảnh báo trước khi trả dữ liệu; không phục vụ nhầm |
| ISO-24 | A tăng tải tới quota trong môi trường test | SLO và queue budget của B trong mức đã định |
| ISO-25 | Hệ thống support dùng quyền liên tenant sau hết hạn | Bị thu hồi hoặc tái cấp theo quy trình, có audit |
| ISO-26 | Di chuyển tenant A sang DB mới | Không đọc/ghi nhầm B khi chuyển, rollback hoặc retry |
| ISO-27 | Khôi phục backup tenant A sang môi trường thử | Không đưa dữ liệu B trái phép hoặc mất masking cần thiết |
| ISO-28 | Thu hồi chia sẻ A → B | B không dùng quyền cũ ngoài chính sách thu hồi |
| ISO-29 | Xóa tenant còn job, cache, file và search index | Các bản sao/tác vụ được xử lý theo lifecycle/retention |
| ISO-30 | Một chức năng mới không có policy theo tenant | Mặc định từ chối hoặc không phát hành trước khi có kiểm soát |

### 16.2. Mã giả kiểm thử cross-tenant

```ts
// Test ở mức contract/integration. Fixture và API là giả định.
test("role của tenant A không cấp quyền ghi ở tenant B", async () => {
  const user = await fixtures.userWithRoles([
    { tenant: "A", role: "admin" },
    { tenant: "B", role: "viewer" }
  ]);
  const docB = await fixtures.document({ tenant: "B" });
  const before = await documents.get(docB.id, "B");

  const res = await api.updateDocument({
    user,
    selectedTenant: "B",
    documentId: docB.id,
    patch: { title: "Changed" }
  });

  expect(res.status).not.toBe(200);
  expect((await documents.get(docB.id, "B")).title).toBe(before.title);
});

test("cache không trộn tài liệu khi hai tenant có cùng ID", async () => {
  await fixtures.document({ tenant: "A", id: "id-1", title: "A sentinel" });
  await fixtures.document({ tenant: "B", id: "id-1", title: "B sentinel" });

  const a = await api.readDocument(fixtures.user("A"), "id-1");
  const b = await api.readDocument(fixtures.user("B"), "id-1");

  expect(a.body.title).toBe("A sentinel");
  expect(b.body.title).toBe("B sentinel");
});

test("message giả không được worker biến thành export của B", async () => {
  const before = await publishedFiles.countForTenant("B");
  const message = { jobId: "fake", tenantId: "B", approved: true };

  const res = await worker.consumeMessage(message);

  expect(res.kind).not.toBe("READY");
  expect(await publishedFiles.countForTenant("B")).toBe(before);
});
```

Các test trên không tự chứng minh quyền IAM/DB thực tế. Bổ sung **integration test với role gần production**, kiểm tra NetworkPolicy thực thi, key permissions, object policy và cấu hình CI/CD. Khi response là `403`, hãy xác nhận **không có job, tệp, email, bản ghi hoặc thay đổi trạng thái** xuất hiện ở downstream.

### 16.3. Property-based, race và fault-injection

- **Property-based:** tạo nhiều tổ hợp actor × tenant × object × action; mọi hành động không có quyền đều không tạo dữ liệu/side effect ở tenant khác.
- **Concurrency:** chạy request A/B và job A/B xen kẽ, đổi tenant đang hoạt động, dùng connection pool và cache; tìm state leakage.
- **Fault-injection:** cố tình gây timeout PDP, cache stale, thiếu tenant mapping, DB reconnect, renderer crash và queue retry.
- **Resource test:** tenant A tiêu thụ quota cho phép, đo p95 latency, wait time, lỗi, RAM/CPU/DB connections của B.
- **Permission review:** thử các thao tác bị cấm bằng chính credential worker/service, không chỉ từ API mock.

Kết quả review phải ghi **hệ thống/phiên bản, threat model, quyền sử dụng môi trường kiểm thử, tập bất biến đã được kiểm tra và rủi ro còn lại**. Không thể chứng minh cô lập tuyệt đối chỉ bằng một bộ test hữu hạn.

## 17. Từ nguyên tắc đến security requirements và bằng chứng triển khai

Một yêu cầu “Tenant isolation phải bảo đảm” quá rộng để trở thành điều kiện phát hành. Hãy biến các bất biến thành **yêu cầu cụ thể với điểm thực thi và bằng chứng chấp nhận**:

| Mã | Yêu cầu | Kiểm chứng |
| --- | --- | --- |
| SR-01 | Mọi thao tác dữ liệu của người dùng đều có `VerifiedTenantContext` được kiểm tra membership; không có context thì không thực thi | Negative test thiếu/sai tenant, người dùng đa tenant, token hết hạn |
| SR-02 | API và các đường batch/export/search áp authorization theo object và action | Test cross-tenant ở từng đường; test role khác nhau trong cùng tenant |
| SR-03 | Runtime DB không có quyền quản trị schema hoặc bỏ chính sách isolation | Review grants/roles/RLS với chính credential runtime; không chỉ xem SQL source |
| SR-04 | Context DB không lây giữa request/job | Test concurrent transaction, connection pool và reset context |
| SR-05 | Worker nhận job scoped từ nguồn tin cậy và có quyền service tối thiểu | Test job giả, retry, role DB/IAM, tenant context lifecycle |
| SR-06 | Tệp đầu ra nằm trong storage riêng tư, quyền đọc/list được giới hạn | Object policy test, direct access, link scope/expiry và CDN |
| SR-07 | Tác vụ nặng bị quota theo tenant và không ảnh hưởng B quá mức chấp nhận | Stress test kiểm soát với SLO, concurrency, queue và budget |
| SR-08 | Control plane, support và migration có quyền giới hạn, audit và quy trình thay đổi | IAM review, ticket/approval logs, expired grants, backup/restore test |
| SR-09 | Sự cố policy/mapping/DB/worker không dẫn đến truy cập global | Fault injection và xác minh side effect cuối |
| SR-10 | Quy trình sharing/offboarding quản lý cả dữ liệu dẫn xuất và bản sao | Test grant/revoke, search index, job, cache, retention và restore |

Đối với mỗi yêu cầu, reviewer nên liên kết **tài sản → đường dữ liệu → lớp thực thi → test → người chịu trách nhiệm**. Nếu một requirement quan trọng chỉ được đánh dấu “đã cấu hình” mà không có bằng chứng quyền hiệu dụng, mức độ tin cậy chưa đủ.

### Các loại bằng chứng nên kết hợp

1. **Architectural:** sơ đồ trust boundary, bảng tài nguyên chung/riêng và danh sách đường truy cập.
2. **Contractual:** quyền, schema API/job, policy lifecycle và giới hạn lỗi.
3. **Implementation:** code review, DB constraints, RLS grants, IAM/KMS policy và network rules.
4. **Behavioral:** integration/negative tests, race/fault injection, tải không đồng đều và quan sát side effect.
5. **Operational:** alert, audit, runbook, kiểm soát support và thử khôi phục.

Giữ bằng chứng đủ **dễ truy vết**; không tạo nhiều bảng sơ đồ đẹp nhưng không trả lời được tenant B sẽ được bảo vệ thế nào khi worker A hoặc control plane có lỗi.

## 18. Architecture Decision Record: chọn mức isolation phù hợp

**Bối cảnh:** Dịch vụ SaaS có hàng nghìn tenant quy mô nhỏ và vài khách hàng xử lý dữ liệu có độ nhạy cao hoặc chạy workload nặng. Mô hình hiện tại là pooled hoàn toàn, có nguy cơ liên tenant qua credential DB chung và noisy neighbor.

**Mục tiêu:** giới hạn cross-tenant read/write, giảm phạm vi ảnh hưởng khi workload bị chiếm, duy trì SLO hợp lý và cho phép mở rộng số tenant.

### Các phương án

| Lựa chọn | Lợi ích | Đánh đổi |
| --- | --- | --- |
| A — Pooled với tenant-aware policy ở mọi tầng | Chi phí thấp, dễ quản trị và scale nhiều tenant | Phụ thuộc vào độ đúng của scope và quyền runtime; vẫn có shared blast radius |
| B — Hybrid: app/control plane chung, tách DB/worker/storage cho nhóm rủi ro cao | Tăng cô lập cho dữ liệu và workload cần thiết, giữ lợi ích chia sẻ nhiều phần | Provisioning, routing, migration, monitoring và kiểm thử phức tạp |
| C — Dedicated stack/cluster/account cho mọi tenant | Có thể giảm nhiều kiểu chia sẻ trực tiếp | Chi phí lớn, vá/cấu hình đồng bộ khó, control plane vẫn là điểm chung |

**Quyết định minh họa:** chọn B. Tenant thông thường dùng pooled DB với role hạn chế, truy vấn theo tenant và các lớp data protection phù hợp; tenant có dữ liệu hoặc workload rủi ro cao dùng DB/worker/storage hoặc account chuyên biệt. Cùng một hợp đồng authorization áp dụng ở API và job, còn quyền hạ tầng tách theo mức cô lập.

**Điều kiện bắt buộc:** runtime không có quyền toàn cục không cần thiết; routing tenant → DB được bảo vệ; storage không public; job có scope và nguồn tin cậy; quota/fairness hoạt động; không có fallback sang DB chung khi dedicated DB gặp lỗi.

**Bằng chứng trước phát hành:** hoàn thành test ISO-01 đến ISO-30 phù hợp từng mô hình, kiểm tra thực tế IAM/RLS/NetworkPolicy, thử migration/restore và đánh giá tải bất đối xứng.

**Rủi ro còn lại:** identity, control plane, CI/CD, nhân sự vận hành và một số dịch vụ bên thứ ba vẫn có thể dùng chung. Chi phí quản lý nhiều cấu hình có thể làm tăng sai sót nếu không tự động hóa và giám sát đầy đủ.

**Khi đánh giá lại:** thay loại dữ liệu, thêm customer-supplied code, mở rộng quy mô, sửa luồng chia sẻ liên tenant, yêu cầu pháp lý/hợp đồng thay đổi hoặc sự cố cho thấy blast radius lớn hơn dự kiến.

Quyết định phải dựa trên **threat model và chi phí vận hành có thật**, không chọn silo chỉ vì nghe an toàn hơn hoặc chọn pooled chỉ vì kiến trúc ít thành phần hơn.

## 19. Bài tập thực hành: kiểm tra một dịch vụ xử lý tài liệu nhiều tenant

**Bối cảnh:** Công ty cung cấp dịch vụ xử lý hóa đơn cho tenant A, B và C. Cấu trúc hệ thống:

- API đăng nhập xác minh token nhưng lấy `tenantId` từ header `X-Tenant`, không kiểm tra membership.
- Endpoint danh sách thêm filter tenant, nhưng endpoint xem chi tiết chỉ truy vấn theo `invoiceId`.
- Redis dùng `invoice:{id}`, permission cache dùng `user:{id}:role`.
- Worker xử lý PDF dùng chung namespace, chạy với service account có quyền đọc toàn bộ database và mọi object storage prefix.
- Queue cho phép nhiều backend publish message, worker tin `approved=true` và tenant ID trong payload.
- Một số PDF đầu ra được CDN cache mà không phân biệt tenant; URL tải có thể suy ra từ ID.
- Tenant A có tác vụ OCR rất lớn làm worker pool của B gần như dừng hoạt động.
- Support có thể bật `diagnostic=true` để xem mọi tenant mà không yêu cầu ticket.
- Khi tenant bị xóa, bản sao trong search và một số job retry vẫn tồn tại.

### Yêu cầu

1. **Định nghĩa threat model:** ít nhất ba loại actor, tài sản nhạy cảm và khả năng tấn công tương ứng.
2. **Viết năm bất biến bảo mật** về đọc, ghi, job, tài nguyên và vận hành liên tenant.
3. **Vẽ trust boundaries** từ API đến danh tính, policy, database, Redis, queue/worker, CDN/object storage, support và control plane.
4. **Chỉ ra tối thiểu tám đường thất bại cô lập**, phân loại theo confidentiality, integrity, availability hoặc quyền vận hành.
5. **Đề xuất cơ chế tenant context** cho người dùng thuộc A và B nhưng có role khác nhau; giải thích tại sao header không được xem là bằng chứng quyền.
6. **Thiết kế lại điểm thực thi** trên API, DB, job, worker và storage. Xác định lớp nào có giá trị độc lập nếu một controller quên tenant filter.
7. **Chọn mức isolation** cho tenant thông thường và tenant được phép chạy mã tùy biến/OCR lớn. Giải thích các tài nguyên dùng chung và rủi ro còn lại.
8. **Thiết kế quota** để A không chiếm hết worker, DB pool và băng thông. Nêu chỉ số đo với B.
9. **Viết mười kiểm thử có thể thực hiện**, trong đó phải có cross-tenant ID, role đa tenant, cache collision, giả message, direct object URL, PDP timeout, connection pool lây tenant, worker retry, noisy neighbor và support access.
10. **Lập ADR ngắn** với quyết định, các phương án khác, trade-off, bằng chứng cần trước phát hành và điều kiện đánh giá lại.

### Gợi ý đối chiếu

Giải pháp tối thiểu phải ràng buộc tenant với **membership và quyền ở backend**, không dựa vào header. API phải kiểm tra object/action; DB và runtime credentials phải giới hạn phạm vi; cache keys gắn tenant nhưng cache service vẫn cần ACL; queue message không tự đáng tin; worker kiểm tra job từ kho tin cậy và không dùng quyền toàn cục; tệp riêng tư và download có authorization hoặc capability đúng scope.

Cần xem **đường phụ thuộc ẩn**: CDN cache, search index, log, control plane và support tool. Đối với OCR do người dùng cung cấp hoặc workload nguy hiểm, cân nhắc worker pool/sandbox/VM riêng và quota CPU/RAM/time. Một namespace Kubernetes tự nó không bảo đảm ranh giới đủ mạnh cho mọi workload.

**Kết quả đạt:** với tenant A không có quyền trên tài sản B, mọi đường đã nêu đều không được đọc/ghi/đưa dữ liệu B ra ngoài hoặc làm suy giảm dịch vụ B vượt giới hạn thiết kế. Các trường hợp chia sẻ hợp pháp và quyền vận hành đặc biệt phải được ghi thành ngoại lệ có kiểm soát.

## 20. Checklist đánh giá isolation giữa tenant

1. **Tenant là đơn vị nào?** Tổ chức, account, workspace hay dự án; có người dùng đa tenant hoặc chia sẻ có chủ đích không?
2. **Threat model có nêu tenant độc hại hoặc workload bị chiếm không?** Có giả định customer-supplied code hoặc tenant có thể chạy job nặng không?
3. **Các ranh giới dùng chung và riêng đã được kê khai chưa?** App, compute, DB, cache, queue, storage, mạng, IAM/KMS, control plane và pipeline.
4. **Nguồn tenant context có được xác minh không?** Có chặn header/body/path chưa được đối chiếu membership?
5. **Mỗi API có kiểm tra quyền theo object/action không?** Endpoint search, list/count, export và đường legacy có được phủ?
6. **DB privilege có thực sự giới hạn không?** Role runtime, query scope, RLS, owner, `BYPASSRLS`, transaction state và connection pool đã kiểm tra?
7. **Có kiểm soát data leakage qua cache/search/CDN/analytics không?** Cả metadata, aggregate và dữ liệu dẫn xuất?
8. **Queue và worker có giữ đúng scope không?** Tin cậy nguồn job, policy tại thời điểm chạy, reset context và idempotency?
9. **Workload A có thể truy cập file, secret, network hoặc storage của B không?** Cấu hình container/VM, IAM và NetworkPolicy có được thử thực tế?
10. **Tệp và liên kết tải được bảo vệ thế nào?** Object key, signed URL, thời hạn, phương thức, quyền list và khả năng thu hồi?
11. **Một tenant có thể tạo noisy neighbor không?** Có quota, concurrency budget, fairness, backpressure và SLO theo tenant?
12. **Control plane có thể phá tất cả khoang không?** Ai sửa routing, IAM, KMS, backup, migration và cách kiểm soát thay đổi?
13. **Khi lỗi có fail secure không?** Thiếu context, PDP timeout, mapping sai, worker crash, cache stale và credential hết hạn?
14. **Tenant lifecycle đã được review chưa?** Provisioning, membership change, sharing, migration, backup/restore và offboarding?
15. **Có bằng chứng thực thi và test âm không?** Đã quan sát DB, queue, storage, CDN và quyền hiệu dụng thay vì chỉ mã HTTP?
16. **Có báo cáo rủi ro còn lại không?** Các shared dependencies, kernel/cloud/control-plane và SLO không được cô lập hoàn toàn có được nêu cụ thể?

## Ghi nhớ

**Isolation giữa tenant** không chỉ là gắn một nhãn `tenantId` lên dữ liệu. Đó là thiết kế **ranh giới có thể thực thi và kiểm chứng** giữa những chủ thể, tài nguyên và workload khác nhau. Muốn bảo vệ tenant B trước hành vi của tenant A, cần **tenant context đáng tin, authorization theo đối tượng, quyền DB/IAM hạn chế, bảo vệ cache–queue–storage, compute/network isolation và quota tài nguyên**. Mọi mô hình pooled, bridge hay silo đều có rủi ro còn lại tại các thành phần dùng chung. Hãy chọn mức cô lập theo threat model, **không mở quyền khi kiểm tra lỗi**, đánh giá cả control plane và đường vận hành, rồi chứng minh bằng **kiểm thử cross-tenant, fault injection, concurrency và đo tải bất đối xứng** trước khi triển khai.
