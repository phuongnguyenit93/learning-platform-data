# Lập trình khai báo và mô tả kết quả cần có

Giả sử một hệ thống học tập lưu danh sách học viên, khóa học và kết quả hoàn thành. Người dùng muốn tìm **tên những học viên đã hoàn thành ít nhất ba khóa học**, sắp theo số khóa giảm dần. Có ít nhất hai cách tiếp cận.

Cách thứ nhất: chỉ dẫn máy tính lặp qua các kết quả, tạo bộ đếm cho từng học viên, lọc các bộ đếm lớn hơn hoặc bằng ba, tra tên, rồi sắp xếp. Cách thứ hai: viết một truy vấn diễn đạt **tập dữ liệu cần nhận**, để hệ quản trị cơ sở dữ liệu tự chọn cách đọc bảng, nối dữ liệu, nhóm hàng và sắp xếp.

~~~sql
SELECT s.student_id, s.full_name, COUNT(*) AS completed_count
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
WHERE e.status = 'COMPLETED'
GROUP BY s.student_id, s.full_name
HAVING COUNT(*) >= 3
ORDER BY completed_count DESC, s.student_id ASC;
~~~

Truy vấn trên không nói “hãy dùng vòng lặp ở chỉ số nào”, “hãy dùng hash table hay sort-merge join” hoặc “hãy đọc từ đĩa theo thứ tự nào”. Nó mô tả **điều kiện để kết quả đúng**. Còn *hệ quản trị* chịu trách nhiệm biến mô tả đó thành một kế hoạch thực thi.

Đây là tinh thần của **lập trình khai báo (declarative programming)**: đặt trọng tâm vào *cái gì cần đúng hoặc cần có* thay vì liệt kê chi tiết *máy phải làm từng bước như thế nào*. Tuy nhiên, không nên hiểu rằng khai báo có nghĩa **không có thuật toán**, **không có trạng thái** hoặc **không có thứ tự ở mọi nơi**. Thuật toán vẫn tồn tại, nhưng một phần quyết định được giao cho ngôn ngữ, thư viện, bộ giải hoặc nền tảng chạy.

Trong chương **Phong cách lập trình** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, ta sẽ liên hệ cách tư duy này với logic, cấu trúc dữ liệu, SQL, lập trình hàm, bộ giải ràng buộc, hệ giao diện, hệ điều hành, mạng và hạ tầng. Mục tiêu là **biết diễn đạt kết quả mong muốn bằng một đặc tả kiểm chứng được**, lựa chọn mức trừu tượng thích hợp và nhận ra khi nào vẫn cần xử lý cách thực thi.

## 1. Khai báo và mệnh lệnh: hai cách mô tả công việc

### 1.1. Phong cách mệnh lệnh (imperative)

Một chương trình mệnh lệnh thường diễn tả việc phải làm qua các bước thay đổi trạng thái:

~~~python
numbers = [4, 1, 8, 3, 6]
selected = []

for number in numbers:
    if number % 2 == 0:
        selected.append(number)

selected.sort()
assert selected == [4, 6, 8]
~~~

Ta tự chỉ dẫn:

1. Khởi tạo bộ sưu tập kết quả.
2. Duyệt tuần tự từng phần tử.
3. Kiểm tra điều kiện chia hết cho hai.
4. Thêm phần tử được chọn.
5. Sắp xếp kết quả.

Những chi tiết như dùng danh sách có thể thay đổi và vòng lặp xuất hiện trực tiếp trong code. Kết quả đúng nếu từng bước được viết đúng và các tiền điều kiện đáp ứng.

### 1.2. Phong cách khai báo (declarative)

Có thể diễn đạt bằng một biểu thức:

~~~python
numbers = [4, 1, 8, 3, 6]
selected = sorted(x for x in numbers if x % 2 == 0)

assert selected == [4, 6, 8]
~~~

Code mô tả **những phần tử thỏa điều kiện** rồi yêu cầu sắp xếp. Nó không tự quản lý danh sách kết quả bằng append. Cách viết này có tính khai báo **hơn ở mức người sử dụng biểu thức**, dù bản thân sorted, generator và vòng lặp bên trong vẫn được hiện thực bằng các thuật toán cụ thể.

Một biểu thức comprehension vẫn dùng khái niệm lặp; nó không phải một ngôn ngữ logic thuần túy. **Khai báo là đặc tính của mức trừu tượng và cách biểu đạt, không phải nhãn nhị phân tuyệt đối cho mọi đoạn code.**

### 1.3. Một bảng so sánh cân bằng

| Góc nhìn | Mệnh lệnh | Khai báo |
| --- | --- | --- |
| Trọng tâm | Các bước và thay đổi trạng thái | Kết quả, quan hệ, tính chất hoặc ràng buộc |
| Điều người viết thường quyết định | Trình tự chi tiết, cấu trúc điều khiển, cập nhật | Điều kiện đầu ra, quy tắc, cấu hình, phụ thuộc |
| Ai chọn cách thực thi? | Người viết quyết định nhiều chi tiết | Nền tảng/bộ giải quyết định một phần lớn hơn |
| Ví dụ | Vòng lặp, cập nhật bảng băm, đọc/ghi tuần tự | SQL, quy tắc logic, biểu thức tập hợp, mô tả trạng thái mong muốn |
| Độ chính xác | Phụ thuộc thuật toán và điều kiện | Phụ thuộc đặc tả lẫn cách hệ thực thi nó |
| Hiệu năng | Có thể kiểm soát đường chạy chi tiết | Có thể hưởng lợi từ tối ưu hóa tự động |
| Hạn chế | Dễ sa vào chi tiết cài đặt, trạng thái | Có thể khó kiểm soát kế hoạch hoặc tác dụng phụ |

Không cột nào mặc nhiên “đúng hơn”. Một đoạn code khai báo thiếu điều kiện vẫn cho kết quả sai; một thuật toán mệnh lệnh có bất biến rõ ràng vẫn dễ kiểm chứng.

### 1.4. Phân biệt mục tiêu và cách thực hiện

Hãy xem ba mức:

~~~text
MỤC TIÊU:
  Cho danh sách A, trả các số chẵn tăng dần.

ĐẶC TẢ MANG TÍNH KHAI BÁO:
  Result = sort({x thuộc A theo quy tắc xử lý trùng | x mod 2 = 0})

KẾ HOẠCH THỰC THI:
  Duyệt A -> lọc x chẵn -> tạo mảng -> dùng thuật toán sort
~~~

Ở dạng tập hợp toán học, dấu ngoặc nhọn thường **không giữ phần tử trùng**; nhưng danh sách đầu vào có thể cho phép trùng. Vì vậy để thực hiện chính xác yêu cầu “giữ nguyên số lần xuất hiện”, phải dùng **danh sách/multiset** hoặc mô tả có xét tính lặp, không được tùy tiện dùng tập hợp thường.

Ví dụ này cho thấy đặc tả cần đủ chính xác để không bỏ sót **thứ tự, trùng lặp và kiểu dữ liệu**.

## 2. Khai báo là diễn đạt điều kiện đúng, không phải xóa bỏ việc thực thi

### 2.1. Mô tả một quan hệ hoặc điều kiện

Một mô hình toán học cho phép định nghĩa tập kết quả:

\[
R=\{x\in A\mid P(x)\}.
\]

Ở đây P là **vị từ** xác định phần tử nào cần chọn. Mô tả này nêu **điều kiện thuộc kết quả**; nó không bắt buộc dùng vòng for, một cây tìm kiếm hay một chỉ mục cụ thể.

Với dữ liệu không chứa trùng và khi thứ tự không quan trọng, đây là đặc tả tự nhiên. Với dữ liệu mang thứ tự và phần tử trùng, cần mở rộng mô hình, ví dụ mô tả một chuỗi sau khi filter.

Một chương trình khai báo khác có thể nêu **ràng buộc**:

\[
x+y=10,\qquad x>0,\qquad y>0,\qquad x,y\in\mathbb Z.
\]

Mục tiêu có thể là tìm **một nghiệm**, **tất cả nghiệm** hoặc **nghiệm tối ưu theo tiêu chí khác**. Cần nói rõ mục đích: bộ giải không thể tự biết người dùng muốn nghiệm nhỏ nhất hay chỉ một nghiệm bất kỳ.

### 2.2. Hệ thực thi vẫn cần thuật toán

Một lệnh SQL phải được hệ cơ sở dữ liệu biến thành các thao tác vật lý. Một bộ giải ràng buộc vẫn có thể dùng quay lui, lan truyền ràng buộc hoặc thuật toán tối ưu. Một framework UI vẫn phải so sánh trạng thái hiển thị, quyết định cập nhật và thao tác trên môi trường.

Sơ đồ chung:

~~~text
Yêu cầu nghiệp vụ
        |
        v
Đặc tả khai báo
(kết quả / quan hệ / ràng buộc)
        |
        v
Bộ phân tích / bộ kiểm tra / optimizer
        |
        v
Kế hoạch thực thi cụ thể
        |
        v
CPU / RAM / đĩa / mạng / dịch vụ ngoài
        |
        v
Kết quả + các tác dụng phụ được quy định
~~~

Một số hệ thống thực hiện tối ưu hóa mạnh; một số chỉ diễn dịch cấu trúc khai báo theo quy tắc cố định. **Viết khai báo không bảo đảm nền tảng sẽ chọn thuật toán tốt nhất**, mà chỉ mở ra khả năng nền tảng quản lý phần quyết định thực thi.

### 2.3. Các tiêu chí để đánh giá một đặc tả tốt

Một mô tả kết quả nên trả lời:

- **Đầu vào hợp lệ là gì?** Kiểu, miền, dữ liệu thiếu/null và các trường hợp biên.
- **Kết quả nào được chấp nhận?** Một hay nhiều nghiệm, thứ tự, trùng lặp, mức chính xác.
- **Điều kiện cần thỏa là gì?** Các bất biến, quan hệ, kiểm tra quyền và ràng buộc.
- **Trường hợp không có lời giải xử lý ra sao?** Tập rỗng, lỗi, trạng thái chưa biết hoặc timeout.
- **Tác dụng phụ có được phép không?** Ghi DB, gửi thông điệp, đọc đồng hồ, thay đổi UI.
- **Yêu cầu phi chức năng là gì?** Độ trễ, giới hạn bộ nhớ, tính nhất quán và bảo mật.

Một câu “hãy lấy người dùng tốt nhất” không đủ khai báo nếu “tốt nhất” chưa được định nghĩa. Một biểu thức SQL chính xác cũng có thể sai nghiệp vụ nếu quên định nghĩa **điểm số, phạm vi thời gian hoặc chính sách đối với NULL**.

### 2.4. Đặc tả có thể mô tả nhiều kết quả hợp lệ

Giả sử ta yêu cầu “tìm một số nguyên dương x thỏa \(x^2>100\)”. Các số 11, 12, 13, ... đều hợp lệ. Nếu code phụ thuộc vào việc luôn nhận 11, đặc tả còn thiếu điều kiện **x nhỏ nhất**.

Điểm này phổ biến trong các hệ ràng buộc và truy vấn không có thứ tự rõ ràng. **Khai báo điều kiện chưa đồng nghĩa chỉ định một kết quả duy nhất.** Nếu tính tái lập và thứ tự có ý nghĩa, phải thêm quy tắc lựa chọn.

## 3. SQL là ví dụ tiêu biểu của lập trình khai báo

SQL cho phép mô tả những hàng cần xuất hiện trong kết quả dựa trên quan hệ, lọc, kết hợp, nhóm và sắp xếp. Người dùng không cần tự chọn cấu trúc dữ liệu trung gian trong từng truy vấn.

### 3.1. Ví dụ lọc và chiếu cột

Giả sử bảng courses có các cột course_id, title, level, is_published:

~~~sql
SELECT course_id, title
FROM courses
WHERE level = 'BEGINNER'
  AND is_published = TRUE;
~~~

Phần SELECT mô tả các cột đầu ra; WHERE mô tả điều kiện thỏa; FROM chỉ nguồn dữ liệu. Bộ thực thi có thể quyết định dùng chỉ mục hay quét bảng tùy thống kê và kế hoạch.

Ta không phải viết:

~~~text
for each row in courses:
    if row.level == BEGINNER and row.is_published:
        append (row.course_id, row.title)
~~~

Hai mô tả cùng một ý tưởng lọc/projection ở mức trừu tượng, nhưng **không có nghĩa SQL và code giả luôn hoàn toàn tương đương**. SQL cần xét kiểu, NULL, cách xử lý trùng, phân quyền và trạng thái dữ liệu nhất quán.

### 3.2. JOIN: mô tả quan hệ, không mô tả hai vòng lặp

Muốn lấy tên khóa học mà một học viên có mã 17 đã đăng ký:

~~~sql
SELECT c.course_id, c.title
FROM courses AS c
JOIN enrollments AS e
  ON e.course_id = c.course_id
WHERE e.student_id = 17;
~~~

JOIN mô tả cách liên kết hai nguồn theo khóa. Một cách hiện thực mệnh lệnh có thể lặp qua enrollments rồi tìm khóa học tương ứng. Nhưng DBMS có thể dùng:

- **Nested-loop join** trong những điều kiện thích hợp.
- **Hash join** nếu kế hoạch và bộ nhớ cho phép.
- **Merge join** nếu dữ liệu có thứ tự phù hợp.
- Chỉ mục để tìm dòng phù hợp thay vì quét toàn bảng.

Người viết chỉ cần bảo đảm điều kiện JOIN đúng, khóa và bộ lọc có ngữ nghĩa phù hợp. Bộ tối ưu tự chọn kế hoạch có thể có lợi hơn một vòng lặp thủ công, nhưng vẫn có trường hợp thống kê không chính xác khiến kế hoạch thực thi kém.

### 3.3. GROUP BY và HAVING: mô tả phép tổng hợp

Từ dữ liệu đăng ký, tìm học viên hoàn thành ít nhất ba khóa:

~~~sql
SELECT student_id, COUNT(*) AS completed_count
FROM enrollments
WHERE status = 'COMPLETED'
GROUP BY student_id
HAVING COUNT(*) >= 3;
~~~

**WHERE** lọc những hàng đầu vào; **GROUP BY** gom theo khóa; **HAVING** lọc những nhóm sau tổng hợp. Mệnh đề tổng hợp là cách mô tả dữ liệu đầu ra, không chỉ thị thuật toán băm hoặc sắp xếp cụ thể.

Một yêu cầu “học viên có 0 khóa hoàn thành” cần chú ý: truy vấn bắt đầu từ enrollments và lọc COMPLETED có thể **không sinh hàng** cho học viên không có bản ghi hoàn thành. Muốn liệt kê cả học viên bằng 0, có thể cần bắt đầu từ bảng students và dùng LEFT JOIN với điều kiện đúng chỗ.

### 3.4. Thứ tự là một phần của yêu cầu

Nếu không có ORDER BY, **không được dựa vào thứ tự trả về của SQL** như một cam kết ngữ nghĩa, ngay cả khi vài lần chạy tình cờ cùng thứ tự.

~~~sql
SELECT student_id, full_name
FROM students
ORDER BY full_name ASC, student_id ASC;
~~~

Thêm khóa phụ student_id có thể giúp thứ tự xác định khi nhiều học viên trùng tên, giả sử student_id là duy nhất và quy tắc sắp xếp chuỗi đã được xác định. Nếu bài toán chỉ yêu cầu một tập kết quả không có thứ tự, không cần bắt hệ DB sắp xếp; ORDER BY có thể phát sinh chi phí.

### 3.5. SQL có tính khai báo nhưng vẫn có thao tác cập nhật

SQL không chỉ để đọc:

~~~sql
UPDATE courses
SET is_published = TRUE
WHERE course_id = 42;
~~~

Câu lệnh mô tả **những hàng cần thay đổi** và trạng thái mục tiêu của cột, nhưng vẫn là một thao tác **có tác dụng phụ**: dữ liệu được cập nhật. Vì vậy **khai báo không đồng nghĩa thuần hoặc chỉ đọc**.

Mô hình giao dịch, quyền, số hàng bị ảnh hưởng và kiểm soát cập nhật đồng thời vẫn cần được xác định riêng.

## 4. Những giới hạn của SQL khi diễn đạt kết quả

### 4.1. SQL thường sử dụng ngữ nghĩa bag, không chỉ tập hợp

Trong toán học quan hệ thuần, kết quả thường được xem như **tập các bộ** không trùng nhau. SQL thực tế thường cho phép **hàng trùng** trong kết quả, theo ngữ nghĩa bag/multiset. Ví dụ:

~~~sql
SELECT student_id
FROM enrollments;
~~~

Một học viên đăng ký nhiều khóa có thể xuất hiện nhiều lần. Muốn học viên duy nhất:

~~~sql
SELECT DISTINCT student_id
FROM enrollments;
~~~

**DISTINCT** và không DISTINCT có ngữ nghĩa khác. Nếu đặc tả nói “mọi lượt đăng ký”, xóa trùng có thể là lỗi; nếu nói “mọi học viên duy nhất”, không xóa trùng có thể là lỗi.

### 4.2. NULL và logic ba giá trị

Nếu cột final_score cho phép NULL:

~~~sql
SELECT student_id
FROM enrollments
WHERE final_score >= 80;
~~~

Dòng có final_score=NULL không tự được xem là điểm 0; phép so sánh thường cho **UNKNOWN**, và WHERE chỉ giữ hàng mà điều kiện là TRUE.

~~~sql
SELECT student_id
FROM enrollments
WHERE final_score IS NULL;
~~~

Truy vấn này có ngữ nghĩa khác: tìm hàng không có giá trị điểm. Nếu muốn tìm học viên chưa từng có một lượt đăng ký nào, lại là bài toán **không có hàng liên quan**, không phải chỉ lọc NULL trong một hàng hiện hữu.

### 4.3. LEFT JOIN và điều kiện lọc

Để lấy tất cả học viên cùng số khóa hoàn thành, kể cả người chưa hoàn thành khóa nào:

~~~sql
SELECT s.student_id,
       s.full_name,
       COUNT(e.course_id) AS completed_count
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
 AND e.status = 'COMPLETED'
GROUP BY s.student_id, s.full_name
ORDER BY s.student_id;
~~~

Đặt điều kiện e.status='COMPLETED' trong **ON** giúp giữ các hàng students không có bản ghi hoàn thành. COUNT(e.course_id) đếm những giá trị course_id không NULL. Ví dụ giả định e.course_id là khóa bắt buộc đối với một lượt đăng ký hợp lệ.

Nếu chuyển điều kiện e.status='COMPLETED' xuống WHERE mà không xử lý trường hợp không khớp, LEFT JOIN có thể hành xử như một phép lọc loại học viên không có bản ghi hoàn thành. Điều đó làm **kết quả sai yêu cầu**, dù truy vấn vẫn hợp lệ cú pháp.

### 4.4. Thông tin còn thiếu phải trở thành phần của đặc tả

Một truy vấn khai báo vẫn có thể mơ hồ nếu:

- Một học viên có được đăng ký cùng một khóa nhiều lần không?
- “Đã hoàn thành” được tính dựa trên trạng thái, điểm hay chứng chỉ?
- Có tính những khóa đã bị xóa/ẩn không?
- Thời gian tính theo UTC hay múi giờ người học?
- Các dòng bị NULL, chưa xác minh, bị hủy xử lý thế nào?
- Muốn đếm lượt hoàn thành hay số khóa phân biệt?

Một giải pháp có thể dùng COUNT(DISTINCT e.course_id) khi nghiệp vụ muốn số khóa duy nhất. **Cấu trúc truy vấn không quyết định hộ người viết về ý nghĩa nghiệp vụ.**

## 5. Khai báo SQL và kế hoạch thực thi: tối ưu hóa diễn ra ở đâu?

Người viết mô tả quan hệ cần nhận; DBMS xây dựng một **kế hoạch thực thi (execution plan)** để có kết quả phù hợp với các quy tắc của truy vấn.

### 5.1. Đại số quan hệ và biến đổi tương đương

Một số toán tử trong đại số quan hệ:

- **Selection** \(\sigma_P(R)\): chọn những bộ thỏa P.
- **Projection** \(\pi_A(R)\): giữ các thuộc tính A.
- **Join** \(R\bowtie S\): kết hợp bộ theo quan hệ tương ứng.
- **Union**, **difference**, **product**: kết hợp hoặc so sánh các quan hệ.

Trong mô hình quan hệ tập hợp đơn giản, có thể viết:

\[
\sigma_{P\land Q}(R)
=
\sigma_P(\sigma_Q(R)).
\]

Đây là một phép biến đổi tương đương khi các vị từ được diễn giải như logic hai giá trị thuần, không có tác dụng phụ. Trong SQL thực tế, còn phải cân nhắc NULL, ngữ nghĩa bag, biểu thức không tất định, kiểu dữ liệu và thời điểm đánh giá của hàm. Không thể tự áp một đẳng thức toán học cho bất kỳ SQL chứa hàm có tác dụng phụ nào.

### 5.2. Logical plan và physical plan

Ví dụ:

~~~sql
SELECT c.title
FROM courses AS c
JOIN enrollments AS e
  ON e.course_id = c.course_id
WHERE e.student_id = 17;
~~~

Có thể hình dung:

~~~text
Yêu cầu logic:
  1. Lấy enrollments của student 17
  2. Ghép khóa học cùng course_id
  3. Xuất title

Những lựa chọn vật lý có thể:
  - Quét enrollments -> tìm khóa course qua index
  - Tạo bảng hash -> hash join
  - Sắp thứ tự hai nguồn -> merge join
  - Chọn hướng join và độ song song thích hợp
~~~

Cả ba kế hoạch đều cần tuân theo ngữ nghĩa truy vấn, nhưng chi phí có thể khác nhiều. Một optimizer cố gắng ước lượng số hàng, tính chọn lọc, bộ nhớ và I/O; nó không có bảo đảm thần kỳ luôn tìm được kế hoạch nhanh nhất cho mọi dữ liệu.

### 5.3. Phân tích hiệu năng có phải “phản khai báo”?

Không. Khi truy vấn chậm, người lập trình vẫn cần xem **EXPLAIN / execution plan**, chỉ mục, thống kê và phân phối khóa, nhưng vẫn có thể giữ câu truy vấn ở mức khai báo.

Ví dụ vấn đề:

- Không có chỉ mục phù hợp nên phải quét nhiều hàng.
- Điều kiện lọc có độ chọn lọc thấp.
- JOIN làm tăng số hàng trung gian.
- ORDER BY phải sắp xếp dữ liệu lớn.
- COUNT(DISTINCT ...) tốn xử lý bổ sung.
- Bộ nhớ không đủ, khiến thao tác phải ghi dữ liệu tạm.

Vậy phong cách khai báo **dịch chuyển** một phần trách nhiệm lựa chọn thuật toán sang hệ thống, không xóa bỏ trách nhiệm **đo đạc và hiểu chi phí** của người phát triển.

### 5.4. Độ phức tạp của một truy vấn không có một Big-O cố định

Cùng một SELECT có thể chạy khác nhau tùy có index, số hàng đáp ứng, bố cục dữ liệu, cache và khả năng song song. Kết luận “JOIN luôn \(O(nm)\)” hoặc “SQL luôn \(O(\log n)\)” thường sai vì thiếu giả định thuật toán vật lý.

Cần phát biểu:

~~~text
Dữ liệu:
  n hàng trong courses
  m hàng trong enrollments

Truy vấn:
  Tìm các khóa đăng ký của một student_id

Cấu trúc:
  Có hay không index student_id, course_id

Kết quả:
  k hàng đáp ứng

Đo:
  Thời gian, I/O, số hàng đọc, memory, plan
~~~

Mô hình chi phí và thông số cụ thể mới giúp so sánh có ý nghĩa. **Tính đúng về ngữ nghĩa** và **hiệu quả thực thi** là hai câu hỏi riêng.

## 6. Lập trình hàm: diễn đạt phép biến đổi dữ liệu

Phong cách hàm thường sử dụng **hàm**, **giá trị**, **phép kết hợp** và các thao tác biến đổi như map, filter, reduce/fold. Nó có nhiều ý tưởng gần với khai báo, nhưng không phải mọi chương trình có hàm đều thuần hay khai báo hoàn toàn.

### 6.1. Ví dụ: lọc và biến đổi danh sách điểm

Cho một danh sách điểm hợp lệ từ 0 đến 100, cần lấy **bình phương của các điểm từ 60 trở lên**, giữ thứ tự ban đầu:

~~~python
scores = [72, 45, 90, 60, 30]

result = [score * score for score in scores if score >= 60]

assert result == [5184, 8100, 3600]
~~~

Mô tả dùng biểu thức:

- Với mỗi phần tử score trong scores,
- chỉ nhận score thỏa điều kiện,
- biến đổi thành score*score.

Nó không trực tiếp trình bày thao tác append, chỉ số kết quả hay cấp phát bộ nhớ cụ thể, nhưng Python vẫn thực hiện vòng lặp khi đánh giá comprehension.

### 6.2. map, filter và reduce

~~~python
from functools import reduce

scores = (72, 45, 90, 60, 30)

passing = filter(lambda s: s >= 60, scores)
squared = map(lambda s: s * s, passing)
result = tuple(squared)

assert result == (5184, 8100, 3600)

total = reduce(lambda acc, x: acc + x, result, 0)
assert total == 5184 + 8100 + 3600
~~~

Ở đây:

- **filter** lựa chọn theo một vị từ.
- **map** áp dụng một phép biến đổi lên từng phần tử.
- **reduce/fold** kết hợp các phần tử thành một giá trị theo một toán tử có bộ tích lũy.

Nếu phép kết hợp không kết hợp được theo quy luật toán học (associative), việc đổi thứ tự gộp có thể làm đổi kết quả. Với phép cộng số nguyên chính xác, phép cộng có tính kết hợp; với số dấu phẩy động hữu hạn, **thứ tự cộng có thể ảnh hưởng kết quả** do làm tròn.

### 6.3. Hàm thuần hỗ trợ suy luận, nhưng không bắt buộc từ tên map

~~~python
visited = []

def observe_and_square(x: int) -> int:
    visited.append(x)
    return x * x

values = list(map(observe_and_square, [2, 3]))
assert values == [4, 9]
assert visited == [2, 3]
~~~

Đoạn này có **tác dụng phụ** vì callback sửa list bên ngoài. Không thể tuyên bố mọi map/filter là thuần chỉ do cú pháp có vẻ khai báo.

Một phiên bản chỉ trả kết quả:

~~~python
def square(x: int) -> int:
    return x * x

result = [square(x) for x in (2, 3)]
assert result == [4, 9]
~~~

Với cùng đầu vào, hàm square trả kết quả như nhau, không sửa môi trường quan sát được. Điều này thuận lợi cho kiểm thử, cache và thay thế biểu thức bằng giá trị của nó.

### 6.4. Tái sử dụng các bước biến đổi

Ví dụ một bước tính tổng doanh thu từ danh sách các đơn hàng:

~~~python
orders = [
    {"id": 1, "amount": 100, "status": "PAID"},
    {"id": 2, "amount": 50, "status": "PENDING"},
    {"id": 3, "amount": 200, "status": "PAID"},
]

paid_amounts = (
    order["amount"]
    for order in orders
    if order["status"] == "PAID"
)
revenue = sum(paid_amounts)

assert revenue == 300
~~~

Các bước mô tả kết quả có ý nghĩa nghiệp vụ: **chỉ tính đơn PAID**, lấy amount và tổng hợp. Đoạn mã chưa tự kiểm tra kiểu dữ liệu của từng amount; nếu một amount là chuỗi, hệ có thể lỗi. Hợp đồng đầu vào và kiểm tra tính hợp lệ vẫn cần thiết.

### 6.5. Phép tính và thay đổi trạng thái tách được

Một kiến trúc hữu ích là:

~~~text
Dữ liệu đầu vào
      |
      v
Hàm thuần kiểm tra và tính kết quả
      |
      v
Kết quả / trạng thái mới / lệnh dự kiến
      |
      v
Lớp có tác dụng phụ:
  lưu DB, ghi file, gửi thông điệp
~~~

Ví dụ, hàm tính giảm giá có thể là hàm thuần, nhưng thao tác **ghi đơn hàng giảm giá vào DB** là tác dụng phụ phải thực thi với giao dịch và kiểm soát cạnh tranh. **Khai báo và hàm thuần giúp cô lập logic**, không tự bảo đảm thao tác ghi thành công.

## 7. Lazy evaluation và pipeline: khi nào công việc thật sự xảy ra?

Một số cấu trúc cho phép mô tả một pipeline mà chưa tính ngay kết quả. Dữ liệu chỉ được xử lý khi có yêu cầu tiêu thụ. Đây là **đánh giá lười (lazy evaluation)** ở mức nhất định.

### 7.1. Generator expression của Python

~~~python
events = []

def double_and_log(x: int) -> int:
    events.append(x)
    return 2 * x

pipeline = (double_and_log(x) for x in [1, 2, 3])

assert events == []

first = next(pipeline)
assert first == 2
assert events == [1]

rest = list(pipeline)
assert rest == [4, 6]
assert events == [1, 2, 3]
~~~

Generator expression mô tả cách tạo giá trị nhưng **thân biến đổi không được thực thi hết ngay**. Những tác dụng phụ trong callback xảy ra khi generator được tiêu thụ.

Vì thế một pipeline trông khai báo vẫn có thể tạo hành vi khác nhau khi:

- Không có consumer nên chưa chạy.
- Consumer chỉ lấy một phần dữ liệu.
- Dữ liệu nguồn bị thay đổi giữa các lần tiêu thụ.
- Có exception hoặc timeout giữa chừng.
- Tác dụng phụ bị lặp vì pipeline được tạo lại.

### 7.2. Một iterator có thể bị tiêu thụ

~~~python
numbers = (x * x for x in range(3))

assert list(numbers) == [0, 1, 4]
assert list(numbers) == []
~~~

Generator đã hết sau lần đầu. Không thể xem nó giống một danh sách bất biến cho phép đọc lặp lại vô hạn lần. Cần phân biệt:

- **Mô tả một phép biến đổi**.
- **Một nguồn dữ liệu có thể đọc lại**.
- **Một luồng dữ liệu chỉ duyệt một lần**.

Điều này rất quan trọng khi xử lý tệp lớn, phản hồi HTTP streaming hoặc dữ liệu sự kiện.

### 7.3. Thứ tự đánh giá còn ảnh hưởng kết quả

Khi các bước thuần và độc lập, một hệ có thể có thêm cơ hội tối ưu hoặc chạy song song. Nhưng nếu callback cập nhật trạng thái chung, việc đổi thứ tự, chia nhóm hoặc chạy lại sẽ có thể làm đổi kết quả quan sát được.

Không được tự coi mọi pipeline khai báo là:

- Luôn chạy cùng thứ tự.
- Luôn chạy đúng một lần.
- Luôn không có tác dụng phụ.
- Luôn có thời gian hoặc bộ nhớ cố định.

Cần đọc hợp đồng của từng framework và biết khi nào pipeline được kích hoạt.

## 8. Lập trình logic: phát biểu sự kiện, quy tắc và truy vấn

Trong **lập trình logic (logic programming)**, người viết thường đưa ra **các sự kiện**, **quy tắc** và **truy vấn**. Hệ thống tìm những kết luận có thể suy ra theo logic và chiến lược thực thi của nó.

### 8.1. Một ví dụ Prolog đơn giản

Giả sử có quan hệ một người là cha/mẹ của người khác:

~~~prolog
parent(an, binh).
parent(binh, chi).
parent(binh, dung).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

Quy tắc grandparent(X,Z) diễn đạt: tồn tại Y sao cho X là cha/mẹ của Y và Y là cha/mẹ của Z. Đây là mô tả **mối quan hệ đúng**, không phải một vòng lặp quản lý thủ công danh sách ông bà/cháu.

Truy vấn:

~~~prolog
?- grandparent(an, Who).
~~~

có thể tìm các giá trị Who làm cho quan hệ đúng, trong ví dụ là chi và dung, tùy thứ tự và chiến lược thực thi của hệ Prolog.

### 8.2. Thứ tự quy tắc và chiến lược tìm kiếm vẫn quan trọng

Prolog thông dụng sử dụng cơ chế **hợp nhất (unification)** và chiến lược giải quyết mục tiêu, thường có lựa chọn mục tiêu và thứ tự thử mệnh đề ảnh hưởng thời gian, thứ tự trả nghiệm, thậm chí tính kết thúc.

Một quy tắc logic có thể đúng về ý nghĩa quan hệ nhưng một cách viết đệ quy không phù hợp có thể gây vòng lặp hoặc tìm kiếm rất lâu trên một trình thông dịch cụ thể. Vì thế **lập trình logic không xóa bỏ câu hỏi thuật toán và tính kết thúc**.

### 8.3. Datalog và bao đóng bắc cầu

Một ví dụ Datalog mang tính minh họa:

~~~text
edge(a, b).
edge(b, c).
edge(c, d).

reachable(X, Y) :- edge(X, Y).
reachable(X, Z) :- reachable(X, Y), edge(Y, Z).
~~~

Hai quy tắc nói:

1. Có cạnh trực tiếp X→Y thì Y đạt tới được từ X.
2. Nếu X đạt tới Y và có cạnh Y→Z, thì X đạt tới Z.

Với dữ liệu trên, có thể suy ra reachable(a,d). Hệ thực thi Datalog thích hợp tính **điểm cố định** của các quy tắc trên miền hữu hạn và những điều kiện ngữ nghĩa cụ thể.

### 8.4. Bao đóng bắc cầu là gì?

Gọi \(E\subseteq V\times V\) là quan hệ cạnh có hướng. Quan hệ khả đạt theo **đường đi có ít nhất một cạnh** là bao đóng bắc cầu \(E^+\). Ta muốn quan hệ R nhỏ nhất thỏa:

\[
E\subseteq R,
\]

và:

\[
(x,y)\in R\land(y,z)\in E
\implies (x,z)\in R.
\]

Các quy tắc Datalog mô tả tính chất ấy. Hệ thực thi có thể lặp áp dụng quy tắc tới khi không suy ra quan hệ mới, thay vì yêu cầu người viết tự lập trình mọi vòng lặp.

Nếu yêu cầu khả đạt bao gồm đường đi dài **0 cạnh** từ một đỉnh tới chính nó, cần dùng bao đóng phản xạ–bắc cầu \(E^*\) hoặc thêm quy tắc tương ứng cho các đỉnh. Hai ngữ nghĩa **không giống nhau**.

### 8.5. Negation và giả định thế giới đóng

Một số hệ logic dữ liệu sử dụng **closed-world assumption**: điều không suy ra được từ cơ sở tri thức có thể được coi là sai theo một quy ước cụ thể. Nhưng “không suy ra được” khác với “đã có bằng chứng phủ định” trong nhiều hệ logic khác.

Ví dụ, nếu không có fact enrolled(an,course_x), ta chưa thể khẳng định một sự thật ngoài đời rằng An chắc chắn không đăng ký môn X, trừ khi nguồn dữ liệu đã đầy đủ và quy tắc nghiệp vụ cho phép.

Đặc biệt với **negation**, các chương trình Datalog có thể có giới hạn về phân tầng (stratification) hoặc lựa chọn ngữ nghĩa điểm cố định. Không nên tự áp logic hai giá trị thuần cho mọi bộ giải hay mọi nguồn dữ liệu thiếu thông tin.

### 8.6. Khi nào logic lập trình hữu ích?

- Quan hệ phụ thuộc giữa các gói phần mềm hoặc tác vụ.
- Quy tắc quyền truy cập với cấu trúc đủ rõ.
- Kiểm tra quan hệ giữa các thực thể.
- Suy luận đường đi và quan hệ tổ tiên.
- Phân tích chương trình, dữ liệu quy tắc và cơ sở tri thức.

Tuy vậy, nếu cần một hành động bên ngoài như gửi email, logic suy luận và thao tác **thực thi tác dụng phụ** nên được phân biệt rõ. Kết luận “cần gửi email” chưa đồng nghĩa email đã gửi thành công.

## 9. Lập trình ràng buộc: mô tả nghiệm phải thỏa điều kiện nào

Trong **constraint programming**, người viết định nghĩa biến, miền giá trị và các ràng buộc. Một **solver** tìm nghiệm đáp ứng các điều kiện đó hoặc báo không tìm được nghiệm trong phạm vi hỗ trợ.

### 9.1. Bài toán lập lịch ba bài kiểm tra

Có ba môn A, B, C cần xếp vào các ca 1, 2, 3. Điều kiện:

- A và B không được trùng ca.
- B và C không được trùng ca.
- A phải diễn ra trước C.

Đặc tả toán học:

\[
a,b,c\in\{1,2,3\},
\]

\[
a\ne b,\qquad b\ne c,\qquad a<c.
\]

Các biến và ràng buộc nói **kết quả hợp lệ phải như thế nào**, không chỉ rõ trình tự thử từng ca.

Một nghiệm là \(a=1,b=3,c=2\). Kiểm tra: A và B khác ca; B và C khác ca; 1 < 2. Đây **không phải nghiệm duy nhất**: chẳng hạn \(a=1,b=2,c=3\) cũng hợp lệ.

### 9.2. Cách giải mệnh lệnh minh họa

Nếu tự dùng brute force:

~~~python
from itertools import product

slots = (1, 2, 3)

solutions = [
    (a, b, c)
    for a, b, c in product(slots, repeat=3)
    if a != b and b != c and a < c
]

assert (1, 3, 2) in solutions
assert (1, 2, 3) in solutions
~~~

Ở đây ta tự dùng phép sinh mọi bộ rồi lọc. Với nhiều biến, không gian tìm kiếm có thể tăng theo hàm mũ. Một solver có thể dùng **lan truyền ràng buộc**, **quay lui**, **branch-and-bound** hoặc các phương pháp khác để tránh một phần công việc. Nhưng solver vẫn phải chạy thuật toán, và không có bảo đảm mọi bài toán lớn đều giải nhanh.

### 9.3. SAT, SMT và tối ưu hóa

- **SAT:** Tìm cách gán biến Boolean sao cho một công thức logic mệnh đề là TRUE.
- **SMT:** Bổ sung các lý thuyết như số nguyên, số thực, bit-vector hoặc mảng vào việc kiểm tra tính thỏa.
- **CSP:** Ràng buộc trên biến có miền giá trị, ví dụ lịch, màu đồ thị, bố trí nguồn lực.
- **Tối ưu hóa:** Tìm nghiệm hợp lệ đồng thời tối thiểu hóa hoặc tối đa hóa một hàm mục tiêu.

Ví dụ SAT:

\[
(x\lor y)\land(\neg x\lor z).
\]

Người viết mô tả công thức; solver cố tìm bộ giá trị Boolean thỏa. Một cách gán \(x=\mathrm{TRUE}, y=\mathrm{FALSE}, z=\mathrm{TRUE}\) thỏa công thức.

Nếu mục tiêu là **tối thiểu số ca thi** hoặc **tối ưu chi phí di chuyển**, chỉ phát biểu “không trùng” chưa đủ. Cần thêm **objective function**; nếu không, bất kỳ nghiệm thỏa đều có thể được chấp nhận.

### 9.4. Không có nghiệm, timeout và chưa biết là ba trường hợp khác nhau

Một bộ giải có thể trả:

~~~text
SAT / FEASIBLE:
  Có một nghiệm thỏa điều kiện.

UNSAT / INFEASIBLE:
  Đã chứng minh không có nghiệm trong mô hình và phạm vi xử lý.

UNKNOWN / TIMEOUT:
  Chưa xác định được có nghiệm hay không dưới giới hạn thực thi.
~~~

Cách đặt tên và mức bảo đảm phụ thuộc solver. **Timeout không chứng minh vô nghiệm.** Đây là khác biệt quan trọng khi dùng hệ khai báo trong các quyết định thực tế.

### 9.5. Điều cần giữ chính xác khi đặc tả ràng buộc

Nếu lập lịch thi, có thể còn cần:

- Mỗi môn có nhiều lớp với học viên trùng nhau.
- Phòng có sức chứa giới hạn.
- Giảng viên không thể coi thi hai nơi cùng lúc.
- Một số ca không khả dụng.
- Yêu cầu công bằng về khoảng nghỉ.
- Thời gian di chuyển giữa cơ sở.

Một solver không biết những điều kiện chưa được ghi. **Hệ thống chỉ có thể tìm nghiệm tốt theo mô hình đã cung cấp**, không thể tự suy tất cả ràng buộc đời thực.

## 10. Giao diện người dùng: mô tả UI theo trạng thái

Trong phát triển giao diện, cách tiếp cận khai báo thường hỏi: “Với trạng thái hiện tại, giao diện **nên trông như thế nào**?” thay vì “hãy tìm một phần tử DOM, xóa nút A, thêm nút B, đổi màu C theo từng bước”.

### 10.1. Mô tả HTML và CSS

HTML mô tả cấu trúc nội dung; CSS mô tả các quy tắc trình bày:

~~~html
<section class="course-card">
  <h2>Nhập môn khoa học máy tính</h2>
  <p>6 bài học đã hoàn thành</p>
</section>
~~~

~~~css
.course-card {
  border: 1px solid #aaa;
  padding: 1rem;
  border-radius: 0.75rem;
}

.course-card h2 {
  font-size: 1.25rem;
}
~~~

Người viết không cần mã hóa một danh sách lệnh vẽ pixel. **Trình duyệt** kết hợp DOM, quy tắc CSS, kích thước viewport và môi trường để tính style, layout, painting.

Tuy nhiên HTML/CSS không giải quyết tất cả hành vi ứng dụng: sự kiện người dùng, trạng thái bất đồng bộ và truy cập dữ liệu vẫn cần code thực thi.

### 10.2. Giao diện theo state và render function

Ví dụ React minh họa:

~~~jsx
function CourseStatus({ completed, total }) {
  if (completed === total) {
    return <p>Đã hoàn thành khóa học</p>;
  }

  return (
    <p>
      Đã học {completed} trên {total} bài
    </p>
  );
}
~~~

Thành phần mô tả **đầu ra UI tương ứng với props**, thay vì tự tìm một thẻ p và sửa textContent. Framework quản lý một phần quá trình cập nhật giao diện khi dữ liệu thay đổi.

Tại mức khái niệm có thể viết:

\[
UI=render(State).
\]

Nếu render là phép tính thuần theo state, cùng state sẽ tạo mô tả UI tương tự. Điều này thuận lợi cho kiểm thử và suy luận về UI.

### 10.3. Event handler vẫn có thể cập nhật trạng thái

~~~jsx
import { useState } from "react";

function Counter() {
  const [count, setCount] = useState(0);

  return (
    <button onClick={() => setCount(c => c + 1)}>
      Số lượt nhấn: {count}
    </button>
  );
}
~~~

Phần render mô tả nút bấm theo count, nhưng onClick **yêu cầu cập nhật state**. Phong cách khai báo không loại bỏ sự kiện và thao tác cập nhật; nó thay đổi cách tổ chức quan hệ giữa state và giao diện.

Không nên trực tiếp thay đổi DOM bên ngoài cơ chế quản lý của framework rồi mặc định framework luôn hiểu thay đổi ấy. Nếu một thành phần tự sửa DOM, nó cần tuân theo quy tắc lifecycle và tương tác của nền tảng.

### 10.4. Tác dụng phụ trong UI cần đặt đúng nơi

Một UI có thể cần:

- Gọi API lấy danh sách môn.
- Đăng ký listener.
- Đọc kích thước thực tế của phần tử.
- Khởi động hoặc dừng media.
- Gửi sự kiện phân tích.

Đây là các **tác dụng phụ hoặc tương tác môi trường**, không nên nhầm với mô tả giao diện thuần. Nhiều framework có cơ chế effect hoặc lifecycle để thực hiện công việc ấy. Cần hiểu chính sách chạy lại, cleanup và khả năng hủy request để tránh gửi lặp hoặc cập nhật state đã lỗi thời.

**Giao diện khai báo không bảo đảm không có race condition hay không có side effect.**

### 10.5. CSS cũng là một hệ quy tắc có ưu tiên

CSS không đơn giản là một tập các câu “chỉ nói cái gì” độc lập hoàn toàn. Kết quả phụ thuộc **cascade, specificity, inheritance, source order và media queries**. Hai rule cùng tác động một thuộc tính có thể xung đột và hệ thống phải có cách phân giải.

Vì thế, học CSS khai báo vẫn phải hiểu một số quy tắc **thực thi và ưu tiên** để biết tại sao giao diện có kết quả cụ thể.

## 11. Cấu hình trạng thái mong muốn và vòng lặp hòa giải

Một lĩnh vực khác sử dụng cách diễn đạt khai báo là **quản lý hạ tầng và hệ phân tán**. Người vận hành nêu **trạng thái mong muốn (desired state)**; một controller hoặc công cụ lập kế hoạch cố làm trạng thái thực tế tiến gần trạng thái ấy.

### 11.1. Ví dụ Kubernetes

Một tài liệu YAML mô tả một Deployment với ba replica:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: course-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: course-api
  template:
    metadata:
      labels:
        app: course-api
    spec:
      containers:
        - name: api
          image: example/course-api:v1
          ports:
            - containerPort: 8080
~~~

Tài liệu không liệt kê chi tiết “tạo container số 1 ở máy nào; tạo số 2 sau bao lâu; nếu máy chết thì chạy lệnh gì”. Nó nêu **ba replica mong muốn** cùng cấu hình container. Controller cố duy trì trạng thái tương ứng theo tài nguyên và chính sách của cluster.

Đây là ví dụ minh họa cú pháp; image nêu ở đây là tên ví dụ, không phải chỉ dẫn triển khai một artifact có thật.

### 11.2. Reconciliation: so sánh mong muốn và thực tế

~~~text
Desired State:
  replicas = 3

Observed State:
  running replicas = 2
        |
        v
Controller kiểm tra sai khác
        |
        v
Yêu cầu bổ sung một replica
        |
        v
Theo dõi trạng thái mới
        |
        +------> lặp lại khi còn sai khác
~~~

Vòng lặp này vẫn **có trình tự thực thi và tác dụng phụ**: tạo hoặc xóa tài nguyên là thay đổi thật. Phần khai báo nằm ở việc người dùng chủ yếu mô tả **trạng thái đích**, không phải mọi bước khôi phục.

### 11.3. Desired không bảo đảm achieved

Khi yêu cầu ba replica, cluster có thể chỉ chạy được hai vì:

- Không đủ CPU/RAM hoặc giới hạn quota.
- Image không thể tải.
- Chính sách phân quyền hoặc scheduler ngăn cấp tài nguyên.
- Pod khởi động nhưng không đạt yêu cầu health.
- Mạng hoặc hệ lưu trữ có sự cố.

Vì vậy phải phân biệt **desired state**, **observed state**, **ready state** và **healthy state**. Một tệp cấu hình khai báo hợp lệ không chứng minh hệ thống đã đạt mục tiêu vận hành.

### 11.4. Infrastructure as Code

Một số công cụ hạ tầng dùng cấu hình khai báo để mô tả tài nguyên và phụ thuộc; công cụ phân tích khác biệt và dự kiến thao tác tạo/sửa/xóa để đạt trạng thái mục tiêu.

Quy trình tư duy:

~~~text
Cấu hình được kiểm soát phiên bản
        |
        v
Kiểm tra cú pháp và chính sách
        |
        v
Tính kế hoạch thay đổi (plan)
        |
        v
Xem xét rủi ro, quyền và chi phí
        |
        v
Thực thi thay đổi khi được cho phép
        |
        v
Theo dõi trạng thái thực, drift và lỗi
~~~

Không nên “tự động apply” chỉ vì cấu hình trông đơn giản. Có thay đổi gây mất dữ liệu, tạo chi phí, đổi mạng hoặc làm gián đoạn dịch vụ; việc kiểm tra kế hoạch và chính sách vận hành là thiết yếu.

### 11.5. Drift và giới hạn hòa giải

**Drift** xảy ra khi trạng thái thực khác trạng thái được mô tả/quản lý, ví dụ một người chỉnh tài nguyên trực tiếp bên ngoài quy trình. Công cụ có thể phát hiện một phần drift và đề xuất điều chỉnh.

Nhưng không phải mọi sai khác đều tự khôi phục được; một số tài nguyên không được quản lý, một số thay đổi không thể đảo ngược và một số điều kiện mạng khiến bộ điều khiển không có đủ quan sát. Khai báo desired state đòi **một cơ chế quan sát và thực thi có trách nhiệm**, không phải phép màu biến cấu hình thành hiện thực.

## 12. Hệ thống build: khai báo quan hệ phụ thuộc

Một công cụ build có thể nhận mô tả **đầu ra nào phụ thuộc đầu vào nào**. Công cụ từ đó quyết định thứ tự thực thi phù hợp, thay vì người viết tự ra lệnh đầy đủ cho từng bước trong mọi tình huống.

### 12.1. Đồ thị phụ thuộc

Giả sử:

~~~text
source files
     |
     v
Compile core
     |
     +------------+
     |            |
     v            v
Compile UI     Compile tests
     |            |
     +------v-----+
            |
            v
         Package
~~~

Một tác vụ chỉ được chạy sau các tiền nhiệm mà nó phụ thuộc. Đó là một **đồ thị có hướng**; nếu là DAG, một thứ tự tô pô cho phép thực hiện hợp lệ. Các tác vụ độc lập có thể có cơ hội chạy song song.

### 12.2. Makefile kết hợp khai báo và lệnh thực thi

~~~make
app: main.o util.o
	cc main.o util.o -o app

main.o: main.c util.h
	cc -c main.c

util.o: util.c util.h
	cc -c util.c
~~~

Các dòng dependency như **app: main.o util.o** diễn đạt quan hệ cần thiết trước khi tạo app. Nhưng các dòng lệnh với compiler là những thao tác **mệnh lệnh** để thực hiện công việc.

Makefile là ví dụ điển hình về một hệ lai: **khai báo phụ thuộc** nhưng **lệnh tạo từng artifact** có tính thủ tục. Điều đó hoàn toàn phù hợp, vì mức trừu tượng khai báo đã được chọn là quan hệ giữa các mục tiêu build.

### 12.3. Điều kiện để incremental build đúng

Nếu công cụ nhận ra đầu vào không đổi và đầu ra đã hiện hữu, nó có thể bỏ qua một tác vụ. Nhưng tính đúng phụ thuộc việc **khai báo đủ dependency** và cách công cụ xác định sự thay đổi (timestamp, content hash hoặc quy tắc khác).

Nếu một bước compile còn đọc tệp cấu hình ẩn không được khai báo, việc chỉ kiểm tra source file có thể bỏ sót thay đổi và tái sử dụng artifact cũ sai. **Mô tả khai báo phải đủ thông tin về phụ thuộc**, nếu không bộ thực thi không thể suy luận chính xác.

### 12.4. Không phải mọi luồng công việc đều là DAG đơn giản

Một pipeline có vòng lặp, phản hồi bất đồng bộ hoặc điều kiện thay đổi trong khi chạy có thể cần mô hình phong phú hơn DAG tĩnh. Việc coi mọi hệ workflow là một đồ thị phụ thuộc đơn giản có thể làm thiếu ngữ nghĩa retries, timeout, bù trừ giao dịch và thứ tự sự kiện.

Khai báo quan hệ phụ thuộc rất hữu ích, nhưng phải chọn **mô hình đủ diễn đạt** cho bài toán.

## 13. Schema, luật dữ liệu và hợp đồng API

Một schema cơ sở dữ liệu hoặc một tài liệu mô tả API cũng có các yếu tố khai báo: nó nói **dữ liệu hợp lệ phải trông như thế nào**.

### 13.1. Ràng buộc cơ sở dữ liệu

~~~sql
CREATE TABLE course_progress (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    completed_lessons INTEGER NOT NULL,
    total_lessons INTEGER NOT NULL,
    CHECK (completed_lessons >= 0),
    CHECK (total_lessons >= 0),
    CHECK (completed_lessons <= total_lessons),
    PRIMARY KEY (student_id, course_id)
);
~~~

Các lệnh CHECK mô tả **bất biến nghiệp vụ** mà hàng dữ liệu phải thỏa, thay vì bắt mọi người viết logic kiểm tra rải rác trong nhiều điểm cập nhật.

Tuy nhiên ràng buộc trong SQL có thể có quy tắc xử lý NULL riêng; ở đây những cột tham gia CHECK đã là NOT NULL để tránh tình trạng điều kiện trở thành UNKNOWN do dữ liệu thiếu. Nếu còn quy tắc về khóa học bị hủy, quyền học viên và tổng bài từ bảng course, cần xác thực/thiết kế bổ sung.

### 13.2. Schema JSON và tính hợp lệ

Một schema giản lược:

~~~json
{
  "type": "object",
  "properties": {
    "student_id": { "type": "integer", "minimum": 1 },
    "course_ids": {
      "type": "array",
      "items": { "type": "integer", "minimum": 1 }
    }
  },
  "required": ["student_id", "course_ids"],
  "additionalProperties": false
}
~~~

Schema mô tả dạng object được chấp nhận, không ra lệnh theo từng bước để kiểm tra. Một thư viện validator có thể triển khai chiến lược kiểm tra khác nhau, nhưng phải thực thi ý nghĩa của schema.

Lưu ý:

- **required** yêu cầu trường có mặt; **nullable** là điều kiện khác.
- Mảng rỗng vẫn hợp lệ vì chưa đặt minItems.
- Mảng có hai ID giống nhau vẫn có thể hợp lệ vì chưa có ràng buộc uniqueItems.
- Một course_id đúng kiểu số chưa chắc tham chiếu khóa học thực sự tồn tại.
- Một số ngữ nghĩa như “chỉ cho học viên đăng ký khóa đang mở” phải kiểm tra ở tầng nghiệp vụ hoặc dữ liệu liên quan.

### 13.3. Khai báo không phải đảm bảo phân quyền

Khai báo kiểu và schema có thể ngăn dữ liệu sai dạng, nhưng không tự xác định **người gọi có quyền thực hiện thao tác không**. Cần xác thực danh tính, quyền truy cập theo tài nguyên, giới hạn tần suất và các quy tắc bảo mật.

Ví dụ, một object cập nhật điểm đúng schema vẫn không được phép ghi vào DB nếu người gọi không phải người có thẩm quyền. Một chương trình khai báo an toàn cần có **ràng buộc đúng và cơ chế thực thi chính sách**.

### 13.4. Contract và implementation là hai tầng

Có thể diễn đạt:

~~~text
Contract:
  Input: danh sách điểm đã xác thực
  Output: trung bình của các điểm có giá trị
  Missing: không biến thành 0
  Empty: trả None nếu không có điểm hợp lệ

Implementation:
  Kiểm tra input
  Lọc các giá trị None
  Cộng và chia theo quy tắc số học
~~~

Contract mô tả **điều kiện cần giữ**; implementation mô tả **cách tính thực sự**. Hai phần bổ trợ nhau. Một đặc tả rõ ràng không tự sinh chương trình hoàn chỉnh trong mọi trường hợp, nhưng nó cung cấp tiêu chuẩn để kiểm chứng chương trình.

## 14. Tính đúng: đặc tả đúng và hiện thực đúng là hai yêu cầu

Lập trình khai báo khuyến khích viết ra **điều kiện đầu ra phải thỏa**, nhưng không tự đảm bảo đặc tả đã phản ánh đúng bài toán. Nếu mô tả mục tiêu sai, bộ giải có thể thực thi hoàn hảo một mục tiêu sai.

### 14.1. Tiền điều kiện và hậu điều kiện

Cho một phép tính nhận n số nguyên và trả phần tử lớn nhất. Một đặc tả cần làm rõ miền đầu vào:

\[
n\geq1,\qquad A=(a_1,\ldots,a_n).
\]

Kết quả m phải thỏa:

\[
m\in A
\quad\land\quad
\forall x\in A,\ x\leq m.
\]

Đây là mô tả **cái gì đúng** về kết quả. Một cách hiện thực có thể dùng vòng lặp duy trì max; cách khác dùng hàm max của thư viện; trong hệ khác có thể dùng phép tổng hợp.

Với A rỗng, điều kiện \(m\in A\) không thể thỏa. Đặc tả phải quyết định trả lỗi, một giá trị Option/None hoặc có một quy ước riêng; không được âm thầm lấy 0 làm max nếu 0 có thể không thuộc dữ liệu.

### 14.2. Suy luận từ đặc tả đến thuật toán

Một vòng lặp mệnh lệnh tìm max có thể được chứng minh bằng bất biến:

\[
m_k=\max(a_1,\ldots,a_k).
\]

Khởi tạo m1=a1; mỗi bước đặt \(m_{k+1}=\max(m_k,a_{k+1})\); kết thúc với mn thỏa hậu điều kiện.

Nếu dùng một biểu thức khai báo như max(A), việc kiểm chứng có thể chuyển sang **hợp đồng của thư viện**: max nhận miền đầu vào nào, xử lý thứ tự, NaN hoặc kiểu so sánh ra sao? Cách viết ngắn hơn không loại bỏ nhu cầu hiểu hợp đồng.

### 14.3. Tương đương về kết quả khác tương đương quan sát

Hai chương trình có thể trả cùng danh sách kết quả nhưng khác:

- Thứ tự phần tử.
- Số lần thực thi callback và log.
- Thời điểm gửi HTTP request.
- Khả năng thất bại và thời gian hoàn tất.
- Trạng thái DB bị ghi.
- Tài nguyên bị cấp phát hoặc giải phóng.

Khi thay một vòng lặp bằng map/filter, hoặc thay một truy vấn bằng truy vấn tối ưu hóa khác, phải hỏi **loại tương đương nào** đang được yêu cầu.

Nếu kết quả được xem là tập hợp, thứ tự có thể không quan trọng; nếu đó là một log hoặc một bảng được hiển thị, thứ tự lại có thể là một phần của hợp đồng.

### 14.4. Kết quả cần có có thể là một quan hệ, không chỉ một giá trị

Trong bài toán quy tắc truy cập, người viết có thể nêu:

\[
Allowed(u,r)\iff
Role(u)=Instructor
\land Owns(u,r).
\]

Điều kiện nói người dùng u chỉ có quyền với tài nguyên r nếu có vai trò Instructor và sở hữu r theo quy tắc minh họa. Nhưng ứng dụng thực tế có thể có nhiều chính sách cấp quyền khác; cần mô hình hóa chính xác trường hợp quản trị viên, nhóm lớp và quyền bị thu hồi.

Một hệ logic trả TRUE cho Allowed không tự **ngăn truy cập trái phép** nếu endpoint không kiểm tra kết quả đó trước thao tác ghi. Đặc tả và nơi **thực thi chính sách** đều quan trọng.

### 14.5. Kiểm thử thuộc tính giúp xác minh đặc tả

Một đặc tả khai báo có thể được dùng để sinh các **thuộc tính kiểm thử**. Với hàm lọc số chẵn:

~~~python
def even_numbers(values: list[int]) -> list[int]:
    return [x for x in values if x % 2 == 0]


data = [3, 4, 4, 7, 10]
result = even_numbers(data)

assert all(x % 2 == 0 for x in result)
assert result == [4, 4, 10]
~~~

Thuộc tính all chỉ khẳng định mọi kết quả đều chẵn, chưa đủ chứng minh **không bỏ sót** số chẵn hoặc **không thêm** số không xuất hiện. Cần thêm điều kiện bảo toàn thứ tự và số lần xuất hiện theo đặc tả. Đây là minh họa vì sao một vài điều kiện đúng chưa nhất thiết tạo **đặc tả đầy đủ**.

## 15. Hiệu năng, độ phức tạp và giới hạn tối ưu hóa tự động

Mô tả kết quả ở mức cao có thể giúp hệ thực thi chọn chiến lược tốt, nhưng không có mệnh đề tổng quát “khai báo nhanh hơn mệnh lệnh” hoặc ngược lại.

### 15.1. Cùng kết quả, nhiều kế hoạch

Để tìm các đỉnh đạt tới được từ A trong đồ thị:

~~~text
Kết quả cần có:
  R = các đỉnh v có một đường đi từ A tới v.
~~~

Cách thực thi có thể là:

- BFS với danh sách kề: \(O(V+E)\) cho việc duyệt toàn đồ thị.
- DFS với danh sách kề: \(O(V+E)\).
- BFS dựa trên ma trận kề đầy đủ: \(O(V^2)\) trong trường hợp xấu.
- Một hệ quy tắc Datalog tính bao đóng bắc cầu bằng nhiều vòng suy diễn.
- Một hệ có chỉ mục reachability đã xây dựng trước.

Các cách có thể trả cùng **tập đỉnh** nhưng có chi phí khởi tạo, bộ nhớ và khả năng cập nhật khác nhau. Bản thân công thức logic về khả đạt **không ấn định Big-O của bộ giải**.

### 15.2. Độ phức tạp của biểu thức khai báo tùy primitive

~~~python
result = sorted(x for x in values if predicate(x))
~~~

Phân tích thông thường:

- Quét n phần tử và kiểm tra predicate(x): \(O(n\cdot C_P)\) nếu mỗi lần kiểm tra tốn \(C_P\) tương ứng.
- Nếu k phần tử được chọn, sắp xếp thường có chi phí \(O(k\log k)\) so sánh trong mô hình sắp xếp dựa trên so sánh.
- Bộ nhớ đầu ra cần chứa k phần tử, cùng chi phí bổ sung tùy cách triển khai.

Nếu predicate gọi DB hoặc xử lý chuỗi rất dài, **không thể** mặc định \(C_P=O(1)\). Nếu key sắp xếp là một phép tính đắt, cũng cần cộng chi phí tạo khóa theo API được sử dụng.

Vì vậy code ngắn không tự đồng nghĩa chi phí thấp.

### 15.3. Những trường hợp khai báo dễ chậm

- **N+1 queries:** Một vòng lặp ở tầng ứng dụng phát thêm một truy vấn DB cho mỗi hàng thay vì JOIN hoặc batch.
- **Tổng hợp toàn bộ dữ liệu:** COUNT hoặc ORDER BY trên tập rất lớn khi chỉ cần một tập con.
- **Suy diễn logic đệ quy:** Không có giới hạn miền hoặc chiến lược đánh giá phù hợp.
- **Tối ưu hóa tổ hợp:** Số nghiệm có thể tăng rất nhanh theo số biến.
- **UI cập nhật quá nhiều:** Một thay đổi trạng thái khiến nhiều phần tử phải tính lại.
- **Reconciliation liên tục:** Cấu hình không ổn định hoặc controller liên tục cố đạt trạng thái không thể đạt.

Giải pháp thường không phải “bỏ khai báo”, mà là **thu hẹp đặc tả, thêm điều kiện dữ liệu, tối ưu cấu trúc, đo kế hoạch hoặc thay chiến lược**.

### 15.4. Kết quả nhanh chưa chắc đủ

Một truy vấn trả đúng nhưng mất 15 giây có thể không đáp ứng SLA 200 ms. Một solver trả nghiệm tối ưu nhưng dùng hết RAM chưa chắc thích hợp sản xuất. Một controller giữ desired state nhưng liên tục xóa và tạo tài nguyên có thể làm gián đoạn hệ thống.

**Yêu cầu phi chức năng** như độ trễ đuôi, thông lượng, dung lượng bộ nhớ, độ tin cậy và bảo mật phải được kiểm tra ngoài đặc tả kết quả logic.

### 15.5. Khi cần can thiệp kế hoạch thực thi

Một nền tảng khai báo có thể cho phép:

- Thêm chỉ mục hoặc thống kê.
- Cấu hình phân vùng và mức song song.
- Thay đổi chiến lược lưu trữ.
- Giới hạn thời gian solver.
- Đặt độ ưu tiên tác vụ.
- Chỉ rõ yêu cầu caching và batching.

Những công cụ này **bổ sung quyền điều khiển** mà không nhất thiết phá mô hình khai báo. Nhưng các tùy chọn quá phụ thuộc thực thi có thể làm chương trình khó di chuyển giữa các nền tảng.

## 16. Tác dụng phụ, thứ tự và tính tất định

Lập trình khai báo thường diễn đạt **quan hệ giữa dữ liệu**. Khi chương trình phải ghi DB, gửi thông điệp, đọc đồng hồ hoặc phản ứng với người dùng, tác dụng phụ cần có hợp đồng riêng.

### 16.1. Cùng kết quả chưa chắc cùng vết thực thi

~~~python
events = []

def emit(x: int) -> int:
    events.append(x)
    return x * 2

result = list(map(emit, [1, 2, 3]))

assert result == [2, 4, 6]
assert events == [1, 2, 3]
~~~

Nếu một hệ tối ưu hóa giả định callback thuần, nó có thể muốn hoãn hoặc chia việc; nhưng callback emit tạo tác dụng phụ có thứ tự. Một framework muốn an toàn phải có **quy tắc về thực thi callback có tác dụng phụ**. Không được tự dựa trên một thứ tự xử lý nếu hợp đồng không bảo đảm.

### 16.2. Query thuần và thao tác ghi có tính chất khác

Một SELECT ở điều kiện dữ liệu cố định có thể được xem là phép tính tạo kết quả từ snapshot dữ liệu. Nhưng UPDATE thay đổi bảng; gửi một email hoặc thu tiền càng không thể coi là phép tính thuần theo giá trị trả về.

Đặc tả tác dụng phụ nên nêu:

- Trạng thái nào được thay đổi?
- Khi nào được xem là thành công?
- Nếu gặp lỗi giữa chừng, có rollback không?
- Nếu gọi lại, có gây tác dụng trùng không?
- Những tác dụng nào phải có thứ tự trước–sau?

Khai báo rằng “đơn phải ở trạng thái PAID” không đồng nghĩa chỉ cần gửi lệnh ghi PAID một lần rồi bỏ qua mọi trường hợp thất bại.

### 16.3. Tính idempotent phụ thuộc phạm vi quan sát

Một thao tác đặt thuộc tính published=true có thể idempotent ở cấp giá trị cuối của cột; gọi hai lần vẫn published=true. Nhưng nếu mỗi lần gọi còn **gửi email**, có thể tạo hai thông báo trùng.

Vì thế:

\[
F(F(s))=F(s)
\]

chỉ có ý nghĩa sau khi xác định **F và trạng thái s bao gồm những tác dụng nào**. Trong hệ mạng, cần chính sách idempotency key, deduplication, điều kiện phiên bản hoặc giao dịch tùy yêu cầu.

### 16.4. Đồng thời và tính nhất quán

Một hệ điều phối khai báo có thể chạy nhiều tác vụ độc lập song song. Nhưng nếu hai tác vụ cùng cập nhật một bản ghi, có thể xảy ra race condition hoặc lost update.

Ví dụ hai yêu cầu cùng đọc tồn kho 10, mỗi yêu cầu giảm 3 rồi ghi 7. Kết quả cuối có thể là 7 dù hai đơn đều thành công, trong khi sau hai giao dịch thật sự thành công thì tồn kho cần là 4.

Một hàm thuần tính ra 7 từ 10 và 3 vẫn có thể **đúng riêng lẻ**. Vấn đề nằm ở bước **đọc–sửa–ghi có cạnh tranh**. Cần giao dịch, cập nhật có điều kiện hoặc cơ chế nhất quán phù hợp.

### 16.5. Tính tái lập cần đủ thông tin đầu vào

Nếu pipeline phụ thuộc:

- Giờ hiện tại.
- Một cơ sở dữ liệu đang thay đổi.
- Nguồn ngẫu nhiên.
- Thứ tự hàng không được cam kết.
- Phiên bản thư viện hoặc cấu hình môi trường.

thì cùng “một truy vấn hoặc biểu thức” có thể cho kết quả khác. Để tái lập, cần **snapshot/version đầu vào**, seed và quy tắc số học, thứ tự/tiêu chí gỡ hòa hoặc một hợp đồng nhất quán đủ rõ.

## 17. Đọc lỗi và quan sát hệ thống khai báo

Một khó khăn khi dùng tầng khai báo là **mã nguồn mô tả mục tiêu** còn hành vi chi tiết nằm trong framework hoặc bộ giải. Khi kết quả sai/chậm, cần biết nên quan sát tầng nào.

### 17.1. Năm lớp câu hỏi khi debug

~~~text
1. Business intent:
   Mục tiêu có được mô tả chính xác chưa?
        |
        v
2. Declarative specification:
   Query/rule/schema/desired state có đúng không?
        |
        v
3. Execution strategy:
   Plan, optimizer, solver, scheduler chọn gì?
        |
        v
4. Runtime environment:
   Dữ liệu, tài nguyên, mạng, quyền, cấu hình ra sao?
        |
        v
5. Observable outcome:
   Kết quả, log, độ trễ, trạng thái cuối là gì?
~~~

Chỉ thấy câu SQL trông “đúng” không chứng minh bảng đầu vào đúng; chỉ thấy YAML valid không chứng minh pod chạy; chỉ thấy component render đẹp không chứng minh backend đã lưu dữ liệu thành công.

### 17.2. SQL: kiểm tra kế hoạch và dữ liệu đầu vào

Khi kết quả thiếu hàng:

- Kiểm tra điều kiện JOIN.
- Kiểm tra WHERE có vô tình loại NULL hoặc hàng LEFT JOIN không khớp không.
- Kiểm tra COUNT(*) và COUNT(column) có bị nhầm.
- Kiểm tra DISTINCT có gộp trùng một cách không mong muốn.
- Kiểm tra ORDER BY nếu thứ tự là yêu cầu.

Khi quá chậm: xem EXPLAIN, index, số hàng dự kiến/thực, thông số I/O và thống kê. **Không tự sửa truy vấn chỉ để tăng tốc nếu thay đổi ngữ nghĩa kết quả**.

### 17.3. Solver: xem trạng thái và ràng buộc

Nếu solver báo vô nghiệm, có thể một số ràng buộc đang mâu thuẫn. Một số công cụ hỗ trợ **unsat core** hoặc chẩn đoán ràng buộc liên quan. Nếu solver timeout, cần phân biệt “chưa giải được” với “không tồn tại nghiệm”.

Nếu kết quả thỏa ràng buộc nhưng không phù hợp kỳ vọng, kiểm tra **mục tiêu nào chưa được khai báo** và ràng buộc nào cho phép nhiều nghiệm.

### 17.4. UI: quan sát props, state, effects

Nếu giao diện cũ không cập nhật:

- State thực tế có đổi chưa?
- Thành phần có nhận props mới không?
- Dữ liệu có bị mutate tại chỗ làm framework không phát hiện theo quy tắc của nó không?
- Request bất đồng bộ có trả kết quả cũ sau kết quả mới không?
- Effect có bị chạy lại hoặc thiếu cleanup không?

Phải quan sát cả **trạng thái ứng dụng** và **tác dụng phụ**, không chỉ phần giao diện được mô tả.

### 17.5. IaC: plan và observed state

Nếu Deployment mong muốn ba replica nhưng chỉ có một ready, cần kiểm tra:

- Desired replicas có được áp dụng tới đúng resource không?
- Controller có nhìn thấy tài nguyên không?
- Scheduler có đủ tài nguyên không?
- Pod đã chạy nhưng chưa ready hay đang lỗi image?
- Các chính sách quyền, mạng, storage có ngăn hoạt động không?

Một tệp hợp lệ cú pháp chỉ trả lời tầng đầu; trạng thái thực tế cần **telemetry, logs, events và status** tương ứng.

## 18. Khi nào chọn phong cách khai báo, mệnh lệnh hoặc kết hợp?

### 18.1. Những tình huống thiên về khai báo

**Truy vấn dữ liệu:** Cần nêu tập kết quả, phép JOIN, lọc và tổng hợp mà nền tảng DB có thể tối ưu.

**Quy tắc/ràng buộc:** Cần mô tả các điều kiện thỏa, khi thuật toán tìm nghiệm phức tạp và có solver thích hợp.

**UI theo trạng thái:** Muốn nêu kết quả render cho trạng thái hiện hành, tránh tự quản lý quá nhiều thao tác DOM.

**Hạ tầng desired state:** Muốn mô tả trạng thái cần duy trì và cho phép một controller hòa giải theo thời gian.

**Build dependency:** Muốn công cụ tự xác định thứ tự và tránh chạy lại những tác vụ không cần thiết.

**Pipeline dữ liệu:** Muốn mô tả các phép lọc, biến đổi, tổng hợp độc lập với chi tiết quản lý vòng lặp.

### 18.2. Những tình huống vẫn cần kiểm soát mệnh lệnh chi tiết

- Driver phần cứng, thuật toán thời gian thực hoặc xử lý I/O với giới hạn chặt.
- Phép biến đổi có thứ tự tác dụng phụ bắt buộc.
- Thuật toán chuyên dụng mà ngôn ngữ khai báo không biểu đạt đủ.
- Xử lý trạng thái giao dịch phức tạp, bù trừ lỗi, giao thức mạng.
- Tối ưu rất thấp ở bộ nhớ, CPU, SIMD hoặc cấu trúc dữ liệu tùy biến.

Tuy nhiên, một hệ thời gian thực vẫn có thể sử dụng schema khai báo cho cấu hình; một ứng dụng SQL vẫn phải xử lý lỗi bằng code mệnh lệnh. **Hai phong cách thường cùng tồn tại ở các tầng khác nhau**.

### 18.3. Cách chọn dựa trên ranh giới trách nhiệm

Một cách phân ranh giới:

| Vấn đề | Mô tả ở mức khai báo | Điều vẫn cần hiện thực |
| --- | --- | --- |
| Dữ liệu cần truy vấn | Điều kiện SELECT/JOIN/GROUP | Index, transaction, connection, quyền |
| Quy tắc nghiệp vụ | Bất biến, ràng buộc, bảng chuyển trạng thái | Kiểm tra input, lưu DB, xử lý lỗi |
| UI | Render theo state | Tương tác, đọc API, effect, lifecycle |
| Hạ tầng | Resource và desired state | Controller, quan sát trạng thái, rollback |
| Build | Dependencies và targets | Compiler, công cụ sinh artifact |
| Tối ưu | Hàm mục tiêu và miền nghiệm | Solver, giới hạn, kiểm chứng kết quả |

Đặt phần nào vào câu mô tả và phần nào vào thuật toán phụ thuộc **mức trừu tượng và tính năng được nền tảng cung cấp**. Một thiết kế tốt tối ưu cho **khả năng hiểu, tính đúng và vận hành**, không chạy theo một nhãn phong cách.

## 19. Tình huống xuyên suốt: bảng tiến độ học tập

Để thấy cách khai báo và mệnh lệnh phối hợp, ta xây dựng một tính năng **hiển thị số khóa học đã hoàn thành của từng học viên**.

### 19.1. Yêu cầu nghiệp vụ chính xác

Hệ thống có:

- Bảng students: student_id và full_name.
- Bảng enrollments: student_id, course_id và status.
- Trạng thái COMPLETED nghĩa lượt đăng ký đã hoàn thành.
- Một học viên có thể có nhiều bản ghi cho cùng course_id theo dữ liệu lịch sử.

Yêu cầu:

1. Liệt kê **mọi học viên**, kể cả người chưa hoàn thành khóa nào.
2. Mỗi học viên xuất hiện **đúng một dòng**.
3. completed_count là số **course_id phân biệt** có bản ghi COMPLETED.
4. Sắp giảm dần theo completed_count; khi bằng nhau, sắp tăng theo student_id.
5. Khi chưa đọc được DB, **không giả vờ kết quả là danh sách rỗng**.
6. Không lộ thông tin học viên mà người gọi không có quyền xem.

Đây là một đặc tả có tính khai báo về **đầu ra được phép**, rõ hơn câu “hiển thị tiến độ”.

### 19.2. Dữ liệu minh họa

Bảng students:

| student_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |

Bảng enrollments:

| student_id | course_id | status |
| ---: | ---: | --- |
| 1 | 10 | COMPLETED |
| 1 | 10 | COMPLETED |
| 1 | 11 | COMPLETED |
| 1 | 12 | IN_PROGRESS |
| 3 | 10 | COMPLETED |

Học viên An có ba **bản ghi** COMPLETED nhưng chỉ có **hai khóa học phân biệt** đã hoàn thành. Bình không có bản ghi đăng ký; Chi có một khóa hoàn thành.

Kết quả mong muốn:

| student_id | full_name | completed_count |
| ---: | --- | ---: |
| 1 | An | 2 |
| 3 | Chi | 1 |
| 2 | Bình | 0 |

Đặc tả không được nhầm COUNT(*) với COUNT(DISTINCT course_id); không được làm mất Bình vì không có bản ghi enrollments.

### 19.3. Câu truy vấn khai báo

~~~sql
SELECT s.student_id,
       s.full_name,
       COUNT(DISTINCT e.course_id) AS completed_count
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
 AND e.status = 'COMPLETED'
GROUP BY s.student_id, s.full_name
ORDER BY completed_count DESC, s.student_id ASC;
~~~

Giả định e.course_id là khóa không NULL trong những bản ghi hợp lệ; DISTINCT đếm mỗi khóa một lần theo nhóm. Nhờ điều kiện COMPLETED nằm trong ON của LEFT JOIN, Bình vẫn được giữ trong kết quả; COUNT(DISTINCT e.course_id) bằng 0 cho nhóm không có course_id khớp.

Câu truy vấn mô tả kết quả nhưng **không chỉ định** DB dùng index, hash aggregate hay sort. Hệ DB quyết định kế hoạch phù hợp.

### 19.4. Một thuật toán tham chiếu bằng Python

Để kiểm tra ngữ nghĩa trên dữ liệu nhỏ, có thể viết một phiên bản mệnh lệnh rõ ràng:

~~~python
students = [
    {"student_id": 1, "full_name": "An"},
    {"student_id": 2, "full_name": "Bình"},
    {"student_id": 3, "full_name": "Chi"},
]

enrollments = [
    {"student_id": 1, "course_id": 10, "status": "COMPLETED"},
    {"student_id": 1, "course_id": 10, "status": "COMPLETED"},
    {"student_id": 1, "course_id": 11, "status": "COMPLETED"},
    {"student_id": 1, "course_id": 12, "status": "IN_PROGRESS"},
    {"student_id": 3, "course_id": 10, "status": "COMPLETED"},
]

completed_by_student = {
    student["student_id"]: set()
    for student in students
}

for enrollment in enrollments:
    if enrollment["status"] == "COMPLETED":
        sid = enrollment["student_id"]
        completed_by_student[sid].add(enrollment["course_id"])

report = [
    (
        student["student_id"],
        student["full_name"],
        len(completed_by_student[student["student_id"]]),
    )
    for student in students
]

report.sort(key=lambda row: (-row[2], row[0]))

assert report == [
    (1, "An", 2),
    (3, "Chi", 1),
    (2, "Bình", 0),
]
~~~

Phiên bản này giả định mọi enrollment.student_id đều thuộc bảng students; nếu có khóa ngoại mồ côi, code có thể báo lỗi khi truy cập dict. Đó có thể là phản ứng mong muốn trong dữ liệu nội bộ cần toàn vẹn; một hệ thống nhập dữ liệu thực tế phải có chính sách reject/quarantine tương ứng.

Đoạn Python diễn tả **một kế hoạch cụ thể**: tạo ánh xạ các set, duyệt enrollments, tạo báo cáo, sắp xếp. Nó là điểm tham chiếu kiểm thử cho kết quả SQL nhưng không đồng nghĩa cùng ngữ nghĩa ở mọi trường hợp kiểu dữ liệu, NULL hoặc collation nếu chưa mô hình hóa thêm.

### 19.5. So sánh logic đầu ra và chi phí

| Yếu tố | SQL khai báo | Python tham chiếu |
| --- | --- | --- |
| Đặc tả số khóa phân biệt | COUNT(DISTINCT e.course_id) | Set của course_id |
| Giữ học viên không có đăng ký | LEFT JOIN từ students | Khởi tạo dict cho mọi student |
| Sắp thứ tự | ORDER BY với khóa phụ | sort theo (-count, id) |
| Cách thực thi | DBMS chọn kế hoạch | Code chọn dict, set, list, sort |
| Nguồn dữ liệu | Bảng DB và transaction | Dữ liệu đã đưa vào bộ nhớ |
| Rủi ro | JOIN, NULL, plan, quyền DB | RAM, dữ liệu mồ côi, alias/mutation |
| Độ phức tạp | Phụ thuộc plan và index | Phụ thuộc số students, enrollments, số hàng kết quả |

Cả hai đều có ưu điểm trong phạm vi tương ứng. SQL thuận lợi khi dữ liệu nằm trong DB và DB có thể tổng hợp gần nơi lưu; Python thuận tiện khi cần logic rất đặc thù, kiểm tra nhanh trên tập nhỏ hoặc tái sử dụng trong môi trường khác.

### 19.6. API và giao diện: nối nhiều lớp khai báo

Nếu một endpoint trả:

~~~json
[
  {"student_id": 1, "full_name": "An", "completed_count": 2},
  {"student_id": 3, "full_name": "Chi", "completed_count": 1},
  {"student_id": 2, "full_name": "Bình", "completed_count": 0}
]
~~~

thì giao diện có thể mô tả bảng từ dữ liệu này. Khi DB không truy cập được, endpoint cần một trạng thái lỗi có cấu trúc; **không nên trả []** nếu điều đó làm người dùng hiểu rằng không có học viên.

Nếu có phân quyền, truy vấn cần lọc phạm vi dữ liệu được phép xem hoặc thông qua tầng thực thi chính sách. Việc đặc tả “mọi học viên” ở cấp chức năng phải được **giới hạn bởi quyền của người gọi**.

### 19.7. Điều gì xảy ra khi dữ liệu thay đổi?

Học viên vừa hoàn thành một khóa khi truy vấn đang chạy. Báo cáo có phản ánh thay đổi này không? Câu trả lời phụ thuộc snapshot/transaction isolation, thời điểm đọc và mô hình nhất quán.

Một giao diện cũng có thể hiển thị dữ liệu cũ do cache hoặc request trước trả về sau request mới. Do đó, **kết quả khai báo đúng theo một snapshot** không đồng nghĩa người dùng luôn nhìn trạng thái cập nhật tức thời.

Đây là cầu nối giữa phong cách khai báo, hệ quản trị DB, mạng, concurrency và thiết kế API.

## 20. Quy trình viết một đặc tả khai báo hữu ích

**Bước 1 — Viết câu mục tiêu có thể kiểm chứng.** Không chỉ “danh sách phù hợp”, mà là “mọi học viên có completed_count theo số course_id phân biệt, gồm cả người có số đếm 0”.

**Bước 2 — Xác định miền và kiểu dữ liệu.** Tập hay danh sách? Có thứ tự không? Dữ liệu có trùng không? Có thể NULL hoặc không có bản ghi không?

**Bước 3 — Tách điều kiện bắt buộc và tiêu chí tùy chọn.** Ràng buộc cứng phải luôn đúng; mục tiêu tối ưu như độ trễ thấp hoặc quãng đường ngắn là tiêu chí bổ sung.

**Bước 4 — Phát biểu quan hệ hoặc bất biến.** Ví dụ “mỗi khóa được đếm một lần”, “mỗi task chỉ chạy sau các dependency”, “đơn không được vừa CANCELLED vừa PAID”.

**Bước 5 — Xác định nhiều kết quả hợp lệ có được không.** Nếu có nhiều nghiệm, có cần một kết quả xác định, thứ tự, tiêu chí gỡ hòa hoặc nghiệm tối ưu không?

**Bước 6 — Chọn công cụ phù hợp.** SQL cho dữ liệu quan hệ, cấu trúc hàm cho biến đổi, Datalog/Prolog cho quy tắc, solver cho ràng buộc, framework UI cho render theo state, controller cho desired state.

**Bước 7 — Kiểm tra đặc tả trên ví dụ nhỏ.** Tạo cả trường hợp bình thường, rỗng, trùng, thiếu, không có nghiệm và đầu vào không hợp lệ; viết kết quả mong muốn bằng tay.

**Bước 8 — Xác định ranh giới tác dụng phụ.** Bộ mô tả chỉ quyết định kết quả hay còn thay đổi DB, gửi thông điệp, tạo tài nguyên? Có yêu cầu rollback hoặc retry không?

**Bước 9 — Xác định tính nhất quán và thời gian.** Dữ liệu được đọc từ snapshot nào? Độ mới ra sao? Có thể thay đổi khi chạy không? Một controller có cam kết cuối cùng đạt desired state không?

**Bước 10 — Xem xét kế hoạch và tài nguyên.** Đo thời gian, bộ nhớ, số hàng, số lần truy vấn, I/O và số vòng solver. Nếu cần, thêm chỉ mục hoặc chọn mô hình khác.

**Bước 11 — Xác minh kết quả và các bất biến.** Dùng test nhỏ, test thuộc tính, đối chiếu với hiện thực tham chiếu, kiểm tra trạng thái cuối và lỗi; không chỉ dựa vào việc chương trình không báo exception.

**Bước 12 — Tài liệu hóa giới hạn.** Ghi rõ miền đầu vào, những trường hợp không được hỗ trợ, giới hạn solver, điều kiện hiệu năng, quyền truy cập và tác dụng phụ để người khác không suy rộng sai.

### 20.1. Mẫu đặc tả ngắn

~~~text
Tên chức năng:
Mục tiêu:
Đầu vào / nguồn:
Kiểu dữ liệu và miền:
Ngữ nghĩa null / missing / empty:
Kết quả cần có:
Thứ tự và chính sách trùng:
Ràng buộc / bất biến:
Nhiều nghiệm? Nếu có, tiêu chí chọn:
Tác dụng phụ:
Trạng thái nhất quán / snapshot:
Điều kiện lỗi, timeout:
Giới hạn thời gian và bộ nhớ:
Công cụ thực thi:
Bằng chứng / kiểm thử:
~~~

Mẫu này giúp tránh một lỗi phổ biến: biểu thức khai báo ngắn nhưng **hợp đồng dữ liệu bị bỏ ngỏ**, khiến hệ thực thi phải làm việc với những giả định chưa được nói rõ.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai hoặc thiếu | Cách hiểu đúng |
| --- | --- | --- |
| “Khai báo là không có thuật toán” | Bộ giải và runtime vẫn dùng thuật toán | Người viết không phải chỉ rõ toàn bộ các bước |
| “Khai báo không có vòng lặp” | Thực thi có thể dùng lặp/đệ quy | Trọng tâm là mô tả kết quả/quan hệ |
| “Khai báo luôn thuần và không có tác dụng phụ” | SQL UPDATE, IaC apply, UI effects thay đổi trạng thái | Khai báo và tính thuần là hai chiều khác nhau |
| “SQL luôn nhanh hơn code mệnh lệnh” | Phụ thuộc query plan, index, dữ liệu | Đo đạc và tối ưu theo workload |
| “Truy vấn không ORDER BY vẫn có thứ tự ổn định” | DB không cam kết thứ tự kết quả nếu không chỉ rõ | Dùng ORDER BY và khóa gỡ hòa |
| “SQL là tập hợp toán học nên không có trùng” | SQL mặc định thường có ngữ nghĩa bag | Chỉ dùng DISTINCT khi nghiệp vụ yêu cầu |
| “LEFT JOIN có nghĩa giữ mọi hàng sau mọi WHERE” | WHERE có thể loại hàng không khớp | Đặt điều kiện đúng theo ngữ nghĩa |
| “NULL là số 0 hoặc tập rỗng” | UNKNOWN khác KnownEmpty | Ghi hợp đồng missing/null/empty |
| “Khai báo các điều kiện thì solver tìm nghiệm duy nhất” | Có thể nhiều nghiệm hoặc vô nghiệm | Nêu tiêu chí chọn hoặc mục tiêu tối ưu |
| “Solver timeout chứng minh không có nghiệm” | Chưa giải xong khác vô nghiệm đã chứng minh | Phân biệt UNKNOWN, UNSAT, SAT |
| “Datalog tự hiểu dữ liệu nguồn là đầy đủ” | Quy tắc negation và giả định nguồn dữ liệu khác nhau | Nêu ngữ nghĩa thế giới đóng/mở |
| “map/filter luôn không có side effect” | Callback có thể sửa trạng thái | Kiểm tra hợp đồng callback |
| “Generator được định nghĩa là đã thực thi hoàn toàn” | Generator có thể lazy và chỉ tiêu thụ một lần | Phân biệt mô tả pipeline và lúc thực thi |
| “React render mô tả UI nên event handler không có mutation” | State và effects vẫn thay đổi | Tách render và tác dụng phụ |
| “Kubernetes replicas=3 bảo đảm có ba pod ready” | Tài nguyên, lỗi image, scheduler có thể ngăn đạt desired | Phân biệt desired, observed, ready |
| “Một Makefile chỉ có lệnh mệnh lệnh” | Dependency graph là phần khai báo | Một hệ thống có thể lai nhiều phong cách |
| “Schema đúng thì API tự an toàn” | Thiếu phân quyền, kiểm tra tham chiếu hoặc rate limit | Kết hợp schema với chính sách bảo mật |
| “Chỉ cần kết quả đúng trên một ví dụ” | Có thể quên đầu vào trống, trùng hoặc thiếu | Dùng đặc tả và test biên |
| “Code càng ngắn thì độ phức tạp càng nhỏ” | Hàm thư viện và solver có chi phí ẩn | Phân tích primitive và kế hoạch thực thi |
| “Khai báo đạt mục tiêu ngay khi áp dụng” | Tác dụng có thể bất đồng bộ và thất bại | Theo dõi trạng thái, lỗi và cơ chế hòa giải |

## 22. Bài tập thực hành và hướng giải

### Bài tập 1 — Hai cách viết cùng mục tiêu

Cho danh sách [5,2,8,1,4]. Hãy viết một cách mệnh lệnh và một cách thiên về khai báo để lấy các số chẵn theo thứ tự tăng dần, giữ trùng nếu có.

**Đáp án mẫu:**

~~~python
values = [5, 2, 8, 1, 4]

imperative = []
for x in values:
    if x % 2 == 0:
        imperative.append(x)
imperative.sort()

declarative = sorted(x for x in values if x % 2 == 0)

assert imperative == declarative == [2, 4, 8]
~~~

Cách thứ hai ẩn một phần thao tác tạo/duyệt danh sách trong các primitive. Cả hai vẫn dùng thuật toán và có thể đúng theo cùng đặc tả.

### Bài tập 2 — SQL và thứ tự kết quả

Một người viết SELECT title FROM courses WHERE level='BEGINNER' rồi cho rằng đầu ra luôn được sắp theo title vì lần đầu nhìn thấy có thứ tự đó. Nhận định đúng không?

**Đáp án:** Không. Khi không có ORDER BY, thứ tự hàng không phải một cam kết. Nếu yêu cầu thứ tự tăng dần theo tên khóa, dùng ORDER BY title ASC và một khóa phụ duy nhất nếu muốn thứ tự xác định cho các tên bằng nhau.

### Bài tập 3 — COUNT(*) và COUNT(DISTINCT)

Bảng enrollments có ba bản ghi COMPLETED cho một học viên, trong đó course_id là [10,10,11]. Hỏi số lượt hoàn thành và số khóa học phân biệt là bao nhiêu?

**Đáp án:** Có 3 bản ghi, nhưng chỉ 2 mã khóa phân biệt. COUNT(*) theo nhóm có thể bằng 3; COUNT(DISTINCT course_id)=2. Chọn phép tổng hợp dựa vào ý nghĩa **lượt** hay **khóa duy nhất**.

### Bài tập 4 — LEFT JOIN và học viên không đăng ký

Một truy vấn từ students LEFT JOIN enrollments, nhưng dùng WHERE enrollments.status='COMPLETED'. Điều gì có thể xảy ra với học viên không có enrollment?

**Đáp án:** Dòng không khớp có cột từ enrollments là NULL; điều kiện WHERE so sánh NULL với 'COMPLETED' thường cho UNKNOWN nên dòng bị loại. Nếu muốn giữ học viên chưa hoàn thành khóa nào, có thể đặt điều kiện COMPLETED trong ON và dùng COUNT trên khóa không NULL phù hợp.

### Bài tập 5 — Hàm map có luôn thuần?

~~~python
history = []
result = list(map(lambda x: (history.append(x), x * 2)[1], [2, 3]))
~~~

Đoạn mã có tác dụng phụ không? Giá trị result và history là gì?

**Đáp án:** Có. Callback append vào history, nên history=[2,3]; result=[4,6]. Cú pháp map không làm callback thuần. Cách viết này còn khó đọc, nên tách việc log khỏi phép tính nếu cần.

### Bài tập 6 — Generator và thời điểm thực thi

~~~python
events = []
g = (events.append(x) or x for x in [1, 2])
~~~

Ngay sau khi tạo g, events chứa gì? Sau next(g) thì sao?

**Đáp án:** Ban đầu events=[] vì thân generator chưa được tiêu thụ. Sau next(g), events=[1], giá trị nhận được là 1 vì append trả None và biểu thức or trả x. Nếu tiếp tục tiêu thụ, events có thể thêm 2. Không nên dựa vào tác dụng phụ trong pipeline nếu nền tảng có thể hoãn thực thi.

### Bài tập 7 — Logic và đường đi

Có các sự kiện edge(A,B), edge(B,C), không có cạnh trực tiếp A→C. Quy tắc “có cạnh thì reachable; nếu reachable(X,Y) và edge(Y,Z) thì reachable(X,Z)” có suy ra reachable(A,C) không?

**Đáp án:** Có, qua B. Đây là đường đi dài hai cạnh. Nếu không có quy tắc phản xạ, reachable(A,A) không nhất thiết được suy ra chỉ từ việc A là đỉnh; cần xác định muốn bao đóng bắc cầu hay bao đóng phản xạ–bắc cầu.

### Bài tập 8 — Solver và nhiều nghiệm

Cho x,y là số nguyên từ 1 đến 3, x<y. Hãy liệt kê nghiệm. Nếu cần nghiệm có tổng x+y nhỏ nhất, phải thêm gì?

**Đáp án:** Nghiệm gồm (1,2), (1,3), (2,3). Nếu cần tổng nhỏ nhất, thêm **hàm mục tiêu minimize(x+y)**; khi ấy nghiệm tối ưu là (1,2). Chỉ phát biểu x<y không buộc solver chọn nghiệm tối ưu.

### Bài tập 9 — SAT, UNSAT và timeout

Một bộ giải được cấu hình giới hạn 1 giây và trả UNKNOWN. Có thể kết luận bài toán không có nghiệm không?

**Đáp án:** Không. UNKNOWN/timeout chỉ nói trong phạm vi công cụ và giới hạn thực thi chưa xác định được kết quả. UNSAT/INFEASIBLE có ý nghĩa mạnh hơn khi solver chứng minh vô nghiệm theo mô hình của nó.

### Bài tập 10 — UI theo state

Cho state completed=4 và total=6, một component render câu “Đã học 4 trên 6 bài”. Khi completed=6, component hiển thị “Đã hoàn thành”. Vì sao đây là cách tiếp cận khai báo?

**Đáp án:** Thành phần mô tả UI như một hàm của state. Người viết không phải chỉ rõ từng thao tác sửa thẻ HTML khi số bài thay đổi. Tuy nhiên sự kiện cập nhật completed, việc tải dữ liệu và effects vẫn cần được quản lý rõ ràng.

### Bài tập 11 — Desired state khác observed state

Một tệp cấu hình yêu cầu replicas=3 nhưng trạng thái cluster báo ready=1. Kết luận nào đúng?

**Đáp án:** Hệ thống chưa đạt trạng thái mong muốn về số replica sẵn sàng. Không thể chỉ từ file YAML khẳng định controller đã thực hiện thành công. Cần kiểm tra scheduling, tài nguyên, image, health và events/status trước khi kết luận nguyên nhân.

### Bài tập 12 — Phụ thuộc build

Một target app phụ thuộc core.o và ui.o. Một người sửa ui.h nhưng quên khai báo ui.o phụ thuộc ui.h. Tại sao incremental build có thể sai?

**Đáp án:** Công cụ không có đủ thông tin rằng ui.o cần được tạo lại sau khi ui.h đổi. Khai báo phụ thuộc thiếu dẫn tới tái sử dụng artifact cũ, dù phần còn lại của Makefile hợp lệ. Một hệ build khai báo đúng phụ thuộc mới có thể chọn kế hoạch xây dựng lại đúng.

### Bài tập 13 — Cùng kết quả, khác side effect

Hàm A trả 10, hàm B cũng trả 10 nhưng gửi một email mỗi lần gọi. Có thể thay B bằng A trong mọi chương trình chỉ vì giá trị trả giống nhau không?

**Đáp án:** Không. Nếu gửi email là một phần yêu cầu, việc thay thế làm mất tác dụng phụ. Tương đương phải được xác định theo **hành vi quan sát được**, không chỉ giá trị trả về.

### Bài tập 14 — Đồ thị thưa và câu truy vấn reachability

Một hệ lưu một triệu đỉnh nhưng mỗi đỉnh chỉ có vài cạnh. Muốn tìm đỉnh đạt tới từ A, có nên xây ngay một ma trận đầy đủ một triệu × một triệu để làm truy vấn khai báo đơn giản hơn?

**Đáp án:** Không nhất thiết, và thường rất tốn bộ nhớ. Ma trận đầy đủ có \(10^{12}\) ô; danh sách kề có chi phí tỷ lệ \(V+E\) với đồ thị thưa. Có thể dùng BFS/DFS trên danh sách kề hoặc một hệ quy tắc có lưu trữ thưa. Cần đánh giá số truy vấn, chỉ mục, chi phí xây dựng và cấu trúc dữ liệu.

### Bài tập 15 — Mô tả báo cáo có đủ chưa?

Yêu cầu “hiển thị những người học giỏi nhất” có đủ để viết truy vấn đúng không?

**Đáp án:** Chưa. Cần định nghĩa “giỏi nhất” dựa trên điểm, số khóa hoàn thành, điểm trung bình hay chỉ số khác; giới hạn thời gian; xử lý người thiếu điểm; có muốn top-k hay tất cả người bằng điểm; thứ tự gỡ hòa; quyền truy cập dữ liệu. Một hệ khai báo không thể suy ra tất cả các quyết định nghiệp vụ còn thiếu.

### Bài tập 16 — Kiểm thử một bộ lọc

Một hàm trả [4,6] khi lọc số chẵn từ [3,4,6]. Chỉ kiểm tra assert all(x % 2 == 0 for x in output) có đủ chứng minh hàm đúng không?

**Đáp án:** Không. Hàm trả [] cũng thỏa điều kiện all trên tập rỗng nhưng bỏ hết kết quả. Cần kiểm tra **đầy đủ, không thêm phần tử ngoài nguồn, số lần xuất hiện và thứ tự** nếu yêu cầu. Bài test ví dụ và test thuộc tính phải phản ánh đặc tả mạnh hơn.

### Bài tập 17 — Dữ liệu thiếu và báo cáo

Ba học viên có số khóa hoàn thành lần lượt 3, 0 và “chưa lấy được do lỗi DB”. Có thể coi dữ liệu người thứ ba bằng 0 để tính báo cáo không?

**Đáp án:** Không tự động. Số 0 là **kết quả đã biết**, khác với chưa truy vấn được. Cần dùng trạng thái lỗi/chưa biết hoặc retry, không biến kết quả chưa xác nhận thành tập dữ liệu rỗng. Nếu muốn điền mặc định, phải có chính sách được ghi nhận và hệ quả thống kê rõ ràng.

### Bài tập 18 — Chọn phong cách phối hợp

Một dịch vụ cần (a) tìm đơn PAID trong DB, (b) tính khoản hoàn tiền, (c) ghi giao dịch hoàn tiền, (d) gửi thông báo. Hãy phân loại phần nào có thể mô tả khai báo, phần nào cần thực thi tác dụng phụ.

**Gợi ý:** (a) phù hợp với truy vấn SQL; (b) có thể là hàm thuần tính số tiền theo quy tắc nghiệp vụ; (c) là ghi DB cần transaction/idempotency; (d) là hiệu ứng mạng hoặc hàng đợi cần retry, theo dõi kết quả và chống gửi trùng. Một kiến trúc tốt dùng **nhiều phong cách ở đúng ranh giới trách nhiệm**, không ép cả quy trình thành thuần hoặc chỉ khai báo.

## 23. Tổng kết

**Lập trình khai báo** đặt trọng tâm vào **đặc tả kết quả cần có, quan hệ cần đúng hoặc trạng thái cần đạt**. Người viết diễn đạt điều kiện và quy tắc, còn một phần lựa chọn cách thực thi được giao cho bộ giải, công cụ hoặc runtime. **Lập trình mệnh lệnh** làm nổi bật chuỗi bước và các cập nhật trạng thái cụ thể. Hai phong cách không loại trừ nhau; một chương trình thực tế thường kết hợp cả hai.

SQL khai báo những hàng cần truy vấn; map/filter mô tả các phép biến đổi; Prolog/Datalog biểu diễn quan hệ suy luận; solver tìm nghiệm của ràng buộc; UI framework render giao diện từ state; Kubernetes và IaC mô tả desired state; công cụ build suy luận thứ tự từ dependency graph. Trong mọi trường hợp, **thuật toán và chi phí thực thi vẫn tồn tại**.

Một đặc tả tốt phải nói rõ **kiểu và miền đầu vào, thứ tự, phần tử trùng, NULL, nghiệm nào được chấp nhận, quyền truy cập, xử lý lỗi và tác dụng phụ**. Hệ thực thi không thể tự biết những điều kiện nghiệp vụ chưa được viết ra. “Khai báo” cũng không đồng nghĩa với không có side effect, thời gian chạy luôn nhanh, kết quả luôn duy nhất hoặc trạng thái mong muốn chắc chắn đã đạt.

Khi thiết kế hệ thống, hãy luôn phân biệt ba tầng: **điều gì cần đúng**, **cơ chế nào sẽ thực thi điều đó** và **làm sao kiểm chứng kết quả thực tế**. Sự phân biệt này là nền tảng để xây dựng chương trình dễ hiểu, có thể tối ưu, kiểm thử và vận hành đáng tin cậy.