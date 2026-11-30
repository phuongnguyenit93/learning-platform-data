# Tìm kiếm, chèn và xóa trong skip list

## 1. Vì sao cần skip list?

Một danh sách liên kết có thứ tự cho phép chèn và xóa một nút nhanh nếu ta đã có con trỏ tới vị trí cần thay đổi. Nhưng để tìm một khóa, ta thường phải đi từ đầu danh sách qua từng nút:

\[
T_{search}=O(n).
\]

Một cây tìm kiếm cân bằng hỗ trợ tìm kiếm, chèn và xóa trong O(log n), nhưng việc giữ cân bằng đòi hỏi các quy tắc cấu trúc như quay cây hoặc chia/gộp nút.

**Skip list** là một cấu trúc dữ liệu ngẫu nhiên xây trên danh sách liên kết nhiều tầng. Tầng thấp nhất chứa tất cả phần tử theo thứ tự; các tầng cao hơn là những đường liên kết thưa hơn, giúp bỏ qua nhiều nút khi tìm kiếm.

Nhờ chọn chiều cao nút ngẫu nhiên, skip list đạt chi phí kỳ vọng O(log n) cho tìm kiếm, chèn và xóa, trong khi thuật toán cập nhật khá trực tiếp: tìm các nút đứng trước vị trí cần thay đổi rồi điều chỉnh con trỏ.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Cấu trúc ngẫu nhiên** này tập trung vào ba thao tác cốt lõi của skip list: tìm kiếm, chèn và xóa.

Sau bài học, bạn có thể:

1. Giải thích cấu trúc nhiều tầng và vai trò của chiều cao ngẫu nhiên.
2. Nêu các bất biến thứ tự giữa các tầng.
3. Mô phỏng tìm kiếm từ tầng cao xuống tầng thấp.
4. Chèn nút bằng mảng predecessor và cập nhật các con trỏ.
5. Xóa nút khỏi mọi tầng mà nút xuất hiện.
6. Phân tích độ phức tạp kỳ vọng và trường hợp xấu nhất.
7. Cài đặt skip list có thứ tự trong Python.

## 2. Cấu trúc nhiều tầng

Mỗi nút có một mảng con trỏ forward. Độ dài mảng quyết định số tầng mà nút tham gia:

- Nút có chiều cao 1 xuất hiện ở tầng 0.
- Nút có chiều cao 2 xuất hiện ở tầng 0 và tầng 1.
- Nút có chiều cao 3 xuất hiện ở tầng 0, tầng 1 và tầng 2.

Tầng 0 là danh sách đầy đủ. Tầng 1 chỉ giữ một số nút của tầng 0. Tầng 2 lại là một tập con thưa hơn của tầng 1.

Ví dụ:

~~~text
Tầng 2: HEAD --------> 9 ----------------> 19 ---> NIL

Tầng 1: HEAD ---> 3 --> 9 ------> 12 ----> 19 ---> NIL

Tầng 0: HEAD -> 1 -> 3 -> 6 -> 9 -> 12 -> 17 -> 19 -> NIL
~~~

Danh sách ở tầng cao giúp đi qua các khoảng dài. Khi con trỏ kế tiếp quá lớn so với khóa đang tìm, ta hạ xuống tầng thấp hơn để tìm chính xác.

### 2.1. Nút HEAD và NIL

HEAD là nút đầu đặc biệt, không đại diện cho khóa người dùng. Mảng forward của nó có đủ số tầng tối đa. NIL biểu diễn cuối danh sách, thường là None trong Python.

Nút đầu đặc biệt giúp thuật toán không cần xử lý riêng trường hợp chèn một khóa nhỏ nhất vào đầu danh sách.

### 2.2. Một nút chỉ xuất hiện ở các tầng liên tiếp từ 0

Nếu chiều cao nút là h, nó có con trỏ ở các tầng:

\[
0,1,\ldots,h-1.
\]

Nó không thể xuất hiện ở tầng 2 nhưng lại vắng mặt ở tầng 1. Quy tắc này giúp mỗi tầng cao là một danh sách con của tầng ngay dưới.

## 3. Bất biến của skip list

Một skip list hợp lệ phải giữ các bất biến sau:

1. **Thứ tự:** các khóa ở mỗi tầng tăng dần theo cùng một quy tắc so sánh.
2. **Tầng 0 đầy đủ:** mọi nút dữ liệu xuất hiện đúng một lần ở tầng 0.
3. **Tầng cao là tập con:** nếu một nút xuất hiện ở tầng i thì nó cũng xuất hiện ở mọi tầng thấp hơn.
4. **Con trỏ cùng tầng:** node.forward[i] trỏ tới nút kế tiếp có mặt ở tầng i hoặc NIL.
5. **Không có chu trình con trỏ tiến:** đi theo forward ở một tầng luôn tiến tới khóa lớn hơn và cuối cùng tới NIL.
6. **Chiều cao hợp lệ:** mỗi nút có ít nhất một con trỏ và không vượt max_level.
7. **Số phần tử:** bộ đếm size bằng số nút dữ liệu trong tầng 0.

Các thao tác search, insert và delete phải giữ nguyên những bất biến này. Chiều cao ngẫu nhiên ảnh hưởng hiệu năng, còn thứ tự và liên kết giữa các tầng quyết định tính đúng đắn.

### 3.1. Khóa cần có thứ tự toàn phần

Skip list có thứ tự cần so sánh khóa để quyết định đi sang phải hay xuống tầng. Trong Python, ví dụ này dùng toán tử < và ==.

Các khóa phải so sánh được với nhau theo một thứ tự nhất quán. Không nên trộn các kiểu không thể so sánh, ví dụ số nguyên và chuỗi trong cùng một skip list, nếu không có hàm so sánh riêng.

Không thay đổi khóa của một nút sau khi chèn. Nếu đổi khóa, vị trí của nút có thể không còn đúng thứ tự; hãy xóa nút cũ rồi chèn lại với khóa mới.

Trong cài đặt Python bên dưới, khóa None không được hỗ trợ vì None cũng được dùng làm giá trị sentinel cho HEAD và không thể so sánh bằng toán tử < với các kiểu khóa thông thường.

## 4. Chiều cao ngẫu nhiên

Khi chèn một nút mới, skip list tung đồng xu để quyết định nút xuất hiện ở bao nhiêu tầng.

Ta chọn xác suất p, thường dùng p = 1/2. Bắt đầu với chiều cao 1:

1. Nút luôn có mặt ở tầng 0.
2. Tung ngẫu nhiên; nếu kết quả nhỏ hơn p, tăng chiều cao thêm 1.
3. Lặp lại cho tới khi phép thử thất bại hoặc đạt max_level.

Với p = 1/2:

- Khoảng một nửa số nút có chiều cao ít nhất 2.
- Khoảng một phần tư có chiều cao ít nhất 3.
- Khoảng một phần tám có chiều cao ít nhất 4.

### 4.1. Phân phối xác suất

Bỏ qua giới hạn max_level, chiều cao H có phân phối hình học:

\[
P(H\ge k)=p^{k-1},\qquad k\ge 1.
\]

Do đó:

\[
P(H=k)=(1-p)p^{k-1}.
\]

Với p = 1/2:

| Chiều cao H | Xác suất chính xác |
| --- | --- |
| 1 | 1/2 |
| 2 | 1/4 |
| 3 | 1/8 |
| 4 | 1/16 |
| Ít nhất 5 | 1/16 |

Chiều cao kỳ vọng khi không giới hạn:

\[
E[H]=1+p+p^2+\cdots=\frac{1}{1-p}.
\]

Với p = 1/2, mỗi nút có trung bình 2 con trỏ tầng. Giới hạn max_level làm chiều cao thực tế không vượt quá giá trị cấu hình.

Khi giới hạn ở L tầng, chiều cao kỳ vọng chính xác là:

\[
E[H_L]=1+p+\cdots+p^{L-1}=\frac{1-p^L}{1-p}.
\]

### 4.2. Vì sao ngẫu nhiên giúp tìm nhanh?

Các tầng cao tạo những bước nhảy lớn. Khi đi ở tầng cao nhất có ích, ta bỏ qua nhiều nút; khi sắp vượt khóa cần tìm, ta xuống một tầng để đi tiếp với bước nhảy ngắn hơn.

Với lựa chọn chiều cao độc lập và p là hằng số trong khoảng (0,1), chiều cao lớn nhất thường có bậc O(log n) theo kỳ vọng. Đường tìm kiếm có số bước kỳ vọng O(log n).

Ngẫu nhiên không bảo đảm mọi lần chạy đều có chiều cao đẹp. Nó tạo ra bảo đảm về phân phối và hiệu năng kỳ vọng, còn trường hợp xấu nhất vẫn có thể là O(n).

## 5. Tìm kiếm: đi ngang rồi đi xuống

Để tìm khóa k:

1. Bắt đầu tại HEAD ở tầng cao nhất đang sử dụng.
2. Nếu nút kế tiếp có khóa nhỏ hơn k, đi sang phải.
3. Nếu nút kế tiếp là NIL hoặc có khóa lớn hơn hay bằng k, xuống một tầng.
4. Lặp tới tầng 0.
5. Kiểm tra nút kế tiếp ở tầng 0 có khóa bằng k không.

Ví dụ với danh sách ở mục 2, tìm khóa 17:

~~~text
Tầng 2: HEAD --------> 9 -----> 19
                         |
                         v xuống
Tầng 1:                 9 ---> 12 ---> 19
                                |
                                v xuống
Tầng 0:                         12 -> 17 -> 19
                                      ^
                                    tìm thấy
~~~

Tại tầng 2, ta đi tới 9 vì 9 nhỏ hơn 17; 19 lớn hơn 17 nên xuống tầng 1. Tại tầng 1, đi qua 12 rồi xuống tầng 0 để gặp 17.

### 5.1. Tại sao không đi xuống ngay?

Nếu xuống tầng 0 ngay từ đầu, ta sẽ đi qua từng nút như danh sách liên kết thông thường. Đi ngang ở tầng cao giúp bỏ qua những đoạn mà ta biết chắc mọi khóa trong đoạn đều nhỏ hơn k.

### 5.2. Kết quả tìm kiếm

Sau khi tới tầng 0:

- Nếu nút kế tiếp có khóa bằng k, khóa tồn tại.
- Nếu nút kế tiếp là NIL hoặc lớn hơn k, khóa không tồn tại.

Không cần tìm một nút có chiều cao cụ thể. Chỉ cần kiểm tra sự tồn tại của khóa tại tầng 0.

## 6. Mảng predecessor

Chèn và xóa cần biết nút đứng ngay trước vị trí mục tiêu ở từng tầng. Ta lưu các nút này trong mảng update:

\[
update[i]=\text{nút cuối cùng ở tầng i có key nhỏ hơn key cần tìm}.
\]

Ví dụ, chèn 10 vào danh sách:

~~~text
Tầng 2: HEAD --------> 9 ----------------> 19

Tầng 1: HEAD ---> 3 --> 9 ------> 12 ----> 19

Tầng 0: HEAD -> 1 -> 3 -> 6 -> 9 -> 12 -> 17 -> 19
~~~

Các predecessor ở những tầng đang hoạt động:

~~~text
update[2] = 9
update[1] = 9
update[0] = 9
~~~

Ở cả ba tầng, nút cuối cùng có khóa nhỏ hơn 10 là 9.

Mảng update cho phép chèn hoặc xóa bằng cách thay đổi các con trỏ ngay tại những vị trí cần thiết, không phải tìm lại từ đầu cho từng tầng.

## 7. Thuật toán search

Pseudocode:

~~~text
current = HEAD

for level từ tầng cao nhất xuống 0:
    while current.forward[level] tồn tại
          và current.forward[level].key < key:
        current = current.forward[level]

candidate = current.forward[0]

nếu candidate tồn tại và candidate.key == key:
    trả về candidate
ngược lại:
    không tìm thấy
~~~

Độ phức tạp kỳ vọng là O(log n), trường hợp xấu nhất O(n). Phần lớn thời gian nằm ở việc đi ngang qua các nút trước khi xuống tầng tiếp theo.

## 8. Chèn: tìm predecessor rồi nối nút vào các tầng

Chèn khóa k gồm hai giai đoạn:

1. Tìm update[i] cho từng tầng.
2. Chọn chiều cao ngẫu nhiên h rồi nối nút vào các tầng 0 đến h−1.

Nếu khóa đã tồn tại, ví dụ này cập nhật value của nút hiện có và không tạo nút trùng.

### 8.1. Nối con trỏ

Giả sử nút mới có chiều cao h. Với mỗi tầng i từ 0 tới h−1:

\[
new.forward[i]=update[i].forward[i]
\]

\[
update[i].forward[i]=new.
\]

Thứ tự gán rất quan trọng: trước tiên lưu nút kế tiếp cũ vào nút mới, rồi mới cho predecessor trỏ tới nút mới. Nếu ghi đè con trỏ cũ trước khi lưu, ta có thể làm mất phần còn lại của danh sách.

### 8.2. Ví dụ chèn 10

Giả sử chiều cao ngẫu nhiên của nút 10 là 2, tức xuất hiện ở tầng 0 và tầng 1.

Trước:

~~~text
Tầng 1: HEAD ---> 3 ---> 9 ------> 12 ---> 19
Tầng 0: HEAD -> 1 -> 3 -> 6 -> 9 -> 12 -> 17 -> 19
~~~

Predecessor ở cả hai tầng là 9:

~~~text
update[1] = 9
update[0] = 9
~~~

Sau khi nối:

~~~text
Tầng 1: HEAD ---> 3 ---> 9 ---> 10 ---> 12 ---> 19
Tầng 0: HEAD -> 1 -> 3 -> 6 -> 9 -> 10 -> 12 -> 17 -> 19
~~~

Các tầng cao hơn chiều cao 2 không bị thay đổi. Số phần tử tăng thêm 1.

## 9. Xóa: bỏ nút khỏi mọi tầng của nó

Để xóa khóa k:

1. Tìm predecessor update[i] ở từng tầng.
2. Kiểm tra nút kế tiếp ở tầng 0 có đúng khóa k không.
3. Nếu không có, trả kết quả thất bại.
4. Nếu có, ở mỗi tầng mà nút xuất hiện, nối predecessor tới nút sau nút bị xóa.
5. Giảm chiều cao hoạt động nếu các tầng cao nhất trở nên rỗng.
6. Giảm bộ đếm size.

Với nút x ở tầng i:

\[
update[i].forward[i]=x.forward[i].
\]

### 9.1. Ví dụ xóa 9

Giả sử nút 9 xuất hiện ở tầng 0, 1 và 2:

~~~text
Trước:
Tầng 2: HEAD --------> 9 ----------------> 19
Tầng 1: HEAD ---> 3 --> 9 ------> 12 ----> 19
Tầng 0: HEAD -> 1 -> 3 -> 6 -> 9 -> 12 -> 17 -> 19

Sau:
Tầng 2: HEAD ----------------------------> 19
Tầng 1: HEAD ---> 3 --------> 12 -------> 19
Tầng 0: HEAD -> 1 -> 3 -> 6 -> 12 -> 17 -> 19
~~~

Không chỉ xóa 9 ở tầng 0. Nếu quên xóa ở tầng cao, các tầng sẽ tiếp tục tham chiếu tới một nút không còn thuộc danh sách cơ sở.

### 9.2. Hạ chiều cao hoạt động

Nếu tầng cao nhất không còn nút nào ngoài HEAD, ta giảm self.level. Có thể lặp khi nhiều tầng trên cùng cùng rỗng.

Không cần xóa hoặc thu nhỏ mảng forward của HEAD; chỉ cần giảm số tầng đang hoạt động. Khi chèn nút cao hơn mức hiện tại, các tầng mới sẽ được kích hoạt lại.

## 10. Chính sách khóa trùng

Skip list có thể được thiết kế như một ordered set hoặc ordered map. Cần chọn rõ chính sách khi insert một khóa đã tồn tại.

Trong cài đặt ở bài này:

- Mỗi khóa chỉ có tối đa một nút.
- Chèn khóa đã có sẽ cập nhật value.
- insert trả True nếu tạo nút mới, False nếu chỉ cập nhật nút cũ.
- delete xóa khóa duy nhất đó.

Nếu ứng dụng cần lưu nhiều bản ghi cùng khóa, có thể:

- Lưu danh sách value trong một nút khóa.
- Hoặc dùng khóa kết hợp (key, unique_id) để mỗi bản ghi có vị trí riêng.

Không nên để các thao tác dùng < ở một nơi và chính sách duplicate khác nhau ở nơi khác; cần định nghĩa một quy tắc thứ tự nhất quán.

## 11. Cài đặt SkipNode và SkipList bằng Python

Mỗi nút lưu:

- key: khóa dùng để sắp xếp.
- value: dữ liệu đi kèm khóa.
- forward: mảng con trỏ tới nút tiếp theo ở từng tầng mà nút tham gia.

HEAD có mảng forward dài max_level. Các nút dữ liệu chỉ cấp phát số con trỏ đúng bằng chiều cao ngẫu nhiên của chúng.

~~~python
import random


class SkipNode:
    def __init__(self, key, value, height):
        self.key = key
        self.value = value
        self.forward = [None] * height


class SkipList:
    def __init__(self, max_level=16, probability=0.5, seed=None):
        if type(max_level) is not int or max_level < 1:
            raise ValueError("max_level phải là số nguyên dương")
        if not 0 < probability < 1:
            raise ValueError("probability phải nằm giữa 0 và 1")

        self.max_level = max_level
        self.probability = probability
        self.level = 1
        self.head = SkipNode(None, None, max_level)
        self.size = 0
        self._rng = random.Random(seed)

    def _random_level(self):
        height = 1
        while (
            height < self.max_level
            and self._rng.random() < self.probability
        ):
            height += 1
        return height

    def _find_predecessors(self, key):
        update = [self.head] * self.max_level
        current = self.head

        for level in range(self.level - 1, -1, -1):
            while (
                current.forward[level] is not None
                and current.forward[level].key < key
            ):
                current = current.forward[level]
            update[level] = current

        return update, current.forward[0]

    def search(self, key):
        _update, candidate = self._find_predecessors(key)
        if candidate is not None and candidate.key == key:
            return True, candidate.value
        return False, None

    def insert(self, key, value):
        update, candidate = self._find_predecessors(key)

        # Chính sách duplicate: cập nhật value, không tạo nút mới.
        if candidate is not None and candidate.key == key:
            candidate.value = value
            return False

        height = self._random_level()
        if height > self.level:
            for level in range(self.level, height):
                update[level] = self.head
            self.level = height

        new_node = SkipNode(key, value, height)
        for level in range(height):
            new_node.forward[level] = update[level].forward[level]
            update[level].forward[level] = new_node

        self.size += 1
        return True

    def delete(self, key):
        update, candidate = self._find_predecessors(key)
        if candidate is None or candidate.key != key:
            return False

        for level in range(self.level):
            if update[level].forward[level] is candidate:
                update[level].forward[level] = candidate.forward[level]

        while (
            self.level > 1
            and self.head.forward[self.level - 1] is None
        ):
            self.level -= 1

        self.size -= 1
        return True

    def items(self):
        current = self.head.forward[0]
        while current is not None:
            yield current.key, current.value
            current = current.forward[0]

    def __len__(self):
        return self.size
~~~

### 11.1. Vì sao search trả về một cặp?

Hàm search trả về (found, value). Nhờ vậy, value có thể là None mà vẫn phân biệt được:

- (True, None): khóa tồn tại và value thực sự là None.
- (False, None): không tìm thấy khóa.

### 11.2. Vì sao update có max_level phần tử?

Ta cấp phát mảng update đủ số tầng tối đa. Những tầng chưa hoạt động được khởi tạo trỏ tới HEAD; khi nút mới có chiều cao vượt self.level, HEAD trở thành predecessor ở các tầng vừa được mở.

### 11.3. Vì sao chỉ cần tìm predecessor một lần?

Một lần đi từ tầng cao xuống tầng thấp có thể ghi lại predecessor ở tất cả tầng. Cả insert và delete đều tái sử dụng cùng mảng update, tránh chạy một lượt search riêng cho từng tầng.

## 12. Ví dụ sử dụng và kiểm tra kết quả

~~~python
skip = SkipList(max_level=12, probability=0.5, seed=7)

assert skip.insert(10, "ten") is True
assert skip.insert(20, "twenty") is True
assert skip.insert(30, "thirty") is True
assert len(skip) == 3

assert skip.search(20) == (True, "twenty")
assert skip.search(25) == (False, None)

# Chèn khóa trùng cập nhật value, không tăng size.
assert skip.insert(20, "hai-muoi") is False
assert skip.search(20) == (True, "hai-muoi")
assert len(skip) == 3

assert skip.delete(10) is True
assert skip.search(10) == (False, None)
assert skip.delete(99) is False
assert len(skip) == 2

assert list(skip.items()) == [
    (20, "hai-muoi"),
    (30, "thirty"),
]
~~~

Seed làm chuỗi số ngẫu nhiên có thể lặp lại trong cùng môi trường triển khai, hữu ích cho debug và kiểm thử. Không nên dựa vào một chiều cao cụ thể trong test; hãy kiểm tra kết quả logic và bất biến của cấu trúc.

## 13. Mô phỏng tìm kiếm, chèn và xóa

Giả sử tầng 0 có các khóa:

\[
2,\ 5,\ 8,\ 12,\ 16,\ 21,\ 27.
\]

Một lần sinh chiều cao tạo ra:

~~~text
Tầng 2: HEAD ----------------> 12 ----------> 27
Tầng 1: HEAD ----> 5 --------> 12 ---> 21 --> 27
Tầng 0: HEAD -> 2 -> 5 -> 8 -> 12 -> 16 -> 21 -> 27
~~~

### 13.1. Search(16)

- Tầng 2: đi tới 12; 27 lớn hơn 16 nên xuống.
- Tầng 1: 21 lớn hơn 16 nên xuống.
- Tầng 0: 16 là nút kế tiếp sau 12, tìm thấy.

### 13.2. Insert(18)

Giả sử random level chọn chiều cao 2:

- Tầng 1: predecessor là 12.
- Tầng 0: predecessor là 16.
- Nối 18 sau predecessor ở cả hai tầng.

~~~text
Tầng 1: HEAD ----> 5 --------> 12 ---> 21 --> 27
Tầng 0: HEAD -> 2 -> 5 -> 8 -> 12 -> 16 -> 18 -> 21 -> 27
~~~

### 13.3. Delete(12)

Nút 12 xuất hiện ở cả ba tầng. Tìm predecessor của 12 rồi nối từng predecessor qua nút kế tiếp của 12:

~~~text
Trước:
Tầng 2: HEAD ----------------> 12 ----------> 27
Tầng 1: HEAD ----> 5 --------> 12 ---> 21 --> 27
Tầng 0: HEAD -> 2 -> 5 -> 8 -> 12 -> 16 -> 18 -> 21 -> 27

Sau:
Tầng 2: HEAD -------------------------------> 27
Tầng 1: HEAD ----> 5 ----------------> 21 --> 27
Tầng 0: HEAD -> 2 -> 5 -> 8 -> 16 -> 18 -> 21 -> 27
~~~

Các nút còn lại vẫn tăng dần và các tầng cao vẫn là tập con của tầng thấp.

## 14. Vì sao các thao tác đúng?

### 14.1. Search không bỏ sót khóa

Khi đang ở một tầng, thuật toán chỉ đi sang phải nếu khóa kế tiếp nhỏ hơn k. Nếu khóa kế tiếp lớn hơn hoặc bằng k, mọi nút nằm sau nó ở tầng đó cũng không thể là predecessor nhỏ hơn k do thứ tự tăng dần.

Đi xuống tầng thấp hơn tại vị trí hiện tại cho phép tiếp tục tìm trong khoảng chưa được tầng cao đại diện. Cuối cùng tầng 0 chứa mọi nút, nên kiểm tra candidate tại tầng 0 xác định chính xác có khóa k hay không.

### 14.2. Insert giữ thứ tự

Mảng update lưu predecessor cuối cùng có khóa nhỏ hơn khóa mới tại mỗi tầng. Vì candidate kế tiếp không nhỏ hơn khóa mới, nối nút mới giữa predecessor và candidate giữ thứ tự tăng dần.

Chỉ thêm nút ở các tầng 0 đến height−1. Do đó, nút mới xuất hiện ở tầng thấp thì cũng xuất hiện ở mọi tầng cao hơn mà nó tham gia, giữ bất biến tập con giữa các tầng.

### 14.3. Delete giữ thứ tự và cấu trúc tầng

Trước khi xóa, update[i] là predecessor của nút ở tầng i nếu nút có mặt tại tầng đó. Gán predecessor.forward[i] bằng nút kế tiếp của nút bị xóa sẽ nối hai phần danh sách còn lại mà không đảo thứ tự.

Chỉ cập nhật các tầng có con trỏ trỏ đúng tới candidate. Sau đó hạ self.level khi các tầng trên cùng rỗng. Tầng 0 vẫn giữ toàn bộ các nút còn lại.

## 15. Độ phức tạp kỳ vọng

Gọi n là số khóa đang lưu và p là xác suất một nút được nâng thêm một tầng.

Với lựa chọn chiều cao độc lập, p là hằng số và max_level đủ lớn so với quy mô dữ liệu:

| Thao tác | Chi phí kỳ vọng | Trường hợp xấu nhất |
| --- | --- | --- |
| Search | O(log n) | O(n) |
| Insert | O(log n) | O(n) |
| Delete | O(log n) | O(n) |
| Duyệt toàn bộ khóa | O(n) | O(n) |
| Lấy size | O(1) | O(1) |

### 15.1. Trực giác về số tầng

Xác suất một nút xuất hiện ở tầng k là p^(k−1). Vì vậy số nút kỳ vọng có mặt ở tầng k xấp xỉ:

\[
np^{k-1}.
\]

Khi k tăng tới khoảng log cơ số 1/p của n, số nút kỳ vọng ở tầng đó giảm về cỡ 1. Vì thế số tầng hữu ích có bậc O(log n).

Trên một đường tìm kiếm, mỗi tầng có kỳ vọng số bước ngang bị chặn bởi một hằng số phụ thuộc p. Có O(log n) tầng, nên tổng số bước kỳ vọng O(log n).

### 15.2. Trường hợp xấu nhất

Nếu các lần tung ngẫu nhiên đều thất bại ngay, mọi nút chỉ có mặt ở tầng 0. Skip list khi đó suy biến thành danh sách liên kết có thứ tự:

\[
T_{search}=T_{insert}=T_{delete}=O(n).
\]

Do đó, O(log n) là kỳ vọng theo ngẫu nhiên, không phải cam kết worst-case cho từng cấu hình cụ thể.

## 16. Bộ nhớ và lựa chọn xác suất p

Với chiều cao không giới hạn, số con trỏ kỳ vọng trên một nút:

\[
E[H]=\frac{1}{1-p}.
\]

Vì vậy tổng số con trỏ của n nút có kỳ vọng O(n). HEAD có thêm max_level con trỏ, nên tổng bộ nhớ vẫn O(n + max_level).

| p | Số con trỏ kỳ vọng mỗi nút | Ảnh hưởng trực giác |
| --- | --- | --- |
| 1/4 | 4/3 | Ít con trỏ hơn, tầng thưa nhanh |
| 1/2 | 2 | Lựa chọn phổ biến, cân bằng đơn giản |
| 3/4 | 4 | Nhiều con trỏ hơn, tầng cao dày hơn |

Giá trị p nhỏ làm số con trỏ trung bình giảm, nhưng khoảng cách giữa các nút ở tầng cao lớn hơn. Giá trị p lớn làm tầng cao dày hơn và tăng bộ nhớ. Hiệu năng thực tế còn phụ thuộc chi phí cache, cấp phát và workload.

### 16.1. Chọn max_level

max_level là giới hạn cứng chiều cao. Nếu n vượt xa quy mô mà giới hạn này dự kiến phục vụ, nhiều nút có thể chạm trần và tầng cao nhất không còn đủ thưa. Khi đó số bước tìm kiếm có thể tăng.

Với p = 1/2, có thể chọn max_level lớn hơn một chút so với log2(n_max) dự kiến. Ví dụ, nếu dự kiến tối đa khoảng một triệu khóa, 24 tầng là một điểm khởi đầu hợp lý vì 2^20 xấp xỉ một triệu; cần chừa biên và đo theo workload thực tế.

Đừng nhầm max_level với số tầng hiện đang hoạt động. self.level có thể giảm sau delete và tăng lại khi chèn nút cao hơn.

## 17. Tái lập ngẫu nhiên và tính ổn định

Skip list dùng bộ sinh số ngẫu nhiên để chọn chiều cao. Có thể truyền seed để các lần chạy kiểm thử tạo ra chuỗi lựa chọn có thể tái lập trong cùng cách triển khai:

~~~python
first = SkipList(seed=123)
second = SkipList(seed=123)
~~~

Seed không phải một phần của thứ tự khóa và không ảnh hưởng kết quả search. Nó chỉ ảnh hưởng hình dạng các tầng.

Trong hệ thống thật:

- Không cần lưu seed để đọc được các khóa; tầng 0 đã chứa toàn bộ dữ liệu.
- Nếu cần snapshot chính xác hình dạng skip list, phải serialize chiều cao và liên kết theo schema riêng.
- Không dùng random thông thường để tạo token bảo mật hoặc bí mật mật mã.
- Không giả định cấu trúc có cùng hình dạng giữa các phiên bản runtime khác nhau chỉ vì dùng cùng seed.

## 18. Skip list và cây tìm kiếm cân bằng

| Tiêu chí | Skip list | Cây tìm kiếm cân bằng |
| --- | --- | --- |
| Search | O(log n) kỳ vọng | O(log n) worst-case |
| Insert/Delete | O(log n) kỳ vọng | O(log n) worst-case |
| Cơ chế cân bằng | Chiều cao ngẫu nhiên | Quy tắc cân bằng và quay cây |
| Cấu trúc | Danh sách liên kết nhiều tầng | Các nút cha/con |
| Bộ nhớ phụ | Nhiều con trỏ forward | Con trỏ con/cha và metadata cân bằng |
| Cài đặt | Dễ diễn đạt bằng predecessor và splice | Cần xử lý các trường hợp quay/cân bằng |
| Tính chất worst-case | O(n) | O(log n) với cây cân bằng đúng |

Skip list phù hợp khi muốn cấu trúc có thứ tự với thuật toán cập nhật tương đối trực tiếp và chấp nhận bảo đảm kỳ vọng. Nếu cần cận worst-case chặt chẽ, cây cân bằng là lựa chọn phù hợp hơn.

## 19. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ lưu một con trỏ cho mọi nút | Không tạo được tầng cao | Mỗi nút có forward theo chiều cao |
| Tầng cao chứa nút không có ở tầng thấp | Phá bất biến tập con | Nút cao h phải xuất hiện ở mọi tầng 0..h−1 |
| Tìm kiếm chỉ ở tầng cao | Có thể bỏ lỡ khóa nằm giữa hai nút tầng cao | Luôn kết thúc bằng kiểm tra tầng 0 |
| Chèn nhưng không lưu predecessor từng tầng | Không biết nối con trỏ ở đâu | Dùng mảng update |
| Nối predecessor trước khi lưu next cũ | Mất phần còn lại của danh sách | Gán new.forward trước rồi predecessor.forward |
| Chỉ chèn ở tầng 0 | Nút mới không xuất hiện ở tầng được chọn | Chèn ở mọi tầng dưới chiều cao nút |
| Xóa nút chỉ ở tầng 0 | Tầng cao còn tham chiếu tới nút đã xóa | Unlink ở mọi tầng mà candidate xuất hiện |
| Không hạ self.level sau delete | Duyệt thừa các tầng rỗng | Giảm level khi HEAD không còn forward ở tầng cao nhất |
| Không cập nhật size | len(skiplist) sai | Tăng/giảm size đúng một lần mỗi insert/delete thành công |
| Xử lý duplicate không nhất quán | Có thể có nhiều nút cùng khóa ngoài dự kiến | Quy định update, reject hoặc multimap |
| Thay đổi khóa sau insert | Danh sách không còn tăng dần | Delete rồi insert lại |
| Chọn max_level quá thấp | Tầng cao bị bão hòa khi n lớn | Ước lượng n_max và chừa biên |
| Xem O(log n) là worst-case | Đánh giá sai bảo đảm hiệu năng | Ghi rõ expected O(log n), worst-case O(n) |

## 20. Bộ kiểm tra bất biến

Một hàm kiểm tra có thể duyệt tầng 0 và xác nhận các tầng cao là danh sách con theo đúng thứ tự. Đoạn mã sau dùng cho debug trên dữ liệu nhỏ:

~~~python
def validate_skip_list(skip):
    if len(skip.head.forward) != skip.max_level:
        raise AssertionError("HEAD không có đủ max_level con trỏ")
    if not 1 <= skip.level <= skip.max_level:
        raise AssertionError("level hoạt động không hợp lệ")

    level_zero = []
    level_zero_ids = set()
    current = skip.head.forward[0]
    previous_key = None
    has_previous = False

    while current is not None:
        if len(current.forward) < 1:
            raise AssertionError("nút không có tầng 0")
        if len(current.forward) > skip.max_level:
            raise AssertionError("nút vượt max_level")
        if id(current) in level_zero_ids:
            raise AssertionError("phát hiện chu trình ở tầng 0")
        if has_previous and not previous_key < current.key:
            raise AssertionError("tầng 0 không tăng nghiêm ngặt")
        level_zero_ids.add(id(current))
        level_zero.append(current)
        previous_key = current.key
        has_previous = True
        current = current.forward[0]

    if len(level_zero) != skip.size:
        raise AssertionError("size không khớp tầng 0")

    level_node_ids = []
    for level in range(skip.level):
        current = skip.head.forward[level]
        previous_key = None
        has_previous = False
        seen = set()

        while current is not None:
            if level >= len(current.forward):
                raise AssertionError("nút thiếu con trỏ ở tầng đang duyệt")
            if id(current) not in level_zero_ids:
                raise AssertionError("tầng cao chứa nút không có ở tầng 0")
            if id(current) in seen:
                raise AssertionError("phát hiện chu trình forward")
            if has_previous and not previous_key < current.key:
                raise AssertionError("tầng không tăng nghiêm ngặt")
            seen.add(id(current))
            previous_key = current.key
            has_previous = True
            current = current.forward[level]

        level_node_ids.append(seen)

    for level in range(1, skip.level):
        if not level_node_ids[level].issubset(level_node_ids[level - 1]):
            raise AssertionError("tầng cao không phải tập con tầng thấp")

    if skip.level > 1 and skip.head.forward[skip.level - 1] is None:
        raise AssertionError("tầng cao nhất đang hoạt động bị rỗng")
    for level in range(skip.level, skip.max_level):
        if skip.head.forward[level] is not None:
            raise AssertionError("tầng ngoài level hoạt động vẫn có nút")
    return True
~~~

Hàm trên kiểm tra các tầng đang hoạt động. Trong code production, không cần chạy validator sau mọi thao tác vì nó tốn O(n) hoặc hơn; hãy dùng trong test và debug.

## 21. Mini project: chỉ mục giá sản phẩm có thứ tự

**Bối cảnh:** Một cửa hàng cần lưu các sản phẩm theo mã số và hỗ trợ tìm nhanh, thêm mới, cập nhật giá, xóa sản phẩm. Các truy vấn thường tìm một mã cụ thể hoặc duyệt sản phẩm theo mã tăng dần.

### 21.1. Yêu cầu

- Dùng key là product_id có thể so sánh.
- Dùng value lưu tên và giá sản phẩm.
- Search trả về trạng thái tìm thấy và value.
- Insert khóa mới hoặc cập nhật value nếu khóa đã có.
- Delete trả True/False.
- Duyệt items theo thứ tự key tăng dần.
- Theo dõi size chính xác.

### 21.2. Bất biến

- Mỗi product_id có tối đa một nút.
- Tầng 0 chứa toàn bộ product_id theo thứ tự tăng.
- Tầng cao chỉ chứa tập con của tầng thấp.
- Search không làm thay đổi tập khóa.
- Insert khóa mới tăng size đúng 1; update khóa cũ giữ nguyên size.
- Delete thành công giảm size đúng 1; delete khóa thiếu không đổi size.

### 21.3. Dữ liệu thử

~~~python
products = SkipList(seed=42)
products.insert(105, {"name": "Keyboard", "price": 750000})
products.insert(101, {"name": "Mouse", "price": 250000})
products.insert(120, {"name": "Monitor", "price": 3200000})

assert products.search(101)[0] is True
assert [key for key, _value in products.items()] == [101, 105, 120]

products.insert(105, {"name": "Keyboard", "price": 700000})
assert len(products) == 3
assert products.search(105)[1]["price"] == 700000

assert products.delete(101) is True
assert products.delete(999) is False
assert [key for key, _value in products.items()] == [105, 120]
assert validate_skip_list(products)
~~~

### 21.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi mọi thao tác giữ thứ tự tầng 0, không tạo khóa trùng, các tầng cao là tập con của tầng thấp, size chính xác và chi phí thao tác được phân tích theo kỳ vọng.

## 22. Bài tập tự luyện và gợi ý

### Bài 1 — Tầng cơ sở

Tầng nào chứa tất cả các khóa trong skip list?

**Gợi ý:** Tầng 0.

### Bài 2 — Chiều cao nút

Một nút có chiều cao 3 xuất hiện ở những tầng nào?

**Gợi ý:** Tầng 0, 1 và 2.

### Bài 3 — Bất biến thứ tự

Vì sao mọi tầng phải giữ thứ tự khóa tăng dần?

**Gợi ý:** Search dựa vào việc đi ngang khi khóa kế tiếp nhỏ hơn khóa mục tiêu; nếu thứ tự sai, thuật toán có thể bỏ qua khóa cần tìm.

### Bài 4 — Xác suất

Với p = 1/2, xác suất một nút có chiều cao ít nhất 4 là bao nhiêu?

**Gợi ý:** p^3 = 1/8.

### Bài 5 — Chiều cao kỳ vọng

Với p = 1/4 và không giới hạn tầng, số con trỏ kỳ vọng mỗi nút là bao nhiêu?

**Gợi ý:** 1/(1−p) = 4/3.

### Bài 6 — Search

Nếu ở một tầng, nút kế tiếp có khóa lớn hơn k, thuật toán làm gì?

**Gợi ý:** Đi xuống tầng thấp hơn tại nút hiện tại.

### Bài 7 — Predecessor

Mảng update[i] lưu nút nào?

**Gợi ý:** Nút cuối cùng ở tầng i có khóa nhỏ hơn khóa đang tìm/chèn/xóa.

### Bài 8 — Insert

Nút mới có chiều cao 2 cần được nối ở những tầng nào?

**Gợi ý:** Tầng 0 và tầng 1.

### Bài 9 — Thứ tự nối

Vì sao phải gán new.forward[i] trước khi update[i].forward[i]?

**Gợi ý:** Để giữ lại nút kế tiếp cũ, tránh làm mất phần còn lại của danh sách.

### Bài 10 — Delete

Một nút có chiều cao 4 cần bị xóa khỏi bao nhiêu tầng?

**Gợi ý:** Bốn tầng: 0, 1, 2, 3.

### Bài 11 — Tầng rỗng

Khi tầng cao nhất không còn nút dữ liệu, cần cập nhật gì?

**Gợi ý:** Giảm level hoạt động; HEAD vẫn giữ mảng forward tối đa.

### Bài 12 — Duplicate

Trong cài đặt bài này, insert khóa đã tồn tại làm gì?

**Gợi ý:** Cập nhật value, trả False và không tăng size.

### Bài 13 — Expected complexity

Search, insert và delete có chi phí kỳ vọng nào khi p cố định và max_level phù hợp?

**Gợi ý:** O(log n).

### Bài 14 — Worst-case

Nếu mọi nút chỉ có tầng 0, search có chi phí bao nhiêu?

**Gợi ý:** O(n), vì cấu trúc trở thành danh sách liên kết.

### Bài 15 — Bộ nhớ

Với p = 1/2, mỗi nút có trung bình bao nhiêu con trỏ tầng khi bỏ qua giới hạn max_level?

**Gợi ý:** 1/(1−1/2) = 2.

### Bài 16 — max_level

Điều gì có thể xảy ra nếu max_level quá nhỏ so với số khóa?

**Gợi ý:** Nhiều nút chạm trần chiều cao, tầng cao nhất dày lên và hiệu năng tìm kiếm có thể giảm.

### Bài 17 — Key mutation

Vì sao không nên thay đổi key trực tiếp sau khi insert?

**Gợi ý:** Nút có thể nằm sai vị trí thứ tự ở nhiều tầng; delete rồi insert lại.

### Bài 18 — Seed

Seed ảnh hưởng điều gì và không ảnh hưởng điều gì?

**Gợi ý:** Ảnh hưởng chiều cao/hình dạng tầng; không thay đổi tập khóa hay kết quả logic search.

### Bài 19 — Cây cân bằng

Khác biệt bảo đảm thời gian quan trọng nhất giữa skip list và cây cân bằng là gì?

**Gợi ý:** Skip list O(log n) kỳ vọng, worst-case O(n); cây cân bằng đúng quy tắc có O(log n) worst-case.

### Bài 20 — Bất biến sau cập nhật

Sau insert hoặc delete, cần kiểm tra những tính chất nào?

**Gợi ý:** Tầng 0 tăng dần, tầng cao là tập con, mỗi nút có đủ forward pointers, size đúng và level cao nhất không rỗng.

## 23. Checklist và tổng kết

Trước khi hoàn thiện skip list, hãy kiểm:

1. **Thứ tự:** mọi tầng có tăng dần theo cùng comparator?
2. **Tầng 0:** chứa tất cả khóa đúng một lần?
3. **Chiều cao:** nút cao h có forward từ 0 tới h−1?
4. **HEAD:** có đủ max_level con trỏ?
5. **Random level:** luôn trả chiều cao ít nhất 1 và không vượt max_level?
6. **Search:** đi ngang rồi đi xuống, cuối cùng kiểm tra tầng 0?
7. **Predecessor:** update có ghi đúng predecessor ở từng tầng?
8. **Insert:** có nối ở mọi tầng nút mới tham gia?
9. **Delete:** có unlink ở mọi tầng mà nút xuất hiện?
10. **Level:** có hạ tầng hoạt động khi tầng trên cùng rỗng?
11. **Duplicate:** chính sách cập nhật/từ chối/lưu nhiều value có rõ?
12. **Size:** chỉ tăng/giảm khi số khóa thực sự thay đổi?
13. **Key:** có tránh thay đổi khóa sau khi chèn?
14. **Complexity:** có phân biệt expected O(log n) và worst-case O(n)?
15. **Capacity:** max_level có phù hợp quy mô n dự kiến?
16. **Test:** có thử khóa đầu, cuối, trùng, không tồn tại và xóa nút nhiều tầng?

### Những điểm cần nhớ

- Skip list là danh sách liên kết nhiều tầng; tầng 0 chứa mọi khóa.
- Chiều cao nút được chọn ngẫu nhiên, các tầng cao thưa dần.
- Search đi ngang ở tầng hiện tại rồi đi xuống khi bước tiếp theo không còn nhỏ hơn khóa.
- Insert và delete tìm predecessor ở từng tầng bằng mảng update.
- Insert nối nút ở các tầng 0 đến height−1; delete tháo nút khỏi tất cả tầng nó tham gia.
- Với p cố định và max_level đủ lớn, search/insert/delete có chi phí O(log n) kỳ vọng.
- Trường hợp xấu nhất vẫn là O(n); bộ nhớ kỳ vọng O(n).
- Chính sách khóa trùng, thứ tự khóa và max_level phải được xác định rõ.

**Kết luận:** Skip list mở rộng danh sách liên kết có thứ tự bằng các tầng liên kết thưa, trong đó chiều cao mỗi nút được chọn ngẫu nhiên. Tìm kiếm tận dụng tầng cao để bỏ qua nhiều phần tử; chèn và xóa dùng mảng predecessor để cập nhật các con trỏ tại đúng vị trí. Cấu trúc đạt O(log n) kỳ vọng cho ba thao tác chính và giữ cách cài đặt tương đối trực tiếp, nhưng vẫn có trường hợp xấu nhất O(n). Hãy giữ bất biến thứ tự giữa các tầng, xử lý nút ở mọi tầng mà nó tham gia và ghi rõ chính sách khóa trùng để skip list hoạt động đúng.

