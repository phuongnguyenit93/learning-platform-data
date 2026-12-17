# Quản lý quyền cấp bảng, cột và hàng khi công cụ hỗ trợ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt cấp quyền **bảng**, **cột** và **hàng**; chỉ ra tác động của từng cấp lên câu truy vấn, pipeline và dữ liệu đầu ra.
2. Thiết kế vai trò và chính sách theo nguyên tắc **quyền tối thiểu** (least privilege), kết hợp RBAC và thuộc tính ngữ cảnh khi nền tảng hỗ trợ.
3. Đọc và xây dựng ví dụ kiểm soát `SELECT` trên bảng/cột, chính sách lọc hàng (row-level security, RLS) và giới hạn của che dữ liệu (masking).
4. Xác định **điểm thực thi quyền thực sự** khi dữ liệu được truy vấn qua warehouse, lakehouse, Spark, dbt, BI hoặc được đọc trực tiếp từ object storage.
5. Kiểm thử cả trường hợp được phép và bị từ chối, theo dõi thay đổi chính sách, và xử lý rủi ro khi schema, công cụ hoặc đường truy cập thay đổi.

## 1. Vì sao Data Engineering cần kiểm soát đến từng bảng, cột và hàng?

Một pipeline thường nhận dữ liệu từ hệ thống giao dịch, xử lý theo lô hoặc thời gian thực, lưu trong lakehouse/kho dữ liệu rồi phục vụ mô hình phân tích và dashboard. Các thành phần Spark, dbt, bộ điều phối, data quality và BI có thể sử dụng **cùng tài sản dữ liệu** nhưng không nên có cùng quyền.

Giả sử bảng `curated.orders` gồm mã đơn, mã khách, khu vực, số tiền và email khách hàng:

- Nhân viên kinh doanh khu vực Hồ Chí Minh cần xem đơn thuộc khu vực của mình để theo dõi doanh số, nhưng không cần email.
- Chuyên viên phân tích tổng hợp cần toàn bộ số tiền và thời gian giao dịch để tính báo cáo, nhưng không cần email hoặc các định danh cá nhân.
- Pipeline nạp dữ liệu cần quyền ghi vào đích theo nhiệm vụ và đọc từ nguồn được phép.
- Nhân sự có nhiệm vụ xử lý yêu cầu bảo vệ dữ liệu có thể cần truy cập một số dữ liệu nhạy cảm dưới quy trình phê duyệt và ghi audit.

Nếu chỉ cấp `SELECT` cho toàn bảng rồi trông chờ từng dashboard tự ẩn trường nhạy cảm, một truy vấn trực tiếp có thể bỏ qua bộ lọc giao diện. Mục tiêu của quản lý quyền là đặt chính sách ở **lớp thực thi đáng tin** cho từng đường truy cập.

Ba câu hỏi khác nhau cần được trả lời:

- **Bảng (table):** Chủ thể có được truy cập hoặc sửa đối tượng dữ liệu không?
- **Cột (column):** Chủ thể được đọc hoặc thao tác với những thuộc tính nào trong bảng?
- **Hàng (row):** Trong những hàng thỏa điều kiện truy vấn, chủ thể được thấy hoặc sửa những hàng nào?

Ba lớp này bổ sung cho nhau; kiểm soát cột không tự thay thế RLS, và RLS không tự giấu cột nhạy cảm.

## 2. Mô hình quyền: chủ thể, tài nguyên, hành động và ngữ cảnh

Một quyết định truy cập có thể mô tả bằng bốn thành phần:

| Thành phần | Ví dụ | Câu hỏi |
| --- | --- | --- |
| **Principal** (chủ thể) | Login người dùng, group/role, service account Spark/dbt | Ai đang thực hiện? |
| **Resource** (tài nguyên) | Catalog, schema, bảng `orders`, cột `customer_email`, hàng có `tenant_id='hcm'` | Truy cập vào đâu? |
| **Action** (hành động) | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, thay đổi schema, cấp quyền | Muốn làm gì? |
| **Context** (ngữ cảnh) | Môi trường prod/dev, team, tenant được gán, nhãn nhạy cảm, mục đích sử dụng | Điều kiện nào cần đúng? |

Hai cách thiết kế chính:

- **RBAC (role-based access control):** quyền cấp cho vai trò, vai trò gán cho người dùng hoặc danh tính dịch vụ. Ví dụ `sales_hcm` có quyền đọc một số cột của bảng đơn hàng và chịu RLS theo tenant.
- **ABAC (attribute-based access control):** quyền phụ thuộc thuộc tính được quản trị đáng tin, ví dụ dữ liệu có nhãn `restricted`, người dùng thuộc bộ phận kiểm toán, môi trường `prod`, thời hạn cấp quyền còn hiệu lực. Không phải engine nào cũng có ABAC đầy đủ hoặc đánh giá chính sách theo cùng cách.

Một mô hình lai thường thực tế: **role** xác định quyền nền, còn thuộc tính/nhãn đáng tin quyết định lọc hàng, masking và điều kiện bổ sung. Định nghĩa policy nên có người sở hữu, phạm vi, hành động, cách đánh giá và thời điểm hiệu lực.

**Nguyên tắc tối thiểu:** chỉ cấp đủ quyền để hoàn thành nhiệm vụ, trong khoảng thời gian và môi trường cần thiết. Hạn chế cấp trực tiếp cho từng người, dùng nhóm và service identity riêng cho việc nạp dữ liệu, biến đổi, kiểm tra và phục vụ.

## 3. Ba cấp kiểm soát quyền

### 3.1. Cấp bảng: có được truy cập đối tượng hay không?

Cấp bảng thường điều khiển khả năng đọc/ghi/điều chỉnh một table/view trong phạm vi schema hoặc catalog. Ví dụ:

- `SELECT`: đọc dữ liệu được cho phép.
- `INSERT`: thêm hàng, nếu các chính sách ghi cho phép.
- `UPDATE` hoặc `DELETE`: sửa/xóa hàng, nếu các chính sách liên quan cho phép.
- `ALTER`, `DROP`, `OWNERSHIP`, `GRANT`: quyền quản trị đối tượng, thường **không** nên trao cho nhóm chỉ phân tích.

Tên quyền và cơ chế inheritance khác nhau theo database. Trong nhiều hệ thống, người dùng cần cả quyền dùng catalog/schema lẫn quyền trên table. Một nhóm có quyền `SELECT` không có nghĩa tự động được `INSERT`; ngược lại, **quyền quản trị hoặc owner** có thể tạo đường vòng ngoài tập quyền đã liệt kê.

Cần xét quyền được thừa hưởng qua group/role, quyền mặc định của đối tượng mới, role `PUBLIC` nếu hệ thống có, và quyền từ các role khác. Việc thêm một grant rất hẹp không có tác dụng giới hạn nếu một grant rộng hơn vẫn đang tồn tại.

### 3.2. Cấp cột: giới hạn trường được đọc hoặc biến đổi

Giả sử chỉ muốn công khai `order_id`, `tenant_id`, `created_at` và `amount`, nhưng không công khai `customer_email`.

Có hai cách khác nhau:

1. **Column permission:** không cấp quyền đọc cột `customer_email`. Truy vấn tham chiếu cột này bị từ chối nếu không có đường quyền khác.
2. **Column masking:** cho phép truy vấn cột nhưng trả về giá trị đã biến đổi, chẳng hạn `NULL`, một dạng đã che hoặc token, theo policy và principal. Người được cấp quyền đặc biệt có thể thấy giá trị thật.

| Cơ chế | Khi người dùng gọi `SELECT customer_email` | Tình huống phù hợp |
| --- | --- | --- |
| Không có quyền cột | Từ chối truy vấn hoặc không thể sử dụng cột theo semantics engine | Không có nhu cầu biết trường nhạy cảm |
| Masking | Trả giá trị đã che nếu policy/engine áp dụng | Ứng dụng cần giữ schema nhưng không được nhận giá trị gốc |
| View chỉ chứa cột an toàn | Truy vấn view không có trường nhạy cảm | Engine không hỗ trợ column grants/masking, cần phục vụ một tập cột rõ ràng |

**Masking không phải xóa dữ liệu.** Dữ liệu gốc vẫn ở tầng lưu trữ và có thể lộ qua đường truy cập không áp dụng mask. Token/hàm băm tất định cũng có thể cho phép liên kết giữa các bản ghi; không tự xem chúng là dữ liệu ẩn danh hoàn toàn. Cần kiểm tra điều kiện lọc, `JOIN`, `GROUP BY`, `ORDER BY`, UDF, export và query history theo semantics engine: masked expression có thể làm thay đổi logic hoặc bộc lộ thông tin gián tiếp.

### 3.3. Cấp hàng: chỉ cho phép hàng thỏa chính sách

Row-level security hoặc **row filter/row access policy** dùng một vị từ được engine thực thi để giới hạn hàng mà principal có thể thấy. Ví dụ:

- Nhóm `sales_hcm` chỉ được đọc hàng có `tenant_id = 'hcm'`.
- Nhóm `sales_hn` chỉ được đọc `tenant_id = 'hn'`.
- Nhóm phân tích toàn vùng có thể được thấy cả hai tenant nếu có chính sách được duyệt; quyền này không tự cho phép đọc email.

Khác với bộ lọc `WHERE` do người dùng viết, RLS được **engine áp dụng độc lập với ý định của người truy vấn** khi truy vấn đi qua điểm kiểm soát đúng. Nếu người dùng bỏ `WHERE tenant_id = 'hcm'`, hàng tenant khác vẫn phải bị loại.

Với tác vụ **ghi**, quyền đọc hàng chưa đủ. Một số engine tách:

- `USING`: những hàng đang tồn tại có thể được đọc/được chọn để sửa/xóa.
- `WITH CHECK`: giá trị của hàng mới hoặc hàng sau `INSERT/UPDATE` có thỏa policy không.

Nếu chỉ xây chính sách đọc, không suy diễn rằng mọi thao tác `INSERT` hoặc `UPDATE` đều an toàn. Mỗi engine có semantics và hành động áp dụng khác nhau; cần kiểm tra policy được bật thực sự cho từng loại lệnh.

### 3.4. Kết hợp các cấp

Về mặt yêu cầu nghiệp vụ, để hiển thị `amount` của một đơn hàng cần có đủ:

~~~text
Principal được phép truy vấn tài sản
  AND được phép tham chiếu cột amount
  AND hàng đơn hàng thỏa row policy
  AND truy cập đi qua engine/endpoint thực thi chính sách
~~~

Đây là **mô hình tư duy**, không phải công thức thực thi chung cho mọi vendor. Các engine khác nhau ở thứ tự áp dụng policy, tương tác giữa nhiều policy, owner bypass, masking và quyền thừa hưởng.

Một truy vấn `SUM(amount)` thường tổng hợp trên những hàng mà principal được phép thấy khi engine áp RLS đúng. Tuy nhiên báo cáo tổng hợp trên nhóm quá nhỏ vẫn có thể lộ thông tin nhạy cảm qua suy luận; khi cần phải có thêm các biện pháp như giới hạn nhóm, chống truy vấn suy diễn, hoặc chỉ cho phép tập báo cáo đã phê duyệt.

## 4. Chính sách dựa trên vai trò và thuộc tính: chọn nguồn tin cậy

Trong mô hình nhiều tenant, điều nguy hiểm là dùng một biến do người dùng tùy ý đặt làm bằng chứng họ thuộc tenant đó. Ví dụ `WHERE tenant_id = :tenant_id` ở client hoặc session setting không được khóa chặt **không tương đương RLS đáng tin**.

Một thiết kế an toàn hơn cần:

1. Xác thực principal ở đầu vào; không lấy `user_id`, `group` hoặc `tenant_id` từ payload không được chứng thực.
2. Xác định role và tenant entitlement từ hệ thống IAM/registry được quản trị hoặc danh tính database riêng biệt.
3. Truyền ngữ cảnh đã xác thực tới đúng engine; với connection pool, reset/tái gán session context đúng từng request, tránh rò tenant.
4. Thiết kế **fail-closed** khi thiếu hoặc sai ngữ cảnh: từ chối hoặc trả tập hàng rỗng theo ngữ nghĩa đã kiểm chứng.
5. Tách quyền policy admin/owner khỏi người chỉ đọc; audit thay đổi membership và policy.

Một số hệ quản trị kết hợp nhiều policy cùng loại theo phép **OR**, một số có policy hạn chế theo **AND**, và một số có thứ tự/precedence riêng. Vì vậy, thêm một policy “chỉ đọc tenant A” không bảo đảm giới hạn nếu principal vẫn nhận một policy rộng hơn qua role khác. Đánh giá quyền phải xét **toàn bộ effective privileges**, không chỉ một câu lệnh GRANT.

## 5. Ví dụ cụ thể với PostgreSQL: SELECT theo cột + RLS theo tenant

Ví dụ này dùng PostgreSQL để minh họa cú pháp của **một engine có column grants và RLS**. Đừng chép cú pháp sang Spark SQL, Trino, BigQuery hay một warehouse khác mà không chuyển đổi theo hệ thống đó.

Giả định môi trường thực hành có bảng:

| Cột | Kiểu minh họa | Ý nghĩa |
| --- | --- | --- |
| `order_id` | `BIGINT` | Mã đơn |
| `tenant_id` | `TEXT` | Mã tenant `hcm` hoặc `hn` |
| `created_at` | `TIMESTAMPTZ` | Thời gian phát sinh đơn |
| `amount` | `NUMERIC(12,2)` | Giá trị giao dịch |
| `customer_email` | `TEXT` | Thông tin cá nhân cần hạn chế |

Bảng `curated.orders` đã tồn tại, do role quản trị dữ liệu sở hữu. Chỉ quản trị viên có quyền phù hợp chạy mã thiết lập, trong schema thử nghiệm **không có grant rộng `SELECT` qua `PUBLIC` hoặc role thừa hưởng**.

~~~sql
-- Chạy với vai trò quản trị thích hợp trong môi trường thử nghiệm.
CREATE ROLE sales_hcm NOLOGIN;
GRANT USAGE ON SCHEMA curated TO sales_hcm;

-- Chỉ các cột này được đọc. KHÔNG GRANT SELECT toàn bảng.
GRANT SELECT (order_id, tenant_id, created_at, amount)
ON TABLE curated.orders
TO sales_hcm;

-- Áp dụng RLS cho truy vấn đi qua bảng này.
ALTER TABLE curated.orders ENABLE ROW LEVEL SECURITY;

-- sales_hcm chỉ thấy đơn thuộc tenant hcm.
CREATE POLICY p_orders_sales_hcm_read
ON curated.orders
FOR SELECT
TO sales_hcm
USING (tenant_id = 'hcm');
~~~

Ở PostgreSQL, nếu bật RLS nhưng không có policy cho lệnh/vai trò thích hợp, hành vi mặc định đối với hàng bị giới hạn là **không cho qua**. Tuy nhiên:

- **Table owner** thông thường có thể bypass RLS; `FORCE ROW LEVEL SECURITY` làm owner cũng chịu RLS trong phạm vi hỗ trợ.
- Superuser và role có thuộc tính `BYPASSRLS` vẫn có thể bypass; các đường quản trị/sao chép dữ liệu đặc biệt phải được đánh giá riêng.
- Một role có quyền `SELECT` toàn bảng được thừa hưởng từ nơi khác vẫn có thể đọc cột ngoài ý định; phải kiểm tra các grants khác.
- Các policy dạng permissive có thể kết hợp theo OR. Một policy rộng trên cùng principal có thể làm lộ thêm hàng.
- Quyền truy cập bảng không cấp quyền truy cập file storage bên ngoài PostgreSQL; đường truy cập khác có cơ chế riêng.

Khi muốn cả table owner chịu RLS trong một thiết kế phù hợp, quản trị viên có thể cân nhắc thêm:

~~~sql
ALTER TABLE curated.orders FORCE ROW LEVEL SECURITY;
~~~

Lệnh này **không** làm mất đặc quyền bypass của superuser/`BYPASSRLS`, và có thể ảnh hưởng job quản trị do owner thực hiện. Cần thử trước khi áp dụng ở production.

### 5.1. Kiểm tra kết quả dưới đúng danh tính

Giả sử bảng có các hàng thử nghiệm sau (email dùng miền `.invalid` để tránh dữ liệu thật):

| order_id | tenant_id | amount | customer_email |
| ---: | --- | ---: | --- |
| 101 | hcm | 100.00 | a@example.invalid |
| 102 | hcm | 200.00 | b@example.invalid |
| 103 | hn | 300.00 | c@example.invalid |
| 104 | hn | 80.00 | d@example.invalid |
| 105 | hcm | 50.00 | e@example.invalid |
| 106 | hn | 120.00 | f@example.invalid |

Role `sales_hcm` có quyền đọc các cột đã nêu và chỉ nhìn thấy 3 hàng của `hcm`. Kiểm tra ở **kết nối thử nghiệm không có đặc quyền bypass**, bằng cách đăng nhập với principal thử nghiệm được gán `sales_hcm`, hoặc dùng `SET ROLE` nếu người kiểm thử được phép làm vậy:

~~~sql
SET ROLE sales_hcm;

SELECT order_id, tenant_id, amount
FROM curated.orders
ORDER BY order_id;
-- Kỳ vọng: 101, 102, 105.

SELECT COUNT(*) AS num_orders, SUM(amount) AS total_amount
FROM curated.orders;
-- Kỳ vọng: 3 và 350.00.

SELECT order_id
FROM curated.orders
WHERE tenant_id = 'hn';
-- Kỳ vọng: 0 hàng.

SELECT customer_email
FROM curated.orders;
-- Kỳ vọng: lỗi thiếu quyền trên cột/tài nguyên liên quan.

RESET ROLE;
~~~

**Giới hạn kiểm thử:** `SET ROLE` chỉ là kỹ thuật cho harness được cấp phép; nó không mô phỏng đầy đủ xác thực, membership hoặc kết nối ứng dụng của người dùng cuối. Kết quả ở trên chỉ đúng nếu không có grant/policy rộng khác và RLS thực sự có hiệu lực dưới role thử nghiệm.

### 5.2. Nhiều tenant và policy động

Không nên tạo một tài khoản `sales_hcm` dùng chung rồi cho mọi người có thể chuyển sang role tenant khác. Trong sản phẩm nhiều tenant, nên quản lý entitlement theo principal đã xác thực, dùng cơ chế policy động hoặc role/identity riêng nếu engine hỗ trợ an toàn.

Nếu phải dùng biến session để chọn tenant, nó phải được thiết lập và bảo vệ bởi thành phần tin cậy, được reset khi trả kết nối về pool và không được cho phép người dùng tự đổi tùy ý. Nếu không chứng minh được các điều kiện này, **không** dùng session variable làm ranh giới bảo mật của tenant.

Với `INSERT/UPDATE`, cần policy tương ứng cho dữ liệu mới hoặc đã sửa (`WITH CHECK` trong PostgreSQL), ngoài quyền ghi tối thiểu. Ví dụ bài học chỉ cấp `SELECT`, do đó không cần mở rộng sang ghi.

## 6. Khi công cụ không hỗ trợ đủ: view, masking và bảng phục vụ riêng

Cụm “khi công cụ hỗ trợ” rất quan trọng: không phải hệ thống nào cũng cho phép `GRANT SELECT` riêng từng cột hoặc gắn RLS trực tiếp vào một bảng.

**Giải pháp thường gặp:**

- **View giới hạn cột:** chỉ công bố các trường an toàn; người xem view **không** có quyền tự đọc bảng gốc. Phù hợp với báo cáo không cần PII.
- **Secured view có lọc hàng:** viết điều kiện ngay trong view nhưng phải kiểm tra execution identity, quyền owner/definer, security mode và mọi đường vào bảng gốc. Không mặc định mọi view giữ nguyên semantics RLS của bảng.
- **Dynamic masking:** dùng mask policy của engine để ẩn hoặc biến đổi giá trị theo role/tag/context nếu hệ thống hỗ trợ.
- **Bảng/mart phục vụ đã giảm dữ liệu:** materialize dữ liệu được tối thiểu hóa, ví dụ doanh thu theo ngày/khu vực, không chứa email hoặc định danh khách. Đầu ra này có vòng đời, phân quyền và chính sách riêng.

Ví dụ **view chỉ chọn cột** khi engine hỗ trợ SQL view:

~~~sql
-- Chỉ minh họa phép chiếu; quyền truy cập base table
-- và semantics owner/invoker phải được xác minh theo engine.
CREATE VIEW serving.orders_public_columns AS
SELECT order_id, tenant_id, created_at, amount
FROM curated.orders;
~~~

Nếu người sử dụng vẫn có quyền đọc `curated.orders`, view phía trên **không bảo vệ được** `customer_email`. View cũng không tự thay thế row policy: cần thiết kế filter/role phù hợp và thử đường truy cập thực tế.

Minh họa **khái niệm** về masking, không phải cú pháp chung của mọi sản phẩm:

~~~text
customer_email_display =
  IF trusted_role_has("pii_access")
  THEN customer_email
  ELSE MASK(customer_email)
~~~

Masking phải được engine áp đặt tại nơi đọc. Không dùng một biểu thức ở dashboard để làm rào chắn khi người dùng còn quyền truy vấn dữ liệu gốc.

## 7. Quyền được thực thi ở đâu trong kho dữ liệu và lakehouse?

Khi triển khai kho dữ liệu và lakehouse, câu hỏi đầu tiên không phải “đã viết policy chưa?” mà là “**mọi đường đọc/ghi dữ liệu có đi qua policy không?**”.

| Lớp/công cụ | Khả năng thường gặp | Điểm cần kiểm tra |
| --- | --- | --- |
| PostgreSQL hoặc RDBMS có hỗ trợ | Object grants; column privileges và RLS theo phiên bản/engine | Quyền owner/bypass, grant thừa hưởng, `USING`/`WITH CHECK`, view |
| Cloud warehouse hoặc catalog quản trị | Table grants, row access policies, column masking/tag policies tùy sản phẩm | Policy gắn đúng object, vai trò chạy query, giới hạn tính năng theo edition/version |
| Spark SQL với catalog/authorizer phù hợp | Có thể kiểm soát truy cập table, cột/hàng qua catalog hoặc nền tảng quản trị nếu hỗ trợ | Không mặc định Spark OSS tự thực thi nhất quán mọi column/RLS; đường đọc file trực tiếp |
| Iceberg/Delta hoặc định dạng bảng lakehouse | Table format/catalog cung cấp schema, snapshot, metadata; kiểm soát truy cập tùy engine/catalog | File Parquet/Delta/Iceberg có thể đọc qua object storage nếu credential cho phép |
| dbt | Khai báo model, grants hoặc post-hook trong khả năng adapter/warehouse; test phụ thuộc dữ liệu | dbt không phải policy engine chung; model mới cần phân quyền/nhãn sau khi tạo |
| BI/semantic layer | Giới hạn dashboard, dataset, filter người xem | Người dùng có thể truy vấn warehouse ngoài BI nếu vẫn có quyền |
| S3/object storage tương đương | IAM/ACL/bucket policy, encryption, network controls | Không tự có nghĩa row/column-level SQL trên file cho mọi client |

**Lưu ý về lakehouse:** Iceberg và Delta Lake trước hết cung cấp định dạng bảng, giao dịch/metadata và các khả năng quản lý dữ liệu. Quyền bảng/cột/hàng cần được thực thi qua **catalog/engine/nền tảng có cơ chế phù hợp** và lớp storage. Không thể chỉ thêm tag “confidential” vào file hoặc bảng rồi cho rằng mọi Spark, Trino, notebook và công cụ tải file đều tuân thủ.

### 7.1. Đường truy cập trực tiếp qua object storage

Giả sử một catalog thực thi RLS ở SQL engine, nhưng service account của notebook vẫn có `GetObject` đối với toàn bộ prefix chứa file Parquet gốc. Notebook có thể đọc file trực tiếp, bỏ qua row filter của SQL engine. Đây là lỗi kiến trúc thường gặp.

Một kiến trúc kiểm soát cần kết hợp:

~~~mermaid
flowchart LR
    U["Người dùng / ứng dụng"] --> G["Query engine + catalog policy"]
    G --> T["Bảng lakehouse"]
    T --> O["Object storage"]
    P["Service principal đặc quyền"] --> O
    X["Client khác không được cấp file access"] -. "Bị chặn" .-> O
~~~

Những kiểm soát có thể cần:

1. Giới hạn object-storage credentials cho người dùng cuối; yêu cầu truy vấn qua endpoint/catalog thực thi policy.
2. Chỉ cho engine hoặc service identity được ủy quyền đọc file gốc, với phạm vi tài nguyên hẹp nhất có thể.
3. Phân vùng raw/bronze chứa PII và dữ liệu phục vụ đã giới hạn vào vị trí, bucket hoặc quyền truy cập khác nhau khi thích hợp.
4. Đảm bảo snapshot/time travel, staging, export, cache, checkpoint, bản sao và log cũng nằm trong mô hình bảo vệ.
5. Định kỳ thử truy cập bằng đường SQL, API, notebook và object storage; test **đường vòng** quan trọng không kém test truy vấn thông thường.

**Mã hóa khi lưu trữ và khi truyền** bảo vệ dữ liệu trong những tình huống riêng, nhưng không thay thế quyền truy cập: một client được cấp khóa/quyền đọc file vẫn có thể đọc nội dung ngoài các RLS của SQL engine.

### 7.2. Service account của Spark, dbt và Airflow

Một job chạy dưới danh tính dịch vụ, không mặc nhiên mang quyền của người đã viết DAG hay người đang xem dashboard.

- **Airflow:** orchestrator có thể khởi chạy job; cần xét danh tính của worker và credential mà job dùng khi truy vấn nguồn/đích.
- **Spark:** executor/connector có thể đọc bảng qua catalog hoặc đọc file trực tiếp; những đường này có thể thực thi quyền khác nhau.
- **dbt:** khi build model, kết quả được tạo bằng quyền của tài khoản chạy dbt. Nếu model mới có dữ liệu nhạy cảm, phải cấp quyền và áp chính sách ở **bảng đầu ra** theo cơ chế warehouse; việc source bị mask cho người đọc tương tác không tự bảo vệ bản sao do pipeline đặc quyền tạo ra.
- **Data quality:** công cụ kiểm thử thường cần đọc dữ liệu; nên dùng role riêng có quyền đúng phạm vi và che/summarize kết quả thay vì ghi mẫu dữ liệu nhạy cảm vào log.
- **BI:** nên dùng mô hình kết nối và truyền danh tính đã kiểm thử; nếu mọi query chạy qua một service principal chung có quyền rộng, filter dựa trên danh tính người xem chỉ có giá trị khi lớp BI/engine đảm bảo thực thi đúng.

## 8. Thiết kế ma trận truy cập cho một data product

Tiếp tục với bảng `curated.orders`. Ta xét các nhóm công việc:

| Chủ thể | Phạm vi bảng | Cột được đọc | Hàng được đọc | Quyền ghi |
| --- | --- | --- | --- | --- |
| `sales_hcm` | `curated.orders` | `order_id`, `tenant_id`, `created_at`, `amount` | `tenant_id='hcm'` | Không |
| `sales_hn` | `curated.orders` | Các cột như `sales_hcm` | `tenant_id='hn'` | Không |
| `analytics_region` | Mart phân tích đã bỏ PII | Các cột tổng hợp được duyệt | Các vùng mà báo cáo được phép phục vụ | Không |
| `ingest_orders_svc` | Bảng đích của job nạp dữ liệu | Chỉ cột cần kiểm tra và ghi | Theo phạm vi nguồn/đích của job | Ghi tối thiểu được duyệt |
| `privacy_review` | Nguồn nhạy cảm thuộc ca được duyệt | Email khi thật sự cần | Phạm vi yêu cầu/case được xác thực | Theo chính sách riêng, có audit |

Các giá trị ở bảng là **yêu cầu chính sách**, không chứng minh engine hiện tại đã thực thi chúng. Đặc biệt:

- `analytics_region` có thể được cấp quyền vào mart tổng hợp không còn email, thay vì cho đọc raw orders và trông chờ masking.
- `ingest_orders_svc` không được cấp quyền `OWNERSHIP` hoặc `GRANT` toàn schema chỉ để nạp dữ liệu.
- `privacy_review` cần điều kiện cấp quyền có thời hạn và bằng chứng phê duyệt; nếu engine không hỗ trợ điều kiện động, quy trình có thể dùng role tạm thời được phê duyệt và thu hồi có kiểm soát.
- Dữ liệu từ source sang silver, mart và export có thể **thay đổi hình dạng nhưng không tự mất mức nhạy cảm**. Cần phân loại lại từng đầu ra, đối chiếu lineage và áp policy phù hợp.

### 8.1. Gắn nhãn nhạy cảm và owner

Tại giai đoạn thiết kế data product, ghi nhận:

- `customer_email`: PII, owner chịu trách nhiệm, mục đích sử dụng, thời hạn lưu và nhóm nào cần truy cập.
- `amount`: chỉ số giao dịch, có thể nhạy cảm theo tenant/khu vực.
- `tenant_id`: trường làm khóa lọc RLS; cần chứng minh giá trị tenant được gán đúng lúc ingest/transform.
- `order_id`: có thể được dùng để liên kết bảng; mã định danh không tự vô hại nếu cho phép tái nhận diện.
- `created_at`: có thể phục vụ phân tích, nhưng kết hợp thuộc tính khác có thể tạo suy luận nhạy cảm.

Catalog và lineage giúp **tìm** cột nhạy cảm và asset downstream; quyền truy cập được **thực thi** bởi những hệ thống hỗ trợ policy. Không đánh đồng gắn tag metadata với việc chính sách đã có hiệu lực trên mọi engine.

## 9. Triển khai chính sách trong quy trình DataOps

Một quy trình khả thi cho nhóm xây dựng warehouse/lakehouse gồm:

### Bước 1 — Kiểm kê đường truy cập

Liệt kê nguồn, bảng raw/bronze, silver, mart, topic, dashboard và export; với mỗi đối tượng, xác định các đường truy vấn qua SQL engine, API, object storage, file tải xuống hoặc service account.

**Đầu ra:** sơ đồ quyền hiện tại cùng các principal thực sự dùng để đọc/ghi. Nếu chưa biết danh tính nào đang được sử dụng ở một đường, đánh dấu **chưa xác minh**.

### Bước 2 — Phân loại dữ liệu và yêu cầu nghiệp vụ

Định nghĩa owner, data classification, tenant/region boundary, nhu cầu masking, phạm vi hàng và thời gian giữ quyền. Viết policy matrix theo hành động và vai trò; phân biệt thông tin được công bố rộng, nội bộ và nhạy cảm.

**Đầu ra:** ma trận truy cập có người phê duyệt và dữ kiện kiểm thử.

### Bước 3 — Chọn điểm thực thi

Xác minh engine/catalog/phiên bản có hỗ trợ table grants, column privileges, RLS, masking, policy theo tag và phối hợp nhiều công cụ hay không. Chọn secured view hoặc mart riêng nếu thiếu tính năng, đồng thời hạn chế quyền đọc bảng gốc.

**Đầu ra:** mapping yêu cầu → cơ chế thực thi cho từng đường truy cập, kèm giới hạn đã biết.

### Bước 4 — Áp dụng default-deny và triển khai có kiểm soát

Ưu tiên grant tường minh, tránh wildcard rộng, `PUBLIC` và service account dùng chung quyền cao. Áp policy qua migration/Infrastructure as Code khi nền tảng hỗ trợ; review thay đổi grants, RLS và masking như thay đổi code.

Thử trong môi trường có schema và data pattern tương đương; rollout theo nhóm người dùng để phát hiện công việc hợp lệ bị chặn. Có phương án rollback chính sách có thể kiểm soát, không để cấp quyền rộng tạm thời tồn tại vô thời hạn.

### Bước 5 — Kiểm thử bằng danh tính thực

Test vừa **positive** (đúng vai trò thấy đúng dữ liệu), vừa **negative** (sai vai trò bị từ chối). Không dùng tài khoản owner/superuser để khẳng định RLS của end user đã hoạt động.

Thử `SELECT *`, truy vấn chỉ cột cấm, truy vấn hàng tenant khác, `COUNT(*)`, `JOIN`, tổng hợp, view, prepared query, export, BI và file access. Kiểm tra insert/update/delete khi các hành động đó được cấp cho principal.

### Bước 6 — Gắn vận hành và audit

Theo dõi thay đổi role membership, grants, policy, truy vấn nhạy cảm được chấp thuận hoặc bị từ chối, và cảnh báo khi xuất hiện đường đọc mới. Định kỳ tái xác minh quyền thực tế từ IAM/catalog/engine.

Metrics có thể gồm:

| Chỉ số | Phương pháp | Điều cần chú ý |
| --- | --- | --- |
| Tỷ lệ tài sản nhạy cảm có policy | Tài sản nhạy cảm được xác minh có enforcement / tổng tài sản nhạy cảm đã kiểm kê | Mẫu số phải bao gồm bản sao và output mới |
| Coverage kiểm thử negative | Cặp principal–đường truy cập có test chặn đạt / số cặp ưu tiên đã định nghĩa | Không chỉ đo test SQL, còn file, API, BI |
| Quyền đặc biệt còn hiệu lực | Số grant tạm thời đang hoạt động, kèm thời hạn | Đối soát yêu cầu phê duyệt |
| Drift về quyền | Grant/policy/role thực tế khác baseline được duyệt | Có thể phát sinh khi job tạo lại bảng |
| Lỗi truy vấn do policy | Số trường hợp bị từ chối và lý do | Theo dõi tác động đến pipeline hợp lệ, không tự mở quyền rộng |
| Audit completeness | Sự kiện cần audit đã nhận / số sự kiện có thể đối chiếu | Log không tự chứng minh không có truy cập đường vòng |

Không ghi nguyên văn `customer_email`, token, mật khẩu hoặc dữ liệu đầu vào nhạy cảm vào audit log nhằm minh họa người dùng bị chặn. Audit nên ghi principal, đối tượng, hành động, quyết định, thời điểm và tham chiếu truy vấn phù hợp chính sách.

## 10. Thử nghiệm đa lớp: kiểm tra tránh bỏ lọt quyền

Khi test chính sách, chỉ chạy một câu `SELECT` thành công là chưa đủ. Một ma trận kiểm thử hữu ích:

| Kiểm thử | Danh tính | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| T1 | `sales_hcm` | Đọc `order_id`, `amount` ở bảng | Chỉ hàng `hcm` |
| T2 | `sales_hcm` | Đọc `customer_email` | Bị từ chối, không trả email |
| T3 | `sales_hcm` | Đọc bảng nhưng lọc `tenant_id='hn'` | Không có hàng `hn` |
| T4 | `sales_hcm` | `COUNT/SUM` không có `WHERE` | Chỉ tổng hợp hàng `hcm` |
| T5 | Service account chỉ đọc | `INSERT` hoặc thay policy | Bị từ chối |
| T6 | Principal không có quyền file gốc | Đọc trực tiếp object storage | Bị từ chối |
| T7 | BI end user không thuộc tenant | Xem dashboard hoặc gọi API dữ liệu | Không thấy hàng tenant khác |
| T8 | Pipeline sau khi tạo mart mới | Kiểm tra grants và phân loại cột nhạy cảm | Policy mới được áp dụng trước khi công bố |
| T9 | Role bị thu hồi quyền | Thử lại SQL, API, export sau thời gian propagation | Không còn đường truy cập được duyệt trước đó |
| T10 | Người được cho phép `UPDATE` trong mô hình mở rộng | Thử sửa hàng sang tenant khác | Bị chặn nếu vi phạm write policy |

Phải chuẩn bị dataset kiểm thử có ít nhất **hai tenant và một cột nhạy cảm**, tài khoản test khác nhau và đường đọc thực tế. Kiểm tra ở môi trường staging trước khi chạy các thao tác thay đổi quyền trên production.

### 10.1. Kiểm tra sai lệch khi schema và pipeline thay đổi

Các thay đổi có thể phá giả định quyền:

- Thêm cột `phone_number` nhưng role đang có `SELECT` toàn bảng → cột mới có thể bị công bố ngoài ý định.
- dbt `CREATE OR REPLACE` một view/table mới → grant hoặc policy có thể bị reset/không kế thừa đúng tùy engine và materialization.
- Spark ghi dữ liệu từ cột PII sang một mart mới → nếu mart không có phân loại mới, người đọc sẽ truy cập dữ liệu dưới tên khác.
- Pipeline tạo checkpoint hoặc export trong prefix storage rộng → principal có quyền file có thể bypass policy ở SQL layer.
- Chuyển engine từ warehouse SQL sang notebook Spark → policy cấp hàng/cột có thể không còn được thực thi nếu đường Spark mới không đi qua authorizer.
- Thay đổi membership một role hoặc thêm policy permissive → người dùng nhận thêm hàng/cột ngoài dự kiến.

Vì vậy, trong CI/CD hoặc sau deploy nên thực hiện **contract test về quyền** và cập nhật baseline theo schema, graph lineage và endpoint mới. Không suy ra “an toàn” chỉ từ việc unit test transform hay data quality đều pass.

### 10.2. Hiệu năng và khả năng sử dụng

RLS và masking có thể ảnh hưởng tối ưu hóa query, pruning, caching và kế hoạch join. Cần đo trên dữ liệu đủ lớn và truy vấn thật, nhưng không vì hiệu năng mà tắt policy ở một engine trong khi các engine khác vẫn bật. Nếu policy dùng lookup bảng entitlement, cần kiểm tra độ chính xác, sự sẵn có và hiệu năng của lookup; khi nguồn entitlement lỗi, chính sách phải xử lý theo hướng an toàn.

Hạn chế dữ liệu cũng có thể ảnh hưởng phép đo chất lượng. Ví dụ `COUNT(*)` của role `sales_hcm` chỉ phản ánh hàng HCM; nếu đội vận hành muốn kiểm tra tổng số đơn toàn hệ thống, hãy dùng **service role được phê duyệt rõ nhiệm vụ**, không cấp quyền rộng cho người xem dashboard.

## 11. Thực hành: thiết kế quyền cho pipeline và dashboard hai vùng

### Đề bài

Một nhóm Data Engineering lưu bảng `curated.orders` với sáu bản ghi giả lập của mục 5. Họ vận hành:

- Job Spark đọc `bronze.orders`, làm sạch rồi ghi `curated.orders`.
- Job dbt đọc `curated.orders`, tạo mart `mart.daily_revenue` theo ngày và tenant.
- Dashboard `Regional Revenue` phục vụ nhân viên kinh doanh HCM/HN; dashboard `Company Revenue` phục vụ nhóm tài chính.
- Một notebook phân tích và một công cụ xuất CSV cũng có thể kết nối warehouse.
- Bản Parquet của bảng raw nằm trong object storage.

Các yêu cầu:

1. `sales_hcm` chỉ đọc đơn `hcm`, không đọc `customer_email`; `sales_hn` tương tự với `hn`.
2. Nhóm tài chính được xem tổng doanh thu toàn công ty nhưng không cần dữ liệu email ở mức đơn.
3. Spark và dbt có danh tính dịch vụ riêng, chỉ được truy cập các input/output cần cho job.
4. Mọi đường đọc notebook, BI, export và object storage phải được xem xét; không dựa vào filter ở UI để bảo vệ raw data.
5. Nếu engine không hỗ trợ column grants hoặc RLS trên một đường, phải chọn cách phục vụ khác và ghi nhận hạn chế.

**Nhiệm vụ người học:**

1. Lập ma trận principal → bảng/view → cột → hàng → hành động cho 4 nhóm: sales HCM, sales HN, tài chính, Spark/dbt service.
2. Xác định policy nào đặt ở warehouse, policy nào cần ở object storage/catalog, và đường nào **không được phép** mở trực tiếp.
3. Dùng dữ liệu sáu hàng để tính số đơn và tổng số tiền `sales_hcm` nhìn thấy; giải thích kết quả nếu một người tự bỏ điều kiện `WHERE tenant_id='hcm'`.
4. Viết ba negative tests và hai positive tests, trong đó ít nhất một test đi qua đường **không phải BI**.
5. Đưa ra kế hoạch khi cột `customer_phone` được thêm và khi một dbt model mới sao chép trường email vào bảng `mart.customer_orders`.

### Tự đối chiếu

**Quyền đọc:** `sales_hcm` được bảng/các cột an toàn + row policy `tenant_id='hcm'`; `sales_hn` tương tự. Người tài chính nên đọc mart tổng hợp không chứa PII, hoặc view/bảng phục vụ được kiểm chứng; không cần quyền nguồn email. Service account chỉ nhận nhiệm vụ cụ thể của job, với phạm vi bảng/file được duyệt. Chính sách cụ thể phụ thuộc engine thực thi.

**Số liệu:** `sales_hcm` nhìn thấy các đơn 101, 102, 105: **3 đơn, tổng 350.00**. `sales_hn` nhìn thấy 103, 104, 106: **3 đơn, tổng 500.00**. Tổng toàn công ty là **6 đơn, 850.00**. Nếu RLS được engine thực thi chính xác, việc bỏ `WHERE` do người dùng viết **không** làm xuất hiện hàng tenant khác.

**Kiểm thử:** positive với role HCM đọc 3 đơn và tính tổng 350; positive với role HN thấy đúng 3 đơn. Negative: HCM truy vấn email bị từ chối; HCM lọc `tenant_id='hn'` không thấy hàng; người dùng báo cáo truy cập trực tiếp file Parquet gốc bị từ chối; ngoài ra test export hoặc notebook bằng principal giới hạn.

**Thay đổi:** thêm `customer_phone` phải cập nhật phân loại, quyền cột/masking và test; không dùng wildcard grant tự mở. Mart mới chứa email phải được kiểm tra lineage, yêu cầu nghiệp vụ và policy đầu ra **trước khi** cho dashboard hay người dùng truy cập. Nếu không thể thực thi row/column policy ở một đường, giới hạn direct access và xuất dữ liệu đã tối thiểu hóa qua lớp được kiểm soát.

## 12. Những sai lầm phổ biến

| Sai lầm | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Chỉ lọc hàng trong dashboard hoặc ứng dụng | Truy vấn trực tiếp bỏ qua filter | Đặt enforcement ở engine/catalog đáng tin và kiểm tra mọi đường |
| Gán role hẹp nhưng vẫn có `SELECT` toàn bảng qua nhóm khác | Quyền hiệu lực rộng hơn dự tính | Rà soát inherited grants, `PUBLIC`, owner và policy tổng hợp |
| Coi mask là ẩn danh tuyệt đối | Dữ liệu gốc và khả năng liên kết vẫn tồn tại | Phân loại, giới hạn quyền gốc và kiểm tra khả năng suy luận |
| Coi cài Spark hoặc dùng định dạng Iceberg/Delta là có RLS tự động | Đọc file trực tiếp hoặc engine khác có thể bypass | Kiểm tra authorizer/catalog và object-storage permissions |
| Dùng tenant ID do client tự khai báo làm điều kiện bảo mật | Người dùng có thể giả mạo tenant | Dùng IAM/registry và ngữ cảnh đã xác thực, fail-closed |
| Thử RLS bằng tài khoản owner/superuser | Test trả hàng đầy đủ và bỏ sót lỗi | Dùng principal đại diện không có quyền bypass |
| Chỉ cấp RLS cho đọc, quên kiểm tra ghi | Có thể ghi/đổi hàng sai tenant khi quyền ghi mở | Tách read predicate và write check theo semantics engine |
| Chỉ phân loại bảng nguồn, quên mart/export/cache | Dữ liệu nhạy cảm được sao chép sang tài sản ít bảo vệ | Dùng catalog/lineage, phân loại lại và áp policy trên đầu ra |
| Tắt bảo mật khi pipeline hoặc BI gặp lỗi quyền | Tạo grant rộng khó thu hồi | Tìm đúng principal/quyền thiếu, sửa có phê duyệt và theo dõi |
| Không kiểm thử quyền sau schema/model migration | Cột hoặc bảng mới vô tình lộ ra | Tự động đối chiếu policy, grants và negative tests sau deploy |

## 13. Câu hỏi ôn tập

1. Tại sao quyền đọc một bảng không đồng nghĩa với quyền đọc tất cả cột hoặc hàng của bảng?
2. Khi nào nên **từ chối đọc cột**, khi nào nên dùng **masking**, và rủi ro còn lại của masking là gì?
3. Vì sao `WHERE tenant_id = :tenant_id` do ứng dụng tạo không tự thay thế row-level security?
4. Trên PostgreSQL, điểm khác nhau giữa `USING` và `WITH CHECK` đối với row policy là gì?
5. Tại sao cần kiểm tra quyền thừa hưởng, `PUBLIC`, table owner và các role có khả năng bypass RLS?
6. Vì sao một bảng Iceberg có policy ở SQL engine vẫn có thể lộ dữ liệu qua object storage?
7. Khi dbt materialize một model mới từ bảng chứa PII, cần đánh giá chính sách ở đâu?
8. Nêu hai positive tests, ba negative tests và một chỉ số DataOps để phát hiện quyền bị mở rộng sau deployment.
9. Nếu engine không có RLS/column grants, có thể dùng những phương án nào để phục vụ báo cáo, và điều kiện an toàn bắt buộc là gì?

**Ghi nhớ:** Quản lý quyền bảng, cột và hàng phải bám vào **danh tính đáng tin, nhu cầu nghiệp vụ và điểm thực thi chính sách**. RBAC/ABAC, column grants, RLS, masking, view và bảng phục vụ riêng là những công cụ bổ sung tùy engine hỗ trợ. Trong kho dữ liệu và lakehouse có Spark, dbt, BI và object storage, một policy chỉ thật sự hữu ích khi mọi đường truy cập cần bảo vệ đều bị giới hạn và được kiểm thử bằng đúng principal.
