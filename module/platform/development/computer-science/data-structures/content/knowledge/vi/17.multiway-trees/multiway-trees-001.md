# Động cơ gom nhiều khóa và con trỏ trong cùng một nút

## 1. Khi một lần đi xuống cây lại tốn một lần đọc đĩa

Một cây tìm kiếm nhị phân thường đặt **một khóa và hai liên kết con** trong mỗi nút. Cách biểu diễn này đơn giản, nhưng nếu có hàng triệu khóa được lưu trên ổ đĩa hoặc trong các trang bộ nhớ, một thao tác tìm kiếm có thể phải đi qua rất nhiều nút.

Trong bộ nhớ chính, một lần đọc con trỏ có thể khá rẻ nếu dữ liệu nằm trong cache. Nhưng với chỉ mục lớn hơn RAM, việc đi từ nút này sang nút khác có thể gây ra một lần đọc trang (*page I/O*) từ thiết bị lưu trữ. Độ trễ của một lần đọc trang thường lớn hơn nhiều so với vài phép so sánh số nguyên.

Một ý tưởng quan trọng là **gom nhiều khóa phân cách và nhiều con trỏ con vào cùng một nút**. Thay vì mỗi nút chỉ có một khóa và hai hướng đi, nút nhiều nhánh (*multiway node*) có thể chứa một dãy khóa đã sắp xếp và một dãy con trỏ tới nhiều cây con.

Khi một nút có nhiều nhánh, mỗi lần đọc nút có thể giúp chọn trong nhiều khoảng khóa. Đường tìm kiếm vì thế có thể ngắn hơn đáng kể. Đây là động cơ nền tảng của các **cây tìm kiếm nhiều nhánh**, đặc biệt là B-tree và B+ tree dùng trong hệ quản trị cơ sở dữ liệu, hệ thống tệp và các chỉ mục lớn.

Trong chương **Cây nhiều nhánh** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này giải thích vì sao gom khóa và con trỏ trong cùng nút có lợi, cách các khoảng khóa được phân chia, và đánh đổi giữa số nhánh, kích thước nút, chi phí tìm trong nút và chiều cao cây. Ta cũng liên hệ cách thiết kế này với mảng, danh sách liên kết, stack, queue, bảng băm, cây nhị phân, heap và đồ thị.

**Sau bài học, bạn có thể:**

1. Giải thích giới hạn của cây nhị phân khi dữ liệu nằm trên nhiều trang lưu trữ.
2. Mô tả một nút nhiều nhánh có `k` khóa phân cách và `k+1` con trỏ con.
3. Phát biểu bất biến về thứ tự khóa và khoảng giá trị của từng cây con.
4. Phân tích cách hệ số phân nhánh lớn làm giảm chiều cao và số lần đọc trang.
5. So sánh tìm kiếm trong nút bằng quét tuyến tính và tìm kiếm nhị phân.
6. Hiểu vì sao nút đầy cần tách (*split*) và vì sao quy tắc chiếm dụng nút giúp cây cân bằng.

## 2. Chi phí của cây nhị phân khi dữ liệu lớn

Trong BST nhị phân, mỗi nút có một khóa, một con trỏ trái và một con trỏ phải. Với cây cân bằng có `n` khóa, chiều cao vào khoảng `O(log₂ n)`. Đó là một bảo đảm tốt về số bước so sánh.

Tuy nhiên, nếu mỗi nút nằm ở một vị trí rời rạc trên đĩa, một đường tìm kiếm vẫn có thể cần đọc nhiều nút khác nhau. Mỗi nút nhỏ chỉ chứa một khóa, nên một trang đĩa có kích thước cố định có thể chứa được nhiều nút nhưng các con trỏ có thể dẫn tới các trang khác nhau, gây nhiều lần I/O ngẫu nhiên.

Giả sử một chỉ mục có khoảng một triệu khóa:

- Cây nhị phân cân bằng cần khoảng 20 tầng để đi từ gốc tới một lá.
- Nếu mỗi nút nằm ở một trang riêng và không có cache, một lần tìm có thể cần đọc gần 20 trang.
- Nếu một nút gom hàng trăm khóa và các con trỏ tương ứng, chiều cao có thể giảm xuống chỉ vài tầng.

Con số trên chỉ là minh họa cho độ lớn. Chi phí thực tế phụ thuộc cách bố trí nút, kích thước trang, cache, mức chiếm dụng và số khóa trong mỗi nút.

### 2.1. Số phép so sánh không phải lúc nào cũng là chi phí chính

Trong phân tích thuật toán trên RAM, ta thường đếm số phép so sánh hoặc phép truy cập phần tử. Với cấu trúc dữ liệu trên đĩa, cần phân biệt:

- **CPU work:** so sánh khóa, tính chỉ số, di chuyển phần tử trong nút.
- **Memory access:** đọc dữ liệu từ RAM hoặc cache.
- **Page I/O:** đọc/ghi một trang lưu trữ.

Một thiết kế có thêm vài phép so sánh trong một trang nhưng giảm được nhiều lần đọc trang có thể nhanh hơn đáng kể. Đó là lý do các cây nhiều nhánh phù hợp với chỉ mục lưu trữ ngoài.

## 3. Nút nhiều nhánh gồm những gì?

Một nút tìm kiếm nhiều nhánh có thể chứa:

- Một dãy khóa phân cách được sắp xếp tăng dần.
- Một dãy con trỏ tới các cây con.
- Các trường điều khiển như số khóa đang dùng, cờ nút lá, hoặc thông tin liên kết.

Nếu nút có `k` khóa phân cách, nó có tối đa `k+1` cây con:

\[
\boxed{\text{k khóa} \quad\Longleftrightarrow\quad \text{k+1 con trỏ}}
\]

Ví dụ nút có ba khóa:

```text
             [ 20 | 40 | 60 ]
             /    |    |    \
            C0   C1   C2    C3

C0: khóa < 20
C1: 20 < khóa < 40
C2: 40 < khóa < 60
C3: khóa > 60
```

Các khóa trong nút đóng vai trò **mốc phân chia khoảng**. Mỗi con trỏ dẫn tới vùng chứa các khóa thuộc khoảng tương ứng.

Một nút có thể có ít hơn số khóa tối đa cho phép. Trong B-tree, các quy tắc về số khóa tối thiểu/tối đa giúp tránh cây bị thưa quá mức và duy trì cân bằng.

### 3.1. Vì sao `k` khóa cần `k+1` con?

Một khóa phân chia trục giá trị thành hai khoảng. Hai khóa phân chia tạo ba khoảng; nói chung, `k` mốc đã sắp xếp tạo `k+1` khoảng:

```text
Không có khóa:       1 khoảng

         20
       C0  C1         2 khoảng

      20     40
     C0 C1  C2       3 khoảng

   20    40    60
  C0 C1  C2   C3     4 khoảng
```

Mỗi khoảng cần một con trỏ để tiếp tục tìm kiếm trong cây con tương ứng. Nếu thiếu một con trỏ, một vùng khóa sẽ không có nơi để lưu.

## 4. Bất biến thứ tự trong một nút nhiều nhánh

Giả sử nút có các khóa:

\[
k_1 < k_2 < \dots < k_r.
\]

Nút có các cây con:

\[
C_0,C_1,\dots,C_r.
\]

Bất biến tìm kiếm là:

- Mọi khóa trong `C0` nhỏ hơn `k1`.
- Với `1 ≤ i < r`, mọi khóa trong `Ci` nằm giữa `ki` và `k(i+1)`.
- Mọi khóa trong `Cr` lớn hơn `kr`.

Viết ngắn:

\[
C_0 < k_1 < C_1 < k_2 < \dots < k_r < C_r.
\]

Ký hiệu `Ci < ki` nghĩa là mọi khóa trong cây con `Ci` đều nhỏ hơn khóa `ki`, không phải so sánh một con trỏ với một số.

### 4.1. Ví dụ định tuyến

Với nút `[20 | 40 | 60]`:

| Khóa cần tìm | Quyết định |
| ---: | --- |
| 12 | Đi vào `C0` |
| 20 | Tìm thấy ngay trong nút |
| 31 | Đi vào `C1` |
| 50 | Đi vào `C2` |
| 60 | Tìm thấy ngay trong nút |
| 75 | Đi vào `C3` |

Nếu khóa bằng một khóa phân cách, thuật toán có thể tìm thấy ngay tại nút. Nếu không, nó chọn đúng một cây con để tiếp tục.

### 4.2. Bất biến áp dụng đệ quy trên toàn cây

Mỗi cây con cũng phải tuân thủ quy tắc khoảng khóa do nút cha đặt ra. Không đủ nếu các khóa trong một nút được sắp xếp đúng nhưng một hậu duệ nằm ngoài khoảng của tổ tiên.

Ví dụ, nếu `C1` của nút `[20 | 40 | 60]` chứa khóa `45`, cấu trúc đã sai vì `C1` chỉ được chứa khóa trong khoảng `(20, 40)`, dù `45` có thể được đặt đúng thứ tự tương đối với cha trực tiếp bên dưới.

## 5. Ví dụ một cây tìm kiếm nhiều nhánh

Xét một cây tìm kiếm 3 nhánh tối đa, mỗi nút có tối đa hai khóa và ba con:

```text
                    [ 30 | 60 ]
                   /     |     \
              [10|20] [40|50] [70|80]

Các khoảng:
  C0: nhỏ hơn 30
  C1: từ 30 đến nhỏ hơn 60
  C2: lớn hơn 60
```

Trong hình, các nút con được rút gọn để dễ nhìn; mỗi nút lá chứa các khóa trong khoảng mà cha quy định. Ví dụ:

- Tìm `15`: kiểm tra `[30 | 60]`, chọn cây con trái, rồi tìm trong `[10 | 20]`.
- Tìm `45`: chọn cây con giữa, tìm thấy trong `[40 | 50]`.
- Tìm `75`: chọn cây con phải, tìm thấy trong `[70 | 80]`.

Một lần đọc nút gốc giúp chọn **một trong ba khoảng**. Nếu nút có nhiều khóa và nhiều con hơn, một lần đọc có thể chọn trong hàng chục hoặc hàng trăm khoảng.

### 5.1. Nhiều khóa trong một nút không có nghĩa là khóa được lặp

Trong cây tìm kiếm nhiều nhánh, các khóa phân cách trong cùng một nút thường là **các khóa phân biệt và được sắp xếp**. Quy tắc xử lý khóa trùng vẫn cần được xác định theo ngữ nghĩa:

- Có thể từ chối/bỏ qua khóa trùng.
- Có thể lưu số lần xuất hiện hoặc bucket tại khóa.
- Với B+ tree, khóa phân cách nội bộ có thể là bản sao khóa nhỏ nhất/lớn nhất của một vùng lá tùy quy ước, trong khi bản ghi thực nằm ở lá.

Không được suy ra rằng gom nhiều khóa vào một nút tự động giải quyết mọi trường hợp khóa trùng.

## 6. Hệ số phân nhánh (fanout)

**Fanout** là số nhánh con tối đa hoặc số nhánh con trung bình mà một nút có thể mở ra, tùy ngữ cảnh định nghĩa.

Với một nút có tối đa `m` con, nút đầy thường có tối đa `m-1` khóa phân cách. Một cây nhiều nhánh có fanout lớn có thể mở rộng nhanh theo từng tầng:

```text
Fanout 2:                 Fanout 4:

          A                         [A|B|C]
         / \                     /    |   |   \
        B   C                  C0    C1  C2   C3
       / \ / \                 / \   ...       ...
      ... ...                 nhiều nút ở tầng tiếp
```

Nếu mọi nút trong một cây đầy đủ có `m` con, số nút tối đa ở tầng `i` là `m^i`. Tổng số nút tối đa đến tầng `h`:

\[
1+m+m^2+\dots+m^h=\frac{m^{h+1}-1}{m-1}.
\]

Một nút nhiều nhánh vì thế có thể làm số tầng cần thiết giảm mạnh so với cây nhị phân.

**Cẩn thận:** fanout tối đa lớn không tự bảo đảm cây có chiều cao logarithm. Một cây nhiều nhánh vẫn có thể bị lệch nếu các nút chỉ có một con trong nhiều tầng. Cần cơ chế cân bằng và quy tắc chiếm dụng tối thiểu như trong B-tree.

## 7. Chiều cao giảm khi fanout tăng

Để hình dung, giả sử một cây được lấp đầy gần mức tối đa và mỗi nút có khoảng `m` con. Với `n` khóa, số tầng tìm kiếm có xu hướng ở bậc:

\[
\boxed{h=O(\log_m n)}.
\]

So sánh cơ số:

| Fanout `m` | Số tầng xấp xỉ để phân nhánh tới 1.000.000 vùng |
| ---: | ---: |
| 2 | 20 |
| 4 | 10 |
| 16 | 5 |
| 64 | 4 |
| 256 | 3 |

Đây là phép tính trực giác `ceil(log_m n)`, không phải công thức chính xác cho mọi cây. Chiều cao thật còn phụ thuộc số khóa mỗi nút, mức chiếm dụng, ngoại lệ của gốc và cách định nghĩa tầng.

### 7.1. Bảo đảm chiều cao của B-tree

B-tree kết hợp fanout lớn với các ràng buộc chiếm dụng:

- Một nút không phải gốc phải có ít nhất một số con tối thiểu.
- Một nút không vượt quá số con tối đa.
- Các lá nằm cùng độ sâu.
- Nút gốc có quy tắc ngoại lệ khi cây nhỏ.

Nhờ có cả **fanout tối đa** và **fanout tối thiểu**, mỗi tầng của B-tree có mức mở rộng được kiểm soát. Với bậc tối thiểu `t ≥ 2`, chiều cao tăng theo `O(log_t n)` (các chi tiết hằng số phụ thuộc định nghĩa bậc và quy ước chiều cao).

## 8. Động cơ lưu nhiều khóa và con trỏ cùng nút

### 8.1. Tận dụng một lần đọc trang

Ổ đĩa và nhiều hệ thống lưu trữ truyền dữ liệu theo **khối/trang** có kích thước cố định. Nếu một nút được thiết kế vừa trong một trang, đọc nút có thể đưa toàn bộ các khóa phân cách và con trỏ của nó vào RAM cùng lúc.

Sau khi đọc trang, CPU so sánh khóa cần tìm với nhiều khóa trong nút và chọn một con trỏ. Như vậy, một lần I/O có thể phân biệt nhiều khoảng thay vì chỉ hai khoảng như một nút BST nhị phân.

### 8.2. Tăng locality

Các khóa trong nút thường được lưu trong mảng liên tiếp. CPU có thể:

- Đọc nhiều khóa gần nhau trong cache.
- Dùng tìm kiếm nhị phân hoặc quét tuyến tính.
- Tránh phải lần theo một con trỏ riêng cho từng khóa nhỏ.

Đây là **locality of reference**: dữ liệu được dùng cùng nhau nằm gần nhau về vị trí lưu trữ.

### 8.3. Giảm số tầng và số lần I/O

Nếu một trang có thể chứa hàng trăm khóa và con trỏ, cây có thể chỉ cần vài tầng để định tuyến qua một tập dữ liệu rất lớn. Số lần đọc trang trên đường tìm kiếm giảm theo chiều cao.

Trong mô hình I/O ngoài (*external-memory model*), ta thường quan tâm số khối/trang phải chuyển giữa lưu trữ và RAM. Một B-tree được thiết kế phù hợp có thể tìm kiếm với số lần I/O logarithm theo cơ số fanout, thường ký hiệu `O(log_m n)`.

## 9. Đánh đổi: nút càng lớn không phải lúc nào cũng càng tốt

Gom nhiều khóa và con trỏ đem lại fanout lớn, nhưng cũng làm tăng công việc bên trong nút:

- Phải so sánh với nhiều khóa hơn.
- Khi chèn/xóa, có thể phải dịch chuyển một đoạn khóa và con trỏ trong mảng.
- Nút lớn hơn có thể vượt kích thước trang hoặc cache line.
- Nếu nút chỉ dùng một phần rất nhỏ dung lượng, bộ nhớ bị lãng phí.
- Khi nút đầy, phải tách và cập nhật cha.

Thiết kế cần chọn kích thước nút sao cho **một nút vừa với đơn vị I/O hoặc vùng cache mong muốn**, đồng thời fanout đủ lớn và chi phí thao tác trong nút chấp nhận được.

### 9.1. Quét tuyến tính hay tìm kiếm nhị phân trong nút?

Với `k` khóa đã sắp xếp:

- Quét tuyến tính tìm khóa hoặc khoảng phù hợp cần `O(k)` so sánh.
- Tìm kiếm nhị phân cần `O(log k)` so sánh.

Tuy nhiên, khi `k` nhỏ hoặc dữ liệu nằm trong một cache line, quét tuyến tính có thể nhanh do truy cập tuần tự, ít nhánh rẽ và dễ vector hóa. Không thể kết luận binary search luôn nhanh hơn chỉ từ Big-O.

Trong mô hình I/O, nếu toàn bộ nút nằm trong một trang đã được đọc, thêm một số phép so sánh CPU thường rẻ hơn đọc thêm trang khác. Đây là lý do fanout cao có thể có lợi ngay cả khi phải so sánh nhiều khóa hơn.

## 10. Ví dụ tính kích thước nút theo trang

Giả sử một trang minh họa có kích thước `4096` byte. Ta giả định:

- Phần header: 32 byte.
- Mỗi khóa phân cách: 8 byte.
- Mỗi con trỏ con: 8 byte.
- Nút đầy có `m` con và `m-1` khóa.

Dung lượng cần dùng:

\[
32+8(m-1)+8m=16m+24.
\]

Điều kiện vừa trong một trang:

\[
16m+24\le4096.
\]

\[
m\le254.5.
\]

Với giả định đơn giản này, có thể chọn tối đa `m=254` con và `253` khóa phân cách trong một nút đầy.

Đây chỉ là **ước lượng minh họa**, không phải cấu hình phổ biến hay khuyến nghị cho mọi hệ thống. Triển khai thực tế còn phải tính kích thước khóa biến độ dài, con trỏ trang, slot directory, metadata, alignment, checksum, phiên bản trang, khoảng trống cho cập nhật và yêu cầu lưu trữ.

### 10.1. Nếu khóa có độ dài biến đổi

Nếu khóa là chuỗi, mỗi khóa có thể chiếm số byte khác nhau. Khi đó số khóa trong một trang không còn cố định đơn giản theo công thức trên. Hệ thống có thể:

- Dùng slot directory để trỏ tới các vùng dữ liệu trong trang.
- Lưu khóa tiền tố hoặc separator rút gọn ở nút trong.
- Giữ bản ghi lớn ở vùng riêng và chỉ lưu khóa/định danh ngắn trong chỉ mục.
- Tách trang khi không còn đủ chỗ cho một mục mới.

Điều quan trọng vẫn là **quản lý dung lượng nút**, không phải chỉ đếm số khóa.

## 11. Tìm kiếm trong nút nhiều nhánh

Giả sử nút lưu `keys = [20, 40, 60]` theo thứ tự tăng:

1. So sánh khóa cần tìm với các khóa trong nút.
2. Nếu bằng một khóa, trả về vị trí tìm thấy.
3. Nếu không bằng, xác định khoảng mà khóa thuộc về.
4. Đi theo con trỏ ở chỉ số khoảng đó.

### 11.1. Giả mã

```text
SEARCH(node, key):
    i = vị trí đầu tiên có node.keys[i] >= key

    nếu i < số khóa và node.keys[i] == key:
        trả về FOUND tại node, i

    nếu node là lá:
        trả về NOT_FOUND

    trả về SEARCH(node.children[i], key)
```

Chỉ số `i` chính là chỉ số con phù hợp vì `k` khóa tạo `k+1` khoảng. Nếu mọi khóa trong nút đều nhỏ hơn khóa cần tìm, `i=k` và ta đi theo con cuối cùng.

### 11.2. Cài đặt tìm kiếm trong nút bằng Python

Ví dụ dưới đây minh họa cấu trúc nút và cách định tuyến. Nó chưa cài các thao tác split/merge của B-tree.

```python
from bisect import bisect_left


class MultiwayNode:
    def __init__(self, keys=None, children=None, leaf=True):
        self.keys = list(keys or [])
        self.children = list(children or [])
        self.leaf = leaf


def search_multiway(node, key):
    while node is not None:
        # keys phải được sắp xếp tăng dần.
        i = bisect_left(node.keys, key)

        if i < len(node.keys) and node.keys[i] == key:
            return node, i

        if node.leaf:
            return None

        # Nút có r khóa phải có r+1 con.
        if len(node.children) != len(node.keys) + 1:
            raise ValueError("Nút trong có số con không hợp lệ")

        node = node.children[i]

    return None
```

`bisect_left` trả chỉ số đầu tiên có khóa không nhỏ hơn `key`. Nếu khóa bằng tại chỉ số đó, ta tìm thấy; nếu không, chỉ số đó cũng là con trỏ của khoảng cần đi xuống.

### 11.3. Điều kiện cấu trúc của nút

Với mô hình nút nhiều nhánh chuẩn:

- `keys` được sắp xếp tăng dần.
- Không có khóa trùng trong cùng nút nếu chính sách là khóa duy nhất.
- Nút trong có `len(children) = len(keys) + 1`.
- Nút lá không có con.
- Mỗi cây con thỏa khoảng khóa tương ứng.

Một implementation có thể dùng mảng cấp phát cố định với một số slot chưa sử dụng; khi đó cần thêm `key_count` để phân biệt phần tử hợp lệ với slot trống. Ví dụ Python trên dùng list có độ dài đúng bằng số khóa đang dùng nên không cần trường đó.

## 12. Chèn và tách nút khi hết chỗ

Nếu một nút có sức chứa tối đa `m-1` khóa, khi chèn thêm khóa làm vượt giới hạn, nút phải được **tách** (*split*).

Ý tưởng B-tree cơ bản:

1. Chọn khóa trung vị của dãy khóa sau khi chèn hoặc trước khi chèn theo chiến lược triển khai.
2. Đưa khóa trung vị lên nút cha làm khóa phân cách.
3. Các khóa nhỏ hơn trung vị ở lại nút trái.
4. Các khóa lớn hơn trung vị chuyển sang nút phải.
5. Chia các con tương ứng vào hai nút mới.
6. Nếu nút cha cũng đầy, tiếp tục tách lên trên.
7. Nếu gốc bị tách, tạo một gốc mới; chiều cao cây tăng một tầng.

```text
Trước split:

          [ 10 | 20 | 30 | 40 | 50 ]

Chọn khóa giữa 30:

                 [ 30 ]
                /     \
           [10 | 20] [40 | 50]

Khóa 30 được đưa lên cha làm separator.
```

Hình trên là sơ đồ ý tưởng với một nút chứa năm khóa. Chi tiết split thực tế phụ thuộc bậc cây, quy tắc chèn và cách xử lý số khóa lẻ/chẵn. Với B-tree, các khóa trong nút cha là khóa dữ liệu; với B+ tree, khóa separator ở nút trong có thể là bản sao dùng định tuyến, còn bản ghi đầy đủ nằm ở lá.

### 12.1. Vì sao split không phá thứ tự?

Trước khi split, các khóa đã có thứ tự:

\[
k_1<k_2<\dots<k_r.
\]

Chọn một khóa giữa làm separator. Tất cả khóa ở nút trái nhỏ hơn separator; tất cả khóa ở nút phải lớn hơn separator. Khi đưa separator lên cha, nó chia khoảng cũ của cha thành hai khoảng con mới. Nếu các con được phân chia đúng theo khoảng, bất biến tìm kiếm vẫn được giữ.

### 12.2. Split có thể lan lên gốc

Nếu nút cha đầy khi nhận separator, nó cũng phải split. Chuỗi split có thể đi qua nhiều tầng, nhưng trong cây cân bằng, số tầng là logarithm theo số khóa. Khi gốc split, tạo gốc mới có hai con và chiều cao tăng đúng một.

Đây là cơ chế giúp cây nhiều nhánh vừa mở rộng vừa giữ chiều cao được kiểm soát.

## 13. Occupancy: vì sao cần số khóa tối thiểu?

Nếu chỉ giới hạn số khóa tối đa, thuật toán vẫn có thể tạo ra nhiều nút gần như rỗng. Khi đó fanout thực tế nhỏ, chiều cao tăng và lợi ích gom khóa giảm.

B-tree thường đặt quy tắc:

- Mỗi nút không phải gốc có ít nhất một số khóa tối thiểu.
- Mỗi nút có tối đa số khóa quy định.
- Gốc có ngoại lệ khi cây nhỏ hoặc chỉ có một nút.
- Tất cả lá ở cùng độ sâu.

Khái niệm **occupancy** mô tả mức sử dụng sức chứa của nút. Một nút có thể đầy, nửa đầy hoặc ở mức tối thiểu cho phép.

Với B-tree có bậc tối thiểu `t`:

- Nút không phải gốc có ít nhất `t-1` khóa.
- Nút có nhiều nhất `2t-1` khóa.
- Nút trong không phải gốc có từ `t` tới `2t` con.

Gốc có quy tắc riêng. Các định nghĩa “order” khác nhau trong tài liệu có thể dùng `m` là số con tối đa hoặc dùng `t` là bậc tối thiểu; phải đọc rõ quy ước trước khi áp dụng công thức.

### 13.1. Liên hệ occupancy với chiều cao

Vì mỗi nút không phải gốc có số con tối thiểu, cây không thể kéo dài bằng cách tạo nhiều nút chỉ có một con. Mỗi tầng phải mở rộng ít nhất theo một hệ số nhất định. Cộng với điều kiện mọi lá cùng độ sâu, ta có bảo đảm logarithm theo số khóa.

**Nút nhiều khóa nhưng không có occupancy/balance rule chưa chắc là cây cân bằng.** Fanout cao chỉ là tiềm năng; quy tắc split, merge và phân phối khóa mới giữ tiềm năng đó trong suốt vòng đời dữ liệu.

## 14. Vì sao các hệ thống lưu trữ dùng B-tree và B+ tree?

### 14.1. Chỉ mục cơ sở dữ liệu

Một chỉ mục cần định vị bản ghi theo khóa, có thể hỗ trợ:

- Tìm khóa chính xác.
- Tìm khóa lớn hơn/nhỏ hơn một mốc.
- Quét một khoảng khóa theo thứ tự.
- Duyệt các bản ghi kế tiếp.

B-tree và B+ tree gom nhiều khóa và con trỏ trong một nút để giảm số lần truy cập trang khi đi từ gốc tới lá.

### 14.2. B+ tree và liên kết lá

Trong B+ tree, các nút trong chủ yếu chứa separator và con trỏ định tuyến; dữ liệu hoặc con trỏ tới bản ghi thường nằm ở lá. Các lá thường được liên kết với nhau để quét khoảng tuần tự:

```text
              [ 30 | 60 ]
             /     |     \
            ...   ...   ...

Lá:
[10, 20] → [30, 40, 50] → [60, 70, 80]
```

Đặc điểm liên kết lá hỗ trợ truy vấn khoảng: sau khi tìm được lá bắt đầu, có thể đi tiếp qua các lá lân cận thay vì quay lại gốc cho từng khóa.

B+ tree là một biến thể cụ thể, không phải mọi cây nhiều nhánh đều là B+ tree. Không nên nhầm **ý tưởng nút nhiều khóa** với toàn bộ quy tắc của một biến thể.

### 14.3. Hệ thống tệp

Các hệ thống tệp có thể dùng cây nhiều nhánh hoặc cấu trúc chỉ mục tương tự để ánh xạ tên, số inode, vùng dữ liệu hoặc khóa metadata. Mục tiêu vẫn là giới hạn số lần đọc block và hỗ trợ truy vấn theo thứ tự khi cần.

## 15. So sánh nút nhị phân và nút nhiều nhánh

| Tiêu chí | Nút BST nhị phân | Nút nhiều nhánh |
| --- | --- | --- |
| Số khóa trong nút | Thường 1 | Nhiều khóa phân cách |
| Số con tối đa | 2 | Có thể lớn hơn 2 |
| Cách định tuyến | So sánh một khóa rồi chọn trái/phải | So sánh nhiều separator rồi chọn một khoảng |
| Số tầng | Có thể cao nếu `n` lớn | Có thể thấp nhờ fanout lớn |
| Bộ nhớ nút | Ít khóa, ít con trỏ | Nhiều khóa, nhiều con trỏ và metadata |
| Tìm trong nút | Một phép so sánh mỗi tầng | Quét hoặc binary search trong dãy khóa |
| Cập nhật nút | Thay một liên kết | Có thể dịch khóa/con trỏ hoặc split |
| Ứng dụng điển hình | Cây trong RAM, cấu trúc thứ tự | Chỉ mục trang, lưu trữ ngoài, cơ sở dữ liệu |

### 15.1. So sánh với bảng băm

Bảng băm thường cho tìm kiếm khóa chính xác với thời gian kỳ vọng `O(1)`, nhưng không tự duy trì thứ tự khóa và không thuận tiện cho truy vấn khoảng.

Cây nhiều nhánh như B-tree/B+ tree thường phù hợp khi cần:

- Duyệt khóa theo thứ tự.
- Tìm cận dưới/cận trên.
- Truy vấn khoảng.
- Giảm số lần đọc trang cho chỉ mục lớn.

Không có cấu trúc nào tốt nhất cho mọi workload. Cần chọn theo loại truy vấn, kích thước dữ liệu, bộ nhớ, thiết bị lưu trữ và yêu cầu cập nhật.

## 16. Phân tích độ phức tạp

Gọi:

- `n`: số khóa được lưu.
- `m`: số con tối đa của một nút (fanout tối đa).
- `h`: chiều cao cây theo số cạnh.
- `k`: số khóa thực tế trong một nút, với `k ≤ m-1`.

### 16.1. Tìm kiếm

Tìm kiếm đi qua tối đa một nút mỗi tầng, nên số nút được truy cập là `O(h+1)`.

Nếu tìm trong mỗi nút bằng binary search, chi phí so sánh trong nút là `O(log m)`. Tổng số so sánh theo mô hình này:

\[
O((h+1)\log m).
\]

Với cây cân bằng có fanout được giữ ở mức lớn và chiều cao `O(log_m n)`, số lần đọc nút/trang là:

\[
\boxed{O(\log_m n)}.
\]

Trong mô hình RAM, nếu xem `m` là hằng số do kích thước nút cố định, các thao tác tìm kiếm vẫn là logarithm theo `n`; lợi thế chính của nút nhiều nhánh trên đĩa là **giảm số lần I/O**.

### 16.2. Chèn

Chèn cần tìm lá đích, sau đó đặt khóa và con trỏ vào đúng vị trí. Nếu nút chưa đầy, có thể phải dịch chuyển tối đa `O(m)` phần tử trong nút. Nếu nút đầy, split có thể lan lên cha.

Với fanout cố định theo kích thước trang và cây cân bằng:

- Số tầng đi qua: `O(log_m n)`.
- Công việc trong một nút: tối đa `O(m)` nếu dịch mảng tuyến tính, hoặc `O(log m)` để tìm vị trí trước khi dịch.
- Số split trên một lần chèn: tối đa tỷ lệ với chiều cao `O(log_m n)`.

Trong mô hình RAM với `m` cố định, thời gian chèn vẫn logarithm theo `n`; trong mô hình I/O, số trang đọc/ghi theo đường đi cũng logarithm theo fanout.

### 16.3. Bộ nhớ

- Các khóa: `O(n)` tổng cộng.
- Các nút và con trỏ: `O(n)` theo số nút khi occupancy được duy trì.
- Một nút: `O(m)` dung lượng tối đa.
- Đường tìm kiếm: `O(h)` nếu lưu stack tổ tiên cho cập nhật.
- Bộ nhớ phụ khi split: phụ thuộc cách cài; có thể tạo một nút mới và dùng một số biến tạm `O(m)`.

## 17. Các lỗi thường gặp

### Lỗi 1 — Nghĩ nút nhiều khóa có cùng số con

Với `k` khóa phân cách, nút cần `k+1` khoảng và tối đa `k+1` con. Không phải `k` con.

### Lỗi 2 — Không sắp xếp khóa trong nút

Nếu khóa không theo thứ tự, không thể dùng binary search và không thể xác định khoảng con một cách đúng đắn.

### Lỗi 3 — Chỉ kiểm tra khóa với separator trực tiếp

Mọi khóa trong cây con phải thỏa khoảng do **tất cả separator tổ tiên** đặt ra.

### Lỗi 4 — Nghĩ fanout lớn tự động bảo đảm cân bằng

Một cây nhiều nhánh có thể vẫn lệch. B-tree cần quy tắc occupancy, split/merge và các lá cùng độ sâu.

### Lỗi 5 — Chọn nút lớn hơn kích thước trang

Nếu một nút không vừa đơn vị I/O dự kiến, đọc nó có thể cần nhiều trang và mất lợi ích của một lần đọc nút.

### Lỗi 6 — Bỏ qua chi phí dịch chuyển trong nút

Mảng khóa liên tiếp giúp locality tốt nhưng chèn/xóa giữa dãy có thể phải dịch nhiều phần tử.

### Lỗi 7 — Nhầm số phép so sánh với số lần đọc trang

Binary search trong một nút có thể tốn `O(log m)` phép so sánh nhưng vẫn chỉ dùng dữ liệu của một trang đã đọc.

### Lỗi 8 — Không xử lý split lan lên cha

Nút cha cũng có thể đầy. Nếu chỉ split lá mà không cập nhật separator và con trỏ cha, cây sẽ mất cấu trúc tìm kiếm.

### Lỗi 9 — Không phân biệt B-tree và B+ tree

B-tree có thể lưu bản ghi ở nút trong; B+ tree thường lưu bản ghi ở lá và separator ở nút trong. Cách tìm và quét khoảng có chi tiết khác nhau.

### Lỗi 10 — Không định nghĩa khóa trùng

Các khóa tương đương có thể bị từ chối, đếm, gom bucket hoặc phân biệt bằng khóa phụ. Chính sách phải nhất quán ở chèn, tìm, xóa và split.

## 18. Kiểm tra bất biến của nút nhiều nhánh

Với một nút trong có `k` khóa:

1. Các khóa được sắp xếp tăng dần.
2. Không có khóa trùng nếu chính sách yêu cầu khóa duy nhất.
3. Có đúng `k+1` con trỏ hợp lệ trong mô hình nút trong chuẩn.
4. Mỗi cây con nằm trong khoảng được xác định bởi hai separator kề nhau.
5. Không có cây con bị bỏ sót hoặc trỏ tới hai vị trí sai trong cùng một cây.
6. Số khóa thực tế không vượt capacity của nút.
7. Với B-tree, nút không phải gốc đáp ứng occupancy tối thiểu; mọi lá ở cùng độ sâu.

Khi kiểm thử một cây, ngoài việc tìm thấy các khóa đã chèn, nên xác minh:

- Inorder (hoặc phép duyệt theo thứ tự tương ứng) cho dãy khóa tăng.
- Số khóa đếm được khớp metadata.
- Mỗi khóa nằm đúng khoảng.
- Mỗi nút không vượt capacity.
- Chiều cao các lá bằng nhau nếu cấu trúc yêu cầu cân bằng kiểu B-tree.

## 19. Bài tập tự kiểm tra

**Bài 1 — Số con.** Một nút có 5 khóa phân cách. Nó cần bao nhiêu khoảng và có tối đa bao nhiêu con?

**Bài 2 — Định tuyến.** Nút có khóa `[20, 40, 60]`. Khóa `55` đi vào cây con nào? Khóa `60` được xử lý ra sao?

**Bài 3 — Bất biến.** Với nút `[20, 40, 60]`, vì sao khóa `45` không được đặt trong cây con `C1`? Nó thuộc khoảng nào?

**Bài 4 — Fanout.** Một cây gần đầy đủ có fanout 16. So với fanout 2, số tầng để phân nhánh tới một triệu vùng giảm như thế nào theo ước lượng logarithm?

**Bài 5 — Kích thước trang.** Dùng giả định trang 4.096 byte, header 32 byte, khóa 8 byte, con trỏ 8 byte. Tính số con tối đa theo công thức `32 + 8(m-1) + 8m ≤ 4096`.

**Bài 6 — Tìm trong nút.** Với `k` khóa, so sánh số phép so sánh của quét tuyến tính và binary search. Khi nào quét tuyến tính vẫn có thể nhanh hơn?

**Bài 7 — Split.** Một nút chứa `[10, 20, 30, 40, 50]` và phải tách quanh khóa giữa. Khóa nào được đưa lên cha? Các khóa nào nằm ở hai nút mới?

**Bài 8 — Occupancy.** Vì sao chỉ giới hạn số khóa tối đa mà không có mức tối thiểu có thể khiến cây cao và lãng phí trang?

**Bài 9 — B-tree và B+ tree.** Nêu khác biệt về nơi lưu bản ghi và lợi ích của liên kết lá trong B+ tree.

**Bài 10 — Mô hình I/O.** Một tìm kiếm đi qua 4 nút, mỗi nút vừa một trang. Số lần đọc trang là bao nhiêu nếu không có cache? Vì sao số phép so sánh trong nút không nhất thiết làm tăng số lần đọc trang?

**Bài 11 — Chọn cấu trúc.** Một hệ thống cần tìm chính xác và quét mọi khóa trong khoảng `[a,b]` trên tập dữ liệu lớn hơn RAM. Vì sao B+ tree thường phù hợp hơn hash table?

**Bài 12 — Giới hạn fanout.** Vì sao tăng fanout mãi không phải chiến lược tối ưu? Nêu ít nhất ba chi phí tăng theo kích thước nút.

### Gợi ý đáp án chọn lọc

- **Bài 1:** 6 khoảng và tối đa 6 con.
- **Bài 2:** `55` thuộc `C2` (giữa 40 và 60); `60` được tìm thấy ngay trong nút.
- **Bài 3:** `C1` chỉ chứa khóa giữa 20 và 40; `45` thuộc `C2`.
- **Bài 4:** khoảng 20 tầng với fanout 2, khoảng 5 tầng với fanout 16 theo `ceil(log_m 1.000.000)`.
- **Bài 5:** `16m + 24 ≤ 4096`, nên `m ≤ 254.5`; tối đa 254 con và 253 khóa theo giả định.
- **Bài 6:** tuyến tính `O(k)`, binary search `O(log k)`; tuyến tính có thể tốt với nút nhỏ, dữ liệu liên tiếp trong cache và ít nhánh rẽ.
- **Bài 7:** đưa `30` lên cha; nút trái `[10, 20]`, nút phải `[40, 50]`.
- **Bài 8:** nhiều nút thưa làm fanout thực tế giảm, tăng số tầng và số trang phải đọc.
- **Bài 9:** B+ tree giữ bản ghi ở lá, nút trong chứa separator; liên kết lá hỗ trợ quét khoảng tuần tự.
- **Bài 10:** 4 lần đọc trang nếu mỗi nút là một trang và cache không có dữ liệu; so sánh trong một trang không cần đọc trang khác.
- **Bài 11:** B+ tree duy trì thứ tự và hỗ trợ tìm cận rồi quét lá; hash table không có thứ tự khóa tự nhiên.
- **Bài 12:** nút lớn tăng số so sánh, chi phí dịch chuyển khóa/con trỏ, áp lực cache, thời gian split và có thể vượt kích thước trang.

## 20. Ghi nhớ

Nút nhiều nhánh gom **nhiều khóa phân cách đã sắp xếp** và **nhiều con trỏ con** vào cùng một đơn vị. Với `k` khóa, có `k+1` khoảng giá trị và tối đa `k+1` cây con; bất biến thứ tự bảo đảm mỗi khóa đi đúng khoảng. Fanout lớn làm cây mở rộng nhanh theo từng tầng, giảm chiều cao và đặc biệt giảm số lần đọc trang khi dữ liệu nằm ngoài RAM. Đổi lại, tìm kiếm phải xử lý nhiều khóa trong nút, chèn/xóa có thể dịch phần tử và nút đầy phải split. Fanout lớn chỉ phát huy lợi ích khi kết hợp kích thước nút phù hợp với trang/cache và quy tắc occupancy, cân bằng như B-tree hoặc B+ tree.
