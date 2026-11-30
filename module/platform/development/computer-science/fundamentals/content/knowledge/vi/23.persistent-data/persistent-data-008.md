# Chỉ mục, kế hoạch truy vấn và chi phí đọc, ghi

Một truy vấn tìm một bản ghi trong bảng có hàng triệu dòng đôi khi chỉ mất vài mili giây, nhưng cũng có truy vấn chậm dù chỉ trả về một vài kết quả. Khác biệt không chỉ đến từ tốc độ CPU hay ổ đĩa. **Cấu trúc chỉ mục (index)**, **kế hoạch thực thi truy vấn (query execution plan)**, khả năng **tái sử dụng dữ liệu trong bộ nhớ đệm**, kiểu lọc, sắp xếp và số hàng thực sự phải đọc đều ảnh hưởng trực tiếp đến chi phí.

Đổi lại, mỗi chỉ mục không phải một “bản tăng tốc miễn phí”: nó chiếm dung lượng, tiêu tốn bộ nhớ đệm và thường phải được cập nhật khi bản ghi thay đổi. Một bảng có quá nhiều chỉ mục có thể đọc nhanh một số câu hỏi nhưng **ghi chậm, tốn tài nguyên và khó bảo trì**. Muốn tối ưu đúng, phải hỏi đồng thời: **dữ liệu được tổ chức thế nào, người dùng hỏi gì, cơ sở dữ liệu dự định thực hiện ra sao và thực tế đã đọc/ghi bao nhiêu?**

Bài thuộc chương **Dữ liệu bền vững** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Mục tiêu của module là xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, rồi kết nối tới cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế. Các ví dụ SQL chủ yếu sử dụng **PostgreSQL** để có một hệ quy chiếu nhất quán; đặc điểm của SQLite, MySQL, SQL Server, cơ sở dữ liệu NoSQL hoặc từng phiên bản có thể khác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **bảng dữ liệu, hàng, khóa, trang lưu trữ, chỉ mục và bộ nhớ đệm**.
2. Giải thích tại sao một truy vấn có thể chọn **sequential scan**, **index scan** hoặc **bitmap scan**.
3. Hiểu các dạng chỉ mục như **B-tree, hash, GIN, GiST, BRIN** và phạm vi ứng dụng điển hình.
4. Phân biệt **primary key, unique constraint, foreign key và index**.
5. Phân tích **selectivity, cardinality và phân phối dữ liệu** thay vì chỉ đếm số hàng trong bảng.
6. Thiết kế chỉ mục ghép theo **điều kiện lọc, thứ tự và các truy vấn cần hỗ trợ**.
7. Nêu tác động của **LIKE, toán tử, hàm trên cột, NULL và kiểu dữ liệu** đối với khả năng dùng index.
8. Giải thích **covering/index-only scan** và lý do đôi khi vẫn cần đọc bảng.
9. Đọc các thành phần chính của kế hoạch **EXPLAIN** và sự khác nhau giữa chi phí ước lượng với thời gian đo thực.
10. Hiểu những dạng **join** như nested loop, hash join và merge join.
11. Phân tích chi phí **sort, group, aggregate, pagination và truy vấn N+1**.
12. Phân biệt **logical I/O, physical I/O, page cache, shared buffers và dữ liệu trên ổ lưu trữ**.
13. Hiểu **read amplification, write amplification, index maintenance, WAL và MVCC** ở mức nền tảng.
14. Giải thích vì sao thêm một chỉ mục có thể khiến **INSERT, UPDATE, DELETE** và công việc bảo trì tốn hơn.
15. Dùng **EXPLAIN (ANALYZE, BUFFERS)** có kiểm soát để kiểm tra giả thuyết hiệu năng.
16. Áp dụng chiến lược đo **trước – thay đổi – đo sau** với dữ liệu và điều kiện thực tế.
17. Phân tích chi phí dữ liệu và đường truy vấn của một nền tảng học tập.
18. Đề xuất cách giảm tải **CPU, RAM, ổ lưu trữ và mạng** mà vẫn duy trì tính đúng và độ bền dữ liệu.
19. Nhận diện các trường hợp index không có lợi hoặc dữ liệu thống kê làm planner dự đoán sai.
20. Giải thích lựa chọn và đánh đổi bằng bằng chứng thay vì quy tắc “cứ thêm index là nhanh”.

## 2. Dữ liệu bền vững khác dữ liệu trong RAM

**Dữ liệu bền vững (persistent data)** thường được lưu ở một hệ thống lưu trữ có khả năng tồn tại qua việc chương trình dừng và khởi động lại, chẳng hạn các tệp trên SSD/HDD được hệ quản trị cơ sở dữ liệu sử dụng.

RAM của tiến trình và bộ nhớ đệm hệ điều hành có thể giữ **bản sao đang hoạt động** của dữ liệu, nhưng không thay thế toàn bộ cơ chế bảo đảm độ bền.

~~~mermaid
flowchart LR
    APP["Ứng dụng / API"] --> DB["Database engine"]
    DB <--> CACHE["Buffer pool / shared buffers"]
    CACHE <--> DISK["Tệp dữ liệu và chỉ mục trên SSD/HDD"]
    DB --> WAL["Transaction log / WAL"]
    WAL --> DISK
~~~

Đây là sơ đồ khái niệm. Một DBMS có thể tương tác thêm với **page cache** của OS, direct I/O, checkpoint, hệ thống lưu trữ phân tán hoặc cơ chế riêng.

### 2.1. Bảng không đồng nghĩa một mảng Python trong RAM

Một bảng lớn có thể gồm nhiều trang lưu trên thiết bị. Cơ sở dữ liệu đưa những trang cần thiết vào bộ đệm khi truy vấn hoặc cập nhật.

### 2.2. Chỉ mục cũng là dữ liệu bền vững

Index không chỉ là bộ từ điển ở RAM: nó thường có **cấu trúc lưu trữ riêng**, được DBMS cập nhật, ghi log và phục hồi theo cơ chế tương ứng.

### 2.3. Sự khác nhau quan trọng

Một phép tra trong dictionary Python đang ở RAM thường có bối cảnh chi phí rất khác với tra B-tree rồi lấy dữ liệu từ SSD qua nhiều tầng bộ đệm và transaction.

## 3. Mô hình bảng, hàng và khóa

Ví dụ một nền tảng học tập lưu thông tin khóa học:

~~~sql
CREATE TABLE courses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Các thành phần:

| Thành phần | Ý nghĩa |
| --- | --- |
| Bảng courses | Tập những bản ghi khóa học |
| Hàng (row) | Một khóa học |
| Cột id | Định danh nội bộ |
| Cột slug | Định danh dễ đọc, không được trùng |
| Khóa chính | Xác định duy nhất một hàng theo schema |
| Unique | Ngăn một số dạng dữ liệu trùng theo quy tắc của DBMS |
| created_at | Thời điểm tạo theo kiểu dữ liệu thời gian có múi giờ |

### 3.1. Primary key có liên quan tới chỉ mục

Trong PostgreSQL, khai báo **PRIMARY KEY** hoặc **UNIQUE** điển hình tạo một unique B-tree index tương ứng để thực thi ràng buộc.

Điều này **không có nghĩa mọi hệ quản trị lưu bảng theo thứ tự khóa chính**. Chẳng hạn PostgreSQL thông thường không tự tổ chức heap table theo thứ tự vật lý của primary key.

### 3.2. Foreign key không đồng nghĩa tự tạo index ở phía tham chiếu

PostgreSQL không tự động tạo index cho **cột foreign key ở bảng tham chiếu** chỉ vì có ràng buộc FK. Với các truy vấn hoặc thao tác xóa/cập nhật ở bảng cha, index thích hợp trên FK có thể rất quan trọng.

### 3.3. Ràng buộc là tính đúng; index là cấu trúc truy cập

Unique constraint yêu cầu **không vi phạm tính duy nhất**; index được engine dùng để thực thi hoặc tăng tốc theo kiến trúc. Đừng xem việc thêm một index không unique là thay thế cho unique constraint.

## 4. Một truy vấn SQL được xử lý như thế nào?

Xem câu lệnh:

~~~sql
SELECT id, title
FROM courses
WHERE status = 'published'
ORDER BY created_at DESC
LIMIT 20;
~~~

Các giai đoạn khái niệm:

1. **Parse:** phân tích cú pháp SQL.
2. **Validate/bind:** xác định bảng, cột, kiểu và quyền.
3. **Rewrite/transform:** áp dụng những biến đổi ngữ nghĩa phù hợp.
4. **Optimize/plan:** tạo hoặc so sánh các phương án thực thi.
5. **Execute:** đọc dữ liệu, lọc, join, sort và tạo kết quả.
6. **Return:** serialize dữ liệu trả về qua giao thức kết nối database.

~~~mermaid
flowchart TD
    SQL["SQL statement"] --> PARSE["Parser / analyzer"]
    PARSE --> OPT["Query planner / optimizer"]
    OPT --> PLAN["Execution plan"]
    PLAN --> EXEC["Executor"]
    EXEC --> IO["Buffer/cache và storage"]
    EXEC --> OUT["Result rows"]
~~~

### 4.1. SQL mô tả kết quả, không nhất thiết mô tả đường đi

Câu SQL nói **cần những hàng nào**, còn engine thường tự quyết định quét bảng, dùng index, sắp xếp hoặc cách thực hiện join.

### 4.2. Kế hoạch là một lựa chọn có điều kiện

Cùng một câu SQL có thể được thực hiện bằng kế hoạch khác nhau khi số hàng, thống kê, tham số, index, cấu hình hoặc trạng thái hệ thống thay đổi.

### 4.3. Chi phí có nhiều thành phần

- CPU đánh giá predicate, so sánh khóa, hash và serialize.
- RAM cho buffer, hash table và sort.
- I/O đọc những trang chưa ở cache, ghi log và các tệp tạm.
- Truyền kết quả qua mạng.
- Chờ lock/transaction hoặc chờ pool kết nối.

Không nên coi thời gian thực thi chỉ là “thời gian CPU chạy SQL”.

## 5. Trang dữ liệu và số lượng I/O

DBMS thường tổ chức dữ liệu theo **page/block**. PostgreSQL thường dùng block 8 KiB trong những bản dựng thông dụng, nhưng kích thước có thể phụ thuộc cấu hình bản dựng và hệ quản trị.

Ví dụ đọc một hàng không có sẵn trong cache có thể cần đọc cả **trang dữ liệu** chứa hàng đó.

~~~text
Page 1: [row A][row B][row C] ...
Page 2: [row D][row E] ...
Page 3: [row F][row G] ...
~~~

### 5.1. Đọc một cột không nhất thiết chỉ đọc byte của cột ấy

Khi truy cập dữ liệu row-oriented, engine thường phải lấy những trang liên quan; truy cập từng trường có thể bao gồm overhead tuple, metadata và cơ chế lưu giá trị lớn.

### 5.2. Page cache quan trọng

Nếu trang đã nằm trong bộ đệm database hoặc cache của hệ điều hành, lần truy cập tiếp theo có thể tránh được một lượt đọc SSD vật lý.

### 5.3. Physical I/O khác logical I/O

Một truy vấn có thể “đọc” nhiều page ở mức logic nhưng phần lớn được phục vụ từ RAM. Vì thế cần đo cả **buffer hits/reads** và thời gian, không suy trực tiếp “1000 page accesses = 1000 SSD reads”.

## 6. Sequential scan: đọc theo bảng

**Sequential scan** quét tuần tự những trang/hàng của bảng theo đường truy cập của engine rồi đánh giá predicate.

~~~sql
SELECT COUNT(*)
FROM courses
WHERE status = 'published';
~~~

Nếu phần lớn bảng có status published, quét tuần tự có thể hợp lý.

### 6.1. Ưu điểm của sequential scan

- Đọc nhiều dữ liệu có tính tuần tự.
- Tránh một số lượt tìm ngẫu nhiên qua index và heap.
- Có thể phù hợp khi predicate ít chọn lọc.
- Không phụ thuộc vào việc phải có một index cho mọi trường.

### 6.2. Nhược điểm

Nếu bảng có 50 triệu hàng và chỉ cần một hàng theo định danh, quét toàn bảng có thể đọc quá nhiều trang.

### 6.3. Không gọi Seq Scan là dấu hiệu sai tuyệt đối

Một **Seq Scan** trên bảng vài chục hàng hoặc khi cần gần như toàn bộ bảng có thể rẻ hơn đường đi qua index. Planner có quyền chọn Seq Scan ngay cả khi index tồn tại.

### 6.4. Một mô hình Big-O đơn giản

Với N hàng và chi phí đánh giá hằng số theo mô hình giản lược, số hàng phải xem có thể là O(N). Nhưng **thời gian thực** phụ thuộc số trang, cache, độ rộng hàng, vectorization, I/O và năng lực song song.

## 7. Chỉ mục (index) là gì?

Index là một cấu trúc dữ liệu phụ giúp engine **tìm hoặc truy cập những hàng liên quan mà không nhất thiết quét toàn bộ bảng**.

Một cách hình dung:

~~~text
Bảng:
[id=7, slug="cs-basic", ...]
[id=8, slug="networks", ...]
[id=9, slug="os-intro", ...]

Index trên slug (minh họa):
"cs-basic" -> vị trí hàng liên quan
"networks" -> vị trí hàng liên quan
"os-intro" -> vị trí hàng liên quan
~~~

### 7.1. Index là đường đi, không phải bản sao toàn bảng luôn đủ dùng

Index có thể chứa khóa, con trỏ tới vị trí hàng và những dữ liệu bổ sung. Nếu câu truy vấn cần cột không có trong index, engine có thể phải lấy thêm dữ liệu ở heap/table.

### 7.2. Đánh đổi cơ bản

- **Đọc:** tìm nhanh hơn với một số truy vấn.
- **Ghi:** phải bảo trì cấu trúc khi dữ liệu thay đổi.
- **Dung lượng:** có thêm dữ liệu và metadata.
- **Buffer:** index cạnh tranh RAM với những trang dữ liệu khác.
- **Vận hành:** rebuild/reindex, thống kê, giám sát và backup có thể bị ảnh hưởng.

### 7.3. Không có index “cho mọi query”

Một index trên slug không tự tối ưu điều kiện tìm theo category, ORDER BY created_at hoặc truy vấn full-text.

## 8. B-tree: cấu trúc chỉ mục thông dụng

**B-tree** là họ cây tìm kiếm cân bằng dùng các node chứa nhiều khóa và nhánh, phù hợp với dữ liệu lưu trên trang.

~~~text
                    [M]
                 /        \
            [C, G]        [T, X]
          /   |   \      /   |   \
        ...  ...  ...  ...  ...  ...
~~~

Đây là sơ đồ ý tưởng, không phải biểu diễn format page của PostgreSQL.

### 8.1. Vì sao node có nhiều khóa?

Một trang có thể chứa nhiều khóa và tham chiếu, nên chỉ cần một số cấp cây nhỏ để định vị dữ liệu trong tập rất lớn. Điều này giúp giảm số lượt truy cập trang theo chiều cao cây.

### 8.2. Những thao tác thường hỗ trợ

B-tree phù hợp cho nhiều kiểu điều kiện:

- Bằng: **id = 42**.
- So sánh khoảng: **created_at >= timestamp**.
- Tìm theo tiền tố của khóa tổng hợp.
- Hỗ trợ một số ORDER BY theo thứ tự index.
- Tìm min/max hoặc giới hạn một số hàng đầu theo thiết kế.

### 8.3. Chi phí Big-O chỉ là mô hình

Với N khóa và chiều cao h, tìm kiếm trong B-tree thường có số cấp O(log N). Nhưng thời gian thực còn phụ thuộc số trang cần chạm, cache, số hàng khớp và có cần truy cập bảng hay không.

### 8.4. Index không chỉ có công việc tìm khóa

Một truy vấn trả 500.000 hàng vẫn phải chuyển hoặc xử lý nhiều hàng ngay cả khi điểm bắt đầu được xác định nhanh nhờ B-tree.

## 9. Index scan và heap fetch

Ví dụ:

~~~sql
CREATE INDEX courses_created_at_idx
ON courses (created_at);
~~~

Câu truy vấn:

~~~sql
SELECT id, title
FROM courses
WHERE created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00';
~~~

Planner có thể cân nhắc **Index Scan** nếu chỉ một phần nhỏ bảng phù hợp.

~~~text
B-tree index
  -> tìm vùng created_at phù hợp
  -> lấy thông tin tham chiếu hàng
  -> tới trang heap nếu cần id, title hoặc kiểm tra visibility
  -> trả kết quả
~~~

### 9.1. Vì sao index scan có thể phải đọc nhiều nơi?

Nếu các hàng khớp nằm rải rác trên nhiều heap pages, engine có thể phải thực hiện nhiều lượt truy cập trang với tính cục bộ kém.

### 9.2. Chọn lọc cao hay thấp?

Nếu predicate chỉ lấy **10 hàng trong 10 triệu**, index thường có lợi. Nếu lấy **9 triệu trong 10 triệu**, quét tuần tự có thể rẻ hơn.

Đây là **nguyên tắc định tính**, không phải ngưỡng cố định như “dưới 10% mới dùng index”.

### 9.3. Heap tuple và MVCC

PostgreSQL thường cần xác định phiên bản hàng có **visible** với snapshot của truy vấn hay không. Một số đường truy cập có thể cần kiểm tra trang heap vì visibility, kể cả khi index đã tìm thấy khóa.

## 10. Bitmap index scan và bitmap heap scan

Với lượng kết quả trung bình hoặc nhiều điều kiện, PostgreSQL có thể chọn đường **Bitmap Index Scan → Bitmap Heap Scan**.

Ví dụ:

~~~sql
SELECT id, title
FROM courses
WHERE category = 'development'
  AND created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00';
~~~

Một kế hoạch có thể:

1. Dùng index tìm các vị trí hàng phù hợp.
2. Tạo bitmap những trang/vị trí liên quan.
3. Đọc heap pages theo cách gom nhóm tốt hơn.
4. Kiểm tra predicate và visibility để trả hàng.

### 10.1. Bitmap giúp gì?

Thay vì truy cập heap theo thứ tự các index entries phân tán, engine có thể **gom các trang cần đọc** và giảm một phần I/O ngẫu nhiên.

### 10.2. BitmapAnd và BitmapOr

PostgreSQL có thể kết hợp kết quả nhiều index thông qua các bitmap operations cho điều kiện AND/OR thích hợp.

### 10.3. Không tự kết luận bitmap luôn nhanh

Bitmap có chi phí tạo bitmap, sử dụng bộ nhớ và đọc heap; một index scan trực tiếp hoặc seq scan có thể tốt hơn theo số hàng và điều kiện.

## 11. Độ chọn lọc (selectivity) và cardinality

**Cardinality** thường liên quan số lượng phần tử/hàng hoặc số giá trị phân biệt trong một tập dữ liệu, tùy ngữ cảnh.

**Selectivity** mô tả tỷ lệ hàng thỏa một điều kiện. Một mô hình:

\[
s=\frac{\text{số hàng thỏa điều kiện}}{\text{tổng số hàng}}.
\]

Ví dụ bảng có 1.000.000 hàng:

- id = 42 trả một hàng → \(s\approx 10^{-6}\).
- status = published trả 850.000 hàng → \(s=0.85\).

### 11.1. Vì sao ảnh hưởng planner?

Công cụ tối ưu cần ước lượng **số hàng đầu ra** để so sánh chi phí giữa index scan, seq scan, join hay sort.

### 11.2. Phân phối không đồng đều

Giả sử 95% bản ghi thuộc status published và 5% draft. Giả định “hai giá trị nên mỗi bên 50%” sẽ sai nghiêm trọng.

### 11.3. Null và giá trị phân biệt

Số lượng NULL, số giá trị phân biệt và tần suất của các giá trị phổ biến ảnh hưởng khả năng planner ước lượng.

### 11.4. Selectivity không quyết định mọi thứ

Một query lấy 1% hàng nhưng cần fetch các cột lớn nằm rải rác vẫn có thể đắt hơn kỳ vọng. Ngược lại, một query quét nhiều index entries mà không cần heap có thể rẻ.

## 12. Thống kê của bộ tối ưu

Planner thường sử dụng thông tin thống kê về dữ liệu để dự đoán số hàng và chi phí.

Trong PostgreSQL:

~~~sql
ANALYZE courses;
~~~

Lệnh này cập nhật thống kê planner theo cơ chế phù hợp. Thực tế PostgreSQL còn có **autovacuum/analyze** và cơ chế thống kê tự động.

### 12.1. Thống kê có thể chứa gì?

Tùy DBMS và loại cột:

- Số hàng ước lượng.
- Số giá trị phân biệt.
- Tỷ lệ NULL.
- Tần suất những giá trị phổ biến.
- Phân phối/histogram các giá trị.
- Thông tin tương quan giữa thứ tự cột và thứ tự lưu trữ.

### 12.2. Tại sao planner có thể chọn sai?

- Bảng vừa tăng nhanh nhưng thống kê chưa cập nhật.
- Phân phối dữ liệu bị lệch.
- Hai cột có tương quan mạnh nhưng planner giả định độc lập.
- Tham số truy vấn thay đổi selectivity.
- Một số predicate/hàm khó ước lượng.

### 12.3. Extended statistics

PostgreSQL hỗ trợ các loại **extended statistics** cho nhóm cột trong một số trường hợp, giúp planner ước lượng tốt hơn khi các cột có quan hệ.

Ví dụ:

~~~sql
CREATE STATISTICS courses_category_status_stats
ON category, status
FROM courses;

ANALYZE courses;
~~~

Đây là ví dụ khả năng. Lợi ích phụ thuộc truy vấn, loại thống kê và phiên bản PostgreSQL.

### 12.4. Không chỉ tạo index rồi bỏ mặc

Nếu số hàng ước lượng sai nhiều, cần kiểm tra thống kê và dạng truy vấn trước khi thêm chỉ mục.

## 13. Chỉ mục một cột

Một chỉ mục đơn giản:

~~~sql
CREATE INDEX courses_status_idx
ON courses (status);
~~~

Câu truy vấn:

~~~sql
SELECT id, title
FROM courses
WHERE status = 'draft';
~~~

Nếu draft hiếm, index có thể giúp.

### 13.1. Khi nào ít ích lợi?

Nếu **status='published'** chiếm gần toàn bộ bảng, planner có thể không dùng index trên status vì đường vào heap tốn hơn quét tuần tự.

### 13.2. Cột ít giá trị phân biệt

Một cột boolean hoặc status hai giá trị có thể có selectivity thấp ở những giá trị phổ biến. Điều đó không có nghĩa **mọi chỉ mục trên boolean đều vô dụng**; index một phần hoặc query cụ thể vẫn có thể có giá trị.

### 13.3. Tránh thêm index theo cảm tính

Nếu ứng dụng không có truy vấn lọc theo status hoặc bảng rất nhỏ, chỉ mục có thể làm tăng chi phí ghi mà không giúp hiệu năng đáng kể.

## 14. Chỉ mục ghép (composite/multicolumn index)

Giả sử người học thường xem khóa học đã xuất bản theo category, mới nhất trước:

~~~sql
SELECT id, title, created_at
FROM courses
WHERE category = 'development'
  AND status = 'published'
ORDER BY created_at DESC
LIMIT 20;
~~~

Một index ứng viên:

~~~sql
CREATE INDEX courses_feed_idx
ON courses (category, status, created_at DESC);
~~~

### 14.1. Thứ tự cột quan trọng

B-tree index trên **(category, status, created_at)** có thứ tự khóa theo category trước, rồi status, rồi created_at.

Điều kiện equality trên các cột đầu và range/order ở cột tiếp theo thường có thể giúp index scan hiệu quả.

### 14.2. Quy tắc leftmost prefix là mô hình cơ bản

Với (A, B, C), các điều kiện trên **A** thường tận dụng tốt phần đầu của index; điều kiện chỉ trên C thường khó khai thác đường tìm trực tiếp tương tự.

Tuy nhiên khả năng của planner, **skip scan**, bitmap và phiên bản PostgreSQL có thể làm tình huống phức tạp hơn. Không nên biến “leftmost prefix” thành luật tuyệt đối rằng mọi truy vấn thiếu A không thể dùng index.

### 14.3. Equality trước, range sau: một heuristic

Thường đặt các điều kiện bằng nhau ở đầu, sau đó là range/order phù hợp. Nhưng cấu trúc tối ưu cuối cùng còn phụ thuộc **điều kiện truy vấn, ORDER BY, phân phối dữ liệu và các index sẵn có**.

### 14.4. Không có quy tắc cứng “cột chọn lọc nhất luôn đứng trước”

Nếu truy vấn luôn có equality trên cả A và B, lựa chọn thứ tự còn phụ thuộc các truy vấn khác, ORDER BY và khả năng tái sử dụng prefix. Nên so sánh kế hoạch thật.

## 15. Index hỗ trợ ORDER BY và LIMIT

Truy vấn:

~~~sql
SELECT id, title, created_at
FROM courses
WHERE category = 'development'
ORDER BY created_at DESC
LIMIT 20;
~~~

Index ứng viên:

~~~sql
CREATE INDEX courses_category_created_idx
ON courses (category, created_at DESC);
~~~

Với một category cố định, index có thể cung cấp những hàng đầu theo thời gian giảm dần mà không cần sort toàn bộ kết quả.

### 15.1. LIMIT thay đổi bài toán

Nếu chỉ cần 20 hàng đầu, engine có thể **dừng sớm** khi đường index cung cấp đúng thứ tự và điều kiện.

### 15.2. ORDER BY nhiều cột

Để kết quả ổn định giữa các hàng có cùng created_at, thêm tie-breaker:

~~~sql
SELECT id, title, created_at
FROM courses
WHERE category = 'development'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Một index ứng viên:

~~~sql
CREATE INDEX courses_category_page_idx
ON courses (category, created_at DESC, id DESC);
~~~

### 15.3. Index không xóa mọi chi phí sắp xếp

Nếu query ORDER BY biểu thức khác, điều kiện trên prefix không phù hợp, hoặc planner ước lượng quét quá nhiều hàng, sort vẫn có thể cần thiết.

### 15.4. Phải quan sát cả độ rộng row

LIMIT 20 nhưng mỗi row chứa một JSON blob rất lớn vẫn có thể tốn đáng kể để đọc và truyền. Hãy chọn cột cần thiết.

## 16. Chỉ mục với điều kiện phạm vi

Ví dụ:

~~~sql
SELECT id, created_at
FROM courses
WHERE created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND created_at < TIMESTAMPTZ '2027-01-01 00:00:00+00';
~~~

Một B-tree index trên created_at có thể giúp giới hạn vùng khóa cần đọc.

### 16.1. Tránh lọc bằng cách biến đổi không cần thiết trên cột

Ví dụ:

~~~sql
SELECT id
FROM courses
WHERE EXTRACT(YEAR FROM created_at) = 2026;
~~~

Biểu thức trên có thể khiến index thông thường trên created_at **không được khai thác để giới hạn range** theo cách đơn giản, trừ khi có expression index phù hợp hoặc planner có biến đổi tương đương.

### 16.2. Dùng khoảng nửa mở

Cách lọc:

~~~sql
WHERE created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
  AND created_at < TIMESTAMPTZ '2027-01-01 00:00:00+00'
~~~

giúp biểu diễn khoảng thời gian liên tục mà không cần giả định “thời điểm cuối cùng” của ngày/giây. Thời gian và múi giờ cần đúng hợp đồng dữ liệu.

### 16.3. Một index có thể phục vụ nhiều khoảng

Điều kiện >, >=, <, <= và BETWEEN thường có đường truy cập phù hợp với B-tree, nhưng độ lớn khoảng quyết định lợi ích.

## 17. Index đa cột và điều kiện vừa equality vừa range

Ví dụ có bảng enrollments:

~~~sql
CREATE TABLE enrollments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL REFERENCES courses(id),
    state TEXT NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (student_id, course_id)
);
~~~

Truy vấn:

~~~sql
SELECT course_id, enrolled_at
FROM enrollments
WHERE student_id = 123
  AND state = 'active'
  AND enrolled_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
ORDER BY enrolled_at DESC;
~~~

Index ứng viên:

~~~sql
CREATE INDEX enrollments_student_state_time_idx
ON enrollments (student_id, state, enrolled_at DESC);
~~~

### 17.1. Vì sao không thêm index trên mọi cột riêng?

Ba chỉ mục đơn cột có thể hỗ trợ một số kế hoạch bitmap, nhưng một index ghép sắp theo đúng prefix có thể giảm công việc lọc/sort cho **mẫu truy vấn mục tiêu**.

### 17.2. Unique index sẵn có cũng cần tính

Ràng buộc UNIQUE(student_id, course_id) thường đã có một index tương ứng. Thêm index ghép khác cần chứng minh lợi ích đủ lớn để bù chi phí lưu/ghi.

### 17.3. Một index hỗ trợ một workload, không phải một câu lệnh duy nhất

Nên nhóm các truy vấn thường gặp để tìm ít index nhất mà đạt mục tiêu, thay vì thêm index mới cho từng truy vấn một cách máy móc.

## 18. Covering index, INCLUDE và index-only scan

Một truy vấn:

~~~sql
SELECT id, title
FROM courses
WHERE slug = 'cs-basic';
~~~

Nếu index chỉ chứa slug, engine có thể cần tới heap để lấy title.

PostgreSQL hỗ trợ **INCLUDE** để giữ một số cột không thuộc khóa tìm kiếm trong index:

~~~sql
CREATE INDEX courses_slug_covering_idx
ON courses (slug) INCLUDE (id, title);
~~~

### 18.1. Key column khác included column

- **slug** là khóa định vị/thứ tự của B-tree.
- **id, title** là những giá trị đi kèm có thể phục vụ phần trả kết quả.

### 18.2. Không bảo đảm index-only scan trong mọi lần chạy

PostgreSQL dùng MVCC. Dù đủ cột trong index, engine có thể vẫn cần truy cập heap để xác định **visibility** nếu trạng thái trang chưa cho phép bỏ qua bước ấy. Visibility map là một yếu tố quan trọng.

### 18.3. INCLUDE có chi phí

Included columns làm index to hơn, ảnh hưởng dung lượng, cache và thao tác ghi. Một cột text rất lớn có thể không phù hợp vì giới hạn kích thước index tuple/page và hiệu quả lưu trữ.

### 18.4. Tránh tạo index trùng vô ích

Trong schema mẫu, slug đã là UNIQUE và thường có một index. Thêm một index khác trùng prefix cần cân nhắc: có thể thay thế hoặc thiết kế lại index/ràng buộc nếu phù hợp, **không tự xóa unique index do constraint sở hữu** mà chưa xử lý ràng buộc.

## 19. Partial index: chỉ đánh chỉ mục phần dữ liệu cần thiết

Nếu đa số bản ghi enrollment đã kết thúc, nhưng ứng dụng thường tìm những enrollment **đang active**, có thể cân nhắc **partial index**:

~~~sql
CREATE INDEX enrollments_active_student_time_idx
ON enrollments (student_id, enrolled_at DESC)
WHERE state = 'active';
~~~

Index này chỉ chứa các hàng thỏa predicate **state = 'active'** theo cơ chế DBMS.

### 19.1. Lợi ích

- Kích thước có thể nhỏ hơn index toàn bảng.
- Tập khóa quan trọng cho query mục tiêu có thể dễ nằm trong RAM.
- Giảm một phần chi phí bảo trì cho những hàng không thuộc predicate.

### 19.2. Query phải phù hợp predicate

~~~sql
SELECT id, course_id
FROM enrollments
WHERE student_id = 123
  AND state = 'active'
ORDER BY enrolled_at DESC;
~~~

Planner có thể sử dụng partial index nếu suy ra query đáp ứng điều kiện index. Query thiếu state='active' có thể không được phục vụ đầy đủ bằng index này.

### 19.3. Parameter hóa và khả năng suy luận

Với prepared statement chứa **state = $1**, planner có thể không chứng minh được điều kiện phù hợp partial index trong một số dạng **generic plan**. Cần đo với kiểu lập kế hoạch và tham số thực tế.

### 19.4. Rủi ro thay đổi trạng thái

Khi bản ghi đổi từ active sang completed, index entries có thể cần thay đổi. Partial index không miễn phí cho UPDATE làm hàng đi vào hoặc rời khỏi predicate.

## 20. Expression index và những predicate dùng hàm

Một truy vấn tìm người dùng không phân biệt hoa/thường có thể dùng:

~~~sql
SELECT id
FROM users
WHERE lower(email) = lower('Student@Example.com');
~~~

Với một bảng users có cột email, một **expression index** phù hợp trong PostgreSQL có thể là:

~~~sql
CREATE INDEX users_lower_email_idx
ON users (lower(email));
~~~

### 20.1. Vì sao index thường có thể chưa đủ?

Index thông thường trên **email** sắp theo giá trị email gốc. Điều kiện truy vấn trên **lower(email)** dùng một biểu thức khác; optimizer không mặc nhiên coi nó tương đương một range đơn giản trên email.

### 20.2. Expression index lưu kết quả biểu thức

Engine duy trì kết quả biểu thức trong index theo định nghĩa DBMS; khi dữ liệu cột nguồn đổi, chi phí đánh giá và bảo trì cũng có thể tăng.

### 20.3. Điều kiện đối với biểu thức

PostgreSQL có yêu cầu về tính chất các hàm dùng trong index expression/predicate, chẳng hạn tính **immutable** khi phù hợp. Không thể đưa bất kỳ hàm phụ thuộc thời điểm hoặc trạng thái ngoài nào vào index một cách tùy ý.

### 20.4. Cân nhắc chuẩn hóa dữ liệu

Với email, username hoặc mã định danh, cần định nghĩa chính xác semantics case-folding/collation và chính sách uniqueness. **lower() không tự giải quyết mọi quy tắc Unicode, quốc tế hóa hay xác minh email**.

## 21. LIKE, tiền tố và tìm kiếm toàn văn

Không phải mọi tìm kiếm chuỗi có cùng cấu trúc truy cập.

~~~sql
-- Truy vấn theo tiền tố:
SELECT id FROM courses WHERE title LIKE 'Data%';

-- Truy vấn chứa ở bất kỳ vị trí:
SELECT id FROM courses WHERE title LIKE '%Data%';
~~~

### 21.1. Tiền tố có thể khai thác B-tree trong điều kiện phù hợp

Với cấu hình collation và operator class phù hợp, truy vấn dạng **'Data%'** có thể sử dụng một range/index phù hợp.

Trong PostgreSQL, tùy collation và yêu cầu, có thể xét operator class như **text_pattern_ops**:

~~~sql
CREATE INDEX courses_title_pattern_idx
ON courses (title text_pattern_ops);
~~~

### 21.2. Leading wildcard thường khó dùng B-tree như range

Truy vấn **LIKE '%Data%'** không xác định tiền tố cố định để tìm range trong B-tree theo cách thông thường.

### 21.3. Tìm kiếm chứa từ hoặc fuzzy search

PostgreSQL có extension **pg_trgm**, thường được dùng với GIN/GiST cho tìm kiếm mẫu hoặc tương tự chuỗi trong những điều kiện thích hợp.

Ví dụ minh họa tính năng, không tự động chạy nếu extension chưa được quản trị cho phép:

~~~sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX courses_title_trgm_idx
ON courses USING GIN (title gin_trgm_ops);
~~~

### 21.4. Full-text search có ngữ nghĩa riêng

Tìm từ, stemming và ngôn ngữ có thể cần **tsvector/tsquery** hoặc công cụ tìm kiếm chuyên biệt. B-tree, trigram và full-text index **không có cùng loại matching**, nên không thay thế nhau máy móc.

## 22. Các loại index khác và mục tiêu truy cập

PostgreSQL hỗ trợ nhiều **index access methods**, mỗi loại có điểm mạnh và giới hạn riêng.

| Loại | Điểm mạnh/ý tưởng | Ví dụ thường gặp |
| --- | --- | --- |
| **B-tree** | So sánh equality, range, ordering | ID, thời gian, mã |
| **Hash** | Tra equality theo cơ chế hash | Một số workload equality đặc biệt |
| **GIN** | Inverted index cho nhiều khóa trên một đối tượng | Array, jsonb, full-text |
| **GiST** | Framework chỉ mục cho các predicate đặc biệt | Không gian, range, tương tự |
| **SP-GiST** | Cấu trúc phân vùng không gian/trie theo operator class | Một số loại dữ liệu phân bố phù hợp |
| **BRIN** | Tóm tắt dải trang vật lý | Bảng lớn theo thời gian có tính tương quan |
| **Bloom extension** | Chỉ mục xác suất theo extension | Một số tổ hợp điều kiện, với false positives |

### 22.1. Không chỉ nhìn tên loại index

Việc loại index có hỗ trợ toán tử cụ thể phụ thuộc **operator class**, kiểu dữ liệu và phiên bản hệ thống.

### 22.2. GIN cho JSON/array

~~~sql
CREATE TABLE lesson_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload JSONB NOT NULL
);

CREATE INDEX lesson_events_payload_gin_idx
ON lesson_events USING GIN (payload);
~~~

Index này có thể giúp những truy vấn **jsonb operators** phù hợp. Không được giả định mọi phép so sánh JSON hoặc mọi cách truy cập khóa nested đều dùng index giống nhau.

### 22.3. Hash index không đương nhiên ưu việt hơn B-tree cho equality

B-tree cũng hỗ trợ equality hiệu quả và thường linh hoạt hơn cho range/ordering. Cần benchmark trước khi chọn hash index chỉ vì bài toán có dấu bằng.

## 23. BRIN: index nhỏ cho dữ liệu lớn có tương quan vị trí

Giả sử bảng event append theo thời gian, hàng cũ được lưu gần các hàng có timestamp tương tự.

~~~sql
CREATE TABLE access_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL
);
~~~

Một index ứng viên:

~~~sql
CREATE INDEX access_events_time_brin_idx
ON access_events USING BRIN (occurred_at);
~~~

### 23.1. Cách nghĩ về BRIN

Thay vì lưu một entry chi tiết cho từng hàng như B-tree thông dụng, BRIN lưu **thông tin tóm tắt theo các dải block**, như min/max phù hợp với operator class.

### 23.2. Khi nào có lợi?

- Bảng cực lớn.
- Dữ liệu có thứ tự vật lý tương quan tốt với cột lọc.
- Query tìm khoảng thời gian vừa đủ hẹp.
- Muốn index nhỏ và chi phí cập nhật tương đối thấp theo đặc tính của BRIN.

### 23.3. Tại sao có thể còn phải đọc nhiều trang?

BRIN là **lossy** theo nghĩa các dải block được chọn có thể chứa hàng không thỏa predicate; executor cần đọc/kiểm tra lại dữ liệu.

### 23.4. Khi dữ liệu phân tán ngẫu nhiên

Nếu timestamp gần như ngẫu nhiên trên mọi block, tóm tắt min/max có thể rất rộng, BRIN ít giúp loại bỏ trang. B-tree có thể phù hợp hơn.

## 24. Hash, B-tree và LSM-tree ở cấp thiết kế lưu trữ

Không phải cơ sở dữ liệu nào cũng có cùng cấu trúc cho mọi hoạt động đọc/ghi.

### 24.1. B-tree

Cây cân bằng lưu khóa có thứ tự, hỗ trợ truy vấn phạm vi và truy cập theo thứ tự.

### 24.2. Hash-based access

Tra khóa equality với hash, hữu ích trong những ngữ cảnh nhất định nhưng không tự hỗ trợ **range scan theo thứ tự** như B-tree.

### 24.3. LSM-tree

**Log-Structured Merge-tree (LSM-tree)** là họ thiết kế thường dùng trong một số hệ key-value/NoSQL. Ghi mới có thể được thu nhận vào cấu trúc bộ nhớ/log, rồi được **flush và compact** thành những run trên thiết bị lưu trữ.

~~~text
Ghi -> Memtable / write log
           |
           v
       Flush to disk
           |
           v
       SSTable runs
           |
           v
        Compaction
~~~

### 24.4. Đánh đổi của LSM

- Có thể hấp thụ ghi tuần tự tốt cho một số workload.
- Đọc có thể cần kiểm tra nhiều tầng/run hoặc filter.
- **Compaction** gây write amplification và sử dụng I/O nền.
- Xóa thường cần tombstone và có tác động tới việc thu hồi dữ liệu.

### 24.5. Không suy mọi DBMS đều dùng LSM

PostgreSQL truyền thống có heap table và các loại index như B-tree. RocksDB là ví dụ nổi tiếng về engine LSM. Đừng mô tả thuật toán compaction LSM như cách PostgreSQL tự động bảo trì mọi B-tree index.

## 25. Query plan: một cây toán tử

Một execution plan thường là **cây hoặc đồ thị toán tử**, gồm scan, filter, join, sort, aggregate và limit.

Ví dụ truy vấn:

~~~sql
SELECT id, title
FROM courses
WHERE category = 'development'
ORDER BY created_at DESC
LIMIT 20;
~~~

Một kế hoạch khái niệm có thể là:

~~~text
Limit (20)
  -> Index Scan using courses_category_created_idx
       Index Cond: category = 'development'
       Output: id, title
~~~

Hoặc:

~~~text
Limit (20)
  -> Sort (created_at DESC)
       -> Seq Scan on courses
            Filter: category = 'development'
~~~

### 25.1. Plan không phải lệnh SQL thực thi từng dòng theo thứ tự văn bản

Executor có thể **đẩy filter xuống**, kết hợp toán tử và dùng các thuật toán vật lý khác theo tối ưu.

### 25.2. Một plan có thể cần memory lớn

Sort hoặc hash join có thể dùng nhiều bộ nhớ; nếu vượt giới hạn, có thể phát sinh tệp tạm trên đĩa.

### 25.3. Kế hoạch tốt phụ thuộc mục tiêu thực

Có thể tồn tại kế hoạch tối ưu **time-to-first-row** khác kế hoạch tối ưu **total runtime** cho toàn bộ kết quả. LIMIT và cách client đọc kết quả ảnh hưởng lựa chọn.

## 26. EXPLAIN: xem planner dự định làm gì

Trong PostgreSQL:

~~~sql
EXPLAIN
SELECT id, title
FROM courses
WHERE slug = 'cs-basic';
~~~

Kết quả có thể chứa:

~~~text
Index Scan using courses_slug_key on courses
  Index Cond: (slug = 'cs-basic'::text)
~~~

Đây là **ví dụ dạng đầu ra**, không phải kết quả chắc chắn của một database cụ thể. Planner có thể chọn cách khác nếu bảng nhỏ, chi phí khác hoặc dữ liệu khác.

### 26.1. EXPLAIN thường không thực hiện truy vấn để đo kết quả

**EXPLAIN** thông thường cho thấy **kế hoạch dự kiến cùng chi phí/ước lượng**; nó không chạy truy vấn chính như **EXPLAIN ANALYZE**.

### 26.2. Estimated cost không phải milliseconds

Các số **cost=startup..total** trong EXPLAIN là đơn vị chi phí tương đối của planner, dựa trên mô hình tham số và thống kê, **không phải thời gian thực tính bằng ms**.

### 26.3. Rows ước lượng

**rows=N** trong plan thường là số hàng đầu ra được planner ước lượng cho node. Nếu sai nhiều, các toán tử downstream có thể bị chọn không phù hợp.

### 26.4. Width ước lượng

**width** là kích thước trung bình dự đoán của hàng đầu ra theo byte trong mô hình planner. Nó liên quan chi phí sort, hash và truyền dữ liệu giữa các node.

## 27. EXPLAIN ANALYZE: đo thực thi

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, title
FROM courses
WHERE slug = 'cs-basic';
~~~

Khi ANALYZE được bật, PostgreSQL **thực sự thực thi câu lệnh** để lấy số đo.

Các trường thường gặp:

- **actual time:** thời gian quan sát ở node theo định dạng plan.
- **actual rows:** số hàng thực tế mỗi lượt thực thi node.
- **loops:** số lần node được chạy.
- **Buffers: shared hit/read/dirtied/written:** thống kê truy cập block/cache theo cách PostgreSQL định nghĩa.
- **Planning Time** và **Execution Time**: thời gian lập kế hoạch và thực thi theo công cụ đo.

### 27.1. Cảnh báo quan trọng với câu lệnh ghi

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
DELETE FROM enrollments WHERE state = 'cancelled';
~~~

Lệnh trên **có thể thực sự DELETE dữ liệu**. Không chạy EXPLAIN ANALYZE trên câu lệnh ghi trong production khi chưa biết tác dụng.

Nếu cần phân tích có kiểm soát, có thể dùng transaction rồi ROLLBACK cho những thử nghiệm phù hợp, nhưng **side effects ngoài database, sequence increments, trigger gọi dịch vụ ngoài, lock và chi phí I/O** không nhất thiết đều được hoàn tác hoàn toàn.

### 27.2. Vì sao actual rows cần xét loops?

Một inner node của nested loop có thể chạy hàng trăm lần. Số **actual rows** thường được trình bày theo số hàng trung bình **mỗi lần node chạy** trong định dạng PostgreSQL; phải xét **loops** trước khi suy tổng số hàng.

### 27.3. Plan tự nó có overhead đo

EXPLAIN ANALYZE thêm instrumentation, nên execution time có thể khác thời gian ứng dụng bình thường. Cần kết hợp benchmark end-to-end khi ra quyết định.

## 28. Đọc một EXPLAIN: estimated vs actual

Ví dụ mô phỏng:

~~~text
Nested Loop  (cost=0.50..250.00 rows=20 width=32)
             (actual time=0.030..35.000 rows=2000 loops=1)
  -> Seq Scan on courses (cost=0.00..20.00 rows=20)
                           (actual rows=2000 loops=1)
  -> Index Scan on enrollments (...)
                           (actual rows=1 loops=2000)
~~~

### 28.1. Chênh lệch cần chú ý

Node đầu ước lượng 20 hàng nhưng thực tế trả 2000 hàng, sai gần **100 lần**. Một join algorithm lựa chọn dựa vào đầu ra nhỏ có thể hoạt động kém hơn khi số hàng lớn hơn dự kiến.

### 28.2. Tìm nguồn chênh lệch sớm nhất

Quan sát nơi **estimated rows** và **actual rows** bắt đầu lệch mạnh trong các node thấp của plan. Có thể cần:

- Cập nhật ANALYZE.
- Kiểm tra predicate và phân phối dữ liệu.
- Kiểm tra correlation giữa cột.
- Xem kiểu tham số và generic plan.
- Xem statistics target hoặc extended statistics khi có lý do.

### 28.3. Không chỉ tập trung node có actual time lớn nhất

Một node có thể được gọi **rất nhiều lần**; chi phí tích lũy từ nhiều lượt nhỏ có thể là nguyên nhân quan trọng. Đồng thời thời gian của các node cha/con có thể lồng nhau, không thể cộng mọi thời gian tùy ý.

### 28.4. Chỉ số buffer cũng cần ngữ cảnh

**shared hit** là hit trong shared buffer của PostgreSQL, không có nghĩa hit trong CPU cache. **shared read** có thể được phục vụ qua cache của hệ điều hành, không khẳng định thiết bị đã đọc vật lý từ SSD.

## 29. Nested loop join

Ví dụ:

~~~sql
SELECT e.student_id, c.title
FROM enrollments AS e
JOIN courses AS c ON c.id = e.course_id
WHERE e.student_id = 123;
~~~

**Nested Loop Join** lặp qua những hàng của một bên, tìm các hàng phù hợp từ bên còn lại.

~~~text
for each enrollment of student 123:
    find course by course_id
    emit joined row
~~~

### 29.1. Khi nào tốt?

Nếu bên ngoài có ít hàng và bên trong có index theo khóa join, mỗi lượt tìm có thể nhanh.

### 29.2. Khi nào đắt?

Nếu bên ngoài có hàng trăm nghìn hàng mà bên trong phải quét lớn mỗi lượt, tổng chi phí có thể rất cao.

### 29.3. Độ phức tạp giả định

Trong mô hình đơn giản không index, nested loop có thể tới O(NM) phép so sánh cho hai tập N và M. Với index tìm kiếm O(log M) theo mô hình, chi phí có thể gần O(N log M) cộng chi phí đọc/ghi thực.

### 29.4. Không suy thuật toán join chỉ từ SQL JOIN

Cùng cú pháp **JOIN** có thể được thực hiện bằng nested loop, hash join hoặc merge join tùy optimizer.

## 30. Hash join

**Hash Join** thường xây một bảng băm từ một bên của phép nối rồi dùng khóa của bên kia để tra.

~~~text
Build:  rows A -> hash table keyed by join_key
Probe:  rows B -> look up matching join_key
Output: matched rows
~~~

### 30.1. Khi nào phù hợp?

Những phép nối equality với số hàng đủ lớn có thể hưởng lợi vì không phải tìm qua B-tree cho từng hàng bên ngoài.

### 30.2. Chi phí tài nguyên

- RAM cho hash table.
- CPU tính hash và so sánh.
- Có thể spill sang tệp tạm nếu dữ liệu vượt ngân sách bộ nhớ.
- Phụ thuộc phân phối khóa và số hàng thực tế.

### 30.3. Không phải mọi join condition dùng hash join

Hash join phù hợp với những điều kiện có toán tử equality/hashability thích hợp. Những predicate như **a.value < b.value** không tự có cùng cơ chế hash join.

### 30.4. Build side quan trọng

Planner thường cố lựa chọn bên tạo hash table phù hợp chi phí/số hàng ước lượng. Ước lượng sai có thể làm vượt bộ nhớ hoặc tăng I/O tạm.

## 31. Merge join và tính thứ tự

**Merge Join** có thể thực hiện khi hai nguồn được sắp theo khóa join phù hợp:

~~~text
Source A sorted by course_id
Source B sorted by course_id

Advance pointers over sorted keys
Emit matching groups
~~~

### 31.1. Ưu điểm

Khi các nguồn đã có thứ tự phù hợp, phép nối có thể được xử lý theo kiểu streaming với mức chi phí hợp lý.

### 31.2. Khi nào phải sort?

Nếu dữ liệu chưa được sắp, planner có thể cần **Sort** trước merge join. Chi phí sort có thể lấn át lợi ích.

### 31.3. Không chỉ nhìn tên index

Có index theo khóa join không nhất thiết làm Merge Join tối ưu; planner phải cân đối số hàng, khả năng quét index theo thứ tự, selectivity và các toán tử khác.

### 31.4. So sánh tổng quát

| Thuật toán | Lợi thế thường gặp | Điểm cần đề phòng |
| --- | --- | --- |
| Nested Loop | Bên ngoài nhỏ, lookup bên trong nhanh | Nhiều vòng lặp khi ước lượng sai |
| Hash Join | Nối equality trên tập lớn | RAM và spill |
| Merge Join | Nguồn đã/sẽ được sắp theo khóa | Chi phí sort và độ dài nhóm trùng khóa |

## 32. Sort, LIMIT và work_mem

Nếu truy vấn phải ORDER BY mà không có index cung cấp thứ tự phù hợp, engine có thể tạo **Sort** node.

~~~sql
SELECT id, title
FROM courses
ORDER BY created_at DESC
LIMIT 20;
~~~

### 32.1. Full sort vs top-N

Với LIMIT nhỏ, planner/executor có thể dùng chiến lược **top-N heapsort** hoặc kỹ thuật khác để không phải sắp toàn bộ hàng theo cách đầy đủ.

### 32.2. Mô hình độ phức tạp

- Sort so sánh tổng quát có chi phí thường O(N log N).
- Giữ top k trong heap có thể O(N log k) theo mô hình phù hợp.
- Index scan sẵn thứ tự có thể giảm công việc sort.

Nhưng **kết quả thực còn phụ thuộc đọc dữ liệu, predicate, độ rộng row và buffer**.

### 32.3. work_mem trong PostgreSQL

**work_mem** thường là ngân sách cơ sở cho một số thao tác sort/hash, không phải toàn bộ RAM tối đa của cả phiên kết nối. Một query có thể có **nhiều node** dùng bộ nhớ, và nhiều query có thể chạy song song.

Tăng work_mem tùy tiện trên server có nhiều kết nối có thể làm **áp lực RAM/OOM**.

### 32.4. External sort

Khi dữ liệu lớn hơn khả năng bộ nhớ được cấp, sort có thể dùng tệp tạm trên đĩa; EXPLAIN có thể cho thấy sort method và disk usage.

## 33. GROUP BY và aggregate

Ví dụ đếm lượt ghi danh theo khóa học:

~~~sql
SELECT course_id, COUNT(*)
FROM enrollments
WHERE state = 'active'
GROUP BY course_id;
~~~

Một DBMS có thể dùng:

- **HashAggregate** để duy trì nhóm qua hash table.
- **GroupAggregate** trên đầu vào đã có thứ tự phù hợp.
- Các bước partial/final aggregate khi thực thi song song phù hợp.

### 33.1. Chi phí phụ thuộc số nhóm

Nếu có rất ít course_id, hash table cho nhóm có thể nhỏ. Nếu mỗi hàng thuộc một nhóm khác nhau, bộ nhớ cần có thể lớn.

### 33.2. Index không thay mọi phép đếm

Một index trên (state, course_id) có thể giúp trong một số tình huống, nhưng không tự làm COUNT(*) trên lượng dữ liệu rất lớn thành O(1) theo mọi transaction snapshot.

### 33.3. Materialized summary

Với dashboard yêu cầu cùng aggregate liên tục, có thể xét:

- Bảng tổng hợp được cập nhật có kiểm soát.
- Materialized view và refresh policy.
- Cache với TTL và invalidation phù hợp.

Đánh đổi là **độ tươi của số liệu, chi phí ghi và độ phức tạp đồng bộ**.

## 34. Pagination: OFFSET và keyset

API danh sách thường dùng:

~~~sql
SELECT id, title, created_at
FROM courses
WHERE status = 'published'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 100000;
~~~

### 34.1. Vì sao OFFSET lớn có thể chậm?

Để trả trang sâu, engine thường phải xét/bỏ qua nhiều hàng trước khi lấy 20 hàng, ngay cả khi có index cung cấp thứ tự.

### 34.2. Keyset pagination

Nếu client có khóa cuối của trang trước là \((t,id)\):

~~~sql
SELECT id, title, created_at
FROM courses
WHERE status = 'published'
  AND (created_at, id) < (
      TIMESTAMPTZ '2026-10-01 12:00:00+00',
      3000
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Một index ứng viên:

~~~sql
CREATE INDEX courses_published_keyset_idx
ON courses (created_at DESC, id DESC)
WHERE status = 'published';
~~~

### 34.3. Điều kiện đúng

- Trật tự phải **ổn định và xác định**; id là tie-breaker.
- Cursor phải lưu cùng tập thông tin tạo thứ tự.
- Query cần nhất quán về filter và collation.
- Dữ liệu thay đổi đồng thời vẫn có thể ảnh hưởng những trang tiếp theo; keyset không tự tạo snapshot nhiều request.

### 34.4. Không dùng cursor do client chỉnh sửa mà không kiểm tra

Cursor là dữ liệu đầu vào. Có thể cần validate kiểu, phiên bản, quyền và chữ ký nếu nó chứa thông tin không được sửa.

## 35. N+1 query: chi phí từ tầng ứng dụng

Một endpoint lấy 100 khóa học rồi truy vấn riêng số người ghi danh cho từng khóa:

~~~text
1 query: lấy 100 khóa học
100 query: mỗi khóa lấy enrollment count
= 101 lượt yêu cầu database
~~~

### 35.1. Vì sao đắt?

Dù mỗi query có index tốt, số **round-trip**, parse/plan overhead và áp lực connection pool vẫn tăng.

### 35.2. Cách gộp bằng GROUP BY

Một dạng SQL:

~~~sql
SELECT course_id, COUNT(*) AS active_count
FROM enrollments
WHERE state = 'active'
  AND course_id = ANY($1::bigint[])
GROUP BY course_id;
~~~

Trong PostgreSQL, **$1** là tham số array được truyền theo API của driver; cần chuẩn bị tham số đúng kiểu để tránh ghép chuỗi SQL.

### 35.3. Kết hợp ở ứng dụng

Lấy danh sách course IDs, truy vấn tổng hợp một lần, rồi ghép kết quả bằng dictionary. Đây là ví dụ kết nối **cấu trúc dữ liệu hash map** với giảm chi phí mạng/DB.

### 35.4. Không phải một query khổng lồ luôn tốt hơn

Một câu SQL rất phức tạp join nhiều quan hệ có thể tạo tích Descartes lớn hoặc nhiều hàng trùng. Phải so sánh **số row thực chuyển, plan, latency và độ phức tạp**.

## 36. Read amplification: đọc nhiều hơn dữ liệu cần

**Read amplification** là hiện tượng hệ thống phải đọc/xử lý nhiều dữ liệu hơn lượng thông tin hữu ích mà truy vấn cuối cùng yêu cầu, theo cách đo cụ thể.

Ví dụ muốn lấy 20 course IDs nhưng query buộc:

- Quét hàng triệu hàng.
- Đọc toàn bộ cột mô tả lớn.
- Sort một tập trung gian rộng.
- Trả 20 rows.

### 36.1. Các nguyên nhân

- Không có index phù hợp.
- Index có selectivity thấp.
- Truy vấn SELECT * lấy cột không cần thiết.
- Join làm nhân số hàng trung gian.
- OFFSET sâu.
- Predicate không sargable.
- Dữ liệu phân mảnh hoặc cache không đủ.

### 36.2. Giảm read amplification

- Lọc sớm theo query phù hợp.
- Chỉ chọn cột cần dùng.
- Chọn index cho đường truy cập hay dùng.
- Pagination và streaming có giới hạn.
- Tránh N+1.
- Xem lại schema hoặc dữ liệu tổng hợp.

### 36.3. Đừng chỉ đo số byte kết quả

Một response 2 KiB có thể tốn hàng GB đọc nội bộ; cần đo **blocks accessed, rows examined, temp I/O và time**.

## 37. Write amplification: ghi nhiều hơn một bản ghi

Khi sửa một hàng, engine có thể phải thay đổi nhiều cấu trúc:

~~~text
UPDATE enrollment
  -> Thay đổi phiên bản bản ghi / trang dữ liệu
  -> Cập nhật một số index entries
  -> Ghi WAL hoặc log giao dịch
  -> Đánh dấu trang dirty
  -> Checkpoint / flush về sau
  -> Vacuum / compaction / bảo trì
~~~

### 37.1. Vì sao không thể chỉ đếm một lần ghi?

Một lệnh SQL UPDATE có thể sinh nhiều **logical writes** và các lượt ghi lưu trữ theo chính sách durability/MVCC. Dữ liệu cuối cùng trên SSD có thể được tổ chức khác hoàn toàn một hàng liên tục.

### 37.2. Chỉ mục làm tăng write amplification

INSERT thường phải thêm dữ liệu cho bảng và những index liên quan; UPDATE trên cột indexed có thể đòi thay index entries; DELETE có thể để lại các phiên bản/trạng thái cần thu hồi theo cơ chế MVCC.

### 37.3. LSM còn có compaction

Trong engine LSM, dữ liệu có thể được ghi nhiều lần giữa các tầng do compaction, tạo thêm write amplification. Cách này **khác với cơ chế chính của PostgreSQL heap + B-tree**.

### 37.4. Không suy “một câu UPDATE = một lần ghi SSD”

Tầng WAL, buffer, filesystem, thiết bị lưu trữ và transaction scheduling quyết định I/O vật lý; cần đo theo DBMS và workload.

## 38. INSERT, UPDATE, DELETE và chi phí bảo trì index

Một bảng có 8 index có thể giúp nhiều loại truy vấn, nhưng mỗi lần dữ liệu thay đổi, engine phải xét những index nào cần bảo trì.

| Thao tác | Dữ liệu bảng | Index | Ghi chú |
| --- | --- | --- | --- |
| **INSERT** | Thêm phiên bản hàng/trang | Thêm entries phù hợp | Kiểm tra unique/constraint |
| **UPDATE indexed column** | Tạo/thay phiên bản theo cơ chế DBMS | Thường cần cập nhật các index liên quan | Tăng log/khả năng bloat |
| **UPDATE non-indexed column** | Cập nhật dữ liệu bảng | Có thể tránh một số index updates | Phụ thuộc điều kiện HOT và engine |
| **DELETE** | Đánh dấu/hủy khả năng nhìn thấy hàng theo MVCC | Entries có thể cần dọn sau | Vacuum/bảo trì liên quan |
| **UPSERT** | Có thể insert hoặc update | Kiểm tra conflict và cập nhật theo nhánh | Khóa/unique contention |

### 38.1. Chỉ mục làm INSERT chậm thế nào?

Mỗi index duy trì cấu trúc và có thể phải sửa page, chia node, ghi WAL hoặc chờ lock/latch theo implementation. Không phải chi phí luôn tuyến tính đúng với số index, nhưng **thêm index thường tăng công việc cho ghi**.

### 38.2. Chi phí khi UPDATE cột không đổi

Trong PostgreSQL, một UPDATE về mặt MVCC thường tạo phiên bản hàng mới. Dù cột indexed không đổi, khả năng tránh sửa index phụ thuộc cơ chế **Heap-Only Tuple (HOT)** và điều kiện về các index có liên quan.

### 38.3. Ghi ít cũng có thể tranh chấp

Nếu nhiều request cùng cập nhật một bản ghi hoặc một khóa duy nhất, lock contention có thể chi phối latency. Thêm index chưa chắc giải quyết.

### 38.4. Chính sách index cho write-heavy

Ưu tiên **những index hỗ trợ truy vấn/constraint có giá trị thực**, kiểm tra index trùng, cân nhắc partial index, partitioning hoặc dữ liệu tổng hợp khi hợp lý; đừng xóa index bảo vệ ràng buộc nghiệp vụ chỉ để làm nhanh INSERT.

## 39. MVCC: nhiều phiên bản và snapshot

**Multiversion Concurrency Control (MVCC)** là họ cơ chế cho phép nhiều giao dịch quan sát những phiên bản dữ liệu phù hợp với snapshot và mức cô lập.

Trong PostgreSQL, một UPDATE thường không chỉ ghi đè in-place một tuple và làm mất mọi khả năng nhìn thấy phiên bản cũ ngay lập tức. Các phiên bản hàng cùng metadata giúp engine quyết định phiên bản nào **visible** với giao dịch.

~~~text
Hàng logical enrollment #123
  ├── Phiên bản trước: state='pending'
  └── Phiên bản mới:   state='active'

Transaction T1 có snapshot cũ có thể còn thấy phiên bản trước.
Transaction T2 mới hơn có thể thấy phiên bản mới.
~~~

Sơ đồ không có nghĩa mọi phiên bản luôn tồn tại trên ổ vô hạn; engine phải thu hồi những phiên bản không còn cần.

### 39.1. MVCC giúp gì?

- Hỗ trợ nhiều hoạt động đọc/ghi đồng thời.
- Cung cấp ngữ nghĩa snapshot theo mức cô lập.
- Giảm một số dạng chặn đọc bởi ghi so với thiết kế khóa toàn bảng đơn giản.

### 39.2. MVCC không loại bỏ mọi lock

Ghi cùng hàng, ràng buộc unique, DDL và thao tác giao dịch vẫn có thể chờ lock hoặc phát sinh conflict.

### 39.3. Phiên bản cũ có chi phí

Những row versions không còn cần có thể chiếm dung lượng và làm tăng công việc quét/thu hồi, tùy cơ chế của hệ quản trị.

### 39.4. Chọn mức cô lập

READ COMMITTED, REPEATABLE READ, SERIALIZABLE có quy tắc khác nhau trong PostgreSQL. **Một truy vấn dùng index tốt không tự ngăn lost update hoặc write skew**; phải dùng transaction, ràng buộc và mức cô lập phù hợp.

## 40. HOT update và chi phí sửa chỉ mục trong PostgreSQL

**HOT (Heap-Only Tuple)** là tối ưu hóa của PostgreSQL cho phép một số UPDATE tránh thêm entries mới vào index khi các điều kiện liên quan được đáp ứng.

### 40.1. Điều kiện ý tưởng

- Các cột quan trọng đối với index không thay đổi theo quy tắc HOT.
- Có chỗ thích hợp trên heap page để đặt phiên bản mới.
- Những điều kiện khác của engine được đáp ứng.

### 40.2. Tại sao cần nghĩ tới HOT?

Nếu một bảng có nhiều index và một cột thường xuyên thay đổi, chi phí UPDATE có thể khác lớn giữa trường hợp HOT khả thi và trường hợp buộc sửa index entries.

### 40.3. Index INCLUDE cũng có thể ảnh hưởng

Một cột trong **INCLUDE** là dữ liệu lưu trong index; cập nhật nó có thể khiến việc sửa index không thể bỏ qua như một cột không liên quan tới index.

### 40.4. Fillfactor

PostgreSQL hỗ trợ **fillfactor** cho bảng/index theo cơ chế phù hợp. Để khoảng trống trên heap page có thể tăng cơ hội HOT trong một số workload, đổi lại dung lượng/cách bố trí.

### 40.5. Không cố tối ưu HOT khi chưa đo

Chỉnh fillfactor ảnh hưởng dung lượng và read locality; cần quan sát số HOT updates, update frequency, index size và workload thật thay vì áp một cấu hình cho mọi bảng.

## 41. VACUUM, dead tuples và bloat

Trong PostgreSQL, **VACUUM** giúp xử lý các row versions không còn cần theo MVCC, làm những vùng lưu trữ có thể được tái sử dụng và cập nhật thông tin liên quan.

### 41.1. Autovacuum

PostgreSQL có **autovacuum** để tự động duy trì bảng và thống kê theo điều kiện/cấu hình. Không nên mặc định tắt autovacuum chỉ vì công việc nền tiêu tốn I/O.

### 41.2. Chỉ mục cũng cần bảo trì

Dữ liệu thay đổi nhiều có thể tạo index bloat hoặc những entries cần cleanup. Tác động tùy loại index, mức churn và cơ chế vacuum.

### 41.3. Một giao dịch lâu có thể giữ phiên bản cũ

Nếu snapshot/giao dịch vẫn cần nhìn dữ liệu cũ, hệ thống có thể chưa thu hồi được những row versions liên quan; long-running transaction có thể tăng bloat và rủi ro vận hành.

### 41.4. VACUUM và ANALYZE khác mục tiêu

- **VACUUM:** xử lý khả năng thu hồi/duy trì lưu trữ và những nhiệm vụ liên quan.
- **ANALYZE:** cập nhật thống kê phục vụ planner.
- **VACUUM ANALYZE:** kết hợp các công việc trong một lệnh theo quy tắc.

### 41.5. Không tự chạy VACUUM FULL lúc cao điểm

**VACUUM FULL** có cơ chế rewrite/lock và yêu cầu tài nguyên khác VACUUM thường. Cần kế hoạch bảo trì phù hợp, không coi nó là thao tác “vô hại” cho mọi hệ thống production.

## 42. WAL và độ bền của thao tác ghi

**Write-Ahead Logging (WAL)** là cơ chế ghi những thông tin phục hồi cần thiết vào log trước những thay đổi trang dữ liệu tương ứng theo thiết kế DBMS.

~~~mermaid
flowchart TD
    TX["Transaction thay đổi dữ liệu"] --> LOG["Tạo WAL records"]
    LOG --> COMMIT["Điều kiện commit/durability"]
    TX --> BUF["Data/index pages trong RAM"]
    BUF --> FLUSH["Checkpoint/flush vào lưu trữ"]
    COMMIT --> ACK["Phản hồi ứng dụng theo hợp đồng"]
~~~

Sơ đồ chỉ biểu diễn quan hệ khái niệm. Thứ tự chi tiết flush, group commit, WAL writer, checkpoint và bảo đảm ACK tùy cấu hình/DBMS.

### 42.1. Vì sao WAL giúp phục hồi?

Khi một số data pages chưa được ghi về vị trí cuối mà hệ thống lỗi, log phù hợp có thể cung cấp thông tin để **phục hồi trạng thái giao dịch đã được chấp nhận** theo hợp đồng durability.

### 42.2. Commit không đồng nghĩa mọi trang dữ liệu được ghi xong ngay

DBMS có thể dùng **WAL flush/group commit**, còn data pages được ghi vào thời điểm khác. Đây là một phần của chiến lược hiệu năng/độ bền.

### 42.3. Không đồng nhất fsync với backup

Ngay cả hệ thống có WAL và fsync vẫn có thể mất dữ liệu do xóa nhầm, lỗi nghiệp vụ, storage corruption, malware hoặc thiên tai. **Backup và kiểm tra phục hồi** giải quyết những rủi ro khác.

### 42.4. Cấu hình durability có đánh đổi

Những lựa chọn như synchronous commit, replication và thiết bị lưu trữ thay đổi độ trễ/khả năng phục hồi theo mức cam kết cụ thể. Không thể tuyên bố **mọi COMMIT đều an toàn trước mọi sự cố** mà không xét cấu hình.

## 43. Tính nguyên tử và chi phí của transaction

Một giao dịch nghiệp vụ ghi danh có thể cần:

1. Kiểm tra khóa học còn chỗ.
2. Tạo enrollment không trùng.
3. Cập nhật số chỗ đã dùng.
4. Ghi sự kiện vào outbox.
5. Commit cùng nhau.

### 43.1. Index giúp tìm, constraint giúp đúng

Index trên khóa liên quan có thể giảm số hàng phải quét để tìm course/enrollment. Nhưng **unique constraint** và **transaction có cô lập phù hợp** mới giúp giữ bất biến qua nhiều yêu cầu đồng thời.

### 43.2. Không kiểm tra rồi ghi ngoài transaction

~~~text
A: kiểm tra còn 1 chỗ
B: kiểm tra còn 1 chỗ
A: ghi danh
B: ghi danh
~~~

Dù bước kiểm tra được index scan cực nhanh, cuộc đua vẫn có thể làm vượt sức chứa nếu không có ràng buộc và cập nhật đồng bộ ở nơi có thẩm quyền.

### 43.3. Transaction lâu gây chi phí

Giữ transaction mở khi chờ mạng hoặc yêu cầu người dùng có thể kéo dài lock/snapshot, cản vacuum và tăng contention. Nên thiết kế ranh giới transaction **ngắn nhưng đủ bao trùm những thay đổi phải nhất quán**.

### 43.4. Không gọi HTTP API trong SQL transaction trừ khi có lý do rất rõ

Gọi một dịch vụ ngoài đang chậm khi giữ row locks làm tăng nguy cơ timeout. Đối với side effects như gửi email, có thể dùng **transactional outbox** và worker riêng với retry/idempotency.

## 44. Chi phí ngẫu nhiên và tuần tự trên thiết bị lưu trữ

Một HDD cơ học có chi phí di chuyển đầu đọc và chờ quay, nên nhiều lượt đọc ngẫu nhiên nhỏ có thể đắt hơn đọc tuần tự một đoạn dài.

SSD không cần di chuyển đầu đọc cơ học và thường xử lý random I/O tốt hơn, nhưng vẫn có giới hạn về:

- Độ trễ đọc/ghi.
- IOPS.
- Băng thông.
- Queue depth.
- Bộ điều khiển, nhiệt và mức ghi duy trì.
- Chi phí ghi và wear management.

### 44.1. Một mô hình chi phí giản lược

Giả sử:

- Quét tuần tự 50.000 trang, chi phí đơn vị \(c_s\).
- Index tìm và lấy 200 trang phân tán, chi phí ngẫu nhiên đơn vị \(c_r\).
- Bỏ qua CPU và cache để minh họa.

So sánh:

\[
C_{\text{scan}}\approx50{,}000c_s,
\]

\[
C_{\text{index}}\approx h\,c_r+200c_r,
\]

với h là số cấp/đọc index cần thiết theo mô hình.

Nếu \(c_r\) rất lớn so với \(c_s\), index kém hấp dẫn hơn khi số heap pages khớp tăng. Nếu dữ liệu đã ở RAM, những chi phí này thay đổi.

### 44.2. Không gán con số ms cố định cho mọi page

Cache hit có thể không cần I/O vật lý; SSD khác HDD; đọc nhiều page có thể được gom; CPU có thể overlap I/O. Công thức chỉ cho thấy **vì sao planner phải cân nhắc số trang và kiểu truy cập**.

### 44.3. Không tối ưu theo thông số quảng cáo của ổ

Một SSD báo băng thông tuần tự cao không bảo đảm workload database với **4 KiB random reads, fsync, nhiều connection** sẽ nhanh tương ứng.

## 45. Cost model trong query planner

Planner ước lượng chi phí bằng **mô hình tương đối** thay vì đo mọi phương án thực thi trước khi chọn.

PostgreSQL có những tham số như:

- **seq_page_cost**.
- **random_page_cost**.
- **cpu_tuple_cost**.
- **cpu_index_tuple_cost**.
- **cpu_operator_cost**.
- Những tham số về concurrency, parallelism và bộ nhớ khác.

### 45.1. Ý nghĩa

Nếu hệ thống giả định random page access đắt hơn sequential access, planner có thể thiên về seq scan khi predicate trả nhiều hàng.

### 45.2. Không tùy tiện đổi global cost

Nếu đặt random_page_cost quá thấp chỉ để ép dùng index, planner có thể chọn sai cho nhiều query khác. Cần có bằng chứng về **thiết bị, cache, workload và benchmark**.

### 45.3. Cost không so trực tiếp giữa các query tùy ý

Giá trị cost có ý nghĩa chủ yếu để so sánh phương án cho **một truy vấn dưới cùng mô hình**. Không được kết luận “query A có cost 200 nên thời gian bằng nửa query B cost 400”.

### 45.4. Cấu hình không sửa logic SQL

Nếu query kéo 1 triệu hàng qua mạng rồi lọc ở ứng dụng, điều chỉnh planner cost không giải quyết được thiết kế trả quá nhiều dữ liệu.

## 46. Buffer cache, OS page cache và benchmark nóng/lạnh

Một truy vấn vừa chạy có thể đưa nhiều data/index pages vào RAM. Lần chạy sau có thể nhanh hơn vì **cache warmed**.

~~~text
Lần đầu: cache miss -> storage -> buffer -> executor
Lần sau: buffer hit -> executor
~~~

### 46.1. Nhiều tầng cache

- **CPU cache** của phần cứng.
- **Database buffer pool/shared buffers**.
- **OS page cache** khi đường I/O có sử dụng.
- **Application cache** và CDN nếu có.

### 46.2. Đừng đánh đồng hit/read trong EXPLAIN với SSD I/O

Trong PostgreSQL, shared hit/read phản ánh những truy cập ở mức buffer manager. Một shared read có thể lấy dữ liệu từ OS cache, không nhất thiết đọc thiết bị vật lý.

### 46.3. Benchmark phải ghi trạng thái

- Data set size và độ rộng row.
- Cache nóng/lạnh.
- Số query đồng thời.
- Số lần lặp và phân phối latency.
- Các thao tác ghi đang chạy.
- Loại thiết bị và giới hạn I/O.
- Phiên bản database và config.

### 46.4. Không xóa cache hệ thống trên production để “đo cho sạch”

Đây có thể là thao tác gây gián đoạn nghiêm trọng và làm sai các đặc điểm workload thực. Dùng môi trường benchmark phù hợp hoặc thiết kế thử nghiệm có kiểm soát.

## 47. Khi bảng, index hoặc statistic phình to

Sau một thời gian vận hành, dữ liệu và index có thể thay đổi:

- Số hàng tăng.
- Phân phối trạng thái/khóa bị lệch.
- Index entries trở nên ít hiệu quả do churn.
- MVCC versions chưa thu hồi.
- Thống kê planner cũ.
- Các index trùng lặp xuất hiện sau nhiều lần tối ưu.

### 47.1. Bloat

**Bloat** là cách gọi mức lãng phí dung lượng/khó sử dụng hiệu quả bên trong bảng hoặc index theo một thước đo nào đó. Chỉ nhìn dung lượng file lớn không đủ kết luận có bloat: có thể dữ liệu đơn giản là tăng thật.

### 47.2. Thao tác bảo trì có giá

REINDEX hoặc tạo lại index có thể tiêu thụ CPU/I/O, dung lượng đĩa tạm và gây lock tùy cách thực hiện.

### 47.3. CREATE INDEX CONCURRENTLY

PostgreSQL có:

~~~sql
CREATE INDEX CONCURRENTLY courses_category_time_idx
ON courses (category, created_at DESC);
~~~

Cơ chế này giảm một số dạng blocking với thao tác ghi trong khi xây index, nhưng có overhead và giới hạn riêng; **không được chạy trong một transaction block thông thường** theo hợp đồng PostgreSQL.

### 47.4. Index build thất bại cần xử lý

Một concurrent index build bị lỗi có thể để lại index **invalid** cần được xử lý; phải kiểm tra trạng thái sau migration thay vì chỉ tin script đã chạy một phần.

### 47.5. Không tự ý drop index trong production

Một index có vẻ ít được dùng hôm nay có thể phục vụ các truy vấn hiếm nhưng rất quan trọng, kiểm tra constraint hoặc batch hàng tháng. Cần quan sát đủ workload trước khi xóa.

## 48. Truy vấn tham số, prepared statements và generic plan

Ứng dụng thường dùng tham số:

~~~sql
SELECT id, title
FROM courses
WHERE category = $1
  AND status = $2;
~~~

### 48.1. Vì sao phải parameterize?

- Giúp tránh SQL injection khi dùng binding đúng.
- Giúp driver truyền kiểu dữ liệu và giá trị tách khỏi cú pháp SQL.
- Có thể hỗ trợ tái sử dụng parse/plan theo cơ chế hệ quản trị.

### 48.2. Giá trị tham số ảnh hưởng selectivity

Với category='common' có 90% hàng và category='rare' chỉ 0,1%, kế hoạch tốt có thể khác nhiều.

### 48.3. Generic vs custom plan

PostgreSQL có cơ chế lựa chọn **generic/custom plan** cho một số prepared statements. Generic plan không dựa vào giá trị tham số cụ thể theo cùng cách custom plan, nên đôi khi kém phù hợp với phân phối lệch.

### 48.4. Chẩn đoán trước khi chỉnh

Nếu cùng câu SQL có latency rất khác giữa các giá trị, xem:

- Kế hoạch tương ứng.
- Số hàng thực.
- Thống kê phân phối.
- Loại prepared plan.
- Sự thay đổi cache và data skew.

Không coi parameterization là nguyên nhân gây chậm mặc định; **giữ an toàn SQL injection** là bắt buộc.

## 49. Partitioning: chia vùng dữ liệu khi có lý do

Một bảng event rất lớn có thể được **partition** theo thời gian, ví dụ tháng hoặc năm.

### 49.1. Ý tưởng

~~~text
access_events
  ├── events_2025
  ├── events_2026
  └── events_2027
~~~

Planner có thể **prune** những partition không liên quan khi predicate và cấu hình cho phép.

### 49.2. Partitioning không thay index

Trong một partition được chọn, query vẫn có thể cần index, sort hoặc join. Partitioning giảm phạm vi scan một số query, không tự biến mọi tìm kiếm thành O(1).

### 49.3. Chi phí vận hành

- Nhiều bảng/index vật lý.
- Quy tắc ràng buộc và khóa/unique theo partition key.
- Migrations và retention.
- Thống kê planner cho partition.
- Quá nhiều partition làm tăng overhead.

### 49.4. Khi nào hữu ích?

- Dữ liệu rất lớn tăng theo thời gian.
- Thường truy vấn/xóa theo các khoảng rõ.
- Cần retention theo partition.
- Planner có thể loại bỏ nhiều partition theo predicate.

Một bảng nhỏ hoặc truy vấn không lọc theo partition key thường không cần cấu trúc này.

## 50. Chọn index bằng workload thay vì một query lẻ

Một quy trình thực tế:

1. **Thu thập** những query thực, tần suất và latency.
2. **Phân nhóm** theo mẫu predicate, join, ORDER BY và số hàng cần trả.
3. **Kiểm tra** unique/primary/foreign-key index đã tồn tại.
4. **Đọc EXPLAIN** để tìm scan/sort/join tốn kém.
5. **Đo** số hàng thực, buffer usage, latency và tỷ lệ gọi.
6. **Đề xuất** một index có giá trị cho nhiều truy vấn ưu tiên.
7. **Ước lượng chi phí ghi** và dung lượng index bổ sung.
8. **Thử nghiệm** trong dữ liệu và tải tương tự thực tế.
9. **So sánh trước/sau** cả đọc lẫn ghi, query nhanh lẫn query chậm.
10. **Triển khai có kiểm soát**, quan sát và có khả năng rollback migration khi cần.

### 50.1. Công thức ưu tiên mang tính tư duy

Một cách sắp xếp công việc:

\[
\text{Ảnh hưởng tổng}\approx
\text{tần suất}\times\text{chi phí mỗi lần}.
\]

Một query tốn 20 ms và gọi 1000 lần/giây có thể quan trọng hơn query tốn 5 giây nhưng chỉ chạy mỗi tháng một lần, trừ khi query thứ hai ảnh hưởng SLA/nghiệp vụ đặc biệt.

### 50.2. Index selectivity không phải chỉ số đơn nhất

Cần xét:

- Số hàng khớp.
- Thứ tự cần trả.
- Số cột cần đọc.
- Độ rộng row.
- Tần suất write.
- Kích thước index.
- Cache và thiết bị.
- Độ lệch dữ liệu.
- Concurrency và transaction isolation.

### 50.3. Có thể đổi SQL thay vì thêm index

Giảm số hàng/cột trả, tránh N+1, thay OFFSET sâu bằng keyset, tách workload báo cáo và sửa predicate có thể có lợi hơn thêm index.

## 51. Ví dụ thực hành bằng SQLite và Python tiêu chuẩn

Để quan sát **có index/không index** mà không cần cài PostgreSQL, có thể dùng SQLite của Python. Ví dụ tạo một cơ sở dữ liệu **tệp tạm** rồi so sánh những kế hoạch truy vấn.

**Lưu ý:** Đây là bài thực hành SQLite, không phải mô phỏng các lệnh EXPLAIN ANALYZE/BUFFERS hoặc MVCC của PostgreSQL.

~~~python
import sqlite3
import tempfile
from pathlib import Path
from time import perf_counter

with tempfile.TemporaryDirectory() as tmp:
    db_path = Path(tmp) / "demo.sqlite3"
    connection = sqlite3.connect(db_path)

    connection.execute("""
        CREATE TABLE events (
            id INTEGER PRIMARY KEY,
            category TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            title TEXT NOT NULL
        )
    """)

    rows = [
        (i, f"group-{i % 100}", i, f"Event {i}")
        for i in range(1, 20_001)
    ]

    connection.executemany(
        "INSERT INTO events (id, category, created_at, title) VALUES (?, ?, ?, ?)",
        rows,
    )
    connection.commit()

    query = """
        SELECT id, title
        FROM events
        WHERE category = ?
        ORDER BY created_at DESC
        LIMIT 20
    """

    def inspect(label):
        plan = connection.execute(
            "EXPLAIN QUERY PLAN " + query,
            ("group-42",),
        ).fetchall()

        start = perf_counter()
        result = connection.execute(
            query,
            ("group-42",),
        ).fetchall()
        elapsed_ms = (perf_counter() - start) * 1000

        print(label)
        for step in plan:
            print("  plan:", step)
        print("  rows:", len(result))
        print("  ms:", round(elapsed_ms, 3))

    inspect("without index")

    connection.execute("""
        CREATE INDEX events_category_time_idx
        ON events (category, created_at DESC)
    """)
    connection.commit()
    connection.execute("ANALYZE")

    inspect("with index")
    connection.close()
~~~

### 51.1. Vì sao dùng tempfile?

Ví dụ vẫn sử dụng **database dạng tệp**, nhưng tự dọn sau khi thử nghiệm. Nó không sửa bất kỳ cơ sở dữ liệu thật nào của người học.

### 51.2. Kết quả cần quan sát

- Kế hoạch trước có thể dùng **SCAN** và cấu trúc sort tạm.
- Sau tạo index có thể dùng **SEARCH ... USING INDEX ...**.
- Kết quả hai lần phải giống nhau nếu dữ liệu không đổi.
- Latency có thể khác theo máy và trạng thái cache; không hứa một mức tăng tốc cụ thể.

### 51.3. Vì sao không coi đây là benchmark chuẩn?

Chỉ đo một lần là không đủ. Cần lặp nhiều lần, warm-up, thử nhiều quy mô dữ liệu, phân phối category, số lần ghi và contention. SQLite cũng có **planner, cache và lưu trữ** khác PostgreSQL.

### 51.4. Điểm nối với cấu trúc dữ liệu

Index trên **(category, created_at DESC)** tổ chức khóa theo category rồi theo thời gian, kết hợp predicate equality và ORDER BY/LIMIT thành một đường truy cập có ý nghĩa.

## 52. Thử nghiệm thay đổi index một cách có kiểm soát

Giả sử query có p95 latency 180 ms và nhiều lần ghi bị chậm. Bạn nghi thiếu index trên (student_id, enrolled_at).

### 52.1. Đo baseline

Ghi:

- Số hàng bảng và phân phối student_id.
- Tần suất query và số hàng trả.
- EXPLAIN (ANALYZE, BUFFERS) trong môi trường an toàn.
- p50/p95/p99 latency.
- INSERT/UPDATE throughput, WAL volume và lock wait.
- Kích thước bảng/index.
- Cache nóng/lạnh, số query đồng thời.

### 52.2. Tạo index thử nghiệm

~~~sql
CREATE INDEX enrollments_student_time_idx
ON enrollments (student_id, enrolled_at DESC);
~~~

Đảm bảo chưa có một index tương đương được tạo qua ràng buộc hoặc migration trước đó.

### 52.3. Kiểm tra sau thay đổi

- Plan có sử dụng index không?
- Số page hits/reads thay đổi?
- Sort còn cần thiết?
- Thời gian thực thay đổi ở cả tải thấp và tải cao?
- Chi phí INSERT/UPDATE thay đổi?
- Index mới có tăng cache pressure lên những query khác không?

### 52.4. Kết luận bằng số đo

Nếu query nhanh hơn nhưng throughput ghi giảm quá nhiều, có thể cần đổi thứ tự/kiểu index, partial index, thay SQL hoặc chấp nhận một đánh đổi theo SLO.

### 52.5. Không so sánh hai lần đo không cùng điều kiện

Nếu baseline chạy trên cache lạnh còn sau thay đổi trên cache nóng, phần cải thiện quan sát được không thể quy hoàn toàn cho index.

## 53. Case study: dashboard của nền tảng học tập

Một API trả 20 khóa học mới nhất trong category cùng số lượng người ghi danh.

Phiên bản ngây thơ:

~~~text
1. Query courses SELECT * rồi lọc status ở ứng dụng
2. Sort hàng trăm nghìn rows trong Python
3. Chọn 20 rows
4. Với mỗi row: chạy SELECT COUNT(*) trên enrollments
5. Serialize JSON trả client
~~~

### 53.1. Nút thắt tiềm năng

| Bước | Rủi ro | Hướng cải thiện |
| --- | --- | --- |
| Truy vấn nhiều courses | Đọc quá nhiều row/page | Lọc ở SQL, index phù hợp |
| SELECT * | Đọc/đưa qua mạng cột không cần | Projection đúng nhu cầu |
| Sort trong Python | Tốn RAM/CPU và transfer | ORDER BY + LIMIT trong DB |
| 20 count queries | N+1 và round-trip | Batch aggregate |
| Đếm trên enrollment lớn | Quét hàng loạt | Index phù hợp, summary nếu cần |
| Response lớn | Network/time to first byte | Giới hạn fields/size |
| Read replicas/cache | Dữ liệu có thể stale | Hợp đồng freshness và invalidation |

### 53.2. Truy vấn lấy courses

~~~sql
SELECT id, title, created_at
FROM courses
WHERE category = $1
  AND status = 'published'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Index ứng viên:

~~~sql
CREATE INDEX courses_published_feed_idx
ON courses (category, created_at DESC, id DESC)
WHERE status = 'published';
~~~

### 53.3. Truy vấn count theo batch

Sau khi lấy 20 course IDs, ứng dụng gửi một câu SQL tương tự:

~~~sql
SELECT course_id, COUNT(*) AS active_count
FROM enrollments
WHERE course_id = ANY($1::bigint[])
  AND state = 'active'
GROUP BY course_id;
~~~

Index ứng viên:

~~~sql
CREATE INDEX enrollments_active_course_idx
ON enrollments (course_id)
WHERE state = 'active';
~~~

### 53.4. Tại sao không nhất thiết một query là tốt nhất?

Có thể viết query với JOIN/LATERAL/subquery, nhưng plan phải được đo. Hai query theo batch đôi khi đơn giản và nhanh hơn một query tạo nhiều dòng trung gian; ngược lại một join thiết kế tốt có thể tiết kiệm round-trip.

### 53.5. Snapshot giữa hai query

Nếu enrollment thay đổi giữa lúc lấy courses và đếm, hai kết quả có thể phản ánh những thời điểm khác nhau. Nếu dashboard chỉ cần số gần đúng, có thể chấp nhận; nếu cần nhất quán, dùng transaction/snapshot phù hợp hoặc một cơ chế dữ liệu tổng hợp nhất quán.

### 53.6. Ghi liên tục

Nền tảng có nhiều enrollment updates. Mỗi index mới trên enrollments gây chi phí ghi, MVCC maintenance và WAL; cần đo cả đường POST ghi danh, không chỉ GET dashboard.

### 53.7. Chỉ số nghiệm thu

- p95 latency API danh sách.
- Thời gian và số rows/blocks ở query plan.
- Số query DB mỗi request.
- INSERT/UPDATE TPS của enrollment.
- Index size và buffer hit ratio.
- Lock waits/transaction errors.
- Độ tươi của số liệu count nếu dùng cache.

## 54. Những nhầm lẫn phổ biến

| Nhầm lẫn | Vì sao chưa đúng | Cách hiểu hợp lý |
| --- | --- | --- |
| “Cứ có index thì DB sẽ dùng” | Planner có thể thấy seq scan rẻ hơn | Kiểm tra plan và dữ liệu |
| “Seq Scan luôn sai” | Bảng nhỏ hoặc nhiều hàng khớp | So chi phí thực |
| “B-tree tìm O(log N) nên query luôn nhanh” | Có thể fetch rất nhiều hàng | Tính cả I/O và kết quả |
| “Index trên cột A luôn hỗ trợ ORDER BY B” | Cần thứ tự khóa phù hợp | Thiết kế theo WHERE + ORDER BY |
| “Cột chọn lọc nhất phải đứng đầu mọi composite index” | Query prefix/order và workload khác | Đo toàn bộ workload |
| “Partial index dùng cho mọi giá trị tham số” | Predicate phải được chứng minh phù hợp | Xem generic/custom plan |
| “Index-only scan không đọc heap” | PostgreSQL có MVCC visibility | Xem visibility map/heap fetches |
| “INCLUDE không có chi phí ghi” | Vẫn làm index lớn và phải bảo trì | Dùng cột include có chọn lọc |
| “LIKE '%x%' luôn dùng B-tree hiệu quả” | Không có tiền tố cố định | Xem trigram/full-text |
| “Mỗi foreign key tự có index” | Phụ thuộc DBMS; PostgreSQL không tự tạo ở phía tham chiếu | Xem workload và schema |
| “EXPLAIN cost là milliseconds” | Cost là đơn vị tương đối | Xem ANALYZE/time thực |
| “EXPLAIN ANALYZE an toàn với DELETE” | Nó thực sự chạy câu lệnh | Chỉ đo có kiểm soát |
| “Buffers read là đọc SSD chắc chắn” | Có thể OS cache | Phân biệt tầng đo |
| “Actual rows luôn là tổng qua mọi loops” | Node có thể được gọi nhiều lần | Đọc cùng loops |
| “Nested Loop luôn kém Hash Join” | Bên ngoài nhỏ và index tốt thì rất nhanh | Chọn theo số hàng/chi phí |
| “OFFSET chỉ bỏ 20 hàng mỗi trang” | Có thể phải đi qua hàng sâu | Dùng keyset khi phù hợp |
| “N+1 không sao vì mỗi query có index” | Round-trip và pool wait tích lũy | Batch/aggregate |
| “Thêm index không ảnh hưởng INSERT” | Index entries, WAL và contention | Đo read/write tradeoff |
| “VACUUM = ANALYZE” | Mục tiêu bảo trì khác | Hiểu từng công cụ |
| “WAL nghĩa không cần backup” | WAL không chống xóa nhầm/mất toàn bộ | Backup + restore test |
| “DB cache hit = CPU cache hit” | Hai tầng hoàn toàn khác | Đọc đúng metrics |
| “LSM và B-tree cùng cơ chế ghi” | Compaction khác maintenance B-tree | Phân biệt storage engine |
| “Index tạo thành công ở mọi môi trường” | Có lock, disk, giới hạn migration | Kế hoạch triển khai/rollback |
| “Transaction nhanh vì có index là an toàn concurrency” | Index không thay ràng buộc và cô lập | Transaction/constraints |
| “Một benchmark nhanh chứng minh luôn nhanh” | Cache/tải/phân phối thay đổi | Thử nghiệm nhiều điều kiện |

## 55. Bài tập vận dụng

### Bài 1 — Vì sao index tồn tại?

Một bảng có một triệu khóa học. GET /courses/42 cần một hàng theo id. Vì sao B-tree index có thể giảm công việc so với seq scan?

### Bài 2 — Chọn lọc

Bảng có 2.000.000 hàng, 1.900.000 hàng status=published. Tính selectivity và giải thích vì sao index trên status có thể không có lợi cho predicate ấy.

### Bài 3 — Trang dữ liệu

Một query trả 20 hàng nhưng phải đọc 1000 heap pages. Vì sao không thể suy nó chỉ cần 20 lượt I/O rất nhỏ?

### Bài 4 — Composite index

Một truy vấn có WHERE category='development' AND status='published' ORDER BY created_at DESC LIMIT 20. Đề xuất index ứng viên và giải thích thứ tự cột.

### Bài 5 — Chọn index khác

Một query chỉ có WHERE created_at >= t, không lọc category/status. Index (category, status, created_at) có nhất thiết là giải pháp tốt nhất không?

### Bài 6 — Partial index

Bảng enrollments có 90% state='completed', 10% state='active'. Query luôn tìm active theo student_id. Hãy đề xuất partial index và nêu một giới hạn.

### Bài 7 — Expression index

Vì sao WHERE lower(email)='a@example.com' có thể không tận dụng index thường trên email? Có lựa chọn gì?

### Bài 8 — LIKE

So sánh khả năng dùng B-tree với LIKE 'Data%' và LIKE '%Data%'. Có thể dùng công cụ gì cho tìm kiếm chứa từ?

### Bài 9 — Index-only scan

Vì sao dù index có đủ cột SELECT, PostgreSQL vẫn có thể đọc heap pages?

### Bài 10 — EXPLAIN

Phân biệt EXPLAIN và EXPLAIN (ANALYZE, BUFFERS). Có nên chạy ANALYZE trên DELETE production chỉ để kiểm tra plan không?

### Bài 11 — Ước lượng sai

Planner dự đoán 50 hàng nhưng node thực tế trả 50.000 hàng. Nêu ba nguyên nhân và hai hướng kiểm tra.

### Bài 12 — Join

Khi bên ngoài có 5 hàng và bên trong có index theo khóa join, thuật toán join nào có thể phù hợp? Khi hai tập lớn dùng equality join, thuật toán nào đáng cân nhắc?

### Bài 13 — Sort spill

Một query ORDER BY nhiều triệu hàng và xuất hiện temp disk I/O. Điều này có thể đến từ đâu? Nêu hai cách giảm chi phí.

### Bài 14 — OFFSET và keyset

Vì sao LIMIT 20 OFFSET 500000 có thể chậm? Với ORDER BY created_at DESC, id DESC, keyset pagination cần lưu thông tin nào?

### Bài 15 — N+1

Ứng dụng lấy 200 courses rồi chạy một COUNT enrollment cho mỗi course. Có bao nhiêu query? Nêu một cách giảm.

### Bài 16 — Read/write tradeoff

Tại sao thêm năm index có thể giúp GET nhưng làm INSERT/UPDATE chậm hơn? Ngoài thời gian, những tài nguyên nào tăng?

### Bài 17 — WAL và MVCC

Giải thích vai trò khác nhau của WAL, row versions theo MVCC và VACUUM trong PostgreSQL.

### Bài 18 — Cache benchmark

Một query chậm 200 ms lần đầu nhưng 20 ms lần sau. Vì sao không thể kết luận index vừa làm query nhanh gấp 10 nếu không biết điều kiện đo?

### Bài 19 — BRIN và LSM

Khi nào BRIN có thể phù hợp với event table? LSM-tree có đánh đổi đọc/ghi nào khác với B-tree?

### Bài 20 — Case study

Một dashboard lấy 20 khóa học mới nhất thuộc category, có status published, kèm số enrollment active mỗi khóa. Hãy đề xuất SQL/index, cách tránh N+1, chỉ số nghiệm thu và một rủi ro tính nhất quán.

## 56. Gợi ý lời giải

**Bài 1.** B-tree hỗ trợ tìm khóa theo chiều cao cây thường O(log N) trong mô hình đơn giản, trong khi seq scan có thể xét O(N) hàng. Nhưng thời gian còn phụ thuộc cache, số pages và truy cập heap; không phải mọi query luôn nhanh hơn cùng tỷ lệ.

**Bài 2.** Selectivity là 1.900.000/2.000.000 = **0,95** hay 95%. Vì phần lớn bảng khớp, lấy hàng qua index có thể làm nhiều heap fetch; seq scan có thể hiệu quả hơn.

**Bài 3.** Dữ liệu nằm trong các pages; index có thể dẫn tới các heap pages phân tán, và một page còn chứa nhiều hàng không cần. Phải phân biệt logical page access với physical I/O/OS cache.

**Bài 4.** Ví dụ B-tree trên **(category, status, created_at DESC)**. Hai cột đầu phục vụ equality prefix, cột cuối hỗ trợ trả theo thời gian giảm dần. Cần đo với phân phối thật và xem các query khác.

**Bài 5.** Không nhất thiết. Khi thiếu điều kiện trên prefix, index ghép có thể không hiệu quả như index trên **created_at** hoặc cách quét khác. Cần EXPLAIN, xét planner/version và selectivity.

**Bài 6.** Ví dụ **CREATE INDEX ... ON enrollments (student_id) WHERE state='active';**. Query phải phù hợp predicate; một prepared generic plan với state=$1 có thể không chứng minh được điều kiện sử dụng index; index vẫn có chi phí bảo trì.

**Bài 7.** Index thường sắp theo email gốc, còn query đánh giá lower(email). Có thể tạo **expression index ON users(lower(email))**, hoặc thiết kế cột/kiểu dữ liệu chuẩn hóa phù hợp và bảo đảm ngữ nghĩa case-insensitive.

**Bài 8.** Tiền tố cố định 'Data%' có thể dùng B-tree với collation/operator class phù hợp; '%Data%' không tạo range tiền tố B-tree thông thường. Có thể xét **pg_trgm/GIN/GiST** hoặc full-text search tùy yêu cầu matching.

**Bài 9.** PostgreSQL cần xác minh visibility của tuple theo MVCC. Khi trang không có trạng thái all-visible thích hợp, index-only scan có thể vẫn cần heap fetch; xem EXPLAIN và visibility map.

**Bài 10.** EXPLAIN thường lập kế hoạch, **ANALYZE thực thi truy vấn và thu đo đạc**; BUFFERS bổ sung số liệu buffer. Không chạy DELETE với EXPLAIN ANALYZE trên dữ liệu production không được phép thay đổi; hãy dùng môi trường an toàn và hiểu side effects.

**Bài 11.** Có thể thống kê cũ, dữ liệu lệch mạnh, cột tương quan, tham số generic plan hoặc predicate khó ước lượng. Kiểm tra **ANALYZE/statistics**, so estimated/actual rows và xem phân phối/correlation hoặc extended stats.

**Bài 12.** Bên ngoài có 5 hàng và bên trong có index tìm nhanh → **Nested Loop** có thể tốt. Với hai tập lớn và equality join → **Hash Join** đáng cân nhắc, tùy RAM và số hàng. Nếu nguồn đã sắp phù hợp thì Merge Join cũng có thể tốt.

**Bài 13.** Sort hoặc hash operation vượt ngân sách bộ nhớ có thể phải dùng temp files. Giảm số hàng/cột trước sort, hỗ trợ ORDER BY bằng index phù hợp, hoặc điều chỉnh memory có kiểm soát khi đủ RAM và đo theo concurrency.

**Bài 14.** Engine có thể phải duyệt/bỏ qua rất nhiều hàng trước khi lấy 20 hàng. Với keyset cần lưu **created_at và id của bản ghi cuối**, cùng những filter/thứ tự nhất quán.

**Bài 15.** Có **201 query** (1 lấy courses + 200 COUNT). Dùng một aggregate **GROUP BY course_id WHERE course_id IN/ANY(...)** theo batch, hoặc một join thiết kế tốt và đo số rows trả.

**Bài 16.** Mỗi INSERT/UPDATE có thể cần bảo trì nhiều index entries, WAL và pages. Dung lượng disk, buffer pressure, CPU, I/O, transaction latency và công việc VACUUM/maintenance đều có thể tăng.

**Bài 17.** **WAL** hỗ trợ durability/recovery của thay đổi; **MVCC** giữ nhiều versions để cung cấp visibility theo transaction snapshots; **VACUUM** thu hồi/duy trì những versions không còn cần và các nhiệm vụ liên quan. Chúng khác mục đích nhưng phối hợp.

**Bài 18.** Lần sau có thể hưởng database buffer hoặc OS cache; scheduler, network và dữ liệu nóng/lạnh có thể khác. Phải giữ điều kiện tương đương, lặp đo và so plan/buffer metrics trước khi quy cải thiện cho index.

**Bài 19.** BRIN phù hợp khi cột thời gian tương quan tốt với vị trí vật lý trong bảng lớn và query lọc range. LSM có thể tối ưu đường ingest/ghi qua memtable/flush nhưng trả chi phí **compaction/write amplification**, đọc có thể phải xét nhiều levels/runs; B-tree có cấu trúc và đánh đổi khác.

**Bài 20.** Query courses: WHERE category=$1 AND status='published' ORDER BY created_at DESC,id DESC LIMIT 20; index ứng viên **(category,created_at DESC,id DESC) WHERE status='published'**. Lấy 20 IDs rồi **một GROUP BY** trên enrollments active với index **(course_id) WHERE state='active'** hoặc join phù hợp; tránh N+1. Đo p95 API, EXPLAIN rows/BUFFERS, DB query count, INSERT/UPDATE cost và index size. Hai query có thể đọc snapshots khác nhau khi dữ liệu ghi danh đổi; nếu cần nhất quán, dùng transaction/snapshot phù hợp.

## 57. Checklist thực hành

### Đọc và cấu trúc dữ liệu

- [ ] Phân biệt data page, buffer cache và SSD I/O?
- [ ] Hiểu B-tree khác hash/GIN/GiST/BRIN/LSM?
- [ ] Xác định được query cần key lookup, range scan hay aggregation?
- [ ] Có biết truy vấn nào cần ordered results và LIMIT?
- [ ] Có hiểu cardinality, selectivity và data skew?
- [ ] Có xem index mà primary/unique constraint đã tạo?

### Thiết kế chỉ mục

- [ ] Index theo WHERE, JOIN và ORDER BY của workload thực?
- [ ] Composite index có prefix/thứ tự phù hợp?
- [ ] Cân nhắc partial/expression index khi có lý do?
- [ ] Có tránh duplicate indexes và INCLUDE cột rất lớn?
- [ ] Có xem khả năng index-only scan và MVCC visibility?
- [ ] Biết foreign key không tự tạo index ở bảng tham chiếu trong PostgreSQL?
- [ ] Có đo chi phí INSERT/UPDATE/DELETE và dung lượng sau khi thêm index?

### Kế hoạch truy vấn

- [ ] Đọc được Seq Scan, Index Scan, Bitmap Heap Scan?
- [ ] Hiểu Nested Loop, Hash Join, Merge Join?
- [ ] Có phân biệt estimate cost với actual time?
- [ ] Kiểm tra actual rows/loops/width và BUFFERS?
- [ ] Biết EXPLAIN ANALYZE có thể **thực thi DELETE/UPDATE**?
- [ ] Có xem statistics và distribution khi plan sai?
- [ ] Có kiểm tra sort spill, temp I/O và work_mem?

### Tối ưu ứng dụng

- [ ] Tránh SELECT * khi không cần?
- [ ] Tránh N+1 DB requests?
- [ ] Có giới hạn pagination và cân nhắc keyset cho deep pages?
- [ ] Có kiểm tra transaction/concurrency, không chỉ tốc độ?
- [ ] Có xác định cache freshness và dữ liệu stale chấp nhận được?
- [ ] Có dùng parameter binding để ngăn SQL injection?
- [ ] Không nhầm index với ràng buộc bảo đảm tính đúng?

### Độ bền và vận hành

- [ ] Phân biệt WAL, MVCC và VACUUM?
- [ ] Có hiểu index bloat và chi phí index migration?
- [ ] Đã theo dõi long-running transactions/lock waits?
- [ ] Không tắt autovacuum hoặc tăng work_mem vô căn cứ?
- [ ] Có backup và thử phục hồi, không coi WAL là backup?
- [ ] Có đo trên data size, cache và concurrency tương tự production?
- [ ] Có kế hoạch theo dõi sau rollout và khả năng rollback an toàn?

## 58. Tổng kết

**Chỉ mục** là một cấu trúc dữ liệu phụ giúp cơ sở dữ liệu tìm và truy cập hàng cần thiết hiệu quả hơn cho những mẫu truy vấn phù hợp. **B-tree** thường hữu ích với equality, range và một số đường ORDER BY; **GIN, GiST, BRIN, expression và partial index** phục vụ những cấu trúc hoặc predicate khác nhau. Không tồn tại một index luôn tối ưu cho mọi workload.

**Kế hoạch truy vấn** biến câu SQL mô tả kết quả thành những toán tử thực thi như Seq Scan, Index Scan, Bitmap Scan, Nested Loop, Hash Join, Sort hoặc Aggregate. Planner dựa trên **thống kê, ước lượng số hàng và mô hình chi phí** để lựa chọn; EXPLAIN giúp hiểu dự định, còn **EXPLAIN ANALYZE và BUFFERS** cung cấp quan sát thực tế khi được sử dụng an toàn. Cost là đơn vị tương đối, không phải đồng hồ đo milliseconds.

**Chi phí đọc** không chỉ là số hàng trả về: nó bao gồm trang dữ liệu, cache miss, heap fetch, sort, join, network và những lượt truy cập không cần thiết. **Chi phí ghi** không chỉ là thay một ô trong bảng: còn có index maintenance, MVCC row versions, WAL, flush, lock contention và vacuum hoặc compaction tùy engine. Vì vậy một chỉ mục giúp GET nhanh hơn có thể khiến INSERT/UPDATE tốn hơn.

Khi tối ưu hệ thống thực tế, hãy bắt đầu bằng truy vấn có ảnh hưởng lớn, đo baseline, phân tích WHERE/JOIN/ORDER BY, chọn index hoặc chỉnh SQL đúng mục tiêu, rồi đo lại **cả read latency lẫn write throughput** dưới tải tương tự thực. Hãy nhớ rằng **index không thay unique constraint, transaction hay chính sách bảo vệ dữ liệu**.

Câu hỏi cốt lõi là: **“Cơ sở dữ liệu phải đọc những trang nào, vì sao planner chọn đường đi đó, có cách giảm lượng công việc không, và index mới sẽ làm mỗi lần ghi tốn thêm những tài nguyên gì?”** Trả lời bằng kế hoạch và số đo là cách kết nối thuật toán, cấu trúc dữ liệu và độ phức tạp với một hệ thống dữ liệu bền vững hoạt động đáng tin cậy.

