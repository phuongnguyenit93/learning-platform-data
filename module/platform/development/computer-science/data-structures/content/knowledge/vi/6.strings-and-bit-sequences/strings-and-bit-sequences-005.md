# Chi phí nối lặp nhiều lần và vai trò của bộ đệm tăng trưởng

Khi tạo một báo cáo, ghi nhật ký, dựng nội dung HTML hay nhận các mảnh dữ liệu qua mạng, chương trình thường phải **nối nhiều đoạn** thành một chuỗi hoặc một dãy byte/bit. Phép nối viết rất ngắn gọn, nhưng chi phí phụ thuộc vào **cách lưu dữ liệu**. Với chuỗi bất biến mà mỗi phép nối tạo bản sao toàn bộ tiền tố, lặp thêm từng ký tự có thể tốn **Θ(n²)** thời gian. Với **bộ đệm tăng trưởng**, ta giữ chỗ trống để thêm trực tiếp và chỉ thỉnh thoảng mở rộng: n lần thêm từng đơn vị có thể tốn **O(n)** tổng thời gian, tương ứng **O(1) khấu hao** cho một lần thêm.

Bài học nằm trong chương **Chuỗi và dãy bit** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng về **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, nhấn mạnh bất biến, thao tác cùng độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Ở đây, câu hỏi trọng tâm là: *tại sao hai cách tạo cùng một kết quả cuối lại có tổng chi phí rất khác nhau?*

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích chi phí nối hai chuỗi bất biến được lưu phẳng và sự khác biệt khi nối lặp nhiều lần.
2. Phân biệt **size/length** và **capacity**, nêu bất biến bộ đệm `0 ≤ length ≤ capacity`.
3. Mô tả đường đi append khi còn chỗ và khi phải cấp phát lại, cùng điều kiện để đạt O(1) khấu hao cho mỗi đơn vị được thêm.
4. Tính tổng dữ liệu đã chép bằng cấp số cộng và cấp số nhân; phân biệt độ phức tạp một lần thao tác với cả chuỗi thao tác.
5. Dùng `"".join(...)`, `io.StringIO`, `StringBuilder`, `std::string` và `bytearray` phù hợp với mô hình ngôn ngữ.
6. Phân biệt chuỗi ký tự `"0"/"1"` với các bit đóng gói thành byte, xác định số bit hợp lệ và thứ tự bit.
7. Đánh giá chi phí RAM dự trữ, thời gian cấp phát lại, Unicode và nhu cầu xử lý luồng trước khi chọn biểu diễn.

## 2. Phải biết “đơn vị dữ liệu” mà mình đang nối

**Chuỗi văn bản** lưu dãy phần tử có thứ tự, nhưng mỗi ngôn ngữ có cách định nghĩa độ dài riêng. Python `str` xử lý văn bản Unicode và là **bất biến**; Java `String` cũng là **bất biến**, còn API `String.length()` đếm đơn vị mã hóa UTF-16. C++ `std::string` là dãy `char` **có thể thay đổi**, thường biểu diễn byte và có thể tăng capacity.

Không nên đồng nhất “ký tự hiển thị” với byte. Trong UTF-8, chữ tiếng Việt và emoji có thể dùng nhiều byte; một ký tự hiển thị còn có thể gồm nhiều code point. Đối với một thuật toán nối, phải xác định n là **số byte**, **số code unit**, **số code point** hoặc **số phần tử** mà cấu trúc thực sự lưu. Nếu thao tác xử lý một đơn vị với chi phí hằng số, ta có thể phân tích theo n đơn vị ấy.

**Dãy bit** là một dãy 0 và 1, ví dụ:

~~~text
Vị trí:  0 1 2 3 4 5 6 7 8
Bit:     1 0 1 1 0 0 1 0 1
~~~

Ta có thể lưu dãy này thành chuỗi văn bản `"101100101"` hoặc thành các bit đóng gói trong byte. Cách thứ nhất lưu **ký tự** `'0'` và `'1'`; cách thứ hai dùng tối thiểu \(\lceil n/8 \rceil\) byte dữ liệu cho n bit, chưa tính metadata và dung lượng dự trữ. Hai biểu diễn cùng có thứ tự, nhưng chi phí truy cập, nối và bộ nhớ khác nhau.

## 3. Chi phí của một phép nối chuỗi bất biến

### 3.1. Nối hai đoạn khi phải tạo chuỗi phẳng mới

Xét hai chuỗi bất biến `left = "ABC"` và `right = "XY"`. Nếu phép nối tạo một vùng dữ liệu phẳng mới:

~~~text
left:       [A][B][C]
right:      [X][Y]

Kết quả:    [A][B][C][X][Y]
             ^-----------^
              5 đơn vị mới
~~~

Nội dung mới dài a + b khi chuỗi trái dài a và chuỗi phải dài b. Nếu phải chép từng đơn vị, phép nối tốn **O(a + b)** thời gian; chuỗi kết quả cần **O(a + b)** bộ nhớ dữ liệu. Chuỗi cũ vẫn tồn tại ít nhất cho tới khi phép tạo kết quả hoàn tất. Khi dữ liệu cũ được thu hồi nhanh, bộ nhớ **đỉnh** của một lần nối vẫn có bậc O(a+b), nhưng nhiều vùng tạm có thể gây áp lực cấp phát và gom rác.

Đây là **mô hình nối chuỗi bất biến dạng phẳng, phải sao chép nội dung**. Có ngôn ngữ hoặc thư viện dùng rope, biểu diễn chia sẻ, hoặc tối ưu riêng; ta không thể khẳng định mọi phép `+` trên mọi kiểu chuỗi đều sao chép toàn bộ.

### 3.2. Nối từng ký tự khiến tiền tố bị chép lặp

Ví dụ Python ở mức cú pháp:

~~~python
letters = ["A", "B", "C", "D", "E"]
text = ""

for letter in letters:
    text = text + letter

assert text == "ABCDE"
~~~

Trong mô hình mỗi lần nối tạo một bản sao phẳng, tổng số đơn vị phải tạo là:

| Lần thêm | Chuỗi sau khi nối | Số đơn vị được tạo |
| --- | --- | ---: |
| 1 | `"A"` | 1 |
| 2 | `"AB"` | 2 |
| 3 | `"ABC"` | 3 |
| 4 | `"ABCD"` | 4 |
| 5 | `"ABCDE"` | 5 |
| **Tổng** | | **15** |

Với n ký tự:

\[
1 + 2 + \cdots + n = \frac{n(n+1)}{2} = \Theta(n^2).
\]

Lý do: mỗi ký tự ở đầu chuỗi có thể bị chép lại ở rất nhiều lần nối tiếp theo. Kết quả cuối chỉ dài n nhưng **tổng công việc sao chép** tăng theo n².

Phân biệt:

- **Thời gian cho một lần nối** khi đã có tiền tố dài i: O(i) trong mô hình này.
- **Thời gian cho n lần nối** mỗi lần thêm một ký tự: Θ(n²).
- **Bộ nhớ dữ liệu của kết quả cuối**: Θ(n), không phải n².
- **Bộ nhớ giữ lại tất cả phiên bản trung gian**: có thể Θ(n²) nếu chương trình chủ ý lưu lại mọi bản sao; nếu phiên bản cũ được thu hồi, bộ nhớ đỉnh thường O(n).

Một số phiên bản **CPython** có tối ưu có điều kiện cho những trường hợp `s += part`; vì vậy không thể dùng mô hình Θ(n²) để dự đoán chắc chắn thời gian đo được của **mọi** vòng lặp `+=` trong Python. Tuy nhiên, khi thiết kế mã dễ dự đoán ở quy mô lớn, ta nên dùng API gom các đoạn hoặc bộ đệm thay vì trông chờ vào tối ưu đặc biệt.

### 3.3. Nối k đoạn thay vì k ký tự

Nếu các đoạn có độ dài `m_1, ..., m_k`, tổng chiều dài cuối là `L = m_1 + ... + m_k`. Mỗi lần tạo kết quả phẳng mới sẽ phải tạo đoạn có độ dài bằng tổng các đoạn đã ghép tới thời điểm đó:

\[
T \propto m_1 + (m_1+m_2) + \cdots + (m_1+\cdots+m_k).
\]

Khi mỗi đoạn có m đơn vị, `L = km` và tổng công việc là:

\[
m(1+2+\cdots+k)=\Theta(mk^2)=\Theta(kL).
\]

Nếu k chỉ là hai hoặc ba, sự khác biệt thường nhỏ; nếu có hàng trăm nghìn đoạn, việc chép lại tiền tố có thể trở thành nút thắt. Một phép cộng chuỗi đơn lẻ không sai: chính **mẫu sử dụng lặp**, chiều dài tích lũy và mô hình biểu diễn mới tạo ra vấn đề.

## 4. Bộ đệm tăng trưởng: size khác capacity

Một **bộ đệm tăng trưởng** giữ vùng dữ liệu liên tiếp với hai đại lượng:

- `length` hoặc `size`: số đơn vị **đang thuộc dữ liệu logic**.
- `capacity`: số đơn vị **đã được dự trữ** trong vùng lưu trữ hiện tại.

~~~text
length = 5, capacity = 8

Chỉ số:  0   1   2   3   4   5   6   7
       +---+---+---+---+---+---+---+---+
       | A | B | C | D | E |   |   |   |
       +---+---+---+---+---+---+---+---+
       <---- đang dùng ---->
       <----------- đã dự trữ ----------->
~~~

Bất biến tối thiểu:

\[
0 \le \text{length} \le \text{capacity}.
\]

Các ô từ `length` tới `capacity - 1` chưa phải phần tử logic. Không được đọc ô dự trữ như một ký tự có nghĩa chỉ vì đã cấp chỗ. Nếu dùng chuỗi kiểu C có byte kết thúc null, phải dự trữ chỗ cho `'\0'` theo hợp đồng API; byte kết thúc ấy cũng không được nhầm thành nội dung logic.

### 4.1. Append khi còn đủ chỗ

Nếu cần thêm đoạn có độ dài m và `length + m ≤ capacity`:

~~~text
Trước: [A][B][C][ ][ ][ ][ ]  length=3, capacity=7
Đoạn:  [X][Y]                 m=2
Sau:   [A][B][C][X][Y][ ][ ]  length=5, capacity=7
~~~

Thuật toán chỉ chép m đơn vị mới vào phần chưa dùng rồi tăng length lên m. Không phải chép lại A, B, C. Giả sử ghi mỗi đơn vị là O(1), chi phí **O(m)**, và thêm một ký tự hoặc byte là **O(1)**.

### 4.2. Append khi hết chỗ

Nếu `length + m > capacity`, buffer cần khả năng chứa nhiều hơn:

~~~text
Trước: [A][B][C][D]        length=4, capacity=4
Thêm:  [E][F]              m=2

Vùng lưu trữ mới minh họa (capacity=8):
       [A][B][C][D][E][F][ ][ ]
~~~

Một triển khai thông dụng:

1. Tính dung lượng mới **ít nhất bằng** `length + m`, kiểm tra giới hạn kích thước và tràn số.
2. Xin vùng nhớ mới; nếu cần, chép/di chuyển `length` đơn vị cũ.
3. Chép thêm m đơn vị và cập nhật `length`, `capacity`.
4. Chỉ thu hồi vùng cũ và công bố trạng thái mới khi thao tác cấp phát thành công.

Chi phí một lần thêm trong trường hợp này là **O(length + m)** nếu phải di chuyển toàn bộ dữ liệu cũ. Bộ cấp phát có thể mở rộng ngay tại chỗ trong vài tình huống, nhưng không nên coi đó là bảo đảm chung.

| Tình trạng | Công việc chính | Thời gian |
| --- | --- | --- |
| Đủ chỗ cho m đơn vị | Ghi m đơn vị vào cuối | **O(m)** |
| Phải mở rộng | Có thể chuyển length đơn vị cũ và thêm m đơn vị mới | **O(length + m)** xấu nhất |
| Thêm nhiều lần với chính sách tăng hợp lý | Phần lớn lần thêm không chép tiền tố | **O(L + k)** tổng theo giả định ở mục sau |

Trong dòng cuối, k là số lần gọi và L là tổng số đơn vị đã thêm. Chi phí mỗi lần gọi có thể có phần hằng số; vì vậy viết O(L+k) là rõ hơn O(L) khi có những lần gọi thêm đoạn rỗng.

## 5. Giải thích O(1) khấu hao bằng tổng hình học

### 5.1. Chính sách nhân đôi capacity

Giả sử mảng ban đầu rỗng, lần đầu cấp capacity 1 và mỗi khi đầy thì **nhân đôi**:

~~~text
Capacity sau khi mở rộng: 1, 2, 4, 8, 16, ...
Số phần tử cũ cần chép:  0, 1, 2, 4,  8, ...
~~~

Để append chín ký tự, số phần tử cũ được chép ở các lần mở rộng là 0 + 1 + 2 + 4 + 8 = **15**. Ngoài ra có chín thao tác ghi ký tự mới: tổng 24 lần ghi/chuyển theo mô hình. Một vài lần append gây chuyển nhiều ký tự, những lần khác chỉ ghi một ký tự.

Với n lần thêm đơn vị, tổng phần tử cũ phải chuyển bị chặn trên bởi tổng hình học nhỏ hơn 2n:

\[
1+2+4+\cdots+2^j < 2n.
\]

Cộng thêm n lần ghi phần tử mới:

\[
T(n)=O(n)+O(n)=O(n).
\]

Chi phí **khấu hao** là \(\frac{T(n)}{n}=O(1)\) cho một lần thêm đơn vị.

Khấu hao là giới hạn **trên cả chuỗi thao tác**, không phải bảo đảm O(1) cho **một lần append bất kỳ**. Một lần mở rộng vẫn có thể O(n). Khấu hao cũng không nhất thiết dùng xác suất; kết luận tổng O(n) dựa vào chiến lược tăng dung lượng.

### 5.2. Nếu chỉ tăng thêm một lượng cố định

Trái lại, nếu buffer luôn chỉ tăng thêm một ô mỗi lần đầy:

~~~text
Capacity: 1, 2, 3, 4, 5, ...
Số cũ chép: 0, 1, 2, 3, 4, ...
~~~

Tổng số đơn vị cũ phải chuyển sau n lần thêm là:

\[
0+1+2+\cdots+(n-1)=\Theta(n^2).
\]

Vì thế, tăng capacity **theo cấp số cộng với bước cố định** không bảo đảm O(1) khấu hao trong mô hình phải chuyển nội dung khi mở rộng. Tăng **theo tỷ lệ cố định lớn hơn 1** giúp tổng phần tử phải chuyển là O(n), đổi lấy vùng chỗ trống dự phòng.

### 5.3. Thêm các đoạn có kích thước khác nhau

Khi gọi append với k đoạn có tổng L đơn vị, việc chép **chính các đoạn mới** đã tốn ít nhất O(L). Một chính sách tăng capacity theo tỷ lệ, đồng thời luôn cấp **đủ** cho đoạn vừa thêm, có thể giữ tổng số phần tử cũ phải chuyển là O(L). Cộng chi phí xử lý lời gọi, tổng thành **O(L+k)** trong mô hình mỗi đơn vị có giá O(1).

Không nên diễn đạt “nối một đoạn dài một triệu ký tự là O(1) khấu hao”: chỉ riêng việc ghi triệu ký tự đã cần công việc tỷ lệ với kích thước đoạn. Phát biểu O(1) khấu hao hợp lý khi đo **mỗi đơn vị** được thêm, chứ không áp cho mọi đoạn có độ dài bất kỳ.

### 5.4. Các điều kiện để kết luận còn đúng

- Buffer giữ được `0 ≤ length ≤ capacity` và không vượt giới hạn kích thước có thể cấp phát.
- Capacity khi thiếu được mở rộng theo tỷ lệ đủ lớn; không bị thao tác bên ngoài ép co rồi mở rộng liên tục sau mỗi lần thêm.
- Sao chép/di chuyển một đơn vị dữ liệu có chi phí O(1) trong mô hình. Với đối tượng có thao tác sao chép tốn k, cần tính thêm k.
- Cấp phát có thể thất bại. Một thiết kế đúng giữ trạng thái cũ hợp lệ khi chưa thêm được đoạn mới.
- Một runtime có thể dùng chiến lược khác nhân đôi; đây là mô hình phân tích, **không phải** khẳng định mọi thư viện tăng capacity đúng hệ số 2.

## 6. Python: gom đoạn rồi join

Python `str` bất biến, còn `list` là mảng động. Để tạo một chuỗi lớn từ nhiều mảnh, có thể thu thập mảnh rồi nối **một lần**:

~~~python
def build_report(items):
    parts = []

    for index, name in enumerate(items, start=1):
        parts.append(str(index))
        parts.append(". ")
        parts.append(name)
        parts.append("\n")

    return "".join(parts)


result = build_report(["Mảng", "Stack", "Heap"])
assert result == "1. Mảng\n2. Stack\n3. Heap\n"
~~~

Phân tích theo k đoạn và tổng chiều dài L:

1. Mỗi `parts.append(fragment)` thêm một tham chiếu vào list, **O(1) khấu hao**.
2. `"".join(parts)` tạo chuỗi đầu ra từ các đoạn, với công việc tỷ lệ theo số đoạn và tổng nội dung, **O(k+L)**.
3. Bộ nhớ bổ sung gồm k tham chiếu trong danh sách và vùng kết quả dài L, bên cạnh bộ nhớ chứa chính các đoạn.

Nếu có dấu phân cách giữa các phần tử, `",".join(parts)` hoặc `" ".join(parts)` rõ hơn việc nối dấu phân cách thủ công:

~~~python
names = ["Mảng", "Stack", "Queue"]
assert ", ".join(names) == "Mảng, Stack, Queue"

numbers = [1, 2, 3]
assert ",".join(str(number) for number in numbers) == "1,2,3"
~~~

`str.join` yêu cầu các phần tử là chuỗi, vì vậy phải đổi số thành chuỗi nếu cần. Không thể kết luận vòng lặp sau luôn O(n²) trong mọi phiên bản CPython do các tối ưu đặc biệt, nhưng nếu n lớn thì `join` thể hiện rõ cách giải tránh nối tiền tố nhiều lần:

~~~python
# Về thuật toán, có nguy cơ tạo lại tiền tố mỗi lần
# khi runtime dùng biểu diễn chuỗi bất biến phẳng.
result = ""
for part in ["A", "B", "C", "D"]:
    result = result + part
~~~

### 6.1. io.StringIO cho giao diện ghi liên tiếp

Khi xử lý theo lệnh ghi, `io.StringIO` là một lựa chọn khác:

~~~python
from io import StringIO

output = StringIO()

for label, value in [("A", 8), ("B", 10)]:
    output.write(label)
    output.write(": ")
    output.write(str(value))
    output.write("\n")

text = output.getvalue()
assert text == "A: 8\nB: 10\n"
~~~

Nên `write` nhiều lần và `getvalue()` khi cần kết quả, thay vì `getvalue()` sau từng lần ghi rồi tiếp tục nối các chuỗi đã materialize. Chi tiết bộ nhớ của StringIO có thể phụ thuộc triển khai; không nên suy ra một hệ số growth cố định từ mô hình minh họa.

### 6.2. Không nhất thiết phải giữ cả kết quả trong RAM

Nếu đầu ra lớn và được dùng tuần tự, hãy cân nhắc **ghi trực tiếp vào file hoặc luồng có buffer**. Khi đó chương trình có thể không cần lưu toàn bộ kết quả dài L trong RAM. Tổng số byte ghi vẫn có độ phức tạp ít nhất O(L), nhưng lượng bộ nhớ đệm của ứng dụng có thể được giới hạn tùy kiến trúc và API.

## 7. Java: StringBuilder và String

Trong Java, `String` bất biến; `StringBuilder` là đối tượng cho phép nối nhiều lần qua bộ đệm tăng trưởng:

~~~java
import java.util.List;

public class TextDemo {
    public static String render(List<String> names) {
        StringBuilder builder = new StringBuilder();

        for (String name : names) {
            builder.append("[");
            builder.append(name);
            builder.append("]");
        }

        return builder.toString();
    }

    public static void main(String[] args) {
        String actual = render(List.of("Array", "Heap"));
        if (!actual.equals("[Array][Heap]")) {
            throw new AssertionError(actual);
        }
    }
}
~~~

Điểm quan trọng:

- `builder.append(part)` có thể ghi thêm vào phần buffer còn trống; khi thiếu chỗ thì mở rộng.
- `builder.length()` là số đơn vị mã hóa UTF-16 đã dùng theo API; `builder.capacity()` là dung lượng dự trữ tương ứng.
- Nếu biết trước kích thước, có thể dùng `new StringBuilder(estimatedCapacity)` hoặc `ensureCapacity` để giảm số lần cấp phát lại. Dự trữ không tự tạo nội dung.
- `toString()` tạo chuỗi `String` đầu ra về mặt API; không nên gọi nó sau từng lần append chỉ để ghép lại từ đầu.

Ví dụ dự trữ ban đầu:

~~~java
StringBuilder builder = new StringBuilder(100);
builder.append("Chuỗi");
builder.append(' ');
builder.append("tăng trưởng");

String result = builder.toString();
~~~

Dung lượng 100 không có nghĩa chuỗi ban đầu chứa sẵn 100 ký tự. Nó chỉ là số đơn vị có thể chứa trước khi phải xem xét mở rộng theo quy tắc của triển khai.

Một số biểu thức nối `String` có thể được trình biên dịch và runtime Java tối ưu thành cơ chế builder hoặc thao tác tương đương. Vì vậy, để đánh giá hiệu năng, hãy xét **mẫu lặp, phiên bản runtime và kiểu dữ liệu**, tránh kết luận chỉ từ sự xuất hiện của toán tử `+`.

## 8. C++: std::string có thể thay đổi

Trong C++, `std::string` quản lý một dãy `char` có thể thay đổi. Các thao tác `append` và `push_back` thêm dữ liệu vào chính đối tượng chuỗi. Khi biết trước tổng độ dài, có thể dùng `reserve`:

~~~cpp
#include <cassert>
#include <string>
#include <vector>

std::string join_parts(const std::vector<std::string>& parts) {
    std::size_t total = 0;
    for (const auto& part : parts) {
        total += part.size();
    }

    std::string result;
    result.reserve(total);

    for (const auto& part : parts) {
        result.append(part);
    }

    return result;
}

int main() {
    assert(join_parts({"ab", "cd", "ef"}) == "abcdef");
}
~~~

Trong mã sản xuất, phép cộng dung lượng cần được kiểm tra để không tràn hoặc vượt giới hạn mà `string` cho phép, đặc biệt nếu các đoạn do người dùng gửi tới.

Đừng nhầm:

| C++ std::string | Ý nghĩa |
| --- | --- |
| `size()` / `length()` | Số phần tử `char` đang thuộc chuỗi |
| `capacity()` | Số phần tử mà buffer có thể chứa trước khi cần mở rộng |
| `reserve(k)` | Yêu cầu dự trữ chỗ cho ít nhất k phần tử; không tăng length |
| `append(part)` | Thêm nội dung `part` ở cuối, làm length tăng |
| `resize(k)` | Thay đổi số phần tử logic thành k |

Một số thư viện C++ có **small string optimization (SSO)** cho chuỗi ngắn; chính sách tăng capacity và cấp phát không được xác định bằng một hệ số cố định cho mọi triển khai. Khi append gây cấp phát lại, **con trỏ, iterator hoặc tham chiếu cũ đến buffer có thể mất hiệu lực**; không nên giữ `data()` rồi tiếp tục mở rộng mà bỏ qua quy tắc hiệu lực.

Phân biệt theo ngôn ngữ: Python `str` và Java `String` bất biến về ngữ nghĩa, còn C++ `std::string` có thể sửa trực tiếp. Cùng cách viết `+=` không bảo đảm cùng chi phí trên mọi kiểu chuỗi.

## 9. Byte và bit: bytearray thay cho nối bytes liên tục

### 9.1. bytes bất biến, bytearray có thể thay đổi

Trong Python, `bytes` là dãy byte bất biến. Nối `packet = packet + chunk` lặp nhiều lần có thể chịu vấn đề sao chép tiền tố tương tự chuỗi bất biến. Nếu nhận nhiều khối nhị phân, `bytearray` cho phép `append` và `extend`:

~~~python
chunks = [b"\x01\x02", b"\x03", b"\x04\x05"]

packet_buffer = bytearray()

for chunk in chunks:
    packet_buffer.extend(chunk)

packet = bytes(packet_buffer)

assert packet == b"\x01\x02\x03\x04\x05"
~~~

Mỗi `extend` với đoạn m byte phải ghi tối thiểu m byte, thời gian O(m) khi buffer còn chỗ; tổng trên nhiều lần thêm với cơ chế tăng trưởng phù hợp là O(L+k). Chỉ gọi `bytes(buffer)` một lần lúc cần kết quả bất biến để không tạo ảnh chụp đầy đủ sau từng đoạn.

### 9.2. Nối bit có thể hiểu theo hai cách

Với dãy `1,0,1,1,0,0,1,0,1`:

- Nối các ký tự để hiển thị: `"".join("1" if b else "0" for b in bits)` cho `"101100101"`.
- Đóng gói thành byte: bit đầu tiên có thể nằm ở bit cao nhất của byte đầu, tám bit đầu thành `10110010`; bit thứ chín vào byte thứ hai `10000000` khi padding bằng 0.

Dữ liệu đóng gói n bit dùng \(\lceil n/8\rceil\) byte dữ liệu; chuỗi gồm n ký tự ASCII `"0"/"1"` có n byte khi mã hóa UTF-8, chưa kể overhead của đối tượng trong RAM. Nói “n bit chiếm n byte” chỉ đúng với *biểu diễn ký tự ASCII*, không đúng với bit đóng gói.

### 9.3. Cài đặt buffer bit tăng trưởng trong Python

Ví dụ dùng quy ước **MSB-first**: bit mới đầu tiên của mỗi byte nằm ở trọng số \(2^7\), bit kế ở \(2^6\), ..., bit cuối ở \(2^0\).

~~~python
class BitBuffer:
    def __init__(self):
        self.data = bytearray()
        self.size_bits = 0

    def append(self, bit):
        if bit not in (0, 1):
            raise ValueError("Bit phải là 0 hoặc 1")

        offset = self.size_bits % 8
        if offset == 0:
            self.data.append(0)

        if bit == 1:
            self.data[-1] |= 1 << (7 - offset)

        self.size_bits += 1

    def get(self, index):
        if not (0 <= index < self.size_bits):
            raise IndexError("Chỉ số bit không hợp lệ")

        byte_index = index // 8
        offset = index % 8
        return (self.data[byte_index] >> (7 - offset)) & 1


bits = BitBuffer()
for bit in [1, 0, 1, 1, 0, 0, 1, 0, 1]:
    bits.append(bit)

assert bits.size_bits == 9
assert bits.data == bytearray([0b10110010, 0b10000000])
assert [bits.get(i) for i in range(9)] == [
    1, 0, 1, 1, 0, 0, 1, 0, 1
]
~~~

Mỗi lần thêm một bit cần số thao tác dịch/che bit hằng số và **nhiều nhất một lần thêm byte**. Với `bytearray` tăng trưởng, chi phí là **O(1) khấu hao/bit** trong mô hình kích thước chỉ số thông thường; khi phải mở rộng vùng bytearray thì một lần riêng lẻ có thể chuyển nhiều byte cũ.

Bất biến của biểu diễn:

1. `size_bits` là số bit **hợp lệ**, khác với số bit tối đa của các byte đang cấp.
2. `len(data) == ceil(size_bits/8)` theo mô hình ví dụ không dự trữ byte logic rỗng.
3. Mọi bit từ 0 tới `size_bits-1` có thể đọc bằng `get`; các bit padding ở byte cuối bằng 0.
4. **Thứ tự bit** trong mỗi byte phải được thống nhất khi ghi/đọc.

Nếu chỉ gửi hai byte `10110010 10000000` mà không gửi độ dài, bên nhận không biết có chính xác chín bit hợp lệ hay một số lượng lớn hơn. Vì thế cần **metadata độ dài bit** hoặc một quy tắc khung dữ liệu tương đương. **Bit order** trong byte và **byte order** khi diễn giải số nguyên nhiều byte là hai quy ước khác nhau.

## 10. So sánh độ phức tạp

Gọi L là tổng đơn vị dữ liệu cuối, k là số lần nối, m là độ dài đoạn mới và n là length trước khi thêm. Bảng giả định chi phí chép một đơn vị là O(1).

| Phương án | Điều kiện | Thời gian | Bộ nhớ và lưu ý |
| --- | --- | --- | --- |
| Nối n ký tự bất biến, chép tiền tố mỗi lần | Một ký tự/lần, chuỗi phẳng mới | **Θ(n²)** tổng | Kết quả Θ(n); nhiều bản sao tạm |
| Nối k đoạn cùng độ dài m, chép tiền tố | L = km | **Θ(kL)** tổng | Chi phí tăng theo số lần lặp |
| Thu thập k đoạn vào list rồi `join` | Kết quả tạo một lần | **O(k+L)** | O(k) tham chiếu và O(L) kết quả, ngoài mảnh đã có |
| Ghi đoạn m vào buffer còn đủ chỗ | n + m ≤ capacity | **O(m)** | Không chép n đơn vị cũ |
| Ghi đoạn m khi phải mở rộng | n + m > capacity | **O(n+m)** xấu nhất | Có thể cấp phát lại và tăng RAM đỉnh |
| Thêm L đơn vị vào buffer tăng tỷ lệ | Tính cả các lần mở rộng | **O(L)** tổng, **O(1) khấu hao/đơn vị** | Buffer có ô dự trữ, tổng số lần chuyển O(L) |
| Nối các byte vào `bytearray` | Thêm k đoạn, tổng L byte | **O(k+L)** | Có thể chuyển buffer khi mở rộng |
| Ghi n bit đóng gói | Tám bit/byte, có metadata | **O(n)** tổng | \(\lceil n/8\rceil\) byte dữ liệu, ngoài overhead |

Các kết luận là giới hạn thuật toán theo mô hình đã nêu. Nếu mỗi đơn vị là đối tượng có phép sao chép đắt đỏ, hoặc chương trình phải mã hóa/giải mã và ghi I/O, hãy tính riêng các chi phí đó. O(1) khấu hao **không** bảo đảm mỗi lần ghi đều nhanh tuyệt đối.

## 11. Bộ nhớ dự trữ, Unicode và độ trễ thực tế

### 11.1. Bộ đệm tăng trưởng sử dụng RAM dự phòng

Để giảm số lần chuyển dữ liệu, buffer thường giữ `capacity > length`. Điều này tăng mức RAM sử dụng so với nội dung logic hiện tại. Nếu tăng theo hệ số cố định và chỉ thêm, capacity là O(length) trong một giai đoạn bình thường; nếu gọi reserve rất lớn hoặc xóa nhiều mà không thu nhỏ, capacity có thể lớn hơn length đáng kể.

Lúc mở rộng, **vùng cũ và vùng mới** có thể cùng tồn tại trước khi thu hồi vùng cũ. Vì thế, đỉnh dùng RAM có thể lớn hơn nhiều so với vùng dữ liệu cuối. Với ứng dụng giới hạn bộ nhớ hoặc có giới hạn độ trễ từng lần ghi, cần xét cả sự kiện cấp phát lại O(n), không chỉ O(1) khấu hao.

### 11.2. Dự trữ trước khi biết kích thước

Nếu biết trước L đơn vị sẽ thêm, một số API cho phép dự trữ đủ chỗ để tránh nhiều lần cấp phát:

- Java: `new StringBuilder(estimatedCapacity)` hoặc `ensureCapacity`.
- C++: `std::string::reserve(L)`.
- Python `list`: không có `list.reserve()` chuẩn; có thể gom mảnh rồi `join`.
- Python `bytearray`: không có cam kết API chung rằng `append` dùng một hệ số growth cố định.

Reserve **không** tạo ra L phần tử logic. Nó cũng không làm cho việc thêm L đơn vị dữ liệu trở thành O(1): ghi L đơn vị vẫn cần ít nhất O(L).

### 11.3. Unicode làm đơn vị đo dễ bị hiểu sai

Ví dụ “độ dài 10 ký tự” có thể khác số byte UTF-8 hoặc số code unit UTF-16, đặc biệt khi có chữ có dấu kết hợp và emoji. Nếu giao thức giới hạn số byte, phải đo số byte **sau mã hóa**; nếu muốn cắt văn bản theo ký tự nhìn thấy, cần phân đoạn Unicode theo grapheme cluster thay vì tùy tiện chia byte.

Một bộ đệm byte tăng trưởng không tự bảo đảm các đoạn được ghép thành UTF-8 hợp lệ. Nếu cắt một ký tự nhiều byte ở giữa, phần lớn các đoạn đơn lẻ không phải chuỗi UTF-8 hoàn chỉnh; cần duy trì quy tắc mã hóa và xử lý streaming decoder/encoder phù hợp.

### 11.4. Có lúc không cần giữ toàn bộ chuỗi

Nếu dữ liệu sinh ra để ghi file, gửi mạng hoặc phát trực tiếp, cân nhắc writer/stream có buffer và **ghi các phần ngay khi sẵn sàng**. Cách này có thể giới hạn bộ nhớ ứng dụng thay vì giữ cả chuỗi L byte trong RAM. Thời gian I/O và khả năng nơi nhận xử lý chậm là các yếu tố riêng, nhưng không tạo lại tiền tố sau từng lượt như mô hình nối immutable phẳng.

## 12. Tình huống thực tế và cách lựa chọn

### 12.1. Sinh báo cáo dài

Một hệ thống xuất hàng trăm nghìn dòng `id,name,score`. Nếu cần một chuỗi kết quả duy nhất trong Python, dùng list + join hoặc StringIO. Nếu cần ghi file, ưu tiên ghi tuần tự bằng writer có buffer.

~~~python
def render_rows(rows):
    pieces = []
    for item_id, name, score in rows:
        pieces.append(f"{item_id},{name},{score}\n")
    return "".join(pieces)


assert render_rows([
    ("001", "An", 8),
    ("002", "Bình", 9),
]) == "001,An,8\n002,Bình,9\n"
~~~

Đây là ví dụ ghép văn bản đơn giản. Với CSV có dấu phẩy, dấu ngoặc kép hoặc xuống dòng trong trường dữ liệu, cần dùng thư viện `csv` để escape đúng; tính đúng định dạng khác với chi phí nối.

### 12.2. Nhận mảnh gói tin nhị phân

Nếu nhận các chunk dữ liệu rời nhau nhưng cần một gói `bytes` cuối:

~~~python
chunks = [b"\xAA", b"\xBB\xCC", b"\xDD"]
buffer = bytearray()

for chunk in chunks:
    buffer.extend(chunk)

packet = bytes(buffer)
assert packet == b"\xAA\xBB\xCC\xDD"
~~~

`bytearray` đóng vai trò bộ đệm tăng trưởng, còn `bytes(buffer)` tạo snapshot bất biến một lần. Nếu giao thức cho phép xử lý theo luồng, không nhất thiết phải gom cả gói trước khi giải mã.

### 12.3. Nối một triệu ký tự trong mô hình sao chép phẳng

Với n = 1.000.000 ký tự và mỗi lần nối phải chép toàn bộ kết quả vừa tạo, tổng dữ liệu được chép là:

\[
\frac{1\,000\,000 \times 1\,000\,001}{2}
= 500\,000\,500\,000
\]

Tức hơn **500 tỷ đơn vị sao chép trong mô hình**, dù kết quả cuối chỉ dài một triệu ký tự. Đây là phép **phân tích lý thuyết**, không phải số đo một phiên bản runtime cụ thể. Với bộ đệm tăng trưởng gấp đôi, tổng số đơn vị cũ phải chuyển nhỏ hơn 2n, cộng n đơn vị mới: công việc có bậc **O(n)**.

### 12.4. Đổi yêu cầu thành chèn giữa văn bản

Nếu ứng dụng chủ yếu **thêm cuối**, buffer tăng trưởng là một lựa chọn mạnh. Nếu phải **chèn/xóa ở đầu hoặc giữa** chuỗi dài rất nhiều lần, biểu diễn chuỗi phẳng thường phải dịch dữ liệu O(n) dù capacity còn dư. Những cấu trúc như **rope** hoặc **piece table** có thể thích hợp hơn cho trình soạn thảo văn bản; đổi lại chúng cần metadata, thao tác phức tạp và có thể phải materialize kết quả phẳng khi xuất.

Liên hệ với các cấu trúc khác: stack dùng mảng động thuận cho push/pop cuối; queue FIFO thường nên dùng deque/ring buffer nếu liên tục lấy đầu; heap nhị phân có thể lưu trên mảng động nhưng vẫn cần sift-up O(log n); bảng băm có thể tái băm theo đợt; đồ thị và cây phục vụ các quan hệ khác với nối văn bản. **Lựa chọn cấu trúc bắt đầu từ thao tác cần tối ưu**, không chỉ từ việc dữ liệu có dạng dãy.

## 13. Những nhầm lẫn phổ biến

**Nhầm 1 — “Một toán tử `+` nên nối chuỗi là O(1).”** Với chuỗi bất biến phẳng, kết quả có thể phải chép a+b đơn vị, tốn O(a+b).

**Nhầm 2 — “Mọi `+=` trên Python đều chắc chắn Θ(n²).”** Một số đường thực thi có tối ưu. Kết luận Θ(n²) là cho mô hình chép lại toàn bộ tiền tố, không phải dự đoán cố định cho mọi CPython.

**Nhầm 3 — “Bộ đệm tăng trưởng có append O(1), kể cả append đoạn dài.”** Thêm m đơn vị cần ít nhất O(m). O(1) khấu hao áp cho **mỗi đơn vị thêm** dưới chính sách tăng trưởng phù hợp.

**Nhầm 4 — “O(1) khấu hao là mọi lần append đều O(1).”** Một lần mở rộng có thể chuyển O(n) phần tử cũ.

**Nhầm 5 — “Tăng capacity từng ô tiết kiệm nên nhanh.”** Nếu mỗi lần mở rộng phải chép toàn bộ dữ liệu, tăng một ô dẫn tới tổng Θ(n²); tăng theo tỷ lệ cho tổng O(n).

**Nhầm 6 — “`join` cũng lặp qua nhiều mảnh nên phải Θ(n²).”** `join` có thể tạo đầu ra một lần với công việc theo số mảnh và tổng độ dài.

**Nhầm 7 — “`reserve(100)` làm chuỗi có 100 ký tự.”** Reserve dự trữ capacity, không tạo thêm phần tử logic.

**Nhầm 8 — “Chuỗi `"0101"` lưu bốn bit.”** Nó là bốn ký tự; bit đóng gói trong byte cần quy ước riêng và có thể tiết kiệm dữ liệu lưu trữ.

**Nhầm 9 — “Hai byte tự cho biết đúng có bao nhiêu bit hợp lệ.”** Byte cuối có thể chứa padding; phải lưu số bit thật hoặc thông tin tương đương.

**Nhầm 10 — “Ký tự luôn là một byte.”** UTF-8 có độ dài biến đổi; byte, code point, code unit và grapheme không đồng nghĩa.

**Nhầm 11 — “Khi đã O(n) thì không cần đo thực tế.”** Cache, cấp phát, bộ nhớ đỉnh, encoding và I/O vẫn ảnh hưởng mạnh tới thời gian chạy.

## 14. Bài tập vận dụng có đáp án gợi ý

### Bài 1. Đếm tổng phần tử được chép

Nối lần lượt `"A"`, `"B"`, `"C"`, `"D"` vào chuỗi bất biến phẳng rỗng. Mỗi lần tạo một bản sao đầy đủ. Tổng số đơn vị đã tạo là bao nhiêu? Với n lần thêm một ký tự thì sao?

**Đáp án:** 1 + 2 + 3 + 4 = **10**. Với n lần, tổng \(\frac{n(n+1)}{2}=\Theta(n^2)\).

### Bài 2. Tính growth theo nhân đôi

Buffer rỗng bắt đầu `capacity=0`. Lần đầu cấp 1, rồi gấp đôi khi đầy. Sau 10 lần thêm một ký tự, size/capacity và tổng số phần tử cũ đã chuyển là bao nhiêu?

**Đáp án:** `size=10`, `capacity=16`. Các lần mở rộng xảy ra ở lần thêm thứ 1, 2, 3, 5, 9; tổng chuyển **0+1+2+4+8=15** phần tử cũ.

### Bài 3. Viết lại bằng join

Cho:

~~~python
words = ["mảng", "động", "tăng", "trưởng"]
result = ""
for word in words:
    result += word + " "
~~~

Hãy tạo kết quả `"mảng động tăng trưởng "` với một lần join.

**Đáp án gợi ý:**

~~~python
words = ["mảng", "động", "tăng", "trưởng"]
result = " ".join(words) + " "
assert result == "mảng động tăng trưởng "
~~~

### Bài 4. Phân tích reserve

Sau `std::string text; text.reserve(1000);`, kích thước logic của chuỗi có bằng 1000 chưa? Nếu cần nối 1000 byte, có còn phải thực hiện công việc O(1000) để ghi các byte không?

**Đáp án:** size vẫn bằng **0**. Reserve chỉ dự trữ chỗ; ghi 1000 byte vẫn cần O(1000) công việc, nhưng tránh phải cấp phát lại do thiếu capacity trong khoảng đã dự trữ.

### Bài 5. Chọn giữa bytes và bytearray

Một chương trình nhận hàng nghìn mảnh `bytes`, cần một `bytes` cuối. Vì sao tích lũy bằng `bytearray.extend` rồi `bytes(buffer)` thường thích hợp hơn vòng lặp `result = result + chunk`?

**Gợi ý:** `bytearray` có vùng dự trữ tăng trưởng nên không phải chép lại toàn bộ tiền tố sau mỗi mảnh khi còn chỗ; chỉ materialize `bytes` kết quả một lần.

### Bài 6. Nối dãy bit có padding

Đóng gói dãy `1,0,1,1,0,0,1,0,1` theo MSB-first và đặt các bit chưa dùng bằng 0. Hai byte là gì? Cần kèm dữ liệu gì để đọc lại chính xác?

**Đáp án:** `10110010` và `10000000`. Cần **độ dài thực bằng 9 bit** và quy ước **MSB-first**; bảy bit 0 cuối chỉ là padding.

### Bài 7. Kiểm tra còn đủ dung lượng

Buffer có `length=6`, `capacity=8`, cần append một đoạn dài 4. Điều kiện `length < capacity` có đủ để ghi cả đoạn chưa?

**Đáp án:** chưa. Còn hai ô, đoạn cần bốn. Phải yêu cầu `length + m ≤ capacity` sau khi kiểm tra an toàn tràn số; trường hợp này cần mở rộng trước khi chép.

### Bài 8. Thiết kế ghi nhật ký không giới hạn

Dịch vụ tạo log liên tục, không cần giữ tất cả trong RAM và có thể ghi lần lượt xuống file. Bạn sẽ dùng một chuỗi ngày càng dài hay writer có buffer giới hạn? Nêu chi phí quan trọng.

**Gợi ý:** writer có buffer giới hạn giúp tránh RAM tăng theo tổng log. Vẫn cần xét thông lượng I/O, việc flush, lỗi ghi và khả năng phía nhận xử lý chậm.

## 15. Tổng kết

**Nối nhiều lần** chỉ hiệu quả khi cách biểu diễn dữ liệu phù hợp với kiểu thao tác:

- **Chuỗi bất biến phẳng, mỗi lần tạo bản sao tiền tố:** nối n lần từng ký tự có thể tốn **Θ(n²)** tổng thời gian, dù kết quả cuối chỉ dài n.
- **Bộ đệm tăng trưởng:** duy trì bất biến `0 ≤ length ≤ capacity`; khi đủ chỗ, thêm m đơn vị tốn O(m); khi mở rộng có thể O(length+m). Với capacity tăng theo tỷ lệ, tổng n lần thêm đơn vị là **O(n)**, hay **O(1) khấu hao/đơn vị**.
- **API theo ngôn ngữ:** dùng `join` hoặc `StringIO` khi xây văn bản Python, `StringBuilder` cho Java, `std::string::append` và `reserve` cho C++, `bytearray` cho nhiều mảnh byte.
- **Dãy bit đóng gói:** một buffer byte tăng trưởng có thể lưu n bit trong \(\lceil n/8\rceil\) byte dữ liệu, nhưng cần lưu độ dài bit và thống nhất thứ tự bit.

Trước khi chọn cách nối, hãy xác định **số lần thêm**, **kích thước mỗi đoạn**, **độ dài cuối có biết trước không**, **có chèn/xóa ở giữa không**, **đơn vị đo là byte hay ký tự**, và **có cần giữ toàn bộ kết quả trong RAM không**. Bất biến bộ đệm, chi phí khấu hao và giới hạn bộ nhớ là cơ sở để lựa chọn đúng.
