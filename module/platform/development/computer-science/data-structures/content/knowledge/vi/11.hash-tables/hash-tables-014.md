# Băm chuỗi, khóa tổ hợp và chi phí tính hàm băm

Bảng băm (hash table) thường được giới thiệu với độ phức tạp tra cứu, thêm và xóa **O(1) kỳ vọng**. Nhưng nếu khóa là một chuỗi dài hàng triệu ký tự, máy tính có thể xác định ô chứa nó mà **không cần đọc nội dung chuỗi** hay không? Nếu khóa gồm nhiều trường như `(course_id, language, version)`, chi phí tạo và băm khóa tổ hợp được tính ở đâu? Và nếu hai khóa khác nhau cho cùng một giá trị băm, bảng có còn đúng không?

Ba câu hỏi dẫn tới một điểm cốt lõi: **O(1) kỳ vọng của cấu trúc bảng băm thường giả định chi phí tính hash và so sánh khóa là hằng số hoặc được tính riêng**. Trên khóa dạng chuỗi và khóa tổ hợp, những chi phí ấy có thể phụ thuộc kích thước khóa. Thiết kế tốt đòi hỏi hiểu **hợp đồng hash/equality**, **quy tắc tạo khóa**, **tính bất biến của khóa** và **phân biệt giá trị băm với định danh duy nhất**.

Bài thuộc chương **Bảng băm** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng về **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**; chú trọng bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Ở đây, chúng ta tập trung vào **băm chuỗi, khóa nhiều trường và chi phí thực sự của việc tính hash**. Ví dụ dùng chủ yếu Python `dict` và `set`, đồng thời giải thích những nguyên lý áp dụng rộng hơn cho hash map/hash set.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mối quan hệ giữa **khóa**, **giá trị băm**, **vị trí trong bảng**, **so sánh bằng nhau** và **va chạm**.
2. Phân biệt chi phí **tính hash một chuỗi mới** theo độ dài chuỗi với chi phí **tìm ô/nhóm ô** sau khi đã có hash.
3. Phân tích khóa tổ hợp như `(course_id, locale, version)`: số thành phần, chi phí băm từng thành phần và tính hashable.
4. Phát biểu hai quy tắc quan trọng: `a == b` thì `hash(a) == hash(b)`; các thuộc tính dùng cho hash/equality **không được thay đổi** khi khóa đang nằm trong bảng.
5. Sử dụng `tuple`, `dataclass(frozen=True)` và chuẩn hóa chuỗi để xây khóa có ý nghĩa rõ ràng.
6. Nhận diện vấn đề **ghép trường bằng chuỗi không có mã hóa ranh giới**, **Unicode**, **giá trị trùng băm**, **hash ngẫu nhiên theo tiến trình** và **khóa mutable**.
7. So sánh chi phí của hash map với duyệt tuyến tính, cây tìm kiếm và chỉ mục phụ theo tính chất truy vấn.
8. Áp dụng các kiến thức đó vào cache, gom nhóm dữ liệu, đếm tần suất và lưu trạng thái theo khóa nhiều chiều.

## 2. Nhắc lại mô hình hash table

### 2.1. Từ khóa đến vị trí lưu trữ

Một ánh xạ như:

~~~python
scores = {
    "An": 8,
    "Bình": 9,
    "Chi": 10,
}

assert scores["Bình"] == 9
assert "Chi" in scores
~~~

cung cấp thao tác **tra theo khóa**. Ở mức khái niệm, bảng băm làm các việc:

1. Tính giá trị băm `h = hash(key)`.
2. Từ `h` và trạng thái bảng, xác định vị trí/chuỗi vị trí cần kiểm tra.
3. Nếu vị trí đã chứa một khóa khác nhưng có hash trùng hoặc bị điều hướng tới cùng vùng, dùng **so sánh khóa** để phân biệt.
4. Trả giá trị tương ứng với khóa bằng nhau, hoặc kết luận không có khóa ấy.

~~~text
                     hash(key)
khóa "Bình" ----------------------------> h
                                            |
                                            v
                                     Bộ chỉ mục bảng
                                     +-------------+
                                     | slot / probe|
                                     +-------------+
                                            |
                                            v
                                     khóa? "Bình"
                                     giá trị? 9
~~~

Đây là **mô hình khái niệm**, không phải bản mô tả chính xác thuật toán chọn ô của Python `dict`. Một triển khai có thể dùng **chaining** (mỗi ô chứa nhiều phần tử), **open addressing** (dò các ô theo một chuỗi) hoặc biến thể khác. Không được giả định đơn giản rằng Python luôn đặt khóa ở `hash(key) % capacity`.

### 2.2. Hai tầng chi phí khác nhau

Công việc khi tra một khóa có thể tách thành:

\[
T_{\text{lookup}} =
T_{\text{hash}} +
T_{\text{probe}} +
T_{\text{equality}}.
\]

- `T_hash`: đọc/xử lý khóa để tạo giá trị băm.
- `T_probe`: tìm vị trí ứng viên theo hash, phụ thuộc bảng, hệ số tải và phân bố băm.
- `T_equality`: kiểm tra các khóa ứng viên có thực sự bằng khóa đang tìm không.

Trong phân tích nhập môn, `T_probe = O(1)` **kỳ vọng** với phân bố băm tốt và hệ số tải được kiểm soát, còn `T_hash` và một lần so sánh thường **được giả định O(1)**. Nếu khóa là chuỗi dài m ký tự, giả định đó cần được mở ra: lần tính hash chưa có sẵn có thể là **O(m)**.

### 2.3. Bất biến đúng đắn của hash và equality

Quy tắc quan trọng nhất:

\[
a = b \;\Longrightarrow\; h(a) = h(b).
\]

Nói theo Python: **nếu `a == b` thì bắt buộc `hash(a) == hash(b)`** với những đối tượng được phép dùng làm khóa băm.

Chiều ngược lại **không đúng**:

\[
h(a) = h(b) \;\not\Longrightarrow\; a = b.
\]

Hai khóa khác nhau có thể cùng hash. Bảng băm vẫn phải dùng so sánh khóa để lưu và tra chúng chính xác.

Ngoài ra, giá trị hash và ý nghĩa so sánh bằng nhau của **một khóa đã được lưu** cần ổn định trong suốt thời gian khóa nằm trong bảng. Nếu thay đổi thuộc tính tham gia hash/equality sau khi chèn, bảng có thể không tra được khóa đó nữa, kể cả khi vẫn giữ tham chiếu tới chính đối tượng ấy.

## 3. Vì sao băm chuỗi thường tốn O(m)?

### 3.1. Cần xét nội dung của chuỗi

Giả sử hai chuỗi giống nhau gần như hoàn toàn:

~~~text
key_1 = "course:DS-100:lesson:000000001"
key_2 = "course:DS-100:lesson:000000002"
                                  ^ khác ở cuối
~~~

Một hàm băm có nhiệm vụ phân biệt dữ liệu dựa trên nội dung thường phải **xử lý những đơn vị của chuỗi** để có giá trị phụ thuộc toàn bộ nội dung. Nếu chuỗi dài m đơn vị mã hóa hoặc m byte theo biểu diễn đang băm và chưa có giá trị băm lưu sẵn:

\[
T_{\text{hash-string}}(m)=O(m).
\]

Trong mô hình tính một hash từ đầu có đọc toàn bộ chuỗi, chi phí thường là **Θ(m)**. Không thể suy ra “hash của chuỗi dài luôn O(1)” chỉ vì kết quả hash cuối cùng gói trong một số nguyên có kích thước cố định.

**Đơn vị m cần được xác định rõ:** có thuật toán băm byte của UTF-8, có runtime băm biểu diễn Unicode nội bộ. Một chuỗi 100 ký tự nhìn thấy chưa chắc có 100 byte; chữ có dấu và emoji làm sự khác biệt rõ hơn.

### 3.2. Một mô hình băm chuỗi dễ quan sát

Hàm sau minh họa **ý tưởng đọc từng ký tự**, không dùng làm hash sản xuất và **không có yêu cầu an toàn bảo mật**:

~~~python
def toy_string_hash(text):
    modulus = 1_000_000_007
    h = 0

    for ch in text:
        h = (h * 131 + ord(ch)) % modulus

    return h


assert toy_string_hash("ABC") == toy_string_hash("ABC")
assert toy_string_hash("") == 0
~~~

Mỗi vòng lặp xử lý một ký tự, nên với chuỗi độ dài m, hàm này thực hiện m lượt: **O(m)** thời gian và O(1) bộ nhớ phụ theo mô hình số nguyên cố định.

Lưu ý:

- Không khẳng định rằng hai chuỗi khác nhau **luôn** cho hash khác nhau.
- Không dùng phép `h % modulus` của ví dụ để đoán quy tắc đặt phần tử của `dict` Python.
- Hàm tự xây rất dễ có va chạm có chủ đích hoặc phân bố yếu; đừng thay hash mặc định của runtime bằng hàm “đơn giản, nhìn được” nếu không có lý do kỹ thuật được kiểm chứng.
- Với Python, phép toán trên số nguyên có độ dài tùy ý nói chung không phải O(1) cho mọi kích thước, nhưng ở ví dụ này `h` bị chặn bởi modulus cố định, nên mô hình thao tác hằng số phù hợp.

### 3.3. Tra một chuỗi dài có thể chậm dù bảng gần rỗng

Giả sử hash map chứa đúng 10 khóa, nhưng mỗi khóa là một chuỗi dài một triệu ký tự. Nếu phải tính hash **từ đầu** cho một chuỗi tra cứu mới có độ dài ấy, riêng `T_hash` đã cần đọc nhiều dữ liệu. Việc bảng có rất ít phần tử chỉ giúp `T_probe` thường nhỏ; nó **không loại bỏ** chi phí đọc khóa.

Ngược lại, nếu khóa là mã định danh nguyên máy `id` với thao tác hash hằng số, chi phí tra cứu thường được xấp xỉ tốt hơn bởi mô hình O(1) kỳ vọng của hash map.

Bởi thế, độ phức tạp nên nêu kèm **đặc điểm khóa**:

- Khóa nguyên máy hoặc khóa cố định nhỏ: hash và so sánh thường O(1).
- Chuỗi mới dài m: hash thường O(m).
- Chuỗi rất dài, đã được **lưu hash** theo cơ chế runtime: lần tra sau có thể nhanh hơn.
- Khóa tổ hợp nhiều trường: chi phí phụ thuộc số trường và chi phí hash từng trường.

## 4. Cached hash: một chi tiết triển khai quan trọng

### 4.1. Python str và những tối ưu có điều kiện

Trong các phiên bản triển khai **CPython** thông dụng, đối tượng `str` lưu lại hash đã tính để lần gọi `hash(s)` tiếp theo trên **chính đối tượng chuỗi ấy** không phải quét lại toàn bộ nội dung. Đây là một tối ưu triển khai, **không phải lý do để phân tích mọi lần băm chuỗi ở mọi Python runtime thành O(1)**.

~~~python
course = "COMPUTER_SCIENCE_DATA_STRUCTURES"

first = hash(course)
second = hash(course)

assert first == second
~~~

Hai lời gọi trả cùng kết quả trong cùng một tiến trình khi đối tượng không đổi. Điều này **không chứng minh** tốc độ của từng lời gọi, cũng không bảo đảm giá trị số hash ổn định giữa hai tiến trình chạy riêng biệt.

Nếu hai biến cùng trỏ tới một đối tượng `str`, việc cached hash có thể được tận dụng. Nếu chương trình liên tục **tạo những đối tượng chuỗi mới từ dữ liệu ngoài**, các đối tượng ấy vẫn có thể phải tính hash riêng, dù nội dung giống nhau. Không nên dựa vào interning hay tối ưu vô hình để bảo đảm hiệu năng của ứng dụng.

### 4.2. Hash của tuple không được hiểu như hash cache của str

Một khóa tổ hợp bằng `tuple` có thể chứa các chuỗi đã từng được băm. Trong **CPython thông dụng**, phép `hash(tuple_key)` vẫn xử lý các phần tử của tuple cho mỗi lần gọi; bản thân tuple **không** có cùng cơ chế lưu hash sẵn như `str` mặc định.

~~~python
course_id = "DS-101"
locale = "vi"
key = (course_id, locale, 3)

assert hash(key) == hash(key)
~~~

Ví dụ chỉ khẳng định tính nhất quán giá trị, **không khẳng định chi phí** của hai lần gọi bằng nhau. Nếu các chuỗi thành phần đã được cache hash, việc lấy hash của từng chuỗi có thể nhanh hơn, nhưng tuple vẫn phải trộn hash của các phần tử. Khi số trường k tăng, **O(k)** công việc kết hợp vẫn đáng quan tâm.

### 4.3. Không lưu hash() làm mã định danh lâu dài

Trong Python, hash của `str` và `bytes` thường được **randomize theo tiến trình** để giảm khả năng tấn công gây va chạm có chủ đích. Kết quả `hash("DS-101")` **không nên được lưu ra database**, gửi cho hệ thống khác hoặc dùng làm định danh ổn định qua các lần chạy.

Nếu cần mã nhận dạng **ổn định** của dữ liệu, có thể dùng:

- ID nghiệp vụ được cấp và quản lý rõ ràng.
- Một dạng serialization chuẩn hóa, rồi hàm băm ổn định với thuật toán/định dạng/version được chỉ định.
- Hàm băm mật mã như SHA-256 khi cần tính chất chống va chạm mạnh cho nhận dạng nội dung hay đối chiếu dữ liệu.

Cả SHA-256 lẫn những hàm băm xử lý nội dung đầy đủ đều cần đọc đầu vào: **O(m) theo độ dài thông điệp**. Việc chọn hàm băm mật mã không tự làm tra cứu trên khóa dài trở thành O(1). Hash ổn định cũng **không đồng nghĩa** khóa chắc chắn duy nhất: ứng dụng phải có chính sách kiểm chứng và xử lý trùng phù hợp.

## 5. Va chạm: cùng hash không có nghĩa cùng khóa

### 5.1. Bảng vẫn phân biệt được các khóa khác nhau

Giả sử `hash("An")` và `hash("Chi")` tình cờ trùng nhau; điều đó **được phép**. Vì bảng băm phải kiểm tra quan hệ bằng nhau của khóa, hai mục vẫn có thể tồn tại độc lập.

Ví dụ tạo khóa va chạm có chủ đích để quan sát cơ chế đúng đắn:

~~~python
class CollidingKey:
    def __init__(self, label):
        self.label = label

    def __hash__(self):
        return 7  # Tất cả đối tượng loại này cố ý có cùng hash.

    def __eq__(self, other):
        return (
            isinstance(other, CollidingKey)
            and self.label == other.label
        )


table = {
    CollidingKey("A"): 10,
    CollidingKey("B"): 20,
    CollidingKey("C"): 30,
}

assert len(table) == 3
assert table[CollidingKey("B")] == 20
assert CollidingKey("D") not in table
~~~

Bảng vẫn đúng vì `A`, `B`, `C` **không bằng nhau** theo `__eq__`. Nhưng mọi khóa đều có hash 7, nên số ứng viên phải so sánh có thể tăng theo số phần tử.

### 5.2. Độ phức tạp khi phân bố kém

Gọi N là số khóa đã lưu:

- Với hàm hash phân bố tốt, hệ số tải được kiểm soát và chi phí hash/equality đơn giản, tra cứu thường **O(1) kỳ vọng**.
- Với tất cả khóa va chạm, tìm hoặc chèn có thể phải so sánh **O(N)** khóa trong trường hợp xấu nhất, tùy cơ chế xử lý va chạm.
- Nếu mỗi lần so sánh khóa tốn O(m) (chẳng hạn so sánh hai chuỗi rất giống nhau và dài m), chi phí va chạm có thể tới **O(Nm)** cộng công tính hash.

Một cách viết hữu ích là:

\[
T_{\text{lookup}}=O(C_h + P\cdot C_e),
\]

trong đó `C_h` là chi phí tính hash, `P` là số ứng viên cần xem và `C_e` là cận chi phí so sánh một ứng viên. Đây là cách ước lượng trong mô hình đơn giản; bộ nhớ, cấp phát hoặc phép dò của từng triển khai có thể bổ sung chi phí riêng.

**Không đồng nhất va chạm với lỗi đúng đắn**: va chạm là bình thường và cần có cơ chế xử lý. Vấn đề là **độ phân bố và số lần so sánh**, đặc biệt với đầu vào do người khác kiểm soát.

## 6. Equality của chuỗi cũng có thể tốn thời gian

Hai chuỗi bằng nhau khi nội dung tương ứng bằng nhau theo quy tắc của kiểu chuỗi; để so sánh hai đối tượng dài và khác nhau gần cuối, chương trình có thể phải xem nhiều đơn vị:

~~~text
"aaaaaaaa...aaaaX"
"aaaaaaaa...aaaaY"
                 ^ khác ở cuối
~~~

Trong mô hình so sánh nội dung phẳng có m đơn vị, **so sánh trường hợp xấu nhất O(m)**. Nhiều triển khai có các đường tối ưu để trả lời nhanh khi hai tham chiếu trỏ cùng đối tượng, khi độ dài khác nhau hoặc khi hash đã chứng minh khác nhau. Vì vậy **không phải mọi phép `==` trên chuỗi đều thực hiện m phép so sánh**.

Nhưng khi nhiều khóa cùng hash và gần giống nhau, chi phí `T_equality` có thể đáng kể. Điều này lý giải vì sao:

- **Hash tốt** không chỉ giảm số ô cần dò mà còn giảm số phép so sánh khóa đắt đỏ.
- Một hash bằng nhau **không được phép** thay thế bước kiểm tra bằng nhau.
- Nghiên cứu hiệu năng hash map với chuỗi dài cần xét đồng thời **chi phí hash, phân bố hash và chi phí equality**.

## 7. Khóa tổ hợp: một khóa gồm nhiều trường

### 7.1. Bài toán thực tế

Một nền tảng học tập có thể xác định một bài theo:

- `course_id`: mã khóa học.
- `locale`: ngôn ngữ, như `"vi"` hay `"en"`.
- `revision`: số phiên bản nội dung.

Mỗi trường đơn lẻ **không nhất thiết xác định duy nhất** bài. Nhưng bộ ba của chúng có thể tạo thành khóa logic:

~~~text
("DS-101", "vi", 3) -> nội dung tiếng Việt, bản sửa 3
("DS-101", "en", 3) -> nội dung tiếng Anh, bản sửa 3
("DS-101", "vi", 4) -> nội dung tiếng Việt, bản sửa 4
~~~

Trong Python, có thể dùng tuple:

~~~python
lessons = {}

key_vi_v3 = ("DS-101", "vi", 3)
key_en_v3 = ("DS-101", "en", 3)
key_vi_v4 = ("DS-101", "vi", 4)

lessons[key_vi_v3] = "Cấu trúc dữ liệu — bản 3"
lessons[key_en_v3] = "Data Structures — revision 3"
lessons[key_vi_v4] = "Cấu trúc dữ liệu — bản 4"

assert lessons[("DS-101", "vi", 3)] == "Cấu trúc dữ liệu — bản 3"
assert len(lessons) == 3
~~~

**Thứ tự trường và ý nghĩa kiểu dữ liệu** phải được định nghĩa nhất quán giữa nơi chèn và nơi tra. `("DS-101","vi",3)` khác `("vi","DS-101",3)` theo equality của tuple.

### 7.2. Vì sao không ghép chuỗi tùy tiện?

Một cài đặt dễ mắc lỗi:

~~~python
def bad_key(left, right):
    return left + right


assert bad_key("ab", "c") == bad_key("a", "bc") == "abc"
~~~

Hai bộ trường khác nhau bị **biến thành cùng một chuỗi khóa**. Đây là **lỗi mã hóa khóa trước khi hash**, không phải “va chạm hash” theo nghĩa hai khóa khác nhau tình cờ có cùng hash. Một khi đã ghép thành cùng chuỗi, bảng **không thể phân biệt** hai bộ ban đầu.

Ngay cả với dấu phân cách, nếu dữ liệu tự chứa dấu phân cách vẫn có thể nhập nhằng:

~~~python
def with_separator(left, right):
    return left + ":" + right


assert with_separator("a:", "b") == with_separator("a", ":b")
~~~

Cách an toàn và dễ đọc trong Python là dùng tuple của từng thành phần:

~~~python
assert ("ab", "c") != ("a", "bc")
assert ("a:", "b") != ("a", ":b")
~~~

Nếu **bắt buộc** phải serialize khóa thành chuỗi/byte để trao đổi với hệ thống khác, cần quy tắc mã hóa **không nhập nhằng**: ví dụ độ dài từng trường, mã hóa có escape hợp lệ, phân tách chuẩn hóa hoặc định dạng có cấu trúc và tag kiểu. Không chỉ chọn một ký tự phân cách rồi hy vọng đầu vào không bao giờ chứa nó.

### 7.3. Khóa tổ hợp cần bất biến và nhất quán schema

Nếu hệ thống dùng bộ ba `(course_id, locale, revision)`, một nơi viết revision dưới dạng `"3"` (chuỗi), nơi khác viết `3` (số nguyên) thì hai tuple **không bằng nhau**:

~~~python
assert ("DS-101", "vi", "3") != ("DS-101", "vi", 3)
~~~

Vì vậy cần thống nhất:

- Đúng **thứ tự** các trường.
- Đúng **kiểu** dữ liệu (mã chuỗi, số phiên bản, thời điểm...).
- Quy tắc chuẩn hóa chữ hoa/thường, Unicode và khoảng trắng.
- Phạm vi định danh: khóa có cần thêm tenant ID, loại đối tượng, namespace hay không?
- Có phân biệt `None` (không có giá trị) với chuỗi rỗng hay giá trị mặc định không?

Hàm hash không thể sửa một **schema khóa không nhất quán**. Hai khóa logic đáng lẽ giống nhau nhưng được tạo khác nhau sẽ trở thành hai mục độc lập.

## 8. Tính hash của tuple có chi phí gì?

### 8.1. Tổng chi phí các thành phần

Giả sử tuple có k thành phần:

\[
K=(x_1,x_2,\ldots,x_k).
\]

Một mô hình chi phí thông thường khi băm tuple:

\[
T_{\text{hash-tuple}}=O\left(k+\sum_{i=1}^{k} C_{\text{hash}}(x_i)\right),
\]

với `C_hash(x_i)` là chi phí lấy/tính hash của thành phần thứ i.

Diễn giải:

- Thuật toán phải kết hợp hash của **k thành phần**: ít nhất O(k) công việc trong cách thực hiện trực tiếp.
- Nếu thành phần là số nguyên máy nhỏ, chi phí hash của nó thường O(1).
- Nếu thành phần là chuỗi mới dài `m_i`, tính hash từ đầu có thể O(`m_i`).
- Nếu hash của chuỗi đã được cache theo triển khai, phần chi phí của chuỗi có thể giảm, nhưng vẫn còn công việc kết hợp k thành phần.
- Nếu thành phần là **tuple lồng nhau**, chi phí băm có thể tiếp tục lan xuống các thành phần của cấu trúc.

Ví dụ bộ ba `("DS-101", "vi", 3)` có k=3, nên trong đa số ứng dụng kích thước nhỏ và cố định, chi phí rất hợp lý. Nhưng một tuple chứa **hàng chục nghìn thành phần** không tự có hash O(1).

### 8.2. Chi phí tạo tuple và hash là hai việc khác nhau

~~~python
course_id = "DS-101"
locale = "vi"
revision = 3

key = (course_id, locale, revision)
value = lessons.get(key)
~~~

Có ít nhất hai nhóm công việc:

1. **Tạo khóa** từ các thành phần, ví dụ tạo tuple k phần tử: O(k) theo mô hình chung.
2. **Tính hash và tra bảng** trên khóa đó: phụ thuộc O(k) và hash của từng thành phần, rồi chi phí dò và equality.

Với k=3 cố định, cả hai thường được gộp thành O(1) theo số mục trong bảng. Nhưng nếu k tăng cùng kích thước đầu vào, không thể loại bỏ k khỏi phân tích.

Cũng cần phân biệt tuple trỏ tới **chuỗi đã có** với việc **tạo chuỗi mới** cho từng thành phần. Nếu phải parse file JSON, chuẩn hóa chuỗi hay giải mã dữ liệu để tạo khóa, những chi phí ấy nằm ngoài phép tra của `dict` nhưng vẫn nằm trong tổng chi phí ứng dụng.

### 8.3. Khóa lồng nhau và chi phí equality

~~~python
key_a = (("DS-101", "vi"), (1, 2, 3))
key_b = (("DS-101", "vi"), (1, 2, 3))

assert key_a == key_b
assert hash(key_a) == hash(key_b)
~~~

Hash các tuple lồng nhau cần xử lý các thành phần tham gia, không đơn giản bằng một hash duy nhất chỉ vì biểu thức có một tên biến `key_a`. Phép equality có thể so sánh các thành phần theo thứ tự và đi sâu vào các cấu trúc lồng nhau cho tới khi tìm được khác biệt; chi phí xấu nhất phụ thuộc tổng kích thước của những phần cần so sánh.

## 9. Hashable: điều kiện để dùng được làm khóa

### 9.1. Immutable ở vỏ ngoài chưa đủ

Python `dict` và `set` yêu cầu khóa/phần tử **hashable**. Một tuple là bất biến về số lượng/vị trí thành phần nhưng **không hashable** nếu chứa thành phần không hashable, chẳng hạn `list`:

~~~python
good_key = ("DS-101", "vi", 3)
assert isinstance(hash(good_key), int)

bad_key = ("DS-101", ["vi", "en"])

try:
    hash(bad_key)
except TypeError:
    pass
else:
    raise AssertionError("Tuple chứa list không được hashable")
~~~

Nói “tuple luôn dùng làm khóa được” là sai. Cần kiểm tra **từng thành phần**.

### 9.2. Vì sao list/dict/set mutable thường không hashable?

List, dictionary và set thông thường có thể thay đổi nội dung. Nếu một object được dùng làm khóa rồi thay đổi theo cách làm hash/equality đổi, vị trí lưu trong bảng có thể không còn phù hợp.

~~~python
# Không hợp lệ:
# lookup = {[1, 2]: "giá trị"}  # TypeError: unhashable type: 'list'

lookup = {
    (1, 2): "giá trị",         # Tuple của các int: hợp lệ.
}

assert lookup[(1, 2)] == "giá trị"
~~~

Để biểu diễn một tập các ID trong một khóa, Python có `frozenset` (tập bất biến, hashable nếu mọi phần tử hashable):

~~~python
access = {
    frozenset({"read", "write"}): "editor",
    frozenset({"read"}): "viewer",
}

assert access[frozenset({"write", "read"})] == "editor"
~~~

Ở đây **thứ tự không quan trọng** vì dùng set/frozenset; khác với tuple, nơi `("read","write")` khác `("write","read")`. Phải chọn biểu diễn phù hợp **ngữ nghĩa khóa**, không chỉ vì kiểu đó hashable.

### 9.3. Bất biến hash/equality quan trọng hơn hình thức cú pháp

Có những đối tượng **mutable** nhưng vẫn hashable theo *danh tính* và có hash ổn định; cũng có object trông như bất biến nhưng chứa tham chiếu tới dữ liệu mutable. Quy tắc cần bảo vệ là **mọi thuộc tính ảnh hưởng tới equality và hash của khóa không bị thay đổi** khi khóa ở trong map.

Ví dụ thiết kế sai:

~~~python
class MutableKey:
    def __init__(self, code):
        self.code = code

    def __hash__(self):
        return hash(self.code)

    def __eq__(self, other):
        return (
            isinstance(other, MutableKey)
            and self.code == other.code
        )


key = MutableKey("DS-101")
table = {key: "bài học"}

# NGUY HIỂM: thay đổi thuộc tính tham gia __hash__/__eq__.
key.code = "DS-102"

# Không có bảo đảm rằng table[key] hay tìm bằng một khóa tương đương
# vẫn hoạt động đúng sau vi phạm này. Đừng làm vậy trong ứng dụng.
~~~

Với một hash đã thay đổi, khóa có thể bị đặt ở vùng dò tương ứng với hash cũ, khiến tìm bằng hash mới không gặp nó. Không nên thử khắc phục bằng cách “gọi hash lại”; phải **không thay đổi khóa**, hoặc xóa mục cũ và thêm mục mới một cách an toàn khi trạng thái cũ còn nguyên.

## 10. Khóa tổ hợp có tên trường bằng dataclass

Tuple ngắn gọn nhưng có thể gây nhầm thứ tự khi nhiều thành phần cùng kiểu. Một **dataclass bất biến** giúp biểu diễn khóa có tên trường rõ ràng:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LessonKey:
    course_id: str
    locale: str
    revision: int


cache = {}

key = LessonKey(
    course_id="DS-101",
    locale="vi",
    revision=3,
)
cache[key] = "Nội dung bài học"

same_key = LessonKey("DS-101", "vi", 3)

assert same_key == key
assert hash(same_key) == hash(key)
assert cache[same_key] == "Nội dung bài học"
~~~

Với các trường hashable, `@dataclass(frozen=True)` mặc định hỗ trợ equality/hash dựa trên trường khi không tùy biến bất thường. Đây là cách làm rõ schema khóa. Nó **không** chứng minh một lời gọi hash của object luôn O(1): việc băm vẫn phải xét các trường.

### 10.1. frozen không có nghĩa bất biến sâu

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class BadLessonKey:
    course_id: str
    tags: list[str]


bad = BadLessonKey("DS-101", ["intro"])

try:
    hash(bad)
except TypeError:
    pass
else:
    raise AssertionError("List trong khóa không hashable")
~~~

`frozen=True` ngăn **gán lại trực tiếp các trường** theo cơ chế dataclass, nhưng không biến `list` lồng trong trường thành bất biến. Nếu cần dùng một dãy nhãn cố định trong khóa, có thể chọn tuple:

~~~python
@dataclass(frozen=True, slots=True)
class TaggedKey:
    course_id: str
    tags: tuple[str, ...]


tagged = TaggedKey("DS-101", ("intro", "core"))
assert isinstance(hash(tagged), int)
~~~

Với một tập nhãn **không quan tâm thứ tự**, `frozenset[str]` có thể phù hợp hơn tuple. Nhưng dùng `frozenset` cũng đồng nghĩa **loại trùng nhãn** theo ngữ nghĩa set.

### 10.2. Cảnh giác khi tự viết __eq__ và __hash__

Nếu hai khóa được coi là bằng nhau theo một quy tắc chuẩn hóa, `__hash__` cũng phải dùng **cùng quy tắc**. Ví dụ, nếu `__eq__` bỏ qua chữ hoa/thường mà `__hash__` băm chuỗi gốc phân biệt hoa/thường, hai đối tượng bằng nhau có thể cho hash khác nhau, vi phạm hợp đồng.

Thực hành đơn giản hơn là **chuẩn hóa dữ liệu trước khi tạo khóa**, để cả equality và hash của tuple/dataclass tự hoạt động nhất quán.

## 11. Unicode, chữ hoa/thường và chuẩn hóa khóa chuỗi

### 11.1. Hai chuỗi nhìn giống nhau có thể không bằng nhau

Unicode cho phép một số ký tự được biểu diễn bằng **code point dựng sẵn** hoặc bằng **chữ cái và dấu kết hợp**:

~~~python
composed = "\u00e9"       # é: một code point.
decomposed = "e\u0301"   # e + dấu sắc kết hợp.

assert composed != decomposed
~~~

Hai chuỗi có thể hiển thị rất giống nhau nhưng `==` mặc định của Python so sánh chuỗi code point nên trả `False`. Điều này **không phải lỗi hash**. Dictionary chỉ tuân theo quan hệ bằng nhau đã được quy định; nếu ứng dụng muốn hai chuỗi được coi là cùng một khóa, phải **chuẩn hóa có chủ đích**.

### 11.2. Chuẩn hóa NFC

~~~python
import unicodedata


def canonical_text(text):
    return unicodedata.normalize("NFC", text)


a = canonical_text("\u00e9")
b = canonical_text("e\u0301")

assert a == b
assert hash(a) == hash(b)

lookup = {a: "ký tự e có dấu sắc"}
assert lookup[b] == "ký tự e có dấu sắc"
~~~

Với hệ thống lưu mã ID do con người nhập, cần quyết định có chuẩn hóa Unicode hay không. Nếu ID vốn là **mã byte chính xác**, việc tự động thay đổi hoặc casefold có thể làm hai mã khác nhau bị gộp sai. Quy tắc chuẩn hóa là **quy tắc nghiệp vụ**, không phải mẹo tối ưu hash.

### 11.3. Casefold cho khóa không phân biệt hoa/thường

~~~python
def canonical_casefold(text):
    return unicodedata.normalize(
        "NFC",
        unicodedata.normalize("NFC", text).casefold(),
    )


assert canonical_casefold("Straße") == canonical_casefold("STRASSE")

titles = {
    canonical_casefold("Data Structures"): "course-1",
}

assert titles[canonical_casefold("data structures")] == "course-1"
~~~

`casefold()` phục vụ so sánh chuỗi Unicode không phân biệt hoa/thường mạnh hơn nhiều trường hợp `lower()`. Tuy nhiên, chuẩn hóa và casefold **không** giải quyết mọi quy tắc ngôn ngữ tự nhiên, dấu cách, ký tự giống hình dạng, ID phụ thuộc locale hoặc các yêu cầu chống giả mạo. Những hệ thống có người dùng hoặc an ninh cần xác định chính xác chính sách ID hợp lệ.

### 11.4. Chi phí chuẩn hóa cũng là chi phí tạo khóa

Nếu một truy vấn thực hiện:

~~~python
key = (
    canonical_casefold(raw_course_id),
    canonical_casefold(raw_locale),
)
value = mapping.get(key)
~~~

thì tổng chi phí gồm **duyệt và tạo chuỗi chuẩn hóa**, **tạo tuple**, **băm tuple/các thành phần** và **tra map**. Phép chuẩn hóa chuỗi có thể có chi phí tỷ lệ với độ dài đầu vào và đầu ra; kể cả map chỉ có vài mục, không được gộp toàn bộ quy trình thành O(1).

Nếu những ID chuẩn hóa được dùng lặp nhiều lần, có thể chuẩn hóa **một lần ở ranh giới nhập liệu** rồi tái sử dụng biểu diễn đã được kiểm chứng. Nhưng cache kết quả chuẩn hóa cũng dùng thêm bộ nhớ và cần chính sách hết hạn nếu số ID tăng không giới hạn.

## 12. Hash không bảo đảm tính duy nhất hoặc tính mật mã

### 12.1. Va chạm là tất yếu nếu miền dữ liệu lớn

Tập chuỗi có thể vô hạn về mặt lý thuyết, trong khi một hàm hash trả kết quả trong một tập giá trị hữu hạn (ví dụ kích thước từ máy). Theo nguyên lý pigeonhole, **phải có hai đầu vào khác nhau cùng hash** nếu số đầu vào lớn hơn số hash khả dĩ.

Do đó:

- Không dùng `hash(x) == hash(y)` như bằng chứng `x == y`.
- Không coi giá trị hash là **ID duy nhất tuyệt đối** của bản ghi.
- Bảng băm duy trì tính đúng bằng việc kết hợp hash với **equality**, hoặc cơ chế lưu khóa tương đương.

### 12.2. Hash bảng băm và hash mật mã có mục tiêu khác nhau

| Khái niệm | Hash dùng cho dict/set | Hash mật mã như SHA-256 |
| --- | --- | --- |
| Mục tiêu chính | Phân bố khóa để tra cứu hiệu quả | Tạo digest với tính chất chống va chạm/tiền ảnh mạnh theo thiết kế |
| Dùng để phân biệt hai khóa trong bảng? | Có, nhưng phải kiểm tra equality khi cần | Digest bằng nhau cũng không phải chứng minh toán học duy nhất tuyệt đối |
| Ổn định qua tiến trình? | Không nên dựa vào `hash()` Python cho chuỗi | Thuật toán và dữ liệu đầu vào xác định thì digest ổn định |
| Chi phí trên dữ liệu dài m | Thường O(m) nếu tính từ đầu | O(m) để đọc/xử lý toàn bộ thông điệp |
| Thích hợp làm định danh lưu lâu dài? | Không dùng giá trị `hash()` làm ID | Có thể dùng trong thiết kế định danh nội dung, kèm quy tắc đối chiếu và quản lý rủi ro |

Ví dụ tạo digest ổn định từ UTF-8:

~~~python
import hashlib


def content_digest(text):
    data = text.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


assert content_digest("abc") == content_digest("abc")
assert content_digest("abc") != content_digest("abd")
~~~

Ví dụ chứng minh hai đầu vào cụ thể cho digest khác nhau, **không** tuyên bố mọi chuỗi khác nhau đều có SHA-256 khác nhau. Nếu tính định danh từ nhiều trường, cần serialize **không nhập nhằng** và có quy ước Unicode/encoding/version trước khi hash; nếu không, lỗi ghép khóa vẫn tồn tại dù chọn hàm mật mã mạnh.

### 12.3. Hash collision DoS và đầu vào không tin cậy

Khi người dùng có thể điều khiển số lượng khóa và nội dung khóa, một hàm băm yếu dễ bị tạo nhiều va chạm, khiến các thao tác chậm đáng kể. Nhiều runtime dùng randomization hoặc kỹ thuật chống va chạm như một phần bảo vệ, nhưng không nên coi chúng là bằng chứng hệ thống miễn nhiễm mọi kiểu tấn công.

Ngoài hash, ứng dụng vẫn cần giới hạn **độ dài khóa**, **số lượng khóa**, **kích thước dữ liệu** và tài nguyên xử lý. Một chuỗi rất dài có thể gây tốn CPU để parse/normalize/hash dù bảng không bị va chạm.

## 13. Độ phức tạp đầy đủ: n, m, k và L

Để tránh nhầm hai đại lượng cùng ký hiệu n, dùng:

- `N`: số mục đang lưu trong bảng băm.
- `m`: độ dài một chuỗi khóa đang được xử lý (theo đơn vị của hàm băm).
- `k`: số trường của khóa tổ hợp.
- `L`: tổng kích thước dữ liệu thành phần cần hash từ đầu; ví dụ tổng độ dài các chuỗi trong khóa.
- `C_eq`: chi phí kiểm tra bằng nhau của một khóa ứng viên.

### 13.1. Bảng chi phí tham khảo

| Tình huống | Chi phí hash/tạo khóa | Tra trong bảng sau hash | Tổng thời gian cần nhớ |
| --- | --- | --- | --- |
| Tra bằng số nguyên máy nhỏ, hash/eq O(1) | O(1) | O(1) kỳ vọng | **O(1) kỳ vọng** |
| Tra bằng chuỗi **mới**, dài m | O(m) để băm từ đầu | O(1) kỳ vọng lần dò, giả định va chạm ít và equality rẻ | **O(m)** kỳ vọng trong mô hình chưa có hash cache |
| Tra lại cùng đối tượng str đã cached hash | Có thể O(1) lấy hash theo triển khai | O(1) kỳ vọng, equality tùy đối tượng so sánh | **Có thể gần O(1)** với các điều kiện thuận lợi, không phải bảo đảm chung |
| Hash một tuple k số nguyên nhỏ | O(k) | O(1) kỳ vọng lần dò | **O(k)** kỳ vọng |
| Hash tuple k trường, tổng độ dài chuỗi cần hash L | O(k+L) theo mô hình | O(1) kỳ vọng lần dò | **O(k+L)** kỳ vọng |
| Tra khi tất cả N khóa va chạm | Phụ thuộc loại khóa | Có thể phải so sánh O(N) ứng viên | **O(C_hash + N·C_eq)** trường hợp xấu nhất |
| Duyệt toàn bộ map | Không cần hash lại cho từng mục khi chỉ duyệt | O(N) | **O(N)** |
| Tạo snapshot khóa của map | Không cần tra từng khóa bằng input mới | O(N) duyệt/copy | **O(N)** thời gian và bộ nhớ thêm |
| Xây bảng từ N khóa mới dài m | Có thể O(Nm) riêng phần hash | O(N) kỳ vọng công việc bảng, cùng resize/rehash khấu hao | **O(Nm)** theo mô hình này nếu m thống nhất |

Những cận ở trên mang tính **mô hình**, không phải cam kết cho mọi kiểu khóa, mọi hash algorithm và mọi runtime. Chẳng hạn một số hash của `int` Python rất lớn cũng phụ thuộc số từ máy của số nguyên, không hoàn toàn O(1) theo số bit đầu vào.

### 13.2. Kỳ vọng, khấu hao và xấu nhất là các khái niệm khác

- **Kỳ vọng O(1)**: thường dựa trên phân bố hash, cơ chế xử lý va chạm và hệ số tải hợp lý.
- **Khấu hao O(1)**: trên một **chuỗi thao tác**, vài lần mở rộng bảng có thể O(N), nhưng tổng chi phí cấp phát lại được trải lên nhiều lần chèn.
- **Xấu nhất O(N)**: một thao tác có thể đụng nhiều khóa va chạm; đối với khóa phức tạp còn nhân với chi phí equality.

Tổng thời gian thực của một thao tác có thể bao gồm **cả khấu hao resize, hash từ đầu, dò ô và so sánh giá trị dài**. Không được đánh đồng ba dạng giới hạn chỉ vì cuối cùng đều thường được viết tắt là “hash map nhanh”.

## 14. So sánh với phương án không dùng bảng băm

### 14.1. Duyệt mảng tuyến tính

Nếu lưu `N` cặp `(key,value)` trong mảng chưa có chỉ mục, tra một khóa có thể phải so sánh đến N khóa:

\[
T_{\text{linear-search}}=O(N\cdot C_{eq})
\]

ở trường hợp xấu nhất. Nhưng mảng có tính cục bộ tốt, ít overhead metadata và có thể phù hợp khi N rất nhỏ hoặc khi dữ liệu chủ yếu được duyệt toàn bộ.

### 14.2. Cây tìm kiếm cân bằng

Nếu lưu khóa theo thứ tự trong một **balanced search tree**, tra/chèn/xóa thường **O(log N) lần so sánh khóa**. Tổng thời gian là O(log N · chi phí so sánh) nếu có thể chặn chi phí một lần so sánh. Cây phù hợp khi cần **truy vấn khoảng**, **thứ tự khóa** hoặc lấy phần tử nhỏ nhất/lớn nhất theo khóa.

Bảng băm thường ưu thế với **tra chính xác theo khóa** khi phân bố băm tốt, nhưng không tự hỗ trợ truy vấn “mọi khóa trong đoạn `[a,b]`” theo thứ tự.

### 14.3. Chỉ mục phụ theo trường của khóa tổ hợp

Giả sử khóa tổ hợp `(course_id, locale, revision)` nhưng ứng dụng thường truy vấn **tất cả ngôn ngữ của một khóa học**, tức chỉ biết `course_id`. Một dictionary khóa theo bộ ba không tự trả kết quả của cả nhóm trong O(1), vì có thể phải xem nhiều khóa.

Có thể xây chỉ mục phụ:

~~~python
records = {
    ("DS-101", "vi", 3): "Bản VI v3",
    ("DS-101", "en", 3): "Bản EN v3",
    ("DS-102", "vi", 1): "Bản VI v1",
}

by_course = {}

for (course_id, locale, revision), title in records.items():
    by_course.setdefault(course_id, []).append(
        (locale, revision, title)
    )

assert len(by_course["DS-101"]) == 2
~~~

Đổi lại, nếu `records` thay đổi thì `by_course` cũng cần được cập nhật theo. Tránh nhầm **tìm đúng một khóa tổ hợp** với **truy vấn theo một phần của khóa**; hai yêu cầu có thể cần hai cấu trúc.

## 15. Ba tình huống áp dụng thực tế

### 15.1. Cache nội dung theo nhiều chiều

Một cache lưu nội dung bài theo `course_id`, `locale`, `revision`:

~~~python
cache = {}


def get_cached(course_id, locale, revision):
    key = (course_id, locale, revision)
    return cache.get(key)


cache[("DS-101", "vi", 3)] = "Nội dung bài VI"
cache[("DS-101", "en", 3)] = "English lesson"

assert get_cached("DS-101", "vi", 3) == "Nội dung bài VI"
assert get_cached("DS-101", "vi", 4) is None
~~~

Ưu điểm:

- Schema khóa rõ ràng, không ghép chuỗi gây nhập nhằng.
- Nếu số trường cố định và các giá trị nhỏ, thao tác hash/lookup thường rẻ.
- Không cần tạo nhiều dictionary lồng nhau khi truy vấn luôn dùng đủ ba trường.

Lưu ý `None` ở ví dụ tượng trưng cho cache miss **chỉ nếu giá trị `None` không phải dữ liệu cache hợp lệ**. Nếu `None` cũng là giá trị hợp lệ, cần sentinel riêng hoặc kiểm tra `key in cache` để phân biệt.

### 15.2. Đếm tần suất theo cặp thuộc tính

Mỗi bản ghi có `(course_id, locale)`. Ta muốn đếm bao nhiêu sự kiện thuộc từng cặp:

~~~python
from collections import Counter


events = [
    ("DS-101", "vi"),
    ("DS-101", "en"),
    ("DS-101", "vi"),
    ("DS-102", "vi"),
]

counts = Counter(events)

assert counts[("DS-101", "vi")] == 2
assert counts[("DS-101", "en")] == 1
assert counts[("DS-102", "vi")] == 1
~~~

Tuple là khóa trực tiếp và các phần tử `str` đều hashable. Nếu đầu vào có cả `"VI"` và `"vi"` nhưng nghiệp vụ coi giống nhau, nên chuẩn hóa **trước** khi đưa vào Counter; không mong bảng băm tự hiểu quy tắc đó.

### 15.3. Trạng thái thuật toán theo tọa độ

Khi duyệt lưới hoặc đồ thị trạng thái, một vị trí `(row, col)` thường là khóa tổ hợp nhỏ:

~~~python
visited = set()

start = (2, 3)
visited.add(start)

assert (2, 3) in visited
assert (3, 2) not in visited
~~~

Băm hai số nguyên máy nhỏ có chi phí O(1) theo mô hình kích thước cố định. Trong các bài BFS/DFS, set các tuple tọa độ hỗ trợ kiểm tra đã thăm nhanh về kỳ vọng, trong khi queue/stack điều phối **thứ tự duyệt**, còn bảng băm giải quyết **kiểm tra trạng thái đã gặp**. Đây là ví dụ kết hợp cấu trúc dữ liệu theo vai trò riêng thay vì dùng một cấu trúc cho mọi thao tác.

## 16. Những lỗi tư duy phổ biến

**Lỗi 1 — “Bảng băm luôn O(1) cho mọi khóa.”** O(1) kỳ vọng thường giả định hash/equality rẻ; chuỗi mới dài m có thể tốn O(m) riêng phần hash.

**Lỗi 2 — “Vì hash trả về số nguyên nên tính hash cũng O(1).”** Kích thước **kết quả** không quyết định lượng dữ liệu cần đọc từ **đầu vào**.

**Lỗi 3 — “Mỗi lần hash(str) Python đều phải quét toàn bộ chuỗi.”** CPython thông dụng có thể cache hash theo đối tượng str; việc tính từ đầu và lấy kết quả đã cache là hai tình huống khác nhau.

**Lỗi 4 — “Hash cache của str làm tuple lớn cũng O(1).”** Hash của tuple vẫn phải xử lý các trường; k trường thường cần O(k) công việc kết hợp.

**Lỗi 5 — “Hai khóa khác nhau phải có hash khác nhau.”** Va chạm là bình thường và không phá tính đúng nếu equality được xử lý chính xác.

**Lỗi 6 — “Hash bằng nhau đồng nghĩa khóa bằng nhau.”** Không. Hash là bộ lọc/định vị; **equality** mới phân biệt khóa có hash trùng.

**Lỗi 7 — “Chỉ cần mọi object có __hash__ là được làm khóa dù thay đổi tùy ý.”** Thay đổi thuộc tính tham gia hash/equality làm vi phạm bất biến của bảng.

**Lỗi 8 — “Tuple luôn hashable vì tuple bất biến.”** Tuple chứa list/dict/set thông thường không hashable.

**Lỗi 9 — “Dataclass frozen làm mọi giá trị lồng nhau bất biến.”** `frozen=True` không đóng băng list hoặc dict nằm trong trường.

**Lỗi 10 — “Ghép khóa bằng một dấu ':' là đủ an toàn.”** Nếu dữ liệu chứa dấu phân cách, hai bộ trường khác nhau có thể sinh cùng chuỗi; cần tuple hoặc serialization không nhập nhằng.

**Lỗi 11 — “Unicode nhìn giống nhau thì Python tự coi là cùng khóa.”** Các cách biểu diễn Unicode có thể khác; cần chuẩn hóa theo quy tắc nghiệp vụ.

**Lỗi 12 — “hash() Python dùng làm ID lưu database được.”** Hash chuỗi có thể randomize theo tiến trình, không được dùng làm định danh bền vững.

**Lỗi 13 — “Hash mật mã không có va chạm và tính tức thời.”** Không có bảo đảm va chạm không thể xảy ra về mặt toán học với đầu ra hữu hạn; hash mật mã vẫn tốn thời gian tuyến tính theo kích thước dữ liệu.

**Lỗi 14 — “Chỉ biết một trường của khóa tuple vẫn tra được trong O(1).”** Truy vấn một phần của khóa không đồng nghĩa tra chính xác toàn bộ khóa; có thể cần chỉ mục phụ.

## 17. Bài tập vận dụng có gợi ý lời giải

### Bài 1. Chi phí hash một khóa dài

Một bảng có N = 20 mục. Mỗi truy vấn tạo mới một chuỗi độ dài m = 100.000 đơn vị rồi dùng nó làm khóa tra. Vì sao không nên kết luận toàn bộ truy vấn mất O(1) chỉ từ N nhỏ?

**Đáp án:** Tính hash của chuỗi mới có thể phải duyệt m đơn vị, O(m), dù phần dò bảng thường O(1) kỳ vọng. Tổng công việc gồm tạo khóa, hash, dò và so sánh khi cần.

### Bài 2. Hash/equality bất biến

Giả sử một lớp khóa so sánh hai đối tượng bằng `code.lower()` nhưng `__hash__` lại dùng `hash(code)` không chuẩn hóa. Hợp đồng nào có thể bị vi phạm?

**Đáp án:** Hai đối tượng `"ABC"` và `"abc"` có thể `==` theo lớp nhưng hash không bằng nhau, vi phạm quy tắc `a == b ⇒ hash(a) == hash(b)`. Nên chuẩn hóa cùng một đại diện cho cả equality và hash, hoặc chuẩn hóa ngay khi tạo khóa.

### Bài 3. Khóa tổ hợp bị nhập nhằng

Vì sao `left + right` không dùng làm khóa cho cặp chuỗi `(left,right)` nếu không có ranh giới?

**Đáp án:** `("ab","c")` và `("a","bc")` đều cho `"abc"`, là cùng khóa sau mã hóa. Dùng tuple hoặc serialization có độ dài từng trường và quy ước rõ ràng.

### Bài 4. Tuple hashable hay không?

Hãy xác định các khóa sau dùng được trong Python `dict` không:

~~~python
k1 = ("DS-101", "vi", 3)
k2 = ("DS-101", ["vi", "en"])
k3 = (frozenset({"read", "write"}), 3)
~~~

**Đáp án:** `k1` hashable, `k2` không vì chứa list, `k3` hashable nếu các phần tử frozenset hashable (ở đây là chuỗi).

### Bài 5. Độ phức tạp tuple dài

Khóa `K` là tuple có k số nguyên máy nhỏ. Phân tích chi phí hash từ đầu và tra trong bảng có phân bố tốt.

**Đáp án:** Hash tuple xử lý k thành phần nên O(k) trong mô hình. Dò bảng O(1) kỳ vọng khi hash đã có và equality rẻ. Tổng O(k) kỳ vọng; nếu k là hằng số cố định, có thể viết O(1) theo N.

### Bài 6. Va chạm không phá tính đúng

Một lớp khóa trả cùng giá trị hash 7 cho mọi instance, nhưng equality phân biệt theo ID. Nếu chèn ba ID khác nhau thì có thể lưu ba mục không? Độ phức tạp có thể xấu đi thế nào?

**Đáp án:** Có thể, vì khóa không bằng nhau. Nhưng số so sánh ứng viên có thể lên O(N) do tất cả va chạm, thay vì O(1) kỳ vọng với phân bố tốt.

### Bài 7. Chuẩn hóa Unicode

Vì sao `"\u00e9"` và `"e\u0301"` có thể là hai khóa Python khác nhau? Làm thế nào để coi là cùng khóa?

**Đáp án:** Dãy code point khác nhau nên so sánh chuỗi Python trả khác. Chuẩn hóa cùng dạng Unicode, ví dụ `unicodedata.normalize("NFC", text)`, trước khi thêm/tra.

### Bài 8. Key mutation

Bạn chèn một `MutableKey("A")` có hash dựa trên trường `code`, rồi sửa `code="B"`. Có được bảo đảm `table[key]` vẫn tra được không?

**Đáp án:** Không. Thao tác thay đổi hash/equality của khóa đang nằm trong bảng phá hợp đồng. Nên dùng khóa bất biến hoặc xóa/chèn lại một cách an toàn trước khi thay đổi đại diện khóa.

### Bài 9. Chọn cấu trúc cho truy vấn khóa từng phần

Map lưu `(course_id, locale, revision) → lesson`. Ứng dụng thường hỏi tất cả lesson của `course_id` bất kể locale/revision. Truy vấn này có tự O(1) trên map đang có không?

**Đáp án:** Không, vì chưa biết đầy đủ tuple khóa. Có thể phải duyệt map O(N) hoặc xây chỉ mục phụ `course_id → danh sách các lesson`, rồi đồng bộ chỉ mục khi dữ liệu thay đổi.

### Bài 10. Hash bền vững

Một hệ thống muốn lưu định danh bản nội dung qua nhiều lần chạy. Có nên ghi `hash(content)` của Python vào database không?

**Đáp án:** Không. Hash built-in của chuỗi không phải ID ổn định qua các tiến trình/phiên bản. Dùng ID nghiệp vụ hoặc digest ổn định như SHA-256 trên biểu diễn dữ liệu đã chuẩn hóa, cùng chính sách xử lý trường hợp cần xác minh tính duy nhất.

### Bài 11. Phân tích chi phí lookup đầy đủ

Giả sử khóa chuỗi mới dài m, có P ứng viên trùng hash và so sánh mỗi ứng viên có cận O(m). Hãy viết cận tổng theo mô hình đơn giản.

**Đáp án:** O(m) để hash cộng O(Pm) để so sánh, tổng **O((P+1)m)**, ngoài các hằng số thao tác dò. Nếu P kỳ vọng hằng số, tổng O(m); nếu P có thể tăng tới N, trường hợp xấu nhất O(Nm).

### Bài 12. Thiết kế khóa phân biệt tenant

Hai tenant có cùng `course_id="DS-101"`, `locale="vi"`, `revision=1`. Nếu hệ thống dùng tuple ba trường làm khóa cache chung, điều gì xảy ra và cần bổ sung gì?

**Đáp án:** Hai tài nguyên khác nhau bị ánh xạ thành **cùng khóa logic**. Cần thêm namespace/tenant ID, ví dụ `(tenant_id, course_id, locale, revision)`. Đây là lỗi **thiết kế định danh**, không phải lỗi của hàm băm.

## 18. Quy trình chọn và kiểm chứng khóa cho hash map

Trước khi chốt schema khóa, nên lần lượt đặt các câu hỏi:

1. **Định danh logic là gì?** Một chuỗi, một ID số hay một bộ trường? Có cần tenant, locale, version hoặc kiểu đối tượng không?
2. **Quan hệ bằng nhau được định nghĩa thế nào?** Phân biệt chữ hoa/thường? Unicode NFC? Dấu cách? Thứ tự các trường hoặc thứ tự thành viên trong một tập?
3. **Khóa có hashable và ổn định không?** Tránh cấu trúc mutable làm hash/equality thay đổi; kiểm tra mọi thành phần của tuple/dataclass.
4. **Tạo khóa có nhập nhằng không?** Ưu tiên kiểu có cấu trúc (tuple/dataclass); nếu serialize, dùng định dạng không nhập nhằng và có version.
5. **Khóa dài bao nhiêu?** Chi phí chuẩn hóa, encode, tạo tuple, tính hash từ đầu và so sánh có đáng kể hơn chi phí dò bảng không?
6. **Có tái sử dụng đối tượng khóa không?** Những tối ưu như cached hash trên str trong một runtime có thể giúp, nhưng không được dùng làm bảo đảm giao diện.
7. **Đầu vào có tin cậy không?** Kiểm soát độ dài, số lượng, khả năng va chạm/DoS và tài nguyên cho quá trình xử lý.
8. **Chỉ cần tra đủ khóa hay còn cần truy vấn từng phần/phạm vi?** Nếu cần lọc theo một trường hoặc theo thứ tự, cân nhắc chỉ mục phụ hoặc cây cân bằng.
9. **Có cần mã hash ổn định để lưu/truyền không?** Phân biệt `hash()` cho container nội bộ với digest ổn định cho dữ liệu xuyên hệ thống.
10. **Bất biến nào phải được kiểm thử?** Hai khóa bằng nhau cho hash bằng nhau; trường hợp Unicode khác biểu diễn; giá trị trùng hash; khóa tổ hợp gần giống; khóa có thành phần mutable; namespace khác nhau.

Điều cần đo khi tối ưu hiệu năng không chỉ là “thời gian của `dict.get`” mà còn có **thời gian chuẩn bị khóa**, **số byte xử lý**, **số lượng khóa**, **tỷ lệ va chạm** và **cách dùng lại đối tượng khóa**. Thứ gì được đo sẽ quyết định liệu nên thay đổi cấu trúc, chuẩn hóa một lần, dùng khóa ngắn gọn hơn hay xây thêm chỉ mục.

## 19. Tổng kết

**Hash table không miễn phí tính hash.** Phát biểu “tra cứu O(1) kỳ vọng” mô tả hiệu quả tìm vị trí theo hash trong những giả định thuận lợi; nó **không có nghĩa mọi chuỗi hay khóa tổ hợp đều được băm trong O(1)**.

- **Chuỗi mới dài m** thường cần O(m) thời gian để tính hash từ đầu; CPython có thể cache hash của một số đối tượng bất biến như `str`, nhưng đây là tối ưu triển khai có điều kiện.
- **Tuple k trường** cần kết hợp hash của các thành phần, với chi phí điển hình O(k + tổng chi phí hash thành phần); cố định k và thành phần nhỏ mới cho mô hình O(1) hợp lý.
- **Va chạm** được phép: hash giống nhau chưa đủ để coi khóa bằng nhau. Trong trường hợp phân bố kém, số lần dò/so sánh có thể tăng tới O(N).
- **Khóa phải có equality/hash nhất quán và ổn định** trong thời gian nằm trong bảng. Tuple chứa phần tử không hashable và dataclass có trường mutable cần được xem xét kỹ.
- **Thiết kế khóa quan trọng hơn tên hàm băm**: schema trường, ranh giới không nhập nhằng, Unicode/casefold, định danh tenant và khả năng truy vấn một phần.
- **Hash nội bộ khác ID lâu dài**: `hash()` Python không được dùng như một mã nhận dạng ổn định qua tiến trình; cần ID hoặc digest theo quy tắc lưu trữ riêng.

Khi chọn cách lưu dữ liệu, hãy đánh giá **chi phí tính hash, chi phí equality, cách xử lý va chạm, độ ổn định của khóa và mẫu truy vấn thực tế**. Hiểu các yếu tố này giúp phối hợp bảng băm với mảng, danh sách liên kết, stack, queue, cây, heap và đồ thị đúng vai trò, thay vì mặc định bất kỳ thao tác nào có tên “hash” cũng tức thời.
