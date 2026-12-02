# Cây radix, Patricia trie và cách phân biệt bit của khóa

Trong chương **Trie và chỉ mục chuỗi** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, cây radix và Patricia trie là các cấu trúc tìm kiếm dựa trên tiền tố và những vị trí phân biệt giữa khóa. Chúng hữu ích khi dữ liệu là chuỗi, địa chỉ mạng, khóa nhị phân hoặc các định danh có chung nhiều ký tự đầu.

Trie thông thường đi theo từng ký tự hoặc từng bit. Khi nhiều khóa có chung tiền tố dài, cây có thể chứa nhiều nút chỉ có một nhánh con. **Radix tree** nén các đoạn đường đi đó thành nhãn cạnh gồm nhiều ký tự hoặc chữ số. **Patricia trie** chỉ giữ những vị trí thực sự phân biệt các khóa; trong biến thể nhị phân, mỗi nút nhánh lưu vị trí bit đầu tiên khác nhau giữa hai nhóm khóa.

Bài học phân biệt ba cách biểu diễn:

- Trie thông thường: mỗi cạnh thường biểu diễn một ký tự hoặc một bit.
- Radix trie: một cạnh có thể biểu diễn cả một đoạn chuỗi; các đường đi đơn được nén.
- Binary Patricia trie: nút trong lưu **bit phân biệt (critical bit)**, còn lá lưu khóa đầy đủ để xác minh kết quả.

Ta sẽ xem cách nén đường đi, xử lý khóa là tiền tố của khóa khác, tìm bit khác nhau bằng XOR, chèn và xóa trong Patricia trie, rồi cài đặt cây Patricia nhị phân cho khóa số nguyên có độ rộng cố định bằng Python.

Trong bức tranh cấu trúc dữ liệu rộng hơn, mảng và danh sách liên kết lưu phần tử theo vị trí hoặc liên kết; stack và queue quản lý thứ tự truy cập; bảng băm tra cứu theo khóa; cây và heap tổ chức dữ liệu phân cấp hoặc theo độ ưu tiên; đồ thị biểu diễn quan hệ giữa các đỉnh. Trie là một họ cây chuyên biệt, khai thác tiền tố và các ký hiệu phân biệt để lập chỉ mục chuỗi hoặc khóa bit.

## 1. Từ trie thông thường đến radix tree

Trie là cây tìm kiếm mà đường đi từ root tới một vị trí biểu diễn tiền tố của khóa. Với tập từ `to`, `tea`, `ten`, `in`, `inn`, một trie ký tự có thể chia sẻ các nhánh đầu:

~~~text
(root)
 ├─ t
 │  ├─ o*
 │  └─ e
 │     ├─ a*
 │     └─ n*
 └─ i
    └─ n*
       └─ n*
~~~

Dấu `*` biểu thị một nút kết thúc từ. Một nút vừa kết thúc một từ vừa có con vẫn hợp lệ, vì có thể tồn tại từ dài hơn bắt đầu bằng từ đó.

### 1.1. Nén các đường đi đơn

Giả sử chỉ mục lưu các chuỗi:

~~~text
international
internet
internal
interval
~~~

Nhiều ký tự đầu được dùng chung. Trie một ký tự trên mỗi cạnh có thể tạo nhiều nút nối tiếp chỉ có một con. Những nút này không tạo ra lựa chọn khi tìm kiếm.

Radix tree nén các đoạn nối tiếp như vậy:

~~~text
Trie theo từng ký tự:

(root) - i - n - t - e - r - ...

Radix tree:

(root) - "int" - ...
~~~

Thay vì lưu một nút cho mỗi ký tự của đoạn chung, radix tree lưu nhãn cạnh là một chuỗi con. Một cạnh có thể mang `inter`, `nation` hoặc một đoạn khác tùy vị trí phân nhánh.

### 1.2. Bất biến của radix tree

- Nhãn của mỗi cạnh là một ký tự, chữ số hoặc chuỗi không rỗng.
- Các cạnh đi ra từ cùng một nút có ký tự đầu khác nhau nếu dùng bảng chữ cái ký tự.
- Nút có nhiều nhánh biểu diễn điểm phân biệt giữa các tiền tố.
- Nút kết thúc khóa được đánh dấu riêng, thường bằng `terminal = True`.
- Một nút terminal có thể đồng thời có các cạnh con.

Nhãn cạnh có thể được lưu bằng chuỗi độc lập hoặc lát cắt tham chiếu vào vùng lưu trữ chuỗi. Cách lưu ảnh hưởng chi phí bộ nhớ và sao chép, nhưng không thay đổi ý nghĩa cấu trúc.

Với dữ liệu văn bản, cần chọn nhất quán đơn vị ký hiệu: Unicode code point hay byte sau khi mã hóa (chẳng hạn UTF-8). Nếu hệ thống chuẩn hóa Unicode hoặc không phân biệt hoa/thường, phải áp dụng cùng quy tắc trước khi chèn và tìm kiếm. Khóa chuỗi rỗng có thể được biểu diễn bằng cách đánh dấu root là terminal; tiền tố rỗng khớp mọi khóa đã lưu.

### 1.3. Ví dụ nén cạnh và khóa tiền tố

Với các khóa `car`, `cart`, `cat` và `dog`:

~~~text
(root)
 ├─ "ca"
 │   ├─ "r" [terminal]
 │   │   └─ "t" [terminal]
 │   └─ "t" [terminal]
 └─ "dog" [terminal]
~~~

Tại nút sau `ca`, hai nhánh `r` và `t` khác nhau. Từ `car` kết thúc tại nút sau `r`, nhưng `cart` tiếp tục qua cạnh `t`. Vì thế terminal là thuộc tính độc lập với việc nút có con hay không.

## 2. Nén tiền tố và thao tác trên radix tree

Một cấu trúc chỉ mục chuỗi phải phân biệt khóa kết thúc tại vị trí hiện tại, khóa tiếp tục đi sâu hơn và truy vấn dừng giữa một nhãn cạnh.

### 2.1. Exact search và prefix search

**Exact search** hỏi một khóa có tồn tại đầy đủ hay không. Truy vấn phải khớp hết các nhãn cạnh và kết thúc ở nút có `terminal = True`.

**Prefix search** hỏi có khóa nào bắt đầu bằng tiền tố đã cho hay không. Nếu tiền tố kết thúc giữa một nhãn cạnh nhưng toàn bộ tiền tố đã khớp, kết quả vẫn là có.

Ví dụ cạnh có nhãn `ation`:

- Tìm chính xác `ata`: không khớp.
- Kiểm tra tiền tố `at`: nếu `at` khớp phần đầu cạnh `ation`, vẫn có khóa nằm dưới nhánh này.
- Tìm chính xác `ation`: phải đi hết nhãn cạnh và tới nút terminal.

### 2.2. Tách cạnh khi chèn

Giả sử một nút hiện có cạnh nhãn `compression` và ta muốn chèn khóa mới có phần còn lại là `compare`. Tìm **longest common prefix (LCP)** của hai chuỗi:

~~~text
Cạnh cũ:     compression
Khóa mới:    compare
             ^^^
LCP:         comp

Tách thành:

             "comp"
                |
              (middle)
              /      \
       "ression"     "are"
        nhánh cũ    nhánh mới
~~~

Các bước chèn tổng quát:

1. Tại nút hiện tại, chọn cạnh có ký tự đầu trùng ký tự đầu của phần khóa còn lại.
2. Tính LCP giữa nhãn cạnh và phần khóa còn lại.
3. Nếu toàn bộ nhãn cạnh khớp, đi xuống nút con và tiếp tục.
4. Nếu chỉ khớp một phần, tách cạnh tại vị trí LCP.
5. Tạo cạnh cho phần hậu tố mới, hoặc đánh dấu nút giữa terminal nếu khóa mới kết thúc tại đó.
6. Nếu không có cạnh phù hợp, thêm cạnh mới chứa toàn bộ hậu tố còn lại.

Nút giữa có thể là terminal nếu khóa mới kết thúc đúng tại vị trí tách. Nếu không, nó có hai cạnh con chứa các hậu tố tương ứng.

### 2.3. Nén lại sau khi xóa

Khi xóa một khóa, bỏ cờ terminal hoặc payload tại nút kết thúc. Sau đó có thể rút gọn:

- Nút không terminal và không có con: xóa nút cùng cạnh đi vào nó.
- Nút không terminal và chỉ có một con: nối nhãn cạnh đi vào với nhãn cạnh đi ra, rồi bỏ nút trung gian.
- Nút terminal: giữ lại ngay cả khi chỉ có một con, vì nó đại diện cho một khóa đã lưu.

Quy tắc này duy trì đặc tính nén mà không làm mất các khóa là tiền tố của khóa khác.

## 3. Patricia trie và binary Patricia trie

Tên **Patricia trie** thường được dùng cho họ trie đã nén đường đi. Trong bài này, ta tập trung vào biến thể **binary Patricia trie**: khóa được xem như chuỗi bit có độ rộng cố định; mỗi nút trong kiểm tra một vị trí bit phân biệt, và mỗi lá lưu toàn bộ khóa.

Khác với trie nhị phân thông thường, Patricia không tạo một nút cho mọi bit. Nó chỉ tạo nút tại các vị trí mà ít nhất hai khóa trong tập đang được phân chia có giá trị bit khác nhau.

### 3.1. Nút nhánh và nút lá

Một binary Patricia trie có hai loại nút:

- **Leaf:** lưu khóa đầy đủ và giá trị đi kèm.
- **Branch:** lưu chỉ số bit cần kiểm tra, cùng hai nhánh `zero` và `one`.

Tại một branch có chỉ số bit `b`:

- Nếu bit `b` của khóa bằng 0, đi nhánh `zero`.
- Nếu bit `b` bằng 1, đi nhánh `one`.

Nút trong không cần lưu bản sao toàn bộ khóa. Nó chỉ cần vị trí bit phân biệt; lá giữ khóa đầy đủ để kiểm tra chính xác sau khi đi hết đường tìm kiếm.

### 3.2. Vì sao lá vẫn phải lưu khóa đầy đủ?

Một đường tìm kiếm chỉ kiểm tra một số bit được chọn. Không phải mọi bit của khóa đều được kiểm tra trên đường đó.

Vì vậy sau khi đến lá, phải so sánh khóa truy vấn với khóa lưu trong lá. Nếu khác nhau, khóa truy vấn không tồn tại dù nó đã đi theo đúng các nhánh bit đã kiểm tra.

Đây là bước xác minh cần thiết của Patricia trie.

### 3.3. Quy ước đánh số bit

Ta dùng khóa không dấu có độ rộng `W` bit và đánh số từ bit có trọng số lớn nhất:

~~~text
W = 8

Bit index:  0 1 2 3 4 5 6 7
Giá trị:    0 0 1 0 1 1 0 0
            ^             ^
          MSB             LSB
~~~

- Bit index `0` là bit trái nhất (most significant bit, MSB).
- Bit index `W-1` là bit phải nhất (least significant bit, LSB).
- Nhánh `zero` ứng với bit 0.
- Nhánh `one` ứng với bit 1.

Một số tài liệu đánh số từ LSB hoặc dùng quy ước chỉ số khác. Thuật toán không đổi nếu nhất quán, nhưng không được trộn hai quy ước trong cùng một implementation.

## 4. Bit phân biệt đầu tiên và phép XOR

Cho hai khóa nhị phân có cùng độ rộng. **Bit phân biệt đầu tiên** là vị trí từ trái sang phải mà hai khóa có giá trị khác nhau.

Ví dụ với 8 bit:

~~~text
A = 0010 1100
B = 0011 1100
    ^
    bit index 3
~~~

Hai khóa có cùng các bit ở vị trí 0, 1, 2; bit đầu tiên khác nhau là vị trí 3.

### 4.1. Tìm bit khác nhau bằng XOR

XOR có tính chất:

- `0 XOR 0 = 0`
- `1 XOR 1 = 0`
- `0 XOR 1 = 1`
- `1 XOR 0 = 1`

Do đó `A XOR B` có bit 1 chính xác ở các vị trí mà hai khóa khác nhau. Vị trí bit 1 ngoài cùng bên trái trong kết quả XOR chính là bit phân biệt đầu tiên.

~~~text
A       = 0010 1100
B       = 0011 1100
A XOR B = 0001 0000
          ^
          bit index 3
~~~

### 4.2. Tính chỉ số bằng bit_length

Với độ rộng `W`, nếu `xor = A ^ B` khác 0 thì:

\[
first\_diff = W - xor.bit\_length()
\]

`bit_length()` cho biết độ dài nhị phân của XOR, không tính các số 0 đứng đầu. Lấy `W` trừ đi độ dài này sẽ cho chỉ số từ trái sang.

Ví dụ `W=8`, `xor=0b00010000`:

- `xor.bit_length() = 5`.
- `first_diff = 8 - 5 = 3`.

Nếu `xor == 0`, hai khóa bằng nhau và không có bit phân biệt.

### 4.3. Đọc bit tại chỉ số MSB-first

Với chỉ số `i` từ trái sang phải, vị trí dịch phải là `W - 1 - i`:

\[
bit(x,i)=(x \gg (W-1-i))\ \&\ 1
\]

Hàm đọc bit:

~~~python
def bit_at(key: int, index: int, width: int) -> int:
    shift = width - 1 - index
    return (key >> shift) & 1
~~~

## 5. Bất biến của binary Patricia trie

Binary Patricia trie dựa trên các bất biến:

1. Mỗi lá lưu một khóa hoàn chỉnh và một giá trị.
2. Mỗi branch có đúng hai nhánh `zero` và `one`.
3. Chỉ số bit của branch nằm trong khoảng 0 tới `W-1`.
4. Trên mỗi đường từ root xuống lá, chỉ số bit tăng nghiêm ngặt.
5. Mọi lá ở nhánh `zero` của branch bit `b` có bit `b` bằng 0.
6. Mọi lá ở nhánh `one` của branch bit `b` có bit `b` bằng 1.
7. Không có hai lá lưu cùng một khóa.
8. Với `n` khóa phân biệt, cây có `n` lá và `n-1` branch nếu `n > 0`.

### 5.1. Vì sao chỉ số bit tăng nghiêm ngặt?

Một branch ở bit `b` đã chia các khóa theo giá trị tại bit `b`. Bên trong mỗi nhánh, các khóa có cùng giá trị bit `b`. Nếu tiếp tục kiểm tra lại bit `b` thì kết quả luôn giống nhau, không tạo thêm sự phân biệt.

Vì thế các branch phía dưới phải kiểm tra bit có chỉ số lớn hơn `b`. Nhờ điều kiện này, một đường đi không thể kiểm tra lại cùng vị trí hoặc quay ngược về một bit có trọng số lớn hơn.

### 5.2. Vì sao có n-1 branch?

Mỗi branch có đúng hai con. Với một cây nhị phân đầy đủ có `L` lá và `I` nút trong:

\[
2I=I+L-1
\]

Vế trái là số cạnh tính theo hai con của mỗi nút trong; vế phải là số cạnh của cây có `I+L` nút. Suy ra:

\[
I=L-1
\]

Do đó với `n` khóa phân biệt, số branch là `n-1`. Patricia trie không cần một nút cho mỗi bit của mỗi khóa.

## 6. Tìm kiếm trong binary Patricia trie

Tìm kiếm đi qua các branch theo thứ tự chỉ số bit tăng dần:

~~~text
SEARCH(key):
    node = root

    while node là Branch:
        b = node.bit
        if bit(key, b) == 0:
            node = node.zero
        else:
            node = node.one

    nếu node là Leaf và node.key == key:
        trả về node.value
    ngược lại:
        không tìm thấy
~~~

Điểm quan trọng là tìm kiếm **không dừng ngay khi đến lá**. Nó phải xác minh khóa đầy đủ vì đường đi chỉ kiểm tra các bit phân biệt đã lưu.

### 6.1. Ví dụ tìm kiếm

Giả sử có ba khóa 8 bit:

~~~text
0x10 = 0001 0000
0x30 = 0011 0000
0x50 = 0101 0000
~~~

Hai khóa `0x10` và `0x30` khác nhau đầu tiên tại bit index 2. Khóa `0x50` khác nhóm đó tại bit index 1.

Cây có thể là:

~~~text
                  Branch(bit=1)
                  /           \
              zero             one
               |                |
          Branch(bit=2)       Leaf 0x50
             /      \
          zero      one
           |          |
        Leaf 0x10   Leaf 0x30
~~~

Tìm `0x30`:

1. Bit 1 của `0x30` là 0, đi `zero`.
2. Bit 2 của `0x30` là 1, đi `one`.
3. Tới lá `0x30`, so sánh toàn bộ khóa và xác nhận thành công.

Tìm một khóa khác không có trong cây có thể đi tới một lá hiện có, nhưng phép so sánh toàn khóa sẽ từ chối.

## 7. Chèn khóa và tạo branch tại bit phân biệt

Chèn vào Patricia trie có một điểm khác với trie thông thường: ta không đi qua từng bit. Ta tìm một lá ứng viên trước, rồi xác định bit đầu tiên khác nhau giữa khóa mới và khóa ở lá đó.

Các bước:

1. Dùng các branch hiện có để tìm lá ứng viên.
2. Nếu khóa lá bằng khóa mới, cập nhật giá trị hoặc báo khóa đã tồn tại.
3. Tính bit phân biệt đầu tiên giữa hai khóa.
4. Đi lại từ root, chỉ đi qua các branch có chỉ số bit nhỏ hơn bit phân biệt.
5. Chèn branch mới tại vị trí vừa dừng.
6. Một con của branch mới là cây con cũ; con còn lại là lá mới.
7. Chọn nhánh `zero`/`one` dựa trên bit phân biệt của khóa mới.

### 7.1. Vì sao phải chèn đúng thứ tự bit?

Giả sử các branch trên đường đi đang kiểm tra bit 1 rồi bit 4. Khóa mới khác lá ứng viên tại bit 3.

Branch mới phải được đặt **sau bit 1 nhưng trước bit 4**. Nếu đặt dưới branch bit 4, đường đi có thể kiểm tra bit 4 trước bit 3, vi phạm thứ tự tăng nghiêm ngặt và có thể đưa khóa mới vào sai nhánh.

### 7.2. Ví dụ thêm khóa thứ ba

Với:

~~~text
A = 0001 0000
B = 0101 0000
C = 0011 0000
~~~

A và B khác đầu tiên tại bit 1:

~~~text
Branch(bit=1)
├─ zero: A
└─ one:  B
~~~

Khi thêm C:

- Tìm theo branch bit 1: bit của C là 0, nên đến lá A.
- So sánh C với A: bit khác đầu tiên là bit 2.
- Đi lại từ root: branch bit 1 nhỏ hơn 2, nên đi xuống nhánh zero.
- Gặp lá A và chèn branch bit 2 tại đây.

Kết quả:

~~~text
Branch(bit=1)
├─ zero: Branch(bit=2)
│         ├─ zero: A
│         └─ one:  C
└─ one:  B
~~~

Các branch vẫn theo thứ tự bit tăng dần: 1 rồi 2.

## 8. Xóa khóa trong binary Patricia trie

Vì mỗi branch có đúng hai con, khi xóa một lá không cần giữ lại branch cha của nó:

1. Tìm lá theo các branch bit.
2. Nếu lá không lưu đúng khóa cần xóa, trả về không thành công.
3. Tìm anh em (sibling) của lá: nhánh còn lại của parent.
4. Xóa parent cùng lá khỏi cây.
5. Nối sibling trực tiếp vào vị trí trước đó của parent.
6. Giảm số khóa đi một.

Nếu parent là root, sibling trở thành root mới. Nếu parent nằm dưới một branch khác, thay liên kết từ grandparent tới parent bằng sibling.

### 8.1. Vì sao không cần tái tạo branch?

Branch cha chỉ tồn tại để phân biệt hai nhóm con. Sau khi xóa một trong hai lá hoặc cây con, branch đó chỉ còn một nhánh hữu ích. Nén nó đi bằng cách đưa nhánh còn lại lên vị trí của nó giữ nguyên mọi quyết định phân biệt cần thiết.

Các branch phía trên vẫn hợp lệ vì sibling vốn nằm dưới cùng các quyết định bit của parent. Những branch bên trong sibling có chỉ số bit lớn hơn parent, nên thứ tự tăng vẫn được bảo toàn khi đưa sibling lên.

## 9. Cài đặt binary Patricia trie cho khóa số nguyên độ rộng cố định

Ta dùng khóa không dấu nằm trong khoảng:

\[
0 \le key < 2^W
\]

`W` được cố định khi tạo trie. Điều này bảo đảm mọi khóa có cùng số bit, kể cả các số có nhiều bit 0 ở đầu.

Mỗi lá lưu `key` và `value`. Mỗi branch lưu `bit`, `zero`, `one`.

Ví dụ Python dùng cú pháp kiểu hợp nhất `A | B` và `dataclass(slots=True)`, nên cần Python 3.10 trở lên.

~~~python
from __future__ import annotations
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class PatriciaLeaf:
    key: int
    value: object


@dataclass(eq=False, slots=True)
class PatriciaBranch:
    bit: int
    zero: PatriciaNode
    one: PatriciaNode


PatriciaNode = PatriciaLeaf | PatriciaBranch


class BinaryPatriciaTrie:
    def __init__(self, width: int):
        if not isinstance(width, int) or isinstance(width, bool):
            raise TypeError("width phải là số nguyên")
        if width <= 0:
            raise ValueError("width phải lớn hơn 0")

        self.width = width
        self.root: PatriciaNode | None = None
        self.size = 0

    def _check_key(self, key: int) -> None:
        if not isinstance(key, int) or isinstance(key, bool):
            raise TypeError("Khóa phải là số nguyên")
        if key < 0 or key >= (1 << self.width):
            raise ValueError("Khóa nằm ngoài độ rộng đã khai báo")

    def _bit(self, key: int, index: int) -> int:
        shift = self.width - 1 - index
        return (key >> shift) & 1

    def _first_diff_bit(self, a: int, b: int) -> int:
        xor = a ^ b
        if xor == 0:
            raise ValueError("Hai khóa bằng nhau, không có bit phân biệt")
        return self.width - xor.bit_length()

    def _find_leaf(self, key: int) -> PatriciaLeaf | None:
        node = self.root

        while isinstance(node, PatriciaBranch):
            if self._bit(key, node.bit) == 0:
                node = node.zero
            else:
                node = node.one

        return node

    def contains(self, key: int) -> bool:
        self._check_key(key)
        leaf = self._find_leaf(key)
        return leaf is not None and leaf.key == key

    def get(self, key: int):
        self._check_key(key)
        leaf = self._find_leaf(key)

        if leaf is None or leaf.key != key:
            raise KeyError(key)

        return leaf.value

    def insert(self, key: int, value: object) -> bool:
        """Thêm khóa; cập nhật value nếu khóa đã tồn tại.

        Trả True nếu thêm khóa mới, False nếu chỉ cập nhật value.
        """
        self._check_key(key)

        if self.root is None:
            self.root = PatriciaLeaf(key, value)
            self.size = 1
            return True

        candidate = self._find_leaf(key)

        if candidate.key == key:
            candidate.value = value
            return False

        diff_bit = self._first_diff_bit(key, candidate.key)
        new_leaf = PatriciaLeaf(key, value)

        parent = None
        parent_side = None
        current = self.root

        # Đi qua các branch có bit đứng trước bit phân biệt.
        while (
            isinstance(current, PatriciaBranch)
            and current.bit < diff_bit
        ):
            parent = current
            parent_side = self._bit(key, current.bit)

            if parent_side == 0:
                current = current.zero
            else:
                current = current.one

        # Chèn branch mới trước current.
        if self._bit(key, diff_bit) == 0:
            new_branch = PatriciaBranch(
                bit=diff_bit,
                zero=new_leaf,
                one=current,
            )
        else:
            new_branch = PatriciaBranch(
                bit=diff_bit,
                zero=current,
                one=new_leaf,
            )

        if parent is None:
            self.root = new_branch
        elif parent_side == 0:
            parent.zero = new_branch
        else:
            parent.one = new_branch

        self.size += 1
        return True

    def delete(self, key: int) -> bool:
        """Xóa khóa; trả False nếu khóa không tồn tại."""
        self._check_key(key)

        if self.root is None:
            return False

        if isinstance(self.root, PatriciaLeaf):
            if self.root.key != key:
                return False
            self.root = None
            self.size = 0
            return True

        grandparent = None
        parent = None
        parent_side = None
        side = None
        current = self.root

        while isinstance(current, PatriciaBranch):
            grandparent = parent
            parent = current
            parent_side = side

            side = self._bit(key, current.bit)
            current = current.zero if side == 0 else current.one

        if current.key != key:
            return False

        # Bỏ parent và lá hiện tại; đưa sibling lên thay parent.
        sibling = parent.one if side == 0 else parent.zero

        if grandparent is None:
            self.root = sibling
        elif parent_side == 0:
            grandparent.zero = sibling
        else:
            grandparent.one = sibling

        self.size -= 1
        return True

    def items(self) -> list[tuple[int, object]]:
        """Trả các cặp theo thứ tự khóa tăng dần."""
        result = []

        def visit(node: PatriciaNode | None) -> None:
            if node is None:
                return

            if isinstance(node, PatriciaLeaf):
                result.append((node.key, node.value))
                return

            # Nhánh zero đứng trước nhánh one theo thứ tự số.
            visit(node.zero)
            visit(node.one)

        visit(self.root)
        return result

    def __len__(self) -> int:
        return self.size

    def validate(self) -> bool:
        """Kiểm tra thứ tự bit, nhánh và số lượng node."""
        if self.root is None:
            return self.size == 0

        seen_nodes = set()
        seen_keys = set()
        leaf_count = 0
        branch_count = 0

        def walk(node, previous_bit, constraints):
            nonlocal leaf_count, branch_count

            if node is None or node in seen_nodes:
                return False
            seen_nodes.add(node)

            if isinstance(node, PatriciaLeaf):
                key = node.key
                if (
                    not isinstance(key, int)
                    or isinstance(key, bool)
                    or key < 0
                    or key >= (1 << self.width)
                    or key in seen_keys
                ):
                    return False

                for bit_index, expected in constraints:
                    if self._bit(key, bit_index) != expected:
                        return False

                seen_keys.add(key)
                leaf_count += 1
                return True

            if not isinstance(node, PatriciaBranch):
                return False

            if not previous_bit < node.bit < self.width:
                return False

            branch_count += 1

            zero_constraints = constraints + ((node.bit, 0),)
            one_constraints = constraints + ((node.bit, 1),)

            return (
                walk(node.zero, node.bit, zero_constraints)
                and walk(node.one, node.bit, one_constraints)
            )

        valid = walk(self.root, -1, ())
        return (
            valid
            and leaf_count == self.size
            and branch_count == leaf_count - 1
        )
~~~

### 9.1. Đọc mã chèn

Đường tìm kiếm chỉ kiểm tra các bit đã được lưu trong branch. Vì vậy `_find_leaf` trả về một lá ứng viên, chưa khẳng định khóa có tồn tại.

Nếu khóa ứng viên khác khóa mới, `_first_diff_bit` tìm vị trí đầu tiên chúng khác nhau. Đây là vị trí cần thêm thông tin phân nhánh mới.

Sau đó vòng lặp chèn quay lại từ root và đi qua mọi branch có `bit < diff_bit`. Nó dừng ngay trước branch có chỉ số lớn hơn, hoặc tại lá. Branch mới được chèn tại vị trí đó, giữ thứ tự tăng nghiêm ngặt của các bit kiểm tra.

### 9.2. Đọc mã xóa

Cây không lưu parent pointer để giảm trường dữ liệu. Khi tìm lá, thuật toán giữ bốn thông tin:

- `parent`: branch trực tiếp chứa lá.
- `side`: lá nằm ở nhánh zero hay one của parent.
- `grandparent`: branch chứa parent.
- `parent_side`: parent nằm ở nhánh nào của grandparent.

Khi bỏ parent, sibling của lá được đưa lên vị trí parent. Nếu parent là root thì sibling trở thành root mới.

### 9.3. Validator kiểm tra điều gì?

`validate()` kiểm tra:

- Không có object node nào xuất hiện hai lần.
- Không có khóa lặp.
- Mọi chỉ số bit tăng nghiêm ngặt trên đường đi.
- Khóa ở nhánh zero/one thực sự có bit tương ứng bằng 0/1.
- Số lá khớp `size`.
- Số branch bằng số lá trừ một.

Validator là công cụ kiểm tra invariant cho ví dụ học tập; nó duyệt toàn cây và có thể tốn O(nW), không phải thao tác tìm kiếm dùng trong ứng dụng. Đệ quy của `items()` và `validate()` có độ sâu bị chặn bởi số branch trên một đường đi (tối đa W); với W rất lớn, có thể đổi sang duyệt stack tường minh để tránh giới hạn đệ quy của ngôn ngữ.

## 10. Kiểm thử Patricia trie bằng ví dụ

Dùng độ rộng 8 bit:

~~~python
trie = BinaryPatriciaTrie(width=8)

assert trie.insert(0x10, "A")
assert trie.insert(0x50, "B")
assert trie.insert(0x30, "C")
assert trie.insert(0x90, "D")

assert len(trie) == 4
assert trie.get(0x10) == "A"
assert trie.get(0x30) == "C"
assert trie.get(0x50) == "B"
assert trie.get(0x90) == "D"
assert trie.validate()

# Chèn trùng khóa chỉ cập nhật value, không tăng size.
assert not trie.insert(0x30, "C-updated")
assert trie.get(0x30) == "C-updated"
assert len(trie) == 4

# items đi theo thứ tự khóa tăng dần.
assert [key for key, _ in trie.items()] == [
    0x10, 0x30, 0x50, 0x90
]

# Khóa chưa tồn tại có thể đi tới một lá khác, nhưng exact search từ chối.
assert not trie.contains(0x31)

# Xóa một lá, rồi kiểm tra lại cấu trúc.
assert trie.delete(0x30)
assert not trie.contains(0x30)
assert trie.validate()
assert len(trie) == 3

# Xóa tiếp các khóa để kiểm tra trường hợp còn một lá và cây rỗng.
assert trie.delete(0x10)
assert trie.delete(0x50)
assert trie.validate()
assert len(trie) == 1

assert trie.delete(0x90)
assert len(trie) == 0
assert trie.validate()
~~~

### 10.1. Kiểm tra bit phân biệt

~~~python
width = 8
a = 0b00101100
b = 0b00111100

xor = a ^ b
first_diff = width - xor.bit_length()

assert xor == 0b00010000
assert first_diff == 3
assert ((a >> (width - 1 - first_diff)) & 1) == 0
assert ((b >> (width - 1 - first_diff)) & 1) == 1
~~~

Ví dụ này xác nhận bit index được đánh số từ MSB: chỉ số 3 là vị trí khác nhau đầu tiên của hai khóa.

## 11. Radix tree theo chuỗi và Patricia theo bit

| Tiêu chí | Radix trie theo chuỗi | Binary Patricia trie |
|---|---|---|
| Đơn vị khóa | Ký tự, byte hoặc chữ số | Bit của khóa |
| Thông tin tại cạnh/nút | Nhãn cạnh là chuỗi con | Branch lưu chỉ số bit phân biệt |
| Nén | Gộp các đoạn đường đi đơn thành nhãn cạnh dài | Bỏ các bit không tạo phân nhánh |
| Điểm phân nhánh | Ký tự đầu tiên khác nhau của các hậu tố | Bit đầu tiên khác nhau |
| Nút kết thúc | Cờ terminal/payload | Lá lưu toàn bộ khóa |
| Khóa có độ dài khác nhau | Tự nhiên với terminal flag | Cần quy ước độ dài/terminator hoặc mã hóa prefix-free |
| Ứng dụng | Từ điển, autocomplete, định tuyến theo tiền tố | Địa chỉ IP, khóa bit, bảng tra cứu nhị phân |

Tên gọi trong tài liệu có thể chồng lấn: Patricia thường được mô tả là một dạng radix trie nén. Trong bài này, ta dùng “radix trie” cho cây có nhãn cạnh chuỗi và “binary Patricia trie” cho biến thể kiểm tra critical bit, để làm rõ hai cách biểu diễn.

### 11.1. Radix theo cơ số r

Radix có nghĩa là cơ số. Một trie có thể phân nhánh theo:

- 2 chữ số: bit 0 và bit 1.
- 10 chữ số: các chữ số thập phân.
- 16 chữ số: các chữ số hex.
- Bảng chữ cái: các ký tự hợp lệ.

Với radix `r`, một nút có tối đa `r` nhánh. Radix tree có thể nén chuỗi chữ số giống nhau giữa các điểm phân nhánh.

Binary Patricia là trường hợp đặc biệt tập trung vào radix 2, nhưng thay vì lưu mọi bit trên đường đi, nó lưu chỉ số bit cần kiểm tra.

## 12. Khóa có độ dài thay đổi và ký hiệu kết thúc

Binary Patricia trong code dùng số nguyên không dấu có cùng độ rộng `W`, vì thế mọi khóa đều có đúng `W` bit. Nếu khóa là chuỗi bit có độ dài khác nhau, cần biểu diễn rõ điểm kết thúc.

Ví dụ:

~~~text
Khóa A: 101
Khóa B: 1010
~~~

Nếu chỉ xét các bit có mặt, A là tiền tố của B. Cấu trúc phải biết A kết thúc sau bit thứ ba, còn B tiếp tục.

Có thể dùng một trong các cách:

1. **Ký hiệu kết thúc riêng:** mở rộng bảng chữ cái với ký hiệu `END` không trùng bit 0/1. Nút phân nhánh phải có khả năng phân biệt ký hiệu này.
2. **Mã hóa prefix-free:** biến mỗi khóa thành chuỗi bit sao cho không khóa nào là tiền tố của khóa khác.
3. **Lưu độ dài khóa:** so sánh cả nội dung và độ dài, đồng thời bảo đảm cấu trúc tìm kiếm biểu diễn được điểm kết thúc.

Với radix trie ký tự, `terminal` thường là cách tự nhiên nhất: nút biểu diễn tiền tố có thể đồng thời là một khóa hoàn chỉnh. Với binary Patricia số nguyên độ rộng cố định, độ dài đã được cố định bởi `W`.

Không nên tự ý thêm một bit 0 hoặc 1 vào cuối mọi khóa mà không chứng minh cách mã hóa đó là không nhập nhằng; sentinel phải có biểu diễn không thể nhầm với dữ liệu.

## 13. Độ phức tạp thời gian và bộ nhớ

Gọi `n` là số khóa phân biệt, `W` là độ rộng bit của khóa Patricia, `L` là độ dài chuỗi truy vấn và `C` là tổng số ký tự trong dữ liệu chuỗi được lưu.

### 13.1. Binary Patricia trie

Mỗi branch kiểm tra một bit và chỉ số bit tăng nghiêm ngặt từ 0 tới `W-1`. Vì vậy một đường tìm kiếm có tối đa `W` branch.

| Thao tác | Độ phức tạp |
|---|---:|
| `contains` / `get` | O(W) |
| `insert` | O(W) |
| `delete` | O(W) |
| Duyệt mọi khóa | O(n) nếu chỉ tính số node; O(nW) nếu sao chép/kiểm tra toàn bộ bit khóa |
| Bộ nhớ node | O(n) |
| Bộ nhớ khóa đầy đủ tại lá | O(nW) bit nếu mỗi khóa lưu riêng |

Với khóa là số nguyên máy có độ rộng cố định (ví dụ 32 hoặc 64 bit), `W` là hằng số của mô hình máy, nên số lần kiểm tra bit bị chặn. Trong phân tích theo độ dài khóa, vẫn nên giữ O(W).

Cây có `n` lá và `n-1` branch, nên tổng số node là O(n). Patricia tránh tạo `W` node cho mỗi khóa, nhưng vẫn cần lưu khóa ở lá để xác minh chính xác.

### 13.2. Radix trie theo chuỗi

Với chuỗi dài `L`:

| Thao tác | Độ phức tạp điển hình |
|---|---:|
| Exact search | O(L) |
| Prefix search | O(P), với P là độ dài tiền tố |
| Insert | O(L) ký tự được so sánh, cộng chi phí tách cạnh |
| Delete và nén lại | O(L) trên đường tìm khóa |
| Bộ nhớ | Phụ thuộc tổng độ dài nhãn cạnh và số nút |

Nếu bảng con là hash map, việc chọn cạnh theo ký tự đầu có chi phí kỳ vọng O(1). Nếu dùng mảng kích thước bảng chữ cái, chi phí truy cập O(1) nhưng mỗi nút có thể tốn nhiều ô trống.

### 13.3. Chọn cấu trúc theo dữ liệu

- Cần autocomplete hoặc tìm theo tiền tố chuỗi: radix trie là lựa chọn tự nhiên.
- Khóa là địa chỉ IP hoặc chuỗi bit cố định: binary Patricia phù hợp.
- Cần tìm chuỗi con bất kỳ, không chỉ tiền tố: trie không tự giải quyết toàn bộ bài toán; có thể cần suffix array/tree hoặc chỉ mục khác.
- Bộ nhớ là giới hạn chính: so sánh số node, cách lưu nhãn cạnh, bảng con và chi phí sao chép chuỗi trước khi chọn.

## 14. Những lỗi thường gặp

1. **Nhầm radix tree với trie một ký tự trên mỗi cạnh.** Radix tree nén các đoạn đường đi thành nhãn cạnh dài.
2. **Cho rằng mọi nút terminal đều là lá.** Một khóa có thể là tiền tố của khóa dài hơn.
3. **Dùng exact search thay cho prefix search.** Tiền tố kết thúc giữa nhãn cạnh vẫn có thể là tiền tố hợp lệ.
4. **Không tách cạnh tại LCP khi chèn radix tree.** Hai hậu tố khác nhau phải được chia tại điểm chung dài nhất.
5. **Xóa nút terminal mà không nén lại.** Cây vẫn đúng về kết quả nhưng có thể mất đặc tính nén.
6. **Nhầm chỉ số bit từ MSB với LSB.** Phải giữ một quy ước nhất quán trong đọc bit, XOR và branch.
7. **Dùng XOR nhưng không tính từ bit 1 cao nhất.** Bit khác đầu tiên từ trái là bit 1 cao nhất trong kết quả XOR.
8. **Quên xác minh khóa đầy đủ ở lá Patricia.** Đường đi chỉ kiểm tra các bit phân biệt đã lưu.
9. **Chèn branch mới dưới một branch có chỉ số bit lớn hơn.** Điều này phá thứ tự bit tăng nghiêm ngặt.
10. **Đặt nhầm khóa vào nhánh zero/one.** Bit phân biệt bằng 0 phải vào zero, bằng 1 phải vào one.
11. **Xóa lá nhưng giữ branch chỉ còn một con.** Patricia cần nén branch đó bằng cách đưa sibling lên.
12. **Không xử lý khóa trùng.** Hai khóa bằng nhau không có bit phân biệt; phải cập nhật giá trị hoặc từ chối theo hợp đồng API.
13. **Dùng số nguyên độ rộng không xác định.** Patricia bitwise cần quy ước độ rộng hoặc cách mã hóa độ dài.
14. **Tự thêm sentinel có thể trùng dữ liệu.** Ký hiệu kết thúc phải phân biệt được với mọi ký hiệu khóa.
15. **Cho rằng Patricia luôn có chiều cao O(log n).** Chiều cao bị chặn bởi số bit W, không nhất thiết bởi log n.
16. **Cho rằng radix trie luôn ít bộ nhớ hơn trong mọi trường hợp.** Nhãn cạnh, bảng con và cách cấp phát có thể làm chi phí thực tế thay đổi.

## 15. Tự kiểm tra

**Câu 1.** Trie thông thường biểu diễn khóa như thế nào?

**Đáp án:** Đường đi từ root qua các cạnh ký tự hoặc bit biểu diễn tiền tố của khóa.

**Câu 2.** Radix tree nén phần nào của trie?

**Đáp án:** Các đoạn đường đi đơn, nơi không có lựa chọn phân nhánh, được gộp thành nhãn cạnh gồm nhiều ký tự/chữ số.

**Câu 3.** Vì sao cần cờ terminal?

**Đáp án:** Vì một khóa có thể là tiền tố của khóa khác; nút kết thúc khóa có thể vẫn có con.

**Câu 4.** LCP dùng để làm gì khi chèn vào radix tree?

**Đáp án:** Xác định đoạn nhãn cạnh chung để tách cạnh tại điểm hai hậu tố bắt đầu khác nhau.

**Câu 5.** Binary Patricia branch lưu gì?

**Đáp án:** Chỉ số bit phân biệt cùng hai nhánh zero và one.

**Câu 6.** Vì sao lá Patricia phải lưu khóa đầy đủ?

**Đáp án:** Đường đi chỉ kiểm tra một số bit; so sánh khóa đầy đủ tại lá xác minh truy vấn có thật sự tồn tại.

**Câu 7.** XOR giúp tìm bit phân biệt đầu tiên thế nào?

**Đáp án:** XOR đặt bit 1 tại các vị trí hai khóa khác nhau; bit 1 cao nhất là vị trí khác nhau đầu tiên từ MSB.

**Câu 8.** Với `W=8` và `xor=00010000`, bit phân biệt có chỉ số nào nếu đánh số từ MSB?

**Đáp án:** `8 - bit_length(16) = 8 - 5 = 3`.

**Câu 9.** Vì sao chỉ số bit của Patricia branch phải tăng trên đường root tới lá?

**Đáp án:** Mỗi branch đã cố định giá trị bit đó trong cây con; kiểm tra lại bit cũ không tạo thêm phân biệt và phá thứ tự tìm kiếm.

**Câu 10.** Khi chèn khóa mới, vì sao phải tìm lá ứng viên trước?

**Đáp án:** Để có một khóa đang lưu làm đối chứng, từ đó tìm bit khác đầu tiên và vị trí chèn branch mới.

**Câu 11.** Khi xóa một lá, tại sao có thể bỏ cả parent branch?

**Đáp án:** Parent chỉ phân chia hai cây con; sau khi bỏ một con, sibling còn lại có thể thay trực tiếp parent mà vẫn giữ các branch bit phía dưới.

**Câu 12.** Patricia trie trong bài có hỗ trợ khóa số nguyên dài tùy ý không?

**Đáp án:** Implementation yêu cầu độ rộng W cố định. Khóa độ dài khác nhau cần sentinel, độ dài hoặc mã hóa prefix-free.

**Câu 13.** Độ phức tạp tìm kiếm của binary Patricia trie là bao nhiêu?

**Đáp án:** O(W), vì mỗi đường đi kiểm tra tối đa W vị trí bit.

**Câu 14.** Radix trie và binary Patricia trie khác nhau ở cách biểu diễn nào?

**Đáp án:** Radix trie theo chuỗi lưu nhãn cạnh gồm nhiều ký tự; binary Patricia lưu chỉ số bit phân biệt ở branch và khóa đầy đủ tại lá.

## Ghi nhớ

- Radix tree nén các đường đi đơn của trie thành nhãn cạnh nhiều ký tự hoặc chữ số.
- Cờ terminal cho phép một khóa đồng thời là tiền tố của khóa dài hơn.
- Patricia trie nén theo các vị trí phân biệt; binary Patricia branch lưu bit index và hai nhánh zero/one.
- XOR xác định vị trí hai khóa khác nhau; bit 1 cao nhất của XOR là bit phân biệt đầu tiên khi đánh số từ MSB.
- Patricia search phải xác minh toàn bộ khóa tại lá.
- Khi insert, tìm lá ứng viên, xác định critical bit rồi chèn branch trước branch có bit index lớn hơn.
- Khi delete, bỏ branch cha của lá và đưa sibling lên thay; thứ tự bit tăng được giữ nguyên.
- Với khóa độ rộng W, search/insert/delete của binary Patricia là O(W), và cây có n lá cùng n-1 branch.
- Radix trie phù hợp cho tìm kiếm theo tiền tố chuỗi; binary Patricia phù hợp cho khóa bit cố định như địa chỉ mạng.
