# Giá trị thiếu, null, tập rỗng và dữ liệu không hợp lệ

Giả sử một hệ thống quản lý hồ sơ học viên nhận được bốn thông điệp sau:

~~~json
{"name": "An"}
~~~

~~~json
{"name": "An", "interests": null}
~~~

~~~json
{"name": "An", "interests": []}
~~~

~~~json
{"name": "An", "interests": "toán học"}
~~~

Chúng có giống nhau không? **Không nhất thiết.** Ở ví dụ thứ nhất, trường interests **không xuất hiện**; ở ví dụ thứ hai, trường có mặt nhưng nhận giá trị **null**; ở ví dụ thứ ba, trường là **danh sách rỗng**; ở ví dụ thứ tư, trường là chuỗi trong khi đặc tả có thể yêu cầu danh sách. Nếu xem cả bốn như nhau, cập nhật dữ liệu, truy vấn, thống kê và giao tiếp giữa các dịch vụ có thể sai theo những cách khó phát hiện.

Trong chương **Mô hình dữ liệu** của nền tảng khoa học máy tính, ta không chỉ hỏi “giá trị này là gì?”, mà còn hỏi “giá trị đã được cung cấp chưa?”, “có biết giá trị hay không?”, “tập hợp có thật sự không có phần tử nào không?” và “giá trị có đáp ứng quy tắc nghiệp vụ không?”. Bài học kết nối biểu diễn thông tin, logic, cấu trúc dữ liệu và thuật toán với JSON, lập trình, cơ sở dữ liệu, mạng và hệ thống xử lý dữ liệu thực tế.

Mục tiêu: phân biệt chính xác **missing**, **null**, **empty** và **invalid**, thiết kế kiểu dữ liệu/schema không làm mất thông tin, xử lý đúng trường hợp biên và biết khi nào có thể hoặc không thể thay thế một trạng thái bằng giá trị mặc định.

## 1. Bốn khái niệm cốt lõi

### 1.1. Giá trị thiếu (missing, absent)

Một trường **thiếu** khi nơi lưu trữ hoặc thông điệp **không có trường được xét**:

~~~json
{"student_id": 17}
~~~

Không có khóa nickname. Trong một yêu cầu cập nhật một phần, điều này có thể nghĩa là **giữ nguyên nickname**; trong yêu cầu tạo mới, có thể nghĩa là **chưa được cung cấp**; trong schema khác, đây có thể là **vi phạm vì trường bắt buộc**. Bản thân sự vắng mặt không quyết định ngữ nghĩa nghiệp vụ.

Trong mảng Python, “không có phần tử tại chỉ số 5” khi mảng dài 2 là trường hợp **chỉ số nằm ngoài phạm vi**, không giống phần tử tại một chỉ số hợp lệ có giá trị None. Trong bảng dữ liệu, “không có hàng khớp điều kiện” cũng khác với “có hàng nhưng cột của hàng mang NULL”.

### 1.2. Giá trị null

**Null** là một giá trị biểu diễn đặc biệt mà nhiều ngôn ngữ và hệ quản trị dữ liệu cung cấp. Trong JSON, null là một literal; trong Python, giá trị tương ứng thường là None; trong SQL, NULL tham gia vào quy tắc so sánh riêng.

~~~json
{"student_id": 17, "nickname": null}
~~~

Khóa nickname **có mặt**, mang giá trị null. Nhưng ý nghĩa của null do **hợp đồng dữ liệu** quyết định: có thể là chưa biết, chưa đặt, không áp dụng hoặc yêu cầu xóa một giá trị. Không có quy tắc chung rằng null luôn nghĩa là “chưa biết” hoặc luôn nghĩa là “xóa”.

Null không phải chuỗi "null", không phải số 0 và không phải danh sách rỗng:

~~~json
{"a": null, "b": "null", "c": 0, "d": []}
~~~

### 1.3. Tập rỗng hoặc bộ sưu tập rỗng

Trong toán học, tập rỗng ký hiệu \(\varnothing\) và có:

\[
|\varnothing|=0.
\]

Trong chương trình, danh sách rỗng [] và tập rỗng set() thường biểu thị **bộ sưu tập đã xác định nhưng hiện không chứa phần tử**. Trong JSON, [] là mảng rỗng, còn {} là đối tượng rỗng: chúng không phải cùng kiểu dữ liệu.

~~~json
{"student_id": 17, "completed_courses": []}
~~~

Nếu hệ thống đã xác minh rằng người học chưa hoàn thành môn nào, [] là câu trả lời **đã biết**. Nếu chưa tra cứu được danh sách môn học, trả [] có thể là thông tin sai: đã biến “chưa biết” thành “biết chắc không có”.

Với [], ta có thể đếm số phần tử bằng 0 và thực hiện các phép toán danh sách; với null, trước tiên phải xác định liệu phép toán đó được phép hay không và cách xử lý nó.

### 1.4. Dữ liệu không hợp lệ (invalid)

Dữ liệu **không hợp lệ** khi nó vi phạm **một ràng buộc đã được phát biểu**:

- **Sai cú pháp:** thông điệp JSON thiếu dấu ngoặc đóng, không thể parse.
- **Sai kiểu dữ liệu:** age phải là số nguyên nhưng nhận chuỗi "hai mươi".
- **Sai miền giá trị:** age bằng -5 trong hệ thống chỉ nhận tuổi không âm.
- **Sai quan hệ giữa trường:** end_date sớm hơn start_date khi quy tắc cấm.
- **Sai tham chiếu:** course_id không tồn tại trong bảng môn học có ràng buộc khóa ngoại.
- **Sai trạng thái nghiệp vụ:** một đơn đã hủy lại chuyển trực tiếp sang SHIPPED dù quy tắc không cho phép.

**Không hợp lệ là phán đoán dựa trên schema/ngữ cảnh.** Chuỗi "toán học" hợp lệ trong trường tên môn, nhưng sai kiểu nếu trường phải là mảng các mã môn. Giá trị âm hợp lệ cho nhiệt độ Celsius, nhưng có thể không hợp lệ cho số lượng tồn kho.

### 1.5. Bảng phân biệt

| Trạng thái dữ liệu | Ví dụ JSON với tags | Kết luận hợp lệ | Không được tự suy |
| --- | --- | --- | --- |
| Thiếu | {} | Khóa tags không xuất hiện | Người dùng chắc chắn không có tag |
| Null | {"tags": null} | Khóa có mặt, giá trị null | Null chắc chắn bằng [] |
| Mảng rỗng | {"tags": []} | Mảng có 0 phần tử | Hệ chưa tra cứu tag |
| Có dữ liệu | {"tags": ["cs"]} | Một phần tử trong mảng | Mã cs chắc chắn hợp lệ |
| Sai kiểu nếu schema đòi mảng | {"tags": "cs"} | Giá trị là chuỗi | Tự đổi sang ["cs"] sẽ giữ nguyên ý nghĩa |
| Sai miền nếu chỉ cho mã quy định | {"tags": ["???"]} | Đúng kiểu mảng nhưng sai mã | Đúng kiểu thì chắc chắn hợp lệ |

**Nguyên tắc:** Một hệ thống cần có hợp đồng nói rõ sự khác nhau giữa *vắng mặt*, *null*, *rỗng* và *không hợp lệ*. Nếu cố ý coi một số trường hợp là tương đương, đó phải là quyết định được ghi nhận, không phải hậu quả ngẫu nhiên của cú pháp điều kiện.

## 2. Từ lý thuyết tập hợp đến cấu trúc dữ liệu

### 2.1. Một phần tử khác một tập hợp

Trong toán học, \(x\in A\) nghĩa là x là **phần tử** của A; \(A=\varnothing\) nghĩa là **A không có phần tử**. “A là tập rỗng” khác “A không tồn tại”:

\[
\varnothing\subseteq\{1,2,3\},\qquad
|\varnothing|=0,\qquad
\varnothing\ne\{\varnothing\}.
\]

Tập \(\{\varnothing\}\) có **một phần tử** (phần tử ấy là tập rỗng), trong khi \(\varnothing\) có 0 phần tử. Trong chương trình:

~~~python
empty_list = []
list_containing_empty_list = [[]]

assert len(empty_list) == 0
assert len(list_containing_empty_list) == 1
assert len(list_containing_empty_list[0]) == 0
~~~

Nhầm lẫn cấp độ chứa sẽ làm sai phép đếm và thuật toán duyệt: một danh sách các nhóm, trong đó có một nhóm rỗng, **không giống** việc danh sách nhóm hoàn toàn rỗng.

### 2.2. Hàm toàn phần và hàm bộ phận

Một hàm \(f:A\to B\) là **toàn phần** khi mỗi \(a\in A\) có đúng một giá trị \(f(a)\in B\). Nếu dữ liệu người dùng có thể không cung cấp một thuộc tính, có thể mô hình hóa thuộc tính thành **hàm bộ phận**:

\[
nickname:\ StudentId\rightharpoonup String.
\]

Ký hiệu \(\rightharpoonup\) chỉ hàm có thể chưa được định nghĩa ở một số ID. Một cách khác là mở rộng miền kết quả thành:

\[
nickname:\ StudentId\to Option(String),
\]

với \(Option(String)=None\mid Some(String)\). Đây là mô hình *có hoặc không có giá trị*. Nhưng chỉ một Option không tự phân biệt được **trường không được gửi**, **trường có null** và **trường sai quy tắc** nếu nghiệp vụ cần giữ cả ba.

### 2.3. Một bộ sưu tập rỗng là dữ liệu có nghĩa

Cho \(Courses(s)\) là tập môn đã hoàn thành của người học s. Phát biểu \(Courses(s)=\varnothing\) có nghĩa hệ thống đã xác định tập đó và nó **rỗng**. Nếu \(Courses(s)\) **chưa biết**, ta chưa thể khẳng định:

\[
|Courses(s)|=0.
\]

Một mô hình cẩn thận có thể dùng \(Option(\mathcal P(Course))\), trong đó \(\mathcal P(Course)\) là tập lũy thừa của các môn:

- \(None\): Chưa có thông tin về tập môn.
- \(Some(\varnothing)\): Đã biết không có môn nào.
- \(Some(\{CS101\})\): Đã biết tập môn chứa CS101.

Nếu phải phân biệt **chưa thu thập**, **không áp dụng** và **bị giữ kín**, có thể dùng kiểu có nhãn rõ ràng cho từng tình trạng thay vì chỉ một None.

### 2.4. Số 0, chuỗi rỗng và false cũng là giá trị

~~~json
{
  "retry_count": 0,
  "middle_name": "",
  "is_verified": false,
  "tags": [],
  "metadata": {}
}
~~~

- 0 có thể nghĩa là chưa có lần thử lại.
- false có thể nghĩa là chưa được xác minh.
- "" có thể là chuỗi rỗng hợp lệ, **nếu schema cho phép**.
- [] là danh sách không phần tử.
- {} là đối tượng không có thuộc tính.

Không được đồng nhất các giá trị trên với **không gửi dữ liệu**. Trong những ngôn ngữ có cơ chế truthy/falsy, kiểm tra theo cách “nếu có giá trị” có thể nhầm lẫn 0, false, "", bộ sưu tập rỗng, null và thiếu.

## 3. JSON: có khóa, không có khóa và null

JSON có các loại giá trị object, array, string, number, boolean và null. **JSON không có literal undefined**. Trong một object, một khóa có thể không xuất hiện; nếu xuất hiện, nó phải có một giá trị JSON, bao gồm null.

### 3.1. Cấu trúc không tương đương

~~~json
{}
~~~

~~~json
{"result": null}
~~~

~~~json
{"result": []}
~~~

~~~json
{"result": {}}
~~~

~~~json
{"result": ""}
~~~

~~~json
{"result": 0}
~~~

Tất cả đều là JSON hợp lệ nhưng biểu diễn **những tình trạng khác nhau**. Không nên suy từ object không có result rằng result=null, trừ khi lớp giải mã hoặc hợp đồng API có quy định chuyển đổi như vậy.

### 3.2. JSON không quyết định ngữ nghĩa nghiệp vụ

JSON chỉ quy định **cú pháp và loại giá trị**; nó không tự quyết định nickname có bắt buộc không, null có nghĩa chưa biết hay xóa, [] có nghĩa không tìm thấy hay chưa truy vấn, chuỗi rỗng có hợp lệ hay không. Những điều ấy thuộc **schema và hợp đồng dịch vụ**.

Hai API có thể dùng cùng cú pháp JSON nhưng xử lý thiếu/null khác nhau một cách hợp lệ. Vì vậy không dùng quy tắc API A để suy diễn API B.

### 3.3. Bẫy chuyển đổi định dạng

CSV không có literal null chuẩn hóa chung như JSON. Một ô trống trong CSV có thể nghĩa chuỗi rỗng, dữ liệu thiếu hoặc null tùy **quy ước nhập/xuất**. Khi chuyển CSV sang JSON, một bộ xử lý có thể gán "", null hoặc bỏ trường; đó là quyết định biến đổi, không phải sự tương đương tự nhiên.

Trong JavaScript, undefined cũng không phải JSON null. JSON.stringify thường **bỏ thuộc tính object** có giá trị undefined, nhưng tuần tự hóa một phần tử undefined trong array thường tạo null ở vị trí đó:

~~~javascript
const objectValue = { a: undefined, b: null };
const arrayValue = [undefined, null];

console.log(JSON.stringify(objectValue)); // {"b":null}
console.log(JSON.stringify(arrayValue));  // [null,null]
~~~

Do đó hai giá trị JavaScript khác nhau có thể tạo biểu diễn JSON trùng nhau. Khi trao đổi giữa các hệ thống, phải xét cả quy tắc **serialize/deserialize** và các thông tin bị mất trong quá trình ấy.

## 4. Python: phân biệt thiếu khóa, None và rỗng

Trong Python, dict là ánh xạ khóa–giá trị. Khóa **không có** khác với khóa có giá trị None hoặc danh sách rỗng.

~~~python
payload_missing = {}
payload_null = {"tags": None}
payload_empty = {"tags": []}

assert "tags" not in payload_missing
assert "tags" in payload_null
assert "tags" in payload_empty
assert payload_null["tags"] is None
assert payload_empty["tags"] == []
~~~

### 4.1. Vì sao dict.get không đủ để phân biệt?

Phương thức get mặc định trả None cả khi khóa không xuất hiện và khi khóa tồn tại với giá trị None:

~~~python
payload_missing = {}
payload_null = {"tags": None}

assert payload_missing.get("tags") is None
assert payload_null.get("tags") is None
~~~

Nếu cần phân biệt, dùng phép kiểm tra **sự hiện diện của khóa** hoặc một **giá trị sentinel**:

~~~python
MISSING = object()

def read_field(payload: dict, key: str):
    return payload.get(key, MISSING)

assert read_field({}, "tags") is MISSING
assert read_field({"tags": None}, "tags") is None
assert read_field({"tags": []}, "tags") == []
~~~

MISSING là đối tượng riêng dùng để đánh dấu **không có trường**; so sánh bằng **is** kiểm tra cùng một đối tượng. MISSING không phải giá trị JSON chuẩn và không nên gửi thẳng sentinel qua JSON.

### 4.2. Bẫy truthiness

Đoạn mã dưới đây không phân biệt được 0, false, "", [], None và thiếu khóa:

~~~python
def incorrect_check(payload: dict) -> bool:
    return bool(payload.get("value"))


for document in [
    {},
    {"value": None},
    {"value": 0},
    {"value": False},
    {"value": ""},
    {"value": []},
]:
    assert incorrect_check(document) is False
~~~

Trong hệ đếm lỗi, một bản ghi có error_count bằng 0 là giá trị **đã biết và hợp lệ**, không thể coi như error_count=null hoặc không có trường.

Muốn kiểm tra trường tồn tại, dùng phép kiểm tra khóa trong dict. Muốn kiểm tra null, dùng **is None** sau khi biết khóa có mặt. Muốn kiểm tra hợp lệ, cần so cả **kiểu dữ liệu** và **ràng buộc của giá trị**.

### 4.3. Bool là lớp con của int trong Python

~~~python
assert isinstance(True, int)
assert type(True) is bool
~~~

Nếu trường age phải là **số nguyên không âm**, việc dùng isinstance(age, int) sẽ cho phép True, dù JSON boolean và number là hai kiểu phân biệt. Chính sách nghiêm có thể dùng **type(age) is int** và kiểm tra **age >= 0**, hoặc thư viện schema cấu hình không ép kiểu.

Việc chuyển "25" thành 25 đôi khi hợp lý ở hệ nhập liệu. Nhưng nếu muốn làm vậy, quy tắc chuyển đổi phải **được công bố, kiểm tra và tránh âm thầm mất dữ liệu**.

## 5. SQL NULL và logic ba giá trị

Trong cơ sở dữ liệu quan hệ, NULL có ý nghĩa và quy tắc xử lý **khác với** None trong Python hoặc null trong JSON. Với đa số biểu thức so sánh SQL thông dụng, phép so sánh liên quan NULL cho kết quả **UNKNOWN** (không xác định), không phải TRUE hay FALSE.

### 5.1. Vì sao không được so sánh bằng dấu bằng?

Giả sử bảng students có một cột nickname cho phép NULL:

~~~sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    nickname VARCHAR(100) NULL
);
~~~

Dữ liệu:

| student_id | full_name | nickname |
| ---: | --- | --- |
| 1 | An | NULL |
| 2 | Bình | Bi |
| 3 | Chi | NULL |

Câu lệnh sau **không chọn ra** các dòng có nickname NULL:

~~~sql
SELECT student_id
FROM students
WHERE nickname = NULL;
~~~

Trong các phép so sánh SQL thông dụng, nickname = NULL cho UNKNOWN ngay cả khi nickname có giá trị NULL. Muốn kiểm tra NULL, dùng:

~~~sql
SELECT student_id
FROM students
WHERE nickname IS NULL;
~~~

Kết quả theo bảng minh họa là ID 1 và 3. Để chọn các dòng có nickname không NULL, dùng **IS NOT NULL**.

Đặc biệt, biểu thức **NULL = NULL** trong SQL thông dụng trả UNKNOWN, chứ không trả TRUE như suy luận từ đẳng thức toán học thông thường. SQL không coi NULL là một số hoặc chuỗi cụ thể mà có thể so sánh bằng dấu bằng theo cách thông thường.

### 5.2. TRUE, FALSE và UNKNOWN

Trong logic ba giá trị SQL, các phép AND, OR, NOT có thể cho ba kết quả TRUE, FALSE và UNKNOWN. Ví dụ:

| P | Q | P AND Q | P OR Q |
| --- | --- | --- | --- |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

Với NOT:

| P | NOT P |
| --- | --- |
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

Mệnh đề **WHERE** chỉ giữ dòng khi điều kiện đánh giá thành **TRUE**. Dòng cho FALSE hoặc UNKNOWN đều bị loại.

Ví dụ:

~~~sql
SELECT student_id FROM students WHERE nickname <> 'Bi';
~~~

Kết quả không bao gồm dòng có nickname NULL, vì biểu thức **NULL <> 'Bi'** cũng cho UNKNOWN, không phải TRUE. Muốn lấy “không phải Bi, kể cả chưa có nickname”, có thể viết tường minh:

~~~sql
SELECT student_id
FROM students
WHERE nickname <> 'Bi' OR nickname IS NULL;
~~~

Nếu hệ quản trị hỗ trợ **IS DISTINCT FROM**, đó là một phép so sánh hữu ích có ngữ nghĩa đối với NULL, nhưng mức hỗ trợ và cú pháp cụ thể cần kiểm tra theo hệ CSDL.

### 5.3. COUNT(*) khác COUNT(column)

Với bảng students ở trên:

~~~sql
SELECT COUNT(*) AS total_rows,
       COUNT(nickname) AS non_null_nicknames
FROM students;
~~~

Kết quả là:

| total_rows | non_null_nicknames |
| ---: | ---: |
| 3 | 1 |

**COUNT(*)** đếm số dòng; **COUNT(nickname)** đếm số dòng có giá trị nickname không NULL. Vì thế, COUNT(nickname)=0 không đủ để kết luận bảng không có dòng nào.

Một số hàm tổng hợp như SUM và AVG cũng bỏ qua các giá trị NULL theo quy tắc SQL thông dụng. Nếu tất cả các giá trị số xét đến đều NULL hoặc tập dòng được tổng hợp rỗng, SUM/AVG thường cho NULL, trong khi COUNT cho 0. Đó là một lý do cần phân biệt **không có số liệu** với **giá trị số bằng 0**.

### 5.4. NULL không phải chuỗi rỗng hoặc số 0

~~~sql
SELECT student_id
FROM students
WHERE nickname = '';
~~~

Truy vấn này tìm các dòng có nickname là **chuỗi rỗng** theo ngữ nghĩa của hệ quản trị, không nhất thiết tìm dòng có NULL. Một số hệ quản trị có quy tắc khác nhau cho chuỗi rỗng (ví dụ một số cấu hình/hệ coi chuỗi rỗng đặc biệt), nên phải kiểm tra đặc điểm của DBMS đang dùng.

Tương tự, số nguyên 0 có thể là số dư tài khoản đã biết, số lượng đánh giá bằng 0 hoặc mức tiến độ 0%; nó không phải mặc định hợp lý cho một giá trị số chưa biết.

### 5.5. COALESCE là lựa chọn diễn giải, không phải sửa lỗi tự động

COALESCE trả biểu thức **đầu tiên không NULL**:

~~~sql
SELECT student_id,
       COALESCE(nickname, full_name) AS display_name
FROM students;
~~~

Dùng full_name để hiển thị khi nickname NULL có thể là một quy tắc giao diện hợp lý. Nhưng:

~~~sql
SELECT AVG(COALESCE(score, 0))
FROM assessments;
~~~

sẽ **xem điểm chưa có là điểm 0**, khác với:

~~~sql
SELECT AVG(score)
FROM assessments;
~~~

vốn bỏ qua các điểm NULL trong phép AVG theo quy tắc SQL thông dụng. Hai phép đo trả lời **hai câu hỏi nghiệp vụ khác nhau**. Không được dùng COALESCE(...,0) chỉ để truy vấn khỏi gặp NULL, nếu như điều đó làm sai ý nghĩa của dữ liệu.

### 5.6. LEFT JOIN và hàng không khớp

Khi LEFT JOIN, cột từ bảng bên phải có thể thành NULL vì **không tìm được hàng khớp**. Nhưng một hàng bên phải *có thể tồn tại và có một cột nullable vốn đang NULL*. Nếu chỉ kiểm tra một cột nullable từ bên phải, ta có thể nhầm hai trường hợp.

Ví dụ:

~~~sql
SELECT s.student_id, e.course_id
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id;
~~~

Nếu không có enrollments khớp, e.course_id là NULL do phép nối. Để phân biệt “không có hàng đăng ký” với “có hàng nhưng course_id nullable”, nên xét một khóa **NOT NULL** của bảng enrollments (nếu có) hoặc dùng **NOT EXISTS** phù hợp với mục tiêu:

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
);
~~~

Đây là ví dụ cơ bản về **thiếu một quan hệ/hàng dữ liệu** khác với **giá trị NULL trong một hàng hiện hữu**.

### 5.7. Cẩn thận với NOT IN chứa NULL

Một bẫy SQL thường gặp:

~~~sql
SELECT 5
WHERE 5 NOT IN (1, 2, NULL);
~~~

Theo logic ba giá trị thông dụng, kết quả của biểu thức NOT IN trên trở thành UNKNOWN vì sự có mặt của NULL; mệnh đề WHERE không giữ dòng. Không thể diễn giải NOT IN như phép “khác với tất cả giá trị kể cả NULL” theo logic hai giá trị. Với các truy vấn loại trừ dựa trên một bảng có cột nullable, **NOT EXISTS** kèm điều kiện khớp thích hợp thường dễ kiểm soát ngữ nghĩa hơn.

### 5.8. Schema SQL: bắt buộc, nullable và hợp lệ

Các cơ chế ràng buộc thường gặp:

- **NOT NULL:** Ngăn NULL ở một cột; không tự cấm chuỗi rỗng hay giá trị 0.
- **CHECK:** Diễn đạt điều kiện miền, ví dụ age >= 0; cần lưu ý quy tắc xử lý UNKNOWN của CHECK trong DBMS cụ thể.
- **FOREIGN KEY:** Ràng buộc tham chiếu đến bản ghi được phép.
- **UNIQUE:** Ràng buộc trùng khóa, nhưng cách xử lý nhiều NULL có thể khác theo DBMS/định nghĩa.
- **DEFAULT:** Cung cấp giá trị trong một số trường hợp câu lệnh không nêu cột, nhưng không tự có nghĩa NULL luôn chuyển thành default.

Ví dụ schema minh họa:

~~~sql
CREATE TABLE profiles (
    student_id INTEGER PRIMARY KEY,
    age INTEGER NULL,
    CHECK (age IS NULL OR age >= 0)
);
~~~

Schema cho phép **age không biết** dưới dạng NULL và **age đã biết không âm**. Nếu tuổi là bắt buộc, cần thay bằng NOT NULL và điều kiện miền phù hợp. Điều kiện ràng buộc là một quyết định mô hình, không phải thuộc tính vốn có của kiểu INTEGER.

## 6. Quy trình kiểm tra dữ liệu: từ cú pháp đến nghiệp vụ

“Dữ liệu không hợp lệ” thường là kết quả của **một chuỗi bước kiểm tra**, không phải một câu lệnh duy nhất.

~~~text
Nhận bytes
   |
   v
Giải mã / parse định dạng
   |  lỗi cú pháp -> InvalidSyntax
   v
Kiểm tra hình dạng object/array
   |  sai dạng -> InvalidStructure
   v
Kiểm tra có mặt / null / kiểu dữ liệu
   |  sai -> MissingRequired / NullNotAllowed / InvalidType
   v
Kiểm tra miền giá trị
   |  sai -> OutOfRange / InvalidFormat
   v
Kiểm tra quan hệ giữa các trường
   |  sai -> InvalidCombination
   v
Kiểm tra tham chiếu và trạng thái nghiệp vụ
   |  sai -> InvalidReference / InvalidTransition
   v
Dữ liệu đã được chấp nhận theo hợp đồng
~~~

Phân loại lỗi giúp chương trình xử lý khác nhau: một trường **thiếu bắt buộc** có thể yêu cầu người dùng bổ sung; một trường **null không cho phép** cần lỗi rõ ràng; một giá trị **đúng kiểu nhưng ngoài khoảng** cần thông báo về miền; dữ liệu **chưa xác minh được do dịch vụ ngoài lỗi** có thể cần được giữ ở trạng thái pending thay vì gán invalid.

### 6.1. Cú pháp hợp lệ chưa đủ

Một JSON có thể parse thành công nhưng sai schema:

~~~json
{"age": "19"}
~~~

Nếu schema yêu cầu số nguyên, chuỗi "19" là sai kiểu, dù có thể chuyển đổi an toàn trong một chính sách nhập liệu khác. Một số bộ kiểm tra tự ép kiểu; bộ khác sẽ từ chối. Khi muốn bảo toàn dữ liệu, hãy ghi rõ **có cho phép ép kiểu hay không** và **bộ quy tắc ép kiểu**.

Ví dụ khác:

~~~json
{"start_date": "2026-12-31", "end_date": "2026-01-01"}
~~~

Hai chuỗi có thể đúng định dạng ISO ngày, nhưng sai quan hệ **end_date không được trước start_date** nếu đó là yêu cầu nghiệp vụ. Kiểm tra kiểu và định dạng riêng lẻ không phát hiện hết lỗi quan hệ.

### 6.2. Missing và null có thể đều hợp lệ, nhưng không đồng nghĩa

Một schema có thể xác định nickname là **tùy chọn và nullable**:

- Thiếu nickname: Người gửi không đề cập nickname.
- nickname=null: Người gửi chủ động cung cấp trạng thái không có nickname.
- nickname="An": Có một chuỗi nickname hợp lệ.
- nickname="": Sai nếu quy tắc cấm chuỗi rỗng.
- nickname=123: Sai kiểu.

Như vậy, một field có **hai trục cấu hình**: *bắt buộc/tùy chọn* và *cho phép null/không cho phép null*. Không được coi “optional” là đồng nghĩa với “nullable”. Một field có thể **bắt buộc nhưng được phép null**, hoặc **tùy chọn nhưng nếu đã gửi thì tuyệt đối không được null**.

### 6.3. Kiểm tra sớm, nhưng không làm mất giá trị gốc

Trước khi lưu dữ liệu chính thức, việc chuẩn hóa có thể hữu ích: xóa khoảng trắng quanh tên, chuẩn hóa Unicode theo chính sách, parse ngày hoặc định dạng số. Nhưng chuẩn hóa có thể làm **mất phân biệt** giữa các đầu vào:

- Chuỗi "   " có thể thành "" sau khi trim.
- Chuỗi "01" có thể thành số 1, mất số 0 đầu.
- Giá trị "0" có thể thành 0, thay đổi kiểu.
- Tên có dấu có thể bị đổi khi sử dụng normalization không thích hợp.
- Một trường null có thể bị chuyển thành "" và mất thông tin “chưa biết”.

Nên lưu hoặc theo dõi giá trị gốc khi cần kiểm toán, chọn quy tắc chuẩn hóa riêng cho từng trường và đánh giá kết quả theo schema **sau khi** đã quyết định việc chuyển đổi có được phép.

## 7. Mô hình năm trạng thái trong Python

Để không gộp nhầm các trường hợp, ta có thể thiết kế một hàm kiểm tra trường tags. Hợp đồng của ví dụ:

- Nếu khóa tags không xuất hiện, trả trạng thái **missing**.
- Nếu khóa có giá trị None, trả **null**.
- Nếu khóa là danh sách rỗng, trả **empty**.
- Nếu danh sách không rỗng và mọi phần tử là chuỗi không trống sau trim, trả **present**.
- Trường hợp còn lại trả **invalid**.

~~~python
def classify_tags(payload: object) -> tuple[str, object]:
    if not isinstance(payload, dict):
        return ("invalid", "Gốc JSON phải là object")

    if "tags" not in payload:
        return ("missing", None)

    tags = payload["tags"]

    if tags is None:
        return ("null", None)

    if not isinstance(tags, list):
        return ("invalid", "tags phải là danh sách hoặc null")

    if any(not isinstance(t, str) or not t.strip() for t in tags):
        return ("invalid", "Mỗi tag phải là chuỗi không rỗng")

    if len(tags) == 0:
        return ("empty", [])

    return ("present", tags)


assert classify_tags({})[0] == "missing"
assert classify_tags({"tags": None})[0] == "null"
assert classify_tags({"tags": []})[0] == "empty"
assert classify_tags({"tags": ["cs"]})[0] == "present"
assert classify_tags({"tags": "cs"})[0] == "invalid"
assert classify_tags({"tags": [""]})[0] == "invalid"
~~~

Đây là một **ví dụ thiết kế**, không phải quy ước bắt buộc cho mọi hệ thống. Nếu hợp đồng cấm null, nhánh null phải báo lỗi; nếu cho phép tag trống, điều kiện kiểm tra chuỗi phải đổi. Phần quan trọng là **không vô tình nhập các trạng thái vào nhau**.

Một giá trị có mặt và hợp lệ có thể là số 0 hoặc false trong những trường khác. Vì vậy mô hình tổng quát nên tách:

\[
FieldState(T)
=Missing\mid Null\mid Empty\mid Present(T)\mid Invalid(Reason).
\]

Với kiểu vô hướng không có khái niệm “rỗng” thích hợp, nhánh Empty có thể không cần thiết. Với dữ liệu là chuỗi, có thể cần phân biệt chuỗi rỗng "" và chuỗi chỉ chứa khoảng trắng. Các trạng thái là **một thiết kế kiểu có nhãn**, không phải một “định luật” buộc mọi ngôn ngữ cùng dùng.

### 7.1. Parse và kiểm tra schema là hai công việc khác nhau

~~~python
import json


def parse_and_classify_tags(raw: str) -> tuple[str, object]:
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as error:
        return ("invalid", f"JSON sai cú pháp: {error.msg}")

    return classify_tags(value)


assert parse_and_classify_tags('{"tags": []}')[0] == "empty"
assert parse_and_classify_tags('{"tags": null}')[0] == "null"
assert parse_and_classify_tags('{"tags": "x"}')[0] == "invalid"
assert parse_and_classify_tags('{"tags": [}')[0] == "invalid"
~~~

Ta phân biệt **lỗi không parse được** với **giá trị parse được nhưng không hợp lệ theo schema**. Trong môi trường sản xuất, nên có mã lỗi có cấu trúc (ví dụ INVALID_JSON, INVALID_TYPE) thay vì chỉ một chuỗi thông báo; điều đó giúp API client xử lý ổn định và có thể địa phương hóa nội dung lỗi.

### 7.2. Không dùng None làm sentinel nếu None là dữ liệu được phép

Nếu một hàm trả None khi khóa không tồn tại nhưng cũng cho phép người dùng gửi null thành None, ta đã mất thông tin. Để giữ chính xác, dùng một trong các cách:

- Kiểm tra sự hiện diện của khóa trước khi truy cập.
- Dùng sentinel riêng như MISSING = object().
- Trả một giá trị có **nhãn trạng thái** như trong classify_tags.
- Dùng kiểu tổng (sum type), Result hoặc một đối tượng kết quả có field status/hasValue.

Mô hình có nhãn thường rõ ràng và ít mơ hồ hơn khi dữ liệu đi qua nhiều lớp dịch vụ.

## 8. Kiểu dữ liệu có nhãn: TypeScript và Option/Result

Kiểm tra ở thời điểm biên giới của hệ thống rất quan trọng, bởi dữ liệu từ HTTP, tệp hoặc cơ sở dữ liệu không tự biến thành đúng kiểu chỉ vì code khai báo một interface.

Trong TypeScript, ta có thể biểu diễn các trạng thái bằng **discriminated union**:

~~~typescript
type FieldState<T> =
  | { kind: "missing" }
  | { kind: "null" }
  | { kind: "empty" }
  | { kind: "present"; value: T }
  | { kind: "invalid"; reason: string };

function parseTags(
  payload: Record<string, unknown>
): FieldState<string[]> {
  if (!Object.prototype.hasOwnProperty.call(payload, "tags")) {
    return { kind: "missing" };
  }

  const value = payload["tags"];

  if (value === null) {
    return { kind: "null" };
  }

  if (!Array.isArray(value)) {
    return { kind: "invalid", reason: "tags phải là mảng" };
  }

  if (!value.every(x => typeof x === "string" && x.trim().length > 0)) {
    return { kind: "invalid", reason: "phần tử tag sai kiểu hoặc rỗng" };
  }

  if (value.length === 0) {
    return { kind: "empty" };
  }

  return { kind: "present", value: value as string[] };
}
~~~

Ở đầu vào, Record<string,unknown> chỉ là mô tả kiểu ở **lớp code**; muốn an toàn với dữ liệu JSON tùy ý cần kiểm tra rằng giá trị parse thực sự là object không null và không phải array **trước khi gọi hàm**. TypeScript không tự kiểm tra kiểu runtime của dữ liệu mạng; typeof, Array.isArray và các phép kiểm tra cụ thể mới tạo ra bằng chứng ở thời điểm chạy.

**Option<T>** thích hợp khi chỉ cần hai khả năng **Some(T)** và **None**. **Result<T,Error>** thích hợp khi muốn biểu diễn thành công hoặc lỗi. Khi cần phân biệt “thiếu, null, rỗng, hiện diện và sai”, một kiểu có nhãn riêng thường rõ ràng hơn việc dùng một chuỗi phép None lồng nhau khó hiểu.

Không nên lưu trực tiếp “Invalid” như một giá trị dữ liệu hợp lệ trong bảng chính nếu chính sách yêu cầu dữ liệu đã được làm sạch. Thông thường invalid là **kết quả của bước xác thực**, còn bản ghi đầu vào lỗi có thể được đưa vào vùng cách ly/quarantine kèm lý do và nguồn để xử lý sau.

## 9. API tạo mới, cập nhật và xóa: không được tự đoán nghĩa của null

Các hệ thống web thường dùng JSON để tạo và cập nhật tài nguyên. Cùng một thông điệp có thể dẫn đến những hành vi khác nhau tùy **loại thao tác** và **hợp đồng API**.

Giả sử hồ sơ ban đầu là:

~~~json
{
  "student_id": 17,
  "display_name": "An",
  "nickname": "An Nhiên",
  "tags": ["cs", "math"]
}
~~~

Với **API cập nhật một phần theo hợp đồng do ta thiết kế**, có thể định nghĩa:

| Payload cập nhật | Ý nghĩa theo hợp đồng ví dụ |
| --- | --- |
| {} | Không thay đổi trường nào |
| {"nickname": null} | Chủ động xóa nickname, lưu trạng thái null |
| {"nickname": "Nhiên"} | Đổi nickname thành "Nhiên" |
| {"tags": []} | Đã biết tập tags mới rỗng: xóa tất cả tag |
| {"tags": ["ai"]} | Thay danh sách tag bằng một tag |
| {"tags": null} | Không hợp lệ, vì tags không nullable |
| {"display_name": ""} | Không hợp lệ, nếu tên hiển thị không được rỗng |

Ý nghĩa trên **không phải quy ước mặc định cho mọi API**; nó là một thiết kế được công bố. Một dịch vụ khác có thể quy định null nghĩa “không cập nhật”, hoặc cấm null hoàn toàn.

### 9.1. Tạo mới khác cập nhật một phần

Khi **tạo mới** hồ sơ, có thể yêu cầu display_name và tags bắt buộc. Nếu thiếu tags, yêu cầu bị từ chối; trong khi khi **cập nhật một phần**, thiếu tags nghĩa là giữ nguyên.

Do đó, trường **optional trong PATCH** không nhất thiết là optional trong CREATE. Việc dùng cùng một schema và cùng bộ mặc định cho hai thao tác có thể xóa dữ liệu hoặc cho phép tạo bản ghi không hợp lệ.

Trong HTTP, **PUT** thường mang ngữ nghĩa thay thế trạng thái của tài nguyên theo hợp đồng của endpoint, còn **PATCH** áp dụng một mô tả thay đổi. Tuy nhiên, các chi tiết thực tế phải được xác định bởi media type và tài liệu API; không phải cứ dùng PATCH là mọi trường null đều có nghĩa xóa.

### 9.2. JSON Merge Patch là một quy ước đặc biệt

Trong định dạng **JSON Merge Patch** (RFC 7386), một trường có giá trị null trong tài liệu patch có nghĩa **loại bỏ thành viên tương ứng khỏi object đích**. Điều này khác với API ví dụ phía trên, nơi nickname=null mang nghĩa lưu một giá trị null.

Ví dụ, nếu dùng JSON Merge Patch:

~~~json
{"nickname": null}
~~~

thì ý định là **xóa thuộc tính nickname** khỏi object, không phải nhất thiết đặt thuộc tính ấy thành JSON null. Vì vậy JSON Merge Patch không phù hợp nếu ta cần biểu diễn một cách không mơ hồ thao tác “đặt field thành JSON null” thông qua đúng cấu trúc đó. Có thể chọn một phương thức patch có thao tác rõ ràng hơn, ví dụ JSON Patch (RFC 6902) với các phép add/remove/replace riêng.

**Bài học:** Trước khi diễn giải một payload, phải biết **hợp đồng và định dạng patch**. Không suy ra nghĩa của null chỉ từ cú pháp JSON.

### 9.3. Hiện thực Python cho một hợp đồng cập nhật cụ thể

Đoạn mã sau áp dụng hợp đồng ở bảng đầu mục 9. Hàm tạo bản dict mới, chỉ sửa trường được cung cấp và từ chối giá trị sai quy tắc:

~~~python
def apply_profile_patch(current: dict, patch: dict) -> dict:
    if not isinstance(patch, dict):
        raise ValueError("Patch phải là object")

    allowed = {"display_name", "nickname", "tags"}
    unknown = set(patch) - allowed
    if unknown:
        raise ValueError(f"Trường không được phép: {sorted(unknown)}")

    result = current.copy()

    if "display_name" in patch:
        name = patch["display_name"]
        if not isinstance(name, str) or not name.strip():
            raise ValueError("display_name phải là chuỗi không rỗng")
        result["display_name"] = name

    if "nickname" in patch:
        nickname = patch["nickname"]
        if nickname is not None and (
            not isinstance(nickname, str) or not nickname.strip()
        ):
            raise ValueError("nickname phải là null hoặc chuỗi không rỗng")
        result["nickname"] = nickname

    if "tags" in patch:
        tags = patch["tags"]
        if not isinstance(tags, list) or any(
            not isinstance(t, str) or not t.strip() for t in tags
        ):
            raise ValueError("tags phải là mảng các chuỗi không rỗng")
        result["tags"] = tags.copy()

    return result


current = {
    "display_name": "An",
    "nickname": "An Nhiên",
    "tags": ["cs", "math"],
}

assert apply_profile_patch(current, {}) == current
assert apply_profile_patch(current, {"nickname": None})["nickname"] is None
assert apply_profile_patch(current, {"tags": []})["tags"] == []
assert current["tags"] == ["cs", "math"]  # Không đổi bản gốc.
~~~

Hàm kiểm tra **sự xuất hiện của khóa**, không dùng bool(patch.get(...)). Bởi vậy, nickname=None được nhận có chủ ý; tags=[] có nghĩa xóa hết tag; không có tags thì giữ nguyên.

Đây là minh họa logic dữ liệu **trong bộ nhớ**; một API thật còn cần xác thực, ủy quyền, kiểm soát phiên bản bản ghi, giới hạn kích thước và lưu dữ liệu một cách nhất quán.

### 9.4. Cập nhật đồng thời còn cần kiểm soát phiên bản

Giả sử hai client cùng đọc hồ sơ ở phiên bản 5. Client A cập nhật nickname, client B cập nhật tags. Nếu máy chủ dùng cách thay toàn bộ tài nguyên mà không kiểm tra phiên bản, bản ghi của client đến sau có thể **ghi đè thay đổi của client trước**, dù mỗi payload đều hợp lệ.

Cần cân nhắc **version**, ETag/If-Match, giao dịch hoặc chiến lược xử lý xung đột phù hợp. Vấn đề “giá trị thiếu nghĩa là giữ nguyên” giải quyết một phần, nhưng không tự ngăn được tất cả lỗi mất cập nhật hoặc race condition.

## 10. Thiết kế schema rõ ràng cho dữ liệu thiếu, null và rỗng

Mỗi trường trong một schema nên được mô tả qua nhiều chiều độc lập:

| Thuộc tính schema | Câu hỏi |
| --- | --- |
| **Presence** | Trường bắt buộc có mặt hay có thể không gửi? |
| **Nullability** | Nếu có mặt, null có được phép không? |
| **Type** | Phải là string, integer, boolean, array, object hay kiểu khác? |
| **Emptiness** | "" hoặc [] hoặc {} có hợp lệ không? |
| **Domain** | Số tối thiểu/tối đa, mẫu ký tự, mã trong danh mục? |
| **Cross-field** | Trường này phụ thuộc trường khác ra sao? |
| **Default** | Khi thiếu, có giá trị mặc định nào được áp dụng không và ở tầng nào? |
| **Update semantics** | Thiếu/null/rỗng trong cập nhật gây hành động gì? |
| **Provenance** | Giá trị đến từ ai, nguồn nào, đã xác minh chưa? |

### 10.1. JSON Schema: required không giống nullable

Một schema JSON dạng giản lược:

~~~json
{
  "type": "object",
  "properties": {
    "student_id": {
      "type": "integer",
      "minimum": 1
    },
    "nickname": {
      "type": ["string", "null"],
      "minLength": 1
    },
    "completed_courses": {
      "type": "array",
      "items": {
        "type": "string",
        "minLength": 1
      }
    }
  },
  "required": ["student_id", "completed_courses"],
  "additionalProperties": false
}
~~~

Theo ý định schema này:

- student_id **bắt buộc**, là số nguyên từ 1 trở lên; null không hợp lệ.
- completed_courses **bắt buộc**, phải là mảng các chuỗi không rỗng; [] **hợp lệ** vì không đặt minItems.
- nickname **không bắt buộc**, nhưng nếu có mặt có thể là chuỗi không rỗng hoặc null.
- Trường ngoài những tên đã khai báo bị từ chối theo additionalProperties=false.

**minLength** chỉ áp dụng cho giá trị thuộc kiểu string; nó không làm null trở thành sai khi kiểu đã cho phép null. Nếu muốn completed_courses không bao giờ rỗng, có thể thêm **minItems: 1**; đó là một quy tắc miền khác, không phải hệ quả của việc mảng là required.

Để bảo đảm dữ liệu đúng nghiệp vụ, schema trên có thể chưa đủ: ví dụ course_id phải tồn tại trong danh mục hoặc không được trùng, điều đó cần ràng buộc bổ sung. JSON Schema là một công cụ kiểm tra cấu trúc và nhiều quy tắc kiểu/miền, không thay toàn bộ kiểm tra quan hệ dữ liệu nghiệp vụ.

### 10.2. Bảng trạng thái mẫu cho một trường

Giả sử completed_courses là trường bắt buộc và không nullable khi tạo hồ sơ:

| Dữ liệu gửi lên | Có mặt? | Đúng kiểu? | Hợp lệ? | Lý do |
| --- | --- | --- | --- | --- |
| Không có completed_courses | Không | Không áp dụng | Không | Thiếu trường required |
| completed_courses: null | Có | Không | Không | Null không được phép |
| completed_courses: [] | Có | Có | Có | Mảng rỗng được cho phép |
| completed_courses: ["CS101"] | Có | Có | Có nếu mã hợp lệ | Có một khóa được công nhận |
| completed_courses: [""] | Có | Mảng đúng | Không | Phần tử không thỏa minLength |
| completed_courses: "CS101" | Có | Không | Không | Sai kiểu mảng |
| completed_courses: {} | Có | Không | Không | Object không phải array |

Cột “đúng kiểu” chỉ là **một tầng** của tính hợp lệ. Trường hợp mảng chứa chuỗi có thể vượt qua kiểm tra kiểu và vẫn không được chấp nhận vì mã không tồn tại hoặc bị cấm.

### 10.3. Mặc định không được dùng để che thiếu dữ liệu bắt buộc

Giả sử một hệ thống đặt **completed_courses=[]** làm default khi không có trường trong yêu cầu. Điều này giúp API đơn giản hơn, nhưng cũng có thể khiến một nguồn dữ liệu chưa gửi kết quả học tập bị hiểu nhầm là **chưa học môn nào**.

Nếu nghiệp vụ cho phép “chưa khai báo môn” và “không có môn” là một trạng thái, default ấy có thể đúng. Nếu cần phân biệt, nên giữ một cờ/enum như NOT_PROVIDED, VERIFIED_EMPTY hoặc trường dữ liệu nguồn kèm thời điểm xác minh.

Một quyết định default cần xét **thời điểm áp dụng**: lúc tạo mới, lúc đọc từ DB, lúc render giao diện hay lúc phân tích thống kê. Dùng default khác nhau tại các tầng có thể khiến dữ liệu quan sát được không đồng nhất.

## 11. Thống kê: coi thiếu là 0 có thể làm lệch kết quả

Giả sử hệ thống có ba bản ghi điểm của học viên, trong đó hai điểm đã được xác nhận và một điểm chưa có:

| Student | Score |
| --- | --- |
| An | 80 |
| Bình | 100 |
| Chi | Chưa có |

Nếu điểm của Chi là **thiếu/chưa được xác nhận**, trung bình của các điểm **đang có** là:

\[
\overline{x}_{observed}=\frac{80+100}{2}=90.
\]

Nếu tự biến điểm thiếu thành 0:

\[
\overline{x}_{zeroFilled}=\frac{80+100+0}{3}=60.
\]

Hai giá trị trả lời hai câu hỏi khác nhau. Kết quả 60 chỉ phù hợp nếu **quy chế đã quy định điểm chưa có phải tính như 0**. Nếu 0 là điểm thi thật và được phép, nó phải được giữ như dữ liệu hợp lệ và tham gia vào phép tính, không được loại bỏ chỉ vì nó là số 0.

### 11.1. Mẫu số là một phần của đặc tả

Khi báo cáo tỷ lệ hoặc trung bình, phải xác định **mẫu số**:

- Tổng số học viên?
- Số học viên đã có điểm hợp lệ?
- Số học viên dự thi?
- Số điểm bài thi đã xác minh?
- Có bao gồm bản ghi bị lỗi hoặc trạng thái chờ không?

Nếu một báo cáo dùng COUNT(score) còn báo cáo khác dùng COUNT(*), kết quả có thể khác nhau không phải do phép cộng sai mà do **mẫu số không cùng ý nghĩa**.

### 11.2. Kết quả rỗng và kết quả chưa biết

Nếu không có điểm nào hợp lệ, phép **trung bình cộng trên tập rỗng** không được định nghĩa theo phép chia thông thường, vì mẫu số bằng 0. Không được trả 0 chỉ để tránh lỗi chia cho 0, trừ khi hợp đồng báo cáo định nghĩa 0 như một mã hiển thị riêng, và phải phân biệt nó với điểm trung bình thực sự bằng 0.

Ngược lại, **tổng của một tập hữu hạn rỗng** trong toán học thường được định nghĩa bằng 0 (phần tử đơn vị của phép cộng), nhưng SQL SUM trên không có giá trị không NULL thường trả NULL. Do đó phải biết đang dùng quy tắc toán học, thư viện hay SQL; các hệ có thể chọn đại diện khác cho “không có dữ liệu để tổng hợp”.

### 11.3. Cơ chế thiếu dữ liệu ảnh hưởng suy luận

Trong thống kê, có những mô hình phân loại cơ chế thiếu dữ liệu:

- **MCAR (Missing Completely At Random):** khả năng thiếu không phụ thuộc vào giá trị quan sát được hoặc giá trị bị thiếu trong mô hình xét.
- **MAR (Missing At Random):** khả năng thiếu có thể phụ thuộc vào thông tin đã quan sát, nhưng không còn phụ thuộc vào giá trị chưa quan sát sau khi điều kiện hóa theo biến quan sát thích hợp.
- **MNAR (Missing Not At Random):** cơ chế thiếu vẫn có thể phụ thuộc vào dữ liệu bị thiếu hoặc yếu tố chưa quan sát sau điều kiện hóa.

Đây là **giả định về quá trình tạo dữ liệu thiếu**, không phải nhãn suy ra được chỉ bằng cách thấy một ô null. Chẳng hạn học viên có điểm thấp có thể ít tự nguyện khai điểm hơn; nếu chỉ lấy trung bình các điểm đã được khai báo, kết quả có thể bị lệch.

Không được tự xem toàn bộ dữ liệu thiếu là ngẫu nhiên hoặc tự điền trung bình. Những kỹ thuật điền giá trị thiếu (*imputation*) có các giả định riêng, có thể thay đổi phương sai, mối quan hệ giữa biến và độ bất định.

### 11.4. Bộ nhớ dữ liệu và đồ thị

Trong một đồ thị quan hệ giữa người dùng:

- **Không có cạnh** giữa A và B có thể là thông tin đã biết: A không theo dõi B.
- **Chưa tải được danh sách cạnh** là thiếu dữ liệu, không thể suy rằng A không theo dõi ai.
- **Cạnh tham chiếu tới đỉnh không tồn tại** có thể là dữ liệu không hợp lệ theo ràng buộc của đồ thị.

Nếu đổi “chưa tải được cạnh” thành đồ thị rỗng, thuật toán tìm thành phần liên thông, đường đi hoặc mức độ trung tâm có thể đưa ra kết quả hoàn toàn sai. Trong khoa học máy tính, **tính đúng của thuật toán phụ thuộc tính đúng của mô hình và dữ liệu đầu vào**.

## 12. Pipeline dữ liệu: biết chính xác thông tin bị mất ở bước nào

Một pipeline có thể đọc dữ liệu từ tệp CSV, parse thành object, kiểm tra schema, lưu vào DB, rồi trả JSON cho API. Mỗi bước có thể **tạo, loại bỏ hoặc biến đổi** trạng thái dữ liệu.

~~~text
Nguồn CSV / JSON / dịch vụ ngoài
          |
          v
Parse: hợp lệ cú pháp hay lỗi?
          |
          v
Schema: field thiếu / null / rỗng / sai kiểu?
          |
          v
Chuẩn hóa: có làm mất số 0 đầu, khoảng trắng, null?
          |
          v
Lưu DB: NULL, default, constraint, khóa ngoại?
          |
          v
Truy vấn: không có hàng, có NULL, LEFT JOIN không khớp?
          |
          v
API JSON: bỏ trường, xuất null, xuất []?
          |
          v
Người dùng / hệ thống phân tích dữ liệu
~~~

Một thiết kế cẩn thận cần giữ được thông tin ở các điểm **chuyển đổi có thể không đảo ngược**. Ví dụ, nếu đã thay tất cả ô trống trong CSV bằng số 0, về sau không thể biết số 0 nào là dữ liệu thực và số 0 nào được điền vào nếu không có metadata bổ sung.

### 12.1. Trạng thái nguồn và trạng thái chất lượng

Một giá trị có thể **có mặt nhưng chưa được xác minh**, hoặc **đúng kiểu nhưng đến từ nguồn không đáng tin**. Đây là một trục khác với missing/null/empty:

~~~text
Presence:   missing / present
Value:      null / empty / nonempty
Validity:   valid / invalid / unvalidated
Provenance: source A / source B / manually entered
Trust:      verified / pending / rejected
~~~

Không nhất thiết phải lưu tất cả trục trên cho mọi trường; phải chọn theo yêu cầu nghiệp vụ. Nhưng nếu gộp “chưa xác minh” thành “không hợp lệ”, một hệ thống có thể xóa dữ liệu hợp lệ chỉ vì dịch vụ kiểm tra tạm thời không phản hồi.

### 12.2. Cách xử lý một bản ghi lỗi

Trong pipeline nhập liệu, có một số chính sách:

1. **Reject:** Từ chối bản ghi và trả lỗi kèm trường bị vi phạm.
2. **Quarantine:** Đưa bản ghi vào vùng cách ly để xử lý lại, không trộn vào dữ liệu đã được xác nhận.
3. **Normalize with rule:** Chuyển đổi một cách có kiểm soát, lưu lý do và phiên bản quy tắc.
4. **Mark pending:** Giữ bản ghi ở trạng thái chưa xác minh nếu lỗi đến từ môi trường, không khẳng định dữ liệu sai.
5. **Default if specified:** Điền giá trị mặc định chỉ khi hợp đồng cho phép và có thể nhận biết nguồn gốc nếu cần.

Không có một chính sách tốt nhất cho mọi hệ thống. Với dữ liệu thanh toán, tự động điền số 0 cho thông tin giá trị thiếu có thể là nguy hiểm; với bộ đếm lượt xem mới tạo, mặc định 0 có thể rất hợp lý.

### 12.3. Theo dõi chất lượng dữ liệu

Các chỉ số hữu ích theo thời gian gồm: tỷ lệ thiếu của từng trường, tỷ lệ null, tỷ lệ bộ sưu tập rỗng, tỷ lệ sai kiểu/sai miền, số bản ghi bị cách ly và tần suất áp dụng default. Nên tách các chỉ số này để không biến sự cố nguồn dữ liệu thành báo cáo “không có kết quả”.

Khi số lượng null tăng đột biến sau khi nâng cấp dịch vụ hoặc thay schema, đó có thể là tín hiệu pipeline làm mất dữ liệu. Trước khi kết luận ý nghĩa kinh doanh, cần xác định null xuất phát từ **đầu vào thật**, **quy tắc chuyển đổi**, **truy vấn JOIN** hay **lỗi xử lý**.

## 13. Các lỗi thuật toán và thiết kế do gộp nhầm trạng thái dữ liệu

Một thuật toán có thể hoàn toàn đúng với **tiền điều kiện** đã phát biểu nhưng trả sai khi dữ liệu được diễn giải sai. Chẳng hạn, thuật toán tính trung bình có thể đúng khi tất cả phần tử là số, nhưng xử lý sai nếu tập hợp chứa null mà code âm thầm thay null bằng 0.

### 13.1. Không có kết quả khác với một kết quả rỗng

Giả sử hàm tìm các môn đã hoàn thành trả về một trong các kết quả:

~~~text
Ok(["CS101", "CS102"])  -> Có hai môn đã được xác nhận
Ok([])                  -> Có kết quả, tập môn rỗng
NotFound(student_id)    -> Không có học viên trong hệ
Unavailable(source)     -> Chưa lấy được dữ liệu
InvalidResponse(reason) -> Đã nhận nhưng dữ liệu sai schema
~~~

Nếu chỉ trả một danh sách và dùng [] cho cả **không có môn**, **không tìm thấy học viên** và **dịch vụ lỗi**, hàm gọi không còn biết nên hiển thị “chưa học môn nào”, “không có hồ sơ” hay “thử lại sau”.

Ngược lại, nếu nghiệp vụ quyết định rằng việc không tồn tại học viên cũng phải được thể hiện bằng một danh sách rỗng, đó là một lựa chọn API được phép; nhưng cần ghi rõ **đánh đổi khả năng phân biệt** và không tuyên bố [] là một kết quả có cùng nghĩa ở mọi hệ thống.

### 13.2. Tác động tới điều kiện và tính đúng chương trình

Xét thao tác kiểm tra danh sách khóa bị cấm:

~~~python
def is_allowed(user_key: str, denied_keys: set[str]) -> bool:
    return user_key not in denied_keys
~~~

Hàm này đúng với một tập denied_keys **đã được tải và xác minh**. Nhưng nếu việc tải danh sách bị lỗi mà người gọi thay bằng set() (tập rỗng), hàm sẽ cho phép tất cả khóa. Đó không phải lỗi của thuật toán kiểm tra quan hệ thuộc tập; đó là lỗi **mô hình hóa trạng thái tải dữ liệu**.

Một API an toàn hơn có thể trả trạng thái phân biệt:

~~~text
Loaded(set_of_denied_keys)
Unavailable(reason)
InvalidData(reason)
~~~

Chính sách khi Unavailable cần được quy định theo mức rủi ro: có hệ thống từ chối tạm thời, có hệ thống dùng bản cache đã được xác minh còn hiệu lực. Không mặc định rằng **dữ liệu không lấy được = tập rỗng**.

### 13.3. Tập hợp toán học khác danh sách JSON

Trong toán học, tập hợp **không phân biệt thứ tự** và **không chứa phần tử lặp theo nghĩa phần tử duy nhất**. Trong JSON, array **có thứ tự** và có thể chứa các giá trị trùng nhau:

~~~json
{"tags": ["cs", "cs", "math"]}
~~~

Nếu ứng dụng coi tags là **tập mã duy nhất**, cần quy tắc chống trùng hoặc chuẩn hóa có chủ đích. Một mảng rỗng [] có thể đại diện cho tập rỗng nhưng **mảng không phải là tập theo mọi phép toán**.

Trong Python:

~~~python
assert len(["cs", "cs", "math"]) == 3
assert len(set(["cs", "cs", "math"])) == 2
assert [] != [[]]
~~~

Nếu bỏ phần tử trùng mà không ghi lại, dữ liệu có thể thay đổi: với danh sách câu trả lời hoặc log, các lần lặp có thể mang ý nghĩa quan trọng. Do đó cần phân biệt **mô hình tập**, **mô hình danh sách** và **mô hình đa tập (multiset/bag)**.

### 13.4. Không có hàng trả về khác với hàng chứa null

Giả sử một truy vấn trả 0 hàng, và một truy vấn khác trả đúng một hàng với giá trị NULL. Hai tình huống khác nhau:

~~~text
Rows = []                 # Không có hàng
Rows = [{"score": null}]  # Có một hàng, cột score chưa có
~~~

Nếu API gộp cả hai thành null, bên gọi không thể biết có bản ghi hay không. Nếu API trả [] cho cả hai, nó có thể làm mất thông tin về bản ghi tồn tại. Khi thiết kế dịch vụ, cần xác định rõ **đối tượng nào tồn tại** và **thuộc tính nào đang chưa biết**.

### 13.5. HTTP không tự đồng nhất với trạng thái dữ liệu

Mã HTTP **404 Not Found** thường nói về khả năng tìm thấy tài nguyên theo đường dẫn; **204 No Content** có nghĩa phản hồi thành công nhưng không có phần body; **200 OK** có thể đi kèm JSON null, [] hoặc một object tùy hợp đồng. Chúng không tự mã hóa hoàn toàn ý nghĩa “chưa biết”, “rỗng” và “không hợp lệ” ở cấp nghiệp vụ.

Một phản hồi 200 với body [] có thể đúng cho yêu cầu liệt kê nhưng sai nếu endpoint yêu cầu trả **một đối tượng hồ sơ**. Một phản hồi 204 không có body không phải chính là JSON literal null. Cần phối hợp **status HTTP**, **schema body** và **hợp đồng endpoint**.

### 13.6. Dữ liệu bị giữ kín không phải dữ liệu không có

Có trường thông tin không được trả vì **quyền truy cập**, **quy định bảo mật** hoặc **chính sách riêng tư**, chứ không phải vì giá trị không tồn tại. Việc trả null hoặc bỏ trường có thể được lựa chọn để hạn chế tiết lộ; nhưng ở tầng nội bộ, nếu nghiệp vụ cần phân biệt, nên duy trì trạng thái **REDACTED / NOT_AUTHORIZED** theo chính sách phù hợp.

Đồng thời phải tránh để trạng thái lỗi tiết lộ điều không được phép, ví dụ vô tình cho biết một tài khoản bí mật có tồn tại hay không. Thiết kế phản hồi bên ngoài có thể cố ý làm mờ một số khác biệt vì bảo mật; điều này phải được **quy định và đánh giá**, không phát sinh tình cờ do thiếu schema.

## 14. Quy trình thiết kế và kiểm tra mô hình dữ liệu

**Bước 1 — Xác định sự vật và thuộc tính.** Trường thuộc về đối tượng nào? Một hàng, một quan hệ, một danh sách hay một phép đo? Ví dụ “không có học viên” khác “học viên không có khóa học”.

**Bước 2 — Viết kiểu và miền giá trị.** Trường là số nguyên, string, boolean, array, object, tập hợp, hay một kiểu nghiệp vụ như CourseId? Với số, xác định miền âm/dương và đơn vị đo.

**Bước 3 — Nêu quy tắc presence.** Trường có bắt buộc xuất hiện trong CREATE không? Trong PATCH có thể bỏ qua không? Một trường bắt buộc nhưng nullable vẫn phải xuất hiện dù giá trị có thể là null.

**Bước 4 — Nêu ý nghĩa của null.** Nếu cho phép null, nó có nghĩa chưa biết, không áp dụng, chưa đặt hay xóa? Nếu nhiều trạng thái cần phân biệt, dùng mã trạng thái hoặc kiểu có nhãn riêng.

**Bước 5 — Định nghĩa tính rỗng.** Chuỗi rỗng có hợp lệ không? Danh sách [] có nghĩa “đã biết không có phần tử” không? Mảng trống và object trống được chấp nhận ở đâu?

**Bước 6 — Kiểm tra sai kiểu và sai miền.** Không chỉ parse JSON: cần xác minh kiểu, range, định dạng, phần tử của mảng và mối quan hệ giữa các trường.

**Bước 7 — Phân biệt dữ liệu sai với dữ liệu chưa xác minh.** Nếu không lấy được kết quả từ dịch vụ ngoài, chưa thể kết luận giá trị là invalid hoặc empty. Có thể cần trạng thái Pending/Unavailable.

**Bước 8 — Thiết kế đường đi của dữ liệu.** Kiểm tra các tầng nhập liệu, chuẩn hóa, CSDL, serialize và API. Ghi chú nơi có thể biến missing thành null hoặc ngược lại, vì việc chuyển đổi ấy có thể không đảo ngược.

**Bước 9 — Định nghĩa hành vi cập nhật.** Phân biệt tạo mới, thay thế, cập nhật một phần và xóa. Tài liệu hóa cách xử lý trường vắng mặt, null và rỗng cho từng thao tác; không dựa vào tên phương thức HTTP để đoán tất cả.

**Bước 10 — Kiểm tra truy vấn và thống kê.** COUNT(*), COUNT(column), AVG, COALESCE và LEFT JOIN có thể cho kết quả khác khi có NULL. Xác định mẫu số của báo cáo và quy tắc dữ liệu thiếu.

**Bước 11 — Thêm kiểm thử biên.** Tạo ca kiểm thử cho: trường không có, null, "", [], {}, 0, false, kiểu sai, miền sai, mảng chứa phần tử sai và dữ liệu nguồn lỗi.

**Bước 12 — Theo dõi chất lượng và thay đổi schema.** Đếm tỷ lệ thiếu/null/invalid theo trường, theo nguồn và theo phiên bản; phát hiện khi một phiên bản mới làm thay đổi ngữ nghĩa của một trường.

### 14.1. Ma trận kiểm thử mẫu cho một API

Giả sử endpoint CREATE yêu cầu trường tags là mảng các chuỗi không rỗng, cho phép [] nhưng không cho phép null:

| Payload | Kết quả mong đợi |
| --- | --- |
| {"tags": []} | Thành công, ghi danh sách rỗng |
| {"tags": ["cs"]} | Thành công nếu cs là mã hợp lệ |
| {} | Lỗi MISSING_REQUIRED |
| {"tags": null} | Lỗi NULL_NOT_ALLOWED |
| {"tags": ""} | Lỗi INVALID_TYPE |
| {"tags": 0} | Lỗi INVALID_TYPE |
| {"tags": false} | Lỗi INVALID_TYPE |
| {"tags": {}} | Lỗi INVALID_TYPE |
| {"tags": [""]} | Lỗi INVALID_ELEMENT |
| {"tags": ["cs", 7]} | Lỗi INVALID_ELEMENT |

Ma trận này giúp tránh lỗi “đã xử lý một ca trống rồi”, nhưng thực tế chỉ kiểm tra [], không kiểm tra null hoặc field vắng mặt. Một bộ test chất lượng phải kiểm tra **đúng từng nhánh dữ liệu có ngữ nghĩa khác nhau**.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao không đúng | Cách hiểu đúng |
| --- | --- | --- |
| “Null và thiếu khóa là một” | Một bên có khóa rõ ràng, một bên không | Kiểm tra presence trước; nghĩa do hợp đồng quy định |
| “Null chính là tập rỗng” | Null không bảo đảm đã biết số phần tử bằng 0 | Dùng [] hoặc set() khi đã biết thật sự rỗng |
| “Không có hàng là có hàng chứa NULL” | Quan hệ/hàng khác thuộc tính của hàng | Tách trường hợp không tìm thấy tài nguyên khỏi nullable field |
| “0, false và chuỗi rỗng nghĩa là không cung cấp” | Đây có thể là giá trị nghiệp vụ hợp lệ | Kiểm tra chính xác kiểu và giá trị |
| “Dữ liệu parse được là dữ liệu hợp lệ” | Có thể sai kiểu, miền hoặc tham chiếu | Kiểm tra nhiều tầng và bất biến nghiệp vụ |
| “Optional thì tự cho phép null” | Presence và nullability là hai trục độc lập | Ghi rõ required và nullable |
| “Null trong mọi PATCH nghĩa là xóa” | Ý nghĩa khác theo hợp đồng và định dạng patch | Xem API contract và media type |
| “COUNT(column) luôn bằng COUNT(*)” | COUNT(column) không đếm các giá trị NULL | Chọn mẫu số đúng |
| “SQL NULL = NULL trả TRUE” | Phép so sánh SQL thông dụng cho UNKNOWN | Dùng IS NULL và quy tắc so sánh phù hợp |
| “COALESCE(score,0) sửa được dữ liệu thiếu” | Đã thay đổi ý nghĩa thống kê nếu 0 không phải điểm thật | Xác định chính sách trước khi điền |
| “Một mảng JSON chính là một tập hợp toán học” | Mảng có thứ tự và cho phép trùng phần tử | Chọn đúng set/list/bag |
| “Chưa truy vấn được thì trả [] cho tiện” | Đã biến lỗi nguồn thành kết quả rỗng xác nhận | Phân biệt Unavailable và KnownEmpty |
| “Invalid là một giá trị cố định” | Tính hợp lệ phụ thuộc schema và ngữ cảnh | Ghi rõ lỗi và ràng buộc bị vi phạm |
| “Kiểu TypeScript tự kiểm tra JSON từ mạng” | TypeScript bị xóa ở runtime | Xác thực tại biên hệ thống |
| “Bỏ qua null không ảnh hưởng báo cáo” | Mẫu số và phân phối mẫu có thể thay đổi | Xác định cơ chế thiếu và công thức thống kê |

## 16. Bài tập thực hành và hướng giải

### Bài tập 1 — Phân loại dữ liệu JSON

Cho schema: tags là trường tùy chọn, cho phép null hoặc mảng các chuỗi không rỗng. Hãy phân loại từng payload:

~~~json
{}
~~~

~~~json
{"tags": null}
~~~

~~~json
{"tags": []}
~~~

~~~json
{"tags": ["cs"]}
~~~

~~~json
{"tags": [""]}
~~~

~~~json
{"tags": "cs"}
~~~

**Đáp án:** Lần lượt là missing, null, empty, present-valid, invalid-element, invalid-type. Lưu ý cả missing và null đều có thể được schema cho phép, nhưng chúng **không cùng ý nghĩa dữ liệu**.

### Bài tập 2 — Sự có mặt của khóa trong Python

Cho:

~~~python
a = {}
b = {"score": None}
c = {"score": 0}
~~~

Hãy nêu kết quả của việc kiểm tra **"score" in payload** và **payload.get("score") is None** trong từng trường hợp.

**Đáp án:**

| Biến | Có khóa score? | get("score") is None? |
| --- | --- | --- |
| a | False | True |
| b | True | True |
| c | True | False |

Từ kết quả có thể thấy dùng get một mình làm mất phân biệt giữa a và b.

### Bài tập 3 — SQL và COUNT

Bảng assessments có bốn dòng, score lần lượt là 7, NULL, 0, 9. Hãy tính COUNT(*), COUNT(score), AVG(score) và AVG(COALESCE(score,0)) theo ngữ nghĩa SQL thông dụng.

**Đáp án:** COUNT(*)=4; COUNT(score)=3; AVG(score)=(7+0+9)/3=16/3; AVG(COALESCE(score,0))=(7+0+0+9)/4=4. Hai trung bình chỉ cùng ý nghĩa nếu quy tắc nghiệp vụ cho phép coi NULL là điểm 0.

### Bài tập 4 — Cập nhật một phần

Ban đầu có hồ sơ:

~~~json
{"nickname": "An", "tags": ["cs"]}
~~~

Theo hợp đồng mục 9, hãy xác định kết quả khi gửi từng patch sau độc lập trên hồ sơ ban đầu:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"tags": []}
~~~

~~~json
{"tags": null}
~~~

**Đáp án:** Patch rỗng giữ nguyên hồ sơ. Patch nickname=null đổi nickname sang null. Patch tags=[] thay tags bằng mảng rỗng. Patch tags=null bị từ chối vì tags không nullable. Đây là quy tắc **của hợp đồng ví dụ**, không được tự áp sang JSON Merge Patch hoặc API khác.

### Bài tập 5 — Tập rỗng và danh sách chứa tập rỗng

Giải thích sự khác nhau giữa các biểu thức sau:

~~~python
x = []
y = [[]]
z = set()
~~~

**Đáp án:** x là danh sách không phần tử (độ dài 0). y là danh sách có đúng một phần tử, phần tử ấy là danh sách rỗng (độ dài ngoài 1). z là tập rỗng; tập không phân biệt thứ tự và phần tử trùng. Cả x và z đều rỗng nhưng khác **loại cấu trúc và phép toán hỗ trợ**.

### Bài tập 6 — Dữ liệu chưa xác minh

Một dịch vụ tra cứu danh sách quyền của người dùng bị timeout. Bộ phận phát triển đề xuất trả danh sách rỗng và cho phép mọi thao tác không nằm trong danh sách bị cấm. Hãy phân tích rủi ro.

**Hướng giải:** Timeout là trạng thái **không lấy được dữ liệu**, không chứng minh danh sách bị cấm rỗng. Trả [] có thể mở quyền trái phép. Cần phân biệt Loaded(set), Unavailable(reason), có thể áp dụng fail-closed hoặc bản cache đã được xác minh theo chính sách rủi ro. Chính sách cụ thể cần được thiết kế cho hệ thống và không nên dựa trên giả định rỗng.

### Bài tập 7 — Schema và tính bắt buộc

Một trường address được yêu cầu **luôn có mặt** nhưng cho phép null khi người dùng chưa cung cấp địa chỉ. Field address là required hay optional? Nullable hay non-nullable? Chuỗi rỗng có hợp lệ không?

**Đáp án:** required và nullable. Chuỗi rỗng có hợp lệ hay không là **quy tắc riêng** chưa được đề bài quyết định; cần hỏi hoặc xác định theo hợp đồng. Có thể cấm "" để dành null cho tình trạng chưa có địa chỉ, nhưng đó là một lựa chọn thiết kế.

### Bài tập 8 — Phân biệt sai cú pháp và sai schema

Phân loại:

~~~text
A: {"age": 20
B: {"age": "20"}
C: {"age": -3}
D: {"age": 20}
~~~

Với schema age bắt buộc là số nguyên không âm.

**Đáp án:** A sai cú pháp JSON; B parse được nhưng sai kiểu theo schema nghiêm; C đúng kiểu nhưng sai miền; D hợp lệ theo điều kiện đã nêu. Nếu cho phép ép chuỗi số sang integer thì B có thể được sửa trước khi xác thực, nhưng quy tắc đó phải được công bố.

### Bài tập 9 — Trung bình điểm và thiếu dữ liệu

Ba bản ghi có điểm 80, 100 và null. Một báo cáo nói điểm trung bình bằng 60. Báo cáo ấy có thể đúng trong điều kiện nào, và điều kiện nào cho kết quả 90?

**Đáp án:** Nếu quy chế quy định null phải tính là 0 và có đúng ba người trong mẫu, kết quả là (80+100+0)/3=60. Nếu chỉ tính các điểm đã xác nhận, trung bình là (80+100)/2=90. Chưa có thông tin về cơ chế thiếu và quy chế thì **không thể kết luận một trong hai cách chắc chắn đúng với nghiệp vụ**.

### Bài tập 10 — Thiết kế API trả danh sách

Một API đọc các chứng chỉ của học viên có thể gặp: học viên không tồn tại, học viên tồn tại nhưng chưa có chứng chỉ, truy vấn tới nguồn dữ liệu thất bại, dữ liệu trả về sai schema, và học viên có hai chứng chỉ. Hãy đề xuất các trạng thái đầu ra phân biệt.

**Gợi ý:**

~~~text
NotFound(student_id)
Ok([])
Unavailable(reason)
InvalidData(reason)
Ok([certificateA, certificateB])
~~~

Nếu hệ thống dùng HTTP, có thể ánh xạ trạng thái sang mã phản hồi và body theo hợp đồng rõ ràng; không có một phép ánh xạ duy nhất bắt buộc cho mọi API. Nên lưu log/trace đủ để phân biệt lỗi nguồn với kết quả rỗng đã xác nhận.

## 17. Tổng kết

Bốn khái niệm cần giữ tách biệt trong mọi giai đoạn mô hình hóa:

- **Missing (thiếu):** Trường, khóa hoặc bản ghi không xuất hiện trong cấu trúc được xét. Nghĩa nghiệp vụ phụ thuộc ngữ cảnh và thao tác.
- **Null:** Một giá trị đặc biệt được biểu diễn tường minh. Nó có thể mang nghĩa chưa biết, không áp dụng hoặc chỉ thị cập nhật tùy hợp đồng.
- **Empty (rỗng):** Một cấu trúc **đã xác định** có 0 phần tử, như \(\varnothing\), [] hoặc {}; rỗng khác chưa biết.
- **Invalid (không hợp lệ):** Một giá trị hoặc cấu trúc vi phạm cú pháp, kiểu, miền giá trị hay quy tắc nghiệp vụ đã được nêu.

Các ngôn ngữ và công nghệ có cách biểu diễn khác nhau: Python có None và sự vắng mặt của khóa; JSON có null nhưng không có undefined; SQL có NULL cùng logic ba giá trị; TypeScript có thể dùng kiểu có nhãn nhưng vẫn cần kiểm tra runtime tại biên dữ liệu.

Một thiết kế đúng phải chỉ ra **trường có bắt buộc hay không, có được null hay không, rỗng có hợp lệ không, mặc định nào được phép và mỗi thao tác cập nhật hiểu trạng thái ra sao**. Với thống kê, phải nêu rõ mẫu số và cơ chế dữ liệu thiếu. Với hệ thống mạng và cơ sở dữ liệu, phải phân biệt kết quả rỗng được xác nhận với lỗi nguồn hoặc trạng thái chưa xác minh.

**Kết luận quan trọng:** không được biến “không biết” thành “biết chắc bằng 0”, “biết chắc không có phần tử” hoặc “dữ liệu không hợp lệ” chỉ vì cách đó giúp code ngắn hơn. Giữ đúng ý nghĩa của trạng thái dữ liệu là điều kiện trước tiên để thuật toán, chương trình và hệ thống đưa ra kết quả đáng tin cậy.