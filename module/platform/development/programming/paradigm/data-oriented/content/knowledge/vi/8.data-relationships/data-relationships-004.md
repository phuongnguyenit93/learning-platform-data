# Kết nối dữ liệu bằng khóa và lựa chọn thuật toán join

Một sự kiện học tập có thể chứa `learnerId`, `courseId` và `secondsSpent`, còn tên khóa học và thông tin giảng viên nằm ở tập dữ liệu khác. Khi cần lập báo cáo, chương trình phải **kết nối các bản ghi dựa trên quan hệ giữa khóa của chúng**. Thao tác đó gọi là **join**.

Trong **Data Oriented Programming (DOP)**, join không chỉ là một câu lệnh SQL. Đó là phép biến đổi dữ liệu với hợp đồng cụ thể: khóa nào được so sánh, bản ghi nào được giữ, một khóa có thể khớp bao nhiêu lần và thứ tự đầu ra có ý nghĩa hay không. Sau khi làm rõ ngữ nghĩa, ta mới chọn cách thực hiện: vòng lặp lồng nhau, hash join, merge join hoặc tra chỉ mục. Sự lựa chọn còn phụ thuộc kích thước tập dữ liệu, độ chọn lọc, bộ nhớ, tính cục bộ, cách chia lô và khả năng xử lý song song.

Bài học thuộc chương **Quan hệ dữ liệu**, nhằm giúp bạn biểu diễn hợp đồng rõ ràng, tách dữ liệu khỏi xử lý, tránh trạng thái biến đổi chia sẻ và biết khi nào nên tối ưu cách bố trí bộ nhớ hay cách tổ chức phép join.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt khóa chính, khóa ngoại, khóa ghép và khóa nghiệp vụ; giải thích các ràng buộc duy nhất, `NULL` và chuẩn hóa khóa.
2. Phân biệt chính xác `INNER JOIN`, `LEFT JOIN`, `FULL OUTER JOIN`, `SEMI JOIN` và `ANTI JOIN` về tập bản ghi được giữ.
3. Dự đoán số dòng đầu ra khi quan hệ có lực lượng `1:1`, `1:N` hoặc `N:M`.
4. Viết phép join trong Java bằng `Map`, xây chỉ mục không làm thay đổi tập dữ liệu gốc và bảo vệ kết quả đầu ra.
5. So sánh độ phức tạp và điều kiện áp dụng của nested-loop join, hash join, sort-merge join và index nested-loop join.
6. Phát hiện lỗi phổ biến do khóa trùng, lọc sai vị trí, khác biệt ngữ nghĩa `NULL`, thứ tự đầu ra và dữ liệu đến theo nhiều lô.
7. Chọn chiến lược join theo workload thực tế, tính cả chi phí cấp phát, bộ nhớ đệm CPU, dữ liệu lệch khóa và xử lý phân tán.

## 2. Bài toán xuyên suốt: sự kiện ghi danh và khóa học

Giả sử nền tảng học tập có hai tập bản ghi.

**Tập `Course`:**

| id | title | category |
| --- | --- | --- |
| C01 | Java cơ bản | Programming |
| C02 | SQL thực hành | Database |
| C03 | DOP nhập môn | Programming |

**Tập `Enrollment`:**

| enrollmentId | learnerId | courseId |
| --- | --- | --- |
| E01 | U01 | C01 |
| E02 | U02 | C01 |
| E03 | U03 | C02 |
| E04 | U04 | C99 |

Muốn hiển thị “học viên ghi danh vào khóa nào”, ta cần so sánh:

~~~text
Enrollment.courseId == Course.id
~~~

`E01` và `E02` đều tìm thấy `C01`. `E03` tìm thấy `C02`. `E04` trỏ tới `C99` chưa có trong tập `Course` hiện tại.

Đây là một phép nối theo khóa bằng nhau (*equi-join*). Cần trả lời thêm hai câu hỏi trước khi viết code:

- **Có giữ `E04` trong kết quả không?** Báo cáo ghi danh thường muốn thấy để điều tra dữ liệu thiếu, trong khi báo cáo chỉ các khóa hợp lệ có thể bỏ qua.
- **`Course.id` có duy nhất không?** Nếu không, `E01` có thể khớp nhiều khóa và làm nhân bản dòng đầu ra.

Cùng hai tập dữ liệu có thể sinh các kết quả khác nhau tùy loại join; không thể coi một kiểu join là mặc định đúng cho mọi nghiệp vụ.

## 3. Khóa xác định quan hệ, còn tính duy nhất xác định lực lượng

**Khóa (key)** là một hoặc nhiều trường dùng để định danh, liên kết hoặc phân nhóm bản ghi.

| Loại khóa | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Khóa chính (*primary key*) | `Course.id` | Định danh duy nhất và không `NULL` trong bảng |
| Khóa ngoại (*foreign key*) | `Enrollment.courseId` | Tham chiếu đến định danh của bảng khác |
| Khóa ghép (*composite key*) | `(learnerId, courseId)` | Hai hoặc nhiều trường hợp lại để định danh/so sánh |
| Khóa nghiệp vụ (*natural key*) | Mã khóa học do tổ chức cấp | Có ý nghĩa với miền; có thể thay đổi theo quy tắc nghiệp vụ |
| Khóa thay thế (*surrogate key*) | UUID/ID tạo riêng | Dùng để định danh ổn định khi thuộc tính nghiệp vụ có thể đổi |

**Khóa join phải có ngữ nghĩa chung**. Ví dụ, `Enrollment.courseId` và `Course.id` cùng biểu diễn mã khóa học. Hai trường cùng có kiểu `String` không có nghĩa chúng là cùng loại khóa; nối `learnerId` với `courseId` chỉ vì cả hai là chuỗi sẽ tạo ra quan hệ vô nghĩa.

### 3.1. Quan hệ `1:1`, `1:N` và `N:M`

Giả sử một khóa `k` xuất hiện `a(k)` lần ở bên trái và `b(k)` lần ở bên phải. Với phép inner equi-join, số cặp kết quả tương ứng với khóa `k` là:

~~~text
rows(k) = a(k) * b(k)
totalRows = SUM(rows(k)) trên mọi khóa có ở cả hai bên
~~~

Ví dụ khóa `C01` có 2 enrollment và 1 course: `2 × 1 = 2` cặp.

Nếu hai tập đều chứa 3 bản ghi có khóa `C01`, một inner join thông thường sinh `3 × 3 = 9` cặp — kể cả khi ứng dụng ban đầu chỉ muốn ghép một tên khóa học cho mỗi enrollment. Đây là **nhân bản dòng do quan hệ nhiều-nhiều**, không phải lỗi thuật toán.

| Quan hệ | Đặc điểm | Điều cần chú ý |
| --- | --- | --- |
| `1:1` | Khóa join duy nhất ở cả hai phía | Một bản ghi tối đa một cặp |
| `1:N` | Khóa duy nhất một phía, lặp phía còn lại | Một bản ghi cha có nhiều bản ghi con |
| `N:M` | Khóa có thể lặp ở cả hai phía | Kết quả có thể tăng rất nhanh vì mọi tổ hợp khớp đều xuất hiện |

Nếu dữ liệu phải là `1:N`, hãy kiểm tra điều kiện duy nhất ở phía `1`. Nếu nghiệp vụ muốn `N:M`, đừng dùng `Map<K, V>` mà tự động ghi đè những giá trị trùng khóa; cần `Map<K, List<V>>` hoặc cấu trúc đa giá trị tương đương.

### 3.2. Ràng buộc toàn vẹn và dữ liệu thực tế

Trong cơ sở dữ liệu quan hệ, khóa ngoại có thể được bảo vệ bằng `FOREIGN KEY`, khiến `E04` không được ghi nếu `C99` không tồn tại — với điều kiện ràng buộc được khai báo, bật và áp dụng trên dữ liệu liên quan.

Trong thực tế, join còn gặp các nguồn không dùng chung một giao dịch: CSV nhập hàng loạt, thông điệp bất đồng bộ, dữ liệu cache hoặc hai dịch vụ độc lập. Lúc ấy, bản ghi thiếu tham chiếu có thể xuất hiện tạm thời và cần chính sách minh bạch: **từ chối, giữ lại để điều tra, đợi dữ liệu bổ sung, hoặc chấp nhận thiếu theo hợp đồng**.

Không nên dựa duy nhất vào kiểu tĩnh để kết luận khóa ngoại hợp lệ. Hai chuỗi `String` có cùng giá trị vẫn cần nguồn dữ liệu có thẩm quyền để chứng minh quan hệ.

### 3.3. Chuẩn hóa khóa trước khi join

Các trường sau có thể được coi là giống hoặc khác tùy hợp đồng:

~~~text
"C01"
" C01 "
"c01"
"C０１"  (chứa ký tự Unicode khác)
~~~

Cần quyết định nhất quán liệu mã khóa học có phân biệt chữ hoa/thường, có được chứa khoảng trắng, hoặc có cần chuẩn hóa Unicode hay không. Không nên tự tiện dùng `toLowerCase` hoặc cắt ký tự nếu cơ chế định danh nguồn không cho phép.

Một mô hình DOP phù hợp là **chuẩn hóa ngay ở ranh giới nhận dữ liệu**, sau đó lưu khóa đã chuẩn hóa và dùng cùng quy tắc cho cả hai nguồn. Việc chuẩn hóa trên mỗi phép tra lặp lại có thể gây chi phí không cần thiết và làm khó truy lỗi.

## 4. Các loại join thay đổi tập kết quả như thế nào?

Dùng dữ liệu ở mục 2, có thể hình dung các phép join thường gặp:

| Phép join | Bản ghi giữ lại | `E04` không khớp `C99` thì sao? |
| --- | --- | --- |
| `INNER JOIN` | Chỉ các cặp khớp ở hai phía | Không xuất hiện |
| `LEFT JOIN` | Mọi bản ghi phía trái, kèm dữ liệu phải nếu khớp | Vẫn xuất hiện; trường phía phải thiếu |
| `RIGHT JOIN` | Mọi bản ghi phía phải, kèm dữ liệu trái nếu khớp | Không đảm bảo giữ `E04` nếu nó ở phía trái |
| `FULL OUTER JOIN` | Mọi cặp khớp và các bản ghi không khớp ở cả hai phía | Vẫn xuất hiện |
| `SEMI JOIN` | Bản ghi trái có **ít nhất một** đối tượng phải khớp | Không xuất hiện |
| `ANTI JOIN` | Bản ghi trái **không có** đối tượng phải khớp | Xuất hiện |
| `CROSS JOIN` | Mọi cặp kết hợp của hai tập, không cần khóa | `E04` ghép với tất cả course |

Cần phân biệt **inner join** với **semi join**. Nếu một enrollment khớp với hai course do dữ liệu có khóa trùng, inner join trả **hai cặp**; semi join chỉ trả **một enrollment** để xác nhận có tồn tại ít nhất một bản ghi tương ứng.

### 4.1. INNER JOIN: chỉ ghép cặp có khóa khớp

~~~sql
SELECT
    e.enrollment_id,
    e.learner_id,
    e.course_id,
    c.title
FROM enrollment AS e
JOIN course AS c
    ON e.course_id = c.id;
~~~

Kết quả theo dữ liệu ví dụ:

| enrollment_id | learner_id | course_id | title |
| --- | --- | --- | --- |
| E01 | U01 | C01 | Java cơ bản |
| E02 | U02 | C01 | Java cơ bản |
| E03 | U03 | C02 | SQL thực hành |

`E04` không khớp nên bị loại. `C03` cũng không xuất hiện vì chưa có enrollment.

### 4.2. LEFT JOIN: giữ tất cả bên trái

~~~sql
SELECT
    e.enrollment_id,
    e.course_id,
    c.title
FROM enrollment AS e
LEFT JOIN course AS c
    ON e.course_id = c.id;
~~~

Kết quả có thêm `E04` với `c.title = NULL`. `NULL` ở đây thể hiện **không có bản ghi course khớp**, không đồng nghĩa với chuỗi rỗng hoặc khóa học có tên `NULL`.

Nếu `Course.id` là duy nhất, một phép left join từ `Enrollment` sang `Course` theo khóa đó có đúng **một dòng kết quả cho mỗi enrollment**, tính cả những enrollment không khớp. Nếu phía `Course` bị trùng khóa, kết quả có thể nhiều dòng hơn số enrollment.

### 4.3. FULL OUTER JOIN: giữ cả hai phía

~~~sql
SELECT
    e.enrollment_id,
    e.course_id AS enrollment_course_id,
    c.id AS course_id,
    c.title
FROM enrollment AS e
FULL OUTER JOIN course AS c
    ON e.course_id = c.id;
~~~

Ngoài `E04` không khớp, kết quả còn có `C03` chưa có enrollment. Đây là phép join hữu ích khi **đối soát** hai hệ thống. Một số hệ quản trị không hỗ trợ trực tiếp cú pháp `FULL OUTER JOIN`; khi đó cần mô phỏng bằng các phép nối/hợp dữ liệu với hợp đồng về trùng lặp rõ ràng.

### 4.4. SEMI JOIN và ANTI JOIN: câu hỏi tồn tại hay không tồn tại

Để tìm enrollment có khóa học hợp lệ mà không nhân đôi dòng khi một khóa khớp nhiều bản ghi bên phải:

~~~sql
SELECT e.*
FROM enrollment AS e
WHERE EXISTS (
    SELECT 1
    FROM course AS c
    WHERE c.id = e.course_id
);
~~~

Để tìm enrollment trỏ tới course chưa tồn tại:

~~~sql
SELECT e.*
FROM enrollment AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM course AS c
    WHERE c.id = e.course_id
);
~~~

`EXISTS` và `NOT EXISTS` biểu diễn rõ **kiểm tra sự tồn tại**; bộ tối ưu truy vấn có thể biến chúng thành semi/anti join phù hợp. Chúng thường dễ diễn giải hơn việc thực hiện join rồi loại dòng trùng bằng `DISTINCT`.

### 4.5. CROSS JOIN

~~~sql
SELECT e.enrollment_id, c.id
FROM enrollment AS e
CROSS JOIN course AS c;
~~~

Với 4 enrollment và 3 course, kết quả có **12 dòng**. Chỉ dùng khi thực sự cần mọi tổ hợp, chẳng hạn xây ma trận tham số hoặc toàn bộ cặp phương án. Quên điều kiện `ON` khi viết join có thể vô tình tạo tích Descartes rất lớn.

## 5. Những khác biệt SQL dễ làm sai báo cáo

### 5.1. Điều kiện `ON` và `WHERE` không luôn tương đương

Giả sử cần hiển thị **tất cả enrollment**, nhưng chỉ lấy tên khóa học thuộc nhóm `Programming`.

~~~sql
-- Giữ mọi enrollment, kể cả khi course không khớp bộ lọc.
SELECT e.enrollment_id, c.title
FROM enrollment AS e
LEFT JOIN course AS c
    ON e.course_id = c.id
   AND c.category = 'Programming';
~~~

Ở đây `E03` của khóa SQL vẫn xuất hiện nhưng `c.title` là `NULL`, vì điều kiện lọc được đặt ở phần khớp bên phải.

Nếu chuyển điều kiện sang `WHERE`:

~~~sql
-- Chỉ giữ các dòng có course thuộc Programming.
SELECT e.enrollment_id, c.title
FROM enrollment AS e
LEFT JOIN course AS c
    ON e.course_id = c.id
WHERE c.category = 'Programming';
~~~

Lúc này các dòng có `c.category = NULL` bị loại vì điều kiện `WHERE` không đúng, nên kết quả có thể hành xử gần như inner join với trường hợp này. **Đặt bộ lọc ở đâu là quyết định về ngữ nghĩa**, không chỉ về hiệu năng.

### 5.2. `COUNT(*)` sau LEFT JOIN

Nếu cần đếm enrollment của từng khóa học, kể cả khóa chưa có người đăng ký:

~~~sql
SELECT c.id, c.title, COUNT(e.enrollment_id) AS enrollments
FROM course AS c
LEFT JOIN enrollment AS e
    ON e.course_id = c.id
GROUP BY c.id, c.title;
~~~

`COUNT(e.enrollment_id)` đếm những giá trị không `NULL`, nên `C03` có kết quả `0`. Trong khi đó, `COUNT(*)` đếm cả dòng do left join tạo ra, nên `C03` có thể nhận `1` — sai nếu ý nghĩa cần là “số enrollment thật sự”.

Điều kiện này giả định `e.enrollment_id` luôn không `NULL` khi một enrollment thực sự tồn tại, thường đạt được bằng khóa chính.

### 5.3. `NULL` có ngữ nghĩa đặc biệt

Trong SQL, so sánh `NULL = NULL` không trả `TRUE`; nó trả giá trị logic **UNKNOWN**. Vì vậy, equi-join dùng `=` thông thường **không ghép hai khóa `NULL` với nhau**.

Ngược lại, trong một `HashMap` Java, có thể dùng `null` làm khóa và tra trúng một giá trị `null` nếu lập trình viên cho phép. Hai hệ thống vì vậy có thể đưa ra kết quả join khác nhau nếu không có chính sách xử lý missing key.

Một hợp đồng rõ ràng nên chọn một trong các hướng:

- **Không cho khóa join `null`:** xác thực ở ranh giới, đơn giản và an toàn khi đây là định danh bắt buộc.
- **Giữ giá trị thiếu nhưng không cho ghép:** loại khỏi index hoặc coi là hàng không khớp.
- **Ghép các giá trị thiếu theo quy tắc riêng:** phải biểu diễn và kiểm tra tường minh, vì khác equi-join SQL mặc định.

Đừng dùng một khóa sentinel như `"UNKNOWN"` nếu nó có thể trùng với khóa dữ liệu thực.

### 5.4. Thứ tự kết quả không tự được bảo đảm

SQL không cam kết thứ tự kết quả nếu không có `ORDER BY`. Ngay cả một nested-loop join có vẻ đang trả bản ghi theo thứ tự từ bảng đầu tiên, việc đổi kế hoạch thực thi hoặc thêm chỉ mục có thể thay đổi thứ tự.

Nếu báo cáo yêu cầu ổn định, dùng `ORDER BY` trên khóa so sánh đủ để tạo **thứ tự xác định**; ví dụ:

~~~sql
ORDER BY e.enrollment_id, c.id
~~~

Nếu hai dòng vẫn có các trường sort giống hệt nhau, cần bổ sung một định danh duy nhất phù hợp. Tương tự, trong code Java không nên dựa vào thứ tự duyệt `HashMap`.

## 6. Bốn họ thuật toán join và chi phí điển hình

Ký hiệu:

- `N`: số bản ghi phía trái.
- `M`: số bản ghi phía phải.
- `K`: số cặp kết quả thực sự được tạo.
- Các độ phức tạp dưới đây là ước lượng theo mô hình thông thường; chi phí I/O, cấp phát, phân phối khóa và implementation có thể làm kết quả thực tế khác nhau.

| Thuật toán | Ý tưởng | Chi phí thời gian điển hình | Khi phù hợp |
| --- | --- | --- | --- |
| Nested-loop join | Với mỗi bản ghi trái, quét các bản ghi phải | `O(N × M + K)` | Tập nhỏ, điều kiện bất kỳ, dễ triển khai |
| Hash join | Xây bảng băm cho một phía, tra khóa phía kia | Kỳ vọng `O(N + M + K)` | Equi-join, một phía đủ vừa bộ nhớ |
| Sort-merge join | Sắp hai phía theo khóa rồi duyệt ghép theo nhóm khóa | `O(N log N + M log M + K)` nếu phải sort; có thể `O(N + M + K)` nếu đã sắp | Tập lớn, dữ liệu đã có thứ tự, join theo miền giá trị phù hợp |
| Index nested-loop join | Với mỗi khóa phía ngoài, tra chỉ mục của phía trong | Khoảng `O(N × log M + K)` với chỉ mục cây cân bằng; phụ thuộc I/O | Phía ngoài nhỏ/lọc mạnh, phía trong có chỉ mục tốt |

Không có thuật toán nào tối ưu tuyệt đối. `K` có thể rất lớn với quan hệ `N:M`, nên **chi phí tạo kết quả** có thể thống trị ngay cả khi việc tìm các cặp khớp rất nhanh.

### 6.1. Nested-loop join

Ý tưởng đơn giản:

~~~java
for (Enrollment enrollment : enrollments) {
    for (Course course : courses) {
        if (enrollment.courseId().equals(course.id())) {
            // Ghi nhận cặp khớp.
        }
    }
}
~~~

Với `N=100.000` và `M=100.000`, kiểm tra ngây thơ có thể cần tới khoảng `10^10` lần so sánh. Nhưng nếu `M=3` và `N=20`, nested loop rất dễ hiểu và có thể đủ nhanh, tránh chi phí tạo index.

Nested loop còn linh hoạt với điều kiện join không phải bằng nhau, ví dụ thời gian của sự kiện thuộc khoảng hiệu lực của bản ghi khác. Đối với điều kiện khoảng, có thể có thuật toán/chỉ mục chuyên biệt tốt hơn nested loop thuần túy.

### 6.2. Hash join

Với equi-join, ta có thể xây `Map<courseId, Course>`, rồi duyệt enrollment và tra `courseId`. Bảng băm giúp tra cứu theo khóa với độ phức tạp kỳ vọng gần `O(1)` cho mỗi lượt tra khi phân bố băm tốt.

~~~text
Build (Course):
  C01 -> Course(C01, Java cơ bản)
  C02 -> Course(C02, SQL thực hành)
  C03 -> Course(C03, DOP nhập môn)

Probe (Enrollment):
  E01.courseId=C01 -> có
  E02.courseId=C01 -> có
  E03.courseId=C02 -> có
  E04.courseId=C99 -> không có
~~~

Nếu khóa phía build **không duy nhất**, `Map<K, V>` đơn giá trị sẽ làm mất dòng. Cần `Map<K, List<V>>` để giữ mọi bản ghi khớp.

**Bộ nhớ:** hash join cần xây và giữ index trong RAM cho phía build hoặc triển khai cơ chế chia phân vùng/spill xuống đĩa. Trong cơ sở dữ liệu, bộ tối ưu thường cân nhắc phía nhỏ hơn hoặc phía sau bộ lọc để giảm kích thước build.

### 6.3. Sort-merge join

Giả sử hai tập đã được sắp theo `courseId`:

~~~text
Enrollment keys: [C01, C01, C02, C99]
Course keys:     [C01, C02, C03]
~~~

Hai con trỏ đi qua hai tập theo thứ tự khóa:

- Nếu khóa trái nhỏ hơn, di chuyển con trỏ trái.
- Nếu khóa phải nhỏ hơn, di chuyển con trỏ phải.
- Nếu bằng nhau, ghép **mọi cặp** trong hai nhóm cùng khóa, rồi di chuyển qua nhóm tiếp theo.

Cần xử lý nhóm trùng khóa chính xác. Nếu một bên có `a` bản ghi cùng khóa và bên kia có `b` bản ghi, phải tạo `a × b` cặp, không chỉ ghép một lần rồi bỏ qua nhóm còn lại.

Nếu hai tập vốn đã được sắp theo khóa hoặc được đọc theo thứ tự chỉ mục phù hợp, merge join có thể tránh bước sort đắt tiền. Nếu phải sort cả hai từ đầu, tổng chi phí bao gồm việc sắp xếp và vật liệu hóa trung gian.

### 6.4. Index nested-loop join

Giả sử chỉ có 20 enrollment cần bổ sung tên khóa học, còn bảng course rất lớn nhưng có B-tree index trên `course.id`. Có thể tra từng khóa của 20 enrollment qua index.

Khác với hash join phải xây một index tạm, index nested-loop tận dụng **chỉ mục đã tồn tại** trên phía trong. Nó phù hợp khi phía ngoài nhỏ sau lọc hoặc truy vấn truy cập theo khóa rất chọn lọc.

Ngược lại, hàng triệu phép tra riêng lẻ có thể tạo nhiều truy cập ngẫu nhiên, làm tăng độ trễ I/O. Khi dữ liệu lớn và đọc tuần tự hiệu quả hơn, hash/merge join có thể thắng dù có thêm chi phí chuẩn bị.

## 7. Java 17: hash join với khóa duy nhất và LEFT JOIN rõ hợp đồng

Ta xây một ví dụ hoàn chỉnh, không cần cơ sở dữ liệu. Mỗi `Course` có `id` duy nhất; mỗi `Enrollment` có một `courseId`. Dữ liệu đầu vào là list record, kết quả là list record mới. Bộ chỉ mục chỉ tồn tại trong phạm vi phép xử lý.

Lưu đoạn sau trong tệp `RelationshipJoinDemo.java` và chạy với Java 17 trở lên:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class RelationshipJoinDemo {
    private RelationshipJoinDemo() {}

    public record Course(String id, String title) {
        public Course {
            id = requireId(id, "course.id");
            title = requireId(title, "course.title");
        }
    }

    public record Enrollment(
            String id, String learnerId, String courseId
    ) {
        public Enrollment {
            id = requireId(id, "enrollment.id");
            learnerId = requireId(learnerId, "learnerId");
            courseId = requireId(courseId, "courseId");
        }
    }

    public record EnrollmentView(
            Enrollment enrollment,
            Optional<Course> course
    ) {
        public EnrollmentView {
            Objects.requireNonNull(enrollment, "enrollment");
            Objects.requireNonNull(course, "course");
        }
    }

    private static String requireId(String raw, String field) {
        String text = Objects.requireNonNull(raw, field).strip();
        if (text.isEmpty()) {
            throw new IllegalArgumentException(field + " rỗng");
        }
        return text;
    }

    // Xây index, từ chối khóa trùng thay vì ghi đè âm thầm.
    private static Map<String, Course> indexCourses(
            List<Course> courses
    ) {
        Objects.requireNonNull(courses, "courses");
        Map<String, Course> index = new HashMap<>();

        for (Course course : courses) {
            Objects.requireNonNull(course, "course");
            Course previous = index.putIfAbsent(
                    course.id(), course
            );
            if (previous != null) {
                throw new IllegalArgumentException(
                        "Trùng Course.id: " + course.id()
                );
            }
        }
        return index;
    }

    // Giữ mọi enrollment theo thứ tự đầu vào.
    public static List<EnrollmentView> leftJoin(
            List<Enrollment> enrollments,
            List<Course> courses
    ) {
        Objects.requireNonNull(enrollments, "enrollments");
        Map<String, Course> byId = indexCourses(courses);

        List<EnrollmentView> output = new ArrayList<>();
        for (Enrollment enrollment : enrollments) {
            Objects.requireNonNull(enrollment, "enrollment");

            output.add(new EnrollmentView(
                    enrollment,
                    Optional.ofNullable(byId.get(enrollment.courseId()))
            ));
        }
        return List.copyOf(output);
    }

    // Chỉ những enrollment có course tương ứng.
    public static List<EnrollmentView> innerJoin(
            List<Enrollment> enrollments,
            List<Course> courses
    ) {
        return leftJoin(enrollments, courses).stream()
                .filter(view -> view.course().isPresent())
                .toList();
    }

    // Chỉ những enrollment không có course tương ứng.
    public static List<Enrollment> antiJoin(
            List<Enrollment> enrollments,
            List<Course> courses
    ) {
        return leftJoin(enrollments, courses).stream()
                .filter(view -> view.course().isEmpty())
                .map(EnrollmentView::enrollment)
                .toList();
    }

    public static void main(String[] args) {
        List<Course> courses = List.of(
                new Course("C01", "Java cơ bản"),
                new Course("C02", "SQL thực hành"),
                new Course("C03", "DOP nhập môn")
        );
        List<Enrollment> enrollments = List.of(
                new Enrollment("E01", "U01", "C01"),
                new Enrollment("E02", "U02", "C01"),
                new Enrollment("E03", "U03", "C02"),
                new Enrollment("E04", "U04", "C99")
        );

        var left = leftJoin(enrollments, courses);
        var inner = innerJoin(enrollments, courses);
        var unmatched = antiJoin(enrollments, courses);

        System.out.println(left.size());     // 4
        System.out.println(inner.size());    // 3
        System.out.println(unmatched.size()); // 1
        System.out.println(
                unmatched.get(0).courseId()
        ); // C99

        System.out.println(
                left.get(3).course().isEmpty()
        ); // true
    }
}
~~~

### 7.1. Vì sao cách này phù hợp với DOP?

- **Hợp đồng đầu vào:** `Course` và `Enrollment` có trường rõ ràng, các ID được kiểm tra không rỗng.
- **Quan hệ:** `Enrollment.courseId = Course.id` được phát biểu ngay tại chỗ tra chỉ mục.
- **Tính duy nhất:** `indexCourses` dùng `putIfAbsent` và báo lỗi nếu `Course.id` trùng. Không âm thầm chọn một course tùy thứ tự.
- **Không khớp được biểu diễn rõ:** `Optional<Course>` phân biệt course có dữ liệu hay không; không phải tạo object placeholder có mã giả.
- **Trạng thái mutable được giới hạn:** `HashMap` và `ArrayList` là vùng làm việc cục bộ; không được giữ để sửa sau khi trả kết quả.
- **Kết quả ngoài API:** `List.copyOf` tạo list không cho sửa; record con chỉ chứa các thành phần không có API mutation.
- **Thứ tự kết quả:** vòng lặp đi theo `enrollments` nên left join giữ thứ tự đầu vào, nhưng không nên suy từ ví dụ này rằng mọi phép join hay mọi câu SQL đều có thứ tự như vậy.

Độ phức tạp kỳ vọng: xây index `O(M)`, duyệt enrollment và tra khóa `O(N)`, tạo `O(N)` kết quả vì mỗi enrollment khớp tối đa một course. Bộ nhớ bổ sung cho index là `O(M)`; đầu ra là `O(N)`.

Để giảm việc đi qua dữ liệu hai lần khi dùng `innerJoin` hoặc `antiJoin` trong ví dụ, có thể viết các vòng lặp chuyên biệt cùng index; ở đây ưu tiên diễn đạt ngữ nghĩa cho người học.

### 7.2. Vì sao không dùng `Map.put` mà không kiểm tra?

Nếu viết:

~~~java
Map<String, Course> byId = new HashMap<>();
for (Course course : courses) {
    byId.put(course.id(), course);
}
~~~

và hai course cùng `id`, bản ghi sau ghi đè bản ghi trước. Kết quả sẽ không còn là join quan hệ thông thường, vì một hoặc nhiều cặp khớp đã bị loại âm thầm.

Khi một khóa phải duy nhất, **kiểm tra ràng buộc trước**. Khi khóa được phép lặp, **dùng index đa giá trị**.

## 8. Join quan hệ nhiều-nhiều phải giữ đầy đủ cặp khớp

Giả sử mỗi khóa học có nhiều `StudyEvent` và nhiều `CourseTag`:

~~~text
StudyEvent:
  A1 -> C01
  A2 -> C01

CourseTag:
  Java     -> C01
  Beginner -> C01
  DOP      -> C01
~~~

Join theo `courseId = C01` tạo **2 × 3 = 6** cặp. Đây là ngữ nghĩa quan hệ, dù phía ứng dụng có thể chỉ muốn nhóm tag cho mỗi sự kiện.

Để thực hiện hash join giữ trùng khóa:

~~~java
// Tập bản ghi minh họa.
record StudyEvent(String id, String courseId) {}
record CourseTag(String tag, String courseId) {}
record EventTag(StudyEvent event, CourseTag tag) {}

// Đặt trong một lớp xử lý Java.
static List<EventTag> joinTags(
        List<StudyEvent> events,
        List<CourseTag> tags
) {
    Map<String, List<CourseTag>> tagsByCourse =
            new HashMap<>();

    for (CourseTag tag : tags) {
        tagsByCourse
                .computeIfAbsent(
                        tag.courseId(), key -> new ArrayList<>()
                )
                .add(tag);
    }

    List<EventTag> output = new ArrayList<>();
    for (StudyEvent event : events) {
        for (CourseTag tag : tagsByCourse.getOrDefault(
                event.courseId(), List.of()
        )) {
            output.add(new EventTag(event, tag));
        }
    }
    return List.copyOf(output);
}
~~~

Đoạn này giả định danh sách và phần tử đầu vào đã được xác thực, `courseId` không `null` và không bị sửa đồng thời. Nó giữ mọi phần tử `CourseTag` trong mỗi nhóm, không ghi đè. Trật tự kết quả của hàm tuân theo thứ tự `events` và thứ tự thêm tag trong mỗi bucket, nhưng không tương đương với cam kết thứ tự của SQL khi thiếu `ORDER BY`.

Độ phức tạp kỳ vọng là `O(N + M + K)`, trong đó `K` là số cặp xuất ra. Bộ nhớ có thể tăng mạnh bởi chính `K`, ngay cả khi index nhỏ.

**Câu hỏi thiết kế quan trọng:** có thực sự cần vật liệu hóa `K` cặp thành list không? Nếu chỉ đếm số tag theo course, có thể tính số lượng bằng phép tổng hợp, không phải tạo một `EventTag` cho mọi cặp. Chọn biểu diễn kết quả theo thứ bên sử dụng cần.

## 9. Chọn thuật toán join theo workload

Giả sử ta có hai tập:

~~~text
Left:  10.000.000 learning events
Right: 50.000 course records
Join:  event.courseId = course.id
~~~

Nếu `course.id` duy nhất, hash join xây chỉ mục 50.000 course rồi tra từ 10 triệu event có thể là một phương án hợp lý **nếu index đủ vừa bộ nhớ và thao tác yêu cầu equi-join**.

Nhưng xét một truy vấn khác:

~~~text
Left:  20 events của một learner
Right: 10.000.000 course-version records có index theo courseId
~~~

Nếu cần truy vấn 20 sự kiện, dùng index nested-loop có thể tránh phải quét hoặc xây index lại toàn bộ bảng rất lớn.

Ngược lại, nếu hai tập đều đã sắp theo khóa vì một pipeline tải dữ liệu trước đó, sort-merge join có thể tận dụng thứ tự sẵn có.

### 9.1. Checklist quyết định

| Câu hỏi | Hệ quả thường gặp |
| --- | --- |
| Điều kiện join là `=` hay khoảng/bất đẳng thức? | Hash join phù hợp nhất với equi-join; điều kiện khoảng có thể cần merge/index chuyên biệt |
| Một bên có khóa duy nhất không? | Xác định cardinality và có thể dùng `Map<K, V>` |
| Mỗi bên có bao nhiêu dòng **sau khi lọc**? | Kích thước sau lọc quan trọng hơn kích thước toàn bảng |
| Phía nào đủ vừa RAM? | Quyết định khả năng xây hash index tại bộ nhớ |
| Các tập đã được sắp theo khóa chưa? | Merge join có thể tránh sort |
| Có index bền vững hỗ trợ join không? | Index nested-loop có thể tiết kiệm chi phí xây index |
| Khóa phân bố đều hay bị lệch mạnh? | Khóa quá phổ biến có thể tạo nhiều cặp và mất cân bằng song song |
| Kết quả có thực sự cần mọi cặp không? | Semi join hoặc aggregate có thể giảm rất nhiều dòng |
| Có cần thứ tự đầu ra không? | Chọn sort/`ORDER BY` hoặc cơ chế giữ thứ tự rõ ràng |
| Dữ liệu có thể thay đổi khi đang join không? | Cần snapshot, transaction hoặc hợp đồng nhất quán tại thời điểm đọc |

Phương án thuật toán không được quyết định chỉ bằng số dòng ban đầu. Một bộ lọc có độ chọn lọc cao có thể biến truy vấn lớn thành một tập rất nhỏ; thứ tự thực hiện filter và join có thể tác động lớn tới chi phí.

### 9.2. Thống kê và query planner

Các hệ quản trị quan hệ thường có bộ tối ưu truy vấn (*query optimizer*) để ước lượng cardinality, chi phí quét, chỉ mục, kích thước bảng và phân bố khóa. Cơ chế và độ chính xác phụ thuộc hệ quản trị và thống kê đang có.

Ví dụ PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT e.enrollment_id, c.title
FROM enrollment AS e
JOIN course AS c
    ON e.course_id = c.id
WHERE e.status = 'COMPLETED';
~~~

`EXPLAIN` cho biết kế hoạch được chọn; `ANALYZE` **thực sự thực thi truy vấn** để đo thời gian và số dòng thực tế; `BUFFERS` bổ sung chỉ số truy cập bộ đệm. Hãy dùng trên dữ liệu và môi trường phù hợp, đặc biệt thận trọng với những truy vấn ghi dữ liệu khi bật `ANALYZE`.

Những điều cần quan sát:

- Dự đoán cardinality khác dữ liệu thực tế bao nhiêu?
- Bộ lọc được áp dụng trước hay sau khi join?
- Hash table có phải dùng nhiều bộ nhớ hoặc spill ra đĩa không?
- Có nhiều lần tra index gây I/O ngẫu nhiên không?
- Tổng thời gian trả kết quả có bị chi phối bởi sort, network hoặc materialization không?

Trong trường hợp thích hợp, index trên `enrollment.course_id` hoặc cột lọc có thể giúp truy vấn, nhưng **thêm index không bảo đảm mọi truy vấn sẽ nhanh hơn**: index tốn không gian và có chi phí bảo trì khi ghi.

## 10. Thiết kế hợp đồng dữ liệu trước khi tối ưu join

Để join đúng trong DOP, hãy mô tả:

1. **Các schema:** trường bắt buộc, kiểu, quy tắc chuẩn hóa ID, phiên bản dữ liệu.
2. **Quan hệ:** biểu thức khóa, ví dụ `Enrollment.courseId = Course.id`.
3. **Cardinality:** `Course.id` duy nhất; nhiều enrollment được phép trỏ đến cùng course.
4. **Chính sách bản ghi không khớp:** từ chối, giữ lại trong left join, hoặc tách danh sách lỗi.
5. **Chính sách khóa trùng:** lỗi dữ liệu hay quan hệ `N:M` hợp lệ?
6. **Ý nghĩa thời gian:** tên khóa học lấy theo hiện tại hay tại thời điểm ghi danh?
7. **Tính ổn định:** yêu cầu thứ tự, ảnh chụp dữ liệu và mức nhất quán nào?
8. **Đầu ra:** bản ghi ghép, số lượng, nhóm, báo cáo tổng hợp hay chỉ cờ tồn tại?

Ví dụ, một endpoint “Danh sách ghi danh và tên khóa học” có thể công bố kết quả:

~~~json
{
  "enrollmentId": "E01",
  "learnerId": "U01",
  "courseId": "C01",
  "courseTitle": "Java cơ bản"
}
~~~

Nếu `C01` không tìm được, API phải quyết định có trả `courseTitle: null`, trả lỗi dữ liệu, hay loại dòng. Mỗi lựa chọn có ý nghĩa khác nhau đối với người sử dụng.

Một endpoint “Kiểm tra enrollment có khóa hợp lệ” có thể chỉ cần semi join và trả `boolean` hoặc tập ID hợp lệ, tiết kiệm hơn việc dựng toàn bộ DTO ghép nếu tên khóa học không được dùng.

## 11. Join dữ liệu theo thời gian: khóa bằng nhau chưa đủ

Quan hệ dữ liệu thực tế có thể **thay đổi theo thời gian**. Ví dụ khóa học `C01` đổi tên vào ngày 1/6. Nếu báo cáo lịch sử tháng 5 join `Enrollment.courseId` vào bản ghi course hiện tại, báo cáo có thể hiển thị tên mới, khác tên được hiển thị khi ghi danh.

Một bảng phiên bản có thể chứa:

~~~text
courseId | title       | validFrom  | validTo
---------+-------------+------------+------------
C01      | Java 101    | 2026-01-01 | 2026-06-01
C01      | Java Basic  | 2026-06-01 | NULL
~~~

Khi cần tên khóa học tại thời điểm ghi danh, join phải dùng **khóa và khoảng hiệu lực**:

~~~sql
SELECT e.enrollment_id, v.title
FROM enrollment AS e
JOIN course_version AS v
    ON e.course_id = v.course_id
   AND e.enrolled_at >= v.valid_from
   AND (
       v.valid_to IS NULL
       OR e.enrolled_at < v.valid_to
   );
~~~

Đây là kiểu *temporal join* hoặc *as-of join* theo khoảng hiệu lực. Hợp đồng phải bảo đảm các phiên bản cùng `courseId` **không chồng lấn thời gian** nếu một enrollment chỉ được khớp đúng một phiên bản. Nếu các khoảng chồng lấn, join có thể nhân bản kết quả.

Lưu ý: khác biệt giữa thời điểm **sự kiện xảy ra** và thời điểm **hệ thống nhận được sự kiện** cũng có thể ảnh hưởng kết quả. Khi dữ liệu đến muộn, cần quy tắc lưu/đọc phiên bản và tính lại báo cáo phù hợp; không thể chỉ lấy bản ghi nhận gần nhất và cho rằng đó là dữ liệu lịch sử đúng.

## 12. Join theo batch và trong hệ phân tán

Khi dữ liệu vượt bộ nhớ một tiến trình hoặc đến qua nhiều lô, join cần thêm chiến lược tổ chức.

### 12.1. Không được giả định mỗi lô là đầy đủ

Giả sử `Enrollment(E04, C99)` đến ở lô thứ nhất, còn `Course(C99)` đến ở lô thứ hai. Nếu ứng dụng chỉ kiểm tra lô hiện tại, `E04` có thể bị kết luận sai là không hợp lệ vĩnh viễn.

Cần làm rõ ranh giới đầy đủ của dữ liệu:

- **Batch đóng:** đầu vào đã có tất cả course liên quan; có thể kiểm định orphan ngay.
- **Luồng bất đồng bộ:** kết quả join có thể tạm thiếu; cần lưu trạng thái, thời hạn chờ, cơ chế cập nhật khi dữ liệu bổ sung hoặc quy tắc chấp nhận dữ liệu muộn.
- **Ảnh chụp theo phiên bản:** join các nguồn tại mốc nhất quán được định nghĩa; tránh trộn một snapshot cũ với dữ liệu mới mà nghiệp vụ không cho phép.

### 12.2. Broadcast join và partitioned join

Trong một hệ phân tán, nếu một phía rất nhỏ, có thể **broadcast** phía đó đến các worker xử lý phía lớn. Cách này giảm nhu cầu chuyển dữ liệu phía lớn qua mạng nhưng tốn bộ nhớ vì sao chép bên nhỏ nhiều lần.

Khi cả hai phía đều lớn, hệ thống có thể **partition theo cùng một hàm băm khóa join**, để những bản ghi cùng khóa đến cùng một worker. Lúc ấy mỗi worker thực hiện join cục bộ, sau đó kết hợp kết quả.

~~~text
Enrollment -- hash(courseId) --> Worker partition k
Course     -- hash(id) -------> Worker partition k
                                    |
                                    v
                              Local hash join
~~~

Nếu một khóa cực phổ biến, worker nhận khóa đó có thể quá tải dù tổng số dòng được chia đều trên các khóa khác. Đây là **data skew**: một quan hệ `N:M` theo khóa phổ biến còn có thể tạo khối lượng đầu ra rất lớn. Có thể cần chia nhỏ khóa lệch, dùng kế hoạch khác hoặc thay đổi yêu cầu đầu ra để tránh vật liệu hóa mọi tổ hợp.

### 12.3. Lựa chọn xử lý gia tăng (incremental join)

Nếu hệ thống thường xuyên thêm enrollment mới nhưng danh mục course ít thay đổi, có thể xây một index course và tái sử dụng, chỉ probe những enrollment vừa đến. Ngược lại, khi course được thêm hoặc sửa, cần xác định những enrollment đã xử lý có phải được join lại hay không.

Incremental join có thể giảm số phép tính lặp nhưng bổ sung trạng thái, cơ chế cập nhật index, xử lý xóa/sửa và chính sách nhất quán. Trong DOP, đây là đánh đổi giữa **xử lý lại đơn giản từ dữ liệu nguồn** và **duy trì trạng thái dẫn xuất để tăng tốc**.

## 13. Bố trí bộ nhớ, locality, ECS và SIMD ảnh hưởng join ra sao?

Một chương trình DOP thường chọn biểu diễn dữ liệu theo cách truy cập, không chỉ theo mô hình miền.

**Array of Structures (AoS):** mỗi enrollment là một record gồm `id`, `learnerId`, `courseId`. Cách này thuận tiện để đọc toàn bộ thông tin một ghi danh, truyền qua API, kiểm tra hợp đồng cục bộ.

**Structure of Arrays (SoA):** danh sách ID ghi danh, learner ID, course ID nằm ở các cột/mảng riêng. Khi chỉ cần đọc `courseId` để probe index, chương trình có thể quét một cột khóa mà không đụng tới mọi trường khác.

~~~text
AoS về mặt logic:
  [ E01 | U01 | C01 ]
  [ E02 | U02 | C01 ]
  [ E03 | U03 | C02 ]

SoA:
  enrollmentIds: [E01, E02, E03]
  learnerIds:    [U01, U02, U03]
  courseIds:     [C01, C01, C02]
~~~

Ở Java, `List<Enrollment>` là một danh sách tham chiếu object và không mặc nhiên có bố trí dữ liệu nội tại liên tiếp như một mảng struct ở ngôn ngữ hệ thống. Khi dùng columnar storage hoặc dictionary encoding, việc so sánh khóa có thể rẻ hơn và độ cục bộ tốt hơn, nhưng cần tính chi phí chuyển đổi, kiểm soát chỉ số giữa các cột và khả năng giữ khóa nhất quán.

**Hash join có truy cập bộ nhớ tương đối ngẫu nhiên:** dù quét `courseIds` liên tục, thao tác probe bảng băm có thể vẫn chạm các vị trí bộ nhớ xa nhau. Thực tế hiệu năng còn phụ thuộc layout hash table, tỷ lệ tải, phân bố khóa và hiệu quả CPU cache.

**Sort-merge join có thể thuận lợi cho truy cập tuần tự:** nếu dữ liệu đã sắp, thuật toán tiến theo các vùng khóa liên tiếp, đôi khi dễ tận dụng prefetch và locality hơn. Nhưng chi phí sort có thể lớn.

**SIMD:** phép so sánh các khóa số hoặc xử lý cột dữ liệu có thể tận dụng vectorization trong một số công cụ; tuy nhiên, không phải mọi phần của hash join, truy cập chỉ mục hay join theo chuỗi đều tự động vector hóa. Không thể khẳng định một `Map` Java sẽ dùng SIMD chỉ vì dữ liệu được phân lô.

**ECS (Entity–Component–System):** khi nhiều entity được biểu diễn bằng các component như `Position`, `Velocity`, việc một system xử lý các entity có **cùng tập component** có nét tương đồng với phép join hoặc tra mối quan hệ theo entity ID. Nhiều ECS dùng bố trí theo nhóm component/archetype hoặc sparse set để làm truy vấn nhanh; không nhất thiết thực hiện SQL join. Điều đáng học ở đây là **tách dữ liệu khỏi hệ xử lý, lựa chọn cách biểu diễn quan hệ theo mẫu truy cập thực tế**.

Một nguyên tắc hữu ích: **tối ưu join sau khi đã rõ ngữ nghĩa và cardinality**. Một phép nối sai hoặc làm nhân dòng kết quả có thể khiến cả hệ chậm hơn dù thuật toán hash được tối ưu rất tốt.

## 14. Những lỗi thường gặp

**Lỗi 1 — Nối hai trường chỉ vì chúng cùng kiểu.** `String` không chứng minh khóa cùng ý nghĩa. Cần hợp đồng định danh và quy tắc chuẩn hóa chung.

**Lỗi 2 — Không kiểm tra duy nhất của phía `1`.** Dùng `Map.put` sẽ ghi đè dữ liệu, còn SQL join sẽ nhân dòng. Hai kết quả đều có thể khác điều nghiệp vụ cần.

**Lỗi 3 — Dùng `INNER JOIN` khi cần giữ dòng thiếu tham chiếu.** Dòng orphan biến mất, khiến báo cáo không phát hiện được lỗi dữ liệu. Dùng left/anti join hoặc quy trình đối soát có chủ đích.

**Lỗi 4 — Dùng `LEFT JOIN` rồi lọc cột phải trong `WHERE`.** Dòng thiếu giá trị có thể bị loại, làm thay đổi ý nghĩa “giữ toàn bộ bên trái”.

**Lỗi 5 — Dùng `COUNT(*)` để đếm bản ghi phía phải sau left join.** Dòng không khớp vẫn được tính. Chọn cột phía phải không `NULL` khi bản ghi tồn tại.

**Lỗi 6 — Quên xử lý `NULL`.** SQL `NULL` không so sánh bằng nhau theo `=`; code Java có thể xử lý `null` theo cách khác. Phải thống nhất chính sách.

**Lỗi 7 — Mặc định kết quả có thứ tự.** Truy vấn SQL không có `ORDER BY` không cam kết thứ tự; `HashMap` không cam kết thứ tự khóa.

**Lỗi 8 — Chỉ kiểm tra một batch và kết luận dữ liệu toàn cục hợp lệ.** Những bản ghi liên quan có thể ở batch khác hoặc đến muộn.

**Lỗi 9 — Cho rằng hash join luôn nhanh nhất.** Dữ liệu nhỏ, chỉ mục có sẵn, thứ tự khóa đã được sắp hoặc thiếu RAM có thể làm chiến lược khác phù hợp hơn.

**Lỗi 10 — Đánh giá chi phí join mà bỏ qua kích thước đầu ra.** Quan hệ `N:M` có thể tạo `K` rất lớn; chi phí xây danh sách cặp, chuyển mạng và trả API có thể chi phối.

**Lỗi 11 — Trộn dữ liệu theo các thời điểm khác nhau.** Join danh mục hiện tại vào sự kiện lịch sử có thể làm sai ngữ nghĩa snapshot. Cần temporal join hoặc versioned dimension phù hợp.

**Lỗi 12 — Lộ index hoặc accumulator mutable ra ngoài.** Kết quả có thể thay đổi khi nơi khác cập nhật cấu trúc; tách vùng làm việc cục bộ khỏi dữ liệu xuất bản.

## 15. Bài tập ứng dụng

Cho hai bảng:

**`Course`**

| id | name | active |
| --- | --- | --- |
| A | Java | true |
| B | SQL | false |
| C | DOP | true |

**`Enrollment`**

| enrollmentId | learnerId | courseId |
| --- | --- | --- |
| 1 | U01 | A |
| 2 | U02 | A |
| 3 | U03 | B |
| 4 | U04 | X |
| 5 | U05 | C |

### 15.1. Câu hỏi

1. `INNER JOIN` từ Enrollment sang Course theo khóa trả bao nhiêu dòng? Enrollment nào bị loại?
2. `LEFT JOIN` trả bao nhiêu dòng? Với enrollment có `courseId=X`, tên khóa học có giá trị gì?
3. Nếu thêm một bản ghi Course thứ hai cũng có `id=A`, inner join sẽ có bao nhiêu dòng? Tại sao?
4. Viết SQL tìm enrollment **không có course tương ứng** bằng `NOT EXISTS`.
5. Viết SQL đếm số enrollment cho mọi course, kể cả course chưa có ghi danh. Nêu sự khác biệt giữa `COUNT(*)` và `COUNT(e.enrollment_id)`.
6. Nếu chỉ muốn biết enrollment nào đăng ký course đang hoạt động, nên dùng inner join, semi join hay anti join?
7. Chọn thuật toán nếu có 50 enrollment nhưng 20 triệu course có index trên `id`. Chọn gì khi có 20 triệu enrollment và 50 nghìn course có thể giữ trong RAM?
8. Nếu hai bảng đã được sắp theo `courseId`/`id` và đều rất lớn, thuật toán nào đáng thử? Vì sao?
9. Nếu course có nhiều phiên bản tên theo thời gian, chỉ nối trên `courseId` có thể sai như thế nào?
10. Với dữ liệu từ hai dịch vụ khác nhau đến lệch thời điểm, làm sao phân biệt “không khớp tạm thời” và “vi phạm khóa ngoại thật sự”?

### 15.2. Gợi ý đáp án

1. Inner join có 4 dòng, vì `X` không có trong Course; enrollment `4` bị loại.
2. Left join có 5 dòng nếu `Course.id` duy nhất. Enrollment `4` vẫn được giữ với cột tên khóa học phía phải là `NULL`.
3. Course `A` có 2 bản ghi, Enrollment `A` có 2 bản ghi nên riêng khóa `A` sinh `2 × 2 = 4` cặp (trước đó là 2). Hai enrollment khác khớp `B` và `C` tạo thêm 2 cặp, tổng inner join **6** dòng. Nếu `id` thực sự là khóa chính, dữ liệu trùng này phải bị chặn trước.
4. Dùng:

   ~~~sql
   SELECT e.*
   FROM enrollment AS e
   WHERE NOT EXISTS (
       SELECT 1
       FROM course AS c
       WHERE c.id = e.course_id
   );
   ~~~

5. Chọn `Course LEFT JOIN Enrollment`, nhóm theo khóa course và dùng `COUNT(e.enrollment_id)`. `COUNT(*)` vẫn đếm dòng mở rộng do left join khi không có enrollment.
6. Nếu chỉ cần danh sách enrollment thỏa điều kiện tồn tại course `active = true`, `EXISTS`/semi join diễn đạt đúng ý định, tránh nhân dòng nếu dữ liệu phải bị trùng.
7. Với 50 enrollment, tra index theo khóa có thể rẻ. Với 20 triệu enrollment và 50 nghìn course đủ RAM, build hash index course rồi probe enrollment là phương án nên đo.
8. Sort-merge join tận dụng thứ tự sẵn có, có thể duyệt tuần tự. Vẫn phải cân nhắc nhiều bản ghi cùng khóa và kích thước kết quả.
9. Có thể chọn nhầm tên hiện tại thay cho tên tại thời điểm ghi danh, hoặc tạo nhiều dòng nếu bảng version chứa nhiều dòng cùng `courseId`.
10. Cần quy định snapshot dữ liệu, mốc thời gian dữ liệu được xem là đầy đủ, cửa sổ chờ hoặc cơ chế đối soát. Không thể kết luận chỉ từ một lô chưa đầy đủ.

### 15.3. Thử thách nâng cao

Xây một hàm Java nhận danh sách `Course` và `Enrollment`, trả ra:

- Danh sách enrollment hợp lệ được làm giàu thông tin course.
- Danh sách orphan enrollment để điều tra.
- Báo cáo `enrollmentCountByCourseId`.
- Danh sách khóa course không có học viên.

Hãy giữ mọi dữ liệu đầu vào không đổi, dùng `Map`/`Set` làm index cục bộ, xác thực `Course.id` duy nhất và trả snapshot kết quả không cho sửa. Sau đó thêm phép kiểm tra để xác nhận kết quả tương đương với SQL cùng hợp đồng, bao gồm các trường hợp tập rỗng, khóa trùng, `null` và nhiều enrollment có chung khóa.

Đo thời gian và bộ nhớ cho hai cách:

1. Nested loop trên hai danh sách.
2. Hash index một bên rồi tra từ bên kia.

Thử `N,M` khác nhau (một bên rất nhỏ, hai bên cùng lớn, nhiều khóa trùng, nhiều bản ghi không khớp) và quan sát khi nào chi phí dựng index đáng giá.

## 16. Câu hỏi tự kiểm tra

1. Khóa chính và khóa ngoại khác nhau thế nào? Vì sao cùng kiểu dữ liệu chưa đủ để xác định quan hệ?
2. Với `a(k)=4` và `b(k)=6`, inner join tạo bao nhiêu cặp cho khóa `k`?
3. `INNER JOIN` khác `SEMI JOIN` thế nào nếu một khóa xuất hiện nhiều lần phía phải?
4. `LEFT JOIN` giữ bản ghi không khớp bằng cách nào?
5. Khi nào `NOT EXISTS` thể hiện đúng yêu cầu hơn việc join rồi dùng `DISTINCT`?
6. Vì sao điều kiện lọc tại `ON` và `WHERE` có thể cho kết quả khác nhau với outer join?
7. Một `Map<K,V>` có thể gây mất dữ liệu gì khi khóa không duy nhất?
8. Hash join khác index nested-loop join ở nhu cầu chuẩn bị index như thế nào?
9. Vì sao merge join cần xử lý **cả nhóm khóa trùng**, không chỉ hai phần tử đầu mỗi nhóm?
10. Tại sao kế hoạch join nên xét `K` là số dòng kết quả bên cạnh `N` và `M`?
11. SQL `NULL` và Java `null` ảnh hưởng so sánh khóa ra sao?
12. DOP khuyến khích chọn biểu diễn AoS, SoA hoặc index theo yếu tố nào khi xử lý join?
13. Khi nào join theo thời gian cần thêm khoảng hiệu lực?
14. Vì sao dữ liệu chia theo batch có thể tạo false orphan, và chính sách nào khắc phục?

## 17. Tổng kết

**Join là phép kết nối bản ghi theo một quan hệ được định nghĩa bằng khóa và các điều kiện đi kèm.** Muốn join đúng phải xác định tính duy nhất, lực lượng quan hệ, chính sách giữ bản ghi không khớp, xử lý khóa `NULL`, quy tắc thời gian và yêu cầu thứ tự kết quả.

Với equi-join, **hash join** thường hiệu quả khi có thể xây index trên một phía; **nested-loop** hợp với tập rất nhỏ hoặc điều kiện linh hoạt; **index nested-loop** tận dụng chỉ mục khi phía ngoài chọn lọc; **sort-merge** đáng xem xét khi dữ liệu đã sắp hoặc cần xử lý lớn theo thứ tự. Không có lựa chọn nào độc lập với số dòng kết quả, bộ nhớ, tính cục bộ và chi phí I/O.

Trong Data Oriented Programming, hãy **diễn đạt hợp đồng dữ liệu trước, tổ chức chỉ mục và trạng thái tạm trong phạm vi xử lý, rồi xuất bản kết quả có ý nghĩa rõ ràng**. AoS, SoA, batch, ECS và SIMD có thể giúp cải thiện hiệu năng ở một số workload, nhưng chỉ khi phép join vẫn giữ đúng ngữ nghĩa và được đo trên dữ liệu đại diện.
