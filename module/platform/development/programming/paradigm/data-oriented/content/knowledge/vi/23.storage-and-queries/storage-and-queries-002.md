# Lưu theo hàng và lưu theo cột: đặc điểm truy cập

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **lưu theo hàng** (*row-oriented storage*) với **lưu theo cột** (*column-oriented storage*) bằng cách mô tả nơi đặt các giá trị của cùng một bản ghi và cùng một thuộc tính.
2. Phân biệt **mô hình quan hệ logic**, **bố cục vật lý của DBMS**, **cấu trúc dữ liệu trong RAM** và **định dạng file**; không đồng nhất một bảng SQL với một cách lưu bytes cụ thể.
3. Phân tích chi phí của **tra cứu một bản ghi**, **đọc nhiều thuộc tính của một bản ghi**, **quét một vài cột trên nhiều bản ghi**, **lọc**, **tổng hợp**, **cập nhật** và **chèn hàng loạt**.
4. Giải thích sự liên hệ giữa **row store/AoS** và **column store/SoA**, cache locality, CPU prefetch, vectorization, nén và băng thông bộ nhớ.
5. Hiểu **projection pushdown**, **predicate pushdown**, **partition pruning**, **row-group/segment pruning**, **late materialization** và sự khác nhau giữa chúng.
6. Dùng mô hình chi phí bytes/I/O/CPU để đánh giá khi nào thay đổi bố cục giúp ích, khi nào **index, query plan hoặc thuật toán** quan trọng hơn.
7. Biết các đánh đổi của **OLTP**, **OLAP**, **MVCC**, point updates, delta stores, compaction, snapshots và tính nhất quán.
8. Viết ví dụ **Java 17** có hai biểu diễn Row/Column phía sau **cùng một typed API**, truy vấn và kiểm thử cho kết quả tương đương.
9. Thiết kế benchmark đọc/truy vấn công bằng, không nhầm **ít field trong SELECT** với bằng chứng DB thực sự đọc ít bytes từ storage.
10. Đề xuất giải pháp **row, column hoặc hybrid** từ mẫu truy cập thực tế, có xét workload đồng thời, thời gian đáp ứng, cập nhật, độ phức tạp vận hành và hợp đồng dữ liệu.

---

## 1. Đặt câu hỏi bằng truy vấn, không bằng khẩu hiệu “cột nhanh hơn”

Giả sử một dịch vụ lưu 10 triệu đơn hàng. Mỗi đơn có ID, thời gian, quốc gia, trạng thái, số tiền và nhiều metadata.

Hai yêu cầu xuất hiện trong cùng hệ thống:

**Yêu cầu A — Xem chi tiết một đơn hàng:**

```sql
SELECT id, customer_id, occurred_at,
       country, status, amount_cents, shipping_address
FROM orders
WHERE id = 501234;
```

**Yêu cầu B — Tính doanh thu theo quốc gia:**

```sql
SELECT country, SUM(amount_cents) AS revenue_cents
FROM orders
WHERE status = 'paid'
  AND occurred_at >= :from_time
GROUP BY country;
```

Yêu cầu A chọn **một vài bản ghi nhưng nhiều trường**. Yêu cầu B có thể cần xem **rất nhiều bản ghi nhưng rất ít trường**.

Hai cách bố trí dữ liệu phổ biến tối ưu cho hai mẫu truy cập khác nhau:

- **Theo hàng (*row-oriented*)**: đặt các giá trị của một bản ghi gần nhau. Đọc một đơn hàng đầy đủ có thể thuận.
- **Theo cột (*column-oriented*)**: đặt các giá trị của cùng thuộc tính gần nhau. Quét cột `status`, `occurred_at`, `country` và `amount_cents` có thể tránh đọc nhiều metadata không cần.

Không có kết luận rằng mọi point lookup ở row store đều nhanh hơn mọi column store: **index, cache, nén, số cột, chọn lọc và execution engine** có thể đảo kết quả. Chúng ta cần nói rõ **truy vấn nào, trên layout nào, chạy ở điều kiện nào**.

Bài **“Lưu theo hàng và lưu theo cột: đặc điểm truy cập”** thuộc chương **Lưu trữ và truy vấn** của module **DATA_ORIENTED_PROGRAMMING**. Liên hệ với module:

- **Data-Oriented Programming (DOP)**: mô tả dữ liệu/hợp đồng, phép xử lý, validation và quyền sở hữu tường minh; API không nên buộc người dùng phụ thuộc layout nội bộ.
- **Data-Oriented Design (DOD)**: quan tâm pattern truy cập thực, số bytes cần di chuyển, tính cục bộ, batch, cache, SIMD và độ phức tạp của thay đổi cấu trúc.
- **Thiết kế hệ thống**: xem transaction, snapshot, index, concurrency, dữ liệu lạnh/nóng và chi phí vận hành, không chỉ microbenchmark một vòng `for`.

## 2. Cùng một bảng logic, hai bố cục vật lý khác nhau

Xét bảng logic có bốn bản ghi:

| ID | country | status | amount_cents | customer_name |
|---|---|---|---:|---|
| 101 | VN | paid | 12.500 | An |
| 102 | US | paid | 9.000 | Bo |
| 103 | VN | pending | 7.500 | Chi |
| 104 | VN | paid | 5.000 | Du |

### 2.1. Lưu theo hàng

Một hình dung đơn giản về record-oriented layout:

```text
[Row 101: ID | VN | paid    | 12500 | An ]
[Row 102: ID | US | paid    |  9000 | Bo ]
[Row 103: ID | VN | pending |  7500 | Chi]
[Row 104: ID | VN | paid    |  5000 | Du ]
```

Để lấy **tất cả trường của ID=103**, hệ thống có thể đọc một record sau khi tìm vị trí bằng index.

Để tính `SUM(amount_cents)` theo quốc gia trên **mọi row**, hệ thống có thể phải tiến qua các row hoặc page chứa nhiều trường không được dùng — tùy layout, kỹ thuật late fetch và engine. Các byte khách hàng/tên/địa chỉ có thể vẫn nằm cùng page/buffer.

### 2.2. Lưu theo cột

Một hình dung về column-oriented layout:

```text
id:             [101 | 102 | 103 | 104]
country:        [ VN | US  | VN  | VN ]
status:         [paid|paid |pend.|paid]
amount_cents:   [12500|9000|7500 |5000]
customer_name:  [ An | Bo  | Chi | Du  ]
```

Quét thống kê thường chỉ cần những cột phục vụ filter/group/sum. Reader có thể bỏ qua payload của `customer_name` nếu format và plan cho phép **column projection**.

Nhưng nếu lấy đầy đủ một đơn hàng, phải ghép các giá trị **cùng vị trí logic** qua nhiều cột/segment. Điều này có thể tốn nhiều thao tác hơn một row record, đặc biệt khi các cột nằm trên những page khác nhau.

### 2.3. Bản ghi là thực thể logic; slot không phải ID

Trong cả hai bố cục:

- ID 103 vẫn là cùng một đơn hàng.
- Thứ tự vật lý có thể đổi do sort, compaction hoặc index rebuild.
- Slot số 2 không phải ID nghiệp vụ bền vững.
- Các cột phải duy trì một **mapping row identity/position** nhất quán.
- Khi đọc bản ghi qua nhiều phần lưu trữ, engine phải giữ đúng **snapshot/version**, không ghép trường từ những trạng thái không tương thích.

**Không đưa offset hoặc vị trí mảng vật lý thành domain ID công khai** nếu hệ thống cần sort, compact hoặc thay backend.

## 3. Phân biệt bốn lớp kiến trúc

Nói “lưu theo cột” mà không chỉ rõ lớp đang xét sẽ dễ dẫn tới so sánh sai.

| Lớp | Row-oriented có thể là | Column-oriented có thể là |
|---|---|---|
| **Mô hình dữ liệu logic** | Bản ghi có ID và nhiều thuộc tính | Vẫn **cùng bảng/quan hệ logic** |
| **File/storage vật lý** | Record trên pages, heap/clustered layout | Column segments, chunks/pages theo nhóm |
| **Bộ nhớ runtime** | `Order[]` chứa object/record references | `long[] amounts`, `int[] countryCodes` |
| **API/truy vấn** | `findById`, `getOrder` | `scanRevenue`, projected batch |

SQL `SELECT ... FROM orders` không tiết lộ chắc chắn DBMS cất bảng ở row store hay column store. Hai hệ quản trị có thể đưa cùng kết quả logic từ các layout khác nhau.

### 3.1. Row store trong database không hẳn là một mảng struct C

Row store thường có:

- Page/tuple header, transaction metadata hoặc visibility markers.
- Biến độ dài đối với `VARCHAR`/`JSON`, null bitmap và có thể out-of-row storage cho giá trị lớn.
- Index riêng biệt giúp tìm row.
- Free space và page fragmentation.
- Quy tắc MVCC, update/delete hoặc redo/undo logs.

Do đó, hình “Row 101 nằm thành một dãy các bytes cạnh nhau” chỉ là **sơ đồ nguyên lý**; không khẳng định mọi trường đều lưu cùng page hay mọi DBMS ghi tuple cùng một cách.

### 3.2. Column store trong database không hẳn có một mảng duy nhất mỗi cột

Columnar storage thường tổ chức theo **phân đoạn hoặc row group**:

```text
Row group 0: rows 0..9999
  country segment
  status segment
  amount segment
  customer segment

Row group 1: rows 10000..19999
  country segment
  status segment
  amount segment
  customer segment
```

Các segment có thể:

- Được nén riêng theo encoding/phân phối giá trị.
- Có metadata min/max, null counts, dictionary hoặc index.
- Được đọc thành **batch vectorized**.
- Chịu giới hạn row group size, page size, compression block và cache.

Không nên giả định một cột là một vùng bytes duy nhất kéo dài qua cả bảng nhiều tỷ row.

### 3.3. AoS và SoA là liên hệ, không phải định nghĩa DBMS

Trong RAM:

- **Array of Structures (AoS)**: `Order[]` hoặc array chứa các record/bản ghi.
- **Structure of Arrays (SoA)**: nhiều mảng typed đồng bộ theo vị trí.

AoS/SoA giúp hiểu locality; nhưng khả năng SQL point lookup/transaction còn phụ thuộc index, storage engine và snapshot isolation. **Một vòng Java trên SoA không chứng minh query engine cột của database sẽ có cùng tốc độ.**

## 4. Một bảng đặc điểm truy cập cần ghi nhớ

| Loại truy cập | Row-oriented có xu hướng thuận | Column-oriented có xu hướng thuận | Điều phải kiểm tra |
|---|---|---|---|
| Lấy 1 row đầy đủ theo PK | Thường có | Có thể phải ghép nhiều cột | Index, cache, point lookup latency |
| Cập nhật vài field của một row | Thường dễ tổ chức | Có thể cần delta/update structures | MVCC/WAL, write amplification |
| Chèn một transaction nhỏ | Thường thích hợp | Có thể cần batch/memtable | Write latency, commit/fsync |
| Quét toàn bảng, chỉ 2/50 cột | Có thể đọc nhiều bytes không dùng | Thường có lợi | Projection pushdown thực tế |
| SUM/AVG/COUNT trên dữ liệu lớn | Có thể qua index hoặc scan | Thuận cho scan/vectorization | Độ chọn lọc, nén, nulls |
| SELECT nhiều cột của nhiều row | Có thể phù hợp | Có thể phải materialize row | Số cột, layout và output |
| GROUP BY vài cột | Tùy index và thuật toán | Thường hỗ trợ batch/dictionary tốt | Cardinality, hash aggregate memory |
| Point lookup 1% row có index tốt | Thường cạnh tranh mạnh | Không tự ưu thế | Covering/column index, clustering |
| Append khối lớn cho phân tích | Có thể | Thuận cho column batch compression | Ingest cost, row groups, compaction |
| Read-after-write ngay | Phù hợp nếu transaction engine hỗ trợ | Phải xét delta/visibility | Consistency SLA |
| Nhiều UPDATE/DELETE nhỏ | Thường thuận hơn theo thiết kế OLTP | Có thể tăng rewrite/merge cost | MVCC, tombstones, background jobs |

Đây là **xu hướng**, không phải bảng xếp hạng cố định. Một row-store có covering index phù hợp có thể giải quyết narrow aggregation mà không cần đọc toàn bộ row heap. Một column-store có index/delta store có thể hỗ trợ point updates tốt trong phạm vi được thiết kế.

## 5. Kỹ thuật đầu tiên: giảm bytes không cần đọc

Giả sử bảng có:

- \(N=10.000.000\) row.
- \(C=20\) cột.
- Mỗi giá trị có payload trung bình giả định \(b=8\) byte, bỏ qua khác biệt độ dài.
- Truy vấn chỉ cần \(k=3\) cột.

**Payload theo phép tính đơn giản:**

\[
B_{\mathrm{all}}=N\cdot C\cdot b
=10^7\cdot20\cdot8
=1.600.000.000\text{ byte}.
\]

\[
B_{\mathrm{selected}}=N\cdot k\cdot b
=10^7\cdot3\cdot8
=240.000.000\text{ byte}.
\]

Tỷ lệ \(B_{\mathrm{selected}}/B_{\mathrm{all}}=15\%\). Trong mô hình lý tưởng, đọc ba cột cần **ít hơn khoảng 85% payload** so với đọc toàn bộ 20 cột.

**Không kết luận** “query column store nhanh hơn 6,67 lần”: thời gian còn có:

- Index, row-group metadata và scan setup.
- Nén/giải nén, null bitmap, dictionary và column encodings.
- Bytes của những cột phụ cần cho predicate/authorization.
- Cache hit, storage/network I/O và parallelism.
- CPU cho filter/aggregation, branch, vectorized execution.
- Chi phí materialize và serialize output.
- Bố cục row store thực có out-of-row values, covering indexes hoặc late fetch.

Số liệu trên là **bài toán payload**, không phải benchmark được đo trên một DBMS.

### 5.1. Projection theo SQL

```sql
-- Chỉ cần các cột phục vụ phép lọc và tổng.
SELECT country, SUM(amount_cents) AS total_cents
FROM orders
WHERE status = 'paid'
GROUP BY country;
```

Dù output chỉ gồm `country` và `total_cents`, engine còn cần đọc **status** để lọc nếu không có index/metadata tương đương. Vì thế tập cột dùng bởi truy vấn có thể là:

\[
\{\text{country},\text{amount\_cents},\text{status}\}.
\]

Không tính projection chỉ bằng số cột xuất hiện sau `SELECT`; phải tính những cột dùng trong `WHERE`, `JOIN`, `GROUP BY`, `ORDER BY` và điều kiện quyền.

### 5.2. Phân biệt logical row count và physical bytes

Trên row store, một số trường rất lớn có thể lưu ngoài page hoặc được nén, còn một số trường dùng thường xuyên nằm trong index. Chọn ít cột **không nhất thiết** buộc engine đọc từng byte của mọi trường trong bảng. Trên column store, query có thể phải đọc thêm row ID/position, validity bitmap hoặc metadata.

Muốn xác nhận bytes thực, hãy xem query plan, instrumentation I/O/CPU và cache hit trên DBMS mục tiêu.

## 6. CPU cache và locality: vì sao SoA thường thuận cho quét hẹp?

Giả sử muốn cộng tất cả `amount_cents`.

### 6.1. Vòng lặp trên AoS object

```java
long sum = 0L;
for (Order order : orders) {
    sum = Math.addExact(sum, order.amountCents());
}
```

Nếu `orders` là `Order[]`, các phần tử mảng chứa **reference** tới các object record (trừ các tối ưu nội bộ đặc biệt của runtime). CPU phải dereference mỗi phần tử; object có thể nằm rải rác trong heap.

### 6.2. Vòng lặp trên cột primitive

```java
long sum = 0L;
for (long amount : amountCentsColumn) {
    sum = Math.addExact(sum, amount);
}
```

`long[]` chứa các giá trị primitive theo chỉ số liên tục, thường thuận cho:

- Spatial locality: một cache line có thể mang nhiều giá trị cần.
- Hardware prefetch khi đọc tuần tự.
- Ít pointer chasing.
- Xử lý theo batch và một số cơ hội auto-vectorization khi semantics cho phép.
- Tránh dựng DTO cho mỗi phần tử trong một aggregate nội bộ.

Không được khẳng định `Math.addExact` chắc chắn vectorize: phép kiểm tra overflow, tính kết hợp, aliasing và compiler optimization có thể hạn chế SIMD. Nếu hợp đồng đòi phát hiện overflow hoặc thứ tự tính toán xác định, không được nới lỏng phép toán chỉ để compiler tạo instruction vector.

### 6.3. Đọc nhiều field của một row có câu chuyện khác

Một tác vụ hiển thị đơn hàng thường cần `id`, `customer`, `status`, `amount`, `shippingAddress` cùng lúc. Một row representation có thể lấy nhiều field gần nhau; column representation có thể phải tìm nhiều segment/offset, dựng lại Row/DTO.

**Cùng dữ liệu, hai mẫu truy cập**:

```text
Point lookup:
    Row layout:       [ID | status | amount | customer | ...]
                        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    Column layout:    id[i], status[i], amount[i], customer[i], ...

Scan narrow columns:
    Row layout:       row1[... amount ...], row2[... amount ...], ...
    Column layout:    amounts[0..N)
```

Thực tế phụ thuộc compression, cache và indexes; mô hình chỉ giúp thấy **chi phí di chuyển dữ liệu không cần**.

## 7. Nén dữ liệu: cùng loại giá trị đặt gần nhau tạo cơ hội

Column-oriented layout có thể nâng hiệu quả nén khi các giá trị trong một cột có miền và phân phối gần nhau.

### 7.1. Dictionary encoding

Cột `status` gồm nhiều lần lặp lại:

```text
paid, paid, pending, paid, cancelled, paid, ...
```

Thay vì lặp cả chuỗi:

```text
dictionary: 0 -> paid
            1 -> pending
            2 -> cancelled
codes:      0, 0, 1, 0, 2, 0, ...
```

Một số phép lọc có thể so trên codes mà không giải mã String cho từng row, **nếu engine bảo toàn đúng dictionary mapping và semantics**.

### 7.2. Run-length encoding (RLE)

Nếu dữ liệu được sắp theo thời gian/country, có thể có một chuỗi dài cùng `country=VN`:

```text
VN, VN, VN, VN, VN, US, US, US, ...
=> (VN,5), (US,3), ...
```

RLE hữu ích khi có các run dài; nếu giá trị xen kẽ liên tục, RLE có thể không giúp.

### 7.3. Delta encoding và bit packing

Cột timestamp tăng dần có thể lưu sai khác giữa các giá trị liền kề. Một cột chứa ID/giá trị trong miền nhỏ có thể dùng bit packing.

Mức tiết kiệm tùy **phân phối giá trị, thứ tự sắp xếp, codec và block size**; không có bảo đảm “cột nào cũng nén tốt”.

### 7.4. Nén giảm I/O nhưng có chi phí CPU

Một truy vấn lưu trữ 100 MB nén thay vì 800 MB thô có thể giảm I/O. Nhưng engine cần giải nén/scan, tốn CPU và có thể cần buffer tạm. Với workload tính toán đã CPU-bound, một codec nén quá mạnh có thể làm tổng thời gian tăng.

**Đánh giá cost end-to-end:** bytes đọc từ storage/network, CPU giải nén, memory peak và chi phí serialization output. Dữ liệu nóng trong RAM có thể có tradeoff khác dữ liệu lạnh trên object storage.

## 8. Row groups, segments, zone maps và việc bỏ qua dữ liệu

Một column store có thể lưu metadata cho từng row group hoặc segment, chẳng hạn giá trị nhỏ nhất/lớn nhất của một cột.

Giả sử có ba row group được sắp tương đối theo `occurred_day`:

| Row group | Min day | Max day | Row count |
|---|---|---|---:|
| G0 | 2026-01-01 | 2026-01-05 | 10.000 |
| G1 | 2026-01-06 | 2026-01-10 | 10.000 |
| G2 | 2026-01-11 | 2026-01-15 | 10.000 |

Query:

```sql
SELECT SUM(amount_cents)
FROM orders
WHERE occurred_day >= DATE '2026-01-12';
```

Nếu metadata đáng tin và semantics của cột/ngày phù hợp:

- G0: max ngày trước 12/01 → bỏ qua.
- G1: max ngày trước 12/01 → bỏ qua.
- G2: có thể chứa ngày từ 12/01 trở đi → phải đọc/kiểm tra.

Đây là **segment/row-group pruning**. Nó có thể giảm bytes I/O dù chưa giải mã từng giá trị. Tuy nhiên, nếu dữ liệu trộn ngày ngẫu nhiên trong mỗi group thì min/max rất rộng và khả năng pruning kém.

### 8.1. Không suy rằng min/max luôn đủ

Cần xét:

- Null và giá trị đặc biệt/NaN theo ngữ nghĩa cột.
- Timezone, collation, case normalization và kiểu dữ liệu.
- Metadata bị thiếu, cũ hoặc không được engine tin cậy.
- Predicate chứa hàm biến đổi làm engine không sử dụng statistics trực tiếp.
- Biến thể schema hay encoding.
- Dữ liệu chưa compaction/delta chưa gộp vào segment chính.

**Pruning là tối ưu cần bảo toàn nghĩa**, không phải quyền bỏ qua những row có thể thỏa điều kiện.

### 8.2. Bốn kỹ thuật có tên gần nhau

| Kỹ thuật | Bỏ qua/đẩy xuống phần nào? | Ví dụ |
|---|---|---|
| **Projection pushdown** | Không đọc cột không cần | Chỉ đọc `status` và `amount` |
| **Predicate pushdown** | Đánh giá filter ở tầng reader/storage | `status='paid'` khi scan |
| **Partition pruning** | Không mở partition không liên quan | Chỉ ngày `2026-01` |
| **Row-group pruning** | Bỏ segment theo metadata | Max `occurred_day` trước ngày lọc |

Predicate pushdown có thể vẫn **đọc dữ liệu** để đánh giá từng row. Row-group pruning có thể bỏ **nguyên một khối** mà không giải mã từng giá trị. Projection pushdown chọn **cột**, không tự loại **row**.

## 9. Độ chọn lọc và chỉ mục có thể quan trọng hơn layout

**Selectivity** có thể hiểu là tỷ lệ row thỏa predicate so với tổng số row.

- Truy vấn `WHERE id = 501234` thường rất chọn lọc khi `id` unique.
- Truy vấn `WHERE status = 'paid'` có thể chọn tới phần lớn bảng.
- Truy vấn `WHERE country='VN' AND amount>...` phụ thuộc phân bố dữ liệu.

### 9.1. Khi chỉ cần vài row: index lookup

Một row store có index trên `id` có thể tìm vị trí row nhanh, thay vì scan hàng triệu row. Column store cũng có thể xây index hoặc dùng metadata đặc biệt. Tình huống này phụ thuộc **index access path**, không thể suy từ nhãn row/column một mình.

### 9.2. Covering index trên row store

Một index có thể chứa đủ các cột phục vụ phép đọc:

```sql
-- Ý tưởng chung; cú pháp INCLUDE và cấu trúc index
-- phụ thuộc hệ quản trị đang dùng.
CREATE INDEX idx_orders_status_country
  ON orders(status, country)
  INCLUDE (amount_cents);
```

Nếu DBMS hỗ trợ và optimizer chọn đường đó, query lọc `status`, nhóm `country`, tính `SUM(amount_cents)` có thể được phục vụ **một phần hoặc toàn bộ từ index**, không cần load toàn bộ row heap. Tuy nhiên cơ chế visibility/MVCC có thể vẫn cần heap fetch trên một số DBMS hay trạng thái page.

**Không mặc định “row store phải đọc toàn bộ row”** nếu có covering index, projection hoặc out-of-row storage.

### 9.3. Index cũng có giá

- Cấp phát thêm RAM/disk.
- Phải bảo trì khi chèn, update hoặc delete.
- Tăng write amplification.
- Có thể gây lock/latch/contention hoặc làm chậm ingest.
- Thêm lựa chọn cho optimizer; sai thống kê có thể chọn plan kém.
- Thứ tự khóa hữu ích cho một số query, không cho tất cả.

Thiết kế index theo **query frequency và selectivity thực**, không tạo index cho mọi kết hợp cột.

### 9.4. EXPLAIN không phải một ngôn ngữ chung cho mọi DBMS

Nhiều hệ quản trị có `EXPLAIN` hoặc profile/query plan, nhưng:

- Tên operator và cost units khác nhau.
- Một số thống kê là ước lượng, không phải thời gian đo.
- `EXPLAIN ANALYZE` có thể thực sự thực thi truy vấn và tạo side effects nếu dùng không cẩn thận với câu lệnh ghi.
- Cache nóng/lạnh, parallelism và concurrency thay đổi kết quả.
- Một plan giống nhau có thể có thời gian khác nhau do dữ liệu.

Khi so sánh row/column, ghi nhận **bytes read, rows scanned/returned, selectivity, operator time, buffers, CPU/GC và latency dưới tải thực**.

## 10. Late materialization: chỉ ghép Row khi thật sự cần

Một columnar query có thể làm việc trên **row positions hoặc selection vector** trước, chỉ dựng object/record khi biết row nào qua filter.

```text
country codes: [VN, US, VN, VN, US, ...]
status codes:  [paid,paid,pending,paid,paid, ...]
amounts:       [12500,9000,7500,5000,8000, ...]

Bước 1: đánh giá predicate trên cột country/status
        -> selected positions [0, 3, ...]

Bước 2: đọc amount tại selected positions
        -> SUM hoặc dựng row output nếu cần.

Không dựng đầy đủ Row object cho mọi vị trí.
```

Đây là **late materialization**: trì hoãn việc ghép giá trị cột thành bản ghi đầy đủ cho tới lúc cần. Nó khác với “lười load cả file” và có thể là chiến lược của engine chứ không phải API mà ứng dụng điều khiển trực tiếp.

### 10.1. Đọc amount sau filter lúc nào lợi?

Nếu predicate chọn 0,01% row, đọc amount ở vài vị trí có thể giảm việc giải mã giá trị không cần. Nhưng nếu selected positions rất rải rác, các phép gather ngẫu nhiên có thể làm **cache/I/O kém hơn đọc tuần tự cả cột**.

Nếu predicate chọn 80% row, nhiều engine có thể chọn scan vectorized cả cột và áp mask thay vì đọc ngẫu nhiên từng vị trí.

Vì vậy thứ tự đọc/giải mã là quyết định theo **cardinality, locality và format layout**.

### 10.2. Bitmap và selection vector

Hai representation thường dùng để mô tả tập row thỏa điều kiện:

- **Selection vector**: danh sách chỉ số row thỏa, ví dụ `[0,3,9,20]`.
- **Bitmap**: mỗi vị trí có bit bật/tắt, thuận cho kết hợp AND/OR và scan theo block.

Không có cái nào luôn tốt hơn. Với chỉ 4 row được chọn trong 1 triệu, danh sách index có thể nhỏ hơn bitmap. Với nhiều predicate và tập row dày, bitmap có thể thuận.

### 10.3. Dictionary-coded predicate

Nếu `country` đã mã hóa bằng dictionary code, filter `country='VN'` có thể so codes trên một cột nguyên nhỏ. Tuy nhiên phải bảo đảm code cho VN được giải thích theo **đúng dictionary** của segment; khác row group có thể có mapping codes khác nhau.

**Không ghép code của các dictionary khác nhau rồi coi chúng là cùng semantic value**.

## 11. Cập nhật, chèn và xóa: chi phí không dừng ở truy vấn đọc

### 11.1. Vì sao row store thường hợp OLTP?

Một giao dịch OLTP thường:

1. Tìm một row qua PK/secondary index.
2. Đọc một nhóm thuộc tính của row.
3. Kiểm tra điều kiện nghiệp vụ.
4. Cập nhật một số field.
5. Ghi log/commit và trả response nhanh.

Khi các field của một row đã được tổ chức gần nhau và index hỗ trợ point lookup, nhiều kiểu transaction có thể thực hiện ít thao tác truy cập hơn việc sửa nhiều segment cột rải rác.

Nhưng không được suy rằng row store chỉ cần “ghi 8 bytes tại chỗ”: MVCC, WAL/redo, index maintenance, page splitting và transaction visibility có thể làm chi phí lớn hơn rất nhiều.

### 11.2. Vì sao column store thường hợp OLAP?

Workload OLAP thường:

- Đọc nhiều row.
- Chọn tương đối ít cột.
- Lọc/group/aggregate theo batch.
- Ít cần update một row ngay sau mỗi truy vấn.
- Hưởng lợi từ nén cột, zone maps, vectorization và scan song song.

Đổi lại, **point update** có thể cần thêm kiến trúc phức tạp:

- Delta store hoặc write buffer nhận cập nhật nhanh.
- Delete bitmap/tombstone ghi nhận record bị thay thế/xóa.
- Background merge/compaction đưa delta vào segment chính.
- MVCC/snapshot bảo đảm reader kết hợp base+delta đúng version.
- Index/catalog để tìm row đang ở segment nào.

Không được nói “column store không thể UPDATE”: nhiều hệ thống hỗ trợ, nhưng chi phí/độ trễ phụ thuộc thiết kế và workload.

### 11.3. Write amplification và compaction

Nếu sửa một giá trị trong column page đã nén chung, không phải lúc nào cũng có thể thay 8 bytes trực tiếp. Engine có thể ghi delta, tái nén block hoặc viết segment mới. Số bytes ghi thực có thể lớn hơn payload thay đổi.

Một cách mô tả:

\[
\mathrm{write\ amplification}
=\frac{\text{bytes thực ghi ra storage}}
{\text{bytes payload thay đổi theo logic}}.
\]

Con số phụ thuộc log, checkpoint, compaction, index và phương pháp đo. **Không suy rằng write amplification của mọi column store luôn lớn hơn mọi row store**.

### 11.4. MVCC và snapshot nhất quán qua các cột

Ví dụ transaction cập nhật một đơn hàng:

```text
Trước commit:
  status = pending
  amount = 12500

Sau commit:
  status = paid
  amount = 12500
```

Khi engine lưu status và amount ở hai segment khác nhau, reader không được thấy kết hợp các field thuộc những transaction/version không nhất quán theo isolation contract.

Storage engine phải dùng transaction identifiers, version chains, visibility masks, delta reconciliation hoặc kỹ thuật tương đương để đọc đúng snapshot.

**DOP kết nối ở đây:** tính bất biến và version rõ không chỉ đẹp về API; nó là yêu cầu để phép truy vấn phản ánh một **trạng thái hợp lệ** dù representation được tách nhiều cột.

### 11.5. Cập nhật theo lô và quyền sở hữu

Đối với SoA trong RAM, cập nhật một entity có thể cần sửa:

```text
ids[i]
amounts[i]
status[i]
timestamps[i]
indexes/bitmaps...
```

Không để nhiều worker sửa những cột này tùy ý trong khi reader đang chạy mà không có giao thức. Dùng owner, lock, immutable snapshots, deferred commands hoặc versioned publication phù hợp.

Bài học về **ECS**, **xử lý theo lô**, **đánh dấu rồi dọn dẹp** và **concurrency** trong module cùng hướng tới nguyên tắc: **quyền sở hữu và lúc công bố quan trọng không kém layout bytes**.

## 12. Hybrid storage: không bắt mọi hệ thống chọn đúng một phía

Trong thực tế, nhiều hệ thống kết hợp row và column theo cách khác nhau:

- **Row store cho giao dịch** và **bản sao columnar cho báo cáo**.
- **Row-oriented write buffer** nhận dữ liệu mới, định kỳ chuyển thành column segments.
- **Columnar index** trên một số cột nóng bên cạnh bảng row.
- **Row groups với các cột bên trong** (partitioned attribute/column arrangement).
- **MVCC base + delta** để vừa scan hiệu quả vừa cập nhật liên tục.
- **Projection/cache chuyên dụng** cho một số câu truy vấn nhiều lần.
- **HTAP** (hybrid transactional/analytical processing) kết hợp transactional và analytical workloads theo cơ chế riêng.

Không nên suy rằng chỉ có “database A row” hoặc “database B column”; mỗi DBMS có tập tính năng, độ trưởng thành, giới hạn query và semantics khác nhau.

### 12.1. CQRS và read models có phải column store không?

**Command–Query Responsibility Segregation (CQRS)** tách mô hình ghi và mô hình đọc. Nó **không bắt buộc** một phía là row, phía còn lại là column.

Ví dụ:

```text
Transactional source of truth (row / indexed)
         |
         | CDC / event stream / batch replication
         v
Analytical read model (columnar)
         |
         v
Aggregation APIs / dashboards
```

Lợi ích tiềm năng:

- Transaction path phục vụ update nhỏ với độ trễ phù hợp.
- Query path lưu cột/nén/index theo nhu cầu đọc.
- Có thể dùng storage layout khác nhau mà không bắt domain model thay đổi.

Đánh đổi quan trọng:

- Độ trễ đồng bộ giữa hai mô hình.
- Consistency: dashboard có thể dùng snapshot trễ hơn transactional DB.
- Retry, duplicate change events và idempotency.
- Rebuild/backfill và version schema.
- Chi phí storage đôi, vận hành và theo dõi lag.

Không dùng kết quả từ analytical replica như dữ liệu transaction tức thời nếu **hợp đồng nghiệp vụ** đòi read-after-write hoặc serializable consistency mà replica không cung cấp.

### 12.2. Một hệ thống nhỏ có thể chỉ cần row store và index

Nếu bảng chỉ có 50.000 row, báo cáo chạy mỗi giờ một lần và giao dịch point update liên tục, một row store + covering index/materialized summary có thể đủ tốt.

Không thêm data pipeline và columnar warehouse chỉ để theo xu hướng. Hãy tính chi phí build, đồng bộ, xử lý lỗi và đội ngũ vận hành trước.

### 12.3. Một hệ thống phân tích lớn có thể không cần row model

Nếu dữ liệu chủ yếu append vào object storage, ít giao dịch point update, mỗi ngày chạy nhiều phép group/sum trên vài cột từ hàng tỷ row, columnar file/table format có thể phù hợp hơn ngay từ đầu.

Dù vậy phải đảm bảo schema, partitioning, delete/update semantics, compaction, data governance và kiểm tra kết quả.

## 13. Chọn representation theo access pattern đã đo

Không nên hỏi “bộ nhớ hàng hay cột nhanh hơn?” một cách trừu tượng. Hãy đo **tỷ trọng công việc**:

\[
W=\{(q_i,\, f_i,\, C_i,\, S_i,\, L_i)\}_{i=1}^{m},
\]

trong đó:

- \(q_i\): loại truy vấn hoặc thao tác.
- \(f_i\): tần suất thực thi.
- \(C_i\): số cột phải đọc/ghi.
- \(S_i\): độ chọn lọc và số row liên quan.
- \(L_i\): yêu cầu latency/consistency.

Hai hệ thống có cùng \(N\) và schema nhưng \(W\) khác nhau có thể chọn storage khác nhau.

### 13.1. Ba workload đối chiếu

**A — API đọc đơn hàng và cập nhật trạng thái**

```text
90% point lookup theo ID, trả 12/15 trường
 8% cập nhật một đơn theo transaction
 2% báo cáo tổng theo ngày
Yêu cầu read-after-write chặt, p95 nhỏ.
```

Điểm xuất phát thường hợp lý: **row-oriented transactional store** với index và một summary/report projection nếu báo cáo nặng.

**B — Analytics theo ngày**

```text
80% full/large scans chỉ 3/60 cột
15% GROUP BY theo country, channel
 5% xuất vài nghìn row
Append theo batch, chấp nhận độ trễ nạp dữ liệu.
```

Điểm xuất phát đáng đánh giá: **column-oriented analytical store**, partition/row group, predicate pushdown và compression.

**C — Một service vừa ghi vừa báo cáo**

```text
Ghi đơn liên tục, query chi tiết cần ngay.
Dashboard quét dữ liệu lớn mỗi phút.
Không được làm transaction latency xấu đi.
```

Ứng viên: **row source of truth + read model columnar**, hoặc engine hybrid đã được kiểm chứng; phải định nghĩa độ trễ replica, version và fallback.

### 13.2. Dữ liệu “nóng” và “lạnh” không nhất thiết cùng layout

Một record có 50 trường, nhưng hot path chỉ đọc 5 trường số.

Có thể giữ:

```text
Hot:
  row identity, timestamp, amount, status, country

Cold:
  notes, address, metadata JSON, diagnostics
```

Ở API domain, caller vẫn nhận typed `OrderView` hoặc query result ổn định. Ở storage, đường quét nóng không nhất thiết đọc thông tin lạnh.

**DOP giữ hợp đồng; DOD quyết định layout gần phép xử lý.**

## 14. Ví dụ Java 17: cùng một typed API, hai representation

Mục đích ví dụ là **chứng minh tương đương kết quả**, không phải tuyên bố một backend chắc chắn nhanh hơn. Ta giữ một bảng đơn hàng bất biến trong RAM với:

- `id`: số nguyên dương và duy nhất.
- `countryCode`: mã số nhỏ (`VN=1`, `US=2`).
- `amountCents`: số cent không âm lưu trong `long`.
- `paid`: boolean.
- `occurredAtMillis`: timestamp epoch milliseconds không âm.

Hai phép truy vấn:

1. `summarize(Query)`: quét theo country, điều kiện paid và thời gian tối thiểu; trả số row thỏa và tổng cent.
2. `findById(int)`: tra một row và trả `Optional<Order>`.

Hai implementation:

- `RowStore` giữ `Order[]`; mỗi phần tử là một Java record.
- `ColumnStore` giữ `int[]`, `long[]` và `byte[]` theo cùng slot.

Cả hai dùng `Map<Integer,Integer>` để hỗ trợ point lookup trong demo. Nó không phải bằng chứng database ngoài đời sử dụng đúng index này.

### 14.1. Hợp đồng typed và validation

Code trong các mục 14.1–14.4 thuộc **một file** tên `RowColumnAccessDemo.java`. Các đoạn được ghép theo thứ tự bên trong lớp public, chỉ đóng lớp ở mục 14.4.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class RowColumnAccessDemo {
    private RowColumnAccessDemo() {}

    public static final int VN = 1;
    public static final int US = 2;

    private static void requireCountry(int code) {
        if (code != VN && code != US) {
            throw new IllegalArgumentException(
                "Country code không được hỗ trợ: " + code
            );
        }
    }

    public record Order(
        int id,
        int countryCode,
        long amountCents,
        boolean paid,
        long occurredAtMillis
    ) {
        public Order {
            if (id <= 0) {
                throw new IllegalArgumentException("ID phải dương");
            }
            requireCountry(countryCode);
            if (amountCents < 0 || occurredAtMillis < 0) {
                throw new IllegalArgumentException(
                    "Amount và timestamp không được âm"
                );
            }
        }
    }

    public record Query(
        int countryCode,
        boolean paidOnly,
        long fromMillisInclusive
    ) {
        public Query {
            requireCountry(countryCode);
            if (fromMillisInclusive < 0) {
                throw new IllegalArgumentException(
                    "fromMillisInclusive phải không âm"
                );
            }
        }
    }

    public record Summary(
        long selectedCount,
        long totalCents
    ) {}

    public interface Store {
        Summary summarize(Query query);
        Optional<Order> findById(int id);
        int size();
    }

    private static List<Order> checkedInput(List<Order> input) {
        Objects.requireNonNull(input, "input");

        // Snapshot các tham chiếu, Order là record chỉ chứa
        // primitive nên payload của từng Order không mutable.
        List<Order> copy = List.copyOf(input);

        Set<Integer> ids = new HashSet<>();
        for (Order order : copy) {
            if (!ids.add(order.id())) {
                throw new IllegalArgumentException(
                    "ID bị trùng: " + order.id()
                );
            }
        }

        return copy;
    }

    private static boolean matches(
        Order order,
        Query query
    ) {
        return order.countryCode() == query.countryCode()
            && (!query.paidOnly() || order.paid())
            && order.occurredAtMillis()
                >= query.fromMillisInclusive();
    }
```

**Tính bất biến:** `Order` là record chỉ chứa primitive, không có array/map mutable. `List.copyOf` đóng băng danh sách membership/tham chiếu sau khi copy, với điều kiện caller không thay đổi nguồn trong lúc copy. Nếu sau này `Order` chứa object mutable, `List.copyOf` không đủ để tạo deep snapshot.

**Hợp đồng query:** `paidOnly=false` nghĩa là **không lọc theo paid**; `true` nghĩa là chỉ lấy những order đã paid. Không đánh đồng `false` với “chỉ lấy unpaid”.

### 14.2. RowStore: object records theo từng hàng

```java
    private static final class RowStore implements Store {
        private final Order[] rows;
        private final Map<Integer, Integer> indexById;

        RowStore(List<Order> input) {
            List<Order> checked = checkedInput(input);

            rows = checked.toArray(Order[]::new);
            Map<Integer, Integer> indexes = new HashMap<>();

            for (int i = 0; i < rows.length; i++) {
                indexes.put(rows[i].id(), i);
            }

            indexById = Map.copyOf(indexes);
        }

        @Override
        public Summary summarize(Query query) {
            Objects.requireNonNull(query, "query");
            long count = 0;
            long total = 0;

            for (Order row : rows) {
                if (!matches(row, query)) continue;

                count = Math.addExact(count, 1L);
                total = Math.addExact(
                    total,
                    row.amountCents()
                );
            }

            return new Summary(count, total);
        }

        @Override
        public Optional<Order> findById(int id) {
            Integer position = indexById.get(id);
            return position == null
                ? Optional.empty()
                : Optional.of(rows[position]);
        }

        @Override
        public int size() {
            return rows.length;
        }
    }
```

RowStore không expose `Order[]`; caller chỉ thấy typed `Store`. Khi point lookup, map cho biết slot, sau đó ta trả record immutable đã có.

### 14.3. ColumnStore: một mảng primitive cho mỗi field

```java
    private static final class ColumnStore implements Store {
        private final int[] ids;
        private final int[] countryCodes;
        private final long[] amountsCents;
        private final byte[] paidFlags;
        private final long[] occurredAtMillis;
        private final Map<Integer, Integer> indexById;

        ColumnStore(List<Order> input) {
            List<Order> checked = checkedInput(input);
            int n = checked.size();

            ids = new int[n];
            countryCodes = new int[n];
            amountsCents = new long[n];
            paidFlags = new byte[n];
            occurredAtMillis = new long[n];

            Map<Integer, Integer> indexes = new HashMap<>();
            for (int i = 0; i < n; i++) {
                Order order = checked.get(i);

                ids[i] = order.id();
                countryCodes[i] = order.countryCode();
                amountsCents[i] = order.amountCents();
                paidFlags[i] = (byte) (order.paid() ? 1 : 0);
                occurredAtMillis[i] =
                    order.occurredAtMillis();

                indexes.put(order.id(), i);
            }

            indexById = Map.copyOf(indexes);
        }

        @Override
        public Summary summarize(Query query) {
            Objects.requireNonNull(query, "query");
            long count = 0;
            long total = 0;

            // Hot scan: không dựng Order cho từng slot.
            for (int i = 0; i < ids.length; i++) {
                if (countryCodes[i] != query.countryCode()) {
                    continue;
                }
                if (query.paidOnly() && paidFlags[i] == 0) {
                    continue;
                }
                if (occurredAtMillis[i]
                        < query.fromMillisInclusive()) {
                    continue;
                }

                count = Math.addExact(count, 1L);
                total = Math.addExact(
                    total,
                    amountsCents[i]
                );
            }

            return new Summary(count, total);
        }

        @Override
        public Optional<Order> findById(int id) {
            Integer position = indexById.get(id);
            if (position == null) {
                return Optional.empty();
            }

            // Point lookup ghép các cột theo cùng slot.
            int i = position;
            return Optional.of(new Order(
                ids[i],
                countryCodes[i],
                amountsCents[i],
                paidFlags[i] != 0,
                occurredAtMillis[i]
            ));
        }

        @Override
        public int size() {
            return ids.length;
        }
    }
```

**Bất biến quan trọng:**

\[
|ids|
=|countryCodes|
=|amountsCents|
=|paidFlags|
=|occurredAtMillis|.
\]

Với mọi slot `i` hợp lệ:

\[
indexById.get(ids[i])=i.
\]

Nếu sau này thêm xóa/sắp xếp/swap-remove, tất cả cột và index phải đổi cùng transaction/owner. Demo chỉ đọc sau khi xây, nên không có update-race trong các mảng.

### 14.4. Cùng interface và contract checks

```java
    public static Store rows(List<Order> source) {
        return new RowStore(source);
    }

    public static Store columns(List<Order> source) {
        return new ColumnStore(source);
    }

    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<Order> source = List.of(
            new Order(10, VN, 12_500, true, 100),
            new Order(11, US, 9_000, true, 110),
            new Order(12, VN, 7_500, false, 120),
            new Order(13, VN, 7_500, true, 130),
            new Order(14, VN, 2_000, true, 50)
        );

        Store rowStore = rows(source);
        Store columnStore = columns(source);

        Query q = new Query(VN, true, 90);

        Summary a = rowStore.summarize(q);
        Summary b = columnStore.summarize(q);

        require(a.equals(b),
            "Row và Column trả kết quả khác nhau");
        require(a.selectedCount() == 2,
            "Phải chọn đúng hai order");
        require(a.totalCents() == 20_000,
            "Tổng cần bằng 20.000 cent");

        require(rowStore.size() == columnStore.size(),
            "Số row phải bằng nhau");

        for (Order order : source) {
            require(
                rowStore.findById(order.id()).equals(
                    columnStore.findById(order.id())
                ),
                "Lookup khác nhau ở ID " + order.id()
            );
        }

        require(
            rowStore.findById(999).isEmpty()
                && columnStore.findById(999).isEmpty(),
            "ID không tồn tại phải trả Optional.empty"
        );

        Store emptyRows = rows(List.of());
        Store emptyColumns = columns(List.of());
        require(
            emptyRows.summarize(q).equals(new Summary(0, 0))
                && emptyColumns.summarize(q)
                    .equals(new Summary(0, 0)),
            "Query trên store rỗng phải trả 0"
        );

        System.out.println(
            "Row/Column contract: PASS " + a
        );
    }
}
```

Ví dụ dùng Java 17+ vì có `record` và `List.copyOf`. Đặt bốn đoạn trong file `RowColumnAccessDemo.java`, ghép chính xác theo thứ tự, sau đó người học có thể thử:

```bash
javac --release 17 RowColumnAccessDemo.java
java RowColumnAccessDemo
```

Bài này **không tuyên bố đã chạy `javac` hoặc benchmark** trên máy: đoạn code nhằm minh họa cấu trúc và là nền tảng tự kiểm thử.

### 14.5. Đặc điểm nhìn thấy trong code

| Thuộc tính | RowStore | ColumnStore |
|---|---|---|
| Hot scan | Duyệt các `Order` records | Duyệt cột primitive |
| Point lookup | Lấy record `Order` có sẵn | Dựng `Order` từ 5 cột |
| Mỗi field trong RAM | Field bên trong object | Mảng riêng, cùng slot |
| ID index | `Map<Integer,Integer>` | Giống nhau |
| Dữ liệu sau khởi tạo | Không cho mutation qua API | Không cho mutation qua API |
| Contract query | `Summary` typed | Giống hệt |
| Dấu hiệu SIMD | **Không bảo đảm** | **Không bảo đảm** |
| Thread safety | Không mutate sau build/publish an toàn | Tương tự, với safe publication |

**Lưu ý:** Java Memory Model yêu cầu **safe publication** của store sau construction khi chia sẻ giữa threads. Hai implementation có final fields và không thay đổi nội dung sau khởi tạo, nhưng caller vẫn nên dùng cơ chế công bố object đúng của Java; không xem việc có `final` như giấy phép bỏ qua mọi ràng buộc concurrency.

### 14.6. Cùng kết quả không đồng nghĩa cùng chi phí

- Với `summarize`, ColumnStore đọc cột số theo thứ tự và không dựng `Order` trên từng iteration.
- Với `findById`, ColumnStore phải tạo một `Order` mới; RowStore có thể trả reference đến record immutable có sẵn.
- ColumnStore cần thời gian xây các cột và mảng; RowStore xây `Order[]` từ source có sẵn.
- Nếu caller đã có `List<Order>`, chi phí chuyển sang ColumnStore có thể **không được amortize** nếu chỉ query một lần.
- Nếu source ban đầu **đã ở dạng cột** từ file/DB, có thể tránh bước biến đổi ngược; benchmark phải phản ánh pipeline thật.

Đây là bản demo **in-memory**; nó không mô phỏng transaction log, page cache, compression, file I/O hoặc query optimizer của một DBMS.

## 15. Kiểm thử tương đương và những trường hợp thường bị bỏ sót

Một ví dụ 5 record không chứng minh hai backend tương đương trong mọi tình huống. Nên kiểm tra thêm:

### 15.1. Các trường hợp biên

| Trường hợp | Kỳ vọng |
|---|---|
| N=0 | `Summary(0,0)`, lookup empty |
| N=1, matches | Count 1, sum amount |
| N=1, không matches | Count 0, sum 0 |
| Hai row cùng ID | Reject ở construction |
| ID lạ | `Optional.empty()` |
| amount = 0 | Hợp lệ; row match vẫn tăng count |
| country code không hợp lệ | Reject ở constructor |
| fromMillisInclusive bằng timestamp | Row phải được chọn (vì `>=`) |
| paidOnly=false | Bao gồm cả paid và unpaid nếu các điều kiện khác hợp |
| amount < 0 | Reject theo hợp đồng demo |
| Tổng `long` overflow | `Math.addExact` báo lỗi |
| Input chứa null | `List.copyOf` từ chối |
| Source list bị mutate sau khi copy | Store không đổi |
| Source bị mutate **trong lúc copy** | Cần caller đồng bộ; không được giả định an toàn |
| Thứ tự input đảo | Tổng vẫn đúng; `findById` theo ID không đổi |
| Nhiều reader cùng đọc store đã công bố | Không có writer nội bộ; cần safe publication |

### 15.2. Differential testing

Một test tổng quát có thể:

1. Sinh nhiều `Order` hợp lệ với ID duy nhất.
2. Chuyển cùng source sang RowStore và ColumnStore.
3. Sinh nhiều `Query` từ domain hợp lệ.
4. So `Summary` của hai implementation.
5. So `findById` cho các ID có/không có.
6. Kiểm tra hai implementation đều từ chối input sai với cùng chính sách.

Với 10.000 query ngẫu nhiên, differential testing có thể phát hiện lỗi index mapping hoặc điều kiện biên. Nhưng nó không tự chứng minh **cả hai cùng đúng** nếu cả hai bị một lỗi tương tự; cần thêm **reference function đơn giản và expected cases thủ công**.

### 15.3. Không lấy thời gian chạy làm phép kiểm chứng tính đúng

Một implementation bỏ mất vài row ở cuối có thể “nhanh” hơn vì làm ít việc hơn. Benchmark chỉ có ý nghĩa khi:

- Số row đã xem/chọn được kiểm tra.
- Tổng tiền theo unit đúng.
- Duplicate ID và overflow được xử lý như nhau.
- Null/missing/invalid inputs được báo lỗi nhất quán.
- Version/snapshot và thứ tự nếu có được giữ theo hợp đồng.

## 16. Query plan: từ SQL đến physical access path

Với truy vấn:

```sql
SELECT SUM(amount_cents) AS total_cents
FROM orders
WHERE country = 'VN'
  AND status = 'paid'
  AND occurred_at >= :cutoff;
```

Engine có thể chọn nhiều đường, tùy DBMS và thống kê:

### 16.1. Row table scan

```text
Scan row pages
  -> đọc country/status/time
  -> nếu match, lấy amount
  -> accumulate SUM
```

Bottleneck có thể là đọc nhiều page chứa metadata không cần, nhất là khi dữ liệu lớn và ít field được dùng. Nhưng nếu toàn bộ dữ liệu nằm trong cache hoặc query rất chọn lọc, kết quả có thể khác.

### 16.2. Index scan rồi fetch row

```text
Index on (country,status,occurred_at)
  -> tìm candidate keys / row locations
  -> fetch matching rows để lấy amount
  -> SUM
```

Nếu chỉ vài row match, đường này có thể rất hiệu quả. Nếu rất nhiều row match và fetch rải rác, random I/O có thể tốn hơn sequential scan.

### 16.3. Covering index scan

Nếu index chứa thêm `amount_cents`:

```text
Covering index entries
  -> evaluate predicates
  -> aggregate amount
  -> có thể tránh nhiều heap fetch
```

**Có thể** không cần fetch base row để lấy cột; nhưng visibility checks và semantics engine cụ thể có thể vẫn đòi đọc row/page nền.

### 16.4. Column scan với projection

```text
Read country, status, occurred_at columns
  -> selection bitmap/vector
Read amount_cents for selected positions
  -> vectorized SUM
```

Engine có thể chỉ đọc những cột cần, tận dụng nén và late materialization. Nhưng ở độ chọn lọc cao, đọc cột amount bằng random gather có thể đắt; engine có thể scan cả cột amount hoặc dùng plan khác.

### 16.5. Column scan với pruning

Nếu dữ liệu partition theo tháng và metadata min/max cho `occurred_at`:

```text
Prune partitions and row groups
  -> scan only selected column chunks
  -> aggregate
```

Phải kiểm tra việc pruning thực sự diễn ra qua query plan/profile thay vì suy từ việc có cột timestamp.

### 16.6. Không có plan nào là tối ưu phổ quát

Dữ liệu thay đổi làm optimizer đổi plan:

- Sau ingest, tỷ lệ paid/VN thay đổi.
- Index trở nên kém chọn lọc.
- Row groups chưa được sort/compact.
- Statistics cũ.
- Cache đầy bởi workload khác.
- Query có thêm cột không được index cover.
- Tăng concurrency làm IO/CPU bị tranh chấp.

Do đó cần profiling và đo **cùng workload**, không tranh luận dựa trên một ví dụ duy nhất.

## 17. Bộ nhớ, GC và tính cục bộ: ước lượng có biên giới

### 17.1. Ước lượng payload ColumnStore trong demo

Mỗi row chứa các cột primitive:

- `int id`: 4 byte payload.
- `int countryCode`: 4 byte.
- `long amountCents`: 8 byte.
- `byte paidFlag`: 1 byte.
- `long occurredAtMillis`: 8 byte.

Tổng payload:

\[
4+4+8+1+8=25\text{ byte/row}.
\]

Với \(N=1.000.000\), payload các cột này vào khoảng **25 MB thập phân**.

**Không phải tổng heap/RSS**: còn array headers/alignment, `Map` index, boxed `Integer` keys/values, source data nếu còn giữ, metadata JVM, GC, fragmentation và object kết quả.

### 17.2. Ước lượng RowStore phức tạp hơn

`Order[]` chứa tham chiếu tới các record object. Tổng RAM tùy:

- JVM/HotSpot version, object header, alignment và compressed references.
- Layout của `Order` record và JIT optimizations.
- Source `List<Order>` còn sống hay không.
- `Map<Integer,Integer>` và boxing.
- Escape analysis, GC và bộ nhớ trong heap.

Không nên tuyên bố một Java record luôn nằm trên stack hoặc mảng object chứa các record liên tục như C struct.

### 17.3. Cache line và false sharing

Đọc `long[]` tuần tự thường có locality tốt. Nhưng nhiều worker ghi các vị trí xen kẽ trong cùng cache line có thể gây **false sharing**, dù mỗi worker dùng chỉ số khác nhau.

Với xử lý song song, nên xét partition contiguous ranges, ownership và kết quả cục bộ. Song song hóa một cột đã bị memory-bandwidth bound có thể không giúp nhiều khi nhiều lõi tranh DRAM.

### 17.4. Cột quá lớn vẫn có chi phí

Một cột `String` chứa các giá trị dài có thể vẫn là array references tới object String; nó không tự trở thành dictionary-coded binary segment chỉ vì nằm trong một mảng.

Để đạt compression/vectorization của analytical DB, cần **encoding thật** (dictionary, bit packing, validity bitmap, block/page), không chỉ tách field thành từng `String[]`.

## 18. Đọc theo vector, xử lý theo batch và SIMD

Column-oriented layout thường phù hợp **vectorized execution** vì một toán tử có thể nhận batch các giá trị cùng kiểu.

Ví dụ conceptual:

```text
Input batch: 4096 row positions

countryCodes[0..4095]   -> compare with code VN
paidFlags[0..4095]      -> compare with 1
timestamps[0..4095]     -> compare with cutoff

Combine masks:
   selected = isVN & isPaid & isRecent

Apply selected mask to amounts[0..4095]:
   sum / count / group
```

Một engine có thể sử dụng:

- Loop đơn giản trên primitive arrays.
- SIMD comparisons cho nhiều lane cùng lúc.
- Bitmaps và vector selection.
- Late materialization để không tạo Row object cho những phần tử bị loại.
- Chunking để kiểm soát cache và memory footprint.

### 18.1. Không phải mọi toán tử đều vectorize được

- Một phép biến đổi có dependency giữa các row có thể cần thuật toán riêng.
- Reduce số thực có thể thay thứ tự cộng, làm kết quả khác bit thấp.
- UDF có I/O hoặc exception theo từng row có thể cản trở vectorization.
- Null bitmap và dictionary encodings cần semantics đầy đủ.
- Group-by cardinality rất cao có thể bị giới hạn bởi hash table contention.

**Không mặc định “column = CPU SIMD luôn bật”**. Kiểm tra profiler, disassembly hoặc query engine execution metrics nếu cần kết luận ở cấp instruction.

### 18.2. Phần dư của batch

Nếu batch có \(N\) phần tử và vector có \(W\) lane, một kernel có thể xử lý \(\lfloor N/W\rfloor\) nhóm đầy đủ và \(N\bmod W\) phần tử cuối bằng scalar hoặc masked tail.

```text
N = 19, W = 8
  full vectors = 2
  tail = 3
```

Một batch filter có thể chọn ít hơn N row. Khi lưu vào output compact, phải phân biệt **số input lanes, selection mask và output count**. Không store đủ W giá trị vào output chỉ có vài vị trí còn hợp lệ.

### 18.3. Khi dữ liệu sparse

Nếu chỉ 10 trong 1 triệu row match theo một indexed ID set, việc quét toàn bộ cột có thể kém hơn lookup qua index. Data-oriented design không đồng nghĩa **luôn scan tuần tự**; nó yêu cầu chọn mẫu truy cập **đọc đúng số bytes cần** cho use case.

## 19. SQL semantics: NULL, kiểu dữ liệu và row identity

Thay layout không được thay đổi hợp đồng SQL.

### 19.1. NULL không phải số 0

Với `amount_cents` nullable:

```sql
SELECT SUM(amount_cents), COUNT(*), COUNT(amount_cents)
FROM orders;
```

Các phép toán có ý nghĩa khác nhau:

- `SUM(amount_cents)` trên SQL thông dụng bỏ qua giá trị NULL; khi không có đầu vào không NULL, kết quả thường là NULL, không phải 0.
- `COUNT(*)` đếm số row.
- `COUNT(amount_cents)` đếm số giá trị không NULL.

Đổi từ row store sang column store phải giữ **validity/null bitmap và logic ba giá trị** khi xử lý predicate. Trong Java demo, `amountCents` cố ý **không nullable** để chỉ tập trung vào layout; không áp dụng thẳng demo cho bảng có NULL nếu chưa thêm representation/policy.

### 19.2. Ngữ nghĩa vị trí của các cột

Một column store có thể tái sắp xếp row thành row groups, reorder theo sort key hoặc compact segment. Khi join các cột:

- Phải dùng cùng row position/row ID mapping hợp lệ.
- Phải kết hợp các version tương thích.
- Không ghép `amounts[i]` của snapshot A với `country[i]` của snapshot B nếu vị trí đã thay.
- Nếu có delete bitmap, row bị xóa phải bị loại theo visibility tương ứng.

Đây là lỗi khó hơn “vòng for out-of-bounds”: dữ liệu có thể vẫn đúng kiểu và kích thước nhưng **thuộc sai đối tượng**.

### 19.3. Decimal/money không nên tự đổi thành floating point

Nếu một hệ thống dùng số cent nguyên `BIGINT` hoặc `DECIMAL`, đừng chuyển sang `double[]` chỉ để tối ưu SIMD rồi cộng doanh thu. Điều đó có thể thay rounding/precision và làm sai yêu cầu kiểm toán.

Có thể chọn integer cents trong miền đã chứng minh không overflow, fixed-point/decimal hoặc thuật toán cộng có overflow policy. **Hợp đồng số học được ưu tiên hơn layout**.

### 19.4. Collation, timezone và kiểu predicate

Một query dùng `country='vn'` trong môi trường so sánh không phân biệt hoa/thường có thể khác với một vector loop so String bằng `equals("VN")`. Tương tự, timestamp có timezone, locale/string collation và xử lý Unicode cần policy.

Khi chuyển query xuống một engine khác, phải kiểm tra **semantics của filter** trước khi so performance.

## 20. Benchmark công bằng: đo point lookup lẫn narrow scan

Một phép đo chỉ cho ColumnStore chạy `summarize()` nhưng cho RowStore chạy `findById` không nói lên lựa chọn layout. Phải so **cùng công việc**.

### 20.1. Đặt giả thuyết kiểm chứng được

**Giả thuyết H1:** Với \(N\) lớn, quét hẹp các cột `country, paid, time, amount` bằng ColumnStore sẽ giảm CPU time và cache misses so với quét object RowStore.

**Giả thuyết H2:** Với point lookup ID, RowStore có thể giảm allocation vì trả record immutable có sẵn, còn ColumnStore phải dựng record kết quả.

**Giả thuyết H3:** Nếu nguồn đã là các `Order` object và chỉ chạy một query, thời gian dựng ColumnStore có thể lớn hơn khoản tiết kiệm khi scan.

Cả ba đều phải **được đo**, không tự coi là quy luật.

### 20.2. JMH benchmark minh họa Java 17

Ví dụ dưới đây cần dependency/cấu hình **JMH** (Java Microbenchmark Harness). Nó là một file riêng **dành cho người học**, khác code demo; có thể dùng class `RowColumnAccessDemo` từ mục 14.

```java
import java.util.ArrayList;
import java.util.List;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class RowColumnQueryBenchmark {
    @Param({"100", "10000", "1000000"})
    public int count;

    private List<RowColumnAccessDemo.Order> source;
    private RowColumnAccessDemo.Store rows;
    private RowColumnAccessDemo.Store columns;
    private RowColumnAccessDemo.Query query;
    private int lookupId;

    @Setup
    public void setup() {
        source = new ArrayList<>(count);
        for (int i = 0; i < count; i++) {
            source.add(new RowColumnAccessDemo.Order(
                i + 1,
                i % 3 == 0
                    ? RowColumnAccessDemo.US
                    : RowColumnAccessDemo.VN,
                100 + (i % 1000),
                i % 4 != 0,
                i
            ));
        }
        rows = RowColumnAccessDemo.rows(source);
        columns = RowColumnAccessDemo.columns(source);
        query = new RowColumnAccessDemo.Query(
            RowColumnAccessDemo.VN,
            true,
            0
        );
        lookupId = count == 0 ? 1 : count / 2 + 1;
    }

    @Benchmark
    public RowColumnAccessDemo.Summary rowScan() {
        return rows.summarize(query);
    }

    @Benchmark
    public RowColumnAccessDemo.Summary columnScan() {
        return columns.summarize(query);
    }

    @Benchmark
    public Object rowLookup() {
        return rows.findById(lookupId);
    }

    @Benchmark
    public Object columnLookup() {
        return columns.findById(lookupId);
    }

    @Benchmark
    public RowColumnAccessDemo.Store buildColumns() {
        return RowColumnAccessDemo.columns(source);
    }
}
```

**Quan trọng khi diễn giải:**

- `@Setup` tạo source và hai stores **ngoài** phép đo scan/lookup; `buildColumns` đo conversion riêng.
- Source là `Order` objects; điều đó có thể tạo lợi thế startup cho RowStore so với tình huống source ban đầu là columnar file.
- JMH có warm-up, forks và các mode đo, nhưng người chạy phải cấu hình đúng.
- `Scope.Thread` tránh nhiều JMH worker đụng cùng state; production có thể truy cập store dùng chung, cần load test riêng.
- Các method trả kết quả để harness tiêu thụ; vẫn phải kiểm tra **kết quả tương đương** ở test không phải benchmark.
- `findById` ở cả hai đường có cùng index hash map. Nếu production dùng chỉ mục khác, benchmark phải mô phỏng đúng.
- Nếu cần đánh giá end-to-end, đo luôn đọc source, parse, build, query, serialize và cleanup.

### 20.3. Workload cần thử

| Biến | Trường hợp |
|---|---|
| Kích thước N | 0, 100, 10k, 1M, 10M nếu phù hợp RAM |
| Số cột đọc | 1/50, 5/50, 40/50 |
| Point lookup hit/miss | 100% hit, 50% hit, 100% miss |
| Predicate selectivity | 0,01%, 1%, 50%, 95% |
| Clustering/order | Random, sắp theo date/country |
| Output | Aggregate nhỏ, 1 row, nhiều row |
| Nén | Không nén, dictionary/RLE/delta |
| Query frequency | Một lần sau ingest, nhiều nghìn lần |
| Update ratio | Read-only, 5% updates, nhiều point writes |
| Concurrency | Một job, nhiều request, mixed OLTP/OLAP |
| Cache | Cold, warm, dataset lớn hơn RAM |
| Index | Không index, selective, covering |
| Môi trường | CPU, memory quota, storage/network |

Để quyết định dùng database row/column, cần benchmark **DBMS thực** chứ không suy từ Java demo.

### 20.4. Các chỉ số nên lấy

- **Latency** point lookup, narrow scan, wide read, update/commit.
- **Throughput** query/s, rows/s, bytes/s với nhiều request.
- **Rows examined / rows returned** và filter selectivity.
- **Bytes đọc thật** từ disk/object storage/network, buffer cache hit.
- **CPU time, cycles, memory stalls, cache misses**.
- **Allocation/GC** cho Java hoặc bộ nhớ query engine.
- **Peak memory** trong scan, ingest, merge/compaction.
- **Storage footprint** trước/sau compression và secondary indexes.
- **Write amplification, compaction backlog, replication lag**.
- **p95/p99** của cả query lẫn transaction khi workload trộn.
- **Correctness**: null, rounding, order, permission, snapshots.

Một tối ưu giảm latency của một query phân tích nhưng làm p99 transaction tăng gấp đôi có thể **không đạt mục tiêu sản phẩm**.

## 21. Cost model tổng hợp theo workload và thời gian tồn tại

Để chọn representation mới, đừng chỉ so \(T_{\mathrm{scan}}\). Cần xét conversion và số lượt sử dụng.

Giả sử:

- \(T_{\mathrm{build}}\): thời gian chuyển source sang column form.
- \(Q\): số lượt query scan sẽ chạy.
- \(T_{\mathrm{row}}\): thời gian scan một lượt trên row representation.
- \(T_{\mathrm{col}}\): thời gian scan một lượt trên column representation.

Bỏ qua updates và I/O khác, đổi layout có lợi khi:

\[
T_{\mathrm{build}} + Q T_{\mathrm{col}}
< Q T_{\mathrm{row}}.
\]

Do đó:

\[
Q >
\frac{T_{\mathrm{build}}}
{T_{\mathrm{row}}-T_{\mathrm{col}}},
\quad
\text{khi } T_{\mathrm{row}}>T_{\mathrm{col}}.
\]

### 21.1. Ví dụ số **giả định**

Giả sử conversion mất 40 ms, mỗi scan trên row mất 8 ms, mỗi scan trên column mất 3 ms:

\[
40+3Q<8Q
\Rightarrow 40<5Q
\Rightarrow Q>8.
\]

Nếu \(Q\) nguyên, từ **9 lượt scan** trở lên mới có lợi theo mô hình này.

Nhưng nếu mỗi scan còn cần point lookup, updates hoặc materialize result, phải thêm các phần chi phí tương ứng. Nếu source đã lưu columnar, có thể không có `T_build` như giả định. Các số không phải benchmark.

### 21.2. Bài toán dung lượng và retention

Một bản sao columnar analytical phục vụ dashboard có thể tăng tổng chi phí lưu trữ dù nén cột tốt, vì hệ thống còn giữ row source of truth, WAL, snapshot, indexes và backup.

Đánh giá:

\[
\mathrm{TotalCost} \approx
\mathrm{Storage}
+\mathrm{Ingest/Compute}
+\mathrm{Replication}
+\mathrm{Operations}
+\mathrm{ReliabilityRisk}.
\]

Đây là công thức khái niệm, không phải quy đổi tất cả thành tiền bằng cách cộng những đại lượng chưa chuẩn hóa. Mỗi thành phần cần tiêu chí và đơn vị đo riêng.

### 21.3. Trần của memory bandwidth

Một scan trên 240 MB cột mà RAM bandwidth hiệu dụng của workload đạt \(B\) byte/s có **cận dưới** lý tưởng cho riêng việc chuyển payload:

\[
T_{\mathrm{memory}}\gtrsim\frac{240.000.000}{B}.
\]

Nếu \(B=24.000.000.000\) byte/s **giả định**, phần chuyển payload tối thiểu khoảng 0,01 s. Đây chỉ là cận dưới lý tưởng, chưa tính CPU, cache, nén, chỉ mục và contention. Tăng số worker sau khi băng thông đã bão hòa có thể không cải thiện scan.

## 22. Migration: thay layout mà không phá hợp đồng đọc/ghi

Đổi hệ thống từ row sang column hoặc thêm analytical replica nên có kế hoạch rõ.

### 22.1. Xác định nguồn sự thật

Trước hết chọn:

- Backend nào nhận authoritative writes?
- Bản sao nào chỉ phục vụ đọc?
- Khi xảy ra lỗi replicate, client thấy dữ liệu cũ trong bao lâu?
- Có cần read-your-writes/read-after-write không?
- Có version/watermark nào công bố độ mới của snapshot?
- Làm sao replay CDC mà không áp dụng update hai lần?

Không thể chỉ “ghi sang cả hai bảng” rồi suy chúng luôn đồng bộ nếu có crash giữa hai lời gọi.

### 22.2. Backfill và change capture

Một phương án migration có thể gồm:

```mermaid
flowchart TD
  A["Row source of truth"] --> B["Snapshot/backfill"]
  A --> C["Change log / CDC"]
  B --> D["Column representation"]
  C --> E["Apply changes idempotently"]
  E --> D
  D --> F["Validate counts/aggregates/version"]
  F --> G["Serve analytical queries"]
```

Điều kiện đặc biệt quan trọng:

- Chọn ranh giới offset/snapshot để **không bỏ mất hoặc nhân đôi thay đổi** giữa backfill và CDC.
- Xác định ordering cho updates trên cùng ID.
- Xử lý delete/tombstone và schema evolution.
- Kiểm tra số row, checksum/hash theo chunk và aggregate.
- Có cơ chế rebuild/reconcile.
- Giám sát lag/backlog, compaction, memory và disk.

### 22.3. Không làm mất tính đúng ở ranh giới read model

Một dashboard có thể chấp nhận dữ liệu trễ 2 phút; màn hình xác nhận thanh toán có thể không. Cần **phân tuyến truy vấn theo consistency contract**, không theo tiêu chí “chỗ nào nhanh thì gọi”.

### 22.4. Canary/rollback

Trong rollout:

1. Chạy hai query path song song trên những batch mẫu, so kết quả.
2. Ghi lại khác biệt ở null, timestamp, duplicate, timezone và số học.
3. Dùng feature flag cho analytical read path khi phù hợp.
4. Giới hạn tỷ lệ lưu lượng chuyển.
5. Giữ rollback về nguồn đã biết đúng khi metric xấu hoặc dữ liệu sai.
6. Chỉ giảm representation cũ sau khi lifecycle reader/replay/backup hợp lệ.

Nếu migration thay storage schema, cần tính cả **peak disk/RAM** khi hai bản cùng tồn tại, không chỉ trạng thái cuối.

## 23. Case study: hệ thống đơn hàng kết hợp giao dịch và báo cáo

Một doanh nghiệp có:

- 10 triệu đơn hàng.
- Hàng trăm request/s xem và cập nhật một đơn.
- Báo cáo doanh thu theo giờ, quốc gia và trạng thái.
- Dữ liệu cần phân quyền theo tenant.
- Transaction confirmation đòi dữ liệu mới được commit.
- Dashboard chấp nhận trễ vài phút.

### 23.1. Thiết kế đơn giản ban đầu

Một row-oriented transactional DB với:

- PK/index theo order ID.
- Index các cột phục vụ lookup và một vài report thường gặp.
- Tách metadata quá lạnh/khối lớn khỏi hot query khi phù hợp.
- Query report có projection rõ, không `SELECT *`.
- Hợp đồng số tiền/transaction rõ ràng.

Nếu báo cáo còn nhỏ và chạy nhanh, không cần ngay một hệ thống thứ hai.

### 23.2. Khi báo cáo bắt đầu ảnh hưởng transaction

Dấu hiệu:

- Large scan giữ nhiều page trong buffer cache và đẩy working set OLTP ra ngoài.
- Query analytics kéo dài, lock/CPU/IO contention tăng.
- p99 của cập nhật đơn vượt SLA.
- Một vài covering indexes không còn giải quyết các GROUP BY linh hoạt.
- Reporting cần năm dữ liệu và nhiều cột tính toán mà API giao dịch không dùng.

Có thể đánh giá **analytical read model columnar**. Nhưng phải tính:

- Lag từ authoritative row DB.
- CDC/retry/idempotency.
- Partitioning và row group clustering theo thời gian/tenant.
- Compaction và delete handling.
- Schema và migration.
- Chính sách phân quyền/tenant ở cả read model.
- Đối soát totals với source of truth.

### 23.3. Hai câu truy vấn nên đi vào hai đường khác nhau

**Xác nhận một đơn:**

```sql
SELECT id, status, amount_cents
FROM orders
WHERE id = :order_id
  AND tenant_id = :tenant_id;
```

Yêu cầu nguồn chính hoặc read path đáp ứng consistency contract của transaction.

**Báo cáo doanh thu:**

```sql
SELECT tenant_id, country, SUM(amount_cents)
FROM analytical_orders
WHERE occurred_day >= :from_day
  AND occurred_day < :to_day
  AND status = 'paid'
  AND tenant_id = :tenant_id
GROUP BY tenant_id, country;
```

Read model columnar có thể đọc hẹp các cột, prune partitions/segments và trả snapshot có watermark. Không mặc định hai query dùng cùng dữ liệu mới nhất ở từng millisecond.

### 23.4. Bất biến không được phá

- Cùng `order_id` và `tenant_id` là cùng bản ghi nghiệp vụ.
- Amount sử dụng cùng đơn vị, currency và rounding policy.
- Transaction status/version không bị ghép từ hai phiên bản.
- Delete/refund/chargeback được reflect theo chính sách reporting.
- Dữ liệu tenant khác không lộ qua query engine thứ hai.
- Duplicate CDC events không cộng doanh thu hai lần.
- Độ trễ read model được diễn đạt hoặc quan sát.
- Tất cả kết quả summary có thể đối soát với canonical source.

## 24. Các lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Hướng khắc phục |
|---|---|---|
| “Cột nhanh hơn hàng” trong mọi trường hợp | Chọn sai cho point lookup/OLTP | Đo query mix và access path |
| Đồng nhất SQL table với physical row layout | Suy sai I/O | Xem engine storage và query plan |
| Đồng nhất Java `Order[]` với DB row pages | Ước lượng sai cache/transaction | Phân biệt lớp RAM/DB |
| Đếm cột chỉ từ `SELECT` | Bỏ quên filter/join/group | Tính tất cả field cần cho query |
| Nói row store luôn phải đọc toàn bộ row | Bỏ qua index/late fetch | Kiểm tra covering/index-only paths |
| Nói Parquet luôn bỏ qua mọi block | Pruning không thực sự xảy ra | Verify metadata và reader plan |
| Bỏ qua null bitmap khi chuyển sang SoA | Đổi `COUNT`/`SUM` | Giữ NULL semantics |
| Ghép các cột từ snapshot khác version | Đọc giá trị của sai state | Version/visibility/owner |
| Dùng slot array làm domain ID | Reorder/compact gây nhầm bản ghi | Stable identity và mapping |
| Dùng `double` cho tiền để SIMD | Precision/rounding sai | Fixed-point/decimal contract |
| Bỏ index vì đã “lưu theo cột” | Point lookup bị scan cả bảng | Index khi workload cần |
| Tạo index cho mọi tổ hợp | Writes và storage đắt | Thống kê query và chọn có mục đích |
| Chỉ đo query scan mà bỏ conversion | Quyết định sai với ít lượt query | Tính build+scan+update |
| Chỉ đo nén trên file mà bỏ CPU decode | Kết luận tốc độ sai | Đo I/O + CPU + end-to-end |
| So benchmark khi một bản bỏ validation | Không còn cùng bài toán | Contract tests trước |
| Chạy phân tích lớn trên source OLTP bận | p99 transaction xấu | Workload isolation/read model |
| Coi replica columnar là tức thời | Read-after-write sai | Watermark và route theo SLA |
| CDC không idempotent | Dữ liệu báo cáo bị nhân đôi | Offset/version/dedupe |
| Chỉ tính steady-state RAM | Migration/compaction OOM | Đo peak memory/storage |
| Lạm dụng DTO từ column store | Allocation/GC tăng | Projected aggregate/late materialization |
| Tạo quá nhiều worker cho memory-bound scan | Contention, không tăng throughput | Profile bandwidth, chunking |
| Chọn engine vì benchmark một dataset | Production data skew khác | Test distributions và concurrency |

## 25. Bài tập thực hành

### Bài 1 — biểu diễn cùng bảng theo hai cách

Với bốn row gồm `id`, `country`, `status` và `amount`, hãy vẽ sơ đồ row-oriented và column-oriented. Giải thích vì sao thứ tự slot không nên trở thành ID nghiệp vụ.

**Gợi ý:** đặt các thuộc tính mỗi row liền nhau ở row layout; đặt giá trị của cùng cột gần nhau ở column layout.

### Bài 2 — point lookup và full scan

Một API có 95% truy vấn tìm một sản phẩm theo ID và trả tất cả 18 field; 5% còn lại tính SUM trên một field.

**Yêu cầu:** chọn kiến trúc khởi đầu, đặt index và giải thích khi nào cần columnar read model.

**Gợi ý:** point lookup/index và transaction SLA quan trọng; tránh tạo pipeline thứ hai khi chưa có bottleneck.

### Bài 3 — tính payload giả định

Bảng có 10 triệu row, 20 cột trung bình 8 bytes. Query chỉ cần 3 cột.

**Yêu cầu:** tính số bytes payload toàn bộ và ba cột; nêu ít nhất năm chi phí bị mô hình bỏ qua.

**Gợi ý:** 1,6 GB và 240 MB; compression, metadata, indexes, cache, validity, predicate, CPU.

### Bài 4 — đếm đủ cột cần thiết

```sql
SELECT country, SUM(amount_cents)
FROM orders
WHERE status = 'paid' AND occurred_at >= :cutoff
GROUP BY country;
```

**Yêu cầu:** liệt kê toàn bộ field dữ liệu truy vấn cần xét và giải thích vì sao không phải chỉ hai cột sau `SELECT`.

**Gợi ý:** country, amount_cents, status, occurred_at.

### Bài 5 — covering index

Một row store có index trên `(status,country)` và INCLUDE `(amount_cents)`.

**Yêu cầu:** liệu một query tổng theo country có luôn không cần heap fetch? Điều kiện nào ảnh hưởng?

**Gợi ý:** engine/index visibility, predicate, MVCC và cột còn thiếu.

### Bài 6 — zone map

Ba row groups có max ngày 05, 10 và 15/01. Query chỉ lấy ngày từ 12/01 trở đi.

**Yêu cầu:** chọn group có thể prune và group phải xem. Vì sao metadata cũ hoặc timezone sai nguy hiểm?

**Gợi ý:** prune hai group đầu nếu điều kiện/metadata đáng tin; group cuối có thể chứa kết quả.

### Bài 7 — nén dictionary

Cột `status` có 1 triệu giá trị nhưng chỉ 3 trạng thái khác nhau.

**Yêu cầu:** mô tả dictionary encoding, code stream và cách predicate `status='paid'` có thể dùng codes. Cần chú ý gì nếu mỗi segment có dictionary khác?

**Gợi ý:** cùng code number có thể mang semantic value khác giữa segments.

### Bài 8 — NULL semantics

Một bảng có ba row với `amount_cents` lần lượt 10, NULL, 20.

**Yêu cầu:** tìm `SUM(amount_cents)`, `COUNT(*)`, `COUNT(amount_cents)` theo semantics SQL phổ biến.

**Gợi ý:** 30, 3, 2. Nếu toàn bộ amount NULL, SUM thường NULL.

### Bài 9 — late materialization

Predicate chọn 0,01% trong bảng rất lớn.

**Yêu cầu:** đề xuất selection vector/bitmap và thời điểm đọc cột amount. Khi nào random gather có thể kém scan toàn cột?

**Gợi ý:** khi selected rows dày hoặc quá rải rác, locality giảm.

### Bài 10 — cập nhật và MVCC

Một transaction đổi `status` và `amount` nhưng hai field nằm ở các segment khác nhau.

**Yêu cầu:** vì sao reader có thể nhìn thấy trạng thái không hợp lệ nếu không có version protocol? Đề xuất mô hình snapshot.

**Gợi ý:** MVCC/transaction IDs, base+delta visibility hoặc snapshot đồng bộ.

### Bài 11 — so sánh Java RowStore và ColumnStore

Dùng code mục 14, sửa query thành `paidOnly=false`, `fromMillisInclusive=0`.

**Yêu cầu:** tính số row VN và tổng tương ứng; kiểm tra hai backend trả cùng kết quả.

**Gợi ý:** dữ liệu có 4 row VN, tổng 29.500 cent; kể cả unpaid.

### Bài 12 — duplicate ID

Thêm hai `Order` có cùng ID nhưng amount khác nhau.

**Yêu cầu:** chuyện gì xảy ra nếu xây Map trước rồi âm thầm overwrite key? Tại sao construction cần kiểm tra duplicate?

**Gợi ý:** ID → slot có thể trỏ sai row; một bản dữ liệu bị che, phá contract.

### Bài 13 — điều kiện overflow

Giả sử amount là `long` và tổng có thể vượt `Long.MAX_VALUE`.

**Yêu cầu:** phân biệt overflow của `long` với float rounding; đề xuất kiểm tra cho ngân sách tiền.

**Gợi ý:** `Math.addExact`, fixed-point/decimal và policy lỗi; không đổi tùy tiện sang double.

### Bài 14 — chi phí chuyển đổi

Chuyển AoS sang SoA tốn 40 ms. Mỗi scan AoS mất 8 ms, SoA 3 ms.

**Yêu cầu:** cần bao nhiêu lượt scan để SoA có tổng thời gian nhỏ hơn, khi bỏ qua update/output?

**Gợi ý:** từ 9 lượt scan.

### Bài 15 — đo cùng công việc

Benchmark A dùng RowStore `findById`, benchmark B dùng ColumnStore `summarize` và kết luận B nhanh hơn.

**Yêu cầu:** chỉ ra lỗi thiết kế phép đo. Đề xuất bốn phép đo cùng nhiệm vụ.

**Gợi ý:** rowScan/columnScan, rowLookup/columnLookup, thêm build và end-to-end.

### Bài 16 — column compression và CPU

Một file nén còn 100 MB từ 800 MB thô, nhưng giải nén dùng CPU đáng kể.

**Yêu cầu:** khi nào bản nén nhanh hơn, khi nào có thể chậm hơn?

**Gợi ý:** phân biệt I/O-bound và CPU-bound, cache nóng/lạnh, codec cost.

### Bài 17 — data skew

Một bảng có 99% đơn hàng `status='paid'`. Query `WHERE status='paid'` dùng index có chọn lọc không?

**Yêu cầu:** suy luận vì sao optimizer có thể thích scan, và điều kiện nào đổi quyết định.

**Gợi ý:** selectivity thấp; random index lookups có thể tốn hơn sequential scan.

### Bài 18 — thay layout trong ECS

Một hệ thống ECS lưu `position[]` và `velocity[]` trong các cột nhưng cho API bên ngoài biết slot index.

**Yêu cầu:** sau swap-remove, chuyện gì xảy ra? Thiết kế typed handle/domain ID và mapping để tránh lỗi.

**Gợi ý:** generation/ID mapping; đừng dùng vị trí vật lý làm identity bền vững.

### Bài 19 — row source và column replica

Một dashboard được phép trễ 120 giây, nhưng màn hình xác nhận thanh toán không được stale.

**Yêu cầu:** phân tuyến hai query, thiết kế watermark và metric replication lag.

**Gợi ý:** thanh toán đọc authoritative store, dashboard đọc read model với lag hiển thị.

### Bài 20 — migration có retry

Backfill hoàn tất tại log offset 1000, CDC có event 1001..1500, worker crash sau khi áp event 1250 nhưng trước khi ACK.

**Yêu cầu:** đề xuất checkpoint/idempotency để replay mà không nhân đôi update, đặc biệt với phép cộng doanh thu.

**Gợi ý:** version/offset theo record và dedupe, commit cùng checkpoint nếu có thể.

### Bài 21 — lựa chọn kiến trúc theo SLA

Workload gồm 100 request/s point lookup, 1000 updates/s và một analytical query quét 100 triệu row mỗi phút.

**Yêu cầu:** thiết kế phương án row, column hoặc hybrid; nêu điều kiện để chọn và số liệu cần đo.

**Gợi ý:** query trộn có thể ảnh hưởng transaction; xét read replica columnar, isolation và cost vận hành.

### Bài 22 — kiểm tra physical plan

Một query Parquet chỉ chọn 3 cột nhưng engine profile cho thấy vẫn đọc 50 cột từ file.

**Yêu cầu:** đề xuất các điểm kiểm tra: adapter, filter expressions, SELECT *, output materialization, reader projection support và schema mapping.

**Gợi ý:** không suy cắt giảm I/O từ cú pháp SQL nếu engine chưa pushdown.

## 26. Checklist chọn row/column từ đặc điểm truy cập

- [ ] Xác định **mô hình logic** tách khỏi **physical layout** và API.
- [ ] Đã biết số row, số cột, kích thước/miền của field.
- [ ] Đã phân loại point lookup, wide row read, narrow scan, aggregate, update và ingest.
- [ ] Đã đo tần suất, filter selectivity, read/write ratio và p95/p99 yêu cầu.
- [ ] Đã kiểm tra index/covering index/partition trước khi đổi storage engine.
- [ ] Đã liệt kê đủ các cột dùng trong output, filter, join, group, order và authorization.
- [ ] Đã xem query plan, I/O bytes, cache hit, rows scanned và CPU.
- [ ] Đã cân nhắc dictionary/RLE/delta compression và CPU giải nén.
- [ ] Đã kiểm tra predicate pushdown, partition/row-group pruning và stats.
- [ ] Đã hiểu khi nào late materialization/selection vector có lợi.
- [ ] Đã kiểm tra null bitmap, SQL semantics, numeric precision và collation.
- [ ] Đã bảo vệ domain identity khỏi slot/row position.
- [ ] Đã bảo vệ mapping giữa các cột và version/snapshot của mỗi row.
- [ ] Đã cân nhắc UPDATE/DELETE, MVCC, delta log, compaction và write amplification.
- [ ] Đã đánh giá query với ít cột nhưng nhiều row và query với nhiều cột nhưng ít row.
- [ ] Đã tính cả build/conversion, materialization, indexes và storage footprint.
- [ ] Đã thử benchmark trên cùng dataset, cùng kết quả và workload đại diện.
- [ ] Đã đo mixed workload và tác động của analytical query lên OLTP p99.
- [ ] Nếu có read model khác, đã định nghĩa nguồn sự thật, lag, idempotency và rollback.
- [ ] Đã xét peak memory/disk lúc migration/backfill/compaction.
- [ ] Đã bảo đảm typed API và business contract không rò rỉ physical representation.
- [ ] Chỉ áp dụng tối ưu phức tạp khi lợi ích đo được xứng với chi phí duy trì.

## 27. Bảng thuật ngữ

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Row-oriented storage** | Đặt nhiều field của cùng một record gần nhau |
| **Column-oriented storage** | Đặt các giá trị của cùng thuộc tính gần nhau |
| **AoS** | Array of Structures; mỗi phần tử là một record/struct/object |
| **SoA** | Structure of Arrays; mỗi field có một mảng riêng |
| **OLTP** | Giao dịch online, thường là lookup/update nhỏ, độ trễ thấp |
| **OLAP** | Phân tích dữ liệu, thường quét/group/aggregate nhiều row |
| **Projection** | Chọn những field/cột cần cho phép xử lý |
| **Predicate pushdown** | Đưa điều kiện lọc xuống reader/storage |
| **Partition pruning** | Bỏ qua partition chắc chắn không phù hợp |
| **Zone map** | Metadata min/max hoặc thống kê giúp bỏ qua segment |
| **Row group** | Nhóm nhiều row được lưu dưới các segment/page theo cột |
| **Late materialization** | Trì hoãn ghép cột thành row đầy đủ |
| **Selection vector/bitmap** | Biểu diễn các vị trí row được chọn sau lọc |
| **Dictionary encoding** | Mã hóa giá trị lặp bằng code tra từ điển |
| **RLE** | Run-length encoding, nén chuỗi giá trị lặp liên tiếp |
| **MVCC** | Multi-Version Concurrency Control, quản lý nhiều version phục vụ isolation |
| **Delta store** | Vùng lưu thay đổi trước khi merge vào base |
| **Compaction** | Hợp nhất/rewrite storage để giảm phân mảnh/delta |
| **Write amplification** | Tỷ lệ bytes ghi thực so với payload ghi logic |
| **Covering index** | Index chứa các field đủ phục vụ một truy vấn theo điều kiện engine |
| **HTAP** | Kết hợp transactional và analytical processing |
| **CDC** | Change Data Capture, truyền thay đổi từ nguồn sang hệ khác |

## 28. Ghi nhớ

- **Row store thuận cho truy cập nhiều trường của một vài bản ghi**, nhất là khi có index và yêu cầu cập nhật giao dịch; **column store thuận cho quét nhiều bản ghi nhưng ít trường**, đặc biệt với nén và vectorized execution.
- Hai bố cục là **chiến lược vật lý**, không thay mô hình quan hệ logic hoặc hợp đồng SQL. Row/column storage trong DBMS khác với AoS/SoA trong RAM.
- Lợi ích của column layout đến từ **ít bytes không cần đọc, locality, compression và xử lý theo batch**; không bảo đảm mọi query nhanh hơn.
- **Chọn ít cột sau SELECT chưa đủ**: phải xét field filter, join, group, quyền; engine phải thực sự push projection xuống storage để giảm I/O.
- **Index và selectivity có thể quyết định thắng thua**. Một row store có covering index phù hợp có thể phục vụ narrow query rất tốt.
- **Zone maps, row-group/partition pruning và predicate pushdown** có thể giảm dữ liệu được đọc; phải kiểm tra metadata, null semantics và execution plan.
- **Late materialization** trì hoãn dựng Row/DTO đến khi cần, nhưng random gather cũng có giá khi selected positions rải rác.
- **Cập nhật/transaction phức tạp hơn bố cục byte**: MVCC, delta, compaction, visibility, write amplification và snapshot phải giữ tính nhất quán.
- **Java RowStore/ColumnStore có thể dùng chung typed API**, nhưng chi phí lookup, scan, construction và heap khác nhau; ví dụ in-memory không thay benchmark database.
- **Hybrid có thể là lựa chọn thực tế** khi vừa OLTP vừa OLAP; phải quản lý lag, nguồn sự thật, CDC và rollback.
- **Chọn theo workload và bằng chứng**: scan/lookup/update ratios, bytes I/O, cache, CPU, GC, throughput, p99, consistency và vận hành.

Trong Data-Oriented Programming, mục tiêu không phải khiến mọi dữ liệu “trở thành cột”, mà là **giữ dữ liệu có hợp đồng rõ và bố trí nó sao cho mẫu truy cập quan trọng nhất phải di chuyển ít thông tin không cần thiết**. Hãy bắt đầu từ truy vấn thật, phân biệt quan hệ logic với cách lưu vật lý, giữ identity/snapshot đúng, rồi đo hiệu năng tổng thể. Khi làm như vậy, row-oriented, column-oriented và hybrid trở thành **những lựa chọn có cơ sở**, thay vì các nhãn công nghệ được áp dụng theo cảm tính.
