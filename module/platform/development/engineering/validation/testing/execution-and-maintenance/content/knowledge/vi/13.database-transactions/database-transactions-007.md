# Dọn dữ liệu theo quan hệ khóa ngoại mà không xóa dữ liệu ngoài phạm vi

Dọn dữ liệu kiểm thử trong cơ sở dữ liệu cần bảo đảm hai điều: xóa đủ những bản ghi do lần chạy kiểm thử sở hữu và giữ nguyên mọi bản ghi dùng chung hoặc thuộc lần chạy khác. Quan hệ khóa ngoại khiến việc xóa một bản ghi cha có thể bị từ chối, kéo theo xóa bản ghi con hoặc làm mất dữ liệu liên quan. Nếu chỉ xóa theo tên bảng hoặc theo một điều kiện quá rộng, cleanup có thể làm hỏng dữ liệu của test khác.

Trong vận hành kiểm thử, dữ liệu thường được tạo bởi nhiều nguồn: fixture, seed script, data factory, test run, tenant dùng chung và dữ liệu nền. Mỗi bản ghi cần có cách xác định quyền sở hữu và phạm vi cleanup. Đồ thị khóa ngoại cho biết thứ tự xóa hợp lệ; metadata như Run ID cho biết bản ghi nào được phép xóa. Hai thông tin này phải được kết hợp trước khi chạy câu lệnh DELETE.

Bài này trình bày cách kiểm kê quan hệ khóa ngoại, xác định tập dữ liệu thuộc một lần chạy, phát hiện tham chiếu ngoài phạm vi, lập kế hoạch xóa theo thứ tự phụ thuộc, sử dụng transaction và kiểm tra kết quả. Ví dụ SQL tập trung vào PostgreSQL; cú pháp và mức bảo đảm transaction cần được điều chỉnh theo hệ quản trị cơ sở dữ liệu của dự án.

## 1. Mục tiêu và nguyên tắc cleanup an toàn

Một quy trình cleanup an toàn cần đạt các mục tiêu:

- Chỉ tác động đến bản ghi thuộc Run ID, tenant hoặc namespace được chỉ định.
- Xác định đầy đủ các bảng con và bảng tham chiếu đến bản ghi mục tiêu.
- Xóa bản ghi con trước bản ghi cha khi dùng ràng buộc khóa ngoại thông thường.
- Giữ nguyên dữ liệu dùng chung và dữ liệu của các run khác.
- Phát hiện tham chiếu ngoài phạm vi trước khi xóa.
- Thực hiện trong transaction khi hệ quản trị và phạm vi thao tác cho phép.
- Có khả năng rollback khi kiểm tra trước commit không đạt.
- Ghi lại số lượng bản ghi dự kiến, thực tế, Run ID và kết quả cleanup.
- Có thể chạy lại an toàn mà không xóa nhầm dữ liệu khác.

Nguyên tắc quan trọng là **quyền sở hữu dữ liệu quyết định bản ghi nào được xóa; quan hệ khóa ngoại quyết định thứ tự xóa**. Không suy ra quyền sở hữu chỉ từ việc một bản ghi đang tham chiếu đến bản ghi khác.

Ví dụ, một đơn hàng thuộc Run A có thể tham chiếu đến sản phẩm catalog dùng chung. Cleanup được phép xóa đơn hàng và các dòng đơn hàng của Run A, nhưng không được xóa sản phẩm chỉ vì đơn hàng tham chiếu đến nó.

## 2. Hiểu quan hệ khóa ngoại

Khóa ngoại (foreign key, FK) bảo đảm giá trị ở bảng con tham chiếu đến một khóa hợp lệ ở bảng cha.

Ví dụ:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);

CREATE TABLE order_items (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    CONSTRAINT fk_items_order
        FOREIGN KEY (order_id)
        REFERENCES orders(id)
);
~~~

Trong ví dụ:

- customers là bảng cha đối với orders.
- orders là bảng con của customers, đồng thời là bảng cha của order_items.
- order_items là bảng con của orders.

Khi xóa một customer, database có thể từ chối nếu còn order tham chiếu đến customer đó. Khi xóa một order, database có thể từ chối nếu còn order item tham chiếu đến order.

Với FK không có cascade, thứ tự xóa thông thường là:

~~~text
order_items
     |
     v
   orders
     |
     v
 customers
~~~

Mũi tên trong sơ đồ biểu diễn thứ tự phụ thuộc cleanup: xóa bảng con trước, sau đó mới xóa bảng cha. Đây là chiều ngược với thứ tự tạo dữ liệu.

## 3. Phân biệt quyền sở hữu và quan hệ tham chiếu

Một bản ghi có thể tham chiếu đến dữ liệu mà nó không sở hữu. Ví dụ:

| Bản ghi | Owner | Có thể xóa theo Run ID? |
|---|---|---|
| Order do test tạo | Run A | Có, nếu mọi điều kiện scope đều đạt |
| Order item của order Run A | Run A | Có |
| Payment thử nghiệm của order Run A | Run A | Có, theo policy |
| Customer fixture riêng Run A | Run A | Có, nếu không còn tham chiếu ngoài scope |
| Product catalog dùng chung | Shared catalog | Không |
| Currency reference data | Shared reference | Không |
| Order của Run B | Run B | Không |
| Audit record theo retention | Audit system | Không tự động; theo policy riêng |

Không được coi toàn bộ dữ liệu liên quan là dữ liệu thuộc test. Cleanup cần phân biệt:

- **Owned data:** được tạo và quản lý bởi một run.
- **Shared data:** được nhiều run hoặc hệ thống sử dụng.
- **Referenced data:** chỉ được tham chiếu, không thuộc quyền sở hữu của run.
- **Retained data:** phải giữ lại theo chính sách audit hoặc điều tra.
- **Unknown ownership:** chưa xác định được owner; cần dừng hoặc đưa vào danh sách xác minh.

Nếu ownership chưa rõ, lựa chọn an toàn là không xóa bản ghi đó.

## 4. Gắn metadata để xác định phạm vi

Cách đáng tin cậy là gắn định danh sở hữu vào dữ liệu do test tạo. Metadata có thể gồm:

- run_id: mã duy nhất của một lần chạy.
- test_case_id: test case tạo bản ghi.
- environment_id: môi trường kiểm thử.
- tenant_id hoặc namespace_id: phạm vi cô lập.
- created_by: factory, fixture hoặc service tạo dữ liệu.
- created_at và expires_at: thời điểm tạo và hết hạn.
- data_classification: dữ liệu riêng, dùng chung hoặc cần giữ lại.
- cleanup_policy: xóa, reset, archive hoặc preserve.

Ví dụ:

~~~sql
CREATE TABLE test_orders (
    id BIGINT PRIMARY KEY,
    run_id VARCHAR(100) NOT NULL,
    test_case_id VARCHAR(100) NOT NULL,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

Nếu bảng nghiệp vụ không thể thêm run_id, có thể dùng bảng ownership mapping riêng:

~~~sql
CREATE TABLE test_resource_ownership (
    run_id VARCHAR(100) NOT NULL,
    resource_type VARCHAR(100) NOT NULL,
    resource_id VARCHAR(200) NOT NULL,
    owner_test_case_id VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, resource_type, resource_id)
);
~~~

Bảng mapping giúp ghi nhận ownership của nhiều loại tài nguyên mà không sửa schema nghiệp vụ. Tuy nhiên, mapping phải được ghi cùng transaction hoặc có cơ chế khôi phục nếu việc tạo dữ liệu thành công nhưng ghi ownership thất bại. Nếu thiếu mapping, cleanup không được tự suy đoán từ ID hoặc timestamp.

## 5. Kiểm kê khóa ngoại trước khi viết DELETE

Trước khi xóa, cần biết bảng nào tham chiếu đến bảng mục tiêu, tên constraint, cột liên kết và hành động ON DELETE.

Với PostgreSQL, có thể truy vấn metadata từ information_schema:

~~~sql
SELECT
    tc.table_schema,
    tc.table_name AS child_table,
    kcu.column_name AS child_column,
    ccu.table_schema AS parent_schema,
    ccu.table_name AS parent_table,
    ccu.column_name AS parent_column,
    rc.delete_rule,
    tc.constraint_name
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
  ON tc.constraint_catalog = kcu.constraint_catalog
 AND tc.constraint_schema = kcu.constraint_schema
 AND tc.constraint_name = kcu.constraint_name
JOIN information_schema.constraint_column_usage AS ccu
  ON tc.constraint_catalog = ccu.constraint_catalog
 AND tc.constraint_schema = ccu.constraint_schema
 AND tc.constraint_name = ccu.constraint_name
JOIN information_schema.referential_constraints AS rc
  ON tc.constraint_catalog = rc.constraint_catalog
 AND tc.constraint_schema = rc.constraint_schema
 AND tc.constraint_name = rc.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY'
  AND ccu.table_schema = 'public'
  AND ccu.table_name IN ('orders', 'customers')
ORDER BY parent_table, child_table, tc.constraint_name;
~~~

Truy vấn liệt kê các FK có bảng cha thuộc danh sách chỉ định trong schema public. Cần điều chỉnh schema, quyền metadata và tên bảng theo hệ thống thực tế. Với composite foreign key, kết quả có nhiều dòng tương ứng với các cặp cột; phải giữ đúng thứ tự cột trong constraint.

Không chỉ kiểm tra các FK trong một schema nếu hệ thống có nhiều schema hoặc extension. Cần xem xét mọi bảng và constraint có thể tham chiếu đến dữ liệu mục tiêu.

## 6. Hiểu các hành động ON DELETE

FK có thể khai báo hành vi khi bản ghi cha bị xóa:

| Hành động | Ý nghĩa | Lưu ý khi cleanup |
|---|---|---|
| NO ACTION | Kiểm tra constraint theo thời điểm kiểm tra của constraint | Có thể trì hoãn nếu constraint deferrable |
| RESTRICT | Từ chối xóa cha khi còn bản ghi con tham chiếu | Thường phải xóa con trước |
| CASCADE | Tự xóa bản ghi con khi xóa cha | Chỉ an toàn nếu mọi bản ghi con đều thuộc scope được phép |
| SET NULL | Đặt cột FK ở bản ghi con thành NULL | Có thể thay đổi dữ liệu ngoài phạm vi |
| SET DEFAULT | Đặt cột FK về giá trị mặc định | Cần kiểm tra default có hợp lệ và đúng nghiệp vụ |

Không bật hoặc thay đổi ON DELETE CASCADE chỉ để cleanup dễ hơn. Cascade có thể xóa dữ liệu của run khác hoặc dữ liệu dùng chung nếu child table chứa nhiều loại record.

Nếu constraint hiện có là CASCADE, phải tính các bản ghi sẽ bị xóa gián tiếp. Kiểm tra toàn bộ cây cascade và xác định ownership của từng hàng trước khi xóa parent.

## 7. Xây dựng đồ thị phụ thuộc và thứ tự xóa

Có thể mô hình hóa bảng và quan hệ FK thành đồ thị có hướng. Với mỗi FK, cạnh đi từ bảng con đến bảng cha để biểu diễn thứ tự cleanup: child phải được xử lý trước parent.

Ví dụ:

~~~text
payments --------+
                 |
order_items -----+----> orders ----> customers
                 |
shipments -------+
                 
orders ----------> products (shared)
~~~

Trong sơ đồ, payments, order_items và shipments cần được xử lý trước orders. orders có thể tham chiếu customers và products; nhưng products là dữ liệu dùng chung nên không được xóa theo run.

Quy trình xây dựng thứ tự:

1. Chọn tập bảng có dữ liệu thuộc run.
2. Tìm tất cả FK tham chiếu đến các bảng đó.
3. Lần tiếp các bảng con nhiều cấp.
4. Phân loại bảng con theo ownership và retention.
5. Tạo thứ tự topo cho phần đồ thị không có chu trình.
6. Đánh dấu các bảng shared hoặc external reference cần giữ nguyên.
7. Xác minh không có bảng con chưa được xử lý trước khi xóa parent.

Một bảng có thể vừa là child của bảng này, vừa là parent của bảng khác. Phải xét toàn bộ đồ thị, không chỉ quan hệ trực tiếp.

## 8. Phát hiện chu trình trong quan hệ khóa ngoại

Một số schema có quan hệ vòng:

~~~text
employees.manager_id -> employees.id
orders.invoice_id -> invoices.id
invoices.order_id -> orders.id
~~~

Với quan hệ vòng, không thể tạo thứ tự xóa topo đơn giản cho tất cả bảng. Cần xem xét:

- Constraint có DEFERRABLE hay không.
- Có thể xóa hoặc đặt NULL một quan hệ tùy chọn trước không.
- Có thể dùng trạng thái trung gian để phá chu trình không.
- Dữ liệu có thể được chia thành nhóm strongly connected components không.
- Có cần thao tác theo thứ tự nghiệp vụ riêng không.

Trong PostgreSQL, constraint DEFERRABLE có thể được trì hoãn đến cuối transaction nếu cấu hình cho phép. Ví dụ:

~~~sql
BEGIN;
SET CONSTRAINTS ALL DEFERRED;

-- Các thao tác theo thứ tự phù hợp với schema và trạng thái dữ liệu.

COMMIT;
~~~

SET CONSTRAINTS ALL DEFERRED chỉ áp dụng với constraint có thể trì hoãn. Nó không biến mọi FK thành deferrable và không cho phép commit trạng thái vi phạm constraint. Cần xác minh DDL thực tế trước khi sử dụng.

Không tắt constraint hoặc trigger một cách tùy tiện để vượt qua chu trình. Việc đó có thể tạo dữ liệu mồ côi hoặc làm mất bảo đảm toàn vẹn.

## 9. Xác định tập bản ghi mục tiêu bằng Run ID

Điều kiện xóa nên dựa trên định danh sở hữu ổn định. Ví dụ, một test run có ID RUN-2026-042:

~~~sql
SELECT id, run_id, customer_id, created_at
FROM orders
WHERE run_id = :run_id;
~~~

:run_id là placeholder minh họa; cú pháp bind parameter phụ thuộc driver hoặc framework. Luôn dùng parameter binding thay vì nối chuỗi SQL từ input.

Tránh các điều kiện mơ hồ như:

~~~sql
DELETE FROM orders
WHERE created_at < now() - interval '1 day';
~~~

Điều kiện theo thời gian có thể xóa đơn hàng của người dùng khác hoặc run khác. Timestamp chỉ nên hỗ trợ tìm kiếm và kiểm tra, không thay thế ownership.

Tương tự, không dùng prefix tên bản ghi làm điều kiện duy nhất nếu prefix có thể trùng hoặc được dùng ở môi trường khác.

## 10. Phát hiện bản ghi con ngoài phạm vi

Trước khi xóa một parent, cần kiểm tra có child nào ngoài run đang tham chiếu đến nó không.

Giả sử payments có order_id và run_id. Truy vấn kiểm tra:

~~~sql
SELECT p.id, p.run_id, p.order_id
FROM payments AS p
JOIN orders AS o ON o.id = p.order_id
WHERE o.run_id = :run_id
  AND p.run_id IS DISTINCT FROM :run_id;
~~~

Nếu truy vấn trả về dòng, order thuộc run mục tiêu nhưng payment tham chiếu đến order lại thuộc run khác hoặc chưa xác định owner. Dừng cleanup và điều tra thay vì xóa order hoặc payment một cách tự động.

Tương tự, kiểm tra order_items, shipments, refunds, audit_events và mọi bảng con khác. Nếu bảng child không có run_id, cần dùng ownership mapping hoặc quy tắc nghiệp vụ đã được xác minh để xác định quyền xóa.

Một parent có thể được nhiều child thuộc nhiều owner tham chiếu. Không được xóa parent chỉ vì một số child thuộc run mục tiêu đã được xóa.

## 11. Lập kế hoạch và preview trước khi xóa

Cleanup nên có giai đoạn preview cho biết:

- Run ID và environment.
- Các bảng dự kiến bị tác động.
- Số lượng bản ghi mục tiêu ở mỗi bảng.
- Số lượng bản ghi con phụ thuộc.
- Bản ghi được giữ lại vì shared ownership hoặc retention.
- Tham chiếu ngoài phạm vi.
- Các constraint có cascade hoặc set null.
- Những bảng chưa xác định được ownership.

Ví dụ đếm số order của run:

~~~sql
SELECT run_id, COUNT(*) AS order_count
FROM orders
WHERE run_id = :run_id
GROUP BY run_id;
~~~

Ví dụ đếm order item thuộc các order của run:

~~~sql
SELECT COUNT(*) AS item_count
FROM order_items AS oi
JOIN orders AS o ON o.id = oi.order_id
WHERE o.run_id = :run_id
  AND oi.run_id = :run_id;
~~~

Preview không thay thế transaction và khóa dữ liệu. Giữa lúc preview và lúc xóa, một transaction khác có thể tạo thêm bản ghi tham chiếu. Cần có biện pháp bảo vệ concurrency trong bước thực thi.

## 12. Thực hiện cleanup trong transaction

Với thao tác xóa có phạm vi nhỏ hoặc vừa, transaction giúp rollback toàn bộ nếu một bước thất bại. Trình tự tổng quát:

1. Bắt đầu transaction.
2. Xác định và khóa tập bản ghi mục tiêu phù hợp.
3. Kiểm tra tham chiếu ngoài phạm vi.
4. Xóa child table theo thứ tự dependency.
5. Xóa parent table.
6. Xóa fixture riêng nếu không còn tham chiếu.
7. Kiểm tra số lượng còn lại và invariant.
8. Commit nếu mọi điều kiện đạt; nếu không thì rollback.

Không commit chỉ vì các câu lệnh DELETE không báo lỗi. Cần xác minh số dòng bị tác động đúng với kế hoạch và không còn dữ liệu mục tiêu ngoài dự kiến.

## 13. Ví dụ cleanup PostgreSQL theo Run ID

Giả sử schema có:

- orders(run_id, customer_id, id)
- order_items(run_id, order_id, id)
- payments(run_id, order_id, id)
- customers(run_id, id)

customers có thể được chia sẻ; chỉ customer có run_id tương ứng và không còn order tham chiếu mới được xem xét xóa. Ví dụ sau minh họa cách tạo tập mục tiêu và xóa theo thứ tự. Tên bảng, cột và kiểu dữ liệu cần điều chỉnh theo schema thực tế.

~~~sql
BEGIN;

SET LOCAL lock_timeout = '3s';

CREATE TEMP TABLE candidate_orders (
    id BIGINT PRIMARY KEY,
    run_id VARCHAR(100) NOT NULL
) ON COMMIT DROP;

INSERT INTO candidate_orders (id, run_id)
SELECT id, run_id
FROM orders
WHERE run_id = :run_id;

-- Khóa parent để phối hợp với các thao tác tham chiếu đồng thời.
SELECT o.id
FROM orders AS o
JOIN candidate_orders AS c ON c.id = o.id
FOR UPDATE OF o;

-- Dừng transaction nếu child thuộc owner khác hoặc chưa rõ owner.
DO $cleanup_guard$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM payments AS p
        JOIN candidate_orders AS c ON c.id = p.order_id
        WHERE p.run_id IS DISTINCT FROM c.run_id
    ) THEN
        RAISE EXCEPTION 'Payment ownership conflict; rollback cleanup';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM order_items AS oi
        JOIN candidate_orders AS c ON c.id = oi.order_id
        WHERE oi.run_id IS DISTINCT FROM c.run_id
    ) THEN
        RAISE EXCEPTION 'Order item ownership conflict; rollback cleanup';
    END IF;
END;
$cleanup_guard$;

DELETE FROM payments AS p
USING candidate_orders AS c
WHERE p.order_id = c.id
  AND p.run_id = c.run_id;

DELETE FROM order_items AS oi
USING candidate_orders AS c
WHERE oi.order_id = c.id
  AND oi.run_id = c.run_id;

DELETE FROM orders AS o
USING candidate_orders AS c
WHERE o.id = c.id
  AND o.run_id = c.run_id;

-- Chỉ xóa customer thuộc run và không còn order nào tham chiếu.
DELETE FROM customers AS cu
WHERE cu.run_id = :run_id
  AND NOT EXISTS (
      SELECT 1
      FROM orders AS o
      WHERE o.customer_id = cu.id
  );

-- Kiểm tra các bản ghi mục tiêu còn lại trước khi commit.
SELECT COUNT(*) AS remaining_orders
FROM orders
WHERE run_id = :run_id;

-- Caller phải kiểm tra remaining_orders = 0 trước COMMIT.

COMMIT;
~~~

Đây là mẫu minh họa, không phải script dùng trực tiếp cho mọi schema. Khối DO chủ động phát sinh exception khi phát hiện child thuộc owner khác hoặc chưa xác định; transaction khi đó ở trạng thái lỗi và caller phải rollback. Caller cũng phải kiểm tra remaining_orders bằng zero trước COMMIT; có thể chuyển điều kiện này thành guard trong stored procedure hoặc code điều phối để không thể commit khi còn dữ liệu mục tiêu.

Ví dụ chỉ liệt kê hai bảng child. Trước khi dùng, phải kiểm kê mọi FK tham chiếu đến orders, kể cả bảng ở schema khác, bảng audit hoặc bảng phụ không có run_id. Cần thêm các kiểm tra đó vào transaction.

customers chỉ được xóa khi có run_id phù hợp và không còn order tham chiếu. Nếu customer là dữ liệu dùng chung hoặc không có ownership metadata đáng tin cậy, bỏ bước DELETE customer.

Ví dụ khóa các hàng orders mục tiêu trước khi kiểm tra child. Cần kiểm tra lại chiến lược khóa theo isolation level, loại FK và cách writer tạo child trong hệ thống thực tế. Phần cuối bài trình bày các giới hạn concurrency cần xem xét.

## 14. Không dựa vào cascade để thay thế ownership check

ON DELETE CASCADE có thể hữu ích khi toàn bộ child luôn thuộc cùng vòng đời với parent. Nhưng trong hệ thống kiểm thử, child table đôi khi chứa dữ liệu từ nhiều run, audit hoặc quy trình nghiệp vụ khác.

Ví dụ, nếu xóa một customer sẽ cascade xóa mọi order của customer đó, trong khi một số order thuộc Run B hoặc dữ liệu kiểm thử dùng chung, cleanup Run A có thể phá hủy dữ liệu ngoài phạm vi.

Trước khi dựa vào cascade:

- Liệt kê toàn bộ constraint có ON DELETE CASCADE.
- Ước tính số hàng sẽ bị xóa gián tiếp.
- Kiểm tra owner của mọi hàng bị ảnh hưởng.
- Xác định các bảng audit hoặc retained data.
- Kiểm tra trigger phát sinh side effect.
- Thử trên dữ liệu cô lập và xác minh row count.
- Ghi rõ cascade trong cleanup report.

Nếu ownership không đồng nhất ở bảng con, dùng DELETE tường minh theo scope hoặc thiết kế lại schema để ownership được biểu diễn rõ.

## 15. Soft delete và hard delete

Hai cách xử lý phổ biến:

- **Soft delete:** cập nhật trạng thái như deleted_at, is_deleted hoặc lifecycle state.
- **Hard delete:** xóa vật lý bản ghi khỏi bảng.

Soft delete giữ lại dữ liệu để điều tra, audit hoặc khôi phục, nhưng có thể làm query và unique constraint phức tạp hơn. FK thường vẫn tồn tại vì bản ghi chưa bị xóa vật lý. Hard delete giải phóng dữ liệu nhưng phải xử lý toàn bộ quan hệ phụ thuộc.

Trong test environment, có thể dùng soft delete khi cần giữ bằng chứng sau failure. Tuy nhiên, phải xác định retention và bước purge sau đó. Không coi soft delete là cleanup hoàn tất nếu dữ liệu vẫn chiếm tài nguyên hoặc ảnh hưởng test sau.

Nếu dùng soft delete, kiểm tra:

- Query của ứng dụng có lọc bản ghi đã xóa không.
- Unique constraint có xét deleted_at hay không.
- FK có còn tham chiếu đến bản ghi soft-deleted không.
- Restore có gây xung đột dữ liệu không.
- Purge cuối cùng có tuân thủ thứ tự FK không.

## 16. Phân biệt DELETE, TRUNCATE và DROP

| Lệnh | Phạm vi | Rủi ro với cleanup kiểm thử |
|---|---|---|
| DELETE | Xóa các hàng thỏa điều kiện | Có thể kiểm soát bằng Run ID và transaction |
| TRUNCATE | Xóa toàn bộ hàng của bảng, có thể tác động nhiều bảng nếu CASCADE | Dễ vượt phạm vi; không phù hợp khi dữ liệu nhiều run dùng chung |
| DROP TABLE | Xóa cấu trúc bảng và dữ liệu | Phá hủy schema, không phải thao tác cleanup row thông thường |

Không dùng TRUNCATE ... CASCADE để dọn dữ liệu của một Run ID trong bảng dùng chung. PostgreSQL TRUNCATE tác động ở cấp bảng, không có WHERE clause để giới hạn theo Run ID. Chỉ sử dụng trong database hoặc schema riêng được sở hữu hoàn toàn bởi một test run và đã xác minh không có consumer khác.

DROP TABLE chỉ phù hợp khi xóa schema/database ephemeral được tạo riêng cho run, theo lifecycle và quyền sở hữu của môi trường.

## 17. Transaction isolation và race condition

Transaction không tự động loại bỏ mọi race condition. Một test run khác có thể thêm child record trong khi cleanup đang kiểm tra và xóa parent.

Cần cân nhắc:

- Isolation level của transaction.
- Row lock trên parent và child.
- Thứ tự lock thống nhất để giảm deadlock.
- Cơ chế ngăn run mới ghi vào namespace đang cleanup.
- Foreign key enforcement trong mọi transaction.
- Retry có giới hạn khi deadlock hoặc serialization failure.
- Timeout cho lock và statement.

Với PostgreSQL, SELECT ... FOR UPDATE có thể khóa các hàng được chọn, nhưng khóa parent không phải lúc nào cũng ngăn mọi kiểu insert child trong mọi tình huống và isolation level. Hành vi cụ thể phụ thuộc FK implementation và transaction concurrency. Có thể dùng advisory lock theo Run ID hoặc trạng thái lifecycle của run để phối hợp giữa các worker.

Một quy trình thực tế có thể chuyển run sang trạng thái CLEANING, chặn writer mới cho run đó, sau đó khóa tập bản ghi và cleanup. Writer cần kiểm tra trạng thái run trước khi ghi.

## 18. Xử lý deadlock và lỗi giữa chừng

Nếu transaction cleanup gặp deadlock, lock timeout hoặc lỗi constraint:

1. Dừng transaction hiện tại.
2. Rollback đầy đủ.
3. Ghi Run ID, bảng, constraint và statement thất bại.
4. Xác định transaction hoặc worker cạnh tranh.
5. Kiểm tra thứ tự lock và thứ tự xóa.
6. Chỉ retry khi lỗi có thể phục hồi và cleanup có tính idempotent.
7. Giới hạn số lần retry và dùng backoff.
8. Xác minh trạng thái dữ liệu trước lần chạy tiếp theo.

Không tiếp tục chạy các câu lệnh còn lại sau khi một thao tác cleanup quan trọng thất bại. Không bỏ qua lỗi FK bằng cách tắt constraint nếu chưa có quy trình kiểm tra tính toàn vẹn sau đó.

Nếu một phần dữ liệu đã được xóa ngoài transaction (ví dụ một hệ thống khác hoặc một job riêng), cần có cleanup report và trạng thái PARTIAL để điều phối khôi phục hoặc chạy tiếp có kiểm soát.

## 19. Xử lý dữ liệu nhiều cấp và bảng không có Run ID

Một số bảng nghiệp vụ không có cột run_id, nhất là bảng legacy hoặc bảng dùng chung. Có thể dùng các cách:

- Bảng ownership mapping với resource type và resource ID.
- Namespace hoặc tenant riêng cho từng run.
- Bảng cha đại diện cho test session, các bản ghi con tham chiếu session ID.
- Factory ghi inventory các ID được tạo.
- Database/schema riêng cho từng run.
- Transaction-scoped fixture khi tất cả thao tác nằm trong cùng database transaction.

Nếu chỉ có danh sách ID trong log, cần kiểm tra tính đầy đủ và tính toàn vẹn của inventory. Khi tạo bản ghi thành công nhưng ghi inventory thất bại, bản ghi có thể trở thành orphan. Có thể giải quyết bằng cách ghi dữ liệu và ownership mapping trong cùng transaction hoặc dùng một resource registry có cơ chế reconciliation.

Không suy ra ownership từ việc ID tăng liên tục, thời điểm tạo gần nhau hoặc tên chứa chuỗi test. Những dấu hiệu đó không đủ để chứng minh một bản ghi thuộc một run cụ thể.

## 20. Bảo vệ dữ liệu dùng chung và dữ liệu audit

Một số bảng cần được giữ lại ngay cả khi có liên quan đến test:

- Reference data dùng chung.
- Tài khoản hoặc tenant dùng cho nhiều suite.
- Audit log có retention.
- Event hoặc message cần giữ để điều tra.
- Bản ghi được test khác tham chiếu.
- Dữ liệu được tạo bởi hệ thống ngoài.
- Dữ liệu đã được preserve do defect.

Cleanup policy nên định nghĩa rõ bảng nào được phép xóa, bảng nào chỉ được reset, bảng nào phải archive và bảng nào không được chạm tới. Nếu có audit trigger, việc DELETE có thể tạo audit record mới; cần biết trigger đó hoạt động thế nào và audit record mới có thuộc cleanup retention hay không.

Không xóa audit để che dấu cleanup. Bằng chứng cleanup cần cho biết ai hoặc job nào thực hiện, Run ID, thời gian, số lượng và kết quả.

## 21. Idempotency và khả năng chạy lại cleanup

Cleanup nên có tính idempotent: chạy lại cùng một Run ID sau khi đã hoàn tất không làm thay đổi dữ liệu của run khác và không gây lỗi không cần thiết.

Để đạt được điều này:

- Mọi DELETE có điều kiện scope rõ ràng.
- Không dùng câu lệnh xóa toàn bảng.
- Ghi trạng thái run trước và sau cleanup.
- Kiểm tra resource còn lại trước khi commit.
- Xử lý trường hợp bản ghi đã bị xóa trước đó.
- Không xóa parent khi child ngoài scope còn tồn tại.
- Lưu kết quả số lượng bản ghi bị xóa.
- Dùng transaction hoặc checkpoint có thể khôi phục.
- Không tự động mở rộng scope khi thiếu inventory.

Nếu cleanup chạy lần hai và không còn bản ghi thuộc Run ID, kết quả có thể là NO_OP hoặc ALREADY_CLEAN; không coi đó là lỗi. Nếu còn bản ghi chưa xác định ownership, báo PARTIAL hoặc BLOCKED để điều tra.

## 22. Cleanup theo batch với dữ liệu lớn

Với hàng triệu bản ghi, xóa trong một transaction lớn có thể tạo lock lâu, WAL lớn, replication lag hoặc ảnh hưởng workload khác. Có thể chia thành batch theo khóa ổn định hoặc thời gian, nhưng vẫn phải giữ điều kiện scope.

Ví dụ PostgreSQL xóa batch child theo candidate parent:

~~~sql
WITH batch AS (
    SELECT oi.id
    FROM order_items AS oi
    JOIN candidate_orders AS c ON c.id = oi.order_id
    WHERE oi.run_id = :run_id
    ORDER BY oi.id
    LIMIT 500
)
DELETE FROM order_items AS oi
USING batch
WHERE oi.id = batch.id;
~~~

Lặp lại cho đến khi không còn hàng. Cần xác minh mỗi batch chỉ tác động dữ liệu của Run ID và có checkpoint để tiếp tục sau lỗi.

Batch cleanup có thể không nguyên tử trên toàn bộ dataset. Khi đó cần trạng thái lifecycle như CLEANING, PARTIAL, CLEANED, cùng report cho từng batch. Không cho test khác dùng lại namespace cho đến khi cleanup hoàn tất hoặc có quyết định xử lý rõ ràng.

## 23. Kiểm tra sau cleanup

Sau khi xóa, cần xác minh:

- Không còn record thuộc Run ID ở các bảng mục tiêu.
- Không có FK orphan.
- Dữ liệu shared/reference vẫn còn.
- Record của run khác không bị thay đổi.
- Audit/retention policy được tuân thủ.
- Trigger và side effect không tạo dữ liệu ngoài dự kiến.
- Connection và transaction đã được đóng.
- Run metadata phản ánh đúng trạng thái cleanup.

Ví dụ kiểm tra orphan cho bảng order_items:

~~~sql
SELECT oi.id, oi.order_id
FROM order_items AS oi
LEFT JOIN orders AS o ON o.id = oi.order_id
WHERE o.id IS NULL;
~~~

Nếu FK được bật và dữ liệu được quản lý đúng, truy vấn này thường không trả về dòng. Tuy nhiên, một số hệ thống có constraint bị disable hoặc dữ liệu nạp ngoài cơ chế kiểm soát; kiểm tra orphan giúp phát hiện vấn đề đó.

Kiểm tra số lượng theo Run ID:

~~~sql
SELECT COUNT(*) AS remaining
FROM orders
WHERE run_id = :run_id;
~~~

Không chỉ xác nhận số lượng mục tiêu bằng zero. Cần kiểm tra thêm một số ID thuộc run khác hoặc shared fixtures để bảo đảm chúng còn nguyên vẹn.

## 24. Ví dụ báo cáo cleanup

Một cleanup report có thể chứa:

~~~yaml
cleanup:
  run_id: RUN-2026-042
  environment_id: integration-03
  started_at: "2026-12-11T04:00:00Z"
  completed_at: "2026-12-11T04:00:08Z"
  status: CLEANED

  tables:
    payments:
      candidate: 12
      deleted: 12
    order_items:
      candidate: 34
      deleted: 34
    orders:
      candidate: 12
      deleted: 12
    customers:
      candidate: 3
      deleted: 2
      preserved: 1

  checks:
    external_references: PASS
    foreign_key_integrity: PASS
    shared_data_preserved: PASS
    other_run_data_preserved: PASS

  preserved:
    - resource_type: customer
      resource_id: C-SHARED-01
      reason: referenced_by_other_run
~~~

Đây là dữ liệu minh họa. Báo cáo thực tế nên lưu ID của job, actor, commit hoặc script version, transaction outcome và liên kết log. Không đưa payload nhạy cảm vào report.

Nếu có record được giữ lại, ghi lý do và owner. CLEANED chỉ phù hợp khi mọi resource thuộc scope đã được xử lý theo policy; nếu còn record thuộc run nhưng chưa được xử lý, dùng PARTIAL hoặc trạng thái tương đương.

## 25. Checklist trước, trong và sau cleanup

~~~markdown
# Foreign-key-aware test data cleanup checklist

## Scope and ownership
- [ ] Run ID, tenant hoặc namespace đã được xác định
- [ ] Mọi bản ghi mục tiêu có owner hoặc ownership mapping
- [ ] Shared, referenced, retained và unknown data được phân loại
- [ ] Không dùng timestamp hoặc ID prefix làm ownership duy nhất

## Foreign-key inventory
- [ ] Đã kiểm kê FK trên mọi schema liên quan
- [ ] Đã xác định child/parent và delete rule
- [ ] Đã kiểm tra composite FK và constraint cycle
- [ ] Đã kiểm tra cascade, trigger và audit side effect
- [ ] Đã lập thứ tự xóa child trước parent

## Before delete
- [ ] Preview row count theo từng bảng
- [ ] Đã kiểm tra child reference ngoài phạm vi
- [ ] Dữ liệu shared và run khác được nhận diện
- [ ] Có lock hoặc cơ chế ngăn writer mới
- [ ] SQL dùng bind parameter và scope condition rõ

## Execution
- [ ] Transaction hoặc batch checkpoint được xác định
- [ ] Lỗi FK, deadlock và timeout có cách rollback
- [ ] Không bỏ qua lỗi hoặc tắt constraint tùy tiện
- [ ] Không dùng TRUNCATE/DROP cho bảng dùng chung
- [ ] Cascade được kiểm soát theo ownership

## After cleanup
- [ ] Không còn record mục tiêu theo Run ID
- [ ] Không có FK orphan
- [ ] Shared và dữ liệu run khác vẫn nguyên vẹn
- [ ] Audit và retained data được giữ theo policy
- [ ] Cleanup report có counts, owner, thời gian và trạng thái
- [ ] Cleanup có thể chạy lại an toàn
~~~

Checklist cần được điều chỉnh theo engine, schema và chính sách dữ liệu của dự án. Với hệ thống nhiều database hoặc có side effect qua message broker, bổ sung bước xác minh ngoài transaction.

## 26. Duy trì chất lượng cleanup trong CI/CD

Cleanup nên là một phần được quản lý của vòng đời test run. Pipeline cần:

- Tạo Run ID duy nhất và gắn ownership metadata khi seed.
- Lưu inventory resource được tạo.
- Chặn writer mới khi run chuyển sang trạng thái cleanup.
- Tính thứ tự xóa theo dependency đã kiểm kê.
- Kiểm tra tham chiếu ngoài phạm vi trước khi xóa.
- Chạy cleanup trong transaction hoặc batch có checkpoint.
- Ghi cleanup report và kiểm tra integrity.
- Chạy orphan sweeper cho tài nguyên còn sót, nhưng chỉ xóa khi ownership đã xác minh.
- Giữ dữ liệu được preserve theo defect hoặc retention policy.
- Cảnh báo khi cleanup PARTIAL, BLOCKED hoặc có số lượng bất thường.

Các chỉ số vận hành có thể gồm thời gian cleanup, số hàng theo bảng, tỷ lệ cleanup thành công, số orphan được phát hiện, số lần gặp FK conflict, số lần rollback, số record được preserve và số lần cleanup ảnh hưởng đến run khác.

Khi schema thay đổi, cập nhật inventory và test cleanup cùng migration. Thêm một FK mới có thể làm quy trình cleanup cũ thất bại hoặc khiến thứ tự xóa không còn đúng. CI nên có kiểm tra để phát hiện bảng child mới chưa được đưa vào cleanup plan.

## 27. Nguyên tắc kết luận

Cleanup theo khóa ngoại an toàn cần kết hợp hai lớp kiểm soát: xác định ownership chính xác và tuân thủ dependency graph. Run ID hoặc ownership mapping giới hạn tập bản ghi được phép tác động. FK inventory xác định child, parent, cascade, constraint cycle và thứ tự xóa. Preview, transaction, lock, rollback và post-check giúp phát hiện sai lệch trước khi dữ liệu ngoài phạm vi bị ảnh hưởng.

Không xóa một bản ghi chỉ vì nó liên quan đến dữ liệu kiểm thử. Bản ghi shared, retained, external hoặc chưa rõ owner cần được giữ lại cho đến khi có căn cứ xử lý. Không dùng cascade, truncate hoặc drop như lối tắt cho cleanup trong bảng dùng chung.

Chuỗi kiểm soát nên được duy trì từ **Run ID → ownership inventory → FK graph → external-reference check → delete plan → transaction/batch → integrity verification → cleanup report**. Khi chuỗi này được tự động hóa và truy vết, test environment có thể được dọn sạch mà vẫn bảo toàn dữ liệu dùng chung và dữ liệu của các lần chạy khác.

