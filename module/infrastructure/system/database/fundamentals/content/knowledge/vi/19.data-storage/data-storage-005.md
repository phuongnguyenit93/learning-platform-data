# Tổ chức bảng kiểu heap và dữ liệu được tổ chức theo khóa

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cách một bảng được lưu dưới dạng **heap-organized** (tổ chức kiểu heap) và cách **key-organized / index-organized** (tổ chức theo khóa hoặc cấu trúc chỉ mục) sắp xếp dữ liệu theo khóa.
2. Phân biệt thứ tự logic của kết quả truy vấn với vị trí vật lý của hàng trên các trang dữ liệu.
3. Mô tả vai trò của trang (page), hàng (row), bộ định vị hàng (row locator), chỉ mục và khóa trong việc tìm kiếm dữ liệu.
4. So sánh ưu điểm, hạn chế và chi phí cập nhật của hai cách tổ chức đối với truy vấn theo khóa, quét toàn bảng và truy vấn theo khoảng.
5. Nhận biết cách các hệ quản trị như PostgreSQL, SQL Server, InnoDB/MySQL và Oracle triển khai heap, clustered index hoặc index-organized table.
6. Chọn cách tổ chức phù hợp dựa trên mẫu truy vấn, kích thước khóa, tần suất ghi, yêu cầu lưu trữ và khả năng vận hành.

Bài thuộc chương **Lưu trữ dữ liệu** của module `DATABASE_FUNDAMENTALS`, nhằm giúp người học hiểu cấu trúc bảng, khóa, chỉ mục và cách DBMS tổ chức dữ liệu để phục vụ truy vấn. Các ví dụ SQL tập trung vào PostgreSQL; phần so sánh hệ quản trị nêu rõ điểm khác nhau, vì thuật ngữ và cách hiện thực không hoàn toàn giống nhau giữa các sản phẩm.

## 1. Bảng quan hệ không phải một tệp văn bản có thứ tự

Khi nhìn kết quả:

```text
ma_don | ma_khach | ngay_dat   | tong_tien
-------+----------+------------+----------
1001   | KH01     | 2026-01-05 | 150000
1002   | KH02     | 2026-01-06 | 320000
1003   | KH01     | 2026-01-07 | 210000
```

ta thường thấy các hàng được hiển thị từ trên xuống dưới. Nhưng trong mô hình quan hệ, bảng là một quan hệ gồm các bộ; **thứ tự hàng không phải thuộc tính của quan hệ**. Nếu không chỉ định `ORDER BY`, ứng dụng không được giả định DBMS sẽ trả hàng theo thứ tự chèn, khóa chính hoặc thứ tự vật lý.

Ở tầng lưu trữ, DBMS vẫn phải đặt các hàng vào những đơn vị lưu trữ cụ thể, thường là **page (trang dữ liệu)**. Cách DBMS bố trí và tìm hàng ảnh hưởng đến:

- Chi phí đọc một hàng theo khóa chính.
- Chi phí quét toàn bảng.
- Hiệu quả truy vấn theo một khoảng khóa, ví dụ đơn hàng trong một khoảng ngày.
- Số lần đọc trang khi lấy nhiều hàng gần nhau.
- Chi phí `INSERT`, `UPDATE`, `DELETE` và bảo trì chỉ mục.

Hai cách tổ chức thường được dùng để mô tả sự khác biệt này là:

- **Heap-organized table:** hàng được lưu trong vùng dữ liệu dạng heap; thứ tự vật lý không được duy trì theo một khóa nghiệp vụ cụ thể.
- **Key-organized table:** dữ liệu hàng được tổ chức theo một khóa, thường thông qua cấu trúc cây chỉ mục như B-tree/B+ tree. Một số DBMS gọi là clustered index hoặc index-organized table.

Đây là cách phân loại khái niệm. Mỗi DBMS có thiết kế vật lý riêng; không nên suy rằng từ “heap” hoặc “clustered” luôn có cùng một cấu trúc byte ở mọi hệ quản trị.

## 2. Page, row và row locator

### 2.1. Trang dữ liệu

DBMS thường đọc và ghi dữ liệu theo **trang** thay vì lấy từng byte riêng lẻ. Một trang có kích thước được DBMS quy định hoặc cấu hình; trang chứa header, thông tin quản lý không gian và các hàng/tuple hoặc phần dữ liệu của chúng.

Mô hình đơn giản:

```text
Tệp dữ liệu
  ├── Page 0
  │    ├── Header / thông tin quản lý
  │    ├── Row A
  │    ├── Row B
  │    └── Row C
  ├── Page 1
  │    ├── Header / thông tin quản lý
  │    ├── Row D
  │    └── Row E
  └── Page 2
       ├── Header / thông tin quản lý
       └── Row F
```

Sơ đồ chỉ minh họa. Một hàng lớn có thể cần nhiều page hoặc phần lưu trữ ngoài hàng; các DBMS có cơ chế xử lý giá trị lớn khác nhau.

### 2.2. Bộ định vị hàng

Một **row locator** là thông tin giúp DBMS tìm đến hàng sau khi đã xác định được khóa tra cứu. Ví dụ:

- PostgreSQL dùng địa chỉ tuple trong heap, thường được biểu diễn qua **TID** (tuple identifier), gồm block/page và vị trí tuple trong page.
- SQL Server heap dùng **RID** (row identifier) làm bộ định vị trong các nonclustered index; RID về khái niệm chỉ vị trí file/page/slot.
- Với bảng có clustered index trong SQL Server, locator trong nonclustered index thường dựa trên clustering key (và uniqueifier nếu khóa clustered không duy nhất).
- InnoDB dùng **primary key** làm row locator trong secondary index.

Row locator là chi tiết lưu trữ nội bộ. Không nên lưu TID/RID làm khóa nghiệp vụ trong ứng dụng; chúng có thể thay đổi khi hàng được di chuyển hoặc bảng được tổ chức lại.

## 3. Heap-organized table: lưu hàng trong vùng dữ liệu heap

### 3.1. Heap là gì?

Trong cách tổ chức kiểu heap, các hàng được đặt vào những vị trí còn chỗ phù hợp trong vùng dữ liệu của bảng. DBMS không phải duy trì toàn bộ bảng theo thứ tự tăng dần của một khóa chính.

Ví dụ minh họa:

```text
HEAP: ORDERS

Page 0                 Page 1                 Page 2
+------------------+   +------------------+   +------------------+
| ma_don = 1042    |   | ma_don = 1008    |   | ma_don = 1015    |
| ma_don = 1003    |   | ma_don = 1051    |   | ma_don = 1001    |
| ma_don = 1030    |   | ma_don = 1012    |   | ma_don = 1048    |
+------------------+   +------------------+   +------------------+

Không có cam kết các hàng được xếp theo ma_don.
```

Hàng có thể được thêm vào page có đủ chỗ; khi cập nhật làm hàng lớn hơn, DBMS có thể phải di chuyển hoặc tạo phiên bản mới tùy kiến trúc. Vị trí vật lý có thể thay đổi theo thời gian.

**Heap không có nghĩa dữ liệu được xếp ngẫu nhiên hoàn toàn.** DBMS có quy tắc quản lý page và không gian trống. Ý chính là nó không duy trì thứ tự vật lý toàn bảng theo một khóa sắp xếp như clustered/index-organized storage.

### 3.2. Tìm hàng trong heap bằng chỉ mục

Heap có thể có một hoặc nhiều chỉ mục phụ. Ví dụ, chỉ mục B-tree trên `ma_don` lưu khóa và row locator:

```mermaid
flowchart LR
    Q["Tìm ma_don = 1003"] --> I["B-tree index<br/>ma_don"]
    I --> L["Row locator<br/>page + slot / TID"]
    L --> P["Heap page"]
    P --> R["Đọc hàng đầy đủ"]
```

Quá trình khái quát:

1. DBMS tìm khóa `ma_don = 1003` trong B-tree.
2. Chỉ mục trả về row locator của hàng.
3. DBMS đọc page heap tương ứng và lấy hàng.

Đây là **index lookup**. Nếu truy vấn cần nhiều cột không có trong chỉ mục, DBMS thường phải truy cập heap để lấy phần dữ liệu còn lại. Nếu truy vấn cần rất nhiều hàng, nhiều lần nhảy giữa các page heap có thể tốn chi phí I/O.

### 3.3. Heap scan

Khi truy vấn cần phần lớn hàng trong bảng, DBMS có thể quét các page heap tuần tự thay vì đi qua chỉ mục rồi nhảy đến từng hàng:

```mermaid
flowchart TD
    A["SELECT nhiều hàng"] --> B{"Ước lượng số hàng cần đọc"}
    B -->|"Ít hàng, điều kiện chọn lọc"| C["Index Scan / Index Lookup"]
    B -->|"Phần lớn bảng"| D["Sequential / Heap Scan"]
    C --> E["Đọc các page liên quan"]
    D --> F["Quét lần lượt các page heap"]
```

Không có một quy tắc rằng dùng chỉ mục luôn nhanh hơn. Nếu truy vấn cần 70–90% bảng, quét tuần tự có thể rẻ hơn việc đi qua chỉ mục và đọc nhiều page rời rạc. Ngưỡng thực tế phụ thuộc thống kê, cache, độ rộng hàng, chỉ mục và kế hoạch truy vấn.

### 3.4. Ưu điểm và hạn chế của heap

**Ưu điểm**

- Thêm hàng tương đối linh hoạt vì không cần tìm vị trí để duy trì thứ tự toàn bảng theo khóa.
- Phù hợp với bảng thường được quét nhiều hoặc có nhiều mẫu truy cập khác nhau.
- Có thể có nhiều chỉ mục độc lập cho các cách tìm kiếm khác nhau.
- Không bắt buộc phải mang theo một khóa clustered rộng làm locator trong mọi secondary index.

**Hạn chế**

- Tìm một hàng theo khóa thường cần tra chỉ mục rồi truy cập page heap.
- Truy vấn lấy nhiều hàng theo thứ tự khóa có thể phải đọc các page heap rải rác.
- Chỉ mục và heap là các cấu trúc riêng, cần được bảo trì đồng bộ.
- Cập nhật hàng có thể làm row locator hoặc phiên bản tuple thay đổi; hệ quản trị cần xử lý tính nhất quán giữa chỉ mục và heap.

Heap không mặc nhiên chậm. Một bảng heap với chỉ mục phù hợp và truy vấn chọn lọc tốt có thể hoạt động rất hiệu quả.

## 4. Key-organized storage: dữ liệu được tổ chức theo khóa

### 4.1. Ý tưởng

Trong bảng được tổ chức theo khóa, dữ liệu hàng được lưu trong cấu trúc tìm kiếm có thứ tự theo khóa, thường là B-tree hoặc biến thể B+ tree. Các node trong cây dẫn tới vùng lá; ở tầng lá, DBMS có thể lưu chính hàng dữ liệu hoặc thông tin định vị đến hàng.

Hai cách triển khai phổ biến:

- **Clustered index:** các hàng dữ liệu được tổ chức theo khóa của chỉ mục clustered; ở một số DBMS, tầng lá của clustered index chính là dữ liệu hàng.
- **Index-organized table (IOT):** hàng được lưu trong cấu trúc chỉ mục theo khóa chính, thay vì có heap riêng chứa toàn bộ hàng.

Các thuật ngữ này có liên quan nhưng không hoàn toàn đồng nghĩa. Cần đọc cách DBMS cụ thể định nghĩa cấu trúc của nó.

### 4.2. Minh họa B+ tree

```mermaid
flowchart TD
    R["Root: 30 | 60"]
    R --> N1["Internal: 10 | 20"]
    R --> N2["Internal: 40 | 50"]
    R --> N3["Internal: 70 | 80"]
    N1 --> L1["Leaf: 05, 10, 15"]
    N1 --> L2["Leaf: 20, 25"]
    N2 --> L3["Leaf: 30, 35, 40"]
    N2 --> L4["Leaf: 45, 50, 55"]
    N3 --> L5["Leaf: 60, 65, 70"]
    N3 --> L6["Leaf: 75, 80, 90"]
```

Đây là hình minh họa đơn giản cho cấu trúc cây có thứ tự; số khóa trong node và cách liên kết lá thực tế phụ thuộc triển khai. Khi tìm một khóa, DBMS đi từ root qua các node trung gian đến vùng lá phù hợp. Với truy vấn khoảng, các lá liên tiếp có thể được duyệt theo thứ tự khóa.

### 4.3. Truy vấn theo khoảng được hưởng lợi

Giả sử bảng đơn hàng được tổ chức theo `ngay_dat` hoặc một khóa bắt đầu bằng `ngay_dat`. Truy vấn:

```sql
SELECT ma_don, ma_khach, ngay_dat, tong_tien
FROM don_hang
WHERE ngay_dat >= DATE '2026-01-01'
  AND ngay_dat <  DATE '2026-02-01'
ORDER BY ngay_dat, ma_don;
```

có thể tìm điểm bắt đầu của khoảng trong cây rồi đọc các vùng lá liên tiếp. Nếu dữ liệu hàng cũng được lưu theo khóa tương ứng, những hàng gần nhau theo khóa có xu hướng nằm gần nhau hơn về mặt vật lý, giảm số lần đọc page khi truy vấn lấy nhiều hàng trong khoảng.

Tuy nhiên, một chỉ mục có thứ tự **không tự bảo đảm** mọi truy vấn sẽ nhanh. Nếu điều kiện lọc không dùng tiền tố khóa phù hợp, nếu truy vấn lấy phần lớn bảng hoặc nếu hàng quá rộng, DBMS có thể chọn kế hoạch khác.

### 4.4. Ưu điểm và hạn chế

**Ưu điểm**

- Tìm theo khóa tổ chức thường hiệu quả.
- Truy vấn theo khoảng khóa có thể đọc các hàng gần nhau với tính cục bộ tốt hơn.
- Có thể giảm một bước nhảy từ chỉ mục sang heap nếu dữ liệu hàng nằm ngay ở tầng lá của cấu trúc chỉ mục.
- Có thể phục vụ truy vấn cần thứ tự khóa với ít công việc sắp xếp hơn, tùy DBMS và kế hoạch.

**Hạn chế**

- Chèn khóa vào giữa vùng dữ liệu có thể cần chia page (page split) hoặc tái cân bằng cây.
- Cập nhật khóa tổ chức có thể làm hàng phải chuyển vị trí.
- Khóa rộng làm tăng kích thước cấu trúc cây và có thể làm secondary index lớn hơn.
- Ghi ngẫu nhiên vào nhiều vùng khóa có thể làm tăng I/O và phân mảnh.
- Việc tổ chức lại hoặc bảo trì cấu trúc có thể cần tài nguyên và khóa đáng kể.

## 5. Phân biệt thứ tự khóa với ORDER BY

Một bảng được tổ chức theo khóa **không thay thế `ORDER BY`**.

Ví dụ:

```sql
SELECT *
FROM don_hang;
```

Không có cam kết kết quả được trả theo `ma_don`, `ngay_dat` hay thứ tự vật lý của page, ngay cả khi bảng có clustered index hoặc index-organized structure.

Muốn thứ tự kết quả xác định:

```sql
SELECT ma_don, ngay_dat
FROM don_hang
ORDER BY ma_don;
```

DBMS có thể tận dụng chỉ mục có thứ tự để tránh một bước sort, nhưng **ngữ nghĩa thứ tự chỉ đến từ `ORDER BY`**. Nếu không có nó, kế hoạch thực thi hoặc thay đổi vật lý có thể làm thứ tự hiển thị thay đổi.

## 6. Heap và key-organized khác nhau ở đâu?

| Tiêu chí | Heap-organized | Key-organized / clustered / IOT |
| --- | --- | --- |
| Vị trí hàng | Đặt vào page còn chỗ; không duy trì thứ tự toàn bảng theo một khóa cụ thể. | Được tổ chức trong cấu trúc có thứ tự theo khóa được chọn. |
| Tra cứu theo khóa | Thường đi qua chỉ mục rồi dùng row locator để lấy hàng. | Có thể tìm trực tiếp trong cấu trúc chứa hàng hoặc cấu trúc clustered. |
| Truy vấn theo khoảng | Có thể cần đọc các page heap phân tán sau khi tra chỉ mục. | Có thể đọc các hàng theo thứ tự khóa với tính cục bộ tốt hơn. |
| Quét toàn bảng | Có thể hiệu quả nhờ quét các page heap. | Có thể quét cấu trúc clustered; chi phí phụ thuộc độ rộng khóa và hàng. |
| INSERT | Không cần duy trì thứ tự toàn bảng theo khóa. | Phải đặt hàng vào vị trí phù hợp trong cấu trúc khóa; có thể gây page split. |
| UPDATE khóa | Thường cập nhật chỉ mục và có thể tạo/di chuyển tuple. | Có thể thay đổi vị trí trong cấu trúc tổ chức, tốn chi phí hơn. |
| Chỉ mục phụ | Thường trỏ đến row locator của heap. | Locator thường dựa vào khóa tổ chức hoặc định danh logic của hàng. |
| Phù hợp khi | Truy vấn đa dạng, quét nhiều, ghi linh hoạt, không có một khóa truy cập chi phối. | Truy vấn tập trung vào khóa chính hoặc khoảng khóa có tính cục bộ cao. |

Không có lựa chọn tốt nhất cho mọi bảng. Cần dựa trên **mẫu truy cập thực tế** và cách DBMS cụ thể hiện thực cấu trúc.

## 7. Chỉ mục trên heap: đường đi từ khóa đến hàng

### 7.1. Ví dụ trong PostgreSQL

PostgreSQL lưu bảng thông thường dưới dạng heap. Khi tạo primary key, PostgreSQL tạo unique B-tree index để thực thi tính duy nhất; **bản thân bảng vẫn là heap**, không tự chuyển thành bảng có dữ liệu được sắp xếp vật lý theo primary key.

Ví dụ:

```sql
CREATE TABLE don_hang_heap (
    ma_don BIGINT PRIMARY KEY,
    ma_khach BIGINT NOT NULL,
    ngay_dat DATE NOT NULL,
    tong_tien NUMERIC(14, 2) NOT NULL
);

CREATE INDEX idx_don_hang_heap_ngay
ON don_hang_heap (ngay_dat);
```

Trong PostgreSQL:

- Heap chứa tuple của `don_hang_heap`.
- Chỉ mục primary key tìm `ma_don` và định vị tuple trong heap.
- Chỉ mục ngày hỗ trợ lọc theo `ngay_dat`.
- Mỗi chỉ mục là cấu trúc riêng cần được cập nhật khi dữ liệu liên quan thay đổi.

Sơ đồ:

```mermaid
flowchart TD
    Q["WHERE ma_don = 1003"] --> PK["Primary key B-tree"]
    PK --> TID["TID: block + offset"]
    TID --> H["Heap page"]
    H --> ROW["Tuple của đơn hàng"]
    N["Index ngay_dat"] --> TID2["Các TID phù hợp"]
    TID2 --> H2["Heap pages tương ứng"]
```

### 7.2. Index-only scan không phải lúc nào cũng bỏ qua heap hoàn toàn

PostgreSQL có thể dùng **Index Only Scan** khi chỉ mục chứa đủ các cột truy vấn. Nhưng để xác nhận khả năng nhìn thấy phiên bản tuple theo MVCC, DBMS còn dựa vào visibility map; nếu page chưa được đánh dấu all-visible, nó có thể vẫn phải kiểm tra heap.

Vì vậy, “chỉ mục chứa đủ cột” là điều kiện quan trọng nhưng không có nghĩa mọi lần chạy đều chắc chắn không đọc heap.

### 7.3. Quan sát kế hoạch truy vấn

Có thể dùng:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ma_don, ngay_dat, tong_tien
FROM don_hang_heap
WHERE ma_don = 1003;
```

Kế hoạch có thể thể hiện `Index Scan`, `Index Only Scan` hoặc `Seq Scan`, tùy số lượng dữ liệu, thống kê, cache, độ chọn lọc và chi phí ước lượng. `EXPLAIN ANALYZE` thực sự chạy truy vấn; với truy vấn chỉ đọc như ví dụ này, nó phù hợp để đo trên môi trường thử nghiệm.

## 8. Clustered index trong SQL Server

Trong SQL Server, **clustered index** định nghĩa cách các hàng dữ liệu được tổ chức theo khóa clustered. Tầng lá của clustered index chứa chính các hàng dữ liệu; do đó một bảng thông thường có tối đa một clustered index.

Ví dụ minh họa:

```sql
-- SQL Server
CREATE TABLE dbo.DonHang (
    MaDon BIGINT NOT NULL,
    MaKhach BIGINT NOT NULL,
    NgayDat DATE NOT NULL,
    TongTien DECIMAL(14, 2) NOT NULL,
    CONSTRAINT PK_DonHang
        PRIMARY KEY CLUSTERED (MaDon)
);

CREATE NONCLUSTERED INDEX IX_DonHang_MaKhach_NgayDat
ON dbo.DonHang (MaKhach, NgayDat);
```

Ý nghĩa:

- Clustered index trên `MaDon` tổ chức hàng dữ liệu theo khóa đó.
- Nonclustered index trên `(MaKhach, NgayDat)` là cấu trúc riêng.
- Row locator trong nonclustered index của bảng clustered thường mang clustering key để định vị hàng ở clustered index.

Nếu bảng là **heap** trong SQL Server (không có clustered index), nonclustered index dùng RID để định vị hàng trong heap.

### 8.1. Vì sao khóa clustered nên được chọn cẩn thận?

Clustering key có thể được mang theo trong các nonclustered index làm row locator. Nếu khóa quá rộng, tổng kích thước các chỉ mục phụ có thể tăng đáng kể.

Một khóa clustered tốt thường có các đặc điểm:

- Ổn định, ít thay đổi.
- Gọn, tránh mang nhiều byte không cần thiết vào các chỉ mục phụ.
- Phù hợp với mẫu truy vấn quan trọng.
- Có tính duy nhất hoặc được DBMS xử lý rõ nếu không duy nhất.

Khóa tăng tuần tự có thể giảm việc chèn vào giữa cây trong một số workload, nhưng chèn tập trung vào một vùng cuối cũng có thể tạo tranh chấp latch/page trong tải ghi cao. Không có quy tắc một chiều áp dụng cho mọi hệ thống.

## 9. Clustered primary key trong InnoDB

InnoDB (storage engine phổ biến của MySQL) tổ chức dữ liệu bảng bằng **clustered index**:

- Nếu bảng có primary key, primary key là clustered index.
- Các hàng dữ liệu nằm ở tầng lá của cấu trúc clustered index.
- Mỗi secondary index lưu khóa secondary cùng với giá trị primary key để định vị hàng trong clustered index.

Ví dụ:

```sql
-- MySQL / InnoDB
CREATE TABLE don_hang (
    ma_don BIGINT NOT NULL,
    ma_khach BIGINT NOT NULL,
    ngay_dat DATE NOT NULL,
    tong_tien DECIMAL(14, 2) NOT NULL,
    PRIMARY KEY (ma_don),
    KEY idx_don_hang_khach_ngay (ma_khach, ngay_dat)
) ENGINE = InnoDB;
```

Đường đi khái quát:

```mermaid
flowchart TD
    Q["Tìm theo ma_khach + ngay_dat"] --> S["Secondary index"]
    S --> K["Primary key của hàng"]
    K --> C["Clustered primary-key index"]
    C --> R["Hàng dữ liệu ở leaf"]
```

Khác với heap có row locator kiểu TID/RID, secondary index của InnoDB mang primary key. Vì thế primary key dài có thể làm **mọi secondary index lớn hơn**.

Nếu không khai báo primary key, InnoDB tìm một unique index phù hợp có các cột `NOT NULL` để làm clustered key; nếu không có, engine có thể tạo một row ID nội bộ. Vì vậy, thiết kế primary key có ảnh hưởng trực tiếp đến tổ chức vật lý và kích thước chỉ mục của InnoDB.

## 10. Index-organized table trong Oracle

Oracle hỗ trợ **Index-Organized Table (IOT)**. Với IOT, hàng được lưu trong cấu trúc B-tree theo primary key thay vì lưu đầy đủ trong một heap riêng rồi dùng chỉ mục để trỏ tới heap.

Ví dụ cú pháp minh họa:

```sql
-- Oracle
CREATE TABLE don_hang_iot (
    ma_don NUMBER(12) PRIMARY KEY,
    ma_khach NUMBER(12) NOT NULL,
    ngay_dat DATE NOT NULL,
    tong_tien NUMBER(14, 2) NOT NULL
)
ORGANIZATION INDEX;
```

IOT có thể phù hợp khi truy cập chủ yếu theo primary key hoặc một phần khóa, và dữ liệu hàng tương đối gọn. Nếu hàng có nhiều cột lớn hoặc ứng dụng thường đọc các cột ngoài khóa, cấu trúc có thể cần overflow segment hoặc phát sinh chi phí truy cập bổ sung.

IOT không phải cách duy nhất Oracle tổ chức bảng. Bảng heap-organized vẫn là lựa chọn thông dụng; cần cân nhắc mẫu truy vấn và kích thước hàng.

## 11. PostgreSQL: CLUSTER không phải clustered table được duy trì liên tục

Đây là điểm dễ nhầm khi so sánh hệ quản trị.

PostgreSQL lưu bảng thông thường dưới dạng heap. Lệnh `CLUSTER` có thể **viết lại bảng theo thứ tự của một chỉ mục** tại thời điểm chạy:

```sql
-- PostgreSQL: giả sử bảng và index đã tồn tại.
CREATE INDEX idx_don_hang_heap_ngay_ma
ON don_hang_heap (ngay_dat, ma_don);

CLUSTER don_hang_heap USING idx_don_hang_heap_ngay_ma;
```

Sau thao tác:

- PostgreSQL sắp xếp lại các hàng trong heap theo thứ tự của chỉ mục được chỉ định.
- Việc tổ chức vật lý này là **một lần tại thời điểm CLUSTER chạy**.
- Những `INSERT` và `UPDATE` về sau không được tự động duy trì thứ tự vật lý đó.
- Muốn sắp xếp lại lần nữa phải chạy `CLUSTER` lại hoặc dùng quy trình viết lại phù hợp.
- Thao tác có thể cần khóa mạnh trên bảng và tạo I/O đáng kể; phải lập kế hoạch vận hành.

Do đó, `CLUSTER` của PostgreSQL **không giống** clustered index được duy trì như cấu trúc tổ chức dữ liệu trong SQL Server hoặc InnoDB.

## 12. Page split, locality và chi phí cập nhật

### 12.1. Page split

Trong cây B-tree/B+ tree, nếu page lá đã đầy mà cần chèn khóa vào vùng đó, DBMS có thể phải chia page và phân bố các khóa sang page mới. Đây là **page split**.

```text
Trước khi chèn:

Leaf A: [10 | 20 | 30 | 40]  (đã đầy)

Chèn khóa 25:

Leaf A: [10 | 20]
Leaf B: [25 | 30 | 40]
```

Sơ đồ chỉ minh họa; DBMS có quy tắc phân chia và cân bằng cụ thể. Page split có thể làm phát sinh ghi thêm, thay đổi liên kết cây và ảnh hưởng tính cục bộ của dữ liệu.

### 12.2. Locality (tính cục bộ)

**Locality** là khả năng các hàng thường được truy cập cùng nhau nằm gần nhau về mặt lưu trữ, giúp giảm số page cần đọc.

Ví dụ:

- Báo cáo cần toàn bộ đơn của khách KH01 trong một khoảng ngày.
- Nếu cấu trúc dữ liệu phù hợp với `(ma_khach, ngay_dat)`, DBMS có thể đọc một vùng khóa liên tục.
- Nếu bảng heap có các hàng của KH01 rải rác trên nhiều page, truy vấn có thể cần nhiều lần truy cập page hơn sau khi tra chỉ mục.

Tuy nhiên, locality là một lợi thế tiềm năng, không phải bảo đảm. Mẫu ghi, kích thước hàng, cập nhật và mức độ phân tán có thể làm thay đổi hiệu quả.

### 12.3. Fill factor và không gian dự phòng

Một số DBMS cho phép dành một phần không gian page để hỗ trợ cập nhật/chèn trong tương lai. Trong PostgreSQL, tham số `fillfactor` của bảng hoặc chỉ mục điều khiển mức lấp đầy mục tiêu khi tạo/viết lại page.

- Fill factor thấp hơn có thể để lại không gian cho cập nhật hoặc chèn tại chỗ trong một số workload.
- Đổi lại, bảng/chỉ mục có thể cần nhiều page hơn, tăng kích thước và số page phải đọc.
- Giá trị phù hợp phụ thuộc tỷ lệ đọc/ghi, kiểu cập nhật và cấu trúc chỉ mục.

Không nên giảm fill factor chỉ vì nghe rằng “càng nhiều chỗ trống càng nhanh”. Cần đo trước và sau trên workload đại diện.

## 13. Chọn khóa tổ chức dữ liệu như thế nào?

Nếu DBMS cho phép lựa chọn clustering key hoặc index-organized key, cần xem xét:

### 13.1. Mẫu truy vấn chủ đạo

Hỏi:

- Hệ thống thường tìm theo primary key hay theo một thuộc tính khác?
- Truy vấn có thường đọc một khoảng khóa liên tục không?
- Có cần lấy nhiều hàng gần nhau theo khách hàng, thời gian hoặc nhóm nghiệp vụ không?
- Tỷ lệ truy vấn đọc một hàng so với truy vấn đọc hàng loạt là bao nhiêu?

Khóa tổ chức nên phục vụ các truy vấn có tầm quan trọng và tần suất cao, thay vì chọn chỉ vì tên cột có vẻ hợp lý.

### 13.2. Độ rộng và tính ổn định của khóa

Khóa ngắn giúp:

- Giảm dung lượng node và page chỉ mục.
- Giảm chi phí row locator trong secondary index ở các DBMS dùng clustering key làm locator.
- Tăng số khóa có thể chứa trong một page, có thể giảm độ sâu cây.

Khóa ít thay đổi giúp tránh việc di chuyển hàng hoặc cập nhật nhiều chỉ mục khi khóa tổ chức thay đổi.

### 13.3. Tính tuần tự và tải ghi

Khóa tăng dần có thể làm chèn tập trung vào vùng cuối, tránh nhiều page split ở giữa cây trong một số workload. Nhưng trong hệ thống ghi đồng thời rất cao, vùng cuối có thể trở thành điểm nóng. Khóa phân tán có thể giảm điểm nóng nhưng làm tăng ghi ngẫu nhiên và page split.

Phải đánh giá trên dữ liệu thật hoặc dữ liệu mô phỏng có phân bố tương tự.

### 13.4. Chi phí secondary index

Trong InnoDB, secondary index mang primary key. Trong SQL Server, nonclustered index mang clustering key làm locator. Vì vậy, một clustering key quá rộng có thể làm tăng đáng kể dung lượng toàn bộ chỉ mục phụ.

Ở PostgreSQL heap, index thường trỏ đến TID thay vì mang primary key làm row locator; trade-off này khác. Không nên áp dụng máy móc một quy tắc của InnoDB cho PostgreSQL hoặc SQL Server.

## 14. Ví dụ chọn cách tổ chức theo workload

Giả sử có ba loại bảng:

| Bảng | Mẫu truy cập | Hướng cân nhắc |
| --- | --- | --- |
| Nhật ký sự kiện rất lớn, thường quét theo khoảng thời gian và ghi liên tục | Ghi nhiều, đọc theo thời gian, ít cập nhật hàng cũ. | Heap kèm chỉ mục thời gian hoặc tổ chức theo thời gian phù hợp khả năng DBMS; cân nhắc partitioning nếu cần quản lý vòng đời dữ liệu. |
| Chi tiết tài khoản thường tìm theo mã tài khoản và đọc nhiều giao dịch gần nhau theo thời gian | Tìm theo khóa và range scan theo tài khoản/thời gian. | Cấu trúc có thứ tự theo `(ma_tk, thoi_diem, ma_giao_dich)` có thể hữu ích nếu DBMS hỗ trợ và workload xác nhận lợi ích. |
| Bảng danh mục nhỏ, thường quét toàn bộ và cập nhật ít | Quét bảng và join theo mã. | Heap với primary-key index thường đã đủ; key-organized storage có thể không đem lại lợi ích đáng kể. |

Đây là hướng phân tích, không phải kết luận bắt buộc. Partitioning, clustering, indexing và lựa chọn storage organization giải quyết những vấn đề khác nhau và có thể được kết hợp.

## 15. Heap, clustered index và partitioning không phải một khái niệm

| Khái niệm | Giải quyết điều gì? | Ví dụ |
| --- | --- | --- |
| **Heap organization** | Cách các hàng được đặt trong vùng dữ liệu mà không duy trì thứ tự toàn bảng theo khóa. | Bảng heap trong PostgreSQL hoặc SQL Server. |
| **Clustered/key-organized storage** | Tổ chức hàng theo khóa để tìm kiếm và range scan có thứ tự. | Clustered index SQL Server, clustered index InnoDB, Oracle IOT. |
| **Secondary index** | Tạo đường truy cập bổ sung theo thuộc tính khác. | B-tree trên `ma_khach` hoặc `ngay_dat`. |
| **Partitioning** | Chia bảng logic thành các phần vật lý theo quy tắc phân vùng. | Partition theo tháng hoặc theo vùng. |

Một bảng partitioned vẫn có thể có heap hoặc cấu trúc chỉ mục trong từng partition, tùy DBMS. Partitioning không tự làm mỗi hàng được sắp xếp theo khóa, và clustered index không tự thay thế chiến lược quản lý vòng đời dữ liệu.

## 16. Quy trình đánh giá bằng kế hoạch truy vấn

Không nên quyết định chỉ dựa trên lý thuyết. Có thể dùng quy trình:

1. **Xác định workload:** thu thập truy vấn đọc/ghi quan trọng, tần suất, số hàng trả về và độ trễ mục tiêu.
2. **Xác định độ hạt và khóa:** làm rõ mỗi hàng biểu diễn gì, khóa duy nhất nào tồn tại, khóa nào ổn định.
3. **Đo đường cơ sở:** lưu kế hoạch truy vấn, thời gian, logical/physical reads, kích thước bảng và chỉ mục.
4. **Thử cấu trúc phù hợp:** tạo heap/index hoặc clustered/key-organized option trong môi trường thử nghiệm; dùng cùng bộ dữ liệu và workload.
5. **Đo cả đọc lẫn ghi:** không chỉ đo truy vấn SELECT; đo INSERT, UPDATE, DELETE, page split, dung lượng và chi phí bảo trì.
6. **Kiểm tra tính đúng:** xác nhận khóa, ràng buộc, thứ tự kết quả và dữ liệu không đổi khi tổ chức lại.
7. **Lập kế hoạch triển khai:** xem xét khóa, thời gian xây dựng lại, dung lượng tạm, backup và khả năng rollback.

### 16.1. PostgreSQL EXPLAIN

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ma_don, ma_khach, ngay_dat, tong_tien
FROM don_hang_heap
WHERE ngay_dat >= DATE '2026-01-01'
  AND ngay_dat < DATE '2026-02-01'
ORDER BY ngay_dat, ma_don;
```

Quan sát:

- `Seq Scan` hay `Index Scan` được chọn?
- Có bước `Sort` không?
- Bao nhiêu page được đọc từ cache và bao nhiêu lần đọc vật lý?
- Số hàng ước lượng có gần với số hàng thực tế không?
- Có cần một chỉ mục ghép phù hợp với điều kiện lọc và thứ tự không?

Một kế hoạch dùng index không tự động là tốt hơn; hãy so thời gian và buffer trên dữ liệu có kích thước đại diện.

### 16.2. Lưu ý khi đo

- Chạy nhiều lần để phân biệt lần đọc lạnh và nóng trong cache.
- Dùng cùng dữ liệu, cùng tham số và điều kiện môi trường.
- Đo cả độ trễ trung vị và các phân vị cao nếu ứng dụng nhạy với tail latency.
- Không chỉ đo một truy vấn riêng lẻ; workload đồng thời có thể tạo kết quả khác.
- Ghi lại phiên bản DBMS và cấu hình, vì bộ tối ưu truy vấn có thể thay đổi theo phiên bản.

## 17. Những sai lầm thường gặp

**Sai lầm 1 — “Heap nghĩa là dữ liệu không có chỉ mục.”**  
Không. Heap có thể có nhiều chỉ mục B-tree hoặc loại chỉ mục khác. Heap mô tả cách lưu hàng; chỉ mục mô tả đường truy cập.

**Sai lầm 2 — “Có PRIMARY KEY thì bảng tự được sắp xếp vật lý theo khóa.”**  
Không đúng với PostgreSQL heap. Trong SQL Server, clustered primary key có thể tổ chức hàng theo khóa; trong InnoDB primary key là clustered index. Phải biết DBMS đang dùng.

**Sai lầm 3 — “Clustered index là một chỉ mục phụ giống mọi B-tree khác.”**  
Không trong SQL Server và InnoDB: tầng lá của clustered structure chứa dữ liệu hàng. Cách triển khai và thuật ngữ khác nhau giữa DBMS.

**Sai lầm 4 — “Không cần ORDER BY nếu bảng đã clustered.”**  
Không. Chỉ `ORDER BY` mới đảm bảo thứ tự kết quả SQL.

**Sai lầm 5 — “Key-organized luôn nhanh hơn heap.”**  
Không. Range scan có thể tốt hơn, nhưng ghi ngẫu nhiên, page split, khóa rộng và quét toàn bảng có thể làm chi phí tăng.

**Sai lầm 6 — “Khóa clustered càng nhiều cột càng tốt.”**  
Không. Khóa rộng có thể làm cây và secondary index lớn hơn; chỉ thêm cột khi nó phục vụ định danh hoặc workload có lý do rõ.

**Sai lầm 7 — “PostgreSQL CLUSTER tự duy trì thứ tự sau mọi INSERT.”**  
Không. `CLUSTER` viết lại bảng theo chỉ mục tại thời điểm chạy; thay đổi về sau không tự duy trì thứ tự vật lý đó.

**Sai lầm 8 — “VACUUM hoặc rebuild index là cùng một thao tác.”**  
Không. VACUUM xử lý tuple chết và không gian trong heap; rebuild index tạo lại cấu trúc chỉ mục. Chúng có mục tiêu và tác động vận hành khác nhau.

**Sai lầm 9 — “Partitioning thay thế clustering.”**  
Không. Partitioning chia bảng thành các phần; cách tổ chức hàng bên trong mỗi phần vẫn là một quyết định khác.

**Sai lầm 10 — “Một kế hoạch EXPLAIN dùng index chắc chắn nhanh.”**  
Không. Phải đánh giá số page đọc, số hàng thực tế, buffer, thời gian và workload tổng thể.

## 18. Bài tập tự kiểm tra

**Câu 1.** Heap-organized table là gì? Nó có thể có primary key và secondary index không?

*Gợi ý đáp án:* Heap lưu hàng trong vùng dữ liệu không duy trì thứ tự toàn bảng theo một khóa cụ thể. Nó vẫn có thể có primary key và nhiều secondary index; ví dụ PostgreSQL tạo B-tree cho primary key nhưng bảng vẫn là heap.

**Câu 2.** Vì sao truy vấn `SELECT * FROM don_hang` không được giả định trả hàng theo khóa chính?

*Gợi ý đáp án:* SQL không bảo đảm thứ tự hàng nếu thiếu `ORDER BY`. Thứ tự vật lý hoặc kế hoạch thực thi có thể thay đổi.

**Câu 3.** Với heap trong PostgreSQL, chỉ mục B-tree thường tìm hàng bằng cách nào?

*Gợi ý đáp án:* Chỉ mục tìm khóa rồi trả TID (địa chỉ tuple); DBMS dùng TID để truy cập page heap lấy hàng nếu cần.

**Câu 4.** Trong SQL Server, tầng lá của clustered index chứa gì?

*Gợi ý đáp án:* Chính các hàng dữ liệu của bảng; bảng thông thường có tối đa một clustered index.

**Câu 5.** Vì sao primary key rộng có thể gây chi phí lớn trong InnoDB?

*Gợi ý đáp án:* Secondary index mang primary key làm row locator; khóa rộng làm các secondary index lớn hơn.

**Câu 6.** Oracle IOT khác heap-organized table ở điểm nào?

*Gợi ý đáp án:* IOT lưu hàng trong cấu trúc B-tree theo primary key thay vì lưu hàng đầy đủ trong heap riêng rồi dùng chỉ mục trỏ đến heap.

**Câu 7.** PostgreSQL `CLUSTER` có tự duy trì thứ tự vật lý sau các lần INSERT tiếp theo không?

*Gợi ý đáp án:* Không. Nó viết lại bảng theo thứ tự chỉ mục tại thời điểm chạy; các cập nhật sau đó không tự duy trì thứ tự.

**Câu 8.** Vì sao key-organized storage có thể phù hợp với truy vấn theo khoảng?

*Gợi ý đáp án:* Cấu trúc có thứ tự giúp tìm điểm bắt đầu rồi duyệt các khóa liên tiếp; nếu hàng được lưu gần nhau theo khóa, có thể cải thiện locality.

**Câu 9.** Nêu hai chi phí có thể phát sinh khi chèn vào giữa cây B-tree.

*Gợi ý đáp án:* Page split/tái cân bằng và I/O ghi bổ sung; có thể làm giảm locality hoặc tăng phân mảnh.

**Câu 10.** Partitioning và clustered index có thay thế nhau không?

*Gợi ý đáp án:* Không. Partitioning chia bảng thành các phần; clustered/key-organized storage quyết định cách dữ liệu được tổ chức theo khóa trong cấu trúc tương ứng.

**Câu 11.** Nếu truy vấn cần 90% số hàng của bảng heap, có phải luôn dùng index scan?

*Gợi ý đáp án:* Không. Sequential/heap scan có thể rẻ hơn nhiều lần tra index rồi truy cập page phân tán; cần xem kế hoạch và đo.

**Câu 12.** Nêu ba yếu tố nên cân nhắc khi chọn clustering key.

*Gợi ý đáp án:* Mẫu truy vấn/range scan, độ rộng và tính ổn định của khóa, chi phí secondary index, phân bố ghi và nguy cơ điểm nóng/page split.

## Tổng kết

**Heap-organized storage** đặt hàng trong các page dữ liệu mà không duy trì thứ tự toàn bảng theo một khóa cụ thể; chỉ mục thường cung cấp khóa tìm kiếm và row locator để truy cập hàng. **Key-organized storage** đặt dữ liệu trong cấu trúc có thứ tự theo khóa, có thể cải thiện truy cập theo khóa và range scan nhờ tính cục bộ, nhưng có thể tăng chi phí chèn, cập nhật, page split và kích thước chỉ mục phụ.

Các hệ quản trị hiện thực khác nhau: PostgreSQL dùng heap và chỉ mục trỏ đến TID, `CLUSTER` chỉ sắp xếp lại vật lý tại thời điểm chạy; SQL Server có clustered index với hàng ở tầng lá; InnoDB tổ chức dữ liệu theo clustered primary key và secondary index mang primary key; Oracle cung cấp index-organized table. Vì vậy, hãy chọn cấu trúc dựa trên **DBMS cụ thể, mẫu truy vấn, độ rộng khóa, tỷ lệ đọc/ghi và kết quả đo**, đồng thời luôn dùng `ORDER BY` khi ứng dụng cần thứ tự kết quả xác định.
