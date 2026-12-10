# Kiểm tra định danh và quan hệ giữa các phần tử lồng nhau

## Mục tiêu bài học

Trong hệ thống **DATA_QUALITY**, một document JSON có cấu trúc hợp lệ vẫn có thể chứa **định danh trùng, phần tử gắn sai cha, tham chiếu tới tenant khác, cha không tồn tại hoặc chu trình**. Ngược lại, hai phần tử có cùng mã ở **hai namespace khác nhau** chưa chắc là trùng dữ liệu. Để kiểm tra đúng, phải phân biệt **vị trí vật lý trong cây**, **định danh logic của thực thể** và **quan hệ nghiệp vụ được khai báo**.

Bài thuộc chương **Dữ liệu phân cấp**, chủ đề **“Kiểm tra định danh và quan hệ giữa các phần tử lồng nhau”**. Người học sẽ thực hành **data profiling**, thiết lập rule và metric, kiểm tra bằng **PostgreSQL JSONB/SQL đệ quy và Java 17**, phân loại bản ghi lỗi, giám sát và quality gate đối với dữ liệu danh mục, cấu trúc tổ chức và quan hệ cha–con.

Sau khi học, bạn có thể:

1. Xác định chính xác **grain** của node, parent link và business identity ở các cấp của hierarchy.
2. Phân biệt **physical JSON path**, **ID có phạm vi tenant**, **ID duy nhất trong tập anh em**, **external reference** và **hierarchy version**.
3. Kiểm tra **null/blank IDs, duplicate sibling IDs, duplicate tenant-scoped IDs, missing parent, wrong parent, cross-tenant parent, invalid parent type, self-loop và chu trình nhiều node**.
4. Giải thích vì sao **cây JSON luôn có đường chứa lồng nhau hữu hạn** nhưng **đồ thị parent_id do nghiệp vụ khai báo có thể có chu trình**.
5. Tái lập một fixture gồm **20 node vật lý thuộc hai tenant**, trong đó có **19 tenant-scoped logical keys**, một nhóm ID trùng trong cùng cha, năm sai phạm parent reference và ba node nằm trong chu trình.
6. Viết các truy vấn **flatten JSON, tìm sai khác, kiểm tra số phần tử, loại trùng, kiểm tra reference và cycle detection** mà không làm mất evidence.
7. Dùng **Java 17+** triển khai một bộ kiểm tra hierarchy độc lập với thao tác đọc JSON.
8. Thiết kế **quarantine, correction, quality gate, monitoring và các bài tập** cho cấu trúc phân cấp có phiên bản.

---

## 1. Vì sao dữ liệu lồng nhau cần được kiểm tra khác bảng phẳng?

Các cấu trúc thường gặp:

- Danh mục hàng hóa: **ngành hàng → nhóm → sản phẩm → biến thể**.
- Tổ chức: **công ty → phòng ban → nhóm → đơn vị công việc**.
- Địa lý hành chính: **quốc gia → tỉnh/thành → quận/huyện → phường/xã**, kèm hiệu lực theo thời gian.
- Cấu hình hệ thống: **tenant → ứng dụng → workspace → resource**.
- Dữ liệu đơn hàng: **order → order lines → discounts/taxes**.
- Cấu trúc BOM: **thành phẩm → linh kiện**, đôi khi một linh kiện được dùng ở nhiều cha.
- Taxonomy: **topic → subtopic → item**, có alias và mapping đa ngôn ngữ.

Bản ghi phẳng có thể dựa vào `PRIMARY KEY` trên một bảng. Hierarchy có thêm các câu hỏi:

- `node_id` duy nhất **toàn hệ thống**, **mỗi tenant**, hay chỉ **trong cùng parent**?
- Thứ tự trong mảng `children` có phải ID ổn định không?
- Một node có đúng **một parent**, hay domain cho phép **nhiều parent**?
- `parent_id` có là trường mô tả độc lập, hay luôn suy ra từ vị trí lồng nhau?
- Parent phải thuộc **cùng tenant**, cùng taxonomy/version và có **loại node phù hợp** không?
- Có được chuyển node từ parent này sang parent khác không? Việc di chuyển ảnh hưởng lịch sử ra sao?
- Nếu chỉ nhìn `children`, làm sao tìm được **parent reference sai** đã được nhúng trong node?
- Nếu hierarchy có nhiều root hợp lệ, kiểm tra single-root có còn đúng không?

**Điểm cốt lõi:** không tồn tại một quy tắc “ID phải unique toàn cục” áp cho mọi cấu trúc. Quality rule phải xuất phát từ **hợp đồng định danh và quan hệ**.

### 1.1. Ba tầng khác nhau của cùng một phần tử

Giả sử node sau đây nằm bên trong một document:

~~~json
{
  "id": "T11",
  "kind": "TEAM",
  "parent_id": "D10",
  "children": [
    {
      "id": "U101",
      "kind": "UNIT",
      "parent_id": "T11"
    }
  ]
}
~~~

Có ba biểu diễn cần phân biệt:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Physical path** | `$/children/0/children/0` | Vị trí node trong document ở **snapshot hiện tại**. |
| **Logical ID** | `(tenant=A, node_id=T11)` | Định danh nghiệp vụ dùng khi join/reference. |
| **Structural parent** | `D10`, suy ra từ node chứa T11 | Cha thực tế theo quan hệ JSON `children`. |
| **Declared parent** | `parent_id="D10"` trên node T11 | Quan hệ cha nghiệp vụ được cung cấp riêng. |
| **Node kind** | `TEAM` | Loại thực thể, chi phối các quan hệ được phép. |
| **Hierarchy version** | `snapshot-001` | Phiên bản dùng để đánh giá tính đúng của quan hệ. |

Nếu thêm một node vào đầu mảng `children`, physical path của T11 có thể thay đổi, nhưng logical ID **T11** vẫn là cùng thực thể nếu hợp đồng cho phép và có bằng chứng. **Không dùng array index/path làm khóa nghiệp vụ ổn định** trừ khi domain quy định rõ.

### 1.2. Một JSON tree không bảo đảm declared graph hợp lệ

Một document lồng nhau luôn có cấu trúc chứa vật lý dạng cây: mỗi phần tử JSON con thuộc một vị trí dưới phần tử chứa nó. Tuy nhiên, các trường `parent_id` là **tham chiếu giá trị**, có thể tạo đồ thị khác:

- Node nằm dưới `D20` nhưng khai `parent_id=D10`.
- Team `T21` khai cha là `T22` và `T22` khai cha là `T21`.
- Team `T25` khai `parent_id=T25`.
- Node tenant A trỏ `parent_tenant=B`.
- Node khai `parent_id=D99` dù D99 không xuất hiện trong snapshot.

Một JSON parser vẫn có thể đọc thành công tất cả các trường hợp trên. **Parse success ≠ reference integrity ≠ business correctness**.

## 2. Hợp đồng định danh phải được khai báo trước

Trước khi đếm duplicates, thống nhất:

| Hạng mục | Câu hỏi quyết định | Hợp đồng dùng trong bài |
| --- | --- | --- |
| **Dataset grain** | Một đơn vị kiểm tra là gì? | Một **node occurrence** tại `(tenant_id, snapshot_id, json_path)`. |
| **Logical node key** | Hai occurrences nào đại diện cùng thực thể? | `(tenant_id, node_id)`, unique trong một snapshot. |
| **Sibling uniqueness** | Có được có hai con cùng ID không? | Không, unique theo `(tenant_id, structural_parent_path, node_id)`. |
| **Root identity** | Root có thể trùng ID giữa tenants? | Có, namespace theo tenant. |
| **Parent ownership** | Quan hệ cha có thể xuyên tenant không? | Không. |
| **Parent linkage** | Suy từ JSON hay lấy `parent_id`? | Cả hai, và **phải khớp**. |
| **Allowed kinds** | Cấp nào chứa cấp nào? | `ROOT → DEPARTMENT → TEAM → UNIT`. |
| **Tree/DAG** | Một node có nhiều cha không? | Không; một parent structural, một parent declared. |
| **Cycle policy** | Có vòng lặp reference không? | Không, kể cả self-loop. |
| **Max depth** | Độ sâu lớn nhất chấp nhận? | Demo depth ≤ 32; vượt ngưỡng phải BLOCK. |
| **Temporal scope** | Quan hệ được kiểm tra ở thời điểm nào? | Trong cùng source/hierarchy snapshot. |
| **Null semantics** | Thiếu ID/parent có tự thay bằng giá trị giả? | Không; root được miễn parent, child thì không. |
| **Correction** | Có được tự động chuyển parent/đổi ID? | Chỉ khi có source authority, version và audit. |

Các hợp đồng khác cũng có thể hợp lệ: ví dụ **menu UI** cho phép ID unique theo cha, cùng label ở nhiều thư mục; hoặc **BOM dạng DAG** cho phép một linh kiện xuất hiện dưới nhiều cha. Khi ấy phải thay đổi rule, không kết luận lỗi chỉ vì cấu trúc khác cây ví dụ.

### 2.1. Phạm vi ID quan trọng hơn độ dài ID

`U101` xuất hiện ở cả tenant A và B:

- `(A,U101)` và `(B,U101)` là **hai logical keys khác nhau**; hợp lệ.
- Hai `U103` ở tenant A là **trùng logical key**, dù có hai vị trí JSON riêng.
- Hai `U103` nằm cùng parent structural `T12` còn vi phạm **sibling uniqueness**.

Không nên chạy `GROUP BY node_id HAVING COUNT(*)>1` trên dữ liệu đa tenant rồi gọi mọi trường hợp là lỗi. Nhưng cũng không nên đặt tất cả keys thành `(tenant,path,id)` để mỗi occurrence luôn unique: làm vậy **che duplicate nghiệp vụ**.

### 2.2. Physical path chỉ là bằng chứng vị trí

Một địa chỉ như `$/children/0/children/1/children/0` có thể dùng để:

- Chỉ rõ **node occurrence** cần sửa.
- Gắn diagnostic với vị trí nguồn.
- Kiểm tra hai children có cùng logical ID.
- Audit diff giữa hai snapshots.

Nó **không** là khóa ổn định qua reorder, insert/delete hoặc source mapping. Nếu dùng path để tham chiếu giữa hệ thống, phải quy định **versioned path** hoặc định danh bền vững độc lập.

### 2.3. Chuẩn hóa định danh có điều kiện

Các lỗi thường gặp:

- `"T11"` và `" T11 "`: trim có thể được cho phép.
- `"abc"` và `"ABC"`: có bằng nhau không tùy domain/collation.
- Ký tự Unicode nhìn giống nhau nhưng khác mã.
- `NULL`, chuỗi rỗng, `"null"`, `"N/A"` có ý nghĩa khác nhau.
- `0012` vs `12`: số 0 dẫn đầu có thể là một phần của business key.
- ID tái sử dụng ở hai thời kỳ; không so ngoài khoảng hiệu lực.
- ID hợp lệ riêng theo hệ thống nhưng không hợp lệ khi gộp nhiều nguồn nếu không gắn `source_system`.

Trong production, cần phiên bản **normalization policy** và lưu **raw ID + normalized ID + provenance**. Không gộp hai IDs chỉ dựa vào lowercasing nếu domain phân biệt hoa/thường. Fixture dùng IDs đã chuẩn, `BTRIM` chỉ để phát hiện thiếu hoặc trắng.

## 3. Kiểm tra quan hệ cha–con theo nhiều lớp

### 3.1. Các invariant cơ bản

Giả sử `N` là tập occurrences vật lý, `R` là tập root và `E_struct` là các cạnh **contains**:

\[
|E_{\mathrm{struct}}|=|N|-|R|
\]

khi mỗi non-root occurrence có đúng **một physical parent**. Phương trình này đúng với cây JSON sau khi flatten, **không** chứng minh parent references đúng.

Với mỗi node con \(n\):

\[
\operatorname{declaredTenant}(n)=\operatorname{tenant}(n),
\]

\[
\operatorname{declaredParentId}(n)
=\operatorname{structuralParentId}(n),
\]

\[
\operatorname{kindPair}(parent,n)\in
\{(\text{ROOT},\text{DEPARTMENT}),
(\text{DEPARTMENT},\text{TEAM}),
(\text{TEAM},\text{UNIT})\}.
\]

Ngoài ra:

1. Child phải có nonblank ID và parent reference.
2. Parent phải resolve **đúng một** logical node tại namespace/time.
3. Root phải không có declared parent.
4. ID unique theo scope đã chốt.
5. Không có cycle trên declared-parent graph.
6. Không có node ngoài phạm vi tài liệu/snapshot bị mất khi flatten.
7. Số nodes và edges phải khớp manifest/source.
8. Không có cấu trúc `children` sai kiểu bị âm thầm bỏ qua.

### 3.2. Phân biệt các loại sai phạm

| Finding | Ví dụ | Vì sao cần tách |
| --- | --- | --- |
| `MISSING_NODE_ID` | Node không có `id` | Không thể làm identity/reconcile đáng tin. |
| `DUPLICATE_TENANT_ID` | Hai `(A,U103)` | Một logical ID có nhiều occurrences. |
| `DUPLICATE_SIBLING_ID` | Hai con U103 của T12 | Vi phạm uniqueness trong một parent. |
| `ROOT_HAS_PARENT` | Root khai parent_id | Root contract bị phá. |
| `MISSING_DECLARED_PARENT` | Child thiếu parent_id | Không thể đối chiếu declared graph. |
| `PARENT_NOT_FOUND` | `T24→D99` | Parent không có trong source snapshot. |
| `AMBIGUOUS_PARENT` | Parent ID resolve ra nhiều occurrences | Join reference có nguy cơ fanout. |
| `PARENT_MISMATCH` | Node nằm dưới D20, khai D10 | Declared và structural không thống nhất. |
| `CROSS_TENANT_PARENT` | A/T23 trỏ B/ROOT | Vi phạm namespace và quyền sở hữu. |
| `SELF_PARENT` | `T25→T25` | Chu trình độ dài một. |
| `DECLARED_PARENT_CYCLE` | `T21→T22→T21` | Không còn là hierarchy theo business references. |
| `DISALLOWED_PARENT_KIND` | TEAM khai parent TEAM | Sai ràng buộc loại. |
| `INVALID_CHILDREN_SHAPE` | `children: "hello"` | JSON valid nhưng `children` không phải array. |
| `MAX_DEPTH_EXCEEDED` | Quá giới hạn | Dữ liệu có thể bị truncate nếu kiểm tra không chặn. |

**Một node có thể tạo nhiều findings.** Ví dụ T21 vừa khai sai parent structural, vừa chọn parent kind TEAM, vừa nằm trong cycle. Hệ thống cần lưu **nhiều reason codes**, không lấy duy nhất một trạng thái “INVALID” rồi mất bằng chứng.

### 3.3. Ưu tiên khi resolve reference

Trong thứ tự kiểm tra:

1. Kiểm tra identity hợp lệ và phạm vi tenant/source/time.
2. Kiểm tra parent ref có được cung cấp với non-root.
3. Chặn cross-tenant trước khi join.
4. Resolve parent theo khóa composite; phân biệt 0, 1 hoặc >1 matches.
5. Chặn self-reference.
6. So declared parent với structural parent.
7. So cặp node kinds.
8. Chạy kiểm tra cycle trên declared graph đã đủ identity.
9. Đối soát tập node và audit findings.

**Không dùng `LIMIT 1` để chọn một parent khi `COUNT(matches)>1`.** Đó là bỏ ngẫu nhiên một phần dữ liệu mâu thuẫn và làm kết quả phụ thuộc thứ tự vật lý.

## 4. Mô hình kiểm tra và minh họa

~~~mermaid
flowchart TD
    A["JSON documents + tenant/snapshot manifest"] --> B["Validate JSON shape + node identity"]
    B --> C["Flatten into physical occurrences"]
    C --> D["Tenant-scoped ID and sibling uniqueness"]
    C --> E["Build structural parent edges"]
    C --> F["Resolve declared parent refs"]
    F --> G["0 / 1 / >1 resolution and ownership"]
    G --> H["Compare parent_id and structural parent"]
    H --> I["Allowed kind and cycle checks"]
    D --> J["Multi-rule findings by physical path"]
    E --> J
    I --> J
    J --> K["Count/key/edge/source reconciliation"]
    K --> L{"Critical quality gate"}
    L -->|PASS| M["Publish versioned hierarchy"]
    L -->|BLOCK/HOLD| N["Quarantine snapshot + owner review"]
    N --> O["Correct authoritative source + replay"]
    O --> B
~~~

### 4.1. Tại sao cần hai cách biểu diễn parent?

Một dataset lồng nhau chỉ có `children` có thể dùng **vị trí vật lý** để suy parent. Nếu dataset đồng thời chứa `parent_id`, trường này là một **bằng chứng độc lập**. Việc hai nguồn bằng chứng mâu thuẫn cho thấy lỗi upstream mapping, stale reference hoặc serialization.

Không nên tự động sửa `parent_id` thành physical parent ở mọi node chỉ để quality gate PASS. Có thể chính cây chứa bị lắp sai, còn parent_id là đúng. **Source authority và version** mới quyết định đường sửa.

### 4.2. Hierarchy có thể là cây, DAG hoặc graph

| Mô hình | Đặc trưng | Control khác biệt |
| --- | --- | --- |
| **Tree** | Một parent cho non-root, không cycle. | Parent uniqueness, reachability, root, depth. |
| **Forest** | Nhiều root, mỗi thành phần vẫn là tree. | Số root kỳ vọng theo scope. |
| **DAG** | Một node có thể có nhiều parents, không cycle. | Edge key riêng, cycle detection, fanout hợp lệ. |
| **General graph** | Có thể có cycles hoặc loại cạnh khác. | Không áp invariant tree cho mọi cạnh. |
| **Versioned hierarchy** | Quan hệ thay đổi theo effective time. | Parent resolution đúng as-of, không dùng trạng thái hiện tại tùy tiện. |

Fixture bài dùng **hai cây vật lý riêng**, mỗi tenant một root; **declared graph buộc phải cũng là cây**. Quy tắc “node chỉ có một cha” không thể áp máy móc cho BOM DAG hoặc cross-listing hợp pháp.

## 5. Fixture PostgreSQL: hai tenant, hai cây JSON

Đây là dữ liệu **giả định để học**, không phải thông tin của tổ chức thật. Chạy SQL bằng **PostgreSQL 14+** theo thứ tự, trong **một session** vì dùng bảng/view tạm.

### 5.1. Phạm vi và điều kỳ vọng

- `snapshot_id='snapshot-001'` cho cả hai tenant.
- Tenant **A: 14 physical nodes**, **13 distinct logical IDs**; có một nhóm `U103` bị lặp.
- Tenant **B: 6 physical nodes**, **6 distinct logical IDs**.
- Tổng **20 physical nodes**, **19 unique `(tenant,node_id)`**, **2 roots**, **18 structural edges**.
- ID `ROOT` và `U101` xuất hiện ở **cả A và B**: **không** là duplicate cross-tenant.
- Có **5 parent-reference violations**: T21, T22, T23, T24, T25 (đều thuộc A).
- Có **3 cycle-member node IDs**: T21, T22, T25, gồm **hai chu trình** `T21↔T22` và `T25↔T25`.
- Có **2 occurrences U103** cùng parent T12, tạo một duplicate logical-key group và một duplicate sibling group.
- Tổng **7 physical occurrences bị ảnh hưởng** nếu lấy hợp của duplicate và parent errors; **số findings lớn hơn 7** vì có thể trùng nhiều rule.

### 5.2. Đưa hai tài liệu vào bảng nguồn

~~~sql
CREATE TEMP TABLE hierarchy_documents (
    tenant_id text NOT NULL,
    snapshot_id text NOT NULL,
    document jsonb NOT NULL,
    PRIMARY KEY (tenant_id, snapshot_id),
    CHECK (jsonb_typeof(document) = 'object')
);

INSERT INTO hierarchy_documents
    (tenant_id, snapshot_id, document)
VALUES
('A', 'snapshot-001', $json$
{
  "id": "ROOT",
  "kind": "ROOT",
  "children": [
    {
      "id": "D10",
      "kind": "DEPARTMENT",
      "parent_id": "ROOT",
      "children": [
        {
          "id": "T11",
          "kind": "TEAM",
          "parent_id": "D10",
          "children": [
            {"id": "U101", "kind": "UNIT", "parent_id": "T11"},
            {"id": "U102", "kind": "UNIT", "parent_id": "T11"}
          ]
        },
        {
          "id": "T12",
          "kind": "TEAM",
          "parent_id": "D10",
          "children": [
            {"id": "U103", "kind": "UNIT", "parent_id": "T12"},
            {"id": "U103", "kind": "UNIT", "parent_id": "T12"}
          ]
        }
      ]
    },
    {
      "id": "D20",
      "kind": "DEPARTMENT",
      "parent_id": "ROOT",
      "children": [
        {"id": "T21", "kind": "TEAM", "parent_id": "T22"},
        {"id": "T22", "kind": "TEAM", "parent_id": "T21"},
        {
          "id": "T23",
          "kind": "TEAM",
          "parent_id": "ROOT",
          "parent_tenant": "B"
        },
        {"id": "T24", "kind": "TEAM", "parent_id": "D99"},
        {"id": "T25", "kind": "TEAM", "parent_id": "T25"}
      ]
    }
  ]
}
$json$::jsonb),
('B', 'snapshot-001', $json$
{
  "id": "ROOT",
  "kind": "ROOT",
  "children": [
    {
      "id": "D30",
      "kind": "DEPARTMENT",
      "parent_id": "ROOT",
      "children": [
        {
          "id": "T31",
          "kind": "TEAM",
          "parent_id": "D30",
          "children": [
            {"id": "U101", "kind": "UNIT", "parent_id": "T31"}
          ]
        }
      ]
    },
    {
      "id": "D40",
      "kind": "DEPARTMENT",
      "parent_id": "ROOT",
      "children": [
        {"id": "T41", "kind": "TEAM", "parent_id": "D40"}
      ]
    }
  ]
}
$json$::jsonb);
~~~

**Trường `parent_tenant` vắng mặt** nghĩa là quan hệ cùng tenant trong hợp đồng fixture. **Trường có giá trị `"B"`** trên A/T23 phải được giữ nguyên để phát hiện cross-tenant; không “sửa” nó bằng cách bỏ trường hoặc tự gán về A.

Trong production, nếu `parent_tenant` được truyền nhưng NULL/blank, phải xác định đó là **MISSING_PARENT_NAMESPACE** hay có quyền dùng mặc định; không nên lạm dụng `COALESCE` khi một giá trị không hợp lệ có thể bị che. Fixture chỉ sử dụng **vắng mặt** hoặc **chuỗi tenant hợp lệ**.

### 5.3. Flatten tất cả node occurrences

Truy vấn đệ quy đi theo **cấu trúc `children`**, lưu lại:

- Vị trí JSON và depth.
- Structural parent ID/path do document chứa.
- Declared parent ID/tenant từ payload.
- Raw JSON node để điều tra schema.
- Cờ `invalid_children_shape` nếu `children` hiện diện nhưng không phải array.

~~~sql
CREATE TEMP VIEW hierarchy_nodes AS
WITH RECURSIVE walk AS (
    SELECT
        d.tenant_id,
        d.snapshot_id,
        d.document AS node,
        '$'::text AS json_path,
        0 AS depth,
        NULL::text AS structural_parent_id,
        NULL::text AS structural_parent_path
    FROM hierarchy_documents d
    WHERE d.snapshot_id = 'snapshot-001'

    UNION ALL

    SELECT
        w.tenant_id,
        w.snapshot_id,
        c.child AS node,
        w.json_path || '/children/' || (c.pos - 1)::text,
        w.depth + 1,
        NULLIF(BTRIM(w.node->>'id'), ''),
        w.json_path
    FROM walk w
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(w.node->'children') = 'array'
                THEN w.node->'children'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS c(child, pos)
    WHERE w.depth < 32
)
SELECT
    w.tenant_id,
    w.snapshot_id,
    w.json_path,
    w.depth,
    NULLIF(BTRIM(w.node->>'id'), '') AS node_id,
    w.node->>'kind' AS node_kind,
    NULLIF(BTRIM(w.node->>'parent_id'), '')
        AS declared_parent_id,
    COALESCE(
        NULLIF(BTRIM(w.node->>'parent_tenant'), ''),
        w.tenant_id
    ) AS declared_parent_tenant,
    w.structural_parent_id,
    w.structural_parent_path,
    w.node,
    (
        w.node ? 'children'
        AND jsonb_typeof(w.node->'children') <> 'array'
    ) AS invalid_children_shape
FROM walk w;
~~~

**Tính nhất quán của path:** PostgreSQL `WITH ORDINALITY` đếm phần tử từ 1, trong khi JSON array index tính từ 0; vì vậy truy vấn dùng `c.pos - 1` để viết path dễ hiểu.

**Giới hạn an toàn:** `WHERE depth<32` chỉ là giới hạn của demo; nó **có thể cắt mất descendants** nếu dữ liệu quá sâu. Không được im lặng chấp nhận số node sau flatten nếu có node ở depth 32 còn children. Bước preflight bên dưới bắt buộc BLOCK khi gặp trường hợp này.

### 5.4. Preflight shape, depth và identity

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS physical_nodes,
    COUNT(*) FILTER (WHERE depth = 0) AS roots,
    COUNT(*) FILTER (WHERE depth > 0)
        AS structural_edges,
    COUNT(DISTINCT node_id) AS distinct_node_ids,
    MAX(depth) AS maximum_depth,
    COUNT(*) FILTER (
        WHERE jsonb_typeof(node) <> 'object'
           OR node_id IS NULL
           OR node_kind IS NULL
           OR node_kind NOT IN ('ROOT','DEPARTMENT','TEAM','UNIT')
           OR invalid_children_shape
    ) AS invalid_node_shape
FROM hierarchy_nodes
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

Kết quả dự kiến:

| Tenant | Physical nodes | Roots | Structural edges | Distinct IDs | Max depth | Invalid shape |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | **14** | 1 | 13 | **13** | 3 | 0 |
| **B** | **6** | 1 | 5 | **6** | 3 | 0 |
| **Tổng** | **20** | **2** | **18** | **19 theo tenant** | 3 | 0 |

**Không cộng `COUNT(DISTINCT node_id)` các tenant rồi gọi đó là số ID globally distinct**. Giá trị **19** trong bảng là tổng **distinct tenant-scoped keys**, còn ID string `ROOT` và `U101` được phép trùng qua tenant.

Kiểm tra cắt độ sâu và sai shape bằng một truy vấn khác:

~~~sql
SELECT
    tenant_id, json_path, node_id, depth,
    CASE
        WHEN invalid_children_shape
            THEN 'INVALID_CHILDREN_SHAPE'
        WHEN jsonb_typeof(node) <> 'object'
            THEN 'NODE_NOT_OBJECT'
        WHEN depth = 32
          AND CASE
              WHEN jsonb_typeof(node->'children') = 'array'
                  THEN jsonb_array_length(node->'children')
              ELSE 0
          END > 0
            THEN 'MAX_DEPTH_EXCEEDED'
        ELSE 'SHAPE_OK'
    END AS shape_gate
FROM hierarchy_nodes
WHERE invalid_children_shape
   OR jsonb_typeof(node) <> 'object'
   OR (
       depth = 32
       AND CASE
           WHEN jsonb_typeof(node->'children') = 'array'
               THEN jsonb_array_length(node->'children')
           ELSE 0
       END > 0
   )
ORDER BY tenant_id, json_path;
~~~

Fixture trả **0 dòng**. Với production, một hàng ở đây phải **BLOCK**, không để mất descendants trong downstream mà không có finding.

**Một kiểm tra `COUNT(root)=1` chỉ áp ở cấp tenant được giao.** Toàn dataset có hai roots là hợp lệ. Nếu hệ thống thực sự hỗ trợ forest nhiều roots trên mỗi tenant, thay rule bằng expected root count/IDs theo manifest.

## 6. Phát hiện duplicate đúng phạm vi

### 6.1. Logical ID trùng trong cùng tenant

~~~sql
CREATE TEMP VIEW duplicate_tenant_ids AS
SELECT
    tenant_id, node_id,
    COUNT(*) AS physical_occurrences,
    STRING_AGG(json_path, ', ' ORDER BY json_path)
        AS physical_paths
FROM hierarchy_nodes
GROUP BY tenant_id, node_id
HAVING COUNT(*) > 1;

SELECT *
FROM duplicate_tenant_ids
ORDER BY tenant_id, node_id;
~~~

Kết quả **một duplicate group**:

- Tenant **A**, logical ID **U103**.
- **2 physical occurrences** tại hai positions khác nhau dưới T12.

Không có lỗi `ROOT` trùng qua A/B vì key là `(tenant,node_id)`. Nếu business ID chỉ unique theo `(tenant,parent,id)` thay vì tenant-wide, phải đổi phép kiểm tra tenant-wide chứ không dùng sai rule để chặn cấu trúc hợp lệ.

### 6.2. Sibling IDs trùng dưới cùng physical parent

~~~sql
CREATE TEMP VIEW duplicate_sibling_ids AS
SELECT
    tenant_id,
    structural_parent_path,
    node_id,
    COUNT(*) AS physical_occurrences,
    STRING_AGG(json_path, ', ' ORDER BY json_path)
        AS physical_paths
FROM hierarchy_nodes
WHERE depth > 0
GROUP BY
    tenant_id, structural_parent_path, node_id
HAVING COUNT(*) > 1;

SELECT *
FROM duplicate_sibling_ids
ORDER BY tenant_id, structural_parent_path, node_id;
~~~

Kết quả: cũng **một duplicate group U103** dưới path của T12, với **2 occurrences**. Đây là **hai rule findings trên hai physical nodes giống nhau**, không phải “4 nodes bị duplicate”.

### 6.3. Vì sao không dedupe ngay?

Nếu tự giữ occurrence đầu của U103 bằng `ROW_NUMBER()=1` và xóa occurrence sau:

- Tỷ lệ unique nhìn có vẻ cải thiện, nhưng **nguồn vẫn chứa 2 bản**.
- Một bản có thể là child hợp lệ nhưng bị serializer ghi sai ID.
- Physical path/ordinal có thể đổi giữa các phiên bản, khiến “bản đầu” không ổn định.
- Nếu parent đang dùng danh sách hai occurrences, việc xóa có thể làm sai **completeness**.

**Quarantine cả xung đột với provenance**, yêu cầu người sở hữu nguồn xác định liệu đây là exact retry, duplicate thực, hay hai thực thể cần hai ID khác nhau. Không biến `SELECT DISTINCT` thành “sửa lỗi” mặc định.

## 7. Đối chiếu declared parent với structural parent

### 7.1. Parent resolution có ba kết quả: 0, 1 hoặc nhiều match

Không trực tiếp `JOIN` node vào bảng cha rồi giả định mỗi declared parent có đúng một hàng. Một ID parent bị trùng có thể làm **fanout** số child và nhân các metric. Tính `match_count` trước.

~~~sql
CREATE TEMP VIEW declared_parent_checks AS
SELECT
    n.tenant_id,
    n.json_path,
    n.node_id,
    n.node_kind,
    n.depth,
    n.structural_parent_id,
    n.structural_parent_path,
    n.declared_parent_id,
    n.declared_parent_tenant,
    resolution.parent_matches,
    resolution.parent_kind,
    CASE
        WHEN n.depth = 0
         AND n.declared_parent_id IS NULL
            THEN 'ROOT_OK'
        WHEN n.depth = 0
            THEN 'ROOT_HAS_PARENT'
        WHEN n.node_id IS NULL
            THEN 'MISSING_NODE_ID'
        WHEN n.declared_parent_id IS NULL
            THEN 'MISSING_DECLARED_PARENT'
        WHEN n.declared_parent_tenant <> n.tenant_id
            THEN 'CROSS_TENANT_PARENT'
        WHEN n.declared_parent_id = n.node_id
            THEN 'SELF_PARENT'
        WHEN resolution.parent_matches = 0
            THEN 'PARENT_NOT_FOUND'
        WHEN resolution.parent_matches > 1
            THEN 'AMBIGUOUS_PARENT'
        WHEN n.declared_parent_id
             IS DISTINCT FROM n.structural_parent_id
            THEN 'PARENT_MISMATCH'
        WHEN (
              n.node_kind = 'DEPARTMENT'
              AND resolution.parent_kind = 'ROOT'
             )
          OR (
              n.node_kind = 'TEAM'
              AND resolution.parent_kind = 'DEPARTMENT'
             )
          OR (
              n.node_kind = 'UNIT'
              AND resolution.parent_kind = 'TEAM'
             )
            THEN 'PARENT_OK'
        ELSE 'DISALLOWED_PARENT_KIND'
    END AS parent_status
FROM hierarchy_nodes n
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS parent_matches,
        MAX(p.node_kind) AS parent_kind
    FROM hierarchy_nodes p
    WHERE p.tenant_id = n.tenant_id
      AND p.node_id = n.declared_parent_id
) resolution;
~~~

Kết quả của `parent_status` là **một trạng thái chính** cho mỗi physical node. Các lỗi đồng thời về **parent kind**, **duplicate** và **cycle** sẽ được báo ở các truy vấn tiếp theo.

### 7.2. Tổng kết parent-status

~~~sql
SELECT
    parent_status,
    COUNT(*) AS physical_nodes
FROM declared_parent_checks
GROUP BY parent_status
ORDER BY parent_status;

SELECT
    tenant_id, json_path, node_id, node_kind,
    structural_parent_id, declared_parent_tenant,
    declared_parent_id, parent_matches, parent_kind,
    parent_status
FROM declared_parent_checks
WHERE parent_status NOT IN ('ROOT_OK','PARENT_OK')
ORDER BY tenant_id, json_path;
~~~

Kết quả:

| Parent status | Occurrences | Ví dụ |
| --- | ---: | --- |
| **ROOT_OK** | **2** | Root A, root B. |
| **PARENT_OK** | **13** | Cha khai báo khớp vị trí và loại. |
| **PARENT_MISMATCH** | **2** | A/T21 và A/T22. |
| **CROSS_TENANT_PARENT** | **1** | A/T23 trỏ `B/ROOT`. |
| **PARENT_NOT_FOUND** | **1** | A/T24 trỏ D99. |
| **SELF_PARENT** | **1** | A/T25 trỏ chính T25. |
| **Tổng** | **20** | Mỗi occurrence có một trạng thái chính. |

Điểm tinh tế:

- Hai occurrences **U103** vẫn được phân loại `PARENT_OK` vì khai đúng cha T12, **nhưng trùng logical ID**. Bởi vậy **parent-status PASS không thay duplicate-status PASS**.
- T21/T22 khai parent là nhau, và cả hai parent IDs **tồn tại trong cùng tenant**. Vì vậy không thể chỉ kiểm tra `FOREIGN KEY` hoặc `EXISTS` là đủ.
- T23 trỏ B/ROOT. ID `ROOT` cũng tồn tại trong tenant A, nhưng không được lờ trường `parent_tenant=B` rồi coi là tham chiếu hợp lệ.
- Root có thể có cùng raw string ID trong tenant khác mà không vi phạm rule định danh của bài.

### 7.3. Kiểm tra cặp loại cha–con riêng, không che lỗi thứ hai

~~~sql
SELECT
    n.tenant_id,
    n.node_id AS child_id,
    n.node_kind AS child_kind,
    n.declared_parent_id AS parent_id,
    p.node_kind AS parent_kind,
    'DISALLOWED_PARENT_KIND' AS finding
FROM hierarchy_nodes n
JOIN hierarchy_nodes p
  ON p.tenant_id = n.tenant_id
 AND p.node_id = n.declared_parent_id
WHERE n.depth > 0
  AND n.declared_parent_tenant = n.tenant_id
  AND NOT (
      (n.node_kind = 'DEPARTMENT' AND p.node_kind = 'ROOT')
   OR (n.node_kind = 'TEAM' AND p.node_kind = 'DEPARTMENT')
   OR (n.node_kind = 'UNIT' AND p.node_kind = 'TEAM')
  )
ORDER BY n.tenant_id, n.node_id;
~~~

Kết quả **3 hàng**: T21, T22 và T25 có parent kind **TEAM** dù bản thân cũng là TEAM; trong hợp đồng cần parent **DEPARTMENT**.

**Lưu ý:** truy vấn này dùng inner join nên **không báo thiếu parent** hoặc cross-tenant; hai trường hợp đã được kiểm tra riêng. Trong production, nếu parent ID resolve nhiều occurrences, hãy **BLOCK AMBIGUOUS_PARENT** trước khi dùng loại cha, tránh join fanout và số finding không ổn định.

## 8. Phát hiện chu trình của đồ thị parent references

### 8.1. Chu trình khác duplicate

`T21→T22→T21` không có duplicate ID: cả T21 và T22 đều unique. Các phép kiểm tra:

- `COUNT(DISTINCT node_id)`: không phát hiện chu trình.
- `EXISTS(parent)`: cả hai cha đều tồn tại.
- `parent_id <> node_id`: cả T21 và T22 đều qua.
- **Graph cycle detection** mới phát hiện.

`T25→T25` là **self-loop** dễ nhận ra hơn, nhưng cũng nên nằm trong cycle gate để bảo vệ trường hợp các rule bỏ sót.

### 8.2. Loại bỏ ID mơ hồ trước khi đi theo cạnh

Để tránh đi theo parent ID có nhiều occurrences, chỉ dựng graph từ **tenant-scoped IDs unique**. Khi có duplicates, **không suy đoán cạnh nào đúng**; báo duplicate và chặn publication.

~~~sql
CREATE TEMP VIEW declared_parent_cycle_starts AS
WITH RECURSIVE
unique_nodes AS (
    SELECT tenant_id, node_id
    FROM hierarchy_nodes
    WHERE node_id IS NOT NULL
    GROUP BY tenant_id, node_id
    HAVING COUNT(*) = 1
),
edges AS (
    SELECT
        n.tenant_id,
        n.node_id AS child_id,
        n.declared_parent_id AS parent_id
    FROM hierarchy_nodes n
    JOIN unique_nodes child_key
      ON child_key.tenant_id = n.tenant_id
     AND child_key.node_id = n.node_id
    JOIN unique_nodes parent_key
      ON parent_key.tenant_id = n.tenant_id
     AND parent_key.node_id = n.declared_parent_id
    WHERE n.depth > 0
      AND n.declared_parent_tenant = n.tenant_id
),
walk AS (
    SELECT
        e.tenant_id,
        e.child_id AS start_id,
        e.child_id AS current_id,
        e.parent_id AS next_id,
        ARRAY[e.child_id]::text[] AS visited,
        0 AS hops,
        FALSE AS cycle_found
    FROM edges e

    UNION ALL

    SELECT
        w.tenant_id,
        w.start_id,
        e.child_id,
        e.parent_id,
        w.visited || e.child_id,
        w.hops + 1,
        e.child_id = ANY(w.visited)
    FROM walk w
    JOIN edges e
      ON e.tenant_id = w.tenant_id
     AND e.child_id = w.next_id
    WHERE NOT w.cycle_found
      AND w.hops < 32
)
SELECT DISTINCT tenant_id, start_id
FROM walk
WHERE cycle_found;

SELECT *
FROM declared_parent_cycle_starts
ORDER BY tenant_id, start_id;
~~~

Fixture cho:

| Tenant | Start ID nằm trong chu trình |
| --- | --- |
| A | **T21** |
| A | **T22** |
| A | **T25** |

Đồ thị khai báo có **hai cycles**: T21↔T22 và T25↔T25, với **3 node IDs** tham gia. Cột `start_id` phản ánh **điểm bắt đầu traversal phát hiện cycle**. Trong dữ liệu tổng quát, một node ở phía trước đường dẫn có thể đi **vào** cycle mà không phải là **thành viên** cycle; muốn liệt kê chính xác tất cả thành viên nên dùng thuật toán **DFS color/state, strongly connected components** hoặc thu phần path giữa hai lần gặp ID. Fixture không có nhánh dẫn vào các cycles nên ba start IDs ở đây đúng là ba thành viên.

**Cảnh báo giới hạn:** `hops < 32` giúp demo hữu hạn, nhưng không chứng minh đồ thị lớn không có chu trình nếu một đường tham chiếu dài hơn giới hạn. Production phải **BLOCK/HOLD khi vượt traversal budget** hoặc dùng cơ chế truy vấn cycle chuẩn (ví dụ `CYCLE` trong PostgreSQL 14+) và kiểm tra mọi thành phần. Không được gắn PASS nếu chỉ vì bộ phát hiện tự cắt đường đi.

### 8.3. Vì sao chống cycle cần xét version?

Một quan hệ từng đúng ở tháng trước có thể đã chuyển cha trong snapshot mới. Nếu kiểm tra parent từ thời điểm hiện tại nhưng child từ phiên bản trước, thuật toán có thể báo cycle giả hoặc bỏ cycle thực. Để tái lập kết quả:

- Đọc **cùng hierarchy_snapshot_id** cho cả child và parent.
- Hoặc resolve theo **effective_at** và interval không chồng lấn.
- Bảo vệ update/reparent bằng expected revision.
- Không join event cũ vào parent bảng hiện tại nếu hợp đồng yêu cầu lịch sử.
- Lưu finding với **rule/reference version**.

## 9. Gộp findings mà không đếm một node lỗi nhiều lần

### 9.1. Một node có thể vi phạm nhiều rule

T21 vi phạm:

- `PARENT_MISMATCH`: nằm dưới D20 nhưng khai T22.
- `DISALLOWED_PARENT_KIND`: TEAM khai cha TEAM.
- `DECLARED_PARENT_CYCLE`: T21↔T22.

T25 vi phạm:

- `SELF_PARENT`.
- `DISALLOWED_PARENT_KIND`.
- `DECLARED_PARENT_CYCLE`.

Hai U103 mỗi occurrence vi phạm:

- `DUPLICATE_TENANT_ID`.
- `DUPLICATE_SIBLING_ID`.

Các findings cần được lưu như nhiều hàng `(snapshot_id, tenant_id, json_path, rule_id, severity, evidence, rule_version)`. **Số findings không phải số node lỗi**.

### 9.2. Tạo view findings chính từ các rule trong fixture

~~~sql
CREATE TEMP VIEW hierarchy_findings AS

-- Logical IDs duplicated within a tenant.
SELECT
    n.tenant_id, n.json_path, n.node_id,
    'DUPLICATE_TENANT_ID'::text AS rule_id
FROM hierarchy_nodes n
JOIN duplicate_tenant_ids d
  ON d.tenant_id = n.tenant_id
 AND d.node_id = n.node_id

UNION ALL

-- Same ID appears twice under one physical parent.
SELECT
    n.tenant_id, n.json_path, n.node_id,
    'DUPLICATE_SIBLING_ID'::text AS rule_id
FROM hierarchy_nodes n
JOIN duplicate_sibling_ids d
  ON d.tenant_id = n.tenant_id
 AND d.structural_parent_path = n.structural_parent_path
 AND d.node_id = n.node_id

UNION ALL

-- Primary declared-parent findings.
SELECT
    tenant_id, json_path, node_id, parent_status AS rule_id
FROM declared_parent_checks
WHERE parent_status NOT IN ('ROOT_OK','PARENT_OK')

UNION ALL

-- Cycle findings from uniquely resolved parent references.
SELECT
    n.tenant_id, n.json_path, n.node_id,
    'DECLARED_PARENT_CYCLE'::text AS rule_id
FROM hierarchy_nodes n
JOIN declared_parent_cycle_starts c
  ON c.tenant_id = n.tenant_id
 AND c.start_id = n.node_id

UNION ALL

-- Type violations, including those masked by primary parent status.
SELECT
    n.tenant_id, n.json_path, n.node_id,
    'DISALLOWED_PARENT_KIND'::text AS rule_id
FROM hierarchy_nodes n
JOIN hierarchy_nodes p
  ON p.tenant_id = n.tenant_id
 AND p.node_id = n.declared_parent_id
WHERE n.depth > 0
  AND n.declared_parent_tenant = n.tenant_id
  AND NOT (
      (n.node_kind = 'DEPARTMENT' AND p.node_kind = 'ROOT')
   OR (n.node_kind = 'TEAM' AND p.node_kind = 'DEPARTMENT')
   OR (n.node_kind = 'UNIT' AND p.node_kind = 'TEAM')
  );
~~~

View minh họa này tập trung vào **năm nhóm rule** có lỗi trong fixture. Production cần hợp nhất cả **schema/ID/shape/depth/time/reference ambiguity findings** và normalize reason codes/owner.

~~~sql
SELECT
    rule_id,
    COUNT(*) AS finding_occurrences,
    COUNT(DISTINCT (tenant_id,json_path))
        AS impacted_physical_nodes
FROM hierarchy_findings
GROUP BY rule_id
ORDER BY rule_id;

SELECT
    COUNT(*) AS finding_occurrences,
    COUNT(DISTINCT (tenant_id,json_path))
        AS distinct_impacted_nodes
FROM hierarchy_findings;
~~~

Kết quả chính:

| Rule | Finding occurrences |
| --- | ---: |
| `DUPLICATE_TENANT_ID` | **2** |
| `DUPLICATE_SIBLING_ID` | **2** |
| `PARENT_MISMATCH` | **2** |
| `CROSS_TENANT_PARENT` | **1** |
| `PARENT_NOT_FOUND` | **1** |
| `SELF_PARENT` | **1** |
| `DECLARED_PARENT_CYCLE` | **3** |
| `DISALLOWED_PARENT_KIND` | **3** |
| **Tổng findings** | **15** |
| **Distinct impacted physical nodes** | **7** |

**Tỷ lệ affected nodes** theo fixture: \(7/20=35\%\). **Tỷ lệ duplicate** không được tính `4/20` từ hai rule duplicates, vì cùng hai U103 bị hai rule khác nhau bắt. Nếu cần duplicate-occurrence rate cho rule tenant-scoped, dùng `2/20=10\%`; nếu cần duplicate **excess count**, một nhóm U103 có **1 occurrence dư so với logical key kỳ vọng**. Tên metric và mẫu số phải rõ.

**Tất cả 20 physical nodes vẫn phải có lineage**. Bảy node có findings không được xóa khỏi audit để biến tỷ lệ sạch thành 100%. Trong mô hình công bố nguyên một hierarchy, **cả snapshot A bị BLOCK** cho tới khi sửa hoặc có policy phê duyệt phạm vi partial subtree.

## 10. Kiểm tra đầy đủ node và edges với nguồn độc lập

### 10.1. Tách source evidence khỏi target profile

Giả sử nguồn có manifest versioned:

| Tenant | Source expected physical nodes | Source expected roots |
| --- | ---: | ---: |
| A | **14** | 1 |
| B | **6** | 1 |

Manifest là dữ liệu đến từ **nguồn đã chốt**, không phải tự tính từ flattened output. Sau flatten:

\[
N_\mathrm{physical}=20,\qquad
N_\mathrm{roots}=2,\qquad
N_\mathrm{structEdges}=18.
\]

Phương trình \(N_\mathrm{edges}=N_\mathrm{nodes}-N_\mathrm{roots}\) đúng vì mỗi non-root occurrence có một physical parent trong JSON tree; **không đủ để xác nhận mọi declared parent reference đúng**.

### 10.2. View manifest giả định của fixture

~~~sql
CREATE TEMP TABLE hierarchy_manifests (
    tenant_id text NOT NULL,
    snapshot_id text NOT NULL,
    expected_physical_nodes bigint NOT NULL
        CHECK (expected_physical_nodes >= 0),
    expected_roots bigint NOT NULL
        CHECK (expected_roots >= 0),
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id,snapshot_id)
);

INSERT INTO hierarchy_manifests VALUES
    ('A','snapshot-001',14,1,
     TIMESTAMPTZ '2026-12-10 08:00+07'),
    ('B','snapshot-001',6,1,
     TIMESTAMPTZ '2026-12-10 08:00+07');

WITH actual AS (
    SELECT
        tenant_id, snapshot_id,
        COUNT(*) AS actual_nodes,
        COUNT(*) FILTER (WHERE depth = 0) AS actual_roots
    FROM hierarchy_nodes
    GROUP BY tenant_id,snapshot_id
)
SELECT
    m.tenant_id,
    m.expected_physical_nodes,
    COALESCE(a.actual_nodes,0) AS actual_nodes,
    m.expected_roots,
    COALESCE(a.actual_roots,0) AS actual_roots,
    CASE
        WHEN m.finalized_at >
             TIMESTAMPTZ '2026-12-10 09:00+07'
            THEN 'MANIFEST_NOT_FINAL'
        WHEN m.expected_physical_nodes
                <> COALESCE(a.actual_nodes,0)
          OR m.expected_roots
                <> COALESCE(a.actual_roots,0)
            THEN 'SOURCE_COUNT_GAP'
        ELSE 'SOURCE_COUNTS_RECONCILED'
    END AS manifest_gate
FROM hierarchy_manifests m
LEFT JOIN actual a
  ON a.tenant_id = m.tenant_id
 AND a.snapshot_id = m.snapshot_id
WHERE m.snapshot_id = 'snapshot-001'
ORDER BY m.tenant_id;
~~~

Hai tenant đạt **SOURCE_COUNTS_RECONCILED**, nhưng snapshot A vẫn có 15 findings trên 7 nodes. **Completeness/count reconciliation PASS không chứng minh uniqueness hoặc reference integrity PASS.**

**Giới hạn của ví dụ manifest:** phải kiểm tra bên ngoài truy vấn trên rằng mọi **tenant/partition bắt buộc** đều có manifest, và không có document ngoài manifest. Production còn cần **source IDs/edge set, checksums, source order/version, as-of và ACL**; chỉ count và roots có thể che thiếu một node và thừa node khác.

### 10.3. Kiểm tra subset và descendant impact

Khi một parent bị sai identity hoặc đổi cha:

- Những descendants nằm dưới nó **có thể bị ảnh hưởng bởi đường phân cấp**, ngay cả khi chính ID/parent fields của descendants trông hợp lệ.
- Phép tổng hợp theo ancestor (doanh thu phòng ban, quota, quyền truy cập) có thể phân bổ sai toàn bộ subtree.
- Nếu consumer sử dụng path làm security scope, cross-tenant/missing-parent phải được ưu tiên **BLOCK**.
- Không đếm chỉ node T21 như toàn bộ blast radius nếu T21 có hàng nghìn descendants ở production.

Có thể dùng **recursive descendant traversal** từ các bad parent keys và lưu `impacted_subtree_key_count` riêng. Đừng cộng trực tiếp số descendants của nhiều bad parents vì các subtrees có thể chồng nhau.

## 11. Java 17+: kiểm tra cây lồng nhau và declared graph

Ví dụ Java sau dùng **thư viện chuẩn**. Để tách phần đọc JSON khỏi thuật toán, dữ liệu đã được ánh xạ thành các `Node`; production có thể dùng parser JSON do hệ thống lựa chọn, sau đó kiểm tra **mà không bỏ qua node lỗi**.

Mục tiêu Java:

- Flatten thành 20 **occurrences** có physical path riêng.
- Tạo index theo **(tenant, logical ID)**.
- Phát hiện **hai occurrences U103** ở tenant A.
- Kiểm tra declared parent so với structural parent và phạm vi tenant.
- Phát hiện **3 cycle members** qua graph của các unique references.
- Báo finding độc lập, không tự sửa ID/parent.
- Không gọi PASS chỉ vì JSON đã parse hoặc vì số nodes khớp manifest.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class HierarchicalIdentityAndRelationGate {

    record Node(
        String id,
        String kind,
        String parentId,
        String parentTenant,
        List<Node> children
    ) {}

    record Document(String tenant, Node root) {}

    record Key(String tenant, String id) {}

    record SiblingKey(
        String tenant, String parentPath, String id
    ) {}

    record Occurrence(
        String tenant,
        String path,
        String id,
        String kind,
        String structuralParentId,
        String structuralParentPath,
        String declaredParentId,
        String declaredParentTenant,
        int depth
    ) {
        Key key() { return new Key(tenant,id); }
        SiblingKey siblingKey() {
            return new SiblingKey(tenant,structuralParentPath,id);
        }
    }

    record Finding(
        String rule, String tenant, String path, String id
    ) {}

    record Report(
        int physicalNodes,
        int tenantScopedDistinctIds,
        int structuralEdges,
        int duplicateIdOccurrences,
        int duplicateSiblingOccurrences,
        int parentIssues,
        int cycleMembers,
        int distinctAffectedNodes,
        List<Finding> findings
    ) {
        boolean strictPublishAllowed() {
            return findings.isEmpty();
        }
    }

    static Node n(
        String id, String kind,
        String parentId, String parentTenant,
        Node... children
    ) {
        return new Node(
            id,kind,parentId,parentTenant,List.of(children)
        );
    }

    static void flatten(
        String tenant, Node node, String path,
        String structuralParentId, String structuralParentPath,
        int depth, List<Occurrence> output
    ) {
        if (node == null || depth > 32) {
            throw new IllegalArgumentException(
                "INVALID_NODE_OR_DEPTH_EXCEEDED"
            );
        }
        String declaredTenant =
            node.parentTenant() == null ? tenant : node.parentTenant();

        output.add(new Occurrence(
            tenant,path,node.id(),node.kind(),
            structuralParentId,structuralParentPath,
            node.parentId(),declaredTenant,depth
        ));

        if (node.children() == null) {
            throw new IllegalArgumentException(
                "CHILDREN_LIST_MISSING_FROM_PARSED_MODEL"
            );
        }
        for (int i = 0; i < node.children().size(); i++) {
            flatten(
                tenant,node.children().get(i),
                path + "/children/" + i,
                node.id(),path,depth + 1,output
            );
        }
    }

    static boolean allowedKinds(String child, String parent) {
        return ("DEPARTMENT".equals(child)
                    && "ROOT".equals(parent))
            || ("TEAM".equals(child)
                    && "DEPARTMENT".equals(parent))
            || ("UNIT".equals(child)
                    && "TEAM".equals(parent));
    }

    static String parentStatus(
        Occurrence n,
        Map<Key,List<Occurrence>> byId
    ) {
        if (n.depth() == 0) {
            return n.declaredParentId() == null
                ? "ROOT_OK" : "ROOT_HAS_PARENT";
        }
        if (n.id() == null || n.id().isBlank()) {
            return "MISSING_NODE_ID";
        }
        if (n.declaredParentId() == null
                || n.declaredParentId().isBlank()) {
            return "MISSING_DECLARED_PARENT";
        }
        if (!n.tenant().equals(n.declaredParentTenant())) {
            return "CROSS_TENANT_PARENT";
        }
        if (n.id().equals(n.declaredParentId())) {
            return "SELF_PARENT";
        }
        List<Occurrence> parents = byId.getOrDefault(
            new Key(n.tenant(),n.declaredParentId()),List.of()
        );
        if (parents.isEmpty()) return "PARENT_NOT_FOUND";
        if (parents.size() > 1) return "AMBIGUOUS_PARENT";
        if (!Objects.equals(
                n.declaredParentId(),n.structuralParentId()
            )) {
            return "PARENT_MISMATCH";
        }
        return allowedKinds(n.kind(),parents.get(0).kind())
            ? "PARENT_OK" : "DISALLOWED_PARENT_KIND";
    }

    static Set<Key> detectCycleMembers(
        Map<Key,Key> nextParent,
        List<Finding> findings
    ) {
        Set<Key> members = new LinkedHashSet<>();

        for (Key start : nextParent.keySet()) {
            Map<Key,Integer> seenAt = new LinkedHashMap<>();
            Key current = start;

            while (current != null
                    && nextParent.containsKey(current)
                    && !seenAt.containsKey(current)
                    && seenAt.size() < 64) {
                seenAt.put(current,seenAt.size());
                current = nextParent.get(current);
            }

            if (current != null && seenAt.containsKey(current)) {
                int cycleBeginsAt = seenAt.get(current);
                for (Map.Entry<Key,Integer> step : seenAt.entrySet()) {
                    if (step.getValue() >= cycleBeginsAt) {
                        members.add(step.getKey());
                    }
                }
            } else if (current != null
                    && nextParent.containsKey(current)
                    && seenAt.size() >= 64) {
                findings.add(new Finding(
                    "GRAPH_TRAVERSAL_LIMIT",
                    start.tenant(),"GRAPH",start.id()
                ));
            }
        }
        return members;
    }

    static Report validate(List<Document> documents) {
        List<Occurrence> occurrences = new ArrayList<>();
        for (Document doc : documents) {
            flatten(
                doc.tenant(),doc.root(),"$",
                null,null,0,occurrences
            );
        }

        Map<Key,List<Occurrence>> byId = new HashMap<>();
        Map<SiblingKey,List<Occurrence>> siblings =
            new HashMap<>();

        for (Occurrence n : occurrences) {
            byId.computeIfAbsent(
                n.key(),k -> new ArrayList<>()
            ).add(n);
            if (n.depth() > 0) {
                siblings.computeIfAbsent(
                    n.siblingKey(),k -> new ArrayList<>()
                ).add(n);
            }
        }

        List<Finding> findings = new ArrayList<>();
        int dupIds = 0;
        int dupSiblings = 0;
        int parentIssues = 0;

        for (Occurrence n : occurrences) {
            if (n.id() == null || n.id().isBlank()
                    || n.kind() == null || n.kind().isBlank()) {
                findings.add(new Finding(
                    "INVALID_NODE_ID_OR_KIND",
                    n.tenant(),n.path(),n.id()
                ));
            }
            if (byId.get(n.key()).size() > 1) {
                dupIds++;
                findings.add(new Finding(
                    "DUPLICATE_TENANT_ID",
                    n.tenant(),n.path(),n.id()
                ));
            }
            if (n.depth() > 0
                    && siblings.get(n.siblingKey()).size() > 1) {
                dupSiblings++;
                findings.add(new Finding(
                    "DUPLICATE_SIBLING_ID",
                    n.tenant(),n.path(),n.id()
                ));
            }

            String status = parentStatus(n,byId);
            if (!status.equals("PARENT_OK")
                    && !status.equals("ROOT_OK")) {
                parentIssues++;
                findings.add(new Finding(
                    status,n.tenant(),n.path(),n.id()
                ));
            }
        }

        // Separate type finding even when a parent mismatch already exists.
        for (Occurrence n : occurrences) {
            if (n.depth() == 0
                    || !n.tenant().equals(
                        n.declaredParentTenant())) {
                continue;
            }
            List<Occurrence> parents = byId.getOrDefault(
                new Key(n.tenant(),n.declaredParentId()),
                List.of()
            );
            if (parents.size() == 1
                    && !allowedKinds(
                        n.kind(),parents.get(0).kind())) {
                findings.add(new Finding(
                    "DISALLOWED_PARENT_KIND",
                    n.tenant(),n.path(),n.id()
                ));
            }
        }

        Map<Key,Key> nextParent = new HashMap<>();
        for (Occurrence n : occurrences) {
            if (n.depth() == 0
                    || !n.tenant().equals(
                        n.declaredParentTenant())
                    || byId.get(n.key()).size() != 1) {
                continue;
            }
            Key parent = new Key(
                n.tenant(),n.declaredParentId()
            );
            if (byId.getOrDefault(parent,List.of()).size() == 1) {
                nextParent.put(n.key(),parent);
            }
        }

        Set<Key> cycleMembers =
            detectCycleMembers(nextParent,findings);
        for (Key key : cycleMembers) {
            Occurrence member = byId.get(key).get(0);
            findings.add(new Finding(
                "DECLARED_PARENT_CYCLE",
                key.tenant(),member.path(),key.id()
            ));
        }

        Set<String> affectedPhysicalPaths = new HashSet<>();
        for (Finding finding : findings) {
            if (!"GRAPH".equals(finding.path())) {
                affectedPhysicalPaths.add(
                    finding.tenant() + "|" + finding.path()
                );
            }
        }

        return new Report(
            occurrences.size(),
            byId.size(),
            occurrences.size() - documents.size(),
            dupIds,
            dupSiblings,
            parentIssues,
            cycleMembers.size(),
            affectedPhysicalPaths.size(),
            List.copyOf(findings)
        );
    }

    public static void main(String[] args) {
        Document tenantA = new Document(
            "A",
            n("ROOT","ROOT",null,null,
                n("D10","DEPARTMENT","ROOT",null,
                    n("T11","TEAM","D10",null,
                        n("U101","UNIT","T11",null),
                        n("U102","UNIT","T11",null)),
                    n("T12","TEAM","D10",null,
                        n("U103","UNIT","T12",null),
                        n("U103","UNIT","T12",null))),
                n("D20","DEPARTMENT","ROOT",null,
                    n("T21","TEAM","T22",null),
                    n("T22","TEAM","T21",null),
                    n("T23","TEAM","ROOT","B"),
                    n("T24","TEAM","D99",null),
                    n("T25","TEAM","T25",null)))
        );

        Document tenantB = new Document(
            "B",
            n("ROOT","ROOT",null,null,
                n("D30","DEPARTMENT","ROOT",null,
                    n("T31","TEAM","D30",null,
                        n("U101","UNIT","T31",null))),
                n("D40","DEPARTMENT","ROOT",null,
                    n("T41","TEAM","D40",null)))
        );

        Report report = validate(List.of(tenantA,tenantB));

        System.out.println("physicalNodes=" + report.physicalNodes());
        System.out.println("tenantScopedDistinct="
            + report.tenantScopedDistinctIds());
        System.out.println("structuralEdges="
            + report.structuralEdges());
        System.out.println("dupIdOccurrences="
            + report.duplicateIdOccurrences());
        System.out.println("dupSiblingOccurrences="
            + report.duplicateSiblingOccurrences());
        System.out.println("parentIssues="
            + report.parentIssues());
        System.out.println("cycleMembers="
            + report.cycleMembers());
        System.out.println("affectedNodes="
            + report.distinctAffectedNodes());
        System.out.println("strictPublishAllowed="
            + report.strictPublishAllowed());

        // Expected:
        // physicalNodes=20
        // tenantScopedDistinct=19
        // structuralEdges=18
        // dupIdOccurrences=2
        // dupSiblingOccurrences=2
        // parentIssues=5
        // cycleMembers=3
        // affectedNodes=7
        // strictPublishAllowed=false
    }
}
~~~

### 11.1. Giới hạn của Java mẫu

- Các `Document`/`Node` đã được dựng trong code; chưa có JSON parser, source manifest, schema registry hoặc quyền truy cập.
- `children=List.of()` cho node lá là biểu diễn sau parse; production cần kiểm tra nếu input chứa `children` sai kiểu, null, số hoặc object.
- Rule `tenant+id` unique là **hợp đồng của fixture**. Namespace khác có thể cần `source_system`, effective date hoặc hierarchy ID.
- `detectCycleMembers` trả đúng thành viên của chu trình trong một graph có **tối đa một declared parent/key**; giới hạn traversal 64 được báo finding, không tự PASS.
- Java không tự kiểm chứng dữ liệu nguồn **đầy đủ** hay có ID ngoài scope; cần source manifest/offset/identity checks.
- Bản mẫu không hỗ trợ DAG hợp lệ, SCD2, node aliases, di chuyển parent theo thời gian hoặc cross-tenant links được phê duyệt.
- Mọi `Finding` cần lưu ra hệ thống audit theo run/policy version; `System.out` chỉ để quan sát kết quả chạy thử.
- `strictPublishAllowed=false` là kết luận về fixture không đạt policy. Nó không nói rằng 13 nodes còn lại có thể tự động publish thành một hierarchy an toàn.
- Nếu sử dụng node ID nhạy cảm, log cần che/mã hóa hoặc lưu reference theo quyền, không phổ biến raw payload.

## 12. Quality gate: xử lý lỗi đúng cấp độ

### 12.1. Gate trước khi flatten

| Điều kiện | Hành động |
| --- | --- |
| Document không thuộc tenant/snapshot được phân quyền | **BLOCK** hoặc OUT_OF_SCOPE. |
| JSON không parse được hoặc root không phải object | **BLOCK**. |
| `children` có kiểu sai | **BLOCK**, không coi như empty. |
| Thiếu schema/source snapshot/manifest | **HOLD**, không tự suy từ target. |
| Depth vượt giới hạn, traversal bị cắt | **BLOCK**. |
| Null/blank ID và namespace không xác minh | **HOLD/BLOCK** theo rủi ro. |
| Source manifest không chốt | **HOLD**, chưa xác nhận completeness. |

### 12.2. Gate về định danh/quan hệ

| Điều kiện | Gate |
| --- | --- |
| Hai occurrences dùng cùng logical ID trong scope unique | **BLOCK**. |
| Cùng sibling parent có duplicate ID | **BLOCK**. |
| Declared parent thiếu hoặc resolve 0/>1 | **BLOCK/HOLD**. |
| Parent ref xuyên tenant không có quyền | **BLOCK**. |
| Declared parent không trùng structural parent | **BLOCK** cho tree policy. |
| Wrong parent kind hoặc illegal depth | **BLOCK**. |
| Self-loop hoặc multi-node cycle | **BLOCK**. |
| Parent history thiếu bằng chứng as-of | **HOLD**, không dùng current parent tùy tiện. |
| Nhiều parents được domain DAG cho phép | Chỉ PASS nếu **edge contract DAG**, unique edges và cycle rules đạt. |

### 12.3. Gate sau sửa chữa

Một correction run chỉ có thể PASS khi:

1. Source mới có **snapshot/version** được phê duyệt.
2. Số nodes/roots/structural edges đúng manifest, không mất dữ liệu.
3. Logical IDs không còn trùng trong scope.
4. Không còn references sai, cross-tenant hoặc cycles.
5. Kind pairs và temporal intervals đúng.
6. Key set và parent-edge set đối soát giữa source có thẩm quyền và target.
7. Những descendants bị ảnh hưởng được rebuild/revalidate.
8. Có audit cho ID remap/reparent và downstream references.
9. Các báo cáo/permissions phụ thuộc được xác minh trước publish.
10. Consumer nhận corrected hierarchy version, không bị thay đổi lặng lẽ.

Trong fixture hiện tại, **SOURCE_COUNTS_RECONCILED nhưng PUBLISH_BLOCK** vì có **15 findings trên 7 physical nodes**. “Sửa được một trường” chưa phải “toàn hierarchy đã an toàn”.

## 13. Sửa lỗi: không được tự động chọn một node đúng

### 13.1. Duplicate ID

Nếu hai U103 thực sự là cùng một node được gửi hai lần, có thể dedupe theo **source event/version** sau khi xác minh payload. Nếu đây là hai units độc lập, cần cấp **ID khác nhau** có thẩm quyền. Chỉ **xóa một occurrence** mà không đối soát số units kỳ vọng có thể gây mất dữ liệu.

Cần lưu:

- Node occurrence paths trước/sau.
- Source event IDs và payload hash.
- Business owner/approval.
- ID mapping và phiên bản.
- Descendant/reference impact.
- Quality result trước và sau sửa.

### 13.2. Declared parent mismatch

T21 nằm trong JSON dưới D20 nhưng khai parent_id T22. Không tự động chọn D20 làm đúng:

- Nếu source containment đúng thì phải sửa parent_id.
- Nếu parent_id đúng (và được phép theo domain) thì có thể phải **di chuyển node** trong hierarchy.
- Nhưng trong fixture T21/T22 tạo cycle và parent kind TEAM→TEAM, nên **đơn thuần di chuyển** cũng chưa đủ.

Cần xác định canonical relationship từ nguồn nghiệp vụ và phê duyệt correction.

### 13.3. Missing parent

T24→D99 có thể do:

- Parent D99 chưa đến hoặc bị bỏ trong source snapshot.
- Node T24 bị mapping nhầm ID.
- Parent D99 đã bị xóa và chưa có tombstone/reparent.
- Namespace/version không trùng.
- D99 có trong hierarchy khác mà hợp đồng không cho cross-tree.

Không tự gắn T24 vào ROOT hoặc D20 chỉ để hết orphan. Nếu parent chưa có bằng chứng, **HOLD**; nếu reference thực sự sai, **BLOCK**.

### 13.4. Cross-tenant parent là rủi ro bảo mật

T23 ở A trỏ B/ROOT. Ngay cả khi B/ROOT tồn tại, việc cho phép một node nhận parent từ tenant B có thể:

- Làm rò quyền truy cập.
- Gộp dữ liệu doanh nghiệp khác.
- Làm sai thống kê số node theo tenant.
- Phá ràng buộc ownership và retention.
- Gây sai đường truy vấn descendants.

Phải **chặn cross-tenant reference theo scope** trừ khi domain có cơ chế liên kết liên tenant đã được định nghĩa và cấp quyền rõ. Không làm mất thuộc tính `parent_tenant` trong bước normalize để tự tạo PASS.

### 13.5. Cycle cần sửa theo tập cạnh

Với T21↔T22, sửa một cạnh là có thể phá chu trình nhưng chưa chắc đúng nghiệp vụ. Cần nguồn có thẩm quyền xác định parent thực của **cả hai**, kiểm tra kind và containment, rồi đối soát descendants. Với self-parent T25, cũng không mặc định parent là ROOT: theo kind TEAM thì parent phải là DEPARTMENT được phê duyệt.

## 14. Giám sát hierarchy liên tục và theo phiên bản

### 14.1. Metric nên có

| Metric | Grain / định nghĩa |
| --- | --- |
| `physical_node_count` | Số occurrences theo snapshot/tenant. |
| `tenant_scoped_distinct_id_count` | Số `(tenant,id)` unique. |
| `duplicate_logical_id_group_count` | Nhóm ID bị lặp trong namespace. |
| `duplicate_occurrence_count` | Số physical occurrences tham gia duplicate group. |
| `duplicate_excess_occurrence_count` | Tổng `count(group)-1`. |
| `duplicate_sibling_group_count` | Nhóm `(tenant,parentPath,id)` có count>1. |
| `missing_node_id_count` | Node NULL/blank ID. |
| `root_count` | Số roots, so source expected per tenant. |
| `structural_edge_count` | Physical edges, cần grain rõ. |
| `declared_parent_reference_count` | Child references có giá trị. |
| `parent_not_found_count` | Parent IDs resolve 0 trong scope. |
| `ambiguous_parent_count` | Parent IDs resolve >1. |
| `cross_tenant_parent_count` | References ngoài tenant cho phép. |
| `parent_mismatch_count` | Structural vs declared khác nhau. |
| `disallowed_parent_kind_count` | Kind pairs sai contract. |
| `declared_cycle_member_count` | Unique node IDs tham gia cycle. |
| `cyclic_component_count` | Số SCC/chu trình theo graph policy. |
| `max_hierarchy_depth` | Max depth trên source snapshot. |
| `invalid_children_shape_count` | `children` sai kiểu. |
| `unresolved_reference_age` | Tuổi của HOLD refs chờ source. |
| `affected_subtree_count` | Node/descendants bị ảnh hưởng, dedup scope. |
| `finding_occurrences` | Số vi phạm rule, có thể > số nodes. |
| `distinct_affected_nodes` | Union các physical paths vi phạm. |
| `manifest_coverage` | Actual/expected khi manifest finalized. |
| `correction_version_count` | Số lần hierarchy đã sửa/phát lại. |
| `publish_gate` | PASS/HOLD/BLOCK theo policy version. |

**Không tính một phần tử nhiều lần khi báo “số phần tử lỗi”.** Ví dụ fixture có **15 findings** nhưng chỉ **7 affected nodes**. Tỷ lệ nodes bị ảnh hưởng **7/20=35%**, không phải 15/20=75%.

### 14.2. Báo cáo chất lượng mẫu

~~~text
DATA_QUALITY / HIERARCHY_RELATIONS
dataset=organization_tree_demo
snapshot_id=snapshot-001
tenants=A,B
source_manifest_finalized=true
physical_nodes=20
expected_nodes=20
root_count=2
expected_roots=2
structural_edges=18
tenant_scoped_distinct_ids=19
duplicate_tenant_id_groups=1
duplicate_sibling_id_groups=1
duplicate_id_occurrences=2
parent_reference_issues=5
declared_cycle_members=3
distinct_affected_physical_nodes=7
finding_occurrences=15
source_count_reconciliation=PASS
identity_and_relation_gate=BLOCK
publish_gate=BLOCK
next_action=quarantine_snapshot_A_and_request_authoritative_fix
~~~

Các con số là **giả định của bài học**. Không nên đưa node IDs mang thông tin nhạy cảm vào metrics có độ truy cập rộng. Audit chi tiết cần truy vết theo source references và quyền truy cập.

### 14.3. Cảnh báo theo loại rủi ro

- **CROSS_TENANT_PARENT**: critical bảo mật/ownership.
- **CYCLE_DETECTED**: critical traversal, aggregate và UI tree.
- **DUPLICATE_LOGICAL_ID**: critical join fanout/dedupe.
- **AMBIGUOUS_PARENT**: critical không thể xác định parent duy nhất.
- **PARENT_NOT_FOUND**: HOLD có grace nếu parent đến muộn, sau SLA nâng BLOCK.
- **PARENT_MISMATCH**: structural/declared sources mâu thuẫn.
- **DEPTH_LIMIT**: có nguy cơ dữ liệu bị bỏ qua.
- **SOURCE_MANIFEST_GAP**: thiếu nguồn hoặc lệch partition.
- **UNEXPECTED_REPARENT_RATE**: nhiều nodes đổi parent sau deploy.
- **HIERARCHY_CHANGE_FANOUT**: aggregate descendants tăng/giảm bất thường.
- **CORRECTION_REPLAY_FAILURE**: backfill không idempotent hoặc đổi history ngoài scope.

## 15. Những tình huống đặc biệt trong production

### 15.1. Nhiều parent hợp lệ (DAG/BOM)

Nếu một linh kiện được dùng trong hai thành phẩm, có thể có:

- Một node logic duy nhất.
- Hai **edge occurrences** tới hai parents.
- Cả hai cạnh hợp lệ, không phải duplicate business node.

Khi đó tách bảng `nodes` và `edges`:

| Bảng | Grain | Constraint |
| --- | --- | --- |
| `nodes` | `(tenant,node_id,version)` | Node ID duy nhất đúng namespace/time. |
| `edges` | `(tenant,parent_id,child_id,relation_type,valid_from)` | Edge uniqueness và no-cycle theo loại quan hệ. |

Không dùng physical JSON occurrence làm node logic, và không cấm multi-parent nếu domain đã cho phép. Chu trình trong BOM “contains” thường không hợp lệ, nhưng các loại liên kết “related-to” có thể cho phép cycle.

### 15.2. Hierarchy có hiệu lực theo thời gian

Một phòng ban `D10` được sáp nhập vào `D20` ngày 15/12:

- Dữ liệu trước 15/12 phải resolve theo parent lịch sử.
- Không dùng trạng thái hiện tại để đánh giá mọi snapshot cũ.
- Parent intervals của cùng child không được chồng lấn nếu chỉ một parent tại một thời điểm.
- ID cũ có thể được tái sử dụng hay không cần quy định.
- Published aggregation có thể cần restatement hoặc correction.

Các trường thường cần `valid_from,valid_to,recorded_at,source_version,change_reason`. Kiểm tra **bitemporal** khi cần phân biệt hiệu lực nghiệp vụ và thời điểm hệ thống biết thay đổi.

### 15.3. Parent đến muộn trong streaming

Child đến trước parent chưa chắc đã lỗi cuối cùng. Có thể:

1. Giữ child ở `PENDING_PARENT` có timeout.
2. Chờ source/reference watermark hoặc parent manifest.
3. Khi parent đến, kiểm tra lại same tenant, version, kind và no-cycle.
4. Chỉ PASS khi resolve 1 parent hợp lệ.
5. Nếu hết grace/manifest final mà parent vẫn không có, đổi thành `PARENT_NOT_FOUND` và escalation.

**UNKNOWN không phải PASS**; cũng không nên FAIL sớm khi nguồn có hợp đồng asynchronous reference.

### 15.4. Deep hierarchy và tính toán đệ quy

Một query đệ quy thiếu chặn cycle có thể chạy rất lâu hoặc bùng số đường đi. Chọn:

- Max nodes, depth, edges và traversal budget theo SLO.
- Kiểm tra cycle trước khi xây transitive closure.
- Chỉ đi theo cạnh hợp lệ/unique đã xác minh.
- Ghi số paths vượt budget và trả HOLD/BLOCK.
- Dùng `CYCLE`/SCC hoặc graph validation chuyên dụng cho dataset lớn.
- Partition theo tenant/snapshot và tránh join mơ hồ gây fanout.

**Không đánh đồng “truy vấn không trả về cycle” với “không có cycle”** khi traversal đã bị giới hạn hoặc input thiếu.

## 16. Bài tập thực hành

Sử dụng `hierarchy_documents`, `hierarchy_nodes`, `duplicate_tenant_ids`, `duplicate_sibling_ids`, `declared_parent_checks`, `declared_parent_cycle_starts` và `hierarchy_findings`:

1. **Khái niệm:** phân biệt physical JSON path, logical ID và declared parent reference.
2. **Grain:** vì sao `(tenant_id,node_id)` là key, còn `(tenant,json_path)` là occurrence identifier?
3. **Source scope:** tính nodes/roots/edges của A và B, xác nhận tổng 20/2/18.
4. **Tenant uniqueness:** vì sao ROOT và U101 trùng string giữa A/B vẫn hợp lệ?
5. **Duplicate logical:** tìm A/U103 có hai physical occurrences và liệt kê đầy đủ paths.
6. **Duplicate sibling:** xác định parent structural của hai U103; vì sao cùng một duplicate dẫn tới hai rule findings?
7. **Masking:** vì sao không dùng `SELECT DISTINCT` hoặc `LIMIT 1` để tự sửa duplicate?
8. **Shape:** thay `children` một node thành object, chứng minh preflight phải BLOCK.
9. **Depth:** nếu cây sâu hơn 32, vì sao `WHERE depth < 32` không thể tự coi là PASS?
10. **Parent comparison:** phân tích structural parent và declared parent của T21/T22.
11. **Cross-tenant:** T23 khai parent B/ROOT; vì sao không được lấy A/ROOT thay thế?
12. **Missing parent:** T24→D99 có thể là source gap, mapping bug hay stale reference; phân biệt cần evidence gì?
13. **Self-loop:** vì sao T25→T25 phải BLOCK ngay cả khi parent ID “tồn tại”?
14. **Two-node cycle:** chứng minh T21↔T22 không bị bắt bằng `parent_id <> node_id`.
15. **Type rule:** xác nhận TEAM không được lấy TEAM làm parent; tìm ba node vi phạm.
16. **Multi-rule findings:** vì sao 15 findings không đồng nghĩa 15 physical nodes lỗi?
17. **Union:** tính 7 affected nodes từ tập duplicates và parent issues, không double count cycles.
18. **Distinct rates:** tính tỷ lệ affected nodes 7/20 và duplicate-excess occurrence 1/20; giải thích khác nhau.
19. **Manifest:** nguồn expected 20 node, actual 20 nhưng vẫn BLOCK publish; vì sao?
20. **Source incompleteness:** xóa một node hợp lệ nhưng cập nhật target manifest từ target; tại sao làm thế sẽ che lỗi?
21. **ID normalization:** khi `"U101"` và `"u101"` được xem là bằng nhau, cần những bằng chứng/hợp đồng nào?
22. **Reparent:** nếu owner duyệt chuyển T21 sang D20, cần sửa cả declared graph, kiểm tra cycle và descendant impact thế nào?
23. **Graph constraint:** vì sao một BOM DAG có hai parents hợp lệ không thể dùng nguyên rule tree?
24. **Temporal:** một node đổi parent vào 15/12; tại sao kiểm tra snapshot ngày 09/12 không được dùng parent mới?
25. **Streaming late parent:** xử lý trạng thái PENDING_PARENT và SLA thế nào để tránh false orphan?
26. **SQL fanout:** nếu parent ID duplicated, join con với cha trực tiếp có thể khiến `COUNT` bị nhân như thế nào?
27. **Java:** chạy `HierarchicalIdentityAndRelationGate`; kiểm tra 20,19,18,2,2,5,3,7.
28. **Java fail test:** đổi T24 parent từ D99 sang D20, còn các findings nào vẫn BLOCK?
29. **Java fail test:** đổi một occurrence U103 thành U104, đo biến động duplicate metrics và total nodes.
30. **Cycle algorithm:** thêm node X→Y, Y→Z, Z→X, giải thích cách phát hiện mà không loop vô tận.
31. **Paths:** thêm một node ở đầu mảng children của D10; vì sao JSON path của các node sau có thể đổi dù logical ID giữ nguyên?
32. **Privacy:** hierarchy chứa phòng ban và user permissions; cần bảo vệ audit/quarantine thế nào?
33. **Monitoring:** thiết kế dashboard theo snapshot/tenant với duplicate, orphan, cycle, depth và manifest coverage.
34. **Sáu chiều chất lượng:** nêu cách sửa uniqueness có thể làm mất completeness nếu xóa nhầm node.
35. **Quality gate:** thiết kế policy cho partial subtree publish và bằng chứng consumer phải chấp nhận.
36. **Incident review:** một deployment làm 10.000 child references trỏ sai parent; đề xuất phạm vi rollback, key/edge reconciliation, audit và thông báo downstream.

### Đáp án và kiểm tra nhanh

- **Tenant A:** 14 physical nodes, 13 unique logical IDs, 1 root, 13 edges.
- **Tenant B:** 6 physical nodes, 6 unique logical IDs, 1 root, 5 edges.
- **Tổng:** 20 physical nodes, **19 tenant-scoped IDs**, 2 roots, 18 structural edges.
- **Duplicate:** một nhóm A/U103 với **2 occurrences** dưới T12, vi phạm cả tenant-wide uniqueness và sibling uniqueness.
- **Cross-tenant ID reuse:** ROOT và U101 xuất hiện ở A/B là hợp lệ theo composite namespace.
- **Parent issues:** **T21, T22** sai structural parent; **T23** cross-tenant; **T24** không tìm thấy D99; **T25** self-parent.
- **Declared cycles:** T21↔T22 và T25↔T25, **3 member node IDs**.
- **Wrong parent kind:** **T21, T22, T25** đều TEAM→TEAM, trong khi parent hợp lệ của TEAM phải là DEPARTMENT.
- **Finding counts:** 2 duplicate tenant, 2 duplicate sibling, 2 parent mismatch, 1 cross-tenant, 1 missing parent, 1 self-parent, 3 cycle, 3 invalid parent kind ⇒ **15 findings**.
- **Affected nodes:** 2 U103 occurrences + 5 parent-error nodes ⇒ **7 unique physical occurrences**, tỷ lệ **35%**.
- **Manifest count reconciliation:** 20=20 có thể PASS nhưng **relation/identity quality gate vẫn BLOCK**, không publish snapshot A nguyên vẹn.
- **Fix:** phải có source authority, stable mapping, parent/time validity, cycle prevention, key/edge audit và corrected version; không xóa bừa hoặc đoán parent.

## Ghi nhớ

**Kiểm tra phân cấp không chỉ là xác nhận JSON parse được hoặc node có `id`.** Hãy xác định **namespace và grain**, phân biệt **physical occurrence với logical identity**, đối chiếu **structural parent và declared parent**, kiểm tra **sibling/tenant uniqueness, 0/1/>1 parent resolution, cross-tenant, allowed kinds, self-loop và chu trình**. Luôn giữ **manifest, snapshot, provenance, thời điểm hiệu lực, nhiều findings trên một node và bằng chứng sửa chữa**. Chỉ khi các quy tắc nhận dạng–quan hệ cùng đối soát nguồn đạt, dữ liệu hierarchy mới đủ tin cậy cho SQL/Java pipeline, phân quyền, báo cáo và công bố downstream.
