# Áp dụng phân quyền theo vai trò, thuộc tính và phạm vi dữ liệu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **xác thực danh tính (authentication)** với **ủy quyền truy cập (authorization)**; giải thích vai trò của RBAC, ABAC và giới hạn phạm vi dữ liệu trong kiến trúc kho dữ liệu/lakehouse.
2. Chuyển nhu cầu nghiệp vụ thành quyết định **ai được thực hiện hành động gì, trên tài sản và phần dữ liệu nào, trong điều kiện nào**.
3. Thiết kế chính sách phân quyền ở cấp hệ thống, bảng, cột, hàng và dữ liệu dẫn xuất cho cả người dùng lẫn tài khoản chạy pipeline.
4. Áp dụng ví dụ RBAC kết hợp row-level security và kiểm soát cột; nhận diện rủi ro khi chuyển tiếp quyền qua view, job dbt/Spark hoặc đường đọc object storage.
5. Lập ma trận kiểm thử cho phép/từ chối, theo dõi nhật ký truy cập, rà soát quyền và xử lý ngoại lệ theo nguyên tắc quyền tối thiểu.

## 1. Bài toán bảo mật dữ liệu trong hệ thống Data Engineering

Một luồng dữ liệu có thể đi từ PostgreSQL và Kafka qua Bronze/Silver/Gold, sau đó được sử dụng trong dashboard, ứng dụng hoặc sản phẩm machine learning. Ở từng chặng, dữ liệu có thể được đọc, nhân bản, biến đổi, lưu đệm hoặc xuất ra một hệ thống khác. Quyền truy cập vì thế phải được bảo đảm **trên mọi đường đi có thể truy cập dữ liệu**, chứ không chỉ trong màn hình BI.

Giả sử một nền tảng phục vụ nhiều doanh nghiệp thuê dịch vụ (tenant). Nhân viên phân tích của tenant A chỉ được xem doanh số của A; bộ phận đối soát cần đọc các đơn của tenant mình phụ trách; một tác vụ Spark cần đọc dữ liệu giao dịch để tính báo cáo; nhóm hỗ trợ có thể cần xem một trường nhạy cảm theo yêu cầu xử lý sự cố đã được phê duyệt. Nếu cùng một tài khoản kỹ thuật được cấp toàn quyền trên mọi bucket và bảng, việc ẩn cột tại dashboard không ngăn được truy cập bằng SQL hoặc tải file gốc.

Ba câu hỏi phải được trả lời tách bạch:

- **Xác thực:** yêu cầu đến từ danh tính nào? Danh tính này được xác minh bằng cơ chế nào (SSO, IAM, workload identity, token ngắn hạn...)?
- **Ủy quyền:** danh tính đã xác thực được phép làm gì? Tại thời điểm truy cập có điều kiện nào phải thỏa?
- **Giới hạn dữ liệu:** kết quả nào được đưa tới danh tính đó? Toàn bộ bảng, tập cột đã ẩn thông tin nhạy cảm, hay chỉ các hàng thuộc tenant được giao?

Mô hình kiểm soát thường bắt đầu với **deny by default**: khi không có chính sách cho phép rõ ràng, từ chối yêu cầu. Hệ thống phải quyết định quyền ở lớp thực thi đáng tin cậy, đồng thời ghi nhận bằng chứng để kiểm toán.

## 2. RBAC, ABAC và phạm vi dữ liệu bổ sung cho nhau

### 2.1. RBAC: phân quyền theo vai trò

**Role-Based Access Control (RBAC)** gắn quyền với **vai trò**, rồi gán vai trò cho người dùng hoặc service account.

Ví dụ:

| Vai trò | Hành động được định nghĩa | Mục đích |
|---|---|---|
| **sales_report_reader** | Đọc bảng tổng hợp doanh số được phép | Xem báo cáo |
| **finance_reconciler** | Đọc dữ liệu đối soát đã giới hạn, truy cập một số trường cần thiết | Kiểm tra thanh toán |
| **pipeline_transformer** | Đọc đầu vào Silver, ghi đầu ra Gold được giao | Chạy dbt/Spark |
| **data_policy_admin** | Quản trị chính sách và gán quyền, không mặc nhiên phải đọc toàn bộ PII | Quản lý quyền |
| **security_auditor** | Đọc metadata chính sách và audit log đã hạn chế thông tin | Kiểm tra tuân thủ |

RBAC giúp chuẩn hóa quyền theo nhóm công việc và giảm việc cấp quyền thủ công cho từng người. Nhưng một vai trò **sales_report_reader** có thể tồn tại ở nhiều tenant. Chỉ biết vai trò không đủ để xác định người dùng được đọc **tenant A** hay **tenant B**.

### 2.2. ABAC: phân quyền theo thuộc tính

**Attribute-Based Access Control (ABAC)** đánh giá các thuộc tính của chủ thể, tài sản, hành động và ngữ cảnh:

| Nhóm thuộc tính | Ví dụ |
|---|---|
| **Chủ thể (subject)** | user_id, team, tenant_membership, clearance, loại danh tính, trạng thái nhân sự |
| **Tài sản (resource)** | data_domain, classification, tenant_id, region, owner, environment, cột chứa PII |
| **Hành động (action)** | SELECT, INSERT, UPDATE, DELETE, EXPORT, SHARE, GRANT |
| **Ngữ cảnh (environment)** | purpose, mã ticket được phê duyệt, thời gian, IP/network zone, trạng thái thiết bị, thời hạn truy cập |

Ví dụ quy tắc ABAC diễn đạt bằng lời:

> Cho phép đọc giao dịch thuộc tenant mà người dùng đang được giao, khi vai trò có quyền đối soát, mục đích truy cập là đối soát đã đăng ký và quyền còn hiệu lực; riêng email khách hàng chỉ hiển thị với người có quyền tiếp cận dữ liệu nhạy cảm.

Thuộc tính **purpose** chỉ có ý nghĩa bảo mật khi được xác lập hoặc xác minh bởi luồng làm việc đáng tin cậy. Một ô nhập văn bản mà người dùng tùy ý ghi “đối soát” không đủ làm bằng chứng để tự cấp quyền.

### 2.3. Data scope: giới hạn phần dữ liệu được thấy

**Data scope** là giới hạn thực tế của quyền sau khi RBAC và ABAC đã được đánh giá:

- **Môi trường:** production, staging, development; dữ liệu production không tự động hợp lệ cho môi trường thử nghiệm.
- **Domain/tài sản:** chỉ một namespace, dataset, bảng, view hoặc feature nhất định.
- **Tenant/tổ chức/khu vực:** chỉ những bản ghi có tenant_id hoặc region nằm trong phạm vi được giao.
- **Hàng:** lọc bản ghi bằng chính sách row-level security (RLS) hoặc cơ chế row access policy tương đương.
- **Cột/trường:** không cấp SELECT cho cột nhạy cảm, hoặc che/biến đổi giá trị bằng column masking phù hợp.
- **Thời gian và mục đích:** giới hạn cửa sổ dữ liệu, thời hạn truy cập, phiên xử lý hoặc trường hợp sử dụng đã phê duyệt.
- **Hành động đầu ra:** phân biệt xem trong công cụ và xuất bản/tải xuống/chia sẻ; quyền SELECT không mặc nhiên cho phép phát tán dữ liệu.

**RBAC trả lời quyền theo công việc; ABAC kiểm tra điều kiện; data scope giới hạn kết quả mà người dùng thực sự nhận.** Một thiết kế thường kết hợp cả ba thay vì chọn một mô hình duy nhất.

### 2.4. Biểu diễn một quyết định cấp quyền

Có thể mô hình hóa một yêu cầu là:

**Request = (subject, action, resource, context)**.

Một quyết định minh họa:

**ALLOW** nếu và chỉ nếu:

1. Danh tính được xác thực và còn hiệu lực;
2. Vai trò hiện hành có quyền thực hiện hành động trên loại tài sản đó;
3. Thuộc tính của chủ thể, tài sản và bối cảnh thỏa chính sách;
4. Phần dữ liệu được trả về nằm trong phạm vi đã cấp và qua các chính sách hàng/cột;
5. Không có chính sách từ chối có hiệu lực ưu tiên.

Nếu thiếu thuộc tính quan trọng, quy tắc mâu thuẫn hoặc không xác thực được người yêu cầu, kết quả mặc định là **DENY**. Trong nền tảng thực tế, cách kết hợp chính sách có thể khác nhau giữa các engine: phải xác định rõ quy tắc ưu tiên từ chối và kiểm tra các quyền được kế thừa để tránh một role rộng vô tình mở quyền.

## 3. Ví dụ xuyên suốt: bảo vệ doanh số của hai tenant

Giả sử kho dữ liệu lakehouse có:

- **silver.orders:** dữ liệu đơn đã chuẩn hóa, gồm **order_id, tenant_id, business_date, customer_email, amount_vnd, payment_status**.
- **gold.daily_sales:** một hàng cho mỗi cặp **tenant_id + business_date**, gồm **tenant_id, business_date, gmv_vnd** sau khi lọc đơn thanh toán thành công.
- **BI dashboard:** xem doanh số theo ngày.
- **Spark/dbt:** đọc dữ liệu Silver và tính bảng Gold.

Tất cả tên tài sản và danh tính bên dưới chỉ là **dữ liệu thực hành giả định**. Email thuộc miền **example.test**, không phải thông tin khách hàng thật.

### 3.1. Bản ghi mẫu

| order_id | tenant_id | business_date | customer_email | amount_vnd | payment_status |
|---|---|---|---|---:|---|
| A101 | T_A | 2026-12-10 | minh@example.test | 200.000 | SUCCEEDED |
| A102 | T_A | 2026-12-10 | lan@example.test | 100.000 | SUCCEEDED |
| B201 | T_B | 2026-12-10 | hoa@example.test | 400.000 | SUCCEEDED |
| B202 | T_B | 2026-12-10 | long@example.test | 50.000 | FAILED |

Bảng tổng hợp hợp lệ cho ngày 2026-12-10 có:

| tenant_id | business_date | gmv_vnd |
|---|---|---:|
| T_A | 2026-12-10 | 300.000 |
| T_B | 2026-12-10 | 400.000 |

**Giả định nghiệp vụ:** không có hoàn tiền, thuế hoặc phí; trường **amount_vnd** là số tiền dòng/đơn được tính vào GMV theo định nghĩa mẫu; chỉ trạng thái **SUCCEEDED** được cộng. Mục tiêu ở đây là kiểm soát truy cập chứ không phải xây dựng định nghĩa doanh thu kế toán.

### 3.2. Danh tính và yêu cầu

| Danh tính | Vai trò | Thuộc tính và phạm vi | Nhu cầu |
|---|---|---|---|
| **analyst_A** | sales_report_reader | tenants = [T_A], purpose = reporting | Xem bảng Gold của T_A |
| **analyst_B** | sales_report_reader | tenants = [T_B], purpose = reporting | Xem bảng Gold của T_B |
| **finance_A** | finance_reconciler | tenants = [T_A], purpose = reconciliation | Xem đơn T_A, email được ẩn theo chính sách mặc định |
| **investigator_A** | restricted_case_reviewer | tenants = [T_A], case = CASE-001, hết hiệu lực sau thời hạn được duyệt | Xem email những bản ghi được phê duyệt cho một vụ việc |
| **spark_gmv_job** | pipeline_transformer | workload identity, tài sản đầu vào/đầu ra được chỉ định | Đọc Silver, ghi Gold |

Vai trò **restricted_case_reviewer** không nhất thiết cho phép xem mọi email trong tenant: chính sách có thể đòi **case_id**, tập order_id được duyệt, mục đích, thời hạn và ghi audit. Quyền của một máy chạy job cũng cần được giới hạn tương tự; không dùng tài khoản của nhân viên làm danh tính chạy tác vụ.

### 3.3. Đường đi dữ liệu và điểm chặn

~~~mermaid
flowchart LR
    A["PostgreSQL / Kafka"] --> B["Bronze: raw events"]
    B --> C["Silver: orders + PII"]
    C --> D["Spark/dbt transform"]
    D --> E["Gold: daily_sales"]
    E --> F["Query engine + RBAC/RLS"]
    F --> G["BI tenant A"]
    F --> H["BI tenant B"]
    C --> I["Đối soát có kiểm soát cột"]
    I --> J["finance_A / case reviewer"]
    K["IAM / policy catalog / audit"] -. "áp dụng + ghi log" .-> F
    K -. "áp dụng + ghi log" .-> I
    K -. "scope workload" .-> D
~~~

Trong thiết kế này, quyền truy cập được áp dụng ở **tài sản nguồn, nơi biến đổi, nơi lưu trữ và nơi phục vụ truy vấn**. Nếu một người không được đọc email ở Silver nhưng lại có quyền truy cập thẳng file Parquet trong object storage, chính sách che cột trên BI sẽ bị vô hiệu. Vì vậy phải khóa đường truy cập ngoài catalog/query engine bằng IAM hoặc cơ chế quản trị lưu trữ tương ứng.

## 4. Từ yêu cầu nghiệp vụ đến ma trận quyết định truy cập

Trước khi viết lệnh GRANT, hãy lập ma trận thể hiện **resource + action + scope + điều kiện + kết quả**. Ma trận này là cơ sở cho cả chính sách lẫn kiểm thử.

| Chủ thể | Hành động | Tài sản/phần dữ liệu | Kết quả kỳ vọng |
|---|---|---|---|
| analyst_A | SELECT | gold.daily_sales, tenant T_A | **ALLOW**: thấy 300.000 |
| analyst_A | SELECT | gold.daily_sales, tenant T_B | **DENY theo hàng**: không trả hàng T_B |
| analyst_A | SELECT | silver.orders.customer_email | **DENY**: không có quyền cột/bảng |
| analyst_B | SELECT | gold.daily_sales, tenant T_B | **ALLOW**: thấy 400.000 |
| finance_A | SELECT | silver.orders, tenant T_A, trường không nhạy cảm | **ALLOW** |
| finance_A | SELECT | silver.orders.customer_email | **MASK/DENY** theo giao diện được cấp; không lộ email gốc |
| investigator_A | SELECT | Email của order nằm trong CASE-001, T_A, còn hạn | **ALLOW có kiểm soát** và lưu dấu |
| investigator_A | SELECT | Email ngoài CASE-001 hoặc T_B | **DENY** |
| spark_gmv_job | SELECT/WRITE | Silver nguồn và Gold đích được cấp | **ALLOW** khi workload identity hợp lệ |
| spark_gmv_job | GRANT / DELETE | Chính sách IAM hoặc bảng Gold ngoài nhiệm vụ | **DENY** |

**Quan trọng:** “DENY theo hàng” ở đây là kết quả truy vấn **không chứa hàng ngoài scope**, không nhất thiết là lỗi SQL. “DENY theo cột” có thể làm truy vấn bị từ chối, còn “MASK” có thể trả giá trị bị che. Hai hành vi cần được ghi rõ để người dùng và hệ thống kiểm thử biết điều gì sẽ xảy ra.

### 4.1. Tách quyền đọc khỏi phạm vi

Ví dụ cấu trúc chính sách ở mức logic:

~~~text
can_query_dataset =
    authenticated
    AND role_has_permission("SELECT", "gold.daily_sales")
    AND context.purpose == "reporting"
    AND context.is_active

visible_rows =
    rows WHERE row.tenant_id IN subject.authorized_tenants

visible_columns =
    ["tenant_id", "business_date", "gmv_vnd"]
~~~

Đây là **pseudocode giải thích chính sách**, không phải đoạn SQL hay policy của một sản phẩm cụ thể. **authorized_tenants** phải được đọc từ hệ thống danh tính/phân quyền do tổ chức kiểm soát; không được tin một danh sách tenant tự gửi từ trình duyệt.

### 4.2. Khi nào dùng view, RLS, column policy?

| Biện pháp | Sử dụng phù hợp | Điểm cần chú ý |
|---|---|---|
| **GRANT/REVOKE trên schema/bảng** | Phân quyền hành động cơ bản theo role | Không tự hạn chế hàng thuộc tenant nào |
| **RLS / row access policy** | Lọc bản ghi theo tenant, region, nhóm phụ trách | Role có quyền bỏ qua RLS, view đặc quyền, truy cập đường khác có thể phá ranh giới |
| **Column-level GRANT** | Cấm đọc cột nhạy cảm theo role | Phải kiểm tra quyền kế thừa và quyền qua view/function |
| **Dynamic data masking** | Trả giá trị bị che theo role/thuộc tính | Masking không mặc nhiên bảo đảm chống suy luận qua lọc/tổng hợp |
| **View hoặc data product riêng** | Công bố tập trường đã giảm nhạy cảm cho consumer | Quyền bảng gốc phải được thu hồi; bảo đảm view tuân thủ scope |
| **IAM/object storage policy** | Chặn đường đọc file, export, bucket, container | Không thể chỉ dựa vào RLS của SQL engine để bảo vệ file gốc |
| **Row/column policy trong catalog** | Quản trị tập trung trên nhiều bảng/engine được hỗ trợ | Phải kiểm tra cụ thể engine nào thực sự thực thi chính sách |

Thông thường dùng **nhiều lớp**: IAM kiểm soát truy cập tài nguyên; role xác định quyền truy vấn; RLS xác định hàng; hạn chế cột/masking xác định trường; audit ghi sự kiện thực thi.

## 5. Ví dụ PostgreSQL: RBAC và Row-Level Security

PostgreSQL là ví dụ dễ quan sát cho cách phối hợp **RBAC + RLS**. SQL dưới đây minh họa nguyên lý trên bảng **gold.daily_sales** có các cột **tenant_id TEXT, business_date DATE, gmv_vnd NUMERIC**.

**Điều kiện của ví dụ:** mỗi tenant dùng một tài khoản đăng nhập DB riêng; các tài khoản báo cáo không phải superuser, không có thuộc tính **BYPASSRLS**, không sở hữu bảng và không thể chỉnh sửa bảng ánh xạ tenant. Việc cấp tài khoản/password/IAM thực tế được quản lý bên ngoài đoạn SQL.

~~~sql
-- 1. Vai trò nhóm chỉ đọc, và danh tính đăng nhập minh họa.
CREATE ROLE sales_report_reader NOLOGIN;
CREATE ROLE analyst_a LOGIN;
CREATE ROLE analyst_b LOGIN;

GRANT sales_report_reader TO analyst_a;
GRANT sales_report_reader TO analyst_b;

-- 2. Chỉ cấp đúng cột cần thiết trong Gold.
GRANT USAGE ON SCHEMA gold TO sales_report_reader;
GRANT SELECT (tenant_id, business_date, gmv_vnd)
ON gold.daily_sales TO sales_report_reader;

-- 3. Ánh xạ đăng nhập -> tenant nằm trong schema bảo vệ.
CREATE SCHEMA IF NOT EXISTS authz;
CREATE TABLE authz.role_tenant_scope (
    login_role NAME NOT NULL,
    tenant_id TEXT NOT NULL,
    PRIMARY KEY (login_role, tenant_id)
);

INSERT INTO authz.role_tenant_scope (login_role, tenant_id)
VALUES ('analyst_a', 'T_A'),
       ('analyst_b', 'T_B');

-- 4. Hàm đánh giá quyền dựa trên danh tính đăng nhập thật.
-- Chủ sở hữu hàm phải có quyền đọc bảng mapping;
-- người dùng thường không được tự sửa bảng mapping.
CREATE FUNCTION authz.can_read_tenant(requested_tenant TEXT)
RETURNS BOOLEAN
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, authz
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM authz.role_tenant_scope AS s
        WHERE s.login_role = SESSION_USER
          AND s.tenant_id = requested_tenant
    );
$$;

REVOKE ALL ON FUNCTION authz.can_read_tenant(TEXT) FROM PUBLIC;
GRANT USAGE ON SCHEMA authz TO sales_report_reader;
GRANT EXECUTE ON FUNCTION authz.can_read_tenant(TEXT)
TO sales_report_reader;

-- 5. RLS thực thi lọc hàng cho mọi truy vấn đọc của nhóm.
ALTER TABLE gold.daily_sales ENABLE ROW LEVEL SECURITY;
ALTER TABLE gold.daily_sales FORCE ROW LEVEL SECURITY;

CREATE POLICY daily_sales_tenant_select
ON gold.daily_sales
FOR SELECT
TO sales_report_reader
USING (authz.can_read_tenant(tenant_id));
~~~

Với dữ liệu mẫu, **analyst_a** truy vấn bảng Gold sẽ nhận một hàng **T_A = 300.000 VND**; **analyst_b** chỉ nhận **T_B = 400.000 VND**. Không cần thêm **WHERE tenant_id = ...** ở phía ứng dụng để bảo đảm giới hạn hàng: RLS được thực thi ở DB.

**Giới hạn và yêu cầu cứng của ví dụ:**

1. Hàm **SECURITY DEFINER** phải thuộc sở hữu một vai trò quản trị được kiểm soát, có quyền cần thiết trên bảng ánh xạ; rà soát **search_path**, quyền EXECUTE và các phụ thuộc để tránh nâng đặc quyền. Bảng ánh xạ không được cho role báo cáo quyền ghi.
2. Các role báo cáo không được là superuser, owner có thể tắt RLS hoặc role có **BYPASSRLS**. **FORCE ROW LEVEL SECURITY** yêu cầu cả owner bình thường tuân thủ RLS, nhưng không chặn superuser hoặc role có BYPASSRLS.
3. Nếu ứng dụng dùng **một DB login chung cho nhiều người/tenant**, **SESSION_USER** chỉ xác định được login chung. Phải dùng cơ chế truyền danh tính đã xác thực từ lớp tin cậy, ràng buộc theo transaction hoặc giải pháp ủy quyền tương đương; không lấy tenant_id từ tham số do client tự sửa.
4. Phải rà soát **mọi policy khác**. PostgreSQL có thể kết hợp nhiều chính sách cho phép theo phép OR; một policy rộng hoặc GRANT kế thừa có thể mở phạm vi ngoài dự kiến.
5. Chính sách trên bảng gốc không tự bảo vệ bản sao được xuất ra CSV/Parquet, bảng Gold mới, cache, materialized view hoặc hệ thống BI. Phải áp dụng quyền tại đích và kiểm tra mọi đường đọc.
6. Đoạn SQL không thay thế quy trình production gồm quản lý lifecycle role, phê duyệt mapping, migration, quản lý secret, phân tách nhiệm vụ và thử nghiệm quyền âm tính.

### 5.1. Vì sao không dùng filter trong dashboard làm hàng rào chính?

Đoạn truy vấn:

~~~sql
SELECT business_date, gmv_vnd
FROM gold.daily_sales
WHERE tenant_id = 'T_A';
~~~

có thể giúp dashboard hiển thị đúng dữ liệu, nhưng nếu role vẫn có quyền đọc toàn bảng và không có RLS, người dùng có thể bỏ điều kiện **WHERE** hoặc đổi thành **T_B** bằng công cụ SQL khác. Filter phía ứng dụng hỗ trợ trải nghiệm; **quyền phải được thực thi ở tầng mà consumer không thể tùy ý bỏ qua**.

## 6. ABAC cho cột nhạy cảm và yêu cầu theo vụ việc

Giả sử **silver.orders.customer_email** được gắn tag **PII** và classification **restricted**. Nhân viên tài chính cần đối soát tổng tiền nhưng không cần địa chỉ email. Một điều tra viên được duyệt có thể cần xem email cho vài đơn cụ thể trong vụ việc CASE-001.

Chính sách mong muốn:

~~~text
if action == "SELECT_EMAIL":
    allow only when
        subject.role == "restricted_case_reviewer"
        and subject.clearance == "restricted"
        and request.purpose == "approved_case_review"
        and request.case_id is active and approved for this subject
        and row.tenant_id in subject.authorized_tenants
        and row.order_id in approved_case_order_ids
        and now < approval.expires_at
    otherwise deny or return masked field
~~~

Đây là **quy tắc mô tả**. Khi triển khai, hệ thống chính sách phải đọc quan hệ **case_id → order_id, tenant_id, người được duyệt, thời hạn** từ nguồn đáng tin cậy; một **case_id** được đưa lên request không tự động tạo quyền. Cần kiểm tra chính sách trước khi giải mã hoặc xuất dữ liệu.

Các cách phục vụ dữ liệu phù hợp:

- Với báo cáo thông thường, cung cấp view hoặc bảng Gold **không có customer_email**; không cho phép role báo cáo đọc Silver gốc.
- Với đối soát, cung cấp tập trường tối thiểu; có thể trả **email bị che** nếu thao tác cần nhận diện một phần nhưng không cần email nguyên vẹn.
- Với điều tra đã phê duyệt, cấp truy cập có thời hạn và giới hạn theo bản ghi. Ghi log mỗi lần đọc và thu hồi khi hết hạn.

**Che dữ liệu không đồng nghĩa ẩn danh:** thay email bằng một mã ổn định vẫn có thể cho phép liên kết các sự kiện và tái định danh khi kết hợp với nguồn khác. Hash không có salt hoặc dùng chung salt cho nhiều nguồn cũng có rủi ro liên kết. Cần phân loại và kiểm soát dữ liệu đã pseudonymize theo mức nhạy cảm thực tế.

### 6.1. Nguy cơ suy luận từ dữ liệu tổng hợp

Không nên mặc định rằng bảng Gold không chứa email sẽ không nhạy cảm. Nếu dashboard cho phép lọc đến một nhóm chỉ có **một khách hàng**, tổng GMV hoặc tần suất giao dịch có thể tiết lộ hành vi cá nhân.

Biện pháp tùy mục đích gồm:

- Giới hạn chi tiết theo tenant, nhóm khách hàng và thời gian.
- Đặt ngưỡng kích thước nhóm tối thiểu trước khi hiện các thống kê nhạy cảm.
- Hạn chế các bộ lọc có thể lần ra một người, chặn truy vấn lặp nhằm suy luận từ các phép lấy hiệu.
- Xem xét cơ chế bảo vệ thống kê mạnh hơn khi chia sẻ dữ liệu ra ngoài, nếu bài toán đòi hỏi.

Các biện pháp này bổ sung cho RLS/column masking; không có ngưỡng duy nhất phù hợp cho mọi hệ thống.

## 7. Kiểm soát quyền theo lớp trong lakehouse và pipeline

Trong phạm vi Data Engineering, phân quyền được xác lập ở nhiều nơi. Đội vận hành cần vẽ đường đi và kiểm tra ranh giới quyền của từng lớp.

| Lớp | Điểm kiểm soát cần có | Sai sót thường gặp |
|---|---|---|
| **Nguồn PostgreSQL/Kafka** | Role chỉ đọc/ghi phù hợp; topic ACL; connector identity và secret riêng | Một connector có quyền truy cập tất cả database/topic |
| **Bronze/object storage** | Bucket/path policy, mã hóa, cấm direct-read trái phạm vi, logging | Reader dùng URL tới file raw để bỏ qua SQL policy |
| **Silver** | Schema/table grant, RLS, column policy, phân loại PII | Bảng chuẩn hóa cấp quyền rộng hơn nguồn |
| **Spark/dbt/điều phối** | Workload identity, tách quyền đọc/ghi, credential ngắn hạn, secret manager | Job chạy bằng tài khoản admin hoặc chia sẻ token cố định |
| **Gold/semantic layer** | Quyền theo sản phẩm, tenant filter, kiểm tra dữ liệu dẫn xuất | Bảng aggregate thiếu tenant_id và bị mở cho mọi tenant |
| **BI/API/feature store** | Quyền consumer, cơ chế kiểm soát export, audit, TTL cache | Filter UI thay thế quyền DB; cache của tenant A trả cho tenant B |
| **Catalog/lineage/audit** | Phân quyền metadata, bảo vệ log và danh sách consumer | Tên trường nhạy cảm/URI nguồn hoặc bản ghi audit làm lộ thông tin |

### 7.1. Danh tính của pipeline là một chủ thể riêng

Ví dụ, **spark_gmv_job** cần:

- Đọc **silver.orders** và dữ liệu thanh toán liên quan theo đúng phạm vi job.
- Ghi **gold.daily_sales** qua quy trình commit/công bố được phép.
- Ghi metadata run/lineage và chỉ số chất lượng vào đích giám sát.

Job này **không cần** quyền tạo tài khoản, cấp role, xóa toàn bộ bảng, đọc mọi bucket hoặc giải mã trường PII ngoài mục tiêu xử lý. Nếu cần biến đổi dữ liệu nhạy cảm, chỉ cấp trường cụ thể cùng quyền trong thời gian chạy và kiểm tra quyền với output.

Tách danh tính theo môi trường: **pipeline_dev** không được sử dụng credential production. Các hệ thống có hỗ trợ workload identity hoặc short-lived credentials nên ưu tiên thay vì đưa password tĩnh trong notebook, YAML, biến môi trường in log hoặc repository.

### 7.2. Kiểm soát lan truyền dữ liệu nhạy cảm

Một phép SELECT trong dbt hoặc Spark có thể tạo bảng mới chứa lại email khách hàng. Quyền nguồn không nhất thiết được kế thừa tự động sang đích. Vì vậy quy trình xuất bản cần:

1. Phân loại input, cột nhạy cảm và giới hạn tenant theo metadata catalog.
2. Kiểm tra output mới giữ những cột nào, có biến đổi khiến dữ liệu vẫn nhận dạng được không.
3. Gán owner, classification, chính sách RLS/masking và vai trò consumer cho output **trước khi công bố**.
4. Kiểm thử consumer role có thể đọc đúng phạm vi và người không có quyền không thể đọc vượt scope.
5. Cập nhật lineage từ nguồn đến bảng dẫn xuất, dashboard, feature/API để phân tích phạm vi rò rỉ nếu quyền bị cấu hình sai.

Trong một hệ thống nhiều engine, kiểm tra xem query engine, API, Spark direct-read và file reader có cùng thực thi policy hay không. Chính sách trung tâm chỉ có hiệu lực ở những đường đọc thật sự tích hợp với bộ thực thi chính sách.

## 8. Mô hình chính sách khai báo và quản trị thay đổi quyền

Khi có nhiều dataset và consumer, có thể lưu policy dưới dạng mã cấu hình, gắn phiên bản và kiểm thử trong CI. Ví dụ dưới đây là **YAML minh họa do nhóm tự thiết kế**, không phải schema chuẩn của công cụ IAM/ABAC cụ thể.

~~~yaml
policy_id: "sales-daily-report-read"
version: "1.0.0"
effect: "allow"
actions: ["SELECT"]
resource:
  asset: "prod/gold/daily_sales"
  classification: "internal"
subject:
  required_roles: ["sales_report_reader"]
conditions:
  identity_active: true
  purpose: "reporting"
row_scope:
  tenant_id: "subject.authorized_tenants"
column_scope:
  allow: ["tenant_id", "business_date", "gmv_vnd"]
audit:
  log_decision: true
  log_access: true
~~~

**Lưu ý:** biểu thức **subject.authorized_tenants** trong ví dụ phải được engine chính sách thay bằng thuộc tính đã xác thực; không phải chuỗi SQL tự động có thể thực thi. Khi chọn nền tảng thực tế, cần ánh xạ policy sang ngôn ngữ/cơ chế hỗ trợ, kiểm chứng khả năng lọc hàng và cột, đồng thời xác định quy tắc khi nhiều policy cùng áp dụng.

Một quy trình thay đổi quyền có thể gồm:

1. Người dùng gửi yêu cầu nêu **tài sản, hành động, tenant, mục đích và thời hạn cần thiết**.
2. Owner tài sản và người có thẩm quyền phê duyệt xem xét tính cần thiết; quyền nhạy cảm có thể yêu cầu phê duyệt kép.
3. Thay đổi role/policy được review như code, kiểm tra xung đột với quyền đã có và thử nghiệm trong môi trường an toàn.
4. Triển khai theo phiên bản; ghi **ai phê duyệt, ai áp dụng, khi nào và phạm vi nào thay đổi**.
5. Theo dõi audit, thu hồi quyền hết hạn hoặc không còn mục đích và rà soát quyền định kỳ.

Không nên gán role quản trị chỉ để giải quyết một truy vấn tạm thời. Với tình huống khẩn cấp, dùng quy trình **break-glass** có thời hạn ngắn, xác nhận danh tính mạnh, lý do rõ ràng, cảnh báo tức thời và đánh giá sau khi kết thúc.

## 9. Kiểm thử phân quyền bằng kết quả cho phép và từ chối

Kiểm thử quyền cần thực hiện trên **đường truy cập thật của từng danh tính**, không chỉ đọc lại file cấu hình. Ngoài các ca thành công, ưu tiên các **negative tests** để xác định chính sách từ chối đang hoạt động.

### 9.1. Bộ kiểm thử dựa trên dữ liệu mẫu

| Ca | Đăng nhập/hành động | Kết quả cần quan sát |
|---|---|---|
| T01 | analyst_A SELECT gold.daily_sales | Đúng một hàng T_A, GMV = **300.000 VND** |
| T02 | analyst_B SELECT gold.daily_sales | Đúng một hàng T_B, GMV = **400.000 VND** |
| T03 | analyst_A cố lọc **tenant_id = 'T_B'** | Không nhận hàng T_B, dù sửa điều kiện WHERE |
| T04 | analyst_A SELECT silver.orders.customer_email | Bị từ chối do không có quyền |
| T05 | finance_A đọc trường không nhạy cảm của đơn T_A qua giao diện đối soát | Chỉ thấy đơn A101, A102 |
| T06 | finance_A yêu cầu email nguyên vẹn khi chưa được duyệt | Bị từ chối hoặc chỉ nhận giá trị đã mask |
| T07 | investigator_A xem email của order được phê duyệt trong CASE-001 | Được phép khi đúng tenant, đúng case và còn hạn |
| T08 | investigator_A dùng CASE-001 để xem B201 hoặc order ngoài vụ việc | Bị từ chối |
| T09 | spark_gmv_job đọc dữ liệu cần thiết, ghi bảng Gold được giao | Thành công và ghi audit/lineage |
| T10 | spark_gmv_job thử **GRANT** quyền hoặc đọc bucket không liên quan | Bị từ chối |
| T11 | analyst_A truy cập trực tiếp file raw bằng đường lưu trữ | Bị từ chối dù dashboard cho phép xem Gold |
| T12 | Người dùng hết hiệu lực hoặc bị thu hồi tenant_membership | Không còn truy cập ở mọi đường đọc |

Nếu T03 chỉ trả về 0 hàng nhưng T11 vẫn tải được file raw của T_B, toàn hệ thống **chưa đạt yêu cầu bảo vệ tenant**. Tương tự, kiểm thử chỉ chạy bằng admin không phản ánh hiệu lực quyền của người dùng thực.

### 9.2. Thử vượt ranh giới qua job, view và cache

Ngoài truy vấn trực tiếp, kiểm tra:

- **View đặc quyền:** nếu view thuộc sở hữu role có quyền rộng, nó có thể vô tình trả dữ liệu vượt policy của người gọi; kiểm tra semantics quyền của engine hoặc dùng chế độ invoker khi phù hợp.
- **Service account dùng chung:** nếu app có một identity cho mọi tenant, kiểm tra ngữ cảnh tenant đã được xác thực và không tồn tại dữ liệu từ request trước do connection pooling.
- **Bảng dẫn xuất:** nếu Spark/dbt ghi bảng mới, bảo đảm row/column policy và tag nhạy cảm đã được áp dụng trước khi cho phép truy vấn.
- **Export:** người dùng có quyền xem dashboard không mặc nhiên được export toàn bộ hàng hoặc cột nhạy cảm.
- **Cache:** cache key phải bao gồm ranh giới quyền thích hợp; khi thu hồi quyền phải có cách vô hiệu cache hay token liên quan.
- **Aggregate nhỏ:** kiểm tra không suy luận được dữ liệu cá nhân từ các nhóm chỉ có một người.

Các trường hợp này thường không phát hiện được bằng phép thử “SELECT bảng có thành công hay không”.

## 10. Audit, giám sát và ứng phó sự cố truy cập

Đối với mỗi quyết định nhạy cảm, hệ thống nên ghi các trường tối thiểu:

| Trường audit | Ý nghĩa |
|---|---|
| **timestamp, request_id** | Xác định thời điểm và tương quan sự kiện |
| **subject_id, effective_roles** | Ai yêu cầu và role nào thật sự có hiệu lực |
| **action, resource_id** | Hành động và tài sản được yêu cầu |
| **tenant_scope, columns_requested** | Phạm vi và các cột được đọc/xuất |
| **purpose, approval_id** | Căn cứ truy cập trong trường hợp có kiểm soát |
| **policy_id, policy_version, decision** | Quy tắc nào cho phép/từ chối |
| **data_access_path, client/workload** | SQL engine, API, BI, Spark, storage và nguồn thực thi |
| **result_count, bytes_returned** | Chỉ số phát hiện truy cập bất thường, nếu phù hợp chính sách bảo mật |

**Không ghi email gốc, token, password hoặc toàn bộ dữ liệu nhạy cảm vào log truy cập.** Bản thân audit log cũng cần được phân quyền, bảo vệ tính toàn vẹn, đặt thời hạn lưu giữ và tránh trở thành nơi chứa bản sao dữ liệu.

Các tín hiệu giám sát hữu ích gồm: số truy vấn bị từ chối tăng bất thường, lượt export lớn, truy cập ngoài giờ của tài khoản đặc quyền, bổ sung role rộng, thay đổi mapping tenant, truy cập cùng lúc nhiều tenant, tần suất đọc PII theo case và sai lệch chính sách giữa engine.

Nếu phát hiện tenant A xem được bản ghi tenant B:

1. Chặn hoặc thu hồi quyền/credential bị lộ, khóa đường truy cập không kiểm soát và bảo toàn audit log.
2. Xác định đường đọc tạo rò rỉ: bảng, view, bucket, cache, API, query engine hay service account.
3. Dùng lineage và log để lập danh sách tập dữ liệu, người dùng, lần truy vấn và sản phẩm tiêu thụ có thể bị ảnh hưởng.
4. Sửa chính sách gốc, kiểm tra lại toàn bộ các đường đọc và chạy bộ negative tests trước khi mở lại quyền.
5. Thực hiện quy trình xử lý sự cố và nghĩa vụ thông báo theo chính sách/tổ chức và pháp luật áp dụng.

Lineage cho biết **dữ liệu có thể đã chảy tới đâu**; audit và bằng chứng truy vấn mới cho biết **ai thực sự truy cập lúc nào**. Cần kết hợp cả hai khi điều tra.

## 11. Quy trình triển khai thực tế trong một dự án lakehouse

### Bước 1: Kiểm kê tài sản và phân loại

Lập danh mục nguồn, Bronze/Silver/Gold, bảng/report/feature/API, phân loại dữ liệu theo độ nhạy cảm, ghi owner, tenant_id, phạm vi địa lý và thời hạn lưu trữ. Dùng lineage để nối bản gốc với tài sản dẫn xuất.

### Bước 2: Xác định nhóm danh tính và quyền tối thiểu

Phân biệt analyst, finance, investigator, job ingest, job transform, BI consumer, admin và auditor. Mỗi danh tính chỉ có quyền trên tài sản và thao tác cần làm; loại bỏ tài khoản chung không có khả năng quy trách nhiệm.

### Bước 3: Viết ma trận RBAC + ABAC + scope

Với từng yêu cầu nghiệp vụ, điền **subject, action, resource, context, row scope, column scope**. Định nghĩa ưu tiên từ chối, cách xử lý thuộc tính thiếu, hạn truy cập và ngoại lệ.

### Bước 4: Thực thi ở điểm kiểm soát tin cậy

Áp dụng IAM cho môi trường và storage; quyền bảng cho query engine; RLS/column policy cho dữ liệu nhạy cảm; quyền workload và chính sách kết quả cho Spark/dbt; giới hạn export, API và cache. Không tạo đường đọc bỏ qua policy.

### Bước 5: Kiểm thử theo cả hai chiều

Kiểm thử user được phép **thấy đúng dữ liệu** và user không được phép **không thấy dữ liệu**. Mở rộng sang join, view, materialized table, đường file, export, dashboard, quyền kế thừa và dữ liệu sau thu hồi.

### Bước 6: Đưa vào DataOps

Lưu chính sách và hợp đồng quyền theo phiên bản, review thay đổi trong CI, kiểm soát quyền cấp phát, triển khai có giám sát, gắn audit/lineage vào run metadata và rà soát quyền định kỳ. Khi thêm bảng Gold mới, tự kiểm tra classification và policy trước khi công bố.

## 12. Bài thực hành tự kiểm tra

Dùng dữ liệu bốn đơn ở mục 3 và ma trận phân quyền ở mục 4. Giả sử hệ thống đang có ba lỗi: (i) bảng Gold không bật RLS; (ii) **analyst_A** được cấp trực tiếp quyền đọc bucket Bronze; (iii) **spark_gmv_job** dùng cùng credential admin của một nhân viên.

**Yêu cầu:**

1. Với dữ liệu mẫu, analyst_A và analyst_B phải thấy GMV nào? Vì sao chỉ dùng điều kiện WHERE ở dashboard là chưa đủ?
2. Hãy chỉ ra ít nhất hai đường rò rỉ dù một dashboard đã ẩn cột **customer_email**.
3. Đề xuất cách sửa ba lỗi, xác định nơi thực thi chính sách và ít nhất bốn kiểm thử âm tính cần bổ sung.
4. Nếu finance_A được duyệt đọc email của **A101** trong CASE-001 đến 18:00 ngày 20/12/2026, cần xác minh các thuộc tính nào trước khi trả email? Điều gì phải xảy ra khi hết hạn?

### Gợi ý tự đối chiếu

1. analyst_A chỉ thấy **T_A = 300.000 VND**; analyst_B chỉ thấy **T_B = 400.000 VND**. Nếu không có RLS hoặc một lớp tương đương ở nơi thực thi, người dùng có thể tự đổi/bỏ filter để lấy dữ liệu tenant khác.
2. Có thể đọc thẳng file Bronze qua bucket; truy vấn Silver bằng tài khoản có quyền rộng; đọc bản sao ở một bảng Gold/view/export/cache khác chưa được kiểm soát. Việc ẩn trường trên UI không ngăn các đường này.
3. Bật và thử RLS hoặc row access policy cho bảng Gold; thu hồi quyền bucket raw khỏi analyst_A và khóa direct-read; tách workload identity của Spark với quyền nguồn/đích tối thiểu. Negative tests: analyst_A truy vấn T_B; analyst_A đọc email Silver; analyst_A tải file raw; spark_gmv_job thử GRANT hoặc đọc dữ liệu ngoài nhiệm vụ; role đã thu hồi truy cập từ cache/API.
4. Kiểm tra danh tính đã xác thực, vai trò và clearance, tenant T_A, mã case đang hoạt động, order A101 nằm trong phạm vi được phê duyệt, purpose hợp lệ, thời điểm hiện tại trước hạn và chính sách không bị thu hồi. Sau 18:00 ngày 20/12/2026, yêu cầu xem email nguyên vẹn phải bị từ chối; cần loại bỏ token/cache/quyền tạm nếu chúng còn có thể cho phép đọc.

## Ghi nhớ

Trong hệ thống dữ liệu, **được đăng nhập không có nghĩa được đọc mọi bảng**; **được SELECT một bảng không có nghĩa được xem mọi hàng và cột**. Hãy phối hợp **RBAC để cấp quyền theo vai trò**, **ABAC để đánh giá thuộc tính và bối cảnh**, và **data scope để giới hạn hàng, cột, tenant, môi trường, hành động và thời gian**. Thực thi chính sách ở mọi đường đọc thực tế của lakehouse, pipeline và consumer; kiểm thử cả ca cho phép lẫn từ chối; ghi audit để có thể giải thích và kiểm soát quyền xuyên suốt vòng đời dữ liệu.
