# Tác dụng phụ và phân biệt tính toán với cập nhật trạng thái

Một hàm cộng hai số có thể được hiểu đơn giản là: nhận \(a,b\), tính \(a+b\), rồi trả kết quả. Nhưng một hàm khác cũng trả \(a+b\) có thể đồng thời ghi nhật ký, tăng bộ đếm toàn cục, chỉnh sửa danh sách của bên gọi hoặc gửi yêu cầu qua mạng. Hai hàm cho **cùng kết quả trả về** chưa chắc có **cùng hành vi chương trình**.

Đó là lý do cần phân biệt **tính toán một giá trị** (*computation*) với **cập nhật trạng thái** (*state update*) và **tác dụng phụ** (*side effect*). Sự phân biệt này quyết định chương trình có dễ hiểu, kiểm thử, chạy đồng thời, lưu cache, thử lại hay chuyển giữa các môi trường thực thi hay không.

Trong chương **Nền tảng lập trình** của mô-đun COMPUTER_SCIENCE_FUNDAMENTALS, chúng ta dùng logic, mô hình tính toán, cấu trúc dữ liệu và ví dụ Python/JavaScript để lý giải tác dụng phụ. Các ví dụ về hệ điều hành, tệp, cơ sở dữ liệu và mạng giúp thấy rằng tác dụng phụ không phải “điều xấu cần xóa hết”; chúng là cách phần mềm **tác động lên thế giới**, nhưng phải được quản lý bằng hợp đồng rõ ràng.

## 1. Những khái niệm cần tách biệt

### 1.1. Tính toán giá trị

Một phép tính lý tưởng có thể được biểu diễn bằng hàm:

\[
f:X\to Y,\qquad y=f(x).
\]

Ví dụ:

\[
square(x)=x^2,\qquad
sum(a,b)=a+b.
\]

Cho cùng đầu vào, cùng ngữ nghĩa số học, kết quả là như nhau. Việc tính \(x^2\) không đòi phải ghi đè lên \(x\), gửi dữ liệu hoặc thay đổi một đối tượng đang được chia sẻ. Hàm chỉ cần tính và trả **một giá trị**.

Trong code:

~~~python
def square(x: int) -> int:
    return x * x


assert square(4) == 16
assert square(-3) == 9
~~~

Đây là một ví dụ về **hàm thuần** (*pure function*) trong miền số nguyên Python thích hợp: kết quả do đầu vào quyết định và hàm không thay đổi trạng thái quan sát được bên ngoài.

### 1.2. Trạng thái là gì?

**Trạng thái chương trình** là tập thông tin có thể ảnh hưởng đến hành vi thực thi tại một thời điểm. Tùy mức mô hình hóa, trạng thái có thể bao gồm:

- Giá trị của các biến đang còn hiệu lực.
- Nội dung bộ nhớ, các đối tượng trên heap và quan hệ tham chiếu.
- Nội dung tệp, vị trí con trỏ đọc tệp, hàng đợi thông điệp.
- Dữ liệu đã lưu trong cơ sở dữ liệu hoặc phiên giao dịch.
- Đồng hồ, nguồn số ngẫu nhiên, trạng thái phiên làm việc, trạng thái của dịch vụ ngoài.

Tại một thời điểm, có thể mô tả trạng thái bằng ánh xạ \(\sigma\) từ tên biến/vị trí bộ nhớ đến giá trị. Ví dụ:

~~~text
sigma0 = {counter: 0, name: "An"}
sigma1 = {counter: 1, name: "An"}
~~~

Từ \(\sigma_0\) sang \(\sigma_1\), giá trị counter thay đổi. **Trạng thái được cập nhật**, dù chương trình vẫn có thể trả kết quả giống một chương trình không cập nhật counter.

### 1.3. Tác dụng phụ là gì?

Trong lập trình, **tác dụng phụ** thường chỉ những thay đổi hoặc tương tác **quan sát được bên ngoài giá trị trả về của biểu thức/hàm**, ví dụ:

- Gán vào biến toàn cục hoặc thay đổi một đối tượng được chia sẻ.
- Chỉnh sửa tham số dạng đối tượng mutable mà bên gọi vẫn nắm tham chiếu.
- Ghi tệp, ghi cơ sở dữ liệu, gửi thông điệp qua mạng.
- In ra màn hình, ghi log, kích hoạt một thao tác hệ điều hành.
- Thay đổi trạng thái phiên, bộ đếm, bộ sinh số ngẫu nhiên có trạng thái.

**Phạm vi quan sát là quan trọng.** Một hàm có thể tạo danh sách cục bộ, thêm các phần tử rồi trả **một danh sách mới** mà không thay đổi dữ liệu có sẵn của bên gọi. Ở mức bước máy, nó có cấp phát và ghi bộ nhớ; nhưng ở mức **giao diện hàm**, nó vẫn có thể được xem là thuần nếu kết quả chỉ phụ thuộc đầu vào và không có thay đổi quan sát được ngoài kết quả.

### 1.4. Tính toán, cập nhật trạng thái và tác dụng phụ có đồng nghĩa?

Không hoàn toàn:

| Khái niệm | Điều mô tả | Ví dụ |
| --- | --- | --- |
| Tính toán giá trị | Xác định kết quả từ đầu vào | \(a+b\), tìm max trong tuple |
| Thay đổi biến cục bộ | Cập nhật một phần trạng thái thực thi nội bộ | Tăng chỉ số i trong vòng lặp |
| Tác dụng phụ quan sát được | Thay đổi/tương tác ngoài kết quả trả về | Sửa list bên gọi, ghi tệp, gửi HTTP |
| Phụ thuộc trạng thái bên ngoài | Đọc giá trị không nằm trong tham số | Đọc biến toàn cục, đồng hồ, cấu hình |
| Hàm thuần | Kết quả do tham số quyết định và không có tác dụng phụ quan sát được | Tính tổng tuple, trả object mới |
| Hàm không thuần | Vi phạm ít nhất một trong các yêu cầu trên | Đọc đồng hồ, tăng biến toàn cục |

**Đọc** một trạng thái bên ngoài chưa chắc là *ghi* tác dụng phụ, nhưng nó có thể làm hàm **không thuần** vì cùng tham số có thể cho kết quả khác nhau. Đây là lý do không nên đồng nhất “hàm không sửa dữ liệu” với “hàm thuần”.

## 2. Mô hình hình thức: cùng giá trị trả về, trạng thái cuối khác nhau

Một cách mô hình hóa bước tính là:

\[
\langle C,\sigma\rangle
\longrightarrow
\langle C',\sigma'\rangle.
\]

Trong đó \(C\) là phần tính toán còn lại, \(\sigma\) là trạng thái; chương trình chuyển sang \(C'\) và trạng thái mới \(\sigma'\).

Một lần đánh giá kết thúc có thể viết:

\[
\langle e,\sigma\rangle\Downarrow(v,\sigma'),
\]

nghĩa là biểu thức \(e\) trong trạng thái đầu \(\sigma\) trả giá trị \(v\) và trạng thái cuối \(\sigma'\). Phép tính lý tưởng không thay đổi trạng thái **quan sát được** có thể được mô tả bằng \(\sigma'=\sigma\) ở mức trừu tượng phù hợp.

### 2.1. Ví dụ tăng bộ đếm

~~~python
counter = 0


def add_with_count(a: int, b: int) -> int:
    global counter
    counter += 1
    return a + b


assert add_with_count(2, 3) == 5
assert counter == 1
assert add_with_count(2, 3) == 5
assert counter == 2
~~~

Giá trị trả về vẫn bằng 5 ở cả hai lời gọi, nhưng sau mỗi lần gọi, counter tăng 1. Nếu chỉ ghi nhận **return value**, ta sẽ bỏ sót tác dụng phụ.

Biểu diễn ở mức trừu tượng:

\[
\langle add\_with\_count(2,3),\{counter=0\}\rangle
\Downarrow
(5,\{counter=1\}).
\]

Một phiên bản thuần:

~~~python
def add(a: int, b: int) -> int:
    return a + b
~~~

không tăng counter. Khi chuyển từ hàm đầu sang hàm sau, ta giữ **phép tính tổng**, nhưng không giữ **toàn bộ hành vi quan sát được**.

### 2.2. Tác dụng phụ và vết sự kiện

Đối với I/O, chỉ mô hình trạng thái trong bộ nhớ chưa đủ. Có thể mô tả kết quả bằng:

\[
\langle e,\sigma\rangle\Downarrow(v,\sigma',\tau),
\]

với \(\tau\) là **vết các sự kiện có thể quan sát**, như WriteFile, SendMessage, LogEvent. Hai lời gọi đều trả true nhưng một lời gọi gửi một email còn lời gọi kia không gửi thì không tương đương về hành vi.

Vết sự kiện đặc biệt hữu ích khi phân tích hệ điều hành, ứng dụng mạng và chương trình đồng thời: **thứ tự tác dụng phụ** cũng có thể quan trọng.

### 2.3. Cùng biểu thức, khác thứ tự đánh giá

Trong các ngôn ngữ cho phép biểu thức có tác dụng phụ, kết quả có thể phụ thuộc **thứ tự đánh giá**. Ví dụ khi một phép toán vừa đọc vừa tăng một biến chia sẻ, hai thứ tự gọi có thể cho các giá trị trung gian khác nhau.

Đừng cố dự đoán thứ tự bằng trực giác từ cách đọc trái sang phải. Ngôn ngữ lập trình có những quy tắc đánh giá riêng; một số thứ tự được quy định, một số hành vi có thể không được xác định hoặc là không hợp lệ ở các ngôn ngữ khác nhau. Cách an toàn để lập luận là **tách thao tác cập nhật khỏi phép tính giá trị** và ghi rõ thứ tự.

## 3. Hàm thuần, hàm không thuần và tính trong suốt tham chiếu

### 3.1. Hai tiêu chí của hàm thuần

Ở mức giao diện đã định nghĩa, một hàm được xem là thuần khi:

1. **Kết quả xác định bởi các tham số và ngữ nghĩa đã cho:** Không phụ thuộc biến toàn cục có thể thay đổi, đồng hồ, nguồn dữ liệu ngoài hoặc chuỗi trạng thái ngầm.
2. **Không có tác dụng phụ quan sát được:** Không sửa đối tượng đã tồn tại bên ngoài, không ghi tệp/DB hay gửi thông điệp như một phần của việc tính kết quả.

~~~python
def price_with_tax(price: int, tax_percent: int) -> int:
    return price * (100 + tax_percent) // 100


assert price_with_tax(200, 10) == 220
~~~

Giả định price, tax_percent là số nguyên được dùng trong hợp đồng; phép tính làm tròn xuống theo số học Python. Đối với tiền tệ thực tế còn phải quy định đơn vị nhỏ nhất, phép làm tròn, đồng tiền, giới hạn số và tình huống thuế thay đổi.

Một hàm chỉ đọc biến toàn cục chưa chắc thuần:

~~~python
tax_percent = 10


def current_price(price: int) -> int:
    return price * (100 + tax_percent) // 100


assert current_price(200) == 220
tax_percent = 20
assert current_price(200) == 240
~~~

Cùng tham số 200 nhưng kết quả khác. Hàm không ghi gì ra ngoài nhưng **phụ thuộc trạng thái ngầm**. Muốn thuần hóa phép tính, truyền tax_percent thành tham số tường minh.

### 3.2. Tính trong suốt tham chiếu (referential transparency)

Một biểu thức có **tính trong suốt tham chiếu** khi ta có thể thay nó bằng giá trị của nó ở cùng ngữ cảnh mà không làm thay đổi hành vi quan sát được.

Ví dụ nếu f là hàm thuần và f(3)=10 thì biểu thức:

~~~text
f(3) + f(3)
~~~

có thể thay bằng:

~~~text
10 + 10
~~~

mà không bỏ sót tác dụng phụ. Nhưng nếu f ghi hai dòng log hoặc tăng bộ đếm hai lần, thay hai lời gọi bằng hai số 10 sẽ **xóa những tác dụng phụ đó**. Nếu f đọc đồng hồ, hai lời gọi cũng không nhất thiết có cùng giá trị.

Khái niệm này giúp giải thích vì sao biểu thức thuần thường dễ suy luận, tối ưu, dùng cache và tái sử dụng kết quả hơn.

### 3.3. Tất định không đồng nghĩa với thuần

Một hàm có thể luôn tạo ra cùng kết quả và cùng tác dụng phụ cho một đầu vào cụ thể nhưng vẫn **không thuần**, vì nó ghi log hoặc đổi trạng thái. Ngược lại, một phép tính đọc một trạng thái ngẫu nhiên ngoài tham số là **không tất định theo tham số**, kể cả khi không ghi ra ngoài.

| Thuộc tính | Câu hỏi |
| --- | --- |
| Tất định theo đầu vào | Cùng đầu vào trong ngữ nghĩa đã cho có cho cùng kết quả không? |
| Không có tác dụng phụ | Có thay đổi/tương tác quan sát được ngoài kết quả không? |
| Thuần | Có đáp ứng cả tính phụ thuộc tham số và không tác dụng phụ không? |
| Đúng theo đặc tả | Có thỏa hợp đồng đầu vào–đầu ra và các tác dụng dự kiến không? |

**Thuần không tự động đồng nghĩa với đúng.** Hàm thuần có thể tính sai; hàm không thuần có thể là hiện thực đúng của một yêu cầu như lưu dữ liệu vào cơ sở dữ liệu.

## 4. Biến, phép gán, dữ liệu mutable và immutable

Một dòng code thường rất đơn giản:

~~~python
x = 5
x = 7
~~~

Nhưng nó biểu diễn **cập nhật liên kết của biến x**. Sau dòng thứ hai, giá trị gắn với tên x thay đổi từ 5 sang 7. Điều này khác với một phép tính toán học như \(x+2\), vốn chỉ mô tả giá trị của một biểu thức.

### 4.1. Gán tên không giống sửa đối tượng

Trong Python, gán tên có thể làm **tên biến trỏ sang một đối tượng khác**, còn sửa list có thể **đổi nội dung đối tượng cũ**.

~~~python
a = [1, 2]
b = a
a = [9]

assert a == [9]
assert b == [1, 2]
~~~

Sau phép gán a=[9], tên a tham chiếu một list mới; b vẫn tham chiếu list cũ. Không có thao tác sửa nội dung list cũ.

Ngược lại:

~~~python
a = [1, 2]
b = a
a.append(9)

assert a == [1, 2, 9]
assert b == [1, 2, 9]
assert a is b
~~~

Ở đây hai tên cùng tham chiếu **một đối tượng mutable**; thao tác append sửa nội dung đối tượng ấy. Bên quan sát qua b cũng thấy thay đổi.

### 4.2. Immutable object không có nghĩa không có trạng thái

Các giá trị như int, str và tuple trong Python là immutable theo các quy tắc tương ứng: không thể thay đổi trực tiếp nội dung của chính đối tượng sau khi tạo. Nhưng biến vẫn có thể **được gán sang giá trị khác**:

~~~python
name = "An"
name = name + " Nhiên"

assert name == "An Nhiên"
~~~

Không phải đã sửa từng ký tự của chuỗi ban đầu; biến name được gán sang một chuỗi mới. Sự khác nhau là **bất biến nội dung đối tượng** so với **khả năng thay đổi giá trị của một liên kết tên hoặc cấu trúc bao ngoài**.

Một tuple cũng có thể chứa tham chiếu đến một list mutable. Bản thân tuple không đổi phần tử tham chiếu, nhưng nội dung list được tham chiếu vẫn có thể thay đổi:

~~~python
t = ([1, 2],)
t[0].append(3)
assert t == ([1, 2, 3],)
~~~

Vì thế, “dùng tuple” không tự động bảo đảm toàn bộ đồ thị đối tượng là bất biến sâu (*deep immutability*).

### 4.3. Sao chép nông và sao chép sâu

~~~python
original = [[1], [2]]
shallow = original.copy()

shallow[0].append(9)

assert original == [[1, 9], [2]]
assert shallow == [[1, 9], [2]]
assert shallow is not original
assert shallow[0] is original[0]
~~~

Sao chép nông chỉ tạo container ngoài mới, **các phần tử con vẫn có thể được chia sẻ**. Nếu cần một bản độc lập sâu hơn, có thể dùng copy.deepcopy cho những cấu trúc phù hợp, nhưng điều này có chi phí và có những giới hạn với tài nguyên, đối tượng tùy biến hoặc quan hệ tham chiếu đặc biệt.

Thường tốt hơn là định nghĩa **chính xác đối tượng nào được phép thay đổi**, rồi thiết kế API và kiểu dữ liệu phù hợp, thay vì cứ sao chép mọi thứ trong mọi tình huống.

## 5. Tác dụng phụ thông qua tham số và aliasing

Một nguy cơ phổ biến là hàm **sửa đối tượng nhận qua tham số** mà người gọi không nhận ra.

### 5.1. Một hàm trông giống phép tính nhưng sửa đầu vào

~~~python
def add_item_bad(items: list[str], item: str) -> list[str]:
    items.append(item)
    return items


cart = ["sách"]
new_cart = add_item_bad(cart, "bút")

assert new_cart == ["sách", "bút"]
assert cart == ["sách", "bút"]  # cart gốc cũng bị thay đổi.
assert new_cart is cart
~~~

Hợp đồng trả danh sách mới dễ khiến bên gọi nghĩ mình nhận một giá trị độc lập. Nhưng trong hiện thực này, **items và cart cùng chỉ một list**. Việc thay đổi được quan sát qua mọi tham chiếu đến đối tượng đó.

Nếu hàm được thiết kế để **cập nhật giỏ hàng tại chỗ**, tên và tài liệu nên nói rõ, chẳng hạn append_item_in_place. Nếu đây là hàm **tính danh sách sau khi thêm**, ta có thể trả một kết quả mới:

~~~python
def add_item_pure(items: tuple[str, ...], item: str) -> tuple[str, ...]:
    return items + (item,)


cart = ("sách",)
new_cart = add_item_pure(cart, "bút")

assert cart == ("sách",)
assert new_cart == ("sách", "bút")
~~~

Hàm thứ hai nhận tuple của các chuỗi immutable và tạo tuple mới. Với miền dữ liệu này, không có chỉnh sửa đối tượng chia sẻ; cách diễn đạt dễ dùng cho suy luận toán học. Với cấu trúc dữ liệu chứa đối tượng mutable, cần xét **tính bất biến của các phần tử bên trong**.

### 5.2. Bảo vệ đầu vào bằng sao chép có chủ đích

Nếu API bắt buộc nhận list, có thể tạo bản mới:

~~~python
def add_item_copy(items: list[str], item: str) -> list[str]:
    result = items.copy()
    result.append(item)
    return result


before = ["sách"]
after = add_item_copy(before, "bút")

assert before == ["sách"]
assert after == ["sách", "bút"]
assert after is not before
~~~

Hàm không sửa list đầu vào. **Tuy nhiên**, sao chép nông không đảm bảo độc lập khi phần tử của list là các object mutable, như dict. Việc giữ hay bỏ các tham chiếu chia sẻ phải phù hợp với hợp đồng.

### 5.3. Hai kiểu API có mục tiêu khác nhau

| API | Hành vi | Đặc điểm |
| --- | --- | --- |
| append_in_place(items, x) | Sửa items của người gọi | Ít cấp phát, nhưng có tác dụng phụ cần công bố |
| with_appended(items, x) | Trả một bộ sưu tập mới | Dễ suy luận, có thể cần thêm bộ nhớ |
| sort_in_place(items) | Sắp xếp lại chính dữ liệu truyền vào | Thay đổi thứ tự mà các tham chiếu khác quan sát được |
| sorted_copy(items) | Tạo bản mới đã sắp xếp | Không sửa bộ sưu tập đầu vào |

**Không có quy tắc tuyệt đối** rằng cách trả bản sao luôn tốt hơn. Với dữ liệu lớn, việc sao chép nhiều lần có thể quá tốn kém. Điều cần thiết là sự **rõ ràng về quyền sở hữu đối tượng, tính biến đổi và tác dụng phụ**.

## 6. JavaScript: const, object, array và tác dụng phụ

Trong JavaScript, một biến khai báo với const **không được gán lại**, nhưng nội dung object/array được tham chiếu vẫn có thể thay đổi.

~~~javascript
const items = ["sách"];
items.push("bút");

console.assert(items.length === 2);

// Không thể gán lại tên items bằng một array khác:
// items = [];
~~~

Vì vậy, **const không có nghĩa object bất biến**. Tính bất biến của một cấu trúc phụ thuộc cách dùng và cơ chế bảo vệ thích hợp.

### 6.1. Một số phương thức biến đổi đối tượng nhận

~~~javascript
const a = [3, 1, 2];
const b = a;

a.sort((x, y) => x - y);

console.assert(a.join(",") === "1,2,3");
console.assert(b.join(",") === "1,2,3");
console.assert(a === b);
~~~

Phương thức sort ở đây sắp xếp **chính array a**; b cùng tham chiếu nên quan sát thứ tự mới. Đối với số, comparator giúp tránh quy tắc sắp xếp mặc định theo chuỗi.

Nếu muốn tách dữ liệu:

~~~javascript
const original = [3, 1, 2];
const copy = [...original];
copy.sort((x, y) => x - y);

console.assert(original.join(",") === "3,1,2");
console.assert(copy.join(",") === "1,2,3");
~~~

Phép rải tạo bản sao **nông**, tương tự sao chép container ngoài. Các object lồng bên trong vẫn có thể bị chia sẻ.

### 6.2. map không tự bảo đảm callback thuần

~~~javascript
let totalCalls = 0;

const values = [1, 2, 3];
const mapped = values.map(x => {
  totalCalls += 1;
  return x * 2;
});

console.assert(mapped.join(",") === "2,4,6");
console.assert(totalCalls === 3);
~~~

**map tạo mảng kết quả mới**, nhưng callback có thể gây tác dụng phụ bằng cách cập nhật totalCalls. Chỉ dùng tên hàm map không làm toàn bộ đoạn mã thuần.

Phiên bản callback thuần:

~~~javascript
const doubled = [1, 2, 3].map(x => x * 2);
console.assert(doubled.join(",") === "2,4,6");
~~~

Cách viết biểu thức thuần thuận lợi để suy luận về kết quả, nhưng hiệu năng vẫn phụ thuộc cách hiện thực và chi phí cấp phát array kết quả.

### 6.3. Object.freeze không phải đóng băng sâu

~~~javascript
const user = Object.freeze({
  name: "An",
  settings: { theme: "light" }
});

user.settings.theme = "dark";
console.assert(user.settings.theme === "dark");
~~~

Object.freeze chỉ đóng băng **các thuộc tính trực tiếp** của object được truyền vào; object lồng bên trong không tự động bị đóng băng. Một cấu trúc bất biến sâu cần cơ chế hoặc quy ước bổ sung.

### 6.4. Tránh nhầm giữa giá trị trả và thay đổi trạng thái

~~~javascript
function incrementCounter(state) {
  state.counter += 1;
  return state.counter;
}

const state = { counter: 0 };
console.assert(incrementCounter(state) === 1);
console.assert(state.counter === 1);
~~~

Một phương án tách tính toán khỏi sửa object:

~~~javascript
function nextCounter(state) {
  return { ...state, counter: state.counter + 1 };
}

const initial = { counter: 0 };
const next = nextCounter(initial);

console.assert(initial.counter === 0);
console.assert(next.counter === 1);
~~~

Phép spread object tạo bản sao nông, nên cần cẩn thận với trường lồng sâu hoặc đối tượng có getter/setter, prototype và các thuộc tính đặc biệt. Mục tiêu ở đây là minh họa hợp đồng **trả trạng thái mới** thay vì **sửa trạng thái hiện có**, không khẳng định spread luôn là cách sao chép hoàn chỉnh.

## 7. Vòng lặp dùng biến cục bộ có phải tác dụng phụ?

Một câu hỏi quan trọng: “Một thuật toán tăng i trong vòng lặp có còn được xem là phép tính thuần không?” Câu trả lời phụ thuộc **ranh giới quan sát**.

~~~python
def sum_values(values: tuple[int, ...]) -> int:
    total = 0
    for value in values:
        total += value
    return total


assert sum_values((2, 3, 5)) == 10
~~~

Bên trong hàm, biến total **thay đổi qua mỗi lượt**. Nhưng hàm không đổi values, không sử dụng trạng thái toàn cục và không tạo tác dụng phụ quan sát được ở bên ngoài. Với các số nguyên đầu vào và ngữ nghĩa Python thông thường, nó **thuần ở cấp giao diện hàm**.

Điều này giải thích vì sao **lập trình mệnh lệnh** và **hàm thuần** không hoàn toàn loại trừ nhau: một hàm có thể dùng phép gán cục bộ để triển khai phép tính, miễn các cập nhật ấy không lộ ra bên ngoài qua trạng thái chung hay hành vi ngoài kết quả.

### 7.1. Hai cách tính cùng giá trị

~~~python
def sum_by_loop(values: tuple[int, ...]) -> int:
    acc = 0
    for x in values:
        acc += x
    return acc


def sum_by_recursion(values: tuple[int, ...]) -> int:
    if not values:
        return 0
    return values[0] + sum_by_recursion(values[1:])
~~~

Cả hai đều có thể cho cùng tổng trên những đầu vào đủ nhỏ để bản đệ quy hoạt động, nhưng khác **chi phí thực thi**:

- Bản vòng lặp có bộ nhớ phụ hằng số ô tích lũy theo mô hình thông thường, bỏ qua kích thước bit của số nguyên.
- Bản đệ quy trên tuple dùng phép cắt values[1:], tạo tuple mới mỗi cấp; nó có thể tốn **thời gian bậc hai** do tổng độ dài các bản sao, cùng ngăn xếp đệ quy tăng theo số phần tử.
- Với dãy dài, Python có giới hạn độ sâu đệ quy, nên bản đệ quy không bảo đảm kết thúc bình thường trên mọi kích thước được cấp bởi bộ nhớ.

**Thuần không tự động có nghĩa nhanh.** Thiết kế trạng thái và chọn thuật toán vẫn phải xét độ phức tạp và giới hạn runtime.

### 7.2. Cập nhật cục bộ và trạng thái ngoại vi

Có thể chia ranh giới quan sát thành nhiều mức:

~~~text
[Phép toán bên trong hàm]
    |-- biến cục bộ i, acc
    |-- các đối tượng được tạo mới rồi chỉ dùng nội bộ
    v
[Đầu ra của hàm]
    |-- return value
    |-- tham số có bị sửa hay không?
    v
[Trạng thái của tiến trình]
    |-- globals, cache chia sẻ, file handles
    v
[Thế giới bên ngoài]
    |-- file, database, network, người dùng
~~~

Một thao tác có thể được xem là **cập nhật trạng thái** ở mức máy, nhưng không phải **tác dụng phụ quan sát được** ở giao diện hàm. Khi thiết kế API, cần nêu rõ mức quan sát mà hợp đồng đang bảo đảm.

## 8. Tác dụng phụ qua tham số mặc định mutable trong Python

Một lỗi kinh điển là dùng đối tượng mutable làm **giá trị mặc định của tham số**:

~~~python
def collect_bad(item: str, collected: list[str] = []) -> list[str]:
    collected.append(item)
    return collected


first = collect_bad("A")
second = collect_bad("B")

assert first == ["A", "B"]
assert second == ["A", "B"]
assert first is second
~~~

Trong Python, biểu thức giá trị mặc định được đánh giá khi **định nghĩa hàm**, không phải tạo list mới cho từng lần gọi. Vì vậy một list được dùng lại qua nhiều lời gọi không truyền đối số collected.

Đây là một dạng **trạng thái ẩn có thể thay đổi**, khiến lần gọi sau phụ thuộc lần gọi trước. Cách viết an toàn khi muốn mỗi lần gọi nhận list mới:

~~~python
def collect_explicit(
    item: str, collected: list[str] | None = None
) -> list[str]:
    if collected is None:
        collected = []
    collected.append(item)
    return collected


first = collect_explicit("A")
second = collect_explicit("B")

assert first == ["A"]
assert second == ["B"]
assert first is not second
~~~

Tuy nhiên, nếu bên gọi truyền một list cụ thể, hàm trên **vẫn sửa list ấy**. Việc sửa tham số có thể là chủ ý nhưng phải được ghi trong hợp đồng. Nếu mong muốn hàm không làm thay đổi list của bên gọi, cần sao chép hoặc trả cấu trúc mới, ví dụ:

~~~python
def collect_without_mutation(
    item: str, collected: tuple[str, ...] = ()
) -> tuple[str, ...]:
    return collected + (item,)


assert collect_without_mutation("A") == ("A",)
assert collect_without_mutation("B") == ("B",)
~~~

Một default immutable như () không bị sửa trực tiếp. Đây là ví dụ việc lựa chọn cấu trúc dữ liệu quyết định rủi ro về trạng thái chia sẻ và tác dụng phụ.

## 9. Biểu diễn cập nhật trạng thái như một phép tính tường minh

Đôi khi nghiệp vụ **bắt buộc phải thay đổi trạng thái**, ví dụ trừ hàng tồn kho, chuyển đơn hàng sang trạng thái mới hoặc tăng số lượt xem. Ta vẫn có thể phân tách:

1. **Tính trạng thái tiếp theo** từ trạng thái hiện tại và sự kiện.
2. **Ghi trạng thái tiếp theo** vào nơi lưu trữ.

Bước thứ nhất có thể là một **hàm thuần**:

\[
transition:S\times Event\to Result(S,Error).
\]

Nó không cần sửa một cơ sở dữ liệu; chỉ trả trạng thái mới hoặc lỗi. Bước thứ hai là thao tác **có tác dụng phụ** vì ghi trạng thái vào nơi các thành phần khác quan sát được.

### 9.1. Ví dụ: chuyển trạng thái đơn hàng

Một đơn hàng đơn giản có ba trạng thái PENDING, PAID và CANCELLED. Quy tắc:

- Từ PENDING, sự kiện PAY chuyển sang PAID.
- Từ PENDING, sự kiện CANCEL chuyển sang CANCELLED.
- PAID và CANCELLED là trạng thái kết thúc đối với hai sự kiện này.
- Mọi chuyển không được liệt kê đều bị từ chối.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Order:
    order_id: str
    status: str


def transition(order: Order, event: str) -> Order:
    if order.status == "PENDING" and event == "PAY":
        return Order(order.order_id, "PAID")

    if order.status == "PENDING" and event == "CANCEL":
        return Order(order.order_id, "CANCELLED")

    raise ValueError("Chuyển trạng thái không hợp lệ")


initial = Order("ord-17", "PENDING")
paid = transition(initial, "PAY")

assert initial.status == "PENDING"
assert paid.status == "PAID"
assert paid.order_id == initial.order_id
~~~

Với dữ liệu order_id và status là string immutable, frozen dataclass giúp tránh sửa trực tiếp các trường của Order. Hàm transition dựa hoàn toàn vào hai tham số, trả một Order mới và không ghi vào DB. Nó **tính kết quả của một chuyển trạng thái**, chưa thực hiện cập nhật bền vững.

Nếu muốn lưu đơn:

~~~text
old = storage.load(order_id)              # Tác dụng I/O đọc
new = transition(old, "PAY")               # Tính toán trạng thái mới
storage.compare_and_save(old.version, new) # Tác dụng I/O ghi
~~~

Đây là **giả mã kiến trúc**, không phải API Python đầy đủ. Bước ghi cần kiểm tra phiên bản hoặc dùng giao dịch/khóa tương ứng để tránh mất cập nhật khi nhiều yêu cầu đồng thời.

### 9.2. Tính toán quyết định, không tự phát tác dụng

Một biến thể trả ra các **ý định tác dụng** (commands) kèm trạng thái mới:

\[
decide:S\times Event\to (S',Commands).
\]

Ví dụ khi chuyển đơn sang PAID, hàm có thể trả:

~~~text
NewState: status = PAID

Commands:
  - SaveOrder(order_id, PAID)
  - PublishEvent(OrderPaid(order_id))
~~~

Hàm quyết định chỉ xây dựng **dữ liệu mô tả** các tác dụng mong muốn; một lớp khác mới thực thi SaveOrder, PublishEvent. Thiết kế này giúp kiểm thử “khi PAY có đúng cần lưu và phát sự kiện không?” mà không cần thực sự ghi DB hoặc gửi thông điệp.

Tuy nhiên, **trả lệnh như dữ liệu không tự đảm bảo lệnh được thực hiện chính xác một lần**. Khi thực thi các lệnh, cần giải quyết thất bại từng bước, thử lại, tính nhất quán, giao dịch và idempotency.

### 9.3. Hàm chuyển trạng thái và máy trạng thái

Cách mô hình hóa với transition kết nối lập trình cơ bản với **hệ chuyển trạng thái** và **tính đúng chương trình**. Nếu \(s\) là trạng thái hợp lệ, e là sự kiện cho phép, và \(s'=transition(s,e)\), ta có thể chứng minh bất biến nghiệp vụ:

\[
I(s)\land Allowed(s,e)
\implies I(s').
\]

Ví dụ, nếu Order luôn có một trạng thái thuộc một tập cố định và không cho phép chuyển từ CANCELLED về PAID, có thể chứng minh các tính chất ấy trên hàm thuần. Khi chuyển sang hệ thống lưu trữ thực, cần thêm bằng chứng **lệnh ghi không phá vỡ bất biến khi có đồng thời hoặc lỗi**.

## 10. I/O, tệp, cơ sở dữ liệu và mạng: tác dụng phụ không thể giả vờ là phép tính

Một chương trình hữu ích thường cần đọc đầu vào, hiển thị kết quả, lưu thông tin hoặc giao tiếp với thành phần khác. Đây là các hoạt động ở **ranh giới chương trình với môi trường**.

### 10.1. Đọc và ghi tệp

~~~python
def compute_report(values: tuple[int, ...]) -> str:
    total = sum(values)
    return f"Tổng: {total}\n"


def save_report(path: str, report: str) -> None:
    with open(path, "w", encoding="utf-8") as file:
        file.write(report)
~~~

Hàm compute_report chuyển đầu vào thành chuỗi, không ghi gì. Hàm save_report **ghi tệp** tại path, là tác dụng phụ được chủ ý thiết kế. Nó có thể thất bại vì quyền truy cập, dung lượng, đường dẫn hoặc lỗi thiết bị.

**Tách phép tính khỏi I/O** giúp kiểm thử logic định dạng mà không cần tệp thật:

~~~python
assert compute_report((2, 3, 5)) == "Tổng: 10\n"
~~~

Khi phải kiểm tra save_report, ta có thể dùng môi trường kiểm thử tạm và kiểm tra tệp sau khi ghi. Nhưng không được suy rằng gọi file.write thành công đồng nghĩa dữ liệu đã **bền vững trên thiết bị vật lý**: buffering, đồng bộ dữ liệu và trạng thái thiết bị là những vấn đề thêm ở tầng hệ điều hành.

### 10.2. Đọc tệp cũng khiến hàm không thuần

~~~python
def read_configuration(path: str) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read()
~~~

Hàm này không sửa tệp, nhưng kết quả phụ thuộc **nội dung tệp hiện tại**, không chỉ đường dẫn. Cùng path ở hai thời điểm có thể trả hai chuỗi khác nhau. Vì thế nó **không thuần theo tham số path**, dù không có hành động ghi rõ rệt.

Phân biệt hai câu hỏi:

- **Đọc trạng thái ngoài:** Có thể khiến kết quả không được xác định chỉ bởi tham số.
- **Ghi trạng thái ngoài:** Tạo tác dụng phụ thay đổi thế giới hoặc thiết bị.

Trong một số mô hình hiệu ứng, đọc cũng được xếp vào nhóm **effects** vì nó tương tác với môi trường. Các thuật ngữ có phạm vi hơi khác nhau, nên cần nêu rõ ta đang nói về **side effect** hay rộng hơn là **effect/dependency**.

### 10.3. Cơ sở dữ liệu và ranh giới giao dịch

Ví dụ một ứng dụng chuyển 10 đơn vị từ tài khoản A sang B:

~~~text
read(A.balance)
read(B.balance)
A.balance = A.balance - 10
B.balance = B.balance + 10
commit
~~~

Phép tính số dư mới đơn giản, nhưng **ghi hai giá trị** là tác dụng phụ có ý nghĩa nghiệp vụ. Nếu ghi A rồi gặp lỗi trước khi ghi B, tổng số dư có thể bị thay đổi sai. Khi có nhiều giao dịch đồng thời, hai yêu cầu có thể đọc cùng một số dư và ghi đè lên nhau nếu không kiểm soát.

Một hàm thuần có thể tính chuyển đổi:

~~~python
def transfer_balances(
    from_balance: int,
    to_balance: int,
    amount: int,
) -> tuple[int, int]:
    if amount <= 0 or from_balance < amount:
        raise ValueError("Số tiền không hợp lệ hoặc không đủ số dư")
    return from_balance - amount, to_balance + amount


assert transfer_balances(100, 30, 10) == (90, 40)
~~~

Với số nguyên không âm đại diện **đơn vị tiền nhỏ nhất** và không tràn, hàm bảo toàn:

\[
from'+to'=from+to.
\]

Nhưng một giao dịch thực tế còn phải xác nhận tiền tệ, quyền giao dịch, hạn mức, phí, lịch sử giao dịch và tính nhất quán. Cần dùng cơ chế **giao dịch nguyên tử** và điều kiện cập nhật phù hợp ở cơ sở dữ liệu để thực hiện chuyển đổi một cách an toàn.

**Hàm thuần tính đúng số dư không tự đảm bảo DB được cập nhật đúng.** Đó là hai tầng trách nhiệm khác nhau.

### 10.4. Mạng và ý nghĩa của retry

Gửi một HTTP request, gửi email hoặc phát sự kiện vào hàng đợi thông điệp là một tác dụng phụ có thể nhìn thấy bởi hệ khác. Nếu hàm bị gọi **hai lần**, bên nhận có thể xử lý **hai lần**, không giống việc gọi hàm cộng thuần hai lần.

Ví dụ:

~~~text
send_payment(order_id, amount)
# Mạng mất phản hồi.
send_payment(order_id, amount)  # Retry
~~~

Sau lần đầu, ứng dụng **không biết chắc** bên nhận đã xử lý hay chưa. Retry không có idempotency có thể tạo hai khoản thanh toán. Cần một hợp đồng xử lý lặp rõ ràng, như **idempotency key**, kiểm tra trạng thái giao dịch, lưu kết quả xử lý hoặc cơ chế phối hợp có tính nhất quán.

Một hành động **idempotent** thỏa tính chất khái niệm:

\[
F(F(s))=F(s)
\]

với F là thao tác trên trạng thái quan sát được ở phạm vi xét. Nhưng ngay cả khi trạng thái dữ liệu cuối giống nhau, hai lần gọi vẫn có thể tạo **hai bản ghi log hoặc hai thông báo** nếu những tác dụng ấy không được xử lý trong cùng chính sách. Vì vậy phải xác định **phạm vi hiệu ứng cần idempotent**.

### 10.5. Log cũng là tác dụng phụ

~~~python
def calculate_with_log(a: int, b: int) -> int:
    result = a + b
    print(f"Đã tính {result}")
    return result
~~~

Một dòng print thay đổi luồng đầu ra. Nó có thể làm kiểm thử snapshot thay đổi, ảnh hưởng hiệu năng và tiết lộ dữ liệu nếu in thông tin nhạy cảm. Không nên cho rằng log “không tính” trong hợp đồng quan sát.

Mặt khác, ghi log là cần thiết để vận hành hệ thống; cách hợp lý là **giữ log tại lớp có trách nhiệm tạo tác dụng phụ** và bảo đảm nội dung không rò rỉ thông tin nhạy cảm, chứ không phải xóa sạch mọi log.

## 11. Đồng hồ, ngẫu nhiên và cấu hình: phụ thuộc ẩn trong hàm

Không phải mọi nguồn không thuần đều ghi dữ liệu. Một hàm có thể **chỉ đọc** nhưng kết quả vẫn thay đổi vì môi trường.

### 11.1. Phụ thuộc đồng hồ

~~~python
from datetime import datetime, timezone


def greeting_now() -> str:
    hour = datetime.now(timezone.utc).hour
    return "Chào buổi sáng" if hour < 12 else "Chào buổi chiều"
~~~

Cùng lời gọi greeting_now() nhưng kết quả có thể khác theo thời điểm UTC. Muốn kiểm thử phép quyết định dễ dàng, truyền giờ làm tham số:

~~~python
def greeting_by_hour(hour: int) -> str:
    if not 0 <= hour <= 23:
        raise ValueError("Giờ phải từ 0 đến 23")
    return "Chào buổi sáng" if hour < 12 else "Chào buổi chiều"


assert greeting_by_hour(9) == "Chào buổi sáng"
assert greeting_by_hour(18) == "Chào buổi chiều"
~~~

Tầng ứng dụng **đọc đồng hồ** rồi truyền giá trị vào hàm thuần. Như vậy logic tính toán dễ kiểm tra mà không phải chỉnh đồng hồ hệ thống.

### 11.2. Số ngẫu nhiên

~~~python
import random


def random_discount() -> int:
    return random.choice([0, 5, 10])
~~~

Hàm không cần ghi tệp nhưng kết quả phụ thuộc trạng thái của bộ sinh số ngẫu nhiên, không chỉ một danh sách lựa chọn cố định. Có thể thiết kế một hàm **thuần với đầu vào là lựa chọn đã được tạo sẵn**:

~~~python
def discount_for_draw(draw: int) -> int:
    discounts = (0, 5, 10)
    if not 0 <= draw < len(discounts):
        raise ValueError("draw nằm ngoài phạm vi")
    return discounts[draw]


assert discount_for_draw(2) == 10
~~~

Tầng tạo ngẫu nhiên chịu trách nhiệm chọn draw; tầng quyết định mức giảm giá là phép tính thuần. Nếu yêu cầu an toàn bảo mật, cần **nguồn ngẫu nhiên mật mã** thích hợp, không dựa vào random thông thường.

### 11.3. Cấu hình và biến môi trường

~~~python
import os


def service_url() -> str | None:
    return os.getenv("SERVICE_URL")
~~~

Cùng lời gọi có thể trả khác nhau khi biến môi trường thay đổi giữa các lần chạy, hoặc khi môi trường chạy khác nhau. Đọc cấu hình ở một ranh giới, kiểm tra giá trị rồi **truyền cấu hình thành tham số** giúp giảm phụ thuộc ẩn.

Tuy vậy, một hàm thuần theo tham số cấu hình vẫn có thể nhận **cấu hình sai**; cần kiểm tra tiền điều kiện và chính sách lỗi. Sự thuần không thay thế kiểm tra dữ liệu.

### 11.4. Đọc trạng thái từ DB không phải phép toán thuần

Một hàm lấy số dư hiện tại:

~~~text
get_balance(account_id)
~~~

có thể trả số khác nhau theo thời gian vì giao dịch khác đã cập nhật tài khoản. Nó có thể chỉ “đọc” ở cấp API nhưng vẫn không có tính trong suốt tham chiếu theo tham số account_id. Các phương pháp cache không điều kiện hoặc bỏ qua một lần gọi có thể gây **dữ liệu cũ (stale)**.

Muốn dùng cache, phải xác định phiên bản dữ liệu, thời gian hiệu lực, quy tắc làm mới và tính nhất quán cần đạt. **Memoization** an toàn một cách tự nhiên cho hàm thuần; với hàm đọc trạng thái biến động, nó đòi chính sách cache rõ ràng.

## 12. Trạng thái chia sẻ, concurrency và race condition

Khi nhiều tác vụ cùng truy cập và thay đổi một vùng trạng thái, chương trình có thể có những kết quả khác nhau tùy **thứ tự xen kẽ các bước**. Đây là vấn đề lớn khi dùng biến toàn cục, cache chung, bộ nhớ chia sẻ, hàng đợi công việc và cơ sở dữ liệu.

### 12.1. Vì sao counter += 1 chưa chắc là một thao tác nguyên tử?

Một bước tăng counter về mặt ý tưởng có thể gồm:

~~~text
old = READ counter
new = old + 1
WRITE counter = new
~~~

Giả sử counter ban đầu bằng 0. Hai luồng cùng tăng, với một lịch trình:

~~~text
Luồng A: READ counter -> 0
Luồng B: READ counter -> 0
Luồng A: tính 0 + 1 -> 1
Luồng B: tính 0 + 1 -> 1
Luồng A: WRITE counter = 1
Luồng B: WRITE counter = 1
~~~

Cả hai đều cố tăng một lần, nhưng giá trị cuối chỉ bằng 1 thay vì 2. Đây là hiện tượng **lost update**, một dạng race condition. Không nên giả định phép gán trông ngắn trong source code luôn thực thi như một bước nguyên tử trên mọi runtime.

### 12.2. Cách bảo vệ vùng cập nhật

Một giải pháp trong lập trình đa luồng là dùng **khóa đồng bộ** quanh đoạn đọc–sửa–ghi:

~~~python
import threading

counter = 0
counter_lock = threading.Lock()


def increment_safely() -> int:
    global counter
    with counter_lock:
        counter += 1
        return counter
~~~

Ví dụ này minh họa bảo vệ biến counter giữa các luồng **cùng dùng đúng counter_lock trong một tiến trình**. Nó không bảo vệ việc cập nhật cùng dữ liệu từ **nhiều tiến trình độc lập** hoặc nhiều máy chủ. Với dữ liệu ở DB, cần giao dịch, cập nhật nguyên tử, khóa hoặc cơ chế cạnh tranh tương ứng của DBMS.

Khóa giải quyết một nhóm race condition nhưng mang thêm rủi ro: **deadlock**, tranh chấp khóa và giảm khả năng chạy song song. Không dùng khóa như một phương thuốc chung cho mọi lỗi trạng thái.

### 12.3. Trạng thái bất biến giảm một số rủi ro, không xóa hết đồng thời

Nếu nhiều luồng cùng **đọc** một cấu trúc bất biến không bị sửa, việc đọc thường dễ suy luận hơn vì không có tác vụ nào thay đổi nội dung của cấu trúc ấy. Nhưng các vấn đề đồng thời vẫn có thể tồn tại ở:

- Cách chọn **phiên bản trạng thái mới nhất**.
- Thứ tự áp dụng nhiều sự kiện.
- Việc ghi trạng thái mới vào DB.
- Đồng bộ hàng đợi và các tác dụng phụ bên ngoài.
- Quy tắc hợp nhất khi hai bên tạo trạng thái mới từ cùng một phiên bản cũ.

Ví dụ, nếu hai yêu cầu đều đọc số dư 100 và mỗi yêu cầu tính số dư mới là 90, hai phép tính thuần có thể đúng riêng lẻ nhưng ghi cả hai kết quả sẽ không trừ tổng cộng 20. Ta cần **kiểm soát phiên bản hoặc giao dịch**, không chỉ thay đổi hàm tính thành hàm thuần.

### 12.4. Sự nhất quán của một snapshot

Một thuật toán duyệt đồ thị hoặc xử lý bảng dữ liệu thường giả định **đầu vào không đổi trong khi chạy**. Nếu dữ liệu bị sửa giữa chừng, kết quả có thể không tương ứng với bất kỳ một trạng thái hợp lệ nào.

Các cách thiết kế thường gặp:

- Chụp một **snapshot** của dữ liệu rồi chạy phép tính trên snapshot ấy.
- Dùng **immutable/persistent data structures** để giữ nhiều phiên bản.
- Dùng khóa hoặc transaction theo phạm vi cần thiết.
- Thiết kế thuật toán chịu được dữ liệu đang thay đổi với đặc tả riêng.

**Bất biến dữ liệu không thay thế bất biến về lịch trình và giao dịch.** Phải chứng minh cả logic phép tính và cách thực thi các cập nhật.

## 13. Tác dụng phụ trong chứng minh tính đúng

Một đặc tả đúng đắn không nhất thiết chỉ nói về giá trị trả về. Nếu chương trình có tác dụng phụ, **hậu điều kiện** cũng phải mô tả trạng thái sau khi thực thi.

### 13.1. Đặc tả đầu–cuối bằng bộ ba Hoare

Một bộ ba Hoare cho độ đúng bộ phận có dạng:

\[
\{P\}\ C\ \{Q\}.
\]

Ví dụ tăng bộ đếm trong mô hình số nguyên không tràn:

\[
\{counter=k\}
\quad counter:=counter+1
\quad\{counter=k+1\}.
\]

Đối với phép gán cục bộ, k có thể là giá trị cũ của biến. Nếu counter là biến chia sẻ, cần quy định **các tác vụ khác có thể xen vào hay không**; chứng minh tuần tự không tự đủ cho chương trình đồng thời.

### 13.2. Bất biến nghiệp vụ khi cập nhật

Với phép chuyển tiền thuần trong mục 10, một bất biến số học là:

\[
a'+b'=a+b.
\]

Phép tính \(a'=a-d\), \(b'=b+d\) bảo toàn tổng. Nhưng khi **lưu vào DB**, cần bảo đảm hai thay đổi được ghi nhất quán; nếu chỉ ghi một bên thì bất biến về dữ liệu lưu trữ không còn đúng.

Có thể phân tách chứng minh:

1. **Tính toán đúng:** Hàm chuyển đổi trả trạng thái mới phù hợp tiền điều kiện.
2. **Áp dụng đúng:** Cơ chế ghi áp dụng trọn vẹn trạng thái mới hoặc không thay đổi gì theo chính sách lỗi.
3. **Tương tác đồng thời đúng:** Không có yêu cầu khác làm sai tiền điều kiện giữa thời điểm kiểm tra và cập nhật.

Bằng chứng ở lớp 1 thường dễ thực hiện nếu dùng hàm thuần; bằng chứng ở lớp 2 và 3 thuộc trách nhiệm của giao dịch và cơ chế kiểm soát cạnh tranh.

### 13.3. Tác dụng phụ có thể làm hậu điều kiện mở rộng

Giả sử hàm send_receipt trả true nhưng **không gửi email**, dù đặc tả yêu cầu gửi một biên nhận. Nếu chỉ kiểm tra giá trị true, test sẽ bỏ sót lỗi.

Đặc tả phù hợp hơn:

~~~text
Tiền điều kiện:
    Đơn hàng đã được thanh toán
    Email người nhận hợp lệ

Hậu điều kiện thành công:
    Đã yêu cầu hệ thống gửi biên nhận cho order_id
    Trả mã kết quả phù hợp

Hậu điều kiện lỗi:
    Trả lỗi có cấu trúc
    Chính sách retry/idempotency được xác định
~~~

Không được gộp “đã gửi tới hàng đợi” với “người dùng đã nhận email” nếu hệ thống chỉ có bằng chứng về bước đầu. **Tác dụng phụ có mức cam kết khác nhau**: tạo lệnh, gửi đi, được chấp nhận, xử lý thành công, ghi bền vững.

### 13.4. Kết thúc và lỗi cũng cần xét

Một phép tính thuần có thể không kết thúc, ném ngoại lệ hoặc vượt giới hạn tài nguyên. “Không có tác dụng phụ” **không tự đảm bảo tính kết thúc hoặc độ đúng toàn phần**.

Một thao tác I/O có thể hết timeout; câu hỏi **đã ghi dữ liệu hay chưa** có thể chưa rõ, nhất là khi phản hồi bị mất. Vì vậy phải phân biệt:

- **Độ đúng bộ phận:** Nếu hoàn tất bình thường thì kết quả và trạng thái đạt hậu điều kiện.
- **Tính kết thúc:** Có bảo đảm hoàn tất trong phạm vi giả định không?
- **Tác dụng đã cam kết:** Thế giới bên ngoài đã đổi ở mức nào, có thể lặp lại an toàn không?

Các khái niệm này kết nối logic chương trình với thiết kế các dịch vụ và hệ thống tin cậy.

## 14. Kiểm thử hàm thuần và hàm có tác dụng phụ

### 14.1. Hàm thuần dễ kiểm thử bằng đầu vào–đầu ra

~~~python
def total_price(prices: tuple[int, ...]) -> int:
    if any(price < 0 for price in prices):
        raise ValueError("Giá không âm")
    return sum(prices)


assert total_price(()) == 0
assert total_price((100, 200, 300)) == 600
~~~

Với mô hình số nguyên và hợp đồng này, test chỉ cần đưa đầu vào và kiểm tra đầu ra. Không cần DB, mạng hay đồng hồ.

Có thể kiểm tra **thuộc tính** thay vì chỉ vài ví dụ:

\[
total\_price(x\mathbin{+\!\!+}y)
=total\_price(x)+total\_price(y)
\]

với \(x,y\) là các tuple giá không âm và phép \(+\!\!+\) biểu thị phép nối tuple. Đây là thuộc tính cộng được chứng minh từ định nghĩa tổng, hữu ích cho kiểm thử trên nhiều dữ liệu sinh tự động.

### 14.2. Hàm có tác dụng phụ cần kiểm tra trạng thái hoặc vết sự kiện

~~~python
class FakeStorage:
    def __init__(self) -> None:
        self.saved: list[tuple[str, str]] = []

    def save_status(self, order_id: str, status: str) -> None:
        self.saved.append((order_id, status))


def mark_order_paid(storage: FakeStorage, order_id: str) -> None:
    storage.save_status(order_id, "PAID")


fake = FakeStorage()
mark_order_paid(fake, "ord-17")

assert fake.saved == [("ord-17", "PAID")]
~~~

Trong test, **FakeStorage** lưu lại những lời gọi, giúp xác nhận chương trình có yêu cầu lưu trạng thái. Nhưng fake **không chứng minh** một hệ quản trị dữ liệu thật thực hiện đúng atomicity, xử lý lỗi mạng, phân quyền hoặc bảo đảm lưu bền vững. Cần thêm **integration tests** và kiểm tra hợp đồng của adapter thật.

### 14.3. Truyền dependency thay vì truy cập global

Một hàm cần thời gian hiện tại có thể nhận một đối tượng cung cấp thời gian:

~~~python
from datetime import datetime, timezone


def expired(expires_at: datetime, now: datetime) -> bool:
    return now >= expires_at


deadline = datetime(2026, 12, 1, tzinfo=timezone.utc)
before = datetime(2026, 11, 30, tzinfo=timezone.utc)
after = datetime(2026, 12, 2, tzinfo=timezone.utc)

assert expired(deadline, before) is False
assert expired(deadline, after) is True
~~~

Bên gọi chịu trách nhiệm **đọc đồng hồ** và truyền now. Hàm so sánh không cần chờ đến một thời điểm thật mới kiểm thử được. Điều kiện là các thời điểm được truyền phải có cách so sánh hợp lệ, ví dụ cùng quy ước timezone.

**Dependency injection** ở đây không nhất thiết đòi framework. Một tham số hàm tường minh có thể là cơ chế đủ tốt.

### 14.4. Test phải kiểm tra tác dụng phụ âm tính

Một chương trình đúng có thể cần **không làm** điều gì đó trong trường hợp lỗi. Ví dụ, khi trạng thái đơn không hợp lệ, không được ghi DB. Test nên kiểm tra:

~~~text
Given: Order(status="CANCELLED")
When:  Event("PAY")
Then:  trả lỗi InvalidTransition
And:   storage.save_status không được gọi
~~~

Nếu chỉ kiểm tra có trả lỗi, nhưng code đã lưu trạng thái trước khi phát hiện lỗi, test sẽ bỏ sót một tác dụng phụ nguy hiểm.

### 14.5. Test kết quả không đủ khi có trạng thái chia sẻ

Một bộ test gọi hàm từng lần theo thứ tự cố định có thể chạy tốt, trong khi ở production hai tác vụ gọi đồng thời lại tạo race condition. Cần cân nhắc **test đa luồng**, test tải, mô hình hóa xen kẽ, thử lỗi sau từng bước và xác nhận giao dịch.

Lập trình thuần có thể **giảm diện tích trạng thái chia sẻ** cần kiểm chứng, nhưng không làm biến mất các vấn đề ở ranh giới I/O và concurrency.

## 15. Kiến trúc “functional core, imperative shell”

Một mô hình tổ chức chương trình hữu ích là **lõi tính toán thuần (functional core)** kết hợp **vỏ thực thi có tác dụng phụ (imperative shell)**.

~~~text
HTTP / file / message
        |
        v
Đọc dữ liệu và kiểm tra định dạng
        |
        v
  Functional Core
  - kiểm tra quy tắc nghiệp vụ
  - tính kết quả, trạng thái mới
  - quyết định danh sách lệnh cần thực hiện
        |
        v
  Imperative Shell
  - ghi DB / file
  - gọi API
  - phát sự kiện
  - ghi log / metrics
        |
        v
Phản hồi có cấu trúc cho bên gọi
~~~

Đây là một **nguyên tắc thiết kế**, không phải yêu cầu phải dùng ngôn ngữ lập trình hàm. Trong Python, JavaScript, Java, C++ và nhiều ngôn ngữ khác đều có thể tách các lớp theo cách tương tự.

### 15.1. Một quy trình giảm tồn kho

Giả sử có yêu cầu mua quantity đơn vị sản phẩm, tồn kho hiện tại available. Phần tính toán:

~~~python
def remaining_stock(available: int, quantity: int) -> int:
    if available < 0 or quantity <= 0:
        raise ValueError("Dữ liệu số lượng không hợp lệ")
    if quantity > available:
        raise ValueError("Không đủ tồn kho")
    return available - quantity


assert remaining_stock(10, 3) == 7
~~~

Đây là hàm thuần: không sửa kho, chỉ tính lượng còn lại. Lớp thực thi có thể:

~~~text
1. Xác thực quyền và nhận request.
2. Đọc phiên bản hiện tại của stock từ DB.
3. Gọi remaining_stock(current, requested).
4. Ghi stock mới **với điều kiện phiên bản vẫn đúng**.
5. Nếu ghi thành công, phát hành kết quả/biên nhận.
6. Nếu xung đột phiên bản, trả conflict hoặc thử lại
   bằng trạng thái đã đọc mới.
~~~

Nếu chỉ làm “đọc 10, tính 7, ghi 7” mà không kiểm soát cạnh tranh, hai yêu cầu cùng mua 3 đơn vị có thể cùng ghi 7, trong khi đúng ra có thể phải trừ tổng cộng 6 đơn vị và còn 4. **Hàm tính thuần không giải quyết lost update.** Cần giao dịch hoặc phép cập nhật điều kiện trên DB.

### 15.2. Ưu điểm và giới hạn

**Ưu điểm:**

- Quy tắc nghiệp vụ có ít phụ thuộc môi trường, dễ kiểm thử bằng dữ liệu.
- Dễ tìm vùng có tác dụng phụ để audit, log và kiểm soát quyền.
- Có thể tái sử dụng phép tính trong batch, API và môi trường mô phỏng.
- Dễ viết các quy tắc kiểm chứng trạng thái bằng bất biến.
- Giảm nguy cơ vô tình gọi lặp lại một thao tác ghi khi chỉ cần tính lại giá trị.

**Giới hạn:**

- Một số thao tác cần luồng dữ liệu lớn, streaming hoặc I/O liên tục; tách ranh giới cần thiết kế để tránh giữ toàn bộ dữ liệu trong RAM.
- Tạo bản sao trạng thái lớn có thể tốn bộ nhớ và CPU; có thể dùng cấu trúc dữ liệu bền vững, copy-on-write hoặc quản lý ownership rõ ràng.
- Phép tính quyết định và thao tác ghi vẫn cần một cơ chế giải quyết **xung đột, lỗi và atomicity**.
- Không phải mọi xử lý đều có thể “thuần hóa” hoàn toàn: nhận dữ liệu từ thế giới và tác động lên thế giới luôn cần những điểm tương tác thực sự.

Cách tổ chức tốt là **đặt các tác dụng phụ ở những vị trí được xác định và kiểm soát**, không phải giả vờ chúng không tồn tại.

## 16. Chi phí và đánh đổi: tính thuần không phải tối ưu duy nhất

Một số lời khuyên như “luôn sao chép để tránh mutate” có thể giúp code dễ hiểu ở dữ liệu nhỏ nhưng không phải quy tắc hiệu năng áp dụng cho mọi bài toán.

### 16.1. Sao chép toàn bộ mảng mỗi lần cập nhật

Giả sử một mảng có n phần tử. Việc tạo bản sao toàn bộ để thay một vị trí thường cần \(O(n)\) phần tử mới; chỉnh sửa trực tiếp một vị trí hợp lệ trong array hỗ trợ truy cập ngẫu nhiên thường cần \(O(1)\) thao tác theo mô hình RAM.

~~~python
def set_copy(values: list[int], index: int, value: int) -> list[int]:
    result = values.copy()
    result[index] = value
    return result


def set_in_place(values: list[int], index: int, value: int) -> None:
    values[index] = value
~~~

Cả hai đều có thể đúng theo **hai hợp đồng API khác nhau**. Bản đầu giữ nguyên list của bên gọi nhưng tốn thời gian/bộ nhớ tạo bản sao; bản sau ít cấp phát hơn nhưng gây tác dụng phụ thông qua tham số. Không có một lựa chọn tốt nhất nếu chưa biết kích thước dữ liệu, tần suất cập nhật và yêu cầu chia sẻ trạng thái.

### 16.2. Persistent data structures và chia sẻ cấu trúc

Một cấu trúc dữ liệu **persistent** giữ được phiên bản cũ sau khi tạo phiên bản mới. Nó có thể **chia sẻ những nhánh không đổi** thay vì sao chép toàn bộ dữ liệu. Ví dụ, một cây cân bằng với cập nhật theo đường từ gốc tới lá có thể tạo các nút mới chỉ trên đường đó, trong khi dùng lại các nhánh còn lại.

Điều này giúp giảm chi phí so với sao chép toàn bộ nhưng tăng độ phức tạp triển khai và có chi phí quản lý các phiên bản. Hơn nữa, “persistent” trong cấu trúc dữ liệu nghĩa là **giữ phiên bản**; không đồng nghĩa với “đã được lưu bền vững trên đĩa” trong hệ thống lưu trữ.

### 16.3. Cache và tối ưu hóa biểu thức thuần

Nếu một hàm thuần tốn chi phí cao, ta có thể dùng **memoization** để tái sử dụng kết quả của những đầu vào trước:

~~~python
from functools import lru_cache


@lru_cache(maxsize=128)
def expensive_math(n: int) -> int:
    return n * n + 2 * n + 1


assert expensive_math(10) == 121
~~~

Bản thân cache có trạng thái nội bộ và việc gọi có thể thay đổi thống kê/trật tự lưu cache; tuy nhiên ở **ranh giới kết quả số học** của hàm được cache, giá trị vẫn nhất quán theo đầu vào. Khi cần phân tích đầy đủ tác dụng quan sát được như sử dụng RAM hoặc metrics cache, vẫn phải tính đến lớp cache.

Không được dùng memoization vô điều kiện cho hàm đọc giá hiện tại, số dư DB, quyền truy cập hoặc đồng hồ. Giá trị ngoài có thể thay đổi theo thời gian; cache cần phiên bản, TTL hoặc cơ chế vô hiệu hóa rõ ràng.

### 16.4. Độ phức tạp của tính toán và I/O khác nhau

Một hàm thuần có thể tốn \(O(n^2)\) thời gian; một lệnh ghi DB đơn giản có thể tốn nhiều mili giây hoặc thất bại do mạng. Big-O theo số phép toán **không tự thay thế** việc đo chi phí I/O, cấp phát, đồng thời và độ trễ thực tế.

Với ứng dụng quan trọng, nên đánh giá cả **tính đúng**, **độ trễ**, **bộ nhớ**, **khả năng thử lại an toàn**, **tính nhất quán** và **mức quan sát hệ thống**, thay vì tối ưu duy nhất số lượng câu lệnh mutate.

## 17. Các tác dụng phụ gián tiếp: callback, generator, exception và lifecycle

Không phải tác dụng phụ nào cũng xuất hiện rõ bằng một câu lệnh gán trong hàm đang đọc. Một hàm có thể **gọi mã của người khác**, tạo một generator sẽ chạy về sau, hoặc điều khiển tài nguyên có vòng đời riêng.

### 17.1. Callback có thể phá tính thuần của hàm bao ngoài

~~~python
def transform(values: tuple[int, ...], operation) -> tuple[int, ...]:
    return tuple(operation(value) for value in values)


assert transform((1, 2, 3), lambda x: x * 2) == (2, 4, 6)
~~~

Nếu callback operation thuần thì transform có thể được xem là thuần đối với miền dữ liệu thích hợp. Nhưng nếu callback sửa biến toàn cục hoặc ghi tệp, transform **kế thừa tác dụng phụ khi gọi callback**.

~~~python
seen = []


def observe_then_double(x: int) -> int:
    seen.append(x)
    return x * 2


result = transform((1, 2), observe_then_double)
assert result == (2, 4)
assert seen == [1, 2]
~~~

Chỉ nhìn vào thân transform không đủ để kết luận nó thuần; phải xét **hợp đồng và hành vi của các hàm được gọi**.

Đây là lý do nhiều ngôn ngữ/thư viện thiết kế hệ thống **effect types**, chú giải khả năng biến đổi hoặc giới hạn quyền truy cập của callback, để biểu diễn ở mức kiểu một số loại tác dụng có thể xảy ra. Không phải mọi ngôn ngữ đều có hệ thống như vậy.

### 17.2. Generator có thể trì hoãn tác dụng phụ

~~~python
observed = []


def generate_numbers():
    observed.append("start")
    yield 1
    observed.append("continue")
    yield 2


g = generate_numbers()
assert observed == []            # Thân generator chưa chạy.
assert next(g) == 1
assert observed == ["start"]
assert next(g) == 2
assert observed == ["start", "continue"]
~~~

Hàm generate_numbers trả về một **generator object**, chưa thực thi phần lớn thân hàm tại thời điểm gọi. Tác dụng phụ xảy ra khi generator được **tiến hành qua next hoặc vòng lặp**. Đây là điểm quan trọng khi xử lý lazy evaluation, iterator, stream và pipeline dữ liệu: tác dụng có thể xảy ra **muộn hơn nơi biểu thức được tạo**.

Một code review cần hỏi không chỉ **đã tạo iterator ở đâu**, mà còn **iterator được tiêu thụ khi nào, bao nhiêu lần và có bị tiêu thụ giữa chừng không**.

### 17.3. Exception có phải tác dụng phụ?

Ném exception có thể không sửa một biến ngoài, nhưng nó **thay đổi luồng điều khiển quan sát được**: một hàm không trả kết quả bình thường mà chuyển quyền điều khiển cho nơi xử lý lỗi. Trong nhiều hệ thống mô hình hiệu ứng, **exception được xem là một computational effect**.

Có thể tránh phụ thuộc vào cơ chế ngoại lệ ngầm bằng kiểu kết quả có nhãn:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Success:
    value: int


@dataclass(frozen=True)
class Failure:
    reason: str


def divide_exact(a: int, b: int) -> Success | Failure:
    if b == 0:
        return Failure("DIVISION_BY_ZERO")
    if a % b != 0:
        return Failure("NOT_DIVISIBLE")
    return Success(a // b)


assert divide_exact(12, 3) == Success(4)
assert divide_exact(10, 3) == Failure("NOT_DIVISIBLE")
assert divide_exact(5, 0) == Failure("DIVISION_BY_ZERO")
~~~

Hàm trả giá trị tường minh chứa thành công hoặc lỗi. Việc sử dụng kiểu Result/Success/Failure có thể làm luồng lỗi dễ theo dõi và kiểm thử, nhưng không phải mọi exception đều cần chuyển thành giá trị: chính sách xử lý còn phụ thuộc mức lỗi, giao diện và ngôn ngữ.

### 17.4. Cấp phát và giải phóng tài nguyên

Mở một tệp, khóa một mutex, bắt đầu transaction hoặc tạo kết nối mạng có những hành vi về **vòng đời tài nguyên**. Một hàm dù chỉ “tạo object” cũng có thể gây tác dụng khi object thiết lập kết nối, đăng ký callback hoặc ghi log từ constructor.

Cần phân biệt **tạo dữ liệu thuần** với **khởi tạo tài nguyên có hiệu ứng**. Khi một tài nguyên được mở, phải có chính sách đóng/giải phóng phù hợp kể cả khi xảy ra exception. Những công cụ như context manager trong Python hoặc cơ chế quản lý tài nguyên theo phạm vi trong ngôn ngữ khác hỗ trợ việc đó.

Không nên mặc định rằng “constructor chỉ gán vài thuộc tính” trong mọi thư viện; có thư viện thực hiện I/O ngay khi khởi tạo, có thư viện chỉ thực hiện khi gọi phương thức về sau.

## 18. Quy trình thiết kế để kiểm soát tác dụng phụ

Khi xây dựng một hàm hoặc một tính năng mới, có thể áp dụng trình tự sau.

**Bước 1 — Phát biểu đầu vào và kết quả.** Liệt kê giá trị nào được truyền tường minh, kết quả nào được trả, trường hợp lỗi nào có thể xảy ra. Đừng quên trạng thái liên quan như thời gian, cấu hình, dữ liệu DB.

**Bước 2 — Xác định trạng thái nào tồn tại.** Phân biệt biến cục bộ, đối tượng mutable, trạng thái tiến trình, dữ liệu lưu bền vững và hệ thống bên ngoài.

**Bước 3 — Liệt kê tác dụng phụ có chủ ý.** Ghi file, DB, phát sự kiện, gửi email, thay đổi cache, ghi log, cập nhật đối tượng của người gọi. Nếu không có tác dụng nào, ưu tiên thiết kế hàm nhận dữ liệu và trả dữ liệu.

**Bước 4 — Đặt ranh giới tính toán và I/O.** Đưa quy tắc nghiệp vụ, chuyển đổi dữ liệu và kiểm tra điều kiện vào các hàm ít phụ thuộc môi trường. Giữ thao tác ghi, đọc dịch vụ và thực thi lệnh ở lớp có trách nhiệm.

**Bước 5 — Xác định ownership và khả năng mutation.** Ai sở hữu cấu trúc dữ liệu? Bên gọi có còn dùng tham chiếu cũ không? Có cần copy, deep copy, read-only view hoặc cấu trúc bất biến không?

**Bước 6 — Chọn hợp đồng khi có nhiều lời gọi.** Hàm có idempotent không? Gọi lại có tạo thêm tác dụng không? Có cần key chống trùng và chính sách retry không?

**Bước 7 — Xác định thứ tự tác dụng.** Có phải ghi DB trước khi gửi event không? Nếu phát event thành công nhưng DB ghi thất bại thì sao? Có cần outbox, transaction hoặc chiến lược khôi phục không?

**Bước 8 — Xét khả năng đồng thời.** Hai yêu cầu có thể đọc cùng trạng thái cũ không? Cần lock, compare-and-swap, optimistic concurrency hoặc transaction cô lập ở mức nào?

**Bước 9 — Phát biểu hậu điều kiện gồm tác dụng.** Nếu thành công, những trạng thái nào phải thay đổi? Nếu thất bại, những thay đổi nào bị cấm hoặc phải hoàn tác? Không chỉ kiểm tra giá trị trả về.

**Bước 10 — Thiết kế kiểm thử hai tầng.** Kiểm thử hàm tính toán thuần bằng ví dụ/thuộc tính; kiểm thử lớp tác dụng bằng fake/mock thích hợp và integration test với môi trường thật.

**Bước 11 — Đánh giá chi phí.** Sao chép dữ liệu, tạo phiên bản mới, lưu cache, đặt khóa và giao dịch đều có chi phí; chọn dựa trên n, tần suất gọi và giới hạn bộ nhớ/độ trễ.

**Bước 12 — Ghi rõ phạm vi bảo đảm.** Ví dụ “không sửa tham số”, “trả trạng thái mới”, “ghi DB trong một transaction”, “sự kiện có thể được phát lại”, “timeout không xác định kết quả phía máy chủ”.

### 18.1. Mẫu hợp đồng ngắn cho hàm

~~~text
Function: update_order(order_id, event)

Inputs:
    order_id, event
    dữ liệu phiên bản hiện tại từ storage

Pure computation:
    new_order = transition(old_order, event)

Observable effects:
    ghi new_order vào storage
    ghi log có cấu trúc
    có thể phát sự kiện khi ghi thành công

Success:
    trạng thái bền vững phù hợp quy tắc chuyển
    trả kết quả thành công

Failure:
    không công bố thành công khi chưa có bằng chứng
    nêu rõ trường hợp trạng thái chưa xác định
    retry theo chính sách idempotency

Concurrency:
    dùng version check / transaction tương ứng

Tests:
    kiểm thử mọi chuyển hợp lệ/không hợp lệ
    kiểm thử không ghi khi validation lỗi
    kiểm thử tranh chấp phiên bản và retry
~~~

Bản hợp đồng này giúp thấy rõ đâu là **phép tính**, đâu là **cập nhật trạng thái**, và trách nhiệm của tầng nào đối với từng tác dụng phụ.

## 19. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao không chính xác | Cách hiểu đúng |
| --- | --- | --- |
| “Hàm trả đúng giá trị nghĩa là không có tác dụng phụ” | Nó có thể ghi log, sửa list, gửi email | Kiểm tra cả trạng thái và vết sự kiện |
| “Không có phép gán nghĩa là hàm thuần” | Có thể đọc đồng hồ, DB hoặc gọi callback không thuần | Xét mọi dependency và quan sát được |
| “Mọi phép gán đều làm hàm không thuần” | Gán biến cục bộ không lộ ra ngoài có thể chỉ là chi tiết triển khai | Xác định ranh giới quan sát |
| “Biến const trong JavaScript khiến object bất biến” | const chỉ ngăn gán lại liên kết | Nội dung object/array vẫn có thể mutable |
| “Python tuple đảm bảo bất biến sâu” | Tuple có thể chứa tham chiếu tới list mutable | Xem cấu trúc lồng bên trong |
| “Sao chép list luôn tạo dữ liệu độc lập hoàn toàn” | copy thường là sao chép nông | Xác định mức sao chép cần thiết |
| “Dùng map thì tự động không có tác dụng phụ” | Callback của map có thể sửa trạng thái | Xem hợp đồng callback |
| “Cùng input luôn cho cùng output thì chắc chắn thuần” | Hàm vẫn có thể ghi tệp hoặc tăng bộ đếm | Tính thuần cần cả không tác dụng phụ |
| “Hàm chỉ đọc DB là thuần” | Dữ liệu DB có thể đổi dù tham số giữ nguyên | Đọc trạng thái ngoài là phụ thuộc ngầm |
| “Hàm thuần luôn nhanh hơn” | Có thể tạo nhiều bản sao và tăng cấp phát | Phân tích thuật toán và chi phí cụ thể |
| “Sử dụng kiểu bất biến loại bỏ mọi race condition” | Ghi trạng thái mới vẫn có thể xung đột | Kiểm soát phiên bản và đồng thời |
| “Có khóa là hết mọi vấn đề đồng thời” | Có thể deadlock hoặc tranh chấp; còn tác dụng ở DB/mạng | Chọn cơ chế theo phạm vi dữ liệu |
| “Có transaction nghĩa là event sẽ được gửi đúng một lần” | DB và hệ message có thể là hai hệ khác nhau | Thiết kế outbox/idempotency hoặc cơ chế tương ứng |
| “Có timeout nghĩa là tác dụng chưa xảy ra” | Phản hồi có thể mất sau khi bên nhận đã xử lý | Duy trì trạng thái chưa xác định và đối soát |
| “Cache luôn đúng nếu hàm không sửa dữ liệu” | Hàm có thể đọc giá trị bên ngoài thay đổi | Cache cần tính thuần hoặc quy tắc làm mới |
| “Tác dụng phụ luôn sai và phải loại bỏ” | Ghi DB, I/O và hiển thị là chức năng của phần mềm | Quản lý tác dụng ở ranh giới rõ ràng |
| “Exception chỉ là một giá trị trả về thông thường” | Nó thay đổi đường điều khiển, có thể bỏ qua các lệnh sau | Xác định hợp đồng lỗi và cleanup |
| “Test return là đủ để kiểm tra hàm cập nhật” | Có thể trả đúng nhưng không ghi hoặc ghi sai | Kiểm tra cả hiệu ứng và trạng thái cuối |

## 20. Bài tập tự luyện và hướng giải

### Bài tập 1 — Phân loại phép tính và tác dụng phụ

Xem các thao tác:

~~~text
A. return a + b
B. global_count = global_count + 1
C. print("hello")
D. local_sum = local_sum + x
E. file.write("done")
F. return datetime.now()
~~~

Hãy cho biết thao tác nào là phép tính thuần, cập nhật cục bộ, tác dụng phụ hoặc phụ thuộc trạng thái ngoài.

**Đáp án:** A là phép tính giá trị thuần nếu a,b và phép cộng thuộc miền được định nghĩa. B cập nhật trạng thái chia sẻ, là tác dụng phụ. C và E có tác dụng I/O. D là cập nhật cục bộ; **một mình D chưa đủ** để kết luận cả hàm không thuần. F đọc đồng hồ, là phụ thuộc môi trường ngoài tham số; kết quả có thể khác dù không có thao tác ghi tường minh.

### Bài tập 2 — Alias trong Python

~~~python
a = [1, 2]
b = a
b.append(3)
a = [7]
~~~

Sau đoạn mã, a và b chứa gì? Đâu là cập nhật đối tượng chia sẻ?

**Đáp án:** b là [1,2,3] còn a là [7]. Lệnh b.append(3) sửa list ban đầu mà a và b từng cùng tham chiếu; lệnh a=[7] chỉ gán tên a sang list mới. Gán tên và sửa đối tượng là hai việc khác nhau.

### Bài tập 3 — Sửa một hàm để không làm đổi đầu vào

~~~python
def add_tag(tags: list[str], tag: str) -> list[str]:
    tags.append(tag)
    return tags
~~~

Hãy viết lại để không sửa list của bên gọi.

**Đáp án tham khảo:**

~~~python
def add_tag_copy(tags: list[str], tag: str) -> list[str]:
    return [*tags, tag]


original = ["cs"]
result = add_tag_copy(original, "math")

assert original == ["cs"]
assert result == ["cs", "math"]
~~~

Đây là bản sao nông, đủ độc lập ở cấp container và các phần tử string immutable. Nếu phần tử là dict mutable, cần kiểm tra yêu cầu độc lập sâu.

### Bài tập 4 — Nhận diện hàm không thuần dù không ghi trạng thái

~~~python
rate = 10

def apply_rate(amount: int) -> int:
    return amount * rate // 100
~~~

Hàm apply_rate có thuần theo tham số amount không? Cách cải thiện?

**Đáp án:** Không, vì rate là trạng thái bên ngoài có thể thay đổi. Nếu rate đổi, cùng amount cho kết quả khác. Có thể viết def apply_rate(amount, rate) rồi truyền rate tường minh. Cần còn xem chính sách làm tròn và miền giá trị khi triển khai thực.

### Bài tập 5 — Tham số mặc định mutable

~~~python
def remember(x, history=[]):
    history.append(x)
    return history
~~~

Lời gọi remember(1) rồi remember(2) cho kết quả nào? Vì sao? Sửa thế nào?

**Đáp án:** Lời gọi đầu trả [1], nhưng list ấy bị thay đổi tiếp nên sau lời gọi hai, cùng object trở thành [1,2]. Hàm dùng lại một list mặc định. Thay bằng history=None, tạo [] khi history is None; nếu không muốn sửa list do người gọi truyền, tạo bản sao hoặc trả tuple mới.

### Bài tập 6 — Tác dụng phụ ẩn trong map

~~~javascript
let sum = 0;
const output = [2, 3].map(x => {
  sum += x;
  return x * 2;
});
~~~

Giá trị output và sum sau khi thực thi? Vì sao toàn đoạn không thuần?

**Đáp án:** output là [4,6]; sum bằng 5. Callback sửa biến bên ngoài nên việc map tạo array mới **không loại bỏ tác dụng phụ**. Có thể tách phép biến đổi thuần thành map(x => x*2) và phép cộng thành một phép tính riêng theo đầu vào.

### Bài tập 7 — Kết quả đúng nhưng trạng thái sai

Một hàm trả true sau khi lưu đơn hàng. Vì lỗi lập trình, nó ghi trạng thái PAID cho cả những đơn đã CANCELLED. Vì sao chỉ assert kết quả true không đủ?

**Đáp án:** Hợp đồng cập nhật còn yêu cầu **chỉ chuyển trạng thái hợp lệ**. Test phải kiểm tra trạng thái lưu sau khi gọi, các trường hợp từ chối, và việc storage.save không được gọi nếu chuyển trạng thái bất hợp lệ. Có thể kiểm thử hàm transition thuần riêng với lớp ghi storage.

### Bài tập 8 — Lost update

Hai người mua cùng một sản phẩm, kho hiện có 10, mỗi người muốn mua 3. Hai tác vụ đều đọc 10, tính 7 rồi ghi 7. Kho cuối có thể là bao nhiêu và vì sao sai?

**Đáp án:** Có thể còn 7 dù hai đơn đều được báo thành công, trong khi tồn kho đúng sau hai giao dịch thành công phải là 4. Đây là mất cập nhật khi hai tác vụ ghi trên trạng thái cũ. Cần transaction, cập nhật điều kiện theo phiên bản hoặc cơ chế đồng bộ phù hợp; thay hàm tính thành thuần **chưa đủ**.

### Bài tập 9 — Clock injection

Một hàm chọn khuyến mãi theo giờ hiện tại và đọc đồng hồ ngay trong hàm. Làm sao kiểm thử trường hợp lúc 23:59 mà không đổi giờ máy?

**Gợi ý:** Tách thành hàm choose_promotion(now, rules), truyền now đã được tạo sẵn. Tầng ứng dụng đọc đồng hồ thật rồi gọi hàm. Bài test truyền thời điểm 23:59 có timezone/quy tắc hợp lệ, kiểm tra kết quả như một phép tính bình thường.

### Bài tập 10 — HTTP retry và idempotency

Một hệ thống gửi lệnh tạo hóa đơn, không nhận phản hồi rồi gửi lại. Tại sao không thể khẳng định lần đầu thất bại? Làm sao giảm nguy cơ tạo hai hóa đơn?

**Đáp án:** Yêu cầu có thể đã được xử lý nhưng phản hồi bị mất. Nên dùng request ID/idempotency key được nhận diện bởi phía xử lý, lưu và tái sử dụng kết quả theo hợp đồng; bên gọi có thể truy vấn trạng thái để đối soát. Cơ chế này phải có phạm vi, thời hạn và tính nhất quán phù hợp.

### Bài tập 11 — So sánh sao chép và sửa tại chỗ

Có một list n phần tử. Hàm A tạo bản sao rồi sửa một ô; hàm B sửa trực tiếp một ô. Hãy so sánh chi phí theo mô hình truy cập mảng hằng số và rủi ro tác dụng phụ.

**Đáp án:** A cần \(O(n)\) thời gian và \(O(n)\) bộ nhớ phụ để sao chép list ngoài; B sửa ô \(O(1)\) thời gian, \(O(1)\) bộ nhớ phụ nhưng đối tượng ban đầu thay đổi và các alias có thể quan sát. Nếu dữ liệu lồng mutable, bản sao nông của A có thể vẫn chia sẻ các phần tử con.

### Bài tập 12 — Phân biệt snapshot và trạng thái đang sống

Một thuật toán BFS duyệt dữ liệu quan hệ người dùng; trong lúc duyệt, dịch vụ khác thêm và xóa cạnh. Tại sao cần hợp đồng nhất quán về snapshot?

**Đáp án:** Nếu cấu trúc cạnh thay đổi giữa các bước, kết quả BFS có thể không tương ứng với bất kỳ trạng thái đồ thị cố định nào. Có thể lấy snapshot, dùng version hoặc thiết kế thuật toán chấp nhận thay đổi với ngữ nghĩa riêng. Một hàm BFS đúng trên đồ thị cố định chưa tự bảo đảm đúng khi đầu vào bị cập nhật đồng thời.

## 21. Tổng kết

**Tính toán giá trị** là xác định kết quả từ đầu vào; **cập nhật trạng thái** là thay đổi thông tin của chương trình hoặc hệ thống; **tác dụng phụ** là những thay đổi/tương tác có thể quan sát ở ngoài kết quả trả về. Cùng một hàm có thể kết hợp cả ba, nhưng khi học và thiết kế phần mềm, cần **nhìn rõ ranh giới giữa chúng**.

Một hàm thuần cho cùng kết quả từ cùng tham số và không gây tác dụng phụ quan sát được; nó thuận lợi cho suy luận toán học, kiểm thử, cache và tái sử dụng. Nhưng chương trình thực tế vẫn phải đọc tệp, ghi DB, gửi thông điệp, xử lý lỗi và cập nhật trạng thái nghiệp vụ. Vì vậy, mục tiêu không phải xóa mọi thao tác có tác dụng phụ mà là **đặt chúng ở nơi có hợp đồng, kiểm soát cạnh tranh, lỗi, thử lại và quyền truy cập rõ ràng**.

Các ví dụ Python và JavaScript cho thấy phép gán tên khác sửa đối tượng; const hoặc tuple không tự bảo đảm bất biến sâu; sao chép nông có thể giữ alias; callback có thể làm một hàm trông thuần trở nên không thuần. Đồng hồ, cấu hình và đọc DB là những **phụ thuộc ngoài tham số** ngay cả khi không viết dữ liệu. Trong hệ đồng thời và phân tán, việc tính trạng thái mới đúng phải đi kèm thực thi tác dụng phụ một cách nhất quán.

Khi xây dựng một tính năng, hãy hỏi: **“Hàm này tính ra giá trị nào?”, “Nó đọc trạng thái ở đâu?”, “Nó sửa trạng thái nào?”, “Ai có thể quan sát sự thay đổi?”, “Điều gì xảy ra khi gọi lại hoặc khi có lỗi giữa chừng?”** Trả lời các câu hỏi ấy là nền tảng cho chương trình dễ hiểu, có thể kiểm chứng và đáng tin cậy.