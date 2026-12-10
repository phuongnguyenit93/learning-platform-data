# Đối chiếu ràng buộc cơ sở dữ liệu với kiểm tra chất lượng bên ngoài

> **Chương:** Toàn vẹn liên kết  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Phân biệt khả năng **ngăn lỗi ngay lúc ghi** bằng ràng buộc cơ sở dữ liệu với khả năng **quan sát, đối soát và chứng minh chất lượng** của bộ kiểm tra ngoài database. Người học thực hành so sánh `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, `CHECK` với SQL/Java data-quality checks; xử lý liên kết xuyên nguồn, dữ liệu đến muộn, quy tắc theo thời gian, chỉ số và giám sát pipeline.

## 1. Một bảng có đầy đủ khóa ngoại vẫn có thể có vấn đề chất lượng

Giả sử database vận hành bán hàng có hai bảng `orders` và `order_lines`. Database đặt `FOREIGN KEY` để không cho một dòng hàng trỏ tới đơn không tồn tại tại thời điểm giao dịch ghi. Đây là một biện pháp mạnh để **ngăn bản ghi mồ côi trong cùng cơ sở dữ liệu**.

Nhưng nhóm phân tích nhận dữ liệu qua CDC, batch và các dịch vụ độc lập:

- Đơn hàng `O101` đã có dòng hàng hợp lệ ở database nguồn, nhưng job nạp `orders` tới kho phân tích **chậm hơn** job nạp `order_lines`. Tại kho, dòng hàng tạm thời không tìm thấy đơn cha.
- Đơn `O102` tồn tại và mọi dòng hàng đều trỏ tới nó, nhưng đơn đã chuyển `CONFIRMED` mà **không có dòng hàng nào**. FK từ dòng hàng lên đơn không thể phát hiện điều này.
- Đơn `O103` trỏ tới khách `C09` có trong bảng khách hàng nhưng khách đã **hết hiệu lực tại ngày giao dịch**. Sự tồn tại của ID không chứng minh đúng quan hệ theo thời điểm.
- Toàn bộ bảng `payments` của một cửa hàng không được ingest trong một giờ. Không có row để vi phạm constraint; một dashboard chỉ kiểm các dòng đã nhận có thể báo 0 lỗi.

Các tình huống trên cho thấy:

> **Database constraint** thường giữ một bất biến ngay trong phạm vi dữ liệu và giao dịch mà database kiểm soát. **Kiểm tra chất lượng bên ngoài** giúp xác minh sự phù hợp với hợp đồng dữ liệu, nguồn độc lập, kỳ nghiệp vụ và điều kiện phục vụ người dùng.

Hai cơ chế **bổ sung nhau**, không phải hai tên gọi cho cùng một phép kiểm. Không nên bỏ FK chỉ vì đã có job data quality; cũng không nên dừng đo chất lượng chỉ vì migration tạo constraint thành công.

## 2. Hai lớp kiểm soát trả lời hai câu hỏi khác nhau

| Tiêu chí | Ràng buộc bên trong database | Kiểm tra chất lượng bên ngoài |
| --- | --- | --- |
| **Câu hỏi chính** | Thao tác này có được phép làm thay đổi trạng thái bảng không? | Dữ liệu đã nhận/xuất bản có đáp ứng kỳ vọng và có đủ bằng chứng không? |
| **Thời điểm** | Thường khi `INSERT/UPDATE/DELETE` hoặc khi transaction hoàn tất. | Theo batch, lịch, sự kiện, watermark, khi publish hoặc khi đối soát. |
| **Phạm vi nhìn thấy** | Những bảng, khóa, transaction và phiên bản nằm trong phạm vi database. | Có thể kết hợp nhiều DB, kho dữ liệu, API, manifest, event stream, chứng từ. |
| **Tác động** | Thường **chặn** thay đổi vi phạm constraint đang hiệu lực. | Ghi `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`, cảnh báo, cách ly, yêu cầu sửa hoặc chặn publish theo chính sách. |
| **Bằng chứng** | Lỗi constraint, schema/catalog, trạng thái transaction. | `run_id`, rule version, snapshot, khóa, reference readiness, số lượng kỳ vọng, kết quả đối soát. |
| **Điểm mạnh** | Thực thi gần dữ liệu, đồng bộ với transaction; ngăn nhiều lỗi trước khi được lưu. | Mở rộng sang ngữ nghĩa nghiệp vụ, lịch sử, độ đầy đủ nguồn, thời hạn và nhiều hệ thống. |
| **Giới hạn điển hình** | Không nhìn thấy nguồn ngoài DB; FK không buộc cha phải có con; không tự đo freshness hay accuracy. | Có thể chạy sau khi lỗi đã xảy ra, phụ thuộc độ mới của nguồn tham chiếu; kết quả có thể thay đổi khi dữ liệu đến muộn. |

**Không đồng nhất “data-quality test thành công” với “constraint đã được thực thi”.** Một phép kiểm chạy hằng đêm có thể phát hiện vấn đề nhưng không ngăn được lỗi xuất hiện giữa hai lần chạy. Ngược lại, một constraint chặn thao tác ghi sai nhưng không biết bản ghi nào **đáng lẽ** phải đến mà chưa từng tới database.

### 2.1. Hai ý nghĩa của “toàn vẹn liên kết”

1. **Tồn tại quan hệ vật lý:** con có khóa ngoại trỏ tới khóa cha được lưu trong cùng database, ở thời điểm kiểm.
2. **Quan hệ nghiệp vụ hợp lệ:** con trỏ đúng **tenant, nguồn, bản ghi, phiên bản, khoảng hiệu lực và trạng thái được phép**, với nguồn tham chiếu đã đủ đến kỳ cần xét.

Một `FOREIGN KEY` là cách rất tốt để bảo vệ (1). Để đánh giá (2), cần nhiều kiểm tra khác; đôi khi có thể biểu diễn thêm bằng cấu trúc bảng/constraint, đôi khi phải dùng logic đối soát ngoài database.

## 3. Những constraint phổ biến và điều chúng thực sự bảo đảm

| Constraint/cơ chế | Điều được bảo vệ | Điều **không tự bảo đảm** |
| --- | --- | --- |
| `NOT NULL` | Một cột không thể lưu SQL `NULL`. | Chuỗi `''`, chỉ có khoảng trắng, `'UNKNOWN'` có đúng nghiệp vụ không. |
| `PRIMARY KEY` | Khóa chính **duy nhất** và không `NULL` trong bảng. | Khóa có đúng grain thực tế hay bản ghi từ upstream có bị mất không. |
| `UNIQUE` | Không cho các khóa **trùng theo quy tắc unique của DB**. | Mọi thành phần có giá trị; duplicate theo ngữ nghĩa sau chuẩn hóa hoặc ngoài phạm vi DB. |
| `FOREIGN KEY` | Khi kiểm thành công, khóa con không được tham chiếu tới khóa cha không tồn tại trong DB. | Cha còn hiệu lực, cùng ngữ nghĩa thời gian, cha phải có con, liên kết xuyên hệ thống. |
| `CHECK` | Biểu thức kiểm không được trả `FALSE` cho row. | Sự thật nghiệp vụ ngoài row; trong PostgreSQL `UNKNOWN/NULL` **không làm CHECK thất bại**. |
| **Unique/partial index** | Có thể thực thi duy nhất cho phạm vi/index predicate được đặt. | Hợp đồng quan hệ khác phạm vi index; một partial unique index không tự trở thành FK target phù hợp. |
| **Transaction/locking** | Nhất quán thao tác nhiều bảng trong giao dịch được thiết kế. | Thứ tự event từ hệ ngoài, mất batch, đối soát kỳ đã đóng. |

Ở PostgreSQL, `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` và `CHECK` được biểu diễn bằng các cấu trúc có thể kiểm tra qua catalog. Nhưng **sự hiện diện của định nghĩa constraint** không tự chứng minh lịch sử dữ liệu và tất cả môi trường đều đã được xác minh. Cần xét trạng thái validation, dữ liệu cũ, kiến trúc nạp và môi trường thực sự dùng constraint.

### 3.1. `CHECK` với logic ba giá trị

Xét:

```sql
CREATE TABLE dq_amount_example (
    total_amount_minor bigint
        CHECK (total_amount_minor >= 0)
);
```

Trong PostgreSQL, `CHECK` không từ chối `NULL`: khi `total_amount_minor IS NULL`, biểu thức `total_amount_minor >= 0` trả `UNKNOWN`, không phải `FALSE`.

Nếu hợp đồng bắt buộc phải có tổng tiền:

```sql
CREATE TABLE dq_amount_required (
    total_amount_minor bigint NOT NULL
        CHECK (total_amount_minor >= 0)
);
```

Hai yêu cầu **completeness** và **range validity** nên được nhận biết riêng trong kết quả data quality, dù có thể cùng được enforce trong một schema.

### 3.2. `UNIQUE` và giá trị `NULL`

Theo ngữ nghĩa mặc định thường gặp trong PostgreSQL, các giá trị `NULL` không được xem là bằng nhau khi kiểm unique; vì vậy một unique constraint trên cột nullable có thể không chặn nhiều dòng `NULL`. PostgreSQL phiên bản mới còn có cú pháp `NULLS NOT DISTINCT` để chọn ngữ nghĩa khác, nhưng không nên giả định phiên bản hay chính sách của mọi môi trường giống nhau.

Với business key bắt buộc, hãy đặt **`NOT NULL` cho những thành phần cần thiết** và một khóa duy nhất đúng phạm vi. Với khóa ghép, thêm `tenant_id` hoặc `source_system` nếu `order_id` chỉ duy nhất trong từng nguồn.

### 3.3. `FOREIGN KEY` không thay thế rule chiều ngược

Nếu một dòng hàng phải thuộc một đơn đã tồn tại, FK con → cha phù hợp. Nhưng nếu **mỗi đơn `CONFIRMED` phải có ít nhất một dòng hàng**, chỉ có FK ở `order_lines` không chặn việc tạo một đơn `CONFIRMED` với 0 dòng hàng. Đây là ràng buộc cha → con **có điều kiện**, cần cơ chế quy trình/transaction hoặc data-quality check riêng.

## 4. PostgreSQL: xây hai bảng có constraint rõ ràng

Đoạn SQL sau dùng một schema học tập tên `dq_demo`; chỉ chạy trong môi trường thử nghiệm khi được phép tạo schema và bảng. Các bảng giả định một dòng cho mỗi đơn, một dòng cho mỗi dòng hàng, trong cùng tenant và nguồn.

```sql
CREATE SCHEMA IF NOT EXISTS dq_demo;

CREATE TABLE dq_demo.orders (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    order_id text NOT NULL,
    order_status text NOT NULL,
    total_amount_minor bigint NOT NULL,
    CONSTRAINT pk_orders
        PRIMARY KEY (tenant_id, source_system, order_id),
    CONSTRAINT ck_order_status
        CHECK (
            order_status IN (
                'DRAFT', 'CONFIRMED', 'PAID', 'SHIPPED', 'CANCELLED'
            )
        ),
    CONSTRAINT ck_order_amount
        CHECK (total_amount_minor >= 0)
);

CREATE TABLE dq_demo.order_lines (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    line_id text NOT NULL,
    order_id text NOT NULL,
    quantity integer NOT NULL,
    unit_amount_minor bigint NOT NULL,
    CONSTRAINT pk_order_lines
        PRIMARY KEY (tenant_id, source_system, line_id),
    CONSTRAINT ck_line_quantity
        CHECK (quantity > 0),
    CONSTRAINT ck_unit_amount
        CHECK (unit_amount_minor >= 0),
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY (tenant_id, source_system, order_id)
        REFERENCES dq_demo.orders (tenant_id, source_system, order_id)
        DEFERRABLE INITIALLY IMMEDIATE
);
```

**Điều được DB bảo vệ trong ví dụ:**

- Không có hai đơn cùng `tenant_id + source_system + order_id`.
- Mỗi dòng hàng có `tenant_id`, `source_system`, `order_id` và `line_id` không `NULL`.
- Dòng hàng không được trỏ tới đơn của tenant/nguồn khác, hoặc khóa đơn không tồn tại, ở thời điểm FK được kiểm.
- Số lượng dòng hàng dương; đơn có tổng tiền không âm; mã trạng thái trong tập minh họa.

**Điều chưa được chứng minh:** một đơn `PAID` có thật sự đã thu tiền, tổng tiền dòng hàng khớp tổng tiền đơn sau thuế/khuyến mại, một đơn `CONFIRMED` đã có ít nhất một dòng hàng, nguồn bên ngoài đã gửi đủ đơn, hoặc dữ liệu đến đúng SLA.

### 4.1. Chạy thử một giao dịch thành công

```sql
BEGIN;

INSERT INTO dq_demo.orders (
    tenant_id, source_system, order_id, order_status, total_amount_minor
) VALUES (
    'T1', 'WEB_A', 'O100', 'CONFIRMED', 250000
);

INSERT INTO dq_demo.order_lines (
    tenant_id, source_system, line_id, order_id, quantity,
    unit_amount_minor
) VALUES (
    'T1', 'WEB_A', 'L001', 'O100', 2, 125000
);

COMMIT;
```

Các dòng tương ứng qua được các constraint đã nêu. Tuy nhiên, database **chưa kiểm** công thức tính tổng có giảm giá, thuế hoặc phí. Nếu hệ thống cần đối soát tổng đơn với từng dòng hàng, phải xây chính sách riêng.

### 4.2. Một thao tác bị FK chặn

```sql
-- Minh họa thao tác bị từ chối nếu O999 chưa tồn tại.
INSERT INTO dq_demo.order_lines (
    tenant_id, source_system, line_id, order_id, quantity,
    unit_amount_minor
) VALUES (
    'T1', 'WEB_A', 'L999', 'O999', 1, 100000
);
```

Trong mặc định `INITIALLY IMMEDIATE`, FK được kiểm ngay ở thao tác theo ngữ nghĩa constraint hiện tại; lệnh này không thể thêm dòng con thiếu cha vào bảng chính thức. **Không phải vì thế mà hệ thống biết O999 là đơn sai:** nguồn parent có thể tới sau. Để nhận dữ liệu bất đồng bộ, dùng raw/staging và đối soát, không nhất thiết cho phép nạp trực tiếp con vào bảng có FK rồi bỏ qua lỗi.

### 4.3. `DEFERRABLE` không có nghĩa hoãn vô hạn

Với FK đã khai báo `DEFERRABLE`, có thể trì hoãn kiểm đến khi hoàn tất **cùng transaction**:

```sql
BEGIN;
SET CONSTRAINTS fk_order_lines_order DEFERRED;

INSERT INTO dq_demo.order_lines (
    tenant_id, source_system, line_id, order_id, quantity,
    unit_amount_minor
) VALUES (
    'T1', 'WEB_A', 'L002', 'O200', 1, 50000
);

INSERT INTO dq_demo.orders (
    tenant_id, source_system, order_id, order_status, total_amount_minor
) VALUES (
    'T1', 'WEB_A', 'O200', 'CONFIRMED', 50000
);

COMMIT;
```

Khái niệm chính: **parent và child có thể được đưa vào trong cùng một transaction** trước khi constraint bị kiểm cuối transaction. Nếu parent chỉ đến ở transaction khác vài phút sau, việc `DEFERRED` không giải quyết được. Cần staging và quy trình retry/reconcile. Ví dụ giả định các khóa `L002`, `O200` chưa có trong dữ liệu thử nghiệm.

## 5. Kiểm tra constraint có thực sự đang bảo vệ dữ liệu không?

Đọc một bản migration không đủ để khẳng định constraint đang có trong database production đúng schema. Trong PostgreSQL, có thể kiểm metadata:

```sql
SELECT
    ns.nspname AS schema_name,
    cls.relname AS table_name,
    con.conname AS constraint_name,
    con.contype AS constraint_type,
    con.convalidated AS is_validated,
    con.condeferrable AS is_deferrable,
    con.condeferred AS initially_deferred,
    pg_get_constraintdef(con.oid) AS definition
FROM pg_constraint AS con
JOIN pg_class AS cls
  ON cls.oid = con.conrelid
JOIN pg_namespace AS ns
  ON ns.oid = cls.relnamespace
WHERE ns.nspname = 'dq_demo'
ORDER BY cls.relname, con.conname;
```

Các ký hiệu `contype` thường gặp gồm `p` (primary key), `u` (unique), `f` (foreign key) và `c` (check). `convalidated` giúp biết constraint thuộc diện có thể kiểm tra dữ liệu lịch sử đã được xác nhận hay chưa. Cần hiểu đúng trạng thái của từng loại constraint.

### 5.1. Constraint `NOT VALID` và dữ liệu lịch sử

Khi bổ sung FK cho một bảng lớn đã có dữ liệu, có thể triển khai theo lộ trình:

```sql
-- Ví dụ hình thức; cần kiểm schema thực tế trước khi chạy.
ALTER TABLE dq_demo.order_lines
ADD CONSTRAINT fk_order_lines_order_new
FOREIGN KEY (tenant_id, source_system, order_id)
REFERENCES dq_demo.orders (tenant_id, source_system, order_id)
NOT VALID;

-- Sau khi đối soát và sửa bản ghi cũ:
ALTER TABLE dq_demo.order_lines
VALIDATE CONSTRAINT fk_order_lines_order_new;
```

**Không chạy ví dụ này nguyên xi sau mục 4** khi FK tương đương đã tồn tại, trừ khi đang thử nghiệm riêng với một bảng/constraint khác. Ý nghĩa cần nắm: ở PostgreSQL, FK hoặc `CHECK` được thêm bằng `NOT VALID` thường **được enforce cho các thao tác mới**, nhưng **dữ liệu đã tồn tại trước đó chưa được quét xác nhận**. Chỉ sau bước `VALIDATE CONSTRAINT` thành công mới có bằng chứng kiểm lịch sử theo constraint đó.

`NOT VALID` **không phải tùy chọn chung cho mọi loại constraint** như `PRIMARY KEY` hoặc `UNIQUE`. Một unique index đã tạo thất bại hoặc chưa được áp vào mọi partition cũng cần được kiểm độc lập theo môi trường/phiên bản.

### 5.2. Tạo constraint nhưng bỏ sót bảng/staging khác

Pipeline có thể có:

```text
source DB (FK enforced)
    -> CDC / Kafka
    -> raw object storage (không FK)
    -> staging database (không FK)
    -> curated warehouse / mart (quy tắc riêng)
```

FK ở source DB **không tự áp dụng sang raw/staging/warehouse**. Lỗi CDC, ánh xạ khóa, lọc mềm/xóa, phân vùng nạp thiếu hoặc join sai có thể làm warehouse có orphan dù source DB được bảo vệ.

Ngoài ra, một số warehouse hoặc hệ thống phân tích có thể **cho phép khai báo constraint như metadata nhưng không enforce đầy đủ**. Phải xác minh **hành vi thực tế của engine và phiên bản**; không suy từ câu DDL có chữ `FOREIGN KEY` rằng mọi thao tác vi phạm đều bị chặn.

## 6. Khi nào cần kiểm tra chất lượng bên ngoài?

| Nhu cầu | DB constraint phù hợp? | Kiểm tra ngoài DB bổ sung gì? |
| --- | --- | --- |
| Dòng hàng trỏ đến đơn cùng database | **Rất phù hợp với FK**. | Kiểm snapshot/CDC khác DB, readiness, dữ liệu lịch sử và báo cáo vi phạm. |
| ID không `NULL`, khóa không lặp | `NOT NULL`, `PRIMARY KEY`, `UNIQUE`. | Phát hiện `''`/placeholder, sai business key scope, trùng qua nguồn hoặc quan hệ entity resolution. |
| Số tiền không âm | `CHECK`. | Kiểm nguồn tiền, đơn vị, công thức, độ chính xác và sự khác biệt theo loại giao dịch. |
| Mỗi đơn `CONFIRMED` có ít nhất một dòng hàng | FK con → cha **chưa đủ**. | Rule tồn tại con có điều kiện và bằng chứng bảng dòng hàng đã chốt. |
| Khách hàng tồn tại tại ngày giao dịch | FK tới ID hiện hành **chưa đủ**. | Temporal lookup theo `valid_from/valid_to`, xóa mềm và phiên bản. |
| Dữ liệu từ API khác phải có liên kết | FK cùng DB thường **không áp dụng trực tiếp**. | Snapshot tham chiếu, mapping nguồn, watermark, đối soát bất đồng bộ. |
| 1.000 sự kiện nguồn đã gửi đủ vào kho | FK không thể biết sự kiện chưa đến. | Manifest, event ID/offset, completeness cấp batch và timeliness. |
| Tất cả cập nhật xuất bản trước SLA | Không phải nhiệm vụ của FK. | Theo dõi event/ingest/publish time, watermark, deadline theo nhóm. |
| Bảng không có orphan theo kiểm sau nạp | FK có thể đã ngăn một lớp lỗi. | Kiểm trên dữ liệu persisted, các ngoại lệ hợp lệ, nhóm chưa đủ bằng chứng và thời gian xử lý. |

**Quy tắc lựa chọn:** Dùng constraint cho bất biến **có thể diễn đạt đúng và enforce đồng bộ trong cùng DB**. Dùng external DQ cho **chứng cứ/phạm vi không có trong transaction**, đánh giá nhiều chiều, giám sát lịch sử và đo coverage. Tránh chuyển mọi ràng buộc có thể enforce sang job chạy trễ nếu không có lý do kiến trúc.

### 6.1. Không phải mọi quan hệ “không tìm thấy” đều là orphan chắc chắn

Giả sử `order_lines` cập nhật trước `orders` 30 giây trong một hệ thống bất đồng bộ. Tại giây thứ 10, anti-join không tìm thấy cha; đó là **ứng viên** orphan, không phải chứng cứ chắc chắn.

Ngoài database, cần:

1. Xác định đúng `tenant_id`, `source_system`, khóa và `as_of`.
2. Ghi `reference_version` hoặc snapshot cha được dùng.
3. Xác thực `reference_complete` từ manifest/CDC watermark đúng nguồn và kỳ.
4. Cân nhắc `deadline_at`, grace period và các ngoại lệ có văn bản.
5. Khi chưa đủ bằng chứng: `INSUFFICIENT_DATA` cùng `recheck_at`.
6. Khi nguồn đã đủ dữ liệu mà cha vẫn không tồn tại: `FAIL` và tìm nguyên nhân.

Ngược lại, nếu bản ghi cha **đã được xác minh có thật** trong một nguồn đáng tin, có thể kết luận `PASS` cho phép kiểm tồn tại theo phạm vi đó, dù các phép kiểm đầy đủ toàn nguồn khác chưa hoàn tất. Chính sách phải ghi rõ **độ tin cậy của evidence cấp bản ghi và cấp nguồn**.

## 7. Phân biệt kiểm bên trong transaction và kiểm sau chốt dữ liệu

### 7.1. Bảo vệ thao tác mới

Constraint chạy gần dữ liệu, thường cùng transaction ghi. Nếu một lệnh insert child vi phạm FK tại thời điểm kiểm, database từ chối lệnh hoặc transaction. Đây là **ngăn ngừa trực tiếp**, có tính atomic trong phạm vi database.

Ngoài ra, nên kiểm API/Java trước để trả lỗi nghiệp vụ dễ hiểu, nhưng **kiểm ở ứng dụng không thay thế constraint**: giữa `SELECT parent` và `INSERT child`, một transaction khác có thể thay đổi dữ liệu; hoặc có một đường ghi khác bỏ qua ứng dụng đó.

### 7.2. Xác minh dữ liệu đã tồn tại

External DQ kiểm được dữ liệu tồn tại tại một `run_id + dataset_version` cụ thể. Nó hữu ích để tìm:

- Lỗi lịch sử trước khi FK được áp hoặc trước `VALIDATE CONSTRAINT`.
- Lỗi trong warehouse/raw/staging không có constraint.
- Những liên kết lệch do CDC/ETL mapping, điều kiện JOIN hoặc xóa mềm.
- Quan hệ **cha phải có con**, số tiền đối soát hoặc version theo thời gian.
- Thiếu cả partition/tenant và dữ liệu đến muộn.

Nhưng external DQ **không tự bảo vệ mọi transaction tương lai**. Nếu rule chạy mỗi giờ, một bản ghi sai có thể được ghi sau lần kiểm gần nhất; muốn chặn publish thì cần cơ chế gating trong pipeline và chính sách xử lý lỗi.

### 7.3. Chụp đúng snapshot và thời điểm (*as-of*)

Một anti-join giữa bảng child của 09:00 và parent của 08:00 có thể báo lỗi mà 09:00 đã có cha. Một join child 09:00 với parent 10:00 lại có thể che lỗi đã tồn tại tại thời điểm publish 09:00.

Đối soát phải có **cùng kỳ/snapshot**, hoặc định nghĩa rõ khoảng chấp nhận độ trễ. Lưu `evaluated_at`, `dataset_version`, `reference_version`, watermark, transaction/snapshot ID khi phù hợp.

Đặc biệt, `MAX(updated_at)` của bảng cha **không chứng minh đã có đủ tất cả khóa** trong kỳ. Một bản ghi mới từ tenant A không chứng nhận tenant B đã đồng bộ.

## 8. Thiết kế rule ngoài DB trước khi thực thi

Một data-quality rule không nên chỉ ghi “check FK”. Cần đặc tả:

| Thuộc tính | Mục đích | Ví dụ |
| --- | --- | --- |
| `rule_id`, `rule_version` | Định danh và tái lập kết quả | `ORDER_LINE_PARENT_EXISTS`, `2.0`. |
| `dataset`, `grain` | Một dòng đại diện điều gì | Một dòng `stg_order_lines` là một line trong batch. |
| `key_fields` | Khóa liên kết đúng phạm vi | `tenant_id, source_system, order_id`. |
| `reference_dataset` | Nguồn cha được duyệt | `verified_orders_snapshot`. |
| `reference_version` | Snapshot/phiên bản cha | `orders-20261210-1400`. |
| `applicability` | Quan hệ bắt buộc hay tùy chọn, theo trạng thái nào | Line bắt buộc có order; coupon optional. |
| `readiness_contract` | Bằng chứng parent đủ ở kỳ nào | Manifest + CDC watermark theo tenant/source. |
| `deadline_at` | Hạn đối soát/cho phép chờ | Theo SLA đã được owner phê duyệt. |
| `outcome_policy` | Khi nào PASS/FAIL/U/N/A | Không tìm thấy cha khi ready → `FAIL`. |
| `severity`, `owner`, `action` | Phản ứng theo ảnh hưởng | Quarantine line/alert data producer. |

Ví dụ cấu hình **minh họa**:

```yaml
rule_id: ORDER_LINE_PARENT_EXISTS
rule_version: "2.0"
dataset: sales.stg_order_lines
reference_dataset: sales.verified_orders_snapshot
grain: one_order_line
child_key: [tenant_id, source_system, order_id]
parent_key: [tenant_id, source_system, order_id]
required: true
reference_policy:
  use_verified_snapshot: true
  readiness_scope: tenant_source_and_period
outcomes:
  missing_reference_key: INSUFFICIENT_DATA
  reference_not_ready: INSUFFICIENT_DATA
  matching_parent: PASS
  unmatched_after_ready: FAIL
owner: sales-data-platform
```

`missing_reference_key = INSUFFICIENT_DATA` ở đây là **kết quả rule lookup cha**. Rule `ORDER_LINE_ORDER_ID_REQUIRED` độc lập sẽ `FAIL` nếu khóa bắt buộc thiếu. Giữ hai rule giúp phân biệt nguyên nhân sửa và không đếm một lỗi sai thành hai orphan.

## 9. PostgreSQL: kiểm tra ngoài DB trên staging có bằng chứng nguồn

Giả sử pipeline có các bảng **minh họa**, không phải hệ thống thực đã tồn tại:

```text
stg_order_lines(
  run_id text, raw_row_id text,
  tenant_id text, source_system text,
  line_id text, order_id text,
  quantity integer
)

verified_orders_snapshot(
  reference_version text,
  tenant_id text, source_system text,
  order_id text, order_status text
)

dq_reference_readiness(
  run_id text, reference_version text,
  tenant_id text, source_system text,
  reference_complete boolean
)
```

**Giả định:** mỗi `(reference_version, tenant_id, source_system, order_id)` chỉ có một bản ghi cha; mỗi `(run_id, reference_version, tenant_id, source_system)` có đúng một trạng thái readiness. `reference_complete` có bằng chứng từ nguồn (manifest, watermark, kỳ dữ liệu), không phải chỉ vì bảng snapshot có dòng. `:run_id` và `:reference_version` do driver/công cụ SQL bind.

### 9.1. Tách khóa thiếu, nguồn chưa sẵn sàng và orphan

```sql
WITH assessed AS (
    SELECT
        l.run_id,
        l.raw_row_id,
        l.tenant_id,
        l.source_system,
        l.line_id,
        l.order_id,
        CASE
            WHEN l.tenant_id IS NULL
              OR NULLIF(BTRIM(l.tenant_id), '') IS NULL
              OR l.source_system IS NULL
              OR NULLIF(BTRIM(l.source_system), '') IS NULL
              OR l.order_id IS NULL
              OR NULLIF(BTRIM(l.order_id), '') IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN r.reference_complete IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN EXISTS (
                SELECT 1
                FROM verified_orders_snapshot AS p
                WHERE p.reference_version = :reference_version
                  AND p.tenant_id = l.tenant_id
                  AND p.source_system = l.source_system
                  AND p.order_id = l.order_id
            ) THEN 'PASS'
            ELSE 'FAIL'
        END AS outcome
    FROM stg_order_lines AS l
    LEFT JOIN dq_reference_readiness AS r
      ON r.run_id = l.run_id
     AND r.reference_version = :reference_version
     AND r.tenant_id = l.tenant_id
     AND r.source_system = l.source_system
    WHERE l.run_id = :run_id
)
SELECT *
FROM assessed
ORDER BY tenant_id, source_system, raw_row_id;
```

**Giải thích:** 

- Khóa tham chiếu thiếu được đánh `INSUFFICIENT_DATA` với **rule parent lookup**; rule completeness về khóa phải chạy riêng.
- Khi reference chưa đủ đến kỳ cần xét, không thấy cha chưa đủ chứng minh orphan. Ví dụ chọn chính sách **bảo thủ**, cả kết quả thấy cha trong snapshot chưa được chứng thực cũng để `INSUFFICIENT_DATA`.
- Chỉ khi readiness đáng tin và không thấy cha mới trả `FAIL`.
- Dùng `EXISTS` thay vì join parent trực tiếp để không nhân line nếu bảng cha vô tình có duplicate. Dù vậy, uniqueness của parent vẫn là rule độc lập cần kiểm.
- Nếu `dq_reference_readiness` có **hai dòng trùng key**, chính `LEFT JOIN` vẫn nhân kết quả. Phải có unique constraint/quality check cho metadata.
- Query giả định snapshot cha áp dụng đúng **as-of** của mỗi line. Nếu snapshot cha khác kỳ, phải đưa khóa kỳ/phiên bản vào rule, không chỉ dùng một `:reference_version` chung không phù hợp.

### 9.2. Rule completeness của khóa chạy độc lập

```sql
SELECT
    COUNT(*) AS observed_line_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR source_system IS NULL OR BTRIM(source_system) = ''
           OR order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_reference_key_rows,
    COUNT(*) FILTER (
        WHERE quantity IS NULL
    ) AS missing_quantity_rows,
    COUNT(*) FILTER (
        WHERE quantity IS NOT NULL AND quantity <= 0
    ) AS invalid_quantity_rows
FROM stg_order_lines
WHERE run_id = :run_id;
```

Đây là **completeness/validity**, không phải orphan đã xác nhận. Với `quantity = NULL`, điều kiện `quantity <= 0` không trả `TRUE`, nên cần đếm `NULL` riêng.

### 9.3. Kết quả được lưu theo từng rule

Có thể lưu `dq_rule_results` với một dòng cho `run_id + raw_row_id + rule_id + rule_version`, chứa `outcome`, `reason_code`, `reference_version`, `evaluated_at` và `execution_status`. Ví dụ một line:

| Rule | Outcome | Reason |
| --- | --- | --- |
| `ORDER_ID_REQUIRED` | `FAIL` | `MISSING_ORDER_ID`. |
| `ORDER_LINE_PARENT_EXISTS` | `INSUFFICIENT_DATA` | `REFERENCE_KEY_MISSING`. |
| `POSITIVE_QUANTITY` | `PASS` | `QUANTITY_IN_ALLOWED_RANGE`. |

Không chỉ lưu một `row_is_valid=false` rồi làm mất căn cứ sửa lỗi. Nếu engine kiểm tra bị timeout, ghi `execution_status=FAILED` riêng, không đổi tất cả row thành `PASS` hoặc `FAIL`.

## 10. PostgreSQL: rule cha phải có con và kiểm theo thời gian

### 10.1. Quan hệ bắt buộc ở chiều cha → con

Giả sử hợp đồng đơn hàng nói `CONFIRMED` phải có ít nhất một dòng hàng đã nạp khi nguồn `order_lines` được xác nhận đầy đủ. FK từ `order_lines` lên `orders` **không giải quyết điều kiện này**.

```sql
-- Candidate: đơn đã CONFIRMED nhưng không thấy line.
-- Cần readiness của nguồn line trước khi gắn FAIL.
SELECT
    o.tenant_id,
    o.source_system,
    o.order_id
FROM verified_orders_snapshot AS o
WHERE o.reference_version = :reference_version
  AND o.order_status = 'CONFIRMED'
  AND NOT EXISTS (
      SELECT 1
      FROM stg_order_lines AS l
      WHERE l.run_id = :run_id
        AND l.tenant_id = o.tenant_id
        AND l.source_system = o.source_system
        AND l.order_id = o.order_id
  );
```

**Không tự gọi tất cả dòng truy vấn là `FAIL`**. Một số line có thể ở batch khác, hoặc nguồn line chưa đạt watermark; `:run_id` phải thực sự tương ứng **tập con đầy đủ của cùng kỳ**. Khi line chưa đủ, rule là `INSUFFICIENT_DATA` và cần `recheck_at`. Khi nguồn line đã chốt đầy đủ mà không có con, kết luận `FAIL`.

Đơn `DRAFT` có thể **không áp dụng** rule này; các trạng thái khác phải được hợp đồng định nghĩa chứ không tự suy ra. Với quan hệ thanh toán, **một đơn có thể có nhiều payment hợp lệ**; không nên viết ràng buộc “`COUNT(payments)=1`” nếu nghiệp vụ chỉ cần “ít nhất một giao dịch `CAPTURED`”.

### 10.2. Quan hệ lịch sử (*temporal referential integrity*)

Giả sử bảng `customer_history` có `valid_from` và `valid_to` cho mỗi phiên bản khách. Đơn ngày 15/05 phải trỏ tới phiên bản có hiệu lực **tại ngày giao dịch**, không chỉ phiên bản hiện hành.

```sql
SELECT
    o.tenant_id,
    o.source_system,
    o.order_id,
    o.customer_id,
    o.occurred_at,
    CASE
        WHEN o.customer_id IS NULL
          OR o.occurred_at IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN EXISTS (
            SELECT 1
            FROM customer_history AS h
            WHERE h.tenant_id = o.tenant_id
              AND h.source_system = o.source_system
              AND h.customer_id = o.customer_id
              AND o.occurred_at >= h.valid_from
              AND (
                  h.valid_to IS NULL
                  OR o.occurred_at < h.valid_to
              )
        ) THEN 'PASS'
        ELSE 'FAIL'
    END AS temporal_membership_candidate
FROM orders_with_customer AS o
WHERE o.batch_id = :batch_id;
```

Ở ví dụ này, nhánh `FAIL` chỉ nên được xem là **candidate** vì chưa có kiểm **readiness của `customer_history`**. Đưa vào production phải thêm guard về nguồn/tenant/khoảng thời gian và kiểm các phiên bản không chồng lấn. Một `EXISTS` trả `PASS` dù có **hai** phiên bản cùng hiệu lực; đó là lỗi uniqueness/temporal consistency riêng.

### 10.3. Cha có trong database nhưng bị ngừng hiệu lực

Một FK có thể `PASS` vì mã khách vẫn tồn tại trong bảng, nhưng rule nghiệp vụ cấm giao dịch mới dùng khách có `deactivated_at < occurred_at`. Khi đó:

- **Physical FK:** quan hệ tồn tại trong database, không vi phạm constraint được khai báo.
- **Business reference validity:** có thể `FAIL` vì đối tượng không còn được phép tham chiếu ở thời điểm nghiệp vụ.
- **Accuracy:** khách được gán đúng người hay chưa vẫn cần nguồn chứng cứ riêng.

Không tự xóa cha đã hết hiệu lực nếu còn giao dịch lịch sử cần tra cứu; lựa chọn soft delete, history và chính sách tham chiếu phải phù hợp với lưu trữ/kiểm toán.

## 11. Đối chiếu kết quả constraint với external DQ

### 11.1. Một bảng so sánh không được nhầm mẫu số

Giả sử một khoảng thời gian có:

- Upstream manifest kỳ vọng **1.050** dòng hàng.
- Ingest nhận **1.000** lần ghi hợp lệ về định dạng.
- DB có constraint đang enforce và **từ chối 60 thao tác ghi** do một hoặc nhiều lỗi; **940** dòng được lưu thành công (giả sử mỗi lần ghi là một dòng riêng, không có retry/UPSERT, và mọi dòng được đếm cùng cohort).
- Trên **940 dòng đã lưu**, external rule có điều kiện trả: `PASS=850`, `FAIL=30`, `INSUFFICIENT_DATA=50`, `NOT_APPLICABLE=10`.

```text
source_arrival_coverage = 1,000 / 1,050 ≈ 95.24%
database_rejection_share = 60 / 1,000 = 6.00%

external_candidates = 850 + 30 + 50 = 930
external_decided = 850 + 30 = 880
external_decision_coverage = 880 / 930 ≈ 94.62%
external_pass_share_among_decided = 850 / 880 ≈ 96.59%
external_confirmed_failure_share = 30 / 930 ≈ 3.23%
```

Không được cộng **60 DB rejects + 30 external FAIL** rồi chia 940 như thể cùng một tập, vì 60 dòng bị từ chối **không thuộc 940 dòng đã lưu**. Cũng không được báo “96,59% toàn bộ nguồn đạt” vì phép đo external chỉ trên **880 dòng có kết luận của rule**, chưa xét 50 chưa xác định, 10 không áp dụng và 50 dòng kỳ vọng chưa tới.

**Trong thực tế**, một giao dịch có thể rollback nhiều dòng, retry/UPSERT tạo nhiều lần ghi cho cùng event, hoặc một thao tác bị nhiều rule phát hiện. Do đó ví dụ trên đã đặt giả định 1 request ↔ 1 dòng chỉ để minh họa. KPI production nên nối theo `ingest_attempt_id`, `raw_row_id`, `run_id`, idempotency key và rule/version trước khi so sánh.

### 11.2. Các số đo nên có

| Metric | Đơn vị và mẫu số | Mục đích |
| --- | --- | --- |
| `db_constraint_reject_attempts` | Số thao tác bị DB từ chối trên **mọi thao tác ghi được ghi log**. | Đo lỗi chặn sớm; cần phân biệt retry. |
| `db_rejected_distinct_records` | Số `raw_row_id` riêng bị từ chối. | Không đếm một record retry nhiều lần thành nhiều dữ liệu lỗi. |
| `external_orphan_rows` | Số child row `FAIL` trên tập ứng viên đúng rule. | Theo tenant/source/kỳ và readiness. |
| `external_parent_without_child` | Số cha bắt buộc có con nhưng không có. | Không lấy mọi cha làm mẫu số. |
| `reference_decision_coverage` | `(P+F)/(P+F+U)`. | Biết bao nhiêu liên kết đã có thể kết luận. |
| `arrival_coverage` | Dòng/event ID kỳ vọng đã tới / tổng kỳ vọng độc lập. | Bắt thiếu cả nguồn/batch. |
| `unvalidated_constraint_count` | Số constraint cần xác minh dữ liệu lịch sử. | Giám sát migration/validation. |
| `oldest_unresolved_age` | Tuổi trường hợp `INSUFFICIENT_DATA`. | Tránh “chờ watermark” vô hạn. |
| `rule_execution_failure_count` | Lần kiểm bị timeout/lỗi kỹ thuật. | Không gộp với lỗi chất lượng. |

Nếu mẫu số bằng 0, trả **không xác định** hoặc `NOT_APPLICABLE` theo định nghĩa rule; không tự xuất 100% chỉ vì không có bản ghi vi phạm.

### 11.3. Tổng hợp P/F/U/N/A bằng PostgreSQL

Giả sử hệ thống đã lưu `dq_rule_results(run_id, rule_id, rule_version, raw_row_id, outcome)` và có unique key phù hợp. Một phép tổng hợp:

```sql
WITH counts AS (
    SELECT
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS p,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS f,
        COUNT(*) FILTER (
            WHERE outcome = 'INSUFFICIENT_DATA'
        ) AS u,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_APPLICABLE'
        ) AS a
    FROM dq_rule_results
    WHERE run_id = :run_id
      AND rule_id = 'ORDER_LINE_PARENT_EXISTS'
)
SELECT
    p, f, u, a,
    p + f + u AS candidates,
    ROUND((p + f)::numeric / NULLIF(p + f + u, 0), 4)
        AS decision_coverage,
    ROUND(f::numeric / NULLIF(p + f + u, 0), 4)
        AS confirmed_failure_share,
    ROUND(p::numeric / NULLIF(p + f, 0), 4)
        AS pass_share_decided
FROM counts;
```

Truy vấn này chỉ đếm **những kết quả đã được ghi**. Phải đối soát `COUNT(DISTINCT raw_row_id)` giữa raw input và kết quả theo từng rule, kiểm dòng thiếu kết quả hoặc engine timeout; nếu không, một pipeline âm thầm bỏ 100 dòng có thể tạo tỷ lệ `PASS` cao giả.

## 12. Java 17: thực hiện phép kiểm ngoài database có trạng thái chứng cứ

Ứng dụng có thể phân loại các row trong staging mà chưa cần chèn vào bảng bị FK chặn. Ví dụ Java 17 sau kiểm **liên kết con → cha**, giữ bốn kết quả độc lập:

```java
import java.util.Objects;
import java.util.Set;

public final class ExternalReferenceQuality {
    enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    record ParentKey(
        String tenantId,
        String sourceSystem,
        String orderId
    ) {}

    record Line(
        String rawRowId,
        String tenantId,
        String sourceSystem,
        String orderId,
        boolean relationshipRequired
    ) {}

    record VerifiedParentSnapshot(
        String snapshotVersion,
        boolean referenceComplete,
        Set<ParentKey> parentKeys
    ) {}

    record Evaluation(
        String ruleId,
        Outcome outcome,
        String reasonCode,
        ParentKey referenceKey
    ) {}

    static Evaluation checkParent(
        Line line, VerifiedParentSnapshot snapshot
    ) {
        Objects.requireNonNull(line, "line");
        Objects.requireNonNull(snapshot, "snapshot");

        if (!line.relationshipRequired() && isBlank(line.orderId())) {
            return new Evaluation(
                "ORDER_LINE_PARENT_EXISTS",
                Outcome.NOT_APPLICABLE,
                "OPTIONAL_REFERENCE_ABSENT", null
            );
        }

        if (isBlank(line.tenantId())
                || isBlank(line.sourceSystem())
                || isBlank(line.orderId())) {
            return new Evaluation(
                "ORDER_LINE_PARENT_EXISTS",
                Outcome.INSUFFICIENT_DATA,
                "REFERENCE_KEY_MISSING", null
            );
        }

        ParentKey key = new ParentKey(
            line.tenantId(), line.sourceSystem(), line.orderId()
        );
        if (!snapshot.referenceComplete()
                || snapshot.parentKeys() == null) {
            return new Evaluation(
                "ORDER_LINE_PARENT_EXISTS",
                Outcome.INSUFFICIENT_DATA,
                "VERIFIED_PARENT_SNAPSHOT_NOT_READY", key
            );
        }

        if (snapshot.parentKeys().contains(key)) {
            return new Evaluation(
                "ORDER_LINE_PARENT_EXISTS",
                Outcome.PASS,
                "PARENT_FOUND_IN_VERIFIED_SNAPSHOT", key
            );
        }
        return new Evaluation(
            "ORDER_LINE_PARENT_EXISTS",
            Outcome.FAIL,
            "PARENT_MISSING_AFTER_REFERENCE_READY", key
        );
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

### 12.1. Bài học rút ra từ đoạn Java

- `referenceComplete=true` phải đến từ bằng chứng của **đúng tenant, source, snapshot và kỳ**. Ví dụ `VerifiedParentSnapshot` được đơn giản hóa: production cần có các trường scope và kiểm chúng trước khi gọi `checkParent`.
- `Set<ParentKey>` chứa khóa parent đã xác minh đúng thời điểm, không phải toàn bộ ID khách/đơn ở hiện tại không xét thời gian.
- Một quan hệ **optional nhưng đã cung cấp khóa** vẫn cần trỏ tới cha hợp lệ; `NOT_APPLICABLE` chỉ khi chính sách cho phép bỏ liên kết và không có khóa được khai báo.
- `relationshipRequired=true` cùng `orderId=null` trả `INSUFFICIENT_DATA` ở **rule lookup**; có thể đồng thời `FAIL` ở rule `ORDER_ID_REQUIRED`.
- `String.isBlank()` và `BTRIM()` của PostgreSQL có thể khác ở whitespace Unicode; cần normalize theo contract và bộ test chung để kết luận SQL/Java nhất quán.
- Code kiểm sự tồn tại, **không ngăn ghi đồng thời**. Ràng buộc FK/transaction ở bảng đích vẫn cần nếu tương tác database cho phép. Check-then-insert độc lập có thể gặp race condition.
- Với dữ liệu rất lớn hoặc môi trường nhiều worker, không giữ toàn bộ tập parent trong `HashSet` ở từng worker; dùng lookup/joins được tối ưu và reference snapshot/version có quản trị. Bloom filter chỉ là cách sàng lọc, không đủ chứng minh khóa không tồn tại.

### 12.2. Test cases quan trọng

| Điều kiện | External lookup | DB FK nếu chèn trực tiếp vào bảng có ràng buộc |
| --- | --- | --- |
| Khóa đầy đủ, cha tồn tại đúng scope | `PASS` | Được phép về FK. |
| Khóa đầy đủ, cha không tồn tại, snapshot parent đã đủ | `FAIL` | Từ chối insert/update trỏ tới cha không tồn tại. |
| Cha chưa sync, parent snapshot chưa đủ | `INSUFFICIENT_DATA` | Có thể từ chối chèn ngay nếu tại DB đích chưa có cha. |
| `order_id` thiếu, bắt buộc | `INSUFFICIENT_DATA` lookup; `FAIL` completeness | `NOT NULL` từ chối. |
| Quan hệ optional và khóa không được cung cấp | `NOT_APPLICABLE` | FK có thể không kiểm nếu cột nullable, tùy định nghĩa. |
| Khóa trỏ tới cha ở tenant khác | `FAIL` khi scope chuẩn và ready | FK khóa ghép sẽ từ chối nếu không có cha đúng tenant. |
| Cha có ID nhưng đã hết hiệu lực tại ngày nghiệp vụ | Rule temporal có thể `FAIL` | FK thường vẫn cho qua nếu ID vẫn còn. |
| Đơn CONFIRMED không có dòng hàng | Rule cha → con có thể `FAIL` | FK trên dòng hàng không thể từ chối riêng vì không có dòng con nào. |
| Toàn batch child không tới | Manifest/arrival coverage phải phát hiện | Không có thao tác ghi sai để FK từ chối. |

Không coi việc DB từ chối dòng chưa thấy cha là “sai nghiệp vụ đã xác nhận” trong nguồn bất đồng bộ. **DB reject là sự kiện thực thi**, còn `FAIL/INSUFFICIENT_DATA` external là **kết luận chất lượng tại phạm vi và mốc chứng cứ**.

## 13. Thiết kế pipeline phối hợp constraint với external QA

```mermaid
flowchart TD
    A["Producer + data contract + manifest"] --> B["Raw ingest, giữ payload & key"]
    B --> C["Profiling, schema, null & duplicate"]
    C --> D["Reference snapshot + readiness/watermark"]
    D --> E["External DQ: domain, FK, temporal, parent-child"]
    E --> F{"Rule outcome"}
    F -->|PASS| G["Đưa vào curated DB với constraints"]
    F -->|FAIL| H["Quarantine / sửa upstream / ticket"]
    F -->|INSUFFICIENT| I["Recheck theo SLA; không tự bỏ dòng"]
    F -->|NOT_APPLICABLE| J["Lưu lý do, kiểm các rule khác"]
    G --> K["DB PK / UK / FK / CHECK bảo vệ transaction"]
    K --> L{"Ghi thành công?"}
    L -->|Có| M["Publish, monitoring & reconciliation"]
    L -->|DB reject| N["Giữ lỗi constraint và nguyên nhân"]
    N --> H
    H --> O["Replay idempotent + kiểm lại"]
    I --> O
    O --> D
    J --> M
```

**Lưu ý sơ đồ là kiến trúc minh họa**, không nhất thiết mọi hệ thống đưa từng row qua external checker trước insert. Có hệ thống ghi vào raw/staging trước, tính rule theo batch rồi chỉ gate việc publish curated; một số constraint chỉ áp tại sink. Nguyên tắc vẫn là: **chống lỗi sớm khi có thể, kiểm chất lượng theo hợp đồng khi đủ chứng cứ, và không mất dữ liệu/trace khi bị chặn**.

### 13.1. Hệ thống ghi lỗi và quyết định hành động

Với lỗi DB:

- Lưu **constraint name**, SQLSTATE, nguồn, `raw_row_id`, `ingest_attempt_id` và thông tin cần truy vết; không cần lộ toàn bộ dữ liệu nhạy cảm trong log.
- Phân biệt lỗi FK, unique, check, not-null, timeout, deadlock và lỗi kết nối; lỗi hạ tầng không phải lỗi dữ liệu đã xác nhận.
- Không tự retry vô hạn cùng payload sai. Nếu cha tới sau theo thiết kế, đưa vào hàng đợi kiểm lại có thời hạn và idempotency.

Với external QA:

- Lưu `rule_id`, version, scope, `PASS/FAIL/U/N/A`, reason code, `reference_version`, watermark, `evaluated_at`, owner, `recheck_at`.
- Chỉ quarantine nếu chính sách yêu cầu; có thể publish **preliminary** với cảnh báo cho dữ liệu ít quan trọng, nhưng không che trạng thái chưa xác định.
- Sửa ở producer hoặc mapping đã được phê duyệt; khi replay, kiểm uniqueness/idempotency để không phát sinh giao dịch/dòng trùng.

### 13.2. Mẫu evidence ghi cho một liên kết

```yaml
run_id: "dq-20261210-1500"
dataset: "sales.stg_order_lines"
dataset_version: "orders-lines-20261210-1455"
record_key: "raw-L099"
tenant_id: "T1"
source_system: "WEB_A"
rule_id: "ORDER_LINE_PARENT_EXISTS"
rule_version: "2.0"
reference_dataset: "sales.verified_orders_snapshot"
reference_version: "orders-20261210-1450"
reference_watermark: "2026-12-10T14:50:00+07:00"
reference_complete: false
outcome: "INSUFFICIENT_DATA"
reason_code: "VERIFIED_PARENT_SNAPSHOT_NOT_READY"
execution_status: "SUCCEEDED"
evaluated_at: "2026-12-10T15:00:00+07:00"
owner: "sales-data-platform"
recheck_at: "2026-12-10T15:10:00+07:00"
```

Không ghi `FAIL` khi `reference_complete=false` chỉ vì anti-join không thấy cha. Các mốc thời gian trên là **giả định minh họa**, không phải SLA mặc định. Nên giữ bằng chứng của cả các kết luận trước và sau khi bổ sung tham chiếu để nhìn thấy thời gian chờ và độ trễ nguồn.

### 13.3. Trạng thái tổng hợp và quyết định publish

Một batch có thể chứa:

- `FAIL` do một số liên kết mồ côi đã xác nhận.
- `INSUFFICIENT_DATA` vì một source chưa chốt.
- `PASS` cho phần đã đối soát.
- `NOT_APPLICABLE` cho quan hệ optional không có khóa.

Quy tắc tổng hợp **không dung sai** có thể ưu tiên `FAIL` trước `INSUFFICIENT_DATA`, nhưng một số dataset chấp nhận ngưỡng nhỏ. Phải do owner quy định severity, phạm vi chặn và ngưỡng rõ ràng. Không xuất `PASS` chỉ vì `MAX(updated_at)` mới hoặc số lỗi database gần bằng 0.

## 14. Những bẫy thường gặp khi chọn giữa constraint và external QA

| Bẫy | Hậu quả | Biện pháp |
| --- | --- | --- |
| “Có FK ở source, warehouse cũng chắc chắn không orphan.” | Bỏ sót lỗi CDC, mapping, staging, late parent. | Kiểm lại ở đích với đúng snapshot và readiness. |
| “Anti-join trả 0 dòng nên toàn nguồn tốt.” | Có thể thiếu cả bảng child hoặc parent. | Manifest, expected IDs, arrival coverage và kiểm key. |
| “Nếu parent chưa đến thì child chắc chắn sai.” | Báo sai khi nguồn bất đồng bộ. | Ghi U, chờ watermark và deadline; phân biệt SLA. |
| “Chỉ nối bằng `order_id` là đủ.” | Ghép nhầm tenant/source, cho PASS giả. | Composite business keys và scope chính xác. |
| “FK đảm bảo mỗi parent có một child.” | Bỏ sót parent thiếu quan hệ. | Rule cha → con theo điều kiện và số lượng tối thiểu. |
| “Constraint vừa được thêm là mọi dữ liệu cũ đã đạt.” | Bỏ sót legacy rows chưa validate. | Kiểm `convalidated`, chạy `VALIDATE CONSTRAINT` phù hợp. |
| “`CHECK(x > 0)` cũng cấm `NULL`.” | Dữ liệu thiếu lọt qua. | `NOT NULL` và completeness checks riêng. |
| “Unique constraint luôn chặn mọi dòng có key NULL.” | Khóa thiếu và duplicate bị che. | Hiểu NULL semantics, thiết kế khóa và `NOT NULL`. |
| “External check thay FK vì chạy hằng giờ.” | Race condition và lỗi ghi giữa kỳ kiểm. | Enforce bất biến trong transaction khi có thể. |
| “Mã cha tồn tại nên liên kết lịch sử đúng.” | Bỏ qua hiệu lực, soft delete và version. | Temporal/as-of quality checks. |
| “Một lần DB reject là một record lỗi mới.” | Retry làm phồng số lỗi. | `raw_row_id`, idempotency key, phân biệt attempt và record. |
| “Lỗi timeout của checker là vi phạm dữ liệu.” | Số FAIL giả và xử lý sai. | Theo dõi `execution_status` riêng, giữ U cho rule chưa chạy. |

## 15. Bài thực hành

### Bài 1 — Đọc đúng trách nhiệm của ràng buộc

Cho bảng `orders` có PK và bảng `order_lines` có FK tới đơn. Xét các tình huống:

| Tình huống | FK có tự ngăn không? | Kiểm tra bổ sung |
| --- | --- | --- |
| Line trỏ tới order ID không có trong DB | **Có**, nếu FK đang enforce, khóa không bị miễn vì NULL. | Giữ lỗi insert để đối soát late parent nếu dùng stream. |
| Đơn `CONFIRMED` không có line nào | **Không**. | Rule cha → con có điều kiện. |
| Line trỏ tới order tồn tại nhưng order đã hết hiệu lực vào event time | Thường **không** chỉ bằng FK đơn giản. | Temporal/lifecycle validity. |
| Tập order của tenant khác bị mất trong warehouse | **Không** vì FK ở source không bảo vệ pipeline downstream. | Manifest, anti-join ở warehouse và readiness. |
| Line có `order_id = NULL` nhưng FK nullable | Có thể **không**, theo NULL semantics của FK. | `NOT NULL`/completeness theo hợp đồng. |

### Bài 2 — Giải thích `CHECK` với `NULL`

Schema:

```sql
CREATE TABLE q (
    quantity integer CHECK (quantity > 0)
);
```

**Câu hỏi:** Một dòng `quantity = NULL` có thể được chèn không? Muốn luôn có số lượng dương thì làm thế nào?

**Đáp án:** `NULL` có thể được chèn theo `CHECK` này vì `quantity > 0` trả `UNKNOWN`, không phải `FALSE`. Cần `quantity integer NOT NULL CHECK(quantity > 0)`. Trong kho DQ vẫn tách metric **thiếu** và **ngoài khoảng** để biết nguyên nhân.

### Bài 3 — Parent tới muộn

Lúc 09:00 dòng `L500` tham chiếu `O500`; parent snapshot mới bao phủ đến 08:55. Lúc 09:03 snapshot được chốt đủ đến 09:00 và `O500` tồn tại.

**Câu hỏi:** Chỉ dùng anti-join lúc 09:00 có nên gọi L500 `FAIL` không? Kết luận sau 09:03?

**Đáp án:** Chưa. Trước khi snapshot đủ, `INSUFFICIENT_DATA` và lên lịch kiểm lại. Sau 09:03, nếu khóa tenant/source/kỳ đều khớp, `PASS` existence rule. Nếu FK trong DB đích đã chặn insert trước đó, ghi nhận **DB reject** tách biệt rồi replay idempotent sau khi parent tới.

### Bài 4 — Đếm chính xác các tỷ lệ

Một rule ngoài DB có `P=720`, `F=30`, `U=40`, `A=10`. Một engine đã từ chối 20 attempt ghi tại cổng ingest; giả sử kết quả rule trên chỉ là **800 row đã vào staging**, không tính 20 attempts kia.

```text
candidate_rows = 720 + 30 + 40 = 790
decided_rows = 720 + 30 = 750
decision_coverage = 750 / 790 ≈ 94.94%
pass_share_decided = 720 / 750 = 96%
confirmed_failure_share_candidates = 30 / 790 ≈ 3.80%
```

**Câu hỏi:** Có được cộng 20 attempts DB reject với 30 external `FAIL` rồi chia 800 không?

**Đáp án:** Không. Hai tập đầu vào và đơn vị đo khác nhau; attempts có thể gồm retry. Cần join bằng key/cùng cohort, phân biệt `record` và `attempt`, rồi mới làm báo cáo tổng hợp.

### Bài 5 — Bổ sung rule theo thời điểm

Cho bảng `customer_history`:

```text
customer_id: C100
version_1: [2026-01-01, 2026-06-01)
version_2: [2026-06-01, 2027-01-01)
```

Hai đơn ngày 15/05/2026 và 15/08/2026 đều có `customer_id=C100`.

**Đáp án:** Cả hai có thể tham chiếu hợp lệ, nhưng phải nối phiên bản 1 cho đơn tháng 5 và phiên bản 2 cho đơn tháng 8, cùng tenant/source và reference readiness. FK đơn giản tới `customer_id` không tự chứng minh phép nối lịch sử đúng. Nếu có hai phiên bản overlap, kiểm thêm uniqueness/temporal consistency.

### Bài 6 — Thiết kế kiểm tra cặp constraint–external DQ

Hãy lập ma trận cho `orders`, `order_lines`, `payments` gồm:

1. Constraint cấp DB để chặn khóa thiếu, trùng và con tham chiếu cha không tồn tại.
2. Rule ngoài DB xác minh đơn `CONFIRMED` có line; đơn `PAID` có giao dịch phù hợp với trạng thái, theo ngữ nghĩa đã xác nhận.
3. Manifest kiểm có đủ event/line/payment từ nguồn và đúng SLA.
4. Kết quả `P/F/U/N/A`, mẫu số và cách xử lý khi reference chưa ready.
5. Test cho `NULL` key, tenant chéo, soft-deleted parent, phiên bản lịch sử, retry, một parent có nhiều con hợp lệ.

**Gợi ý:** Tách **ràng buộc tồn tại** khỏi **tính chính xác số tiền thanh toán**. Một đơn có thể có nhiều giao dịch thu tiền hợp lệ, nên “phải có ít nhất một captured payment” không đồng nghĩa “phải có đúng một payment”.

### Bài 7 — Nhận định đúng/sai

| Nhận định | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “Có FK ở source database thì mọi dữ liệu warehouse sẽ không có orphan.” | **Sai** | CDC/ETL/late reference có thể làm đích lệch nguồn. |
| “Một DB FK trong cùng transaction là cách tốt để ngăn child thiếu cha.” | **Đúng** | Khi khai báo/enforce đúng phạm vi và khóa. |
| “Constraint `CHECK(x >= 0)` luôn từ chối `NULL`.” | **Sai** | `CHECK` cho `UNKNOWN` đi qua; cần `NOT NULL`. |
| “FK từ child tới parent đảm bảo parent có ít nhất một child.” | **Sai** | Cần rule chiều ngược có điều kiện. |
| “External DQ chạy trễ có thể thay thế mọi constraint DB mà không đổi tính an toàn.” | **Sai** | Không bảo vệ atomic transaction và khoảng giữa các lần chạy. |
| “Anti-join thiếu parent có thể là chưa đủ bằng chứng nếu source parent chưa đồng bộ.” | **Đúng** | Cần readiness/watermark. |
| “`NOT VALID` mới tạo có thể chưa chứng minh dữ liệu cũ đã đạt FK.” | **Đúng** | Phải validate constraint theo cơ chế DB. |
| “Có 0 lỗi trên 0 row đã nhận đủ chứng minh toàn nguồn đạt 100%.” | **Sai** | Cần manifest/expected coverage. |
| “DB reject count và external FAIL count có thể có mẫu số khác nhau.” | **Đúng** | Một bên là attempt/transaction, bên kia có thể là persisted record. |
| “Một khóa cha tồn tại chứng minh liên kết đúng ở mọi thời điểm.” | **Sai** | Cần version, lifecycle và temporal check. |

## 16. Ghi nhớ

- **Database constraints** bảo vệ những bất biến có thể enforce **đồng bộ trong phạm vi database**: `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, `FOREIGN KEY`. Cần biết rõ semantics của `NULL`, validation, transaction và khóa ghép.
- **External data-quality checks** không chỉ “kiểm lại FK”: chúng đối soát liên hệ thống, **cha thiếu con, phiên bản theo thời gian, dữ liệu đến muộn, thiếu cả batch, nghiệp vụ và SLA**, kèm bằng chứng của từng lần đo.
- **Không tìm thấy reference chưa đủ chứng minh orphan.** Cần đúng `tenant/source/as-of`, snapshot version và reference readiness; giữ `INSUFFICIENT_DATA` khi chưa đủ chứng cứ, chỉ `FAIL` khi vi phạm đã xác nhận.
- Đo và báo **DB rejected attempts**, **distinct records**, **external P/F/U/N/A**, mẫu số, arrival coverage và thời gian chờ **tách biệt**. Không lấy 0 lỗi từ tập rỗng để tuyên bố toàn bộ dữ liệu đạt.
- Kết hợp **profiling, ràng buộc DB, PostgreSQL/Java, giám sát pipeline, quarantine/recheck/replay idempotent** và các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** để đảm bảo dữ liệu an toàn và có thể tin dùng.
