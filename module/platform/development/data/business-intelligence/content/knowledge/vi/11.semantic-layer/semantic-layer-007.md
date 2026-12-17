# Kiểm soát khả năng truy cập dữ liệu theo người dùng và đơn vị

Trong **Business Intelligence (BI)**, báo cáo dùng chung phải trả lời đúng câu hỏi kinh doanh **và** chỉ hiển thị phần dữ liệu mà người xem được phép sử dụng. Một trưởng cửa hàng thường được xem doanh số cửa hàng mình; quản lý vùng có thể xem nhiều cửa hàng; bộ phận tài chính có thể xem những chỉ số khác với nhân viên bán hàng. Nếu mỗi dashboard tự thêm một bộ lọc tùy ý, người dùng có thể thấy dữ liệu vượt quyền qua báo cáo khác, chức năng xuất dữ liệu hoặc truy vấn trực tiếp.

**Lớp ngữ nghĩa (semantic layer)** là nơi đưa ra tên gọi, quan hệ, công thức chỉ số và quy tắc phân tích thống nhất cho các công cụ như Excel, Power BI, Tableau hoặc Looker. Trong kiến trúc BI, lớp này cũng là **một điểm thực thi hoặc điều phối chính sách truy cập**, phối hợp với hệ thống danh tính và cơ chế bảo vệ ở cơ sở dữ liệu. Bài học tập trung vào cách **kiểm soát khả năng truy cập dữ liệu theo người dùng và đơn vị tổ chức** mà vẫn giữ công thức KPI nhất quán.

Sau bài này, bạn có thể:

- Phân biệt **xác thực danh tính**, **phân quyền xem dữ liệu**, **lọc nghiệp vụ** và **giới hạn truy cập ở tầng dữ liệu**.
- Thiết kế **bảng ánh xạ người dùng ↔ đơn vị được xem** cho cả người chỉ được xem một đơn vị và người được xem nhiều đơn vị.
- Hiểu và triển khai **Row-Level Security (RLS)**, kết hợp kiểm soát cột/đối tượng và quyền sử dụng báo cáo.
- Tránh rò rỉ dữ liệu do khóa đơn vị trùng giữa các pháp nhân, bảng tổng hợp không mang chiều phân quyền, quan hệ sai hoặc quyền truy cập nguồn vượt mức.
- Kiểm tra kết quả theo từng danh tính, quản lý thay đổi quyền và lưu dấu kiểm toán khi sử dụng Power BI, Tableau, Looker hoặc Excel.

## 1. Vì sao bộ lọc dashboard không đủ để bảo vệ dữ liệu?

Giả sử dashboard có bộ lọc **Đơn vị = Cửa hàng A**. Người quản lý nhìn thấy doanh số A, nhưng bảng fact bên dưới vẫn chứa doanh số B và C. Nếu bộ lọc chỉ nằm trên trang báo cáo, người đó có thể:

- Mở một trang khác hoặc sử dụng chức năng xem chi tiết mà tác giả quên đặt bộ lọc.
- Dùng quyền truy vấn mô hình để lấy thêm trường, chạy PivotTable hoặc một báo cáo khác.
- Tải dữ liệu, kết nối Excel hoặc tự tạo biểu đồ từ cùng dataset nếu quyền được cấp.
- Truy vấn trực tiếp bảng nguồn, nếu tài khoản của họ cũng có quyền đọc bảng này.

Bộ lọc giao diện (*slicer*, filter của worksheet, điều kiện trên một biểu đồ) dùng để **phân tích**; nó không tự tạo một **ranh giới bảo mật**. Chính sách bảo mật phải được áp dụng ở tầng xử lý truy vấn hoặc nguồn dữ liệu tin cậy, đồng thời ngăn người xem truy cập đường dữ liệu thay thế không được kiểm soát.

### 1.1. Bốn lớp kiểm soát cần phân biệt

| Cơ chế | Câu hỏi được giải quyết | Ví dụ | Giới hạn |
|---|---|---|---|
| **Xác thực (authentication)** | Người đang truy cập là ai? | Tài khoản đã đăng nhập SSO; danh tính từ hệ thống quản lý người dùng. | Biết danh tính **chưa** nói người đó được xem đơn vị nào. |
| **Phân quyền chức năng (authorization)** | Người đó được mở báo cáo, tạo nội dung, quản trị hay xuất dữ liệu không? | Nhân viên chỉ có quyền xem; nhóm BI có quyền thiết kế mô hình. | Cho phép mở báo cáo **chưa** đủ để hạn chế từng dòng dữ liệu. |
| **RLS — bảo mật theo dòng** | Dòng dữ liệu nào người đó được phép truy vấn? | Người dùng A chỉ thấy giao dịch đơn vị A. | Không tự che trường nhạy cảm nằm trong **những dòng được phép**. |
| **Bảo vệ trường/đối tượng** | Bảng, cột, chỉ số nào được phép sử dụng? | Chỉ tài chính xem `unit_cost`, biên lợi nhuận; nhân viên chỉ xem doanh số. | Cần phối hợp với RLS nếu cùng trường chứa dữ liệu của nhiều đơn vị. |

Quy tắc điển hình: **xác thực danh tính → xác định phạm vi đơn vị được cấp → áp chính sách trên dữ liệu → tính KPI trên phần dữ liệu được phép → hiển thị báo cáo**. Nếu người dùng không có quyền nào, mặc định trả **không có dòng dữ liệu được phép** (*deny by default*), chứ không mở toàn bộ dữ liệu.

```mermaid
flowchart LR
    A[Người dùng đăng nhập] --> B[Danh tính tin cậy / SSO]
    B --> C[Danh sách quyền đơn vị]
    D[(Fact và Dimension)] --> E[Truy vấn có bảo vệ]
    C --> E
    E --> F[Measure và KPI]
    F --> G[Dashboard / Excel / API]
    H[Kiểm soát cột / xuất dữ liệu] --> G
    I[Giám sát và nhật ký quyền] -.-> C
    I -.-> E
```

## 2. Đơn vị truy cập là một khái niệm dữ liệu, không chỉ là tên phòng ban

Trong doanh nghiệp, “đơn vị” có thể là **cửa hàng, chi nhánh, vùng, công ty con, pháp nhân, trung tâm chi phí hoặc đơn vị vận hành**. Cần chọn một **khóa ổn định** cho phạm vi phân quyền, thay vì dùng tên hiển thị có thể trùng hoặc đổi theo thời gian.

Ví dụ mô hình bán hàng:

```text
dim_org
  tenant_id       -- định danh pháp nhân/tenant
  org_id          -- mã đơn vị trong tenant
  org_key         -- khóa duy nhất toàn mô hình
  org_name
  parent_org_key  -- nếu có phân cấp

fact_sales
  sale_id         -- khóa duy nhất của sự kiện bán
  tenant_id
  org_id
  org_key         -- tham chiếu tới dim_org
  sale_date_local
  net_amount

security_user_org
  user_subject    -- định danh người dùng lấy từ nguồn tin cậy
  tenant_id
  org_id
  valid_from      -- ngày bắt đầu hiệu lực
  valid_to        -- ngày hết hiệu lực (không bao gồm; NULL = còn hiệu lực)
  grant_source    -- lý do/cấp phê duyệt quyền
```

Trong hệ thống **đa tenant**, `org_id='A'` ở công ty `T01` có thể khác `org_id='A'` ở công ty `T02`. Điều kiện an toàn phải khớp **cả `(tenant_id, org_id)`** hoặc khóa `org_key` duy nhất toàn bộ hệ thống. Chỉ nối theo tên cửa hàng hoặc `org_id` sẽ có nguy cơ lộ giao dịch của tenant khác.

Để hỗ trợ quản trị, bảng `security_user_org` còn có thể lưu `granted_by`, `granted_at`, `revoked_at`, `policy_version` và mã nhóm/role nguồn. Không tự suy ra một người được xem tất cả đơn vị chỉ vì email có đuôi của công ty.

### 2.1. Quan hệ trong mô hình sao

```mermaid
erDiagram
    DIM_ORG ||--o{ FACT_SALES : "org_key"
    DIM_DATE ||--o{ FACT_SALES : "date_key"
    DIM_ORG ||--o{ USER_ORG_ACCESS : "org_key"
    USER_PRINCIPAL ||--o{ USER_ORG_ACCESS : "user_subject"
    DIM_ORG {
        string org_key PK
        string tenant_id
        string org_id
        string org_name
    }
    FACT_SALES {
        string sale_id PK
        string org_key FK
        date sale_date_local
        decimal net_amount
    }
    DIM_DATE {
        int date_key PK
        date calendar_date
    }
    USER_PRINCIPAL {
        string user_subject PK
        string display_name
    }
    USER_ORG_ACCESS {
        string user_subject FK
        string org_key FK
        date valid_from
        date valid_to
    }
```

`USER_ORG_ACCESS` là **bảng quyền** (*entitlement table*), không phải bảng fact để người xem tự do phân tích. Trong mô hình semantic, có thể áp điều kiện người dùng lên `DIM_ORG`; quan hệ một-nhiều từ `DIM_ORG` đến `FACT_SALES` chuyển phạm vi xuống giao dịch. Cách cài đặt cần được kiểm chứng theo công cụ và quyền thực tế: **ẩn bảng quyền khỏi danh sách trường không phải là cơ chế bảo mật**.

## 3. Ví dụ xuyên suốt: mỗi người xem một tập đơn vị khác nhau

Đây là **dữ liệu hoàn toàn giả định**, chỉ dùng cho luyện tập. Một tập doanh số tháng 7/2026 chứa giao dịch từ hai tenant. Mỗi dòng có một `sale_id` duy nhất; tiền tính bằng **nghìn đồng Việt Nam (nghìn VND)**, đã chuẩn hóa và thuộc cùng một định nghĩa doanh số hợp lệ. Ngày báo cáo từ 01/07 đến hết 02/07/2026.

### 3.1. Dữ liệu fact

| `sale_id` | `tenant_id` | `org_id` | `sale_date_local` | `net_amount` (nghìn VND) |
|---|---|---|---|---:|
| S01 | T01 | A | 01/07/2026 | 120 |
| S02 | T01 | A | 02/07/2026 | 80 |
| S03 | T01 | B | 01/07/2026 | 200 |
| S04 | T01 | B | 02/07/2026 | 50 |
| S05 | T01 | C | 01/07/2026 | 90 |
| S06 | T01 | C | 02/07/2026 | 60 |
| S07 | **T02** | **A** | 01/07/2026 | **500** |

Tổng không phân quyền: `120 + 80 + 200 + 50 + 90 + 60 + 500 = 1.100` nghìn VND. Trong đó **T01 = 600**, **T02 = 500**. Riêng T01: `A = 200`, `B = 250`, `C = 150`.

### 3.2. Bảng quyền có hiệu lực tại ngày kiểm tra

Giả sử tất cả quyền trong bảng sau bắt đầu từ `01/07/2026`, chưa hết hạn, được cấp theo quy trình đã phê duyệt. Các email `example.test` chỉ là **danh tính mô phỏng**.

| `user_subject` | Tenant được xem | Đơn vị được xem | Giải thích |
|---|---|---|---|
| `an@example.test` | T01 | A | Nhân viên phụ trách đơn vị A. |
| `binh@example.test` | T01 | B | Quản lý được xem hai đơn vị. |
| `binh@example.test` | T01 | C | Quyền thứ hai của Bình. |
| `chi@example.test` | T01 | A | Quyền thứ nhất của Chi. |
| `chi@example.test` | T01 | C | Quyền thứ hai của Chi. |
| `duong@example.test` | T02 | A | Chỉ được xem A của T02. |
| `khongco@example.test` | — | — | **Không có dòng cấp quyền**. |

Kỳ vọng khi truy vấn **cùng một KPI, cùng một ngày và cùng một nguồn fact**:

| Người xem | Phạm vi thực sự | Số dòng được xem | Doanh số được xem (nghìn VND) |
|---|---|---:|---:|
| An | T01/A | 2 | **200** |
| Bình | T01/B và T01/C | 4 | **400** |
| Chi | T01/A và T01/C | 4 | **350** |
| Dương | T02/A | 1 | **500** |
| Người không có quyền | Không đơn vị nào | 0 | **Không có dữ liệu được phép xem** |

Tổng công ty 1.100 chỉ dành cho đối tượng có **quyền tổng hợp toàn bộ phù hợp**; không được hiển thị như một KPI mặc định cho An, Bình hoặc Chi. Việc mỗi người nhìn thấy một con số khác nhau là **đúng theo phân quyền** nếu cùng một công thức được áp trên những tập dòng khác nhau.

**Kiểm tra trường hợp bẫy:** Nếu An chỉ được cấp `org_id='A'` mà truy vấn quên `tenant_id`, An sẽ có thể thấy cả S07 của T02; tổng sai thành `200 + 500 = 700`. Bảo vệ theo tổ chức trong môi trường đa tenant phải bao gồm **ranh giới tenant**.

## 4. Xác định quyền bằng bảng ánh xạ và danh tính đáng tin cậy

### 4.1. Khóa định danh người dùng

Một hệ thống có thể dùng email, tên đăng nhập, mã nhân viên hoặc mã chủ thể từ nhà cung cấp danh tính (*identity provider*). Cần chọn một giá trị **được xác thực và ổn định** làm khóa, đồng thời chuẩn hóa cách so khớp:

- `user_subject` phải đến từ **phiên đăng nhập đã xác thực**, không lấy một tham số `?user=an@example.test` do người xem tự nhập.
- Email có thể đổi khi đổi tên; mã định danh bất biến từ nhà cung cấp danh tính thường thuận lợi hơn, nếu các công cụ truy vấn hỗ trợ truyền đúng mã đó.
- Nếu dùng email/UPN, phải xác định cách chuyển chữ hoa/chữ thường, tên miền và việc thay đổi tài khoản.
- Tài khoản dịch vụ chung không tự đại diện cho từng người. Nếu nguồn chỉ thấy một tài khoản dịch vụ, phải có cơ chế truyền danh tính **được bảo vệ** hoặc áp chính sách trước khi dữ liệu rời tầng dịch vụ.

Khi người dùng thuộc nhiều nhóm, quyền có thể được suy ra từ nhóm → đơn vị. Cần chuyển các quyền đó thành **tập đơn vị hiệu lực** với khóa không trùng và có thể kiểm toán. Nếu người dùng không có bản ghi hiệu lực, chính sách phải **từ chối mặc định**.

### 4.2. Thời hạn và chính sách cấp quyền

Một quyền không nhất thiết có hiệu lực mãi mãi. Bảng ánh xạ có thể dùng khoảng **nửa mở**:

\[
\text{valid\_from} \leq \text{access\_date} < \text{valid\_to}
\]

Nếu `valid_to` là `NULL`, quyền chưa có ngày hết hạn đã biết. Khi chuyển người từ A sang B vào 03/07, cần xác định rõ **người đó được xem dữ liệu lịch sử của A nữa hay không**. Có hai câu hỏi khác nhau:

1. **Phạm vi tại lúc truy cập:** người đang đăng nhập ngày 03/07 hiện được xem đơn vị nào? Đây thường là lựa chọn mặc định cho RLS hoạt động.
2. **Phạm vi tại lúc giao dịch phát sinh:** một giao dịch ngày 01/07 thuộc đơn vị nào theo lịch sử tổ chức? Đây là thuộc tính nghiệp vụ của fact và dimension theo thời gian.

Không dùng quyền cũ để mở dữ liệu lịch sử cho nhân viên đã chuyển bộ phận nếu chính sách hiện hành không cho phép. Ngược lại, không thay đổi phân loại đơn vị của giao dịch cũ một cách âm thầm chỉ vì sơ đồ tổ chức vừa thay đổi. Cả **định danh giao dịch** lẫn **định nghĩa quyền** cần được quản lý phiên bản.

## 5. SQL: áp quyền lên dữ liệu trước khi tính KPI

Ví dụ dưới đây dùng PostgreSQL và giả định có hai bảng:

- `reporting.fact_sales(sale_id, tenant_id, org_id, sale_date_local, net_amount)` với `sale_id` duy nhất.
- `security.user_org_access(user_subject, tenant_id, org_id, valid_from, valid_to)` với quyền được quản trị bởi hệ thống đáng tin cậy.

**` :authenticated_subject ` trong ví dụ là tham số do tầng ứng dụng có trách nhiệm xác thực cung cấp**, không phải giá trị do người dùng tùy ý đưa vào câu truy vấn. Tương tự, `:access_date` là ngày dùng để xác định quyền hiệu lực theo chính sách, không phải slicer mà người xem có thể điều chỉnh.

```sql
-- PostgreSQL: truy vấn giả định được thực thi trong tầng dịch vụ đáng tin cậy.
WITH allowed_org AS (
    SELECT DISTINCT tenant_id, org_id
    FROM security.user_org_access
    WHERE LOWER(user_subject) = LOWER(:authenticated_subject)
      AND valid_from <= :access_date
      AND (valid_to IS NULL OR :access_date < valid_to)
), authorized_sales AS (
    SELECT f.sale_id, f.tenant_id, f.org_id,
           f.sale_date_local, f.net_amount
    FROM reporting.fact_sales AS f
    INNER JOIN allowed_org AS a
        ON f.tenant_id = a.tenant_id
       AND f.org_id = a.org_id
    WHERE f.sale_date_local >= DATE '2026-07-01'
      AND f.sale_date_local <  DATE '2026-07-03'
)
SELECT
    tenant_id,
    org_id,
    COUNT(*) AS sales_rows,
    SUM(net_amount) AS net_sales_thousand_vnd
FROM authorized_sales
GROUP BY tenant_id, org_id
ORDER BY tenant_id, org_id;
```

Thử `:access_date = DATE '2026-07-03'` và đổi danh tính đáng tin cậy trong **môi trường kiểm thử**:

- `an@example.test`: một dòng kết quả `T01/A`, `sales_rows = 2`, `net_sales = 200`.
- `binh@example.test`: hai dòng `T01/B = 250` và `T01/C = 150`; tổng **400**.
- `duong@example.test`: một dòng `T02/A = 500`, không có dòng của T01/A.
- `khongco@example.test`: **không có dòng kết quả**.

`DISTINCT` trong `allowed_org` tránh lặp fact khi người dùng được cấp cùng một đơn vị từ nhiều nhóm. Để đạt kết quả ổn định, nên có thêm **ràng buộc/đối soát không trùng quyền hiệu lực** tại nguồn; `DISTINCT` không thể thay thế kiểm soát chất lượng danh sách quyền.

**Ranh giới bảo mật:** Truy vấn này chỉ an toàn nếu người xem **không thể truy vấn trực tiếp** `reporting.fact_sales` mà bỏ qua điều kiện, và không thể đổi `:authenticated_subject`. Cần cấp quyền truy cập thông qua **view, API, mô hình semantic được bảo vệ hoặc row policy tại database**; người xem không nên có quyền tùy ý truy vấn bảng fact gốc. Nếu sử dụng cùng một kết nối dịch vụ cho tất cả người dùng, phải kiểm tra danh tính cuối được truyền qua đường nào và có thể bị giả mạo không.

### 5.1. Chính sách RLS ở cơ sở dữ liệu

Ở nền tảng hỗ trợ RLS như PostgreSQL, có thể để database tự lọc trên bảng. Đoạn dưới minh họa **hình dạng chính sách** khi mỗi người dùng có một **tài khoản đăng nhập database riêng**, bảng quyền có thể được chính sách tra cứu an toàn và các `GRANT` đã được cấu hình đúng:

```sql
ALTER TABLE reporting.fact_sales ENABLE ROW LEVEL SECURITY;
ALTER TABLE reporting.fact_sales FORCE ROW LEVEL SECURITY;

-- Minh họa: ánh xạ danh tính DB sang tenant/đơn vị.
-- Cần cấu hình GRANT và quyền tra cứu security.user_org_access riêng.
CREATE POLICY fact_sales_select_by_org
ON reporting.fact_sales
FOR SELECT
USING (
    EXISTS (
        SELECT 1
        FROM security.user_org_access AS a
        WHERE a.db_login = SESSION_USER
          AND a.tenant_id = fact_sales.tenant_id
          AND a.org_id = fact_sales.org_id
          AND a.valid_from <= CURRENT_DATE
          AND (a.valid_to IS NULL OR CURRENT_DATE < a.valid_to)
    )
);
```

Đây là **mẫu học tập, chưa phải script triển khai hoàn chỉnh**: bảng quyền ở ví dụ trước cần bổ sung cột `db_login`; quản trị viên còn phải thiết lập quyền `SELECT`, cơ chế tra cứu bảng quyền cho policy, vai trò có thể bỏ qua RLS, quyền của chủ bảng và cách truy cập qua view/hàm. `FORCE ROW LEVEL SECURITY` không vô hiệu hóa mọi quyền đặc biệt như superuser hoặc vai trò `BYPASSRLS`. `SESSION_USER` chỉ phù hợp khi danh tính đăng nhập DB thực sự đại diện người dùng; không dùng ví dụ này nguyên trạng nếu mọi người kết nối bằng **một tài khoản dịch vụ chung**.

Trước khi triển khai thực, cần kiểm thử bằng **đúng vai trò DB** và đường truy vấn mà dashboard dùng, bao gồm cả tài khoản nạp dữ liệu và dịch vụ xuất báo cáo. Chính sách ở database phù hợp khi có nhiều công cụ cùng truy cập một nguồn vì giảm nguy cơ một công cụ bỏ sót quy tắc.

## 6. Triển khai ở Power BI và các công cụ BI

### 6.1. Power BI: dynamic RLS theo danh tính và đơn vị

Giả sử semantic model có:

- `FactSales[org_key]` liên kết **nhiều-một** với `DimOrg[org_key]` duy nhất; hướng lọc thông thường từ `DimOrg` xuống `FactSales`.
- `UserOrgAccess[user_upn, org_key]` là danh sách quyền **đang hiệu lực** tại thời điểm refresh/quản trị, đã chuẩn hóa giá trị UPN và tạo `org_key` duy nhất toàn hệ thống (bao gồm tenant).
- Bảng `DimDate` liên kết với fact theo ngày báo cáo; bản thân lịch không quyết định quyền theo tổ chức.

Có thể tạo một vai trò RLS và đặt **bộ lọc DAX trên bảng `DimOrg`**:

```dax
VAR ViewerUPN = LOWER(USERPRINCIPALNAME())
VAR CurrentOrgKey = 'DimOrg'[org_key]
RETURN
    COUNTROWS(
        FILTER(
            'UserOrgAccess',
            LOWER('UserOrgAccess'[user_upn]) = ViewerUPN
                && 'UserOrgAccess'[org_key] = CurrentOrgKey
        )
    ) > 0
```

Logic: với mỗi đơn vị trong `DimOrg`, chỉ giữ đơn vị có dòng quyền khớp **UPN người xem**. Quan hệ đến fact sẽ lọc các giao dịch; measure:

```dax
Net Sales = SUM('FactSales'[net_amount])
Sales Rows = COUNTROWS('FactSales')
```

Với An, `Net Sales = 200`; Bình = 400; Chi = 350; Dương = 500 (nghìn VND). Một người không có bản ghi trong `UserOrgAccess` sẽ không có dòng fact được phép. Tùy cách visual hiển thị, measure trên tập không có dòng có thể trả `BLANK()` thay vì số 0; đó là trường hợp **không có quyền dữ liệu**, cần phân biệt với **đã có quyền nhưng doanh số bằng 0**.

**Những điều phải kiểm tra khi đưa vào Power BI:**

1. `org_key` là duy nhất toàn mô hình; không đặt hai tenant có cùng mã `A` vào chung khóa.
2. Quan hệ `DimOrg → FactSales` hoạt động đúng, không có bảng fact thứ hai đi đường lọc khác mà bị bỏ qua.
3. Danh sách quyền đang hiệu lực và `USERPRINCIPALNAME()` trả cùng loại định danh. Thử bằng tài khoản thật, không chỉ dựa vào kết quả “View as” trong Desktop.
4. Vai trò RLS được gán cho đúng người/nhóm ở dịch vụ và quyền workspace/dataset được kiểm soát. Người có quyền chỉnh sửa/quản trị mô hình hoặc vai trò nâng cao có thể **không bị hạn chế như Viewer**; không dựa vào RLS để hạn chế quản trị viên.
5. `UserOrgAccess` có thể chứa thông tin quyền nhạy cảm; **không cho người xem khai thác bảng ánh xạ** chỉ vì nó được ẩn trên danh sách trường. Cần chọn kiến trúc nguồn bảo vệ hoặc cơ chế kiểm soát đối tượng phù hợp.
6. Nếu quyền phải thu hồi ngay, xem xét độ trễ giữa nguồn quản trị quyền, refresh mô hình, cache và phiên đang mở; quyền thay đổi tại nguồn không tự bảo đảm mọi bản sao dữ liệu được thu hồi ngay.

Với hệ thống lớn, có thể xử lý danh sách quyền theo nhóm và phân cấp ở tầng dữ liệu, sau đó xuất một tập `user ↔ org_key` hiệu lực cho mô hình. Điều này thường dễ đối soát hơn việc lồng nhiều điều kiện tên người, tên cửa hàng trong DAX.

### 6.2. Tableau: bảo vệ ở nguồn dữ liệu chung

Trong Tableau, có thể dùng danh sách quyền (*entitlements*) gắn với danh tính từ nền tảng, các hàm nhận diện người xem như `USERNAME()` hoặc cơ chế chính sách dữ liệu được cấu hình tại nguồn/virtual connection phù hợp. Nguyên tắc vẫn là **lọc theo quyền trước khi tổng hợp**, sử dụng một nguồn dữ liệu được quản trị chung cho nhiều workbook.

Ví dụ logic điều kiện ở tầng dữ liệu:

```text
Một dòng fact được phép nếu tồn tại dòng access:
  access.user_subject = authenticated_user
  AND access.tenant_id = fact.tenant_id
  AND access.org_id = fact.org_id
  AND access đang hiệu lực
```

Không coi **worksheet filter** hay việc ẩn một sheet là chính sách bảo mật. Phải kiểm tra cả chức năng tải dữ liệu, tạo workbook mới, dùng extract, publish datasource và đường vào warehouse trực tiếp. Khi extract chứa nhiều đơn vị, chính sách phải tiếp tục áp dụng khi truy vấn extract; nếu không bảo đảm được, chỉ cung cấp extract **đã giới hạn theo quyền** cho người dùng tương ứng.

### 6.3. Looker: access filter và phạm vi tổ chức

Trong Looker, mô hình có thể dùng **user attributes** gắn với danh tính người truy cập và khai báo điều kiện `access_filter` trong Explore cho những thuộc tính đơn vị tương ứng. Ví dụ logic đơn giản cho trường hợp **mỗi người chỉ có một tenant được phép**:

```lookml
explore: sales {
  access_filter: {
    field: sales.tenant_id
    user_attribute: tenant_id
  }
}
```

Đây mới là **một điều kiện theo tenant**, chưa đủ cho việc giới hạn từng đơn vị trong tenant. Cần thêm ràng buộc `org_id` hoặc nguồn quyền theo người dùng, đặc biệt với trường hợp Bình/Chi được xem **nhiều đơn vị**. Không lấy một giá trị org tùy ý từ URL rồi coi là quyền. Truy vấn SQL Runner hoặc kết nối warehouse trực tiếp, nếu được cấp, phải chịu **quyền database tương ứng**; quy tắc Explore không bảo vệ mọi đường truy cập ngoài Explore.

### 6.4. Excel: phân quyền tại nguồn trước khi xuất

Excel là công cụ phân tích hữu ích nhưng một file `.xlsx` đã chứa dữ liệu là **bản sao có thể chia sẻ**. Việc ẩn worksheet, khóa vùng, đặt slicer hoặc tạo PivotTable theo đơn vị **không thay thế RLS**. Nên để người dùng kết nối nguồn Power BI/warehouse/API đã thực thi quyền của người đang đăng nhập, hoặc cấp các trích xuất đã giới hạn phạm vi. Cần quản lý quyền tải xuống, thời hạn lưu, nơi chia sẻ và việc nhân viên rời đơn vị vẫn còn giữ file cũ.

## 7. Không để bảng tổng hợp hoặc measure vượt ranh giới quyền

Một lỗi thường gặp là fact cấp giao dịch được RLS đúng, nhưng mart tổng hợp lại **không còn `org_key`**:

```text
fact_sales: sale_id | tenant_id | org_id | date | net_amount
mart_daily_company_sales: date | company_total_net_sales
```

Với `mart_daily_company_sales`, người dùng có thể thấy **tổng của tất cả đơn vị** vì bảng không còn chiều để lọc theo quyền. Việc bật RLS trên `DimOrg` không tự lọc được mart này nếu không có quan hệ và quy tắc phù hợp.

Có ba hướng thiết kế tùy mục đích:

1. **Tổng hợp sau khi đã áp quyền:** query/measure dùng fact đã bị RLS, sau đó mới `SUM`, `COUNT`, `DISTINCTCOUNT` theo phạm vi thực sự được phép.
2. **Giữ khóa phân quyền trong mart:** ví dụ `date × tenant_id × org_id` rồi áp quyền trước khi cộng lên cấp ngày/vùng; chú ý các chỉ số không cộng được, như khách hàng duy nhất giữa nhiều đơn vị.
3. **Cấp quyền riêng cho KPI toàn công ty:** nếu chính sách cho phép một số vai trò xem số tổng hợp toàn doanh nghiệp, định nghĩa quyền trên **bảng/measure tổng hợp** rõ ràng, kèm quy tắc chống suy luận dữ liệu nhạy cảm từ nhóm nhỏ.

Đặc biệt, **`DISTINCTCOUNT(customer_id)` theo từng đơn vị không nhất thiết cộng được** để ra toàn bộ phạm vi của một quản lý: một khách mua ở A và B bị đếm hai lần. Hãy tính trên tập dòng sau khi phân quyền ở **grain khách hàng/sự kiện**, rồi mới tổng hợp.

RLS bảo vệ dòng, nhưng **không tự bảo vệ mọi trường của dòng đó**. Nếu nhân viên được xem doanh số nhưng không được xem `unit_cost` hay `margin`, cần áp **column/object-level security, view dữ liệu đã lược trường hoặc phân quyền measure** phù hợp với công cụ. Chỉ ẩn trường trên giao diện có thể không đủ khi người dùng có quyền truy vấn mô hình.

### 7.1. Rò rỉ thông tin qua chênh lệch và nhóm rất nhỏ

Giả sử người dùng được xem doanh số A = 200 và một trang khác lại công bố tổng A+B = 450. Họ có thể suy ra B = 250 dù không có quyền xem B. Nếu KPI chứa số người, chi phí hoặc thông tin nhạy cảm, cần xem xét **chính sách xuất bản tổng**, ngưỡng số lượng tối thiểu của nhóm, quy tắc làm mờ/ẩn hoặc chỉ cấp tổng cho vai trò phù hợp. Không có một ngưỡng che giấu phù hợp cho mọi tổ chức; phải đánh giá theo độ nhạy cảm dữ liệu và nguy cơ suy luận.

Tương tự, khi người xem có thể tự do thêm hoặc bỏ một bộ lọc, họ có thể lấy hiệu của hai tổng gần nhau để suy ra dữ liệu của một đối tượng đơn lẻ. Chính sách bảo mật phải xét cả **mức tổng hợp và tập các truy vấn được phép**, không chỉ xem một màn hình riêng lẻ.

## 8. Quyền theo phân cấp đơn vị và trường hợp tổ chức thay đổi

Nhiều doanh nghiệp có cây `Công ty → Vùng → Chi nhánh → Cửa hàng`. Một quản lý vùng có thể được cấp quyền **đơn vị vùng và toàn bộ đơn vị con**, còn nhân viên cửa hàng chỉ được cấp quyền cửa hàng mình.

Không nên dựa vào phép so tên vùng trong bảng giao dịch. Có thể có một bảng **quan hệ tổ tiên–hậu duệ (closure table)**:

```text
org_hierarchy_closure
  tenant_id
  ancestor_org_id
  descendant_org_id
  valid_from
  valid_to
```

Khi một vai trò được cấp quyền vùng `V01`, hệ thống có thể **mở rộng quyền** sang các đơn vị con dựa trên bản ghi phân cấp **đang hiệu lực**, rồi tạo tập `(user_subject, tenant_id, org_id)` cuối cùng. Tập này nên được khử trùng lặp trước khi nối fact; một cửa hàng có thể thừa hưởng nhiều đường quyền nhưng **không được làm doanh số bị nhân đôi**.

Các quyết định nghiệp vụ phải được xác nhận:

- Khi cửa hàng chuyển vùng, quản lý vùng cũ còn được xem **dữ liệu lịch sử** của cửa hàng không?
- Khi người dùng tạm thời phụ trách hai vùng, khoảng thời gian và người phê duyệt quyền bổ sung là ai?
- Khi một nhân viên nghỉ việc, thời điểm thu hồi quyền ở SSO, semantic model, warehouse và bản trích xuất có đồng nhất không?
- Khi chính sách có cả quyền cho phép và quyền từ chối, **thứ tự ưu tiên** được quy định ở đâu?

Không mặc định “quản lý” = “được xem toàn công ty”; vị trí quản lý chỉ là **nguồn đề nghị quyền**. Quyền thực tế phải được ánh xạ thành tập đơn vị rõ ràng và có thể kiểm tra.

## 9. Kiểm soát vòng đời quyền và dấu vết kiểm toán

Một thiết kế dùng được lâu dài cần quy trình cho cả **cấp quyền, thay đổi quyền, thu hồi quyền và kiểm toán**.

| Giai đoạn | Câu hỏi kiểm soát | Bằng chứng nên giữ |
|---|---|---|
| Đề nghị/cấp quyền | Ai đề nghị? Người dùng cần xem đơn vị nào để làm nhiệm vụ gì? | Mã yêu cầu, người phê duyệt, phạm vi và thời hạn. |
| Đồng bộ danh tính | Hệ thống nguồn nào cung cấp tài khoản, nhóm và trạng thái làm việc? | Mã chủ thể, nguồn nhóm, thời điểm đồng bộ. |
| Cập nhật bảng quyền | Các dòng quyền mới có đúng tenant và khóa org không? | `user_subject`, `tenant_id`, `org_id`, `valid_from`, `valid_to`, `policy_version`. |
| Phát hành semantic model | Mô hình/nhóm quyền nào đã được áp, khi nào? | Phiên bản mô hình, thời điểm refresh/cache, kết quả kiểm thử. |
| Truy cập/xuất dữ liệu | Ai đã mở mô hình hoặc xuất dữ liệu nào theo quyền gì? | Dấu vết truy cập theo khả năng nền tảng và chính sách tổ chức. |
| Thu hồi | Nhân viên rời công ty/chuyển đơn vị thì quyền có hết hiệu lực không? | Yêu cầu thu hồi, thời điểm áp dụng, kiểm tra lại bằng danh tính thực. |

Trong nhật ký kiểm toán, cần cân bằng **khả năng điều tra** và **bảo vệ dữ liệu**: ghi người dùng, công cụ, model/metric, thời điểm, phạm vi và kết quả truy cập ở mức cần thiết; tránh ghi nguyên payload chứa thông tin nhạy cảm nếu không cần. Nếu tài khoản dịch vụ truy vấn thay mặt nhiều người, cần liên kết được truy vấn với **người dùng cuối đã xác thực** trong giới hạn kiến trúc và chính sách lưu log.

### 9.1. Những đường truy cập thường bị bỏ quên

Kiểm tra quyền ở mọi cách tiêu thụ dữ liệu mà tổ chức cho phép: xem báo cáo, drill-through, Export data, Analyze in Excel, kết nối trực tiếp database, truy vấn từ công cụ khác, API, báo cáo gửi qua email, subscription, extract, bảng cache và bảng tổng hợp. Một người có thể bị chặn trong dashboard nhưng vẫn truy cập một bảng **không bật RLS** ở warehouse nếu quyền nguồn quá rộng.

**Thu hồi quyền truy cập trong hệ thống không tự xóa các bản sao đã xuất trước đó.** Vì vậy cần kết hợp chính sách chia sẻ, lưu trữ, phân loại dữ liệu, thời hạn giữ tệp và kiểm soát quyền tải về. Những người có quyền quản trị hoặc sửa chính sách phải được giám sát riêng.

## 10. Bộ kiểm thử quyền truy cập trước khi công bố

Đừng chỉ đăng nhập bằng tài khoản quản trị và xác nhận biểu đồ chạy được. Cần kiểm thử **người có một quyền, nhiều quyền, không quyền và quyền khác tenant**, cả ở báo cáo và truy vấn dữ liệu bên dưới.

| Ca kiểm thử | Thao tác | Kết quả đúng với ví dụ |
|---|---|---|
| U01 — Một đơn vị | Đăng nhập An, xem toàn kỳ. | Chỉ S01–S02, **2 dòng**, **200 nghìn VND**. |
| U02 — Nhiều đơn vị | Đăng nhập Bình, xem toàn kỳ. | S03–S06, **4 dòng**, **400 nghìn VND**. |
| U03 — Nhiều đơn vị khác | Đăng nhập Chi, xem toàn kỳ. | S01–S02 và S05–S06, **4 dòng**, **350 nghìn VND**. |
| U04 — Cùng `org_id`, khác tenant | Đăng nhập An, cố lọc `T02/A`. | **Không xuất hiện** S07; không thể nhận 500 của T02. |
| U05 — Tenant khác | Đăng nhập Dương. | Chỉ S07, **1 dòng**, **500 nghìn VND**. |
| U06 — Không có quyền | Đăng nhập tài khoản không có dòng quyền. | **0 dòng**; không được xem tổng công ty 1.100. |
| U07 — Thay đổi quyền | Thu hồi quyền T01/C của Bình; chạy lại sau khi cơ chế quyền đã cập nhật. | Bình chỉ thấy T01/B = **250**. |
| U08 — Quyền trùng từ nhiều nhóm | Cấp Bình T01/B qua hai nhóm; chạy lại. | T01/B vẫn **250**, không nhân đôi thành 500. |
| U09 — Tất cả đường truy cập | Thử export, Pivot/Excel, drill-through, kết nối API/SQL theo quyền được cấp. | Không lấy được dòng ngoài phạm vi ở bất kỳ đường nào được phép. |
| U10 — Mart không mang org | Thử dùng bảng tổng theo ngày của cả công ty trong báo cáo đơn vị. | Không hiện tổng vượt quyền; truy vấn phải áp quyền trước khi cộng hoặc bị chặn. |

Với câu lệnh SQL, có thể đối soát số dòng và tổng theo tập quyền:

```sql
-- Sau khi đã tạo được authorized_sales cho người dùng từ chính sách tin cậy:
SELECT
    COUNT(*) AS rows_visible,
    SUM(net_amount) AS net_sales_visible
FROM authorized_sales;
```

Đây là **mảnh truy vấn minh họa** dùng trong cùng câu lệnh/CTE như mục 5; nếu chạy riêng, phải khai báo lại `authorized_sales`. Kết quả cần được so với **bộ dữ liệu có đáp án** theo từng danh tính. Kiểm tra cả **sự vắng mặt** của dòng cấm, không chỉ xem tổng tiền đúng; các dòng khác nhau có thể tình cờ tạo cùng một tổng.

Trong môi trường thử nghiệm, luôn xác minh danh tính thực sự mà hệ thống nhìn thấy, vai trò mô hình, quyền database, bộ lọc đang hoạt động và cache/refresh. Một bài thử bằng “View as role” chưa thay thế hoàn toàn việc đăng nhập bằng tài khoản được cấp quyền thực tế.

## 11. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng slicer/worksheet filter làm ranh giới bảo mật. | Trang, API, export hoặc công cụ khác có thể bỏ qua bộ lọc. | Áp quyền trong semantic model hoặc nguồn tin cậy; kiểm tra các đường truy vấn. |
| Nối `org_id` mà không có `tenant_id`. | Lộ đơn vị có cùng mã ở tenant khác. | Khóa toàn cục hoặc điều kiện composite `(tenant_id, org_id)`. |
| Cho tài khoản không ánh xạ quyền xem “tất cả”. | Người mới/không xác định nhận quyền rộng. | **Deny by default**; không có quyền thì không có dòng. |
| Tin tham số người xem nhập là danh tính. | Người xem giả mạo người khác. | Lấy chủ thể từ phiên xác thực và cơ chế truyền danh tính đáng tin cậy. |
| Bảng quyền có hai dòng giống nhau và join trực tiếp fact. | Nhân dòng, tăng KPI giả. | Chuẩn hóa tập quyền duy nhất trước khi join; kiểm tra chất lượng quyền. |
| Bật RLS chỉ trên một fact, để mart tổng toàn công ty không lọc. | Lộ chỉ số tổng hoặc chênh lệch có thể suy ra số ngoài quyền. | Kiểm soát mọi bảng/measure, giữ khóa tổ chức ở mart hoặc tính sau RLS. |
| Chỉ ẩn cột nhạy cảm trên giao diện. | Người có quyền query vẫn có thể đọc cột. | Dùng object/column security hoặc view được cấp quyền phù hợp. |
| Dùng email chưa chuẩn hóa/đổi tên nhưng không cập nhật quyền. | Người dùng hợp lệ bị khóa hoặc nhận sai quyền cũ. | Quản trị định danh ổn định, vòng đời và đối soát SSO/UPN. |
| Dùng quyền truy cập hiện tại để sửa ý nghĩa lịch sử giao dịch. | Sai báo cáo quá khứ khi tổ chức thay đổi. | Tách lịch sử tổ chức của fact khỏi hiệu lực quyền người xem. |
| Cho tài khoản chung truy vấn nguồn không RLS. | Nguồn không phân biệt người xem cuối. | Áp chính sách trước khi dữ liệu rời dịch vụ hoặc dùng danh tính an toàn ở database. |
| Giới hạn dashboard nhưng cho tải full extract. | Dữ liệu ngoài quyền tồn tại trong bản sao. | Quản lý quyền xuất dữ liệu và bảo vệ nguồn/extract. |
| Không kiểm thử sau khi chuyển nhân sự. | Nhân viên còn xem dữ liệu của đơn vị cũ. | Tự động hóa thu hồi, kiểm thử hồi quy và audit quyền. |

## 12. Bài tập thực hành và tự đối chiếu

Hãy dùng **đúng bảy giao dịch và bảng quyền giả định ở mục 3**, với mốc hiệu lực quyền là **03/07/2026**. Đừng tính thêm dữ liệu ngoài ví dụ.

1. An mở dashboard tháng 7, chọn ngày **01/07** và sau đó chọn ngày **02/07**. Số tiền mỗi ngày là bao nhiêu? Tổng hai ngày có thay đổi khi bật/tắt slicer không?
2. Bình được cấp T01/B và T01/C. Tính tổng doanh số, số dòng và số đơn vị Bình được phép xem. Nếu một bảng quyền bị trùng T01/B, kết quả đúng phải như thế nào?
3. Một truy vấn chỉ kiểm tra `org_id='A'`, không kiểm tra `tenant_id`. Với An, nó có thể cho ra tổng bao nhiêu? Lỗ hổng nằm ở khóa nào?
4. Một báo cáo của An có thẻ `Net Sales (đơn vị của tôi) = 200` và thẻ `Net Sales (toàn bộ) = 1.100`. Nêu ít nhất hai rủi ro và cách thiết kế an toàn.
5. Từ ngày 03/07, Bình bị thu hồi quyền T01/C. Nếu chính sách sử dụng quyền hiệu lực **tại lúc truy cập**, Bình còn thấy dữ liệu lịch sử ngày 01–02/07 của C không? Doanh số còn được xem là bao nhiêu?
6. Một bảng mart chỉ có `(sale_date_local, company_total)` mà không có tenant/org. Có thể chỉ thêm một slicer `org_id` vào dashboard để bảo đảm không lộ doanh số của đơn vị khác không? Đề xuất thay đổi mô hình.
7. Nhân viên được xem tất cả dòng bán của cửa hàng nhưng không có quyền xem **giá vốn**. RLS có tự chặn cột `unit_cost` không? Cần thêm lớp bảo vệ nào?

### Đáp án tự đối chiếu

1. Với An, ngày 01/07 có **120**, ngày 02/07 có **80** nghìn VND; tổng cả hai ngày **200**. Bộ lọc ngày đổi lát cắt trong **tập được phép**, không làm mở quyền sang T01/B/C hoặc T02/A.
2. Bình xem **4 dòng**, **2 đơn vị**, tổng `200 + 50 + 90 + 60 = 400` nghìn VND. Khi cùng quyền T01/B xuất hiện hai lần, phải **khử trùng quyền** và kết quả vẫn **400**, không tăng thêm 250.
3. Truy vấn sai cho An xem A của T01 và A của T02: `200 + 500 = 700` nghìn VND. Phải khớp **cả tenant và org** hoặc dùng `org_key` duy nhất toàn hệ thống.
4. Thẻ tổng toàn bộ có thể **tiết lộ tổng dữ liệu ngoài quyền**; kết hợp các tổng/phân nhóm khác còn có nguy cơ suy ra số của đơn vị khác. Nên tính KPI trên tập fact đã RLS hoặc cấp quyền riêng, được phê duyệt, cho KPI tổng toàn công ty; không chỉ dựa vào ẩn thẻ/đặt slicer.
5. **Không**, theo chính sách quyền hiện hành: Bình không còn thấy dòng C dù dòng đó phát sinh ngày trước. Bình chỉ còn T01/B với `200 + 50 = 250` nghìn VND. Nếu doanh nghiệp muốn quy tắc xem lịch sử khác, phải quy định và triển khai có chủ đích.
6. **Không.** Mart tổng toàn công ty không còn khóa để phân quyền theo org. Phải dùng fact đã lọc quyền trước khi tổng hợp, hoặc mart ở grain **ngày × tenant × org** rồi áp RLS; bảng tổng công ty chỉ cho vai trò đủ quyền.
7. **Không.** RLS giới hạn **dòng**; cần **bảo vệ cột/đối tượng hoặc nguồn/view đã lược `unit_cost`**, đồng thời kiểm soát measure lợi nhuận và các đường xuất dữ liệu.

## 13. Mẫu hợp đồng phân quyền cho lớp ngữ nghĩa

Trước khi phát hành một mô hình hoặc báo cáo dùng chung, ghi các nội dung sau để người quản trị, chủ sở hữu chỉ số và người kiểm thử cùng đối chiếu:

| Mục cần quyết định | Nội dung cần có |
|---|---|
| Mục đích và người sở hữu | Báo cáo cho vai trò nào, ai phê duyệt phạm vi truy cập? |
| Danh tính | Nhận diện người xem bằng trường nào từ hệ thống SSO/IdP? Ai bảo đảm cập nhật? |
| Đơn vị phân quyền | `tenant_id`, `org_id`, `org_key` và danh mục tổ chức có khóa ổn định chưa? |
| Quy tắc cấp quyền | Trực tiếp, theo nhóm, theo cấp dưới hay quyền tạm thời? Có quy tắc từ chối không? |
| Hiệu lực và lịch sử | Quyền có ngày bắt đầu/kết thúc không? Khi chuyển đơn vị, được xem dữ liệu cũ không? |
| Điểm thực thi | Database RLS, view bảo vệ, semantic model RLS hay kết hợp? Người dùng có đường đi vòng không? |
| Phạm vi fact/mart | Bảng nào chứa dữ liệu ngoài quyền? Các mart còn khóa org để lọc không? |
| Cột/measure nhạy cảm | Giá vốn, biên lợi nhuận, thông tin cá nhân và chỉ số tổng được bảo vệ thế nào? |
| Truy cập và xuất dữ liệu | Có được export, Analyze in Excel, API, download extract không? Áp quyền ở đâu? |
| Quy trình vận hành | Cấp/đổi/thu hồi quyền, refresh quyền, cache và nhật ký kiểm toán. |
| Kiểm thử chấp nhận | Tài khoản một quyền, nhiều quyền, không quyền, khác tenant, thay đổi quyền và đường xuất dữ liệu. |
| Phiên bản và đối soát | Mã phiên bản policy/semantic model, người phê duyệt, kết quả kiểm thử và thời điểm công bố. |

**Ghi nhớ:** Lớp ngữ nghĩa giúp mọi người dùng **cùng định nghĩa một chỉ số**, nhưng kết quả phải được tính trên **tập dữ liệu họ thực sự được cấp quyền xem**. Bảo vệ đáng tin cậy cần kết hợp **danh tính xác thực, tập quyền theo đơn vị có hiệu lực, RLS tại điểm truy vấn phù hợp, bảo vệ trường nhạy cảm và kiểm thử mọi đường truy cập**. Một bộ lọc trên dashboard không thay thế được các kiểm soát đó.
