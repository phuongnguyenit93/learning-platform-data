# Tuần tự hóa, khôi phục cây và mã hóa nút con rỗng

Một chương trình đọc cây từ cơ sở dữ liệu, gửi cây qua mạng hoặc lưu trạng thái để mở lại sau khi khởi động cần chuyển cấu trúc liên kết trong bộ nhớ thành một chuỗi dữ liệu có thể lưu và truyền. Việc chuyển đó gọi là **tuần tự hóa** (*serialization*). Quá trình ngược lại, dựng lại đúng cây từ chuỗi đã lưu, gọi là **khôi phục/giải tuần tự hóa** (*deserialization*).

Chỉ ghi các giá trị nút theo thứ tự duyệt thường **không đủ** để khôi phục hình dạng cây. Nếu bỏ qua những vị trí con bị rỗng, ta có thể mất thông tin một nút là con trái hay con phải, hoặc mất ranh giới giữa các cây con. Một cách phổ biến để giữ lại hình dạng là **mã hóa cả các nút con rỗng** bằng một token riêng.

Bài học thuộc chương **Duyệt và biến đổi cây** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Bài này tập trung vào **cây nhị phân**, cách thiết kế định dạng có thể khôi phục duy nhất, và cách kiểm tra dữ liệu tuần tự hóa.

Sau bài học, bạn có thể:

- Phân biệt serialization với một lượt duyệt chỉ để in hoặc xử lý dữ liệu.
- Giải thích vì sao phải mã hóa **nút con rỗng** để bảo toàn hình dạng cây.
- Xây dựng định dạng **preorder có ký hiệu null** và khôi phục bằng một con trỏ đọc.
- Tuần tự hóa/khôi phục theo **level-order (BFS)** với hàng đợi.
- Chứng minh cây nhị phân có `n` nút có đúng `n+1` vị trí con rỗng và chuỗi preorder đầy đủ có `2n+1` token.
- Xử lý giá trị nút trùng nhau, dấu phân cách, dữ liệu lỗi và phần tử thừa.
- Phân tích chi phí thời gian/bộ nhớ, giới hạn đệ quy và sự khác nhau giữa cây với đồ thị có chu trình/chia sẻ nút.

## 1. Serialization là lưu cả giá trị lẫn cấu trúc

Một cây nhị phân có:

- Giá trị tại mỗi nút.
- Liên kết đến cây con trái.
- Liên kết đến cây con phải.
- Một nút có thể thiếu một hoặc cả hai cây con.

Ví dụ:

```text
          A
         / \
        B   C
         \ /
          D E
```

Cây này có 5 nút. Nút `B` **không có con trái nhưng có con phải `D`**; nút `C` **có con trái `E` nhưng không có con phải**. Nếu chỉ lưu các giá trị theo preorder, ta thu được:

```text
A, B, D, C, E
```

Chuỗi ấy không đủ để phân biệt cây trên với một cây có hình dạng khác nhưng cũng có preorder là `A,B,D,C,E`. Vị trí các liên kết rỗng đã bị bỏ mất.

### 1.1. Hai phép biến đổi cần có

Gọi `T` là một cây và `S` là chuỗi token:

- **Serialize:** `encode(T) = S`.
- **Deserialize:** `decode(S) = T'`.

Một codec đúng cần có tính chất round-trip:

`decode(encode(T))` phải bằng `T` về **cấu trúc và giá trị**.

Điều này nghĩa là gốc tương ứng có cùng giá trị; con trái tương ứng với con trái; con phải tương ứng với con phải; các vị trí rỗng cũng tương ứng. Địa chỉ bộ nhớ của nút mới không cần giống địa chỉ nút cũ.

Với mọi chuỗi `S` hợp lệ đã được chuẩn hóa, ta còn mong muốn:

`encode(decode(S)) = S`.

### 1.2. Serialization khác traversal

Traversal chỉ quy định **thứ tự thăm nút**: preorder, inorder, postorder hoặc level-order. Serialization phải quy định thêm:

1. Cách biểu diễn giá trị.
2. Cách biểu diễn nút rỗng.
3. Cách phân tách token hoặc đóng gói token.
4. Cách xác định điểm kết thúc một cây.
5. Cách kiểm tra chuỗi có hợp lệ và đầy đủ hay không.

Vì vậy, một dãy preorder chỉ chứa giá trị không mặc nhiên là một định dạng serialization có thể khôi phục.

## 2. Vì sao phải mã hóa nút con rỗng?

Xét hai cây:

```text
Cây A:              Cây B:

    1                   1
   /                     \
  2                       2
```

Cả hai đều có preorder chỉ chứa giá trị là `[1,2]`. Nhưng một cây có nút `2` ở **bên trái**, cây kia ở **bên phải**. Nếu không có dấu hiệu cho biết vị trí con rỗng, decoder không thể biết cây nào là cây ban đầu.

Thêm ký hiệu `#` để biểu diễn một cây con rỗng:

```text
Cây A:  1, 2, #, #, #
Cây B:  1, #, 2, #, #
```

Hai chuỗi khác nhau, vì thế có thể khôi phục đúng hình dạng.

### 2.1. Định nghĩa codec preorder có null

Ta dùng thứ tự **preorder**:

1. Ghi nút hiện tại.
2. Ghi cây con trái.
3. Ghi cây con phải.

Quy tắc:

```text
serialize(null) = #

serialize(node) =
    node.value,
    serialize(node.left),
    serialize(node.right)
```

Ký hiệu `#` là một token riêng, không phải giá trị của nút. Dạng ngữ pháp đệ quy:

`Tree := # | Value Tree Tree`.

Có thể đọc ngữ pháp như sau:

- Một cây rỗng được biểu diễn bằng đúng một token `#`.
- Một cây không rỗng được biểu diễn bằng token giá trị gốc, sau đó là **một cây con trái hoàn chỉnh**, rồi **một cây con phải hoàn chỉnh**.

### 2.2. Ví dụ preorder đầy đủ

Với cây:

```text
          A
         / \
        B   C
         \ /
          D E
```

Ta tuần tự hóa:

```text
Gốc A
  -> A
  -> cây trái B
       -> B
       -> cây trái rỗng: #
       -> cây phải D
            -> D, #, #
  -> cây phải C
       -> C
       -> cây trái E
            -> E, #, #
       -> cây phải rỗng: #

Kết quả:
A, B, #, D, #, #, C, E, #, #, #
```

Những token `#` không mang giá trị nghiệp vụ; chúng mang **thông tin cấu trúc**. Bỏ một token như vậy có thể khiến decoder gán nút vào nhầm phía hoặc đọc sai ranh giới cây con.

## 3. Có bao nhiêu nút rỗng trong một cây nhị phân?

Một kết quả hữu ích để kiểm tra định dạng: cây nhị phân có `n` nút thực có đúng **`n+1` vị trí con rỗng** nếu tính cả vị trí gốc rỗng của cây rỗng.

### 3.1. Chứng minh bằng cách đếm liên kết

Mỗi nút nhị phân có đúng hai **vị trí con**: trái và phải. Với `n` nút, tổng số vị trí con là `2n`.

Trong cây không rỗng có `n-1` cạnh nối cha với con. Mỗi cạnh sử dụng đúng một vị trí con. Những vị trí còn lại là liên kết rỗng:

`số vị trí null = 2n - (n-1) = n+1`.

Với cây rỗng `n=0`, ta biểu diễn cả gốc bằng một token `#`; công thức cũng cho `n+1=1`.

### 3.2. Số token preorder đầy đủ

Mỗi nút thực tạo một token giá trị; mỗi vị trí con rỗng tạo một token null. Do đó:

`token count = n + (n+1) = 2n+1`.

Ví dụ:

| Số nút thực `n` | Token giá trị | Token null | Tổng token |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 1 | 1 |
| 1 | 1 | 2 | 3 |
| 2 | 2 | 3 | 5 |
| 3 | 3 | 4 | 7 |
| 5 | 5 | 6 | 11 |
| 7 | 7 | 8 | 15 |

Đây là **kiểm tra số lượng**, chưa đủ để chứng minh một chuỗi tùy ý là preorder hợp lệ. Ví dụ chuỗi có đúng `2n+1` token nhưng sắp sai vị trí vẫn không thể khôi phục thành cây theo ngữ pháp.

### 3.3. Khái quát cho cây có tối đa `b` con

Nếu mỗi nút có đúng `b` vị trí con được mã hóa (vị trí không có con cũng ghi null), với `n` nút thực thì:

`số vị trí null = b*n - (n-1) = (b-1)n+1`.

Tổng token là `n+(b-1)n+1 = b*n+1`. Kết quả `2n+1` ở trên là trường hợp `b=2`. Đối với cây tổng quát có số con không cố định, định dạng thường phải mã hóa thêm ranh giới hoặc số lượng con của mỗi nút.

## 4. Khôi phục preorder bằng con trỏ đọc

Decoder dùng một chỉ số `i` trỏ tới token tiếp theo chưa đọc.

Quy tắc đệ quy:

```text
BUILD():
    token = tokens[i]
    i = i + 1

    if token is #:
        return null

    node = new Node(token)
    node.left  = BUILD()
    node.right = BUILD()
    return node
```

Vì token của một nút luôn đứng trước toàn bộ hai cây con, decoder có thể khôi phục cây **mà không cần biết trước số nút hoặc chiều cao**.

### 4.1. Mô phỏng con trỏ đọc

Chuỗi:

```text
A, B, #, D, #, #, C, E, #, #, #
```

Các bước đầu:

| Token được đọc | Hành động | Kết quả |
| --- | --- | --- |
| `A` | Tạo gốc A | Tiếp tục đọc cây trái của A |
| `B` | Tạo nút B, gắn làm con trái A | Tiếp tục cây trái của B |
| `#` | Cây trái B rỗng | Quay lại chờ cây phải B |
| `D` | Tạo nút D, gắn làm con phải B | Đọc hai con của D |
| `#` | Con trái D rỗng | Đọc con phải D |
| `#` | Con phải D rỗng | Cây B hoàn tất |
| `C` | Quay lại và tạo con phải của A | Đọc cây con của C |

Sau đó decoder dựng `E` làm con trái `C`, đọc hai dấu null của `E` và một dấu null cho con phải `C`. Khi token cuối được dùng, toàn bộ cây hoàn tất.

### 4.2. Cài đặt Python

Trong ví dụ, giá trị nút là số nguyên và `None` được dành riêng làm token null. Vì vậy một nút không được mang giá trị `None`; nếu dữ liệu thật cho phép giá trị đó, hãy dùng token có gắn **loại** thay vì dùng một giá trị đặc biệt trùng với dữ liệu.

```python
from dataclasses import dataclass


@dataclass
class Node:
    value: int
    left: "Node | None" = None
    right: "Node | None" = None


def serialize_preorder(root: Node | None) -> list[int | None]:
    tokens: list[int | None] = []

    def visit(node: Node | None) -> None:
        if node is None:
            tokens.append(None)
            return
        tokens.append(node.value)
        visit(node.left)
        visit(node.right)

    visit(root)
    return tokens


def deserialize_preorder(tokens: list[int | None]) -> Node | None:
    index = 0

    def build() -> Node | None:
        nonlocal index
        if index >= len(tokens):
            raise ValueError("Chuỗi preorder bị thiếu token")

        token = tokens[index]
        index += 1
        if token is None:
            return None
        if type(token) is not int:
            raise ValueError("Token giá trị phải là số nguyên")

        node = Node(token)
        node.left = build()
        node.right = build()
        return node

    root = build()
    if index != len(tokens):
        raise ValueError("Chuỗi preorder còn token thừa")
    return root


tree = Node(
    1,
    Node(2, None, Node(4)),
    Node(3, Node(5), None),
)

encoded = serialize_preorder(tree)
assert encoded == [1, 2, None, 4, None, None,
                   3, 5, None, None, None]

restored = deserialize_preorder(encoded)
assert serialize_preorder(restored) == encoded
assert deserialize_preorder([None]) is None
```

### 4.3. Tại sao phải kiểm tra token thừa?

Ví dụ:

```python
deserialize_preorder([1, None, None, 99])
```

Ba token đầu đã mô tả trọn cây chỉ có gốc `1`. Token `99` không thuộc cây đó. Nếu decoder âm thầm bỏ qua token cuối, dữ liệu lỗi sẽ bị chấp nhận như thể hợp lệ; vì vậy phải yêu cầu **mọi token được tiêu thụ đúng một lần**.

Ngược lại, chuỗi `[1,None]` bị thiếu token cho con phải của gốc. Decoder phải báo lỗi, không tự suy đoán vị trí còn thiếu trừ khi định dạng quy định rõ cơ chế mặc định.

## 5. Chứng minh preorder có null khôi phục duy nhất

Ngữ pháp:

`Tree := # | Value Tree Tree`

cho phép phân tích từ trái sang phải mà không cần dấu đóng ngoặc.

### 5.1. Trường hợp cơ sở

Nếu token đầu tiên là `#`, cây hiện tại rỗng. Nó không thể là cây có gốc vì cây có gốc phải bắt đầu bằng một token giá trị.

### 5.2. Trường hợp nút thực

Nếu token đầu là giá trị `v`, nó bắt buộc là giá trị gốc. Theo định dạng preorder:

1. Phần token tiếp theo mô tả **đúng một cây con trái**.
2. Ngay sau khi cây con trái hoàn tất, phần token kế tiếp mô tả **đúng một cây con phải**.

Bằng quy nạp, mỗi cây con cũng được phân tích duy nhất. Vì vậy toàn bộ chuỗi xác định duy nhất cây có gốc `v`.

### 5.3. Bất biến của bộ giải mã

Trong quá trình chạy `BUILD`:

- `index` luôn chỉ vào token đầu tiên chưa tiêu thụ.
- Mỗi lời gọi `BUILD` tiêu thụ đúng một cây hoàn chỉnh theo ngữ pháp.
- Nếu token là null, lời gọi trả cây rỗng ngay.
- Nếu token là giá trị, lời gọi chỉ trả về sau khi cả hai cây con đã được dựng xong.

Khi lời gọi ngoài cùng hoàn tất, nếu `index == len(tokens)` thì chuỗi mô tả đúng một cây hoàn chỉnh. Nếu `index < len(tokens)` có token thừa; nếu gặp cuối chuỗi khi còn thiếu token, chuỗi bị cắt cụt.

**Điểm mấu chốt:** null marker không chỉ là ký hiệu trang trí. Nó cung cấp đủ thông tin để xác định ranh giới từng cây con và giữ phân biệt trái/phải.

## 6. Tuần tự hóa và khôi phục theo level-order (BFS)

Preorder là lựa chọn tự nhiên cho decoder đệ quy. Một định dạng khác có thể ghi cây theo **level-order**, từ trên xuống dưới và từ trái sang phải, đồng thời ghi cả các vị trí con rỗng.

Với cây ví dụ:

```text
          1
         / \
        2   3
         \ /
          4 5
```

Chuỗi BFS đầy đủ:

```text
1, 2, 3, #, 4, 5, #, #, #, #, #
```

### 6.1. BFS serializer

Dùng hàng đợi chứa cả nút thực lẫn giá trị null:

1. Đưa gốc vào hàng đợi.
2. Lấy phần tử đầu hàng đợi.
3. Nếu rỗng, ghi token null và **không thêm con**.
4. Nếu là nút thực, ghi giá trị và đưa con trái, con phải vào hàng đợi, kể cả khi chúng rỗng.
5. Dừng khi hàng đợi hết.

```python
from collections import deque


def serialize_level_order(root: Node | None) -> list[int | None]:
    tokens: list[int | None] = []
    queue = deque([root])

    while queue:
        node = queue.popleft()
        if node is None:
            tokens.append(None)
            continue

        tokens.append(node.value)
        queue.append(node.left)
        queue.append(node.right)

    return tokens


assert serialize_level_order(tree) == [
    1, 2, 3, None, 4, 5, None, None, None, None, None
]
assert serialize_level_order(None) == [None]
```

Không đưa hai con của một phần tử null vào hàng đợi. Nếu làm như vậy, mỗi null lại sinh thêm hai null mới và hàng đợi sẽ không bao giờ kết thúc.

### 6.2. BFS deserializer

Nếu token đầu là giá trị gốc, dùng hàng đợi các nút thực đang chờ gán con:

1. Tạo gốc và đưa vào hàng đợi.
2. Lấy một nút cha.
3. Đọc đúng hai token kế tiếp cho con trái và con phải.
4. Token null nghĩa là giữ liên kết tương ứng rỗng; token giá trị thì tạo nút, gắn vào cha và đưa nút mới vào hàng đợi.
5. Kết thúc khi không còn nút cha chờ xử lý; lúc đó phải tiêu thụ hết token.

```python
def deserialize_level_order(tokens: list[int | None]) -> Node | None:
    if not tokens:
        raise ValueError("Chuỗi level-order rỗng")

    if tokens[0] is None:
        if len(tokens) != 1:
            raise ValueError("Cây rỗng không được có token theo sau")
        return None

    if type(tokens[0]) is not int:
        raise ValueError("Token gốc phải là số nguyên")

    root = Node(tokens[0])
    queue = deque([root])
    index = 1

    while queue:
        parent = queue.popleft()
        if index + 1 >= len(tokens):
            raise ValueError("Thiếu token cho hai vị trí con")

        left_token = tokens[index]
        right_token = tokens[index + 1]
        index += 2

        if left_token is not None:
            if type(left_token) is not int:
                raise ValueError("Token con trái không hợp lệ")
            parent.left = Node(left_token)
            queue.append(parent.left)

        if right_token is not None:
            if type(right_token) is not int:
                raise ValueError("Token con phải không hợp lệ")
            parent.right = Node(right_token)
            queue.append(parent.right)

    if index != len(tokens):
        raise ValueError("Chuỗi level-order còn token thừa")
    return root


level_tokens = serialize_level_order(tree)
level_restored = deserialize_level_order(level_tokens)
assert serialize_level_order(level_restored) == level_tokens
assert deserialize_level_order([None]) is None
```

### 6.3. Không trộn hai định dạng

Với cùng một cây, preorder và BFS tạo hai chuỗi khác nhau. Decoder preorder mong token theo thứ tự **gốc–trái–phải**; decoder BFS mong token theo thứ tự **từng mức**. Dùng nhầm decoder có thể báo lỗi hoặc dựng ra một cây khác.

Trong một hệ thống lưu lâu dài, nên có metadata định dạng, ví dụ:

```text
codec = "binary-tree/preorder-null/v1"
tokens = [...]
```

hoặc:

```text
codec = "binary-tree/level-order-null/v1"
tokens = [...]
```

Metadata giúp chương trình biết phải dùng decoder nào và có thể thay đổi định dạng trong phiên bản sau mà không đoán theo nội dung.

## 7. Giá trị trùng nhau, dấu phân cách và token có kiểu

### 7.1. Giá trị nút trùng không gây mơ hồ nếu có null marker

Xét:

```text
Cây A:          Cây B:
    7               7
   /                 \
  7                   7
```

Nếu chỉ ghi preorder, cả hai là `[7,7]`. Nếu ghi null:

```text
Cây A: 7, 7, #, #, #
Cây B: 7, #, 7, #, #
```

Vì vậy codec không yêu cầu giá trị nút **phải duy nhất**. Chính cấu trúc token xác định vị trí, còn giá trị chỉ là dữ liệu của nút.

### 7.2. Không dùng một ký hiệu null có thể trùng với dữ liệu

Nếu dữ liệu nút là chuỗi, ký hiệu `#` có thể cũng là một giá trị hợp lệ. Nếu chuỗi được phân tách bằng dấu phẩy, giá trị như `"New,York"` cũng làm cách tách token đơn giản bị lỗi.

Có ba cách thường dùng:

1. **Escape:** quy định cách mã hóa ký tự đặc biệt trong giá trị.
2. **Length-prefix:** ghi độ dài byte/ký tự trước dữ liệu, rồi đọc đúng số lượng.
3. **Tagged token:** mỗi token mang trường loại để phân biệt nút với null.

Ví dụ tagged token:

```json
[
  {"type": "node", "value": null},
  {"type": "null"},
  {"type": "null"}
]
```

Token đầu là một **nút có giá trị JSON null**; hai token sau là **vị trí con rỗng**. Không có nhập nhằng vì trường `type` quyết định ý nghĩa token.

### 7.3. Dạng JSON cho một cây nhị phân

Có thể biểu diễn đệ quy trực tiếp:

```json
{
  "type": "node",
  "value": "A",
  "left": {
    "type": "node",
    "value": "B",
    "left": {"type": "null"},
    "right": {"type": "node", "value": "D",
              "left": {"type": "null"},
              "right": {"type": "null"}}
  },
  "right": {
    "type": "node",
    "value": "C",
    "left": {"type": "node", "value": "E",
             "left": {"type": "null"},
             "right": {"type": "null"}},
    "right": {"type": "null"}
  }
}
```

Dạng này dễ đọc nhưng lặp lại tên trường và có thể tốn dung lượng. Dạng token preorder gọn hơn khi truyền tuần tự; dạng JSON lồng nhau thuận tiện khi cần truy cập cấu trúc theo trường. Chọn theo giao thức và nhu cầu, miễn decoder có thể phân biệt nút với null.

### 7.4. Cần mã hóa chuỗi theo byte hay theo ký tự?

Nếu dùng length-prefix cho chuỗi Unicode, phải thống nhất độ dài tính theo:

- Số byte sau khi mã hóa UTF-8.
- Số code point Unicode.
- Hay số đơn vị mã mà ngôn ngữ sử dụng.

Khi đọc từ luồng byte, dùng **độ dài byte** thường dễ xác định chính xác số byte phải lấy. Không được ghi độ dài theo số ký tự rồi đọc đúng số byte nếu dữ liệu UTF-8 có ký tự nhiều byte.

## 8. Định dạng preorder với dấu phân cách: quy tắc và ví dụ

Một định dạng văn bản đơn giản có thể dùng:

```text
1,2,#,4,#,#,3,5,#,#,#
```

Để định dạng này an toàn, hợp đồng cần nói rõ:

- Dấu phẩy chỉ phân tách token.
- `#` là null marker và **không thể là giá trị nguyên**.
- Mỗi token giá trị phải được parse thành số nguyên hợp lệ.
- Token không được rỗng, trừ khi quy định rõ khoảng trắng được bỏ qua.
- Dữ liệu phải chứa đúng một cây, không thiếu và không thừa token.

Nếu giá trị là chuỗi tự do, không nên dùng định dạng trên mà thiếu escape hoặc length-prefix.

### 8.1. Mã hóa và parse chuỗi nguyên đơn giản

```python
def encode_text(tokens: list[int | None]) -> str:
    return ",".join("#" if x is None else str(x) for x in tokens)


def decode_text(data: str) -> list[int | None]:
    if data == "":
        raise ValueError("Chuỗi token không được rỗng")

    result: list[int | None] = []
    for raw in data.split(","):
        token = raw.strip()
        if token == "#":
            result.append(None)
        elif token:
            try:
                result.append(int(token))
            except ValueError as exc:
                raise ValueError("Token số nguyên không hợp lệ") from exc
        else:
            raise ValueError("Token rỗng")
    return result


text_data = encode_text(serialize_preorder(tree))
assert text_data == "1,2,#,4,#,#,3,5,#,#,#"
assert serialize_preorder(
    deserialize_preorder(decode_text(text_data))
) == serialize_preorder(tree)
```

Parser này phù hợp với **giá trị nguyên** và quy tắc dấu phân cách đơn giản. Nếu cần dữ liệu chuỗi có dấu phẩy hoặc ký hiệu `#`, hãy đổi định dạng chứ không mở rộng parser bằng các phép thay chuỗi tùy tiện.

## 9. Dữ liệu không hợp lệ và cách decoder phải phản ứng

Một decoder đáng tin cậy cần phân biệt **cây rỗng hợp lệ**, **cây không đầy đủ**, **token sai kiểu** và **token thừa**.

### 9.1. Những trường hợp lỗi cơ bản

| Token đầu vào (preorder) | Vấn đề | Phản ứng phù hợp |
| --- | --- | --- |
| `[]` | Không có token mô tả cây | Báo định dạng rỗng/không hợp lệ theo hợp đồng |
| `[None]` | Một cây rỗng | Trả `None` |
| `[1,None]` | Thiếu token cho con phải của nút 1 | Báo chuỗi bị cắt cụt |
| `[None,1]` | Cây rỗng nhưng còn token | Báo token thừa |
| `[1,None,None,2]` | Cây gốc đã hoàn tất trước token 2 | Báo token thừa |
| `[1,"x",None]` | Token giá trị không đúng kiểu nguyên | Báo token sai kiểu |

Đối với BFS cũng phải kiểm tra:

- Token gốc null chỉ được đứng một mình.
- Mỗi nút cha đang chờ phải có đủ hai token con.
- Khi không còn nút cha mà vẫn còn token, chuỗi có dữ liệu thừa.

### 9.2. Giới hạn kích thước và độ sâu

Một chuỗi tuần tự hóa đến từ tệp hoặc mạng có thể rất lớn. Decoder nên cân nhắc:

- Giới hạn số token/nút tối đa.
- Giới hạn độ dài giá trị và độ dài toàn thông điệp.
- Giới hạn độ sâu cây hoặc dùng decoder lặp thay cho đệ quy.
- Kiểm tra kiểu dữ liệu, số nguyên tràn hoặc trường bắt buộc.
- Báo lỗi rõ ràng thay vì dựng một cây dở dang rồi coi như hợp lệ.

Đây là các kiểm tra về độ tin cậy của parser. Chúng không thay đổi ngữ nghĩa codec; chúng ngăn một thông điệp lỗi hoặc quá lớn làm tiêu thụ quá nhiều tài nguyên.

### 9.3. Giới hạn của decoder đệ quy

Decoder preorder đệ quy dùng một lời gọi cho mỗi nút thực và mỗi null slot. Độ sâu lời gọi lớn nhất tỷ lệ với chiều cao `h` của cây. Với cây suy biến `h=n-1`, stack lời gọi có thể đạt `O(n)` và vượt giới hạn đệ quy của một số môi trường.

Nếu dữ liệu có thể tạo cây rất sâu, dùng parser **lặp** với stack tường minh hoặc định dạng BFS với hàng đợi. Chọn cấu trúc phụ trợ theo hình dạng dữ liệu, không chỉ theo số nút.

## 10. Phiên bản lặp: khôi phục preorder không dùng đệ quy

Một cách đọc preorder lặp là quản lý các **vị trí con đang chờ**. Sau khi tạo gốc, stack giữ nút cha và trạng thái vị trí kế tiếp:

- Trạng thái 0: chờ con trái.
- Trạng thái 1: chờ con phải.
- Sau khi gán con phải, nút cha đã hoàn tất và được lấy khỏi stack.
- Nếu con mới là nút thực, đưa nó lên stack để xử lý cây con của nó trước.

```python
def deserialize_preorder_iterative(
    tokens: list[int | None],
) -> Node | None:
    if not tokens:
        raise ValueError("Chuỗi preorder rỗng")

    if tokens[0] is None:
        if len(tokens) != 1:
            raise ValueError("Token thừa sau cây rỗng")
        return None
    if type(tokens[0]) is not int:
        raise ValueError("Token gốc không hợp lệ")

    root = Node(tokens[0])
    # Mỗi frame là (nút cha, 0: chờ trái / 1: chờ phải).
    stack: list[tuple[Node, int]] = [(root, 0)]

    for token in tokens[1:]:
        if not stack:
            raise ValueError("Chuỗi preorder còn token thừa")

        parent, side = stack[-1]
        if token is not None and type(token) is not int:
            raise ValueError("Token giá trị phải là số nguyên")
        child = None if token is None else Node(token)

        if side == 0:
            parent.left = child
            stack[-1] = (parent, 1)
        else:
            parent.right = child
            stack.pop()

        if child is not None:
            stack.append((child, 0))

    if stack:
        raise ValueError("Chuỗi preorder thiếu token con")
    return root


iterative_tree = deserialize_preorder_iterative(encoded)
assert serialize_preorder(iterative_tree) == encoded
```

Mỗi frame lưu nút cha và phía con đang chờ. Thuật toán dùng `O(h)` frame cho đường đang dựng (trường hợp xấu `O(n)`), và mỗi token được xử lý một lần.

## 11. C++: token null bằng std::optional

Trong C++, có thể dùng `std::optional<int>` để phân biệt một giá trị nguyên với một vị trí rỗng:

- `std::nullopt`: nút con rỗng.
- `std::optional<int>{value}`: nút thực chứa số nguyên.

Không cần dành một số nguyên đặc biệt như `-1` làm null, vì `-1` vẫn có thể là giá trị dữ liệu hợp lệ.

```cpp
#include <cassert>
#include <cstddef>
#include <memory>
#include <optional>
#include <stdexcept>
#include <vector>

struct Node {
    int value;
    std::unique_ptr<Node> left;
    std::unique_ptr<Node> right;

    explicit Node(int v) : value(v) {}
};

using Token = std::optional<int>;

void serialize_preorder(const Node* node, std::vector<Token>& out) {
    if (node == nullptr) {
        out.push_back(std::nullopt);
        return;
    }

    out.push_back(node->value);
    serialize_preorder(node->left.get(), out);
    serialize_preorder(node->right.get(), out);
}

std::unique_ptr<Node> build_preorder(
    const std::vector<Token>& tokens,
    std::size_t& index
) {
    if (index >= tokens.size()) {
        throw std::invalid_argument("Preorder is truncated");
    }

    const Token token = tokens[index++];
    if (!token.has_value()) {
        return nullptr;
    }

    auto node = std::make_unique<Node>(*token);
    node->left = build_preorder(tokens, index);
    node->right = build_preorder(tokens, index);
    return node;
}

std::unique_ptr<Node> deserialize_preorder(
    const std::vector<Token>& tokens
) {
    std::size_t index = 0;
    auto root = build_preorder(tokens, index);
    if (index != tokens.size()) {
        throw std::invalid_argument("Preorder has trailing tokens");
    }
    return root;
}

int main() {
    auto root = std::make_unique<Node>(1);
    root->left = std::make_unique<Node>(2);
    root->left->right = std::make_unique<Node>(4);
    root->right = std::make_unique<Node>(3);
    root->right->left = std::make_unique<Node>(5);

    std::vector<Token> tokens;
    serialize_preorder(root.get(), tokens);
    assert(tokens.size() == 11); // 2*n + 1 với n = 5.

    auto restored = deserialize_preorder(tokens);
    std::vector<Token> round_trip;
    serialize_preorder(restored.get(), round_trip);
    assert(round_trip == tokens);

    auto empty = deserialize_preorder({std::nullopt});
    assert(empty == nullptr);
}
```

### 11.1. Quyền sở hữu nút khi khôi phục

Ví dụ dùng `std::unique_ptr`: mỗi nút có đúng một chủ sở hữu; khi cây gốc bị hủy, các cây con được giải phóng đệ quy. Điều này phù hợp với mô hình **cây không chia sẻ nút**.

Nếu dùng con trỏ thô, phải xác định ai chịu trách nhiệm giải phóng nút và tránh giải phóng hai lần. Nếu nhiều nhánh cùng trỏ tới một nút, đó không còn là cây sở hữu độc quyền đơn giản; cần mô hình chia sẻ như `std::shared_ptr` hoặc một định dạng đồ thị có định danh.

### 11.2. Độ sâu đệ quy trong C++

Hai hàm `serialize_preorder` và `build_preorder` đều đệ quy theo chiều cao cây. Cây suy biến có thể làm stack lời gọi tăng tuyến tính theo `n`. Với cây rất sâu, cần chuyển sang thuật toán lặp và cân nhắc cả cách hủy cây: chuỗi `unique_ptr` sâu cũng có thể hủy đệ quy qua destructor.

## 12. So sánh preorder-null và BFS-null

| Tiêu chí | Preorder + null | Level-order/BFS + null |
| --- | --- | --- |
| Thứ tự ghi | Gốc, trái, phải | Từng mức từ trái sang phải |
| Cách dựng tự nhiên | Đệ quy theo cây con | Hàng đợi nút cha |
| Khôi phục cây | Một con trỏ đọc và hai lời gọi con | Hàng đợi, mỗi nút đọc hai token con |
| Số token nếu ghi đủ null | `2n+1` | `2n+1` |
| Bộ nhớ phụ khi mã hóa | `O(h)` đệ quy, hoặc stack lặp | `O(w)` hàng đợi, với `w` là độ rộng mức |
| Bộ nhớ phụ khi khôi phục | `O(h)` stack đệ quy | `O(w)` hàng đợi |
| Điểm dễ nhầm | Phải đọc xong cây trái trước cây phải | Phải đọc đúng hai token con cho mỗi nút cha |

Không có codec nào tốt nhất cho mọi ứng dụng:

- Preorder gọn về logic, dễ chứng minh duy nhất và thường phù hợp cho lưu cây đệ quy.
- BFS cho thấy trực quan hình dạng theo từng mức và phù hợp với cách biểu diễn heap/complete tree.
- Cả hai đều phải ghi null nếu muốn giữ chính xác hình dạng tổng quát bằng một chuỗi đơn.

### 12.1. Có thể bỏ các null cuối chuỗi không?

Một số định dạng level-order bỏ các token null ở cuối để tiết kiệm dung lượng:

```text
Đầy đủ:       1, 2, 3, #, 4, 5, #, #, #, #, #
Bỏ null cuối: 1, 2, 3, #, 4, 5
```

Việc này **có thể** khôi phục được nếu định dạng quy định rõ:

- Các token còn thiếu sau khi hết chuỗi được hiểu là null.
- Thứ tự level-order và quy tắc đọc hai con của mỗi nút được cố định.
- Không có cách hiểu khác cho một chuỗi bị cắt cụt.

Tuy nhiên, khi dùng cùng một chuỗi cho cả lưu trữ và truyền mạng, **không nên tự ý bỏ null cuối** nếu decoder vẫn yêu cầu định dạng đầy đủ. Một chuỗi bị cắt cụt có thể trông giống định dạng đã lược bỏ null. Hãy dùng một phiên bản codec riêng, có metadata hoặc độ dài/kiểm tra toàn vẹn rõ ràng.

## 13. Cây và đồ thị: giới hạn của codec null

Codec preorder-null ở trên giả định dữ liệu là **cây nhị phân đúng nghĩa**:

- Không có chu trình.
- Mỗi nút khác gốc có đúng một cha.
- Không có hai nhánh cùng chia sẻ một nút con.

### 13.1. Nếu có chu trình

Ví dụ:

```text
A.left = B
B.right = A
```

Đây là đồ thị có chu trình, không phải cây. Hàm serialize đệ quy sẽ đi vòng lặp vô hạn hoặc vượt giới hạn stack nếu không có kiểm tra.

### 13.2. Nếu hai nhánh chia sẻ cùng một nút

Ví dụ:

```text
      A
     / \
    B   C
     \ /
      D
```

Nếu `B.right` và `C.left` cùng trỏ đến **một đối tượng D**, cấu trúc có chia sẻ nút. Serializer dạng cây sẽ ghi `D` hai lần và decoder tạo **hai nút D độc lập**. Giá trị và hình dạng nhìn theo nhánh có thể giống, nhưng **danh tính/chia sẻ đối tượng đã mất**.

Nếu cần bảo toàn đồ thị hoặc quan hệ chia sẻ, định dạng phải có **ID nút và tham chiếu**:

```json
{
  "nodes": [
    {"id": "A", "value": "A", "left": "B", "right": "C"},
    {"id": "B", "value": "B", "left": null, "right": "D"},
    {"id": "C", "value": "C", "left": "D", "right": null},
    {"id": "D", "value": "D", "left": null, "right": null}
  ],
  "root": "A"
}
```

Khi đó decoder cần bảng `id → object`, tạo các nút rồi nối tham chiếu; nó cũng cần phát hiện ID trùng, tham chiếu không tồn tại và chu trình nếu hợp đồng không cho phép. Đó là **serialization đồ thị**, một bài toán rộng hơn serialization cây.

## 14. Kiểm thử round-trip và thuộc tính của codec

Một cách kiểm thử hữu ích là:

`decode(encode(T))` phải bằng `T` về cấu trúc và giá trị.

Với mọi chuỗi `S` hợp lệ chuẩn hóa:

`encode(decode(S)) = S`.

### 14.1. Các cây biên phải thử

| Cấu trúc | Preorder đầy đủ | Số token |
| --- | --- | ---: |
| Cây rỗng | `[#]` | 1 |
| Một nút | `[A,#,#]` | 3 |
| Chỉ có con trái | `[A,B,#,#,#]` | 5 |
| Chỉ có con phải | `[A,#,B,#,#]` | 5 |
| Hai con đều là lá | `[A,B,#,#,C,#,#]` | 7 |
| Đường dài nhiều nút | Giá trị xen kẽ các null ở nhánh thiếu | `2n+1` |
| Giá trị trùng | Các token giá trị có thể giống nhau | `2n+1` |

Hai trường hợp **chỉ có con trái** và **chỉ có con phải** đặc biệt quan trọng: chúng có cùng số nút và cùng số token nhưng chuỗi khác nhau. Nếu serializer quên ghi một vị trí null, decoder có thể biến một cây thành cây kia.

### 14.2. Kiểm thử cấu trúc bằng serializer chuẩn

Thay vì chỉ so sánh giá trị preorder, có thể dùng chính codec có null để kiểm tra round-trip:

```python
def assert_round_trip(root: Node | None) -> None:
    tokens = serialize_preorder(root)
    restored = deserialize_preorder(tokens)
    assert serialize_preorder(restored) == tokens


assert_round_trip(None)
assert_round_trip(Node(1))
assert_round_trip(Node(1, Node(2), None))
assert_round_trip(Node(1, None, Node(2)))
assert_round_trip(Node(7, Node(7), Node(7)))
assert_round_trip(tree)
```

Vì serializer ghi rõ null cho cả hai phía, phép so sánh token cũng kiểm tra **hình dạng** chứ không chỉ giá trị.

### 14.3. Thuộc tính về số lượng

Với mỗi cây nhị phân có `n` nút:

- Có `n` token giá trị.
- Có `n+1` token null.
- Tổng `2n+1` token.
- Sau deserialize, tổng số nút thực vẫn là `n`.
- Số lá của cây dựng lại phải bằng số lá cây gốc.

Nếu số token không đúng, có thể codec đang thiếu null, ghi thừa null hoặc lẫn lộn giữa hai quy ước.

## 15. Độ phức tạp thời gian và bộ nhớ

Với `n` nút thực:

### 15.1. Thời gian

Preorder có null ghi mỗi nút thực một lần và mỗi vị trí null một lần. Tổng token `2n+1`, nên thời gian serialization là **Theta(n)**; cây rỗng xử lý trong `O(1)`.

Decoder đọc mỗi token đúng một lần và tạo mỗi nút thực đúng một lần, nên thời gian deserialization là **Theta(n)**.

BFS cũng có cùng cận thời gian: mỗi nút thực được đưa ra khỏi hàng đợi một lần và sinh hai token con; null token được xử lý một lần.

### 15.2. Bộ nhớ cho chuỗi và cây khôi phục

- Chuỗi token đầy đủ có `2n+1` phần tử ⇒ `O(n)` bộ nhớ.
- Cây khôi phục có `n` nút ⇒ `O(n)` bộ nhớ.
- Preorder đệ quy dùng stack lời gọi `O(h+1)`.
- BFS dùng hàng đợi `O(w)`, với `w` là số nút lớn nhất trên một mức.
- Nếu cần giữ cả chuỗi token lẫn cây mới cùng lúc, tổng bộ nhớ là `O(n)` ngoài cấu trúc phụ.

Với cây cân bằng/hoàn hảo, `h=O(log n)` và độ rộng mức cuối có thể `Theta(n)`. Với cây đường thẳng, `h=Theta(n)` nhưng `w=1`. Vì vậy preorder và BFS có đặc tính bộ nhớ phụ khác nhau tùy hình dạng.

### 15.3. Kích thước byte không nhất thiết là `O(n)` byte

Nếu mỗi giá trị có độ dài khác nhau, tổng byte còn phụ thuộc kích thước mã hóa của giá trị. Một cây có `n` nút nhưng mỗi nút chứa chuỗi rất dài sẽ tạo thông điệp lớn hơn nhiều so với `2n+1` token đơn giản.

Khi ước lượng bộ nhớ hoặc băng thông, hãy tách:

- Số token.
- Số byte cho marker/dấu phân cách/tag.
- Số byte cho giá trị.
- Metadata phiên bản và độ dài.

## 16. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ lưu giá trị theo preorder | Mất vị trí con trái/phải và hình dạng cây | Ghi null cho mọi vị trí con rỗng |
| Dùng null marker có thể trùng giá trị nút | Không phân biệt được dữ liệu và cấu trúc | Dùng token có tag, escape hoặc length-prefix |
| Dùng preorder decoder cho chuỗi BFS | Đọc sai thứ tự cây con | Gắn tên/phiên bản codec vào định dạng |
| Quên ghi con phải rỗng sau khi đọc con trái | Parser bị lệch, cây dựng sai | Mỗi nút luôn mã hóa hai vị trí con |
| Không kiểm tra cuối chuỗi sau khi dựng gốc | Chấp nhận token thừa | Bắt buộc con trỏ đọc bằng số token |
| Không kiểm tra thiếu token | Lỗi truy cập hoặc cây dựng dở | Kiểm tra biên trước mỗi lần đọc |
| Xem chuỗi rỗng là cây rỗng dù codec dùng marker | Nhập nhằng giữa dữ liệu thiếu và cây rỗng | Quy định cây rỗng bằng đúng một null token |
| Tạo con của một token null trong BFS | Hàng đợi phát sinh null vô hạn | Null chỉ ghi marker, không sinh con |
| Bỏ null cuối mà không đổi hợp đồng decoder | Chuỗi bị cắt cụt có thể bị hiểu sai | Định nghĩa codec lược bỏ riêng hoặc giữ đầy đủ |
| Giả định giá trị nút phải duy nhất | Loại bỏ dữ liệu trùng hợp lệ | Dùng null marker để bảo toàn cấu trúc |
| Dùng đệ quy cho cây có chiều sâu không giới hạn | Tràn stack hoặc vượt recursion limit | Dùng parser lặp hoặc giới hạn độ sâu |
| Serialize đồ thị có chu trình bằng codec cây | Đệ quy vô hạn | Dùng ID/reference và visited map |
| Không phân biệt chia sẻ nút với hai bản sao cùng giá trị | Mất danh tính đối tượng khi khôi phục | Chọn codec đồ thị nếu cần bảo toàn alias |
| So sánh hai cây chỉ bằng preorder giá trị | Hai hình dạng khác nhau có thể cho cùng chuỗi | So sánh codec có null hoặc so sánh cấu trúc trực tiếp |
| Lưu hash code hoặc địa chỉ nút thay cho giá trị/ID ổn định | Không thể khôi phục đáng tin cậy qua tiến trình | Mã hóa dữ liệu và định danh theo hợp đồng bền vững |

## 17. Bài tập vận dụng

**Bài 1 — Vì sao cần null?** Vẽ hai cây khác hình dạng nhưng có cùng preorder chỉ chứa giá trị `[1,2]`. Viết chuỗi preorder có null của từng cây.

**Bài 2 — Tuần tự hóa.** Với cây:

```text
       8
      / \
     3   10
      \    \
       6    14
```

Hãy viết chuỗi preorder có null marker. Đếm số token giá trị, token null và tổng token.

**Bài 3 — Khôi phục.** Dựng cây từ chuỗi `[5,2,None,None,9,7,None,None,None]`. Vẽ cây kết quả và cho biết số nút, số lá, chiều cao theo cạnh.

**Bài 4 — Đếm null.** Chứng minh cây nhị phân có `n` nút thực có đúng `n+1` vị trí con rỗng. Vì sao tổng token preorder đầy đủ là `2n+1`?

**Bài 5 — Token sai.** Phân loại các chuỗi sau là hợp lệ, thiếu token hay thừa token theo preorder-null: (a) `[None]`; (b) `[1,None,None]`; (c) `[1,None]`; (d) `[None,2]`; (e) `[1,None,None,2]`.

**Bài 6 — Giá trị trùng.** Hai nút trong cây cùng có giá trị `7`. Codec có null marker có khôi phục đúng hai vị trí khác nhau không? Giải thích vì sao không cần khóa giá trị duy nhất.

**Bài 7 — BFS.** Viết chuỗi level-order có null đầy đủ cho cây ở Bài 2. Mô tả cách decoder biết mỗi nút cha cần đọc bao nhiêu token con.

**Bài 8 — Kiểm thử parser.** Nêu ít nhất sáu trường hợp kiểm thử gồm cây rỗng, một nút, chỉ con trái, chỉ con phải, giá trị trùng, chuỗi thiếu và chuỗi thừa.

**Bài 9 — Chi phí.** Với cây `n` nút cao `h` và rộng tối đa `w`, so sánh bộ nhớ phụ của preorder đệ quy và BFS. Khi nào nên chọn parser lặp?

**Bài 10 — Cây hay đồ thị?** Nếu hai nút cha cùng trỏ tới một đối tượng con, codec preorder-null khôi phục điều gì? Nếu cần giữ việc chia sẻ đúng một đối tượng, phải bổ sung thông tin nào?

**Bài 11 — Định dạng chuỗi.** Vì sao chuỗi giá trị `"New,York"` gây vấn đề nếu dùng dấu phẩy làm dấu phân cách mà không escape? Nêu hai cách giải quyết.

**Bài 12 — Thuộc tính round-trip.** Phát biểu hai tính chất cần kiểm tra cho `serialize` và `deserialize`. Vì sao chỉ so preorder không có null là chưa đủ?

<details>
<summary>Gợi ý đáp án</summary>

1. Cây A có gốc 1 và con trái 2: `[1,2,#,#,#]`. Cây B có gốc 1 và con phải 2: `[1,#,2,#,#]`.
2. Preorder: `[8,3,#,6,#,#,10,#,14,#,#]`. Có 5 token giá trị, 6 token null, tổng 11 token.
3. Cây có gốc 5; con trái 2 là lá; con phải 9 có con trái 7. Có 4 nút, 2 lá (2 và 7), chiều cao 2 cạnh.
4. Có `2n` vị trí con; cây không rỗng có `n-1` cạnh thật, nên null là `2n-(n-1)=n+1`. Cộng `n` token giá trị được `2n+1` token.
5. (a) Hợp lệ, cây rỗng. (b) Hợp lệ, một nút. (c) Thiếu token cho con phải. (d) Thừa token sau cây rỗng. (e) Thừa token sau khi cây gốc đã hoàn tất.
6. Có. Giá trị 7 được ghi ở các vị trí token khác nhau, còn null marker giữ vị trí trái/phải; equality của giá trị không quyết định cấu trúc.
7. Với cây Bài 2: `[8,3,10,#,6,#,14,#,#,#,#]`. Mỗi nút thực được lấy khỏi queue sẽ tiêu thụ đúng hai token, một cho trái và một cho phải.
8. Ví dụ: `[None]`; `[1,None,None]`; `[1,2,None,None,None]`; `[1,None,2,None,None]`; `[7,7,None,None,None]`; chuỗi thiếu `[1,None]`; chuỗi thừa `[None,1]`.
9. Preorder đệ quy dùng `O(h+1)` stack; BFS dùng `O(w)` hàng đợi. Cây sâu có thể làm đệ quy tràn stack, khi đó dùng parser lặp hoặc BFS nếu giới hạn bộ nhớ hàng đợi chấp nhận được.
10. Codec cây ghi đối tượng con hai lần và decoder tạo hai bản sao độc lập; nó không giữ alias. Cần ID nút và token tham chiếu đến ID, kèm bảng ánh xạ ID→object.
11. Dấu phẩy trong giá trị bị hiểu nhầm là ranh giới token. Có thể escape dấu phẩy hoặc dùng length-prefix/tagged JSON.
12. Với cây: `decode(encode(T))` phải bằng `T` về cấu trúc và giá trị. Với chuỗi hợp lệ chuẩn hóa: `encode(decode(S)) = S`. Preorder chỉ giá trị không ghi null nên hai cây trái/phải khác nhau có thể cho cùng chuỗi.

</details>

## 18. Ghi nhớ

**Tuần tự hóa cây phải giữ cả giá trị và hình dạng.** Với cây nhị phân, preorder có null marker dùng quy tắc `Tree := # | Value Tree Tree`. Mỗi nút thực ghi một token giá trị, mỗi vị trí con rỗng ghi một token null; do đó cây có `n` nút tạo đúng `n+1` token null và `2n+1` token tổng cộng. Decoder dùng một con trỏ đọc để dựng cây trái rồi cây phải; khi hoàn tất phải tiêu thụ **đúng toàn bộ chuỗi**.

BFS cũng có thể ghi đầy đủ hai vị trí con của mỗi nút và khôi phục bằng hàng đợi, nhưng **không dùng decoder BFS cho chuỗi preorder**. Khi thiết kế định dạng thực tế, hãy xác định cách mã hóa giá trị, marker/tag, dấu phân cách, phiên bản và kiểm tra dữ liệu lỗi. Codec cây giả định không có chu trình hoặc chia sẻ nút; nếu cần giữ danh tính và tham chiếu của đồ thị, hãy dùng định dạng ID/reference phù hợp.
