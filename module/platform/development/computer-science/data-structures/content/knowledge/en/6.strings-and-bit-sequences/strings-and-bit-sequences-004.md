# Chuỗi khả biến, bất biến và bộ đệm xây dựng chuỗi

Trong chương **Chuỗi và dãy bit** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, một chuỗi ký tự không chỉ là văn bản để hiển thị. Chuỗi còn là cấu trúc dữ liệu dùng để lưu khóa tra cứu, nhãn của đỉnh đồ thị, đường dẫn, biểu thức, thông điệp và dữ liệu được mã hóa. Khi thiết kế chương trình, ta cần biết một thao tác “thêm ký tự” thực sự **sửa vùng lưu trữ cũ** hay **tạo một chuỗi mới**, và chi phí tích lũy khi lặp lại thao tác đó.

Bài học tập trung vào ba khái niệm:

- **Chuỗi bất biến (immutable string):** nội dung của đối tượng chuỗi không thay đổi sau khi tạo; những thao tác có vẻ sửa nội dung trả về giá trị/đối tượng mới.
- **Chuỗi khả biến (mutable string / mutable character sequence):** nội dung có thể sửa tại chỗ thông qua một API phù hợp, với những ràng buộc về kích thước và vị trí.
- **Bộ đệm xây dựng chuỗi (string builder / buffer):** tích lũy các mảnh văn bản trong vùng nhớ có thể mở rộng hoặc trong một tập các mảnh, rồi xuất ra chuỗi kết quả khi cần.

Các mô hình này liên quan trực tiếp tới bất biến (*invariant*), chi phí thời gian và bộ nhớ, cách cấp phát của mảng động, cơ chế tham chiếu, và lựa chọn cấu trúc phù hợp. Ta sẽ minh họa bằng Python và Java, đồng thời chỉ ra những điểm khác nhau giữa **ký tự, mã Unicode và byte**.

## 1. Chuỗi được biểu diễn như thế nào?

Về mặt trừu tượng, một chuỗi là một dãy đơn vị văn bản có thứ tự:

```text
Chuỗi: "DATA"
Vị trí:  0   1   2   3
Đơn vị:  D   A   T   A
```

Tuy nhiên, trong bộ nhớ, chuỗi có thể được biểu diễn theo nhiều cách:

- Một **vùng liên tiếp** chứa các đơn vị mã (*code units*) hoặc byte.
- Một đối tượng có thông tin về độ dài, cách mã hóa và vùng dữ liệu.
- Một chuỗi kết hợp các **mảnh** hoặc cấu trúc **rope** để giảm sao chép trong một số tác vụ chỉnh sửa.
- Một đối tượng builder dùng bộ đệm có khả năng mở rộng, hoặc một tập mảnh sẽ được ghép khi xuất kết quả.

**Không được suy từ khái niệm “string” rằng mọi ngôn ngữ có cùng cách lưu, cùng chi phí `length`, `substring`, `append` hoặc cùng đơn vị đếm.** Các ví dụ Big-O trong bài phải đi kèm mô hình triển khai và API cụ thể.

### 1.1. Các đơn vị dễ nhầm

| Đơn vị | Ý nghĩa | Ví dụ |
|---|---|---|
| **Byte** | Một đơn vị dữ liệu 8 bit trong môi trường thông dụng. | Văn bản UTF-8 được mã hóa thành dãy byte. |
| **Unicode code point** | Giá trị mã được gán cho một ký tự hoặc dấu trong chuẩn Unicode. | Chữ `á` có thể là một code point U+00E1. |
| **Code unit** | Đơn vị của một dạng mã hóa, như byte trong UTF-8 hoặc đơn vị 16 bit của UTF-16. | Một code point ngoài BMP dùng hai code unit UTF-16 (surrogate pair). |
| **Grapheme cluster** | Một đơn vị người đọc thường nhận là một “ký tự” trên màn hình; có thể gồm nhiều code point. | `a` kết hợp với dấu sắc U+0301 thường hiển thị thành một chữ có dấu. |

Ví dụ Python:

```python
precomposed = "á"      # U+00E1: một Unicode code point.
decomposed = "a\u0301"  # U+0061 và U+0301: hai code point.

print(len(precomposed))             # 1
print(len(decomposed))              # 2
print(precomposed == decomposed)    # False
print(len(precomposed.encode("utf-8")))  # 2 byte
print(len(decomposed.encode("utf-8")))   # 3 byte
```

Hai chuỗi có thể hiển thị gần như giống nhau nhưng có cấu trúc mã khác nhau. Python `len(str)` đếm code point theo mô hình `str`, **không đếm số grapheme cluster hiển thị**. Trong Java, `String.length()` và `StringBuilder.length()` dùng số **UTF-16 code unit**; một ký tự được biểu diễn bằng cặp surrogate sẽ làm độ dài tăng hai đơn vị.

Vì vậy, trước khi thiết kế builder hay tính capacity, phải làm rõ đang đo **byte, code unit, code point hay grapheme**. Mỗi loại đáp ứng một nhu cầu khác nhau.

## 2. Chuỗi bất biến: thay đổi là tạo giá trị mới

Python `str` và Java `String` là những ví dụ quen thuộc của chuỗi **bất biến**. Khi đối tượng được tạo, nội dung logic của nó không thể bị sửa qua API của kiểu đó.

```python
name = "An"
alias = name

name = name + "h"       # Tạo giá trị "Anh" và gán lại tên name.

print(name)            # Anh
print(alias)           # An
```

`alias` vẫn giữ giá trị `"An"`. Phép gán lại `name` không sửa chuỗi mà `alias` đang tham chiếu.

Tương tự, không thể sửa ký tự thứ nhất bằng phép gán chỉ số:

```python
word = "DATA"
# word[0] = "d"        # TypeError: str không hỗ trợ gán theo chỉ số.
updated = "d" + word[1:]
print(word)            # DATA
print(updated)         # dATA
```

Việc sử dụng lát cắt và nối chuỗi trong `updated` tạo ra một kết quả mới. Nếu chuỗi cũ có `n` đơn vị dữ liệu, tạo một bản mới cùng cỡ thường cần **O(n) thời gian** để chép hoặc xử lý nội dung và **O(n) bộ nhớ cho kết quả** trong mô hình chuỗi phẳng. Một runtime khác có thể dùng chia sẻ, rope hoặc tối ưu hóa để giảm một phần công việc; không được áp dụng kết luận cho mọi triển khai nếu chưa biết biểu diễn thực tế.

### 2.1. Ưu điểm của chuỗi bất biến

- **Dễ chia sẻ:** nhiều thành phần có thể dùng cùng giá trị mà không lo bên khác sửa nội dung tại chỗ.
- **Dễ suy luận:** khi truyền một chuỗi vào hàm, giá trị mà đối tượng đó đại diện không thay đổi do hàm khác sửa nó.
- **Phù hợp làm khóa:** giá trị bất biến giúp duy trì quan hệ bằng nhau và băm ổn định trong bảng băm, với điều kiện hàm băm/so sánh được cài đặt nhất quán.
- **Phù hợp cho snapshot:** giữ tham chiếu tới chuỗi hiện tại là đủ để bảo toàn nội dung cũ của chính chuỗi đó.
- **Hỗ trợ thiết kế hàm thuần:** hàm nhận chuỗi và trả chuỗi mới có thể tránh các tác dụng phụ liên quan đến sửa dữ liệu đầu vào.

Nhưng bất biến **không có nghĩa mọi thao tác đều O(1)**. Tạo chuỗi mới dài `n` thường phải cấp phát hoặc ghi một lượng dữ liệu tỷ lệ với `n`.

### 2.2. Bất biến và phép gán lại là hai khái niệm khác nhau

Trong Python:

```python
text = "a"
text += "b"
print(text)  # ab
```

Ký hiệu `+=` khiến thao tác trông như thêm ký tự vào chính đối tượng. Về **ngữ nghĩa**, giá trị chuỗi ban đầu vẫn bất biến; tên `text` được ràng buộc với kết quả nối mới. Không nên dùng `is` để đoán runtime có tối ưu bộ nhớ trong một trường hợp nào đó. Ngữ nghĩa bất biến không đổi dù trình thông dịch có tối ưu cách thực thi phép nối.

Trong Java:

```java
String left = "A";
String alias = left;
left = left + "B";

System.out.println(left);   // AB
System.out.println(alias);  // A
```

`String` không sửa tại chỗ. Tuy nhiên, việc thực hiện nối chuỗi trong Java có thể được trình biên dịch và runtime tối ưu bằng nhiều cơ chế; ta vẫn cần phân biệt **ngữ nghĩa của String** với **chi phí thực tế của chương trình**.

## 3. Chuỗi khả biến: sửa cùng đối tượng qua nhiều tham chiếu

Một chuỗi khả biến cho phép cập nhật nội dung của đối tượng hiện có, chẳng hạn thay một ký tự, xóa một khoảng hoặc thêm vào cuối. Ví dụ `StringBuilder` trong Java:

```java
StringBuilder builder = new StringBuilder("A");
StringBuilder alias = builder;

builder.append("B");
System.out.println(alias.toString()); // AB

alias.setCharAt(0, 'X');
System.out.println(builder.toString()); // XB
```

Cả `builder` và `alias` cùng tham chiếu đến một `StringBuilder`. Vì vậy, một thay đổi ở nơi này có thể quan sát từ nơi kia: đây là **bí danh tham chiếu (aliasing)**. Tính khả biến rất tiện để tích lũy dữ liệu nhưng cần quy định rõ ai được sửa đối tượng chung.

Một cấu trúc khả biến cần bảo đảm các **bất biến dữ liệu**. Với builder dựa trên mảng động, bất biến cơ bản là:

```text
0 <= length <= capacity
Các vị trí [0, length) biểu diễn nội dung hiện tại.
Các vị trí [length, capacity) chưa thuộc nội dung logic.
```

Các thao tác `append`, `insert`, `delete` và `replace` phải duy trì điều kiện đó. Nếu nội dung gồm mã Unicode, thuật toán cũng cần tôn trọng cách biểu diễn code unit khi cắt, duyệt và ghi.

### 3.1. Bộ nhớ dùng chung tạo tác dụng phụ

Ví dụ Python với dãy byte khả biến `bytearray`:

```python
data = bytearray(b"AB")
alias = data

data[0] = ord("X")
alias.append(ord("C"))

print(data)   # bytearray(b'XBC')
print(alias)  # bytearray(b'XBC')
print(data is alias)  # True
```

`bytearray` là dãy **byte** khả biến, không phải `str` Unicode. Nó phù hợp với dữ liệu nhị phân hoặc văn bản **đã mã hóa thành byte**. Ghi tùy ý một byte vào giữa mã UTF-8 có thể làm hỏng chuỗi byte mã hóa; cần phân biệt tính hợp lệ của byte buffer và tính hợp lệ của văn bản khi giải mã.

Nếu cần bảo toàn bản cũ, hãy tạo bản sao thích hợp:

```python
data = bytearray(b"AB")
snapshot = bytes(data)  # Giá trị bytes bất biến.

data.append(ord("C"))
print(snapshot)         # b'AB'
print(data)             # bytearray(b'ABC')
```

Ở đây `bytes` bất biến theo ngữ nghĩa. Một số runtime có thể tái sử dụng giá trị `bytes` khi đầu vào vốn đã là `bytes`; ví dụ dùng `bytearray` làm nguồn tạo ra snapshot có nội dung độc lập với các lần sửa sau của `bytearray`.

## 4. Tại sao nối chuỗi lặp lại có thể thành O(n²)?

Giả sử cần dựng một chuỗi gồm `n` ký tự, mỗi lần thêm đúng một ký tự vào cuối. Một cách viết đơn giản là:

```python
result = ""
for _ in range(n):
    result = result + "x"
```

**Trong mô hình ngây thơ mỗi phép nối tạo chuỗi phẳng mới và chép toàn bộ phần trước**, các lần nối cần ghi lần lượt:

```text
Lần 1:  "x"                  1 ký tự
Lần 2:  "xx"                 2 ký tự
Lần 3:  "xxx"                3 ký tự
...
Lần n:  "x" lặp n lần        n ký tự
```

Số ký tự phải ghi vào các chuỗi kết quả cộng dồn là:

\[
1 + 2 + \dots + n = \frac{n(n+1)}{2} = \Theta(n^2).
\]

Dù giá trị cuối chỉ có `n` ký tự, cách thực hiện này có thể tạo ra tổng công **Θ(n²)**. Đây là cùng dạng tổng chi phí như mảng động tăng capacity **từng đơn vị** và phải sao chép toàn bộ dữ liệu cũ sau mỗi lần mở rộng.

**Phạm vi của kết luận:** Python/Java hoặc runtime khác có thể tối ưu một số trường hợp nối chuỗi (ví dụ tái sử dụng vùng nhớ, gộp biểu thức, sử dụng builder nội bộ). Vì vậy, không nên khẳng định mọi đoạn `+=` ở mọi phiên bản trình thông dịch chắc chắn mất Θ(n²) khi chạy thực tế. Điều được chứng minh là **nếu mỗi bước phải sao chép toàn bộ tiền tố vào kết quả phẳng mới**, tổng công có bậc hai. Một thuật toán cần hiệu năng ổn định nên dùng cơ chế xây dựng chuỗi phù hợp thay vì phụ thuộc vào tối ưu không được đặc tả.

### 4.1. Nối các mảnh có độ dài không đều

Nếu có `k` mảnh có độ dài `\ell_1, \ell_2, \ldots, \ell_k`, tổng độ dài cuối là:

\[
L = \sum_{i=1}^{k} \ell_i.
\]

Khi tạo **một chuỗi phẳng mới ở mỗi bước**, tổng lượng nội dung kết quả phải ghi là:

\[
\sum_{i=1}^{k} \left(\sum_{j=1}^{i}\ell_j\right).
\]

Tổng này có thể đạt **O(kL)** và gần với trường hợp xấu đó khi các mảnh cùng cỡ. Nếu mỗi mảnh chỉ có một ký tự thì `k = L = n`, thu được Θ(n²). Điều cần đo không chỉ là **số lần nối**, mà còn là **độ dài tiền tố bị xử lý lại**.

### 4.2. So sánh với một lần nối

Một phép nối duy nhất của hai chuỗi phẳng có độ dài `a` và `b` thường mất O(a + b) thời gian và O(a + b) bộ nhớ kết quả. **Một lần nối O(n) không có gì sai** nếu ứng dụng chỉ cần thực hiện một lần. Chi phí bậc hai xuất hiện khi lặp lại nhiều lần và sao chép đi sao chép lại nội dung đã có.

## 5. Bộ đệm xây dựng chuỗi giải quyết điều gì?

Một **string builder** gom thay đổi vào một đối tượng tích lũy, trì hoãn việc tạo chuỗi cuối cùng cho đến khi cần. Có hai chiến lược phổ biến:

1. **Bộ đệm ký tự/byte có thể mở rộng:** giữ `length` và `capacity`, thêm dữ liệu vào vùng còn trống; khi đầy thì tăng capacity theo chính sách hợp lý.
2. **Tập các mảnh (chunks):** lưu các mảnh chưa ghép, sau đó tính tổng độ dài và xuất kết quả thành một chuỗi mới bằng một bước kết hợp.

Hai chiến lược đều nhằm tránh sao chép **toàn bộ tiền tố đã tích lũy** sau mỗi lần thêm.

### 5.1. Builder dựa trên mảng động

Hình dung builder lưu chuỗi `"DATA"` rồi nhận thêm `"!"`:

```text
length = 4, capacity = 8
Buffer: [ D | A | T | A | - | - | - | - ]

append("!")
length = 5, capacity = 8
Buffer: [ D | A | T | A | ! | - | - | - ]

toString() → "DATA!"
```

Khi còn đủ chỗ, thêm một mảnh dài `m` chỉ cần ghi `m` đơn vị vào cuối: O(m) trong mô hình bộ đệm liên tiếp. Khi hết chỗ, builder có thể tăng capacity, chép nội dung cũ rồi ghi mảnh mới. Nếu capacity tăng theo **hệ số lớn hơn 1**, tổng công sao chép khi xây `L` đơn vị nội dung từ rỗng là O(L), và tổng công ghi các mảnh cũng là O(L).

Do đó, **toàn bộ quá trình tích lũy có thể đạt O(L) thời gian**, tính theo độ dài kết quả; việc gọi `toString()` cuối cùng thường phải tạo giá trị chuỗi bất biến tương ứng với O(L) thời gian và bộ nhớ kết quả trong mô hình phẳng. Tổng vẫn **O(L)** về thời gian. Bộ nhớ thường O(L) cho builder và O(L) cho chuỗi kết quả tại thời điểm cả hai cùng tồn tại.

### 5.2. Vì sao chính sách tăng capacity quan trọng?

Giả sử builder ban đầu rỗng, mỗi lần đầy chỉ tăng thêm **một ô**, đồng thời phải cấp phát lại và chép toàn bộ nội dung cũ:

```text
Thêm ký tự thứ 1: sao chép 0 ký tự cũ.
Thêm ký tự thứ 2: sao chép 1 ký tự cũ.
Thêm ký tự thứ 3: sao chép 2 ký tự cũ.
...
Thêm ký tự thứ L: sao chép L - 1 ký tự cũ.
```

Tổng công sao chép là `L(L - 1)/2 = Θ(L²)`. Một builder có API `append` **chưa đủ để bảo đảm O(L)** nếu triển khai quản lý vùng chứa kém. Cơ chế tăng dung lượng theo hệ số, cấp phát trước, hoặc phương án giữ các mảnh là phần quan trọng của độ phức tạp.

Với tăng capacity gấp đôi, tổng kích thước buffer cũ phải chép có dạng:

\[
1 + 2 + 4 + 8 + \cdots < 2L.
\]

Vì vậy, xây `L` ký tự với chiến lược tăng ×2 có tổng công sao chép O(L); mỗi lần `append` một ký tự có chi phí **O(1) khấu hao**, dù một lần đặc biệt khi buffer đầy có thể tốn O(L).

### 5.3. Bất biến không phải chi phí thấp trong mọi thao tác

Builder tối ưu chủ yếu cho **thêm ở cuối**. Chèn ở đầu hoặc giữa một bộ đệm liên tiếp có thể phải dịch các đơn vị phía sau:

```text
Ban đầu: [ A | B | C | D ]
insert(0, "X") →
         [ X | A | B | C | D ]  (phải dời A, B, C, D)
```

Một lần chèn đầu có thể O(L). Thực hiện `L` lần chèn đầu liên tiếp vẫn có thể Θ(L²) tổng thời gian, dù builder tăng capacity tốt. Với bài toán chỉnh sửa ngẫu nhiên trên văn bản rất dài, cấu trúc kiểu **rope**, **piece table** hoặc **gap buffer** có thể đáng cân nhắc; chi phí chính xác phụ thuộc cách hiện thực và vị trí thao tác.

## 6. Python: gom mảnh bằng danh sách rồi join

Trong Python, `str` là bất biến và không có `StringBuilder` trong thư viện chuẩn với API giống Java. Một cách thông dụng để dựng văn bản gồm nhiều mảnh là **gom các `str` vào list, sau đó gọi `str.join` một lần**.

```python
def build_report(rows: list[tuple[str, int]]) -> str:
    parts: list[str] = []

    parts.append("Báo cáo điểm\n")
    for student, score in rows:
        parts.append(f"- {student}: {score}\n")

    return "".join(parts)


data = [("An", 9), ("Bình", 8), ("Chi", 10)]
print(build_report(data))
```

Kết quả:

```text
Báo cáo điểm
- An: 9
- Bình: 8
- Chi: 10
```

`parts.append(...)` thêm **tham chiếu đến từng mảnh chuỗi**, thường O(1) khấu hao mỗi lần với `list` Python. Những chuỗi mảnh không bị sao chép toàn bộ vào một chuỗi tiền tố lớn ngay trong vòng lặp.

Khi gọi `"".join(parts)`, Python tạo chuỗi kết quả theo thứ tự các mảnh. Nếu có `k` mảnh với tổng `L` code point trong kết quả, công dựng danh sách và ghép thường được phân tích là **O(k + L) thời gian**, cộng chi phí tạo từng mảnh bằng nội suy/định dạng; bộ nhớ thêm gồm O(k) tham chiếu của list và O(L) cho chuỗi kết quả. Các chuỗi mảnh hiện có cũng chiếm dung lượng riêng.

### 6.1. Dùng ký tự phân tách

`str.join` sẽ thêm **separator giữa các mảnh**, không tự thêm ở đầu hay cuối:

```python
names = ["An", "Bình", "Chi"]

print(", ".join(names))  # An, Bình, Chi
print("\n".join(names))  # Ba dòng, không tự thêm newline cuối.
print("".join(names))    # AnBìnhChi
```

Nếu đầu vào gồm số nguyên, cần chuyển chúng thành chuỗi trước:

```python
numbers = [3, 7, 11]
text = ", ".join(str(n) for n in numbers)
print(text)  # 3, 7, 11
```

Không dùng `sum(parts, "")` để nối chuỗi: đối với `str`, Python không cho dùng `sum` để nối chuỗi và gợi ý `join`; ngay cả ở những API cho phép cộng lặp, kiểu dựng tiền tố mới có thể tốn nhiều công.

### 6.2. Các mảnh có thể chứa bí danh đến đối tượng khả biến không?

Một `list[str]` chứa tham chiếu tới các **chuỗi bất biến**. Nếu nơi khác gán lại tên đang trỏ tới một mảnh, nội dung đã đưa vào `parts` không tự đổi:

```python
piece = "A"
parts = [piece]

piece = "B"  # Gán lại tên piece.
print("".join(parts))  # A
```

Ngược lại, nếu lưu **`bytearray` khả biến** trong một tập mảnh và trì hoãn việc đọc/chuyển thành byte, một nơi khác có thể sửa bytearray trước lúc ghép. Khi đó đầu ra phụ thuộc thời điểm đọc. Nếu cần snapshot, hãy chuyển thành `bytes` hoặc sao chép phần dữ liệu phù hợp ở đúng ranh giới.

## 7. Python: StringIO cho API ghi liên tục

Khi code đã làm việc theo dạng “ghi từng phần vào một luồng văn bản”, `io.StringIO` có API thuận tiện:

```python
from io import StringIO

stream = StringIO()
stream.write("Xin chào")
stream.write(", ")
stream.write("cấu trúc dữ liệu!")

result = stream.getvalue()
print(result)  # Xin chào, cấu trúc dữ liệu!
stream.close()
```

`StringIO` quản lý một bộ đệm văn bản trong bộ nhớ và xuất nội dung dưới dạng `str`. Nó phù hợp cho việc kết hợp đầu ra từ nhiều hàm có API `write`, chẳng hạn xuất CSV đơn giản, dựng bản ghi, hoặc tổng hợp văn bản.

Không cần giả định rằng **mọi** thao tác bên trong `StringIO` luôn O(1) hoặc mọi lần `getvalue()` luôn sao chép theo cùng cách ở mọi phiên bản runtime. Với một lần tích lũy và một lần lấy kết quả, nó là một lựa chọn hợp lý. Nếu gọi `getvalue()` sau **mỗi** lần ghi và xử lý toàn bộ tiền tố nhiều lần, chương trình có thể lại thực hiện công việc tỷ lệ tổng các độ dài tiền tố, làm mất lợi ích của cách gom.

Một mô hình dùng phổ biến:

```python
from io import StringIO

def render_lines(items: list[str]) -> str:
    output = StringIO()
    for item in items:
        output.write(item)
        output.write("\n")
    return output.getvalue()

assert render_lines(["A", "B"]) == "A\nB\n"
```

**Nên chọn `join` hay `StringIO`?** `join` rõ ràng khi đã có danh sách hoặc iterator các mảnh. `StringIO` phù hợp khi nhiều chỗ cần `write` tuần tự. Để quyết định theo hiệu năng thực tế, đo với số lượng và kích thước mảnh đại diện.

## 8. Java: String, StringBuilder và StringBuffer

Java cung cấp các API thể hiện rất rõ ba ý tưởng: `String` bất biến, `StringBuilder` khả biến để xây chuỗi, và `StringBuffer` có phương thức được đồng bộ hóa.

```java
public class StringBuildingDemo {
    public static void main(String[] args) {
        String original = "A";
        String alias = original;
        String next = original + "B";

        System.out.println(original); // A
        System.out.println(alias);    // A
        System.out.println(next);     // AB

        StringBuilder builder = new StringBuilder(16);
        builder.append("A");
        builder.append("B");

        String snapshot = builder.toString();
        builder.append("C");

        System.out.println(builder.toString()); // ABC
        System.out.println(snapshot);           // AB
    }
}
```

**Điểm then chốt:**

- `String` không có thao tác công khai để thay ký tự tại chỗ; phép nối tạo giá trị chuỗi mới về mặt ngữ nghĩa.
- `StringBuilder.append(...)` thay đổi **builder hiện có**. Hai tham chiếu đến cùng builder sẽ nhìn thấy nội dung mới.
- `toString()` tạo kết quả `String` bất biến theo ngữ nghĩa. Sau đó sửa builder không làm `snapshot` thay đổi.
- `StringBuilder` **không được thiết kế để nhiều luồng sửa cùng lúc mà không đồng bộ**. `StringBuffer` cung cấp các phương thức có đồng bộ, nhưng việc dùng riêng một phương thức đồng bộ không tự làm nguyên tử một chuỗi thao tác phức tạp gồm nhiều bước.

### 8.1. Dự trữ capacity khi biết độ dài dự kiến

`StringBuilder` cho phép chỉ định capacity ban đầu:

```java
StringBuilder output = new StringBuilder(1_000);
for (int i = 0; i < 100; i++) {
    output.append("ID").append(i).append('\n');
}
String result = output.toString();
```

Capacity ban đầu có thể giảm lần mở rộng nếu ước lượng sát số **UTF-16 code unit** của kết quả. Tuy nhiên, `new StringBuilder(1_000)` **không tạo sẵn 1.000 ký tự nội dung**; nó chỉ tạo khả năng chứa. `length()` vẫn bằng 0 trước khi thêm.

Cũng cần phân biệt `StringBuilder.length()` với số grapheme cluster của văn bản. Nếu ứng dụng giới hạn “100 ký tự hiển thị” theo góc nhìn người dùng, không thể dựa trực tiếp vào `length()` UTF-16 để thực hiện đúng yêu cầu.

### 8.2. Chèn giữa có thể vẫn chậm

`StringBuilder.insert(0, text)` có thể phải dịch toàn bộ nội dung sau vị trí chèn. Bởi vậy, `n` lần chèn đầu với các mảnh có độ dài nhỏ vẫn có thể mất Θ(n²). **StringBuilder tối ưu việc nối nhiều mảnh ở cuối**, chứ không bảo đảm mọi kiểu chỉnh sửa chuỗi đều O(1).

## 9. Dãy byte, dãy bit và chuỗi văn bản là ba lớp khác nhau

Chương học gồm cả **chuỗi và dãy bit**, nên cần tách biệt:

- **Chuỗi văn bản:** dãy code point hoặc code unit theo cách biểu diễn của ngôn ngữ; dùng để xử lý ký tự và ngôn ngữ tự nhiên.
- **Dãy byte:** các giá trị nguyên 0–255; thường là kết quả mã hóa văn bản hoặc dữ liệu nhị phân.
- **Dãy bit:** chuỗi các giá trị 0/1, có thể được đóng gói vào byte, từ máy hoặc kiểu bitset để tiết kiệm bộ nhớ.

Trong Python:

```python
text = "Cà phê"

encoded: bytes = text.encode("utf-8")
editable: bytearray = bytearray(encoded)

print(type(text).__name__)      # str
print(type(encoded).__name__)   # bytes
print(type(editable).__name__)  # bytearray

assert encoded.decode("utf-8") == text
```

`str` và `bytes` bất biến. `bytearray` khả biến và hỗ trợ thêm byte cuối bằng `append`/`extend`. Nhưng thao tác thêm **một byte** chưa chắc tương ứng với thêm **một ký tự Unicode**: ví dụ `"à"` chiếm nhiều byte trong UTF-8.

### 9.1. Ví dụ xây dãy bit bằng bytearray

Giả sử lưu tám cờ trạng thái vào một byte. Ta có thể bật/tắt bit bằng phép toán bit:

```python
flags = bytearray([0b00001111])  # Một byte, bốn bit thấp đang bật.

flags[0] |= 1 << 6               # Bật bit thứ 6.
print(f"{flags[0]:08b}")         # 01001111

flags[0] &= ~(1 << 2)            # Tắt bit thứ 2.
print(f"{flags[0]:08b}")         # 01001011

frozen = bytes(flags)            # Snapshot byte bất biến.
flags[0] = 0
print(f"{frozen[0]:08b}")        # 01001011
```

Đối với `N` cờ chỉ cần 1 bit mỗi cờ, một cấu trúc bitset đóng gói có thể cần khoảng `ceil(N / 8)` byte dữ liệu cho các bit, cộng metadata/overhead. Nếu dùng một byte cho mỗi cờ, phần dữ liệu có thể lớn hơn khoảng tám lần. Chọn biểu diễn nào phụ thuộc thao tác như truy cập theo chỉ số, thêm/xóa bit, tìm bit đang bật và độ phức tạp mã triển khai.

**Không áp dụng mù quáng phép xử lý byte cho UTF-8.** Thay byte tùy ý có thể làm chuỗi mã hóa không hợp lệ; những thao tác văn bản cần xử lý đúng ranh giới code point hoặc grapheme khi đặc tả yêu cầu.

## 10. Bảng chi phí thời gian và bộ nhớ

Gọi `L` là tổng độ dài dữ liệu được xây, `k` là số mảnh đưa vào. Bảng dưới dùng các mô hình **chuỗi phẳng** và **builder dựa trên buffer tăng theo hệ số**; không phải cam kết cho mọi ngôn ngữ.

| Thao tác / biểu diễn | Thời gian | Bộ nhớ phụ trợ hoặc kết quả | Điều kiện |
|---|---:|---:|---|
| Đọc phần tử theo chỉ số của chuỗi phẳng có truy cập ngẫu nhiên | Thường O(1) theo đơn vị lưu trữ | O(1) | Phải biết API đánh chỉ số theo byte, code unit hay code point; có biểu diễn cần giải mã khi truy cập. |
| Nối **một lần** hai chuỗi phẳng dài `a` và `b` | O(a + b) | O(a + b) cho kết quả mới | Giả định tạo chuỗi mới và chép nội dung. |
| Nối lặp `n` lần, mỗi lần tạo bản phẳng mới và thêm 1 ký tự | Θ(n²) tổng | O(n) cho kết quả cuối; có thể cao hơn ở đỉnh do bản cũ/mới cùng tồn tại | Tổng dữ liệu **đã cấp phát/ghi qua thời gian** Θ(n²) trong mô hình này. |
| Builder thêm từng ký tự, buffer tăng capacity theo hệ số | O(n) tổng; O(1) khấu hao mỗi ký tự | O(n) buffer hiện hành | Một lần mở rộng vẫn có thể O(n). |
| Builder thêm `k` mảnh, tổng `L` đơn vị | O(k + L) trong mô hình có overhead O(1)/mảnh | O(L) buffer và metadata | Không tính trước chi phí tạo từng mảnh nguồn. |
| Python `list.append` các mảnh rồi `"".join(parts)` | O(k + L) tổng, sau khi mảnh sẵn có | O(k) tham chiếu list và O(L) kết quả | Mảnh phải là `str`; các chuỗi nguồn vẫn tồn tại tới khi hết tham chiếu. |
| Xuất chuỗi phẳng từ builder | Thường O(L) | O(L) giá trị kết quả | Có thể đồng thời tồn tại buffer và kết quả. |
| Chèn đầu/giữa builder lưu liên tiếp | O(L) trong trường hợp xấu nhất | Thường O(1) ngoài nhu cầu tăng buffer | Dịch nội dung phía sau vị trí chèn. |
| Sao chép `bytearray` dài `L` thành `bytes` | O(L) theo mô hình sao chép | O(L) snapshot | Sau sao chép, sửa bytearray không đổi snapshot. |

### 10.1. Bộ nhớ đỉnh khác tổng lượng cấp phát

Trong phép nối ngây thơ, tại một lần nối có thể cùng tồn tại chuỗi cũ và chuỗi mới. Nếu chúng dài cỡ `L`, bộ nhớ đỉnh của một bước có thể O(L), trong khi **tổng số byte hoặc code unit được cấp phát/ghi qua cả chuỗi thao tác** có thể Θ(L²).

Với builder tăng theo hệ số, buffer có thể chứa các ô dự phòng. Khi mở rộng, buffer cũ và buffer mới có thể tạm cùng tồn tại, rồi khi xuất kết quả còn thêm chuỗi bất biến. Vì vậy, bộ nhớ đỉnh thường vẫn O(L) nhưng có hệ số khác đáng kể. **Big-O của bộ nhớ đỉnh không thể suy từ tổng thời gian cấp phát**, và ngược lại.

## 11. Chọn phương án theo tình huống thực tế

### 11.1. Chỉ ghép vài chuỗi cố định

```python
full_name = first_name + " " + last_name
```

Với vài mảnh và kết quả ngắn, cách viết rõ ràng này thường đủ tốt. Không cần builder chỉ vì xuất hiện dấu `+`. Chi phí phát sinh chủ yếu khi phép nối nằm trong vòng lặp dài hoặc trên chuỗi lớn phải xử lý lại nhiều lần.

### 11.2. Xuất báo cáo từ hàng chục nghìn bản ghi

Dùng `parts.append(...)` và `"".join(parts)` hoặc `StringIO.write(...)`, vì số mảnh có thể lớn và tổng độ dài `L` cần được xử lý hiệu quả. Nếu dữ liệu cực lớn và không cần giữ toàn bộ văn bản trong RAM, cân nhắc **ghi trực tiếp ra file/luồng** theo từng phần để giới hạn bộ nhớ. Khi đó tổng thời gian còn phụ thuộc I/O và bộ đệm của đích ghi.

### 11.3. Sinh truy vấn hoặc biểu thức

Ví dụ xây câu truy vấn từ nhiều thành phần. Builder giúp ghép các mảnh hiệu quả, nhưng **không tự bảo đảm an toàn cú pháp**. Nếu thao tác với truy vấn SQL, hãy dùng truy vấn tham số hóa thay vì ghép trực tiếp dữ liệu người dùng; nếu xuất HTML, cần cơ chế escape phù hợp với ngữ cảnh. Đây là các yêu cầu đúng đắn **tách biệt** với Big-O của việc xây chuỗi.

### 11.4. Chỉnh sửa văn bản tương tác

Một trình biên tập thường xuyên chèn hoặc xóa tại vị trí con trỏ giữa văn bản dài. Buffer liên tiếp và `append` không giải quyết hoàn toàn bài toán: mỗi lần chèn giữa có thể dịch nhiều ký tự. Có thể khảo sát **gap buffer**, **piece table** hoặc **rope**; cần đo cả thao tác di chuyển con trỏ, chèn, xóa, undo và bộ nhớ tùy nhu cầu.

### 11.5. Khóa trong bảng băm, nhãn đỉnh đồ thị và dữ liệu chia sẻ

Chuỗi bất biến phù hợp làm khóa bản đồ hoặc nhãn dùng chung vì không bị một thành phần khác sửa tại chỗ. Khi cần thay tên, cập nhật **giá trị khóa/nhãn và chỉ mục liên quan** theo API thay vì sửa lén dữ liệu đang tham gia quy tắc băm hoặc thứ tự.

Nếu chuỗi được lưu trong các cấu trúc như danh sách liên kết, stack hoặc queue, hãy phân biệt việc **thay tham chiếu đến chuỗi mới** với việc **sửa một builder khả biến** đang được nhiều phần tử hay bộ phận khác cùng giữ.

## 12. Các lỗi thường gặp khi dùng chuỗi và builder

1. **Nhầm gán lại chuỗi với mutation.** Với `str` Python và `String` Java, nối tạo giá trị mới; tên cũ ở nơi khác không thấy thay đổi.
2. **Tin rằng mọi `+=` đều Θ(n²) trong thực thi.** Kết luận bậc hai đúng với mô hình tạo chuỗi phẳng mới và chép lại tiền tố mỗi lần; runtime có thể tối ưu, nên cần phân biệt lý thuyết mô hình và kết quả đo.
3. **Tin rằng mọi builder tự động có O(1) thêm cuối.** Cần xem chiến lược tăng capacity, đơn vị đo và cách xử lý mảnh lớn.
4. **Quên chi phí xuất kết quả.** `toString()` hoặc `join` có thể phải tạo chuỗi phẳng cuối dài `L`; cần tính cả O(L) và bộ nhớ đỉnh.
5. **Dùng builder để chèn đầu liên tục.** Khi buffer liên tiếp, mỗi lần dịch phần sau có thể O(L), dẫn tới tổng bậc hai.
6. **Chia sẻ builder khả biến không có hợp đồng.** Nơi này sửa tại chỗ có thể làm nơi khác thấy nội dung khác với dự kiến; cần tránh aliasing ngoài ý muốn hoặc quản lý quyền sở hữu.
7. **Nhầm số byte với số ký tự hiển thị.** UTF-8, UTF-16, code point và grapheme cluster khác nhau; ví dụ văn bản tiếng Việt có dấu kết hợp.
8. **Dùng bytearray để chỉnh văn bản UTF-8 tùy ý theo byte.** Có thể phá mã hóa hoặc cắt đôi một code point.
9. **Dự trữ quá ít hoặc quá nhiều bộ nhớ.** Dự trữ giúp tránh mở rộng nhưng ước lượng sai ảnh hưởng bộ nhớ dự phòng; API có thể không hỗ trợ `reserve`.
10. **Đánh đồng StringBuffer với tính đúng của mọi thao tác đa luồng.** Đồng bộ từng phương thức không thay thế thiết kế điều phối cho các chuỗi thao tác nhiều bước.

## 13. Quy trình lựa chọn cấu trúc xây dựng chuỗi

Khi gặp yêu cầu xây dữ liệu dạng văn bản hoặc dãy bit, có thể đi qua các bước:

1. **Định nghĩa đầu ra:** cần văn bản Unicode, UTF-8 byte hay dãy bit đóng gói? Độ dài được tính bằng đơn vị nào?
2. **Xác định mẫu thao tác:** ghép một vài đoạn cố định, thêm liên tục ở cuối, chèn giữa, hay sửa tại vị trí ngẫu nhiên?
3. **Ước lượng quy mô:** số mảnh `k`, tổng độ dài `L`, tần suất xuất bản sao và có biết trước kích thước không.
4. **Chọn tính khả biến:** chỉ cần giá trị đọc chung an toàn hay cần sửa trực tiếp? Có nhiều bên giữ tham chiếu đến cùng đối tượng không?
5. **Chọn bộ đệm:** list rồi join, `StringIO`, `StringBuilder`, `bytearray` hoặc cấu trúc chuyên biệt. Nếu dữ liệu quá lớn, cân nhắc ghi luồng thay vì chứa toàn bộ trong RAM.
6. **Viết invariant và chi phí:** với buffer, theo dõi `0 <= length <= capacity`; với Unicode, theo dõi ranh giới mã hóa và quy tắc chuẩn hóa nếu cần; phân biệt worst-case với amortized.
7. **Đo với tải thật:** số lần cấp phát, tổng lượng dữ liệu chép, thời gian xây, độ trễ lớn nhất, bộ nhớ đỉnh; kiểm thử cả trường hợp dấu Unicode, mảnh rỗng và đầu vào lớn.

## 14. Tự kiểm tra

**Câu 1.** Trong Python, sau `a = "X"; b = a; a += "Y"`, `b` bằng gì?

**Đáp án:** `b` vẫn là `"X"`. `str` bất biến; tên `a` được ràng buộc với kết quả `"XY"`.

**Câu 2.** Vì sao cách mỗi lần thêm một ký tự lại tạo một chuỗi phẳng mới có thể mất Θ(n²)?

**Đáp án:** Chuỗi sau lần thêm thứ `i` dài `i`; nếu phải chép toàn bộ tiền tố ở mỗi lần, tổng lượng công là `1 + 2 + ... + n = n(n+1)/2 = Θ(n²)`.

**Câu 3.** Cơ chế tăng capacity theo hệ số giúp builder cải thiện độ phức tạp như thế nào?

**Đáp án:** Các lần cấp phát lại thưa dần vì buffer có ô dự phòng. Tổng phần tử bị chép sau `L` lần thêm một đơn vị chỉ O(L), nên chi phí thêm cuối là O(1) khấu hao và tổng công xây là O(L), chưa tính các thao tác không phải thêm cuối.

**Câu 4.** Với `parts = ["A", "B", "C"]`, `"".join(parts)` có làm `parts` hoặc ba chuỗi con thay đổi không?

**Đáp án:** Không. Nó tạo giá trị chuỗi kết quả `"ABC"`; list và các chuỗi nguồn không bị sửa bởi thao tác ghép.

**Câu 5.** `StringBuilder.toString()` rồi `builder.append("X")` có làm chuỗi `String` đã lấy trước đó thay đổi không?

**Đáp án:** Không. `String` bất biến theo ngữ nghĩa; snapshot kết quả cũ vẫn giữ nội dung của nó.

**Câu 6.** Tại sao `len("a\u0301")` trong Python có thể bằng 2 dù hiển thị một chữ có dấu?

**Đáp án:** Vì chuỗi gồm hai code point: `a` và dấu sắc kết hợp U+0301. `len(str)` đếm code point, không đếm grapheme cluster mà người đọc nhìn thấy.

**Câu 7.** Vì sao sử dụng `bytearray` để sửa một byte giữa chuỗi UTF-8 có thể gây lỗi?

**Đáp án:** Một code point Unicode có thể trải trên nhiều byte UTF-8. Sửa hoặc xóa một byte bên trong có thể làm chuỗi byte không còn giải mã UTF-8 hợp lệ.

**Câu 8.** Có nên dùng builder cho mọi phép nối chuỗi không?

**Đáp án:** Không cần. Ghép ít mảnh ngắn có thể dùng toán tử nối cho rõ ràng. Builder hoặc `join` đặc biệt hữu ích khi phải thêm nhiều mảnh, với yêu cầu kiểm soát tổng chi phí và bộ nhớ.

**Câu 9.** Một builder tăng capacity tốt, nhưng chương trình liên tục chèn ký tự ở đầu. Tổng `n` lần chèn có chắc O(n) không?

**Đáp án:** Không. Mỗi lần chèn đầu vào buffer liên tiếp có thể phải dịch toàn bộ nội dung hiện có, dẫn đến Θ(n²) tổng công. Chính sách tăng capacity chỉ giải quyết việc cấp phát lại, không giải quyết việc dịch chuyển do vị trí chèn.

## Ghi nhớ

- **Chuỗi bất biến** giữ nguyên nội dung của đối tượng cũ; “sửa” thường tạo giá trị mới. **Chuỗi khả biến** cho phép sửa tại chỗ, nên các bí danh tham chiếu có thể thấy thay đổi.
- Nếu nối lặp mà **mỗi lần tạo chuỗi phẳng mới và chép lại toàn bộ tiền tố**, tổng chi phí xây `n` ký tự có thể là **Θ(n²)**.
- Một **string builder** có chiến lược tăng capacity hiệu quả, hoặc cách **gom mảnh rồi join**, giúp tránh chép lại toàn bộ tiền tố trong mỗi vòng; xây kết quả dài `L` thường đạt **O(L)** thời gian theo mô hình phù hợp.
- Cần tính thêm chi phí **xuất chuỗi bất biến cuối cùng**, bộ nhớ đỉnh, chính sách quản lý capacity và tác dụng phụ của dữ liệu khả biến dùng chung.
- Khi làm việc với **Unicode, byte và bit**, xác định đúng đơn vị thao tác và tính hợp lệ của biểu diễn. Luôn chọn cấu trúc dựa trên loại dữ liệu, tần suất cập nhật, bất biến và độ phức tạp thời gian/bộ nhớ của bài toán.
