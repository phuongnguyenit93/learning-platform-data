# Từ bảng logic đến tệp, trang dữ liệu và bản ghi vật lý

## 1. Một hàng SQL thực sự nằm ở đâu?

Khi chạy truy vấn:

```sql
SELECT order_id, customer_id, total_vnd
FROM shop.orders
WHERE order_id = 1001;
```

người dùng nhìn thấy một hàng trong bảng `shop.orders`. Bên dưới, hệ quản trị cơ sở dữ liệu (DBMS) phải tìm đối tượng bảng trong metadata, xác định vùng lưu trữ chứa dữ liệu, tìm trang có bản ghi, đưa trang vào bộ đệm nếu cần, kiểm tra phiên bản hàng có nhìn thấy được đối với giao dịch hiện tại và trả các giá trị cột theo cấu trúc logic của truy vấn.

Vì vậy, **bảng logic không đồng nghĩa với một tệp văn bản chứa các dòng**. Một bảng có thể trải trên nhiều trang và nhiều đoạn tệp, có index riêng, có dữ liệu lớn được lưu ngoài trang, cùng các cấu trúc phụ trợ. Một hàng logic cũng có thể có nhiều phiên bản vật lý do cơ chế giao dịch và truy cập đồng thời.

Trong chương **Lưu trữ dữ liệu** của học phần **DATABASE_FUNDAMENTALS**, bài học đi từ mô hình bảng quan hệ đến cách DBMS tổ chức dữ liệu trên bộ nhớ và thiết bị lưu trữ.

Sau bài học, người học có thể:

1. Phân biệt mô hình logic của bảng với cách lưu trữ vật lý.
2. Giải thích quan hệ giữa database, schema, relation, file, page/block, tuple và cột.
3. Mô tả cấu trúc khái quát của một trang dữ liệu và cách DBMS tìm bản ghi trong trang.
4. Nhận diện heap table, index, TOAST, free space map và visibility map trong PostgreSQL.
5. Giải thích vì sao một hàng có thể có nhiều phiên bản vật lý và vai trò của MVCC, VACUUM.
6. Phân biệt tệp dữ liệu, WAL, bộ đệm và bản sao lưu.
7. Dùng catalog và hàm PostgreSQL để khảo sát đường dẫn lưu trữ, kích thước bảng, index và các fork.
8. Hiểu tác động của truy vấn, cập nhật, chỉ mục và bảo trì lên lưu trữ vật lý.

Các ví dụ triển khai sử dụng **PostgreSQL**. Khái niệm bảng, bản ghi, trang, index, cache, log và lưu trữ có ở nhiều DBMS, nhưng chi tiết bố trí tệp và cấu trúc trang phụ thuộc sản phẩm, phiên bản và cách biên dịch.

---

## 2. Từ mô hình quan hệ đến lưu trữ vật lý

### 2.1. Bảng là cách nhìn logic

Ở mức SQL, một bảng được mô tả bằng tên, schema, cột, kiểu dữ liệu, khóa, ràng buộc và quyền truy cập.

Ví dụ:

```sql
CREATE TABLE shop.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    total_vnd NUMERIC(18, 0) NOT NULL
);
```

Người dùng thao tác với các thuộc tính `order_id`, `customer_id`, `created_at`, `status` và `total_vnd`. Người dùng không cần biết bản ghi nằm ở trang nào hoặc tệp vật lý tên gì.

Đó là **tính độc lập dữ liệu vật lý** (*physical data independence*): có thể thay đổi cách tổ chức vật lý như tạo index, chuyển tablespace hoặc bảo trì bảng mà không nhất thiết phải thay đổi ý nghĩa câu lệnh SQL hay cấu trúc logic mà ứng dụng sử dụng.

Tính độc lập này có giới hạn. Nếu đổi tên cột, đổi kiểu, xóa bảng hoặc thay đổi ngữ nghĩa dữ liệu thì ứng dụng có thể phải sửa. Độc lập vật lý không có nghĩa mọi thay đổi đều vô hình với ứng dụng.

### 2.2. Các lớp biểu diễn

```mermaid
flowchart TB
    A["Mô hình logic<br/>Database / Schema / Table / Column"]
    B["Đối tượng lưu trữ DBMS<br/>Heap / Index / TOAST"]
    C["Tệp quan hệ và fork<br/>Main / FSM / VM"]
    D["Trang dữ liệu (page/block)<br/>Header / line pointer / tuple"]
    E["Bộ đệm<br/>Shared buffers / OS cache"]
    F["Thiết bị lưu trữ<br/>SSD / HDD / volume"]
    A --> B --> C --> D
    D <--> E
    E <--> F
```

Sơ đồ là mô hình khái niệm. DBMS có thể đọc/ghi theo page, cache dữ liệu qua nhiều tầng và dùng nhiều tệp phụ trợ. Index cũng là một đối tượng lưu trữ riêng, không phải chỉ là cột bổ sung trong bảng.

### 2.3. Thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| Database | Cơ sở dữ liệu mà client kết nối trong DBMS |
| Schema | Không gian tên nhóm các đối tượng |
| Table / relation | Đối tượng bảng ở mức logic và catalog |
| Tuple / row | Một bộ giá trị, thường gọi là hàng hoặc bản ghi |
| Attribute / column | Thuộc tính/cột của quan hệ |
| Page / block | Đơn vị dữ liệu DBMS quản lý khi đọc/ghi lưu trữ |
| Relation file | Tệp hoặc nhóm tệp vật lý lưu một relation |
| Index | Cấu trúc hỗ trợ tìm bản ghi theo khóa hoặc biểu thức |
| Tablespace | Vị trí lưu trữ logic được ánh xạ tới vùng lưu trữ của hệ điều hành |

Trong PostgreSQL, từ **relation** được dùng rộng hơn bảng: bảng, index, sequence và một số đối tượng lưu trữ khác đều có relation file. Không nên suy ra “relation luôn là bảng dữ liệu người dùng”.

---

## 3. Tệp, segment, page và tuple

### 3.1. Một bảng không phải tệp văn bản

DBMS thường lưu dữ liệu bảng trong định dạng nhị phân riêng, có metadata và cấu trúc trang. Không thể mở tệp dữ liệu bằng trình soạn thảo văn bản rồi sửa trực tiếp như CSV.

Trong PostgreSQL:

- Một bảng thông thường có relation lưu các heap tuple.
- Index có relation lưu cấu trúc chỉ mục riêng.
- Bảng có giá trị lớn có thể dùng TOAST relation.
- Relation có thể có fork phụ trợ như FSM và VM.
- Relation lớn có thể trải trên nhiều segment tệp.

**Không sửa, đổi tên, di chuyển hoặc xóa thủ công các tệp nội bộ của PostgreSQL khi server đang quản lý chúng.** Dùng SQL, công cụ backup/restore và công cụ quản trị được hỗ trợ.

### 3.2. Relation file và segment

Trong PostgreSQL, relation có định danh lưu trữ nội bộ gọi là `relfilenode` trong các trường hợp thông thường. Có thể tra cứu đường dẫn:

```sql
SELECT pg_relation_filepath('shop.orders'::regclass);
```

Hàm trả về đường dẫn tương đối trong data directory cho relation. Đường dẫn cụ thể phụ thuộc database, tablespace và cách PostgreSQL tổ chức tệp.

Một relation lớn có thể được chia thành các segment tệp. Kích thước segment là chi tiết triển khai PostgreSQL được xác định khi biên dịch, không phải khái niệm SQL mà ứng dụng nên dựa vào. Điều cần nhớ là **một relation có thể ánh xạ thành nhiều tệp vật lý**.

Với partitioned table, bảng cha thường không lưu hàng trực tiếp; dữ liệu nằm ở các partition. Cần khảo sát các partition vật lý thay vì mong đợi một tệp dữ liệu lớn tại bảng cha.

### 3.3. Page và block

DBMS chia relation thành các **page/block** có kích thước xác định trong bản build. PostgreSQL thông dụng có `block_size` mặc định là **8192 byte (8 KiB)**, nhưng đây là tham số biên dịch và nên kiểm tra ở hệ thống đang chạy:

```sql
SHOW block_size;
```

Một page có thể chứa nhiều tuple. Nếu tuple lớn hoặc trang gần đầy, DBMS có thể phải dùng nhiều trang hoặc cơ chế lưu trữ giá trị lớn.

Cần phân biệt:

- **DB page/block:** đơn vị logic lưu trữ của DBMS.
- **OS page:** đơn vị quản lý bộ nhớ ảo của hệ điều hành.
- **Disk sector/block:** đơn vị đọc/ghi ở thiết bị hoặc lớp lưu trữ.

Các đơn vị này có thể có kích thước khác nhau. Không nên coi page của PostgreSQL chính là một sector SSD hoặc luôn tương ứng một OS page.

### 3.4. Tuple là bản ghi vật lý của một phiên bản hàng

Ở mức logic, một hàng có các giá trị cột. Trong PostgreSQL, tuple vật lý còn có header phục vụ quản lý lưu trữ và MVCC, ví dụ thông tin giao dịch tạo/xóa phiên bản và các thuộc tính nội bộ.

Một heap tuple có thể chứa:

- Header tuple.
- Thông tin số lượng thuộc tính và cờ trạng thái.
- Bitmap NULL khi cần.
- Vùng dữ liệu của các cột.
- Padding/alignment theo yêu cầu kiểu dữ liệu.
- Tham chiếu tới dữ liệu TOAST ngoài trang nếu có.

Đây là mô tả khái quát. Không nên tự tính offset từng cột theo độ dài kiểu SQL vì alignment, NULL bitmap, compression và TOAST có thể làm bố trí vật lý phức tạp hơn.

---

## 4. Cấu trúc một page dữ liệu trong PostgreSQL

### 4.1. Slotted page

Nhiều DBMS dùng mô hình **slotted page**: trang có header, một vùng chỉ mục vị trí bản ghi và vùng chứa dữ liệu bản ghi. PostgreSQL heap page cũng có cấu trúc tương tự về mặt khái niệm.

Một trang heap PostgreSQL thường gồm:

1. **Page header:** metadata như vị trí vùng line pointer và vùng trống.
2. **Item identifier array / line pointers:** các mục định vị tuple bên trong trang.
3. **Free space:** vùng trống giữa line pointer và dữ liệu tuple.
4. **Tuple data:** các phiên bản hàng được lưu trong trang.
5. **Special space:** vùng dành riêng cho một số loại page; heap page thông thường không dùng vùng này như index page.

Sơ đồ khái quát:

```text
+--------------------------------------------------+
| Page Header                                      |
+--------------------------------------------------+
| Line Pointer 1 | Line Pointer 2 | ...            |
| (slot / offset đến tuple)                        |
+--------------------------------------------------+
|                                                  |
|                Free Space                        |
|                                                  |
+--------------------------------------------------+
| Tuple data ...                         <- cuối   |
| Tuple data ...                                  |
| Tuple data ...                                  |
+--------------------------------------------------+
| Special space (tùy loại page)                    |
+--------------------------------------------------+
```

Trong PostgreSQL, tuple data thường được cấp phát từ cuối page đi ngược lên, còn line pointer mở rộng từ đầu page. Vùng trống nằm giữa hai vùng này. Khi thêm tuple, DBMS cần đủ chỗ cho cả tuple và line pointer.

### 4.2. Line pointer có vai trò gì?

Line pointer là một mục định vị tuple trong page. Một vị trí tuple có thể được tham chiếu bằng:

- Số block/page.
- Số slot/offset trong line pointer array.

Trong PostgreSQL, cặp này được biểu diễn qua hệ thống `ctid`. Line pointer giúp DBMS định vị tuple ngay cả khi vị trí byte của tuple thay đổi trong một số thao tác tổ chức nội bộ của page.

**CTID không phải khóa chính.** Nó định vị phiên bản tuple vật lý hiện tại, có thể thay đổi khi UPDATE, VACUUM FULL, CLUSTER hoặc thao tác rewrite khác. Ứng dụng cần định danh logic ổn định bằng PRIMARY KEY hoặc khóa nghiệp vụ.

### 4.3. Một page có bao nhiêu hàng?

Không có một con số cố định. Số tuple trên page phụ thuộc:

- Kích thước header tuple.
- Số lượng và kiểu dữ liệu cột.
- Có NULL bitmap hay không.
- Alignment/padding.
- Dữ liệu được lưu inline hay TOAST.
- Kích thước page và vùng trống.
- Mức độ phân mảnh và các phiên bản tuple còn tồn tại.

Một bảng có 20 cột văn bản dài thường cần nhiều page hơn bảng chỉ có vài cột số nhỏ, dù hai bảng có cùng số hàng.

### 4.4. Page heap và page index không giống nhau

Heap page chứa tuple dữ liệu của bảng. B-tree index page chứa khóa chỉ mục, thông tin liên kết và con trỏ tới trang/tuple liên quan. Các loại index khác có cấu trúc riêng.

Không nên áp dụng sơ đồ heap page cho mọi page của DBMS. Khái niệm page/block là chung, còn nội dung bên trong phụ thuộc loại relation.

---

## 5. PostgreSQL heap: hàng logic và phiên bản vật lý

### 5.1. Vì sao UPDATE không đơn giản ghi đè hàng cũ?

PostgreSQL sử dụng **MVCC (Multi-Version Concurrency Control)** để các giao dịch đọc/ghi đồng thời có thể quan sát phiên bản dữ liệu phù hợp với snapshot của mình.

Ở mức khái quát:

- INSERT tạo một phiên bản tuple mới.
- UPDATE thường tạo phiên bản tuple mới và đánh dấu phiên bản cũ đã bị thay thế theo quy tắc giao dịch.
- DELETE đánh dấu phiên bản cũ đã bị xóa đối với những snapshot phù hợp.
- Phiên bản cũ chưa thể được thu hồi ngay nếu còn giao dịch có thể cần nhìn thấy nó.

Ví dụ:

```sql
UPDATE shop.orders
SET status = 'CONFIRMED'
WHERE order_id = 1001;
```

Người dùng thấy một hàng có `status = 'CONFIRMED'`. Nhưng trong lưu trữ vật lý, PostgreSQL có thể giữ phiên bản cũ `OPEN` và phiên bản mới `CONFIRMED` trong các tuple khác nhau cho tới khi phiên bản cũ không còn cần thiết và được dọn.

Đây là lý do kích thước vật lý không nhất thiết giảm ngay sau UPDATE hoặc DELETE.

### 5.2. xmin, xmax và khả năng nhìn thấy

Tuple header PostgreSQL có thông tin giao dịch như:

- `xmin`: transaction ID tạo phiên bản tuple.
- `xmax`: thông tin transaction liên quan tới việc xóa/thay thế tuple; ý nghĩa chi tiết phụ thuộc trạng thái và cơ chế MVCC.

Không thể kết luận một tuple đã chết chỉ bằng cách nhìn một trường riêng lẻ mà bỏ qua snapshot, trạng thái transaction, freezing và quy tắc visibility. DBMS kết hợp các thông tin này để xác định phiên bản nào có thể được truy vấn nhìn thấy.

Các cột hệ thống như `xmin`, `xmax` và `ctid` hữu ích cho khảo sát, gỡ lỗi và học tập, nhưng không nên dùng làm khóa nghiệp vụ ổn định.

### 5.3. Quan sát CTID và phiên bản tuple

Trong PostgreSQL có thể đọc `ctid`:

```sql
SELECT
    order_id,
    status,
    ctid,
    xmin,
    xmax
FROM shop.orders
ORDER BY order_id;
```

Kết quả cho biết vị trí vật lý và metadata phiên bản mà PostgreSQL đang hiển thị cho các tuple được truy vấn. Giá trị giao dịch có thể được hiển thị dưới dạng ID hoặc biểu diễn đặc thù tùy phiên bản/cấu hình.

Có thể thử:

```sql
SELECT order_id, ctid, status
FROM shop.orders
WHERE order_id = 1001;

UPDATE shop.orders
SET status = 'CONFIRMED'
WHERE order_id = 1001;

SELECT order_id, ctid, status
FROM shop.orders
WHERE order_id = 1001;
```

CTID có thể đổi sau UPDATE, nhưng không nên dựa vào việc nó luôn đổi trong mọi trường hợp: PostgreSQL có thể thực hiện HOT update hoặc một số cơ chế tối ưu hóa. Điểm cần nhớ là **CTID không được cam kết là định danh bền vững**.

### 5.4. HOT update

PostgreSQL có thể thực hiện **Heap-Only Tuple (HOT) update** trong một số điều kiện, ví dụ cột được cập nhật không bị index tham chiếu và page hiện tại còn đủ chỗ. HOT giúp giảm việc tạo thêm entry ở các index liên quan.

HOT không phải điều ứng dụng được phép giả định cho mọi UPDATE. Việc có thực hiện hay không phụ thuộc cấu trúc index, page space, kiểu cập nhật và điều kiện của DBMS.

---

## 6. TOAST: lưu trữ giá trị lớn

### 6.1. Vì sao cần TOAST?

Một page có kích thước hữu hạn. Nếu một hàng chứa giá trị rất lớn như văn bản dài, JSON lớn hoặc BYTEA, việc giữ toàn bộ giá trị trong một tuple inline có thể làm tuple quá lớn so với giới hạn bố trí page.

PostgreSQL dùng cơ chế **TOAST (The Oversized-Attribute Storage Technique)** để xử lý các giá trị lớn:

- Nén giá trị nếu phù hợp.
- Lưu giá trị ngoài tuple chính (*out-of-line*) trong TOAST relation khi cần.
- Đặt tham chiếu trong tuple chính tới phần dữ liệu ngoài trang.

Không phải mọi cột hay mọi hàng đều được TOAST. Cơ chế áp dụng theo kiểu dữ liệu và chiến lược lưu trữ, khi kích thước tuple vượt ngưỡng xử lý.

### 6.2. Ví dụ với JSON lớn

```sql
CREATE TABLE shop.documents (
    document_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL,
    payload JSONB NOT NULL
);

INSERT INTO shop.documents(document_id, title, payload)
VALUES (
    1,
    'Tài liệu mẫu',
    jsonb_build_object(
        'description',
        repeat('noi dung dai ', 5000),
        'category',
        'guide'
    )
);
```

Giá trị JSONB lớn có thể được nén hoặc lưu ngoài tuple heap chính theo cơ chế TOAST. Câu lệnh SQL vẫn trả về giá trị `payload` bình thường; DBMS tự quản lý cách lưu.

### 6.3. TOAST relation là đối tượng lưu trữ riêng

Một bảng có thể có TOAST table và index TOAST tương ứng. Các đối tượng này do PostgreSQL quản lý; thường không thao tác trực tiếp hoặc tự ý drop.

Khi xem dung lượng, `pg_table_size` và `pg_total_relation_size` tính tới phần TOAST liên quan theo định nghĩa của các hàm này. Chỉ dùng `pg_relation_size` trên bảng chính có thể không phản ánh toàn bộ dung lượng mà bảng tiêu thụ.

### 6.4. Khi nào cần quan tâm TOAST?

- Bảng lưu JSONB, TEXT, XML hoặc BYTEA lớn.
- Truy vấn chỉ cần một số cột nhỏ nhưng bảng có nhiều thuộc tính lớn.
- Dung lượng bảng tăng nhanh.
- Cập nhật một giá trị lớn thường xuyên.
- Sao lưu, truyền dữ liệu hoặc truy vấn có chi phí đọc giá trị lớn.

Thiết kế nên cân nhắc tách dữ liệu lớn ít được truy cập khỏi các cột thường đọc nếu phù hợp với nghiệp vụ và workload. Không nên tách bảng chỉ vì thấy có TOAST; hãy đo truy vấn và dung lượng trước.

---

## 7. Index là cấu trúc lưu trữ riêng

### 7.1. Bảng và index có relation file riêng

Khi tạo:

```sql
CREATE INDEX idx_orders_customer
ON shop.orders(customer_id);
```

PostgreSQL tạo một relation lưu index. Index chứa khóa và thông tin định vị tuple heap phù hợp. Với B-tree, cấu trúc thường có page nội bộ và leaf page.

```mermaid
flowchart TB
    Q["WHERE customer_id = 42"]
    I["B-tree index<br/>customer_id"]
    L["Leaf entry<br/>key + heap TID"]
    H["Heap page<br/>tuple version"]
    Q --> I --> L --> H
```

Sơ đồ chỉ mô tả B-tree index phổ biến; các loại index khác như Hash, GiST, GIN, BRIN có tổ chức và cách truy cập khác nhau.

### 7.2. Index không chứa toàn bộ hàng theo mặc định

Index B-tree thường chứa giá trị khóa và TID trỏ tới tuple trong heap. Khi truy vấn cần các cột không có trong index, DBMS có thể phải đọc heap để lấy tuple.

Một số index hỗ trợ `INCLUDE` để lưu thêm cột không tham gia khóa tìm kiếm:

```sql
CREATE INDEX idx_orders_customer_cover
ON shop.orders(customer_id)
INCLUDE (created_at, status);
```

Index covering có thể giúp một số truy vấn tránh đọc heap khi các điều kiện cần thiết đáp ứng, nhưng không phải lúc nào cũng đảm bảo index-only scan. PostgreSQL còn cần xác định visibility phù hợp, thường dựa vào visibility map.

### 7.3. Index-only scan và visibility map

Visibility map ghi nhận thông tin page heap nào đã được xác nhận có các tuple hiển thị với mọi transaction đang hoạt động theo điều kiện của cơ chế này. Khi page đáp ứng điều kiện, PostgreSQL có thể tránh truy cập heap trong index-only scan ở nhiều trường hợp.

Nếu visibility map chưa đánh dấu page phù hợp, index-only scan có thể vẫn phải kiểm tra heap. Vì vậy, index có đủ các cột chưa đảm bảo hoàn toàn không đọc heap.

### 7.4. Index có chi phí

Mỗi index thêm dung lượng và có thể làm INSERT/UPDATE/DELETE tốn kém hơn vì DBMS phải duy trì cấu trúc chỉ mục. Một cột không cần tìm kiếm/sắp xếp không nhất thiết phải có index.

Khi khảo sát lưu trữ, cần xem cả bảng và index; chỉ đo kích thước bảng chính sẽ bỏ sót một phần đáng kể.

---

## 8. Các fork phụ trợ của relation trong PostgreSQL

PostgreSQL relation có thể có nhiều **fork**. Chúng là các luồng lưu trữ riêng gắn với relation, không phải bảng logic mới.

| Fork | Vai trò khái quát |
| --- | --- |
| `main` | Dữ liệu chính của relation, ví dụ heap tuple hoặc cấu trúc index |
| `fsm` | Free Space Map: thông tin hỗ trợ tìm page còn chỗ trống |
| `vm` | Visibility Map: thông tin visibility của heap page |
| `init` | Fork khởi tạo cho unlogged relation, dùng khi khôi phục sau crash theo hành vi của unlogged table |

### 8.1. Main fork

Đây là phần dữ liệu chính của relation. Với heap table, main fork chứa heap page; với index, main fork chứa các page của cấu trúc index.

### 8.2. Free Space Map

FSM giúp PostgreSQL ước lượng page nào có đủ chỗ trống để chèn tuple mới hoặc phiên bản tuple. FSM là thông tin phụ trợ có thể được cập nhật/bảo trì; nó không phải nguồn chân lý cuối cùng về từng byte còn trống.

### 8.3. Visibility Map

VM theo dõi một số trạng thái visibility của heap page để hỗ trợ VACUUM và index-only scan. Đây là metadata phụ trợ, không phải bản sao nội dung hàng.

### 8.4. Init fork

Unlogged table không ghi WAL cho dữ liệu theo cách logged table thông thường. PostgreSQL dùng init fork để khôi phục nội dung unlogged relation về trạng thái rỗng sau crash hoặc shutdown không sạch theo quy tắc của loại bảng này.

Unlogged table phù hợp với dữ liệu tạm có thể tái tạo, không phù hợp làm nơi lưu dữ liệu cần bảo đảm durability như bảng nghiệp vụ chính.

### 8.5. Kiểm tra kích thước từng fork

Có thể xem:

```sql
SELECT
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'main'))
        AS main_size,
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'fsm'))
        AS fsm_size,
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'vm'))
        AS vm_size;
```

Kết quả phụ thuộc bảng và trạng thái bảo trì. Một fork có thể chưa tồn tại hoặc có kích thước bằng 0; điều đó không nhất thiết biểu thị lỗi.

---

## 9. Buffer cache: từ tệp vào bộ nhớ

### 9.1. Vì sao cần buffer?

Đọc trực tiếp thiết bị lưu trữ cho mọi truy vấn sẽ tốn chi phí. PostgreSQL dùng **shared buffers** để giữ các page dữ liệu và index được truy cập gần đây. Hệ điều hành cũng có page cache riêng.

Một lần truy vấn có thể:

1. Tìm page trong shared buffers.
2. Nếu đã có, đọc từ buffer (*buffer hit*).
3. Nếu chưa có, yêu cầu đọc page; dữ liệu có thể được phục vụ từ OS cache hoặc phải lấy từ thiết bị lưu trữ.
4. Đặt page vào shared buffers và tiếp tục xử lý.

Do có nhiều tầng cache, không nên đồng nhất mọi lần đọc page vào shared buffers với một lần đọc vật lý từ SSD/HDD.

### 9.2. Kiểm tra kích thước shared_buffers

```sql
SHOW shared_buffers;
```

Tham số này biểu thị vùng bộ nhớ shared buffers PostgreSQL sử dụng. Nó không phải tổng bộ nhớ mà PostgreSQL dùng; còn có bộ nhớ cho sort, hash, backend, maintenance và các thành phần khác.

### 9.3. EXPLAIN (ANALYZE, BUFFERS)

Có thể khảo sát truy vấn:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, total_vnd
FROM shop.orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

Các thông tin buffer thường gồm:

- `shared hit`: page đã có trong shared buffers.
- `shared read`: page được đọc vào shared buffers trong quá trình thực thi.
- `shared dirtied`: page bị làm thay đổi/đánh dấu dirty.
- `shared written`: page được ghi ra trong quá trình đo theo ngữ nghĩa thống kê.

**`shared read` không chứng minh thiết bị vật lý đã đọc dữ liệu từ đĩa**; OS cache có thể đã cung cấp page. Hãy xem nó là thống kê tầng PostgreSQL buffer.

`EXPLAIN ANALYZE` thực thi truy vấn để đo. Với câu lệnh SELECT trong ví dụ, nó không thay đổi dữ liệu nghiệp vụ, nhưng vẫn tạo tải đọc và có thể ảnh hưởng hệ thống; không chạy tùy tiện trên production với truy vấn nặng.

### 9.4. Dirty page và ghi dữ liệu

Khi transaction sửa tuple, page trong shared buffers trở thành dirty. PostgreSQL ghi thông tin cần thiết vào WAL theo quy tắc write-ahead logging, rồi page dữ liệu có thể được ghi ra trong các đợt background writer/checkpoint hoặc theo nhu cầu vận hành.

Không phải mỗi UPDATE đều lập tức ghi toàn bộ page xuống thiết bị trước khi trả kết quả. WAL và checkpoint giúp DBMS cân bằng hiệu năng ghi với khả năng phục hồi sau sự cố.

---

## 10. WAL, checkpoint và độ bền dữ liệu

### 10.1. WAL là gì?

**Write-Ahead Log (WAL)** là nhật ký ghi trước của PostgreSQL. Nguyên tắc quan trọng:

> Thông tin phục hồi cần thiết phải được ghi vào WAL trước khi page dữ liệu tương ứng được ghi ra vùng lưu trữ chính.

WAL giúp PostgreSQL phục hồi trạng thái nhất quán sau crash và hỗ trợ replication/backup theo cơ chế tương ứng.

WAL **không phải bản sao đơn giản của tệp bảng**. WAL chứa record mô tả thay đổi ở mức phù hợp để phục hồi và replay.

### 10.2. Commit và durability

Khi transaction commit, PostgreSQL ghi commit record vào WAL. Với cấu hình đồng bộ thông thường, server đợi WAL được flush tới lưu trữ bền vững trước khi xác nhận commit thành công cho client. Hành vi cụ thể phụ thuộc các tham số như `synchronous_commit`, `fsync`, cấu hình replication và độ tin cậy của storage.

Nếu cấu hình giảm mức chờ ghi, có thể có cửa sổ mất một số giao dịch vừa được xác nhận khi hệ thống gặp sự cố nghiêm trọng. Vì vậy, độ bền dữ liệu là kết quả của cả DBMS lẫn cấu hình và thiết bị lưu trữ.

### 10.3. Checkpoint

Checkpoint là quá trình PostgreSQL đảm bảo các page dữ liệu đã thay đổi trước một mốc nhất định được ghi ra data files theo quy tắc của hệ thống, đồng thời tạo mốc phục hồi giúp giới hạn lượng WAL cần replay sau crash.

Checkpoint không có nghĩa “mọi dữ liệu chỉ được ghi ra đĩa ở checkpoint”; DBMS có thể ghi dirty page ở nhiều thời điểm khác nhau. WAL vẫn giữ vai trò bảo đảm thứ tự và phục hồi.

### 10.4. Data file và WAL có vai trò khác nhau

```mermaid
flowchart LR
    T["Transaction thay đổi tuple"]
    B["Shared buffer<br/>dirty page"]
    W["WAL record + commit record"]
    D["Data files<br/>heap / index pages"]
    R["Crash recovery<br/>replay WAL cần thiết"]
    T --> B
    T --> W
    W --> D
    B --> D
    W --> R
```

Sơ đồ rút gọn nhằm minh họa nguyên tắc. Trình tự ghi vật lý chi tiết có nhiều bước và phụ thuộc checkpoint, commit, fsync và cấu hình.

### 10.5. WAL không thay thế backup

WAL hỗ trợ phục hồi và point-in-time recovery khi kết hợp với base backup và lưu trữ WAL phù hợp. Nhưng chỉ giữ WAL mà không có base backup cần thiết thì chưa đủ để khôi phục toàn bộ database.

Một kế hoạch bảo vệ dữ liệu cần cân nhắc:

- Base backup nhất quán.
- Lưu trữ WAL liên tục nếu cần PITR.
- Kiểm thử restore định kỳ.
- Retention và vị trí lưu backup tách biệt.
- Mục tiêu RPO/RTO.
- Mã hóa, quyền truy cập và giám sát.

Không sao chép tùy tiện một vài tệp relation đang được server sử dụng để gọi đó là backup hợp lệ.

---

## 11. Tablespace và vị trí lưu trữ

### 11.1. Tablespace là gì?

Tablespace là cách PostgreSQL ánh xạ object tới một vùng lưu trữ trên filesystem. Nó cho phép quản trị viên phân bố dữ liệu giữa các vị trí lưu trữ khác nhau theo năng lực và chính sách.

Ví dụ tạo tablespace:

```sql
-- Cần quyền phù hợp; thư mục trên máy chủ phải tồn tại,
-- thuộc quyền sở hữu của tài khoản hệ điều hành chạy PostgreSQL.
CREATE TABLESPACE fast_storage
LOCATION '/srv/postgresql/fast_storage';
```

Ví dụ tạo bảng trong tablespace:

```sql
CREATE TABLE shop.audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
TABLESPACE fast_storage;
```

Đường dẫn ở trên là ví dụ Linux; trên Windows hoặc môi trường container/cloud, đường dẫn và quyền hệ điều hành khác nhau. Không chạy lệnh tạo tablespace nếu chưa có thư mục và quyền phù hợp trên máy chủ DBMS.

### 11.2. Tablespace không phải database riêng

Nhiều schema và database có thể dùng tablespace khác nhau tùy cấu hình. Tablespace không thay thế schema, không tạo namespace nghiệp vụ và không thay đổi quan hệ logic giữa bảng.

### 11.3. Tạo object và chuyển tablespace

Có thể chỉ định tablespace khi tạo bảng hoặc index. PostgreSQL cũng hỗ trợ chuyển một số relation sang tablespace khác bằng lệnh phù hợp, ví dụ:

```sql
ALTER TABLE shop.audit_events
SET TABLESPACE fast_storage;
```

Thao tác chuyển có thể cần khóa và I/O đáng kể vì DBMS phải di chuyển dữ liệu vật lý. Với bảng lớn, phải lập kế hoạch dung lượng, thời gian, backup và ảnh hưởng tới workload.

### 11.4. Không đặt index ở đâu cũng tự nhanh hơn

Đặt index trên thiết bị nhanh hơn có thể giúp workload phụ thuộc I/O, nhưng hiệu quả còn tùy cache, truy vấn, kích thước index, độ chọn lọc và đường truyền. Nếu dữ liệu đã nằm trong cache, khác biệt giữa hai thiết bị có thể không đáng kể.

Thiết kế tablespace là quyết định vận hành dựa trên đo đạc, không phải quy tắc “bảng ở ổ chậm, index ở ổ nhanh” áp dụng cho mọi hệ thống.

---

## 12. Đo kích thước bảng và index bằng SQL

PostgreSQL cung cấp nhiều hàm đo dung lượng. Cần hiểu mỗi hàm tính phần nào trước khi so sánh.

### 12.1. Kích thước main relation

```sql
SELECT
    pg_size_pretty(
        pg_relation_size('shop.orders'::regclass)
    ) AS main_relation_size;
```

`pg_relation_size` mặc định đo main fork của relation. Nó không phải tổng dung lượng bảng cộng toàn bộ index và TOAST.

### 12.2. Kích thước table storage

```sql
SELECT
    pg_size_pretty(pg_table_size('shop.orders'::regclass))
        AS table_storage_size;
```

`pg_table_size` tính dung lượng bảng cùng các thành phần lưu trữ phụ trợ liên quan như TOAST và các fork phụ trợ, nhưng không cộng các index thông thường của bảng.

### 12.3. Kích thước index

```sql
SELECT
    pg_size_pretty(pg_indexes_size('shop.orders'::regclass))
        AS indexes_size;
```

Hàm này đo tổng kích thước các index gắn với bảng.

### 12.4. Tổng dung lượng bảng

```sql
SELECT
    pg_size_pretty(pg_total_relation_size('shop.orders'::regclass))
        AS total_relation_size;
```

`pg_total_relation_size` bao gồm table storage và các index liên quan, hữu ích khi muốn ước lượng tổng dung lượng mà bảng tiêu thụ.

### 12.5. So sánh nhiều bảng

```sql
SELECT
    schemaname,
    relname AS table_name,
    pg_size_pretty(pg_table_size(relid)) AS table_size,
    pg_size_pretty(pg_indexes_size(relid)) AS indexes_size,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(relid) DESC;
```

Truy vấn này xếp bảng theo tổng dung lượng giảm dần. `pg_stat_user_tables` cung cấp các bảng người dùng mà thống kê hiện tại nhìn thấy; quyền, schema và trạng thái thống kê ảnh hưởng tập kết quả.

### 12.6. Ước lượng số page và số hàng

Catalog `pg_class` có các trường như `relpages` và `reltuples`:

```sql
SELECT
    c.oid::regclass AS relation_name,
    c.relpages,
    c.reltuples
FROM pg_class AS c
WHERE c.oid = 'shop.orders'::regclass;
```

Các giá trị này là **ước lượng thống kê**, không phải bộ đếm chính xác luôn được cập nhật sau mỗi thao tác. Chúng được làm mới bởi các hoạt động thống kê như ANALYZE và một số quy trình bảo trì. Không dùng `reltuples` thay cho `COUNT(*)` nếu cần số hàng chính xác theo snapshot truy vấn.

### 12.7. Kiểm tra đường dẫn và tablespace

```sql
SELECT
    c.oid::regclass AS relation_name,
    pg_relation_filepath(c.oid) AS relative_file_path,
    ts.spcname AS tablespace_name
FROM pg_class AS c
CROSS JOIN pg_database AS d
JOIN pg_tablespace AS ts
  ON ts.oid = COALESCE(NULLIF(c.reltablespace, 0), d.dattablespace)
WHERE c.oid = 'shop.orders'::regclass
  AND d.datname = current_database();
```

Truy vấn minh họa đường dẫn relation và tên tablespace hiệu lực. Nếu relation dùng tablespace mặc định của database, `reltablespace` bằng 0 và truy vấn lấy `dattablespace` của database hiện tại. Với object đặc thù hoặc partition, cần xác định đúng relation vật lý cần kiểm tra.

---

## 13. DML làm thay đổi lưu trữ vật lý như thế nào?

### 13.1. INSERT

Khi chèn hàng, PostgreSQL tìm page có đủ chỗ qua các cơ chế quản lý không gian trống, hoặc mở rộng relation thêm page khi cần. Tuple mới được tạo và index liên quan được cập nhật.

Ví dụ:

```sql
INSERT INTO shop.orders(
    order_id, customer_id, created_at, status, total_vnd
)
VALUES (
    1001, 42, NOW(), 'OPEN', 250000
);
```

Câu lệnh logic thêm một hàng; vật lý có thể cấp phát vị trí trong page hiện có hoặc page mới. Ứng dụng không được giả định ID hay thứ tự hàng quyết định vị trí page.

### 13.2. UPDATE

UPDATE có thể tạo phiên bản tuple mới. Nếu giá trị cập nhật làm tuple lớn hơn, nó có thể không còn vừa page cũ; DBMS có thể đặt phiên bản mới ở nơi khác. Các index cũng có thể cần cập nhật tùy cột bị thay đổi và khả năng HOT.

Vì vậy, UPDATE hàng loạt có thể làm dung lượng heap/index tăng đáng kể trước khi bảo trì thu hồi không gian.

### 13.3. DELETE

DELETE đánh dấu tuple không còn nhìn thấy đối với các snapshot phù hợp; không nhất thiết lập tức xóa byte tuple khỏi tệp. Page có thể giữ không gian của tuple chết cho tới khi VACUUM xử lý.

Đây là lý do `DELETE FROM ...` xóa nhiều hàng nhưng kích thước tệp không giảm tương ứng ngay lập tức.

### 13.4. TRUNCATE

`TRUNCATE` loại bỏ toàn bộ hàng của bảng bằng cơ chế nhanh hơn DELETE từng hàng trong nhiều tình huống:

```sql
TRUNCATE TABLE shop.staging_events;
```

Nó có ngữ nghĩa khóa và transaction riêng, có thể bị ràng buộc bởi FK hoặc cần tùy chọn CASCADE với bảng tham chiếu tùy trường hợp. Không dùng TRUNCATE thay DELETE khi cần trigger/ghi nhận từng hàng hoặc khi muốn giữ dữ liệu theo điều kiện.

---

## 14. VACUUM, bloat và tái tổ chức dữ liệu

### 14.1. Vì sao cần VACUUM?

Do MVCC, heap có thể tích lũy tuple version cũ hoặc chết sau UPDATE/DELETE. VACUUM giúp:

- Thu hồi tuple chết khi không còn snapshot cần chúng.
- Đánh dấu không gian có thể tái sử dụng.
- Cập nhật visibility map.
- Hỗ trợ chống wraparound thông qua các quy trình freeze.
- Giảm một số ảnh hưởng của dữ liệu cũ tới truy vấn và vận hành.

Autovacuum thường tự chạy dựa trên ngưỡng và thống kê; DBA cần theo dõi để tránh bảng có tốc độ cập nhật cao tích lũy quá nhiều tuple chết.

### 14.2. VACUUM không đồng nghĩa thu nhỏ file

```sql
VACUUM shop.orders;
```

VACUUM thông thường chủ yếu làm không gian bên trong relation có thể tái sử dụng. Nó không nhất thiết trả toàn bộ vùng trống về hệ điều hành hoặc làm file nhỏ đi ngay.

Ví dụ, sau khi xóa nhiều hàng, page vẫn có thể nằm trong relation để INSERT tương lai tái sử dụng.

### 14.3. VACUUM FULL

```sql
VACUUM FULL shop.orders;
```

`VACUUM FULL` viết lại bảng để thu hồi không gian và thường làm relation nhỏ hơn, nhưng cần khóa mạnh (ACCESS EXCLUSIVE), có thể chặn truy cập và cần thêm dung lượng tạm trong lúc rewrite. Nó không phải lệnh nên chạy thường xuyên hoặc tùy tiện trên bảng production lớn.

Sau rewrite, CTID và vị trí vật lý của tuple thay đổi. Index và các cấu trúc liên quan được xử lý theo cơ chế rewrite của PostgreSQL.

### 14.4. CLUSTER

`CLUSTER` có thể viết lại bảng theo thứ tự của một index được chọn:

```sql
CLUSTER shop.orders USING idx_orders_customer_created;
```

Thao tác này có thể giúp một số workload đọc các hàng gần nhau theo khóa index. Tuy nhiên:

- Nó là thao tác rewrite và có yêu cầu khóa đáng kể.
- Trật tự vật lý không được duy trì tuyệt đối sau các lần ghi tiếp theo.
- Nó không thay thế `ORDER BY` trong SQL.
- Cần đánh giá chi phí, dung lượng và tác động tới hệ thống.

### 14.5. Theo dõi tuple chết và autovacuum

Có thể khảo sát thống kê:

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    last_analyze,
    last_autoanalyze
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC;
```

`n_live_tup` và `n_dead_tup` là số liệu ước lượng thống kê. Chúng hữu ích để phát hiện xu hướng, không phải phép đếm chính xác từng tuple tại mọi thời điểm.

---

## 15. Heap organization, thứ tự vật lý và phân vùng

### 15.1. Heap table không tự được sắp theo khóa chính

PostgreSQL thường lưu bảng thông thường theo kiểu heap. Heap không bảo đảm các tuple được đặt theo `PRIMARY KEY`, `created_at` hay thứ tự INSERT.

Ngay cả khi một truy vấn thường trả hàng theo ID trong môi trường thử nghiệm, không có `ORDER BY` thì SQL vẫn không bảo đảm thứ tự.

Index có thể giúp tìm hàng theo khóa nhưng không biến heap thành danh sách logic đã sắp.

### 15.2. Partitioned table có nhiều relation vật lý

```sql
CREATE TABLE shop.events (
    event_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload JSONB
) PARTITION BY RANGE (occurred_at);

CREATE TABLE shop.events_2026_12
PARTITION OF shop.events
FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');
```

Bảng cha `shop.events` là partitioned table; dữ liệu cụ thể được lưu ở các partition. Mỗi partition là relation có storage riêng. Khi đo dung lượng, phải xem các partition vật lý; chỉ đo bảng cha có thể không phản ánh tổng dung lượng dữ liệu.

Index trên partitioned table có thể có cấu trúc index tương ứng ở các partition, tùy cách tạo và phiên bản PostgreSQL.

### 15.3. Lợi ích và chi phí của partitioning

Partitioning có thể giúp:

- Loại partition không liên quan trong truy vấn có điều kiện phù hợp (*partition pruning*).
- Quản lý dữ liệu theo thời gian hoặc phạm vi.
- Drop/detach một partition cũ nhanh hơn xóa từng hàng trong một số kịch bản.
- Phân bố lưu trữ và bảo trì theo nhóm.

Nhưng partitioning làm tăng số relation, index và metadata cần quản lý. Không phải bảng lớn nào cũng cần partition; thiết kế phải dựa vào truy vấn, chính sách retention và thao tác quản trị thực tế.

---

## 16. Sao lưu, phục hồi và an toàn ở tầng vật lý

### 16.1. Vì sao không được tự sửa relation file?

Tệp PostgreSQL chứa cấu trúc nhị phân và metadata nội bộ. Sửa byte trực tiếp có thể làm sai:

- Page header và checksum.
- Line pointer và tuple header.
- Index pointer.
- Transaction visibility.
- WAL consistency.
- Catalog metadata và dependency.

Ngay cả khi chỉ muốn “xóa một hàng” bằng cách chỉnh tệp, thao tác có thể làm hỏng relation hoặc database. Mọi thay đổi dữ liệu phải đi qua SQL hoặc công cụ quản trị được hỗ trợ.

### 16.2. Logical backup và physical backup

**Logical backup** xuất đối tượng và dữ liệu qua định dạng logic, ví dụ công cụ `pg_dump`. Nó hữu ích cho di chuyển, khôi phục chọn lọc và chuyển giữa một số phiên bản/kiến trúc phù hợp.

**Physical backup** sao lưu cấu trúc tệp của cluster theo quy trình nhất quán, thường kết hợp base backup và WAL khi cần point-in-time recovery. Công cụ `pg_basebackup` là một lựa chọn của PostgreSQL.

Hai loại backup có mục tiêu và giới hạn khác nhau; không thể thay thế hoàn toàn cho nhau trong mọi kế hoạch.

### 16.3. Restore mới chứng minh backup dùng được

Một file backup tồn tại không chứng minh có thể phục hồi. Cần:

1. Khôi phục vào môi trường thử nghiệm cô lập.
2. Kiểm tra database, schema và object.
3. Chạy truy vấn nghiệp vụ mẫu.
4. Kiểm tra ràng buộc, index, quyền và extension.
5. Đo thời gian restore so với RTO.
6. Xác nhận dữ liệu phục hồi đạt mốc RPO mong muốn.

### 16.4. Lưu trữ và mã hóa

Dữ liệu ở tầng vật lý có thể chứa thông tin cá nhân, bí mật kinh doanh hoặc thông tin xác thực. Cần kiểm soát:

- Quyền hệ điều hành với data directory.
- Quyền truy cập tablespace và backup.
- Mã hóa thiết bị/volume hoặc backup theo chính sách.
- Mã hóa kết nối giữa client và DBMS.
- Quản lý khóa mã hóa và quy trình xoay vòng.
- Xóa an toàn hoặc hết hạn backup theo retention.
- Giám sát truy cập và thao tác quản trị.

Mã hóa ổ đĩa không thay thế phân quyền SQL; phân quyền SQL cũng không thay thế bảo vệ file và backup ở hệ điều hành.

---

## 17. Một quy trình khảo sát lưu trữ bảng trong PostgreSQL

Khi một bảng lớn lên hoặc truy vấn chậm, có thể khảo sát theo trình tự.

### Bước 1 — Xác nhận đối tượng logic

```sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema,
    'shop.orders'::regclass AS relation_name;
```

Xác nhận đúng database và relation, tránh đo nhầm object cùng tên ở schema khác.

### Bước 2 — Kiểm tra kích thước các phần

```sql
SELECT
    pg_size_pretty(pg_relation_size('shop.orders'::regclass))
        AS main_fork,
    pg_size_pretty(pg_table_size('shop.orders'::regclass))
        AS table_with_toast_aux,
    pg_size_pretty(pg_indexes_size('shop.orders'::regclass))
        AS indexes,
    pg_size_pretty(pg_total_relation_size('shop.orders'::regclass))
        AS total;
```

So sánh dung lượng heap/table storage với index để xác định phần nào chiếm nhiều không gian.

### Bước 3 — Kiểm tra đường dẫn và fork

```sql
SELECT
    pg_relation_filepath('shop.orders'::regclass) AS relation_path,
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'main'))
        AS main_size,
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'fsm'))
        AS fsm_size,
    pg_size_pretty(pg_relation_size('shop.orders'::regclass, 'vm'))
        AS vm_size;
```

Đây là thông tin phục vụ khảo sát; không thao tác trực tiếp lên file tại đường dẫn trả về.

### Bước 4 — Kiểm tra thống kê và dead tuples

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_autovacuum,
    last_autoanalyze
FROM pg_stat_user_tables
WHERE schemaname = 'shop'
  AND relname = 'orders';
```

Nếu dead tuples tăng cao, xem tốc độ ghi, autovacuum thresholds, transaction dài và trạng thái bảo trì trước khi quyết định VACUUM.

### Bước 5 — Xem kế hoạch truy vấn

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, total_vnd
FROM shop.orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

Xem scan type, index condition, số hàng ước lượng/thực tế và buffer hit/read. Sau đó mới quyết định cần index, thay đổi truy vấn, partition hay tăng cache.

### Bước 6 — Kiểm tra thay đổi sau bảo trì

Sau VACUUM, REINDEX, CLUSTER hoặc migration:

- Đo lại dung lượng.
- Chạy lại truy vấn đại diện.
- Kiểm tra lock và lỗi ứng dụng.
- Xác nhận dữ liệu và constraint.
- Ghi nhận thay đổi vào tài liệu vận hành.

Không đánh giá thành công chỉ bằng kích thước file giảm; phải xem hiệu năng, tính đúng đắn và khả năng phục hồi.

---

## 18. Các hiểu lầm thường gặp

| Hiểu lầm | Thực tế | Cách hiểu đúng |
| --- | --- | --- |
| Một bảng luôn tương ứng một tệp | Relation có thể có nhiều segment, fork và TOAST | Phân biệt logical table với các relation/file vật lý |
| Một hàng SQL luôn là một tuple vật lý duy nhất | MVCC có thể giữ nhiều phiên bản tuple | Hàng logic và phiên bản vật lý khác nhau |
| Bảng được lưu theo PRIMARY KEY | Heap không bảo đảm thứ tự vật lý theo khóa | Dùng ORDER BY cho thứ tự kết quả |
| Page DBMS là sector đĩa | DB page, OS page và disk sector khác lớp | Không đồng nhất kích thước các đơn vị |
| UPDATE ghi đè ngay tuple cũ | Thường tạo phiên bản mới theo MVCC | Hiểu tuple cũ/mới và VACUUM |
| DELETE làm file nhỏ ngay | Tuple chết cần được dọn; không gian có thể tái sử dụng | Phân biệt reclaim nội bộ và trả dung lượng cho OS |
| VACUUM thường luôn thu nhỏ file | Chủ yếu làm không gian tái sử dụng | VACUUM FULL là rewrite có khóa và chi phí |
| CTID là ID bền vững | CTID là vị trí vật lý có thể đổi | Dùng khóa chính |
| Index chứa nguyên hàng | Index thường lưu khóa và tham chiếu heap, tùy loại | Đọc kế hoạch và hiểu index-only scan |
| Index-only scan luôn không đọc heap | Visibility map có thể buộc heap fetch | Xem actual plan và heap fetch |
| pg_relation_size là tổng dung lượng bảng | Chủ yếu đo fork được chỉ định, mặc định main | So sánh table_size, indexes_size và total |
| shared read luôn là đọc SSD | OS cache có thể cung cấp page | Phân biệt buffer read với I/O vật lý |
| WAL là bản backup của bảng | WAL là log phục hồi/thay đổi | Kết hợp base backup và WAL theo chiến lược |
| Có file backup là chắc chắn restore được | Backup có thể lỗi hoặc thiếu WAL | Kiểm thử restore định kỳ |
| Tablespace là schema/database | Tablespace là vị trí lưu trữ logic | Phân biệt namespace và storage placement |
| Partitioned table cha chứa toàn bộ dữ liệu | Partition lưu relation vật lý riêng | Đo cả các partition |
| Tệp relation có thể sửa bằng hex editor | Có thể làm hỏng page, index, WAL consistency | Chỉ dùng SQL/công cụ được hỗ trợ |

## 19. Bài tập vận dụng

Các bài sau dùng PostgreSQL và các khái niệm trong bài.

### Bài 1 — Phân biệt logic và vật lý

Một bảng `customers(customer_id, full_name, email)` có 1 triệu hàng.

**Câu hỏi:** Bảng logic có nhất thiết là một tệp không? Có thể gồm những phần lưu trữ nào?

**Gợi ý:** Không. Trong PostgreSQL có heap relation với nhiều page/segment, các index riêng, có thể có TOAST relation và các fork phụ trợ.

### Bài 2 — Ước lượng số page

PostgreSQL trả `SHOW block_size` là 8192. Một relation main fork có kích thước 8 MiB.

**Yêu cầu:** Ước lượng số page main fork nếu kích thước chia hết cho block size.

**Gợi ý:** `8 MiB = 8 × 1024 × 1024 byte`; chia cho 8192 byte/page được **1024 page**. Đây là số page vật lý theo kích thước main fork, không phải số hàng.

### Bài 3 — Vì sao CTID thay đổi?

Một hàng có `ctid = (12,4)`. Sau UPDATE, truy vấn thấy `ctid = (12,7)`.

**Câu hỏi:** Có thể kết luận hàng logic đã đổi ID không? Vì sao không dùng CTID làm khóa ngoại?

**Gợi ý:** Không. CTID định vị tuple version vật lý. UPDATE có thể tạo tuple mới; CTID không ổn định và không phải khóa nghiệp vụ.

### Bài 4 — UPDATE và dung lượng

Một bảng thường xuyên cập nhật trạng thái. Dung lượng heap tăng dù số hàng logic gần như không đổi.

**Câu hỏi:** Giải thích theo MVCC và nêu vai trò VACUUM.

**Gợi ý:** UPDATE tạo phiên bản mới; phiên bản cũ còn tồn tại khi snapshot cần. VACUUM dọn tuple chết khi an toàn và cho phép tái sử dụng không gian.

### Bài 5 — Chọn hàm đo dung lượng

Bạn muốn biết tổng dung lượng mà bảng tiêu thụ, gồm index và TOAST.

**Yêu cầu:** Chọn hàm PostgreSQL thích hợp trong nhóm `pg_relation_size`, `pg_table_size`, `pg_indexes_size`, `pg_total_relation_size`.

**Gợi ý:** Dùng `pg_total_relation_size`. Có thể dùng các hàm còn lại để phân tích từng thành phần.

### Bài 6 — Page không phải hàng

Một bảng có 50.000 hàng và page size 8 KiB.

**Câu hỏi:** Có thể chia 50.000 cho một số cố định để biết chính xác số page không?

**Gợi ý:** Không, nếu chưa biết kích thước tuple thực tế, header, NULL bitmap, alignment, TOAST, free space và tuple version.

### Bài 7 — Main fork và index

Một bảng có main fork 500 MiB và indexes 900 MiB.

**Câu hỏi:** Vì sao tổng dung lượng có thể lớn hơn heap? Nên kiểm tra gì trước khi xóa index?

**Gợi ý:** Index là relation lưu trữ riêng và có thể lớn hơn heap. Kiểm tra workload, query plan, tính duy nhất/constraint phụ thuộc và mục đích từng index trước khi loại bỏ.

### Bài 8 — Shared buffer

`EXPLAIN (ANALYZE, BUFFERS)` cho thấy `shared read=100`.

**Câu hỏi:** Có thể khẳng định SSD đã đọc vật lý đúng 100 page không?

**Gợi ý:** Không. Đó là số block PostgreSQL phải đọc vào shared buffers; OS cache có thể phục vụ mà không cần đọc thiết bị.

### Bài 9 — VACUUM và VACUUM FULL

Sau khi DELETE 70% hàng, kích thước tệp không giảm. Nhóm vận hành đề xuất VACUUM FULL ngay trên giờ cao điểm.

**Câu hỏi:** Giải thích vì sao file chưa giảm và rủi ro của VACUUM FULL.

**Gợi ý:** VACUUM thường giúp tái sử dụng không gian nội bộ, không nhất thiết trả file space về OS. VACUUM FULL rewrite, cần khóa ACCESS EXCLUSIVE và có thể chặn workload; cần lập kế hoạch.

### Bài 10 — TOAST

Một bảng lưu tài liệu JSONB lớn và truy vấn danh sách chỉ cần ID cùng trạng thái.

**Câu hỏi:** Giá trị JSONB có thể được lưu thế nào? Có nên đo riêng TOAST không?

**Gợi ý:** PostgreSQL có thể nén hoặc lưu out-of-line trong TOAST relation. `pg_table_size`/`pg_total_relation_size` giúp tính dung lượng liên quan; chỉ đo main fork có thể thiếu.

### Bài 11 — Tablespace

Một nhóm muốn chuyển bảng audit sang volume khác.

**Yêu cầu:** Giải thích tablespace và nêu những điều cần kiểm tra trước khi tạo/chuyển.

**Gợi ý:** Tablespace ánh xạ object tới vị trí lưu trữ; kiểm tra đường dẫn trên server, quyền OS, dung lượng, I/O, backup, lock và khả năng phục hồi.

### Bài 12 — Partitioned table

Bảng cha `events` chia theo tháng thành 12 partition. Hàm đo dung lượng bảng cha cho kết quả nhỏ.

**Câu hỏi:** Vì sao? Cần đo những object nào?

**Gợi ý:** Bảng cha partitioned không lưu tuple như partition; dữ liệu ở các relation con. Đo từng partition và index tương ứng rồi tổng hợp.

### Bài 13 — WAL và backup

Một tổ chức chỉ lưu các tệp WAL nhưng không có base backup.

**Câu hỏi:** Có đủ để khôi phục cluster không? Cần thêm gì?

**Gợi ý:** Không. Cần base backup phù hợp và chuỗi WAL liên tục theo phạm vi phục hồi mong muốn, cùng quy trình restore đã kiểm thử.

### Bài 14 — Đọc một kế hoạch

Một truy vấn có `Index Scan` và `shared hit=500`, `shared read=5`.

**Câu hỏi:** Diễn giải hai loại buffer như thế nào? Có thể kết luận truy vấn không dùng đĩa không?

**Gợi ý:** 500 page được tìm thấy trong shared buffers; 5 page được đọc vào shared buffers. Không thể kết luận tuyệt đối về I/O vật lý do OS cache và tầng storage.

---

## 20. Bảng kiểm khi khảo sát lưu trữ vật lý

| Câu hỏi | Bằng chứng cần thu thập |
| --- | --- |
| Đang đo đúng database/schema/relation? | Tên đầy đủ và OID/`regclass` |
| Đây là heap, index hay partition? | Loại relation và catalog |
| Kích thước block của DBMS là bao nhiêu? | `SHOW block_size` |
| Main fork lớn bao nhiêu? | `pg_relation_size` |
| TOAST và fork phụ trợ chiếm bao nhiêu? | `pg_table_size`, đo fork và catalog liên quan |
| Index chiếm bao nhiêu? | `pg_indexes_size` và danh sách index |
| Tổng dung lượng relation là bao nhiêu? | `pg_total_relation_size` |
| Có nhiều tuple chết? | Thống kê dead tuples, autovacuum và workload |
| Truy vấn đang dùng heap/index thế nào? | `EXPLAIN (ANALYZE, BUFFERS)` |
| Có đọc nhiều page hay cache hit tốt? | Buffer metrics và quan sát OS/storage |
| Bảng có TOAST hoặc partition không? | Metadata và relation con |
| Tablespace và filesystem có đủ dung lượng? | Catalog, giám sát hệ điều hành |
| WAL/backup có đáp ứng RPO/RTO? | Chính sách backup, WAL archive và restore test |
| Thay đổi có cần rewrite/lock? | Kế hoạch DDL và thử nghiệm quy mô tương tự |
| Có thể phục hồi sau thao tác bảo trì? | Backup và diễn tập restore |

## 21. Ghi nhớ

- **Bảng là mô hình logic; tệp, page và tuple là cách DBMS tổ chức vật lý.** Một bảng không nhất thiết là một tệp, và một hàng logic có thể có nhiều phiên bản vật lý.
- **Page/block là đơn vị quản lý lưu trữ của DBMS.** PostgreSQL thường dùng block 8 KiB theo cấu hình build mặc định, nhưng phải kiểm tra trên hệ thống cụ thể.
- **Heap page có header, line pointer, free space và tuple data.** Index page và các loại relation khác có cấu trúc riêng.
- **MVCC tạo và quản lý nhiều phiên bản tuple.** VACUUM giúp thu hồi phiên bản chết khi an toàn; VACUUM thường không đồng nghĩa thu nhỏ file.
- **TOAST xử lý giá trị lớn; index, FSM, VM và các fork là những thành phần lưu trữ phụ trợ.**
- **WAL, data files và buffer cache có vai trò khác nhau.** WAL hỗ trợ durability/recovery, data files giữ page, buffer cache giảm I/O.
- **Không sửa tệp nội bộ bằng tay.** Dùng SQL, catalog, backup/restore và công cụ quản trị được hỗ trợ.
- **Đo trước khi tối ưu.** Kết hợp `pg_relation_size`, `pg_table_size`, `pg_indexes_size`, `pg_total_relation_size`, thống kê và `EXPLAIN (ANALYZE, BUFFERS)` để hiểu dung lượng và hành vi truy vấn.

Hiểu con đường từ **bảng logic đến tệp, trang dữ liệu và bản ghi vật lý** giúp người học kết nối mô hình quan hệ và SQL với chỉ mục, giao dịch, truy cập đồng thời, lưu trữ, sao lưu và vận hành DBMS. Đây là nền tảng để đưa ra quyết định thiết kế và tối ưu dữ liệu có cơ sở trong **DATABASE_FUNDAMENTALS**.
