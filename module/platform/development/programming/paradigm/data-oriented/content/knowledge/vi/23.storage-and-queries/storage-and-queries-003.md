# Chiếu trường, lọc sớm và giảm dữ liệu trung gian

Một câu truy vấn có thể trả về đúng **10 khách hàng chi tiêu nhiều nhất**, nhưng hệ thống lại phải đọc hàng triệu bản ghi đầy đủ, giải mã những trường văn bản không cần thiết, tạo nhiều mảng tạm rồi mới tính tổng. Kết quả cuối nhỏ không có nghĩa **lượng dữ liệu được quét, chuyển đổi và giữ sống** cũng nhỏ. Trong một pipeline lớn, chi phí có thể nằm ở **byte được đọc, byte được chuyển, bộ nhớ trung gian, độ dài hàng đợi hoặc cấp phát**, chứ không phải bản thân phép cộng.

Ba kỹ thuật nền tảng của **Data-Oriented Programming (DOP)** giúp nhìn lại đường đi của dữ liệu:

1. **Chiếu trường (projection):** chỉ giữ hoặc đọc những cột thực sự cần cho phép xử lý và đầu ra.
2. **Lọc sớm (early filtering / predicate pushdown):** loại bản ghi không phù hợp trước những bước tốn kém, nếu phép biến đổi vẫn **giữ nguyên ngữ nghĩa**.
3. **Giảm vật chất hóa trung gian (intermediate materialization):** kết hợp các bước có thể chạy nối tiếp theo từng phần tử/batch, tránh lưu toàn bộ mảng, object graph hoặc bảng tạm chỉ dùng một lần.

Đây là chủ đề của chương **Lưu trữ và truy vấn** trong module **DATA_ORIENTED_PROGRAMMING**. Bài gắn với hướng tiếp cận dữ liệu làm trung tâm, hợp đồng rõ ràng, giới hạn mutation và tách xử lý khỏi mô hình; đồng thời xem xét **bố trí bộ nhớ, locality, ECS, xử lý theo lô và SIMD**. Cần phân biệt **tối ưu logic truy vấn** với **cách storage engine thực thi thực tế**: viết ít cột trong `SELECT` không tự bảo đảm đọc ít byte trên đĩa nếu hệ lưu dạng hàng; và viết điều kiện `WHERE` không tự bảo đảm nó được áp dụng trước mọi bước ở mức máy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải **projection**, **selection**, **aggregation**, **join**, **sort** và **limit** như những phép biến đổi dữ liệu có hợp đồng.
2. Chọn các trường thực sự cần cho **điều kiện lọc, phép tính, khóa nhóm và kết quả công bố**.
3. Giải thích **predicate pushdown**, **column pruning**, **late materialization** và **pipeline fusion** cùng các trường hợp chúng hữu ích.
4. Phân biệt **thay đổi thứ tự phép toán an toàn** với thay đổi làm sai `LEFT JOIN`, `LIMIT`, `HAVING`, window function, `NULL` hay side effects.
5. Xây một pipeline TypeScript có phiên bản materialize nhiều mảng và phiên bản duyệt một lượt, kiểm chứng kết quả tương đương.
6. Phân tích chi phí bằng **số hàng, selectivity, độ rộng hàng, số byte đọc, cardinality nhóm và peak memory** thay vì chỉ đếm dòng mã.
7. Hiểu vì sao AoS/SoA, row store/column store, indexes, partition pruning và batch execution làm thay đổi tác dụng của projection/filter.
8. Benchmark cả **I/O, CPU, allocations, memory peak, thời gian end-to-end và tính đúng**, không kết luận từ một microbenchmark thuận lợi.

## 2. Bài toán xuyên suốt: tổng doanh thu của đơn hàng đã thanh toán

Giả sử hệ có một bảng `orders` với hàng triệu đơn:

| Trường | Ý nghĩa | Có cần cho truy vấn minh họa? |
| --- | --- | --- |
| `order_id` | ID đơn hàng ổn định | Cần ở ranh giới validation/dedup; không cần cho phép SUM đã xác thực. |
| `tenant_id` | Phạm vi tổ chức được phép xem dữ liệu | **Cần** cho phân quyền và lọc theo tenant. |
| `customer_id` | ID khách hàng | **Cần** để nhóm và xuất kết quả. |
| `created_at` | Thời điểm tạo đơn | **Cần** cho điều kiện thời gian. |
| `status` | `paid / pending / cancelled` | **Cần** để chọn đơn đã thanh toán. |
| `amount_cents` | Số nguyên tiền theo đơn vị nhỏ nhất của đồng tiền quy định | **Cần** để tính tổng. |
| `memo` | Ghi chú văn bản có thể rất dài | **Không cần**. |
| `shipping_address` | Địa chỉ giao hàng | **Không cần**. |
| `metadata_json` | Metadata tùy biến | **Không cần**. |
| `document_blob` | Tệp hoặc nội dung đính kèm | **Không cần**. |

Yêu cầu nghiệp vụ của ví dụ:

> Trong một tenant xác định, lấy **5 khách hàng có tổng `amount_cents` lớn nhất** từ những đơn ở trạng thái `paid`, tạo từ ngày ngưỡng trở đi; xuất ID, số đơn và tổng tiền, sắp theo tổng tiền giảm dần, rồi theo ID tăng dần để phá hòa.

Để so sánh các thuật toán, ta xác định rõ:

- `status` là một tập giá trị đóng; chỉ `paid` được tính.
- `amount_cents` là số nguyên không âm trong miền cho phép, không phải số thực dùng để tính tiền.
- Mỗi đơn thuộc đúng một tenant, có ID đơn duy nhất trong phạm vi đã xác thực.
- Cột ngày lưu **instant** có quy tắc timezone; ngưỡng dùng so sánh chính xác.
- Tổng/đếm không được làm tràn kiểu số đã chọn.
- Kết quả có **thứ tự xác định** ngay cả khi hai khách hàng có cùng tổng.

Tối ưu mà làm thay đổi một trong các quy tắc này là **không tương đương**.

## 3. Mô hình các phép toán: chọn hàng, chọn cột rồi tổng hợp

Trong đại số quan hệ, có thể hình dung:

- **Selection** `σ`: giữ những hàng thỏa predicate.
- **Projection** `π`: giữ những thuộc tính cần thiết.
- **Grouping/Aggregation** `γ`: gom hàng theo khóa và tính tổng/đếm.
- **Sorting/Top-K**: sắp và chọn kết quả theo quy tắc thứ tự.

~~~text
Orders (N hàng, nhiều cột)
    |
    |  σ: tenant, status = paid, created_at >= since
    v
Eligible orders (R hàng)
    |
    |  π: customer_id, amount_cents
    v
Narrow rows (R hàng, ít cột)
    |
    |  γ: GROUP BY customer_id, SUM/COUNT
    v
Customer totals (U nhóm)
    |
    |  ORDER BY total DESC, id ASC + LIMIT 5
    v
Five results
~~~

`N` là số hàng đầu vào, `R` là số hàng qua lọc, `U` là số khóa khách hàng khác nhau sau lọc. Thường `R ≤ N` và `U ≤ R`. **Nhưng các tập trung gian không nhất thiết được tạo thành các mảng/bảng riêng trong một query engine tốt**; sơ đồ trên mô tả *logic*, chưa phải kế hoạch thực thi vật lý.

### Cú pháp SQL gần với ý nghĩa truy vấn

~~~sql
-- Minh họa theo phong cách PostgreSQL; $1 và $2 là
-- tham số được bind bởi driver, không ghép chuỗi từ input.
SELECT customer_id,
       COUNT(*) AS paid_order_count,
       SUM(amount_cents) AS total_cents
FROM orders
WHERE tenant_id = $1
  AND status = 'paid'
  AND created_at >= $2
GROUP BY customer_id
ORDER BY total_cents DESC, customer_id ASC
LIMIT 5;
~~~

Chú ý `SELECT` chỉ cần ba giá trị đầu ra; `GROUP BY` và `WHERE` cần thêm các trường phục vụ xử lý. “Chiếu trường” không có nghĩa bỏ `status`/`created_at` **trước khi** chúng được dùng để lọc.

## 4. Ba tầng cần phân biệt khi nói “lọc/chiếu sớm”

| Tầng | Việc có thể xảy ra | Tác động quan sát |
| --- | --- | --- |
| **Storage scan** | Chỉ đọc cột cần thiết, bỏ partition, tận dụng metadata hoặc index. | Có thể giảm byte từ disk/network tới engine. |
| **Query execution** | Lọc trước join/sort, chỉ tạo narrow tuples, dùng vectorized batch. | Có thể giảm rows/bytes đi qua operators. |
| **Application pipeline** | Đưa predicate vào vòng duyệt, không tạo `filter().map()` arrays, chỉ cấp phát accumulator. | Có thể giảm allocations, memory peak và GC. |

Ví dụ: ứng dụng có một mảng object đã nạp đầy đủ vào RAM. Chuyển từ `orders.map(o => o.memo)` sang `orders.map(o => o.amountCents)` **không thu hồi bộ nhớ của `memo` đang nằm trong các object nguồn**. Nhưng nếu storage engine cho phép chỉ đọc các cột cần thiết và không tải memo ngay từ đầu, có thể tránh phần dữ liệu đó trên đường truy cập.

**Kết luận:** tối ưu mạnh nhất thường nằm **càng gần nguồn dữ liệu càng tốt**, miễn không thay đổi kết quả và không phá bảo mật/validation.

## 5. Chiếu trường (projection): chỉ mang những giá trị cần thiết

Một triển khai đơn giản nhưng dễ lãng phí:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = $1
  AND status = 'paid'
  AND created_at >= $2;
~~~

Nếu caller sau đó chỉ dùng `customer_id` và `amount_cents` để tính tổng, câu truy vấn trên có thể truyền cả `memo`, `shipping_address` và metadata từ database sang ứng dụng không cần thiết.

Phiên bản rõ hơn:

~~~sql
SELECT customer_id, amount_cents
FROM orders
WHERE tenant_id = $1
  AND status = 'paid'
  AND created_at >= $2;
~~~

**Lợi ích có thể có:**

1. Ít dữ liệu hơn đi qua kết nối DB → ứng dụng.
2. Ít object/field phải decode/serialize ở tầng ứng dụng.
3. Có khả năng dùng covering/index-only access trong một số điều kiện.
4. Dễ xác định API thật sự phụ thuộc vào những trường nào.
5. Giảm rủi ro vô tình truyền trường nhạy cảm không cần thiết sang service khác.

**Giới hạn:** trên row-oriented storage, engine có thể phải đọc các page chứa toàn hàng để lấy vài cột; giảm network bytes không nhất thiết tỷ lệ thuận với giảm disk bytes. Với row có giá trị ngoại tuyến kiểu TOAST/LOB, việc không cần trường lớn đôi khi còn giúp tránh đọc dữ liệu ngoài hàng. Phải kiểm chứng bằng execution plan và I/O metrics.

### Chiếu đúng trường *ở đúng thời điểm*

Predicate cần `tenant_id`, `status` và `created_at`; aggregation cần `customer_id`, `amount_cents`. Khi hệ có thể giữ các trường predicate ở nguồn scan, rồi chỉ đưa `customer_id/amount_cents` của những hàng thỏa điều kiện sang bước sau, đây là **late materialization** của cột/row giá trị.

Không có nghĩa cứ chiếu càng sớm càng đúng. Nếu loại `tenant_id` khỏi một giá trị trước khi enforcement về tenant hoàn tất, ứng dụng có thể bỏ lỡ một bất biến phân quyền.

## 6. Lọc sớm: tránh làm việc nặng cho hàng không đạt

Giả sử chỉ 8% đơn thỏa điều kiện. Nếu trước tiên giải mã toàn bộ `metadata_json`, tạo object lớn hoặc tính một hàm chuyển đổi đắt cho 100% đơn rồi mới lọc, phần lớn công việc bị bỏ đi.

~~~text
Pipeline chưa tốt:
  N rows → decode mọi memo/metadata → tạo DTO đầy đủ
         → lọc còn R rows → project → SUM

Pipeline có cơ hội tối ưu:
  N rows → đọc predicate columns → lọc còn R rows
         → đọc/chuyển những cột cần của R rows → SUM
~~~

**Predicate pushdown** là đưa phép lọc xuống gần nguồn dữ liệu để giảm số hàng đi qua những bước tiếp theo, khi phép biến đổi vẫn giữ đúng ngữ nghĩa.

### Không phải lọc càng nhiều điều kiện ở đầu càng luôn nhanh

Một predicate đơn giản như `status = 'paid'` có thể rẻ, còn predicate cần parse JSON hoặc gọi hàm tính toán có thể đắt. Nếu hai điều kiện **thuần, độc lập và an toàn về lỗi**, trình thực thi có thể xem xét thứ tự phù hợp. Nhưng không có quy tắc “đặt điều kiện có selectivity thấp nhất lên trước trong câu SQL là bảo đảm chạy trước”; optimizer có quyền tổ chức kế hoạch.

Với dữ liệu có phân bố thay đổi, **độ chọn lọc (selectivity)** của các predicate cũng thay đổi. Cần số liệu thực và plan khi quyết định index, partition hay chiến lược đọc.

## 7. Mô hình chi phí bằng byte và số hàng

Giả sử:

- `N = 5.000.000` đơn.
- `b_p = 16` byte/hàng là payload của những cột cần đọc để quyết định lọc trong một mô hình đơn giản.
- `b_e = 300` byte/hàng là payload bổ sung chỉ cần cho phần tử qua lọc.
- `s = 0.08` là tỷ lệ đi qua lọc (8%).

Nếu một pipeline materialize toàn bộ cả hai nhóm trường cho mọi hàng, payload được đưa qua một bước có thể khoảng:

\[
B_{\text{eager}} = N(b_p+b_e)
=5{,}000{,}000(16+300)
=1{,}580{,}000{,}000\ \text{byte}.
\]

Nếu có thể chỉ đưa trường bổ sung cho những hàng qua lọc:

\[
B_{\text{late}} \approx Nb_p+(sN)b_e
=80{,}000{,}000+120{,}000{,}000
=200{,}000{,}000\ \text{byte}.
\]

Mô hình minh họa cho thấy khả năng giảm từ khoảng **1,58 GB xuống 200 MB payload được xử lý**. **Đây không phải số đo I/O của PostgreSQL hay CPU thực:** vẫn phải tính page reads, index access, decoding, cache lines, compression, object overhead, vector buffers và những cột bổ sung thật sự cần. Trên row store, việc scan vẫn có thể chạm các page chứa nhiều trường khác.

### Bốn đại lượng cần đo riêng

| Đại lượng | Câu hỏi |
| --- | --- |
| `Rows examined` | Phải xét predicate trên bao nhiêu hàng? |
| `Rows emitted` | Bao nhiêu hàng tiếp tục qua operator? |
| `Bytes read/transferred` | Thực tế đọc/chuyển bao nhiêu byte ở từng tầng? |
| `Peak materialized bytes` | Bao nhiêu dữ liệu trung gian cùng còn sống? |

Hai thuật toán đều `O(N)` thời gian duyệt nhưng có thể khác nhau rất lớn về **chi phí hằng số, byte traffic và allocation rate**.

## 8. “Lọc sớm” phải tôn trọng thứ tự phép biến đổi

Một số phép toán **giao hoán** trong điều kiện nhất định; những phép khác **không thể hoán đổi tùy ý**.

| Thay đổi đề xuất | Có thể an toàn khi nào? | Rủi ro |
| --- | --- | --- |
| Lọc hàng trước khi chiếu trường không dùng | Predicate vẫn có đủ cột, không thay nghĩa/side effect. | Xóa cột cần cho validation hoặc điều kiện. |
| Chiếu trước phép gộp | Giữ khóa nhóm, cột aggregate và điều kiện cần thiết. | Mất khóa hoặc giá trị cần tính. |
| Lọc trước `INNER JOIN` | Predicate chỉ phụ thuộc vào một phía và di chuyển không đổi semantics. | Predicate phụ thuộc cả hai phía không thể áp một phía. |
| Lọc trước `LEFT JOIN` | Phải xét đúng `ON`, `WHERE` và unmatched rows. | Dễ biến outer join thành inner-like result. |
| Lọc trước `GROUP BY` | Điều kiện áp trên từng hàng đầu vào. | Điều kiện trên `SUM/COUNT` thuộc `HAVING`, không thể tùy ý dời. |
| `LIMIT` trước `WHERE` | Hầu như không tương đương trừ điều kiện đặc biệt được chứng minh. | Làm thiếu kết quả phù hợp. |
| `LIMIT` trước `ORDER BY` | Không tương đương với Top-K toàn cục. | Chọn nhầm K phần tử. |
| Lọc trước window function | Chỉ khi không thay tập hàng trong window/partition cần tính. | Thay `ROW_NUMBER` hoặc tổng cửa sổ. |
| Lọc dựa trên volatile function | Không tự ý thay thứ tự/số lần gọi. | Side effect, random, lỗi và giá trị không xác định. |

Một optimizer có thể áp dụng các phép biến đổi phức tạp có chứng minh riêng. Trong mã ứng dụng, **đừng tự “đẩy predicate xuống” chỉ vì muốn nhanh** khi chưa chỉ ra sự tương đương về kết quả.

## 9. SQL: `WHERE` khác `HAVING`

**`WHERE`** lọc các hàng đầu vào **trước nhóm**, còn **`HAVING`** áp điều kiện trên các nhóm sau aggregation.

~~~sql
-- Đúng: chỉ tính tổng đơn đã thanh toán.
SELECT customer_id, SUM(amount_cents) AS total_cents
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
HAVING SUM(amount_cents) >= 100000;
~~~

Sai lầm thường gặp:

~~~sql
-- KHÔNG tương đương với HAVING SUM(...) >= 100000.
SELECT customer_id, SUM(amount_cents)
FROM orders
WHERE status = 'paid' AND amount_cents >= 100000
GROUP BY customer_id;
~~~

Khách hàng có 20 đơn mỗi đơn 6.000 cent cần đạt tổng 120.000 cent. Lọc `amount_cents >= 100000` **trước tổng hợp** sẽ loại cả 20 đơn và làm mất nhóm hợp lệ.

### Pushdown an toàn cho điều kiện trên khóa nhóm

Nếu truy vấn chỉ cần `customer_id = 7` và customer ID là khóa grouping, điều kiện `WHERE customer_id = 7` có thể thường được áp trước `GROUP BY` mà vẫn giữ cùng tổng cho nhóm đó. Nhưng **điều kiện trên `SUM`, `COUNT` hoặc phân vị không phải predicate hàng riêng lẻ**.

**Bài học:** predicate có đối tượng là **hàng** hay **nhóm kết quả**? Chọn ranh giới áp dụng đúng loại.

## 10. `LEFT JOIN`: không được biến mất các hàng không khớp

Giả sử muốn liệt kê **mọi khách hàng**, kèm đơn đã thanh toán nếu có. Hai biểu thức SQL sau **không tương đương**:

~~~sql
-- A: giữ mọi khách hàng kể cả không có đơn paid.
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'paid';
~~~

~~~sql
-- B: WHERE loại các hàng không có o;
-- khách hàng không có paid order không còn xuất hiện.
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'paid';
~~~

Với khách hàng không có đơn thỏa:

- Câu A trả về hàng với `o.order_id = NULL`.
- Câu B kiểm tra `NULL = 'paid'` cho kết quả **UNKNOWN**, và `WHERE` không giữ hàng đó.

Nếu muốn lọc sớm bảng bên phải nhưng vẫn giữ semantics của A, một dạng tương đương là:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN (
  SELECT order_id, customer_id
  FROM orders
  WHERE status = 'paid'
) AS o
  ON o.customer_id = c.customer_id;
~~~

Hệ thống có thể inline subquery và chọn plan riêng; cú pháp không buộc materialize bảng tạm. Trong hệ nhiều tenant, điều kiện tenant phải được **ràng buộc ở cả nguồn cần bảo vệ và phép nối** theo chính sách truy cập, không chỉ minh họa status như trên.

### Phép nối many-to-many có thể làm dữ liệu phình lên

Giả sử mỗi đơn có 10 dòng `order_items`. Join `orders` với `order_items` rồi mới tính `SUM(orders.amount_cents)` có thể **đếm tiền của một đơn 10 lần** nếu không xử lý đúng cardinality.

Trước khi tối ưu:

1. Xác định một hàng kết quả của join đại diện cho cái gì.
2. Kiểm tra ràng buộc khóa và cardinality 1:1, 1:N hoặc N:M.
3. Chọn aggregate trước join hay sau join theo semantics được chứng minh.
4. Đo số rows thực sự phát sinh sau join.

**Giảm dữ liệu trung gian không thể làm bằng cách đơn giản bỏ hàng trùng** nếu dữ liệu trùng có ý nghĩa nghiệp vụ.

## 11. `LIMIT`, `ORDER BY` và Top-K

Giả sử cần **5 đơn mới nhất đã thanh toán**:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE status = 'paid'
ORDER BY created_at DESC, order_id ASC
LIMIT 5;
~~~

Nếu lấy 5 đơn mới nhất bất kể trạng thái trước, rồi mới loại những đơn chưa thanh toán, kết quả có thể chỉ còn 2–3 hàng và **bỏ sót những đơn paid khác**. Không được chuyển `LIMIT` lên trước `WHERE` tùy ý.

Tương tự, để chọn 5 đơn có giá trị lớn nhất, không thể **`LIMIT 5` trước khi `ORDER BY amount_cents DESC`**.

### Top-K không nhất thiết cần sort toàn bộ

Nếu chỉ cần K mục tốt nhất trong N mục và đã định nghĩa một thứ tự toàn phần (có tie-break), ta có thể duy trì một **heap giới hạn K phần tử** thay vì tạo mảng N phần tử rồi sort tất cả.

- Sort đầy đủ thường cần `O(N log N)` thời gian so sánh.
- Duy trì heap K có thể cần `O(N log K)` và `O(K)` bộ nhớ ứng viên, không tính input.
- Nếu cần xuất toàn bộ tập theo thứ tự, Top-K **không thay thế** sort đầy đủ.
- Nếu cần tổng hợp theo khách hàng trước Top-K, vẫn phải tính đủ tổng của **tất cả nhóm** hoặc dùng một chiến lược chuyên biệt được chứng minh.

Một số query engine có toán tử **Top-N sort** hoặc dùng index đúng thứ tự; phải đọc physical plan để biết thuật toán được chọn.

## 12. `NULL` và logic ba giá trị

Trong SQL, `WHERE` không chỉ có TRUE/FALSE. Phép so sánh với `NULL` thường cho **UNKNOWN**, và chỉ hàng có predicate **TRUE** được giữ:

~~~sql
-- Đúng: lọc NULL có chủ đích.
SELECT order_id
FROM orders
WHERE shipped_at IS NULL;
~~~

~~~sql
-- Không đúng cho mục đích tìm NULL.
SELECT order_id
FROM orders
WHERE shipped_at = NULL;
~~~

Khi đẩy bộ lọc vào code JavaScript/TypeScript, đừng mặc định rằng `undefined`, `null`, chuỗi rỗng, số 0 và UNKNOWN của SQL có cùng nghĩa. Một predicate ở SQL có thể không tương đương một biểu thức JS kiểu `if (value)`.

Nếu dữ liệu có `missing/null/default` khác nhau theo hợp đồng, adapter cần giữ sự phân biệt đó. **Tối ưu không được biến một giá trị chưa biết thành FALSE hoặc 0 khi nghiệp vụ yêu cầu xử lý khác.**

## 13. Giảm mảng trung gian bằng pipeline fusion

Giả sử dữ liệu đã nằm trong một mảng object:

~~~typescript
const filtered = orders.filter(isEligible);
const projected = filtered.map(toNarrowRow);
const grouped = aggregate(projected);
const ranked = rank(grouped);
~~~

Code này diễn đạt logic rõ, nhưng có thể tạo:

- Mảng `filtered` giữ tham chiếu tới mọi hàng đủ điều kiện.
- Mảng `projected` gồm nhiều object mới.
- `Map` tổng hợp và mảng kết quả để sort.

Một vòng duyệt có thể gộp ba bước đầu:

~~~text
for mỗi row:
    nếu không đạt predicate: tiếp tục
    đọc customerId và amountCents
    cập nhật accumulator của customerId
sau cùng:
    sort/Top-K các nhóm
~~~

**Giữ cùng phép toán, giảm số cấu trúc trung gian.** Điều này có thể giảm allocations và peak memory, nhưng không bảo đảm luôn nhanh: engine/JIT có thể tối ưu `filter/map` rất tốt, còn một vòng lặp thủ công có thể khó bảo trì hoặc kém vectorization.

Tư duy DOP không bắt buộc mọi code phải viết thành một vòng `for`. Mục tiêu là **nhìn thấy dữ liệu nào được tạo ra, vì sao và sống bao lâu**, rồi tối ưu phần tốn kém đã được đo.

## 14. TypeScript: xây hợp đồng đầu vào để so sánh công bằng

Các đoạn mã TypeScript ở mục 14–18 có thể ghép vào **một file** theo thứ tự. Chúng minh họa cùng một phép truy vấn trên mảng đã được load vào RAM. Kết quả của chúng **không tự chứng minh** PostgreSQL đọc ít disk I/O; tối ưu tại tầng lưu trữ là bước khác.

~~~typescript
type OrderStatus = "paid" | "pending" | "cancelled";

type Order = Readonly<{
  orderId: string;
  customerId: string;
  status: OrderStatus;
  createdAtMs: number;   // Epoch milliseconds; UTC instant.
  amountCents: number;   // Nonnegative safe integer.
  memo: string;          // Trường lạnh, không dùng cho query.
  metadata: Readonly<{ source: string }>;
}>;

type CustomerSummary = Readonly<{
  customerId: string;
  paidOrderCount: number;
  totalCents: number;
}>;

const SINCE = Date.parse("2026-01-01T00:00:00.000Z");
const TOP_K = 5;

// Hợp đồng của ví dụ: dữ liệu mảng thuộc một tenant đã
// được xác thực ở lớp truy cập nguồn; query không nhận tenant
// từ một mảng trộn nhiều tenant.
~~~

### Kiểm tra dữ liệu đầu vào một lần ở ranh giới

~~~typescript
function validateOrders(orders: readonly Order[]): void {
  const ids = new Set<string>();
  for (const o of orders) {
    if (typeof o.orderId !== "string" ||
        o.orderId.length === 0 || ids.has(o.orderId) ||
        typeof o.customerId !== "string" ||
        o.customerId.length === 0 ||
        (o.status !== "paid" &&
         o.status !== "pending" &&
         o.status !== "cancelled") ||
        !Number.isSafeInteger(o.createdAtMs) ||
        !Number.isSafeInteger(o.amountCents) ||
        o.amountCents < 0 ||
        typeof o.memo !== "string" ||
        typeof o.metadata?.source !== "string") {
      throw new Error("Order không hợp lệ hoặc trùng ID");
    }
    ids.add(o.orderId);
  }
}

function validateQuery(sinceMs: number, topK: number): void {
  if (!Number.isSafeInteger(sinceMs) ||
      !Number.isSafeInteger(topK) || topK < 0) {
    throw new Error("Tham số query không hợp lệ");
  }
}
~~~

Kiểm tra tính duy nhất bằng `Set` cần **O(N) bộ nhớ** ngoài input trong ví dụ. Với workload lớn, ràng buộc duy nhất có thể được bảo đảm ở database/ingestion layer và được chứng minh bằng invariant/transaction; không nên bỏ validation rồi tuyên bố pipeline cuối dùng O(1) bộ nhớ. Phần benchmark có thể **validate một lần trước khi đo cả hai kernel** để không trộn chi phí ranh giới với chi phí thuật toán.

**Lưu ý bảo mật:** Ví dụ giả định mảng `orders` chỉ chứa dữ liệu của một tenant đã được phân quyền. Ở tầng database/mạng thực, phải bind `tenant_id` và enforce quyền truy cập; không được dựa vào một chú thích trong code để bảo đảm isolation.

## 15. TypeScript: công cụ tổng hợp và sắp xếp

Để so sánh hai pipeline công bằng, cả hai dùng **cùng phép cập nhật accumulator** và **cùng quy tắc sắp kết quả**.

~~~typescript
type MutableTotals = {
  customerId: string;
  paidOrderCount: number;
  totalCents: number;
};

function accumulate(
  totals: Map<string, MutableTotals>,
  customerId: string,
  amountCents: number
): void {
  const current = totals.get(customerId);
  if (current === undefined) {
    totals.set(customerId, {
      customerId,
      paidOrderCount: 1,
      totalCents: amountCents
    });
    return;
  }

  const nextCount = current.paidOrderCount + 1;
  const nextTotal = current.totalCents + amountCents;
  if (!Number.isSafeInteger(nextCount) ||
      !Number.isSafeInteger(nextTotal)) {
    throw new Error("Tổng hoặc bộ đếm vượt miền số an toàn");
  }
  // Mutable accumulator chỉ do chính hàm query sở hữu.
  current.paidOrderCount = nextCount;
  current.totalCents = nextTotal;
}

function compareIds(a: string, b: string): number {
  // Quy tắc xác định theo thứ tự code units JS.
  return a < b ? -1 : a > b ? 1 : 0;
}

function finishTopK(
  totals: ReadonlyMap<string, MutableTotals>,
  topK: number
): readonly CustomerSummary[] {
  const rows: CustomerSummary[] = [...totals.values()]
    .map(v => ({
      customerId: v.customerId,
      paidOrderCount: v.paidOrderCount,
      totalCents: v.totalCents
    }));

  rows.sort((a, b) =>
    a.totalCents > b.totalCents ? -1 :
    a.totalCents < b.totalCents ? 1 :
    compareIds(a.customerId, b.customerId)
  );
  return rows.slice(0, topK);
}
~~~

`MutableTotals` là một cấu trúc **nội bộ có owner duy nhất**. Output `CustomerSummary` được tạo thành các object mới, tránh việc caller thay đổi accumulator khi query vẫn đang thực hiện. Điều đó là một ví dụ về **mutation được giới hạn phạm vi**, không phải cấm mọi mutation.

### Quy tắc số tiền

Đơn vị `amountCents` được chọn để tránh tính tiền bằng floating-point nhị phân. Nhưng JavaScript `number` chỉ chính xác cho số nguyên trong miền safe-integer; vì vậy ví dụ kiểm tra sau mỗi phép cộng.

Trong database, `SUM(bigint)`, numeric/decimal và quy tắc overflow phụ thuộc engine. Với tiền hoặc tổng cực lớn, cần kiểu số và bộ chuyển đổi có hợp đồng phù hợp; không ép thành `float32` để tăng tốc.

## 16. Phiên bản dễ hiểu nhưng materialize nhiều cấu trúc

~~~typescript
function queryMaterialized(
  orders: readonly Order[],
  sinceMs: number,
  topK: number
): readonly CustomerSummary[] {
  validateQuery(sinceMs, topK);

  const filtered = orders.filter(o =>
    o.status === "paid" && o.createdAtMs >= sinceMs
  );

  const projected = filtered.map(o => ({
    customerId: o.customerId,
    amountCents: o.amountCents
  }));

  const totals = new Map<string, MutableTotals>();
  for (const p of projected) {
    accumulate(totals, p.customerId, p.amountCents);
  }
  return finishTopK(totals, topK);
}
~~~

Phiên bản này vẫn **đúng và có ưu điểm dễ đọc**. Ta không nên gọi nó là sai chỉ vì có `filter` và `map`. Điểm quan trọng là có thể đếm được phần bộ nhớ trung gian:

- `filtered` có `R` tham chiếu tới object nguồn.
- `projected` có `R` object narrow mới.
- `totals` có tối đa `U` accumulator.
- `finishTopK` tạo mảng `U` bản ghi để sort và mảng output tối đa K.

Nếu dữ liệu nằm trong một mảng đã load, **input vẫn chiếm O(N)**. Bộ nhớ trung gian riêng của phiên bản này có thể là `O(R+U)`, không tính input và quá trình validation.

## 17. Phiên bản kết hợp lọc, chiếu và tổng hợp trong một lượt

~~~typescript
function queryFused(
  orders: readonly Order[],
  sinceMs: number,
  topK: number
): readonly CustomerSummary[] {
  validateQuery(sinceMs, topK);

  const totals = new Map<string, MutableTotals>();
  for (const o of orders) {
    if (o.status !== "paid") continue;
    if (o.createdAtMs < sinceMs) continue;

    // Không tạo filtered[] hoặc projected[].
    accumulate(totals, o.customerId, o.amountCents);
  }
  return finishTopK(totals, topK);
}
~~~

Đây là **filter + projection + aggregation fusion** trong một lần duyệt. Không tạo array của toàn bộ những đơn đủ điều kiện; chỉ giữ **Map theo customer ID** và mảng kết quả theo số nhóm.

### Độ phức tạp cần diễn giải đúng

Gọi `N` là số đơn, `R` là số đơn qua lọc, `U` là số khách hàng khác nhau qua lọc:

| Thuộc tính | Materialized | Fused |
| --- | --- | --- |
| Duyệt input | `O(N)` | `O(N)` |
| Cập nhật nhóm | `O(R)` kỳ vọng với Map phù hợp | `O(R)` kỳ vọng |
| Sort nhóm | `O(U log U)` | `O(U log U)` |
| Trung gian sau input | `O(R + U)` | `O(U)` |
| Dữ liệu nguồn đã nằm trong RAM | Vẫn `O(N)` | Vẫn `O(N)` |
| Chi phí validation ID riêng | `O(N)` Set nếu chạy ở đây | Tương tự; nên tính riêng |

**O(U) không phải luôn ít:** nếu mỗi đơn thuộc một khách hàng khác nhau, `U ≈ R`. Khi đó map aggregate có thể gần bằng kích thước số hàng đủ điều kiện; có thể cần aggregation theo partition, spill-to-disk hoặc chia nhóm theo một key space nhỏ hơn **nếu hợp đồng cho phép**.

Tối ưu này giảm **mảng trung gian**, không tự làm biến mất bộ nhớ của `memo` trong object nguồn. Muốn giảm memory của input, thay đổi **cách đọc dữ liệu từ storage** hoặc stream theo batch.

## 18. Kiểm thử tương đương và ví dụ có kết quả cụ thể

~~~typescript
const d = (date: string) => Date.parse(date + "T00:00:00.000Z");

const sample: readonly Order[] = [
  { orderId: "o1", customerId: "A", status: "paid",
    createdAtMs: d("2026-11-25"), amountCents: 1200,
    memo: "Ghi chú dài không phục vụ truy vấn",
    metadata: { source: "web" } },
  { orderId: "o2", customerId: "B", status: "paid",
    createdAtMs: d("2026-11-26"), amountCents: 600,
    memo: "", metadata: { source: "mobile" } },
  { orderId: "o3", customerId: "A", status: "pending",
    createdAtMs: d("2026-12-01"), amountCents: 5000,
    memo: "", metadata: { source: "web" } },
  { orderId: "o4", customerId: "A", status: "paid",
    createdAtMs: d("2026-12-02"), amountCents: 300,
    memo: "", metadata: { source: "web" } },
  { orderId: "o5", customerId: "C", status: "cancelled",
    createdAtMs: d("2026-12-02"), amountCents: 9000,
    memo: "", metadata: { source: "web" } },
  { orderId: "o6", customerId: "B", status: "paid",
    createdAtMs: d("2025-12-20"), amountCents: 8000,
    memo: "", metadata: { source: "store" } },
  { orderId: "o7", customerId: "C", status: "paid",
    createdAtMs: d("2026-12-03"), amountCents: 2300,
    memo: "", metadata: { source: "web" } }
];

function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

validateOrders(sample); // Kiểm tra trước khi chạy query.
const a = queryMaterialized(sample, SINCE, TOP_K);
const b = queryFused(sample, SINCE, TOP_K);

assert(JSON.stringify(a) === JSON.stringify(b),
       "Hai query phải cho kết quả tương đương");
assert(JSON.stringify(b.map(x => [x.customerId, x.totalCents]))
       === JSON.stringify([["C", 2300], ["A", 1500], ["B", 600]]),
       "Kết quả tổng hợp không khớp");

console.log(b);
// C: 1 đơn, 2300; A: 2 đơn, 1500; B: 1 đơn, 600.
~~~

Không nên lấy thứ tự hoàn thành các thread hoặc thứ tự nội bộ của `Map` làm quy tắc sắp top khách hàng. Cả hai hàm dùng một **comparator có tie-break bằng customer ID**, nên kết quả đầu ra có thứ tự xác định.

### Biên kiểm thử quan trọng

- Mảng rỗng, tất cả đơn `pending` hoặc tất cả đơn trước ngưỡng.
- Chỉ một khách hàng; rất nhiều khách hàng; `topK=0` và `topK > U`.
- Hai khách hàng cùng tổng tiền; phải phá hòa đúng theo ID.
- Ngưỡng đúng bằng `createdAtMs` (vì điều kiện `>=`).
- Tổng cộng vượt `Number.MAX_SAFE_INTEGER`; cả hai phải báo lỗi.
- ID đơn trùng, thời gian không hợp lệ, `amountCents` âm; validation phải từ chối ở ranh giới.
- Nhiều tenant: không dùng hàm minh họa này nếu nguồn đã trộn tenant mà không có khóa tenant/điều kiện quyền truy cập.

## 19. Bước tiếp theo: đọc theo luồng thay vì giữ toàn bộ nguồn

`queryFused` giảm intermediate arrays nhưng vẫn yêu cầu `orders` đã nằm trong RAM. Với input từ file/DB/network, có thể thay bằng **`AsyncIterable` đã được validate** hoặc một cursor có backpressure.

~~~typescript
async function queryStream(
  source: AsyncIterable<Order>,
  sinceMs: number,
  topK: number
): Promise<readonly CustomerSummary[]> {
  validateQuery(sinceMs, topK);
  const totals = new Map<string, MutableTotals>();

  for await (const o of source) {
    // Tiền đề: source đã kiểm tra schema, tenant và ID.
    if (o.status !== "paid" || o.createdAtMs < sinceMs) {
      continue;
    }
    accumulate(totals, o.customerId, o.amountCents);
  }
  return finishTopK(totals, topK);
}
~~~

Mô hình bộ nhớ phụ sau nguồn trở thành **O(U + bộ đệm của cursor/decoder)**. Không có nghĩa streaming luôn O(1):

- `totals` vẫn có thể chứa hàng triệu customer ID.
- Driver DB có thể **buffer tất cả rows trước khi cung cấp iterator** nếu không dùng streaming cursor thật.
- Một loader có thể đã giải mã `memo/metadata` trước khi yield từng Order.
- Dữ liệu không hợp lệ có thể bị phát hiện sau khi đã aggregate một phần; cần chính sách **commit/rollback**, không công bố kết quả nửa chừng.
- Cần backpressure cả ở đầu ra nếu kết quả được phát dần và bên nhận chậm.

**Lưu ý về validation:** `queryStream` không kiểm tra trùng `orderId`. Trong hệ thực, điều kiện duy nhất phải được đảm bảo bởi nguồn có thẩm quyền hoặc một bước dedup có ngân sách và cách xử lý duplicate rõ. Nếu phải nhớ mọi ID đã thấy trong một stream không giới hạn, bộ nhớ đó vẫn là **O(N)** hoặc cần external index.

## 20. SoA và columnar: chỉ tải cột khi thực sự cần

Với layout AoS:

~~~text
[
  {customerId, status, createdAt, amountCents, memo, metadata},
  {customerId, status, createdAt, amountCents, memo, metadata},
  ...
]
~~~

Với layout SoA:

~~~text
customerId[]     = ["A", "B", "A", ...]
statusCode[]     = [ 1,   0,   1,  ...]
createdAtMs[]    = [...]
amountCents[]    = [...]
memo[]           = [...]
metadata[]       = [...]
~~~

Nếu chỉ cần điều kiện status/date rồi tổng theo customer, một hệ columnar có thể:

1. Đọc `statusCode[]` và `createdAtMs[]` để chọn hàng.
2. Chỉ tải `customerId[]`, `amountCents[]` cho hàng đạt điều kiện, nếu engine có cơ chế late materialization.
3. Không đọc `memo[]` hoặc `metadata[]` cho truy vấn này.

Trong RAM, các cột primitive liên tiếp cũng thuận lợi cho các vòng lặp số học/batch. Nhưng **SoA không tự bảo đảm SIMD**, và việc kiểm tra row ở hai cột riêng vẫn có chi phí truy cập.

### Một ví dụ TypeScript theo cột

~~~typescript
type OrderColumns = Readonly<{
  customerIds: readonly string[];
  statusCodes: Uint8Array;      // 1 = paid
  createdAtMs: Float64Array;
  amountCents: Float64Array;    // Safe integers theo hợp đồng
}>;

function queryColumnar(
  columns: OrderColumns,
  sinceMs: number,
  topK: number
): readonly CustomerSummary[] {
  validateQuery(sinceMs, topK);
  const n = columns.customerIds.length;
  if (columns.statusCodes.length !== n ||
      columns.createdAtMs.length !== n ||
      columns.amountCents.length !== n) {
    throw new Error("Các cột không cùng số hàng");
  }

  const totals = new Map<string, MutableTotals>();
  for (let i = 0; i < n; i++) {
    if (columns.statusCodes[i] !== 1) continue;
    if (columns.createdAtMs[i] < sinceMs) continue;
    accumulate(
      totals, columns.customerIds[i], columns.amountCents[i]
    );
  }
  return finishTopK(totals, topK);
}
~~~

**Tiền đề:** decoder đã kiểm tra `customerIds`, tập mã trạng thái, `createdAtMs` và `amountCents` là giá trị hợp lệ; không dùng trực tiếp buffer từ nguồn không tin cậy. Mã trạng thái là **internal encoding**, không nên tự coi `1` là schema công khai bất biến nếu chưa quy định.

Nếu `statusCodes` có nhiều giá trị không hợp lệ, vòng lặp có thể bỏ qua chúng như không phải `paid`; vì vậy **validation phải chặn mã lạ ở ranh giới nạp dữ liệu** nếu hợp đồng yêu cầu từ chối. Việc lọc nhanh không thay thế kiểm tra hợp đồng.

## 21. Selection vector, bitmap và xử lý batch

Thay vì tạo một object mới cho mỗi hàng qua lọc, một query engine có thể giữ **danh sách chỉ mục được chọn (selection vector)** hoặc **bitmap**.

~~~text
statusCodes: [1, 0, 1, 2, 1, 0, 1]
predicate:   [T, F, T, F, T, F, T]
indices:     [0, 2, 4, 6]
~~~

Sau đó các operator tiếp theo xử lý chỉ những hàng được chọn. Với dữ liệu cột, đây là cách giữ **row identity** mà chưa tạo narrow objects.

| Biểu diễn | Lợi ích | Chi phí |
| --- | --- | --- |
| Mảng chỉ mục `uint32` | Duyệt đúng hàng đạt predicate; thuận lợi khi chọn ít. | Tối đa khoảng 4 byte/chỉ mục, cộng buffer/capacity. |
| Bitmap | Có/không theo một bit; có thể kết hợp mask. | Khi chọn ít hàng, vẫn phải kiểm tra/lấy vị trí bit; bitmap không tự cung cấp dữ liệu kết quả. |
| Dải `[begin,end)` | Tốt khi hàng đã nhóm hoặc predicate chọn vùng liên tiếp. | Không diễn đạt hàng chọn rời rạc chỉ với một dải. |
| Batch vectorized | Giảm overhead gọi operator mỗi hàng, có thể tận dụng SIMD. | Có tail, selection mask và chi phí dựng batch. |

### Cẩn thận với một `subarray` rất nhỏ

Nếu tạo `Uint32Array(N)` rồi trả `selection.subarray(0, count)` với `count` nhỏ, view trả về **vẫn chia sẻ backing buffer N phần tử**. Giữ view nhỏ có thể giữ sống một mảng lớn. Thay vào đó có thể:

- Tạo selection vector có kích thước phù hợp nếu cần giữ dài hạn.
- Dùng một **buffer batch cố định** và xử lý ngay khi đầy.
- Hoặc chỉ ghi kết quả aggregate tại chỗ khi không cần lưu selection.

Một lựa chọn không tốt về **lifetime của buffer** có thể làm peak memory cao dù thuật toán có ít phần tử hợp lệ.

## 22. Một selection buffer kích thước cố định

Minh họa duyệt theo batch, lọc rẻ trước rồi đọc các giá trị dùng để tổng hợp:

~~~typescript
function queryColumnarBatched(
  columns: OrderColumns,
  sinceMs: number,
  topK: number
): readonly CustomerSummary[] {
  validateQuery(sinceMs, topK);
  const n = columns.customerIds.length;
  if (columns.statusCodes.length !== n ||
      columns.createdAtMs.length !== n ||
      columns.amountCents.length !== n) {
    throw new Error("Các cột không đồng bộ");
  }

  const BATCH = 4096;
  const indices = new Uint32Array(BATCH);
  const totals = new Map<string, MutableTotals>();

  for (let base = 0; base < n; base += BATCH) {
    const end = Math.min(n, base + BATCH);
    let selected = 0;

    for (let i = base; i < end; i++) {
      if (columns.statusCodes[i] === 1 &&
          columns.createdAtMs[i] >= sinceMs) {
        indices[selected++] = i;
      }
    }

    // Chỉ dùng các chỉ mục trong batch hiện tại.
    for (let j = 0; j < selected; j++) {
      const i = indices[j];
      accumulate(
        totals, columns.customerIds[i], columns.amountCents[i]
      );
    }
  }
  return finishTopK(totals, topK);
}
~~~

Ở đây buffer `indices` chỉ có 4096 phần tử (16.384 byte payload) và được dùng lại. **Đầu vào vẫn là các cột đã có sẵn**; ta không tự tạo ra I/O pushdown bằng cách dùng buffer này. Sắp xếp hai vòng lọc/tổng hợp có thể phù hợp với pipeline vectorized, nhưng cũng có thể **chậm hơn vòng `queryColumnar` trực tiếp** khi selectivity thấp hoặc dữ liệu nhỏ.

**Đặc biệt:** nếu `n` có thể lớn hơn giới hạn chỉ mục `uint32` thì biểu diễn selection index phải được chọn lại. Với JavaScript TypedArray, chỉ mục mảng và cách cấp phát cũng bị giới hạn thực tế của runtime và tài nguyên.

## 23. Filter pushdown trong database và file columnar

Storage engine có thể giảm dữ liệu đọc bằng những kỹ thuật khác nhau:

| Kỹ thuật | Dữ liệu được bỏ qua | Điều kiện/giới hạn |
| --- | --- | --- |
| **Index scan** | Không phải quét mọi row theo cùng cách. | Có index phù hợp, độ chọn lọc và chi phí random I/O hợp lý. |
| **Partition pruning** | Không đọc partition chắc chắn không thỏa predicate. | Có điều kiện tương thích partition key và khả năng suy luận của planner. |
| **Column pruning** | Tránh đọc các cột không cần trong column store. | Định dạng/engine thực sự lưu và truy cập cột riêng. |
| **Row group / file statistics** | Bỏ những block có min/max/bloom filter không thể khớp. | Metadata tin cậy và đủ phân biệt; thống kê thô có thể không giúp. |
| **Late materialization** | Chỉ đọc trường nặng cho row đã qua lọc. | Engine hỗ trợ tải muộn và mapping row ổn định. |
| **Covering/index-only access** | Có thể lấy các cột cần từ index mà tránh truy cập heap/page dữ liệu. | Index chứa đủ trường và điều kiện visibility/engine được đáp ứng. |

**Không đẩy predicate xuống được chỉ vì đã viết `WHERE`.** Ví dụ một hàm bọc trên cột partition, phép cast phức tạp hoặc điều kiện không sargable có thể cản việc dùng index/pruning. Khả năng tối ưu phụ thuộc DBMS, kiểu dữ liệu và thống kê.

### Ví dụ partition theo thời gian

Nếu bảng được partition theo `created_at` theo tháng, điều kiện:

~~~sql
WHERE created_at >= TIMESTAMPTZ '2026-11-01T00:00:00Z'
  AND created_at <  TIMESTAMPTZ '2026-12-01T00:00:00Z'
~~~

có khả năng giúp bỏ các partition tháng khác. Nhưng lọc bằng `EXTRACT(MONTH FROM created_at) = 11` có thể làm planner khó suy luận một dải liên tiếp đúng năm/timezone, và còn thay đổi ý nghĩa khi có nhiều năm dữ liệu.

**Không nên suy ra pruning chắc chắn xảy ra**: xem `EXPLAIN` hoặc plan thực tế.

## 24. Index, covering index và chọn đúng truy vấn

Một index chỉ hữu ích khi nó giúp **giảm công việc tổng**; index cũng chiếm RAM/disk và làm chậm một phần cập nhật.

Ví dụ trong PostgreSQL:

~~~sql
-- Ý tưởng: lọc tenant và trạng thái, rồi quét theo ngày.
CREATE INDEX idx_orders_tenant_status_date
ON orders (tenant_id, status, created_at);
~~~

Đối với một workload đã biết chỉ cần đơn paid, có thể cân nhắc:

~~~sql
-- PostgreSQL-specific: partial index và INCLUDE.
CREATE INDEX idx_orders_paid_date_covering
ON orders (tenant_id, created_at)
INCLUDE (customer_id, amount_cents)
WHERE status = 'paid';
~~~

Đây là **phương án cần benchmark**, không phải khuyến nghị áp dụng ngay. Các yếu tố cần kiểm tra:

1. Predicate query có phù hợp điều kiện của partial index không?
2. `tenant_id` và `created_at` có phân bố/selectivity thế nào?
3. Index có kích thước, write amplification và maintenance ra sao?
4. Planner có chọn index/bitmap/seq scan nào, vì sao?
5. Index-only scan có đủ điều kiện visibility để tránh truy cập heap không?
6. Tổng số nhóm `customer_id` và chi phí aggregation/sort còn chi phối không?

**Đừng tạo một index cho mọi tổ hợp điều kiện** chỉ vì muốn lọc sớm. Thêm index quá mức có thể tăng bộ nhớ, disk và chi phí cập nhật.

## 25. SQL không phải “mỗi dòng chạy một hàm theo thứ tự”

Câu SQL biểu diễn **kết quả mong muốn**, còn optimizer chọn physical plan. Trật tự những predicate trong văn bản:

~~~sql
WHERE status = 'paid'
  AND created_at >= $2
  AND tenant_id = $1
~~~

không phải một cam kết thứ tự CPU đánh giá chúng. Planner có thể dùng index, push filter, hash aggregate, parallel scan hoặc cấu trúc khác.

Điều này quan trọng với những biểu thức có lỗi/side effect: không dựa vào cách viết `condition_a AND expensive_function(...)` như cơ chế bắt buộc gọi hàm thứ hai **chỉ sau** khi điều kiện đầu đúng trong mọi DBMS/plan. Nếu cần một thứ tự kiểm tra hoặc hành vi lỗi bất biến, thiết kế hàm/biểu thức và ranh giới dữ liệu sao cho hợp đồng được bảo đảm.

### Tham số truy vấn và bảo mật

Giá trị tenant, ngày ngưỡng và filter do người dùng cung cấp nên được truyền qua **prepared statements/bound parameters**. Không nối raw strings vào SQL để sinh điều kiện lọc “cho nhanh”; đó là nguy cơ SQL injection và có thể làm mất khả năng reuse plan.

**Chiếu ít trường không thay thế row-level authorization.** Một ứng dụng chỉ xuất `customer_id` và `total_cents` vẫn có thể làm lộ dữ liệu nếu quên điều kiện tenant hoặc access policy.

## 26. Đọc physical plan và thống kê thực thi

Trong PostgreSQL, một ví dụ quan sát:

~~~sql
-- Giá trị literal dưới đây chỉ dùng minh họa khi đo.
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id,
       COUNT(*) AS paid_order_count,
       SUM(amount_cents) AS total_cents
FROM orders
WHERE tenant_id = 42
  AND status = 'paid'
  AND created_at >= TIMESTAMPTZ '2026-01-01T00:00:00Z'
GROUP BY customer_id
ORDER BY total_cents DESC, customer_id ASC
LIMIT 5;
~~~

**Cảnh báo:** `EXPLAIN ANALYZE` thực sự chạy truy vấn; không thực hiện vô ý trên thao tác có side effect/khối lượng rất lớn. Với query `SELECT` như ví dụ, vẫn cần kiểm soát tải và quyền truy cập khi đo trên production.

Quan sát ít nhất:

- **Estimated rows vs actual rows**: thống kê/selectivity có sai không?
- **Scan type**: seq scan, index scan, bitmap scan hay partition scan?
- **Rows removed by filter** và vị trí filter trong plan.
- **Buffers/shared reads/hits**: có phải đọc nhiều page từ storage không?
- **Sort/Aggregate**: số nhóm, memory và tình trạng spill ra disk.
- **Parallel workers** và thời gian setup/merge (nếu có).
- **Planning/execution time**, không chỉ thời gian ở một node.

Một query engine khác dùng công cụ/metric khác, nhưng nguyên tắc giống nhau: **kiểm chứng operator vật lý đã giảm dữ liệu ở đâu**, thay vì nhìn câu SQL rồi khẳng định đã pushdown.

## 27. Khi nào tính toán cục bộ trong ứng dụng có lợi?

Không phải mọi phép lọc/tổng hợp đều bắt buộc thực hiện ở database. Có trường hợp application worker xử lý dữ liệu trong RAM hoặc từ file:

- Dữ liệu đã có sẵn và liên tục được tái sử dụng bởi nhiều system.
- Cần thuật toán chuyên biệt mà DB không hỗ trợ hiệu quả.
- Bài toán mô phỏng/analytics theo lô có các cột primitive trong SoA.
- Có bộ lọc logic miền phức tạp sau khi dữ liệu đã được xác thực.
- Cần xử lý streaming theo thời gian thực với trạng thái cục bộ.

Nhưng nếu hệ đã dùng database có khả năng lọc/aggregate ở nguồn, việc kéo hàng triệu row sang ứng dụng rồi mới group thường phải chứng minh lợi ích: **network I/O, serialization, memory peak và quyền truy cập** đều là chi phí.

### Quy tắc thực dụng

**Đưa phần việc đến nơi dữ liệu đang ở** khi hợp đồng và kế hoạch thực thi cho phép. Nếu database đã có partition, index và engine tổng hợp tốt, dùng SQL để giảm số hàng truyền ra. Nếu dữ liệu đang ở SoA liên tiếp và cần cập nhật mỗi frame, một vòng lặp kernel nội bộ có thể hợp lý hơn xây lại object để truy vấn.

Không nên tạo một tầng truy vấn duy nhất giải quyết mọi workload nếu yêu cầu **OLTP, phân tích cột và ECS simulation** rất khác nhau.

## 28. Bộ nhớ trung gian, cardinality và tình huống spill

Giảm mảng `filtered/projected` không làm vấn đề memory biến mất nếu **số nhóm kết quả `U` rất lớn**.

~~~text
Một triệu hàng đạt lọc
  |
  |  Mỗi hàng có customerId khác nhau
  v
Map tổng hợp có gần một triệu khóa
~~~

Với group-by chính xác, mỗi khóa cần ít nhất thông tin để cộng/đếm và định danh. Một `Map<string,...>` còn mang overhead hash table, string references, object metadata và capacity. Không thể kết luận bộ nhớ chỉ là `U × (8+4) byte`.

Các lựa chọn khi `U` vượt ngân sách:

1. **Hash partition** các hàng theo khóa ra nhiều vùng/tệp; aggregate từng partition rồi gộp.
2. **External sort** theo khóa; merge/aggregate từng nhóm trong một lượt sau khi sort.
3. **Spill-to-disk** các bảng tổng hợp khi vượt ngưỡng.
4. Dùng database/engine columnar được thiết kế cho aggregation lớn.
5. Nếu nghiệp vụ cho phép, dùng **approximate counting/sketches** có sai số công bố.

**Không được tự thay exact aggregate bằng approximate** chỉ để giảm RAM khi hợp đồng báo cáo tài chính yêu cầu số chính xác.

### Chi phí các bước trung gian thường gặp

| Operator | State có thể cần giữ | Cách giảm khi hợp đồng cho phép |
| --- | --- | --- |
| Filter | Selection vector hoặc batch hiện tại | Fusion, bitmap, pushdown. |
| Projection | Object/tuple mới | Column pruning, late materialization, reuse buffers. |
| Group by | Map theo khóa | Partial aggregate, partition/spill. |
| Sort | Buffer toàn bộ tập, runs, heap | Index order, Top-K, external sort. |
| Join | Hash table, matched rows | Chọn build side, pushdown, join reorder an toàn. |
| Distinct | Set các giá trị đã thấy | Partition/spill; approximation nếu cho phép. |
| Window | State theo partition/order | Sort/stream theo partition khi phù hợp. |
| Encode | String/buffer output | Incremental encoding và backpressure. |

## 29. Đúng trước nhanh sau: validation, side effects và snapshot

Pipeline đã gộp các bước có thể ngắn hơn nhưng vẫn phải bảo vệ **hợp đồng dữ liệu**:

### Validation không phải một field có thể loại bỏ tùy tiện

Nếu `orderId` cần duy nhất, kiểm tra trùng có thể xảy ra ở database hoặc một bước ingestion có thẩm quyền. Không được bỏ `orderId` khỏi pipeline **trước khi** cơ chế bảo đảm uniqueness đã thực hiện, rồi cho rằng tổng vẫn đúng trong mọi trường hợp.

Nếu `amountCents` phải không âm và là số nguyên an toàn, kiểm tra ở ranh giới trước khi aggregate. Nếu một bản ghi lỗi bị lọc vì status khác paid, chính sách có thể chọn:

- **Validate tất cả bản ghi đầu vào** rồi lọc, để phát hiện dữ liệu hỏng ở mọi trạng thái.
- Hoặc **chỉ validate phần dữ liệu thực sự được công bố/đọc** nếu source đã bảo đảm invariant và contract cho phép.

Hai chính sách không đương nhiên tương đương khi quan sát lỗi hoặc log. Hãy nói rõ **khi nào dữ liệu được xem là tin cậy**.

### Side effects và thứ tự

Khi một `map` ghi audit log, gọi API hoặc thay state, việc bỏ qua nó cho các hàng không đạt predicate **làm thay đổi side effects**. Fusion chỉ bảo toàn ngữ nghĩa nếu các phép xử lý được định nghĩa đúng và những thay đổi thứ tự được cho phép.

### Snapshot nhất quán

Nếu database đang cập nhật hoặc ECS world đang đổi cấu trúc, một query đọc nhiều cột từ nhiều phiên bản có thể cho kết quả sai. Cần cơ chế transaction/snapshot isolation, double-buffer hoặc ownership tùy môi trường. **Column pruning không tự bảo đảm consistency**.

## 30. ECS, SIMD và vòng lặp truy vấn

Trong ECS, một system chỉ cần `Position + Velocity` có thể dùng query chọn những chunk chứa đúng các component đó. Đây là một dạng **lọc theo tập component** và **chiếu component** ở mức tổ chức dữ liệu:

~~~text
World với nhiều component:
  Position, Velocity, Health, Sprite, Inventory, ...
         |
         v
MovementSystem query(Position, Velocity)
         |
         v
Chunk chỉ đọc/ghi các cột cần cho phép tích phân
~~~

Tương tự `SELECT x, vx FROM ... WHERE ...`, nhưng **ECS query không phải SQL**. Nó có lifecycle và các thay đổi cấu trúc:

- Archetype giúp chọn entity có component cần thiết.
- Một entity đổi tập component có thể phải chuyển chunk/row.
- Nếu còn điều kiện giá trị như `velocity > 0`, system có thể vẫn phải lọc từng phần tử.
- Các cột có thể quét liên tiếp, thuận lợi cho locality và SIMD khi kernel đủ đều.
- Không phải mọi query hoặc compiler tự động sinh vector instructions.

**Lọc sớm ECS cũng có chi phí:** duy trì active lists, tag components hoặc membership index để tránh một nhánh có thể gây structural changes, copy, fragmentation và cập nhật lookup. Nếu trạng thái đổi liên tục, quét theo mask đôi khi hợp lý hơn duy trì nhóm vật lý.

### SIMD và batch

Một vòng lặp trên cột có điều kiện:

~~~text
for each batch:
    mask = status == PAID AND createdAt >= since
    selected = apply mask
    aggregate selected amounts by customer
~~~

Phần so sánh có thể phù hợp với vector/predicated execution, nhưng phép group-by theo string ID có truy cập hash map không liên tiếp; nó không tự vector hóa toàn bộ. Một pipeline có thể vectorize bước filter/scan mà aggregation vẫn dùng scalar hoặc thuật toán song song theo partition.

**Phân biệt “dữ liệu có dạng SIMD-friendly” và “đã được chứng minh có SIMD trong mã máy”**.

## 31. Benchmark công bằng: tối ưu gì và đo ở đâu?

Trước khi thay code, xác định bottleneck:

| Chỉ số | Nếu cao hoặc bất thường |
| --- | --- |
| Bytes scanned / rows scanned | Cần xem index/partition/column pruning ở nguồn. |
| Rows emitted sau filter | Predicate có đủ selectivity hay không? |
| Transfer bytes từ DB sang app | Có `SELECT *` hoặc fetch quá nhiều trường? |
| Intermediate allocations | Có nhiều `filter/map/sort` materialization? |
| Peak heap/RSS | Có nhiều bản sao, batch chồng lấp hoặc group cardinality lớn? |
| GC time | Object tạm có áp lực cấp phát cao? |
| CPU cycles / branch misses | Filter logic hoặc decode đắt, phân bố nhánh khó dự đoán? |
| Cache misses / memory bandwidth | Layout, locality hoặc đọc cột lạnh gây chi phí? |
| Spill bytes/time | Hash aggregate/sort không vừa memory budget? |
| p50/p95/p99 latency và throughput | Tối ưu có cải thiện toàn hệ hay chỉ một operator? |
| Validation failures / result mismatch | Tối ưu có làm sai hợp đồng không? |

### Thiết kế một benchmark nhỏ có ý nghĩa

1. Tạo cùng một tập dữ liệu **đã validate**, gồm các trạng thái, phân bố ngày và customer.
2. Chạy `queryMaterialized`, `queryFused`, `queryColumnar`, `queryColumnarBatched` với cùng predicate và output.
3. Thử `N` nhỏ/vừa/lớn và `s` gần 0%, 10%, 50%, 100%.
4. Thử `U` rất nhỏ, vừa, gần `R` để thấy chi phí Map/aggregation.
5. Thử `memo/metadata` lớn để thấy rằng **mảng object đã load vẫn giữ chúng trong RAM**, dù query không đọc trường.
6. Đo thời gian và allocation sau warm-up thích hợp với runtime, lặp nhiều lần, không để logging ảnh hưởng vòng nóng.
7. Đo **peak và memory timeline**, không chỉ heap tại cuối hàm.
8. So giá trị theo `customerId`, số đơn, tổng và thứ tự top-K; kiểm tra tie-break và overflow.

**Không có hệ số tăng tốc cố định.** Một vòng lặp fused có thể thắng trên dữ liệu lớn và selectivity thấp, nhưng một array pipeline đơn giản có thể nhanh/đủ tốt trên tập nhỏ và dễ bảo trì hơn.

### SQL cần benchmark riêng

Với database, thay `SELECT *` bằng projection và predicate không được chứng minh bởi microbenchmark in-memory TypeScript. Cần đo **physical plan, I/O, network bytes, aggregation memory và latency** trên dữ liệu/tổ chức index/partition đại diện.

## 32. Bài tập vận dụng

### Bài tập 1 — Xác định trường bắt buộc

Yêu cầu tính tổng số lượng sản phẩm theo `category_id` của đơn đã thanh toán trong tháng, rồi chỉ xuất category và tổng.

**Câu hỏi:** Khi scan, cần tối thiểu những trường nào?

**Định hướng:** Các trường cho điều kiện quyền truy cập/tenant, status, thời điểm; `category_id` và số lượng; thêm khóa/metadata cần thiết cho validation, join hoặc dedup theo hợp đồng. Không cần tự tải `description`, `image_blob` hay các trường lạnh nếu có thể bỏ ở nguồn.

### Bài tập 2 — Tính payload giảm được

Có `N=2.000.000` bản ghi, 20 byte/hàng cho predicate, 200 byte/hàng cho các trường chỉ cần sau lọc; selectivity 5%. Tính payload của hai mô hình eager và late.

**Đáp án:**

\[
B_{\text{eager}}=2{,}000{,}000(20+200)
=440{,}000{,}000\text{ byte}.
\]

\[
B_{\text{late}}=2{,}000{,}000\times20+
100{,}000\times200
=60{,}000{,}000\text{ byte}.
\]

Giảm payload được xử lý theo mô hình; **không khẳng định disk/RSS sẽ giảm đúng số byte ấy**.

### Bài tập 3 — `WHERE` hay `HAVING`?

Một khách hàng mua ba đơn paid lần lượt 40, 50 và 60 nghìn đồng. Hệ chỉ hiển thị khách hàng có tổng paid từ 100 nghìn đồng.

**Câu hỏi:** Có thể lọc từng đơn `amount >= 100000` trước khi SUM không?

**Đáp án:** Không. Tổng 150 nghìn đạt điều kiện nhưng từng đơn không đạt. Cần aggregate rồi dùng HAVING trên tổng.

### Bài tập 4 — `LEFT JOIN`

Bảng `customers` chứa A và B; bảng `orders` chỉ có một đơn paid của A. So sánh việc đặt `o.status='paid'` trong `ON` và trong `WHERE` sau `LEFT JOIN`.

**Đáp án:** Đặt trong `ON` giữ A và B (B có cột o là NULL). Đặt trong `WHERE` loại B vì `NULL='paid'` không TRUE.

### Bài tập 5 — `LIMIT` có thể đưa trước `WHERE` không?

Danh sách theo thời gian mới nhất gồm `pending, pending, paid, paid, paid`. Cần lấy ba đơn paid mới nhất.

**Đáp án:** Nếu LIMIT 3 trước khi filter, chỉ lấy 1 paid, bỏ sót hai đơn paid còn lại. Phải lọc trước khi chọn Top-K theo hợp đồng.

### Bài tập 6 — Giải thích `O(U)`

Pipeline fused có `N=1.000.000` đơn, mỗi đơn thuộc một customer khác nhau. Có còn đúng khi nói bộ nhớ tổng hợp là `O(1)` vì chỉ có một vòng lặp không?

**Đáp án:** Không. `U≈N`, Map cần giữ gần một triệu accumulator. Cần tính cardinality và cân nhắc partition/spill nếu vượt ngân sách.

### Bài tập 7 — Selection vector

Status theo mã `[1,0,1,2,0,1]`, với `1` là paid. Không xét thời gian, hãy viết mảng chỉ mục được chọn và so số byte payload của `Uint32Array` với bitmap thô.

**Đáp án:** Chỉ mục `[0,2,5]` chiếm 12 byte payload nếu dùng ba `uint32`; bitmap thô cần 6 bit (thực tế ít nhất một byte và có overhead của container). Với nhiều hàng, tradeoff phụ thuộc mật độ chọn.

### Bài tập 8 — Vì sao projection chưa đủ?

Một service đọc `SELECT customer_id, amount_cents` từ DB nhưng trước đó vẫn tải toàn bộ hàng gồm BLOB vào cache object ở ứng dụng. Việc sửa `map` để không đụng BLOB có giảm RAM đang giữ không?

**Định hướng:** Không tự giải phóng dữ liệu đã load. Cần sửa ranh giới đọc, cache/projection hoặc vòng đời blob. Đo network, cache retained và actual plan.

### Bài tập 9 — SQL index có luôn nhanh?

Một bộ lọc chọn 95% hàng trong bảng nhỏ đã nằm trong cache; index phù hợp đã tồn tại. Có chắc index scan thắng sequential scan không?

**Đáp án:** Không. Truy cập index rồi đọc nhiều heap pages có thể đắt hơn scan tuần tự. Planner cần ước lượng selectivity, I/O và chi phí CPU; kiểm chứng bằng plan, không ép index theo cảm tính.

### Bài tập 10 — Fused vs materialized

Dùng `sample` ở mục 18, viết hàm thứ ba dùng `reduce` để aggregate và kiểm tra bằng kết quả chuẩn. Khi so hiệu năng, hãy nêu những gì `reduce` có thể tối ưu hoặc phát sinh.

**Định hướng:** Kết quả phải cùng ID/tổng/count/tie-break; `reduce` có thể ngắn gọn nhưng closure callback và Map vẫn có chi phí. Không kết luận nhanh hơn nếu chưa đo.

### Bài tập 11 — Bảo mật khi lọc theo tenant

Một API chỉ xuất `customer_id` và `total_cents` nhưng quên điều kiện `tenant_id`. Query đã thực hiện column pruning tốt; có an toàn không?

**Đáp án:** Không. Projection ít trường không thay thế phân quyền dữ liệu. Cần ràng buộc tenant có thẩm quyền, prepared statements và các chính sách row-level thích hợp.

### Bài tập 12 — ECS và structural changes

Một hệ ECS chuyển tất cả entity có `isActive=true` sang archetype riêng mỗi frame chỉ để tránh nhánh trong vòng loop, nhưng nhiều entity đổi active liên tục.

**Định hướng:** Đo chi phí chuyển chunk, cập nhật ID→row và fragmentation; có thể dùng mask/active list hoặc quét cột state thay vì structural change nếu phù hợp hợp đồng.

### Bài tập 13 — Sắp kết quả ổn định

Hai khách hàng A và B có tổng paid bằng nhau. Nếu dùng một comparator chỉ so tổng tiền và để thứ tự phụ thuộc traversal, điều gì có thể xảy ra?

**Định hướng:** Kết quả top-K không ổn định giữa các layout, partition hoặc execution plan. Thêm một tie-break dựa trên ID theo hợp đồng.

### Bài tập 14 — Phân tích memory peak

Một query materialize `filtered` 5 triệu tham chiếu, `projected` 5 triệu object nhỏ và Map 1 triệu nhóm, sau đó mới sort. Dùng bảng runtime/profile để xác định khoản nào chiếm nhiều bytes và lập kế hoạch giảm bộ nhớ.

**Định hướng:** Không chỉ đếm object; đo actual heap retained, array capacity, Map metadata, string/key sharing, và peak lúc tất cả cùng sống. Fusion bỏ bớt mảng nhưng Map vẫn có thể lớn.

## 33. Checklist thiết kế một pipeline truy vấn hướng dữ liệu

1. **Đã định nghĩa kết quả chưa?** Tập hàng, tổng, thứ tự, tie-break, loại trùng và miền số có rõ?
2. **Đã phân quyền nguồn chưa?** Tenant, user scope và row-level policy được áp ở ranh giới đúng?
3. **Cột nào thật sự cần?** Predicate, join, group key, aggregate, output và validation.
4. **Cột nào có thể bỏ ở nguồn?** Blob, text dài, metadata hoặc field lạnh có bị tải vô ích?
5. **Bộ lọc nào an toàn để đẩy xuống?** Có ảnh hưởng `LEFT JOIN`, `HAVING`, window hay `LIMIT` không?
6. **Selectivity/width là bao nhiêu?** Đo `N`, `R`, `U` và byte/hàng, không chỉ count cuối.
7. **Kế hoạch vật lý ra sao?** Index, partition pruning, column scan, spill và row estimates đã được kiểm tra?
8. **Trung gian nào cần materialize?** Có `filter/map` arrays, projection objects hoặc buffer có thể gộp theo batch?
9. **Memory có giới hạn chưa?** Group cardinality, sort, join state, selection vectors và output queue có cận?
10. **Các phép xử lý có side effects không?** Có validation, log, I/O hoặc error timing phải giữ nguyên?
11. **Snapshot/ownership có rõ?** Kết quả có đọc dữ liệu nhất quán khi concurrent writers đang thay state?
12. **Layout phù hợp workload chưa?** Row/AoS cho truy cập đầy đủ, column/SoA/chunk cho quét ít trường?
13. **Benchmark có công bằng không?** Cùng dữ liệu, predicate, output; đo I/O, allocations, peak, throughput và latency.
14. **Có đường lui không?** Giữ baseline, test tương đương, không gắn API public vào row index hoặc layout vật lý.

Không thể kết luận một query đã được tối ưu chỉ vì nó có `WHERE` hoặc không có `SELECT *`. Phải chứng minh **lượng dữ liệu thực sự đi qua từng tầng đã giảm** và **kết quả vẫn đúng**.

## 34. Tổng kết

- **Chiếu trường** giúp chỉ mang những cột cần cho predicate, phép tính và kết quả. Lợi ích lớn nhất có thể đạt khi việc chiếu xảy ra gần nguồn storage, không phải sau khi đã nạp toàn bộ object graph.
- **Lọc sớm** giảm số hàng đi vào join, decode, transform hoặc aggregate, nhưng chỉ được đẩy qua operator khi chứng minh tính tương đương. `LEFT JOIN`, `HAVING`, `LIMIT`, window và SQL `NULL` là những ranh giới cần đặc biệt cẩn thận.
- **Giảm dữ liệu trung gian** bằng fusion, streaming và batch giúp hạn chế mảng tạm, allocation rate và peak memory; nhưng hash aggregation vẫn có state tỷ lệ với số khóa khác nhau.
- **Bố trí vật lý quyết định nhiều chi phí:** row store, column store, index, partition, SoA, selection vector, ECS chunk có thế mạnh khác nhau. Columnar không mặc nhiên SIMD; query syntax không đảm bảo physical pushdown.
- **Tính đúng và bảo mật đi trước tối ưu:** hợp đồng ID, tiền, tenant, validation, ordering, snapshot và side effects không được thay đổi tùy tiện.
- **Benchmark toàn đường đi:** nhìn số rows/bytes ở mỗi operator, số intermediate buffers, spilling, cache/bandwidth, I/O, latency và kết quả. Một tối ưu đẹp ở microbenchmark có thể không có lợi end-to-end.

**Câu hỏi chốt:** Với một truy vấn trả về rất ít hàng nhưng xử lý hàng triệu bản ghi, bạn có thể chỉ rõ **cột nào thật sự phải đọc, predicate nào được áp trước một cách an toàn, cấu trúc trung gian nào có thể bỏ, chi phí byte/nhóm thay đổi ra sao và kế hoạch thực thi nào chứng minh được lợi ích** hay không?
