# Resource collection trong authorization

Một ứng dụng quản lý tài liệu có API **GET /api/documents** để trả danh sách tài liệu. An đăng nhập hợp lệ, được phép đọc tài liệu của mình và một số tài liệu đồng nghiệp chia sẻ. Khi An gọi API danh sách, hệ thống phải trả những tài liệu nào?

Câu trả lời không chỉ phụ thuộc vào việc An có quyền gọi API hay không. Server còn phải xác định **những tài nguyên thành viên nào được phép xuất hiện trong kết quả**, cùng các thông tin phát sinh như tổng số bản ghi, gợi ý tìm kiếm, bộ lọc, số trang và dữ liệu xuất hàng loạt. Đây là vấn đề trung tâm của **resource collection** trong authorization (phân quyền).

Trong chương **Resource (bổ sung 2)**, bài học tập trung vào cách xác định, bảo vệ và truy vấn tập tài nguyên. Tư duy xuyên suốt module **SECURITY_AUTHORIZATION_FUNDAMENTALS** vẫn là: **subject (chủ thể) – action (hành động) – resource (tài nguyên) – context (ngữ cảnh)**; xác thực danh tính trước, sau đó quyết định quyền bằng chính sách được thực thi ở server.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **resource collection** và phân biệt collection, resource instance, resource type và kết quả truy vấn.
2. Phân biệt **quyền thực hiện hành động trên collection** với **quyền được xem hoặc thao tác từng phần tử**.
3. Thiết kế truy vấn danh sách giới hạn theo tenant, owner, quan hệ chia sẻ và thuộc tính tài nguyên dựa trên RBAC, ABAC hoặc quan hệ cấp đối tượng.
4. Áp dụng cùng phạm vi phân quyền cho danh sách, tìm kiếm, COUNT, phân trang, tổng hợp, thống kê, export và thao tác hàng loạt.
5. Nhận diện các lỗ hổng thông qua IDOR/BOLA, dữ liệu rò rỉ từ metadata, truy vấn quá rộng, cache, search index và lọc dữ liệu sau phân trang.
6. Viết các ca kiểm thử kiểm soát quyền trên collection và từng resource được trả về.

## 2. Resource collection là gì?

**Resource collection** là tập hợp các tài nguyên được xem xét cùng nhau theo một quy tắc phạm vi hoặc một thao tác nghiệp vụ. Ví dụ:

- Danh sách tất cả tài liệu thuộc một dự án.
- Danh sách đơn hàng của khách hàng trong một tenant.
- Các hóa đơn đang chờ duyệt mà một nhân viên được phép xử lý.
- Kết quả tìm kiếm tài liệu theo tiêu đề.
- Tập 100 bản ghi người dùng yêu cầu xuất thành CSV.
- Một tập con các tài nguyên được chọn để xóa hàng loạt.

Collection có thể được biểu diễn bằng một endpoint, một truy vấn cơ sở dữ liệu, một kết quả search engine hoặc một tập ID. Nó **không nhất thiết** phải là một object được lưu riêng trong cơ sở dữ liệu.

| Khái niệm | Ví dụ | Ý nghĩa với authorization |
|---|---|---|
| **Resource type** | Document | Loại đối tượng và danh mục action tương ứng |
| **Resource instance** | Document D-101 | Đối tượng cụ thể cần kiểm tra owner, tenant, trạng thái và quyền |
| **Collection** | Các document trong Project P-10 | Tập tài nguyên chịu một thao tác list/search/export/bulk |
| **Collection endpoint** | GET /api/projects/P-10/documents | Đường vào của API, không tự chứng minh quyền trên mọi phần tử |
| **Collection result** | Trang gồm D-101, D-108 | Kết quả **đã áp dụng** phạm vi cho phép, filter, sort, pagination |
| **Collection metadata** | total=8, nextCursor, facet status | Thông tin cũng có thể tiết lộ sự tồn tại của tài nguyên |

Có hai góc nhìn quan trọng:

1. **Collection là đối tượng của một hành động**, ví dụ quyền **documents:list**, **invoices:export**, **tasks:bulk_update**.
2. **Các phần tử trong collection cũng có quyền riêng**, ví dụ **document:read:own**, **document:read:shared**, **invoice:approve:tenant**.

Quyền gọi API liệt kê không mặc nhiên có nghĩa được xem mọi tài liệu. Tương tự, có quyền đọc D-101 không tự động cho phép xuất toàn bộ tenant thành một file ZIP. Chính sách của hệ thống cần định nghĩa rõ cả hai mức.

### Collection khác với một mảng dữ liệu thông thường

Một mảng dữ liệu chỉ thể hiện cách biểu diễn kết quả. Collection trong authorization gắn với **phạm vi và chính sách**: ai được yêu cầu loại dữ liệu nào, phần tử nào hợp lệ, những trường nào được phép hiển thị và thao tác nào được phép thực hiện.

Ví dụ cùng một kho dữ liệu nhưng ba người dùng có ba collection được phép nhìn thấy khác nhau:

- Người dùng thường: tài liệu do họ sở hữu hoặc được chia sẻ.
- Quản trị viên dự án: các tài liệu thuộc dự án được quản lý, theo phạm vi quyền cụ thể.
- Quản trị viên tenant: tài liệu thuộc tenant của họ, trừ các ngoại lệ chính sách.

Cùng gọi **GET /api/documents**, kết quả có thể khác nhau vì **subject và context khác nhau**, ngay cả khi bộ lọc client gửi giống hệt.

## 3. Bài toán có hai lớp quyết định quyền

Giả sử An (U-17) thuộc tenant **T-ALPHA**, có permission **documents:list** và **document:read:own**. Ngoài ra, An được chia sẻ một số tài liệu qua quyền **document:read:shared**.

Một chính sách có thể đặt hai cổng:

**Cổng 1 – Quyền trên collection:** An có được sử dụng chức năng liệt kê tài liệu không? Cổng này xét **action=documents:list**, loại collection và phạm vi tenant.

**Cổng 2 – Quyền trên từng phần tử:** Đối với từng Document D, An có quyền đọc thông tin mà endpoint sẽ hiển thị không? Cổng này xét **action=document:read**, owner/tenant/chia sẻ và thuộc tính của D.

| Trạng thái | Quyền list | Quyền đọc D-101 | Kết quả |
|---|---|---|---|
| A | Không | Có | Endpoint liệt kê bị từ chối theo policy |
| B | Có | Có | D-101 có thể xuất hiện trong collection |
| C | Có | Không | D-101 không xuất hiện trong kết quả hoặc dữ liệu được giới hạn theo policy |
| D | Không | Không | Endpoint bị từ chối |

Trong một số sản phẩm, quyền xem **bản tóm tắt** và quyền xem **nội dung đầy đủ** được tách riêng. Khi đó, endpoint list có thể cho phép hiển thị tiêu đề công khai của một tài liệu mà endpoint detail vẫn chặn nội dung. Đây là **chính sách có chủ đích** (ví dụ **document:preview**) chứ không phải ngoại lệ ngầm. Hãy mô tả rõ những trường nào được phép hiển thị và với ai.

### Biểu diễn theo tập hợp

Gọi:

- **D** là tập tất cả tài liệu.
- **s** là principal của người gọi đã xác thực.
- **c** là ngữ cảnh truy cập (tenant, môi trường, quyền có hiệu lực).
- **P(s, read, d, c)** là quyết định “s được đọc d trong c”.
- **F(d, q)** là điều kiện bộ lọc tìm kiếm hợp lệ do người dùng yêu cầu.

Tập tài liệu được phép liệt kê có thể viết:

\[
C_{\mathrm{visible}}(s,c,q)
=
\{d \in D \mid
\operatorname{TenantAllowed}(s,d,c)
\land P(s,\mathrm{read},d,c)
\land F(d,q)
\}
\]

Điều kiện tiên quyết là chính sách đã cho phép **s** thực hiện hành động **list**. Nếu không, API từ chối yêu cầu thay vì trả một danh sách mặc định.

Sau khi xác định **C_visible**, hệ thống mới sắp xếp, phân trang và tính metadata cho tập kết quả đó.

**Thứ tự logic đúng:**

> Xác thực → kiểm tra quyền gọi collection → xác lập phạm vi tài nguyên được phép → áp dụng filter → tính kết quả được phép → sort/paginate → lọc trường và trả response.

Các bước có thể được tối ưu hoặc thực thi kết hợp trong cơ sở dữ liệu, nhưng **ngữ nghĩa phân quyền phải tương đương**.

## 4. Ví dụ đa tenant: tập hợp nhìn thấy được

Hệ thống có hai tenant **T-ALPHA** và **T-BETA**. Các document như sau:

| Document | Tenant | Owner | Project | Visibility | Trạng thái |
|---|---|---|---|---|---|
| D-101 | T-ALPHA | An (U-17) | P-10 | private | draft |
| D-102 | T-ALPHA | Bình (U-29) | P-10 | private | approved |
| D-103 | T-ALPHA | Bình (U-29) | P-10 | project | draft |
| D-104 | T-ALPHA | Chi (U-34) | P-20 | private | draft |
| D-201 | T-BETA | Dũng (U-70) | P-90 | project | approved |

Giả định:

- An thuộc T-ALPHA, là thành viên Project P-10.
- An có **documents:list**, **document:read:own**, **document:read:project** và **document:read:shared**.
- D-102 được chia sẻ trực tiếp cho An; D-103 có phạm vi đọc dành cho thành viên P-10.
- D-104 không được chia sẻ cho An và nằm trong dự án khác.
- Tất cả quyền trên chỉ áp dụng trong T-ALPHA.

Khi An gọi **GET /api/documents**, tập tài liệu nhìn thấy theo policy ví dụ là:

| Document | Có trong collection? | Lý do |
|---|---|---|
| D-101 | Có | Owner là An, có quyền read:own |
| D-102 | Có | Được chia sẻ trực tiếp và có quyền read:shared |
| D-103 | Có | An là thành viên P-10, tài liệu cho phép đọc trong project |
| D-104 | Không | Không sở hữu, không được chia sẻ, không đủ quyền dự án |
| D-201 | Không | Thuộc tenant khác |

Vì vậy, collection logic của An có ba tài liệu: **D-101, D-102, D-103**. Nếu client tìm **status=draft**, kết quả còn **D-101 và D-103**. Nếu trang có **pageSize=1**, API chỉ trả một tài liệu trên một trang, nhưng **tổng số có thể xem** của bộ lọc hiện tại vẫn là hai.

Đây là khác biệt giữa:

- **Collection được phép:** ba tài liệu trước khi áp dụng filter nghiệp vụ.
- **Collection khớp filter:** hai tài liệu draft.
- **Trang kết quả:** một tài liệu theo thứ tự sắp xếp và giới hạn trang.

**Không sử dụng** tổng số của toàn bộ tenant hoặc toàn bộ cơ sở dữ liệu để làm metadata cho trang của An, trừ khi sản phẩm có chính sách riêng thực sự cho phép tiết lộ con số đó.

## 5. Resource collection theo RBAC, ABAC và quan hệ

Có thể kết hợp nhiều cơ chế phân quyền để tạo tập hợp được phép.

| Cơ chế | Đầu vào | Ví dụ tác động đến collection |
|---|---|---|
| **RBAC** | Role/permission của subject | Có **documents:list**; có **document:read:own**, **read:tenant** |
| **ABAC** | Thuộc tính subject, resource, action, context | Chỉ thấy tài liệu **classification=internal** khi đủ điều kiện |
| **Kiểm tra quan hệ** | Owner, project membership, chia sẻ | Thấy tài liệu mình sở hữu hoặc được chia sẻ |
| **Tenant scoping** | Tenant của subject và resource | Không trả tài liệu từ tenant khác |
| **Policy hành động riêng** | List, search, export, delete, approve | Có quyền list không mặc định có quyền bulk delete/export |

Với tập dữ liệu lớn, không nên giải bài toán bằng cách lấy mọi bản ghi rồi lần lượt gọi **canReadDocument** và loại bỏ trên ứng dụng. Cách này dễ tốn tài nguyên và gây lỗi phân trang. Thay vào đó, phần chính sách có thể được **biểu diễn thành điều kiện truy vấn** trên server, đồng thời duy trì cùng ngữ nghĩa với kiểm tra quyền ở API chi tiết.

Một nguyên tắc quan trọng: **mọi nguồn thuộc tính quyết định quyền phải đáng tin cậy**. TenantId, ownerId, membership, classification và permission không được tự lấy từ body/header mà bỏ qua xác minh. Client chỉ được đề xuất bộ lọc nghiệp vụ trong phạm vi đã cho phép.

## 6. Luồng API collection an toàn

~~~mermaid
flowchart TD
    A["GET /api/documents?status=draft"] --> B{"AuthN: token/session hợp lệ?"}
    B -- "Không" --> C["401: cần xác thực"]
    B -- "Có" --> D["Tạo principal và tenant đã xác minh"]
    D --> E{"Có quyền documents:list?"}
    E -- "Không" --> F["403: từ chối collection"]
    E -- "Có" --> G["Chuẩn hóa filter, sort, limit/cursor"]
    G --> H["Truy vấn dữ liệu với tenant + policy theo từng item"]
    H --> I["Áp dụng filter nghiệp vụ"]
    I --> J["Sắp xếp và phân trang trong tập được phép"]
    J --> K["Lọc các trường nhạy cảm theo policy"]
    K --> L["Trả items, nextCursor và metadata được phép"]
~~~

**Không có một mẫu triển khai duy nhất.** Trong thực tế, điều kiện tenant, policy theo item, filter và sorting thường được kết hợp vào một truy vấn SQL hoặc hệ thống tìm kiếm. Điều bắt buộc là **không đưa bất kỳ bản ghi không được phép nào vào kết quả hoặc metadata bị lộ**.

Có thể tách hai nhóm policy:

1. **Collection operation policy:** có cho phép hành động list/search/export/bulk không?
2. **Item visibility/action policy:** từng phần tử có thể được đọc, sửa hoặc xuất không?

Tùy nghiệp vụ, API list có thể sử dụng permission **document:preview** chứ không phải **document:read**. Nếu dùng quyền preview, định nghĩa rõ trường được phép trả, cách truy cập detail và tác động lên count/search.

## 7. Đẩy điều kiện quyền xuống truy vấn cơ sở dữ liệu

Giả sử server đã xác thực principal của An và xác minh tenant hoạt động. Các biến truy vấn như **:tenant_id**, **:user_id**, **:can_read_own**, **:can_read_shared**, **:can_read_project**, **:can_read_tenant** đều được server lấy từ principal và policy; client không được tự đặt các biến quyền này.

### 7.1. SQL minh họa

~~~sql
-- Permission documents:list được kiểm tra ở server trước khi gọi SQL.
-- Đây là PostgreSQL-style SQL với tham số bind an toàn.
WITH visible_documents AS (
  SELECT d.id, d.tenant_id, d.project_id, d.owner_id,
         d.title, d.status, d.created_at
  FROM documents AS d
  WHERE d.tenant_id = :tenant_id
    AND d.deleted_at IS NULL
    AND (
      :can_read_tenant = TRUE
      OR (:can_read_own = TRUE AND d.owner_id = :user_id)
      OR (
        :can_read_shared = TRUE
        AND EXISTS (
          SELECT 1
          FROM document_shares AS s
          WHERE s.tenant_id = d.tenant_id
            AND s.document_id = d.id
            AND s.user_id = :user_id
            AND s.can_read = TRUE
        )
      )
      OR (
        :can_read_project = TRUE
        AND d.visibility = 'project'
        AND EXISTS (
          SELECT 1
          FROM project_members AS m
          WHERE m.tenant_id = d.tenant_id
            AND m.project_id = d.project_id
            AND m.user_id = :user_id
            AND m.active = TRUE
        )
      )
    )
),
filtered_documents AS (
  SELECT *
  FROM visible_documents
  WHERE (:status_filter IS NULL OR status = :status_filter)
    AND (:project_filter IS NULL OR project_id = :project_filter)
)
SELECT id, title, status, created_at
FROM filtered_documents
ORDER BY created_at DESC, id DESC
LIMIT :page_limit;
~~~

Những điểm cần chú ý:

- **tenant_id được ràng buộc trước các nhánh OR**, tránh một nhánh chia sẻ hoặc quyền tenant vô tình đọc dữ liệu từ tổ chức khác.
- Mỗi nhánh quyền có điều kiện đầy đủ; ví dụ **read:shared** cần có bản ghi chia sẻ còn hiệu lực.
- Dùng **EXISTS** để kiểm tra quan hệ, tránh nhân bản tài liệu khi có nhiều hàng membership/share.
- **:status_filter**, **:project_filter** chỉ là bộ lọc bổ sung, không cho phép “mở rộng” tập đã được quyền.
- **ORDER BY** dùng thêm ID làm khóa phụ để thứ tự ổn định khi created_at trùng nhau.
- Chỉ lấy các trường cần trả. Nếu trả trường mật, phải có policy ở mức trường phù hợp.
- Với collection lớn, **LIMIT** cần kèm pagination/cursor và giới hạn kích thước trang từ phía server.

Đây là SQL minh họa cơ chế cấp quyền, **không phải toàn bộ đặc tả policy**. Nếu hệ thống có tài liệu phân loại mật, quyền kế thừa, trạng thái dự án hoặc chia sẻ hết hạn, hãy thêm các điều kiện tương ứng ở nguồn dữ liệu chính sách. Các phép kiểm tra ở API detail và collection phải thống nhất.

### 7.2. Count cũng phải dùng cùng tập được phép

Nếu API trả tổng số kết quả, COUNT phải áp dụng **cùng visible_documents và filter**:

~~~sql
WITH visible_documents AS (
  SELECT d.id, d.status
  FROM documents AS d
  WHERE d.tenant_id = :tenant_id
    AND d.deleted_at IS NULL
    AND (
      :can_read_tenant = TRUE
      OR (:can_read_own = TRUE AND d.owner_id = :user_id)
      OR (
        :can_read_shared = TRUE
        AND EXISTS (
          SELECT 1
          FROM document_shares AS s
          WHERE s.tenant_id = d.tenant_id
            AND s.document_id = d.id
            AND s.user_id = :user_id
            AND s.can_read = TRUE
        )
      )
      OR (
        :can_read_project = TRUE
        AND d.visibility = 'project'
        AND EXISTS (
          SELECT 1
          FROM project_members AS m
          WHERE m.tenant_id = d.tenant_id
            AND m.project_id = d.project_id
            AND m.user_id = :user_id
            AND m.active = TRUE
        )
      )
    )
)
SELECT COUNT(*) AS visible_total
FROM visible_documents
WHERE (:status_filter IS NULL OR status = :status_filter);
~~~

Ví dụ COUNT lặp lại nguyên tắc phạm vi tenant và các nhánh quyền của ví dụ list; khi triển khai, **nên sử dụng một biểu thức truy vấn chung hoặc helper sinh điều kiện quyền** để tránh sao chép và sửa lệch giữa **list**, **count** và các bộ lọc khác. Nếu API list còn nhận **project_filter**, COUNT cũng phải áp dụng filter đó.

Khi hai truy vấn chạy ở thời điểm khác nhau, tổng số và trang có thể tạm thời khác nhau vì tài liệu/quyền đã thay đổi. Nếu cần nhất quán mạnh, cân nhắc chạy trong cùng snapshot/transaction thích hợp; nếu không, tài liệu hóa tính nhất quán của API. **Không khắc phục sai lệch bằng cách dùng COUNT không lọc quyền.**

### 7.3. Tránh ghép chuỗi SQL từ client

Giá trị tìm kiếm, sort và filter có thể chứa ký tự đặc biệt hoặc tên trường không được hỗ trợ. Sử dụng **parameterized query** và **allowlist** cho trường sort/filter. Tên cột và chiều sort thường không bind giống giá trị nên phải ánh xạ từ lựa chọn được cho phép, không ghép trực tiếp từ client.

Ví dụ:

~~~ts
const allowedSorts = {
  newest: "created_at DESC, id DESC",
  oldest: "created_at ASC, id ASC",
  title: "title ASC, id ASC",
} as const;

type SortKey = keyof typeof allowedSorts;

function parseSort(raw: unknown): SortKey {
  if (raw === "oldest" || raw === "title") return raw;
  return "newest";
}

// Chỉ nội suy một hằng số đã được allowlist; mọi filter value
// vẫn đi vào truy vấn qua binding của thư viện DB.
const orderBySql = allowedSorts[parseSort(req.query.sort)];
~~~

Việc cho phép sắp xếp theo một trường nhạy cảm mà người dùng không được biết cũng có thể làm lộ thông tin qua thứ tự kết quả. Cần xem xét policy **đối với trường dùng cho search, sort và filter**, không chỉ trường được trả ra.

## 8. Ví dụ API TypeScript: list an toàn

Ví dụ sau giả định:

- **requireAuthentication** đã kiểm tra token/session và tạo principal đáng tin cậy.
- **activeTenantId** đã được server kiểm tra membership.
- Repository nhận một **visible scope** từ server và đưa policy vào truy vấn thật. Những thao tác như **findVisibleDocuments** là giao diện mô tả, phải được triển khai tương ứng với SQL ở phần trước.
- **documents:list** là quyền chức năng liệt kê, còn permission đọc xác định dữ liệu có thể xuất hiện.

~~~ts
type DocumentPrincipal = {
  userId: string;
  activeTenantId: string;
  permissions: ReadonlySet<string>;
};

type DocumentListItem = {
  id: string;
  title: string;
  status: string;
  createdAt: string;
};

type VisibleScope = {
  userId: string;
  tenantId: string;
  readOwn: boolean;
  readShared: boolean;
  readProject: boolean;
  readTenant: boolean;
};

function visibleScopeFor(subject: DocumentPrincipal): VisibleScope {
  return {
    userId: subject.userId,
    tenantId: subject.activeTenantId,
    readOwn: subject.permissions.has("document:read:own"),
    readShared: subject.permissions.has("document:read:shared"),
    readProject: subject.permissions.has("document:read:project"),
    readTenant: subject.permissions.has("document:read:tenant"),
  };
}

app.get("/api/documents", requireAuthentication, async (req, res) => {
  const subject = req.principal as DocumentPrincipal;

  // Cổng thứ nhất: cho phép thao tác list hay không?
  if (!subject.permissions.has("documents:list")) {
    return res.sendStatus(403);
  }

  // Chỉ chấp nhận filter có trong đặc tả API.
  const status = req.query.status;
  if (
    status !== undefined &&
    status !== "draft" &&
    status !== "approved"
  ) {
    return res.status(400).json({ error: "Invalid status filter" });
  }

  const rawLimit = Number(req.query.limit ?? 20);
  if (!Number.isInteger(rawLimit) || rawLimit < 1 || rawLimit > 100) {
    return res.status(400).json({ error: "Invalid page size" });
  }

  // Cổng thứ hai: repository phải lọc theo quyền cấp item
  // TRƯỚC khi sort và phân trang.
  const page = await documentsRepository.findVisibleDocuments({
    scope: visibleScopeFor(subject),
    statusFilter: status as "draft" | "approved" | undefined,
    limit: rawLimit,
    cursor: validateAndBindCursor(req.query.cursor, subject),
  });

  // DTO chỉ gồm các trường đã được phép công bố ở list.
  const items: DocumentListItem[] = page.rows.map((doc) => ({
    id: doc.id,
    title: doc.title,
    status: doc.status,
    createdAt: doc.createdAt,
  }));

  return res.json({
    items,
    nextCursor: page.nextCursor,
  });
});
~~~

**Lưu ý:** **validateAndBindCursor** là một hàm khái niệm: triển khai thật phải xác minh định dạng và, nếu cursor chứa thông tin nhạy cảm/đặc quyền hoặc trạng thái, bảo vệ tính toàn vẹn và ràng buộc với principal/tenant/filter thích hợp. **Cursor không phải quyền truy cập**; repository vẫn cần đánh giá policy hiện hành trên mọi yêu cầu.

Nếu API có tổng số kết quả, thêm **visibleTotal** được tính trên **cùng scope và filter**. Nếu cần thông tin theo trường, ví dụ tiêu đề bị ẩn khi confidential, DTO và điều kiện truy vấn phải thực thi chính sách của trường đó.

### Vì sao lọc sau khi phân trang dễ sai?

Giả sử bảng theo thứ tự thời gian có 10 tài liệu; An chỉ được xem tài liệu thứ 3 và thứ 9. Nếu hệ thống:

1. Lấy 5 tài liệu đầu tiên bằng **LIMIT 5**.
2. Sau đó mới loại các tài liệu không được phép.

Trang đầu chỉ còn một tài liệu; trang thứ hai có thể cũng chỉ còn một. Tổng số, số trang và cursor sẽ không đại diện cho tập mà An được phép xem. Tệ hơn, server có thể để lộ **số bản ghi bị lọc** qua thông báo hoặc metadata.

Đúng hơn, **tạo tập hợp được phép trước**, rồi phân trang trên tập đó. Đối với hệ thống search hoặc policy service không đẩy được hết điều kiện vào một truy vấn, cần thiết kế cơ chế lọc/cursor nhất quán và giới hạn mức lộ thông tin thay vì trả page metadata không được kiểm soát.

## 9. Tìm kiếm, thống kê và phân trang cũng chịu chính sách

Một API list có nhiều chức năng phụ, mỗi chức năng đều có thể là **kênh rò rỉ thông tin**.

### 9.1. Search và autocomplete

Kết quả tìm kiếm thường gồm cả **snippet**, **highlight**, title, URL, tag và mô tả. Các trường này có thể chứa dữ liệu nhạy cảm. Search index phải được lọc theo policy tương đương nguồn dữ liệu chính; không trả gợi ý tài liệu của tenant khác hoặc tài liệu chưa được chia sẻ.

Nếu quyền hoặc ownership thay đổi nhưng search index cập nhật trễ, tài liệu đã bị thu hồi có thể vẫn xuất hiện. Hệ thống nên kiểm tra lại quyền ở nguồn đáng tin cậy trước khi công bố dữ liệu nhạy cảm hoặc có cơ chế đồng bộ/chặn phù hợp.

### 9.2. COUNT, facet và biểu đồ tổng hợp

Các metadata như **total=125**, **draft=27**, **classification=secret: 4** có thể làm lộ sự tồn tại hoặc phân bố tài liệu mà người dùng không có quyền xem. Bộ đếm, facet, grouping và biểu đồ phải lấy từ **tập đã được cấp quyền**.

Nếu sản phẩm cho phép thống kê tổng thể vượt quyền đọc từng hàng, cần định nghĩa một **quyền phân tích** riêng và chính sách về độ chi tiết, ngưỡng hiển thị hoặc kỹ thuật giảm lộ thông tin phù hợp. Không coi thống kê mặc nhiên là dữ liệu công khai.

### 9.3. Offset và cursor pagination

| Cách phân trang | Điểm mạnh | Điểm cần chú ý với authorization |
|---|---|---|
| Offset + LIMIT | Dễ dùng với trang nhỏ | Trang có thể dịch khi dữ liệu thay đổi; cần lọc quyền trước OFFSET |
| Cursor/keyset | Thường hiệu quả cho dữ liệu lớn và thứ tự ổn định | Cursor phải gắn với phạm vi, không thay thế việc kiểm tra quyền hiện hành |
| Snapshot-based | Cho danh sách nhất quán theo một ảnh chụp dữ liệu | Cần xác định hành vi khi quyền bị thu hồi giữa các trang |

**Cursor không được chứa dữ liệu nhạy cảm ở dạng dễ đọc** nếu response/public URL có thể bị chia sẻ. Chữ ký cursor chống sửa đổi không đồng nghĩa mã hóa; mã hóa khi nội dung cần bảo mật. Dù cursor được ký, yêu cầu tiếp theo vẫn phải xác thực và cấp quyền.

### 9.4. Sort, filter và sự tồn tại của resource

Ngay cả khi không trả cột **salary** hoặc **confidentialityLevel**, cho phép sort/filter theo các cột đó có thể tiết lộ tương quan hoặc sự tồn tại của dữ liệu. Chỉ cung cấp filter/sort được định nghĩa rõ cho vai trò và loại collection. Đối với filter theo resource ID, hãy kiểm tra quyền trên các đối tượng tìm thấy, không trả khác biệt lỗi giúp dò ID ngoài phạm vi.

### 9.5. Cache và dữ liệu dẫn xuất

Đặt cache key chỉ theo **/api/documents?status=draft** có thể khiến kết quả của An bị trả cho Bình. Cache phải phân tách theo **principal, tenant, scope quyền và filter** hoặc dùng cách thiết kế bảo đảm người dùng không nhận dữ liệu của nhau. Cân nhắc invalidation khi membership/quyền đổi, và không cho cache nội bộ bỏ qua lớp kiểm tra quyền.

Search index, materialized view, báo cáo đã tổng hợp và CDN cũng là **nguồn dữ liệu dẫn xuất**. Các bản sao này cần giữ đúng ranh giới tenant và chính sách quyền, đặc biệt khi cập nhật quyền chậm hơn cập nhật nội dung.

## 10. Export và bulk operation: collection được tác động

Không chỉ **GET** mới cần cấp quyền. Collection còn xuất hiện trong export, import, duyệt hàng loạt, xóa hàng loạt và thao tác theo điều kiện.

### 10.1. Export là hành động có quyền riêng

**GET /api/documents** cho thấy danh sách, nhưng **POST /api/documents/export** có thể tạo file chứa hàng nghìn hàng và nhiều cột hơn. Cần xem xét đồng thời:

- Có permission **documents:export** hay không?
- Bộ tài liệu nào được phép xuất? Có phải cùng tập được đọc hoặc tập con chặt hơn?
- Những trường nào được phép xuất?
- Có ràng buộc theo tenant, dự án, thời gian hoặc độ nhạy cảm không?
- Job chạy nền có tiếp tục thực thi chính sách khi quyền hoặc membership thay đổi không?
- File xuất được lưu ở đâu, ai được tải, link tải tồn tại bao lâu?

Không tái sử dụng bộ truy vấn **all_documents** cho export chỉ vì endpoint list đã lọc. Worker xuất dữ liệu cũng phải được cấp quyền theo job, tenant và tập tài liệu được phép.

### 10.2. Bulk update/delete: kiểm tra từng item

Ví dụ client gửi:

~~~json
{
  "documentIds": ["D-101", "D-102", "D-201"],
  "action": "archive"
}
~~~

Server cần:

1. Xác thực subject và kiểm tra permission **documents:bulk_archive**.
2. Tra cứu các ID trong phạm vi tenant được xác minh, không tin tenantId client cung cấp.
3. Đánh giá quyền **document:archive** trên **mỗi document**, đồng thời xét status và quan hệ sở hữu.
4. Quyết định ngữ nghĩa nghiệp vụ: **all-or-nothing** (từ chối toàn bộ nếu một phần tử không hợp lệ) hay **partial success** (chỉ xử lý phần tử được phép).
5. Tránh báo lỗi chi tiết làm lộ sự tồn tại của tài liệu ngoài phạm vi; ghi audit đủ để truy vết trong phạm vi bảo vệ.

Với tác vụ nhạy cảm, mô hình **all-or-nothing** trong transaction thường dễ suy luận và tránh cập nhật nửa chừng, nhưng không phải lúc nào cũng phù hợp. Dù chọn cơ chế nào, kết quả cuối không được sửa hoặc xuất dữ liệu trái phép.

### 10.3. Trạng thái và điều kiện đồng thời

Một tác vụ bulk có thể mất thời gian. Trong khi xử lý, ownership, permission hoặc trạng thái resource có thể thay đổi. Kiểm tra ở thời điểm liệt kê rồi thực thi sau mà không đánh giá lại có thể dẫn đến **TOCTOU**.

Khi ghi dữ liệu, nên kiểm tra điều kiện thiết yếu gần lúc cập nhật (trong transaction hoặc câu lệnh UPDATE có ràng buộc quyền/trạng thái). Với job async, xác định chính sách lúc job được tạo và lúc job chạy; không để token hợp lệ của worker thay thế quyền nghiệp vụ của job.

## 11. Kiến trúc policy cho collection

Một hệ thống nhỏ có thể kiểm tra quyền bằng hàm service. Hệ thống lớn hơn có thể sử dụng policy engine hoặc quyền ở tầng cơ sở dữ liệu. Các lựa chọn đều cần ngữ nghĩa nhất quán.

| Vị trí thực thi | Vai trò | Nguy cơ nếu thiết kế thiếu |
|---|---|---|
| Middleware/API | Xác thực, kiểm tra permission list/export, kiểm tra tham số | Chỉ chặn endpoint nhưng để lộ qua đường API khác |
| Application service | Phân tích hành động, tạo phạm vi quyền, quyết định policy | Các service tự sao chép điều kiện và dần lệch nhau |
| Query/repository | Lọc tenant, owner, quan hệ, ABAC vào truy vấn | Quên điều kiện trong một query count/export/search |
| Database Row-Level Security (RLS) | Có thể tăng lớp bảo vệ hàng dữ liệu | Session context sai hoặc bypass RLS có thể làm phạm vi sai |
| Search/index/cache | Trả kết quả đã được đánh giá hoặc tái kiểm tra quyền | Dữ liệu/quyền cũ vẫn lộ qua chỉ mục hoặc cache |
| Background worker | Thực thi export/bulk theo job có quyền hợp lệ | Worker có credential rộng và chấp nhận ID tùy ý |

**RLS** (khi hệ quản trị hỗ trợ) có thể hỗ trợ bảo vệ theo dòng, nhưng phải thiết kế nghiêm túc cách truyền principal/tenant vào session, phân quyền database role và xử lý các đường truy cập có thể bypass. RLS không tự giải quyết toàn bộ policy nghiệp vụ, quyền theo trường, token hoặc authorization tại API.

Nếu dùng mô hình **PEP/PDP**:

- **PEP (Policy Enforcement Point)** là nơi đảm bảo query/API chỉ thực thi điều được cho phép.
- **PDP (Policy Decision Point)** quyết định allow/deny và có thể trả **data scope/filter** để áp dụng cho collection.
- **Policy/attribute source** lưu role, permission, membership, quan hệ chia sẻ và thuộc tính liên quan.

Một PDP chỉ trả **“allow documents:list”** là chưa đủ khi caller chỉ được xem một tập con. Hệ thống cần áp dụng **item visibility** theo từng resource hoặc một **predicate tương đương** ở query layer.

## 12. Lỗi phổ biến cần nhận diện

### Lỗi A: Cho phép list là cho phép đọc tất cả

~~~ts
// SAI: Kiểm tra quyền list nhưng trả toàn bộ document của tenant.
if (subject.permissions.has("documents:list")) {
  return res.json(await db.documents.findMany({
    where: { tenantId: subject.activeTenantId }
  }));
}
~~~

Một người có quyền liệt kê tài liệu của mình có thể xem tài liệu của đồng nghiệp. **documents:list** chỉ là cổng chức năng; tập tài liệu phải được lọc theo chính sách đọc phù hợp.

### Lỗi B: Đã bảo vệ detail nên quên list và count

**GET /documents/D-102** trả 403, nhưng **GET /documents** vẫn trả D-102 hoặc **GET /documents/count** tiết lộ sự tồn tại của D-102. Các endpoint khác nhau phải chia sẻ cùng phạm vi visibility.

### Lỗi C: Lọc quyền ở frontend

Server trả toàn bộ dữ liệu cho client, sau đó frontend chỉ hiển thị hàng được phép. Người dùng vẫn có thể thấy dữ liệu trong network tab, devtools hoặc trực tiếp gọi API. **Authorization phải thực thi ở server**.

### Lỗi D: Lọc sau LIMIT/OFFSET

Chọn một page từ tập không được phép rồi loại hàng không có quyền dẫn tới page rỗng không nhất quán, cursor sai, count lệch và nguy cơ lộ metadata. Hãy áp dụng policy trước khi phân trang về mặt ngữ nghĩa.

### Lỗi E: Trộn tenant trong mệnh đề OR

~~~sql
-- SAI: nhánh OR thứ hai không bị giới hạn tenant.
WHERE (d.tenant_id = :tenant_id AND d.owner_id = :user_id)
   OR d.visibility = 'project'
~~~

Điều kiện tenant phải áp dụng cho **tất cả các nhánh** cấp quyền, ví dụ bao cả biểu thức OR hoặc đặt ràng buộc tenant bên ngoài chúng.

### Lỗi F: Đếm toàn bộ trong khi list đã lọc

API trả **items** đúng nhưng **total** là số bản ghi của toàn tenant, còn facet ghi “secret: 3” cho tài liệu mà user không có quyền đọc. Metadata cũng có thể là dữ liệu nhạy cảm và cần policy tương ứng.

### Lỗi G: Cache không có scope danh tính

Nếu cache response dùng chung cho mọi caller của cùng URL, tenant hoặc người dùng khác có thể nhận dữ liệu đã lọc theo quyền của chủ thể trước đó. Kiểm tra phân vùng cache, hiệu lực quyền và vô hiệu hóa khi chính sách thay đổi.

### Lỗi H: Mở rộng tập từ filter do client gửi

Client thêm **tenantId=T-BETA**, **includeArchived=true**, **ownerId=U-29** hoặc **includeAll=true**. Đây là yêu cầu lọc, không phải bằng chứng cấp quyền. Server phải giới hạn bằng principal và policy, bỏ qua hoặc từ chối các tham số không hợp lệ.

## 13. Kiểm thử collection theo subject, action, resource và context

Sử dụng dữ liệu ví dụ ở phần 4. Các test nên tạo fixture gồm **hai user cùng tenant, một user khác tenant, nhiều owner, quan hệ chia sẻ, role khác nhau và trạng thái resource khác nhau**.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | Không có session/token gọi GET /documents | Từ chối xác thực, thường là 401 |
| 2 | An có read:own nhưng không có documents:list | Endpoint list bị từ chối |
| 3 | An có documents:list + read:own | Chỉ tài liệu An sở hữu xuất hiện nếu không có quyền khác |
| 4 | An có quyền shared và D-102 được chia sẻ | D-102 xuất hiện trong collection |
| 5 | Thu hồi chia sẻ D-102 | D-102 biến mất theo chính sách hiệu lực quyền |
| 6 | An có quyền read:project và membership P-10 còn hiệu lực | Tài liệu project-visible của P-10 có thể xuất hiện |
| 7 | Xóa membership P-10 | Không còn thấy tài liệu chỉ dựa vào quyền project |
| 8 | An cố lấy D-201 của T-BETA | Không thấy dữ liệu/metadata trái phép |
| 9 | Admin T-ALPHA có read:tenant | Chỉ tài liệu trong T-ALPHA theo policy |
| 10 | An lọc status=draft | Chỉ các tài liệu draft mà An được đọc |
| 11 | An lọc project=P-20 | Không có D-104 nếu An thiếu quyền đọc nó |
| 12 | Tìm theo title khớp tài liệu ẩn | Không trả tên, snippet hoặc gợi ý bị cấm |
| 13 | COUNT / facet | Chỉ tính tập được phép và filter tương ứng |
| 14 | Sort theo trường không được phép | Từ chối hoặc không hỗ trợ, không lộ thứ tự nhạy cảm |
| 15 | pageSize=1 và nhiều bản ghi bị ẩn | Mọi trang/cursor đi qua tập được phép, không qua bản ghi ẩn |
| 16 | Cursor lấy từ tenant/user khác | Không mở rộng quyền hay trả dữ liệu của người khác |
| 17 | Quyền thay đổi giữa hai trang | Trang sau tuân thủ quyền hiện tại hoặc hợp đồng snapshot đã thiết kế |
| 18 | Hai user gọi cùng URL khi cache bật | Không trộn kết quả giữa principal/tenant |
| 19 | GET detail từ một ID trong list | Quyền xem nội dung phù hợp với loại quyền list/preview đã định nghĩa |
| 20 | Field nhạy cảm trong collection | Chỉ trường được phép xuất hiện trong items/snippets |
| 21 | An có quyền list nhưng không có quyền export | Export bị từ chối |
| 22 | Export được cho phép nhưng có ID ngoài tenant | File xuất không chứa dữ liệu ngoài phạm vi |
| 23 | Bulk archive gồm D-101 và D-201 | Không cập nhật D-201; kết quả đúng mô hình atomic/partial |
| 24 | Bulk thao tác khi status hoặc owner đổi | Không ghi dựa trên quyền/trạng thái lỗi thời |
| 25 | REST list an toàn nhưng GraphQL/search index chưa lọc | Các đường truy cập khác phải thực thi cùng phạm vi |
| 26 | Permission/membership bị thu hồi | Kết quả truy vấn, cache và worker không tiếp tục lộ dữ liệu trái phép |

Kiểm thử nên xác minh **mã HTTP, payload, số lượng, thứ tự, trường dữ liệu, file export, trạng thái cơ sở dữ liệu và audit**. API trả 403 nhưng đã ghi thay đổi hoặc xuất dữ liệu trước khi chặn vẫn là lỗi.

### Ví dụ kiểm thử theo bảng quyết định

~~~text
principal      action           scope        expected visible IDs
U-17           documents:list   own only     [D-101]
U-17           documents:list   own+shared   [D-101, D-102]
U-17           documents:list   +project     [D-101, D-102, D-103]
U-17           documents:list   tenant T-B   []
admin-T-ALPHA  documents:list   tenant       [D-101, D-102, D-103, D-104]
~~~

Đây là ví dụ trong mô hình giả định, không phải một cấu hình role mặc định. Với mỗi hàng, bổ sung kiểm thử **COUNT, search, page/cursor, export và detail** để phát hiện sai lệch giữa các đường truy cập.

## 14. Audit và quan sát quyết định trên collection

Đối với collection, ghi log từng phần tử có thể rất tốn kém hoặc rò rỉ danh tính đối tượng. Nên thiết kế audit theo mức độ nhạy cảm của hành động và nhu cầu điều tra.

Thông tin audit hữu ích thường gồm:

- **Subject/principal:** người dùng hoặc workload đã xác thực.
- **Action:** documents:list, documents:search, documents:export hoặc documents:bulk_delete.
- **Resource scope:** loại collection, tenant, project/filter đã chuẩn hóa, không tin raw input.
- **Decision:** allow/deny và lý do hoặc policyVersion thích hợp.
- **Result summary:** số phần tử được trả hoặc số phần tử bị tác động khi phù hợp; tránh log nội dung dữ liệu mật.
- **Request ID / job ID:** nối các truy vấn API, worker, storage và cơ chế kiểm toán.

Ví dụ:

~~~json
{
  "principalId": "U-17",
  "action": "documents:list",
  "resourceType": "DocumentCollection",
  "tenantId": "T-ALPHA",
  "filter": { "status": "draft" },
  "decision": "ALLOW",
  "returnedItems": 2,
  "policyVersion": "v7",
  "requestId": "req-21c"
}
~~~

Audit **không thay thế** việc lọc và chặn ở server. Log cũng cần chính sách quyền đọc và lưu giữ riêng; không ghi access token, mật khẩu hoặc nội dung document không cần thiết.

## 15. Bài tập tình huống

Một công ty xây dựng trang “Tất cả tài liệu tôi được xem”. Backend triển khai:

1. Xác thực người dùng.
2. Truy vấn **SELECT * FROM documents WHERE tenant_id = :tenantId ORDER BY created_at DESC LIMIT 20**.
3. Gọi hàm **canReadDocument** trên 20 hàng đã chọn, loại hàng không được phép.
4. Trả **total** bằng tổng số tài liệu của tenant.
5. Cho phép tải CSV từ một endpoint khác sử dụng trực tiếp truy vấn ở bước 2 nhưng bỏ **LIMIT**.

**Yêu cầu:** Chỉ ra tối thiểu năm lỗi hoặc rủi ro và đề xuất hướng sửa.

**Gợi ý đáp án:**

1. Chưa kiểm tra riêng permission **documents:list** nếu chính sách yêu cầu quyền này.
2. Lọc quyền sau LIMIT tạo trang thiếu dữ liệu và cursor/offset không phản ánh collection được phép.
3. COUNT toàn tenant có thể làm lộ quy mô tài liệu người dùng không được xem.
4. CSV export chưa thực thi quyền export hoặc quyền trên từng document.
5. **SELECT \*** có thể lấy và vô tình trả/log trường nhạy cảm.
6. Nếu tenantId lấy thẳng từ client, có thể truy cập chéo tenant.
7. Search/sort/cache của ứng dụng có thể lặp lại lỗi nếu không dùng chung data scope.

**Hướng sửa:** Xác thực và kiểm tra quyền collection; tạo **visibility predicate** từ principal và policy đáng tin; truy vấn đúng tenant và quyền từng document; áp dụng filter, sort, pagination, count trên tập đã được phép; lọc trường response; bảo vệ export bằng policy riêng; chạy test theo bảng quyết định và kiểm tra dữ liệu thực tế.

## 16. Checklist khi triển khai resource collection

- [ ] Xác định action trên collection (list/search/export/bulk), resource type và phạm vi tenant.
- [ ] Phân biệt quyền gọi collection với quyền xem/thao tác từng phần tử.
- [ ] Chỉ dùng principal, membership, owner và policy từ nguồn đã được server xác minh.
- [ ] Mọi nhánh OR/EXISTS của visibility đều giữ nguyên ranh giới tenant.
- [ ] Filter theo chính sách được áp dụng trước sort/pagination về mặt ngữ nghĩa.
- [ ] COUNT, facet, search, sort, autocomplete và export tuân thủ phạm vi phù hợp.
- [ ] Field nhạy cảm được ẩn, không lộ qua snippet hoặc metadata.
- [ ] Cache, index, job nền và các API thay thế không mở rộng quyền.
- [ ] Thao tác hàng loạt kiểm tra từng resource và xử lý thay đổi đồng thời.
- [ ] Có test cho user cùng tenant, khác tenant, khác role, hết quyền và các trường hợp metadata.
- [ ] Audit hỗ trợ điều tra mà không ghi nội dung/credential nhạy cảm.

## Ghi nhớ

**Resource collection là tập tài nguyên chịu một hành động như list, search, export hoặc bulk update.** Authorization cho collection có **hai lớp**: kiểm tra quyền thực hiện hành động trên tập và giới hạn **từng resource thành viên** theo subject, action, tenant, quan hệ và context. Phạm vi này phải được thực thi ở server và nhất quán cho **items, count, search, filter, sort, pagination, export, cache và background jobs**. Một endpoint đã xác thực hoặc có quyền **list** không có nghĩa người dùng được nhìn thấy mọi phần tử trong collection.
