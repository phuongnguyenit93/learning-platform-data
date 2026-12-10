# Kiểm tra quan hệ cha-con, vòng lặp và độ sâu phân cấp

## 1. Vì sao kiểm tra khóa ngoại thôi chưa đủ?

Giả sử một sàn thương mại điện tử quản lý danh mục sản phẩm theo cấu trúc cha–con. Danh mục `Điện tử` là gốc; `Điện thoại` nằm dưới `Điện tử`; `Phụ kiện` nằm dưới `Điện thoại`. Bảng dữ liệu có thể chứa những lỗi khó thấy nếu chỉ kiểm tra từng cột:

- Một danh mục khai báo `parent_id` không tồn tại: **nút mồ côi (orphan)**.
- Danh mục của **tenant B** tham chiếu danh mục thuộc **tenant A**.
- Danh mục tự nhận chính mình làm cha.
- Ba danh mục `F → G → H → F` tạo thành **chu trình**, dù mỗi `parent_id` đều tìm thấy một dòng.
- Một nhánh dài **bốn cạnh** trong khi hợp đồng chỉ cho tối đa **ba cấp dưới gốc**.

Trong module **DATA_QUALITY**, đây là kiểm tra **toàn vẹn liên kết (referential integrity)** và cấu trúc phân cấp. Nó góp phần bảo đảm **tính nhất quán** và **tính hợp lệ** giữa các bản ghi, không chỉ kiểm tra định dạng. Một khóa cha hợp lệ về cú pháp nhưng trỏ sai thực thể vẫn là một lỗi chất lượng dữ liệu.

Khóa ngoại `FOREIGN KEY` giúp ngăn một số lỗi khi bảng được quản lý bằng ràng buộc CSDL, nhưng **không tự động cấm chu trình**, **không quy định độ sâu tối đa** và **không chứng minh cây đáp ứng đúng nghiệp vụ**. Trong data lake, staging, CDC hoặc batch nhập nhiều nguồn, khóa ngoại thậm chí có thể chưa được khai báo hay chưa thể thực thi trước khi dữ liệu hoàn tất.

**Định hướng của bài:** dùng một mô hình cha–con rõ ràng, xác minh từng quan hệ, đi theo chuỗi tổ tiên để phát hiện vòng lặp, đo độ sâu với quy ước cố định, rồi đưa lỗi vào pipeline SQL/Java có thể giám sát và tái chạy.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **khóa cha tồn tại**, **liên kết đúng phạm vi**, **không có chu trình** và **độ sâu hợp lệ**.
2. Viết đúng hợp đồng cấu trúc **tree**, **forest** hoặc **DAG** trước khi kiểm tra.
3. Phát hiện **orphan**, **cross-tenant parent**, **self-loop**, **chu trình nhiều nút** và **vượt giới hạn phân cấp**.
4. Dùng **PostgreSQL recursive CTE** đi từ mọi nút lên tổ tiên, có chống lặp và giới hạn quét để tránh truy vấn vô hạn.
5. Dùng **Java 17** tái tạo kết quả kiểm tra theo cùng khóa, chính sách độ sâu và tập dữ liệu.
6. Đo tỷ lệ vi phạm, coverage và mức tác động tới cây con; thiết kế quality gate, quarantine, cảnh báo và replay.

## 2. Chốt mô hình: cây, rừng hay đồ thị có hướng?

Một mô hình phổ biến là **adjacency list**: mỗi dòng có khóa bản thân và khóa cha.

```text
category(
  tenant_id,
  category_id,
  parent_category_id,  -- NULL nếu là gốc
  ...
)
```

Với khóa duy nhất `(tenant_id, category_id)`, mỗi dòng có **tối đa một cha** vì chỉ có một cột `parent_category_id`. Nhưng “tối đa một cha” chưa đủ tạo thành cây: vẫn có thể mồ côi, vòng lặp hoặc nhiều gốc không đúng chính sách.

| Mô hình | Quy tắc quan hệ | Điều kiện cần |
|---|---|---|
| **Tree (cây)** | Một gốc, nút khác có đúng một cha; tất cả đi được về gốc. | Không mồ côi, không chu trình, một gốc theo phạm vi. |
| **Forest (rừng cây)** | Có thể có nhiều gốc; mỗi thành phần là một cây. | Không mồ côi, không chu trình; số gốc theo policy. |
| **DAG** | Một nút có thể có nhiều cha, nhưng không có chu trình. | Cần **bảng cạnh** riêng và thuật toán khác; một cột parent không biểu diễn được nhiều cha. |
| **Đồ thị tổng quát** | Có thể cho phép chu trình. | Chỉ gắn lỗi cycle nếu **nghiệp vụ thực sự cấm**. |

Đề bài sử dụng **forest theo tenant**, mỗi tenant được phép có một hoặc nhiều gốc nếu hợp đồng nói rõ; ví dụ thực hành yêu cầu **đúng một gốc mỗi tenant**. Các chính sách “một gốc”, “nhiều gốc” hoặc “đơn vị tạm ngừng không có cha” phải do data owner xác nhận, không tự áp một quy tắc toàn cục.

### 2.1. Khóa và phạm vi phải nhất quán

Với nhiều tenant, quan hệ hợp lệ thường là:

\[
(\mathrm{child.tenant\_id},\mathrm{child.parent\_id})
\longrightarrow
(\mathrm{parent.tenant\_id},\mathrm{parent.category\_id})
\]

Nếu chỉ nối `child.parent_id = parent.category_id`, một danh mục tenant B có thể vô tình nhận danh mục tenant A làm cha. Ngược lại, nếu `category_id` được đánh số **lặp lại giữa các tenant**, việc tìm thấy cùng mã ở tenant khác không chứng minh đó là parent mà nguồn thật sự định chỉ. Để kết luận **cross-tenant** với độ tin cậy cao, nên có global ID hoặc định danh tenant của cha trong payload.

Trong bộ ví dụ dưới đây, các mã danh mục được đặt **duy nhất trên toàn bộ hai tenant**, nên có thể nhận diện trường hợp trỏ sang tenant khác bằng phép tra cứu toàn cục. Khi đưa vào sản xuất, sử dụng đúng contract khóa của hệ thống nguồn.

### 2.2. Quy ước độ sâu

Chọn quy ước cố định:

- Nút gốc có **độ sâu 0**.
- Con trực tiếp của gốc có **độ sâu 1**.
- Cháu của gốc có **độ sâu 2**.
- Mỗi lần đi theo một cạnh từ con lên cha làm tăng **số cạnh đã đi** thêm 1.

Nếu ngưỡng `max_depth = 3` thì nút ở sâu 3 **đạt**, nút ở sâu 4 **vượt**. Đừng nhầm **độ sâu (depth)** với **chiều cao cây (height)** hoặc “cấp” bắt đầu từ 1 trên giao diện. Nếu màn hình gọi gốc là *cấp 1*, tương ứng với depth 0 theo bài học.

Độ sâu chỉ có ý nghĩa khi đã xác định được **đường tới gốc**. Với chu trình, orphan hoặc quan hệ cross-tenant, không nên tùy tiện gán một độ sâu cuối cùng rồi đánh đạt.

## 3. Năm bất biến của toàn vẹn cha–con

Hợp đồng minh họa:

| Rule ID | Bất biến cần giữ | Ví dụ lỗi |
|---|---|---|
| `DQ-REF-KEY` | Khóa `(tenant_id,category_id)` có mặt và duy nhất trong snapshot. | Hai bản cùng mã danh mục trong một tenant. |
| `DQ-REF-PARENT` | Mọi `parent_category_id` khác null phải tìm thấy **một cha cùng tenant**. | `E → X` nhưng không có `X`. |
| `DQ-REF-SELF` | `category_id != parent_category_id` khi parent có mặt. | `I → I`. |
| `DQ-REF-CYCLE` | Khi theo chuỗi cha từ **bất kỳ nút nào**, không được quay về nút đã thăm. | `F → G → H → F`. |
| `DQ-REF-DEPTH` | Với nút đi được về gốc, số cạnh đến gốc không vượt `max_depth`. | `C2` ở depth 4. |

Có thể thêm các rule:

- `DQ-REF-ROOT`: số gốc cho mỗi tenant đúng chính sách.
- `DQ-REF-ACTIVE`: parent còn hiệu lực tại thời điểm cần sử dụng; không được liên kết nút hiện hành tới parent đã kết thúc hiệu lực nếu policy cấm.
- `DQ-REF-TYPE`: một loại danh mục chỉ được đặt dưới một số loại cha được phép.
- `DQ-REF-ORGANIZATION`: quan hệ cha phải nằm trong cùng đơn vị kinh doanh, khu vực hoặc phạm vi bảo mật theo contract.

**Phân biệt chiều chất lượng:** `parent_id = 'X'` có thể **đầy đủ** về sự hiện diện và **hợp lệ** về kiểu text, nhưng **không nhất quán/toàn vẹn liên kết** nếu `X` không tồn tại. Một cây hợp lệ về cấu trúc vẫn có thể **không chính xác** nếu category cha được gán sai về nghiệp vụ; cần đối chiếu với danh mục có thẩm quyền.

### 3.1. Các trạng thái kiểm tra nên tách rõ

| Kết quả | Ý nghĩa | Hành động thông thường |
|---|---|---|
| `PASS` | Có đường về gốc hợp lệ, không vượt độ sâu; các tiền đề được xác nhận. | Cho qua phần kiểm tra cấu trúc. |
| `FAIL` | Có bằng chứng vi phạm, ví dụ orphan/cycle/depth vượt ngưỡng. | Ghi reason, quarantine hoặc chặn publish tùy tác động. |
| `NOT_APPLICABLE` | Quy tắc không áp dụng theo contract, ví dụ kiểm tra parent bắt buộc không áp dụng với gốc. | Loại khỏi mẫu số rule đó, vẫn kiểm tra gốc bằng rule khác. |
| `NOT_EVALUATED` | Không đủ dữ kiện đáng tin để kết luận, ví dụ thiếu snapshot cha, xung đột khóa hoặc đã chạm giới hạn quét. | Xử lý tiền đề/hạ tầng, giảm coverage. |

Một dòng có thể có **một kết quả phân loại cấu trúc cuối** và nhiều lỗi của các rule nguyên tử. Không đếm năm reason code như năm bản ghi lỗi nếu cùng một category bị ảnh hưởng.

## 4. Ví dụ 15 danh mục ở hai tenant

Giả định snapshot `S-2026-12-10` có đúng **15 nút**, chính sách `max_depth = 3` và mỗi tenant phải có **một gốc**.

| Tenant | category_id | parent_category_id | Chuỗi cha kỳ vọng hoặc sự cố |
|---|---|---|---|
| T1 | `R1` | `NULL` | Gốc, depth 0. |
| T1 | `A` | `R1` | `A → R1`, depth 1. |
| T1 | `B` | `A` | `B → A → R1`, depth 2. |
| T1 | `C` | `B` | `C → B → A → R1`, depth 3. |
| T1 | `C2` | `C` | `C2 → C → B → A → R1`, **depth 4**. |
| T1 | `D` | `R1` | `D → R1`, depth 1. |
| T1 | `E` | `X` | **Orphan**: không có `X`. |
| T1 | `F` | `G` | Chu trình `F → G → H → F`. |
| T1 | `G` | `H` | Cùng chu trình ba nút. |
| T1 | `H` | `F` | Cùng chu trình ba nút. |
| T1 | `I` | `I` | Tự tham chiếu: self-loop. |
| T2 | `R2` | `NULL` | Gốc, depth 0. |
| T2 | `K` | `R2` | `K → R2`, depth 1. |
| T2 | `L` | `K` | `L → K → R2`, depth 2. |
| T2 | `J` | `R1` | **Cross-tenant**: cha `R1` thuộc T1. |

Minh họa các thành phần của đồ thị:

```mermaid
flowchart LR
    R1["T1 / R1: root"] --> A["A: depth 1"]
    A --> B["B: depth 2"]
    B --> C["C: depth 3"]
    C --> C2["C2: depth 4, FAIL"]
    R1 --> D["D: depth 1"]
    X["X: không tồn tại"] -.-> E["E: orphan"]
    F["F"] --> G["G"]
    G --> H["H"]
    H --> F
    I["I: self-loop"] --> I
    R2["T2 / R2: root"] --> K["K"]
    K --> L["L"]
    R1 -.-> J["T2 / J: sai tenant"]
```

**Quy ước sơ đồ:** mũi tên thể hiện **cha → con** ở nhánh hợp lệ, còn các đường nét đứt hoặc vòng biểu diễn tham chiếu lỗi. Trong bảng dữ liệu, `parent_category_id` luôn chỉ **từ con tới cha**. Với chu trình, việc đảo chiều một vòng vẫn là chu trình.

### 4.1. Kết quả mong đợi

| Nhóm trạng thái | Nút | Số lượng |
|---|---|---:|
| `PASS` | `T1/R1, A, B, C, D`; `T2/R2, K, L` | **8** |
| `DEPTH_EXCEEDED` | `T1/C2` | **1** |
| `ORPHAN` | `T1/E` | **1** |
| `CROSS_TENANT_PARENT` | `T2/J` | **1** |
| `CYCLE` | `T1/F, G, H` | **3** |
| `SELF_LOOP` | `T1/I` | **1** |
| **Tổng** | | **15** |

Tỷ lệ nút **đạt** theo toàn bộ phân loại cấu trúc là `8/15 ≈ 53,33%`, và tỷ lệ nút **có bằng chứng lỗi** là `7/15 ≈ 46,67%`. Riêng bốn nút liên quan chu trình, tính cả self-loop, chiếm `4/15 ≈ 26,67%`.

Trong ví dụ này mọi nút đều đã được đánh giá đến kết luận cấu trúc; nếu tham chiếu bị thiếu do partition chưa tải xong hoặc đệ quy phải dừng ở giới hạn an toàn, chúng ta sẽ có `NOT_EVALUATED` và phải báo **evaluation coverage** riêng.

## 5. Phát hiện quan hệ cha không hợp lệ bằng SQL

Giả sử bảng staging thật có các trường:

```text
staging_categories(
    snapshot_id         text,
    tenant_id           text,
    category_id         text,
    parent_category_id  text,
    source_system       text,
    ingested_at         timestamptz
)
```

Khóa mong muốn của snapshot là `(snapshot_id, tenant_id, category_id)`. Ở tầng raw có thể nhận nhiều dòng cùng khóa do CDC/retry; trước khi phân tích cây, cần chọn **một snapshot có phiên bản được xác minh**, không dùng `DISTINCT` để che mâu thuẫn.

### 5.1. Preflight: khóa thiếu hoặc trùng

```sql
-- Thiếu khóa hoặc khai báo parent rỗng thay vì NULL.
SELECT
    snapshot_id,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR category_id IS NULL OR BTRIM(category_id) = ''
    ) AS invalid_node_keys,
    COUNT(*) FILTER (
        WHERE parent_category_id = ''
    ) AS empty_parent_id
FROM staging_categories
WHERE snapshot_id = :snapshot_id
GROUP BY snapshot_id;

-- Các khóa node lặp trong cùng snapshot.
SELECT tenant_id, category_id, COUNT(*) AS receipts
FROM staging_categories
WHERE snapshot_id = :snapshot_id
GROUP BY tenant_id, category_id
HAVING COUNT(*) > 1;
```

Nếu còn khóa thiếu, trùng hoặc chưa phân giải phiên bản, **không chứng nhận** kết quả traversal trên phần dữ liệu còn lại. Với khóa `NULL`, phép `GROUP BY` gom nhiều dòng vào một nhóm và phép JOIN `=` không khớp null; không được coi một nhóm null là một danh mục hợp lệ. Phân biệt `NULL` parent (gốc theo contract) với `''` (dữ liệu sai/không chuẩn hóa theo contract).

### 5.2. Orphan và khác tenant

Khi dữ liệu đã có khóa duy nhất trong snapshot:

```sql
WITH nodes AS (
    SELECT tenant_id, category_id, parent_category_id
    FROM staging_categories
    WHERE snapshot_id = :snapshot_id
)
SELECT
    child.tenant_id,
    child.category_id,
    child.parent_category_id,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM nodes AS other
            WHERE other.category_id = child.parent_category_id
              AND other.tenant_id <> child.tenant_id
        ) THEN 'CROSS_TENANT_PARENT_CANDIDATE'
        ELSE 'ORPHAN'
    END AS reason_code
FROM nodes AS child
LEFT JOIN nodes AS parent
  ON parent.tenant_id = child.tenant_id
 AND parent.category_id = child.parent_category_id
WHERE child.parent_category_id IS NOT NULL
  AND parent.category_id IS NULL;
```

Đối với `T1/E`, câu lệnh trả `ORPHAN`. Với `T2/J`, nó trả `CROSS_TENANT_PARENT_CANDIDATE` do mã `R1` chỉ có trong T1. Đây là **tín hiệu đối soát** nếu mã không duy nhất toàn cục; muốn kết luận chắc chắn “tham chiếu nhầm tenant”, cần thêm thông tin định danh cha toàn cục hoặc `parent_tenant_id` được nguồn công bố.

**Self-loop không xuất hiện trong kết quả truy vấn này:** với `I → I`, phép JOIN tìm thấy chính `I` làm parent nên điều kiện `parent.category_id IS NULL` không đúng. Phải kiểm tra self-loop riêng bằng `category_id = parent_category_id` (hoặc dùng traversal đệ quy ở phần sau), không nhầm “cha có tồn tại” với “quan hệ cha hợp lệ”.

**Giới hạn:** query này chỉ xét **một bước cha trực tiếp**. Nó không phát hiện vòng `F–G–H–F`, không xác định độ sâu `C2` và không biết liệu ông/bà của một nút có bị orphan hay không. Phải đi theo toàn bộ chuỗi tổ tiên.

## 6. PostgreSQL: phát hiện chu trình và độ sâu từ **mọi nút**

Nếu chỉ đi **từ gốc xuống các con**, `R1` và `R2` sẽ cho các nhánh hợp lệ; nhưng `F/G/H` tạo chu trình riêng, **không nối với gốc nào**, nên bị bỏ qua hoàn toàn. Cách an toàn để kiểm tra tất cả nút là:

1. Khởi động traversal **một lần cho mỗi node**.
2. Đi theo `parent_category_id` **lên phía cha**, luôn giữ đúng `tenant_id`.
3. Lưu các node đã thấy trong `visited`; nếu gặp lại một node thì có **cycle**.
4. Dừng tại `parent IS NULL` (đến gốc), parent không tìm thấy, cycle hoặc giới hạn an toàn.
5. Chỉ ghi **depth** chính thức khi đã đến một gốc hợp lệ.

### 6.1. Ví dụ chạy độc lập trên PostgreSQL

Truy vấn sau chứa **đủ 15 node** của mục 4. Nó dùng `MAX_SCAN_HOPS = 100` như giới hạn an toàn minh họa và `MAX_DEPTH = 3` như quy tắc nghiệp vụ. `100` là giới hạn **quét** để bảo vệ job, **không** phải ngưỡng độ sâu hợp lệ.

```sql
WITH RECURSIVE
nodes(tenant_id, category_id, parent_category_id) AS (
    VALUES
        ('T1','R1',NULL::text),
        ('T1','A','R1'),
        ('T1','B','A'),
        ('T1','C','B'),
        ('T1','C2','C'),
        ('T1','D','R1'),
        ('T1','E','X'),
        ('T1','F','G'),
        ('T1','G','H'),
        ('T1','H','F'),
        ('T1','I','I'),
        ('T2','R2',NULL::text),
        ('T2','K','R2'),
        ('T2','L','K'),
        ('T2','J','R1')
),
walk(
    tenant_id, start_id, current_id, next_parent_id,
    hops, visited, cycle_found
) AS (
    SELECT
        n.tenant_id, n.category_id,
        n.category_id, n.parent_category_id,
        0,
        ARRAY[n.category_id]::text[],
        FALSE
    FROM nodes AS n

    UNION ALL

    SELECT
        w.tenant_id, w.start_id,
        p.category_id, p.parent_category_id,
        w.hops + 1,
        w.visited || p.category_id,
        p.category_id = ANY(w.visited)
    FROM walk AS w
    JOIN nodes AS p
      ON p.tenant_id = w.tenant_id
     AND p.category_id = w.next_parent_id
    WHERE NOT w.cycle_found
      AND w.hops < 100
),
terminal AS (
    SELECT DISTINCT ON (tenant_id, start_id)
        tenant_id, start_id, current_id,
        next_parent_id, hops, visited, cycle_found
    FROM walk
    ORDER BY tenant_id, start_id, hops DESC
),
assessed AS (
    SELECT
        t.*,
        CASE
            WHEN t.cycle_found
             AND t.current_id = t.next_parent_id
                THEN 'SELF_LOOP'
            WHEN t.cycle_found
                THEN 'CYCLE'
            WHEN t.next_parent_id IS NOT NULL
             AND parent_same.category_id IS NOT NULL
             AND t.hops >= 100
                THEN 'NOT_EVALUATED_SCAN_LIMIT'
            WHEN t.next_parent_id IS NOT NULL
             AND parent_same.category_id IS NULL
             AND EXISTS (
                 SELECT 1
                 FROM nodes AS other
                 WHERE other.category_id = t.next_parent_id
                   AND other.tenant_id <> t.tenant_id
             )  THEN 'CROSS_TENANT_PARENT'
            WHEN t.next_parent_id IS NOT NULL
             AND parent_same.category_id IS NULL
                THEN 'ORPHAN'
            WHEN t.next_parent_id IS NULL
             AND t.hops > 3
                THEN 'DEPTH_EXCEEDED'
            WHEN t.next_parent_id IS NULL
                THEN 'PASS'
            ELSE 'NOT_EVALUATED'
        END AS reason_code
    FROM terminal AS t
    LEFT JOIN nodes AS parent_same
      ON parent_same.tenant_id = t.tenant_id
     AND parent_same.category_id = t.next_parent_id
)
SELECT
    tenant_id,
    start_id AS category_id,
    CASE
        WHEN reason_code = 'PASS' THEN 'PASS'
        WHEN reason_code LIKE 'NOT_EVALUATED%'
            THEN 'NOT_EVALUATED'
        ELSE 'FAIL'
    END AS outcome,
    reason_code,
    CASE
        WHEN next_parent_id IS NULL
        THEN hops
        ELSE NULL
    END AS depth_if_root_reached,
    ARRAY_TO_STRING(visited, ' -> ') AS ancestor_path
FROM assessed
ORDER BY tenant_id, category_id;
```

**Kết quả mong đợi** là tám `PASS`, một `DEPTH_EXCEEDED`, một `ORPHAN`, một `CROSS_TENANT_PARENT`, ba `CYCLE` và một `SELF_LOOP` như bảng mục 4.

### 6.2. Vì sao truy vấn kết thúc và không đánh PASS nhầm?

- Mỗi lần đệ quy đi tới đúng một parent **cùng tenant** và tăng `hops` thêm 1.
- `visited` chứa đường đi từ node xuất phát; `p.category_id = ANY(w.visited)` phát hiện node đã thấy trước khi tiếp tục. Dòng đầu tiên lặp được ghi nhận với `cycle_found = TRUE`, vòng lặp không phát triển thêm.
- Nếu `next_parent_id IS NULL`, traversal đến gốc. Số `hops` khi đó là **số cạnh thực sự đi qua**.
- Nếu `next_parent_id` không null nhưng không còn cha cùng tenant, traversal dừng: query phân biệt `ORPHAN` với khả năng parent thuộc tenant khác.
- Nếu vẫn có parent cùng tenant nhưng `hops` đã bằng **100**, traversal dừng ở `NOT_EVALUATED_SCAN_LIMIT`. **Không được đánh PASS** chỉ vì chưa gặp vòng sau 100 bước.
- Đi từ **mọi node**, nên chu trình `F–G–H–F` được phát hiện dù không nối tới gốc. Khi bắt đầu từ một **hậu duệ của node có chu trình**, đường đi cũng tiến vào cycle và nên được đánh có ancestor cycle.

**Cảnh báo về quy mô:** truy vấn này tốn công việc xấp xỉ theo tổng độ dài đường tổ tiên của mọi node; `visited` dạng mảng còn tiêu tốn bộ nhớ theo chiều dài chuỗi. Với hàng triệu node hoặc depth rất lớn, nên chia partition theo tenant/snapshot, lập chỉ mục thích hợp và cân nhắc thuật toán kiểm tra đồ thị bằng DFS/trạng thái, strongly connected components hoặc bảng closure do pipeline quản trị. Tuy nhiên **giới hạn quét không thay thế kết luận**: bất kỳ node nào chạm cap phải chuyển sang `NOT_EVALUATED` và cảnh báo coverage.

### 6.3. Hậu duệ chịu ảnh hưởng bởi lỗi tổ tiên

Nếu thêm `M → F`, bản thân cạnh `M → F` có thể tồn tại hợp lệ, nhưng đường tổ tiên `M → F → G → H → F` **không bao giờ đến gốc**, nên `M` cũng **không thể PASS cấu trúc**. Tương tự, nếu thêm `N → E`, `N` không có gốc hợp lệ vì `E → X` bị orphan.

Để dashboard hữu ích, lưu **root-cause node** (ví dụ `F` là điểm quay lại, `E` là nơi trỏ parent vắng) và **số hậu duệ bị ảnh hưởng**. Không nhất thiết tạo một ticket độc lập cho từng hậu duệ khi nhiều node chia sẻ cùng một lỗi gốc; nhưng cần giữ danh sách ảnh hưởng để quyết định phạm vi cách ly.

### 6.4. PostgreSQL 14+: tùy chọn cú pháp `CYCLE`

Trong PostgreSQL 14 trở lên, recursive CTE có hỗ trợ mệnh đề `CYCLE`. Ví dụ ý tưởng:

```sql
WITH RECURSIVE climb AS (
    SELECT tenant_id, category_id AS start_id,
           category_id, parent_category_id, 0 AS hops
    FROM staging_categories
    WHERE snapshot_id = :snapshot_id

    UNION ALL

    SELECT c.tenant_id, c.start_id,
           parent.category_id, parent.parent_category_id,
           c.hops + 1
    FROM climb AS c
    JOIN staging_categories AS parent
      ON parent.snapshot_id = :snapshot_id
     AND parent.tenant_id = c.tenant_id
     AND parent.category_id = c.parent_category_id
)
CYCLE category_id SET is_cycle USING cycle_path
SELECT tenant_id, start_id, category_id,
       hops, is_cycle, cycle_path
FROM climb;
```

Cú pháp này giúp nhận diện chu trình mà không tự viết mảng `visited`; song nó **không tự giải quyết orphan, cross-tenant, uniqueness của khóa hoặc ngưỡng độ sâu**. Ví dụ minh họa không có cap; với nguồn thực, cần kiểm tra uniqueness, bảo vệ giới hạn tài nguyên và chỉ sử dụng kết quả khi đã tổng hợp đúng trạng thái cuối cho từng `start_id`.

## 7. Ngăn lỗi ngay khi ghi: ràng buộc CSDL và giới hạn của chúng

Trong hệ thống OLTP có quyền kiểm soát bảng, nên tận dụng ràng buộc:

```sql
CREATE TABLE curated_categories (
    tenant_id          text NOT NULL,
    category_id        text NOT NULL,
    parent_category_id text,
    category_name      text NOT NULL,

    PRIMARY KEY (tenant_id, category_id),
    CONSTRAINT no_direct_self_parent
        CHECK (
            parent_category_id IS NULL
            OR parent_category_id <> category_id
        ),
    CONSTRAINT parent_same_tenant
        FOREIGN KEY (tenant_id, parent_category_id)
        REFERENCES curated_categories(tenant_id, category_id)
        DEFERRABLE INITIALLY DEFERRED
);
```

Trong PostgreSQL, khóa ngoại ghép dùng hành vi `MATCH SIMPLE` mặc định: khi `parent_category_id IS NULL`, kiểm tra FK được bỏ qua, phù hợp với node gốc. `tenant_id` không null, nên khi có cha thì cặp khóa được kiểm tra cùng tenant. `DEFERRABLE INITIALLY DEFERRED` chỉ trì hoãn thời điểm kiểm tra đến cuối transaction, có ích khi nạp cha/con không theo thứ tự trong **cùng transaction**; nó **không** cho phép giữ parent vắng mặt sau khi commit.

Điều ràng buộc này **ngăn được**:

- Trùng khóa `(tenant_id,category_id)`.
- Quan hệ tới parent không tồn tại trong cùng tenant (khi transaction hoàn tất).
- Self-loop trực tiếp.

Nhưng nó **không ngăn được**:

- Chu trình dài, ví dụ `F → G → H → F`.
- Cây có độ sâu vượt giới hạn.
- Nhiều gốc nếu nghiệp vụ chỉ cho một gốc.
- Cha đã hết hiệu lực trong mô hình **temporal** nhưng vẫn còn dòng lịch sử.
- Sự kiện cha đến muộn trong raw staging và các lỗi do snapshot chưa đủ.

Muốn chặn cycle/depth khi thay đổi parent, có thể dùng transaction/trigger/service validation thích hợp, nhưng cần kiểm soát **cạnh tranh đồng thời**: hai transaction có thể cùng nhìn thấy trạng thái chưa có cycle rồi thay đổi hai cạnh tạo cycle khi commit nếu không có chiến lược khóa/serializable transaction phù hợp. Vì vậy cần **kiểm tra hậu cập nhật toàn bộ cây** và giám sát pipeline, không phụ thuộc hoàn toàn vào kiểm tra trước khi ghi của ứng dụng.

## 8. Java 17: kiểm tra đường tổ tiên có chặn chu trình

Java phù hợp cho quality gate trước publish hoặc dịch vụ quản lý cây. Ví dụ nhận **toàn bộ snapshot theo tenant**, kiểm tra khóa trùng trước, rồi đi theo chuỗi cha từ mỗi node. Không dùng đệ quy Java không giới hạn vì có thể tràn stack ở dữ liệu lỗi; đoạn mã dùng **vòng lặp** và tập node đã thăm.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class HierarchyQualityValidator {
    public enum Status {
        PASS, DEPTH_EXCEEDED, ORPHAN,
        CROSS_TENANT_PARENT, SELF_LOOP, CYCLE,
        NOT_EVALUATED
    }

    public record Key(String tenantId, String nodeId) {}

    public record Node(
        String tenantId, String nodeId, String parentNodeId
    ) {
        public Key key() {
            return new Key(tenantId, nodeId);
        }
    }

    public record Result(
        Key key, Status status, Integer depthToRoot,
        String reasonCode, List<String> ancestorPath
    ) {}

    private static boolean present(String text) {
        return text != null && !text.isBlank();
    }

    private static List<String> pathWith(
        LinkedHashSet<String> visited, String next
    ) {
        List<String> path = new ArrayList<>(visited);
        path.add(next);
        return List.copyOf(path);
    }

    private static Result evaluateOne(
        Node start,
        Map<Key, Node> byKey,
        Map<String, Set<String>> tenantsByNodeId,
        int maxDepth,
        int maxScanHops
    ) {
        LinkedHashSet<String> visited = new LinkedHashSet<>();
        visited.add(start.nodeId());
        Node current = start;
        int hops = 0;

        while (true) {
            String parentId = current.parentNodeId();
            if (parentId == null) {
                if (hops > maxDepth) {
                    return new Result(
                        start.key(), Status.DEPTH_EXCEEDED,
                        hops, "DEPTH_EXCEEDED", List.copyOf(visited));
                }
                return new Result(
                    start.key(), Status.PASS,
                    hops, "OK", List.copyOf(visited));
            }
            if (parentId.equals(current.nodeId())) {
                return new Result(
                    start.key(), Status.SELF_LOOP, null,
                    "SELF_LOOP", pathWith(visited, parentId));
            }
            if (visited.contains(parentId)) {
                return new Result(
                    start.key(), Status.CYCLE, null,
                    "CYCLE", pathWith(visited, parentId));
            }

            Key parentKey = new Key(start.tenantId(), parentId);
            Node parent = byKey.get(parentKey);
            if (parent == null) {
                boolean foundElsewhere = tenantsByNodeId
                    .getOrDefault(parentId, Set.of())
                    .stream()
                    .anyMatch(t -> !t.equals(start.tenantId()));
                Status status = foundElsewhere
                    ? Status.CROSS_TENANT_PARENT : Status.ORPHAN;
                return new Result(
                    start.key(), status, null, status.name(),
                    pathWith(visited, parentId));
            }

            if (hops >= maxScanHops) {
                return new Result(
                    start.key(), Status.NOT_EVALUATED,
                    null, "SCAN_LIMIT", List.copyOf(visited));
            }
            visited.add(parentId);
            hops++;
            current = parent;
        }
    }

    public static List<Result> validate(
        List<Node> snapshot, int maxDepth, int maxScanHops
    ) {
        Objects.requireNonNull(snapshot);
        if (maxDepth < 0 || maxScanHops < 1) {
            throw new IllegalArgumentException(
                "maxDepth >= 0 and maxScanHops >= 1 required");
        }

        Map<Key, Node> byKey = new HashMap<>();
        Map<String, Set<String>> tenantsByNodeId = new HashMap<>();

        for (Node node : snapshot) {
            Objects.requireNonNull(node);
            if (!present(node.tenantId())
                    || !present(node.nodeId())
                    || (node.parentNodeId() != null
                        && !present(node.parentNodeId()))) {
                throw new IllegalArgumentException(
                    "Invalid hierarchy key: inspect input before checking");
            }
            if (byKey.putIfAbsent(node.key(), node) != null) {
                throw new IllegalArgumentException(
                    "Duplicate node key in snapshot: " + node.key());
            }
            tenantsByNodeId
                .computeIfAbsent(node.nodeId(), k -> new HashSet<>())
                .add(node.tenantId());
        }

        List<Result> results = new ArrayList<>();
        for (Node node : snapshot) {
            results.add(evaluateOne(
                node, byKey, tenantsByNodeId, maxDepth, maxScanHops));
        }
        results.sort(
            Comparator.comparing((Result r) -> r.key().tenantId())
                .thenComparing(r -> r.key().nodeId()));
        return List.copyOf(results);
    }
}
```

### 8.1. Cách sử dụng

```java
import java.util.List;

class Demo {
    public static void main(String[] args) {
        var nodes = List.of(
            new HierarchyQualityValidator.Node("T1", "R1", null),
            new HierarchyQualityValidator.Node("T1", "A", "R1"),
            new HierarchyQualityValidator.Node("T1", "B", "A"),
            new HierarchyQualityValidator.Node("T1", "C", "B"),
            new HierarchyQualityValidator.Node("T1", "C2", "C"),
            new HierarchyQualityValidator.Node("T1", "D", "R1"),
            new HierarchyQualityValidator.Node("T1", "E", "X"),
            new HierarchyQualityValidator.Node("T1", "F", "G"),
            new HierarchyQualityValidator.Node("T1", "G", "H"),
            new HierarchyQualityValidator.Node("T1", "H", "F"),
            new HierarchyQualityValidator.Node("T1", "I", "I"),
            new HierarchyQualityValidator.Node("T2", "R2", null),
            new HierarchyQualityValidator.Node("T2", "K", "R2"),
            new HierarchyQualityValidator.Node("T2", "L", "K"),
            new HierarchyQualityValidator.Node("T2", "J", "R1")
        );

        var results = HierarchyQualityValidator.validate(
            nodes, 3, 100);
        results.forEach(System.out::println);
        // 8 PASS; 1 DEPTH_EXCEEDED; 1 ORPHAN;
        // 1 CROSS_TENANT_PARENT; 3 CYCLE; 1 SELF_LOOP.
    }
}
```

### 8.2. Ý nghĩa và giới hạn triển khai

1. `Map<Key,Node>` bảo đảm parent lookup dùng **cả tenant lẫn node ID**. `Map<String,Node>` chỉ theo mã danh mục có thể ghép nhầm hai tenant.
2. Nếu gặp node đã có trong `visited`, không tiếp tục vòng lặp; `ancestorPath` giữ dấu vết để điều tra.
3. `hops` đếm cạnh từ node xuất phát đến gốc; chỉ gán `depthToRoot` khi **đã đến gốc**. Node orphan và cycle có depth null, không phải depth 0.
4. Khi chạm `maxScanHops`, trả `NOT_EVALUATED`; **không đánh PASS** chỉ vì không thấy vòng lặp trong đoạn đã quét.
5. Lỗi **duplicate key hoặc metadata thiếu** là lỗi preflight nên hàm ném ngoại lệ, không cố chọn một node rồi tiếp tục. Trong pipeline sản xuất, nên bắt lỗi ở orchestration, ghi `FAIL` cho rule input tương ứng và `NOT_EVALUATED` cho hierarchy rule phụ thuộc.
6. Nếu có cùng `nodeId` ở nhiều tenant, nhãn cross-tenant chỉ là **candidate** trừ khi nguồn có định danh parent toàn cục. Bộ ví dụ giả định mã duy nhất toàn cục để giải thích kết quả.
7. Độ phức tạp của vòng quét là tổng độ dài đường lên gốc cho mọi node, có thể lớn với cây sâu. Với dữ liệu lớn cần memoization/trạng thái DFS, cache root/depth đã xác minh hoặc xử lý theo phân vùng; không dùng cap để làm tăng giả tạo tỷ lệ pass.

**Kiểm thử SQL/Java:** cần chạy cùng *golden dataset*, chuẩn hóa khóa như nhau, dùng cùng snapshot/as-of, quy ước root depth 0, max depth 3 và ngưỡng quét. Một khoảng trắng thừa, case-folding hoặc Unicode normalization khác nhau có thể khiến một implementation tìm thấy parent còn implementation kia báo orphan; phải quy định contract khóa trước khi đối soát kết quả hai phía.

## 9. Quan hệ cha–con có hiệu lực theo thời gian

Trong hệ thống thực, parent có thể thay đổi theo thời gian. Ví dụ danh mục `A` chuyển từ `R1` sang `R2` lúc 01/01, còn báo cáo tháng 12 cần phản ánh cấu trúc cũ.

Khi đó không đủ dùng duy nhất `updated_at`:

```text
category_hierarchy_history(
    tenant_id,
    category_id,
    parent_category_id,
    valid_from,
    valid_to,
    recorded_at,
    hierarchy_version
)
```

Tại thời điểm `:as_of`, chọn bản có:

\[
\mathrm{valid\_from}\leq \mathrm{as\_of}
<\mathrm{valid\_to}
\]

với `valid_to IS NULL` được hiểu là chưa có mốc kết thúc. Nếu cần tái hiện **thông tin đã biết ở lần kiểm toán**, còn phải cố định `recorded_at`/knowledge cutoff hoặc version phát hành.

### 9.1. Lỗi temporal thường gặp

- Cha và con đều tồn tại trong lịch sử, nhưng **không có hiệu lực cùng lúc**.
- Hai phiên bản quan hệ của cùng node có **khoảng hiệu lực chồng nhau**, làm một node có hai cha ở cùng thời điểm.
- Quan hệ mới tạo cycle chỉ trong một giai đoạn; một snapshot khác hoàn toàn hợp lệ.
- Parent đã bị soft-delete hoặc chuyển trạng thái inactive nhưng vẫn được JOIN từ bản con active.
- CDC đến muộn khiến một snapshot thiếu parent dù parent sẽ xuất hiện sau đó.

Để tránh kết luận sai:

1. Cố định `snapshot_id` hoặc `as_of + knowledge_cutoff`.
2. Xác minh **một bản quan hệ hiệu lực cho mỗi (tenant,node)** ở thời điểm đánh giá.
3. Xây một adjacency list **đã chốt** trước khi chạy traversal.
4. Nếu snapshot chưa đầy đủ theo watermark/manifest, trả `NOT_EVALUATED / SNAPSHOT_INCOMPLETE` thay vì tự gắn orphan.
5. Nếu đánh giá lại khi có sự kiện đến muộn, tạo run/version mới; không xóa mất kết quả đã công bố của lần chạy trước.

### 9.2. SQL kiểm tra phiên bản chồng hiệu lực

Với bảng lịch sử đã quản trị, kiểm tra hai phiên bản có cùng node và thời gian giao nhau (nửa mở):

```sql
SELECT
    a.tenant_id,
    a.category_id,
    a.valid_from AS a_from, a.valid_to AS a_to,
    b.valid_from AS b_from, b.valid_to AS b_to
FROM category_hierarchy_history AS a
JOIN category_hierarchy_history AS b
  ON a.tenant_id = b.tenant_id
 AND a.category_id = b.category_id
 AND a.hierarchy_version = b.hierarchy_version
 AND a.valid_from < b.valid_from
 AND a.valid_from < COALESCE(
     b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from < COALESCE(
     a.valid_to, 'infinity'::timestamptz)
WHERE a.hierarchy_version = :hierarchy_version;
```

Để query cặp ở trên không bỏ các trường hợp **hai dòng cùng `valid_from`**, cần thêm ràng buộc duy nhất `(hierarchy_version,tenant_id,category_id,valid_from)` hoặc kiểm tra duplicate riêng. Kiểm tra `valid_to > valid_from` khi có `valid_to`, không coi khoảng hiệu lực rỗng là một trạng thái thông thường.

**Không áp cứng SQL đối soát theo snapshot hiện hành lên dữ liệu lịch sử chưa được phân giải phiên bản**, vì có thể biến nhiều quan hệ theo thời gian thành duplicate và tạo lỗi cycle giả.

## 10. Metric đúng: số nút lỗi khác số cạnh lỗi

Một lỗi liên kết có thể lan xuống cả nhánh. Nếu parent `E → X` không tồn tại và có 100 nút con/cháu dưới `E`, ta có thể có **một cạnh gốc bị sai** nhưng **101 nút không tới được root**.

| Chỉ số | Tử số | Mẫu số | Câu hỏi trả lời |
|---|---|---|---|
| **Parent-link violation rate** | Số cạnh cha trực tiếp sai theo rule | Số node có parent bắt buộc | Bao nhiêu liên kết trực tiếp không hợp lệ? |
| **Orphan node rate** | Node có parent trực tiếp không tìm thấy | Node có parent khác null đã đánh giá | Mức lỗi tham chiếu trực tiếp? |
| **Cycle-affected node rate** | Node có chuỗi tổ tiên chứa chu trình | Node kỳ vọng đã được đánh giá chuỗi tổ tiên | Bao nhiêu node không thể đạt root vì cycle? |
| **Depth-exceeded rate** | Node đến được root nhưng depth vượt ngưỡng | Node đến được root và có depth đáng tin | Cây có bao nhiêu nút quá sâu? |
| **Hierarchy valid-node rate** | Node `PASS` tất cả yêu cầu phân cấp bắt buộc | Node kỳ vọng đã đủ điều kiện đánh giá | Bao nhiêu nút có cấu trúc hợp lệ? |
| **Evaluation coverage** | Node có kết luận `PASS` hoặc `FAIL` | Toàn bộ node kỳ vọng từ manifest | Có đánh giá được toàn bộ tập không? |
| **Root-policy compliance** | Tenant có số gốc đạt policy | Tenant được kỳ vọng | Cấu trúc root theo phạm vi có đúng không? |
| **Batch/snapshot presence** | Snapshot/partition nhận đủ | Snapshot/partition theo lịch | Có thiếu cả một phần cây không? |

Trong bộ 15 node, nếu mọi node đều đã được đánh giá:

\[
\mathrm{ValidNodeRate} = 8/15 \approx 53{,}33\%
\]

\[
\mathrm{InvalidNodeRate} = 7/15 \approx 46{,}67\%
\]

Nhưng **không được suy** số cạnh sai cũng bằng 7: ba node trong chu trình có thể là ba cạnh cấu thành một cycle, và một hậu duệ hợp lệ về cạnh trực tiếp vẫn bị ảnh hưởng bởi ancestor lỗi. Cần thống nhất **đơn vị đếm** trước khi cộng KPI.

### 10.1. Tổng hợp SQL từ kết quả đã lưu

Giả sử `dq_hierarchy_expected_nodes` có một dòng duy nhất theo `(run_id,tenant_id,category_id)`. `dq_hierarchy_results` có tối đa một kết quả cuối cho mỗi node, `rule_version` và run:

```sql
WITH expected AS (
    SELECT tenant_id, category_id
    FROM dq_hierarchy_expected_nodes
    WHERE run_id = :run_id
),
results AS (
    SELECT tenant_id, category_id, outcome, reason_code
    FROM dq_hierarchy_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.tenant_id, e.category_id,
        r.outcome, r.reason_code
    FROM expected AS e
    LEFT JOIN results AS r
      ON r.tenant_id = e.tenant_id
     AND r.category_id = e.category_id
)
SELECT
    tenant_id,
    COUNT(*) AS expected_nodes,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_EVALUATED'
           OR outcome IS NULL
    ) AS not_evaluated_or_missing,
    COUNT(*) FILTER (
        WHERE reason_code IN ('CYCLE', 'SELF_LOOP')
    ) AS cycle_affected_nodes,
    COUNT(*) FILTER (
        WHERE reason_code = 'DEPTH_EXCEEDED'
    ) AS over_depth_nodes,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (
                WHERE outcome IN ('PASS','FAIL')
            ), 0
        ), 2
    ) AS failure_rate_evaluated_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS coverage_pct
FROM joined
GROUP BY tenant_id
ORDER BY tenant_id;
```

**Cần kiểm tra hai chiều:** kết quả thiếu so với expected là `NOT_EVALUATED` về coverage; kết quả **không thuộc** expected cũng cần anti-join riêng để phát hiện key ngoài manifest. Nếu `expected_nodes = 0`, tỷ lệ trả `NULL/N/A` thay vì mặc định 100%. Bảng kết quả phải có uniqueness thực, không để retry nhân số hàng sau JOIN.

## 11. Giám sát pipeline, nguyên nhân gốc và quality gate

```mermaid
flowchart LR
    A["Raw hierarchy + manifest"] --> B["Kiểm tra keys, snapshot, version"]
    B --> C["Build adjacency list theo tenant"]
    C --> D["Kiểm tra parent, cycle, root, depth"]
    D --> E{"Kết quả?"}
    E -->|PASS| F["Curated hierarchy + downstream use"]
    E -->|FAIL| G["Quarantine/cảnh báo + affected subtree"]
    E -->|NOT_EVALUATED| H["Điều tra source/manifest/scan limit"]
    G --> I["Sửa tại owner có thẩm quyền"]
    H --> I
    I --> J["Replay idempotent và so sánh version"]
    J --> C
    F --> K["Metrics, coverage và SLA"]
    G --> K
    H --> K
```

### 11.1. Phân luồng theo mã lỗi

| Reason code | Điều tra | Hành động gợi ý |
|---|---|---|
| `ORPHAN` | Parent bị nhập sai, đã xóa hay partition chưa tải? | Xác minh snapshot/manifest; sửa khóa theo nguồn có thẩm quyền. |
| `CROSS_TENANT_PARENT` | Nhầm tenant, identity mapping hoặc có mã trùng? | Chặn liên kết xuyên tenant nếu cấm; kiểm tra định danh toàn cục. |
| `SELF_LOOP` | Mapping `parent_id = category_id` hoặc lỗi form. | Cách ly node, yêu cầu sửa quan hệ. |
| `CYCLE` | Chu trình nhiều nút, có thể do thay đổi đồng thời các cạnh. | Xác định cạnh tạo chu trình, khóa publish phần ảnh hưởng. |
| `DEPTH_EXCEEDED` | Phân cấp vượt mức hỗ trợ UI/báo cáo/ACL. | Đề xuất tái cấu trúc với owner, không tự cắt bớt cha. |
| `DUPLICATE_NODE_KEY` | CDC/retry hoặc tồn tại hai bản snapshot. | Phân giải phiên bản theo contract, không chọn ngẫu nhiên. |
| `SNAPSHOT_INCOMPLETE` | Parent chưa đến, watermark thiếu, manifest không khớp. | Tạm đánh `NOT_EVALUATED`, theo dõi SLA và replay. |
| `NOT_EVALUATED_SCAN_LIMIT` | Cây quá sâu, vòng dài hơn giới hạn hoặc dữ liệu bất thường. | Chạy thuật toán sâu hơn/giải pháp chuyên biệt; không đánh pass. |

### 11.2. Bằng chứng tối thiểu

Một kết quả hierarchy rule nên có:

```text
run_id / snapshot_id / as_of / knowledge_cutoff
tenant_id / category_id / parent_category_id
rule_id / rule_version / max_depth / max_scan_hops
outcome / reason_code
ancestor_path / root_id (nếu xác định được)
depth_to_root (nếu hợp lệ về đường tới gốc)
root_cause_node / affected_subtree_count
source_system / raw_payload_reference / checked_at / owner
```

`ancestor_path` rất hữu ích để điều tra nhưng với cây lớn hoặc dữ liệu nhạy cảm, nên lưu tham chiếu, path rút gọn hoặc fingerprint thay vì đẩy toàn bộ danh sách tổ tiên lên dashboard công khai. Lưu version và điều kiện quét để tái hiện kết quả.

### 11.3. Các dấu hiệu bất thường cần theo dõi

1. **Orphan tăng sau khi cập nhật danh mục:** có thể parent đến trễ, bị soft-delete hoặc đổi ID ở nguồn.
2. **Cycle xuất hiện sau đợt thay đổi hàng loạt:** kiểm tra upsert/concurrency và quy trình phê duyệt thay parent.
3. **Depth distribution dịch chuyển:** một team thêm các tầng mới vượt giới hạn giao diện hoặc policy phân quyền.
4. **Cross-tenant parent tăng:** có thể sai mapping tenant hoặc nguồn trộn partition.
5. **Coverage giảm nhưng tỷ lệ FAIL giảm:** nhiều node chưa được đánh giá, không phải chất lượng cải thiện.
6. **Snapshot rỗng hoặc thiếu một nhánh lớn:** chỉ kiểm tra trên những node đã nhận sẽ không phát hiện; cần manifest/expected keys.

Quality gate có thể quy định **không công bố** danh mục có cycle hoặc cross-tenant cho luồng phân quyền, vì hậu quả có thể nghiêm trọng; với lỗi depth ở một cây phân loại ít quan trọng, có thể quarantine subtree và vẫn công bố các nhánh còn lại với nhãn rõ ràng. Quyết định cần dựa trên **mục đích sử dụng** và mức tác động, không tự áp một ngưỡng duy nhất cho toàn bộ hệ thống.

## 12. Bài thực hành

### Bài 1 — Phân loại 15 nút

Dùng bộ dữ liệu ở mục 4 và quy ước gốc depth 0, `max_depth = 3`:

1. Xác định các nút có đường về gốc hợp lệ; ghi độ sâu.
2. Chỉ ra nút mồ côi, nút tham chiếu sang tenant khác, self-loop, chu trình ba nút và nhánh vượt độ sâu.
3. Nếu truy vấn chỉ `WITH RECURSIVE` từ hai gốc `R1` và `R2` đi xuống, những nút nào không thể được xác nhận? Vì sao đây không phải bằng chứng chúng không tồn tại?
4. Tính valid-node rate, invalid-node rate và tỷ lệ nút bị ảnh hưởng bởi cycle/self-loop.
5. Nêu sự khác biệt giữa **lỗi cạnh trực tiếp** và **nút không thể tới gốc** khi thêm nút `M → F`.

### Bài 2 — SQL kiểm tra trường hợp khó

1. Viết PostgreSQL `LEFT JOIN` để phát hiện `E → X` và `J → R1`, luôn dùng `tenant_id` trong khóa join.
2. Dùng `WITH RECURSIVE` đi **từ từng node lên parent**, lưu `visited`, phát hiện vòng `F → G → H → F`.
3. Đổi giới hạn quét từ 100 xuống 2. Một số nhánh có thể chưa đến gốc; giải thích vì sao phải đánh `NOT_EVALUATED_SCAN_LIMIT` chứ không tự nhận PASS.
4. Tạo hai dòng có cùng `(tenant_id, category_id)` nhưng parent khác nhau. Vì sao bước preflight phải chặn trước recursion?
5. Kiểm tra trường hợp parent là `NULL`, `''` và `'   '`; đề xuất chính sách phân biệt root thật với input sai.

### Bài 3 — Đổi parent theo thời gian

Giả sử trong snapshot cũ `T1/B → A`. Ngày 11/12, một cập nhật mới đổi `B → C2` trong khi `C2 → C → B`.

1. Vì sao thay đổi này tạo chu trình, dù parent `C2` tồn tại?
2. Phân biệt kiểm tra trên snapshot 10/12 và snapshot sau 11/12: cùng một nút có thể có trạng thái khác nhau không?
3. Nếu parent được nạp muộn 30 phút do CDC, cần kiểm tra yếu tố completeness/timeliness nào trước khi gắn orphan?
4. Đề xuất cách lưu `valid_from`, `valid_to`, `recorded_at` và `hierarchy_version` để reproduce và re-evaluate không ghi đè lịch sử.

### Bài 4 — Java, metric và quality gate

1. Chạy `HierarchyQualityValidator.validate(nodes, 3, 100)` với mười lăm nút. Kiểm tra kết quả và số nút mỗi trạng thái.
2. Đảo thứ tự `List<Node>`. Kết quả theo khóa có đổi không? Vì sao một thuật toán dựa trên thứ tự vật lý input là nguy hiểm?
3. Thêm `T1/M → F` và `T1/N → E`. Kết quả của `M` và `N` là gì? Hai lỗi có cùng root cause như các node gốc không?
4. Tạo dữ liệu thiếu cả một partition tenant, để input chỉ còn T1. Vì sao `8/11` hoặc `5/11` tính từ các dòng nhận được không thể là chỉ số hoàn chỉnh cho cả hai tenant?
5. Thiết kế bảng kết quả lưu `rule_id, rule_version, snapshot_id, category_id, outcome, reason, ancestor_path` và một chỉ số **coverage trên expected nodes**.

### Đáp án và giải thích

**Bài 1:**

| Trạng thái | Nút |
|---|---|
| `PASS` | `T1/R1` (0), `A` (1), `B` (2), `C` (3), `D` (1); `T2/R2` (0), `K` (1), `L` (2). |
| `DEPTH_EXCEEDED` | `T1/C2` (depth 4). |
| `ORPHAN` | `T1/E`. |
| `CROSS_TENANT_PARENT` | `T2/J`. |
| `CYCLE` | `T1/F,G,H`. |
| `SELF_LOOP` | `T1/I`. |

`PASS = 8/15 ≈ 53,33%`; `FAIL = 7/15 ≈ 46,67%`; nút bị ảnh hưởng cycle/self-loop là `4/15 ≈ 26,67%`. Nếu chỉ bắt đầu từ gốc, phần `F/G/H/I` và các node không nối gốc sẽ không được duyệt; traversal không tìm thấy từ gốc **không** chứng minh những nút đó không có trong snapshot.

**Bài 2:** `E` không có `X`; `J` trỏ mã chỉ có ở tenant T1. `DENSE_RANK`/`DISTINCT` không liên quan giải quyết chu trình nếu chưa kiểm tra khóa; cần đi từng cạnh cha và giữ `visited`. Giới hạn quét nhỏ chỉ đưa ra **kết luận chưa đủ dữ kiện**, không làm node được xem là hợp lệ.

**Bài 3:** nếu thay `B → C2`, chuỗi `B → C2 → C → B` là một chu trình mới; kiểm tra snapshot cũ vẫn có thể PASS cho `B`. Snapshot mới phải có `hierarchy_version` và hiệu lực được chốt; không đánh nhầm parent chưa đến là orphan khi manifest/watermark chưa hoàn tất.

**Bài 4:** Java cho 8 `PASS`, 1 `DEPTH_EXCEEDED`, 1 `ORPHAN`, 1 `CROSS_TENANT_PARENT`, 3 `CYCLE`, 1 `SELF_LOOP`; đảo thứ tự input không đổi kết quả đã sắp theo khóa. `M → F` bị `CYCLE` vì ancestor tham gia cycle, còn `N → E` bị `ORPHAN` vì đường đi dẫn tới parent `X` không tồn tại. Với expected population vẫn là 15 nhưng mới nhận 11 nút T1, **coverage toàn tập tối đa 11/15** trước khi xét số node đánh giá thành công; không dùng tỷ lệ chỉ trên những node đã nhận để chứng nhận toàn dataset.

## 13. Checklist triển khai kiểm tra cha–con vào DATA_QUALITY

1. **Định nghĩa cấu trúc:** tree, forest hay DAG; số gốc cho phép, tối đa mấy cha và depth tính từ 0 hay 1.
2. **Chốt grain:** tenant, node ID, snapshot/as-of, hierarchy version và expected node population.
3. **Xác minh khóa trước:** không null/rỗng, không duplicate, không chọn ngẫu nhiên hai phiên bản cùng key.
4. **Kiểm tra parent trong đúng phạm vi:** composite key theo tenant và các ràng buộc nguồn/tổ chức được công bố.
5. **Phát hiện cycle từ mọi nút:** đi theo ancestor path, không chỉ duyệt từ root; tự tham chiếu và chu trình nhiều nút đều phải được xử lý.
6. **Độ sâu chỉ đo khi đến gốc:** phân biệt `DEPTH_EXCEEDED` với `NOT_EVALUATED_SCAN_LIMIT`, orphan hoặc cycle.
7. **Có kế hoạch temporal:** hiệu lực cha/con, soft delete, snapshot cutoff, watermark và late-arriving updates.
8. **Giữ reason và lineage:** node, parent, root-cause path, depth, scope, rule version, run và tham chiếu raw.
9. **Đo đúng mẫu số:** tỷ lệ cạnh lỗi, node bị ảnh hưởng, valid-node rate, coverage trên expected nodes, root policy và missing partition.
10. **Sẵn sàng vận hành:** quality gate, quarantine subtree, owner xử lý, cảnh báo bất thường, replay idempotent và so sánh phiên bản trước–sau.

**Ghi nhớ:** Để kiểm tra quan hệ cha–con đáng tin cậy, phải chứng minh **parent tồn tại trong đúng phạm vi**, **mọi đường tổ tiên đi đến gốc mà không lặp**, và **độ sâu không vượt ngưỡng nghiệp vụ**. Kiểm tra khóa ngoại đơn lẻ không phát hiện hết chu trình hoặc nhánh quá sâu; duyệt từ gốc đơn thuần có thể bỏ qua các thành phần lỗi không nối gốc. Khi kết hợp recursive SQL, Java, snapshot đầy đủ, phân loại lỗi và quality gate, hệ thống DATA_QUALITY mới có thể đo và khắc phục toàn vẹn liên kết mà không đánh mất bằng chứng lịch sử.
