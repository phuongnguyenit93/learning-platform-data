# Object access qua search — Kiểm soát quyền cấp đối tượng trong tìm kiếm

## Mục tiêu học tập

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, hệ thống phân quyền quyết định dựa trên **principal, action, resource và context**. Bài **Object access qua search**, thuộc chương **Object-level**, giải thích vì sao công cụ tìm kiếm phải thực thi quyền cấp đối tượng ngay cả khi người dùng chưa mở trang chi tiết tài nguyên.

Sau bài học, bạn có thể:

1. Giải thích **object-level authorization** trong API tìm kiếm và khác biệt giữa được phép gọi endpoint tìm kiếm với được phép **nhìn thấy từng kết quả**.
2. Phân biệt các lớp bảo vệ: kiểm tra quyền **search/discover**, lọc tài liệu trước khi tìm kiếm/đếm, kiểm tra quyền trên từng hit và kiểm soát truy cập khi mở/tải tài nguyên.
3. Kết hợp RBAC, ABAC, ACL trực tiếp, quan hệ kế thừa, tenant, project và service principal để chỉ trả dữ liệu thuộc phạm vi hợp lệ.
4. Nhận diện rò rỉ từ **title, snippet, highlighting, autocomplete, facets, hit count, scoring, cursor, cache, export** và dữ liệu chỉ mục đã cũ.
5. Thiết kế truy vấn tìm kiếm an toàn, kiểm soát tính mới khi quyền bị thu hồi hoặc tài nguyên đổi tenant, thực thi tại PEP/PDP/PIP và xác minh bằng kiểm thử BOLA/IDOR.
6. Phân biệt những ví dụ code minh họa với các bảo đảm bổ sung cần có khi triển khai thực tế.

## 1. Tìm kiếm cũng là một đường truy cập dữ liệu

Giả sử một ứng dụng SaaS có hai tenant:

- **north** có dự án **finance**, với tài liệu nhạy cảm **invoice-n-81**.
- **south** có dự án **legal**, với tài liệu nội bộ **contract-s-99**.
- User **usr-42** chỉ có quyền đọc một số tài liệu thuộc project finance của tenant north.

API thông thường:

~~~http
GET /api/documents/invoice-n-81 HTTP/1.1
Authorization: Bearer <verified-access-token>
~~~

có thể kiểm tra kỹ permission **document.read** trước khi trả nội dung. Nhưng ứng dụng còn có API:

~~~http
GET /api/search?q=contract HTTP/1.1
Authorization: Bearer <verified-access-token>
~~~

Nếu search engine trả cả tiêu đề **“Hợp đồng mua lại chưa công bố”** của contract-s-99, user đã nhìn thấy thông tin không được phép dù API chi tiết vẫn trả 403 hoặc 404.

Đây là một dạng **Broken Object Level Authorization (BOLA)**: server có thể cho phép gọi **search**, nhưng lại không đánh giá quyền đối với **mỗi đối tượng được tìm thấy**.

**Nguyên tắc cốt lõi: quyền gọi endpoint tìm kiếm không đồng nghĩa quyền nhìn thấy mọi tài nguyên được đánh chỉ mục.**

### 1.1. Những gì một search result có thể tiết lộ

| Trường/đầu ra | Ví dụ | Nguy cơ |
| --- | --- | --- |
| **Title/name** | “Kế hoạch cắt giảm nhân sự quý 4” | Tiết lộ sự tồn tại hoặc nội dung nhạy cảm |
| **Snippet/highlight** | Đoạn văn khớp từ khóa | Có thể lộ nội dung ngay trong kết quả |
| **Owner/author** | Tên người phụ trách hồ sơ | Lộ quan hệ tổ chức, người liên quan |
| **Path/folder/project** | `/hr/restructuring/` | Lộ cấu trúc nội bộ |
| **Tags/labels** | `confidential`, `merger` | Tiết lộ đặc tính tài liệu |
| **Hit count** | “12 kết quả” | Lộ rằng có bao nhiêu tài liệu khớp |
| **Facet/aggregation** | “Legal: 7; M&A: 3” | Lộ phân loại hoặc quy mô thông tin |
| **Autocomplete/suggestion** | Tự gợi ý tên dự án bí mật | Lộ từ ngữ/tên riêng chưa được phép |
| **Similarity/vector search** | Gợi ý tài liệu gần nghĩa | Lộ tài liệu không khớp từ khóa trực tiếp |
| **Export/search subscription** | File CSV hoặc thông báo kết quả tự động | Rò rỉ ngoài giao diện và ngoài HTTP request ban đầu |

Không được giả định rằng **metadata luôn vô hại**. Một số sản phẩm định nghĩa quyền **discover** (biết đối tượng tồn tại) khác với quyền **read** (xem nội dung). Sản phẩm phải có quy tắc rõ ràng cho từng trường được phép hiển thị.

## 2. Phân quyền tìm kiếm gồm nhiều quyết định khác nhau

Có thể phân tách bốn câu hỏi:

1. **Ai được gọi tính năng search?** Ví dụ permission **document.search** đối với workspace.
2. **Tài liệu nào có thể được đưa vào tập ứng viên?** Ví dụ tài liệu trong những tenant/project được phép khám phá.
3. **Trường nào của mỗi tài liệu được phép hiển thị?** Title, content snippet, author, attachment, label hoặc trường đã che.
4. **Người dùng có được thực hiện action tiếp theo không?** Read, update, download, export hoặc share.

Đặt tên permission phải nhất quán với chính sách nghiệp vụ:

| Permission minh họa | Ý nghĩa |
| --- | --- |
| **document.search** | Cho phép dùng giao diện/API tìm kiếm trong scope nhất định |
| **document.discover** | Cho phép biết tài liệu tồn tại và xem metadata được phê duyệt |
| **document.read** | Cho phép đọc nội dung tài liệu trong scope |
| **document.download** | Cho phép nhận file hoặc URL tải dữ liệu |
| **document.export** | Cho phép trích xuất dữ liệu có thể nhạy cảm theo lô |
| **document.manage** | Quản lý tài liệu/ACL theo scope được cấp |

Không phải hệ thống nào cũng cần phân biệt đầy đủ các permission trên. Nếu sản phẩm **không có quyền discover độc lập**, một cách thiết kế bảo thủ là chỉ hiển thị hit khi có quyền **document.read** hiện hành.

### 2.1. Một request, nhiều object

~~~text
GET /search?q=budget

principal: usr-42
action-level: document.search
candidate resources:
  doc-1  (north/project-finance)
  doc-2  (north/project-hr)
  doc-3  (south/project-legal)

evaluate document.discover/read for each hit:
  doc-1 -> PERMIT
  doc-2 -> DENY
  doc-3 -> DENY

Response -> chỉ chứa projection được phép của doc-1
~~~

Ngay cả khi user có **role=editor**, role đó có thể chỉ được gán trên **project-finance**, không áp dụng cho mọi project hay tenant.

## 3. Ranh giới tin cậy của search pipeline

Một kiến trúc tiêu biểu:

~~~mermaid
flowchart TD
    C["Client"] --> E["Search API / PEP"]
    E --> U["Xác thực principal và quyền gọi search"]
    U --> P["PDP / PIP lấy scope và thuộc tính có thẩm quyền"]
    P --> Q["Server xây security predicate"]
    Q --> I["Search index: truy vấn + lọc an ninh"]
    I --> H["Candidate hit IDs, metadata hạn chế"]
    H --> R["Tải resource hiện hành và xét quyền từng hit"]
    R --> M["Projection: chỉ trường được phép"]
    M --> O["Response/cursor/aggregate an toàn"]
    R -->|"Không chứng minh PERMIT"| X["Bỏ hit hoặc từ chối"]
    O --> A["Audit / metrics"]
    X --> A
~~~

Các thành phần:

- **PEP (Policy Enforcement Point):** API/gateway/worker thực thi quyền. Không trao quyền tìm kiếm raw index cho client nếu index chứa dữ liệu nhạy cảm.
- **PDP (Policy Decision Point):** quyết định quyền theo principal, action, resource, context và thuật toán kết hợp policy.
- **PIP (Policy Information Point):** cung cấp role binding, membership, ACL, resource owner, classification, tenant thật, trạng thái tài liệu và quan hệ cây tài nguyên.
- **PAP (Policy Administration Point):** quản lý/phát hành rule, scope, permission, approval và version; thay đổi quyền phải ảnh hưởng tới kết quả search.
- **Search index:** cấu trúc tra cứu nhanh, **không tự động là nguồn có thẩm quyền về ACL**.
- **Resource store:** nơi có thể xác minh trạng thái tài liệu, quyền và version mới nhất theo hợp đồng.

Một hệ thống có thể triển khai PDP dưới dạng thư viện cùng process hoặc service độc lập. **Vị trí triển khai không thay đổi trách nhiệm:** server phải có bằng chứng PERMIT hợp lệ trước khi để client nhìn thấy trường được bảo vệ.

## 4. Thứ tự lọc có quyết định mức độ bảo vệ

Có hai thao tác dễ bị nhầm:

- **Prefilter (lọc trước):** chỉ mục/search engine giới hạn **tập đối tượng đủ điều kiện** trước khi thực hiện các bước liên quan đến ranking, counts, facets, suggestions hoặc pagination.
- **Postfilter (lọc sau):** API lấy một tập hit từ engine rồi kiểm tra quyền từng hit trước khi trả.

Postfilter là lớp **kiểm tra quyền cuối cùng hữu ích**, nhưng **không thay thế một prefilter đủ chính xác**, nhất là khi search engine đã tính counts, aggregation hoặc trang kết quả trên tài liệu không được phép.

### 4.1. Ví dụ postfilter thuần túy

Index có 100 tài liệu khớp từ khóa. User được đọc 5 tài liệu. Engine trả 10 hit tốt nhất; API lọc lại và chỉ còn 1 hit được phép.

Các sai lệch:

1. Search engine đã trả **totalHits=100**, có thể bị API lộ.
2. Facet như project/label đã tính cả tài liệu không được phép.
3. Pagination áp dụng trước khi lọc; trang hiển thị quá ít hoặc bỏ lỡ tài liệu hợp lệ ở các trang sau.
4. Snippet/highlight có thể đã được tạo từ nội dung nhạy cảm, gây rủi ro nếu log hoặc response xử lý thiếu chặt.
5. Thời gian đáp ứng, số lượng trang/cursor và thứ tự xếp hạng có thể tạo tín hiệu về những tài liệu ẩn.

Nếu hệ thống chỉ postfilter, **không được trả total/facet/count hoặc cursor dựa trên tập raw** như thể đó là kết quả được bảo vệ. Cần thiết kế giải pháp phù hợp hoặc giảm chức năng để tránh lộ.

### 4.2. Quy trình nhiều lớp

~~~mermaid
sequenceDiagram
    participant U as User
    participant E as Search API / PEP
    participant P as PDP / PIP
    participant S as Search index
    participant R as Resource store

    U->>E: GET /search?q=invoice
    E->>P: Xác thực quyền search + lấy scope tin cậy
    P-->>E: Authorized filter / phiên bản quyền
    E->>S: Search với security filter do server gắn
    S-->>E: Candidate IDs trong scope đã lọc
    loop Từng candidate sắp trả
        E->>R: Đọc metadata hiện hành
        R-->>E: Tenant, ACL/version, classification
        E->>P: authorize(discover/read, đúng object)
        P-->>E: PERMIT hoặc không PERMIT
    end
    E->>E: Tạo projection, pagination an toàn
    E-->>U: Chỉ kết quả được phép
~~~

**Điều kiện tiên quyết:** Nếu security filter ở index **không đủ bảo đảm** loại tài liệu không được phép trước khi tính aggregations, hệ thống không thể chỉ cần recheck từng hit rồi coi counts/facets là an toàn. Khi đó phải bỏ counts/facets hoặc tính chúng từ tập dữ liệu đã được phân quyền bằng cơ chế đủ tin cậy.

### 4.3. So sánh thiết kế

| Phương án | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| **Search index có filter theo tenant/scope** | Giảm ứng viên, giúp counts/facets đúng khi filter thật sự đầy đủ và mới | ACL/stale data, deny rule hoặc resource move có thể làm filter lỗi thời |
| **Recheck từng hit ở PDP/server** | Ngăn trả bản ghi khi index còn metadata cũ | Chưa sửa được counts/facets/ranking/timing đã tính trên tài liệu ẩn |
| **Kết hợp prefilter + recheck** | Giảm rò rỉ và giảm rủi ro quyền cũ | Cần đồng bộ policy, version, kiểm soát pagination và aggregation |
| **Chỉ truy vấn DB với predicate quyền** | Có thể dùng dữ liệu quyền cùng transaction khi hỗ trợ | Chi phí truy vấn full-text/phân quyền phức tạp |
| **Index tách biệt theo tenant** | Giảm phạm vi tìm kiếm và lỗi quên tenant filter | Không thay thế quyền project/object bên trong tenant; routing vẫn phải đáng tin |
| **Index theo tập tài liệu công khai riêng** | Tối ưu cho public search | Chuyển private/public cần cập nhật/thu hồi kịp thời và kiểm tra dữ liệu |

Không có một phương án tối ưu tuyệt đối. Hãy xác định **độ nhạy, quy mô, độ mới quyền, độ chính xác thống kê và SLA revocation** rồi lựa chọn kiến trúc.

## 5. Xây security predicate từ dữ liệu có thẩm quyền

Một security predicate (bộ lọc phân quyền) có thể bao gồm:

~~~text
searchable(resource, principal, context) =
  principal.active
  AND resource.tenantId thuộc phạm vi hợp lệ đã xác minh
  AND resource.status == active
  AND (
      principal có role/grant bao phủ resource
      OR ACL trực tiếp cho phép discover/read
      OR chính sách public riêng áp dụng
  )
  AND không có DENY áp dụng
  AND điều kiện ABAC bắt buộc đã thỏa
~~~

**Lưu ý:** Biểu thức là mô hình tư duy. Engine nào cho phép nhúng predicate vào index, engine nào chỉ cho filter theo trường, engine nào cần PDP quyết định sau khi tải resource là vấn đề thiết kế. Không biến một bộ lọc tenant đơn lẻ thành biểu thức quyền đầy đủ nếu còn các quyền ở cấp project/object.

### 5.1. Ví dụ đường cấp quyền

User usr-42 có:

- **viewer** trong project-finance của tenant north;
- ACL trực tiếp **document.read** trên doc-shared-7 tại north;
- không có quyền trong project-legal của tenant south;
- bị rule bắt buộc chặn đọc tài liệu có **legalHold** hoặc **classification** nào đó, theo mô hình sản phẩm.

Tập tài liệu ứng viên có thể được tính bằng:

~~~text
(
  resource.tenantId == north
  AND
  (
    resource.projectId == project-finance
    OR resource.id == doc-shared-7
  )
)
AND resource không bị loại bởi policy deny/ABAC
~~~

Nếu hệ thống có ACL trên folder cha, group lồng, scope tenant hoặc nhiều mức chia sẻ, predicate cần tính đúng **entitlement provenance** và semantics của kế thừa. Một OR sai chỗ có thể bỏ ràng buộc tenant:

~~~text
SAI:
  tenantId == north AND projectId == project-finance
  OR resourceId == doc-shared-7

Ý định an toàn:
  tenantId == north
  AND (projectId == project-finance OR resourceId == doc-shared-7)
~~~

Với truy vấn đầu, nếu engine ưu tiên **AND** trước **OR**, phần doc-shared-7 có thể không bị ràng buộc tenant. Nên dùng cấu trúc truy vấn có nhóm điều kiện tường minh và test trường hợp đối tượng trùng ID ở tenant khác.

### 5.2. Direct ACL, group và scope

| Nguồn quyền | Cách có thể tác động tới search |
| --- | --- |
| **Role trong tenant** | Có thể cho khám phá mọi object của tenant nếu policy định nghĩa thế |
| **Role trong project** | Chỉ tìm object của project và con theo quy tắc kế thừa |
| **Group membership** | ACL/role cấp cho group có thể mở tập object |
| **ACL trực tiếp** | Một object chia sẻ riêng xuất hiện nếu action/field cho phép |
| **Owner rule** | Có thể thêm đối tượng nếu ownership là một nguồn PERMIT hợp lệ |
| **Explicit DENY** | Loại object theo thuật toán policy combining đã chọn |
| **ABAC classification** | Loại object bị hạn chế nếu thuộc tính/điều kiện chưa thỏa |
| **Delegated access** | Chỉ các object/action nằm trong ủy quyền hợp lệ cho actor/effective user |

Một số quyền theo scope là **bất đối xứng**: quyền **project.search** có thể chỉ cho biết project tồn tại, trong khi quyền **document.read** vẫn cần theo từng document. Cần tách rõ quyền search container và quyền hiển thị item.

## 6. Dữ liệu đưa vào search index cũng là quyết định bảo mật

Một mẫu chỉ mục minh họa:

~~~json
{
  "documentId": "doc-81",
  "tenantId": "north",
  "projectId": "project-finance",
  "folderId": "folder-2",
  "status": "active",
  "visibility": "internal",
  "classification": "confidential",
  "searchableText": "nội dung được lập chỉ mục",
  "title": "Báo cáo quý",
  "resourceVersion": 31,
  "authzIndexVersion": 19
}
~~~

Các trường **tenantId, projectId, resourceVersion, visibility và classification** có thể dùng làm security filter **chỉ khi** được đẩy vào index bởi pipeline đáng tin và được cập nhật/thu hồi theo yêu cầu an toàn.

- Đừng để client gửi bản cập nhật index với **tenantId** hoặc **visibility** tự khai rồi dùng chúng làm nguồn quyết định.
- Đừng coi **title** hay **searchableText** trong index là trường được phép hiển thị nếu chưa qua projection quyền thích hợp.
- Khi resource đổi parent/tenant, xóa, unpublish, đổi classification, ACL hoặc owner, cần biết những index document nào phải cập nhật.
- Nếu quyền phụ thuộc thời gian hoặc MFA, một giá trị `isReadable=true` cố định ở index có thể trở nên sai khi context thay đổi.
- Không lưu access token, secret hoặc nội dung nhạy cảm không cần thiết trong index chỉ vì tiện tìm kiếm.

### 6.1. ACL materialization tại index

Một thiết kế có thể lưu danh sách principal/group có quyền:

~~~json
{
  "documentId": "doc-81",
  "tenantId": "north",
  "allowedSubjects": ["group:finance-viewer", "user:usr-42"],
  "deniedSubjects": ["user:usr-99"],
  "aclVersion": 12
}
~~~

Điều này hỗ trợ lọc nhưng **không tự là một authorization engine hoàn chỉnh**:

- Membership trong group có thể thay đổi mà index document không đổi.
- User có thể bị khóa hoặc grant có thể hết hạn.
- Deny-overrides cần đúng semantics.
- Permission `read`, `discover` và `download` có thể khác nhau.
- ABAC theo MFA, classification, thời điểm hoặc nghiệp vụ có thể không được biểu diễn.
- Một user có thể nhận quyền qua group lồng, role theo project, quan hệ resource.
- Các ACL/version có thể chưa đồng bộ tại lúc search.

Không đưa `allowedSubjects` ra client. Search ACL token cũng có thể là dữ liệu nhạy cảm, cần được bảo vệ như các cấu trúc phân quyền khác.

## 7. Ràng buộc tenant và object ở mọi nhánh tìm kiếm

Trong một hệ thống đa tenant, kiểm tra đầu vào như sau **không đủ**:

~~~text
GET /api/tenants/north/search?q=payroll
X-Tenant-Id: north

Nếu server dùng tenantId do client khai mà không xác thực membership,
người gọi có thể chuyển thành /tenants/south/search để dò dữ liệu.
~~~

PEP phải:

1. Xác thực principal và phiên hiện hành.
2. Kiểm tra quyền sử dụng tính năng search trong tenant/scope được yêu cầu.
3. Xác minh tenant được chọn là tenant mà principal có quan hệ/ủy quyền hợp lệ.
4. Áp dụng tenant filter đáng tin vào **mọi nhánh query**: full-text, vector, suggestion, aggregation, export.
5. Xác minh tenant thực của từng resource khi tạo response cần độ bảo đảm cao.
6. Từ chối truy cập vào object thuộc tenant khác nếu không có một policy chia sẻ xuyên tenant rõ ràng.

Nếu người dùng có membership cả north và south, không nên vô tình gộp toàn bộ dữ liệu vào một search khi UI/permission đang ở **scope north**. Nếu sản phẩm có **cross-tenant search** được phê duyệt, phải định nghĩa scope, quyền của từng tenant và disclosure policy độc lập.

### 7.1. Public search không phải quyền truy cập toàn hệ thống

Có thể có một chỉ mục bài viết công khai cho anonymous. Tuy vậy **public** phải là trạng thái được xác minh bởi nguồn có thẩm quyền, với action/field được định nghĩa rõ.

~~~text
PERMIT article.discover IF
  article.visibility == public
  AND article.publicationStatus == published
  AND publicMetadataIsVerified == true
~~~

Kết quả chỉ được trả **public projection**, không phải bản ghi gốc có internalNotes, ownerEmail, ACL hoặc các trường riêng tư.

Nếu bài public chuyển private nhưng index chưa cập nhật, không được để dữ liệu tiếp tục lộ ngoài khoảng nhất quán đã được xác định và chấp thuận; với dữ liệu nhạy cảm nên có lớp kiểm tra trạng thái hiện hành trước khi hiển thị.

## 8. Các kênh rò rỉ ít được chú ý

Search không chỉ là danh sách `hits`. Cùng một quyền object-level phải được xét ở các sản phẩm phụ.

| Kênh | Rò rỉ tiềm ẩn | Kiểm soát |
| --- | --- | --- |
| **Total hits** | Biết số tài liệu chứa từ khóa nhạy cảm | Đếm trong tập đã phân quyền hoặc không cung cấp exact count |
| **Facets/aggregations** | Biết dự án, nhãn, chủ sở hữu của tài liệu ẩn | Tính aggregation sau security filter chính xác |
| **Autocomplete** | Gợi ý tên tài liệu, khách hàng, chiến dịch | Index gợi ý theo scope quyền hoặc chỉ dùng corpus công khai |
| **Query suggestions/spellcheck** | Suy ra từ bí mật xuất hiện trong corpus | Không học/suy từ tài liệu người gọi không được khám phá |
| **Snippets/highlights** | Trích văn bản bên trong tài liệu bị cấm | Chỉ tạo/trả từ tài liệu/field đã được cấp quyền |
| **Ranking/order** | Tài liệu ẩn tác động thứ hạng kết quả công khai | Giới hạn tập ứng viên theo policy trước khi ranking nếu cần |
| **Pagination/cursors** | Đếm/đoán số item ẩn hoặc tái dùng cursor giữa user | Cursor có ràng buộc principal/scope/query/version, không leak raw index state |
| **Search cache** | Tái dùng kết quả tenant A cho tenant B | Cache key và invalidation theo principal, action, tenant, scope, policy |
| **Saved searches/alerts** | Email thông báo nội dung sau khi quyền bị thu hồi | Kiểm tra lại ở thời điểm gửi và trên từng item |
| **Bulk export** | Bỏ kiểm tra từng object và xuất dữ liệu ngoài scope | Thực thi quyền export/đọc ở server trên toàn bộ tập |
| **Vector/semantic search** | Tìm ra object cùng ngữ nghĩa dù không khớp từ khóa | Dùng cùng security filter và recheck như full-text |
| **Embeddings** | Biểu diễn có thể chứa thông tin từ dữ liệu nhạy cảm | Bảo vệ index, quyền truy vấn và kết quả suy diễn |

**Không lấy trường `totalHits` của truy vấn index chưa được phân quyền rồi trả lại sau khi đã lọc hit trong ứng dụng.** Khi cần exact count/facets, phép tính phải dựa trên tập tài liệu được phép theo chính sách với mức độ nhất quán phù hợp.

### 8.1. Pagination không thể làm sau một top-10 raw

Một thuật toán sai:

~~~text
1. Search tất cả tài liệu -> lấy top 10.
2. Với mỗi hit, gọi PDP; loại tài liệu DENY.
3. Trả 1 kết quả và total=500 từ engine.
4. Trang kế tiếp dùng offset=10 trên tập raw.
~~~

User có thể nhận ít kết quả, trang trống, counts không nhất quán; thậm chí response có tín hiệu về dữ liệu ẩn. Một phương án an toàn hơn là **lọc security predicate đủ chính xác trước pagination**, sau đó xác minh từng hit và quản lý cursor theo quyền hiện hành. Nếu cần thêm candidate để lấp trang sau recheck, phải có **giới hạn số vòng/độ trễ và không tiết lộ raw total/cursor**.

Không có cách “lọc hậu kỳ miễn phí” đảm bảo kết quả đầy đủ, counts đúng và hoàn toàn không có side channel khi index chứa nhiều đối tượng không được phép. Phải xác định yêu cầu disclosure rồi chọn giải pháp tương ứng.

## 9. Thiết kế hợp đồng API search có phân quyền

Một API tìm kiếm cần phân định rõ **client được yêu cầu gì** và **server phải tự quyết định gì**.

~~~http
GET /api/tenants/north/documents/search?q=budget&pageSize=10 HTTP/1.1
Authorization: Bearer <verified-access-token>
~~~

Client có thể cung cấp **từ khóa**, kích thước trang trong giới hạn, bộ lọc nghiệp vụ như loại tài liệu hoặc ngày tạo. Client **không được tự quyết định** những trường bảo mật như `allowedUsers`, `allowedGroups`, `ignoreAcl`, `includePrivate`, `asAdmin`, `policyVersion` hoặc tenant/scope có thẩm quyền.

Một response tối thiểu:

~~~json
{
  "items": [
    {
      "id": "doc-81",
      "title": "Báo cáo chi phí quý 3",
      "projectId": "project-finance"
    }
  ]
}
~~~

Ở đây cố ý **không trả totalHits, facet, highlight hoặc cursor**, vì response chỉ chứng minh các item được hiển thị đã qua kiểm tra quyền, chưa chứng minh thống kê của search index là an toàn.

Tập field trong response phải được xác nhận bởi **quyền discover/read được định nghĩa riêng**. Nếu chính sách chỉ cho phép biết tài liệu tồn tại nhưng không được đọc tiêu đề, ngay cả `title` cũng không được trả.

### 9.1. Trusted security predicate

Ví dụ hợp đồng nội bộ từ PDP cho người có quyền tại project-finance hoặc trên một document được chia sẻ:

~~~json
{
  "tenantId": "north",
  "resourceType": "document",
  "status": "active",
  "anyAuthorizedScope": [
    {"scopeType": "project", "ids": ["project-finance"]},
    {"scopeType": "document", "ids": ["doc-shared-7"]}
  ],
  "excludedDocumentIds": ["doc-restricted-2"],
  "policyVersion": "policy-v18",
  "authzSnapshotVersion": "authz-epoch-301"
}
~~~

Đây **không phải cú pháp của Elasticsearch/OpenSearch** mà là minh họa một cấu trúc do **server** tạo ra từ chính sách. Không cho frontend sửa các trường này.

Bộ chuyển đổi từ cấu trúc này sang truy vấn của engine phải giữ **tenant AND status AND (project OR object) AND NOT denied** trên mọi nhánh tìm kiếm. Nếu không có quyền ở scope nào, kết quả của predicate phải **rỗng**, không phải bỏ bộ lọc rồi search toàn index.

### 9.2. Ranh giới trong query API

Cần kiểm thử rằng những bộ lọc nghiệp vụ do client gửi **không thể nới lỏng** bộ lọc bảo mật:

~~~typescript
// SAI: client được chọn cả phần kiểm soát truy cập.
searchEngine.search({
  query: request.body.query,
  securityFilter: request.body.securityFilter
});

// ĐÚNG về nguyên tắc: server nắm quyền đặt security filter.
searchEngine.search({
  text: validatedQuery,
  securityFilter: trustedPolicyFilter,
  businessFilters: validatedBusinessFilters
});
~~~

Phân tách các parameter rõ ràng, giới hạn độ phức tạp query và tránh các nhánh DSL có thể bỏ điều kiện bắt buộc. **Search engine không được truy cập trực tiếp bằng credential toàn quyền từ browser.**

## 10. Ví dụ TypeScript: tìm kiếm hai lớp ở server

Ví dụ sau giả định PDP/PIP tin cậy tạo **security filter** cho các candidate, sau đó API tải metadata tài nguyên hiện hành và kiểm tra quyền từng hit trước khi trả. Để tập trung vào bảo vệ dữ liệu, hàm chỉ trả **một tập item giới hạn**, chưa triển khai pagination, counts hoặc facets.

~~~typescript
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type Principal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  title: string;
  status: "active" | "deleted";
  version: number;
};

type TrustedFilter = {
  tenantId: string;
  projectIds: readonly string[];
  documentIds: readonly string[];
  deniedDocumentIds: readonly string[];
  policyVersion: string;
  authzEpoch: string;
};

type Candidate = {
  id: string;
  tenantId: string;
  indexVersion: number;
};

type SearchItem = {
  id: string;
  title: string;
  projectId: string;
};

interface SearchDependencies {
  canSearch(
    principal: Principal,
    tenantId: string
  ): Promise<Decision>;

  buildFilter(
    principal: Principal,
    tenantId: string,
    action: "document.discover"
  ): Promise<TrustedFilter>;

  // Adapter phải áp dụng security filter BÊN TRONG engine.
  searchCandidates(input: {
    text: string;
    filter: TrustedFilter;
    limit: number;
  }): Promise<readonly Candidate[]>;

  loadCurrentDocument(id: string): Promise<Document | null>;

  authorizeHit(
    principal: Principal,
    action: "document.discover",
    resource: Document
  ): Promise<Decision>;
}

async function searchVisibleDocuments(
  principal: Principal,
  requestedTenant: string,
  rawQuery: string,
  deps: SearchDependencies
): Promise<readonly SearchItem[]> {
  if (!principal.active) return [];
  if (principal.activeTenantId !== requestedTenant) return [];
  if (await deps.canSearch(principal, requestedTenant) !== "PERMIT") {
    return [];
  }

  const text = rawQuery.trim();
  if (text.length < 2 || text.length > 120) {
    throw new Error("invalid_query");
  }

  const filter = await deps.buildFilter(
    principal, requestedTenant, "document.discover"
  );
  if (filter.tenantId !== requestedTenant) {
    throw new Error("security_filter_tenant_mismatch");
  }

  const candidates = await deps.searchCandidates({
    text, filter, limit: 50
  });

  const result: SearchItem[] = [];
  for (const hit of candidates) {
    if (result.length === 10) break;
    if (hit.tenantId !== requestedTenant) continue;

    const doc = await deps.loadCurrentDocument(hit.id);
    if (doc === null || doc.status !== "active") continue;
    if (doc.id !== hit.id || doc.tenantId !== requestedTenant) continue;

    // Không tin raw title/snippet hay ACL đã cũ trong index.
    const decision = await deps.authorizeHit(
      principal, "document.discover", doc
    );
    if (decision !== "PERMIT") continue;

    // Projection đã được chính sách discover định nghĩa rõ.
    result.push({
      id: doc.id,
      title: doc.title,
      projectId: doc.projectId
    });
  }
  return result;
}
~~~

**Những giả định quan trọng trước production:**

1. **Principal** do tầng xác thực server tạo, không do body/header tự khai.
2. **TrustedFilter** do policy service tạo và adapter phải triển khai **đầy đủ** theo RBAC/ABAC, ACL, tenant, trạng thái và deny rule. Một filter giản lược không đủ để đảm bảo counts/facets chính xác.
3. **buildFilter/searchCandidates** phải từ chối khi thiếu dữ liệu hoặc engine không thể biểu diễn policy; không fallback sang raw search.
4. **authorizeHit** phải xét quyền theo **resource metadata hiện hành**, đúng principal, action, tenant, context và không được bỏ qua `INDETERMINATE`.
5. Ví dụ không có **snippets, aggregations, exact counts, pagination, saved searches hoặc vector results**. Không dùng sự có mặt của mảng `result` để suy rằng những tính năng đó đã an toàn.
6. Title được đọc từ resource store chỉ an toàn nếu chính sách **discover** cho phép hiển thị title. Nếu title cũng cần `document.read`, cần PERMIT read riêng trước khi lấy/trả.
7. Gọi PDP theo từng hit có thể đắt; có thể sử dụng **batch authorization** hoặc predicate chính xác hơn khi hệ thống có hợp đồng rõ, nhưng không được đánh đổi bằng bỏ object checks.
8. Hàm chưa xử lý giao dịch/snapshot hoặc race khi ACL thay đổi ngay sau PERMIT. Cần định nghĩa **freshness, thời điểm có hiệu lực revoke và TOCTOU** dựa theo độ nhạy tài nguyên.
9. `return []` khi không có quyền chỉ để minh họa fail-closed. Endpoint production có thể dùng 403, 404 hoặc 503 theo hợp đồng, miễn **không trả dữ liệu được bảo vệ**.

## 11. Ví dụ PostgreSQL: full-text search chỉ trên tập đối tượng được phép

Một hệ thống nhỏ có thể kết hợp search và quyền trong SQL trên cùng kho dữ liệu. Giả sử:

- `documents(id, tenant_id, project_id, title, status, search_tsv)`;
- `tenant_memberships(user_id, tenant_id, active)`;
- `role_bindings(user_id, tenant_id, role_id, scope_type, scope_id, active)`;
- `role_permissions(role_id, resource_type, action)`;
- `document_acl(document_id, tenant_id, principal_id, action, effect, active)`.

Chính sách **minh họa**: user có quyền discover khi có role binding bao phủ tenant/project/document hoặc direct ACL ALLOW, và không có direct ACL DENY. Membership tenant là bắt buộc; explicit deny thắng grant ALLOW.

~~~sql
-- $1: verified_user_id do server lấy từ session
-- $2: verified_active_tenant_id, không phải tenant tự khai
-- $3: search text đã validate
-- $4: page size đã giới hạn ở server

WITH visible AS (
  SELECT d.id, d.tenant_id, d.project_id, d.title, d.search_tsv
  FROM documents AS d
  WHERE d.tenant_id = $2
    AND d.status = 'active'
    AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS m
      WHERE m.user_id = $1
        AND m.tenant_id = d.tenant_id
        AND m.active = TRUE
    )
    AND NOT EXISTS (
      SELECT 1
      FROM document_acl AS da
      WHERE da.document_id = d.id
        AND da.tenant_id = d.tenant_id
        AND da.principal_id = $1
        AND da.action = 'document.discover'
        AND da.effect = 'DENY'
        AND da.active = TRUE
    )
    AND (
      EXISTS (
        SELECT 1
        FROM role_bindings AS b
        JOIN role_permissions AS p
          ON p.role_id = b.role_id
        WHERE b.user_id = $1
          AND b.tenant_id = d.tenant_id
          AND b.active = TRUE
          AND p.resource_type = 'document'
          AND p.action = 'document.discover'
          AND (
            (b.scope_type = 'tenant' AND b.scope_id = d.tenant_id)
            OR (b.scope_type = 'project' AND b.scope_id = d.project_id)
            OR (b.scope_type = 'document' AND b.scope_id = d.id)
          )
      )
      OR EXISTS (
        SELECT 1
        FROM document_acl AS aa
        WHERE aa.document_id = d.id
          AND aa.tenant_id = d.tenant_id
          AND aa.principal_id = $1
          AND aa.action = 'document.discover'
          AND aa.effect = 'ALLOW'
          AND aa.active = TRUE
      )
    )
)
SELECT id, tenant_id, project_id, title
FROM visible
WHERE search_tsv @@ websearch_to_tsquery('simple', $3)
ORDER BY
  ts_rank(search_tsv, websearch_to_tsquery('simple', $3)) DESC,
  id ASC
LIMIT $4;
~~~

**Giới hạn của SQL:** Chỉ mô tả role binding trực tiếp, ACL trực tiếp và một tenant trong schema giả định. Chưa xử lý group lồng, folder hierarchy, deny từ role, ownership, grant expiration, delegated scope, MFA, classification hoặc policy ABAC động. Bảng `visible` chỉ là tập **được phép trong mô hình ví dụ**, không tự đủ cho mọi ứng dụng. Phải thêm các điều kiện thực tế trước khi dùng.

`$4` phải được giới hạn, ví dụ trong khoảng 1–50, ở server. Query parameterization hỗ trợ tránh injection nhưng không thay thế giới hạn chi phí tìm kiếm. Việc lọc theo tenant và các rule quyền trong SQL giúp tránh trả tài liệu trái phép trước khi xây response, nhưng cần **transaction/isolation** phù hợp nếu phải nhất quán với thay đổi quyền đồng thời.

### 11.1. Counts và facets cũng phải dựa trên tập đã phân quyền

Nếu muốn đếm số tài liệu theo project, nguyên tắc là:

~~~sql
-- PSEUDOCODE SQL: thay phần CTE bằng truy vấn quyền thật.
WITH visible AS (
  /* cùng predicate authorization có thẩm quyền */
),
matched AS (
  SELECT *
  FROM visible
  WHERE search_tsv @@ websearch_to_tsquery('simple', $1)
)
SELECT project_id, COUNT(*) AS visible_count
FROM matched
GROUP BY project_id;
~~~

Không chạy `COUNT(*)` trên toàn index rồi trừ số hit bị loại sau khi lấy top-k. Khi hệ thống không thể tính aggregation đủ bảo đảm, **không trả exact count/facet** thay vì đưa con số tiết lộ tài liệu người dùng không có quyền nhìn thấy.

## 12. Search index và vấn đề thu hồi quyền

Tình huống thường gặp:

1. usr-42 có grant xem doc-81; index lưu ACL/visibility hợp lệ ở thời điểm đó.
2. Quản trị viên thu hồi grant, hoặc document được đổi sang `private`.
3. Policy/DB có thẩm quyền đã commit thay đổi.
4. Job đồng bộ index bị trễ; index vẫn mang quyền cũ.
5. User tìm kiếm và một query thiếu kiểm tra trạng thái hiện hành trả title/snippet sai quyền.

**Index là bản sao phục vụ tra cứu, không tự động là nguồn chân lý của permission.** Cần xác định cách bảo đảm độ mới.

| Cơ chế | Mục đích | Giới hạn |
| --- | --- | --- |
| **Per-hit reauthorization** | Kiểm tra quyền hiện hành trước trả item | Không sửa được raw counts/facets đã tính sai |
| **Authz epoch/version** | Ràng buộc quyền với snapshot/policy | PEP phải biết version mới theo SLA |
| **Event invalidation** | Xóa cache/cập nhật index khi ACL/role đổi | Có delay, mất event, cần retry |
| **Transactional outbox** | Ghi thay đổi và event trong cùng transaction nguồn | Index consumer vẫn có độ trễ |
| **Tombstone/soft delete** | Không cho document đã xóa xuất hiện | Chưa đủ nếu index chưa nhận trạng thái |
| **Reconciliation** | So index với nguồn quyền/resource | Phát hiện lệch sau sự kiện, không thay chặn thời gian thực |
| **Index per tenant** | Giảm rủi ro lẫn tenant | Không thay quyền project/object bên trong tenant |

Một phiên quyền có thể cũ vì **group membership** đã đổi mà bản document index vẫn nguyên, hoặc vì tài liệu được chuyển project/tenant. Khi chuyển tài nguyên, phải cập nhật/kiểm soát quyền kế thừa và các cache/cursor liên quan.

Không khẳng định revoke tức thời nếu vẫn cho phép dùng cached PERMIT hoặc index ACL cũ trong một cửa sổ không được kiểm soát. Với dữ liệu nhạy cảm, lựa chọn bảo thủ là **kiểm tra quyền hiện hành trước khi trả nội dung**, đồng thời loại bỏ counts/facets không bảo đảm consistency.

### 12.1. TOCTOU trong tìm kiếm

Tài liệu có thể được xét quyền lúc t0 nhưng đến lúc t1, trước khi API trả response, ACL hoặc classification thay đổi. Một lần PERMIT trước đó chưa tự loại bỏ race này.

Giải pháp phụ thuộc yêu cầu nhất quán: read snapshot có version, authorization epoch, transaction phù hợp, kiểm tra lại gần thời điểm xuất dữ liệu hoặc cơ chế đồng bộ revocation. Nếu cam kết “không có response nhạy cảm nào sau khi revoke commit”, cần đảm bảo mạnh hơn mô hình eventually-consistent index.

## 13. Cursor, cache và saved search có quyền theo đối tượng

### 13.1. Cursor không phải giấy phép truy cập

Cursor có thể chứa vị trí của search trong index. Nếu user dùng lại cursor sau khi bị gỡ role, server phải **xác minh lại quyền hiện hành** hoặc chỉ chấp nhận một snapshot đã được phê duyệt rõ.

Một opaque cursor có thể cần ràng buộc:

- principal/effective principal và tenant;
- query/filter/sort đã chuẩn hóa;
- policy/authz epoch, index snapshot/version;
- thời hạn, chữ ký/integrity và chống sửa đổi;
- giới hạn page size, khả năng chống phát lại nếu hệ thống yêu cầu.

Đừng để cursor hiển thị chứa raw ID của tài liệu ẩn hoặc được dùng để truy cập thẳng vào index ngoài scope.

### 13.2. Search cache không được chung cho mọi user

Sai:

~~~text
cache["q=salary"] = allTenantsResults
cache["doc-81"] = visible
~~~

Cần tính các trường ảnh hưởng tới policy:

~~~text
principalId / effectivePrincipalId / delegatedScopes,
action, tenantId, normalizedQuery, validatedFilters,
authzEpoch, policyVersion, indexVersion, contextAttributes,
projectionType, expiry
~~~

Ngay cả cache key đầy đủ vẫn cần **TTL, invalidation và recheck** cho những thay đổi grant, group, tenant, classification, owner và tài nguyên. Nếu không xác minh được freshness bắt buộc thì fail closed.

### 13.3. Saved searches và notifications

User có thể tạo một thông báo search trước khi bị thu hồi quyền tài chính. Hôm sau email subscription vẫn có thể gửi title/snippet qua scheduler.

Worker gửi thông báo phải **kiểm tra quyền người nhận tại thời điểm gửi**, đúng tenant và từng item. Service principal của worker có thể tìm được nhiều tài liệu để vận hành, nhưng không được dùng quyền kỹ thuật rộng để gửi dữ liệu trái grant của người nhận (**confused deputy**).

## 14. Vector/semantic search và AI/RAG

Full-text, hybrid search và vector similarity vẫn phải áp dụng **object-level authorization**:

1. Retrieval chỉ lấy tài liệu/chunk thuộc tập được phép theo policy.
2. Nếu vector store không có bộ lọc ACL đủ chính xác, top-k global rồi postfilter không tự giải quyết đầy đủ disclosure, pagination hay thống kê.
3. Mỗi chunk/embedding phải ràng buộc nguồn `documentId -> tenantId/projectId/classification/ACL/version`.
4. Nếu dùng kết quả để tạo câu trả lời **RAG**, không đưa chunk không có quyền vào prompt của model rồi chỉ lọc citation sau khi model sinh: nội dung đã vượt ranh giới truy cập từ trước.
5. Khi tài liệu đổi quyền, cần kiểm soát các bản chunk, embeddings, summaries, retrieval cache và kết quả đã lưu tương ứng.

Permission đọc một chunk không tự chứng minh quyền download cả tài liệu. Nếu có field-level/chunk-level permission, cần mô hình hóa rõ và kiểm thử.

**Prompt injection trong nội dung search là một mối nguy khác**: tài liệu lấy về không được xem như chỉ thị có quyền quản trị đối với hệ thống. Trọng tâm ở đây là đảm bảo tài liệu **được phép có mặt trong đường truy xuất của người dùng** trước khi đưa vào các bước xử lý tiếp theo.

## 15. Audit, metrics và phát hiện sai lệch trong search

Một audit event ở search API cần mô tả **principal đã xác thực, action tìm kiếm, tenant/scope thực, quyền được áp dụng và đầu ra thực sự đã gửi**. Không lưu nguyên nội dung nhạy cảm chỉ để điều tra.

Ví dụ:

~~~json
{
  "requestId": "req-search-718",
  "actorPrincipalId": "usr-42",
  "effectivePrincipalId": "usr-42",
  "action": "document.search",
  "tenantId": "north",
  "queryDigest": "hash-of-normalized-query",
  "policyVersion": "policy-v18",
  "authzEpoch": "authz-epoch-301",
  "decision": "PERMIT",
  "enforcementOutcome": "filtered",
  "returnedItemCount": 3,
  "rejectedCandidatesCount": 2,
  "totalHitsExposed": false,
  "facetsExposed": false,
  "indexVersion": "index-gen-17",
  "executionOutcome": "completed"
}
~~~

Ví dụ trên dùng **queryDigest** thay vì lưu raw từ khóa có thể chứa dữ liệu cá nhân hoặc bí mật. Digest cần được thiết kế phù hợp với nhu cầu và rủi ro: từ khóa ngắn hoặc dễ đoán có thể bị suy đoán từ hash thông thường; với yêu cầu riêng tư có thể dùng HMAC có khóa hoặc không lưu query.

**Không ghi title/snippet/raw document body vào security audit** nếu không có cơ sở cần thiết; log cũng phải được bảo vệ theo RBAC/ABAC và tenant.

### 15.1. Các chỉ số theo dõi

| Metric | Mục đích |
| --- | --- |
| **search_authorization_denied_total** | Số request search bị chặn ngay ở tính năng/scope |
| **search_hit_denied_total** | Số candidate bị PDP từ chối trước khi trả |
| **search_cross_tenant_attempt_total** | Các trường hợp resourceTenant khác tenant hợp lệ |
| **search_index_authz_stale_total** | Index ACL/version không khớp với trạng thái có thẩm quyền |
| **search_sensitive_projection_blocked_total** | Chặn trường title/snippet/download không có quyền |
| **search_query_policy_mismatch_total** | Adapter/filter được tạo ra không khớp policy/tenant |
| **search_facet_untrusted_total** | Số lần tránh/khóa aggregation không đủ điều kiện |
| **search_index_lag_seconds** | Độ trễ đồng bộ index và trạng thái quyền |
| **search_pdp_errors_total** | Lỗi PDP/PIP khiến hệ thống phải fail closed |
| **search_notifications_denied_total** | Saved searches bị chặn sau khi grant đã thay đổi |

Không dùng mỗi principalId, raw query hoặc resourceId làm label metric nếu gây cardinality quá lớn và lộ dữ liệu; lưu chi tiết tại hệ thống audit có phân quyền.

### 15.2. Những dấu hiệu cần điều tra

- Một user truy vấn liên tục tên file, ID, project hoặc tenant không thuộc quyền rồi gặp DENY: có thể là **dò object** hoặc client lỗi.
- User bị thu hồi role nhưng vẫn nhận được search result: có thể **index stale**, cached PERMIT hoặc một đường grant còn lại; không kết luận ngay hệ thống lỗi nếu chưa tính effective permission.
- `totalHits` hiển thị lớn hơn số item sau lọc trong tình huống chỉ còn ít quyền: có thể **lộ thống kê**.
- Search result chứa snippet từ document mà endpoint detail trả DENY: có thể permission discover/read/projection chưa tách đúng.
- Một service principal xuất dữ liệu từ nhiều tenant mà không có delegated scope tương ứng: có thể **confused deputy** hoặc quyền service quá rộng.
- Autocomplete gợi ý tên dự án bí mật cho user không có quyền: cần xem lại nguồn gợi ý và security filter, không chỉ search endpoint chính.

Cảnh báo là tín hiệu để kiểm chứng. Cần đối chiếu PDP decision, policy version, membership, ACL, resource move, trạng thái index và những gì thực sự đã trả cho client.

## 16. Ma trận kiểm thử object-level authorization qua search

Thiết lập:

- Hai tenant **north** và **south**.
- Hai project **finance** và **hr** trong north, một project **legal** trong south.
- User **usr-42** có viewer tại north/finance, không có quyền north/hr hoặc south/legal.
- **doc-81** (north/finance), **doc-82** (north/hr), **doc-99** (south/legal).
- Một document được chia sẻ trực tiếp qua ACL cho usr-42 và một document có explicit DENY.
- Search index có full-text, autocomplete và facet theo project.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Tìm từ khóa trong doc-81 có quyền read/discover | Doc-81 có thể xuất hiện với projection hợp lệ |
| Tìm từ khóa chỉ có trong doc-82 | Không lộ title/snippet khi chưa có grant |
| Tìm từ khóa chỉ có trong doc-99 thuộc south | Không lộ kết quả khi user ở scope north |
| Sửa URL từ north sang south | Server kiểm tra membership và scope; không mở quyền |
| Client gửi filter `includePrivate=true` | Bị từ chối hoặc bỏ qua, không nới lỏng security predicate |
| Client gửi cấu trúc OR nhằm bỏ tenant filter | Query adapter vẫn buộc tenant trong mọi nhánh |
| User có grant direct ACL trên doc-shared-7 | Chỉ đúng object/action được đưa vào tập ứng viên |
| User bị gỡ group nhưng vẫn còn direct grant hợp lệ | Phán quyết theo effective permission hiện hành, không chỉ group |
| User có project role nhưng có explicit DENY ở doc-81 | Kết quả theo deny-overrides đã định, không lộ doc-81 |
| Không tải được tenant thật của candidate | Không trả hit; fail closed |
| PDP/PIP timeout khi recheck | Không tự PERMIT hoặc trả raw candidates |
| ACL index nói ALLOW nhưng DB đã revoke | Không hiển thị hit sau recheck; kiểm soát count/facets |
| Document đổi public thành private, index cập nhật trễ | Không trả public snippet theo trạng thái cũ |
| Document chuyển từ finance sang hr | Không dùng scope cũ để tiếp tục hiển thị |
| API trả `totalHits` từ raw index chưa lọc | Test phát hiện rò rỉ thống kê và coi là lỗi |
| Facet đếm tài liệu hr dù user chỉ được finance | Không được tiết lộ facet ngoài quyền |
| Autocomplete gợi ý từ tên tài liệu legal | Không tiết lộ nếu chưa có quyền discover |
| Search snippet từ tài liệu không có quyền read | Không trả nội dung; discover không mặc nhiên là read |
| Search result có field ownerEmail chưa được cấp | Field phải bị che hoặc loại theo projection |
| Cache query của user A dùng cho user B | Không tái sử dụng dữ liệu ngoài permission của B |
| Cache của tenant north được trả tại south | Test phát hiện cache-key/scope mismatch |
| Dùng cursor sau khi role bị revoke | Revalidate quyền hoặc từ chối cursor không hợp lệ |
| Page 1 toàn raw hit DENY, page 2 có item hợp lệ | Pagination không được lộ raw count hoặc cursor bị cấm |
| Bulk export search result | Mỗi item và action export đều được kiểm tra trước xuất |
| Service notification chạy sau khi user mất quyền | Không gửi title/snippet ngoài quyền hiện hành |
| Vector retrieval tìm chunk của doc-99 | Không đưa chunk trái quyền vào RAG/model context |
| User có permission search nhưng không có quyền discover | Không nhận item hoặc metadata không được cấp |
| User có quyền read doc-81 nhưng không có download | Search không tự trả file/signed URL |
| Index adapter không thực thi security filter | Integration test phải phát hiện, API không coi raw search là an toàn |
| Request có query dài/bộ lọc quá phức tạp | Validate giới hạn chi phí, không gây DoS hoặc bypass |
| Posture/context ABAC thay đổi sau khi cache | Quyền được đánh giá theo freshness và policy hiện hành |
| Audit không có ID/tên tenant thật | Test phát hiện thiếu bằng chứng điều tra |
| Quyền xem log của tenant north truy cập dữ liệu south | Server DENY, không chỉ ẩn trong dashboard |

Các phép thử nên chạy trên **API/PEP thật**, kiểm tra response **và** các sự kiện/thao tác thực sự. Đặc biệt thử cả: `GET /search`, suggestions, facets, saved searches, export, download, RAG retrieval, GraphQL và các đường truy cập storage.

## 17. Bài tập tình huống: tài liệu bí mật xuất hiện trong kết quả tìm kiếm

**Bối cảnh:** Một nền tảng SaaS lưu tài liệu ở tenant **atlas** và **nova**.

- An là **editor** của project **core** trong atlas; An không có quyền tại project **legal** trong atlas và không có membership ở nova.
- Tài liệu **core-design** thuộc atlas/core, **staff-plan** thuộc atlas/legal, **acquisition-secret** thuộc nova.
- Search index đồng bộ mỗi vài phút. API `GET /search` hiện lấy top 20 toàn index, rồi gọi PDP để loại hit DENY.
- API vẫn trả `totalHits`, facets và autocomplete do index tính trên tập toàn cục.
- Hôm trước An có quyền đọc **staff-plan** qua một ACL tạm; hôm nay quyền này đã revoke ở DB nhưng chưa đồng bộ tới index.
- Search result có title, highlights và một trường `ownerEmail` chưa được kiểm tra riêng.
- Một saved search của An được gửi qua email mỗi sáng bởi service principal có quyền đọc toàn bộ dữ liệu.
- Bộ phận sản phẩm chuẩn bị bổ sung vector search/RAG, lấy top-k chunk rồi mới dự định lọc citation.

**Câu hỏi:**

1. Vì sao bộ lọc hậu kỳ có thể chặn một số hit nhưng vẫn không đủ để bảo vệ `totalHits`, facets và autocomplete?
2. An nên được nhìn thấy những tài liệu nào khi tìm từ khóa chung xuất hiện trong cả ba tài liệu?
3. Grant đọc `staff-plan` đã revoke ở DB nhưng index còn ACL cũ. Cần kiểm soát gì?
4. Có thể trả title và highlights của `staff-plan` nếu chỉ muốn ẩn link mở tài liệu không?
5. Tại sao `ownerEmail` phải xét quyền projection riêng?
6. Khi xây security predicate, vì sao chỉ dùng `tenantId=atlas` là chưa đủ?
7. Nếu client chỉnh `projectId=legal` hoặc `includePrivate=true`, server xử lý thế nào?
8. Sau khi role của An đổi, cursor, query cache và saved search cần phản ứng ra sao?
9. Worker gửi email có quyền đọc rộng có thể dùng quyền đó để gửi title bí mật cho An không?
10. Với RAG, tại sao việc chỉ lọc citation sau khi model sinh không bảo vệ tài liệu không có quyền?
11. Nếu sản phẩm yêu cầu facet chính xác, phải dựa vào tập tài liệu nào để tính?
12. Có thể xác minh thành công bằng những negative tests nào?

**Gợi ý lời giải:**

1. Engine đã tính thống kê/gợi ý trên tập tài liệu chứa cả object không được phép; loại hit khi tạo response không xóa thông tin đã được aggregate hoặc có thể lộ qua pagination.
2. Theo policy minh họa, An chỉ nên thấy **core-design** trong atlas/core, trừ khi có grant discover/read hợp lệ khác. **staff-plan** và **acquisition-secret** không được lộ.
3. Cần recheck quyền/metadata ở server, invalidation/version/event và giám sát độ trễ index; không chấp nhận cached PERMIT cũ vượt yêu cầu thu hồi. Counts/facets không an toàn phải tắt hoặc tính lại đúng.
4. Không. Title và highlights đều có thể lộ nội dung, không chỉ đường dẫn file.
5. Metadata người sở hữu có thể là thông tin nhạy cảm; quyền discover không mặc nhiên cho thấy mọi field.
6. Tenant atlas có nhiều project với role/ACL khác nhau; phải ràng buộc project/object scope, explicit DENY và ABAC của từng resource.
7. Client được đề nghị bộ lọc nghiệp vụ trong phạm vi hợp lệ, nhưng không được chỉnh/bỏ filter bảo mật do server xây.
8. Cursor phải được gắn principal/scope/version hoặc revalidate; cache bị vô hiệu/kiểm tra lại; saved search chỉ gửi những item người nhận **hiện** được phép xem.
9. Không. Quyền service để xử lý hệ thống không thay thế quyền người nhận; cần effective user/delegated scope để chống confused deputy.
10. Chunk trái quyền đã đi vào model context trước bước lọc citation, nên ranh giới truy cập đã bị vượt qua. Phải lọc retrieval **trước khi cung cấp chunk**.
11. Trên **tập matched objects đã được phân quyền** với mức độ nhất quán phù hợp, không từ raw index rồi trừ hit bị chặn.
12. Test cross-tenant, cross-project, stale ACL, direct deny, source field projection, autocomplete/facets, cursor sau revoke, cache cross-user, saved notifications, batch và RAG chunks.

## 18. Checklist thiết kế object access qua search

- [ ] Phân biệt **quyền gọi search** với **quyền discover/read từng object**.
- [ ] Xác thực principal và scope tenant tại server, không tin header/path như bằng chứng membership.
- [ ] Xác minh tenant, project, ACL, owner và classification của resource từ nguồn đáng tin.
- [ ] Bộ lọc truy vấn bảo mật được server/PDP tạo, mọi nhánh query không thể bỏ qua filter.
- [ ] Xét đầy đủ role, group, direct ACL, quyền kế thừa, DENY, ABAC và delegation theo policy.
- [ ] Prefilter đủ chặt trước thống kê/ranking/pagination khi các output đó được cung cấp.
- [ ] Recheck từng hit ở nguồn hiện hành khi index có nguy cơ stale; thiếu bằng chứng thì fail closed.
- [ ] Có chính sách field projection: title, snippet, highlight, owner, tags và URL tải có permission phù hợp.
- [ ] Không trả raw count/facet/autocomplete nếu chưa thể bảo đảm chúng chỉ dựa trên tài liệu được phép.
- [ ] Cursor được bảo vệ, có phạm vi, thời hạn và cách xử lý khi quyền thay đổi.
- [ ] Search cache có khóa theo principal/action/resource/tenant/context/version và invalidation.
- [ ] Resource move, delete, unpublish, share và revoke làm thay đổi kết quả tìm kiếm theo SLA đã định.
- [ ] Saved searches, notifications, export và service principal kiểm quyền tại thời điểm thực thi.
- [ ] Vector search/RAG chỉ sử dụng chunk/document đã được phép trước khi đưa vào model.
- [ ] Audit và metrics không log dữ liệu nhạy cảm hoặc tự tiết lộ tài nguyên ngoài scope.
- [ ] Negative tests bao phủ cross-tenant, BOLA/IDOR, stale index, count/facet leak, cursor, cache, batch và đường phụ.

## Ghi nhớ

**Tìm kiếm là một bề mặt truy cập đối tượng, không chỉ là chức năng tra cứu.** Một user được phép gọi `/search` vẫn có thể không được **phát hiện, đọc hoặc tải** nhiều tài liệu trong index. Quyết định quyền phải gắn với **principal, action, resource và context**, bao gồm tenant, project, role/grant, ACL, ABAC và trạng thái hiện hành. **Prefilter an toàn bảo vệ tập kết quả và thống kê; recheck từng hit giúp giảm rủi ro index cũ; PEP bắt buộc thực thi ở server.** Không chỉ hit mà **title, snippet, facets, counts, autocomplete, cursor, cache, notifications và RAG chunks** đều cần giới hạn đúng quyền. Khi không có PERMIT hợp lệ hoặc thiếu dữ liệu có thẩm quyền, áp dụng **deny by default/fail closed**; kiểm thử object-level trên toàn bộ search pipeline mới giúp phòng tránh rò rỉ BOLA/IDOR.




