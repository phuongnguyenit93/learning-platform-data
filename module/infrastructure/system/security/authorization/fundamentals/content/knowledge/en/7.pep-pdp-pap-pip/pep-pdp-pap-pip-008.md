# Trust boundary giữa PEP và PDP — Ranh giới tin cậy trong quyết định phân quyền

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định cấp quyền dựa trên **principal, action, resource và context**. Chương **PEP PDP PAP PIP** giải thích các thành phần tham gia vào quyết định và thực thi phân quyền. Bài này tập trung vào một ranh giới đặc biệt quan trọng: **PEP gửi dữ liệu gì cho PDP, PDP tin dữ liệu ấy ở mức nào, và PEP tin kết quả trả về ra sao?**

Sau bài học, bạn có thể:

1. Phân biệt trách nhiệm của **Policy Enforcement Point (PEP)**, **Policy Decision Point (PDP)**, **Policy Administration Point (PAP)** và **Policy Information Point (PIP)**.
2. Nhận diện những ranh giới tin cậy khi principal đi từ client tới PEP, rồi từ PEP tới PDP; xác định nơi phải xác thực danh tính và nguồn thuộc tính.
3. Thiết kế hợp đồng yêu cầu/đáp ứng giữa PEP và PDP có action, resource, tenant, version, ngữ cảnh và dữ liệu truy vết rõ ràng.
4. Bảo vệ kết nối PEP–PDP, kiểm soát caller service, chống giả mạo, dùng lại quyết định sai ngữ cảnh, rò rỉ tenant và **fail open** khi PDP không sẵn sàng.
5. Thực thi kết quả ở server, kết hợp RBAC, ABAC, quyền cấp đối tượng, kiểm toán và các phép kiểm thử xuyên ranh giới tin cậy.

## 1. PEP, PDP, PAP và PIP giữ vai trò nào?

Một mô hình phân quyền thường chia trách nhiệm ra nhiều thành phần:

| Thành phần | Trách nhiệm | Ví dụ trong hệ thống tài liệu |
| --- | --- | --- |
| **PEP (Policy Enforcement Point)** | Chặn request, gửi thông tin cần thiết để xét quyền, **thực thi** quyết định | API kiểm tra quyền trước khi trả tệp hoặc cập nhật tài liệu |
| **PDP (Policy Decision Point)** | Đánh giá chính sách với chủ thể, hành động, tài nguyên, ngữ cảnh để đưa ra quyết định | Dịch vụ authorization trả **PERMIT** hoặc **DENY** |
| **PAP (Policy Administration Point)** | Quản lý, sửa đổi, phê duyệt, phát hành chính sách | Công cụ quản trị RBAC/ABAC và phiên bản policy |
| **PIP (Policy Information Point)** | Cung cấp thuộc tính, quan hệ và dữ liệu cần cho PDP | Kho membership, ACL, quan hệ sở hữu, trạng thái tài liệu |

**PEP là nơi hành động bị cho phép hoặc bị chặn.** PDP có thể trả kết quả đúng, nhưng nếu PEP bỏ qua kết quả thì quyền vẫn bị vượt qua. Ngược lại, PEP không nên tự suy diễn rằng một phản hồi lỗi hoặc một rule không khớp của PDP là cho phép.

Một cách diễn đạt ngắn:

~~~text
Client -> PEP: "Tôi muốn đọc tài liệu doc-72"
PEP -> PDP: "Principal usr-42 có được document.read trên doc-72 không?"
PDP -> PEP: "DENY"
PEP -> Client: Từ chối, không trả nội dung tài liệu
~~~

Mô hình này là **phân chia trách nhiệm logic**. PEP và PDP có thể nằm cùng tiến trình dưới dạng thư viện, hoặc là hai dịch vụ riêng nối qua mạng. Khi tách thành hai dịch vụ, **kết nối giữa chúng trở thành một ranh giới tin cậy có thể bị khai thác**.

## 2. Trust boundary giữa PEP và PDP nghĩa là gì?

**Trust boundary (ranh giới tin cậy)** là nơi dữ liệu hoặc quyền điều khiển đi từ một miền có mức độ tin cậy này sang miền khác. Ở mỗi ranh giới, cần xác định: ai gửi thông tin, nguồn nào đã xác minh thông tin, bên nhận được phép tin phần nào, và bên nào chịu trách nhiệm kiểm tra tiếp.

~~~mermaid
flowchart LR
    C["Client / caller không được tin mặc định"]
    subgraph A["Miền ứng dụng"]
      PEP["PEP: API, middleware hoặc service"]
      DATA["Kho tài nguyên"]
    end
    subgraph Z["Miền quyết định quyền"]
      PDP["PDP: policy engine"]
      PIP["PIP: nguồn thuộc tính"]
      PAP["PAP: quản lý policy"]
    end
    C -->|"Request, token, tham số tự khai"| PEP
    PEP -->|"Yêu cầu quyết định: kênh xác thực"| PDP
    PDP -->|"Tra dữ liệu có thẩm quyền"| PIP
    PAP -->|"Policy được phê duyệt / phát hành"| PDP
    PDP -->|"Quyết định và nghĩa vụ thực thi"| PEP
    PEP -->|"Truy cập chỉ sau khi PERMIT hợp lệ"| DATA
~~~

Có ba ranh giới khác nhau, dù chúng xuất hiện trong cùng một luồng request:

1. **Client → PEP:** client có thể sửa URL, body và header. PEP phải xác thực người dùng/dịch vụ, lấy principal đáng tin cậy và không coi role hoặc user ID do client tự khai là sự thật.
2. **PEP → PDP:** PDP phải biết request đến từ **PEP được phép gọi**; đồng thời phải hiểu dữ liệu nào PEP đã xác minh, dữ liệu nào cần kiểm tra lại với PIP. PEP cũng phải bảo đảm quyết định nhận về thực sự từ PDP tin cậy và thuộc **đúng yêu cầu**.
3. **PDP → PIP/PAP:** một PDP được gọi từ PEP hợp lệ vẫn có thể ra quyết định sai nếu dữ liệu quyền hoặc policy bị giả mạo, sai tenant, quá cũ hay bị sửa trái phép. Nguồn dữ liệu và quy trình phát hành policy cũng cần kiểm soát truy cập.

Điểm khó nhất là **danh tính của một dịch vụ gọi PDP và danh tính người dùng đang được xét quyền là hai thứ khác nhau**. Ví dụ **actor service** là API **documents-api**, trong khi **effective principal** được xét là người dùng **usr-42**. Việc xác thực documents-api với PDP không tự chứng minh rằng nội dung nó gửi về usr-42 là đúng. Độ tin cậy của assertion người dùng phụ thuộc vào cách documents-api được thiết kế, kiểm soát và giám sát.

## 3. Luồng mẫu qua các ranh giới tin cậy

Giả sử user **usr-42** muốn đọc tài liệu **doc-72** trong tenant **org-a**. PEP nằm trong **documents-api**; PDP là **authorization-service**; PIP cung cấp membership và ACL.

~~~mermaid
sequenceDiagram
    participant U as User / Client
    participant E as PEP: documents-api
    participant D as PDP: authorization-service
    participant I as PIP: membership / ACL
    participant R as Resource store

    U->>E: GET /tenants/org-a/documents/doc-72 + token
    E->>E: Xác minh token và ánh xạ usr-42
    E->>R: Tải metadata doc-72 và tenant thực
    R-->>E: doc-72 thuộc org-a, version=9
    E->>D: Yêu cầu xét quyền qua kênh PEP đã xác thực
    D->>D: Xác thực caller service của PEP
    D->>I: Tra membership, grant và policy attributes
    I-->>D: Thuộc tính được kiểm chứng
    D-->>E: PERMIT hoặc DENY + dữ liệu ràng buộc
    alt PERMIT hợp lệ, đúng input và nghĩa vụ được thực thi
        E->>R: Đọc resource theo phiên bản/phạm vi đã kiểm tra
        R-->>E: Nội dung được phép
        E-->>U: Trả dữ liệu được phép
    else DENY, lỗi hoặc không thể xác minh
        E-->>U: Chặn request
    end
~~~

Việc xác thực ở bước đầu chủ yếu trả lời **principal của request là ai**. Việc xác thực giữa PEP và PDP trả lời **dịch vụ nào được phép gửi yêu cầu ra quyết định**. Quyết định của PDP tiếp tục trả lời **principal có được thực hiện action trên resource trong context tương ứng hay không**.

Nếu bỏ một trong ba câu hỏi, hệ thống có thể tạo ra đường vượt quyền dù các thành phần còn lại được xây dựng đúng.

## 4. Đe dọa khi dữ liệu đi qua ranh giới

| Tình huống | Vấn đề | Biện pháp thiết kế |
| --- | --- | --- |
| Client gửi **X-User-Id: admin** | PEP hoặc PDP tin user ID tự khai | PEP xây principal từ session/token đã xác minh; PDP chỉ tin assertion của caller đủ thẩm quyền |
| Client gửi **X-Role: tenant_admin** | Role tự khai trở thành grant | Tra role ở nguồn có thẩm quyền hoặc dùng claim đã kiểm chứng theo chính sách |
| Client thay **tenantId** | Truy cập chéo tổ chức | Xác minh membership, tenant thực của resource và scope của grant |
| Dịch vụ lạ gọi trực tiếp endpoint PDP | Mạo danh PEP và yêu cầu kiểm tra với ngữ cảnh giả | Xác thực/ủy quyền **caller service**, hạn chế mạng và API của PDP |
| Token được cấp cho API A đem gọi PDP | Confused audience hoặc token substitution | Kiểm tra issuer, audience, loại token, expiry và scope của credential |
| Phản hồi **PERMIT** cho tài nguyên X bị dùng cho Y | Áp dụng quyết định sai request | Ràng buộc quyết định với principal, action, resource, tenant, phiên bản và thời hạn |
| PDP không phản hồi, PEP tự cho phép | **Fail open** khi bị timeout hoặc outage | Chặn thao tác khi không có **PERMIT** hợp lệ; audit trạng thái sự cố |
| Metadata từ PIP bị sửa hoặc quá cũ | PDP ra quyết định trên quan hệ quyền sai | Xác thực nguồn PIP, kiểm soát tính toàn vẹn, version và freshness |
| PEP bỏ qua nghĩa vụ redaction | Quyết định có điều kiện bị thực thi không đầy đủ | PEP chỉ cho phép khi áp dụng được toàn bộ obligation bắt buộc |
| Policy mới không được phê duyệt | PDP dùng rule cấp quyền sai | Phân quyền PAP, review, version và kiểm soát phát hành |

Những kiểm soát như **TLS/mTLS** hoặc mạng private bảo vệ một phần đường truyền và danh tính dịch vụ. Chúng **không tự biến thuộc tính nghiệp vụ do client gửi thành dữ liệu đáng tin**. Cần bảo vệ cả nguồn và cách tạo ra thông tin được PDP sử dụng.

## 5. PEP phải tạo request xét quyền từ nguồn nào?

Một hợp đồng yêu cầu đến PDP nên làm rõ cả **giá trị** lẫn **nguồn tin cậy** của từng trường.

| Trường | Ví dụ | Nguồn đáng tin cậy |
| --- | --- | --- |
| **principal** | User **usr-42** | Session/token đã xác thực và ánh xạ nội bộ |
| **actor** | Service **documents-api-prod** | Danh tính workload/service của PEP được PDP xác thực |
| **action** | **document.read** | Ánh xạ cố định từ route và nghiệp vụ tại server |
| **resource.id** | **doc-72** | Có thể xuất phát từ URL nhưng phải tra đúng tài nguyên phía server |
| **resource.tenantId** | **org-a** | Metadata tài nguyên trong database hoặc PIP có thẩm quyền |
| **resource.version** | **9** | Version/ETag từ kho dữ liệu tin cậy |
| **context.tenantId** | **org-a** | Tenant được PEP kiểm chứng với membership; không chỉ từ header |
| **context.authnLevel** | **mfa** | Kết quả xác thực đã kiểm chứng, đúng phiên hiện hành |
| **requestId** | **req-204** | Sinh tại server để theo dõi yêu cầu |

Ví dụ một request nội bộ:

~~~json
{
  "schemaVersion": 1,
  "requestId": "authz-204",
  "actor": {
    "kind": "service",
    "id": "svc-documents-api-prod"
  },
  "principal": {
    "kind": "user",
    "id": "usr-42"
  },
  "action": "document.read",
  "resource": {
    "type": "document",
    "id": "doc-72",
    "tenantId": "org-a",
    "version": 9
  },
  "context": {
    "activeTenantId": "org-a",
    "authenticationLevel": "mfa",
    "requestedAt": "2026-11-28T10:00:00Z"
  }
}
~~~

Đây là **hợp đồng minh họa giữa hai dịch vụ đã được kiểm soát**. Nó không phải JSON mà client công khai được phép gửi thẳng đến PDP và tự khai rằng mình là service **documents-api-prod**. PDP cần xác minh caller thật từ kết nối hoặc credential; nếu đối tượng actor cũng xuất hiện trong payload, cần kiểm tra nó **khớp danh tính đã xác thực**.

**Không đưa access token của người dùng vào log hoặc request PDP nếu không cần thiết.** Thiết kế có thể gửi ID principal đã được PEP xác minh, gửi assertion có chữ ký thích hợp, hoặc để PDP tự xác minh một bằng chứng danh tính có audience dành cho PDP. Mỗi phương án có khác biệt về tin cậy, quyền riêng tư và vận hành.

### 5.1. Hai cách kiểm soát nguồn thuộc tính

**Cách A — PDP tin assertion của PEP đã xác thực và được ủy quyền.** PEP chịu trách nhiệm xác minh user, tải metadata resource và truyền thuộc tính. PDP chỉ chấp nhận assertion từ những PEP được phép, theo schema và scope đã quy định.

Ưu điểm là ít truy vấn ngược và độ trễ thấp. Rủi ro là PEP bị xâm nhập hoặc lập trình sai có thể tự khai owner, tenant hoặc role để đánh lừa PDP. Cần review, giới hạn danh tính PEP và kiểm thử hợp đồng dữ liệu chặt chẽ.

**Cách B — PDP tra lại các thuộc tính quan trọng qua PIP.** PEP truyền principal ID, action và resource ID; PDP tự tải membership, owner, tenant, classification hoặc grant từ nguồn có thẩm quyền. Cách này giảm phụ thuộc vào assertion nghiệp vụ của PEP nhưng tăng độ trễ, phụ thuộc kết nối PIP và yêu cầu đồng bộ trạng thái.

Thực tế thường **kết hợp**: PEP xác thực user và xác định action; PDP xác thực service PEP và lấy thêm quan hệ/thuộc tính nhạy cảm từ PIP. Quyết định cuối cần có hợp đồng rõ thuộc tính nào do bên nào chịu trách nhiệm và khi nào dữ liệu được xem là đủ mới.

### 5.2. Action phải được chuẩn hóa ở server

Các chuỗi **read**, **get**, **view**, **download** có thể mang nghĩa quyền khác nhau. Đừng gửi method HTTP và để PDP đoán quyền từ tên URL. PEP nên ánh xạ endpoint sang action nghiệp vụ cụ thể, chẳng hạn:

| Endpoint | Action |
| --- | --- |
| GET /documents/:id | **document.read** |
| GET /documents/:id/download | **document.download** |
| POST /documents/:id/share | **document.share** |
| DELETE /documents/:id | **document.delete** |

Action đã chuẩn hóa cho phép PDP dùng ma trận quyền nhất quán và tránh một route mới bị bỏ lọt khỏi kiểm tra.

## 6. Xác thực và ủy quyền kết nối PEP–PDP

Một PDP từ xa có thể là điểm quyết định dùng chung cho nhiều dịch vụ. Không nên giả định “request đến từ mạng nội bộ” nghĩa là hợp lệ.

**Các lớp kiểm soát cốt lõi:**

1. **Xác thực service caller:** có thể dùng mTLS, workload identity hoặc access token của service. Kiểm tra thực sự danh tính PEP, không chỉ chứng chỉ tồn tại hoặc token được decode.
2. **Ủy quyền PEP:** chỉ những service được đăng ký mới được gọi phương thức PDP tương ứng; giới hạn PEP nào được xét quyền trên hệ thống/tenant hoặc loại tài nguyên nào.
3. **Bảo vệ kênh:** bảo mật tính toàn vẹn và bí mật đường truyền. Với mTLS, kiểm tra danh tính theo SAN/định danh workload đã đăng ký và trust anchor phù hợp; với JWT, kiểm tra chữ ký, issuer, audience, thời hạn và scope.
4. **Ràng buộc assertion:** nếu principal/actor có trong payload, không để payload giả mạo hoặc ghi đè danh tính đã xác thực ở tầng transport.
5. **Schema và giới hạn đầu vào:** validate action, resource type, ID, tenant, dữ liệu enum, kích thước payload, thời hạn xử lý và các trường bắt buộc.
6. **Tách quyền PAP/PDP/PIP:** quyền gọi PDP để xin quyết định không cấp quyền tự sửa policy, cập nhật grant hoặc truy xuất thông tin riêng của tenant khác.

Mô hình mTLS chỉ là ví dụ; một kết nối in-process không cần mTLS giữa hàm gọi và thư viện. Tuy nhiên, các đối tượng truyền vào vẫn cần được xây dựng từ dữ liệu đã xác thực và chuẩn hóa. Khi policy engine chạy chung process, **ranh giới tin cậy về dữ liệu vẫn tồn tại** giữa HTTP request thô và dữ liệu authorization đáng tin.

### 6.1. Vì sao xác thực service PEP vẫn chưa đủ?

Giả sử PDP đã xác minh caller là **orders-api-prod**. Service này gửi:

~~~json
{
  "principal": {"id": "usr-admin"},
  "action": "order.delete",
  "resource": {"id": "order-900", "tenantId": "other-tenant"}
}
~~~

Việc kết nối đến từ **orders-api-prod** không chứng minh **usr-admin** đã đăng nhập, **order-900** thuộc tenant nào, hoặc service có quyền xác nhận một user của tenant khác. PDP phải có chính sách tin cậy cho assertion của orders-api-prod hoặc tự kiểm chứng thông tin tương ứng. Nếu thiếu bằng chứng đáng tin cậy cho các thuộc tính quan trọng, kết quả không thể là **PERMIT**.

## 7. Phản hồi của PDP phải gắn với đúng request

Giả sử PDP cho phép **usr-42** đọc **doc-72**, nhưng PEP vô tình dùng phản hồi ấy để cho **usr-43** xóa **doc-73**. Ngay cả một kết quả **PERMIT** do PDP thật trả về cũng sẽ gây lỗ hổng nếu được áp dụng sai ngữ cảnh.

Một phản hồi minh họa:

~~~json
{
  "schemaVersion": 1,
  "requestId": "authz-204",
  "decision": "PERMIT",
  "policyVersion": "policy-v17",
  "resourceVersion": 9,
  "obligations": [
    {
      "type": "redact_fields",
      "fields": ["internalNotes"]
    }
  ]
}
~~~

PEP cần đảm bảo phản hồi đến qua kênh PDP tin cậy, đúng **request đang chờ**, đúng tài nguyên/phiên bản hoặc fingerprint theo giao thức, và mọi **obligation** bắt buộc có thể được thực thi.

**Request ID là mã tương quan, không tự nó là chữ ký mật mã.** Chỉ so sánh một chuỗi request ID không bảo đảm tính toàn vẹn nếu kênh hoặc caller đã bị giả mạo. Phải kết hợp xác thực kênh, quản lý request chưa hoàn thành và kiểm tra ràng buộc input/decision theo hợp đồng.

### 7.1. Obligation và advice

Một PDP có thể trả điều kiện bổ sung, chẳng hạn **chỉ hiển thị trường nhất định**, **yêu cầu che dữ liệu**, **hạn mức tải** hoặc **bổ sung audit**. Nếu policy định nghĩa đây là **obligation bắt buộc**, PEP không được bỏ qua và tiếp tục trả toàn bộ dữ liệu khi chưa thực hiện được.

Phân biệt **obligation** bắt buộc với **advice** (gợi ý không bắt buộc) theo engine đang dùng. Một PEP không hiểu obligation bắt buộc hoặc không thể áp dụng an toàn phải **từ chối** hoặc xử lý theo giao thức đã quy định; không được mặc định chuyển thành permit không điều kiện.

### 7.2. Resource có thể thay đổi sau quyết định

Một quyền được xét với **doc-72 version 9** có thể không còn đúng nếu tài liệu bị chuyển tenant, đổi chủ sở hữu, thay classification hoặc bị thu hồi chia sẻ trước khi thao tác diễn ra.

Với hành động ghi hoặc xóa, nên thực hiện kiểm tra quyền và cập nhật dữ liệu trong transaction/conditional update phù hợp. Với hành động đọc, cần bảo đảm dữ liệu trả về tương ứng phiên bản/phạm vi đã xét hoặc kiểm tra lại khi trạng thái thay đổi. Đây là vấn đề **time-of-check to time-of-use (TOCTOU)**; một quyết định **PERMIT** không có hiệu lực vô thời hạn và không tự áp dụng cho mọi phiên bản của tài nguyên.

## 8. Ví dụ TypeScript: PEP thực thi quyết định an toàn

Ví dụ sau diễn tả PEP trong API đọc tài liệu. Các hàm phụ thuộc là interface minh họa; middleware xác thực phải tạo **VerifiedUser** từ session/token hợp lệ, và client PDP phải được cấu hình kết nối tin cậy có xác thực service.

~~~typescript
type VerifiedUser = {
  id: string;
  active: boolean;
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  version: number;
};

type AuthzInput = {
  requestId: string;
  actorServiceId: string;
  principalId: string;
  action: "document.read";
  resource: {
    id: string;
    tenantId: string;
    version: number;
  };
};

type PdpResponse = {
  requestId: string;
  decision: "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
  resourceVersion: number;
  policyVersion: string;
  obligations?: Array<{
    type: string;
    fields?: string[];
  }>;
};

type Request = {
  documentId: string;
  requestedTenantId: string;
};

type Result =
  | { status: 200; document: unknown }
  | { status: 403 | 404 | 503 };

interface TrustedServices {
  authenticatedUser(): Promise<VerifiedUser | null>;
  hasActiveMembership(userId: string, tenantId: string): Promise<boolean>;
  getDocumentMeta(id: string): Promise<DocumentMeta | null>;
  readDocumentAtVersion(id: string, version: number): Promise<unknown | null>;
  newRequestId(): string;
  // Client PDP xác thực server PDP và tự chứng minh danh tính caller service.
  decide(input: AuthzInput): Promise<PdpResponse>;
  redactKnownFields(document: unknown, fields: string[]): unknown;
  audit(event: Record<string, unknown>): void;
}

async function readProtectedDocument(
  request: Request,
  services: TrustedServices
): Promise<Result> {
  const user = await services.authenticatedUser();
  if (!user?.active) return { status: 403 };

  const document = await services.getDocumentMeta(request.documentId);
  if (!document || document.tenantId !== request.requestedTenantId) {
    return { status: 404 };
  }

  if (!await services.hasActiveMembership(user.id, document.tenantId)) {
    return { status: 404 };
  }

  const input: AuthzInput = {
    requestId: services.newRequestId(),
    actorServiceId: "svc-documents-api-prod",
    principalId: user.id,
    action: "document.read",
    resource: {
      id: document.id,
      tenantId: document.tenantId,
      version: document.version
    }
  };

  let decision: PdpResponse;
  try {
    decision = await services.decide(input);
  } catch {
    services.audit({
      requestId: input.requestId,
      principalId: user.id,
      action: input.action,
      decision: "DENY",
      reason: "pdp_unavailable"
    });
    return { status: 503 }; // Từ chối thực thi khi PDP không sẵn sàng.
  }

  const decisionMatches =
    decision.requestId === input.requestId &&
    decision.resourceVersion === input.resource.version &&
    typeof decision.policyVersion === "string" &&
    decision.policyVersion.length > 0;

  if (!decisionMatches || decision.decision !== "PERMIT") {
    return { status: 403 };
  }

  // Chỉ hỗ trợ obligation redaction đã được định nghĩa rõ.
  const obligations = decision.obligations ?? [];
  if (obligations.some(item =>
    item.type !== "redact_fields" || !Array.isArray(item.fields)
  )) {
    return { status: 403 };
  }

  // Tải đúng phiên bản đã xét; không trả dữ liệu đã đổi trạng thái.
  const content = await services.readDocumentAtVersion(
    document.id,
    document.version
  );
  if (content === null) return { status: 404 };

  const fields = obligations.flatMap(item => item.fields ?? []);
  const safeContent = services.redactKnownFields(content, fields);

  services.audit({
    requestId: input.requestId,
    principalId: user.id,
    action: input.action,
    resourceId: document.id,
    tenantId: document.tenantId,
    decision: "PERMIT",
    policyVersion: decision.policyVersion
  });

  return { status: 200, document: safeContent };
}
~~~

**Giới hạn của ví dụ:** Nó trình bày hợp đồng logic ở PEP, chưa cài đặt xác thực token, cấu hình mTLS, validate schema runtime hoặc transaction của database. Trong sản phẩm thật, cần validate phản hồi PDP theo schema; tránh để thuộc tính runtime bị ép kiểu sai. **redactKnownFields** phải có danh sách trường hợp lệ và xử lý không rõ trường theo hướng an toàn. Nếu dữ liệu và quyền có thể thay đổi giữa lúc kiểm tra và trả kết quả, cơ chế **readDocumentAtVersion** cần thực sự bảo đảm điều kiện đó bằng datastore, snapshot hoặc cơ chế tương đương.

Không dùng một giá trị boolean **true** do client tự gửi thay cho kết quả của PDP. Cũng không lấy **actorServiceId** từ header công khai: trong hệ thống thực tế danh tính actor được xác nhận bởi lớp service authentication phía PDP, và trường trong payload chỉ để đối chiếu/phục vụ audit.

## 9. Tenant và quyền cấp đối tượng: không được mất ngữ cảnh khi gọi PDP

Giả sử **usr-42** có vai trò **editor** ở **org-a**, nhưng chỉ là **viewer** ở **org-b**. Một tài liệu **doc-72** thực sự thuộc **org-b**.

Sai lầm thường gặp: PEP nhận path **/tenants/org-a/documents/doc-72**, gửi PDP **tenant=org-a** theo URL, PDP phát hiện user là editor trong org-a rồi cho sửa doc-72. Cả PEP và PDP đã bỏ qua **tenant thực của tài nguyên**.

Quy trình đúng gồm:

1. PEP xác thực principal và kiểm tra tenant mà principal đang chọn có hợp lệ.
2. PEP hoặc PDP/PIP lấy **tenant thực của doc-72** từ nguồn có thẩm quyền.
3. Quy tắc chính sách đối chiếu principal, action, membership, resource, tenant và điều kiện ABAC.
4. Nếu resource thuộc org-b, không dùng role editor của org-a để cho phép action trên org-b.
5. Trường hợp có chia sẻ xuyên tenant phải đi qua **policy riêng được định nghĩa rõ**, không tự tạo quyền qua header hoặc tham chiếu.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| User có quyền sửa tại org-a, sửa document của org-a | Có thể **PERMIT** nếu các điều kiện khác thỏa |
| Cùng user sửa document của org-b khi chỉ có role viewer ở đó | **DENY** |
| PEP gửi resource tenant từ header nhưng database xác nhận tenant khác | **DENY**, báo lỗi hợp đồng hoặc đánh giá lại dữ liệu tin cậy |
| Client tự đổi **X-User-Id** thành admin | Không tăng quyền |
| Service gọi PDP thay mặt user nhưng thiếu ngữ cảnh ủy quyền | Không được tự cho phép |

**Object-level authorization** luôn cần đối chiếu tài nguyên thực được yêu cầu, đặc biệt ở endpoint đọc/xóa theo ID, xuất dữ liệu, tải file và truy vấn tập hợp. Nếu chỉ kiểm tra role tổng quát mà không kiểm tra quyền với đối tượng cụ thể, hệ thống dễ xuất hiện **BOLA/IDOR**.

### 9.1. Ủy quyền thay mặt người dùng

Với workflow bất đồng bộ, actor có thể là **report-worker**, còn effective principal là **usr-42**. PDP cần biết **ai đang gọi**, **ai được đại diện**, **scope ủy quyền** và **tenant** để tránh **confused deputy**: dịch vụ có quyền rộng thực hiện thay user một hành động user không có quyền.

PDP không nên chấp nhận chuỗi **effectiveUserId** tự khai như bằng chứng ủy quyền. Cần token exchange, delegated token hoặc cơ chế nội bộ đáng tin cậy có phạm vi và thời hạn rõ ràng. PEP và worker phải lưu đủ ngữ cảnh để PDP đánh giá và audit.

## 10. PDP không khả dụng, dữ liệu lỗi và cache quyết định

Một ranh giới tin cậy an toàn phải xác định hành vi khi PDP hoặc PIP gặp sự cố.

| Tình trạng | Cách xử lý tại PEP |
| --- | --- |
| PDP trả **PERMIT** hợp lệ, đúng request, nghĩa vụ được thực thi | Cho phép trong đúng phạm vi đã xét |
| PDP trả **DENY** | Chặn hành động |
| PDP trả **NOT_APPLICABLE** | **Deny by default** |
| PDP trả **INDETERMINATE** | **Fail closed**, chặn hành động |
| PDP timeout, TLS fail, token service hết hạn | Không coi lỗi thành permit; chặn và phát tín hiệu vận hành |
| PDP trả dữ liệu sai schema, thiếu request binding hoặc policy metadata bắt buộc | Không thực thi; ghi lỗi hợp đồng |
| Không thể tải tenant, ACL, trạng thái tài nguyên tin cậy | Không kết luận permit từ dữ liệu thiếu |
| Cache có kết quả permit nhưng tài nguyên đã đổi version | Không dùng lại kết quả cũ |

**Fail closed** là hành động bảo mật ở PEP: không trả dữ liệu hay thực hiện thay đổi khi không có quyết định cho phép đáng tin. HTTP response có thể là **403**, **404** (che giấu tài nguyên) hoặc **503** (sự cố dịch vụ phân quyền) tùy hợp đồng API, nhưng không vì thiếu PDP mà trả dữ liệu trái phép.

### 10.1. Cache kết quả PDP đúng phạm vi

Cache cho phép giảm độ trễ khi PDP được gọi thường xuyên, nhưng key phải gắn với **toàn bộ dữ liệu có ảnh hưởng đến quyền**. Thường gồm principal, actor/ủy quyền, action, resource, tenant, version/thuộc tính resource, phiên bản policy, và các điều kiện context quan trọng.

Không thể dùng key chỉ có **resourceId** rồi trả lại một permit cho mọi user. Không dùng quyết định **document.read** để cho **document.delete**. Không mặc định permit ở tenant A cũng có hiệu lực ở tenant B.

Thời hạn cache cần cân nhắc độ mới membership, thu hồi grant, thay đổi trạng thái tài khoản, việc chuyển tài nguyên và thay đổi policy. Khi cần quyền cập nhật ngay, sử dụng invalidation/version hoặc tra lại PDP/PIP theo thiết kế. Nếu bật **offline permit cache** khi PDP mất kết nối, đó là một **ngoại lệ bảo mật có chủ đích** cần threat model và thời hạn rất chặt; không tự động áp dụng trên các thao tác nhạy cảm.

### 10.2. Giới hạn hiệu năng và độ sẵn sàng

Gọi PDP qua mạng tạo thêm độ trễ và phụ thuộc vận hành. Dùng timeout rõ ràng, circuit breaker, retry có giới hạn và quan sát tỷ lệ lỗi. Retry phải tránh tạo tải bão vào PDP; các quyết định quyền mang hiệu ứng đọc thường có thể được gọi lại, nhưng phải duy trì đúng ngữ cảnh và kết quả.

Một số triển khai đưa PDP xuống **sidecar** hoặc thư viện trong service để giảm độ trễ. Cách đó làm thay đổi vị trí kết nối, nhưng PEP vẫn phải xác minh input và thực thi output; đồng thời cần quản lý phiên bản policy, bản phân phối cấu hình và độ mới dữ liệu.

## 11. PAP/PIP cũng ảnh hưởng đến trust boundary

Ranh giới PEP–PDP không thể bảo vệ quyền nếu **policy** hoặc **thuộc tính** mà PDP sử dụng bị sửa trái phép.

**PAP:** cần phân quyền cho người/quy trình chỉnh sửa rule, phê duyệt thay đổi nhạy cảm, gắn version, theo dõi phát hành và rollback có kiểm soát. Quyền **đánh giá policy** của PEP không được đồng nghĩa với quyền **cập nhật policy**. Có thể kiểm tra chữ ký/tính toàn vẹn của gói policy khi phát hành qua hạ tầng không tin cậy.

**PIP:** cần kiểm soát dữ liệu membership, role, quan hệ owner, resource classification và trạng thái tenant. Nếu PDP lấy thuộc tính từ PIP, phải xác thực PIP, kiểm soát scope truy vấn và bảo đảm dữ liệu thuộc **đúng tenant**. Thuộc tính không xác minh được không thể âm thầm nhận giá trị thuận lợi cho việc cấp quyền.

**Policy version:** PEP có thể gửi input theo schema version 2 trong khi PDP vẫn hiểu schema version 1. Cần kiểm tra tương thích và có quy tắc từ chối/khôi phục khi không tương thích. Đừng coi một trường không nhận diện được là bằng chứng đồng ý cấp quyền.

## 12. Audit và quan sát quyết định xuyên dịch vụ

Bản ghi audit hữu ích cần giúp trả lời **ai yêu cầu**, **PEP nào chuyển tiếp**, **PDP nào đánh giá**, **dữ liệu/chính sách nào được sử dụng**, **quyết định cuối** và **hành động có được thực thi**.

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| **requestId / traceId** | authz-204 | Ghép log PEP, PDP, PIP với cùng thao tác |
| **actorServiceId** | svc-documents-api-prod | Truy vết PEP gọi PDP |
| **principalId / effectivePrincipalId** | usr-42 | Truy vết chủ thể đang được xét quyền |
| **action** | document.read | Tránh nhầm quyền đọc/sửa/xóa |
| **resourceType/resourceId/tenantId** | document/doc-72/org-a | Truy vết phạm vi |
| **decision / reason** | DENY / tenant_mismatch | Giải thích chặn |
| **policyVersion** | policy-v17 | Tái hiện rule được dùng |
| **resourceVersion** | 9 | Đối chiếu dữ liệu tại thời điểm đánh giá |
| **enforcementOutcome** | blocked / returned_redacted | Phân biệt quyết định với hành động thực tế |

Có thể ghi thêm latency của PDP, nguồn PIP, trạng thái cache và mã lỗi hợp đồng theo nhu cầu vận hành. **Không ghi nguyên access token, cookie, private key, dữ liệu nhạy cảm của resource hoặc toàn bộ assertion danh tính nếu không cần thiết.** Log phải được bảo vệ quyền đọc và giới hạn thời gian lưu phù hợp.

PDP ghi **PERMIT** không có nghĩa PEP đã trả dữ liệu; sau đó có thể gặp lỗi tải resource hoặc không áp dụng được obligation. Vì vậy audit cần phân biệt **decision outcome** với **enforcement/execution outcome**.

## 13. Ma trận kiểm thử ranh giới PEP–PDP

Thiết lập môi trường thử nghiệm gồm hai user (**usr-42**, **usr-99**), hai tenant (**org-a**, **org-b**), hai tài liệu khác owner, một PEP **documents-api** và một PDP **authorization-service**. Bật audit có request ID để đối chiếu kết quả hai phía.

| Trường hợp kiểm thử | Kết quả mong đợi |
| --- | --- |
| Client tự gửi **X-User-Id: usr-42** nhưng token xác thực là usr-99 | PEP chỉ dùng user đã xác thực, không tin header |
| Client sửa role trong body thành **tenant_admin** | Không tăng quyền |
| Service không có danh tính PEP hợp lệ gọi thẳng PDP | PDP từ chối caller trước khi đánh giá |
| PEP thật nhưng gửi actorId khác danh tính workload đã xác thực | PDP từ chối dữ liệu không nhất quán |
| Token service sai audience/issuer hoặc hết hạn | Không được gọi PDP như PEP tin cậy |
| PEP gửi **document.update** nhưng chỉ có grant **document.read** | **DENY** |
| Resource ID thuộc org-b nhưng path ghi org-a | Không áp dụng role/grant org-a cho resource org-b |
| PDP trả **PERMIT** cho request khác hoặc version resource khác | PEP không áp dụng nhầm kết quả |
| PDP trả **NOT_APPLICABLE** hoặc **INDETERMINATE** | PEP từ chối |
| PDP timeout hoặc certificate không hợp lệ | PEP không thực thi, có audit/telemetry lỗi |
| PDP trả obligation PEP không hiểu | PEP không trả dữ liệu trái phép |
| Grant bị thu hồi trong khi cache còn permit | Kết quả tuân theo chính sách freshness/thu hồi; không dùng permit sai hạn |
| Tài nguyên bị chuyển tenant sau khi xét quyền | Thao tác ghi/đọc bị ràng buộc phiên bản hoặc kiểm tra lại |
| Policy bị cập nhật bởi tài khoản không có quyền PAP | Thay đổi bị từ chối, PDP không dùng policy chưa được phê duyệt |
| Worker thay user gọi delete với scope chỉ read | **DENY**, audit giữ được actor và effective user |

Các phép thử nên chạy ở **server/API và kênh nội bộ**, không chỉ nhìn nút được ẩn trên UI. Kiểm tra thêm các đường bypass như tải file trực tiếp, object storage pre-signed URL, GraphQL, batch API, tác vụ nền, gateway route và endpoint chưa đăng ký policy.

## 14. Bài tập tình huống: PDP đúng nhưng vẫn có lỗ hổng

**Bối cảnh:** Công ty có **orders-api** (PEP) và **authz-service** (PDP). Một người dùng **usr-77** có role **viewer** tại tenant **north**, role **editor** tại tenant **south**. Đơn hàng **order-11** thuộc north. PEP hiện:

- Lấy principalId từ header **X-User-Id**.
- Lấy tenantId từ URL, không tra tenant thực của order.
- Gửi payload đến PDP qua HTTPS nhưng không xác thực danh tính service caller.
- Khi PDP timeout, route handler cho phép tiếp tục để tránh lỗi người dùng.
- Nếu nhận **PERMIT**, route không kiểm tra request ID, action hay trạng thái resource trước khi update.

Hãy trả lời:

1. Có những ranh giới tin cậy nào bị phá vỡ, và vì sao HTTPS một chiều chưa đủ?
2. Nếu client gửi **X-User-Id: usr-admin**, PDP có thể trả **PERMIT** sai như thế nào?
3. Nếu user có role editor ở south, việc gửi **tenantId=south** cho **order-11** thuộc north có tạo quyền sửa ở north không?
4. Khi PDP timeout, PEP phải xử lý thế nào để bảo vệ tài nguyên?
5. Nếu một quyết định **PERMIT** thuộc **order-11** được dùng nhầm cho **order-12**, cần ràng buộc hoặc kiểm tra nào?
6. Nếu PDP dùng metadata order do chính PEP gửi, phương án nào giúp giảm rủi ro PEP cung cấp sai owner/tenant?
7. Audit cần lưu gì để phân biệt lỗi kết nối, không đủ quyền và một yêu cầu đã được phép nhưng cập nhật thất bại?

**Gợi ý đáp án:**

1. Client→PEP bị phá vỡ khi tin header tự khai; PEP→PDP thiếu xác thực caller; chiều phản hồi không ràng buộc quyết định; PDP timeout bị chuyển thành permit. HTTPS mã hóa kênh và thường xác thực server, nhưng không tự chứng minh service caller hoặc nguồn các thuộc tính người dùng.
2. PDP có thể tưởng usr-admin là chủ thể thật và xét quyền quản trị cho người gọi; PEP phải ánh xạ principal từ bằng chứng xác thực, PDP phải kiểm soát assertion từ PEP đã được xác thực và ủy quyền.
3. Không. Phải đối chiếu tenant thực của order, membership hiện hành và permission theo từng tenant. Role ở south không cấp quyền cho north.
4. **Fail closed**: chặn thực thi, ghi sự cố và trả mã lỗi phù hợp với hợp đồng API; không cho phép chỉ vì PDP lỗi.
5. Ràng buộc với request đang chờ và các trường principal, action, resource, tenant, phiên bản/các thuộc tính có ảnh hưởng; dùng kênh đáng tin cậy và bảo đảm không thay đổi dữ liệu giữa kiểm tra và ghi.
6. Có thể để PDP/PIP tự tra metadata quan trọng từ nguồn có thẩm quyền, hoặc xây quy ước assertion đáng tin kèm kiểm soát, review và kiểm thử; không tin một tenant tự khai không có nguồn xác minh.
7. Ghi actor service, principal/effective user, action, resource, tenant, request ID, policy version, kết quả/ lý do ở PDP, quyết định cuối của PEP và kết quả thực thi; không ghi credential.

## Ghi nhớ

**Trust boundary giữa PEP và PDP là ranh giới của danh tính service, dữ liệu xét quyền và kết quả quyết định.** PEP xác thực chủ thể phía gọi và thực thi quyết định; PDP phải nhận yêu cầu từ PEP đủ thẩm quyền và đánh giá bằng thuộc tính đáng tin. Một **PERMIT** chỉ có ý nghĩa cho **đúng principal, action, resource, tenant, context và phiên bản liên quan**, đồng thời PEP phải thực hiện các điều kiện bắt buộc. Khi thiếu dữ liệu, kết quả không khớp hoặc PDP lỗi, hệ thống bảo vệ tài nguyên bằng **deny by default** và **fail closed**. Phân định đúng trách nhiệm PEP/PDP/PAP/PIP, kiểm thử ranh giới, quản lý policy và audit xuyên dịch vụ giúp phát hiện các lỗ hổng truy cập trước khi chúng trở thành sự cố.
