# Quét bảng và tìm qua chỉ mục: mô hình chi phí cơ bản

Một bảng nhật ký có vài triệu dòng. Báo cáo cần tìm sự kiện của một người dùng trong một khoảng thời gian ngắn. Hệ quản trị có thể đọc lần lượt toàn bộ bảng rồi giữ lại những dòng phù hợp, hoặc đi qua một chỉ mục để tìm vị trí các dòng cần đọc. Với một truy vấn khác cần trả về gần như toàn bộ bảng, đọc tuần tự từ đầu đến cuối có thể lại nhanh hơn việc tra chỉ mục rồi nhảy đến rất nhiều vị trí rải rác.

Vì vậy, **có chỉ mục không đồng nghĩa truy vấn luôn nhanh hơn**. Bộ tối ưu hóa truy vấn phải ước lượng số trang cần đọc, số dòng cần xử lý, khả năng dữ liệu nằm trong bộ nhớ đệm, mức phân tán của các dòng phù hợp và chi phí của những thao tác còn lại. Bài học này xây dựng mô hình chi phí cơ bản để hiểu vì sao hệ quản trị chọn **quét tuần tự (sequential/table scan)**, **quét qua chỉ mục (index scan)** hoặc một phương án kết hợp.

Bài học thuộc chương **Chỉ mục** của học phần **DATABASE_FUNDAMENTALS**. Nội dung kết nối cấu trúc bảng, khóa, SQL, tối ưu truy vấn, lưu trữ trang dữ liệu và vận hành hệ quản trị. Các ví dụ lệnh và tên kế hoạch thực thi tập trung vào **PostgreSQL**; nguyên tắc đọc dữ liệu có thể áp dụng rộng hơn, nhưng thuật toán và cách tính chi phí khác nhau giữa các DBMS.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích bảng được lưu thành các trang dữ liệu và vì sao số trang thường quan trọng hơn chỉ nhìn số dòng.
2. Phân biệt quét tuần tự, index scan, bitmap heap scan và index-only scan.
3. Mô tả vai trò của **selectivity**, số dòng ước lượng, độ rộng hàng, locality và cache trong chi phí truy vấn.
4. Dùng một mô hình gần đúng để so sánh chi phí đọc toàn bảng với chi phí tra chỉ mục và đọc các hàng tương ứng.
5. Hiểu vì sao chỉ mục có thể hữu ích với điều kiện chọn lọc cao nhưng không còn lợi thế khi phải lấy phần lớn bảng.
6. Đọc EXPLAIN và EXPLAIN ANALYZE để xem kế hoạch, số dòng ước lượng, số dòng thực tế và các loại scan.
7. Nhận biết trường hợp index-only scan không tránh được heap fetch, hoặc bitmap scan có thể giảm số lần đọc trang ngẫu nhiên.
8. Đánh giá chi phí ghi, dung lượng và bảo trì chỉ mục trước khi thêm chỉ mục mới.

## 2. Bảng không phải một danh sách dòng được đọc miễn phí

### 2.1. Trang dữ liệu (page/block)

Hệ quản trị lưu dữ liệu trên thiết bị lưu trữ theo các đơn vị khối gọi là **trang (page hoặc block)**. Một trang chứa nhiều hàng, cùng thông tin quản lý và khoảng trống phục vụ cập nhật. Kích thước trang phụ thuộc DBMS; PostgreSQL thường dùng trang 8 KB trong bản dựng phổ biến, nhưng không nên coi kích thước này là quy tắc cho mọi hệ quản trị.

Giả sử một bảng có 800.000 hàng. Nếu trung bình chứa được khoảng 80 hàng trên một trang, số trang dữ liệu xấp xỉ:

\[
P_{table}\approx\frac{800\,000}{80}=10\,000\text{ trang}.
\]

Đây chỉ là ước lượng để học mô hình. Số trang thực tế còn phụ thuộc kích thước hàng, header, alignment, fill factor, mức độ cập nhật/xóa và phần dung lượng chưa sử dụng.

**Điều quan trọng:** đọc 800.000 hàng từ 10.000 trang không có nghĩa hệ quản trị thực hiện 800.000 lần đọc thiết bị. Nó có thể đọc theo trang, dùng read-ahead, cache và xử lý nhiều hàng trong bộ nhớ sau khi trang đã được nạp.

### 2.2. Quét tuần tự (sequential scan)

Quét tuần tự đọc các trang của bảng theo thứ tự lưu trữ, kiểm tra điều kiện trên các hàng và trả những hàng thỏa mãn:

~~~sql
SELECT event_id, user_id, event_type, occurred_at
FROM events
WHERE event_type = 'LOGIN';
~~~

Nếu không có chỉ mục phù hợp, hoặc phần lớn bảng cần trả về, đọc tuần tự có thể là phương án hợp lý. Các lần đọc trang thường có locality tốt và hệ quản trị có thể đọc trước nhiều trang.

Trong PostgreSQL, kế hoạch thường hiển thị:

~~~text
Seq Scan on events
  Filter: (event_type = 'LOGIN'::text)
~~~

Seq Scan không phải dấu hiệu truy vấn kém. Với bảng nhỏ, bảng nằm trong cache, hoặc truy vấn cần phần lớn hàng, quét tuần tự thường là lựa chọn tốt.

### 2.3. Chỉ mục lưu đường dẫn đến hàng

Chỉ mục là cấu trúc dữ liệu phụ trợ giúp tìm các giá trị khóa và vị trí bản ghi nhanh hơn. Với B-tree, các giá trị khóa được tổ chức theo thứ tự trong các trang chỉ mục; DBMS đi qua các trang từ gốc đến lá để xác định mục phù hợp.

Ví dụ:

~~~sql
CREATE INDEX idx_events_user_time
ON events (user_id, occurred_at);
~~~

Truy vấn:

~~~sql
SELECT event_id, user_id, occurred_at
FROM events
WHERE user_id = 42
  AND occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-12-02 00:00:00+00';
~~~

có thể dùng B-tree để tìm vùng khóa của user_id = 42 và khoảng occurred_at tương ứng. Chỉ mục thường lưu khóa cùng thông tin định vị hàng; để lấy các cột không có trong chỉ mục, DBMS còn phải đọc trang bảng (heap/table).

Trong PostgreSQL, một kế hoạch có thể là:

~~~text
Index Scan using idx_events_user_time on events
  Index Cond: ((user_id = 42) AND (occurred_at >= ...) AND (occurred_at < ...))
~~~

**Index scan gồm ít nhất hai ý tưởng chi phí:** tìm các mục trong chỉ mục, sau đó truy cập các hàng tương ứng trong bảng nếu truy vấn cần dữ liệu từ heap.

## 3. Ba thành phần chính của chi phí

### 3.1. I/O trang

Đọc trang từ bộ nhớ hoặc thiết bị lưu trữ thường là phần đáng kể của truy vấn. Có thể phân biệt:

- **Sequential I/O:** đọc các trang gần nhau theo thứ tự; thường tận dụng tốt read-ahead.
- **Random I/O:** truy cập các trang ở vị trí phân tán; có thể phát sinh nhiều lần truy cập rời rạc.
- **Cache hit:** trang đã nằm trong bộ nhớ đệm; không cần đọc lại từ thiết bị lưu trữ.

Một index scan có thể đọc ít trang hơn rất nhiều so với quét toàn bảng, nhưng nếu các hàng phù hợp rải rác trên hàng nghìn trang, số lần truy cập heap vẫn lớn.

### 3.2. CPU xử lý hàng và điều kiện

Sau khi có trang trong bộ nhớ, DBMS còn cần:

- Đọc và giải mã các hàng.
- Đánh giá điều kiện WHERE.
- Kiểm tra visibility/MVCC hoặc quyền truy cập phù hợp.
- Thực hiện phép chiếu cột, biểu thức, join, sort hoặc aggregate.

Vì vậy, truy vấn không chỉ tốn I/O. Một điều kiện phức tạp trên hàng triệu dòng có thể tốn CPU đáng kể ngay cả khi dữ liệu đã nằm trong cache.

### 3.3. Chi phí khởi động và chi phí toàn bộ

Một kế hoạch có thể có:

- **Startup cost:** chi phí trước khi có thể trả hàng đầu tiên.
- **Total cost:** chi phí ước lượng để chạy hết nút kế hoạch.

Ví dụ, một index scan có thể trả dòng đầu sớm, trong khi một sort hoặc hash aggregate cần đọc nhiều dữ liệu trước khi trả kết quả. Nếu truy vấn có LIMIT 10, startup cost và khả năng dừng sớm có thể quan trọng hơn total cost của toàn bộ kết quả.

Trong PostgreSQL, EXPLAIN hiển thị cặp chi phí dạng cost=startup..total. Đây là **đơn vị chi phí nội bộ tương đối**, không phải mili giây và không phải dự báo thời gian thực tuyệt đối.

## 4. Selectivity: điều kiện lọc được bao nhiêu dữ liệu?

### 4.1. Định nghĩa

**Selectivity (độ chọn lọc)** của một điều kiện là tỷ lệ hàng thỏa điều kiện so với tổng số hàng được xét:

\[
Selectivity=\frac{\text{số hàng thỏa điều kiện}}{\text{tổng số hàng}}.
\]

Ví dụ bảng có 800.000 hàng:

- Điều kiện trả 800 hàng: selectivity = 800 / 800.000 = **0,1%**.
- Điều kiện trả 80.000 hàng: selectivity = **10%**.
- Điều kiện trả 640.000 hàng: selectivity = **80%**.

Trong cách nói thông dụng, điều kiện trả ít hàng thường được gọi là **có tính chọn lọc cao** (highly selective). Điều kiện trả phần lớn hàng có tính chọn lọc thấp.

### 4.2. Vì sao selectivity ảnh hưởng lựa chọn scan?

Khi điều kiện chỉ khớp 0,1% hàng, tra chỉ mục có thể giúp bỏ qua phần lớn trang bảng. Khi điều kiện khớp 80%, DBMS có thể phải đọc gần hết các trang heap qua chỉ mục; việc nhảy giữa các vị trí rời rạc có thể tốn hơn quét tuần tự.

Không có một ngưỡng selectivity cố định như 5%, 10% hay 20% áp dụng cho mọi bảng. Ngưỡng có lợi phụ thuộc:

- Số trang bảng và số trang chỉ mục.
- Số hàng khớp và số trang heap thực sự phải truy cập.
- Các hàng khớp nằm gần nhau hay rải rác.
- Cache, tốc độ lưu trữ và chi phí I/O mà planner giả định.
- Độ rộng hàng, số cột cần lấy và điều kiện lọc bổ sung.
- Có thể dừng sớm do LIMIT hay không.

### 4.3. Số hàng khớp không bằng số trang phải đọc

Giả sử có 8.000 hàng phù hợp:

- Nếu chúng nằm tập trung trong 100 trang, heap access có thể tương đối gọn.
- Nếu mỗi hàng nằm trên một trang khác nhau, có thể phải truy cập gần 8.000 trang.

Đây là lý do **locality/correlation** quan trọng. Hai bảng có cùng số hàng và cùng selectivity có thể có chi phí index scan khác nhau rất lớn.

## 5. Mô hình chi phí cơ bản

Mô hình ở phần này được giản lược để suy luận, không phải bản sao công thức đầy đủ của planner.

### 5.1. Chi phí quét tuần tự

Gọi:

- \(P_T\): số trang của bảng.
- \(N_T\): số hàng trong bảng.
- \(C_{seq}\): chi phí tương đối đọc một trang tuần tự.
- \(C_{tuple}\): chi phí CPU xử lý một hàng.
- \(C_{filter}\): chi phí đánh giá điều kiện lọc cho một hàng.

Ta có mô hình gần đúng:

\[
C_{seqscan}\approx
P_T\times C_{seq}
+N_T\times(C_{tuple}+C_{filter}).
\]

Quét tuần tự phải đi qua các trang của bảng và đánh giá điều kiện trên những hàng cần xét. Nếu chỉ lấy một vài cột, hệ quản trị vẫn phải đọc trang chứa hàng, nhưng không nhất thiết phải xử lý/đưa ra mọi cột.

### 5.2. Chi phí tìm qua chỉ mục

Gọi:

- \(P_I\): số trang chỉ mục phải đọc.
- \(P_H\): số trang heap phải truy cập để lấy các hàng phù hợp.
- \(C_{rand}\): chi phí tương đối truy cập một trang ngẫu nhiên.
- \(N_M\): số hàng khớp.
- \(C_{idx}\): chi phí CPU xử lý mục chỉ mục.

Mô hình đơn giản:

\[
C_{index}\approx
P_I\times C_{rand}
+P_H\times C_{heap}
+N_M\times(C_{idx}+C_{tuple}).
\]

Trong mô hình rất thô, có thể xem C_heap gần với chi phí truy cập trang dữ liệu; trong thực tế, không phải mọi lần heap fetch đều là một I/O ngẫu nhiên từ đĩa. Trang có thể đã ở cache, nhiều hàng có thể cùng trang, và thứ tự khóa có thể tương quan với thứ tự vật lý.

Planner hiện đại còn ước lượng chi phí khởi động, cache, correlation, số hàng, số trang, điều kiện nhiều cột, visibility và các nút kế hoạch khác. Vì thế công thức trên chỉ dùng để **hiểu chiều hướng**, không dùng để tính chính xác cost PostgreSQL.

### 5.3. Khi nào index scan có lợi?

Index scan thường có lợi khi:

1. Điều kiện tìm kiếm khớp một phần nhỏ dữ liệu.
2. Chỉ mục nhỏ hơn nhiều so với bảng.
3. Các hàng cần lấy nằm trên ít trang hoặc có locality tốt.
4. Truy vấn chỉ cần cột đã có trong chỉ mục hoặc một số ít cột bổ sung.
5. Có thể dừng sớm sau vài hàng.

### 5.4. Khi nào sequential scan có lợi?

Sequential scan thường có lợi khi:

1. Truy vấn cần phần lớn hàng.
2. Bảng nhỏ, có thể đọc nhanh toàn bộ.
3. Các hàng phù hợp rải rác trên nhiều trang, khiến index scan phải nhảy tới nhiều vị trí.
4. Chỉ mục không giúp lọc đủ mạnh hoặc điều kiện không phù hợp với cấu trúc chỉ mục.
5. Truy vấn cần nhiều cột/hàng, nên truy cập heap qua chỉ mục không tiết kiệm.

## 6. Ví dụ ước lượng bằng số

Giả sử bảng events có:

- 800.000 hàng.
- Khoảng 80 hàng/trang.
- Xấp xỉ 10.000 trang dữ liệu.
- Một B-tree index nhỏ có 200 trang.

Để minh họa, giả sử chi phí một trang tuần tự là 1 đơn vị và một trang truy cập ngẫu nhiên là 4 đơn vị. Các giá trị này chỉ là giả định trong bài toán, **không phải thời gian thực và không phải cấu hình khuyến nghị**.

### 6.1. Truy vấn chọn lọc cao

Điều kiện khớp 0,1%:

\[
800\,000\times0.001=800\text{ hàng}.
\]

Giả sử 800 hàng nằm trên khoảng 600 trang heap khác nhau. Chi phí I/O minh họa:

| Phương án | Tính gần đúng | Chi phí |
|---|---:|---:|
| Sequential scan | 10.000 trang × 1 | **10.000** |
| Index scan | (200 trang chỉ mục + 600 trang heap) × 4 | **3.200** |

Theo các giả định này, index scan có lợi thế. Trong hệ thống thật, chỉ mục có thể chỉ cần đọc một phần trong 200 trang, heap page có thể ở cache, và planner có cách ước lượng tinh vi hơn.

### 6.2. Truy vấn chọn lọc thấp

Điều kiện khớp 30%:

\[
800\,000\times0.30=240\,000\text{ hàng}.
\]

Giả sử các hàng này phân tán trên 9.000 trang heap:

| Phương án | Tính gần đúng | Chi phí |
|---|---:|---:|
| Sequential scan | 10.000 trang × 1 | **10.000** |
| Index scan | (200 trang chỉ mục + 9.000 trang heap) × 4 | **36.800** |

Trong ví dụ đơn giản này, quét tuần tự rẻ hơn. Việc đọc chỉ mục rồi truy cập gần như mọi trang bảng làm mất lợi thế của chỉ mục.

### 6.3. Điều gì làm thay đổi kết quả?

Nếu 240.000 hàng phù hợp nằm liền nhau trong một vùng nhỏ, số trang heap cần đọc có thể thấp hơn nhiều so với 9.000. Nếu gần như toàn bộ bảng đã nằm trong cache, chi phí truy cập trang cũng thay đổi. Nếu chỉ cần COUNT(*) hoặc một vài cột trong chỉ mục, kế hoạch index-only có thể có lợi.

**Không kết luận rằng index scan luôn chậm khi selectivity 30% hay luôn nhanh khi selectivity 0,1%.** Các con số trên chỉ chứng minh rằng chi phí phụ thuộc số trang phải truy cập, không chỉ số hàng kết quả.

## 7. Các loại kế hoạch đọc qua chỉ mục

### 7.1. Index Scan

DBMS đi qua chỉ mục để tìm các mục phù hợp, rồi truy cập hàng tương ứng trong bảng nếu cần cột chưa nằm trong chỉ mục.

Ưu điểm:

- Tốt khi truy vấn khớp ít hàng.
- Có thể hỗ trợ điều kiện bằng nhau, khoảng giá trị và thứ tự của B-tree.
- Có thể trả hàng đầu tiên sớm, đặc biệt khi truy vấn có LIMIT.

Chi phí:

- Phải đọc trang chỉ mục.
- Có thể phải đọc nhiều trang heap rải rác.
- Mỗi lần heap fetch có thể gây chi phí bổ sung, đặc biệt khi cache không hiệu quả.

### 7.2. Bitmap Index Scan và Bitmap Heap Scan

Khi có nhiều hàng phù hợp, PostgreSQL có thể dùng bitmap:

1. Tìm các vị trí hàng phù hợp trong chỉ mục.
2. Gom vị trí theo trang heap.
3. Đọc các trang heap theo thứ tự trang để giảm truy cập ngẫu nhiên.

Ví dụ kế hoạch:

~~~text
Bitmap Heap Scan on events
  Recheck Cond: (event_type = 'LOGIN'::text)
  -> Bitmap Index Scan on idx_events_type
       Index Cond: (event_type = 'LOGIN'::text)
~~~

Bitmap scan thường là phương án trung gian giữa index scan từng hàng và quét toàn bảng. Khi bitmap không đủ bộ nhớ, PostgreSQL có thể dùng bitmap lossy ở mức trang và phải kiểm tra lại điều kiện trên hàng (Recheck Cond).

### 7.3. Index Only Scan

Nếu truy vấn chỉ cần những cột có trong chỉ mục, PostgreSQL có thể dùng **Index Only Scan** để tránh đọc heap cho phần lớn hàng:

~~~sql
CREATE INDEX idx_events_type_time
ON events (event_type, occurred_at);

SELECT event_type, occurred_at
FROM events
WHERE event_type = 'LOGIN';
~~~

Nhưng PostgreSQL vẫn cần xác minh tính nhìn thấy của phiên bản hàng theo MVCC. Nó dựa vào **visibility map** để biết trang heap nào đã được đánh dấu all-visible. Nếu thông tin visibility chưa đủ, kế hoạch Index Only Scan vẫn có thể phải truy cập heap; EXPLAIN ANALYZE hiển thị số Heap Fetches.

Do đó, tên Index Only Scan không bảo đảm heap fetch bằng 0. Vacuum và trạng thái cập nhật của bảng ảnh hưởng khả năng tận dụng kế hoạch này.

### 7.4. So sánh nhanh

| Kế hoạch | Cách lấy dữ liệu | Tình huống thường có lợi |
|---|---|---|
| Seq Scan | Đọc các trang bảng tuần tự. | Bảng nhỏ hoặc cần phần lớn hàng. |
| Index Scan | Tìm trong index rồi lấy hàng tương ứng. | Ít hàng phù hợp, truy cập heap có locality tốt. |
| Bitmap Heap Scan | Gom TID theo trang rồi đọc heap theo nhóm. | Nhiều hàng phù hợp nhưng vẫn có thể bỏ qua nhiều trang. |
| Index Only Scan | Lấy cột từ index, dùng visibility map để tránh heap khi có thể. | Truy vấn chỉ cần cột được bao phủ và visibility map thuận lợi. |

## 8. Thực hành PostgreSQL: tạo bảng và chỉ mục

### 8.1. Tạo bảng mẫu

Các lệnh sau dành cho một schema thực hành mới:

~~~sql
CREATE TABLE events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payload TEXT
);
~~~

Bảng có khóa chính event_id. Chưa tạo chỉ mục riêng trên user_id, event_type hoặc occurred_at.

### 8.2. Nạp dữ liệu thử nghiệm

Để quan sát kế hoạch trên bảng đủ lớn, có thể sinh dữ liệu giả:

~~~sql
INSERT INTO events (user_id, event_type, occurred_at, payload)
SELECT
    (g % 10000) + 1,
    CASE
        WHEN g % 100 = 0 THEN 'PURCHASE'
        WHEN g % 10 = 0 THEN 'LOGIN'
        ELSE 'VIEW'
    END,
    TIMESTAMPTZ '2026-12-01 00:00:00+00'
        + (g % 86400) * INTERVAL '1 second',
    'sample payload ' || g
FROM generate_series(1, 500000) AS g;

ANALYZE events;
~~~

Trong dữ liệu này, loại PURCHASE có tỷ lệ xấp xỉ 1%, LOGIN xấp xỉ 9% và VIEW chiếm phần còn lại. Các giá trị user_id và thời gian có phân bố tuần hoàn để thực hành; đây không phải dữ liệu mô phỏng đầy đủ workload sản xuất.

ANALYZE thu thập thống kê để planner ước lượng số hàng. Nếu bỏ qua bước này, ước lượng có thể dựa trên thống kê cũ hoặc mặc định và dẫn đến lựa chọn scan không phù hợp.

### 8.3. Quan sát trước khi tạo chỉ mục

~~~sql
EXPLAIN
SELECT event_id, user_id, occurred_at
FROM events
WHERE event_type = 'PURCHASE';
~~~

Khi chưa có index trên event_type, PostgreSQL thường chọn Seq Scan vì phải kiểm tra điều kiện trên bảng. Kết quả chính xác còn phụ thuộc thống kê, cấu hình và dữ liệu tại môi trường chạy.

### 8.4. Tạo B-tree index

~~~sql
CREATE INDEX idx_events_type
ON events (event_type);

ANALYZE events;
~~~

Chạy lại:

~~~sql
EXPLAIN
SELECT event_id, user_id, occurred_at
FROM events
WHERE event_type = 'PURCHASE';
~~~

Planner có thể chọn Index Scan hoặc Bitmap Heap Scan. Nếu tỷ lệ kết quả lớn, hoặc chi phí heap fetch cao, nó vẫn có thể chọn Seq Scan. Đó là quyết định dựa trên ước lượng chi phí, không phải dấu hiệu index không hoạt động.

### 8.5. So sánh điều kiện chọn lọc cao và thấp

~~~sql
EXPLAIN
SELECT event_id, user_id, occurred_at
FROM events
WHERE event_type = 'PURCHASE';

EXPLAIN
SELECT event_id, user_id, occurred_at
FROM events
WHERE event_type = 'VIEW';
~~~

Hai truy vấn cùng dùng một cột lọc nhưng số hàng kết quả rất khác nhau. So sánh rows ước lượng và loại scan để quan sát ảnh hưởng của selectivity.

Không nên dùng SET enable_seqscan = off làm bằng chứng rằng index scan tốt hơn. Tùy chọn này chỉ hữu ích trong thí nghiệm chẩn đoán có kiểm soát; nó làm thay đổi quyết định planner và không đại diện cho kế hoạch tự nhiên.

## 9. Chỉ mục ghép, thứ tự cột và điều kiện truy vấn

### 9.1. B-tree nhiều cột

Tạo chỉ mục:

~~~sql
CREATE INDEX idx_events_user_time
ON events (user_id, occurred_at);
~~~

Chỉ mục này phù hợp với truy vấn:

~~~sql
SELECT event_id, occurred_at
FROM events
WHERE user_id = 42
  AND occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-12-02 00:00:00+00';
~~~

Với B-tree, thứ tự cột có ý nghĩa. Chỉ mục (user_id, occurred_at) thường hỗ trợ tốt điều kiện bắt đầu bằng user_id, sau đó giới hạn khoảng occurred_at. Nó không tương đương chỉ mục (occurred_at, user_id) cho mọi truy vấn.

### 9.2. Leftmost prefix

Chỉ mục (user_id, occurred_at) thường hữu ích cho:

- WHERE user_id = 42
- WHERE user_id = 42 AND occurred_at >= ...
- Truy vấn sắp xếp theo user_id, occurred_at trong điều kiện phù hợp.

Nó thường không hiệu quả tương tự khi chỉ lọc:

~~~sql
SELECT *
FROM events
WHERE occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00';
~~~

vì cột đầu tiên user_id không được giới hạn. Planner có thể chọn quét chỉ mục toàn bộ, bitmap, hoặc sequential scan tùy chi phí; không nên mặc định chỉ mục ghép này sẽ giúp truy vấn trên.

### 9.3. Chỉ mục bao phủ (covering index)

PostgreSQL cho phép thêm cột không tham gia khóa vào phần INCLUDE:

~~~sql
CREATE INDEX idx_events_user_time_cover
ON events (user_id, occurred_at)
INCLUDE (event_type);
~~~

Truy vấn chỉ lấy user_id, occurred_at, event_type có thể được index-only scan nếu điều kiện visibility cho phép:

~~~sql
SELECT user_id, occurred_at, event_type
FROM events
WHERE user_id = 42
  AND occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-12-02 00:00:00+00';
~~~

Không nên đưa mọi cột vào INCLUDE: chỉ mục lớn hơn, tốn lưu trữ và tăng chi phí INSERT/UPDATE. Chọn cột bao phủ theo workload truy vấn thực tế.

## 10. Đọc EXPLAIN và EXPLAIN ANALYZE

### 10.1. EXPLAIN: xem kế hoạch ước lượng

~~~sql
EXPLAIN
SELECT event_id, user_id, occurred_at
FROM events
WHERE user_id = 42;
~~~

EXPLAIN cho biết planner dự định thực hiện truy vấn như thế nào mà không chạy truy vấn thông thường. Một nút kế hoạch có thể hiển thị:

~~~text
Index Scan using idx_events_user_time on events
  (cost=0.42..18.60 rows=50 width=24)
  Index Cond: (user_id = 42)
~~~

Các trường quan trọng:

- cost=startup..total: chi phí ước lượng từ lúc bắt đầu đến khi xử lý hết nút.
- rows: số hàng ước lượng nút trả về.
- width: kích thước trung bình ước lượng của một hàng kết quả, theo byte.
- Index Cond: điều kiện dùng để tìm trong chỉ mục.
- Filter: điều kiện được áp dụng sau khi hàng đã được lấy ở nút đó.

Các số cost là đơn vị tương đối của planner, không phải thời gian tính bằng ms.

### 10.2. EXPLAIN ANALYZE: chạy thật và đo thực tế

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, user_id, occurred_at
FROM events
WHERE user_id = 42;
~~~

Trong PostgreSQL, ANALYZE thực thi câu truy vấn để thu thập thời gian và số hàng thực tế. BUFFERS cho biết hoạt động buffer ở các nút kế hoạch.

Đối với truy vấn SELECT trong ví dụ, dữ liệu không bị sửa. Tuy nhiên, EXPLAIN ANALYZE **thực sự chạy truy vấn**, nên trên truy vấn nặng hoặc có hàm tốn kém vẫn có thể tiêu tốn tài nguyên. Với INSERT/UPDATE/DELETE, truy vấn sẽ thực thi thao tác ghi; chỉ chạy trên dữ liệu thử nghiệm hoặc dùng transaction và rollback khi có thể kiểm soát side effect.

### 10.3. So sánh estimated rows và actual rows

Ví dụ:

~~~text
Index Scan ...
  (cost=0.42..18.60 rows=50 width=24)
  (actual time=0.030..0.080 rows=500 loops=1)
~~~

Trong ví dụ minh họa, planner ước lượng 50 hàng nhưng thực tế trả 500 hàng. Chênh lệch 10 lần có thể khiến planner chọn sai join order, scan type hoặc cách tổng hợp.

Khi thấy chênh lệch lớn:

1. Kiểm tra dữ liệu có vừa thay đổi mạnh mà chưa ANALYZE không.
2. Xem phân bố giá trị có lệch (skew) hoặc tương quan giữa các cột không.
3. Xem thống kê có đủ cho điều kiện nhiều cột không; cân nhắc extended statistics khi phù hợp.
4. Kiểm tra biểu thức lọc có làm planner khó ước lượng không.
5. Đo lại trên dữ liệu đại diện và sau khi cập nhật thống kê.

### 10.4. BUFFERS: đọc từ cache hay thiết bị?

Trong kết quả EXPLAIN (ANALYZE, BUFFERS):

- shared hit: trang đã có trong shared buffer.
- shared read: trang được nạp vào shared buffer trong quá trình truy vấn; không nhất thiết tương đương một lần đọc vật lý từ thiết bị vì còn cache ở tầng hệ điều hành hoặc lưu trữ.
- dirtied/written: liên quan đến trang bị làm bẩn hoặc ghi ra theo hoạt động của truy vấn.

Đừng kết luận shared read bằng đúng một lần truy cập đĩa vật lý. Nó mô tả hoạt động buffer của PostgreSQL; tầng lưu trữ có thể còn cache riêng.

## 11. Vì sao planner chọn quét bảng dù có index?

Một số nguyên nhân phổ biến:

1. **Bảng nhỏ:** đọc toàn bộ bảng có thể rẻ hơn đi qua index.
2. **Nhiều hàng phù hợp:** truy cập heap qua index sẽ phải chạm quá nhiều trang.
3. **Selectivity ước lượng thấp:** planner dự đoán phần lớn bảng thỏa điều kiện.
4. **Thống kê cũ hoặc thiếu:** ước lượng số hàng sai.
5. **Cột truy vấn không phù hợp với thứ tự index ghép:** điều kiện không giới hạn cột đầu.
6. **Biểu thức trên cột:** ví dụ LOWER(email) = ... nhưng chỉ có index trên email thông thường; có thể cần expression index nếu workload xứng đáng.
7. **Kiểu dữ liệu hoặc phép ép kiểu:** điều kiện khiến phép so sánh không khớp trực tiếp với index.
8. **Truy vấn cần nhiều cột:** index không bao phủ, heap fetch lớn.
9. **Cache và correlation:** planner ước lượng sequential/random page cost theo cấu hình và thống kê.
10. **LIMIT và ORDER BY:** kế hoạch có thể được chọn vì startup cost hoặc khả năng trả hàng sớm.

Ví dụ expression index:

~~~sql
CREATE INDEX idx_users_lower_email
ON users (LOWER(email));

SELECT user_id
FROM users
WHERE LOWER(email) = LOWER('An@example.test');
~~~

Chỉ mục biểu thức chỉ hữu ích khi biểu thức trong truy vấn tương thích với biểu thức được lập chỉ mục. Tạo index riêng cho mọi cách biến đổi cột sẽ làm tăng chi phí ghi và bảo trì.

## 12. Chi phí của chỉ mục không chỉ là chi phí đọc

### 12.1. Dung lượng lưu trữ

Mỗi chỉ mục là cấu trúc dữ liệu riêng, chiếm trang và dung lượng. Một bảng có nhiều index có thể tốn thêm đáng kể dung lượng ngoài dữ liệu heap.

### 12.2. Chi phí INSERT, UPDATE và DELETE

Khi chèn hàng, DBMS phải cập nhật những chỉ mục liên quan. Khi sửa cột được lập chỉ mục, mục chỉ mục có thể phải thay đổi. Khi xóa hàng, các mục index cũng cần được xử lý theo cơ chế DBMS.

Vì vậy:

- Nhiều index có thể làm INSERT/UPDATE/DELETE chậm hơn.
- Chỉ mục ít được dùng vẫn tốn dung lượng và công bảo trì.
- Cập nhật cột được INCLUDE trong PostgreSQL cũng có thể ảnh hưởng khả năng HOT update và làm phát sinh cập nhật index tùy trường hợp.
- Index cần được phân tích và bảo trì theo mức sử dụng, không chỉ tạo một lần rồi quên.

### 12.3. Chỉ mục không phải bản sao miễn phí của bảng

Nếu chỉ mục bao phủ mọi truy vấn đọc, có thể giảm heap fetch nhưng phải trả chi phí lưu trữ và cập nhật lớn hơn. Cần cân bằng:

| Mục tiêu | Lợi ích của index | Chi phí/giới hạn |
|---|---|---|
| Tìm theo khóa | Tránh quét toàn bảng. | Phải duy trì index khi dữ liệu thay đổi. |
| Lọc theo khoảng | Đi qua vùng khóa liên tiếp. | Hiệu quả phụ thuộc cột đầu và độ chọn lọc. |
| Sắp xếp | Có thể cung cấp thứ tự từ B-tree. | Hướng sort, NULL order và cột bổ sung phải tương thích. |
| Index-only | Có thể tránh đọc heap. | Cần đủ cột và visibility map phù hợp. |
| Tăng tốc báo cáo | Có thể giảm I/O và CPU lọc. | Index lớn, chi phí ghi và cập nhật thống kê. |

## 13. Bài tập thực hành và tự kiểm tra

### Bài 1. Tính selectivity

Một bảng có 2.000.000 hàng. Truy vấn trả 4.000 hàng. Selectivity là bao nhiêu?

**Đáp án:** \(4.000/2.000.000=0,002=0,2\%\). Điều kiện khớp một phần nhỏ bảng.

### Bài 2. Ước lượng số trang

Một bảng có 600.000 hàng, trung bình 100 hàng/trang. Ước lượng số trang dữ liệu?

**Đáp án:** khoảng \(600.000/100=6.000\) trang, chưa tính ảnh hưởng của header, độ rộng hàng, fill factor và khoảng trống.

### Bài 3. So sánh chi phí đơn giản

Một bảng có 8.000 trang. Giả sử đọc tuần tự tốn 1 đơn vị/trang. Index path đọc 100 trang index và 500 trang heap, mỗi trang ngẫu nhiên tốn 4 đơn vị. So sánh phần I/O theo mô hình giản lược.

**Đáp án:** Seq Scan khoảng 8.000 đơn vị; index path khoảng (100+500)×4=2.400 đơn vị. Theo giả định này index path rẻ hơn; thực tế còn phụ thuộc cache, locality và CPU.

### Bài 4. Khi nào quét tuần tự hợp lý?

Một báo cáo cần đọc 90% hàng trong bảng và lấy nhiều cột. Có nên mặc định ép dùng index scan?

**Đáp án:** không. Quét tuần tự có thể rẻ hơn vì truy cập phần lớn heap qua index gây nhiều lần đọc trang rời rạc. Hãy xem kế hoạch và đo trên dữ liệu thực.

### Bài 5. Đọc kế hoạch

Trong EXPLAIN, một nút có rows=100 nhưng EXPLAIN ANALYZE cho actual rows=20.000. Điều này gợi ý điều gì?

**Đáp án:** planner ước lượng thấp đáng kể. Kiểm tra thống kê, phân bố dữ liệu, skew, điều kiện lọc, biểu thức và extended statistics nếu phù hợp.

### Bài 6. Index Scan hay Index Only Scan?

Chỉ mục B-tree có cột (user_id, occurred_at). Truy vấn lấy thêm payload, cột này không nằm trong index. Có thể tránh heap fetch hoàn toàn bằng index-only scan không?

**Đáp án:** không thể chỉ dựa vào index hiện tại. Truy vấn cần payload, nên index không bao phủ; DBMS phải đọc heap hoặc dùng kế hoạch khác. Thêm payload vào INCLUDE có thể giúp nhưng làm index lớn và tăng chi phí ghi.

### Bài 7. Vì sao có Bitmap Heap Scan?

Một điều kiện khớp nhiều hàng, rải trên nhiều trang. Vì sao PostgreSQL có thể chọn Bitmap Heap Scan thay vì Index Scan từng hàng?

**Đáp án:** bitmap gom vị trí theo trang heap, giúp đọc các trang theo nhóm và giảm số lần truy cập ngẫu nhiên riêng lẻ. Nếu phải đọc gần hết bảng, Seq Scan vẫn có thể tốt hơn.

### Bài 8. Chỉ mục ghép

Có index (tenant_id, created_at). Truy vấn chỉ lọc created_at >= ..., không lọc tenant_id. Index có chắc chắn hữu ích không?

**Đáp án:** không. B-tree thường tận dụng tốt cột dẫn đầu; nếu bỏ qua tenant_id, planner có thể phải quét phần lớn index hoặc chọn phương án khác. Cần đánh giá truy vấn thực tế và thứ tự cột.

### Bài 9. Cache

Hai lần chạy cùng truy vấn, lần thứ hai nhanh hơn. Có thể kết luận planner đã đổi từ Seq Scan sang Index Scan không?

**Đáp án:** không. Kế hoạch có thể giống nhau nhưng trang dữ liệu đã nằm trong cache ở lần thứ hai. Cần so EXPLAIN/EXPLAIN ANALYZE, buffers và điều kiện chạy thử.

### Bài 10. Chi phí ghi

Một bảng có 12 chỉ mục nhưng ứng dụng chủ yếu INSERT. Việc thêm index có luôn cải thiện hệ thống không?

**Đáp án:** không. Mỗi index có dung lượng và chi phí duy trì khi ghi. Cần xác định index nào phục vụ truy vấn thực tế, đo read/write workload và loại bỏ index dư thừa theo quy trình an toàn.

### Bài 11. Đọc Heap Fetches

PostgreSQL chọn Index Only Scan, nhưng EXPLAIN ANALYZE cho thấy Heap Fetches: 500. Điều này có nghĩa gì?

**Đáp án:** truy vấn vẫn phải kiểm tra heap cho một số mục vì visibility map chưa cho phép xác nhận all-visible. Index Only Scan không bảo đảm mọi hàng đều tránh heap access.

### Bài 12. Thiết kế thử nghiệm

Hãy mô tả cách so sánh Seq Scan và index path cho một điều kiện lọc trên bảng lớn.

**Gợi ý đáp án:** dùng dữ liệu đại diện; chạy ANALYZE; ghi lại truy vấn và index; xem EXPLAIN; chạy EXPLAIN (ANALYZE, BUFFERS) nhiều lần có kiểm soát; so estimated/actual rows, buffers, thời gian, cache và độ phân tán dữ liệu. Không dùng enable_seqscan=off để kết luận phương án index nhanh hơn trong vận hành.

## 14. Checklist đọc một kế hoạch truy vấn

Khi xem kế hoạch, lần lượt hỏi:

1. Nút gốc trả bao nhiêu hàng và có LIMIT không?
2. Nút đọc bảng là Seq Scan, Index Scan, Bitmap Heap Scan hay Index Only Scan?
3. Điều kiện nằm trong Index Cond hay chỉ là Filter?
4. rows ước lượng có gần actual rows không?
5. Có bao nhiêu loops; một nút có bị lặp nhiều lần trong nested loop không?
6. Buffers cho thấy hit/read bao nhiêu trang?
7. Index scan có nhiều heap fetch hoặc bitmap recheck không?
8. Truy vấn cần nhiều cột hơn những gì index cung cấp không?
9. Chỉ mục ghép có thứ tự cột phù hợp điều kiện và ORDER BY không?
10. Có thống kê mới và đủ chi tiết cho dữ liệu lệch phân bố không?
11. Kế hoạch có phù hợp cả tải đọc lẫn tải ghi không?
12. Đã đo nhiều lần và dùng dữ liệu đại diện chưa?

## 15. Ghi nhớ

1. **Sequential scan** đọc các trang bảng theo thứ tự; thường hợp lý khi bảng nhỏ hoặc truy vấn cần nhiều hàng.
2. **Index scan** tìm khóa trong chỉ mục rồi có thể phải đọc các trang heap tương ứng. Ít hàng khớp không tự bảo đảm ít trang heap nếu hàng nằm rải rác.
3. **Selectivity** là tỷ lệ hàng thỏa điều kiện; độ chọn lọc, số trang, độ rộng hàng, locality, cache và CPU cùng quyết định chi phí.
4. Mô hình cơ bản so sánh chi phí đọc tuần tự toàn bảng với chi phí đọc index và các trang heap cần thiết. Đây là mô hình tư duy, không phải công thức đầy đủ của planner.
5. **Bitmap Heap Scan** gom vị trí theo trang để giảm truy cập ngẫu nhiên; **Index Only Scan** có thể tránh heap khi index bao phủ và visibility map cho phép.
6. PostgreSQL EXPLAIN cho biết kế hoạch và chi phí ước lượng; EXPLAIN ANALYZE chạy thật để đo hàng thực tế, thời gian và buffers. Cost không phải mili giây.
7. Planner có thể chọn Seq Scan dù có index vì selectivity, cache, kích thước bảng, thống kê, điều kiện cột hoặc chi phí heap fetch.
8. Chỉ mục tăng tốc một số truy vấn đọc nhưng chiếm dung lượng và làm tăng chi phí INSERT/UPDATE/DELETE. Chỉ tạo index dựa trên workload và số liệu thực tế.

## 16. Tài liệu tham khảo chính thức

1. [PostgreSQL – Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html): cách đọc kế hoạch, cost, startup/total cost, rows và actual time.
2. [PostgreSQL – Planner Cost Constants](https://www.postgresql.org/docs/current/runtime-config-query.html#RUNTIME-CONFIG-QUERY-CONSTANTS): các tham số như seq_page_cost, random_page_cost, cpu_tuple_cost và effective_cache_size.
3. [PostgreSQL – Indexes](https://www.postgresql.org/docs/current/indexes.html): tổng quan chỉ mục và cách hệ quản trị sử dụng index.
4. [PostgreSQL – Index-Only Scans and Covering Indexes](https://www.postgresql.org/docs/current/indexes-index-only-scans.html): visibility map, INCLUDE và heap fetch.
5. [PostgreSQL – Multicolumn Indexes](https://www.postgresql.org/docs/current/indexes-multicolumn.html): thứ tự cột và cách dùng chỉ mục nhiều cột.
6. [PostgreSQL – ANALYZE](https://www.postgresql.org/docs/current/sql-analyze.html): thu thập thống kê phục vụ planner.
