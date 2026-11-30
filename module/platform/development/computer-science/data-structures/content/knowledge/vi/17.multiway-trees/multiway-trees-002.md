# Cây 2–3, cây 2–3–4 và quy tắc số con

Một cây tìm kiếm nhị phân chỉ có tối đa hai nhánh ở mỗi nút. Khi dữ liệu lớn, ta có thể cho một nút giữ nhiều khóa và có nhiều cây con hơn. Cách tổ chức đó tạo thành **cây tìm kiếm nhiều nhánh** (*multiway search tree*). Hai cấu trúc nền tảng là **cây 2–3** và **cây 2–3–4**.

Tên gọi của chúng mô tả số con có thể có ở một nút trong, chứ không phải số tầng hay số khóa của toàn cây. Một nút có `k` khóa được sắp xếp tăng dần sẽ có đúng `k+1` cây con nếu nó là nút trong. Quy tắc này giúp chia miền khóa thành các khoảng không giao nhau, giữ thứ tự tìm kiếm và là nền tảng của họ cây B-tree.

Bài học thuộc chương **Cây nhiều nhánh** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **cây 2–3, cây 2–3–4 và quy tắc số con**, gồm giới hạn khóa, phân hoạch khoảng giá trị, chiều cao, tách nút và xử lý thiếu khóa.

Sau bài học, bạn có thể:

- Phát biểu quy tắc `k` khóa thì `k+1` cây con ở nút trong.
- Phân biệt cây 2–3 và cây 2–3–4 qua số khóa, số con tối thiểu/tối đa.
- Giải thích ngoại lệ của gốc và điều kiện các lá ở cùng độ sâu.
- Xác định đúng khoảng khóa thuộc về từng cây con.
- Tính cận số khóa theo chiều cao và suy ra tìm kiếm `O(log K)`.
- Mô tả tách nút khi chèn và mượn/gộp khi xóa.
- Cài đặt tìm kiếm, kiểm tra bất biến và phát hiện nút có số con sai.

## 1. Cây tìm kiếm nhiều nhánh là gì?

Trong cây nhị phân tìm kiếm (BST), một nút thường chứa một khóa và có tối đa hai cây con:

```text
          40
         /  \
       <40  >40
```

Trong cây tìm kiếm nhiều nhánh, một nút có thể chứa một dãy khóa đã sắp xếp. Những khóa đó đóng vai trò **dấu phân cách** để chia miền giá trị thành nhiều khoảng.

Ví dụ một nút có hai khóa `20` và `50`:

```text
             [20 | 50]
             /   |   \
            C0  C1   C2

C0: khóa < 20
C1: 20 < khóa < 50
C2: khóa > 50
```

Nếu khóa được tìm thấy đúng bằng `20` hoặc `50`, ta dừng tại nút hiện tại. Nếu không, chỉ đi xuống cây con thuộc khoảng tương ứng.

### 1.1. Quan hệ giữa số khóa và số con

Giả sử một nút trong chứa các khóa phân biệt:

`k1 < k2 < ... < kr`.

Nút cần `r+1` cây con để đại diện cho các khoảng:

| Vị trí cây con | Khoảng khóa |
| --- | --- |
| `C0` | `key < k1` |
| `C1` | `k1 < key < k2` |
| `C2` | `k2 < key < k3` |
| ... | ... |
| `Cr` | `key > kr` |

Vì vậy:

```text
Số cây con = Số khóa + 1
Số khóa = Số cây con - 1
```

Đây là quy tắc cấu trúc cho **nút trong**. Một nút lá không có cây con thực, dù về mặt khái niệm nó có các vị trí con rỗng. Không được nhìn một lá chứa hai khóa rồi kết luận nó phải có ba nút con thực.

### 1.2. Vì sao các khoảng phải đúng?

Nếu nút chứa `[20 | 50]`, cây con giữa chỉ được chứa khóa nằm giữa `20` và `50`. Nếu một khóa `60` xuất hiện trong cây con giữa, tìm kiếm khóa `60` có thể rẽ nhánh sai và bỏ qua giá trị cần tìm.

Với mọi nút:

- Các khóa trong nút phải được sắp xếp tăng nghiêm ngặt.
- Mọi khóa của một cây con phải nằm trong khoảng được hai khóa phân cách xác định.
- Các cây con phải giữ nguyên bất biến này ở mọi mức.

Các quy tắc ấy bảo đảm một khóa có thể được tìm theo đúng một đường từ gốc xuống.

## 2. Quy ước thuật ngữ: order là số con tối đa

Trong bài này, **order `m` của cây B-tree được hiểu là số cây con tối đa của một nút trong**. Theo quy ước này, một nút có tối đa `m-1` khóa.

Một số tài liệu dùng từ “order” theo quy ước khác. Để tránh nhầm, khi mô tả một cấu trúc, hãy nói rõ **số con tối đa** và **số khóa tối đa**.

- Cây 2–3 có tối đa **3 con** và tối đa **2 khóa** mỗi nút.
- Cây 2–3–4 có tối đa **4 con** và tối đa **3 khóa** mỗi nút.

Với cây 2–3–4, một cách gọi khác là B-tree có bậc tối thiểu `t=2`: nút không phải gốc có tối thiểu `t-1=1` khóa, tối đa `2t-1=3` khóa; nếu là nút trong thì có từ `t=2` đến `2t=4` con.

## 3. Cây 2–3: một hoặc hai khóa mỗi nút

**Cây 2–3** (*2–3 tree*) là cây tìm kiếm nhiều nhánh cân bằng, trong đó mỗi nút giữ một hoặc hai khóa.

### 3.1. Quy tắc khóa và số con

| Loại nút | Số khóa | Số con thực |
| --- | ---: | ---: |
| Nút trong không phải gốc | 1–2 | 2–3 |
| Gốc là nút trong | 1–2 | 2–3 |
| Nút lá | 1–2 | 0 |
| Cây rỗng | 0 | 0 |

Ở một nút trong:

- Một khóa tạo hai khoảng và cần hai cây con.
- Hai khóa tạo ba khoảng và cần ba cây con.

Ví dụ:

```text
                [30 | 60]
               /    |    \
          [10 | 20] [40] [70 | 80]

Tất cả lá ở cùng độ sâu 1.
```

Nút gốc có hai khóa nên có ba con. Các lá không có con thực và đều nằm ở cùng một mức. Đây là một cây 2–3 hợp lệ.

### 3.2. Điều kiện cân bằng

Không chỉ số con được giới hạn. Một cây 2–3 còn phải bảo đảm **mọi lá nằm ở cùng độ sâu**. Nếu một nhánh kết thúc sớm hơn nhánh khác, cây không còn thỏa bất biến cân bằng.

Ví dụ không hợp lệ:

```text
              [30]
             /    \
           [10]   [50]
                  /  \
                [40] [60]
```

Lá `[10]` ở độ sâu 1, còn `[40]` và `[60]` ở độ sâu 2. Dù số khóa và số con tại từng nút có vẻ hợp lệ, điều kiện cùng độ sâu của lá đã bị vi phạm.

### 3.3. Cây 2–3 có thể là một nút lá

Một cây 2–3 chỉ có gốc lá chứa một hoặc hai khóa vẫn hợp lệ:

```text
      [12 | 25]
```

Chiều cao theo số cạnh là `0`. Trường hợp này quan trọng khi tính cận chiều cao: không phải cây nào cũng có nút trong.

## 4. Cây 2–3–4: một, hai hoặc ba khóa mỗi nút

**Cây 2–3–4** (*2–3–4 tree*) mở rộng cây 2–3 bằng cách cho một nút chứa tối đa ba khóa.

### 4.1. Quy tắc khóa và số con

| Loại nút | Số khóa | Số con thực |
| --- | ---: | ---: |
| Nút trong không phải gốc | 1–3 | 2–4 |
| Gốc là nút trong | 1–3 | 2–4 |
| Nút lá | 1–3 | 0 |
| Cây rỗng | 0 | 0 |

Một nút có ba khóa `[20 | 40 | 60]` phải có bốn cây con:

```text
                [20 | 40 | 60]
               /    |    |    \
              C0   C1   C2    C3

C0: key < 20
C1: 20 < key < 40
C2: 40 < key < 60
C3: key > 60
```

Ví dụ cây 2–3–4 hợp lệ:

```text
             [30 | 60 | 90]
            /      |      |      \
        [10|20] [40|50] [70|80] [100|110]
```

Gốc có ba khóa và bốn con. Bốn lá đều ở độ sâu 1; mỗi lá có hai khóa, nằm trong đúng khoảng của nó.

### 4.2. So sánh nhanh 2–3 và 2–3–4

| Thuộc tính | Cây 2–3 | Cây 2–3–4 |
| --- | ---: | ---: |
| Số khóa tối đa mỗi nút | 2 | 3 |
| Số con tối đa của nút trong | 3 | 4 |
| Số khóa tối thiểu ở nút không phải gốc | 1 | 1 |
| Số con tối thiểu của nút trong không phải gốc | 2 | 2 |
| Số khoảng do nút có `k` khóa tạo ra | `k+1` | `k+1` |
| Điều kiện lá | Mọi lá cùng độ sâu | Mọi lá cùng độ sâu |

Cây 2–3–4 có thể chứa nhiều khóa hơn trong mỗi nút và phân nhánh rộng hơn. Khi số khóa tổng thể bằng nhau, nó có thể có chiều cao nhỏ hơn cây 2–3.

## 5. Ngoại lệ của gốc và quy tắc occupancy

Trong họ B-tree, gốc có quy tắc riêng. Nếu áp dụng máy móc điều kiện tối thiểu của nút không phải gốc cho gốc, ta dễ loại nhầm cây hợp lệ.

### 5.1. Nút không phải gốc

Trong cả cây 2–3 và cây 2–3–4:

- Mỗi nút không phải gốc có ít nhất **một khóa**.
- Nếu là nút trong, nó có ít nhất **hai con**.
- Số con luôn bằng số khóa cộng một.
- Số khóa không vượt giới hạn của loại cây.

### 5.2. Gốc

- Nếu cây chỉ có một nút, gốc là lá và có từ một khóa trở lên, tối đa theo loại cây.
- Nếu gốc có con, gốc có ít nhất một khóa và ít nhất hai con.
- Khi xóa làm gốc không còn khóa và chỉ còn một con, con đó trở thành gốc mới.
- Nếu gốc mất khóa và không còn con, cây trở thành rỗng.

Gốc không cần đáp ứng mức tối thiểu số khóa như một nút không phải gốc trong mọi giai đoạn trung gian của thuật toán. Đây là ngoại lệ cần nhớ khi kiểm tra cây sau split/merge.

### 5.3. Bảng tổng hợp quy tắc số con

| Cấu trúc | Nút trong không phải gốc | Gốc trong | Lá |
| --- | --- | --- | --- |
| 2–3 | 2–3 con, 1–2 khóa | 2–3 con, 1–2 khóa | 0 con, 1–2 khóa |
| 2–3–4 | 2–4 con, 1–3 khóa | 2–4 con, 1–3 khóa | 0 con, 1–3 khóa |

**Đừng áp dụng `k+1` cho số con thực của lá.** Quy tắc `k+1` nói về các cây con phân khoảng ở nút trong; lá không có cây con thực.

## 6. Cách tìm kiếm trong nút nhiều khóa

Giả sử nút chứa `r` khóa đã sắp xếp:

`k1 < k2 < ... < kr`.

Tìm khóa `x`:

1. So sánh `x` với các khóa trong nút.
2. Nếu bằng một khóa, trả về vị trí tìm thấy.
3. Nếu nhỏ hơn `k1`, đi vào `C0`.
4. Nếu nằm giữa `ki` và `k(i+1)`, đi vào `Ci`.
5. Nếu lớn hơn `kr`, đi vào `Cr`.
6. Nếu đang ở lá mà không tìm thấy, khóa không có trong cây.

Ví dụ nút `[20 | 50]`:

| Khóa cần tìm | Hành động |
| --- | --- |
| `20` | Tìm thấy tại nút hiện tại |
| `10` | Đi vào `C0` |
| `35` | Đi vào `C1` |
| `70` | Đi vào `C2` |

### 6.1. Pseudocode

```text
SEARCH(node, x):
    if node == null:
        return NOT_FOUND

    i = vị trí đầu tiên mà node.keys[i] >= x

    if i < số khóa and node.keys[i] == x:
        return FOUND(node, i)

    if node là lá:
        return NOT_FOUND

    return SEARCH(node.children[i], x)
```

Trong cây 2–3, mỗi nút có tối đa hai khóa; trong cây 2–3–4, tối đa ba khóa. Vì số khóa mỗi nút là hằng số nhỏ, việc tìm vị trí trong nút tốn `O(1)` phép so sánh theo mô hình này. Chi phí chính là số mức phải đi qua.

### 6.2. Python: tìm kiếm trong nút nhiều khóa

Đoạn mã dưới đây dùng danh sách khóa đã sắp xếp và danh sách con. `children=[]` biểu thị nút lá.

```python
from bisect import bisect_left
from dataclasses import dataclass, field


@dataclass
class MultiwayNode:
    keys: list[int]
    children: list["MultiwayNode"] = field(default_factory=list)

    @property
    def is_leaf(self) -> bool:
        return len(self.children) == 0


def search(root: MultiwayNode | None, key: int):
    node = root
    while node is not None:
        i = bisect_left(node.keys, key)
        if i < len(node.keys) and node.keys[i] == key:
            return node, i
        if node.is_leaf:
            return None
        # Bất biến yêu cầu len(children) == len(keys) + 1.
        node = node.children[i]
    return None


tree23 = MultiwayNode(
    [30, 60],
    [
        MultiwayNode([10, 20]),
        MultiwayNode([40]),
        MultiwayNode([70, 80]),
    ],
)

assert search(tree23, 40) == (tree23.children[1], 0)
assert search(tree23, 55) is None
```

Hàm trên minh họa tìm kiếm, giả định cây đầu vào đã hợp lệ. Một parser hoặc cấu trúc dữ liệu dùng trong ứng dụng thật nên kiểm tra số con và thứ tự khóa khi xây dựng hoặc nạp cây.

## 7. Chiều cao và số khóa: vì sao tìm kiếm là logarithm?

Gọi:

- `h`: chiều cao theo số cạnh; gốc ở độ sâu `0`.
- `K`: tổng số khóa thực trong cây, không phải số nút.
- `m`: số con tối đa của một nút trong.

Với cây 2–3, `m=3`; với cây 2–3–4, `m=4`. Trong cả hai loại, mỗi nút trong có ít nhất hai con và mỗi nút không rỗng có ít nhất một khóa.

### 7.1. Cận dưới số khóa theo chiều cao

Muốn có chiều cao `h`, tất cả lá phải nằm ở độ sâu `h`. Gốc có ít nhất một khóa và ít nhất hai con nếu có con. Mỗi nút ở các mức tiếp theo cũng có ít nhất một khóa; mỗi nút trong có ít nhất hai con.

Số nút ít nhất ở các mức lần lượt là:

```text
Mức 0: 1 nút
Mức 1: 2 nút
Mức 2: 4 nút
...
Mức h: 2^h nút (lá)
```

Mỗi nút có ít nhất một khóa, do đó:

`K >= 1 + 2 + 4 + ... + 2^h`

Suy ra:

`K >= 2^(h+1) - 1`.

### 7.2. Cận trên số khóa theo chiều cao

Khi mọi nút trong có đủ `m` con, số nút ở mức `d` nhiều nhất là `m^d`. Mỗi nút có nhiều nhất `m-1` khóa.

Vậy tổng số khóa tối đa:

```text
K <= (m-1) * (1 + m + m^2 + ... + m^h)
  <= m^(h+1) - 1
```

### 7.3. Kết hợp hai cận

Với cây 2–3 hoặc 2–3–4 không rỗng:

```text
2^(h+1) - 1 <= K <= m^(h+1) - 1
```

Do đó:

`ceil(log_m(K+1)) - 1 <= h <= floor(log_2(K+1)) - 1`.

Chiều cao tăng theo `O(log K)`. Tìm kiếm đi qua tối đa `h+1` nút; mỗi nút chỉ có tối đa 2 hoặc 3 khóa, nên:

`T_search(K) = O(log K)`.

### 7.4. Bảng cận minh họa

| Chiều cao `h` | Số khóa tối thiểu (cả hai loại) | Tối đa của 2–3 (`m=3`) | Tối đa của 2–3–4 (`m=4`) |
| ---: | ---: | ---: | ---: |
| 0 | 1 | 2 | 3 |
| 1 | 3 | 8 | 15 |
| 2 | 7 | 26 | 63 |
| 3 | 15 | 80 | 255 |

Cận trên đạt khi mọi nút ở mọi mức chứa số khóa tối đa và các mức được lấp đầy theo số con tối đa. Cận dưới đạt khi mỗi nút chỉ có một khóa và mỗi nút trong có hai con.

## 8. Chèn: tách nút khi vượt giới hạn khóa

Chèn bắt đầu bằng cách tìm lá mà khóa mới thuộc về. Nếu lá còn chỗ, thêm khóa vào đúng vị trí tăng dần. Nếu nút đã đầy, việc thêm khóa tạm thời tạo ra một **nút tràn**; ta tách nút và đẩy khóa trung vị lên cha.

### 8.1. Tách nút trong cây 2–3

Một nút 2–3 có tối đa hai khóa. Khi chèn vào nút đầy, ta có ba khóa tạm thời:

`[a | b | c]`, với `a < b < c`.

Tách:

```text
             [a | b | c]
                  |
              đẩy b lên cha
                /   \
              [a]   [c]
```

Nếu nút là nút trong, bốn cây con ở nút tạm thời sau khi tràn được chia:

- Nút trái `[a]` nhận hai cây con đầu.
- Nút phải `[c]` nhận hai cây con cuối.
- Khóa `b` được chèn vào nút cha, cùng với hai liên kết cây con mới.

Nếu cha cũng tràn, quá trình tách tiếp tục lên trên. Nếu gốc tràn, tạo một gốc mới chứa khóa trung vị; chiều cao tăng một.

### 8.2. Tách nút trong cây 2–3–4

Một nút đầy có ba khóa:

`[a | b | c]`.

Khi tách, khóa giữa `b` được đưa lên cha; hai nút con giữ `[a]` và `[c]`:

```text
              [b]
             /   \
           [a]   [c]
```

Nếu nút cũ có bốn cây con `C0,C1,C2,C3`, phân phối:

```text
       [a | b | c] với C0,C1,C2,C3

                 |
               [b]
              /   \
        [a]         [c]
       /  \         /  \
      C0  C1       C2  C3
```

Một chiến lược thường dùng cho 2–3–4 là **top-down split**: trước khi đi xuống một nút con đã đầy, tách nó để cha có chỗ nhận khóa trung vị. Nhờ vậy khi đến lá, nút đích không bị tràn theo cách phải quay lui qua nhiều tầng.

### 8.3. Ví dụ chèn vào cây 2–3–4

Giả sử gốc là nút đầy `[20 | 40 | 60]`, và ta chèn `10`. Tách gốc trước:

```text
Trước:
             [20 | 40 | 60]

Sau khi tách gốc:
                  [40]
                 /    \
               [20]   [60]
```

Khóa `10` nhỏ hơn `40`, nên đi vào nút trái `[20]` và trở thành `[10 | 20]`:

```text
                  [40]
                 /    \
           [10 | 20]  [60]
```

Tất cả lá vẫn cùng độ sâu; gốc có một khóa và hai con.

## 9. Xóa: mượn khóa hoặc gộp nút khi thiếu

Sau xóa, một nút không phải gốc có thể không còn khóa nào. Đây là **underflow** (thiếu khóa), vi phạm quy tắc tối thiểu một khóa.

Nếu xóa khóa ở nút trong, trước tiên thay bằng predecessor hoặc successor ở một lá, rồi sửa underflow tại vị trí lá đó.

### 9.1. Trường hợp nút lá còn khóa sau khi xóa

Nếu nút lá có hai khóa và xóa một khóa, nó còn một khóa:

```text
Trước: [10 | 20]
Xóa 10
Sau:   [20]
```

Nút vẫn hợp lệ; không cần mượn hoặc gộp.

### 9.2. Mượn từ anh em có khóa dư (redistribution)

Nếu nút bị thiếu khóa có anh em kề bên chứa nhiều hơn số khóa tối thiểu, có thể **mượn qua khóa phân cách ở cha**:

```text
Cha trước:             Cha sau:
     [30]                   [40]
    /    \                 /    \
   []    [40 | 50]        [30]  [50]

Mô tả:
  - 40 từ anh em đi lên cha.
  - 30 từ cha đi xuống nút đang thiếu.
```

Trong ví dụ, nút trái thiếu khóa; anh em phải có hai khóa. Ta đưa khóa `40` lên thay khóa phân cách `30`, rồi đưa `30` xuống nút trái. Kết quả mỗi nút có ít nhất một khóa và thứ tự khoảng vẫn đúng: khóa ở nhánh trái nhỏ hơn `40`, khóa ở nhánh phải lớn hơn `40`.

Nếu nút là nút trong, phải chuyển thêm một cây con từ anh em sang nút nhận để quan hệ số con = số khóa + 1 vẫn được giữ.

### 9.3. Gộp khi anh em cũng ở mức tối thiểu

Nếu anh em chỉ có một khóa, không thể cho mượn. Ta gộp nút thiếu, khóa phân cách của cha và anh em thành một nút:

```text
Cha: [30]

Trước:
       [30]
      /    \
     []    [40]

Gộp:
      [30 | 40]
```

Cha mất một khóa và mất một liên kết con. Nếu cha vẫn còn ít nhất một khóa, cây hợp lệ. Nếu cha trở thành nút rỗng không phải gốc, underflow tiếp tục lan lên.

### 9.4. Thu hẹp gốc

Nếu gốc mất khóa cuối cùng và chỉ còn một cây con, cây con đó trở thành gốc mới:

```text
Trước:             Sau:
       []           [20 | 30]
        \
       [20 | 30]
```

Chiều cao giảm một. Nếu gốc rỗng và không có cây con, toàn bộ cây trở thành cây rỗng.

### 9.5. Tóm tắt sửa underflow

1. Kiểm tra anh em kề trái/phải có khóa dư hay không.
2. Nếu có, mượn qua khóa phân cách của cha và chuyển cây con tương ứng nếu là nút trong.
3. Nếu không có anh em dư, gộp với một anh em và kéo khóa phân cách từ cha xuống.
4. Nếu cha bị thiếu khóa, tiếp tục sửa từ cha.
5. Nếu gốc rỗng và còn một con, thay gốc bằng con đó.

Quy tắc mượn/gộp giống nhau về nguyên tắc ở cây 2–3 và 2–3–4; số khóa tối đa của mỗi nút khác nhau.

## 10. Kiểm tra cây nhiều nhánh bằng Python

Một cấu trúc nút có thể biểu diễn bằng:

- `keys`: danh sách khóa tăng dần.
- `children`: danh sách cây con theo thứ tự khoảng.
- Nút lá có `children=[]`.
- Nút trong phải có `len(children) == len(keys) + 1`.

### 10.1. Validator cho cây 2–3 và 2–3–4

Hàm sau kiểm tra:

- Số khóa tối thiểu/tối đa.
- Khóa trong mỗi nút được sắp xếp tăng nghiêm ngặt.
- Nút trong có đúng `k+1` con.
- Các con nằm đúng khoảng khóa.
- Mọi lá có cùng độ sâu.
- Gốc tuân theo ngoại lệ của gốc.

```python
def validate_multiway(
    root: MultiwayNode | None,
    max_children: int,
) -> bool:
    if max_children not in (3, 4):
        raise ValueError("Chỉ hỗ trợ cây 2-3 hoặc 2-3-4")
    if root is None:
        return True

    min_keys = (max_children + 1) // 2 - 1
    leaf_depth: list[int | None] = [None]

    def visit(
        node: MultiwayNode,
        depth: int,
        is_root: bool,
        low: int | None,
        high: int | None,
    ) -> bool:
        keys = node.keys

        if not (1 <= len(keys) <= max_children - 1):
            return False
        if not is_root and len(keys) < min_keys:
            return False
        if any(keys[i] >= keys[i + 1] for i in range(len(keys) - 1)):
            return False
        if low is not None and keys[0] <= low:
            return False
        if high is not None and keys[-1] >= high:
            return False
        if any(low is not None and key <= low for key in keys):
            return False
        if any(high is not None and key >= high for key in keys):
            return False

        if node.is_leaf:
            if leaf_depth[0] is None:
                leaf_depth[0] = depth
            return leaf_depth[0] == depth

        if len(node.children) != len(keys) + 1:
            return False
        if len(node.children) > max_children:
            return False
        if len(node.children) < 2:
            return False

        for i, child in enumerate(node.children):
            child_low = low if i == 0 else keys[i - 1]
            child_high = high if i == len(keys) else keys[i]
            if not visit(child, depth + 1, False,
                         child_low, child_high):
                return False
        return True

    return visit(root, 0, True, None, None)


assert validate_multiway(tree23, max_children=3)

tree234 = MultiwayNode(
    [30, 60, 90],
    [
        MultiwayNode([10, 20]),
        MultiwayNode([40, 50]),
        MultiwayNode([70, 80]),
        MultiwayNode([100, 110]),
    ],
)
assert validate_multiway(tree234, max_children=4)
```

Validator này giả định khóa là số nguyên và không có khóa trùng. Nó kiểm tra cấu trúc và độ sâu lá, nhưng không tự sửa cây. Nếu đầu vào không đáng tin cậy, hãy kiểm tra trước khi dùng các thao tác tìm/chèn/xóa.

### 10.2. Kiểm tra riêng quy tắc số con

Nếu một nút có `k` khóa và là nút trong:

`len(node.children) == k + 1`.

Ví dụ:

| Khóa của nút | Số con bắt buộc |
| --- | ---: |
| `[10]` | 2 |
| `[10, 20]` | 3 |
| `[10, 20, 30]` | 4 |

Nút `[10,20]` có bốn con là sai; nút `[10,20,30]` có ba con cũng sai. Một lá có một, hai hoặc ba khóa vẫn có `0` con thực.

## 11. Quan hệ với B-tree và ứng dụng

Cây 2–3 và 2–3–4 là những trường hợp nhỏ giúp học cách B-tree duy trì số khóa và số con trong giới hạn.

### 11.1. Tổng quát hóa

Nếu một nút trong có tối đa `m` con thì tối đa `m-1` khóa. Trong B-tree theo quy ước order `m` của bài:

- Nút không phải gốc có ít nhất `ceil(m/2)` con nếu là nút trong.
- Nút không phải gốc có ít nhất `ceil(m/2)-1` khóa.
- Nút có tối đa `m` con và `m-1` khóa.
- Gốc có quy tắc ngoại lệ.
- Mọi lá cùng độ sâu.

Với `m=3`, ta có cây 2–3. Với `m=4`, ta có cây 2–3–4.

### 11.2. Vì sao lưu trữ ngoài bộ nhớ cần nhiều nhánh?

Trong bộ nhớ, việc theo một con trỏ có chi phí nhỏ. Nhưng khi dữ liệu nằm trên SSD hoặc đĩa, mỗi lần đọc một trang có thể đắt hơn nhiều so với vài phép so sánh trong RAM.

Nút B-tree thường được thiết kế để chứa nhiều khóa và con trỏ trong một trang dữ liệu. Một nút có fan-out lớn làm cây thấp hơn, giảm số lần đọc trang để tìm khóa.

Cây 2–3 và 2–3–4 dùng fan-out nhỏ để minh họa bất biến. Cấu trúc thực tế cho cơ sở dữ liệu thường dùng B-tree/B+ tree với số con lớn hơn nhiều và kích thước nút được chọn theo kích thước trang.

### 11.3. Quan hệ với cây đỏ-đen

Cây 2–3–4 có thể được biểu diễn bằng cây đỏ-đen nhị phân thông qua việc mã hóa các khóa cùng một nút nhiều khóa thành các liên kết đỏ trong cây nhị phân. Cách biểu diễn này giúp cài đặt một cấu trúc nhiều nhánh bằng nút nhị phân và phép xoay.

Đây là quan hệ biểu diễn, không có nghĩa mọi cây đỏ-đen đều được vẽ trực tiếp như một cây 2–3–4 mà không cần quy ước màu và cách gộp nút.

## 12. Những lỗi thường gặp

| Sai lầm | Vì sao sai? | Cách tránh |
| --- | --- | --- |
| Nghĩ cây 2–3 có hai hoặc ba khóa | Tên gọi nói về số con; nút có 1–2 khóa | Nhớ 2–3 con tương ứng 1–2 khóa ở nút trong |
| Nghĩ cây 2–3–4 có 2–4 khóa | Nút có tối đa 3 khóa, 4 con | Tối đa `m` con, `m-1` khóa |
| Cho nút `k` khóa có `k` con | Thiếu một khoảng cho khóa lớn nhất hoặc nhỏ nhất | Nút trong phải có `k+1` con |
| Áp quy tắc `k+1` cho lá | Lá không có con thực | Chỉ áp dụng cho nút trong |
| Bỏ qua ngoại lệ của gốc | Có thể đánh dấu nhầm cây hợp lệ là sai | Kiểm tra gốc riêng |
| Không giữ các lá cùng độ sâu | Cây không còn cân bằng | Kiểm tra độ sâu của mọi lá |
| Đưa khóa vào sai cây con | Vi phạm khoảng phân hoạch | So sánh với các khóa phân cách |
| Split nhưng quên đẩy khóa giữa lên cha | Mất thứ tự hoặc mất khóa | Tách thành hai nút và đưa median lên cha |
| Gộp nhưng quên kéo khóa cha xuống | Mất khóa phân cách | Gộp sibling với separator của cha |
| Mượn khóa nhưng không chuyển con | Số con không còn bằng số khóa cộng một | Chuyển cả cây con biên nếu là nút trong |
| Dùng “order” mà không định nghĩa | Có tài liệu dùng quy ước khác | Ghi rõ số con tối đa |
| Chỉ kiểm tra số con, không kiểm tra khoảng khóa | Cấu trúc có thể đủ con nhưng vẫn sai thứ tự | Kiểm tra bounds đệ quy |

## 13. Bài tập vận dụng

**Bài 1 — Số con.** Một nút trong chứa hai khóa `[15, 40]`. Nó cần bao nhiêu cây con? Mỗi cây con chứa khoảng khóa nào?

**Bài 2 — Phân loại.** Nút `[10,20]` có bốn con. Nó có hợp lệ trong cây 2–3 không? Nút `[10,20,30]` có bốn con có hợp lệ trong cây 2–3–4 không?

**Bài 3 — Ngoại lệ gốc.** Vì sao một gốc lá chỉ có một khóa vẫn hợp lệ? Nếu gốc có một khóa và là nút trong, tối thiểu phải có bao nhiêu con?

**Bài 4 — Cây 2–3.** Vẽ một cây 2–3 cao 2 cạnh với gốc hai khóa, ba cây con và tất cả lá ở cùng độ sâu. Ghi rõ khoảng khóa của từng nhánh.

**Bài 5 — Cây 2–3–4.** Một nút có ba khóa `[20,40,60]`. Viết bốn khoảng khóa và giải thích vì sao cần đúng bốn cây con.

**Bài 6 — Cận chiều cao.** Cây 2–3–4 cao `h=2`. Số khóa tối thiểu và tối đa là bao nhiêu? Nêu hình dạng đạt hai cận.

**Bài 7 — Tìm kiếm.** Trong nút `[25,50,75]`, khóa `62` đi vào cây con nào? Khóa `50` được xử lý ở đâu?

**Bài 8 — Split.** Tách nút đầy `[12, 25, 40]`. Khóa nào được đưa lên cha? Hai nút mới giữ khóa nào? Nếu nút có bốn cây con, chúng được chia ra sao?

**Bài 9 — Underflow.** Một nút lá bị rỗng sau khi xóa. Khi anh em có hai khóa, sửa thế nào? Khi anh em chỉ có một khóa, sửa thế nào?

**Bài 10 — Validator.** Nêu ít nhất năm điều kiện cần kiểm tra để xác nhận một cây 2–3–4 hợp lệ.

**Bài 11 — Độ phức tạp.** Vì sao tìm kiếm trong cây 2–3–4 có `O(log K)` dù mỗi nút phải so sánh tối đa ba khóa?

**Bài 12 — Ứng dụng.** Vì sao B-tree dùng fan-out lớn khi dữ liệu nằm trên đĩa? Điều gì làm cây thấp hơn khi số khóa tăng?

<details>
<summary>Gợi ý đáp án</summary>

1. Ba cây con: `C0` chứa khóa nhỏ hơn 15; `C1` chứa khóa giữa 15 và 40; `C2` chứa khóa lớn hơn 40.
2. `[10,20]` với bốn con sai trong cây 2–3 vì hai khóa chỉ cần ba con. `[10,20,30]` với bốn con đúng trong cây 2–3–4.
3. Gốc lá là toàn bộ cây nên không cần phân nhánh; gốc trong có một khóa phải có hai con để chia hai khoảng.
4. Ví dụ: gốc `[30|60]` có ba con trong lần lượt là `[10]`, `[40]` và `[70]`. Mỗi nút trong này có hai con lá: `[10]` có `[5]` và `[20]`; `[40]` có `[35]` và `[50]`; `[70]` có `[65]` và `[80]`. Tất cả lá ở độ sâu 2 và đều nằm trong khoảng của tổ tiên.
5. Bốn khoảng: `<20`, `(20,40)`, `(40,60)`, `>60`; mỗi khoảng cần một cây con.
6. Tối thiểu `2^(2+1)-1=7` khóa; tối đa `4^(2+1)-1=63` khóa. Cận dưới có hai con và một khóa ở mỗi nút; cận trên có bốn con và ba khóa ở mỗi nút.
7. `62` thuộc cây con giữa khoảng `(50,75)` tức `C2` nếu đánh chỉ số từ 0; `50` được tìm ngay trong nút.
8. Đẩy `25` lên cha; hai nút mới là `[12]` và `[40]`. Bốn con cũ chia thành hai con đầu cho `[12]`, hai con cuối cho `[40]`.
9. Nếu anh em có khóa dư, mượn qua separator của cha và chuyển cây con biên nếu là nút trong. Nếu anh em ở mức tối thiểu, gộp nút thiếu, separator và anh em; sau đó kiểm tra underflow ở cha.
10. Khóa trong nút tăng nghiêm ngặt; số khóa trong giới hạn; nút trong có `k+1` con; số con trong giới hạn; các khoảng khóa đúng; mọi lá cùng độ sâu; gốc theo ngoại lệ.
11. Mỗi nút có tối đa ba khóa nên chi phí so sánh trong một nút là hằng số. Chiều cao cây là `O(log K)` do mỗi nút trong có ít nhất hai con và mọi lá cùng độ sâu.
12. Fan-out lớn giúp mỗi nút chứa nhiều khóa/con trỏ, giảm số mức và số lần đọc trang để đến khóa cần tìm.

</details>

## 14. Ghi nhớ

**Nút trong có `k` khóa phải có đúng `k+1` cây con.** Cây 2–3 cho phép 1–2 khóa và 2–3 con; cây 2–3–4 cho phép 1–3 khóa và 2–4 con. Lá có 0 con thực, còn gốc có ngoại lệ riêng khi cây co lại hoặc chỉ còn một nút. Cả hai loại đều yêu cầu khóa trong nút tăng dần, cây con nằm đúng khoảng phân cách và mọi lá ở cùng độ sâu.

Khi chèn, nút tràn được tách và khóa giữa đi lên cha. Khi xóa, nút thiếu khóa có thể mượn qua separator hoặc gộp với anh em; underflow có thể lan lên và làm gốc giảm một mức. Nhờ mỗi nút trong có ít nhất hai con, chiều cao là `O(log K)`; tìm kiếm chỉ cần đi qua `O(log K)` nút và so sánh số khóa hằng số trong mỗi nút.
