# Siêu dữ liệu, từ điển dữ liệu và danh mục hệ thống

Trong một hệ quản trị cơ sở dữ liệu (Database Management System — DBMS), việc lưu trữ các bản ghi chỉ là một phần công việc. DBMS còn phải biết **bản ghi thuộc bảng nào, cột có kiểu gì, quan hệ giữa các bảng ra sao, ràng buộc nào phải được kiểm tra và ai được phép truy cập**. Những thông tin mô tả dữ liệu đó là *siêu dữ liệu* (metadata). DBMS tổ chức phần lớn siêu dữ liệu kỹ thuật trong *danh mục hệ thống* (system catalog); con người và các công cụ có thể diễn giải, bổ sung ý nghĩa của chúng thông qua *từ điển dữ liệu* (data dictionary) và *danh mục dữ liệu* (data catalog).

Bài học thuộc chương **Hệ quản trị dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**. Các khái niệm dưới đây là nền tảng để đọc cấu trúc bảng, khóa và ràng buộc toàn vẹn; tìm hiểu chuẩn hóa, SQL, giao dịch và chỉ mục; cũng như nhận diện nguồn dữ liệu trước khi kết nối hoặc vận hành kho dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **dữ liệu nghiệp vụ** với **siêu dữ liệu** và chỉ ra các loại siêu dữ liệu thường gặp.
2. Giải thích vai trò của **từ điển dữ liệu**, **danh mục hệ thống** và **danh mục dữ liệu**; nhận biết phần giao nhau giữa các thuật ngữ.
3. Tìm bảng, cột, kiểu dữ liệu, khóa, ràng buộc và chỉ mục bằng các giao diện tra cứu của DBMS.
4. Dùng siêu dữ liệu để kiểm tra lược đồ, hiểu lỗi SQL, đánh giá tác động của thay đổi và hỗ trợ quản trị dữ liệu.
5. Nhận biết giới hạn của metadata: quyền truy cập, độ cập nhật, ý nghĩa nghiệp vụ và sự khác biệt giữa các DBMS.

## 2. Siêu dữ liệu là gì?

**Dữ liệu (data)** biểu diễn các sự kiện hoặc giá trị cần lưu trữ, chẳng hạn một đơn hàng có mã `105`, thuộc khách hàng `12`, tổng tiền `450000`. **Siêu dữ liệu (metadata)** mô tả cấu trúc, ý nghĩa, nguồn gốc hoặc cách quản lý những dữ liệu ấy.

Xét một hệ thống bán hàng với bảng `orders`:

| Nội dung | Ví dụ | Thuộc loại |
|---|---|---|
| Mã đơn hàng `105` | Giá trị cụ thể trong một hàng | Dữ liệu |
| Tổng tiền `450000` | Giá trị cụ thể trong một hàng | Dữ liệu |
| Tên bảng `orders`, tên cột `total_amount` | Mô tả cấu trúc | Siêu dữ liệu |
| Kiểu `NUMERIC(12,2)` của `total_amount` | Quy định kiểu và độ chính xác | Siêu dữ liệu |
| `total_amount >= 0` | Quy tắc toàn vẹn | Siêu dữ liệu |
| “Tổng tiền trước khi hoàn tiền, đơn vị VND” | Định nghĩa nghiệp vụ | Siêu dữ liệu |
| Bảng được cập nhật lần cuối lúc nào | Thông tin vận hành | Siêu dữ liệu |

Điểm mấu chốt: metadata **không nhất thiết là tên cột hoặc cấu trúc bảng**. Mô tả trường dữ liệu, người chịu trách nhiệm, phân loại nhạy cảm, nguồn sinh dữ liệu và lịch sử thay đổi đều có thể là metadata.

### 2.1. Những nhóm siêu dữ liệu phổ biến

| Nhóm | Mô tả | Ví dụ |
|---|---|---|
| **Kỹ thuật / cấu trúc** | Cách hệ thống tổ chức và kiểm tra dữ liệu | Database, schema, bảng, cột, kiểu dữ liệu, khóa chính (PK), khóa ngoại (FK), `NOT NULL`, chỉ mục |
| **Nghiệp vụ** | Cách người dùng hiểu và sử dụng dữ liệu | “Khách hàng hoạt động”, công thức tính doanh thu, đơn vị đo, chủ sở hữu nghiệp vụ |
| **Vận hành** | Tình trạng và quá trình xử lý dữ liệu | Thời điểm nạp dữ liệu, trạng thái pipeline, thống kê dung lượng, thời điểm cập nhật |
| **Nguồn gốc và quản trị** | Dữ liệu đi từ đâu đến đâu và được sử dụng theo quy tắc nào | Nguồn hệ thống, luồng biến đổi (lineage), mức độ nhạy cảm, thời hạn lưu giữ, quyền truy cập |

Các nhóm có thể chồng lấn: ví dụ, quyền `SELECT` vừa là thông tin kỹ thuật của DBMS vừa hỗ trợ quản trị. Không phải DBMS nào cũng tự ghi nhận đầy đủ metadata nghiệp vụ hoặc lineage đi qua nhiều hệ thống; những phần này thường cần tài liệu và công cụ bổ sung.

### 2.2. Metadata ở các mức khác nhau

Metadata xuất hiện từ mức **database → schema → bảng / collection → cột / trường → ràng buộc / chỉ mục → quyền truy cập**. Ở tầng kho dữ liệu hoặc hệ thống tích hợp, metadata còn mô tả **dataset, bảng đích, phép biến đổi, tác vụ nạp và người sử dụng**.

Ví dụ, để hiểu cột `orders.customer_id`, chỉ biết cột có kiểu `BIGINT` là chưa đủ: cần biết nó tham chiếu `customers.customer_id`, có cho phép `NULL` hay không, có ý nghĩa nghiệp vụ gì và có được công bố cho các nhóm khác sử dụng hay không.

## 3. Từ điển dữ liệu, danh mục hệ thống và danh mục dữ liệu

Ba khái niệm có quan hệ gần gũi, nhưng thường phục vụ các câu hỏi khác nhau.

| Khái niệm | Câu hỏi thường trả lời | Nội dung điển hình | Cách duy trì |
|---|---|---|---|
| **Từ điển dữ liệu (data dictionary)** | “Trường này có nghĩa gì và sử dụng như thế nào?” | Tên trường, kiểu, định nghĩa, miền giá trị, quy tắc kiểm tra, đơn vị, chủ sở hữu | DBMS hoặc người quản lý dữ liệu cập nhật; có thể là bảng tài liệu, wiki hoặc công cụ chuyên dụng |
| **Danh mục hệ thống (system catalog)** | “DBMS hiện đang định nghĩa và quản lý đối tượng này ra sao?” | Schema, bảng, cột, constraint, index, view, role, quyền, thông tin nội bộ của DBMS | Chủ yếu do **DBMS** ghi và cập nhật khi thực hiện DDL / quản trị |
| **Danh mục dữ liệu (data catalog)** | “Tổ chức đang có những tập dữ liệu nào, tìm ở đâu và có nên sử dụng không?” | Danh sách dataset, mô tả, người phụ trách, thẻ phân loại, chất lượng, lineage, liên kết tới nguồn | Thu thập từ nhiều hệ thống và bổ sung bằng quản trị nghiệp vụ |

**Lưu ý về thuật ngữ:** Trong một số sách và sản phẩm DBMS, *data dictionary* được dùng gần như đồng nghĩa với *system catalog*, đặc biệt khi nói về kho siêu dữ liệu cấu trúc do DBMS duy trì. Trong thực hành quản trị dữ liệu, *từ điển dữ liệu* còn bao gồm các định nghĩa nghiệp vụ mà system catalog không tự biết. Cần xác định ngữ cảnh sử dụng, không coi ba khái niệm là ba thành phần luôn tách biệt hoàn toàn.

### 3.1. Danh mục hệ thống: nguồn sự thật kỹ thuật của DBMS

Khi ứng dụng chạy câu lệnh tạo bảng, DBMS cần ghi nhận cấu trúc để phân tích SQL, xác minh kiểu dữ liệu, thực thi các ràng buộc và lập kế hoạch truy vấn. Danh mục hệ thống cung cấp thông tin cho các công việc này.

Trong các DBMS quan hệ, danh mục hệ thống thường được biểu diễn bằng các **bảng / view hệ thống**. Ví dụ:

- PostgreSQL có các quan hệ trong `pg_catalog` như `pg_class` (thông tin quan hệ), `pg_attribute` (thuộc tính/cột), `pg_constraint` (ràng buộc), cùng nhiều view tiện tra cứu.
- Nhiều DBMS hỗ trợ các view `information_schema` theo chuẩn SQL để tra cứu những metadata phổ biến.
- Các DBMS khác có hệ view hoặc lệnh riêng, chẳng hạn các view hệ thống của SQL Server hay `SHOW` / `information_schema` của MySQL.

DBMS **sở hữu và bảo vệ** metadata nội bộ; ứng dụng nên tra cứu qua giao diện được hỗ trợ thay vì sửa trực tiếp bảng hệ thống. Metadata không đồng nghĩa với toàn bộ trạng thái vận hành: bộ nhớ đệm, dữ liệu thống kê tối ưu hóa và tình trạng tác vụ có thể nằm ở các cơ chế khác.

### 3.2. Từ điển dữ liệu: bổ sung “ý nghĩa” cho “cấu trúc”

Từ điển dữ liệu có thể mô tả cùng một cột qua hai lớp:

| Trường | Mô tả kỹ thuật | Định nghĩa nghiệp vụ / quy tắc sử dụng |
|---|---|---|
| `customers.email` | `VARCHAR(255)`, `NOT NULL`, `UNIQUE` | Email liên hệ; dữ liệu cá nhân, cần kiểm soát quyền xem và xuất |
| `orders.customer_id` | `BIGINT`, `NOT NULL`, FK đến `customers` | Khách hàng sở hữu đơn hàng |
| `orders.total_amount` | `NUMERIC(12,2)`, `CHECK (total_amount >= 0)` | Tổng tiền của đơn; cần quy định rõ đã bao gồm thuế/khuyến mãi hay chưa |
| `orders.created_at` | `TIMESTAMPTZ`, có giá trị mặc định | Thời điểm đơn được tạo; cần thống nhất múi giờ khi hiển thị và báo cáo |

Thông tin “đã bao gồm thuế hay chưa” không thể suy ra chỉ từ `NUMERIC(12,2)`. Hai cột ở hai hệ thống có cùng tên `revenue` cũng chưa chắc có cùng công thức tính.

### 3.3. Danh mục dữ liệu: góc nhìn xuyên hệ thống

Một doanh nghiệp có thể có PostgreSQL lưu giao dịch, hệ thống NoSQL lưu sự kiện, object storage chứa tệp và kho dữ liệu phục vụ báo cáo. Danh mục dữ liệu giúp người dùng **tìm đúng dataset** giữa nhiều nguồn.

Một data catalog thường hỗ trợ tìm kiếm theo tên/chủ đề, liên hệ người phụ trách, xem định nghĩa nghiệp vụ, phân loại dữ liệu nhạy cảm và theo dõi đường đi của dữ liệu. Các khả năng như lineage xuyên hệ thống, đánh giá chất lượng hoặc phê duyệt truy cập phụ thuộc vào sản phẩm và mức độ tích hợp, không mặc nhiên có trong mọi data catalog.

### 3.4. Mối liên hệ trong một luồng làm việc

```mermaid
flowchart TD
    A["Lệnh DDL: tạo hoặc thay đổi bảng"] --> B["DBMS cập nhật system catalog"]
    B --> C["Truy vấn metadata qua information_schema / view hệ thống"]
    C --> D["Từ điển dữ liệu: mô tả và quy tắc nghiệp vụ"]
    C --> E["Data catalog: thu thập và lập chỉ mục dataset"]
    D --> E
    E --> F["Người dùng tìm kiếm, kiểm tra và sử dụng dữ liệu"]
```

Sơ đồ thể hiện một luồng **khái niệm**: việc đồng bộ tài liệu hoặc data catalog từ DBMS thường do tác vụ riêng thực hiện và có thể có độ trễ. Thay đổi lược đồ trong DBMS không tự động cập nhật tất cả mô tả nghiệp vụ.

## 4. Ví dụ thực hành: khai báo lược đồ rồi đọc siêu dữ liệu

Các ví dụ SQL trong phần này dùng **PostgreSQL**. Ý tưởng áp dụng cho các DBMS quan hệ khác, nhưng cú pháp và các view sẵn có có thể khác.

### 4.1. Tạo hai bảng có khóa và ràng buộc

```sql
CREATE TABLE public.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE public.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES public.customers(customer_id),
    total_amount NUMERIC(12,2) NOT NULL CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Về mặt kỹ thuật, DBMS phải biết:

- `customers.customer_id` và `orders.order_id` là **khóa chính**; mỗi hàng có định danh duy nhất.
- `orders.customer_id` là **khóa ngoại**; giá trị phải tham chiếu một khách hàng hợp lệ, trừ khi cấu trúc/luật được thay đổi.
- `total_amount` phải có giá trị không âm; `created_at` không được `NULL` và có giá trị mặc định.
- Các khóa chính và ràng buộc `UNIQUE` trong PostgreSQL được hỗ trợ bởi chỉ mục phù hợp; không nên suy rằng mọi khóa ngoại đều được tạo chỉ mục tự động trên cột tham chiếu ở bảng con.

Những định nghĩa này được DBMS ghi nhận như metadata. Sau khi bảng được tạo thành công, có thể tra cứu chúng mà không cần đọc dữ liệu đơn hàng thật.

### 4.2. Tìm các bảng hiện có

```sql
SELECT table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
```

`information_schema.tables` trình bày thông tin về các bảng và view mà phiên truy cập được phép nhìn thấy. Điều kiện `table_type = 'BASE TABLE'` lọc bảng cơ sở; bỏ điều kiện này nếu muốn khảo sát thêm các loại đối tượng được view hỗ trợ.

### 4.3. Xem tên cột, kiểu và khả năng nhận NULL

```sql
SELECT ordinal_position,
       column_name,
       data_type,
       is_nullable,
       column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

Kết quả dự kiến sẽ liệt kê `order_id`, `customer_id`, `total_amount` và `created_at` theo thứ tự khai báo. `is_nullable = 'NO'` biểu thị cột không cho phép `NULL`; `column_default` có thể cho biết biểu thức mặc định, tùy kiểu cột và hệ quản trị. Cột identity có metadata riêng trong `information_schema.columns` như `is_identity`, vì vậy không nên dựa hoàn toàn vào `column_default` để xác định cơ chế tự sinh ID.

### 4.4. Xem khóa và ràng buộc

```sql
SELECT tc.constraint_name,
       tc.constraint_type,
       kcu.column_name
FROM information_schema.table_constraints AS tc
LEFT JOIN information_schema.key_column_usage AS kcu
       ON kcu.constraint_catalog = tc.constraint_catalog
      AND kcu.constraint_schema = tc.constraint_schema
      AND kcu.constraint_name = tc.constraint_name
      AND kcu.table_schema = tc.table_schema
      AND kcu.table_name = tc.table_name
WHERE tc.table_schema = 'public'
  AND tc.table_name = 'orders'
ORDER BY tc.constraint_type, tc.constraint_name, kcu.ordinal_position;
```

Truy vấn cho biết tên và loại constraint, chẳng hạn `PRIMARY KEY`, `FOREIGN KEY` hoặc `CHECK`. Với `CHECK`, `column_name` có thể là `NULL` vì `key_column_usage` không phải nơi mô tả biểu thức điều kiện. Với khóa ghép, một constraint có thể xuất hiện trên nhiều dòng, mỗi dòng ứng với một cột. Muốn đọc đầy đủ biểu thức `CHECK` hoặc thứ tự ánh xạ khóa ngoại phức tạp, phải dùng thêm các view phù hợp của DBMS.

### 4.5. Xem chỉ mục và quyền (đặc thù PostgreSQL)

```sql
SELECT indexname, indexdef
FROM pg_catalog.pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'orders'
ORDER BY indexname;
```

`pg_catalog.pg_indexes` cung cấp định nghĩa chỉ mục dưới dạng văn bản SQL. Chỉ mục có liên quan đến cách DBMS thực thi truy vấn, nhưng **sự tồn tại của chỉ mục không đảm bảo mọi truy vấn đều sử dụng nó**; bộ tối ưu còn dựa vào thống kê và chi phí ước lượng.

```sql
SELECT grantee, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'public'
  AND table_name = 'orders'
ORDER BY grantee, privilege_type;
```

Kết quả truy vấn quyền phụ thuộc vào vai trò đang kết nối, quyền có thể quan sát được và các cơ chế cấp quyền của PostgreSQL. Nó không phải bảng tổng hợp chắc chắn của **mọi** đường truy cập hiệu lực (ví dụ qua kế thừa vai trò hoặc chính sách bảo mật theo hàng). Khi kiểm tra bảo mật, cần xét cả cấu hình quyền, vai trò và chính sách liên quan.

### 4.6. Gắn mô tả để người khác hiểu ý nghĩa

PostgreSQL cho phép lưu chú thích trong metadata:

```sql
COMMENT ON TABLE public.orders
IS 'Đơn hàng phát sinh trong hệ thống bán hàng';

COMMENT ON COLUMN public.orders.total_amount
IS 'Tổng tiền đơn hàng; đơn vị VND. Cần đối chiếu quy tắc thuế/khuyến mãi với tài liệu nghiệp vụ.';
```

```sql
SELECT obj_description('public.orders'::regclass) AS table_description;
```

Chú thích giúp tài liệu gần với lược đồ kỹ thuật. Tuy nhiên, `COMMENT` không tự áp đặt quy tắc nghiệp vụ, kiểm soát chất lượng hay phân loại quyền; không nên ghi bí mật vào mô tả metadata.

## 5. `information_schema` và danh mục hệ thống riêng của DBMS

### 5.1. Vì sao thường bắt đầu với `information_schema`?

`information_schema` là một bộ view metadata được chuẩn hóa trong SQL, thuận tiện cho những nhiệm vụ phổ biến như liệt kê bảng, cột, khóa và constraint. Các view này thường áp dụng **kiểm soát hiển thị theo quyền**, nên hai tài khoản có thể nhận danh sách khác nhau.

Ưu điểm là câu SQL có tính chuyển đổi tương đối tốt giữa một số DBMS. Tuy vậy, **mức độ hỗ trợ và hành vi chi tiết không hoàn toàn đồng nhất**: một số đối tượng, kiểu dữ liệu, thuộc tính chỉ mục, phân vùng hoặc tính năng đặc thù không được biểu diễn đủ trong các view chuẩn.

### 5.2. Khi nào dùng catalog riêng?

Khi cần thông tin chuyên sâu mà `information_schema` không cung cấp, người quản trị tra cứu giao diện metadata riêng của DBMS. Với PostgreSQL, các ví dụ thường gặp gồm `pg_catalog.pg_indexes`, `pg_catalog.pg_constraint`, `pg_catalog.pg_class` và các hàm hiển thị định nghĩa đối tượng.

Ví dụ xem ước lượng số hàng từ thống kê trong PostgreSQL:

```sql
SELECT n.nspname AS schema_name,
       c.relname AS table_name,
       c.reltuples::BIGINT AS estimated_rows
FROM pg_catalog.pg_class AS c
JOIN pg_catalog.pg_namespace AS n
  ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relname = 'orders'
  AND c.relkind = 'r';
```

`estimated_rows` là **số ước lượng** dựa trên thống kê, có thể chưa cập nhật, thậm chí âm nếu chưa từng được phân tích; không dùng nó thay cho `SELECT COUNT(*)` khi cần số hàng chính xác tại một thời điểm. Với bảng phân vùng, phải kiểm tra thêm cách DBMS lưu thống kê từng phân vùng.

### 5.3. Không nhầm ba cấp “catalog”, “schema”, “table”

Trong cách tổ chức SQL, một **catalog** có thể là không gian tên chứa các schema, còn schema chứa bảng, view và các đối tượng khác. Tên `table_catalog` xuất hiện trong nhiều view `information_schema`. Cách ánh xạ “catalog” sang “database” khác nhau giữa các DBMS. Vì vậy, **catalog theo nghĩa không gian tên SQL** cũng không hoàn toàn giống **data catalog** dùng để khám phá và quản trị dữ liệu trên nhiều nguồn.

## 6. Sử dụng metadata trong công việc phát triển và vận hành

### 6.1. Hiểu và sửa lỗi lược đồ

Giả sử một truy vấn thất bại vì ứng dụng gửi tên cột `order_total` trong khi bảng thực tế dùng `total_amount`. Thay vì đoán, có thể truy vấn `information_schema.columns` để kiểm chứng tên cột, kiểu, giá trị mặc định và khả năng nhận `NULL`. Đối với lỗi khóa ngoại, tra cứu ràng buộc giúp xác định bảng tham chiếu và quy tắc liên quan.

### 6.2. Đánh giá tác động trước khi thay đổi

Khi đổi tên hoặc xóa một cột, metadata hỗ trợ tìm **view, constraint, index và quan hệ phụ thuộc trong cùng DBMS**. Tuy nhiên, các báo cáo, ứng dụng, tác vụ ETL hoặc hệ thống bên ngoài có thể tham chiếu cột đó qua SQL động, cấu hình hoặc API; system catalog không thể biết hết. Cần kết hợp kiểm tra mã nguồn, tài liệu, pipeline, data catalog/lineage và kiểm thử thực tế.

Ví dụ thay đổi lược đồ:

```sql
ALTER TABLE public.orders
ADD COLUMN order_status VARCHAR(20) DEFAULT 'pending';
```

Sau khi migration hoàn tất và được commit theo hành vi giao dịch của DBMS, truy vấn lại `information_schema.columns` để xác nhận cột mới. Đồng thời cập nhật từ điển dữ liệu để giải thích các giá trị hợp lệ và ý nghĩa nghiệp vụ. Trên bảng lớn hoặc có nhiều giao dịch, cần đánh giá ảnh hưởng khóa, khả năng tương thích với phiên bản ứng dụng và kế hoạch triển khai trước khi chạy DDL.

### 6.3. Hỗ trợ kết nối và khám phá dữ liệu

Một công cụ BI hoặc ứng dụng có thể đọc metadata để biết bảng nào có thể truy vấn, kiểu cột nào có thể ánh xạ vào biểu đồ, những khóa nào gợi ý quan hệ giữa các bảng. Từ điển dữ liệu giúp nhà phân tích chọn đúng cột và tránh hiểu sai đơn vị hoặc công thức chỉ tiêu.

### 6.4. Hỗ trợ kiểm soát chất lượng và quản trị

Metadata là đầu vào để phát hiện sự khác biệt giữa cấu trúc thực tế và cấu trúc mong đợi: cột bắt buộc bị thiếu, kiểu bị đổi, FK bị xóa hoặc quyền bị mở rộng. Tuy nhiên, metadata “có constraint” **không có nghĩa** toàn bộ dữ liệu đều đúng về nghiệp vụ. Ví dụ `CHECK (total_amount >= 0)` không kiểm chứng tổng tiền đã trừ đúng khuyến mãi.

## 7. Metadata trong cơ sở dữ liệu phi quan hệ

NoSQL không có một mô hình metadata thống nhất cho mọi sản phẩm. DBMS tài liệu, key-value, đồ thị hay wide-column tổ chức schema và constraint theo cách riêng.

Ví dụ ở hệ cơ sở dữ liệu tài liệu như MongoDB, người quản trị có thể tra cứu **collection, index và cấu hình kiểm tra schema**. Một collection cho phép tài liệu linh hoạt vẫn có metadata về collection và index; cấu trúc trường cụ thể có thể thay đổi giữa các tài liệu, trừ khi ứng dụng hoặc DBMS áp dụng cơ chế validation phù hợp.

```javascript
// Ví dụ tại MongoDB Shell, trong database đang được chọn:
db.getCollectionInfos({ name: "orders" });
db.orders.getIndexes();
```

Hai lệnh trên cho biết thông tin collection và index, **không phải** danh sách đầy đủ, bảo đảm chính xác của tất cả tên trường từng xuất hiện trong mọi tài liệu. Với dữ liệu phi cấu trúc hoặc bán cấu trúc, từ điển dữ liệu nghiệp vụ và quy tắc schema tại ứng dụng thường càng quan trọng.

Vì vậy, khi so sánh DBMS quan hệ với phi quan hệ, hãy hỏi: hệ thống công bố metadata nào, ràng buộc nào được thực thi thật sự, những mô tả nào chỉ tồn tại ở ứng dụng và có cách nào phát hiện thay đổi cấu trúc hay không?

## 8. Quy trình xây dựng và duy trì từ điển dữ liệu đáng tin cậy

Một từ điển dữ liệu có ích phải đủ chính xác để người khác trả lời câu hỏi “Trường này có ý nghĩa gì?” và đủ gần với thực tế để không dẫn đến quyết định sai.

1. **Kiểm kê đối tượng:** thu thập database, schema, bảng / collection, cột, kiểu dữ liệu, khóa và constraint từ giao diện metadata được hỗ trợ.
2. **Gắn ý nghĩa nghiệp vụ:** định nghĩa rõ trường, đơn vị, miền giá trị, điều kiện hợp lệ, cách tính và ví dụ sử dụng. Ưu tiên những trường quan trọng như mã định danh, số tiền, thời gian và trạng thái.
3. **Phân công trách nhiệm:** xác định người/nhóm chịu trách nhiệm cập nhật định nghĩa; phân loại dữ liệu cần kiểm soát truy cập hoặc thời hạn lưu giữ.
4. **Liên kết nguồn và luồng dữ liệu:** ghi lại nơi sinh dữ liệu, nơi đồng bộ và các bước biến đổi nếu có khả năng thu thập đáng tin cậy.
5. **Đồng bộ với thay đổi lược đồ:** coi thay đổi schema và cập nhật metadata là các phần của cùng một đợt phát hành; phát hiện chênh lệch bằng kiểm tra tự động khi có thể.
6. **Kiểm tra định kỳ:** đối chiếu định nghĩa với DBMS thực tế và xác nhận lại với người phụ trách nghiệp vụ, đặc biệt sau các migration hoặc thay đổi báo cáo.

Ví dụ một mục từ điển dữ liệu tối thiểu:

| Thuộc tính | Giá trị ví dụ |
|---|---|
| Đối tượng | `public.orders.total_amount` |
| Kiểu / ràng buộc | `NUMERIC(12,2)`, `NOT NULL`, giá trị không âm |
| Ý nghĩa | Tổng tiền đơn hàng theo quy tắc kế toán của sản phẩm |
| Đơn vị | VND |
| Nguồn | Dịch vụ quản lý đơn hàng |
| Người phụ trách | Nhóm nghiệp vụ đơn hàng |
| Mức độ nhạy cảm | Xác định theo chính sách phân loại dữ liệu của tổ chức |
| Kiểm chứng cần bổ sung | Có bao gồm thuế và khuyến mãi hay không; trạng thái xử lý hoàn tiền |

Trong ví dụ này, hai điểm cuối là các **thông tin cần xác nhận**, không được tự suy diễn thành sự thật chỉ từ cấu trúc bảng.

## 9. Những nhầm lẫn thường gặp và nguyên tắc an toàn

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Metadata chỉ là cấu trúc bảng.” | Metadata còn gồm ý nghĩa nghiệp vụ, quyền, nguồn gốc và thông tin vận hành. |
| “Data dictionary luôn là bảng hệ thống.” | Đôi khi là tên khác của system catalog; trong thực tế còn có tài liệu nghiệp vụ được quản lý riêng. |
| “Có tên cột `revenue` là biết cách tính doanh thu.” | Phải có định nghĩa và quy tắc tính; metadata kỹ thuật không đủ. |
| “Bất kỳ DBMS nào cũng hỗ trợ `information_schema` giống hệt nhau.” | Chuẩn cung cấp giao diện chung, nhưng mức độ hỗ trợ và chi tiết khác nhau. |
| “Ước lượng số hàng trong catalog là số hàng chính xác.” | Thống kê có thể trễ, chưa có hoặc chỉ là ước lượng. |
| “Catalog hệ thống liệt kê mọi dữ liệu mà toàn tổ chức đang dùng.” | System catalog thường chỉ mô tả đối tượng thuộc phạm vi DBMS và giới hạn theo quyền của tài khoản. |
| “Chỉ cần catalog là đủ để kiểm tra quyền và bảo mật.” | Phải xem vai trò, quyền hiệu lực, chính sách kiểm soát truy cập và cả các hệ thống liên quan. |

Một số nguyên tắc khi truy vấn metadata:

- **Chỉ đọc qua giao diện công khai, được hỗ trợ.** Không tự sửa các bảng catalog nội bộ để “chỉnh” schema; sử dụng DDL và công cụ migration.
- **Áp dụng nguyên tắc quyền tối thiểu.** Việc truy vấn metadata cũng có thể tiết lộ tên bảng, cấu trúc hoặc cách tổ chức dữ liệu nhạy cảm.
- **Phân biệt thực tế và ước lượng.** Thống kê, mô tả nghiệp vụ, dữ liệu cache hoặc bản đồng bộ sang data catalog có thể cũ hơn lược đồ hiện tại.
- **Ghi rõ DBMS và phiên bản khi dùng SQL riêng.** Câu truy vấn `pg_catalog` của PostgreSQL không thể mặc định chạy nguyên vẹn trên MySQL hoặc SQL Server.
- **Đừng thay thế kiểm chứng nghiệp vụ bằng kiểm tra schema.** Kiểu và constraint chỉ bảo đảm những điều đã được mô hình hóa.

## 10. Bài tập vận dụng

**Tình huống.** Một nhóm phân tích nhận được bảng `orders` và muốn tính tổng tiền đơn hàng theo khách hàng. Họ chỉ biết tên bảng, chưa biết quan hệ với `customers` hoặc ý nghĩa `total_amount`.

**Yêu cầu:**

1. Nêu ít nhất **ba thông tin kỹ thuật** cần tra cứu trước khi viết phép `JOIN`.
2. Nêu ít nhất **hai câu hỏi nghiệp vụ** không thể giải đáp chỉ bằng tên và kiểu cột.
3. Chọn nơi phù hợp để lấy thông tin: system catalog, từ điển dữ liệu hay data catalog.
4. Giả sử cột `order_status` mới xuất hiện sau migration nhưng tài liệu cũ chưa có. Nêu cách xác minh và cập nhật.

<details>
<summary>Gợi ý đối chiếu</summary>

1. Kiểm tra kiểu và nullability của `orders.customer_id`; FK tham chiếu `customers.customer_id`; PK của bảng `customers`. Có thể xem thêm chỉ mục, các constraint và khả năng có bản ghi liên quan.
2. “Tổng tiền đã trừ khuyến mãi chưa?”, “Đơn bị hủy/hoàn tiền có được tính không?”, “Tiền tệ nào được sử dụng?” là các câu hỏi nghiệp vụ cần xác nhận.
3. Tra system catalog / `information_schema` cho cấu trúc và constraint; tra từ điển dữ liệu cho định nghĩa chỉ tiêu; dùng data catalog để tìm nguồn, người phụ trách và các dataset liên quan.
4. Đọc lại `information_schema.columns` để xác minh cột hiện tại; đối chiếu migration, quy định các giá trị hợp lệ của `order_status` và bổ sung mô tả vào từ điển/data catalog.

</details>

## 11. Tổng kết

- **Siêu dữ liệu** là dữ liệu mô tả cấu trúc, ý nghĩa, trạng thái và cách quản lý dữ liệu.
- **Danh mục hệ thống** giúp DBMS lưu và cung cấp sự thật kỹ thuật về các đối tượng mà nó quản lý.
- **Từ điển dữ liệu** giải thích các trường và quy tắc sử dụng; có thể kết hợp metadata kỹ thuật với định nghĩa nghiệp vụ.
- **Danh mục dữ liệu** hỗ trợ tìm kiếm và quản trị dataset trên phạm vi rộng hơn một DBMS.
- Tra `information_schema` trước cho các câu hỏi chung; tra metadata riêng của hệ quản trị khi cần thông tin chuyên sâu và luôn kiểm tra quyền, độ cập nhật, tính tương thích.

Nắm vững những khái niệm này giúp người học đọc đúng lược đồ quan hệ và phi quan hệ, hiểu khóa và ràng buộc, sử dụng SQL chính xác và quản lý thay đổi dữ liệu có cơ sở.
