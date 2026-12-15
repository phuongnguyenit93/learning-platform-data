# Chỉ mục có tổ chức dữ liệu và chỉ mục phụ: khác biệt theo hệ quản trị

Khi tạo khóa chính cho một bảng, nhiều người nghĩ rằng các hàng của bảng sẽ tự động được lưu theo thứ tự khóa chính. Điều đó đúng với một số mô hình lưu trữ, nhưng không đúng với mọi hệ quản trị cơ sở dữ liệu. PostgreSQL mặc định lưu hàng trong heap và dùng chỉ mục để tìm vị trí hàng; InnoDB của MySQL tổ chức dữ liệu bảng theo clustered index; SQL Server có thể tổ chức hàng ở mức lá của clustered index hoặc lưu bảng dưới dạng heap; Oracle hỗ trợ cả heap-organized table và index-organized table (IOT).

Sự khác biệt này ảnh hưởng đến cách DBMS tìm hàng, cách chỉ mục phụ trỏ về dữ liệu, chi phí ghi, kích thước index và cách chọn khóa chính. Một chỉ mục không chỉ là cấu trúc giúp tìm kiếm nhanh; trong một số hệ quản trị, chỉ mục chính còn là nơi lưu chính các hàng dữ liệu.

Bài học thuộc chương **Chỉ mục** của học phần **DATABASE_FUNDAMENTALS**. Trong phạm vi xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và kho dữ liệu, bài học tập trung vào mối quan hệ giữa tổ chức dữ liệu của bảng và các chỉ mục phụ trong từng DBMS. Ví dụ dùng PostgreSQL, MySQL InnoDB, Microsoft SQL Server và Oracle Database; cú pháp và khả năng cụ thể phụ thuộc phiên bản.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt heap-organized table, clustered index và index-organized table.
2. Giải thích chỉ mục phụ (secondary index) lưu khóa tìm kiếm và row locator như thế nào.
3. So sánh cách PostgreSQL, MySQL InnoDB, SQL Server và Oracle tổ chức dữ liệu bảng.
4. Phân biệt primary key với clustered index; hiểu vì sao hai khái niệm không đồng nghĩa ở mọi DBMS.
5. Giải thích cách một truy vấn đi từ secondary index tới hàng dữ liệu.
6. Hiểu covering index, INCLUDE column và index-only access.
7. Đánh giá tác động của khóa chính tới kích thước, fan-out và chi phí duy trì secondary index.
8. Chọn khóa và index theo mẫu truy vấn, thứ tự sắp xếp và workload đọc/ghi.
9. Nhận diện các giả định sai khi chuyển schema giữa các hệ quản trị.
10. Đọc kế hoạch truy vấn và thiết kế thử nghiệm để kiểm chứng hiệu quả chỉ mục.

## 2. Thuật ngữ nền tảng

### 2.1. Tổ chức dữ liệu của bảng

**Table organization** mô tả cách DBMS bố trí các hàng của bảng trong các page/block và cách xác định vị trí của hàng. Một số cách tổ chức phổ biến:

- **Heap-organized:** hàng được lưu trong vùng dữ liệu riêng; không cam kết thứ tự vật lý theo một khóa. Chỉ mục thường lưu khóa tìm kiếm cùng địa chỉ/row locator để tìm hàng.
- **Clustered-index organized:** các hàng dữ liệu được lưu ở mức lá của một cấu trúc B-tree theo khóa clustered. Khóa này quyết định thứ tự logic của cấu trúc lưu trữ.
- **Index-organized table (IOT):** toàn bộ hàng được lưu trong cấu trúc B-tree theo khóa chính; đây là thuật ngữ cụ thể của Oracle.

“Clustered” nói về cách tổ chức dữ liệu, không có nghĩa mọi truy vấn đều nhanh hơn hoặc mọi hàng được đọc tuần tự trên đĩa trong mọi tình huống.

### 2.2. Chỉ mục chính và chỉ mục phụ

Trong bài học:

- **Chỉ mục tổ chức dữ liệu (data-organizing index):** cấu trúc index đồng thời chứa các hàng dữ liệu hoặc là cấu trúc chính để truy cập chúng.
- **Chỉ mục phụ (secondary index):** cấu trúc index bổ sung trên một hoặc nhiều cột khác, dùng để tìm một nhóm hàng theo access path khác với cấu trúc tổ chức chính.

Tên gọi “primary index” có thể mang nghĩa khác nhau giữa sách giáo khoa và sản phẩm DBMS. Không nên tự động đồng nhất nó với PRIMARY KEY constraint. Bài này dùng thuật ngữ mô tả chức năng để tránh nhập nhằng.

### 2.3. Primary key không luôn là clustered key

PRIMARY KEY là ràng buộc toàn vẹn: giá trị phải duy nhất và không NULL. Clustered index là lựa chọn tổ chức lưu trữ ở những hệ quản trị hỗ trợ. Một bảng có thể:

- Có PRIMARY KEY được tổ chức clustered.
- Có PRIMARY KEY là nonclustered, trong khi một index khác là clustered.
- Có PRIMARY KEY nhưng vẫn là heap-organized table.
- Có IOT, nơi khóa chính định hướng cấu trúc lưu trữ.

Do đó, khi thiết kế schema đa hệ quản trị, cần kiểm tra semantics của từng engine thay vì suy luận từ tên constraint.

### 2.4. Row locator

Row locator là thông tin cho phép index xác định hàng dữ liệu:

- PostgreSQL thường dùng tuple identifier (TID/ctid) để định vị tuple trong heap.
- SQL Server heap dùng RID; clustered table dùng clustered key làm row locator cho nonclustered index.
- InnoDB dùng giá trị primary key trong leaf entry của secondary index để tìm hàng ở clustered index.
- Oracle heap table dùng ROWID; IOT dùng logical rowid cho các secondary index.

Row locator khác nhau là một trong những lý do index phụ có kích thước và chi phí khác nhau giữa DBMS.

### 2.5. Secondary index không nhất thiết luôn là B-tree

Trong bài này, các ví dụ chủ yếu dùng B-tree vì đây là cấu trúc phổ biến cho equality lookup, range scan và ORDER BY. Một DBMS còn có thể cung cấp hash, bitmap, inverted hoặc spatial indexes với cách lưu và định vị khác. Thuật ngữ secondary index mô tả vai trò của access path bổ sung, không khẳng định cấu trúc vật lý của nó luôn là B-tree.

## 3. Hai mô hình cơ bản

### 3.1. Heap table với secondary indexes

Trong mô hình heap, bảng và index là các cấu trúc riêng:

1. Hàng được lưu trong heap pages.
2. Index B-tree lưu khóa và row locator.
3. Truy vấn tìm khóa trong index.
4. DBMS dùng row locator để truy cập hàng trong heap.

Minh họa luồng truy cập:

~~~mermaid
flowchart LR
    Q["SELECT ... WHERE email = ?"] --> I["Secondary B-tree"]
    I --> K["Key + row locator"]
    K --> H["Heap page"]
    H --> R["Data row"]
~~~

Ưu điểm là bảng không phải duy trì thứ tự vật lý theo một khóa duy nhất; có thể tạo nhiều index độc lập. Nhược điểm là truy vấn qua index thường cần thêm bước đọc heap, có thể phát sinh random I/O khi các hàng nằm rải rác.

### 3.2. Bảng được tổ chức bởi B-tree

Trong clustered-index table hoặc IOT:

1. Cấu trúc B-tree chính chứa các hàng dữ liệu ở leaf level.
2. Khóa tổ chức quyết định đường tìm kiếm tới hàng.
3. Index phụ chứa khóa phụ và một locator để tìm hàng trong cấu trúc chính.

~~~mermaid
flowchart LR
    Q["SELECT ... WHERE email = ?"] --> S["Secondary B-tree"]
    S --> L["Secondary key + primary/clustered locator"]
    L --> P["Primary / clustered B-tree"]
    P --> R["Data row at leaf"]
~~~

Mô hình này có thể giảm một số lần truy cập khi tìm hàng theo khóa chính và giúp range scan theo clustered key hiệu quả. Tuy nhiên, mọi secondary index phải mang đủ thông tin định vị hàng; khóa tổ chức rộng có thể làm index phụ lớn hơn.

### 3.3. So sánh tổng quát

| Thuộc tính | Heap + index phụ | Clustered/IOT |
|---|---|---|
| Hàng dữ liệu | Nằm trong heap/table segment riêng | Nằm ở leaf của cấu trúc index chính |
| Khóa tổ chức | Không có thứ tự vật lý bắt buộc | Có một khóa tổ chức chính |
| Truy vấn qua index phụ | Tìm row locator rồi đọc heap | Tìm locator rồi tra cấu trúc chính |
| Range scan theo khóa tổ chức | Tùy clustering vật lý và index | Thường có lợi do leaf có thứ tự theo khóa |
| Chi phí index phụ | Phụ thuộc locator của heap/table | Phụ thuộc locator tới clustered/IOT key |
| Cập nhật khóa tổ chức | Không nhất thiết di chuyển hàng theo khóa | Có thể phải di chuyển hàng trong cấu trúc chính |
| Hạn chế chính | Có thể cần thêm heap lookup | Khóa tổ chức ảnh hưởng toàn bộ index phụ |

Không có mô hình nào thắng trong mọi workload. Cần xét kích thước bảng, phân bố dữ liệu, tính chọn lọc, mẫu truy vấn, tỷ lệ cập nhật và khả năng cache.

## 4. Cách các hệ quản trị tổ chức bảng

### 4.1. PostgreSQL: heap table và index TID

PostgreSQL mặc định dùng heap table. Khi tạo PRIMARY KEY, PostgreSQL tạo unique B-tree index để kiểm tra duy nhất và hỗ trợ tìm kiếm, nhưng hàng vẫn nằm trong heap; PRIMARY KEY không tự biến bảng thành clustered table.

Ví dụ:

~~~sql
CREATE TABLE public.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

CREATE INDEX ix_orders_customer_date
ON public.orders (customer_id, ordered_at DESC);
~~~

Index trên customer_id, ordered_at lưu khóa và TID trỏ tới tuple trong heap. Khi truy vấn cần cột không có trong index, PostgreSQL có thể phải đọc heap để lấy dữ liệu.

**Index-only scan** là tối ưu khác: nếu index chứa đủ cột truy vấn, PostgreSQL có thể lấy dữ liệu từ index mà không cần heap fetch cho các page đã được visibility map xác nhận all-visible. Đây không phải index-organized table; hàng vẫn thuộc heap. TID/ctid là locator nội bộ, không phải khóa ứng dụng ổn định.

Có thể thêm cột phụ vào leaf index bằng INCLUDE:

~~~sql
CREATE INDEX ix_orders_customer_date_cover
ON public.orders (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);
~~~

customer_id và ordered_at là key columns dùng để sắp xếp/tìm range; status và total_amount là payload columns giúp index có thể bao phủ truy vấn. INCLUDE không biến chúng thành một phần khóa sắp xếp.

### 4.2. PostgreSQL CLUSTER không giống clustered index được duy trì liên tục

PostgreSQL có lệnh CLUSTER để viết lại heap theo thứ tự của một index:

~~~sql
CLUSTER public.orders USING ix_orders_customer_date;
~~~

Lệnh này sắp xếp lại hàng vật lý theo index tại thời điểm chạy. Những INSERT/UPDATE sau đó không tự động duy trì thứ tự này; cần chạy CLUSTER lại nếu muốn tái tổ chức. CLUSTER có thể tốn I/O, thời gian và khóa bảng trong quá trình thực hiện.

Vì vậy, không nên diễn giải rằng PostgreSQL có clustered index giống SQL Server chỉ vì có lệnh CLUSTER. Đây là thao tác tổ chức lại heap theo index, không phải một index duy trì leaf pages chứa hàng như clustered index của SQL Server.

### 4.3. MySQL InnoDB: clustered index là nơi lưu hàng

Với InnoDB, dữ liệu của bảng được tổ chức theo clustered index:

1. Nếu khai báo PRIMARY KEY, primary key là clustered index.
2. Nếu không có PRIMARY KEY, InnoDB chọn một UNIQUE index có các cột NOT NULL phù hợp làm clustered index.
3. Nếu không có cả hai, InnoDB tạo một clustered index ẩn với row ID nội bộ.

Ví dụ:

~~~sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at DATETIME(6) NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id),
    KEY ix_orders_customer_date (customer_id, ordered_at)
) ENGINE = InnoDB;
~~~

Các hàng của orders nằm trong leaf pages của clustered index theo order_id. Secondary index ix_orders_customer_date lưu các cột khóa phụ và giá trị primary key để tìm hàng trong clustered index.

Điều này tạo ra hệ quả quan trọng: **primary key được mang theo trong mọi secondary index**. Primary key dài làm mỗi secondary index lớn hơn, giảm số entry trên page và tăng I/O/cache footprint. Vì vậy InnoDB thường hưởng lợi từ primary key ngắn, ổn định và ít thay đổi.

Khi không có primary key tường minh và không có UNIQUE NOT NULL phù hợp, InnoDB tạo clustered index ẩn (thường được gọi là GEN_CLUST_INDEX) dựa trên row ID nội bộ 6 byte. Ứng dụng không thể dùng row ID ẩn như một khóa nghiệp vụ ổn định. Nên khai báo primary key có chủ đích.

### 4.4. SQL Server: clustered và nonclustered index

SQL Server cho phép chọn một clustered index trên mỗi bảng. Leaf level của clustered index chứa các hàng dữ liệu; các tầng phía trên định hướng tìm kiếm theo clustered key.

Ví dụ tạo clustered primary key:

~~~sql
CREATE TABLE dbo.Orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at DATETIME2 NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    CONSTRAINT PK_Orders
        PRIMARY KEY CLUSTERED (order_id)
);

CREATE NONCLUSTERED INDEX IX_Orders_CustomerDate
ON dbo.Orders (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);
~~~

Nonclustered index lưu key columns và row locator. Với bảng có clustered index, locator thường là clustered key; với heap, locator là RID. Nếu clustered key rộng, chi phí lưu locator trong nonclustered indexes có thể tăng.

SQL Server cũng cho phép PRIMARY KEY là NONCLUSTERED và một index khác làm clustered:

~~~sql
CREATE TABLE dbo.EventLog (
    event_id BIGINT NOT NULL,
    occurred_at DATETIME2 NOT NULL,
    tenant_id BIGINT NOT NULL,
    payload VARCHAR(200) NOT NULL,
    CONSTRAINT PK_EventLog
        PRIMARY KEY NONCLUSTERED (event_id)
);

CREATE UNIQUE CLUSTERED INDEX CX_EventLog_TenantTime
ON dbo.EventLog (tenant_id, occurred_at, event_id);
~~~

Trong ví dụ này, event_id vẫn là khóa chính đảm bảo duy nhất; clustered key gồm tenant_id, occurred_at, event_id quyết định tổ chức hàng ở leaf level. Cần đánh giá thứ tự cột và tính duy nhất của clustered key theo workload.

Nếu bảng không có clustered index, SQL Server lưu nó dưới dạng heap. Bảng có thể có nhiều nonclustered indexes trỏ về các hàng qua RID.

### 4.5. Oracle: heap-organized table và index-organized table

Oracle Database mặc định thường tạo heap-organized table: hàng nằm trong table segment, còn index B-tree lưu khóa và ROWID để truy cập hàng.

Oracle cũng hỗ trợ **Index-Organized Table (IOT)**. Trong IOT, hàng dữ liệu được lưu trong cấu trúc B-tree theo primary key thay vì một heap segment riêng:

~~~sql
CREATE TABLE orders_iot (
    order_id NUMBER NOT NULL,
    customer_id NUMBER NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR2(20) NOT NULL,
    total_amount NUMBER(12, 2) NOT NULL,
    CONSTRAINT pk_orders_iot PRIMARY KEY (order_id)
)
ORGANIZATION INDEX;
~~~

Truy vấn theo order_id tìm trực tiếp trong B-tree chứa hàng. Các cột không thuộc primary key vẫn được lưu trong cấu trúc IOT, có thể ở leaf block hoặc overflow segment tùy cách tổ chức và cấu hình.

IOT phù hợp khi truy cập chủ yếu theo primary key hoặc range của primary key. Với secondary index trên customer_id, Oracle cần một logical rowid để tìm hàng trong IOT; locator này dựa trên khóa chính thay vì physical ROWID thông thường. Khi primary key dài hoặc thay đổi, secondary indexes có thể chịu thêm chi phí.

Có thể tạo secondary index:

~~~sql
CREATE INDEX ix_orders_iot_customer
ON orders_iot (customer_id, ordered_at);
~~~

IOT không có nghĩa mọi truy vấn đều được đáp ứng chỉ từ primary key index. Truy vấn theo secondary key vẫn có thể cần truy cập cấu trúc IOT để lấy các cột còn thiếu.

### 4.6. Bảng tổng hợp theo hệ quản trị

| DBMS | Tổ chức mặc định/điển hình | Hàng dữ liệu ở đâu? | Locator trong index phụ |
|---|---|---|---|
| PostgreSQL | Heap table | Heap pages | TID tới heap tuple |
| MySQL InnoDB | Clustered index | Leaf pages của primary/clustered B-tree | Primary key |
| SQL Server | Heap hoặc clustered table tùy thiết kế | Heap pages hoặc leaf của clustered index | RID nếu heap; clustered key nếu clustered |
| Oracle | Heap table; có thể chọn IOT | Table segment hoặc leaf của IOT | ROWID với heap; logical rowid với IOT |

Đây là mô tả cho các storage engine/kiểu bảng nêu trên. DBMS có thể hỗ trợ thêm engine, table access method hoặc tính năng đặc biệt; cần kiểm tra đúng phiên bản và cấu hình.

## 5. Secondary index hoạt động như thế nào?

### 5.1. Tìm hàng qua một cột phụ

Giả sử ứng dụng cần tìm đơn hàng theo customer_id. Nếu chỉ có cấu trúc tổ chức theo order_id, DBMS có thể phải quét bảng. Secondary index tạo một access path theo customer_id:

~~~sql
CREATE INDEX ix_orders_customer
ON orders (customer_id);

SELECT order_id, status, total_amount
FROM orders
WHERE customer_id = 42;
~~~

DBMS tìm customer_id = 42 trong secondary index, lấy các locator tương ứng rồi truy cập hàng hoặc cấu trúc chính. Một index có thể trả nhiều locator nếu nhiều hàng cùng customer_id.

### 5.2. Vì sao index phụ cần row locator?

Secondary index chỉ được sắp xếp theo các key columns của nó. Nó cần biết hàng gốc ở đâu để lấy các cột khác:

- Heap model: locator là vị trí vật lý/logical tuple trong heap.
- Clustered model: locator là clustered key hoặc logical row identifier.
- IOT: locator cho phép định vị hàng theo khóa tổ chức chính.

Locator được lưu lặp trong mỗi entry của index phụ. Nếu locator rộng, index lớn hơn và cache chứa được ít entry hơn.

### 5.3. Index lookup có thể cần hai bước

Với heap hoặc clustered table có secondary index, đường truy cập thường là:

1. Tìm key trong secondary B-tree.
2. Lấy locator.
3. Truy cập hàng trong heap hoặc primary/clustered B-tree.

Nếu truy vấn cần nhiều hàng nằm rải rác, bước thứ ba có thể gây nhiều random page reads. Nếu truy vấn cần ít hàng hoặc index có thể bao phủ toàn bộ cột cần thiết, chi phí có thể thấp hơn.

### 5.4. Covering index

Covering index là index chứa đủ thông tin để đáp ứng một truy vấn mà không cần đọc thêm bảng/heap cho các hàng phù hợp. Khái niệm này có ở nhiều hệ quản trị, nhưng cơ chế và cú pháp khác nhau.

Ví dụ SQL Server:

~~~sql
CREATE NONCLUSTERED INDEX IX_Orders_Customer
ON dbo.Orders (customer_id)
INCLUDE (status, total_amount);
~~~

Ví dụ PostgreSQL:

~~~sql
CREATE INDEX ix_orders_customer_cover
ON public.orders (customer_id)
INCLUDE (status, total_amount);
~~~

Trong PostgreSQL, index-only scan vẫn phải xét visibility map; nếu page chưa all-visible, DBMS có thể phải heap fetch để xác nhận tuple visibility. Do đó “covering index” không bảo đảm mọi lần chạy đều không đọc heap.

Trong InnoDB, secondary index leaf chứa primary key; nếu truy vấn chỉ cần các cột có sẵn trong secondary index entry, engine có thể tránh một số lần tra clustered index. Tuy nhiên không có cú pháp INCLUDE giống PostgreSQL/SQL Server theo cùng semantics.

### 5.5. Covering index không phải IOT

Hai khái niệm giải quyết hai vấn đề khác nhau:

- Covering index lưu thêm cột cần thiết để một nhóm truy vấn có thể được phục vụ từ index.
- IOT/clustered organization dùng cấu trúc index chính để lưu hàng dữ liệu của bảng.

Một heap table có thể có nhiều covering indexes mà vẫn là heap. Một IOT vẫn có thể cần secondary indexes và truy cập cấu trúc chính để lấy các cột không nằm trong secondary index.

### 5.6. Composite index và thứ tự cột

Index nhiều cột thường được sắp xếp theo thứ tự các key columns:

~~~sql
CREATE INDEX ix_orders_customer_date
ON orders (customer_id, ordered_at DESC);
~~~

Index này phù hợp với:

~~~sql
SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 42
ORDER BY ordered_at DESC;
~~~

Thứ tự cột quan trọng. Index bắt đầu bằng customer_id có thể phục vụ truy vấn lọc theo customer_id; nó thường không hiệu quả tương đương cho truy vấn chỉ lọc ordered_at mà không có điều kiện trên cột đầu, tùy optimizer và khả năng skip scan của DBMS.

Không nên tạo mọi hoán vị cột. Mỗi index tăng chi phí ghi, dung lượng và công việc bảo trì.

## 6. Thiết kế khóa tổ chức và khóa chính

### 6.1. Khóa tổ chức nên ổn định

Trong DBMS dùng clustered key hoặc IOT, khóa tổ chức ảnh hưởng đến cách tìm hàng và locator trong index phụ. Một khóa tốt thường:

- Ổn định trong suốt vòng đời hàng.
- Ngắn gọn để giảm kích thước index phụ.
- Có quy tắc duy nhất rõ ràng.
- Phù hợp với mẫu truy vấn quan trọng.
- Không cần thay đổi khi thuộc tính nghiệp vụ thay đổi.

Không nên chọn một thuộc tính dài, thường xuyên sửa hoặc chứa dữ liệu nhạy cảm làm clustered key chỉ vì nó có vẻ dễ đọc.

### 6.2. Khóa tăng dần và khóa ngẫu nhiên

Khóa tăng dần như identity thường tạo insert gần một vùng cuối của B-tree, giúp locality tốt trong nhiều trường hợp. Tuy nhiên, với workload ghi đồng thời rất cao, vùng cuối có thể trở thành điểm nóng tùy DBMS và cấu hình.

UUID ngẫu nhiên phân tán insert trên nhiều vùng index, có thể làm tăng page split, phân mảnh và cache misses. UUID có thứ tự thời gian hoặc các chiến lược phân phối khác có thể giảm một số vấn đề, nhưng semantics và hỗ trợ phụ thuộc DBMS.

Đây không phải quy tắc tuyệt đối: khóa tăng dần cũng có thể tạo hotspot, còn UUID có thể cần thiết cho định danh phân tán. Cần benchmark trên workload thật.

### 6.3. Độ rộng của primary/clustered key

Giả sử một bảng có 6 secondary indexes:

- Nếu primary key rộng 8 byte, locator trong mỗi secondary entry tương đối gọn.
- Nếu primary key gồm nhiều cột tổng cộng 40 byte, mỗi secondary index phải lưu nhiều thông tin định vị hơn.

Chênh lệch thực tế còn phụ thuộc alignment, page format, compression và metadata của engine, nhưng xu hướng là locator rộng làm tăng storage và I/O. Trong B-tree, fan-out là số entry hoặc pointer mà một page nội bộ có thể chứa; key/locator rộng hơn thường làm giảm fan-out, có thể tăng số page và chiều cao cây khi dữ liệu đủ lớn.

Vì vậy:

- Dùng surrogate key ngắn, ổn định khi phù hợp.
- Đặt UNIQUE constraint riêng cho natural key cần bảo đảm nghiệp vụ.
- Tránh đưa cột mô tả dài vào primary key ghép nếu không cần thiết.
- Cân nhắc số lượng secondary indexes trước khi chọn khóa tổ chức.

### 6.4. Thay đổi clustered key có thể tốn kém

Nếu clustered key thay đổi, hàng có thể phải được di chuyển trong cấu trúc chính; các secondary index tham chiếu bằng clustered key cũng có thể cần cập nhật locator. Trong InnoDB, thay đổi primary key có thể làm tổ chức lại clustered record và secondary indexes. Trong SQL Server, thay đổi clustered key cũng có thể tác động tới nonclustered indexes.

Do đó, khóa tổ chức nên ổn định. Nếu thuộc tính nghiệp vụ thay đổi thường xuyên, hãy dùng nó làm secondary index hoặc UNIQUE key nếu cần, thay vì chọn làm khóa tổ chức chỉ để tối ưu một truy vấn.

### 6.5. Thứ tự khóa ảnh hưởng range scan

Nếu truy vấn thường lấy đơn hàng của một khách hàng theo thời gian, clustered key hoặc index (customer_id, ordered_at) có thể giúp đọc một range liên tiếp hơn. Nhưng nếu truy vấn chủ yếu tìm một đơn theo order_id, khóa tổ chức theo order_id có thể phù hợp hơn.

Chọn theo workload tổng thể, không tối ưu một truy vấn đơn lẻ rồi làm các truy vấn khác và chi phí ghi xấu đi.

## 7. Ảnh hưởng đến truy vấn và hiệu năng

### 7.1. Point lookup

Point lookup tìm một hàng theo giá trị khóa:

~~~sql
SELECT *
FROM orders
WHERE order_id = 10001;
~~~

Nếu order_id là clustered key hoặc primary key của IOT, DBMS có thể tìm trực tiếp trong cấu trúc lưu hàng. Với heap, primary key index tìm TID rồi đọc heap tuple. Cả hai đều có thể rất nhanh nếu index và dữ liệu nằm trong cache.

### 7.2. Range scan

~~~sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 42
  AND ordered_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND ordered_at < TIMESTAMP '2026-02-01 00:00:00'
ORDER BY ordered_at;
~~~

Composite index (customer_id, ordered_at) có thể hỗ trợ tìm range theo khách hàng và thời gian. Nếu dữ liệu được tổ chức clustered theo cùng khóa, truy cập hàng trong range có thể có locality tốt hơn. Với heap, thứ tự vật lý của các tuple có thể không tương ứng với thứ tự index.

### 7.3. ORDER BY vẫn cần được yêu cầu rõ

Thứ tự vật lý hoặc thứ tự leaf index không thay thế hợp đồng kết quả của SQL. Nếu ứng dụng cần kết quả theo thời gian, phải viết ORDER BY. Không dựa vào việc một lần chạy tình cờ trả hàng theo thứ tự khóa.

~~~sql
SELECT order_id, ordered_at
FROM orders
WHERE customer_id = 42
ORDER BY ordered_at DESC, order_id DESC;
~~~

Thêm tie-breaker như order_id giúp thứ tự ổn định khi nhiều hàng có cùng ordered_at.

### 7.4. Index selectivity và optimizer

Index không luôn là lựa chọn tốt nhất. Optimizer cân nhắc:

- Số hàng phù hợp (selectivity).
- Số page phải đọc từ index và bảng.
- Dữ liệu có nằm trong buffer/cache không.
- Chi phí random I/O so với sequential scan.
- Statistics và cardinality estimates.
- Các cột truy vấn cần trả về.

Nếu truy vấn trả về phần lớn bảng, sequential/table scan có thể rẻ hơn việc đi qua index rồi đọc nhiều hàng rải rác. Index scan không phải mục tiêu tự thân; mục tiêu là kế hoạch có tổng chi phí thấp và độ trễ phù hợp.

### 7.5. Index-only và covering access

Nếu truy vấn chỉ cần các cột có trong index, DBMS có thể tránh một số lần đọc bảng:

~~~sql
SELECT customer_id, ordered_at, status
FROM orders
WHERE customer_id = 42
ORDER BY ordered_at DESC;
~~~

Một index (customer_id, ordered_at DESC) INCLUDE (status) có thể bao phủ truy vấn trên ở PostgreSQL hoặc SQL Server với cú pháp phù hợp. Trong PostgreSQL, visibility map quyết định có cần heap fetch hay không; trong SQL Server, nonclustered index có thể trả các included columns trực tiếp; InnoDB có thể lấy dữ liệu có trong secondary index entry nhưng cơ chế không giống INCLUDE.

### 7.6. Write amplification

Mỗi INSERT/DELETE và nhiều UPDATE phải duy trì các index liên quan:

- Chèn hàng vào cấu trúc tổ chức chính.
- Chèn entry vào secondary indexes.
- Cập nhật locator nếu khóa tổ chức thay đổi.
- Tạo page split hoặc ghi thêm page khi cấu trúc đầy.
- Tăng WAL/redo/transaction log và lượng dữ liệu backup.

Thêm nhiều index có thể tăng tốc SELECT nhưng làm INSERT/UPDATE/DELETE chậm hơn, tăng storage và thời gian bảo trì. Chỉ tạo index có access pattern và giá trị đo được.

### 7.7. Đọc execution plan theo từng DBMS

Tên operator khác nhau nhưng có thể gợi ý cùng một kiểu đường truy cập:

| DBMS | Operator/đặc điểm | Cần quan sát |
|---|---|---|
| PostgreSQL | Index Scan | Đọc index rồi fetch heap tuple qua TID |
| PostgreSQL | Index Only Scan | Đọc index; xem Heap Fetches để biết có phải xác minh heap không |
| PostgreSQL | Bitmap Index Scan + Bitmap Heap Scan | Thu thập TID trước, sau đó đọc heap pages theo bitmap |
| MySQL InnoDB | range/ref/eq_ref trong EXPLAIN | Xem key, rows, filtered và Extra; Using index có thể cho biết truy vấn được cover |
| SQL Server | Index Seek + Key Lookup | Seek nonclustered index rồi tra clustered index để lấy cột còn thiếu |
| SQL Server | RID Lookup | Nonclustered index trên heap dùng RID để lấy hàng |
| Oracle | INDEX RANGE SCAN + TABLE ACCESS BY INDEX ROWID | Tìm rowid trong index rồi đọc table block |

Một operator lookup không tự động là xấu. Nếu chỉ trả vài hàng, lookup có thể rẻ. Nếu trả hàng triệu hàng và phải lookup từng hàng rải rác, table scan hoặc index khác có thể tốt hơn. Luôn so actual rows, logical/physical reads và elapsed time với cùng dữ liệu, cache và tham số.

## 8. Khi nào chọn mỗi mô hình?

### 8.1. Heap + secondary indexes

Phù hợp khi:

- Bảng có nhiều access path khác nhau.
- Không muốn khóa tổ chức ảnh hưởng mọi index phụ.
- Workload có tỷ lệ ghi/cập nhật cao và nhiều loại truy vấn.
- DBMS mặc định sử dụng heap và hệ thống đã được tối ưu theo mô hình đó.

Cần chú ý locality của heap, dead tuples, vacuum/maintenance và chi phí heap fetch.

### 8.2. Clustered index

Phù hợp khi:

- Có một access pattern quan trọng theo khóa/range.
- Muốn dữ liệu ở leaf level theo thứ tự khóa đó.
- Khóa ổn định và có kích thước hợp lý.
- Các secondary indexes không quá nhiều hoặc locator không quá rộng.

Không thể có nhiều clustered indexes trên cùng một bảng trong SQL Server vì một cấu trúc clustered duy nhất quyết định vị trí lưu hàng. Những access path khác dùng nonclustered indexes.

### 8.3. Index-organized table

Oracle IOT có thể phù hợp khi:

- Truy cập chủ yếu theo primary key.
- Bảng có primary key tự nhiên và ổn định.
- Cần range scan theo primary key.
- Dữ liệu hàng không quá rộng hoặc có thể dùng overflow segment phù hợp.

Nếu nhiều truy vấn theo các khóa phụ khác nhau, cần đánh giá chi phí logical rowid và các secondary indexes. IOT không tự động tốt hơn heap table.

### 8.4. Ma trận lựa chọn

| Câu hỏi | Heap | Clustered index | IOT |
|---|---|---|---|
| Có cần lưu hàng theo một khóa chính trong B-tree? | Không | Có | Có |
| Nhiều access path độc lập? | Linh hoạt | Dùng thêm nonclustered indexes | Dùng secondary indexes |
| Primary key ngắn và ổn định? | Có lợi nhưng không bắt buộc cho heap locator | Rất có lợi khi dùng làm clustered key | Quan trọng |
| Truy vấn range theo khóa tổ chức? | Phụ thuộc index và locality | Có lợi | Có lợi |
| Có nhiều truy vấn theo khóa phụ? | Có thể tạo indexes độc lập | Cần cân nhắc locator/chi phí | Cần cân nhắc logical rowid |
| Khả năng áp dụng | PostgreSQL heap, Oracle heap, SQL Server heap | SQL Server; InnoDB dùng clustered index | Oracle IOT |

Tên cột trong bảng là mô hình khái niệm; không phải tất cả DBMS cho phép người dùng tự chọn mọi kiểu tổ chức.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
|---|---|
| PRIMARY KEY luôn là clustered index | PostgreSQL heap vẫn giữ hàng trong heap; SQL Server có thể chọn PK nonclustered; Oracle có thể dùng heap hoặc IOT. |
| Secondary index ở mọi DBMS đều trỏ bằng ROWID | Locator có thể là TID, RID, clustered key hoặc logical rowid. |
| PostgreSQL CLUSTER duy trì thứ tự sau mọi INSERT | CLUSTER là thao tác viết lại heap tại thời điểm chạy, không tự duy trì liên tục. |
| Có covering index nghĩa là bảng là IOT | Covering index chỉ chứa đủ cột cho truy vấn; hàng vẫn có thể ở heap. |
| Clustered index làm mọi truy vấn nhanh hơn | Nó tối ưu một số access path và tạo trade-off cho ghi, range khác và secondary indexes. |
| UUID luôn xấu cho khóa chính | Cần xét loại UUID, locality, workload phân tán và DBMS; không có quy tắc tuyệt đối. |
| Index càng nhiều càng tốt | Mỗi index tăng chi phí ghi, storage và maintenance. |
| ORDER BY không cần vì bảng đã clustered | SQL chỉ bảo đảm thứ tự khi truy vấn có ORDER BY. |
| Index phụ chỉ lưu các cột được khai báo | Một số engine tự thêm locator, ví dụ InnoDB lưu PK và SQL Server dùng clustered key/RID. |
| Đổi primary/clustered key là thao tác rẻ | Có thể làm di chuyển hàng và cập nhật nhiều secondary indexes. |

## 10. Quy trình thiết kế và kiểm chứng

1. Liệt kê các truy vấn quan trọng: point lookup, range scan, join, sort và aggregate.
2. Xác định tần suất đọc/ghi, số hàng trả về và mức độ đồng thời.
3. Xác định DBMS, storage engine, phiên bản và table organization thực tế.
4. Chọn primary key ổn định; nếu DBMS dùng clustered key, đánh giá độ rộng và locality.
5. Thiết kế secondary indexes theo predicate, join key và ORDER BY.
6. Cân nhắc covering columns cho truy vấn thường dùng; tránh thêm payload quá rộng.
7. Tạo dữ liệu thử có quy mô và phân bố gần thực tế.
8. Chạy EXPLAIN/actual execution plan để kiểm tra access path.
9. Đo latency, logical/physical reads, write throughput, storage và index maintenance.
10. Thử INSERT/UPDATE/DELETE và thay đổi khóa để quan sát chi phí duy trì index.
11. Kiểm tra kế hoạch sau khi statistics được cập nhật.
12. Ghi lại lý do giữ hoặc loại bỏ từng index.

## 11. Thực hành so sánh

### 11.1. PostgreSQL heap và secondary index

~~~sql
CREATE TABLE public.lab_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

CREATE INDEX lab_orders_customer_date
ON public.lab_orders (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);

EXPLAIN
SELECT customer_id, ordered_at, status, total_amount
FROM public.lab_orders
WHERE customer_id = 10
ORDER BY ordered_at DESC;
~~~

Quan sát xem optimizer chọn index scan, index-only scan hay sequential scan. Bảng nhỏ hoặc chưa có dữ liệu thường khiến sequential scan rẻ hơn. Khi cần kiểm tra số lần heap fetch, có thể dùng EXPLAIN (ANALYZE, BUFFERS) sau khi nạp đủ dữ liệu thử.

### 11.2. MySQL InnoDB

~~~sql
CREATE TABLE lab_orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at DATETIME(6) NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id),
    KEY ix_lab_orders_customer_date (customer_id, ordered_at)
) ENGINE = InnoDB;

EXPLAIN
SELECT order_id, ordered_at, status
FROM lab_orders
WHERE customer_id = 10
ORDER BY ordered_at;
~~~

Kiểm tra index phụ và nhận diện primary key được lưu trong secondary leaf entry. So sánh kích thước khi đổi primary key từ BIGINT sang một khóa ghép rộng hơn trong môi trường test.

### 11.3. SQL Server

~~~sql
CREATE TABLE dbo.LabOrders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at DATETIME2 NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    CONSTRAINT PK_LabOrders
        PRIMARY KEY CLUSTERED (order_id)
);

CREATE NONCLUSTERED INDEX IX_LabOrders_CustomerDate
ON dbo.LabOrders (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);
~~~

Bật actual execution plan trong công cụ quản trị và quan sát clustered index seek/scan, nonclustered index seek và key lookup (nếu có). Thử thay clustered key bằng một khóa rộng hơn trong bản sao thử nghiệm để quan sát tác động đến nonclustered indexes.

### 11.4. Oracle IOT

~~~sql
CREATE TABLE lab_orders_iot (
    order_id NUMBER NOT NULL,
    customer_id NUMBER NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR2(20) NOT NULL,
    total_amount NUMBER(12, 2) NOT NULL,
    CONSTRAINT pk_lab_orders_iot PRIMARY KEY (order_id)
)
ORGANIZATION INDEX;

CREATE INDEX ix_lab_orders_iot_customer
ON lab_orders_iot (customer_id, ordered_at);
~~~

Quan sát execution plan cho truy vấn theo primary key và theo customer_id. Truy vấn theo khóa phụ có thể cần secondary index rồi truy cập IOT bằng logical rowid.

## 12. Các chi tiết cần chú ý khi triển khai

### 12.1. Không dùng row locator nội bộ làm khóa nghiệp vụ

Các locator như PostgreSQL ctid, SQL Server RID hoặc ROWID của Oracle phục vụ DBMS tìm hàng. Chúng không phải định danh nghiệp vụ ổn định để ứng dụng lưu lâu dài.

Ví dụ PostgreSQL, ctid có thể thay đổi khi UPDATE tạo tuple version mới hoặc khi thao tác bảo trì viết lại bảng. Không gửi ctid cho client làm ID của đơn hàng và không dùng nó thay primary key.

### 12.2. Nonunique clustered key trong SQL Server

SQL Server cho phép clustered index không unique. Khi đó engine cần phân biệt các hàng trùng clustered key và có thể thêm một giá trị nội bộ gọi là uniqueifier. Vì vậy, clustered key không unique có thể phát sinh thêm overhead trong clustered index và các nonclustered indexes.

Nếu phù hợp nghiệp vụ, clustered key unique và ổn định thường dễ dự đoán hơn. Tuy nhiên, không nên thêm cột chỉ để tạo unique mà không cân nhắc kích thước và mẫu truy vấn.

### 12.3. InnoDB và primary key ẩn

Khi bảng InnoDB không có primary key và không có UNIQUE index gồm toàn bộ cột NOT NULL, InnoDB tạo clustered index ẩn dựa trên row ID nội bộ. Ứng dụng không thể truy vấn hoặc tham chiếu row ID ẩn như một khóa thông thường.

Nên khai báo primary key rõ ràng. Nếu không, việc chẩn đoán, liên kết bảng và thiết kế secondary indexes khó kiểm soát hơn.

### 12.4. Oracle IOT và overflow

IOT lưu hàng trong B-tree theo primary key. Nếu hàng rộng, việc giữ toàn bộ dữ liệu ở leaf block có thể làm giảm số entry mỗi block và tăng chiều cao/chi phí đọc của cây. Oracle cung cấp cơ chế overflow để tách một phần cột khỏi phần index chính.

Overflow là một trade-off: primary-key lookup có thể cần thêm lần đọc để lấy cột overflow. Chỉ cấu hình sau khi đo kích thước hàng, tỷ lệ truy vấn cột và execution plan.

### 12.5. Index không bảo đảm locality hoàn hảo

Ngay cả khi bảng có clustered organization, page split, insert vào khóa cũ, update và delete có thể làm dữ liệu phân bố phức tạp hơn. Heap table cũng có thể có locality tốt nếu dữ liệu được nạp theo thứ tự và workload ổn định.

Clustering là một thuộc tính cấu trúc và thống kê, không phải lời hứa rằng mọi hàng liên quan luôn nằm cạnh nhau trên storage. Cần đo page reads, fragmentation/clustering statistics và latency theo workload.

### 12.6. Chú ý khác biệt phiên bản và engine

Trước khi áp dụng ví dụ, hãy kiểm tra:

- MySQL đang dùng InnoDB hay storage engine khác.
- PostgreSQL version có hỗ trợ INCLUDE (PostgreSQL 11 trở lên).
- SQL Server edition/version và giới hạn index tương ứng.
- Oracle Database version và tính năng IOT/overflow được hỗ trợ.
- Collation, data type, compression và page size của môi trường.

Không sao chép nguyên DDL giữa các DBMS rồi giả định cùng một cách lưu trữ vật lý.

## 13. Bài tập thực hành và thảo luận

### Bài 1. Phân loại table organization

Với mỗi mô tả, xác định mô hình:

1. Hàng nằm trong heap pages, index entry chứa TID.
2. Hàng nằm ở leaf level của B-tree và nonclustered index dùng clustered key làm locator.
3. Hàng được lưu trong B-tree theo primary key và secondary index dùng logical rowid.

**Gợi ý:** PostgreSQL heap; SQL Server clustered table; Oracle IOT.

### Bài 2. So sánh primary key

Thiết kế hai phương án cho bảng orders:

- Phương án A: BIGINT identity làm primary key.
- Phương án B: khóa ghép gồm tenant_id, order_no, created_at.

Liệt kê ảnh hưởng tới:

- Kích thước primary/clustered index.
- Kích thước các secondary indexes.
- Độ ổn định khi thay đổi thuộc tính nghiệp vụ.
- Cách các bảng con tham chiếu đơn hàng.

Không có một đáp án đúng cho mọi hệ thống; cần nêu giả định và workload.

### Bài 3. Chọn index cho truy vấn

Ứng dụng thường chạy:

~~~sql
SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 25
  AND ordered_at >= TIMESTAMP '2026-01-01 00:00:00'
ORDER BY ordered_at DESC;
~~~

Đề xuất một composite index. Giải thích thứ tự key columns và có nên đưa status vào INCLUDE/payload hay không.

**Gợi ý:** bắt đầu bằng customer_id, tiếp theo ordered_at DESC; status có thể là payload nếu truy vấn đủ thường xuyên và lợi ích bao phủ lớn hơn chi phí storage/write.

### Bài 4. Vì sao PostgreSQL vẫn heap?

Tạo bảng PostgreSQL có PRIMARY KEY và một secondary index. Dùng catalog/EXPLAIN để giải thích vì sao primary key index không chứa toàn bộ hàng.

**Gợi ý:** heap relation lưu tuple; B-tree index lưu key và TID. Index-only scan là tối ưu riêng, phụ thuộc visibility map.

### Bài 5. So sánh locator

Điền locator trong secondary index:

| DBMS/table type | Locator |
|---|---|
| PostgreSQL heap | ? |
| SQL Server heap | ? |
| SQL Server clustered | ? |
| InnoDB | ? |
| Oracle heap | ? |
| Oracle IOT | ? |

**Đáp án:** TID; RID; clustered key; primary key; ROWID; logical rowid.

### Bài 6. Kiểm tra tác động của khóa rộng

Trong môi trường thử nghiệm, tạo hai bảng tương đương nhưng một bảng dùng primary key BIGINT, bảng còn lại dùng khóa ghép dài. Tạo cùng các secondary indexes, nạp cùng lượng dữ liệu và so sánh:

- Kích thước index.
- Số page/leaf page.
- Buffer/cache footprint.
- Thời gian lookup.
- Thời gian insert/update.

Kết quả cần ghi rõ DBMS, version, page size, dữ liệu và cấu hình để có thể lặp lại.

### Bài 7. Covering index hay IOT?

Một truy vấn dashboard chỉ đọc customer_id, ordered_at và status. Bảng PostgreSQL đang là heap. Có cần chuyển sang IOT không?

**Gợi ý:** PostgreSQL mặc định không có Oracle-style IOT. Trước hết đánh giá composite covering index với INCLUDE và index-only scan; đo heap fetch, visibility map và chi phí ghi.

### Bài 8. Clustered key thay đổi

Một bảng SQL Server dùng email làm clustered key. Người dùng có thể đổi email. Phân tích tác động khi cập nhật email tới hàng và nonclustered indexes.

**Gợi ý:** clustered key thay đổi có thể làm hàng được định vị lại và locator trong nonclustered indexes phải phản ánh clustered key mới. Cân nhắc surrogate key ổn định làm clustered key, email giữ UNIQUE nếu cần.

### Bài 9. Range scan và ORDER BY

Một bảng InnoDB có PRIMARY KEY(order_id) và secondary index (customer_id, ordered_at). Vì sao truy vấn theo customer_id và ordered_at có thể dùng secondary index nhưng vẫn phải đọc clustered index để lấy payload?

**Gợi ý:** secondary leaf có customer_id, ordered_at và primary key; các cột status/total_amount không có trong entry nên cần tra clustered index, trừ khi truy vấn được bao phủ bởi các cột sẵn có.

### Bài 10. Thiết kế không có primary key

Điều gì xảy ra nếu tạo bảng InnoDB không có PRIMARY KEY và không có UNIQUE NOT NULL phù hợp?

**Đáp án:** InnoDB tạo clustered index ẩn dùng row ID nội bộ. Nên thêm khóa chính tường minh để ứng dụng và các bảng liên quan có định danh ổn định.

### Bài 11. PostgreSQL CLUSTER

Sau khi chạy CLUSTER trên một bảng, các INSERT mới có luôn được đặt đúng vị trí theo index không?

**Đáp án:** không. CLUSTER viết lại heap theo thứ tự index tại thời điểm chạy; thao tác ghi về sau không duy trì thứ tự đó tự động.

### Bài 12. Đọc execution plan

Optimizer chọn sequential scan dù bảng có index trên cột lọc. Điều này có nhất thiết là lỗi không?

**Đáp án:** không. Nếu truy vấn trả về phần lớn bảng hoặc bảng nhỏ, sequential scan có thể rẻ hơn nhiều lần index lookup và heap fetch. Cần kiểm tra cardinality estimate, statistics và actual I/O.

## 14. Ghi nhớ

1. PRIMARY KEY là ràng buộc toàn vẹn; clustered index/IOT là cách tổ chức lưu trữ. Chúng chỉ trùng vai trò ở một số DBMS.
2. PostgreSQL mặc định lưu hàng trong heap; primary key tạo unique index nhưng không chuyển bảng thành clustered table.
3. InnoDB lưu hàng trong clustered index; secondary index entry mang primary key để tìm hàng.
4. SQL Server có thể lưu bảng dưới dạng heap hoặc clustered table; nonclustered index dùng RID hoặc clustered key làm locator.
5. Oracle hỗ trợ heap-organized table và IOT; secondary index của IOT dùng logical rowid.
6. Covering index không đồng nghĩa IOT. INCLUDE/payload có thể giảm table lookup nhưng tăng kích thước và chi phí ghi.
7. Khóa tổ chức nên ngắn, ổn định và phù hợp workload; khóa rộng làm secondary indexes lớn hơn trong các engine lưu locator bằng khóa tổ chức.
8. Range scan, point lookup và ORDER BY cần được đánh giá riêng. Chỉ ORDER BY mới bảo đảm thứ tự kết quả SQL.
9. Nhiều index làm SELECT nhanh hơn trong một số trường hợp nhưng tăng chi phí INSERT/UPDATE/DELETE, storage và maintenance.
10. Đọc execution plan và đo workload thực tế trước khi chọn table organization hoặc thêm index.

## 15. Tài liệu tham khảo chính thức

1. [PostgreSQL – Indexes](https://www.postgresql.org/docs/current/indexes.html): các loại index và cách truy cập dữ liệu.
2. [PostgreSQL – Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/current/indexes-index-only-scans.html): INCLUDE, visibility map và index-only scan.
3. [PostgreSQL – CLUSTER](https://www.postgresql.org/docs/current/sql-cluster.html): tổ chức lại heap theo index.
4. [MySQL – InnoDB Index Types](https://dev.mysql.com/doc/refman/8.4/en/innodb-index-types.html): clustered và secondary indexes của InnoDB.
5. [Microsoft – Clustered and Nonclustered Indexes](https://learn.microsoft.com/en-us/sql/relational-databases/indexes/clustered-and-nonclustered-indexes-described): cấu trúc clustered/nonclustered index và row locator.
6. [Oracle – Overview of Index-Organized Tables](https://docs.oracle.com/en/database/oracle/oracle-database/23/cncpt/index-organized-tables.html): cấu trúc và cách hoạt động của IOT.
