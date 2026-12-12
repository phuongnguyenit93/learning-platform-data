# Constraint, index, default value và chuyển đổi kiểu dữ liệu

> **Chương:** Schema và migration  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Bối cảnh học tập:** Thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để có bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **constraint**, **index**, **default value** và **kiểu dữ liệu**: chúng bảo vệ những hợp đồng khác nhau ở PostgreSQL và không thay thế hoàn toàn validation trong ứng dụng.
2. Giải thích tại sao **UNIQUE**, **PRIMARY KEY**, **FOREIGN KEY**, **NOT NULL** và **CHECK** phải được kiểm tra trong integration test bằng database thật, kể cả khi unit test hoặc ORM validation đã xanh.
3. Thiết kế index theo **workload truy vấn** (filter, join, sort, pagination), hiểu index giúp đọc nhanh nhưng có chi phí ghi và không bảo đảm planner luôn chọn index.
4. Nhận biết sự khác nhau giữa **giá trị mặc định do database cung cấp** và giá trị mặc định của Java/JPA; phân biệt cột không được gửi với cột được gửi **NULL**.
5. Lập kế hoạch **chuyển đổi kiểu an toàn**: đánh giá dữ liệu hiện tại, thử cast, backfill, dual-write/read, thay đổi schema tương thích và dọn cột cũ theo nhiều phiên bản ứng dụng.
6. Viết migration PostgreSQL và integration test với **JUnit 5, Spring Boot, Flyway, JdbcTemplate, Testcontainers**, xác nhận schema thật và trạng thái sau transaction.
7. Chẩn đoán lỗi migration trong CI, tránh phụ thuộc H2, fixture không cô lập, lock kéo dài, index build sai điều kiện hoặc deployment ứng dụng cũ bị phá tương thích.

## 1. Bài toán: schema cũng là một phần của hợp đồng tích hợp

Inventory Service nhận yêu cầu giữ hàng qua **POST /v1/reservations**. Service kiểm tra kho và ghi một reservation; về sau Order Service có thể nhận event xác nhận qua Kafka. Giả sử quy tắc nghiệp vụ:

- **sku** phải tồn tại trong bảng stock.
- **quantity > 0**, và stock không được âm.
- **order_id** không được có hai reservation độc lập nếu contract quy định duy nhất một bản ghi cho mỗi đơn.
- Reservation mới mặc định **PENDING** trước khi được xác nhận.
- GET danh sách reservation lọc theo trạng thái, sắp xếp theo thời gian tạo và phân trang ổn định.

Unit test có thể chứng minh Java service từ chối quantity=-1. Nhưng nếu một batch job, một consumer Kafka hoặc một phiên bản ứng dụng khác ghi trực tiếp vào cùng database, liệu bất biến vẫn được bảo vệ? Nếu migration làm đổi tên cột hoặc chuyển kiểu, Hibernate/JDBC driver có còn đọc/ghi đúng? Nếu index được thiết kế sai, query có thể đúng kết quả nhưng trở nên chậm khi data tăng.

**Schema migration là một phần của tích hợp giữa các phiên bản ứng dụng, ORM/JDBC và database thật.** Bài kiểm thử có giá trị khi kiểm tra được cả hành vi API lẫn những ràng buộc và kiểu dữ liệu do PostgreSQL thực thi.

~~~mermaid
flowchart LR
    A[API / Service] --> J[Spring Data JPA hoặc JDBC]
    J --> P[(PostgreSQL)]
    M[Flyway migrations] --> P
    P --> C[Constraints: bảo vệ dữ liệu]
    P --> I[Indexes: hỗ trợ truy vấn]
    P --> D[Defaults: cấp giá trị khi INSERT]
    P --> T[Types / Casts: diễn giải dữ liệu]
    X[Kafka consumer / batch job] --> P
    V[JUnit + Testcontainers] --> A
    V -. Kiểm chứng schema thật .-> P
~~~

### 1.1. Bốn nhóm thay đổi giải quyết bốn câu hỏi khác nhau

| Thành phần | Câu hỏi chính | Ví dụ PostgreSQL | Lỗi thường gặp |
|---|---|---|---|
| **Constraint** | Dữ liệu nào **được phép tồn tại**? | UNIQUE(order_id), CHECK(quantity > 0) | Chỉ validate ở API, bỏ qua đường ghi khác |
| **Index** | Query nào cần được **truy xuất hiệu quả**? | INDEX(status, created_at DESC) | Tạo index theo tên field nhưng không theo workload |
| **Default value** | Khi INSERT bỏ qua cột, database cấp **giá trị gì**? | status DEFAULT 'PENDING' | Tưởng default sẽ thay explicit NULL |
| **Chuyển đổi kiểu** | Dữ liệu đang có có thể được **biểu diễn bằng kiểu mới** không? | VARCHAR → UUID, INT → BIGINT | Cast trực tiếp khi còn giá trị cũ không hợp lệ |

**Constraint không phải index:** một UNIQUE constraint thường có index hỗ trợ nhưng mục đích chính là bảo vệ tính duy nhất. **Index không phải constraint:** index thường hỗ trợ truy vấn; một ordinary index không chặn dữ liệu trùng. **Default không phải validation:** giá trị mặc định không chặn client ghi giá trị khác khi hợp lệ về constraint.

## 2. Constraint: phòng tuyến dữ liệu cuối cùng

PostgreSQL kiểm tra các ràng buộc khi những transaction thực thi SQL, theo thời điểm áp dụng của từng constraint. Đây là tầng gần dữ liệu nhất, được sử dụng bởi mọi code path cùng ghi vào database, không chỉ một controller.

### 2.1. PRIMARY KEY và UNIQUE

~~~sql
CREATE TABLE stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    order_id VARCHAR(80) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT uq_reservations_order UNIQUE (order_id)
);
~~~

**PRIMARY KEY** xác định duy nhất mỗi hàng, không nhận NULL. Một bảng có thể có nhiều UNIQUE constraints nhưng chỉ một primary key (có thể gồm nhiều cột).

**UNIQUE(order_id)** ngăn hai hàng cùng giá trị order_id tồn tại hợp lệ. Nó quan trọng khi hai request hoặc hai Kafka messages cùng mang business key; việc service gọi **existsByOrderId(...)** trước khi INSERT **không loại bỏ được race** giữa hai transaction.

Tuy vậy, UNIQUE không tự định nghĩa hành vi HTTP idempotent. Khi client gửi lại cùng orderId sau timeout, database có thể từ chối bản ghi thứ hai. Service vẫn cần quyết định: trả lại kết quả cũ cho cùng payload hay trả lỗi conflict khi payload khác.

**NULL trong UNIQUE có sắc thái quan trọng:** theo mặc định PostgreSQL cho phép nhiều hàng có NULL trong một cột có UNIQUE constraint, bởi NULL không bị xem là bằng NULL trong phép kiểm tra unique mặc định. Nếu business key phải luôn hiện diện, cần **NOT NULL**. Một số phiên bản PostgreSQL hỗ trợ **UNIQUE NULLS NOT DISTINCT** để coi NULL là trùng trong unique, nhưng chỉ dùng khi semantics đó thực sự được yêu cầu và database version hỗ trợ.

### 2.2. FOREIGN KEY: tính toàn vẹn tham chiếu

~~~sql
ALTER TABLE reservations
    ADD CONSTRAINT fk_reservations_stock
    FOREIGN KEY (sku)
    REFERENCES stock(sku)
    ON DELETE RESTRICT;
~~~

FK bảo đảm **reservations.sku** không tham chiếu một **stock.sku** không tồn tại. Với **ON DELETE RESTRICT**, không thể xóa stock đang được reservation tham chiếu theo hành vi đó. Các lựa chọn **CASCADE**, **SET NULL**, **NO ACTION** có hệ quả khác và không nên chọn chỉ vì thao tác cleanup test trở nên dễ hơn.

Hai lưu ý:

1. **FK cần cân nhắc index ở phía bảng tham chiếu.** PostgreSQL không mặc định tạo một index trên cột child **reservations.sku** chỉ vì bạn tạo FK. Khi xóa hoặc cập nhật parent, có thể cần dò nhiều child rows. Tùy workload, thêm index vào child là cần thiết.
2. Một constraint FK có thể được khai báo **DEFERRABLE** với các mode phù hợp. Không phải mọi ràng buộc kiểm tra ngay từng statement; khi cho phép trì hoãn, lỗi có thể xuất hiện ở commit hoặc khi đổi chế độ kiểm tra.

### 2.3. NOT NULL: không đồng nghĩa với “giá trị có nghĩa”

~~~sql
ALTER TABLE reservations
    ALTER COLUMN order_id SET NOT NULL;
~~~

**NOT NULL** ngăn NULL, nhưng vẫn có thể chấp nhận chuỗi rỗng **''** hoặc chuỗi toàn khoảng trắng. Nếu contract yêu cầu orderId không được rỗng sau trim, có thể bổ sung một **CHECK** phù hợp:

~~~sql
ALTER TABLE reservations
    ADD CONSTRAINT chk_reservation_order_not_blank
    CHECK (length(btrim(order_id)) > 0);
~~~

Đây là ví dụ constraint cho kiểu text/varchar. Ở tầng HTTP, vẫn nên sử dụng **@NotBlank** để phản hồi lỗi sớm và có thông báo dễ hiểu. Tuy nhiên validation Java không thay thế constraint, vì batch import hoặc service khác có thể bỏ qua Spring controller.

### 2.4. CHECK và semantics của NULL

~~~sql
ALTER TABLE reservations
    ADD CONSTRAINT chk_reservation_quantity_positive
    CHECK (quantity > 0);
~~~

**CHECK(quantity > 0)** từ chối số âm và 0. Nhưng một **CHECK** thường chỉ từ chối khi biểu thức đánh giá thành **FALSE**; nếu nó đánh giá thành **UNKNOWN/NULL**, hàng có thể vẫn được chấp nhận. Vì vậy một cột bắt buộc cần kết hợp:

~~~sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
~~~

Tránh hiểu sai rằng **CHECK(quantity > 0)** tự bảo đảm quantity không NULL. Với cột status, cũng có thể dùng:

~~~sql
status VARCHAR(20) NOT NULL
    CHECK (status IN ('PENDING', 'RESERVED', 'CANCELLED'))
~~~

Khi trạng thái nghiệp vụ thay đổi, code Java enum và DB CHECK phải được triển khai tương thích theo chiến lược migration; nếu app mới ghi trạng thái mới trong khi DB cũ chưa được migrate, transaction sẽ thất bại ở database.

### 2.5. Constraint composition và thứ tự phát sinh lỗi

Giả sử INSERT có cả **order_id trùng** và **quantity=-2**. PostgreSQL có thể báo một vi phạm constraint trong quá trình thực thi; không nên buộc test phải luôn nhận **đúng cùng một constraint đầu tiên** nếu nhiều điều kiện cùng sai, trừ khi hợp đồng có một lớp validation quyết định thứ tự trước khi đến DB.

Để kiểm tra từng constraint, thiết kế fixture mà **chỉ một điều kiện** bị vi phạm mỗi lần. Ví dụ:

| Scenario | Giữ các điều kiện khác hợp lệ | Lỗi mong đợi |
|---|---|---|
| Trùng order_id | SKU có thật, quantity>0 | UNIQUE |
| SKU không tồn tại | order_id mới, quantity>0 | FOREIGN KEY |
| quantity=0 | SKU có thật, order_id mới | CHECK |
| status=NULL | SKU có thật, order_id mới, quantity>0 | NOT NULL |

**Integration test tốt cô lập nguyên nhân lỗi** và đọc lại trạng thái cuối, thay vì gửi một request có năm lỗi rồi suy đoán database sẽ báo lỗi nào.

### 2.6. CHECK/FK NOT VALID và VALIDATE CONSTRAINT

Với bảng đã có hàng triệu row, thêm constraint vào hệ thống đang chạy phải tính đến lock và thời gian kiểm tra dữ liệu cũ. PostgreSQL cho phép **NOT VALID** trong một số trường hợp như **CHECK** và **FOREIGN KEY**:

~~~sql
ALTER TABLE reservations
    ADD CONSTRAINT chk_reservations_quantity
    CHECK (quantity > 0) NOT VALID;

ALTER TABLE reservations
    VALIDATE CONSTRAINT chk_reservations_quantity;
~~~

Ý nghĩa: khi thêm **NOT VALID**, những thao tác ghi mới vẫn phải tuân constraint, nhưng dữ liệu cũ chưa được kiểm tra đầy đủ cho đến **VALIDATE CONSTRAINT**. Phải **dọn/backfill dữ liệu cũ không hợp lệ** trước khi validate.

**Không áp dụng máy móc NOT VALID cho mọi constraint.** PostgreSQL không hỗ trợ trực tiếp mô hình **UNIQUE constraint NOT VALID** giống CHECK/FK. Với unique trên bảng lớn, có thể cân nhắc **CREATE UNIQUE INDEX CONCURRENTLY** rồi gắn constraint theo điều kiện được database hỗ trợ; quy trình này có những giới hạn và không phải mọi loại index đều gắn được thành constraint.

## 3. Index: tối ưu truy vấn theo workload, không theo cảm tính

Index là cấu trúc hỗ trợ tìm/lọc/sort dữ liệu. B-tree là loại phổ biến cho so sánh bằng và khoảng, nhưng PostgreSQL còn có GIN, GiST, BRIN và những lựa chọn khác tùy loại truy vấn/dữ liệu.

### 3.1. Ví dụ workload thực tế

Ứng dụng có endpoint:

~~~http
GET /v1/reservations?status=PENDING&page=0&size=20
~~~

SQL:

~~~sql
SELECT reservation_id, order_id, sku, quantity, status, created_at
FROM reservations
WHERE status = 'PENDING'
ORDER BY created_at DESC, reservation_id DESC
LIMIT 20 OFFSET 0;
~~~

Index tham khảo:

~~~sql
CREATE INDEX idx_reservations_status_created
    ON reservations (
        status,
        created_at DESC,
        reservation_id DESC
    );
~~~

Điều này có thể giúp PostgreSQL sử dụng index cho điều kiện equality trên **status** và thứ tự mong muốn của danh sách. Nhưng một index không bảo đảm query planner luôn sử dụng nó: với bảng nhỏ, thống kê khác hoặc selectivity thấp, sequential scan có thể rẻ hơn.

**Không dùng sự có mặt của index làm bằng chứng duy nhất về performance.** Cần kiểm tra workload, query plan, dữ liệu đủ đại diện và độ trễ khi phù hợp.

### 3.2. Thứ tự cột của composite index

Hai index sau **không hoàn toàn tương đương**:

~~~sql
CREATE INDEX idx_res_status_created
    ON reservations(status, created_at DESC);

CREATE INDEX idx_res_created_status
    ON reservations(created_at DESC, status);
~~~

Khi query chủ yếu lọc **status = ?** rồi ORDER BY **created_at**, index có status đứng trước thường phù hợp để giới hạn vùng quét theo status. Nếu query chủ yếu lấy các row mới nhất trên **mọi status**, index bắt đầu bằng created_at có thể phù hợp hơn.

Không có một thứ tự cột tối ưu cho mọi query. Hãy liệt kê những query quan trọng, kiểm tra WHERE/JOIN/ORDER BY, selectivity, cardinality và đánh giá với **EXPLAIN (ANALYZE, BUFFERS)** trong môi trường dữ liệu an toàn.

### 3.3. Index cho FOREIGN KEY ở phía child

~~~sql
CREATE INDEX idx_reservations_sku
    ON reservations(sku);
~~~

FK đảm bảo tham chiếu hợp lệ nhưng **không tự tạo index trên reservations.sku** trong PostgreSQL. Nếu thường tìm reservations theo SKU hoặc xóa/cập nhật stock parent, index ở child có thể tránh quét nhiều rows.

Tuy nhiên mỗi index cũng cần được duy trì khi INSERT/UPDATE/DELETE, chiếm storage và có thể ảnh hưởng tốc độ ghi. Không nên tạo mọi tổ hợp cột có thể nghĩ ra.

### 3.4. Partial index và phạm vi predicate

Nếu truy vấn chính là những reservation đang PENDING, có thể dùng partial index:

~~~sql
CREATE INDEX idx_pending_reservations_created
    ON reservations(created_at DESC, reservation_id DESC)
    WHERE status = 'PENDING';
~~~

Index này chỉ chứa rows thỏa **status='PENDING'**, giúp thu nhỏ index khi PENDING là một phần nhỏ của dữ liệu. Nhưng:

- Query khác như **status='CANCELLED'** không được index này hỗ trợ theo cùng cách.
- Planner phải chứng minh predicate query phù hợp với predicate index. Một query dùng prepared parameters hoặc biểu thức phức tạp có thể không được planner coi là phù hợp trong mọi plan.
- Một partial index **UNIQUE** cũng có thể bảo vệ tính duy nhất chỉ cho một subset; **không đồng nghĩa** với unique constraint trên toàn bộ bảng.

Nếu tính đúng đắn yêu cầu **mỗi orderId chỉ có một reservation bất kể trạng thái**, phải dùng constraint UNIQUE toàn bảng, không thay bằng unique partial index chỉ cho PENDING.

### 3.5. Expression index và index-only scan

Nếu ứng dụng thường tìm email không phân biệt hoa/thường:

~~~sql
CREATE INDEX idx_customers_email_lower
    ON customers (lower(email));
~~~

Đây là ví dụ từ một bảng **customers** giả định. Nó phục vụ truy vấn dùng biểu thức **lower(email)** phù hợp. Nếu ứng dụng so sánh email bằng một cách chuẩn hóa khác, index có thể không giúp như dự kiến.

PostgreSQL cũng hỗ trợ **INCLUDE** cột không dùng làm search key để phục vụ một số trường hợp index-only scan. Nhưng index-only scan còn phụ thuộc visibility map và workload; không bảo đảm mọi SELECT chỉ đọc index. Đừng chỉ thêm nhiều cột INCLUDE vì hy vọng “không phải vào bảng”.

### 3.6. EXPLAIN và cái bẫy test trên bảng quá nhỏ

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT reservation_id, created_at
FROM reservations
WHERE status = 'PENDING'
ORDER BY created_at DESC, reservation_id DESC
LIMIT 20;
~~~

**EXPLAIN ANALYZE thực thi query**; với SELECT thông thường nó đọc dữ liệu, nhưng với INSERT/UPDATE/DELETE sẽ gây side effect trừ khi đặt trong transaction rồi rollback có kiểm soát. Không chạy tùy tiện trên production.

Với fixture chỉ có ba rows, PostgreSQL có thể chọn **Seq Scan**, dù index đã được tạo đúng. Không nên viết một CI test yêu cầu query planner luôn in ra chuỗi **Index Scan** trên tập dữ liệu cực nhỏ. Tách:

- **Schema correctness test:** index tồn tại, định nghĩa đúng.
- **Performance/plan test:** dữ liệu có quy mô phân bố đủ đại diện, quan sát plan và latency với ngưỡng/điều kiện môi trường phù hợp.

### 3.7. Index tạo đồng thời trong hệ thống đang hoạt động

~~~sql
CREATE INDEX CONCURRENTLY idx_reservations_created
    ON reservations(created_at DESC);
~~~

**CREATE INDEX CONCURRENTLY** giảm mức chặn hoạt động ghi so với một số cách tạo index thông thường, nhưng có thể chạy lâu và vẫn tốn tài nguyên/lock ở các giai đoạn. Nó **không được chạy bên trong transaction block** của PostgreSQL. Nếu Flyway migration chạy transaction theo mặc định, phải cấu hình migration đó không chạy trong transaction theo đúng phiên bản Flyway và môi trường dùng.

Nếu concurrent index build lỗi, có thể để lại **invalid index** cần được kiểm tra và dọn theo quy trình. Không chỉ dựa vào việc migration thất bại rồi giả định database không còn bất kỳ thay đổi nào.

## 4. Default value: giá trị mặc định đến từ đâu?

Default value là một phần của **database schema**. Khi câu INSERT không nêu cột có DEFAULT, PostgreSQL dùng biểu thức mặc định đã khai báo. Application code cũng có thể đặt default tại DTO, constructor/entity, mapper, JPA lifecycle callback hoặc service. Những cơ chế này có phạm vi khác nhau.

### 4.1. DEFAULT trong PostgreSQL

~~~sql
CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id VARCHAR(80) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Với phiên bản PostgreSQL hỗ trợ **gen_random_uuid()** theo cấu hình được sử dụng, database có thể cấp UUID khi INSERT không gửi ID. Đối với môi trường/phiên bản khác, cần kiểm tra extension và chức năng thực tế thay vì suy đoán UUID generator luôn có sẵn.

Ví dụ:

~~~sql
INSERT INTO reservations(order_id)
VALUES ('ORD-42')
RETURNING reservation_id, status, created_at;
~~~

Nếu bảng được tạo như ví dụ trên, cột không được nêu sẽ nhận default. Nhưng:

~~~sql
INSERT INTO reservations(order_id, status)
VALUES ('ORD-43', NULL);
~~~

sẽ vi phạm **NOT NULL(status)**. **Explicit NULL không tự trở thành default.** Có thể dùng từ khóa DEFAULT tường minh:

~~~sql
INSERT INTO reservations(order_id, status)
VALUES ('ORD-44', DEFAULT);
~~~

Điểm này đặc biệt quan trọng với ORM: nếu Hibernate đưa **status=NULL** vào danh sách cột INSERT, database default sẽ không “cứu” giá trị đó. Nếu ORM tự đặt **status=PENDING** trong entity trước khi INSERT, kết quả có thể giống nhau về dữ liệu nhưng **không chứng minh DB default đang hoạt động**.

### 4.2. So sánh default của Java/JPA và database

| Cơ chế | Thời điểm thực hiện | Có áp dụng khi ứng dụng khác viết DB? | Lưu ý test |
|---|---|---|---|
| Field initializer của Java | Khi tạo object | Không | Test entity riêng không chứng minh DB DEFAULT |
| Constructor/service default | Trong application code | Không | Batch/consumer khác có thể đi đường khác |
| Bean Validation | Khi validation được gọi | Không chắc với mọi writer | Thường kiểm tra hợp đồng input, không thay DB constraint |
| **@PrePersist** | JPA lifecycle trước persist | Không với JDBC trực tiếp | Chỉ chạy qua lifecycle JPA tương ứng |
| **@ColumnDefault** của Hibernate | Mô tả default trong DDL do Hibernate hỗ trợ sinh | Không tự làm DB migration hiện hữu được cập nhật | DDL thật phải có DEFAULT và INSERT semantics đúng |
| **DB DEFAULT** | Trong SQL INSERT khi cột bị bỏ qua/DEFAULT | Có, với mọi SQL writer | Test bằng JDBC INSERT bỏ cột để quan sát |
| **DB NOT NULL/CHECK** | Trong database, theo constraint semantics | Có | Test explicit NULL/giá trị không hợp lệ |

Ví dụ ORM:

~~~java
@Column(name = "status", nullable = false)
private String status = "PENDING";
~~~

Khi JPA persist entity, field thường đã mang **PENDING**, và Hibernate có thể gửi trực tiếp giá trị này. DB default không nhất thiết được sử dụng. Để chứng minh default thuộc schema, integration test nên INSERT bằng **JdbcTemplate** mà không nêu cột **status** và đọc lại giá trị thực.

### 4.3. Default thời gian và timezone

~~~sql
created_at TIMESTAMPTZ NOT NULL DEFAULT now()
~~~

Trong PostgreSQL, **now()** tương đương mốc thời gian bắt đầu transaction hiện tại. Nếu transaction kéo dài, nhiều hàng tạo trong cùng transaction có thể có cùng giá trị **now()**. Khi yêu cầu thời gian “tại thời điểm mỗi statement”, cần đánh giá biểu thức khác như **statement_timestamp()**; khi cần wall-clock thực tại thời điểm gọi, có **clock_timestamp()**, với semantics khác. Không mặc định một DB timestamp luôn là thời điểm nhận HTTP request.

**TIMESTAMPTZ** biểu diễn thời điểm tuyệt đối, còn cách hiển thị có thể phụ thuộc timezone của session/client. **TIMESTAMP WITHOUT TIME ZONE** không tự lưu thông tin offset. Với API đa múi giờ, hãy chọn kiểu tương ứng với hợp đồng, dùng **Instant/OffsetDateTime** hợp lý và kiểm tra round trip bằng PostgreSQL thật.

### 4.4. Thêm DEFAULT vào bảng đã có dữ liệu

~~~sql
ALTER TABLE reservations
    ALTER COLUMN status SET DEFAULT 'PENDING';
~~~

Lệnh này tác động đến các thao tác INSERT mới khi cột được bỏ qua/DEFAULT. Nó **không tự backfill những hàng cũ đang có status NULL**.

Vì vậy, nếu đang chuyển một cột cũ từ nullable sang bắt buộc, thường cần một quy trình:

1. Định nghĩa ý nghĩa nghiệp vụ cho những hàng đang NULL.
2. Đặt default cho writer mới nếu phù hợp.
3. Backfill những hàng cũ dựa trên một quy tắc có thể kiểm toán.
4. Bảo đảm ứng dụng hiện hành không tiếp tục ghi NULL tường minh.
5. Thêm/validate NOT NULL hoặc CHECK sau khi dữ liệu đã hợp lệ.

Không tự đổi NULL thành PENDING nếu NULL từng mang ý nghĩa **UNKNOWN** hoặc **migration chưa hoàn tất**. Backfill là phép biến đổi nghiệp vụ, không chỉ là sửa cú pháp SQL.

## 5. Chuyển đổi kiểu dữ liệu: SQL CAST không sửa được một hợp đồng sai

Khi schema đã có dữ liệu, thay đổi kiểu dữ liệu thường đồng nghĩa chuyển **biểu diễn cũ sang biểu diễn mới**. Một lệnh ALTER COLUMN có thể thất bại do dữ liệu không cast được, gây table rewrite hoặc giữ lock. Cần kiểm chứng dữ liệu đầu vào, semantics, khả năng rollback và tương thích với các phiên bản ứng dụng đang chạy.

### 5.1. Chọn kiểu dữ liệu theo ý nghĩa

| Dữ liệu nghiệp vụ | Kiểu PostgreSQL thường cân nhắc | Rủi ro nếu chọn sai |
|---|---|---|
| Số lượng nguyên | INTEGER / BIGINT | Overflow, giá trị âm nếu thiếu constraint |
| Tiền tệ và số thập phân có độ chính xác cần bảo đảm | NUMERIC(p,s) | Double precision tạo sai số biểu diễn nhị phân, scale/rounding không rõ |
| UUID | UUID | VARCHAR cho phép nhiều chuỗi sai định dạng, đổi kiểu trực tiếp có thể fail |
| Mốc thời gian tuyệt đối | TIMESTAMPTZ | TIMESTAMP không offset gây nhập nhằng timezone |
| Ngày lịch độc lập timezone | DATE | Dùng timestamp gây chuyển đổi ngày ngoài ý muốn |
| Trạng thái hữu hạn | VARCHAR + CHECK / native enum khi phù hợp | App mới và DB cũ bất tương thích khi thêm trạng thái |
| Payload JSON có query | JSONB | Dữ liệu cũ không phải JSON, index/query khác kiểu text |
| Chuỗi định danh từ bên ngoài | VARCHAR/TEXT | Đừng ép sang số nguyên nếu có leading zeros hoặc ký tự đặc biệt |

Chẳng hạn mã đơn **"00123"** không nên tự chuyển sang integer nếu năm chữ số ban đầu có ý nghĩa. Sau cast thành 123, thông tin định dạng ban đầu có thể bị mất.

### 5.2. ALTER ... TYPE ... USING

Giả sử một bảng legacy có **quantity_text TEXT** và muốn chuyển thành INTEGER:

~~~sql
-- Chỉ minh họa trong môi trường dữ liệu đã được kiểm tra.
ALTER TABLE legacy_order_lines
    ALTER COLUMN quantity_text TYPE INTEGER
    USING quantity_text::integer;
~~~

Câu lệnh có thể thất bại nếu tồn tại **'N/A'**, **'3.5'**, chuỗi rỗng hoặc giá trị ngoài miền INTEGER. Một lệnh ALTER COLUMN TYPE còn có thể cần rewrite dữ liệu và giữ lock đáng kể tùy kiểu chuyển/phiên bản PostgreSQL.

**Preflight dữ liệu trước khi cast**:

- Có bao nhiêu row NULL, rỗng hoặc chỉ chứa khoảng trắng?
- Có bao nhiêu row không parse được đúng kiểu mới?
- Có giá trị vượt min/max hoặc mất precision không?
- Có ý nghĩa lịch sử nào bị mất khi chuyển không?
- Dữ liệu có thể được backfill theo quy tắc tường minh hay phải có sự can thiệp nghiệp vụ?

Với dữ liệu text chứa số, đừng dùng regex đơn giản rồi coi đó là bằng chứng 100% sẽ cast được: vẫn cần kiểm tra range, dấu, whitespace, locale và những trường hợp số rất dài. Một quy trình an toàn nên chạy phép biến đổi dự kiến trên bản sao dữ liệu đại diện trước khi đổi schema production.

### 5.3. Numeric precision và scale

~~~sql
CREATE TABLE invoice_amounts (
    invoice_id UUID PRIMARY KEY,
    amount NUMERIC(14,2) NOT NULL CHECK (amount >= 0)
);
~~~

**NUMERIC(14,2)** có precision tổng 14 chữ số và scale 2 chữ số thập phân. Chuyển dữ liệu cũ từ float hoặc text sang numeric có thể cần quy tắc **rounding**, phạm vi giá trị và đơn vị tiền tệ. Ví dụ đổi từ **cents BIGINT** sang **amount NUMERIC(14,2)** cần chia đúng **100** và xác minh không vượt miền; không thể cast trực tiếp cents sang numeric rồi coi đó là cùng ý nghĩa.

Test phải dùng dữ liệu biên, ví dụ:

| Giá trị đầu vào cũ | Kỳ vọng sau chuyển | Vấn đề |
|---|---|---|
| 125 cents | 1.25 đơn vị tiền | Đúng scale |
| 0 cents | 0.00 | Không âm, không mất precision |
| 1 cent | 0.01 | Không làm tròn về 0 |
| Giá trị lớn nhất được chấp nhận | Trong phạm vi NUMERIC(14,2) | Tránh overflow |
| Dữ liệu legacy không hợp lệ | Báo cáo để xử lý | Không tự silently bỏ row |

### 5.4. UUID từ text: cần mapping, không chỉ cast

Nếu **order_id** trước đây là chuỗi kiểu **ORD-00123**, phép:

~~~sql
ALTER TABLE reservations
    ALTER COLUMN order_id TYPE UUID
    USING order_id::uuid;
~~~

sẽ không thể chuyển chuỗi **ORD-00123** thành UUID hợp lệ. Không được “chữa” bằng cách sinh UUID ngẫu nhiên cho từng row mà không bảo toàn ánh xạ tới Order Service; như vậy có thể làm đứt liên kết nghiệp vụ.

Phương án migration tương thích hơn:

1. **Expand:** thêm cột mới **order_uuid UUID NULL**.
2. **Backfill:** lấy UUID chính thức từ bảng/nguồn ánh xạ đã được xác nhận; giữ cả order_id cũ.
3. **Dual-write:** phiên bản ứng dụng chuyển tiếp ghi cả hai giá trị một cách nhất quán.
4. **Verify:** tất cả row cần chuyển đã có order_uuid và mapping không xung đột.
5. **Cutover:** phiên bản ứng dụng mới đọc/query theo order_uuid.
6. **Contract:** sau khi mọi reader/writer cũ được loại bỏ, áp NOT NULL/UNIQUE phù hợp và chỉ sau đó bỏ cột legacy nếu được phép.

Nếu không có mapping đáng tin, đó là **blocker dữ liệu/nghiệp vụ**; một migration SQL không thể tự tạo quan hệ đúng chỉ bằng CAST.

### 5.5. Timestamp và timezone: loại conversion khó đảo ngược

~~~sql
-- Ví dụ khi dữ liệu TIMESTAMP cũ được xác nhận là giờ UTC:
ALTER TABLE legacy_events
    ALTER COLUMN occurred_at TYPE TIMESTAMPTZ
    USING occurred_at AT TIME ZONE 'UTC';
~~~

Câu lệnh chỉ đúng nếu dữ liệu không có timezone cũ **thực sự được lưu dưới quy ước UTC**. Nếu nguồn cũ lưu local time theo nhiều region, phải có thông tin timezone từ row hoặc nguồn tương ứng; nếu không, không thể biến một timestamp vô timezone thành thời điểm tuyệt đối duy nhất mà không có giả định gây mất thông tin.

Integration test nên kiểm tra những mốc quanh ngày đổi giờ DST ở khu vực có DST, offset khác nhau và round-trip qua JDBC/ORM. Không chỉ test một ngày giữa trưa ở UTC rồi tuyên bố conversion luôn đúng.

### 5.6. VARCHAR → ENUM hoặc JSONB: kiểm tra khả năng mở rộng

Nếu dùng PostgreSQL native ENUM cho **status**, thêm giá trị mới sẽ ảnh hưởng thứ tự deploy của application và schema, cùng các giới hạn riêng của ENUM DDL. Nếu dùng VARCHAR + CHECK, thêm trạng thái cần mở rộng CHECK trước khi app mới ghi. Không có lựa chọn luôn đúng: cân nhắc hợp đồng, tần suất thêm trạng thái và quy trình migration.

Với JSONB:

~~~sql
-- Chỉ khi mọi payload cũ là JSON hợp lệ và semantics được xác nhận:
ALTER TABLE legacy_events
    ALTER COLUMN payload TYPE JSONB
    USING payload::jsonb;
~~~

Nếu có chuỗi malformed JSON, migration sẽ thất bại. Dữ liệu JSONB cũng có thể có quy tắc chuẩn hóa khác với text gốc; không được kỳ vọng byte-for-byte serialization giữ nguyên khi đã đổi kiểu.

## 6. Migration nhiều bước: expand → backfill → verify → contract

### 6.1. Vì sao ALTER TABLE một lần có thể phá deployment?

Giả sử một cluster có các phiên bản ứng dụng cũ và mới cùng hoạt động trong rolling deployment. Nếu xóa hoặc đổi kiểu một cột ngay lập tức, phiên bản cũ vẫn đang đọc/ghi theo schema cũ sẽ gặp lỗi, dù migration trên database thành công.

**Mục tiêu zero/low-downtime migration** không chỉ là thời gian SQL chạy, mà còn là **khả năng tương thích giữa DB schema và các phiên bản ứng dụng đồng thời tồn tại**.

~~~mermaid
flowchart LR
    A[Expand schema: thêm cột/constraint tương thích] --> B[Deploy app hỗ trợ cả hai dạng]
    B --> C[Backfill dữ liệu lịch sử theo batch]
    C --> D[Verify dữ liệu và mapping]
    D --> E[Cutover reader/writer sang schema mới]
    E --> F[Contract: bỏ cột/đường cũ sau cửa sổ an toàn]
~~~

| Pha | Mục tiêu | Gate nên có |
|---|---|---|
| **Expand** | Thêm khả năng mới, không làm hỏng app cũ | Test app cũ/mới hoạt động với schema expanded |
| **Backfill** | Chuyển dữ liệu cũ có kiểm soát | Đếm row, xác nhận mapping, xử lý invalid values |
| **Verify** | Chứng minh mọi row thỏa schema mới | Các truy vấn đối chiếu, constraint validation, test nghiệp vụ |
| **Cutover** | App mới chỉ đọc/ghi đường mới | Contract tests và monitoring sau rollout |
| **Contract** | Gỡ tương thích cũ và constraints cuối | Xác nhận không còn service/job dùng cột cũ |

Không được coi **rollback ứng dụng** là tự động rollback được schema khi đã đổi kiểu hoặc drop cột. Một số migration chỉ có đường **roll-forward** an toàn, cần kế hoạch backup/PITR và kiểm soát deployment riêng.

### 6.2. Ví dụ chuyển quantity INTEGER sang BIGINT an toàn

Đây là ví dụ kỹ thuật chuyển miền số lượng mà không thay đơn vị:

**Expand:**

~~~sql
ALTER TABLE reservations
    ADD COLUMN quantity_bigint BIGINT;
~~~

**Backfill theo dữ liệu hiện hữu:**

~~~sql
UPDATE reservations
SET quantity_bigint = quantity::bigint
WHERE quantity_bigint IS NULL;
~~~

Trong bảng lớn, câu UPDATE một lần có thể tạo lock, WAL và bloat đáng kể; ở production nên cân nhắc backfill theo batch có checkpoint, giới hạn tốc độ và khả năng retry/idempotent. Sau khi app mới hỗ trợ dual-write và dữ liệu đã đồng bộ, có thể kiểm tra:

~~~sql
SELECT count(*) AS missing_new_quantity
FROM reservations
WHERE quantity_bigint IS NULL;

SELECT count(*) AS conflicting_quantity
FROM reservations
WHERE quantity_bigint IS DISTINCT FROM quantity::bigint;
~~~

**Rồi mới** cân nhắc đặt NOT NULL và chuyển readers/writers. Nếu ứng dụng cũ còn ghi cột quantity mà không ghi quantity_bigint, phép backfill đơn lẻ không đủ; cần đảm bảo đồng bộ trong giai đoạn chuyển tiếp, có thể qua dual-write hoặc một cơ chế thích hợp và được kiểm thử.

Lưu ý: Việc đổi kiểu từ INTEGER sang BIGINT có thể làm thay đổi mapping Java (Integer → Long), serialization, validation và logic tính toán. Test phải bao gồm giá trị vượt miền INTEGER nếu mục tiêu mở rộng phạm vi, đồng thời kiểm soát tương thích API/client.

## 7. Một chuỗi Flyway migration minh họa với PostgreSQL

**Flyway** và **Liquibase** là các công cụ quản lý migration phổ biến trong hệ Spring Boot. Bài này chọn **Flyway SQL migration** làm ví dụ, không yêu cầu mọi dự án phải đổi từ Liquibase sang Flyway.

### 7.1. Nguyên tắc quản lý version

Một project Spring Boot có thể đặt script tại:

~~~text
src/main/resources/db/migration/
  V1__create_inventory_tables.sql
  V2__add_reservation_search_indexes.sql
  V3__add_expiration_constraint.sql
~~~

Mỗi file được quản lý bằng version, tên và checksum trong **flyway_schema_history**. Khi migration đã được triển khai lên môi trường dùng chung, **không tự sửa nội dung một file V1 đã áp dụng** rồi kỳ vọng checksum khớp; thường thêm migration mới để sửa schema.

Các đoạn tiếp theo là **bộ ví dụ có thứ tự**, không phải lời khuyên thay thế migration của project đang chạy. Đặc biệt khi project đã có dữ liệu legacy, trước khi thêm UNIQUE/NOT NULL phải xác định dữ liệu cũ đáp ứng các constraint.

### 7.2. V1: tạo schema từ đầu

~~~sql
-- V1__create_inventory_tables.sql
CREATE TABLE stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL
        CONSTRAINT chk_stock_nonnegative CHECK (available >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id VARCHAR(80) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_reservations_order UNIQUE (order_id),
    CONSTRAINT fk_reservations_stock
        FOREIGN KEY (sku) REFERENCES stock(sku)
        ON DELETE RESTRICT,
    CONSTRAINT chk_reservations_quantity
        CHECK (quantity > 0),
    CONSTRAINT chk_reservations_status
        CHECK (status IN ('PENDING', 'RESERVED', 'CANCELLED'))
);
~~~

**Bằng chứng mong đợi từ V1:**

- Không thể tạo stock có available âm.
- Không thể tạo reservation trùng order_id.
- Không thể tham chiếu sku không tồn tại.
- Không thể ghi quantity=0 hoặc status sai.
- INSERT không nêu reservation_id/status/created_at nhận các default đúng.

Trong ứng dụng thật, nếu **gen_random_uuid()** không khả dụng ở phiên bản/môi trường mục tiêu, migration cần chuẩn bị extension/hàm tương ứng hoặc để ứng dụng cấp UUID có hợp đồng rõ. Testcontainers chạy đúng PostgreSQL version mục tiêu giúp phát hiện sớm khác biệt.

### 7.3. V2: index hỗ trợ truy vấn

~~~sql
-- V2__add_reservation_search_indexes.sql
CREATE INDEX idx_reservations_status_created
    ON reservations(
        status,
        created_at DESC,
        reservation_id DESC
    );

CREATE INDEX idx_reservations_sku
    ON reservations(sku);
~~~

Hai index này phục vụ hai workload khác nhau:

- API tìm reservations theo **status** và sort theo **created_at**.
- Tìm reservation theo **sku** hoặc kiểm tra quan hệ khi update/delete stock.

Đây là ví dụ **CREATE INDEX thông thường**, có thể làm việc trong migration transaction tùy PostgreSQL/Flyway configuration. Với bảng đang rất lớn và workload production quan trọng, cần đánh giá **CREATE INDEX CONCURRENTLY** và chính sách transaction riêng thay vì áp dụng ngầm V2 như một hoạt động không ảnh hưởng traffic.

### 7.4. V3: thêm expires_at và kiểm tra dữ liệu

~~~sql
-- V3__add_expiration_constraint.sql
ALTER TABLE reservations
    ADD COLUMN expires_at TIMESTAMPTZ;

ALTER TABLE reservations
    ADD CONSTRAINT chk_reservations_expiry_after_creation
    CHECK (
        expires_at IS NULL
        OR expires_at > created_at
    ) NOT VALID;
~~~

Khi thêm cột **expires_at** nullable, cả ứng dụng cũ chưa ghi expires_at vẫn hoạt động. CHECK **NOT VALID** chấp nhận việc chưa scan toàn bộ dữ liệu cũ ngay lúc thêm, nhưng áp dụng cho dữ liệu mới hoặc dữ liệu được cập nhật theo quy tắc PostgreSQL.

Ở một migration/pha phù hợp sau khi backfill/verify dữ liệu cũ:

~~~sql
ALTER TABLE reservations
    VALIDATE CONSTRAINT chk_reservations_expiry_after_creation;
~~~

Không tự động đặt **expires_at NOT NULL** nếu **CANCELLED** hoặc reservation cũ được phép không có hạn hết hiệu lực. Business contract phải quyết định trường nào được NULL.

### 7.5. Có nên làm CREATE INDEX CONCURRENTLY trong Flyway không?

Nếu lựa chọn concurrent index trên bảng đã có nhiều dữ liệu:

~~~sql
-- Ví dụ một migration được cấu hình chạy ngoài transaction.
CREATE INDEX CONCURRENTLY idx_reservations_expiration
    ON reservations(expires_at)
    WHERE expires_at IS NOT NULL;
~~~

**Không chạy lệnh này trong PostgreSQL transaction block.** Với Flyway, cần cấu hình migration tương ứng thành **non-transactional**, bằng cơ chế script configuration hoặc cài đặt được Flyway version đang dùng hỗ trợ. Ví dụ về nội dung một script configuration bên cạnh SQL migration (không phải lệnh SQL):

~~~properties
executeInTransaction=false
~~~

Tên file configuration phải khớp với file SQL migration theo quy ước của Flyway version dự án (ví dụ file config đi kèm migration được hỗ trợ). Trước khi đưa vào pipeline, xác minh bằng chính Flyway/Gradle version và PostgreSQL thật. Không đặt đoạn properties này vào một SQL script rồi kỳ vọng PostgreSQL hiểu nó.

Sau khi chạy, kiểm tra trạng thái index:

~~~sql
SELECT
    c.relname AS index_name,
    i.indisvalid,
    i.indisready
FROM pg_index i
JOIN pg_class c ON c.oid = i.indexrelid
WHERE c.relname = 'idx_reservations_expiration';
~~~

**indisvalid=false** có thể cho thấy một invalid index sau build lỗi. Khi đó cần xử lý theo quy trình an toàn (ví dụ DROP INDEX CONCURRENTLY nếu phù hợp và ở ngoài transaction) trước khi retry. Không coi việc CI chạy xanh cho một INSERT là bằng chứng tất cả index được xây hoàn chỉnh.

### 7.6. Flyway history và việc phát hiện drift

Trong môi trường có Flyway, có thể xem:

~~~sql
SELECT installed_rank, version, description, type,
       checksum, installed_on, success
FROM flyway_schema_history
ORDER BY installed_rank;
~~~

Mục đích:

- Xác định migration nào đã chạy và thứ tự thực tế.
- Phát hiện checksum/script drift trong cơ chế validate.
- Phân biệt migration chưa chạy với migration đã thất bại.
- Xem môi trường CI có dùng schema/database khác với mong đợi hay không.

**Không tự sửa flyway_schema_history bằng UPDATE/DELETE để làm pipeline xanh.** Công cụ quản lý migration có những lệnh phục hồi/repair có điều kiện; chỉ sử dụng sau khi hiểu trạng thái database thực và có quy trình kiểm soát. Repair không thay cho việc xử lý dữ liệu hoặc DDL còn tồn dư sau migration lỗi.

## 8. Thiết kế JUnit integration test cho schema thật

### 8.1. Vì sao cần PostgreSQL Testcontainers thay vì mock?

Một mock repository có thể giả lập **DataIntegrityViolationException**, nhưng không xác minh:

- PostgreSQL thực thi UNIQUE/FK/CHECK như schema migration đã khai báo.
- Giá trị DEFAULT có thực sự xuất hiện khi INSERT bỏ qua cột.
- Kiểu UUID/TIMESTAMPTZ có round-trip chính xác qua JDBC.
- Index đã được tạo với cột và thứ tự mong muốn.
- Flyway đã áp dụng V1/V2/V3 đúng trên một database trống.

**H2** có thể phù hợp cho một số test nhanh nhưng không tương đương PostgreSQL về native types, dialect, constraint deferral, index, transaction locks hoặc migration. Mục tiêu của bài này là xác minh **PostgreSQL thật**, nên dùng container PostgreSQL cùng major version phù hợp với môi trường mục tiêu.

### 8.2. Sơ đồ thực thi của bài test

~~~mermaid
sequenceDiagram
    participant T as JUnit Test
    participant C as Spring TestContext
    participant F as Flyway
    participant DB as PostgreSQL Testcontainer
    T->>DB: Start container
    T->>C: Build Spring application context
    C->>F: Execute migrations V1..Vn
    F->>DB: DDL / constraints / indexes
    T->>DB: JDBC fixture: stock
    T->>DB: INSERT reservation hợp lệ hoặc sai
    DB-->>T: Rows / constraint error
    T->>DB: Query lại state, index, defaults
    T->>DB: Cleanup test-owned rows
~~~

**Lưu ý lifecycle:** Thứ tự cụ thể Spring TestContext/JUnit/Testcontainers có thể khác theo integration/version, nhưng connection details phải chỉ tới container đã được khởi tạo hợp lệ trước khi datasource tạo connection. Khi dùng **@DynamicPropertySource**, Spring nhận supplier URL/credentials động; phải quản lý lifecycle container tương thích với context cache.

### 8.3. JUnit test class có database thật

Ví dụ dưới đây giả định project Spring Boot sử dụng **spring-boot-starter-jdbc** hoặc starter phù hợp để có **JdbcTemplate**, **Flyway** được bật và migration V1/V2/V3 ở mục 7 đã có trong application resources. Ngoài ra, cần JUnit 5, Spring Boot Test, PostgreSQL JDBC driver và Testcontainers Java modules tương thích.

~~~java
import java.time.OffsetDateTime;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
@SpringBootTest
class ReservationSchemaIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @Autowired JdbcTemplate jdbc;

    private final String token = UUID.randomUUID().toString();
    private final String sku = "SKU-SCHEMA-" + token;
    private final String orderId = "ORD-SCHEMA-" + token;

    @BeforeEach
    void seedParentStock() {
        jdbc.update(
            "INSERT INTO stock(sku, available) VALUES (?, ?)",
            sku, 3
        );
    }

    @AfterEach
    void cleanup() {
        // Child trước parent; chỉ dọn những row do test sở hữu.
        jdbc.update(
            "DELETE FROM reservations WHERE sku = ?", sku
        );
        jdbc.update(
            "DELETE FROM stock WHERE sku = ?", sku
        );
    }

    @Test
    void omittedColumnsReceivePostgresDefaults() {
        jdbc.update(
            """
            INSERT INTO reservations(order_id, sku, quantity)
            VALUES (?, ?, ?)
            """,
            orderId, sku, 2
        );

        String status = jdbc.queryForObject(
            "SELECT status FROM reservations WHERE order_id = ?",
            String.class, orderId
        );
        UUID id = jdbc.queryForObject(
            "SELECT reservation_id FROM reservations WHERE order_id = ?",
            UUID.class, orderId
        );
        OffsetDateTime createdAt = jdbc.queryForObject(
            "SELECT created_at FROM reservations WHERE order_id = ?",
            OffsetDateTime.class, orderId
        );

        assertEquals("PENDING", status);
        assertNotNull(id);
        assertNotNull(createdAt);
    }

    @Test
    void explicitNullDoesNotUseStatusDefault() {
        assertThrows(DataIntegrityViolationException.class, () ->
            jdbc.update(
                """
                INSERT INTO reservations(
                    order_id, sku, quantity, status
                )
                VALUES (?, ?, ?, NULL)
                """,
                orderId, sku, 2
            )
        );
        assertEquals(0, countReservations());
    }

    @Test
    void quantityCheckRejectsZero() {
        assertThrows(DataIntegrityViolationException.class, () ->
            jdbc.update(
                """
                INSERT INTO reservations(order_id, sku, quantity)
                VALUES (?, ?, 0)
                """,
                orderId, sku
            )
        );
        assertEquals(0, countReservations());
    }

    @Test
    void uniqueConstraintRejectsDuplicateOrderId() {
        jdbc.update(
            """
            INSERT INTO reservations(order_id, sku, quantity)
            VALUES (?, ?, 1)
            """,
            orderId, sku
        );

        assertThrows(DataIntegrityViolationException.class, () ->
            jdbc.update(
                """
                INSERT INTO reservations(order_id, sku, quantity)
                VALUES (?, ?, 1)
                """,
                orderId, sku
            )
        );
        assertEquals(1, countReservations());
    }

    @Test
    void foreignKeyRejectsMissingSku() {
        String absentSku = "ABSENT-" + token;

        assertThrows(DataIntegrityViolationException.class, () ->
            jdbc.update(
                """
                INSERT INTO reservations(order_id, sku, quantity)
                VALUES (?, ?, 1)
                """,
                orderId, absentSku
            )
        );
        assertEquals(0, countReservations());
    }

    @Test
    void indexAndExpirationColumnExistAfterMigration() {
        Integer found = jdbc.queryForObject(
            """
            SELECT count(*)
            FROM pg_indexes
            WHERE schemaname = current_schema()
              AND tablename = 'reservations'
              AND indexname = 'idx_reservations_status_created'
            """,
            Integer.class
        );
        assertEquals(1, found);

        Integer expiryColumn = jdbc.queryForObject(
            """
            SELECT count(*)
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = 'reservations'
              AND column_name = 'expires_at'
            """,
            Integer.class
        );
        assertEquals(1, expiryColumn);
    }

    @Test
    void expiryConstraintRejectsPastExpiration() {
        assertThrows(DataIntegrityViolationException.class, () ->
            jdbc.update(
                """
                INSERT INTO reservations(
                    order_id, sku, quantity, created_at, expires_at
                )
                VALUES (?, ?, 1,
                        TIMESTAMPTZ '2026-01-02 00:00:00+00',
                        TIMESTAMPTZ '2026-01-01 00:00:00+00')
                """,
                orderId, sku
            )
        );
        assertEquals(0, countReservations());
    }

    private int countReservations() {
        return jdbc.queryForObject(
            "SELECT count(*) FROM reservations WHERE order_id = ?",
            Integer.class, orderId
        );
    }
}
~~~

### 8.4. Đọc đúng giá trị của từng assertion

| Bài test | Đường tích hợp được kiểm tra | Bằng chứng |
|---|---|---|
| **omittedColumnsReceivePostgresDefaults** | JDBC INSERT bỏ cột → PostgreSQL default | UUID, PENDING và created_at thật |
| **explicitNullDoesNotUseStatusDefault** | JDBC explicit NULL → NOT NULL | DB không có row do test tạo |
| **quantityCheckRejectsZero** | DB CHECK sau khi INSERT | SQL bị từ chối; không có reservation |
| **uniqueConstraintRejectsDuplicateOrderId** | PostgreSQL unique index/constraint | Chỉ một row sau lệnh trùng |
| **foreignKeyRejectsMissingSku** | PostgreSQL FK | Không ghi được row tham chiếu SKU vắng mặt |
| **indexAndExpirationColumnExistAfterMigration** | Flyway schema đã áp dụng | Index và cột xuất hiện trong catalog |
| **expiryConstraintRejectsPastExpiration** | CHECK mới sau V3 | expires_at sai không được ghi |

Test được thiết kế để lỗi chỉ vi phạm **một constraint cần kiểm tra**. Bài không mock database, không phụ thuộc dữ liệu từ lần chạy trước và có cleanup theo thứ tự FK.

**Quan trọng:** Test dùng **JdbcTemplate** autocommit thông thường, không đặt **@Transactional** lên class/method, nên lỗi một INSERT không làm transaction test dài bị đặt ở trạng thái aborted và những SELECT sau đó vẫn có thể chạy ở transaction kế tiếp. Nếu dự án thiết lập transaction test hoặc auto-commit khác, phải điều chỉnh boundary; trong PostgreSQL, sau một lỗi SQL bên trong cùng transaction, transaction thường ở trạng thái lỗi cho đến rollback.

**Về khả năng chạy:** Test giả định đã có Spring Boot application class, Flyway migrations, PostgreSQL driver và các dependency phù hợp. Không thể copy riêng một file test vào thư mục trống rồi chạy ngay nếu thiếu những thành phần đó.

### 8.5. Kiểm tra HTTP/service và schema là hai bằng chứng bổ sung

Một suite khác có thể gửi **POST /v1/reservations** qua MockMvc hoặc HTTP client và assert:

- Input sai quantity bị chặn ở API trước khi dùng DB khi hợp đồng yêu cầu.
- Request hợp lệ tạo đúng reservation, giảm stock và trả response theo contract.
- Duplicate orderId không tạo side effect trùng và trả HTTP status/idempotent result đã được định nghĩa.
- Sau lỗi service, database không chứa trạng thái dở dang.

Test schema bằng JdbcTemplate xác nhận constraint/default **độc lập với controller**. Test API qua service thật xác nhận Java logic, transaction/ORM và exception mapping. Cả hai cùng cần thiết cho các thay đổi schema có nguy cơ phá hợp đồng giữa nhiều thành phần.

## 9. Kiểm thử migration trên dữ liệu đang tồn tại

### 9.1. Một database trống chưa đủ để chứng minh migration an toàn

Khởi động PostgreSQL Testcontainers trống và chạy mọi script từ V1 đến mới nhất là phép thử cần thiết: nó phát hiện lỗi syntax, version, dependency giữa scripts và nhiều lỗi constraint. Nhưng production không phải database trống.

Ví dụ thực tế:

- V1 đã tồn tại từ nhiều năm trước.
- Hàng triệu reservations có **status=NULL** hoặc giá trị trạng thái lịch sử.
- Một số orderId trùng do cơ chế legacy hoặc khác nhau chỉ ở hoa/thường.
- Một bảng giữ **amount** ở dạng text với dữ liệu **'N/A'**.
- Các row cũ có **expires_at** trước **created_at** do dữ liệu nhập không hợp lệ.

Migration mới có thể **chạy tốt từ schema trống** nhưng fail khi áp lên database đang có dữ liệu legacy. Vì thế nên có **hai loại test migration**:

1. **Fresh-install test:** chạy toàn bộ migration trên một database sạch.
2. **Upgrade-path test:** tạo schema ở một version cũ được hỗ trợ, seed một tập dữ liệu cũ có chủ đích, rồi chạy các migration tiếp theo đến version hiện tại.

Với một sản phẩm có nhiều phiên bản triển khai, cũng cần làm rõ đang hỗ trợ nâng cấp từ **những mốc schema nào**. Không thể giả định một phép thử upgrade từ V(n−1) bao phủ mọi deployment nhiều năm tuổi.

### 9.2. Cấu trúc một test nâng cấp có dữ liệu

~~~mermaid
flowchart TD
    A[PostgreSQL sạch] --> B[Flyway migrate đến V_old]
    B --> C[Seed legacy fixture: hợp lệ và edge cases]
    C --> D[Chạy migration V_old+1 ... V_new]
    D --> E{Migration thành công?}
    E -->|Không| F[Thu SQL/lock/history, kiểm tra rollback]
    E -->|Có| G[Đối chiếu row count và mapping]
    G --> H[Validate constraints]
    H --> I[Chạy đường ghi/đọc app mới]
    I --> J[Test tương thích app cũ nếu vẫn được hỗ trợ]
~~~

Ví dụ đánh giá đổi **quantity INTEGER → BIGINT**:

| Fixture ở schema cũ | Kỳ vọng sau backfill | Vì sao cần |
|---|---|---|
| quantity=1 | quantity_bigint=1 | Giá trị thường |
| quantity=0 nếu legacy từng cho phép | Có quyết định nghiệp vụ trước CHECK mới | Không “lọc mất” row |
| quantity=2147483647 | quantity_bigint=2147483647 | Biên tối đa int |
| quantity=NULL nếu legacy cho phép | Xử lý rõ hoặc giữ nullable trong pha expand | Không đặt NOT NULL quá sớm |
| Row được cập nhật trong lúc backfill | Cuối cùng hai cột nhất quán | Chứng minh dual-write/đồng bộ |

Test upgrade có thể dùng **Flyway API** hoặc một bước CI điều khiển migration tới target version, seed qua JDBC, rồi migrate tiếp. Cần thiết lập database/schema riêng cho test và tránh gọi **clean** vào database dùng chung.

### 9.3. Kiểm chứng backfill bằng bất biến dữ liệu

Đừng chỉ assert “migration exit code 0”. Với dữ liệu chuyển:

~~~sql
SELECT count(*) AS missing
FROM reservations
WHERE quantity_bigint IS NULL;

SELECT count(*) AS mismatched
FROM reservations
WHERE quantity_bigint IS DISTINCT FROM quantity::bigint;
~~~

Nếu có row hợp lệ cần giữ, cả hai giá trị phải theo điều kiện nghiệp vụ (thường bằng 0 sau khi backfill hoàn tất). Đồng thời có thể kiểm tra:

- Tổng số row trước/sau không bị giảm ngoài chủ đích.
- Những khóa nghiệp vụ vẫn truy xuất được bằng cả đường cũ và mới trong thời kỳ chuyển tiếp.
- Các trường metadata/audit không bị thay đổi ngoài dự kiến.
- Constraint mới từ chối input sai và không làm mất các row cũ cần bảo tồn.
- Application mới đọc dữ liệu migrated giống như đọc dữ liệu được tạo mới.

Khi backfill chỉ được chạy theo batch, **tập dữ liệu chưa chuyển** có thể tồn tại tạm thời. Gate lúc này phải đánh giá đúng **giai đoạn rollout** thay vì yêu cầu 0 NULL ngay sau khi expand.

### 9.4. Mô phỏng migration thất bại và khả năng khôi phục

Một test có thể cố tình seed một row legacy vi phạm constraint sắp thêm, chạy migration rồi xác minh:

1. Migration **báo lỗi một cách rõ ràng**, không chuyển trạng thái “success” giả.
2. Dữ liệu gốc không bị xóa hoặc biến đổi ngoài kiểm soát.
3. Schema/history/invalid indexes được kiểm tra sau failure.
4. Có đường sửa dữ liệu hoặc roll-forward được document; rerun không làm nhân đôi side effect.

**PostgreSQL hỗ trợ transactional DDL cho nhiều lệnh**, nhưng không phải mọi migration có cùng mức rollback. Các lệnh chạy ngoài transaction (ví dụ **CREATE INDEX CONCURRENTLY**) có thể để lại đối tượng invalid hoặc trạng thái trung gian. Vì thế không coi “Flyway thất bại” là bằng chứng database tự quay về nguyên trạng trong mọi tình huống.

## 10. Rolling deployment: tương thích giữa ứng dụng và schema

### 10.1. Ma trận hai phiên bản ứng dụng

Giả sử ứng dụng **A1** vẫn ghi **quantity INTEGER**, còn **A2** hỗ trợ **quantity_bigint BIGINT**. Trong rolling deploy có thể có lúc A1 và A2 cùng chạy:

| Schema | App A1 (cũ) | App A2 (mới) | Nhận xét |
|---|---|---|---|
| Chỉ có quantity INTEGER | Hoạt động | Chỉ hoạt động nếu A2 vẫn hỗ trợ đường cũ | Đừng bật reader mới quá sớm |
| Có cả quantity và quantity_bigint nullable | Hoạt động | Có thể dual-read/write | Pha expand, nhưng phải xử lý đồng bộ |
| quantity_bigint đã backfill, hai đường ghi đồng bộ | Hoạt động | Hoạt động | Mốc phù hợp cho cutover |
| Chỉ còn quantity_bigint, cột quantity bị drop | **Có thể lỗi** | Hoạt động | Chỉ an toàn sau khi A1 rời hệ thống |

Đây không phải cam kết tương thích tự động; phải kiểm thử theo đúng app build và schema thực. Ví dụ nếu A1 dùng **INSERT INTO reservations VALUES(...)** không nêu column list, chỉ cần thêm một cột nullable cũng có thể phá INSERT do số cột thay đổi. Những writer SQL nên chỉ rõ danh sách cột và được test trong giai đoạn expand.

### 10.2. Thứ tự triển khai constraint mới

Khi thêm trạng thái **EXPIRED**, database CHECK hiện tại chỉ cho **PENDING, RESERVED, CANCELLED**:

~~~sql
-- Conceptual: thay constraint hiện có bằng phiên bản chấp nhận EXPIRED.
ALTER TABLE reservations
    DROP CONSTRAINT chk_reservations_status;

ALTER TABLE reservations
    ADD CONSTRAINT chk_reservations_status
    CHECK (
        status IN ('PENDING', 'RESERVED', 'CANCELLED', 'EXPIRED')
    );
~~~

Ứng dụng mới **không được bắt đầu ghi EXPIRED trước khi schema chấp nhận nó**. Ngược lại, nếu app cũ có logic enum không hiểu EXPIRED và vẫn đọc row mới, nó có thể thất bại khi convert sang enum Java.

Quy trình:

1. Expand DB cho phép trạng thái mới.
2. Deploy reader/writer có khả năng xử lý cả trạng thái cũ và mới (có thể phải tách hai bước để reader chạy trước writer).
3. Bật ghi trạng thái mới sau khi kiểm tra compatibility.
4. Theo dõi consumer, batch job và API khác cùng đọc trường.

**Một migration CHECK thành công không chứng minh tất cả consumer của dữ liệu mới đều tương thích.** Integration/contract test liên hệ thống vẫn cần khi có nhiều service.

### 10.3. Index không thay thế cơ chế kiểm soát backward compatibility

Tạo index mới thường là thay đổi **không ảnh hưởng cấu trúc của row**. Nó có thể tương thích hơn so với drop column, nhưng vẫn có chi phí vận hành:

- Tăng I/O, WAL và sử dụng CPU/disk khi xây.
- Có thể ảnh hưởng truy vấn ghi và query plan sau analyze.
- Có nguy cơ lock/invalid index nếu triển khai không đúng.
- Nếu index UNIQUE mới, nó còn thay đổi **tập dữ liệu được phép**, có thể làm app cũ bắt đầu gặp duplicate violations.

Do đó đừng xem mọi **CREATE INDEX** là thay đổi “chỉ performance và luôn an toàn”.

### 10.4. Điểm dừng trước destructive migration

Trước khi **DROP COLUMN**, **ALTER TYPE** không tương thích hoặc thêm **NOT NULL**, trả lời:

- Có bao nhiêu instance ứng dụng cũ đang chạy?
- Có Kafka consumer hoặc batch job dùng schema cũ không?
- Có long-running transaction hoặc background task truy cập cột cũ không?
- Migration có scan/rewrite hoặc block writes không?
- Backup/PITR và kế hoạch khôi phục đã được đánh giá chưa?
- Khi deploy thất bại, có thể rollback application mà không cần rollback database không?

**Contract phase** chỉ nên đến sau khi những dependency này được xác minh, không chỉ sau khi unit tests của một application repo xanh.

## 11. Phân biệt lỗi ở các tầng khi integration test thất bại

| Triệu chứng | Tầng có khả năng | Kiểm tra đầu tiên |
|---|---|---|
| **relation "reservations" does not exist** | Migration/schema/search_path | Flyway history, JDBC URL, current_schema() |
| **column "expires_at" does not exist** | Migration chưa chạy, mapping app mới quá sớm | Schema target và thứ tự deploy |
| **duplicate key value violates unique constraint** | PostgreSQL UNIQUE | Payload trùng, fixture, retry/concurrency, unique definition |
| **violates foreign key constraint** | PostgreSQL FK | Parent row đã commit chưa, thứ tự seed/cleanup |
| **violates check constraint** | PostgreSQL CHECK | Domain value, conversion, CHECK NULL semantics |
| **null value violates not-null constraint** | DB NOT NULL hoặc ORM gửi explicit NULL | DB DEFAULT có bị bypass không? |
| **invalid input syntax for type uuid** | PostgreSQL cast/JDBC binding | Giá trị legacy, mapping, converter |
| **numeric field overflow** | Kiểu/precision/scale DB | Miền dữ liệu mới, rounding, đơn vị |
| **cannot cast type ...** | SQL migration TYPE USING | Cần quy tắc biến đổi và kiểm tra giá trị cũ |
| **Flyway checksum mismatch** | Migration history/versioning | Có sửa script đã áp dụng không? |
| **CREATE INDEX CONCURRENTLY cannot run inside a transaction block** | Migration execution mode | Tách non-transactional migration đúng cách |
| **Slow query sau khi thêm index** | Query plan/stats/workload | EXPLAIN, ANALYZE stats, cardinality, selectivity |
| **Connection refused** | Testcontainers/DB lifecycle | Container còn chạy? Spring context cache JDBC URL nào? |
| **Timeout khi ALTER TABLE** | Lock/long transaction/rewrite | pg_stat_activity, lock wait, migration plan |
| **H2 xanh, PostgreSQL đỏ** | Dialect/type/constraint khác nhau | Dùng PostgreSQL Testcontainers cho test quan trọng |

**Đừng kết luận nguyên nhân chỉ bằng status HTTP 500.** Cần trace request tới JDBC SQLState, constraint name, migration version và trạng thái transaction. Log lỗi nên đủ phục vụ điều tra nhưng không để lộ credential hoặc dữ liệu cá nhân trong artifact CI.

### 11.1. Đọc tên constraint giúp xác định invariant

Ví dụ khi PostgreSQL báo lỗi UNIQUE:

~~~text
ERROR: duplicate key value violates unique constraint
       "uq_reservations_order"
~~~

Tên constraint có ý nghĩa, giúp phân biệt duplicate order với lỗi FK/quantity. Ở Spring JDBC/JPA, exception có thể được translate thành họ **DataAccessException**; tùy ngữ cảnh, thông tin SQLState/constraint name nằm ở nested cause.

**Không trả toàn bộ SQL exception ra HTTP response cho người dùng.** Ứng dụng nên ánh xạ các lỗi có ý nghĩa nghiệp vụ thành HTTP status/code an toàn, đồng thời giữ chi tiết đủ trong server logs/trace.

### 11.2. Failed migration và khả năng rerun

Với một migration có side effect ngoài transaction, rerun có thể gặp **relation/index already exists** hoặc dữ liệu được backfill một phần. Trước khi retry:

1. Xem trạng thái thực của database catalog và dữ liệu.
2. Xác định script đã chạy tới phần nào.
3. Đánh giá có thể rollback, drop object invalid hay phải roll-forward.
4. Kiểm tra Flyway history và checksum.
5. Chạy lại trên bản sao môi trường trước khi áp vào production.

**IF NOT EXISTS** không phải giải pháp vạn năng: nó có thể khiến migration bỏ qua một object tồn tại nhưng **định nghĩa sai**. Phải kiểm tra cấu trúc, không chỉ sự tồn tại.

## 12. Chiến lược fixture và transaction cho test migration

### 12.1. Dữ liệu Given phải làm lộ đúng lỗi

Một test UNIQUE nên tạo **hai reservation cùng order_id** nhưng các trường khác hợp lệ. Một test FK nên dùng orderId mới, quantity hợp lệ, nhưng SKU cố ý vắng mặt. Một test chuyển INTEGER sang BIGINT nên dùng cả dữ liệu biên và NULL nếu schema cũ cho phép.

~~~text
Given: stock SKU-IT-7 available=3
When:  INSERT reservation orderId=ORD-IT-7, quantity=1
Then:  row được ghi và status mặc định PENDING

Given: stock SKU-IT-7 available=3
       reservation ORD-IT-7 đã có
When:  INSERT lần 2 cùng orderId với các cột khác hợp lệ
Then:  PostgreSQL từ chối UNIQUE
       count(orderId=ORD-IT-7)=1
~~~

Đừng cố dùng một fixture chung chứa dữ liệu invalid ở nhiều cột và buộc test phân biệt exception của từng constraint; khi DB phát hiện lỗi đầu tiên khác với kỳ vọng, test sẽ khó chẩn đoán.

### 12.2. Cleanup không được phá test chạy song song

Với Testcontainers shared DB:

- Đặt prefix và UUID riêng cho SKU/orderId/test run.
- Xóa **child rows trước parent rows** theo foreign key.
- Không dùng **TRUNCATE stock CASCADE** trên DB dùng chung khi các test chạy song song.
- Dừng/hoàn tất consumer Kafka trước khi cleanup state mà consumer có thể còn ghi vào.
- Với batch backfill, tách database/schema hoặc namespace cho từng thử nghiệm.

Nếu test đang kiểm tra **unique race**, hai request phải dùng **cùng business key** có chủ đích nhưng thuộc **một scenario**; những scenario khác phải dùng key riêng.

### 12.3. Test-managed transaction và lỗi aborted transaction

Trong JUnit dùng Spring TestContext, một số test slice như **@DataJpaTest** thường tạo transaction test rồi rollback sau method. Điều này có thể hữu ích cho fixture nhanh, nhưng:

- **flush** có thể gửi SQL mà không commit.
- Truy vấn trong cùng transaction có thể thấy thay đổi chưa commit.
- Một transaction PostgreSQL bị lỗi SQL có thể không thực hiện thêm query bình thường cho đến khi rollback.
- HTTP request qua server trên RANDOM_PORT hoặc Kafka consumer có thể chạy ở transaction khác; rollback JUnit không dọn side effect của chúng.

Khi viết test để chứng minh **constraint và commit**, hãy chọn transaction boundary tường minh. Ví dụ trong mục 8 không đặt **@Transactional** trên test method, để JdbcTemplate autocommit xử lý các lệnh độc lập. Muốn kiểm tra deferred constraint tại commit, cần một test chủ động mở transaction, tạo tình huống và assert failure tại **commit** chứ không phải mặc định tại INSERT.

### 12.4. Không dọn toàn bộ schema bằng Flyway clean trên dữ liệu dùng chung

**Flyway clean** có thể xóa các objects trong schemas được quản lý, gây mất dữ liệu. Nó chỉ phù hợp khi:

- Database/schema thực sự thuộc độc quyền của một test hoặc job.
- Người vận hành đã bảo đảm không thể trỏ tới production/staging chia sẻ.
- Tính năng clean được bật có chủ đích và có guardrails.

Không khuyên dùng clean để “chữa” migration fail trên một database chung. Tốt hơn là cấp database/container/schema mới cho mỗi CI job, rồi hủy tài nguyên theo vòng đời test.

## 13. Tích hợp schema migration với API, ORM và messaging

### 13.1. JPA/Hibernate mapping phải theo kịp schema thật

Giả sử entity:

~~~java
@Entity
@Table(name = "reservations")
class Reservation {
    @Id
    @Column(name = "reservation_id")
    private UUID id;

    @Column(name = "order_id", nullable = false)
    private String orderId;

    @Column(name = "status", nullable = false)
    private String status;

    // ...
}
~~~

Khi database thêm **expires_at** nullable, entity cũ không cần đọc cột này, nên có thể tiếp tục hoạt động. Khi database đổi **order_id** từ VARCHAR sang UUID hoặc bỏ cột cũ, mapping **String orderId** và SQL cũ có thể không còn tương thích.

Vì vậy, **validation của Hibernate chỉ kiểm tra một phần**, không tự chứng minh data backfill và mọi consumer tương thích. Trong môi trường dùng JPA, có thể cân nhắc:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
spring.flyway.enabled=true
~~~

Để migration chịu trách nhiệm thay đổi schema và Hibernate kiểm tra một số mismatch của entity mapping. **Không dùng ddl-auto=update** như một công cụ quản lý migration production: nó không thay thế review các thao tác lock, backfill, constraint, index và compatibility.

### 13.2. Giá trị default giữa ORM, JDBC và API

Giả sử entity tự set:

~~~java
private String status = "PENDING";
~~~

Nếu service gửi status **PENDING** tường minh, API test qua Hibernate có thể xanh dù DB thiếu **DEFAULT 'PENDING'**. Nhưng batch job hoặc Kafka consumer dùng SQL trực tiếp bỏ qua status sẽ ghi NULL hoặc bị NOT NULL từ chối.

Vì vậy cần hai bằng chứng tách biệt:

- **Application integration:** controller/service/ORM sinh trạng thái theo nghiệp vụ đúng.
- **Schema integration:** JDBC INSERT không nêu cột nhận default đúng ở PostgreSQL.

Một phép thử không thể thay cho phép còn lại khi có nhiều đường ghi.

### 13.3. Dữ liệu được chia sẻ qua Kafka cần chuẩn hóa schema dần dần

Inventory Service có thể ghi reservation rồi phát event:

~~~json
{
  "eventId": "EVT-001",
  "orderId": "ORD-101",
  "reservationStatus": "PENDING",
  "quantity": 2
}
~~~

Khi database chuyển **order_id VARCHAR → order_uuid UUID**, event contract không nhất thiết phải thay cùng thời điểm. Có thể:

1. DB expand với order_uuid mới.
2. Service có mapping giữa legacy orderId và orderUuid.
3. Trong thời kỳ chuyển tiếp, event bổ sung trường **orderUuid** mà vẫn giữ **orderId** cho consumer cũ, nếu hợp đồng versioning cho phép.
4. Consumer mới đọc được cả dạng cũ và mới.
5. Sau khi toàn hệ thống chuyển đổi xong mới bỏ trường legacy, nếu API/event versioning cho phép.

**Không coi rename database column là rename tự động event field.** Serializer/schema registry/consumer có hợp đồng riêng. Test phải quan sát event thật và trạng thái DB phía nhận khi phạm vi bài bao gồm messaging.

### 13.4. Outbox và constraint phải có cùng transaction boundary

Với transactional outbox:

~~~text
POST /v1/reservations
    → Spring @Transactional service
         → UPDATE stock
         → INSERT reservation
         → INSERT outbox_event
    → COMMIT PostgreSQL
    → Outbox publisher đọc row và gửi Kafka
    → Consumer xử lý event, ghi inbox/dedup
~~~

Nếu thêm UNIQUE mới trên reservation hoặc đổi kiểu **order_id**, phải xác minh:

- Khi INSERT reservation bị UNIQUE/CHECK từ chối, transaction có rollback **outbox_event** không?
- Event payload có dùng schema/format đúng với consumer không?
- Publisher có đọc được outbox row với kiểu mới không?
- Retry gửi cùng eventId có bị consumer xử lý trùng không?
- Sau cutover, app cũ/consumer cũ còn nhận được event cần thiết không?

Một database migration xanh chưa chứng minh Kafka integration xanh. Nhưng migration có thể phá đường messaging bằng cách đổi cột mà publisher/consumer phụ thuộc, nên **schema testing và messaging integration cần nối được bằng bằng chứng phù hợp**.

## 14. Chạy test migration trong Gradle và CI

### 14.1. Phân tầng suite

| Tầng | Lệnh/thành phần tham khảo | Khi nào chạy | Điều được kiểm tra |
|---|---|---|---|
| Unit test | **./gradlew test** | PR feedback nhanh | Validation domain, mapper, logic không cần DB |
| Schema integration | **./gradlew integrationTest** hoặc custom suite | Mỗi PR thay schema/app quan trọng | Flyway + PostgreSQL thật, constraints/defaults/index/types |
| Upgrade migration test | CI job dùng schema version cũ + legacy fixtures | Khi thêm/bỏ/đổi cột hoặc constraint | Backfill, data preservation, compatibility |
| Service integration | @SpringBootTest + PostgreSQL container | PR/deploy gate | API → service → DB, transaction, error mapping |
| Messaging integration | Kafka + DB Testcontainers | Các flow async quan trọng | Outbox/inbox, idempotency, message contract |
| Performance/migration rehearsal | Bản sao dữ liệu an toàn, môi trường đủ đại diện | Trước migration lớn | Lock, table rewrite, index build, query plan |

**Gradle Test task và JVM Test Suite** đều có thể tổ chức một task **integrationTest**. Việc thêm custom task **không tự làm check chạy nó**; CI phải gọi task đúng hoặc cấu hình **check.dependsOn(integrationTest)** theo chính sách dự án.

### 14.2. Ví dụ pipeline khái niệm

~~~mermaid
flowchart TD
    PR[Pull request] --> U[Unit tests]
    U --> M[Schema migration từ DB trống]
    M --> C[PostgreSQL constraint/default/index tests]
    C --> Q{Thay đổi schema không tương thích?}
    Q -->|Có| L[Upgrade tests từ schema cũ + legacy rows]
    Q -->|Không| S[Service integration tests]
    L --> S
    S --> K[Messaging contract/consumer tests nếu liên quan]
    K --> G[Gate: build artifacts + reports]
~~~

Không phải mọi thay đổi cần rehearsal toàn bộ database lớn trong mỗi PR, nhưng **mỗi migration quan trọng cần ít nhất kiểm tra với database thật**, và những thay đổi nguy cơ cao như ALTER TYPE, ADD NOT NULL, UNIQUE trên dữ liệu cũ cần thêm upgrade-path test.

### 14.3. Điều kiện môi trường cho CI

- CI runner có container runtime được phép và đủ RAM/CPU/disk để chạy PostgreSQL Testcontainers.
- PostgreSQL image được pin theo version/digest phù hợp thay vì dùng **latest** không kiểm soát.
- JDBC URL, port và credential lấy **động** từ container; không hardcode port của máy developer.
- Flyway/Liquibase được chạy đúng profile; xác nhận **flyway_schema_history** và không dùng embedded database ngoài ý muốn.
- Fixtures độc lập giữa job và test classes; cleanup phù hợp FK/async consumers.
- Database/schema dùng riêng, không nối nhầm staging hoặc production.
- Build fail khi migration/test thất bại; không bật **ignoreFailures** cho gate quan trọng.
- Lưu JUnit XML, log migration, PostgreSQL logs khi lỗi, root SQLState/constraint name và test run identifier.

### 14.4. Test schema đúng không bằng test hiệu năng migration đúng

Một container với 10 rows chứng minh câu **ALTER TABLE** hợp lệ. Nó **không** cho biết:

- Một ALTER TYPE cần rewrite bảng 500 triệu rows mất bao lâu.
- CREATE INDEX CONCURRENTLY có cần bao nhiêu disk/WAL trên workload production.
- Long-running transaction có ngăn schema migration lấy lock đúng lúc không.
- Query plan sau migration có phù hợp phân bố dữ liệu thật không.

Với migration lớn, cần thêm rehearsal trên **dữ liệu mô phỏng phân bố/khối lượng đủ đại diện** hoặc bản sao dữ liệu đã khử nhạy cảm theo chính sách. Báo cáo cần ghi kích thước bảng, thời gian lock, thời gian scan/index build, version PostgreSQL và rollback/roll-forward plan.

### 14.5. Schema drift và môi trường tái lập

Trong một CI job mới, migration history phải phản ánh chính source code của commit. Nếu một developer đã sửa tay schema trên local, ứng dụng có thể chạy local nhưng fail ở CI. Cần:

1. Chạy migration trên database sạch theo cách tái lập.
2. Không trộn schema được Hibernate tự update với migration đã version hóa.
3. Dùng cấu hình test gần production cho driver/dialect/migration.
4. Xem version/description/checksum trong history.
5. Nếu có nhiều schema hoặc tenant, chạy test cho đúng schema/search_path, không mặc định dùng public.

Đối với tổ chức có nhiều service chung database, cần thêm quy trình **schema ownership** và hợp đồng migration giữa nhóm. Không một service tự drop cột được service khác dùng mà không kiểm tra phụ thuộc.

## 15. Anti-pattern và cách sửa

| Anti-pattern | Vì sao sai/rủi ro | Cách làm phù hợp |
|---|---|---|
| “Đã dùng @NotNull nên không cần DB NOT NULL” | Consumer/batch job khác có thể bypass validation Java | Constraint ở DB + validation ở HTTP |
| “Có UNIQUE thì retry tự idempotent” | Unique có thể trả lỗi thay vì kết quả cũ | Hợp đồng idempotency và xử lý concurrency |
| “Có FK là PostgreSQL tự index child” | FK không tự tạo index ở cột referencing | Tạo index khi workload cần và đánh giá chi phí |
| “Tạo mọi index để query nhanh” | Tốn storage, giảm write throughput, planner không luôn dùng | Thiết kế theo query plan và dữ liệu |
| “CREATE INDEX CONCURRENTLY là lệnh ALTER bình thường” | Không thể chạy trong transaction block | Non-transactional migration và xử lý invalid index |
| “DEFAULT sửa mọi NULL” | Explicit NULL không được thay bằng DEFAULT | Dùng NOT NULL + backfill + writer compatibility |
| “Java constructor default chứng minh DB default” | ORM có thể gửi giá trị tường minh | JDBC INSERT bỏ cột và kiểm tra row |
| “CHECK(quantity>0) tự chặn NULL” | CHECK UNKNOWN có thể được chấp nhận | Thêm NOT NULL |
| “Đổi VARCHAR sang UUID bằng cast luôn” | Dữ liệu cũ có thể không phải UUID, mapping có thể mất | Profile dữ liệu, expand/backfill/cutover |
| “ALTER TYPE không ảnh hưởng traffic” | Có thể lock, scan/rewrite, phá app cũ | Phân tích workload, migration nhiều pha |
| “V1 đã deploy có lỗi thì sửa file V1” | Checksum/history drift | Thêm migration mới và kiểm soát state |
| “Migration xanh trên DB trống là đủ” | Dữ liệu legacy có thể làm migration fail | Upgrade-path test có fixture cũ |
| “Index tồn tại nghĩa là query phải Index Scan” | Planner chọn theo cost và statistics | EXPLAIN trên workload đại diện |
| “Test database H2 chứng minh PostgreSQL driver” | Khác engine, dialect, schema semantics | PostgreSQL Testcontainers |
| “save() trả entity là SQL đã commit” | ORM có flush/commit trì hoãn | Kiểm tra transaction boundary và DB state sau commit |
| “@Transactional JUnit đảm bảo rollback server khác” | Transaction scope khác | Fixture cleanup và connection/transaction độc lập |
| “@DirtiesContext sẽ xóa dữ liệu DB” | Chỉ evict ApplicationContext | Cleanup DB/schema |
| “Flyway clean là cách reset mọi DB” | Rủi ro xóa dữ liệu ngoài test | Chỉ làm trên database/schema test độc quyền |
| “App mới xanh thì app cũ vẫn chạy” | Rolling deploy có hai phiên bản cùng schema | Compatibility matrix và contract tests |
| “Schema DB đổi thì Kafka event tự tương thích” | Event contract có versioning riêng | Messaging integration, dual-field/readers |

## 16. Bài tập thực hành

### Bài tập A — Thiết kế constraint và bộ test

Một API thanh toán lưu:

~~~text
payment_id UUID
external_request_id VARCHAR(100)
account_id UUID
amount NUMERIC(14,2)
status VARCHAR(20)
created_at TIMESTAMPTZ
~~~

Quy tắc:

- Mỗi **external_request_id** không được trùng.
- **amount > 0**.
- **account_id** phải tham chiếu account có thật.
- Status ban đầu là **PENDING**.
- created_at được database cấp khi INSERT không truyền cột đó.

Hãy:

1. Viết **CREATE TABLE** với PRIMARY KEY, UNIQUE, FK, NOT NULL, CHECK và DEFAULT phù hợp.
2. Tạo ít nhất **sáu JUnit integration cases** trên PostgreSQL Testcontainers: dữ liệu hợp lệ, duplicate key, account vắng mặt, amount=0, explicit NULL, default omitted.
3. Với từng negative case, tạo fixture mà chỉ vi phạm **một** constraint.
4. Đọc lại database sau lỗi để chứng minh không có bản ghi dở dang.
5. Giải thích vì sao cùng test đó trên mock repository không đủ chứng minh FK/UNIQUE/CHECK của PostgreSQL.

### Bài tập B — Index cho hai workload khác nhau

Workload:

~~~sql
-- Query 1: lấy 20 đơn gần nhất của một customer.
SELECT id, created_at
FROM orders
WHERE customer_id = :customerId
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Query 2: tìm những đơn đang PENDING sắp hết hạn.
SELECT id, expires_at
FROM orders
WHERE status = 'PENDING'
  AND expires_at <= :deadline
ORDER BY expires_at ASC
LIMIT 100;
~~~

Hãy đề xuất index phù hợp cho mỗi query; nếu dùng partial index cho PENDING, phân tích khi nào PostgreSQL có thể chọn hoặc không chọn index. Nêu chi phí đối với INSERT/UPDATE và cách dùng **EXPLAIN (ANALYZE, BUFFERS)** trên dữ liệu đại diện để đánh giá.

**Điểm đạt:** Không chỉ nói “thêm index vào mọi cột WHERE”; phải xét equality, range, ORDER BY, LIMIT, phân bố dữ liệu và số lượng writes.

### Bài tập C — Phân biệt default và explicit NULL

Một bảng có:

~~~sql
status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
~~~

Hãy dự đoán kết quả của:

~~~sql
INSERT INTO tasks(task_id) VALUES ('T-1');

INSERT INTO tasks(task_id, status)
VALUES ('T-2', DEFAULT);

INSERT INTO tasks(task_id, status)
VALUES ('T-3', NULL);
~~~

Giả định **tasks(task_id, status)** có schema hợp lệ và task_id là unique. Viết integration test trên PostgreSQL thật để xác nhận kết quả, rồi giải thích vì sao entity Java có field initializer **status="PENDING"** không đủ chứng minh DB DEFAULT đang tồn tại.

### Bài tập D — Chuyển amount_cents BIGINT sang NUMERIC

Ứng dụng cũ lưu **amount_cents BIGINT**, ứng dụng mới muốn **amount NUMERIC(14,2)**. Trong bảng đã có:

~~~text
payment A: amount_cents = 125
payment B: amount_cents = 1
payment C: amount_cents = 0
payment D: amount_cents = very large legacy value
~~~

Hãy:

1. Định nghĩa quy tắc conversion (1/100) và phạm vi hợp lệ.
2. Thiết kế expand/backfill/verify/contract, có dual-write trong rolling deploy.
3. Chọn fixture biên để kiểm tra precision/scale và overflow.
4. Đề xuất SQL đối chiếu sau backfill và kiểm tra row count.
5. Giải thích vì sao chỉ **ALTER TYPE USING amount_cents::numeric** là sai về đơn vị.

### Bài tập E — Chuyển orderId text sang UUID

Một bảng chứa order_id:

~~~text
ORD-001
ORD-002
5a421333-9789-4a16-9a98-c9d7e0b9778c
ORD-003
~~~

Ứng dụng mới cần **order_uuid UUID** để join với Order Service, nơi có một bảng mapping chính thức giữa mã legacy và UUID.

Thiết kế:

- Expand thêm cột order_uuid nullable.
- Backfill từ mapping chính thức; báo cáo row không match.
- Dual-write và kiểm tra không còn writer cũ tạo row thiếu order_uuid.
- Validate mapping uniqueness và tính nhất quán.
- Cutover readers, rồi contract khi đủ điều kiện.

**Câu hỏi:** Vì sao random UUID cho các row thiếu mapping làm hỏng dữ liệu nghiệp vụ dù database vẫn chấp nhận UUID?

### Bài tập F — Điều tra CI migration fail

Một CI job có ba lỗi khác nhau:

1. **relation does not exist** khi chạy JPA repository tests.
2. **CREATE INDEX CONCURRENTLY cannot run inside a transaction block**.
3. **duplicate key value violates unique constraint** sau khi thêm UNIQUE trên bảng legacy.

Hãy trình bày cách chẩn đoán riêng:

- (1) datasource/schema/Flyway profile/history và migration order.
- (2) execution mode của migration, PostgreSQL constraints và xử lý invalid index khi build thất bại.
- (3) preflight kiểm tra dữ liệu trùng, cleanup/backfill theo quy tắc nghiệp vụ trước khi thêm unique, rồi kiểm chứng retry.

Không xử lý cả ba bằng **@DirtiesContext** hoặc sửa file migration cũ đã áp dụng.

### Bài tập G — Kết nối migration với Kafka và rollback

Inventory Service ghi **reservation** và **outbox_event** trong một transaction; publisher gửi event lên Kafka. Migration đổi cột **order_id** sang **order_uuid**.

Hãy vẽ luồng Given–When–Then cho:

- Request giữ hàng hợp lệ: DB lưu reservation/outbox đúng, Kafka nhận event.
- Request có orderId trùng gây constraint: không có outbox mới và không trừ stock lần hai.
- Consumer cũ chỉ đọc orderId text: vẫn hoạt động trong giai đoạn dual-field, hoặc có version contract rõ.
- Retry message: không ghi trùng reservation/inbox.

Nêu trường hợp nào cần PostgreSQL Testcontainers, trường hợp nào cần Kafka broker thật và vì sao test chỉ assert response HTTP là chưa đủ.

## 17. Checklist review schema migration và integration test

- [ ] Phân biệt rõ **constraint**, **index**, **default** và **type conversion** theo trách nhiệm.
- [ ] PK/UNIQUE, FK, NOT NULL, CHECK phản ánh đúng invariant, bao gồm semantics NULL và khoảng trắng.
- [ ] Viết các negative scenarios vi phạm từng constraint riêng biệt.
- [ ] Kiểm tra UNIQUE trong concurrency khi business key có thể được tạo từ nhiều requests/consumers.
- [ ] Với FK, đã đánh giá index ở phía child theo workload, không mặc định FK tự tạo index.
- [ ] Index được chọn theo WHERE/JOIN/ORDER BY và đo trên dữ liệu đủ đại diện.
- [ ] Không viết test bắt buộc planner luôn dùng Index Scan trên tập vài rows.
- [ ] Partial index có predicate đúng phạm vi, không thay thế unique toàn bảng nếu contract yêu cầu.
- [ ] CREATE INDEX CONCURRENTLY chạy ngoài transaction và có kế hoạch xử lý invalid index.
- [ ] DEFAULT được kiểm chứng bằng INSERT **bỏ cột** hoặc dùng SQL DEFAULT, không chỉ qua JPA initializer.
- [ ] Explicit NULL, blank text và omitted field được hiểu và test khác nhau.
- [ ] Các thời điểm created_at/TIMESTAMPTZ có semantics timezone và now() rõ ràng.
- [ ] Dữ liệu legacy đã được profile trước ALTER TYPE/NOT NULL/UNIQUE.
- [ ] Chuyển INTEGER/BIGINT, amount cents/NUMERIC, VARCHAR/UUID hoặc TIMESTAMP/TIMESTAMPTZ giữ đúng ý nghĩa.
- [ ] Không mất leading zeros, timezone hoặc canonical mapping trong backfill.
- [ ] Migration destructive có kế hoạch **expand/backfill/verify/cutover/contract** và compatibility matrix app cũ/mới.
- [ ] Có test **fresh installation** và **upgrade path** với legacy fixtures cho thay đổi nguy cơ cao.
- [ ] Migrations có version/checksum nhất quán; không tự sửa script đã triển khai hoặc Flyway history.
- [ ] Flyway/Liquibase chạy thật trên PostgreSQL Testcontainers với driver/major version phù hợp.
- [ ] Spring ORM mapping/schema được kiểm tra; không dựa vào tự động ddl-auto=update.
- [ ] JUnit test kiểm chứng SQL state sau transaction, không nhầm flush với commit hoặc first-level cache.
- [ ] Test-managed transaction rollback không được dùng để suy diễn side effects ở HTTP server/consumer khác.
- [ ] Fixture có ID riêng, cleanup đúng FK và không xóa dữ liệu job khác.
- [ ] Spring TestContext cache và PostgreSQL container lifecycle tương thích, tránh datasource trỏ vào container đã stop.
- [ ] Nếu có outbox/Kafka, đã kiểm tra tương thích payload, transaction boundary, idempotency và trạng thái phía nhận.
- [ ] CI có container runtime, Gradle/JUnit suite đúng, log migration/JUnit reports và gate thất bại khi constraint bị vi phạm.
- [ ] Với migration dữ liệu lớn, đã rehearsal lock/index build/table rewrite và có kế hoạch khôi phục phù hợp.
- [ ] Kết luận test ghi đúng **phạm vi bằng chứng**, không coi migration thành công trên DB trống là bảo đảm an toàn cho mọi production data.

**Ghi nhớ:** **Constraint** xác định trạng thái dữ liệu được phép, **index** hỗ trợ truy xuất theo workload, **default value** quy định giá trị khi cột bị bỏ qua trong INSERT, còn **chuyển đổi kiểu** thay đổi cách hệ thống biểu diễn và diễn giải dữ liệu. Một migration an toàn phải giữ được cả **dữ liệu lịch sử**, **tương thích giữa các phiên bản ứng dụng** và **hành vi thật của PostgreSQL**. Hãy kiểm chứng bằng **JUnit, Spring TestContext và Testcontainers**, đọc lại trạng thái database sau các tình huống thành công/thất bại, và tổ chức fixture cùng CI đủ cô lập để bất kỳ sai lệch nào cũng có bằng chứng rõ ràng.
