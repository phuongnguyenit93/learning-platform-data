# Lập trình thủ tục và tổ chức chương trình bằng hàm

Một chương trình nhỏ thường bắt đầu bằng vài câu lệnh: đọc dữ liệu, kiểm tra điều kiện, tính toán rồi in kết quả. Khi số lượng quy tắc tăng, các câu lệnh có thể chen lẫn nhau thành một khối dài: hàm nhập dữ liệu cũng chấm điểm, vòng lặp tính điểm cũng ghi tệp và một biến toàn cục bị thay đổi ở nhiều nơi. Chương trình vẫn có thể chạy, nhưng khó xác định **bước nào chịu trách nhiệm cho kết quả nào**.

**Lập trình thủ tục (procedural programming)** tổ chức việc giải quyết vấn đề thành những **bước thực hiện rõ ràng** và những **thủ tục/hàm** có thể gọi lại. Mỗi hàm nên nhận dữ liệu với hợp đồng xác định, thực hiện một nhiệm vụ có ý nghĩa và trao lại kết quả hoặc tác dụng phụ đã được công bố. Bằng cách đó, chương trình lớn được xây dựng từ những phần nhỏ hơn, dễ kiểm tra và dễ thay đổi hơn.

Bài này nằm trong chương **Phong cách lập trình** của **COMPUTER_SCIENCE_FUNDAMENTALS**: xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các ý tưởng ấy với cách chương trình hoạt động trên hệ điều hành, mạng, cơ sở dữ liệu và những bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **phong cách thủ tục**, phân biệt nó với **lập trình mệnh lệnh**, **lập trình có cấu trúc**, **hướng đối tượng** và **lập trình hàm**.
2. Chia một yêu cầu lớn thành các **bước xử lý** và các **hàm có trách nhiệm rõ ràng**.
3. Phân biệt **hàm trả giá trị**, **thủ tục chủ yếu tạo tác dụng phụ** và **hàm điều phối**.
4. Mô tả cách **lệnh gọi hàm, tham số, biến cục bộ, return và call stack** phối hợp khi chạy.
5. Hiểu rõ việc truyền **tham chiếu tới đối tượng** trong Python và rủi ro thay đổi dữ liệu mutable.
6. Dùng **vòng lặp, rẽ nhánh và hàm** để xây thuật toán dễ đọc, có kiểm tra điều kiện biên.
7. Đặt ranh giới hợp lý giữa **nhập/xuất**, **kiểm tra dữ liệu**, **quy tắc nghiệp vụ**, **tính toán** và **hiển thị**.
8. Nhận diện tác hại của **biến toàn cục có thể thay đổi**, tham số ngầm và tác dụng phụ không công bố.
9. Viết một chương trình hoàn chỉnh gồm các hàm nhỏ và **điểm vào main**.
10. Lập luận tính đúng, độ phức tạp và kiểm thử từng hàm lẫn toàn bộ quy trình.

## 2. Bản chất của lập trình thủ tục

Phong cách thủ tục xem chương trình như một **quy trình thực hiện công việc**. Một tác vụ được phân rã thành các thao tác có thứ tự, và những nhóm thao tác mang một ý nghĩa chung được đặt vào **thủ tục (procedure)** hoặc **hàm (function)**.

Ví dụ, một chương trình tổng hợp điểm có thể gồm:

~~~text
1. Nhận danh sách bài làm
2. Kiểm tra định dạng từng bản ghi
3. Chuẩn hóa mã học viên
4. Tính thống kê
5. Tạo báo cáo
6. Xuất báo cáo
~~~

Mỗi bước có thể trở thành một hàm được gọi từ một hàm điều phối. Người đọc có thể hiểu quy trình trước khi đi vào chi tiết kiểm tra số điểm hay cách tính trung bình.

### 2.1. Những đặc điểm thường thấy

- **Trình tự (sequence):** các câu lệnh được thực thi theo luồng điều khiển.
- **Lựa chọn (selection):** nhánh if/elif/else xử lý điều kiện.
- **Lặp (iteration):** for/while lặp công việc.
- **Gọi hàm/thủ tục:** đóng gói một phần hành vi có tên.
- **Truyền dữ liệu:** dùng tham số, giá trị trả về hoặc trạng thái chia sẻ có kiểm soát.
- **Phân chia trách nhiệm:** mỗi bước có mục đích, điều kiện và kết quả xác định.

Phong cách thủ tục không chỉ là “viết nhiều hàm”. Điều quan trọng là **một quy trình có thể hiểu, kiểm chứng và ghép từ những phần có hợp đồng rõ ràng**.

### 2.2. Ví dụ ngắn

~~~python
def is_passing(score, passing_threshold):
    return score >= passing_threshold


def count_passing(scores, passing_threshold):
    count = 0
    for score in scores:
        if is_passing(score, passing_threshold):
            count += 1
    return count


def main():
    scores = [82, 59, 75]
    passing_threshold = 70
    passed = count_passing(scores, passing_threshold)
    print(f"So hoc vien dat: {passed}")


if __name__ == "__main__":
    main()
~~~

Một hàm quyết định **đạt hay không**, một hàm **đếm**, và **main** điều phối việc dùng dữ liệu và in báo cáo. Không cần dùng lớp để tổ chức bài toán này.

## 3. Thủ tục, hàm và thuật toán khác nhau thế nào?

Trong toán học, một **hàm** gắn mỗi đầu vào hợp lệ với đầu ra. Trong lập trình, thuật ngữ function thường chỉ một đơn vị mã có thể gọi, **có thể có hoặc không có tác dụng phụ**.

Một **thủ tục** theo nghĩa truyền thống chủ yếu mô tả các bước thực hiện, đôi khi không trả về giá trị. Nhiều ngôn ngữ có cú pháp thủ tục riêng; trong Python, cả hai thường được viết bằng **def**.

### 3.1. Hàm trả về giá trị

~~~python
def square(value):
    return value * value


area = square(5)
print(area)  # 25
~~~

**square** trả lại kết quả. Nơi gọi có thể sử dụng kết quả trong biểu thức khác.

### 3.2. Thủ tục tạo tác dụng phụ

~~~python
def print_header(title):
    print(f"=== {title} ===")


print_header("Bao cao")
~~~

**print_header** ghi ra đầu ra chuẩn. Khi không có return tường minh, Python trả về **None**. Nó không trả một chuỗi báo cáo có thể tái sử dụng.

### 3.3. Thuật toán không đồng nghĩa một hàm

**Thuật toán** là phương pháp tính có các bước và tiêu chí tính đúng; nó có thể được mô tả bằng lời, lưu đồ hoặc mã giả. Một thuật toán có thể được hiện thực bằng một hàm hoặc nhiều hàm; ngược lại, một hàm có thể chỉ gọi dịch vụ bên ngoài mà không triển khai thuật toán đáng kể.

Một quy trình nghiệp vụ cũng có thể gồm các bước **không thuần tính toán**, như ghi cơ sở dữ liệu, gửi thông báo hay đợi I/O.

### 3.4. Đừng bám vào tên để suy ra tác dụng phụ

~~~python
def get_student(student_id):
    ...
~~~

Tên hàm không tự cho biết nó chỉ truy cập bộ nhớ, đọc tệp, truy vấn database hay gọi HTTP. Hợp đồng cần xác định điều đó khi ảnh hưởng tới hiệu năng, lỗi hoặc khả năng kiểm thử.

## 4. Thủ tục, mệnh lệnh và cấu trúc: những khái niệm liên quan

**Lập trình mệnh lệnh (imperative programming)** mô tả **máy tính phải thực hiện các bước gì**, thường với câu lệnh, thay đổi trạng thái, vòng lặp.

**Lập trình thủ tục (procedural programming)** là một phong cách mệnh lệnh trong đó chương trình được tổ chức thành các thủ tục/hàm có thể gọi.

**Lập trình có cấu trúc (structured programming)** nhấn mạnh các cấu trúc điều khiển như tuần tự, lựa chọn, lặp và tránh việc luồng nhảy tùy tiện khiến người đọc khó theo dõi.

Chúng có liên quan nhưng không phải ba tên gọi hoàn toàn đồng nghĩa.

| Khái niệm | Trọng tâm | Ví dụ |
| --- | --- | --- |
| Mệnh lệnh | Thực hiện lệnh, cập nhật trạng thái | Gán biến, vòng for, ghi dữ liệu |
| Thủ tục | Chia quy trình thành hàm/thủ tục | validate → calculate → report |
| Có cấu trúc | Dùng luồng điều khiển rõ ràng | if/else, for, while, return |
| Hướng đối tượng | Tổ chức dữ liệu và hành vi quanh đối tượng | Course, EnrollmentService |
| Hàm (functional) | Ưu tiên hàm và biến đổi giá trị; thường đề cao tính thuần/bất biến | map/filter, hàm hợp thành |

**Python là ngôn ngữ đa phong cách**: cùng một chương trình có thể dùng cả hàm thủ tục, đối tượng, biểu thức hàm và các cấu trúc khai báo. Không cần gắn toàn bộ hệ thống vào một nhãn duy nhất.

## 5. Ba cấu trúc điều khiển nền tảng

Một chương trình thủ tục thường có thể được đọc qua ba dạng chính.

### 5.1. Tuần tự

~~~python
raw_code = " cs 101 "
normalized_code = raw_code.strip().upper()
print(normalized_code)  # CS 101
~~~

Bước sau dùng kết quả bước trước. Đổi thứ tự đôi khi đổi kết quả.

### 5.2. Rẽ nhánh

~~~python
def classify_score(score):
    if score >= 90:
        return "excellent"
    elif score >= 70:
        return "passed"
    else:
        return "not_passed"
~~~

Các điều kiện được xét từ trên xuống. Với **score=95**, nhánh đầu chạy và return, nên nhánh còn lại không chạy.

### 5.3. Vòng lặp

~~~python
def sum_scores(scores):
    total = 0
    for score in scores:
        total += score
    return total
~~~

Sau mỗi lần lặp, **total** là tổng các giá trị đã duyệt. Đây là một **bất biến vòng lặp** hữu ích để lập luận tính đúng.

### 5.4. Vì sao nên nhóm bằng hàm?

Không thể giải thích hệ thống lớn chỉ bằng một danh sách hàng nghìn lệnh. Hàm cho phép người đọc chuyển từ câu hỏi **“chương trình làm những việc nào?”** sang **“mỗi việc được làm như thế nào?”** mà không phải giữ toàn bộ chi tiết trong đầu.

## 6. Từ yêu cầu đến các bước xử lý

Trước khi viết mã, hãy mô tả **đầu vào**, **đầu ra** và **quy tắc**.

Ví dụ: “Từ một danh sách điểm, tạo báo cáo số học viên, số đạt và điểm trung bình.”

Đặc tả tối thiểu:

- Mỗi bản ghi có **student_id** và **score**.
- score là số nguyên từ **0 đến 100**.
- ID sau khi bỏ khoảng trắng hai đầu phải không rỗng.
- Không cho phép hai bản ghi có cùng ID sau chuẩn hóa.
- Học viên đạt khi **score ≥ 70**.
- Nếu danh sách rỗng, số học viên bằng 0 và **điểm trung bình không xác định** (không ép thành 0).
- Chương trình chỉ đọc và tổng hợp; không tự ghi database.

Từ đó chia bước:

~~~mermaid
flowchart TD
    A["Dữ liệu thô"] --> B["Kiểm tra và chuẩn hóa"]
    B --> C["Danh sách (student_id, score) hợp lệ"]
    C --> D["Tính thống kê"]
    D --> E["Kết quả có cấu trúc"]
    E --> F["Định dạng báo cáo"]
    F --> G["In / lưu / gửi theo giao diện"]
~~~

Một lỗi thiết kế phổ biến là bắt đầu viết vòng for khi chưa biết **dữ liệu sai phải được bỏ qua, sửa tự động hay báo lỗi**. Các quyết định này là **yêu cầu nghiệp vụ**, không phải chi tiết về số dòng code.

## 7. Phân rã từ trên xuống (top-down decomposition)

Với cách tiếp cận **top-down**, ta bắt đầu bằng quy trình ở mức cao, rồi tinh chỉnh từng bước thành hàm có tên rõ.

~~~python
def main():
    rows = load_input()
    validated_rows = validate_and_normalize(rows)
    summary = calculate_summary(validated_rows)
    output = format_summary(summary)
    display_output(output)
~~~

Đây là **bộ khung minh họa**, chưa phải chương trình chạy được cho đến khi các hàm được định nghĩa.

Bộ khung giúp nhận ra:

- **load_input** tiếp xúc nguồn dữ liệu.
- **validate_and_normalize** quyết định dữ liệu hợp lệ.
- **calculate_summary** xử lý tính toán.
- **format_summary** tạo chuỗi hiển thị.
- **display_output** thực hiện I/O.

### 7.1. Tách bước đến mức nào?

Một hàm có ích khi:

1. Có **mục đích dễ đặt tên**.
2. Có **đầu vào và đầu ra rõ ràng**.
3. Có thể kiểm tra đúng/sai tương đối độc lập.
4. Giấu được một phần chi tiết mà nơi gọi không cần biết.
5. Hoặc thực sự được dùng lại ở nhiều nơi.

Không nhất thiết tạo hàm riêng cho mỗi câu lệnh **x += 1**. Việc chia nhỏ máy móc có thể khiến người đọc phải nhảy qua nhiều hàm một dòng.

### 7.2. Bottom-up cũng có chỗ đứng

Nếu đã có thư viện kiểm tra ID, đọc CSV hoặc tính thống kê được kiểm thử tốt, ta có thể **ghép từ dưới lên (bottom-up)**. Hai hướng có thể phối hợp:

- **Top-down:** xác định luồng chính và những trách nhiệm cần có.
- **Bottom-up:** dùng hoặc xây các thành phần nhỏ đáp ứng từng hợp đồng.

Tránh viết hệ thống từ những helper chung mơ hồ trước khi biết các yêu cầu thực tế.

## 8. Lựa chọn ranh giới hàm theo một trách nhiệm

So sánh:

~~~python
def process_everything(rows):
    # Chuẩn hóa ID
    # Kiểm tra điểm
    # Tính thống kê
    # Lưu tệp
    # Gửi email
    ...
~~~

với:

~~~python
def normalize_id(raw_id):
    ...

def validate_score(score):
    ...

def calculate_summary(valid_rows):
    ...

def format_summary(summary):
    ...
~~~

Cách thứ hai thể hiện **các đơn vị quyết định** và **biến đổi** có thể kiểm tra riêng.

### 8.1. Một trách nhiệm không có nghĩa một dòng

**calculate_summary** có thể gồm nhiều phép cộng, vòng lặp, kiểm tra danh sách rỗng và tạo kết quả. Tất cả có thể cùng phục vụ **một trách nhiệm: tính thống kê**.

Ngược lại, một hàm chỉ 10 dòng nhưng đồng thời **trừ tiền, đổi trạng thái đơn hàng và gửi email** có thể đang trộn những trách nhiệm cần thay đổi độc lập.

### 8.2. Đặt tên theo hành vi

| Tên mơ hồ | Tên thể hiện ý định |
| --- | --- |
| run_data | calculate_completion_summary |
| do_stuff | normalize_student_id |
| check | validate_score |
| output | format_report |
| handle | process_submission |
| x | active_enrollment_count |

Tên phù hợp với **đầu vào, kết quả, đơn vị và tác dụng phụ** thường giúp hàm dễ được tái sử dụng đúng cách.

## 9. Tham số là cách truyền phụ thuộc một cách tường minh

Hãy xem hai hàm:

~~~python
PASSING_THRESHOLD = 70

def is_passing_global(score):
    return score >= PASSING_THRESHOLD
~~~

và:

~~~python
def is_passing(score, threshold):
    return score >= threshold
~~~

Hàm thứ hai cho thấy **toàn bộ dữ liệu cần thiết để quyết định** trong danh sách tham số. Nó có thể dùng cho nhiều khóa có ngưỡng khác nhau mà không sửa biến cấu hình toàn cục.

### 9.1. Tham số vị trí và tham số tên

~~~python
is_passing(82, 70)
is_passing(score=82, threshold=70)
~~~

Khi hai đối số cùng kiểu số và dễ nhầm vai trò, **keyword arguments** làm lệnh gọi dễ kiểm tra hơn.

### 9.2. Truyền đúng đơn vị

~~~python
def has_timed_out(elapsed_seconds, timeout_seconds):
    return elapsed_seconds >= timeout_seconds
~~~

Nếu nơi gọi truyền mili giây vào tham số **timeout_seconds**, mã có thể không phát sinh lỗi kiểu nhưng vẫn cho kết quả sai. Tên, kiểu dữ liệu và kiểm tra miền giá trị là những thành phần của **hợp đồng hàm**.

### 9.3. Tham số mặc định

~~~python
def is_passing(score, threshold=70):
    return score >= threshold
~~~

Giá trị mặc định thích hợp khi nó có **ngữ nghĩa ổn định**, không phải chỉ để nơi gọi khỏi truyền tham số. Nếu mỗi khóa học có quy tắc riêng, nên truyền ngưỡng từ dữ liệu khóa học.

## 10. Return không giống print

Một nhầm lẫn phổ biến:

~~~python
def average_bad(scores):
    total = sum(scores)
    print(total / len(scores))
~~~

Hàm này **in** trung bình, nhưng không trả trung bình. Kết quả của lời gọi là **None** nếu hàm không có return tường minh.

~~~python
result = average_bad([60, 80])
print(result)
# Dòng trong hàm in 70.0; dòng sau in None.
~~~

Phiên bản phù hợp khi cần dùng giá trị ở nơi khác:

~~~python
def average_or_none(scores):
    if not scores:
        return None
    return sum(scores) / len(scores)


value = average_or_none([60, 80])
print(value)  # 70.0
~~~

### 10.1. Tại sao phân biệt quan trọng?

- **return** đưa dữ liệu cho nơi gọi; có thể tiếp tục tính toán.
- **print** tạo tác dụng phụ lên đầu ra chuẩn.
- **raise** chuyển luồng qua cơ chế ngoại lệ.
- Không có return tường minh trong Python → giá trị trả về **None**.

Nếu hàm tính toán tự in thay vì trả dữ liệu, việc tái sử dụng nó trong API, báo cáo PDF hay kiểm thử sẽ khó hơn.

### 10.2. Đầu ra rỗng phải có nghĩa

Với danh sách rỗng, trung bình **không xác định**, vì không thể chia cho 0. Trả **None** là một lựa chọn rõ nếu hợp đồng quy định như vậy. Trả 0 không tự động đúng vì 0 là **một điểm trung bình hợp lệ** của dữ liệu không rỗng.

## 11. Phạm vi biến (scope) và thời gian tồn tại

Trong Python, một hàm có các biến cục bộ được tạo khi gọi. Biến cục bộ thông thường không thể được truy cập trực tiếp từ bên ngoài hàm qua tên ấy.

~~~python
def calculate_total(scores):
    total = 0
    for score in scores:
        total += score
    return total


print(calculate_total([10, 20]))  # 30
# print(total)  # NameError: total không có trong phạm vi này.
~~~

### 11.1. Biến cục bộ giảm phụ thuộc ngầm

Nếu nhiều hàm cùng chỉnh sửa biến toàn cục **total**, kết quả có thể phụ thuộc vào **thứ tự gọi**:

~~~python
total = 0

def add_score(score):
    global total
    total += score
~~~

Đoạn mã này hoạt động trong một tiến trình đơn giản, nhưng:

- Gọi hàm lần thứ hai tác động lên kết quả lần thứ nhất.
- Kiểm thử phải biết và đặt lại **total**.
- Hai bộ dữ liệu không thể được tính độc lập mà không quản lý trạng thái.
- Chạy đồng thời cần thêm ràng buộc đồng bộ.

Phiên bản dùng tham số và return có thể dễ suy luận hơn:

~~~python
def add_score(current_total, score):
    return current_total + score


total_a = add_score(0, 10)
total_b = add_score(0, 40)
~~~

### 11.2. Không phải biến toàn cục nào cũng xấu

**Hằng số** như một mã lỗi hay ngưỡng cố định có thể đặt ở cấp mô-đun nếu quy tắc thật sự là bất biến trong phạm vi ấy. Vấn đề lớn là **trạng thái có thể thay đổi được chia sẻ ngầm** giữa nhiều phần chương trình.

## 12. Python truyền đối tượng như thế nào?

Một lệnh gọi hàm Python **gắn các tham số với những đối tượng được truyền vào**. Cách gọi này thường được mô tả là *call by sharing* hoặc *object-reference passing*.

Hãy phân biệt **gán lại tên tham số** với **thay đổi chính đối tượng mutable**.

### 12.1. Gán lại tham số không đổi biến tại nơi gọi

~~~python
def increase_local(value):
    value = value + 1
    return value


number = 10
new_number = increase_local(number)

print(number)      # 10
print(new_number)  # 11
~~~

**value** được gán lại để trỏ tới một số nguyên mới; tên **number** ở nơi gọi vẫn gắn với 10.

### 12.2. Thay đổi list có thể quan sát từ ngoài

~~~python
def add_score_in_place(scores, score):
    scores.append(score)


course_scores = [70, 80]
add_score_in_place(course_scores, 90)

print(course_scores)  # [70, 80, 90]
~~~

Cả **scores** trong hàm và **course_scores** ở nơi gọi tham chiếu tới cùng list; lệnh **append** thay đổi đối tượng chung.

### 12.3. Sao chép để tránh sửa dữ liệu gốc

~~~python
def with_added_score(scores, score):
    new_scores = scores.copy()
    new_scores.append(score)
    return new_scores


original = [70, 80]
updated = with_added_score(original, 90)

print(original)  # [70, 80]
print(updated)   # [70, 80, 90]
~~~

Đổi lại có chi phí **O(n)** thời gian và bộ nhớ cho bản sao n phần tử. Lưu ý **list.copy()** là **sao chép nông**: nếu phần tử là các đối tượng mutable lồng sâu, hai list vẫn có thể chứa tham chiếu tới cùng phần tử.

### 12.4. Vì sao cách gọi “truyền tham chiếu” có thể gây nhầm?

Trong một số ngôn ngữ, *call by reference* có nghĩa hàm có thể **gán lại biến ở nơi gọi**. Python không cho phép điều đó chỉ bằng việc gán lại tham số bình thường. Diễn đạt “truyền tham chiếu tới đối tượng/chia sẻ đối tượng” chính xác hơn cho những ví dụ trên.

## 13. Tác dụng phụ: cần công bố, không cần loại bỏ bằng mọi giá

**Tác dụng phụ (side effect)** là thay đổi có thể quan sát ngoài giá trị trả về: ghi tệp, sửa đối tượng dùng chung, truy vấn/ghi database, gửi HTTP request, in ra màn hình hoặc cập nhật trạng thái toàn cục.

### 13.1. Hai hàm có trách nhiệm khác nhau

~~~python
def calculate_discounted_price(price, discount_ratio):
    return price * (1 - discount_ratio)


def save_price(repository, product_id, discounted_price):
    repository.update_price(product_id, discounted_price)
~~~

Hàm đầu tính toán. Hàm sau **ghi trạng thái**.

Tách hai bước có thể giúp:

- Kiểm thử phép tính không cần database.
- Thay triển khai lưu dữ liệu mà không sửa công thức tính.
- Xác định rõ nơi có thể phát sinh lỗi I/O.
- Đưa các bước ghi vào transaction phù hợp.

### 13.2. Hàm có tác dụng phụ vẫn cần thiết

Mục tiêu của chương trình thực tế là tạo thay đổi hữu ích. Không thể chỉ có hàm thuần nếu cần lưu kết quả hoặc giao tiếp với người dùng.

Điều cần làm là **kiểm soát vị trí và thứ tự các tác dụng phụ**; không giấu việc gửi email trong hàm mang tên **normalize_score**.

### 13.3. Tính idempotent

Một thao tác **idempotent** có kết quả trạng thái như nhau khi thực hiện một lần hoặc nhiều lần trong phạm vi giả định thích hợp. Ví dụ đặt **status="active"** có thể idempotent về trạng thái; thao tác **increase_count()** thường không.

Khi quy trình có retry do lỗi mạng, tính idempotent hoặc **idempotency key** có thể rất quan trọng để tránh ghi hoặc gửi trùng. Đây là một yêu cầu hệ thống, không tự xuất hiện vì ta đã chia thành nhiều hàm.

## 14. Tham số mặc định mutable: lỗi đặc trưng trong Python

Cần tránh:

~~~python
def collect_scores(score, scores=[]):
    scores.append(score)
    return scores
~~~

Giá trị mặc định **[]** được tạo một lần khi **định nghĩa hàm**, không tạo lại ở mỗi lần gọi không truyền đối số.

~~~python
print(collect_scores(70))  # [70]
print(collect_scores(80))  # [70, 80] — có thể gây bất ngờ.
~~~

Phiên bản rõ hơn:

~~~python
def collect_scores(score, scores=None):
    if scores is None:
        scores = []
    scores.append(score)
    return scores
~~~

Ở đây, mỗi lời gọi **không truyền scores** nhận một list mới. Nếu nơi gọi truyền một list có sẵn, hàm vẫn **sửa trực tiếp list đó**. Cần ghi rõ tác dụng phụ này hoặc viết phiên bản tạo bản sao nếu yêu cầu không làm thay đổi dữ liệu gốc.

### 14.1. Nguyên tắc

Giá trị mặc định immutable như **None**, số và chuỗi thường tránh được lỗi chia sẻ đối tượng mutable. Nhưng ngay cả với immutable, giá trị mặc định vẫn được xác định tại **thời điểm định nghĩa hàm**. Không nên dùng giá trị mặc định phụ thuộc thời điểm hiện tại theo cách khiến người đọc tưởng nó được tính lại mỗi lần gọi.

## 15. Điều kiện, guard clause và luồng điều khiển dễ đọc

Một hàm có nhiều điều kiện có thể trở nên lồng sâu:

~~~python
def can_publish(course):
    if course is not None:
        if course["is_reviewed"]:
            if len(course["lessons"]) > 0:
                if not course["is_archived"]:
                    return True
    return False
~~~

Cách dùng **guard clause** giúp đưa các trường hợp từ chối ra đầu hàm:

~~~python
def can_publish(course):
    if course is None:
        return False

    if not course["is_reviewed"]:
        return False

    if not course["lessons"]:
        return False

    return not course["is_archived"]
~~~

Hai ví dụ có cùng kết quả trong miền dữ liệu dự kiến: **course** là None hoặc một mapping có đủ trường hợp lệ. Việc refactor không được tùy tiện bỏ thay đổi về thứ tự kiểm tra, khả năng phát sinh lỗi hoặc tác dụng phụ của các biểu thức.

### 15.1. Return, break và continue

- **return:** kết thúc hàm hiện tại.
- **break:** kết thúc vòng lặp gần nhất.
- **continue:** sang lượt lặp tiếp theo.
- **raise:** phát sinh ngoại lệ, có thể được xử lý ở nơi khác.

Ví dụ bỏ qua bản ghi không hợp lệ:

~~~python
def positive_scores(scores):
    result = []
    for score in scores:
        if score <= 0:
            continue
        result.append(score)
    return result
~~~

Ví dụ này **lọc** theo chính sách riêng; nó không thay thế hàm **validate_score** với yêu cầu phải từ chối dữ liệu sai. **Bỏ qua** và **báo lỗi** là hai hành vi nghiệp vụ khác nhau.

## 16. Vòng lặp và bất biến: lập luận tính đúng

Ví dụ tính tổng:

~~~python
def sum_scores(scores):
    total = 0
    for score in scores:
        total += score
    return total
~~~

Ta có thể nêu **bất biến vòng lặp**:

> Sau khi xử lý i phần tử đầu tiên, total bằng tổng đúng i phần tử ấy.

Chứng minh bằng quy nạp:

1. **Khởi tạo:** i=0, tổng của dãy rỗng là 0; total=0.
2. **Duy trì:** giả sử đúng sau i phần tử. Cộng phần tử thứ i+1 vào total sẽ tạo tổng của i+1 phần tử.
3. **Kết thúc:** khi i=n, total bằng tổng toàn bộ n phần tử.

Đây là cách kết nối **luồng thủ tục** với **logic và chứng minh thuật toán**, thay vì chỉ dựa vào việc thấy chương trình chạy đúng trên vài ví dụ.

### 16.1. Điều kiện dừng

Với vòng while:

~~~python
def count_digits_positive(n):
    if type(n) is not int or n <= 0:
        raise ValueError("n phai la so nguyen duong")

    digits = 0
    while n > 0:
        n //= 10
        digits += 1
    return digits
~~~

Mỗi lượt chia n cho 10 và lấy phần nguyên. Với n nguyên dương, n giảm về 0 sau hữu hạn lượt. Số lượt là \(\lfloor\log_{10}n\rfloor+1\). Nếu n là số nguyên lớn tùy ý, việc đếm thời gian cần quan tâm chi phí phép chia theo số bit, ngoài số lượt lặp.

### 16.2. Không đưa vòng while vào hàm mà quên bất biến

Một hàm có tên đẹp vẫn có thể lặp vô hạn nếu biến điều khiển không thay đổi đúng cách hoặc không có điều kiện dừng bảo đảm.

## 17. Điều kiện tiên quyết, hậu điều kiện và lỗi

Hàm cần xác định **miền đầu vào hợp lệ**. Ví dụ điểm học tập:

~~~python
def validate_score(score):
    if type(score) is not int:
        raise ValueError("score phai la so nguyen")
    if not 0 <= score <= 100:
        raise ValueError("score phai nam trong [0, 100]")
~~~

Ở Python, **bool** là lớp con của int. Dùng **type(score) is int** ở ví dụ này giúp từ chối True/False như điểm số, theo hợp đồng **số nguyên chính xác**.

### 17.1. Validation không phải computation

~~~python
def is_passing(score, threshold):
    return score >= threshold
~~~

Hàm này **giả định** score và threshold đã phù hợp với nghiệp vụ; nếu gọi với kiểu hoặc giá trị sai, kết quả có thể không có ý nghĩa. Ta có thể:

- Yêu cầu nơi gọi bảo đảm điều kiện tiên quyết.
- Hoặc kiểm tra trong hàm nếu đây là API công khai tiếp nhận dữ liệu chưa tin cậy.

Điều quan trọng là **quy định ranh giới trách nhiệm**, không bắt buộc lặp validation ở mọi dòng.

### 17.2. Ngoại lệ khác với kết quả nghiệp vụ

Điểm 60 là **dữ liệu hợp lệ nhưng không đạt**, không phải lỗi chương trình. Điểm -5 là **dữ liệu không hợp lệ**, cần cơ chế báo lỗi theo hợp đồng. Lỗi kết nối database lại là **lỗi hạ tầng**.

Đừng gom mọi tình huống về một giá trị **None** nếu nơi gọi cần phân biệt **không đạt, dữ liệu sai và hệ thống lỗi**.

## 18. Xử lý ngoại lệ và dọn tài nguyên

Trong chương trình thủ tục, ngoại lệ có thể làm luồng điều khiển nhảy qua nhiều lời gọi hàm. Cần xác định nơi có đủ thông tin để xử lý lỗi.

~~~python
def read_first_line(path):
    with open(path, "r", encoding="utf-8") as stream:
        return stream.readline()
~~~

**with** sử dụng context manager để đóng tài nguyên ngay cả khi có return hoặc một lỗi xảy ra trong khối.

### 18.1. Bắt ngoại lệ cụ thể

~~~python
def load_optional_text(path):
    try:
        with open(path, "r", encoding="utf-8") as stream:
            return stream.read()
    except FileNotFoundError:
        return None
~~~

Hàm này quy định **không tìm thấy tệp → None**, còn các lỗi khác như **PermissionError** có thể được chuyển lên nơi gọi. Đây chỉ là một hợp đồng ví dụ; nếu thiếu tệp là lỗi nghiêm trọng thì không nên chuyển thành None.

### 18.2. Tránh nuốt lỗi

~~~python
def unsafe_example():
    try:
        do_everything()
    except Exception:
        return None
~~~

Một khối **except Exception** quá rộng có thể che lỗi lập trình hoặc lỗi hệ thống. Khi không biết cách phục hồi, nên để lỗi lan tới lớp điều phối hoặc báo cáo phù hợp, kèm thông tin có thể quan sát mà không rò rỉ dữ liệu nhạy cảm.

### 18.3. Dọn dẹp sau early return

Return trong hàm không được bỏ qua việc đóng file, giải phóng lock hoặc quyết định commit/rollback giao dịch. Dùng **with**, **finally** hoặc cơ chế quản lý vòng đời thích hợp thay vì phụ thuộc vào việc người lập trình nhớ gọi cleanup ở mọi đường thoát.

## 19. Đệ quy cũng là cách tổ chức thủ tục

**Đệ quy (recursion)** xảy ra khi hàm gọi chính nó trực tiếp hoặc gián tiếp. Mỗi lời gọi cần một **trạng thái riêng**: tham số, biến cục bộ và địa chỉ trở về được quản lý qua cơ chế lời gọi.

Ví dụ tính giai thừa:

~~~python
def factorial(n):
    if type(n) is not int or n < 0:
        raise ValueError("n phai la so nguyen khong am")
    if n <= 1:
        return 1
    return n * factorial(n - 1)


print(factorial(5))  # 120
~~~

- **Trường hợp cơ sở:** n≤1 → 1.
- **Bước đệ quy:** n! = n×(n−1)!.
- **Biến tiến triển:** n giảm, nên đạt trường hợp cơ sở với n hợp lệ.

### 19.1. Phiên bản lặp

~~~python
def factorial_iterative(n):
    if type(n) is not int or n < 0:
        raise ValueError("n phai la so nguyen khong am")

    result = 1
    for value in range(2, n + 1):
        result *= value
    return result
~~~

Phiên bản lặp dùng **O(1)** biến phụ trợ trong mô hình bỏ qua kích thước số nguyên kết quả. Phiên bản đệ quy tạo **O(n)** khung lời gọi; với n rất lớn, Python có thể vượt giới hạn độ sâu đệ quy.

Cả hai thực hiện n phép nhân theo bậc tuyến tính trong **mô hình nhân số có chi phí hằng**, nhưng nếu xét số bit của n!, chi phí phép nhân và bộ nhớ kết quả cũng tăng; không nên báo độ phức tạp bit-level O(n) mà không có giả định.

### 19.2. Không phải mọi bài toán cần đệ quy

- **Lặp** thường dễ kiểm soát tài nguyên cho công việc tuần tự dài.
- **Đệ quy** tự nhiên với cây, biểu thức lồng nhau và chia để trị.
- Có thể chuyển nhiều thuật toán đệ quy thành vòng lặp với stack tường minh.

Chọn theo **cấu trúc bài toán, giới hạn stack và khả năng kiểm thử**, không theo sở thích hình thức.

## 20. Call stack và luồng điều khiển khi gọi hàm

Khi gọi hàm, runtime cần giữ thông tin để tiếp tục sau khi lời gọi kết thúc.

Ví dụ:

~~~python
def double(x):
    return x * 2

def add_then_double(a, b):
    total = a + b
    return double(total)

def main():
    result = add_then_double(3, 4)
    print(result)  # 14
~~~

Luồng gọi:

~~~mermaid
flowchart TD
    M["main()"] --> A["add_then_double(3, 4)"]
    A --> B["double(7)"]
    B --> R1["Trả 14 về add_then_double"]
    R1 --> R2["Trả 14 về main"]
    R2 --> P["print(14)"]
~~~

### 20.1. Khung lời gọi

Ở mức khái niệm, mỗi lời gọi có:

- Các tham số của lời gọi ấy.
- Những biến cục bộ cần thiết.
- Thông tin điều khiển để trở về nơi gọi.
- Trạng thái thực thi do runtime quản lý.

Hai lời gọi của **double** với đối số khác nhau không dùng chung biến cục bộ **x** theo nghĩa biến cục bộ của từng lần gọi.

### 20.2. Truy vết lỗi

**Stack trace** thường thể hiện chuỗi các hàm đã được gọi dẫn đến lỗi. Nếu hàm có tên rõ và trách nhiệm tương đối độc lập, việc đọc stack trace có thể nhanh hơn. Nhưng log và trace nên tránh ghi trực tiếp dữ liệu bí mật hoặc thông tin cá nhân không cần thiết.

## 21. Tổ chức chương trình với main

Một chương trình thủ tục nên có **điểm vào rõ ràng**, nơi đọc cấu hình, nhận đầu vào và gọi các bước xử lý.

Trong Python:

~~~python
def main():
    print("Bat dau xu ly")


if __name__ == "__main__":
    main()
~~~

Cách kiểm tra này có nghĩa:

- Khi chạy tệp như **chương trình chính**, khối main được gọi.
- Khi **import** mô-đun, hàm main không tự chạy chỉ nhờ điều kiện trên.

### 21.1. Không đặt nhiều tác dụng phụ ở cấp import

Nếu mã cấp mô-đun mở kết nối database hoặc gọi API ngay khi import, kiểm thử và các mô-đun khác có thể vô tình gây I/O. Đặt phần khởi tạo ứng dụng vào main hoặc thành phần có vòng đời rõ thường dễ quản lý hơn.

### 21.2. Main không nên chứa toàn bộ thuật toán

Nếu main dài hàng trăm dòng và tính toán từng chi tiết, điểm vào không còn giúp người đọc thấy quy trình. Nên dùng main cho **điều phối** và để những bước có tên mô tả công việc thực tế.

## 22. Ca hoàn chỉnh: tổng hợp kết quả học tập bằng hàm

Ta viết một chương trình tự chứa **không truy cập database, tệp hay mạng** để minh họa phong cách thủ tục.

### 22.1. Hợp đồng

Đầu vào là danh sách dictionary, mỗi bản ghi có:

- **student_id:** chuỗi không rỗng sau khi strip.
- **score:** số nguyên trong [0,100].
- Mỗi **student_id sau chuẩn hóa** chỉ được xuất hiện một lần.
- **passing_threshold:** số nguyên trong [0,100], mặc định 70.

Đầu ra gồm:

- **total_students:** số bản ghi hợp lệ.
- **passed_students:** số điểm ≥ ngưỡng.
- **failed_students:** số điểm dưới ngưỡng.
- **average_score:** trung bình số học hoặc **None** nếu danh sách rỗng.

Quy ước:

- Lỗi dữ liệu → **ValueError**.
- Không tự bỏ qua bản ghi sai.
- Không thay đổi các dictionary đầu vào.
- Chỉ **main** in báo cáo.

### 22.2. Mã nguồn đầy đủ

~~~python
def normalize_student_id(raw_student_id):
    if not isinstance(raw_student_id, str):
        raise ValueError("student_id phai la chuoi")

    student_id = raw_student_id.strip()
    if not student_id:
        raise ValueError("student_id khong duoc rong")

    return student_id


def validate_score(score):
    if type(score) is not int or not 0 <= score <= 100:
        raise ValueError("score phai la so nguyen trong [0, 100]")


def validate_threshold(threshold):
    if type(threshold) is not int or not 0 <= threshold <= 100:
        raise ValueError("threshold phai la so nguyen trong [0, 100]")


def prepare_score_records(raw_rows):
    records = []
    seen_student_ids = set()

    for row in raw_rows:
        try:
            raw_student_id = row["student_id"]
            score = row["score"]
        except (KeyError, TypeError) as exc:
            raise ValueError("Moi row phai co student_id va score") from exc

        student_id = normalize_student_id(raw_student_id)
        validate_score(score)

        if student_id in seen_student_ids:
            raise ValueError(f"Trung student_id: {student_id}")

        seen_student_ids.add(student_id)
        records.append((student_id, score))

    return records


def calculate_score_summary(records, passing_threshold=70):
    validate_threshold(passing_threshold)

    total_students = len(records)
    passed_students = 0
    total_score = 0

    for student_id, score in records:
        # records được bảo đảm hợp lệ sau prepare_score_records.
        total_score += score
        if score >= passing_threshold:
            passed_students += 1

    failed_students = total_students - passed_students
    average_score = (
        total_score / total_students if total_students > 0 else None
    )

    return {
        "total_students": total_students,
        "passed_students": passed_students,
        "failed_students": failed_students,
        "average_score": average_score,
    }


def format_score_report(summary):
    average = summary["average_score"]
    average_text = "N/A" if average is None else f"{average:.1f}"

    return (
        f"Tong hoc vien: {summary['total_students']}\n"
        f"So hoc vien dat: {summary['passed_students']}\n"
        f"So hoc vien chua dat: {summary['failed_students']}\n"
        f"Diem trung binh: {average_text}"
    )


def main():
    raw_rows = [
        {"student_id": " U01 ", "score": 80},
        {"student_id": "U02", "score": 65},
        {"student_id": "U03", "score": 85},
    ]

    records = prepare_score_records(raw_rows)
    summary = calculate_score_summary(records, passing_threshold=70)
    report = format_score_report(summary)
    print(report)


if __name__ == "__main__":
    main()
~~~

Kết quả dự kiến:

~~~text
Tong hoc vien: 3
So hoc vien dat: 2
So hoc vien chua dat: 1
Diem trung binh: 76.7
~~~

### 22.3. Những ranh giới đáng chú ý

- **normalize_student_id:** quy tắc một ID hợp lệ.
- **validate_score / validate_threshold:** điều kiện miền giá trị.
- **prepare_score_records:** biến dữ liệu thô thành dữ liệu dùng cho thuật toán, đồng thời kiểm tra trùng ID.
- **calculate_score_summary:** chỉ tính toán từ dữ liệu đã chuẩn hóa.
- **format_score_report:** chuyển kết quả thành chuỗi.
- **main:** quyết định thứ tự gọi và cách xuất.

Đây là **phân rã thủ tục**, không đòi hỏi tạo lớp để chứa mọi hàm.

### 22.4. Đặc điểm của giả định dữ liệu

Mã **prepare_score_records** yêu cầu row có thể truy cập bằng khóa **student_id** và **score**. Với dictionary thông thường, thiếu khóa được xử lý thành ValueError. Nếu row là một kiểu khác với hành vi truy cập bất thường, có thể phát sinh lỗi khác; nếu chương trình nhận dữ liệu không tin cậy từ mạng, cần bổ sung bước **kiểm tra schema** phù hợp.

Mã ví dụ chỉ làm sạch khoảng trắng của ID. Nó **không chuyển chữ thường thành chữ hoa**; do đó **"u01"** và **"U01"** được xem là hai ID khác nhau. Đó là một lựa chọn hợp đồng. Nếu hệ thống yêu cầu ID không phân biệt hoa/thường, phải quy định và kiểm thử cách chuẩn hóa trước khi thay đổi.

## 23. Truy vết toàn bộ quy trình trên một đầu vào

Đầu vào:

~~~python
raw_rows = [
    {"student_id": " U01 ", "score": 80},
    {"student_id": "U02", "score": 65},
    {"student_id": "U03", "score": 85},
]
~~~

Sau chuẩn hóa:

~~~text
records = [("U01", 80), ("U02", 65), ("U03", 85)]
~~~

Trong **calculate_score_summary** với ngưỡng 70:

| Lượt | student_id | score | total_score sau lượt | passed_students sau lượt |
| ---: | --- | ---: | ---: | ---: |
| Khởi tạo | — | — | 0 | 0 |
| 1 | U01 | 80 | 80 | 1 |
| 2 | U02 | 65 | 145 | 1 |
| 3 | U03 | 85 | 230 | 2 |

Khi kết thúc:

\[
total\_students=3,\qquad passed\_students=2,
\]

\[
failed\_students=3-2=1,
\]

\[
average\_score=\frac{230}{3}\approx76.6667.
\]

Bước **format_score_report** làm tròn để **hiển thị một chữ số thập phân**. Giá trị trung bình trong dữ liệu kết quả vẫn là số float chưa bị làm tròn ở bước tính toán.

### 23.1. Một bất biến của vòng lặp thống kê

Sau khi xử lý i bản ghi:

- **total_score** là tổng điểm đúng i bản ghi đầu.
- **passed_students** là số bản ghi có score≥threshold trong đúng i bản ghi đầu.
- \(0\le passed\_students\le i\).

Khi i=total_students, kết quả đếm và tổng đã bao quát toàn bộ danh sách. Điều này cung cấp **lập luận tính đúng**, không chỉ một bảng kết quả ví dụ.

## 24. Kiểm thử hàm độc lập trước khi kiểm thử main

Khi các bước có đầu vào–đầu ra rõ, có thể kiểm thử trực tiếp:

~~~python
def test_normalize_student_id():
    assert normalize_student_id(" U01 ") == "U01"


def test_score_summary():
    records = [("U01", 80), ("U02", 65), ("U03", 85)]
    summary = calculate_score_summary(records, passing_threshold=70)

    assert summary["total_students"] == 3
    assert summary["passed_students"] == 2
    assert summary["failed_students"] == 1
    assert abs(summary["average_score"] - (230 / 3)) < 1e-10


def test_empty_summary():
    summary = calculate_score_summary([])
    assert summary["total_students"] == 0
    assert summary["passed_students"] == 0
    assert summary["average_score"] is None


def test_prepare_records():
    rows = [
        {"student_id": " U01 ", "score": 80},
        {"student_id": "U02", "score": 65},
    ]
    assert prepare_score_records(rows) == [("U01", 80), ("U02", 65)]
    assert rows[0]["student_id"] == " U01 "
~~~

### 24.1. Kiểm thử lỗi dự kiến

~~~python
def expect_value_error(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("Phai phat sinh ValueError")


expect_value_error(lambda: validate_score(-1))
expect_value_error(lambda: validate_score(101))
expect_value_error(lambda: validate_score(True))
expect_value_error(lambda: normalize_student_id("   "))
expect_value_error(lambda: validate_threshold(101))

expect_value_error(
    lambda: prepare_score_records([
        {"student_id": " U01", "score": 80},
        {"student_id": "U01 ", "score": 75},
    ])
)
~~~

Các ví dụ kiểm thử giả định các hàm được định nghĩa hoặc import từ Mục 22. Không cần chạy **main** hay giả lập I/O để kiểm tra công thức đếm.

### 24.2. Kiểm thử tích hợp

Sau unit test, cần một kiểm thử gọi **prepare_score_records → calculate_score_summary → format_score_report** để xác minh các bước được nối đúng và định dạng không thay đổi bất ngờ.

Hàm **main** có tác dụng phụ print; khi cần kiểm thử đầu ra console, có thể bắt đầu ra chuẩn bằng công cụ kiểm thử thích hợp. Không nên bắt mọi hàm tính toán phải print chỉ để tiện xem kết quả.

### 24.3. Kiểm thử không thay thế hợp đồng

Một vài trường hợp thành công không chứng minh đầy đủ chương trình xử lý mọi dữ liệu. Cần có cả kiểm thử biên như:

- Danh sách rỗng.
- Một học viên.
- Điểm 0 và 100.
- Ngưỡng 0 và 100.
- ID chỉ có khoảng trắng.
- Hai ID trùng nhau sau strip.
- Điểm là bool, float, None hoặc chuỗi.
- Bản ghi thiếu khóa.
- Dữ liệu lớn và nhiều lần gọi độc lập.

## 25. Độ phức tạp của chương trình phân rã thành hàm

Giả sử có n bản ghi đầu vào hợp lệ.

### 25.1. Từng bước

| Bước | Chi phí thời gian điển hình | Bộ nhớ bổ sung |
| --- | --- | --- |
| Chuẩn hóa một ID | O(L) theo độ dài chuỗi L | O(L) nếu tạo chuỗi mới |
| Kiểm tra một điểm số máy | O(1) theo mô hình word-RAM | O(1) |
| Chuẩn bị n bản ghi | O(n) nếu độ dài ID được xem bị chặn; tổng quát phụ thuộc tổng độ dài ID | O(n) cho records và seen |
| Tính thống kê n bản ghi | O(n) | O(1) ngoài kết quả cố định |
| Định dạng báo cáo cố định | O(1) theo n trong mô hình số có kích thước bị chặn | O(1) theo n |
| In báo cáo cố định | O(1) theo n, nhưng có chi phí I/O thực tế | O(1) theo n |

Với **ID có độ dài bị chặn** và phép toán số được tính O(1):

\[
T(n)=O(n),\qquad S_{aux}(n)=O(n).
\]

Bộ nhớ O(n) chủ yếu do **bản ghi chuẩn hóa** và **tập seen_student_ids**. Việc chia thành nhiều hàm **không tự thay đổi bậc thời gian**, nhưng các bản sao dữ liệu trung gian hoặc các lần gọi I/O có thể làm tăng chi phí.

### 25.2. Nhiều hàm nối tiếp

Nếu ba bước lần lượt tốn O(n), O(n), O(n), tổng:

\[
O(n)+O(n)+O(n)=O(n).
\]

Không phải O(n³), vì các bước **nối tiếp**, không phải ba vòng lặp n lần lồng nhau.

### 25.3. Lời gọi hàm không hoàn toàn miễn phí

Mỗi lời gọi có chi phí tạo/quản lý khung, truyền đối số, gọi mã. Big-O thường bỏ qua hằng số này khi đánh giá theo n. Tuy nhiên, nếu gọi một helper nhỏ hàng trăm triệu lần, chi phí lời gọi có thể ảnh hưởng thời gian thật.

Hãy tối ưu **sau khi có dữ liệu đo**, không xóa các ranh giới hàm có ý nghĩa chỉ vì suy đoán lời gọi sẽ chậm.

## 26. Ranh giới I/O khi chương trình kết nối thế giới thật

Ví dụ ở Mục 22 dùng dữ liệu trong bộ nhớ. Ứng dụng thực tế có thể cần:

~~~text
HTTP request
    -> Parse/validate
    -> Domain computation
    -> Database transaction
    -> HTTP response
~~~

hoặc:

~~~text
CSV file
    -> Parse rows
    -> Validate
    -> Aggregate
    -> Format
    -> Write report
~~~

### 26.1. Không giấu truy vấn trong vòng lặp tính toán

~~~python
def active_courses(course_ids, repository):
    result = []
    for course_id in course_ids:
        course = repository.get_by_id(course_id)
        if course["active"]:
            result.append(course)
    return result
~~~

Nếu mỗi **get_by_id** gọi database một lần, n course_id có thể gây **n round-trip**. Mã chỉ có một vòng for nhưng vẫn có thể chậm do mạng, database và I/O.

Có thể cân nhắc **batch query**, cache có chính sách rõ hoặc chỉ mục phù hợp. Khi đổi cách truy vấn, cần bảo toàn **thứ tự kết quả, quyền truy cập và ngữ nghĩa dữ liệu thiếu**.

### 26.2. Quy tắc nghiệp vụ và giao dịch

Một hàm thuần kiểm tra **số người ghi danh < sức chứa** có thể đúng tại thời điểm kiểm tra. Nhưng nếu hai yêu cầu đồng thời nhìn thấy còn một chỗ, cả hai có thể cố ghi.

Phải bảo vệ bất biến bằng **transaction**, **ràng buộc database**, cập nhật đếm có điều kiện hoặc cơ chế đồng bộ phù hợp. Không được xem “đã gọi một hàm kiểm tra dùng chung” là đủ để ngăn race condition.

### 26.3. Thao tác mạng và lỗi

Một thủ tục gửi thông báo có thể phát sinh timeout hoặc lỗi phản hồi. Nếu người dùng retry, dịch vụ cần xác định tác vụ đã được thực hiện chưa, cách xử lý trùng và cách ghi log.

Tách hàm **format_message** khỏi **send_message** cho phép kiểm thử định dạng độc lập, nhưng độ tin cậy gửi thông điệp vẫn cần thiết kế hạ tầng.

## 27. Độ kết dính và mức phụ thuộc giữa các hàm

**Cohesion (độ kết dính)** mô tả mức các phần trong một đơn vị cùng phục vụ một mục đích. **Coupling (mức phụ thuộc)** mô tả mức các đơn vị cần biết hoặc dựa vào nhau.

Một chương trình thủ tục dễ bảo trì thường hướng tới:

- Mỗi hàm có **mục đích có nghĩa**, ít trách nhiệm không liên quan.
- Hàm này gọi hàm khác qua **giao diện nhỏ và rõ ràng**.
- Ít phụ thuộc vào **trạng thái toàn cục mutable**.
- Có thể thay cách hiện thực bên trong mà không buộc sửa mọi nơi gọi.

### 27.1. Tín hiệu của độ phụ thuộc cao

~~~python
def summarize():
    # Dùng các biến module: current_course, current_students,
    # global_threshold, database_connection, output_file, ...
    ...
~~~

Người đọc không thấy dữ liệu đầu vào qua tham số, khó kiểm thử hàm độc lập và khó chạy hai báo cáo cùng lúc.

### 27.2. Dùng hợp đồng làm ranh giới

~~~python
def summarize(records, threshold):
    ...
~~~

Một giao diện trả dữ liệu có cấu trúc và chỉ nhận những thông tin cần thiết thường dễ hiểu hơn một hàm dùng hàng loạt biến ngầm.

### 27.3. Đừng biến tính độc lập thành quá nhiều wrapper

Nếu **helper_a** chỉ gọi **helper_b** mà không thêm chính sách, biến đổi hay hợp đồng có ích, tầng trung gian đó có thể làm mã dài hơn nhưng không rõ hơn.

Tách theo **ý nghĩa và lý do thay đổi**, không tách chỉ để đạt ngưỡng tối đa 10 dòng/hàm.

## 28. Chia thành mô-đun khi chương trình lớn lên

Một tệp Python chứa cả I/O, quy tắc kiểm tra, tính toán và báo cáo có thể đủ cho ví dụ học. Khi hệ thống lớn, có thể tổ chức:

~~~text
student_reports/
    __init__.py
    validation.py
    statistics.py
    formatting.py
    application.py
    cli.py
    tests/
        test_validation.py
        test_statistics.py
        test_application.py
~~~

Ý nghĩa minh họa:

- **validation.py:** chuẩn hóa và kiểm tra dữ liệu.
- **statistics.py:** công thức tổng hợp.
- **formatting.py:** chuỗi hiển thị.
- **application.py:** điều phối use case.
- **cli.py:** điểm vào command-line.
- **tests/:** kiểm thử.

### 28.1. Mô-đun không phải kho chứa các hàm tùy tiện

Một tệp **utils.py** khổng lồ có đủ loại thao tác không liên quan có thể trở thành điểm phụ thuộc rối. Nên nhóm theo **khái niệm và trách nhiệm**, không chỉ theo việc các hàm đều ngắn.

### 28.2. Cẩn thận vòng import

Nếu module A import B, B import C rồi C lại import A, việc khởi tạo có thể khó hiểu hoặc gây lỗi. Hướng phụ thuộc nên có chủ đích.

Có thể đặt **các kiểu/hợp đồng chung** ở một đơn vị phù hợp và để tầng I/O phụ thuộc vào miền tính toán, thay vì để lõi tính toán phụ thuộc vào chi tiết CLI/HTTP.

### 28.3. Không tạo nhiều mô-đun trước khi thật sự cần

Một chương trình 100 dòng có thể dễ hiểu trong một tệp. Việc chia tệp là phương tiện cải thiện bảo trì, không phải chỉ tiêu số lượng thư mục.

## 29. Thủ tục và các phong cách khác: chọn theo nhu cầu

### 29.1. So với hướng đối tượng

**Thủ tục:** thường làm nổi bật **quy trình và hàm**.

~~~python
def deposit(balance, amount):
    return balance + amount
~~~

**Hướng đối tượng:** thường gắn trạng thái với đối tượng có hành vi liên quan.

~~~python
class Account:
    def __init__(self, balance):
        self.balance = balance

    def deposit(self, amount):
        self.balance += amount
~~~

Hai đoạn minh họa khác nhau về tổ chức, **không phải triển khai nghiệp vụ ngân hàng hoàn chỉnh**: hệ thống thực tế cần tiền tệ chính xác, validation, transaction và kiểm soát cạnh tranh.

Một số bài toán đơn giản chỉ cần hàm thuần; hệ thống có đối tượng với vòng đời, nhiều trạng thái và bất biến gắn chặt có thể hưởng lợi từ hướng đối tượng.

### 29.2. So với phong cách hàm

~~~python
scores = [50, 75, 90]

# Mệnh lệnh / thủ tục:
passed = []
for score in scores:
    if score >= 70:
        passed.append(score)

# Biểu thức lọc:
passed_other = [score for score in scores if score >= 70]

assert passed == passed_other
~~~

Hai cách có thể cùng đúng. Đọc rõ hơn cách nào còn phụ thuộc số bước và độ phức tạp của điều kiện. Phong cách hàm thường nhấn mạnh **biến đổi giá trị, tránh trạng thái mutable dùng chung và hàm thuần**; phong cách thủ tục có thể sử dụng các kỹ thuật ấy mà không mất tính thủ tục.

### 29.3. So với khai báo

Một truy vấn SQL diễn tả **kết quả mong muốn**:

~~~sql
SELECT student_id
FROM results
WHERE score >= 70;
~~~

Trong khi vòng for thủ tục mô tả **các bước duyệt và kiểm tra**. DBMS có thể tự chọn kế hoạch chạy theo chỉ mục, thống kê và tài nguyên.

Không nên khẳng định một phong cách luôn nhanh hoặc an toàn hơn. **Thuật toán, dữ liệu, ràng buộc và cách triển khai thực tế** quyết định nhiều yếu tố hiệu năng và tính đúng.

## 30. Những lỗi thường gặp trong lập trình thủ tục

| Sai lầm | Hệ quả | Hướng cải thiện |
| --- | --- | --- |
| Đưa mọi lệnh vào main | Khó thấy trách nhiệm và kiểm thử | Tách các bước có ý nghĩa thành hàm |
| Tách mỗi dòng thành helper | Khó theo luồng, nhiều lớp chuyển tiếp | Tách theo mục đích và hợp đồng |
| Hàm chỉ print kết quả tính toán | Không dùng được kết quả ở nơi khác | Return dữ liệu; để lớp ngoài in |
| Dùng nhiều biến global mutable | Kết quả phụ thuộc thứ tự gọi | Truyền tham số hoặc trạng thái có quản lý |
| Sửa list đầu vào mà không thông báo | Tác dụng phụ khó phát hiện | Ghi rõ hợp đồng hoặc tạo bản sao |
| Dùng [] làm mặc định rồi append | Dữ liệu bị chia sẻ giữa các lời gọi | Dùng None và tạo list mới khi cần |
| Không kiểm tra đầu vào | Lỗi hoặc kết quả sai khó truy vết | Validation tại ranh giới phù hợp |
| Bắt mọi Exception rồi trả None | Che lỗi hạ tầng và lập trình | Phân loại lỗi và xử lý có mục đích |
| Không xử lý danh sách rỗng | Chia cho 0 hoặc kết quả vô nghĩa | Xác định hành vi biên |
| Dùng tên hàm quá chung | Không rõ tác dụng phụ và kết quả | Tên phản ánh hành vi |
| Trộn công thức với database I/O | Khó test, tăng độ trễ | Tách tính toán và truy cập dữ liệu |
| Chạy truy vấn từng phần tử | Nhiều round-trip | Batch/chỉ mục khi phù hợp |
| Tin rằng cùng hàm kiểm tra là đủ an toàn đồng thời | Race condition | Bảo vệ bất biến tại nơi ghi |
| Viết đệ quy không có base case | Lặp không dừng, tràn stack | Chứng minh tiến triển và điều kiện dừng |
| Không kiểm tra thứ tự kết quả | Báo cáo thay đổi ngoài ý muốn | Đặc tả và test order |
| Chỉ đo số dòng, không xét độ phức tạp | Tối ưu hình thức nhưng tăng chi phí | Đánh giá thuật toán và I/O |
| Tưởng code qua test là đã đúng mọi trường hợp | Bỏ qua điều kiện biên và bất biến | Kết hợp test với lập luận tính đúng |

## 31. Bài tập thực hành

### Bài 1 — Nhận diện phong cách

Giải thích vì sao một chương trình dùng vòng for, if và nhiều hàm có thể được gọi là **thủ tục**, đồng thời vẫn là **mệnh lệnh** và **có cấu trúc**. Ba thuật ngữ này có loại trừ lẫn nhau không?

### Bài 2 — Tách một chương trình

Một hàm **generate_course_report** hiện đọc CSV, kiểm tra từng điểm, tính trung bình, in ra màn hình và gửi email. Hãy đề xuất ít nhất bốn hàm với trách nhiệm riêng, chỉ ra hàm nào nên trả dữ liệu và hàm nào có tác dụng phụ.

### Bài 3 — Return và print

Cho:

~~~python
def double_bad(x):
    print(x * 2)

result = double_bad(4)
~~~

Giá trị của result là gì? Viết lại hàm để result nhận 8 mà hàm không in gì.

### Bài 4 — Phạm vi biến

Cho:

~~~python
total = 0

def add(x):
    global total
    total += x
~~~

Nêu hai vấn đề khi dùng hàm này để tính tổng cho nhiều báo cáo độc lập. Viết hàm nhận current_total và x rồi trả tổng mới.

### Bài 5 — Mutable arguments

Dự đoán kết quả:

~~~python
def append_item(items):
    items.append("A")

data = []
append_item(data)
print(data)
~~~

Vì sao không thể kết luận “tham số được sao chép” từ ví dụ trên?

### Bài 6 — Giá trị mặc định mutable

Dự đoán kết quả hai lệnh gọi liên tiếp:

~~~python
def add_point(point, points=[]):
    points.append(point)
    return points

print(add_point(1))
print(add_point(2))
~~~

Viết phiên bản tránh chia sẻ list mặc định ngoài ý muốn.

### Bài 7 — Kiểm tra đầu vào

Viết hàm **validate_percentage(value)** chấp nhận đúng kiểu int hoặc float hữu hạn trong [0,100], không chấp nhận bool hoặc NaN. Hãy nêu lý do vì sao bool cần được kiểm tra riêng trong Python.

### Bài 8 — Vòng lặp và bất biến

Viết hàm tính tổng các số nguyên không âm trong danh sách. Nêu bất biến vòng lặp giúp chứng minh kết quả; xác định điều gì xảy ra khi danh sách rỗng.

### Bài 9 — Rẽ nhánh và guard

Viết lại hàm:

~~~python
def has_access(user, resource):
    if user is not None:
        if resource is not None:
            if user["active"]:
                if resource["published"]:
                    return True
    return False
~~~

bằng guard clauses, giữ cùng hành vi cho các mapping hợp lệ.

### Bài 10 — Đệ quy và lặp

Viết hàm tính n! bằng vòng for. Phân tích **số lần nhân** của phiên bản lặp và đệ quy, đồng thời phân biệt bộ nhớ phụ do call stack.

### Bài 11 — Truy vết gọi hàm

Cho:

~~~python
def step_a(x):
    return x + 2

def step_b(x):
    return x * 3

def run(x):
    return step_b(step_a(x))
~~~

Với x=4, kết quả là bao nhiêu? Nếu đảo thành step_a(step_b(x)), có giữ kết quả không?

### Bài 12 — Kiểm thử mô-đun

Dựa trên ca tổng hợp điểm của Mục 22, hãy liệt kê ít nhất sáu trường hợp biên cần kiểm thử trước khi dùng chương trình với dữ liệu từ API.

### Bài 13 — Chi phí thuật toán

Một chương trình gồm **prepare_score_records** duyệt n phần tử, rồi **calculate_score_summary** duyệt n phần tử. Giả sử mỗi ID có độ dài bị chặn, giải thích tại sao tổng thời gian O(n), không phải O(n²). Chi phí bộ nhớ phụ đến từ đâu?

### Bài 14 — Hệ thống thực

Hai người đồng thời ghi danh vào khóa học chỉ còn một chỗ. Cả hai gọi chung hàm **can_enroll()** và nhận True. Vì sao chương trình vẫn có thể vượt sức chứa? Cần loại bảo vệ nào ở tầng dữ liệu?

### Bài 15 — Tái sử dụng hàm

Một hàm **normalize_student_id** được dùng bởi API và tác vụ batch. Batch muốn chuyển ID sang chữ hoa, API lại không muốn. Có nên âm thầm sửa hàm chung không? Đề xuất cách xử lý khi chính sách thực sự khác nhau.

### Bài 16 — Chọn phong cách

Một tác vụ chạy một lần đọc 30 bản ghi, chuẩn hóa và in kết quả; một hệ thống khác quản lý hàng triệu tài khoản với nhiều trạng thái và vòng đời phức tạp. Có nên buộc cả hai dùng cùng cấu trúc lớp và mô-đun không? Hãy giải thích lựa chọn dựa vào độ phức tạp thực.

## 32. Gợi ý lời giải

**Bài 1.** Mệnh lệnh mô tả cách thực thi lệnh và cập nhật trạng thái; thủ tục tổ chức công việc thành hàm; có cấu trúc dùng tuần tự, rẽ nhánh, lặp rõ ràng. Chúng **có thể cùng xuất hiện** trong một chương trình.

**Bài 2.** Có thể dùng **read_csv_rows** (I/O), **validate_and_normalize_scores** (kiểm tra/biến đổi), **calculate_summary** (tính toán), **format_report** (trả chuỗi), **send_report** (I/O mạng) và **main** để điều phối. Không nên để hàm tính điểm tự gửi email.

**Bài 3.** result là **None**, vì double_bad chỉ print. Phiên bản trả giá trị:

~~~python
def double(x):
    return x * 2

result = double(4)  # 8
~~~

**Bài 4.** Hai báo cáo cùng dùng biến **total** sẽ ảnh hưởng nhau; kiểm thử phụ thuộc việc đặt lại trạng thái và thứ tự gọi. Phiên bản rõ hơn:

~~~python
def add(current_total, value):
    return current_total + value
~~~

**Bài 5.** Kết quả **['A']**. Tham số **items** và biến **data** cùng tham chiếu một list, nên append là thay đổi đối tượng dùng chung. Gán lại tên tham số sẽ không tự gán lại biến ở nơi gọi.

**Bài 6.** Lần đầu in **[1]**; lần sau in **[1, 2]** do list mặc định dùng lại. Có thể sửa:

~~~python
def add_point(point, points=None):
    if points is None:
        points = []
    points.append(point)
    return points
~~~

Lưu ý phiên bản mới vẫn sửa list mà nơi gọi truyền vào, theo hợp đồng.

**Bài 7.** Ví dụ:

~~~python
import math

def validate_percentage(value):
    if type(value) not in (int, float):
        raise ValueError("Can int hoac float")
    if not math.isfinite(value) or not 0 <= value <= 100:
        raise ValueError("Gia tri phai huu han trong [0, 100]")
~~~

Trong Python, **bool là lớp con của int**, nên kiểm tra isinstance(value, int) đơn thuần có thể vô tình nhận True/False. Với số nguyên rất lớn, **math.isfinite** có thể phát sinh OverflowError khi cố chuyển sang float; một triển khai cần hỗ trợ số nguyên tùy ý có thể xử lý int bằng so sánh giới hạn trước, rồi chỉ gọi isfinite cho float:

~~~python
def validate_percentage_robust(value):
    if type(value) is int:
        if not 0 <= value <= 100:
            raise ValueError("Ngoai [0, 100]")
        return
    if type(value) is float and math.isfinite(value) and 0 <= value <= 100:
        return
    raise ValueError("Can so huu han trong [0, 100]")
~~~

**Bài 8.** Ví dụ:

~~~python
def sum_nonnegative(values):
    total = 0
    for value in values:
        if type(value) is not int or value < 0:
            raise ValueError("Can so nguyen khong am")
        total += value
    return total
~~~

Bất biến: sau i lượt, total là tổng đúng i giá trị đã kiểm tra. Danh sách rỗng trả **0**, phù hợp tổng rỗng.

**Bài 9.** Một cách viết:

~~~python
def has_access(user, resource):
    if user is None or resource is None:
        return False
    if not user["active"]:
        return False
    return bool(resource["published"])
~~~

**Bài 10.** Phiên bản vòng for:

~~~python
def factorial_iterative(n):
    if type(n) is not int or n < 0:
        raise ValueError("n phai khong am")
    result = 1
    for i in range(2, n + 1):
        result *= i
    return result
~~~

Cả hai có số phép nhân Θ(n) khi n tăng trong mô hình đơn giản; phiên bản đệ quy cần O(n) stack frames, phiên bản lặp dùng O(1) biến phụ trợ nếu không tính dung lượng số nguyên kết quả.

**Bài 11.** **step_a(4)=6**, rồi **step_b(6)=18**. Nếu đảo: **step_b(4)=12**, rồi **step_a(12)=14**. Phép hợp thành **không giao hoán** nói chung.

**Bài 12.** Các ca: danh sách rỗng; một bản ghi; score=0; score=100; score=-1; score=True; student_id rỗng; hai ID trùng sau strip; row thiếu khóa; threshold=0/100; threshold ngoài miền; đầu vào lớn.

**Bài 13.** Hai vòng duyệt chạy **n+n=2n** lượt nên O(n); không lồng nhau. Bộ nhớ phụ O(n) do **records** và **seen_student_ids** trong bước chuẩn bị.

**Bài 14.** Hai lời gọi kiểm tra có thể đọc trạng thái cũ trước khi một yêu cầu ghi thành công. Dùng chung hàm quyết định không làm bước **đọc–kiểm tra–ghi** thành nguyên tử. Cần transaction và cơ chế bảo vệ sức chứa (khóa phù hợp, cập nhật có điều kiện hoặc mức cô lập thích hợp) cùng ràng buộc dữ liệu.

**Bài 15.** Không nên sửa hàm chung để một nơi thay đổi chính sách mà nơi khác không biết. Cần xác định **ID có phân biệt chữ hoa/thường không** ở cấp hợp đồng dùng chung. Nếu hai miền thật sự khác nhau, tách rõ **strip_student_id** và **normalize_case_insensitive_id**, hoặc dùng hai adapter hợp lệ, tránh cùng tên cho hai ngữ nghĩa.

**Bài 16.** Tác vụ một lần có thể chỉ cần vài hàm trong một tệp. Hệ thống lớn có thể cần nhiều mô-đun, lớp, giao diện và cơ chế quản lý trạng thái. Chọn cấu trúc theo **trách nhiệm, vòng đời, số điểm thay đổi và nhu cầu kiểm thử**, không theo quy tắc cứng về số lớp hoặc số tệp.

## 33. Checklist thiết kế chương trình thủ tục

### Phân tích yêu cầu

- [ ] Đã nêu rõ **đầu vào, đầu ra và điều kiện biên**?
- [ ] Đã phân biệt **dữ liệu không hợp lệ** với **kết quả nghiệp vụ hợp lệ nhưng không đạt**?
- [ ] Đã xác định những bất biến phải luôn đúng?
- [ ] Đã biết bước nào truy cập mạng, tệp hoặc database?

### Thiết kế hàm

- [ ] Mỗi hàm có **mục đích có thể mô tả bằng một câu**?
- [ ] Tên hàm/biến có phản ánh đúng dữ liệu, đơn vị và tác dụng phụ?
- [ ] Tham số có đủ dữ liệu, tránh phụ thuộc ngầm vào global mutable?
- [ ] Đầu ra hoặc ngoại lệ có hợp đồng rõ?
- [ ] Hàm tính toán **return dữ liệu** thay vì chỉ print?
- [ ] Có tránh tham số mặc định mutable?
- [ ] Nếu sửa đối tượng đầu vào, hành vi ấy đã được công bố?
- [ ] Có tránh chia hàm thành nhiều wrapper không mang giá trị?

### Tính đúng và bảo trì

- [ ] Vòng lặp có điều kiện dừng và bất biến phù hợp?
- [ ] Đệ quy có trường hợp cơ sở và tiến triển tới cơ sở?
- [ ] Return/raise/continue có giữ đúng luồng điều khiển?
- [ ] Các tác dụng phụ được đặt đúng ranh giới?
- [ ] Tài nguyên có được đóng kể cả khi có lỗi hoặc early return?
- [ ] Đã kiểm tra thứ tự đánh giá điều kiện và dữ liệu thiếu?
- [ ] Đã tránh bỏ qua lỗi hạ tầng một cách im lặng?

### Kiểm thử và hệ thống

- [ ] Có unit test cho các hàm quyết định và tính toán?
- [ ] Có test liên kết các bước của toàn quy trình?
- [ ] Đã kiểm tra dữ liệu rỗng, trùng, thiếu trường và sai kiểu?
- [ ] Đã xem xét thời gian/bộ nhớ và chi phí **I/O theo số bản ghi**?
- [ ] Nếu ghi database, có transaction và ràng buộc chống cạnh tranh?
- [ ] Nếu gọi mạng, có quy tắc timeout/retry/idempotency?
- [ ] Khi lớn lên, có thể tách mô-đun mà không làm thay đổi hợp đồng công khai?

## 34. Tổng kết

**Lập trình thủ tục** tổ chức một chương trình thành các **bước có thứ tự** và các **hàm/thủ tục** có trách nhiệm rõ ràng. Trình tự, rẽ nhánh và vòng lặp biểu diễn cách chương trình thực thi; hàm giúp chia công việc lớn thành đơn vị có thể hiểu, kiểm tra và tái sử dụng.

Một chương trình thủ tục tốt không chỉ có nhiều hàm. Nó có **dòng dữ liệu minh bạch**, **tham số và return rõ nghĩa**, **ít trạng thái ngầm**, **điều kiện biên được xử lý**, **tác dụng phụ được kiểm soát** và **điểm vào điều phối dễ đọc**. Việc chia hàm phải giúp giảm gánh nặng nhận thức chứ không tạo ra sự phân mảnh máy móc.

Trong ứng dụng thật, phân rã thủ tục cần đi cùng suy luận thuật toán, đo độ phức tạp, xử lý lỗi, quản lý I/O và bảo vệ bất biến khi dữ liệu thay đổi đồng thời. **Một hàm tính toán đúng chưa tự bảo đảm toàn bộ hệ thống đúng**, nhưng các hàm có hợp đồng rõ sẽ giúp chứng minh và kiểm thử từng phần của hệ thống.

Khi thiết kế, hãy tự hỏi: **“Chương trình cần thực hiện những bước nào, mỗi bước nhận và bảo đảm điều gì, dữ liệu đi qua các bước ra sao, và những tác dụng phụ nào cần được quản lý riêng?”** Đó là nền tảng để sử dụng phong cách lập trình thủ tục hiệu quả, dễ hiểu và có thể mở rộng.

