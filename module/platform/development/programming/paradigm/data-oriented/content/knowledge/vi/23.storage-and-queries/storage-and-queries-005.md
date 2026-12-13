# Hash join, sort-merge join và kết nối lồng nhau

Hai bảng có thể chứa dữ liệu riêng biệt nhưng một truy vấn cần kết hợp các hàng có liên hệ với nhau. Ví dụ, một hệ thống bán hàng lưu `orders` và `customers`; để hiển thị tên khách của mỗi đơn hàng, truy vấn phải tìm đúng khách theo `customer_id`. Trong SQL, ta mô tả **kết quả logic** bằng `JOIN`. Tuy nhiên, cơ sở dữ liệu còn phải quyết định **thực thi phép nối** bằng cách nào: duyệt lồng nhau (*nested-loop join*), tạo bảng băm (*hash join*) hay sắp xếp rồi trộn (*sort-merge join*).

Ba thuật toán có thể tạo ra **cùng một kết quả** cho cùng điều kiện nối, nhưng tiêu tốn CPU, I/O và bộ nhớ khác nhau. Phép nối lồng nhau có thể rất tốt khi tập ngoài nhỏ và có index; hash join thường phù hợp với phép nối bằng nhau trên tập lớn, nếu có đủ bộ nhớ; sort-merge có lợi khi dữ liệu đã được sắp theo khóa hoặc cần khai thác thứ tự. Không có một thuật toán luôn nhanh nhất cho mọi khối lượng và phân bố dữ liệu.

Bài thuộc chương **Lưu trữ và truy vấn** của module `DATA_ORIENTED_PROGRAMMING`. Tư duy lập trình lấy dữ liệu làm trung tâm giúp làm rõ hợp đồng, giảm trạng thái biến đổi khó kiểm soát, tách xử lý khỏi biểu diễn dữ liệu và đánh giá layout, tính cục bộ, ECS, xử lý theo lô, SIMD theo workload thật. Ở đây, tư duy ấy giúp ta chọn **đường truy cập dữ liệu và phép nối** dựa trên kích thước, tính chọn lọc, quan hệ khóa, thứ tự và ngân sách bộ nhớ — không chỉ dựa trên hình thức của câu SQL.

Sau bài học, bạn có thể:

1. Phân biệt ngữ nghĩa `JOIN` trong SQL với thuật toán thực thi vật lý.
2. Giải thích nested-loop, block/index nested-loop, hash join và sort-merge join từng bước.
3. Tính chi phí sơ bộ theo số hàng, số trang, số kết quả và bộ nhớ.
4. Xử lý đúng khóa trùng, `NULL`, join nhiều-nhiều và kết quả có thể phình lớn.
5. Viết ba cách equijoin trong Java 17 và kiểm tra chúng tạo cùng **đa tập** cặp hàng.
6. Đọc các dấu hiệu cơ bản trong `EXPLAIN (ANALYZE, BUFFERS)` của PostgreSQL.
7. Liên hệ các lựa chọn với SoA, cache locality, batching và tối ưu JIT/SIMD.

## 1. JOIN: kết quả logic và kế hoạch vật lý là hai tầng khác nhau

Ví dụ SQL:

```sql
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON o.customer_id = c.customer_id
WHERE o.created_at >= TIMESTAMP '2026-01-01 00:00:00';
```

Câu truy vấn nói rằng:

- Chỉ xét những đơn hàng thỏa điều kiện thời gian.
- Với mỗi đơn, tìm các hàng khách có cùng `customer_id`.
- Xuất hai trường `order_id` và `customer_name`.

Câu SQL **không chỉ định** phải dùng hash join, sort-merge hay nested-loop. Bộ tối ưu truy vấn (*query optimizer*) chọn kế hoạch dựa trên metadata, index, thống kê, cấu hình, các ràng buộc và mô hình chi phí. Cùng câu SQL có thể có kế hoạch khác khi dữ liệu tăng, index thay đổi hoặc phiên bản DBMS khác.

### 1.1. Dữ liệu mẫu: khóa lặp và giá trị NULL

Để thấy rõ ngữ nghĩa phép nối, xét hai tập hàng không áp đặt duy nhất cho khóa nối:

| Bảng trái `L` | `left_id` | `join_key` |
| --- | ---: | ---: |
| L1 | 1 | 10 |
| L2 | 2 | 20 |
| L3 | 3 | 10 |
| L4 | 4 | `NULL` |
| L5 | 5 | 30 |

| Bảng phải `R` | `right_id` | `join_key` |
| --- | ---: | ---: |
| R1 | 101 | 10 |
| R2 | 102 | 10 |
| R3 | 103 | 20 |
| R4 | 104 | `NULL` |
| R5 | 105 | 40 |

Phép `INNER JOIN ON L.join_key = R.join_key` cho:

| `left_id` | `right_id` | `join_key` |
| ---: | ---: | ---: |
| 1 | 101 | 10 |
| 1 | 102 | 10 |
| 2 | 103 | 20 |
| 3 | 101 | 10 |
| 3 | 102 | 10 |

Có **5 cặp hàng**. Khóa 10 xuất hiện hai lần mỗi bên nên tạo `2 × 2 = 4` cặp. `NULL = NULL` không đánh giá thành `TRUE` trong SQL thông thường, nên L4 và R4 **không** nối với nhau bằng toán tử `=`. Khóa 30 và 40 không khớp.

Truy vấn minh họa có thể chạy trong PostgreSQL mà không cần tạo bảng thật:

```sql
WITH l(left_id, join_key, label) AS (
    VALUES
      (1, 10, 'L1'), (2, 20, 'L2'), (3, 10, 'L3'),
      (4, NULL, 'L4'), (5, 30, 'L5')
),
r(right_id, join_key, label) AS (
    VALUES
      (101, 10, 'R1'), (102, 10, 'R2'), (103, 20, 'R3'),
      (104, NULL, 'R4'), (105, 40, 'R5')
)
SELECT l.left_id, r.right_id, l.join_key
FROM l
JOIN r ON l.join_key = r.join_key
ORDER BY l.left_id, r.right_id;
```

### 1.2. SQL thường giữ bản ghi trùng: bag semantics

SQL mặc định xử lý **đa tập** (*bag/multiset*): hai hàng có cùng giá trị ở các cột đang chiếu không tự bị loại, trừ khi dùng `DISTINCT` hoặc phép toán có semantics riêng. Bởi vậy, một join nhiều-nhiều có thể tạo rất nhiều kết quả.

Với số lần xuất hiện khóa `k` ở hai phía lần lượt là `f_L(k)` và `f_R(k)`, số kết quả của equijoin theo `=` là:

\[
K=\sum_{k\ne\mathrm{NULL}} f_L(k)\, f_R(k).
\]

Nếu cùng một khóa xuất hiện 10.000 lần ở mỗi bảng, riêng khóa ấy sinh **100 triệu cặp**. Không có thuật toán nào có thể vật chất hóa đủ 100 triệu kết quả mà không chịu chi phí đầu ra tương ứng. Đừng gọi mọi kế hoạch join chậm là lỗi chọn thuật toán; đôi khi **kích thước kết quả** mới là nút thắt.

### 1.3. Các loại JOIN không thể bị đánh đồng

| Phép nối logic | Ý nghĩa | Lưu ý khi triển khai |
| --- | --- | --- |
| `INNER JOIN` | Chỉ các cặp khớp. | Ba thuật toán trong bài tập trung vào dạng equijoin này. |
| `LEFT OUTER JOIN` | Giữ mọi hàng trái; hàng không khớp được điền `NULL` ở cột phải. | Không được bỏ hàng trái chỉ vì không tìm thấy khóa. |
| `RIGHT OUTER JOIN` | Giữ mọi hàng phải. | Quy tắc preserved side ảnh hưởng cách build/probe. |
| `FULL OUTER JOIN` | Giữ hàng không khớp từ cả hai phía. | Phải theo dõi trạng thái match ở cả hai phía. |
| `SEMI JOIN` | Trả hàng bên trái nếu tồn tại ít nhất một match. | Không nhân bản hàng trái theo số match bên phải. |
| `ANTI JOIN` | Trả hàng không có match theo điều kiện. | `NOT EXISTS` và `NOT IN` có khác biệt quan trọng khi có `NULL`. |
| `CROSS JOIN` | Tích Descartes; không yêu cầu điều kiện nối. | Kích thước kết quả có thể `|L| × |R|`. |

Đừng tự sửa phép `LEFT JOIN` thành `INNER JOIN` chỉ vì muốn dùng hash join dễ hơn. Loại join là **hợp đồng kết quả**; thuật toán vật lý phải bảo toàn hợp đồng ấy.

## 2. Những đại lượng quyết định chi phí join

Trước khi so sánh thuật toán, cần biết mình đang đo điều gì:

- `N`: số hàng phía trái sau khi áp dụng những bộ lọc có thể đẩy xuống.
- `M`: số hàng phía phải sau lọc.
- `K`: số cặp kết quả (bao gồm độ nhân bản từ khóa trùng).
- `B(L), B(R)`: số trang dữ liệu cần đọc ở mỗi phía.
- `F`: lượng bộ nhớ/buffer khả dụng cho một phép nối, không phải toàn bộ RAM máy.
- **Selectivity:** phần hàng/cặp thực sự thỏa predicate.
- **Row width / key width:** số byte phải tải và lưu trong cấu trúc trung gian.
- **Phân bố khóa:** đều, lệch (*skew*), có khóa cực phổ biến hay không.
- **Thứ tự hiện có:** input đã sắp theo join key hoặc có index thích hợp hay chưa.

### 2.1. Đếm hàng không đủ để biết chi phí

Hai bảng đều có 1 triệu hàng nhưng một bảng chỉ có ba cột primitive, bảng kia chứa JSON lớn. Join chỉ cần `id` có thể rẻ hơn nếu đọc index hoặc dữ liệu theo cột thay vì mọi payload. Ngược lại, nếu phải materialize toàn bộ JSON ở output, chi phí có thể chuyển sang cấp phát, serialization và băng thông.

Với DOP, hãy phân biệt **dữ liệu cần để tìm match** và **dữ liệu cần để tạo output**. Có thể xử lý bằng cặp `(key, rowId)` rồi truy xuất payload muộn (*late materialization*) khi phù hợp, miễn là ID/row mapping nhất quán.

### 2.2. CPU, I/O và memory không quy đổi đơn giản

Một phép nối có thể bị giới hạn bởi:

1. **CPU:** so sánh khóa, tính hash, probe, kiểm tra predicate và tạo kết quả.
2. **Cache/DRAM:** pointer chasing trong hash table, đọc theo địa chỉ ngẫu nhiên.
3. **Đĩa/remote storage:** quét trang, đọc index, partition spill, sort ngoài bộ nhớ.
4. **Bộ nhớ tạm:** bảng băm, run sort, nhóm khóa trùng, buffer output.
5. **Mạng và phân tán:** shuffle các hàng cùng join key về cùng node.
6. **Đầu ra:** tạo hàng kết quả, ghi bảng trung gian, gửi response.

Ký hiệu Big-O là bước đầu để lọc lựa chọn, không phải phép đo đầy đủ. Một scan tuần tự qua nhiều hàng đôi khi tốt hơn hàng nghìn truy cập index ngẫu nhiên; một join `O(N+M)` vẫn có thể chậm nếu bảng băm bị spill hoặc có khóa lệch nặng.

## 3. Nested-loop join: vòng lặp lồng nhau

Ý tưởng đơn giản nhất: với mỗi hàng bên ngoài (*outer*), duyệt từng hàng bên trong (*inner*) để kiểm tra điều kiện.

```text
for each l in L:
    for each r in R:
        if l.key is not NULL and r.key is not NULL
           and l.key == r.key:
            emit (l, r)
```

Với equijoin bằng nhau, ví dụ L/R ở mục 1 tạo đúng 5 cặp. Việc thay `L` bằng `R` ở vòng ngoài không làm đổi **tập cặp logic** của inner equijoin, nhưng có thể đổi thứ tự phát ra và chi phí I/O.

### 3.1. Chi phí nested-loop thông thường

Nếu không có index hoặc kỹ thuật tái sử dụng, trường hợp xấu nhất kiểm tra gần `N × M` cặp:

\[
T_{\text{nested}}\in O(NM+K).
\]

Nếu `N=1.000` và `M=10.000`, có thể cần khoảng **10 triệu phép kiểm tra điều kiện**, mặc dù kết quả chỉ vài trăm cặp. Với một bảng rất nhỏ hoặc số hàng sau filter rất ít, nested-loop vẫn có thể tốt vì khởi động đơn giản và không cần dựng hash/sort.

### 3.2. Page nested-loop và block nested-loop

Trên storage theo trang, số lượt đọc dữ liệu có thể quan trọng hơn số phép so sánh CPU. Giả sử:

- Bảng L có `B(L)=600` trang.
- Bảng R có `B(R)=40` trang.
- Phép join được cấp `F=100` buffer pages.

Với **page nested-loop** đặt L ngoài và quét R mỗi trang L, chi phí đọc gần:

\[
B(L)+B(L)\times B(R)=600+600\times40=24.600\text{ trang}.
\]

Với **block nested-loop**, giữ một block khoảng `F-2=98` trang của L (phần còn lại cho đọc R và đầu ra), rồi quét R cho mỗi block. Mô hình đơn giản:

\[
B(L)+\left\lceil \frac{B(L)}{F-2}\right\rceil B(R)
=600+\left\lceil\frac{600}{98}\right\rceil40
=880\text{ lượt đọc trang}.
\]

Nếu chọn R (40 trang) làm phía ngoài, toàn bộ R vừa trong một block 98 trang, chi phí theo mô hình còn khoảng `40+600=640` lượt đọc trang. Con số chỉ minh họa **đọc dữ liệu và buffer capacity**, chưa tính materialize output, caching, vectorization, parallelism hoặc network.

**Bài học:** cùng một phép nối, lựa chọn phía ngoài, buffer và cách gom block làm thay đổi mạnh I/O. Trên hệ thống in-memory, mô hình trang có thể không phản ánh đúng nút thắt cache/CPU.

### 3.3. Index nested-loop join

Nếu R có index trên `R.key`, với mỗi hàng L ta có thể **tra index** thay vì quét mọi hàng R:

```text
for each l in filtered_L:
    if l.key is NULL: continue
    matches = index_R.lookup(l.key)
    for each r in matches:
        emit (l, r)
```

Chi phí gần:

\[
T_{\text{index-NL}}\approx
\operatorname{scan}(L)+N\times\operatorname{lookupCost}(R.key)+K.
\]

Với B-tree, lookup thường phụ thuộc chiều cao cây và chi phí truy cập leaf/payload. Không thể lấy `O(\log M)` rồi mặc định mọi lookup chỉ cần một lần đọc cache: hàng bên phải có thể nằm ở nhiều trang, còn index có thể là covering hay non-covering.

**Index nested-loop đặc biệt hữu ích khi**:

- Tập L sau lọc nhỏ.
- R có index phù hợp với predicate, có selectivity tốt.
- Các lookup có locality hoặc trang index đã ở cache.
- Cần phát những kết quả đầu sớm mà không dựng toàn bộ hash table.

**Nó có thể tệ khi** có hàng triệu outer rows, mỗi dòng tra index vào một vùng dữ liệu gần ngẫu nhiên, hoặc join key rất nhiều bản ghi trùng gây nhiều lần truy xuất.

### 3.4. Batching, cache và vị trí của vòng ngoài

Một engine có thể **batch** nhiều outer keys, sắp nhóm lookup hoặc dùng cache cho khóa lặp để giảm overhead. Nhưng nếu thay thứ tự đọc ảnh hưởng thứ tự output quan sát được, cần nhớ SQL không bảo đảm thứ tự output nếu không có `ORDER BY`; các hiệu ứng ngoài SQL như ghi side-effect trong hàm cũng phải được xem xét theo khả năng hệ quản trị cho phép.

Nếu outer side chỉ có 20 hàng, việc dựng bảng băm cho cả bảng phải vài triệu hàng có thể lãng phí. Nếu outer side có 20 triệu hàng, lặp tra index ngẫu nhiên có thể tốn hơn scan + hash. **Độ lớn của tập sau filter**, không chỉ tổng số hàng trong bảng, mới là yếu tố quyết định.

## 4. Hash join: xây bảng băm rồi dò tìm

Hash join thường được dùng cho **equijoin** khi khóa có phép hash và so sánh bằng nhau rõ ràng.

Ý tưởng:

1. Chọn một phía làm **build side**, thường là phía nhỏ sau lọc nếu ràng buộc join cho phép.
2. Đọc các hàng build, tính hash của `join_key` và đặt vào bucket.
3. Đọc từng hàng phía còn lại (**probe side**), tính hash và tìm bucket tương ứng.
4. **So sánh khóa thật** trong bucket để loại va chạm hash, rồi phát từng cặp khớp.

```mermaid
flowchart TD
    L["Build input (thường nhỏ hơn)"] --> H["Hash key → bucket → lưu row/rowId"]
    R["Probe input"] --> P["Hash key và tìm bucket"]
    H --> C["So sánh khóa thật"]
    P --> C
    C --> M["Phát tất cả cặp khớp theo bag semantics"]
```

### 4.1. Build/probe trên dữ liệu ví dụ

Build từ R:

```text
hash buckets (đơn giản hóa):
key = 10 -> [R1, R2]
key = 20 -> [R3]
key = 40 -> [R5]
key = NULL -> không vào bảng cho inner equijoin "="

probe L1(key 10) -> (L1,R1), (L1,R2)
probe L2(key 20) -> (L2,R3)
probe L3(key 10) -> (L3,R1), (L3,R2)
probe L4(NULL)   -> không match theo "="
probe L5(key 30) -> bucket không có -> không match
```

Hash bucket có thể chứa nhiều hàng **cùng khóa** và cả các khóa khác nhau **cùng hash value**. Phải dùng phép so sánh khóa theo semantics của join để xác nhận; **chỉ so hash là không đủ**.

### 4.2. Chi phí kỳ vọng và giới hạn

Khi bảng băm nằm đủ trong bộ nhớ, hash phân bố hợp lý, mỗi hàng được đọc một lượt và thao tác hash trung bình gần hằng số, công việc dự kiến gần:

\[
T_{\text{hash}}\in O(N+M+K).
\]

Bảng băm cần bộ nhớ xấp xỉ tỷ lệ với **số hàng và kích thước build payload**; có thêm bucket, pointer/index, alignment và overhead runtime. Nếu chỉ cần khóa và rowId ở giai đoạn match, việc không lưu payload lớn có thể giảm memory footprint.

Mô hình này **không cam kết worst-case tuyến tính**: hash collision, phân bố lệch, GC/allocator, memory spill, serialization và chi phí kết quả lớn đều có thể làm tăng thời gian thực tế.

### 4.3. Tại sao thường build phía nhỏ?

Bộ nhớ cho hash table tỷ lệ với build side. Đặt bảng nhỏ ở build side thường giúp:

- Ít phần tử trong hash table.
- Giảm cấp phát và pointer chasing.
- Tăng xác suất bảng băm nằm ở cache/bộ nhớ cho phép.
- Giảm hoặc tránh spill.

Tuy nhiên, với outer/semi/anti join, hệ quản trị phải bảo đảm bên được giữ và semantics đầu ra. **Không được tự đảo build/probe nếu việc đó khiến hàng không khớp hoặc giá trị NULL bị mất**.

### 4.4. Khi hash table không vừa RAM: partition và spill

Một hash join kiểu Grace/hybrid có thể chia cả hai đầu vào thành **partition theo hash key** sao cho các khóa có thể khớp sẽ vào cặp partition tương ứng:

```mermaid
flowchart LR
    A["L input"] --> AL["Hash partition L0, L1, ..."]
    B["R input"] --> BR["Hash partition R0, R1, ..."]
    AL --> P["Với mỗi cặp Li/Ri: build + probe"]
    BR --> P
    P --> O["Kết quả"]
```

Nếu partition không vừa trong bộ nhớ, engine có thể ghi partition ra storage và đọc lại. Điều này tăng I/O, số lần hash và latency. Đừng suy rằng hash join chỉ đọc mỗi bảng một lần trong mọi điều kiện: **spill** là yếu tố quan trọng trong thực tế.

Một số kỹ thuật tối ưu như Bloom filter có thể loại **probe keys chắc chắn không tồn tại** ở build side, với điều kiện triển khai không làm mất hàng mà outer join phải giữ. Bloom filter có false positive, không được loại nhầm match thật; nó là bộ lọc sơ bộ, không thay so sánh khóa.

### 4.5. Skew: vài khóa quá phổ biến

Nếu 90% hàng dùng chung một khóa, bucket hoặc partition của khóa ấy có thể cực lớn. Hash join có thể bị:

- Tăng số cặp output tới mức `K` chi phối.
- Mất cân bằng giữa partition/worker, gây một worker kéo dài thời gian.
- Bucket dài hoặc cần bảng phụ để kiểm soát va chạm.
- Spill dù tổng dữ liệu có vẻ vừa bộ nhớ trung bình mỗi partition.

Giải pháp phụ thuộc hệ thống: thống kê khóa phổ biến, chia xử lý khóa nóng, chọn kế hoạch khác, thay chiến lược shuffle hoặc cân nhắc xử lý tồn tại (`SEMI JOIN`) thay vì materialize mọi cặp **nếu nghiệp vụ thực sự chỉ hỏi sự tồn tại**.

### 4.6. Hash join không tự tạo thứ tự đầu ra

Hash join có thể phát kết quả theo thứ tự probe, bucket hoặc cách engine parallelize, nhưng SQL **không bảo đảm thứ tự** nếu không có `ORDER BY`. Không dùng “hash join hôm nay trả hàng trước đúng theo input” như một hợp đồng; bản upgrade DBMS hoặc thay đổi kế hoạch có thể làm thứ tự khác.

## 5. Sort-merge join: sắp hai phía, rồi trộn

Đối với equijoin có thứ tự khóa so sánh được, sort-merge join gồm hai giai đoạn:

1. Đảm bảo hai input đã **sắp theo cùng join key và quy tắc so sánh tương thích**.
2. Duyệt bằng hai con trỏ; tăng con trỏ của phía có khóa nhỏ hơn; khi khóa bằng nhau thì phát các cặp trong nhóm khóa trùng.

```mermaid
flowchart TD
    L["L records"] --> SL["Sort hoặc tận dụng order có sẵn"]
    R["R records"] --> SR["Sort hoặc tận dụng order có sẵn"]
    SL --> M["Hai con trỏ so sánh join key"]
    SR --> M
    M --> G["Nếu key bằng nhau: xử lý hai nhóm duplicate"]
    G --> O["Phát mọi cặp khớp"]
```

### 5.1. Duyệt hai con trỏ

Sau khi bỏ khóa `NULL` (cho inner equijoin `=`) và sắp theo khóa tăng:

```text
L: [(L1,10), (L3,10), (L2,20), (L5,30)]
R: [(R1,10), (R2,10), (R3,20), (R5,40)]

i=0,j=0: key=10 bằng nhau:
           nhóm L=[L1,L3], nhóm R=[R1,R2]
           xuất 4 cặp
i=2,j=2: key=20 bằng nhau:
           nhóm L=[L2], nhóm R=[R3]
           xuất 1 cặp
i=3,j=3: key L=30 < key R=40:
           tăng i, kết thúc
```

### 5.2. Nhóm duplicate là bước bắt buộc

Một phiên bản sai:

```text
if left.key == right.key:
    emit(left, right)
    left++
    right++
```

Với nhóm khóa 10 có hai hàng mỗi bên, phiên bản trên chỉ có thể phát hai cặp, trong khi SQL equijoin phải phát **bốn cặp**. Cần nhận diện ranh giới nhóm và tạo tích Descartes của **hai nhóm cùng khóa**.

Một thuật toán có thể lưu nhóm phải trong bộ nhớ hoặc đánh dấu vị trí để quét lại khi gặp mỗi hàng trái trùng khóa. Nếu nhóm quá lớn hoặc dữ liệu được stream từ đĩa, nó có thể cần buffer/spill hoặc nhiều lượt đọc. Đừng giả định duplicate groups luôn nhỏ.

### 5.3. Chi phí khi đã sắp và khi chưa sắp

Nếu input đã được sắp đúng khóa, một lượt trộn có chi phí dự kiến gần:

\[
T_{\text{merge-after-sort}}\in O(N+M+K).
\]

Nếu phải sort cả hai input trong bộ nhớ bằng thuật toán so sánh thông thường:

\[
T_{\text{sort-merge}}\in
O(N\log N+M\log M+K).
\]

Các biểu thức trên là mô hình trừu tượng; external sort khi vượt RAM có thể gồm nhiều lượt ghi/đọc các run, duplicate groups có thể phải lưu/rescan, và phân bố dữ liệu ảnh hưởng kết quả thực tế.

### 5.4. Khi sort-merge phù hợp

- Hai input đã có thứ tự dùng được từ index, upstream sort hoặc partitioned stream.
- Bài toán phải xử lý tập dữ liệu rất lớn theo dòng, trong khi hash build side không vừa bộ nhớ.
- Hệ thống có thuật toán external sort tốt và muốn khai thác đọc tuần tự.
- Một operator phía sau cũng cần thứ tự khóa mà kế hoạch merge có thể giúp duy trì.

Nhưng **không phải cứ có `ORDER BY` ở câu SQL là optimizer bắt buộc chọn merge join**. Bộ tối ưu xét cả việc sort thêm, khả năng trả dữ liệu đúng thứ tự, chi phí hash/index và yêu cầu vật lý của toàn kế hoạch.

### 5.5. Merge join và điều kiện không phải dấu bằng

Sort-merge cổ điển được giải thích ở đây cho **equijoin**. Một số hệ thống dùng thuật toán dựa trên thứ tự để xử lý range join, as-of join hoặc bất đẳng thức; cách triển khai và chi phí khác nhiều. Không áp dụng máy móc thuật toán hai con trỏ cùng khóa cho điều kiện `L.start <= R.time AND R.time < L.end` mà chưa thiết kế cách duy trì tập khoảng đang hoạt động.

## 6. So sánh ba hướng chọn thực thi

| Tiêu chí | Nested-loop | Hash join | Sort-merge join |
| --- | --- | --- | --- |
| Dạng điều kiện | Rất linh hoạt; có thể kiểm tra predicate tùy ý. | Mạnh nhất với equijoin có hash/equality hợp lệ. | Mạnh với equijoin có thứ tự so sánh tương thích. |
| Chi phí thuật toán cơ bản | `O(NM+K)` nếu quét toàn bộ, không index. | Kỳ vọng `O(N+M+K)` nếu đủ RAM. | `O(N+M+K)` sau khi sort; nếu phải sort có chi phí thêm. |
| Index | Có thể rất lợi nếu inner có index và outer nhỏ. | Thường không cần index cho điều kiện hash. | Có thể tận dụng thứ tự từ index. |
| Bộ nhớ tạm | Nhỏ cho bản tuple; block cần buffer; index do storage quản lý. | Hash table build side; có thể spill. | Sort runs, buffer nhóm trùng; có thể spill. |
| I/O | Có thể nhiều random lookups hoặc đọc lặp. | Quét tuần tự tương đối tốt, spill gây I/O thêm. | Thuận quét có thứ tự; external sort gây I/O. |
| Skew | Nhiều match làm tăng `K`; lặp lookup keys nóng. | Skew ảnh hưởng bucket, partition, parallelism. | Nhóm trùng lớn ảnh hưởng buffer/rescan và `K`. |
| Thời gian tới kết quả đầu | Có thể tốt khi outer nhỏ, index sẵn. | Thường cần hoàn thành build trước khi probe. | Có thể cần hoàn thành sort trước; nếu đã sorted thì stream tốt. |
| Kết quả có thứ tự? | Không có cam kết SQL nếu không `ORDER BY`. | Không có cam kết SQL. | Không có cam kết SQL; thứ tự vật lý của merge không thay `ORDER BY`. |
| Lựa chọn thường gặp | Lookup ít/outer nhỏ/index selective. | Equijoin lớn, build vừa RAM. | Dữ liệu đã sorted hoặc dùng external sort hiệu quả. |

### 6.1. Đừng chọn chỉ bằng một dòng Big-O

Một bảng nhỏ sau `WHERE` có thể chọn nested-loop + index dù bảng gốc lớn. Hash join có `O(N+M)` về mặt kỳ vọng nhưng build table quá lớn có thể spill nhiều lần. Sort-merge phải sort cả hai bên thì tốn công, nhưng nếu đã sorted từ trước, nó có thể cạnh tranh rất tốt.

Lựa chọn còn phụ thuộc **bộ lọc nào được đẩy xuống**, cột nào được đọc, partitioning, cache hit, số worker và chiều rộng hàng. Thực tế nên quan sát query plan và đo trên dữ liệu đại diện.

### 6.2. Trường hợp join nhiều-nhiều làm mọi thuật toán chậm

Giả sử bảng `clicks` có 50.000 hàng với khóa `campaign_id = 7` và bảng `impressions` có 80.000 hàng cùng khóa 7. Join trực tiếp chỉ bằng `campaign_id` tạo:

\[
50.000 \times 80.000 = 4.000.000.000\text{ cặp}.
\]

Nếu nghiệp vụ chỉ cần số click và số impression của mỗi campaign, truy vấn đúng có thể **aggregate từng phía trước rồi join thống kê theo campaign**, thay vì materialize bốn tỷ cặp. Đây là tối ưu **hình dạng truy vấn và ngữ nghĩa kết quả**, không phải thay hash join bằng merge join để xử lý bốn tỷ hàng nhanh hơn.

## 7. Ví dụ Java 17: ba thuật toán cho cùng một equijoin

Ví dụ sau xây **ba phiên bản inner equijoin** trên cùng dữ liệu:

1. `nestedLoop` so sánh từng cặp hàng.
2. `hashJoin` tạo `HashMap<key, List<RightRow>>` rồi dò từ trái.
3. `sortMerge` sắp theo khóa, nhận diện nhóm khóa trùng và phát tích Descartes giữa hai nhóm.

Chúng trả `List<Match>` gồm cặp **định danh hàng** chứ không phải chỉ khóa, để kiểm thử được SQL bag semantics. `leftId`/`rightId` là duy nhất trong **từng input**; khóa nối `key` có thể trùng hoặc `null`. Cả ba cách cố ý bỏ `null` khi điều kiện là SQL `L.key = R.key`.

### 7.1. Chương trình độc lập

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class ThreeJoinsDemo {
    record LeftRow(int id, Integer key, String label) {}
    record RightRow(int id, Integer key, String label) {}
    record Match(int leftId, int rightId) {}

    static List<Match> nestedLoop(
            List<LeftRow> left, List<RightRow> right) {
        List<Match> result = new ArrayList<>();
        for (LeftRow l : left) {
            if (l.key() == null) {
                continue; // SQL NULL = x không phải TRUE.
            }
            for (RightRow r : right) {
                if (r.key() != null && l.key().equals(r.key())) {
                    result.add(new Match(l.id(), r.id()));
                }
            }
        }
        return List.copyOf(result);
    }

    static List<Match> hashJoin(
            List<LeftRow> left, List<RightRow> right) {
        // Build side: R. Giữ cả các hàng trùng join key.
        Map<Integer, List<RightRow>> buckets = new HashMap<>();
        for (RightRow r : right) {
            if (r.key() != null) {
                buckets.computeIfAbsent(
                    r.key(), ignored -> new ArrayList<>()).add(r);
            }
        }

        List<Match> result = new ArrayList<>();
        for (LeftRow l : left) {
            if (l.key() == null) {
                continue;
            }
            for (RightRow r : buckets.getOrDefault(
                    l.key(), List.of())) {
                // Map đã phân nhóm theo Integer.equals(...).
                result.add(new Match(l.id(), r.id()));
            }
        }
        return List.copyOf(result);
    }

    static List<Match> sortMerge(
            List<LeftRow> left, List<RightRow> right) {
        // Tạo danh sách sắp xếp, không sửa input của caller.
        List<LeftRow> a = left.stream()
            .filter(row -> row.key() != null)
            .sorted(Comparator.comparingInt(row -> row.key()))
            .toList();
        List<RightRow> b = right.stream()
            .filter(row -> row.key() != null)
            .sorted(Comparator.comparingInt(row -> row.key()))
            .toList();

        List<Match> result = new ArrayList<>();
        int i = 0;
        int j = 0;
        while (i < a.size() && j < b.size()) {
            int leftKey = a.get(i).key();
            int rightKey = b.get(j).key();

            if (leftKey < rightKey) {
                i++;
                continue;
            }
            if (leftKey > rightKey) {
                j++;
                continue;
            }

            // Hai nhóm có cùng khóa. Lấy ranh giới của cả hai.
            int endI = i;
            while (endI < a.size() &&
                   a.get(endI).key().intValue() == leftKey) {
                endI++;
            }
            int endJ = j;
            while (endJ < b.size() &&
                   b.get(endJ).key().intValue() == rightKey) {
                endJ++;
            }

            // Bag semantics: mọi cặp trong hai nhóm đều là match.
            for (int x = i; x < endI; x++) {
                for (int y = j; y < endJ; y++) {
                    result.add(new Match(a.get(x).id(), b.get(y).id()));
                }
            }

            i = endI;
            j = endJ;
        }
        return List.copyOf(result);
    }

    static List<Match> ordered(List<Match> matches) {
        List<Match> copy = new ArrayList<>(matches);
        copy.sort(Comparator.comparingInt(Match::leftId)
            .thenComparingInt(Match::rightId));
        return List.copyOf(copy);
    }

    public static void main(String[] args) {
        List<LeftRow> left = List.of(
            new LeftRow(1, 10, "L1"),
            new LeftRow(2, 20, "L2"),
            new LeftRow(3, 10, "L3"),
            new LeftRow(4, null, "L4"),
            new LeftRow(5, 30, "L5")
        );
        List<RightRow> right = List.of(
            new RightRow(101, 10, "R1"),
            new RightRow(102, 10, "R2"),
            new RightRow(103, 20, "R3"),
            new RightRow(104, null, "R4"),
            new RightRow(105, 40, "R5")
        );

        List<Match> expected = List.of(
            new Match(1, 101), new Match(1, 102),
            new Match(2, 103), new Match(3, 101),
            new Match(3, 102)
        );

        List<Match> fromNested = ordered(nestedLoop(left, right));
        List<Match> fromHash = ordered(hashJoin(left, right));
        List<Match> fromMerge = ordered(sortMerge(left, right));

        if (!expected.equals(fromNested) ||
            !expected.equals(fromHash) ||
            !expected.equals(fromMerge)) {
            throw new AssertionError(
                "Ba thuật toán phải cho đúng 5 cặp hàng");
        }
        System.out.println(fromHash.size()); // 5
        for (Match match : fromHash) {
            System.out.println(match.leftId() + " -> " +
                               match.rightId());
        }
    }
}
```

### 7.2. Vì sao đây là phép kiểm thử đa tập?

`Match` giữ ID của **từng hàng**, cho nên hai hàng có cùng khóa nhưng ID khác nhau vẫn tạo kết quả riêng. Hàm `ordered` chỉ sắp danh sách cặp ID để so sánh, **không dùng `Set` và không loại duplicate**. Dữ liệu mẫu cho 5 cặp chính xác.

Với input có hai hàng hoàn toàn trùng cả dữ liệu lẫn ID (nếu vi phạm giả định ID duy nhất), một tập `Set<Match>` sẽ loại cặp trùng sai; danh sách vẫn giữ số lần xuất hiện. Trong hệ thống thật, mỗi hàng cần có danh tính vật lý hoặc logic rõ nếu muốn phân biệt và kiểm thử trùng.

Hàm `hashJoin` giữ **List của mọi RightRow trong bucket**, không chỉ một `RightRow` cho mỗi khóa. Nếu dùng `Map<Integer, RightRow>`, R1 có thể bị R2 ghi đè, mất một nửa các match khóa 10.

Hàm `sortMerge` quét đến cuối **hai nhóm trùng khóa** rồi tạo mọi cặp. Nếu tăng đồng thời `i` và `j` mỗi khi bằng nhau, kết quả sẽ thiếu.

### 7.3. Đây là ví dụ thuật toán, chưa phải database engine

Mã cố ý dùng Java records và collections để làm rõ quan hệ, không mô phỏng đầy đủ:

- Disk pages, buffer manager, index B-tree và shared page cache.
- Spill partition của hash join hay external sort khi hết RAM.
- Parallel workers, MVCC snapshot và transaction isolation.
- Outer/semi/anti join, locale/collation hoặc hash/equality operator phức tạp.
- Streaming output và backpressure: cả ba phiên bản đang **materialize mọi Match**, cần `O(K)` bộ nhớ đầu ra.

Các record có trường `Integer` được boxing và có overhead object. Nếu workload thực sự nóng, có thể biểu diễn khóa và rowId bằng mảng primitive, nhưng phải giữ **validity bit cho NULL** và cùng ánh xạ chỉ số giữa các cột. Không được bỏ nghĩa `NULL` chỉ để thay `Integer` bằng `int`.

### 7.4. Một biến thể thiết kế: index nested-loop bằng map

`hashJoin` ở ví dụ **xây map mỗi lần gọi**. Nếu bảng phải thay đổi ít, có thể xây index một lần rồi tái sử dụng qua nhiều truy vấn:

```text
Build index_R(key -> list of right row IDs) một lần.
Với từng batch L:
    for l in batch:
        for rightId in index_R.lookup(l.key):
            emit(l.id, rightId)
```

Từ góc độ thuật toán, cách duyệt này giống **index nested-loop** với index có sẵn. Sự khác biệt quan trọng là **chi phí xây/làm mới index đã được tính vào vòng đời nào**, không chỉ tên cấu trúc dữ liệu `HashMap`. Trong DBMS, index thật còn phải duy trì khi insert/update/delete và tuân thủ transaction visibility.

## 8. NULL, kiểu khóa, outer join và tính đúng nghiệp vụ

Một kế hoạch nhanh nhưng cho kết quả sai không phải kế hoạch có thể chấp nhận.

### 8.1. SQL NULL không bằng NULL khi dùng `=`

Với SQL three-valued logic, biểu thức `NULL = NULL` có kết quả **UNKNOWN**, không phải TRUE. `INNER JOIN ... ON a.key = b.key` chỉ lấy cặp khi điều kiện TRUE.

Nếu nghiệp vụ thật sự coi hai `NULL` là cùng một nhóm, phải chọn một điều kiện null-safe có hỗ trợ ở DBMS, ví dụ PostgreSQL:

```sql
WITH l(left_id, join_key) AS (
    VALUES (4, NULL::integer)
),
r(right_id, join_key) AS (
    VALUES (104, NULL::integer)
)
SELECT l.left_id, r.right_id
FROM l
JOIN r
  ON l.join_key IS NOT DISTINCT FROM r.join_key;
```

Điều này **thay đổi semantics**: L4 và R4 ở ví dụ sẽ khớp. Không suy rằng database bắt buộc dùng cùng hash join như phép `=`; kế hoạch vật lý phụ thuộc khả năng hỗ trợ operator và optimizer.

### 8.2. LEFT JOIN và điều kiện trong ON/WHERE

Xét:

```sql
-- Giữ mọi đơn; nếu khách bị khóa, cột khách có thể là NULL.
SELECT o.order_id, c.customer_name
FROM orders o
LEFT JOIN customers c
  ON c.customer_id = o.customer_id
 AND c.is_active = TRUE;
```

Nếu chuyển `c.is_active = TRUE` xuống `WHERE`:

```sql
SELECT o.order_id, c.customer_name
FROM orders o
LEFT JOIN customers c
  ON c.customer_id = o.customer_id
WHERE c.is_active = TRUE;
```

Những đơn không tìm được khách sẽ có `c.is_active = NULL` sau outer join và bị `WHERE` loại. Query có thể trở thành tương đương inner join trong nhiều trường hợp. **Đây là thay đổi kết quả logic**, không phải chỉ đổi vị trí điều kiện để tăng tốc.

### 8.3. Kiểu khóa và collation

`"ABC"` và `"abc"` có bằng nhau không? Điều đó phụ thuộc kiểu dữ liệu, collation và toán tử so sánh trong DBMS. Hai bảng dùng `VARCHAR` khác collation hoặc một bên lưu số dưới dạng text có thể làm:

- So sánh phải cast hoặc normalize.
- Không dùng được index như mong đợi.
- Thay đổi định nghĩa equality và nhóm duplicate.
- Làm optimizer ước lượng số match sai.

Đừng tự viết hash function tùy tiện mà không bảo đảm **nếu hai khóa bằng nhau theo join operator thì chúng có hash tương thích**. Trong Java, `HashMap` dùng `equals`/`hashCode` của khóa; nếu cần case-insensitive join, phải chuẩn hóa hợp đồng khóa hoặc dùng một kiểu key có equality/hash nhất quán.

### 8.4. Tham chiếu và fan-out

Nếu `orders.customer_id` tham chiếu `customers.customer_id` có ràng buộc `PRIMARY KEY`/`UNIQUE` hợp lệ, mỗi đơn có tối đa một khách khớp theo khóa. Đây là join nhiều-một, tránh fan-out phía khách.

Nếu nối `order_lines` với `order_discounts` chỉ theo `order_id` khi một đơn có nhiều dòng và nhiều discount, các cặp có thể nhân chéo. Không dùng `DISTINCT` để che lỗi mô hình quan hệ khi cần tổng số lượng/tổng tiền chính xác; hãy xác định lại grain của từng bảng và điều kiện join theo khóa thực sự.

## 9. Đọc kế hoạch thật: PostgreSQL EXPLAIN

Để chọn thuật toán trên dữ liệu thực, dùng **thống kê và execution plan**. Với PostgreSQL, câu lệnh sau có thể hiển thị kế hoạch dự kiến:

```sql
EXPLAIN
SELECT o.order_id, li.product_id
FROM orders AS o
JOIN line_items AS li
  ON li.order_id = o.order_id
WHERE o.order_id BETWEEN 1000 AND 1010;
```

Muốn quan sát thực thi, có thể dùng:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT o.order_id, li.product_id
FROM orders AS o
JOIN line_items AS li
  ON li.order_id = o.order_id
WHERE o.order_id BETWEEN 1000 AND 1010;
```

`EXPLAIN ANALYZE` **thực sự chạy** câu truy vấn, không chỉ ước lượng. Dù SELECT ví dụ là phép đọc, cần tránh dùng trên workload lớn hoặc query có side effects không mong muốn; nếu phân tích UPDATE/DELETE/INSERT, phải đặc biệt cẩn trọng với transaction/rollback và công cụ đọc-only.

### 9.1. Các node và chỉ số thường gặp

| Dấu hiệu trong plan | Ý nghĩa gợi ý | Câu hỏi tiếp theo |
| --- | --- | --- |
| `Nested Loop` | Lặp outer, thực hiện inner scan/index cho mỗi lượt. | Outer có bao nhiêu hàng? Inner chạy bao nhiêu `loops`? |
| `Hash Join` và `Hash` | Build hash table, probe khóa. | `Hash Cond` là gì? Memory usage/batches, skew/spill? |
| `Merge Join` | Hai đầu vào có thứ tự phù hợp. | `Merge Cond`? Có node `Sort` tốn thêm? |
| `Index Scan` / `Index Only Scan` | Truy cập qua index. | `Index Cond` có được áp dụng? Heap fetches/caching? |
| `Seq Scan` | Quét toàn bảng hoặc một input. | Có hợp lý vì bảng nhỏ hoặc lọc ít không? |
| `estimated rows` so với `actual rows` | Mức độ đúng của cardinality estimate. | Có stale stats, skew hoặc correlation? |
| `actual ... loops` | Node có thể chạy lặp nhiều lần. | Cần chú ý các giá trị theo mỗi lần lặp khi diễn giải. |
| `Buffers: shared hit/read` | Trang được lấy từ shared buffers hoặc cần đọc vào buffer. | Không đồng nhất `shared read` với disk I/O vật lý tuyệt đối. |
| `Sort Method: external merge` | Sort đã dùng storage tạm ở một mức độ nào đó. | Có thể cải thiện sort/work_mem/input order? |
| `Hash ... Batches` hoặc thông tin temp | Hash có thể chia batch/spill. | Build side có vượt bộ nhớ cấp phép hoặc thống kê lệch? |

Kế hoạch là **một cây operator**, không chỉ một dòng “Hash Join”. Cần xem input scans, filter pushdown, số hàng thực tế, bytes, buffer reads, thời gian từng node và chi phí đầu ra.

### 9.2. Ước lượng cardinality có thể sai

Optimizer dùng thống kê như số hàng, số giá trị khác biệt, histogram/most-common values và đôi khi extended statistics. Khi khóa phân bố lệch hoặc nhiều cột tương quan, ước lượng `K` có thể lệch mạnh. Ví dụ:

```text
Ước lượng:  1.000 matching rows
Thực tế:  800.000 matching rows
```

Một kế hoạch nested-loop + index vốn hợp lý cho 1.000 match có thể thành tệ khi có 800.000 match và nhiều random fetch. Cần kiểm tra thống kê còn mới không, predicate có dùng function/cast khó tối ưu không, và liệu dữ liệu thử có giống phân bố sản xuất.

Không được sửa giả tạo `WHERE` hay loại khóa trùng để làm plan “đẹp” nếu nghiệp vụ cần các hàng đó. Đầu tiên phải hiểu cardinality thực tế.

### 9.3. Những cách làm thí nghiệm cẩn thận

1. Chọn cùng một query và cùng snapshot dữ liệu.
2. Đo baseline end-to-end, các `rows/loops`, bộ nhớ, disk spills và output count.
3. Nếu nghi kế hoạch sai, phân tích thống kê và index trước.
4. Trên **môi trường thử nghiệm**, thay một yếu tố như index, `work_mem` trong session hoặc cấu hình planner nếu DBMS cho phép, rồi đo lại.
5. Không giữ `enable_hashjoin=off` hay các cờ ép kế hoạch như một “tối ưu mặc định” toàn hệ thống chỉ vì thắng một dataset.

Trong PostgreSQL, các setting `enable_hashjoin`, `enable_mergejoin`, `enable_nestloop` có thể ảnh hưởng lựa chọn kế hoạch để thử nghiệm, nhưng chúng **không phải gợi ý plan ổn định và không bảo đảm luôn triệt tiêu được mọi kiểu node**. Hãy xác minh chính plan được sinh ra, giữ phạm vi thay đổi trong session/transaction thí nghiệm và đo trên nhiều kích thước dữ liệu.

### 9.4. Index không có nghĩa là index nested-loop luôn thắng

Một index trên `line_items(order_id)` có thể hữu ích với query lọc 11 đơn hàng, nhưng nếu cần join tất cả đơn với tất cả dòng ở một bảng lớn, nhiều index scans có thể tốn I/O hơn scan tuần tự cộng hash. Index cũng cần dung lượng lưu, bảo trì khi ghi và có độ chọn lọc khác nhau theo key.

Nếu query nối theo `CAST(li.order_id AS text) = o.order_id_text`, có thể mất điều kiện sử dụng index trực tiếp. Sửa schema và kiểu khóa đồng nhất thường đáng giá hơn việc tạo nhiều index để bù cho biểu diễn lệch nhau.

## 10. DOP, storage layout, locality và vectorized execution

Các thuật toán join không tồn tại tách rời bố trí dữ liệu. Một pipeline có thể nhận dữ liệu object ở biên, tạo batch có các cột primitive rồi join bằng khóa và rowId.

```mermaid
flowchart LR
    A["Row records / DB pages"] --> V["Validate keys, NULL & version"]
    V --> C["Columns: key[], rowId[], validity[]"]
    C --> J["Build/probe hoặc sort/merge"]
    J --> P["Matched row-id pairs"]
    P --> F["Fetch payload khi cần"]
    F --> O["Projection / aggregation / output"]
```

### 10.1. AoS và SoA thay đổi kiểu truy cập

Với AoS theo object Java:

```java
record Row(long rowId, int joinKey, String payload) {}
Row[] rows = new Row[1_000_000];
```

Trong Java 17, `Row[]` là mảng tham chiếu tới object. Duyệt khóa có thể cần dereference và mang theo overhead object/layout.

Với SoA:

```java
long[] rowIds = new long[1_000_000];
int[] joinKeys = new int[1_000_000];
boolean[] keyPresent = new boolean[1_000_000];
```

Một operator join chỉ cần khóa và rowId có thể xử lý các mảng primitive liên tục. Điều này có thể cải thiện locality, giảm bytes tải mỗi hàng và thuận lợi cho scan/batch. Tuy nhiên, khi reorder/sort, mọi cột tương ứng (bao gồm `keyPresent`) phải dùng **cùng permutation**; nếu không, join sẽ ghép nhầm entity.

### 10.2. Hash table và memory locality

Hash join có thể dùng bảng băm pointer-heavy hoặc dạng mảng với bucket metadata, key, rowId; mỗi kiểu có đánh đổi:

- Bảng có nhiều object tạo overhead allocation và pointer chasing.
- Bảng open addressing có thể tăng locality nhưng phải kiểm soát load factor, collision và xóa.
- Build side chứa payload lớn có thể gây cache pressure; dùng rowId và lấy payload muộn có thể tốt hơn.
- Skew làm một số bucket/partition dày, giảm hiệu quả song song.

Không khẳng định một hash table SoA sẽ luôn nhanh hơn `HashMap` trên JVM; cần benchmark lookup, build, resize, số lượng trùng, GC và peak heap với workload thực.

### 10.3. Merge scan, batching và SIMD

Sort-merge sau khi hai cột khóa đã được sắp có thể duyệt tuần tự bằng hai con trỏ, tạo mẫu truy cập thân thiện với cache. Với khóa số primitive, một số phép so sánh/scan/filter có cơ hội vector hóa, nhưng xử lý nhóm duplicate và phát `K` cặp có thể vẫn chi phối.

Nested-loop theo block có thể tận dụng cache hoặc SIMD để so sánh một khóa outer với nhiều khóa inner trong một batch. Điều này **không xóa chi phí số cặp `NM`** khi không có index và không tự biến một join sai grain thành đúng.

Trong ECS, các system thường join component theo **entity identity**: ví dụ `Position` và `Velocity` cùng một entity. Nếu data layout và query engine đã đồng bộ entity indices hoặc archetype, có thể không cần hash join tổng quát; query có thể duyệt các entity có cả hai component. Nhưng khi component lưu ở hai tập không cùng thứ tự, vẫn phải giữ ánh xạ entity ID → row và generation handle để tránh ghép nhầm.

### 10.4. Khi chạy phân tán

Một join phân tán có thể yêu cầu đưa hàng cùng khóa về cùng worker:

- **Broadcast join:** gửi phía nhỏ đến các worker xử lý phía lớn; hợp khi build side đủ nhỏ và mạng cho phép.
- **Shuffle/partition join:** hash partition cả hai phía theo khóa rồi join mỗi cặp partition.
- **Sort-based exchange:** sắp/partition theo khóa để merge hoặc pipeline các stage.

Chi phí truyền mạng, serialization, skew và memory ở từng worker có thể lớn hơn phép so sánh khóa. Tối ưu phân tán phải đo **bytes shuffled, spill, skew và wall-clock latency**, không chỉ CPU của một task.

## 11. Chọn thuật toán bằng giả thuyết và phép đo

Trước khi tối ưu, hãy xác định **kết quả đúng** và **workload đại diện**, rồi ước lượng kế hoạch:

| Workload | Ứng viên hợp lý đầu tiên | Vì sao | Điều cần xác minh |
| --- | --- | --- | --- |
| 10 đơn hàng đã lọc, tìm dòng theo `order_id` có B-tree index | Index nested-loop | Outer rất nhỏ, lookup có index | Số dòng trên một đơn, index/heap fetch, cache. |
| Hai tập lớn equijoin, phía build nhỏ vừa RAM | Hash join | Build/probe gần tuyến tính | Hash memory, spill, skew, số cặp output. |
| Hai luồng dữ liệu lớn đã sắp theo cùng khóa | Sort-merge | Không phải sort lại; đọc tuần tự | Duplicate groups, collation, buffer/sort reuse. |
| Nối theo bất đẳng thức phức tạp, ít hàng sau lọc | Nested-loop hoặc thuật toán range chuyên biệt | Không phải equijoin đơn giản | Predicate đúng, khả năng sử dụng index/range. |
| Khóa nhiều-nhiều sinh số kết quả cực lớn | Viết lại bài toán ở đúng grain nếu hợp đồng cho phép | `K` mới là nút thắt | Aggregate/semi/anti có đúng yêu cầu không? |
| Join phân tán, bảng dimension rất nhỏ | Broadcast hash join | Ít shuffle phía lớn | Memory mỗi worker, replication và skew. |

### 11.1. Phân biệt benchmark lõi và end-to-end

Với Java demo, có thể benchmark riêng ba hàm, nhưng kết luận phải bao gồm:

- **Setup:** tạo hash table/index hoặc sort đầu vào có tính vào mỗi query không?
- **Amortization:** index dùng lại bao nhiêu lần, khi insert/delete thì duy trì thế nào?
- **Output:** có materialize `K` cặp trong danh sách hay stream để aggregate?
- **Memory:** allocations, peak heap và GC, kích thước batch.
- **Data distribution:** khóa duy nhất, khóa trùng đều và heavy hitters.
- **Warmup/JIT:** JVM đã ổn định và có nhiều lần đo/fork chưa?
- **Workload:** số hàng, số key khác nhau, null fraction, row width và selectivity.

JMH có thể đo lõi tính toán trong JVM; đối với DBMS cần **EXPLAIN ANALYZE, metrics, I/O và load test** trên hệ thống thích hợp. Một microbenchmark nhanh hơn không tự chứng minh p95 API hay CPU tổng của pipeline đã cải thiện.

### 11.2. Giữ nguyên dữ liệu và semantics khi so sánh

Không nên so một hash join trên các key duy nhất với một nested-loop trên tập có hàng trùng rồi nói hash join “ít output hơn”. Hai thuật toán phải nhận **cùng một input snapshot và điều kiện join**. Trước khi đo, kiểm tra checksum hoặc sorted multiset các cặp `(leftRowId, rightRowId)` từ baseline.

Nếu chuyển từ outer join sang inner join, bỏ `NULL`, dùng `DISTINCT` hoặc thay aggregation, đó là **thay đổi bài toán**, không phải so sánh thuật toán thuần túy.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nghĩ SQL `JOIN` chỉ có một thuật toán | Không hiểu vì sao plan đổi theo dữ liệu | Tách logic join và physical operator. |
| Chọn nested-loop khi outer rất lớn, inner không index | `N × M` phép so sánh và nhiều I/O | Thử hash/merge, lọc sớm hoặc thêm index phù hợp. |
| Nghĩ hash join luôn `O(N+M)` trên mọi workload | Bỏ chi phí `K`, collision, skew, spill | Tính cả output, memory và worst-case. |
| Dùng `Map<key, oneRow>` cho many-to-many join | Ghi đè hàng trùng, thiếu kết quả | Lưu danh sách row/rowId trong mỗi key. |
| Sort-merge tăng hai con trỏ khi khóa bằng nhau | Mất tích các nhóm duplicate | Xử lý mọi cặp trong hai nhóm cùng khóa. |
| Coi `NULL = NULL` là TRUE | Match sai theo SQL `=` | Giữ three-valued logic hoặc dùng null-safe operator rõ. |
| Tự áp dụng hash/equality không tương thích | Cặp bằng nhau bị rơi vào bucket khác | Dùng comparator/hash cùng hợp đồng khóa/collation. |
| Dựa vào thứ tự ngẫu nhiên của join | Báo cáo thay đổi khi optimizer đổi plan | Dùng `ORDER BY` rõ ràng. |
| Đẩy điều kiện từ `ON` xuống `WHERE` trong outer join | Loại mất hàng cần giữ | Kiểm thử logic preserved side. |
| Không phân biệt `row count` và `output cardinality` | Không giải thích được fan-out | Đo `K`, phân bố key và grain dữ liệu. |
| Thấy index rồi mặc định index nested-loop nhanh | Random fetch và nhiều lookup tốn hơn scan | Đo `loops`, pages, selectivity và cache. |
| Chỉ đọc tổng cost estimate của optimizer | Không thấy stale stats và actual skew | So estimated vs actual rows, BUFFERS, spill. |
| SoA sort riêng cột key | RowId ghép sai payload | Áp cùng permutation cho mọi cột/validity. |
| Dùng SIMD để “chữa” join có billions outputs | Tính toán nhanh nhưng output vẫn quá lớn | Xem lại grain và cách aggregate theo nghiệp vụ. |
| Ép plan ở production từ một lần thử | Tạo hồi quy khi workload đổi | Dùng cấu hình thử nghiệm có phạm vi, giám sát rollout. |

## 13. Kiểm thử ba thuật toán theo bất biến

Ngoài 5 cặp trong Java demo, nên có các nhóm kiểm thử:

1. **Hai input rỗng:** kết quả inner join rỗng.
2. **Một input rỗng:** kết quả rỗng, không exception.
3. **Khóa duy nhất hai phía:** tối đa một match cho mỗi khóa.
4. **Khóa trùng hai phía:** `a` hàng trái và `b` hàng phải cùng khóa phải cho `a×b` cặp.
5. **NULL hai phía với `=`:** không tạo cặp NULL–NULL.
6. **Một phía chỉ có NULL:** kết quả inner equijoin rỗng.
7. **Khóa không trùng:** không tạo match.
8. **Khóa âm hoặc gần giới hạn kiểu `int`:** comparator không được tự lấy `a-b` gây overflow.
9. **Đảo thứ tự input:** cùng đa tập cặp (không yêu cầu cùng thứ tự đầu ra).
10. **Heavy hitter:** một khóa có nhiều bản ghi, xác minh `K` lớn và không mất cặp.
11. **Outer join:** hàng phía được giữ không khớp vẫn xuất hiện một lần với cột bên kia `NULL`.
12. **Index state:** khi bảng phải cập nhật, index phải phản ánh insert/update/delete đúng snapshot.
13. **Concurrency:** cùng snapshot phải tạo kết quả nhất quán, không trộn phiên bản rowId/khóa.
14. **Spill và sort memory:** khi dataset vượt budget, vẫn đúng kết quả như baseline.

### 13.1. Property-based testing

Tạo ngẫu nhiên `L` và `R` nhỏ gồm khóa từ miền giới hạn, có trùng và `NULL`. Chạy cả ba hàm Java, sắp kết quả theo `(leftId,rightId)` và so sánh **danh sách đa tập**. Dùng seed cố định để tái lập lỗi và đảm bảo ID hàng duy nhất.

Một kiểm tra độc lập có thể đếm:

\[
K_{\text{expected}} =
\sum_{k\ne\mathrm{NULL}}
\operatorname{count}_L(k)\operatorname{count}_R(k)
\]

Số lượng bằng nhau **chưa đủ** chứng minh đúng từng cặp; cần so cả ID của kết quả.

## 14. Checklist trước khi chốt kế hoạch nối

```text
Kết quả logic: INNER/LEFT/RIGHT/FULL/SEMI/ANTI hay range join?
Join predicate và equality/collation/type có chính xác không?
NULL và hàng trùng phải được xử lý thế nào?
Grain/key uniqueness của hai input và dự kiến fan-out:
Các filter/projection có thể áp dụng trước join:
N, M, K, row width, số trang và phân bố khóa thực tế:
Index sẵn có, selectivity và covering/clustered access:
Có thứ tự dữ liệu theo khóa join chưa? Sort có tốn thêm không?
Build side hash dự kiến bao nhiêu bytes và có spill không?
Nested-loop outer rows × index lookup có khả thi không?
Merge duplicate groups có thể vượt memory không?
Skew/heavy hitters và partition/parallel workers:
Stats/EXPLAIN: estimated vs actual rows, loops, BUFFERS:
Memory peak, temp I/O, network shuffle, CPU, p95/p99:
AoS/SoA, validity bitmap, rowId mapping có đồng bộ không?
Cùng snapshot và cùng multiset kết quả khi benchmark?
Output count/bytes có chi phối toàn pipeline không?
Điểm hòa vốn và điều kiện workload phải đo lại:
```

**Bài tập thực hành.** Một hệ thống phân tích bán hàng có hai tập `purchases` và `promotions`. Sau khi lọc theo ngày, `purchases` còn 300.000 hàng, `promotions` còn 12.000 hàng; trường `campaign_id` của cả hai phía **không duy nhất**. Một số campaign xuất hiện hàng nghìn lần. Mục tiêu là tìm các cặp phù hợp, đồng thời có báo cáo khác chỉ cần đếm số lượt mua theo campaign.

1. Phân biệt hai bài toán “liệt kê mọi cặp” và “đếm lượt mua theo campaign”. Khi nào phải phát tích Descartes của nhóm khóa trùng, khi nào có thể aggregate trước?
2. Thiết kế ba kế hoạch: nested-loop đơn giản, hash join build `promotions` và sort-merge join. Nêu chi phí CPU, memory, I/O và output.
3. Với một campaign có 2.000 hàng purchases và 3.000 hàng promotions, tính `K` riêng campaign đó. Giải thích vì sao chọn hash hay merge cũng không làm biến mất số cặp kết quả.
4. Nếu bảng `promotions` có index `campaign_id`, hãy đánh giá index nested-loop với 15 purchases sau filter so với 300.000 purchases.
5. Dùng công thức block nested-loop mục 3 để tính I/O theo ví dụ `600` và `40` trang, `100` buffer pages, rồi so sánh khi đổi phía ngoài.
6. Viết Java 17 hoặc SQL test có 2×2 khóa trùng, `NULL` hai phía và một khóa không match; so kết quả theo bag semantics.
7. Chỉ ra sai lầm nếu sort riêng `campaignId[]` mà quên `purchaseRowId[]` trong một SoA.
8. Với PostgreSQL trong môi trường thử nghiệm, đọc `EXPLAIN (ANALYZE, BUFFERS)` và ghi estimated vs actual rows, loop count, spill/temp usage; nêu giả thuyết nếu kế hoạch khác kỳ vọng.
9. Đề xuất quyết định triển khai có guardrail về tính đúng, peak memory, latency, số bytes output và thời điểm phải benchmark lại.

**Kết luận:** **Nested-loop, hash join và sort-merge join là ba chiến lược vật lý** thực hiện quan hệ nối được mô tả bởi truy vấn. Nested-loop linh hoạt và mạnh khi tập ngoài nhỏ hoặc có index; hash join phù hợp nhiều equijoin lớn khi build side vừa bộ nhớ; sort-merge tận dụng thứ tự và quét tuần tự, nhưng cần xử lý đầy đủ nhóm khóa trùng. Mọi chiến lược phải giữ nguyên `NULL`, tính nhân bản của đa tập, loại join và identity của hàng. Hãy chọn bằng cardinality, phân bố khóa, index, bộ nhớ, I/O và **kết quả thực đo**, rồi mới quyết định tinh chỉnh SoA, cache locality, batch hay SIMD. Tối ưu truy vấn đúng bắt đầu từ **hợp đồng dữ liệu và hình dạng kết quả**, không từ tên thuật toán.
