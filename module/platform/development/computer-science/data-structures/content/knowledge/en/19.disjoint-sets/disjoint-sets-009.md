# Duy trì kích thước và thông tin tổng hợp của mỗi nhóm

Disjoint Set Union (DSU), còn gọi là Union-Find, duy trì một phân hoạch các phần tử thành những nhóm rời nhau. Hai thao tác nền tảng là tìm đại diện của nhóm chứa một phần tử và hợp nhất hai nhóm. Trong nhiều bài toán, chỉ biết hai phần tử có cùng nhóm hay không là chưa đủ: ta còn cần biết **nhóm có bao nhiêu phần tử, tổng giá trị, giá trị nhỏ nhất/lớn nhất hoặc một thống kê khác**.

DSU có thể duy trì các thông tin đó với chi phí rất thấp nếu ta chọn đúng metadata và cập nhật nó tại đúng thời điểm. Quy tắc quan trọng nhất là: **metadata của một nhóm được lưu tại root đại diện của nhóm**. Khi hai nhóm khác nhau được hợp nhất, ta kết hợp metadata của hai root; khi hai phần tử vốn đã cùng nhóm, không có gì để kết hợp. Nén đường đi trong find chỉ thay đổi hình dạng cây cha, không thay đổi thành viên của nhóm nên không cần tính lại aggregate.

Bài thuộc chương **Tập hợp rời nhau** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này tập trung vào cách duy trì kích thước và aggregate của mỗi component trong DSU, cách kết hợp metadata khi union, xử lý trường hợp hai phần tử đã cùng nhóm, và kiểm tra tính nhất quán sau chuỗi thao tác.

## 1. DSU biểu diễn các nhóm rời nhau như thế nào?

Giả sử có n phần tử được đánh số từ 0 đến n-1. Ban đầu mỗi phần tử là một nhóm riêng. DSU biểu diễn mỗi nhóm bằng một cây có gốc:

- Mỗi phần tử có một con trỏ cha parent.
- Root là phần tử có parent[root] = root.
- Mọi phần tử trong cùng nhóm đi theo các con trỏ cha cuối cùng tới cùng một root.
- Hai phần tử thuộc cùng nhóm khi và chỉ khi find của chúng trả về cùng root.

Ví dụ:

~~~text
Nhóm A:                 Nhóm B:

      0                       4
     / \                     /
    1   2                   5
       /
      3

Các phần tử A có cùng root 0.
Các phần tử B có cùng root 4.
~~~

Cây DSU không phải cây tìm kiếm. Không có thứ tự khóa giữa các phần tử và hình dạng cây chỉ phục vụ tìm đại diện nhanh.

### 1.1. Hai thao tác nền tảng

- **find(x):** trả về root đại diện của nhóm chứa x.
- **union(a, b):** nếu a và b thuộc hai nhóm khác nhau, hợp nhất hai nhóm; nếu đã cùng nhóm thì không thay đổi phân hoạch.

Với union by size và path compression, một chuỗi m thao tác trên n phần tử có chi phí amortized gần tuyến tính, thường được viết O(m α(n)), trong đó α là hàm Ackermann nghịch đảo tăng cực chậm.

## 2. Kích thước component là metadata cơ bản nhất

Để biết nhóm chứa x có bao nhiêu phần tử, ta lưu mảng size. Ý nghĩa của size[root] là **số phần tử trong component mà root đại diện**.

Ban đầu:

~~~text
parent = [0, 1, 2, 3, 4]
size   = [1, 1, 1, 1, 1]
~~~

Mỗi phần tử là root của nhóm một phần tử, nên size của từng root bằng 1.

Sau union(0, 1):

~~~text
parent = [0, 0, 2, 3, 4]
size   = [2, 1, 1, 1, 1]
~~~

Root 0 đại diện cho nhóm {0, 1}, vì vậy size[0] = 2. Giá trị size[1] không còn là metadata có hiệu lực của một root; nút 1 không còn là đại diện.

Sau union(2, 3), rồi union(0, 2):

~~~text
parent = [0, 0, 0, 2, 4]
size   = [4, 1, 1, 1, 1]
~~~

Nhóm root 0 có bốn phần tử {0, 1, 2, 3}. Giá trị size ở các vị trí 1, 2, 3 có thể còn sót lại từ trước, nhưng **chỉ đọc size[find(x)]**.

### 2.1. Bất biến size

Với mọi root r:

\[
size[r] = |\{x \mid find(x)=r\}|.
\]

Nói cách khác, size tại root phải bằng số phần tử thật sự thuộc component đó.

Với nút không phải root, giá trị size[node] không được dùng để trả lời truy vấn component size. Nó có thể là giá trị cũ; implementation có thể xóa hoặc giữ lại để debug, nhưng các thuật toán phải chỉ truy cập metadata qua root.

## 3. Union by size duy trì kích thước như thế nào?

Khi hợp nhất hai nhóm, trước hết phải tìm root của cả hai phần tử. Gọi hai root là ra và rb.

- Nếu ra == rb, hai phần tử đã cùng nhóm: không đổi parent, size hay aggregate.
- Nếu khác nhau, chọn root của nhóm lớn hơn làm root mới.
- Gắn root của nhóm nhỏ hơn làm con của root lớn hơn.
- Cộng kích thước hai nhóm tại root mới.

Pseudocode:

~~~text
union(a, b):
    ra = find(a)
    rb = find(b)

    nếu ra == rb:
        return false

    nếu size[ra] < size[rb]:
        đổi ra và rb

    parent[rb] = ra
    size[ra] = size[ra] + size[rb]

    return true
~~~

Nếu hai nhóm bằng kích thước, có thể chọn một trong hai root làm root mới theo quy tắc nhất quán. Kết quả phân hoạch giống nhau dù root cụ thể có thể khác.

### 3.1. Vì sao gắn cây nhỏ dưới cây lớn?

Union by size giới hạn chiều cao cây DSU trước khi path compression. Mỗi lần một phần tử tăng độ sâu, nó phải thuộc cây nhỏ hơn được gắn vào cây lớn hơn hoặc cây có kích thước ít nhất bằng nó. Do đó kích thước component chứa phần tử đó ít nhất tăng gấp đôi.

Một phần tử không thể tăng độ sâu quá O(log n) lần vì component không thể vượt quá n phần tử. Vì vậy chiều cao trước nén đường đi là O(log n).

Path compression tiếp tục làm các đường find sau ngắn hơn. Kết hợp hai kỹ thuật cho amortized O(α(n)) mỗi thao tác.

## 4. Duy trì nhiều aggregate cùng lúc

Ngoài size, mỗi component có thể mang nhiều thông tin tổng hợp. Ví dụ mỗi phần tử i có một trọng số value[i]. Ta có thể duy trì:

- sum[root]: tổng trọng số của mọi phần tử trong nhóm.
- min_value[root]: trọng số nhỏ nhất.
- max_value[root]: trọng số lớn nhất.
- size[root]: số phần tử.

Ban đầu mỗi component chỉ có một phần tử:

~~~text
value = [7, 2, 9, 4]

size      = [1, 1, 1, 1]
sum       = [7, 2, 9, 4]
min_value = [7, 2, 9, 4]
max_value = [7, 2, 9, 4]
~~~

Nếu hợp nhất nhóm {0,1} với nhóm {2,3}, metadata root mới được tính bằng cách kết hợp metadata hai root:

- size = 2 + 2 = 4.
- sum = 9 + 13 = 22.
- min = min(2, 4) = 2.
- max = max(7, 9) = 9.

Kết quả:

~~~text
Component: {0, 1, 2, 3}

size      = 4
sum       = 22
min_value = 2
max_value = 9
~~~

Các phép kết hợp này đều O(1), nên duy trì thêm một số lượng cố định aggregate không làm thay đổi bậc độ phức tạp của union.

## 5. Quy tắc kết hợp metadata tại root

Mỗi loại aggregate có một hàm kết hợp riêng.

| Metadata | Giá trị ban đầu của phần tử x | Kết hợp hai nhóm A, B |
| --- | --- | --- |
| size | 1 | sizeA + sizeB |
| sum | value[x] | sumA + sumB |
| minimum | value[x] | min(minA, minB) |
| maximum | value[x] | max(maxA, maxB) |
| xor | value[x] | xorA XOR xorB |
| gcd | value[x] | gcd(gcdA, gcdB) |
| count theo loại | 1 nếu x thuộc loại cần đếm, ngược lại 0 | countA + countB |

Các hàm cộng, min, max, xor và gcd có tính kết hợp; nhiều aggregate còn có tính giao hoán. Vì DSU có thể chọn root mới dựa trên size, aggregate thông thường nên không phụ thuộc vào việc root nào thắng.

### 5.1. Dùng tổng và số lượng để tính trung bình

Không nên chỉ lưu average rồi lấy trung bình của hai average khi merge. Ví dụ nhóm A có 2 phần tử, trung bình 10; nhóm B có 8 phần tử, trung bình 20. Trung bình của toàn nhóm không phải (10+20)/2 = 15.

Hãy lưu cặp (sum, count):

\[
average = \frac{sum}{count}.
\]

Khi merge:

\[
sum_{new}=sum_A+sum_B,\qquad
count_{new}=count_A+count_B.
\]

Sau đó tính average khi truy vấn. Đây là ví dụ của việc chọn metadata đủ thông tin để kết hợp đúng.

### 5.2. Thống kê phương sai

Nếu cần tính phương sai, có thể lưu count, sum và sum of squares:

\[
variance = \frac{sumSq}{count} -
\left(\frac{sum}{count}\right)^2.
\]

Khi merge, cộng từng thành phần tương ứng. Trong hệ thống số thực, cần cân nhắc sai số làm tròn và có thể dùng thuật toán thống kê ổn định hơn nếu yêu cầu độ chính xác cao.

### 5.3. Metadata không phải lúc nào cũng cộng được

Ví dụ số lượng phần tử phân biệt trong một component không thể luôn tính bằng distinctA + distinctB, vì hai nhóm có thể chứa cùng một nhãn. Nếu muốn đếm nhãn duy nhất, cần lưu cấu trúc tập hợp và hợp nhất chúng, thường dùng small-to-large; chi phí khi đó không còn O(1) cho mỗi union.

Nguyên tắc: chỉ dùng công thức kết hợp O(1) khi metadata thực sự đủ để suy ra kết quả của hợp hai nhóm.

## 6. Cập nhật aggregate khi union thành công

Sau khi tìm hai root và chọn root thắng, phải kết hợp metadata **trước khi bỏ thông tin cần thiết của root thua**. Với các aggregate giao hoán, thứ tự cộng/kết hợp không ảnh hưởng kết quả.

Pseudocode tổng quát:

~~~text
union(a, b):
    ra = find(a)
    rb = find(b)

    nếu ra == rb:
        return false

    nếu size[ra] < size[rb]:
        đổi ra và rb

    parent[rb] = ra

    size[ra] = size[ra] + size[rb]
    aggregate[ra] = combine(aggregate[ra], aggregate[rb])

    component_count -= 1
    return true
~~~

Có thể gán parent sau khi kết hợp metadata, miễn là cả hai root và metadata cũ vẫn được đọc đúng. Điều quan trọng là thao tác phải được thực hiện nhất quán và không dùng metadata của một nút đã trở thành non-root như thể nó còn là đại diện.

### 6.1. Trường hợp hai phần tử đã cùng nhóm

Ví dụ gọi union(1, 3), trong khi find(1) == find(3):

- Không cộng size lần nữa.
- Không cộng sum lần nữa.
- Không cập nhật min/max.
- Không giảm component_count.
- Trả về false hoặc trạng thái “không có thay đổi”.

Đây là trường hợp rất quan trọng trong đồ thị: một cạnh có thể nối hai đỉnh vốn đã liên thông qua đường khác. Nếu cứ cộng aggregate dù root bằng nhau, size và sum sẽ tăng sai dù tập thành viên không đổi.

### 6.2. Root thua giữ metadata cũ

Sau khi gắn rb dưới ra, metadata tại rb không còn được dùng cho truy vấn component. Có thể để giá trị cũ hoặc xóa/reset để tránh hiểu nhầm. Không nên dựa vào metadata của rb sau union; mọi truy vấn phải gọi find để lấy root hiện tại.

## 7. Path compression không cần kết hợp aggregate

Path compression trong find thay đổi đường đi tới root:

~~~text
Trước find(3):

       0
       |
       1
       |
       2
       |
       3

Sau find(3):

       0
     / | \
    1  2  3
~~~

Các phần tử trong component vẫn y nguyên. Không có phần tử nào được thêm hoặc xóa; chỉ có parent pointer được rút ngắn.

Do đó:

- size[root] không đổi.
- sum[root] không đổi.
- min/max[root] không đổi.
- component_count không đổi.

Không cập nhật aggregate trong mỗi bước path compression. Việc đó vừa không cần thiết, vừa có nguy cơ cộng trùng metadata nếu coi các cây con trung gian là các nhóm riêng.

## 8. Cài đặt DSU duy trì size, sum, min và max bằng Python

Ví dụ dưới đây dùng union by size và path halving. Các metadata chỉ có ý nghĩa tại root; API truy vấn luôn gọi find trước.

~~~python
class DSU:
    def __init__(self, values):
        self.n = len(values)
        self.parent = list(range(self.n))
        self.size = [1] * self.n
        self.total = list(values)
        self.minimum = list(values)
        self.maximum = list(values)
        self.component_count = self.n

    def find(self, x):
        if not 0 <= x < self.n:
            raise IndexError("phần tử nằm ngoài DSU")

        # Path halving: rút ngắn đường đi khi tìm root.
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]

        return x

    def union(self, a, b):
        ra = self.find(a)
        rb = self.find(b)

        if ra == rb:
            return False

        # Root của component lớn hơn sẽ được giữ lại.
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra

        # Gắn root nhỏ vào root lớn.
        self.parent[rb] = ra

        # Kết hợp metadata tại root mới.
        self.size[ra] += self.size[rb]
        self.total[ra] += self.total[rb]
        self.minimum[ra] = min(self.minimum[ra], self.minimum[rb])
        self.maximum[ra] = max(self.maximum[ra], self.maximum[rb])

        self.component_count -= 1
        return True

    def component_size(self, x):
        return self.size[self.find(x)]

    def component_sum(self, x):
        return self.total[self.find(x)]

    def component_min(self, x):
        return self.minimum[self.find(x)]

    def component_max(self, x):
        return self.maximum[self.find(x)]

    def same(self, a, b):
        return self.find(a) == self.find(b)
~~~

### 8.1. Ví dụ sử dụng

~~~python
values = [7, 2, 9, 4, 6]
dsu = DSU(values)

assert dsu.component_size(0) == 1
assert dsu.component_sum(0) == 7

assert dsu.union(0, 1) is True
assert dsu.component_size(0) == 2
assert dsu.component_sum(1) == 9
assert dsu.component_min(0) == 2
assert dsu.component_max(1) == 7

assert dsu.union(2, 3) is True
assert dsu.union(0, 2) is True

assert dsu.same(1, 3)
assert dsu.component_size(3) == 4
assert dsu.component_sum(2) == 22
assert dsu.component_min(1) == 2
assert dsu.component_max(0) == 9
assert dsu.component_count == 2

# Hai phần tử đã cùng nhóm: không cộng metadata lần nữa.
before_size = dsu.component_size(0)
before_sum = dsu.component_sum(0)
before_components = dsu.component_count

assert dsu.union(1, 3) is False
assert dsu.component_size(0) == before_size
assert dsu.component_sum(0) == before_sum
assert dsu.component_count == before_components
~~~

Các truy vấn component nhận bất kỳ phần tử nào trong nhóm. Chúng gọi find để lấy root, rồi đọc metadata ở root đó.

## 9. Duy trì aggregate bằng hàm combine tổng quát

Nếu có nhiều loại metadata, có thể đóng gói chúng thành một object hoặc tuple và định nghĩa hàm combine. Ví dụ một component lưu (count, sum, min, max):

~~~python
def combine_aggregate(left, right):
    left_count, left_sum, left_min, left_max = left
    right_count, right_sum, right_min, right_max = right

    return (
        left_count + right_count,
        left_sum + right_sum,
        min(left_min, right_min),
        max(left_max, right_max),
    )
~~~

Mỗi root có một aggregate. Khi union thành công:

~~~python
aggregate[ra] = combine_aggregate(aggregate[ra], aggregate[rb])
~~~

Nếu mỗi lần combine là O(1), chi phí union vẫn O(α(n)) amortized, do find chi phối. Nếu aggregate chứa một map hoặc set lớn và combine cần duyệt nhiều phần tử, phải cộng chi phí combine vào phân tích.

### 9.1. Kết hợp phải đúng với semantics của nhóm

Aggregate không chỉ là phép tính thuận tiện; nó phải phản ánh chính xác hợp các thành viên. Ví dụ:

- Tổng: cộng hai tổng.
- Min/max: lấy min/max hai giá trị tổng hợp.
- Số lượng theo loại: cộng vector bộ đếm nếu các nhóm rời nhau.
- Tập nhãn duy nhất: phải hợp hai tập, không cộng số lượng distinct.
- Trung bình: kết hợp sum và count, không lấy trung bình hai average.
- Median: chỉ lưu median của từng nhóm là không đủ để tính median hợp nhất.

Trước khi thêm metadata, hãy trả lời: từ aggregate của A và B, có tính được aggregate của A ∪ B mà không cần truy cập từng phần tử không?

## 10. Truy vấn thông tin của component

Sau khi metadata được duy trì, các truy vấn rất ngắn:

| Truy vấn | Cách tính | Chi phí amortized |
| --- | --- | --- |
| Hai phần tử cùng nhóm? | find(a) == find(b) | O(α(n)) |
| Kích thước nhóm | size[find(x)] | O(α(n)) |
| Tổng nhóm | total[find(x)] | O(α(n)) |
| Min/max nhóm | minimum/maximum[find(x)] | O(α(n)) |
| Số component | component_count | O(1) |

Các truy vấn aggregate không duyệt mọi thành viên của nhóm. Chúng chỉ tìm root rồi đọc metadata đã được duy trì từ trước.

### 10.1. Component count

Nếu DSU bắt đầu với n phần tử riêng, component_count = n. Mỗi union thành công giảm số component đi đúng một. Union thất bại vì hai phần tử đã cùng nhóm không thay đổi số component.

Vì vậy:

\[
components = n - (\text{số union thành công}).
\]

Không nên giảm component_count vô điều kiện ở mọi lời gọi union.

## 11. Khi giá trị của một phần tử thay đổi

Một trường hợp khác với union là cập nhật thuộc tính của một phần tử trong nhóm.

Giả sử value[x] thay đổi từ old sang new. Với aggregate tổng, có thể cập nhật bằng delta:

\[
sum[root] \mathrel{+}= new-old,\quad root=find(x).
\]

Ví dụ:

~~~python
def add_to_component_total(dsu, x, delta):
    root = dsu.find(x)
    dsu.total[root] += delta
~~~

Hàm này cập nhật tổng component nếu ý nghĩa là thay đổi giá trị đóng góp của phần tử x thêm delta.

Tuy nhiên, min/max không dễ cập nhật khi một phần tử đang giữ cực trị bị tăng/giảm hoặc bị xóa. Nếu min hiện tại tăng lên, chỉ biết min cũ và giá trị mới của x không đủ để tìm min kế tiếp. Ta cần thêm cấu trúc như multiset/frequency map, heap có lazy deletion, hoặc tính lại từ thành viên khi cần.

### 11.1. DSU không hỗ trợ tách nhóm thông thường

DSU chuẩn tối ưu cho thao tác **hợp nhất nhóm**. Nó không hỗ trợ xóa một phần tử khỏi component hay tách một component thành hai nhóm trong thời gian gần hằng số.

Nếu ứng dụng cần xóa cạnh trong đồ thị và cập nhật thành phần liên thông, DSU thông thường không đủ. Có thể cần offline dynamic connectivity với rollback DSU, segment tree over time, hoặc cấu trúc dynamic connectivity chuyên biệt.

## 12. Aggregate nào kết hợp được trong O(1)?

Một số aggregate rất phù hợp với DSU:

| Aggregate | Metadata cần lưu | Combine khi merge |
| --- | --- | --- |
| Kích thước | size | Cộng |
| Tổng trọng số | sum | Cộng |
| Min/max | min, max | min/max |
| XOR | xor | XOR |
| GCD | gcd | gcd |
| Đếm theo nhóm loại cố định | mảng/vector counts | Cộng từng ô |
| Trung bình | sum, count | Cộng cả hai |
| Trung bình và phương sai | count, sum, sumSq | Cộng các thành phần |
| Tập phần tử phân biệt | set/map | Hợp tập, có chi phí theo kích thước |

Nếu vector đếm có số chiều cố định k, combine tốn O(k), nên union có chi phí O(α(n)+k). Nếu k là hằng số nhỏ, thường có thể xem là O(α(n)); nếu k tăng theo n, cần ghi rõ.

### 12.1. Metadata có thứ tự hoặc không giao hoán

Union by size có thể đổi root thắng tùy kích thước. Với aggregate giao hoán như sum/min/max, điều đó không gây vấn đề. Với phép combine không giao hoán hoặc phụ thuộc thứ tự thành viên, DSU không cung cấp thứ tự tự nhiên cho phép gộp.

Ta cần định nghĩa semantics độc lập với root, lưu đủ thông tin để kết hợp theo một thứ tự chuẩn, hoặc dùng cấu trúc khác. Không nên dựa vào root được chọn để đại diện cho “phần tử đầu tiên” hay “nhóm bên trái”.

## 13. Kiểm tra bất biến DSU và metadata

Một validator cho DSU cần xác minh:

1. Mỗi parent[i] nằm trong miền chỉ số hợp lệ.
2. Đi theo parent cuối cùng phải tới một root.
3. Không có chu trình trong chuỗi parent.
4. Mỗi root tự trỏ tới chính nó.
5. size[root] bằng số phần tử tìm được có root đó.
6. Aggregate tại root bằng kết quả tính từ các thành viên.
7. Số root bằng component_count.
8. Nếu dùng union by size, chỉ cần bảo đảm size metadata đúng; không bắt buộc size ở non-root phải có giá trị hiện hành.

### 13.1. Validator cho DSU có tổng và kích thước

~~~python
def validate_dsu(dsu, values):
    n = dsu.n

    if len(values) != n:
        return False
    if len(dsu.parent) != n or len(dsu.size) != n:
        return False
    if len(dsu.total) != n:
        return False

    for p in dsu.parent:
        if not isinstance(p, int) or not 0 <= p < n:
            return False

    # Tìm root bằng cách dò có giới hạn để phát hiện chu trình.
    roots = []
    for start in range(n):
        node = start
        steps = 0

        while dsu.parent[node] != node:
            node = dsu.parent[node]
            steps += 1
            if steps > n:
                return False

        roots.append(node)

    # Tính lại kích thước và tổng từ các thành viên thật.
    actual_size = [0] * n
    actual_sum = [0] * n

    for x, root in enumerate(roots):
        actual_size[root] += 1
        actual_sum[root] += values[x]

    root_count = 0
    for r in range(n):
        if dsu.parent[r] == r:
            root_count += 1
            if dsu.size[r] != actual_size[r]:
                return False
            if dsu.total[r] != actual_sum[r]:
                return False

    return root_count == dsu.component_count
~~~

Validator minh họa này kiểm tra parent range, phát hiện chu trình, rồi tính lại size và sum. Nó giả định values là giá trị đóng góp hiện tại của từng phần tử và total[root] phải bằng tổng đó. Nếu DSU lưu min/max hoặc metadata khác, bổ sung phép tính lại tương ứng.

### 13.2. Độ phức tạp validator

Để dễ kiểm tra, validator duyệt parent chain cho từng phần tử. Bản đơn giản này có worst-case O(n²) nếu cấu trúc đã hỏng và các đường đi dài; nó phù hợp minh họa/test nhỏ.

Có thể tối ưu xuống O(n) bằng trạng thái ba màu hoặc memoization root sau khi phát hiện chu trình. Dù dùng cách nào, validator phải tránh gọi find thông thường trước khi xác minh parent chain không có chu trình, vì find có thể lặp vô hạn trên cấu trúc hỏng.

## 14. Kiểm thử chuỗi union với mô hình tham chiếu

Một mô hình tham chiếu đơn giản có thể lưu tập thành viên cho mỗi nhóm. Khi union, tìm hai nhóm chứa a và b; nếu khác nhau, hợp chúng lại. Cách này chậm hơn DSU nhưng dễ kiểm tra và phù hợp test nhỏ.

~~~python
def reference_union(groups, a, b):
    group_a = next(g for g in groups if a in g)
    group_b = next(g for g in groups if b in g)

    if group_a is group_b:
        return False

    group_a.update(group_b)
    groups.remove(group_b)
    return True


def check_dsu_against_reference(dsu, groups, values):
    assert validate_dsu(dsu, values)

    for group in groups:
        representative = next(iter(group))
        for x in group:
            assert dsu.same(representative, x)
            assert dsu.component_size(x) == len(group)
            assert dsu.component_sum(x) == sum(values[y] for y in group)

    assert dsu.component_count == len(groups)
~~~

Trong test thực tế, nên giữ mapping từ phần tử tới group tham chiếu để tránh tìm tuyến tính mọi tập. Mục tiêu là độc lập về logic với DSU, không phải tối ưu tốc độ.

### 14.1. Các trường hợp cần kiểm tra

- Union hai phần tử riêng lẻ.
- Union hai nhóm có kích thước khác nhau.
- Union hai nhóm bằng kích thước.
- Union hai phần tử đã cùng nhóm.
- Union một phần tử với chính nó.
- Nhiều lần union lặp lại cùng cặp.
- Find nhiều lần để kích hoạt path compression.
- Nhóm chứa giá trị âm, 0, dương và giá trị trùng.
- Một nhóm lớn dần qua nhiều lần merge.
- n = 0 và n = 1.
- Aggregate có giá trị cực trị hoặc kiểu dữ liệu đặc biệt.

Sau mỗi thao tác, kiểm tra component count, size, sum/min/max và quan hệ same. Path compression nên được gọi xen kẽ để xác minh metadata không đổi.

## 15. Ứng dụng thực tế

### 15.1. Thành phần liên thông trong đồ thị

Mỗi đỉnh là một phần tử DSU. Khi đọc một cạnh (u,v), gọi union(u,v). Sau khi xử lý các cạnh:

- component_size(u) cho biết kích thước thành phần chứa u.
- component_count cho biết số thành phần liên thông.
- sum[root] có thể lưu tổng trọng số đỉnh trong thành phần.
- min/max có thể lưu ID nhỏ nhất/lớn nhất trong thành phần.

Ví dụ, mạng xã hội có thể duy trì số tài khoản trong mỗi nhóm liên thông và tổng điểm hoạt động của nhóm khi thêm quan hệ kết nối.

### 15.2. Kruskal và tổng trọng số cạnh

Trong thuật toán Kruskal, DSU giúp kiểm tra cạnh có nối hai component khác nhau hay tạo chu trình. Metadata component size có thể phục vụ thống kê hoặc heuristic, nhưng tổng trọng số cạnh của cây khung không tự động bằng tổng trọng số đỉnh trong component; cần định nghĩa aggregate theo đúng dữ liệu đang lưu.

### 15.3. Gom cụm dữ liệu

Nếu mỗi bản ghi là một phần tử và quy tắc tương đồng tạo ra thao tác union, DSU có thể duy trì số bản ghi và tổng điểm trong cụm. Khi hai cụm được nối, metadata được kết hợp ngay tại root.

DSU không tự quyết định hai bản ghi có nên thuộc cùng cụm hay không; logic nghiệp vụ xác định các union.

## 16. Những lỗi thường gặp

1. **Đọc size[x] thay vì size[find(x)].** x có thể không còn là root.
2. **Cộng size trước khi kiểm tra hai root có khác nhau không.** Union lặp sẽ làm size phình sai.
3. **Cập nhật aggregate tại root thua.** Root thua không còn đại diện cho component sau merge.
4. **Quên swap root sau union by size.** Có thể gắn cây lớn dưới cây nhỏ và phá mục tiêu giới hạn chiều cao.
5. **Cộng average thay vì sum/count.** Trung bình của hai nhóm phải tính có trọng số theo số phần tử.
6. **Cho rằng path compression cần cộng lại aggregate.** Thành viên nhóm không thay đổi khi nén đường đi.
7. **Dùng aggregate không đủ thông tin.** Hai median không đủ để tính median của hợp hai nhóm.
8. **Cộng distinct count dù hai nhóm có nhãn trùng.** Hợp tập cần xử lý giao nhau.
9. **Giảm component_count ở mọi union.** Chỉ union thành công mới giảm số component.
10. **Dùng DSU chuẩn cho xóa cạnh/tách component.** DSU merge-only không hỗ trợ split nhóm.
11. **Đọc metadata non-root như giá trị hiện hành.** Chỉ root mới có metadata có nghĩa.
12. **Cho rằng size là số node trong cây parent.** size là số phần tử trong component, không phải số con trực tiếp hay chiều cao cây.
13. **Bỏ qua cập nhật thuộc tính thành viên.** Nếu value thay đổi, aggregate như sum cần được điều chỉnh riêng.
14. **Gọi find trên parent array hỏng có chu trình.** Validator cần phát hiện cycle trước để tránh lặp vô hạn.
15. **Giả định mọi phép combine đều O(1).** Aggregate map/set hoặc vector lớn có thể cần thời gian theo kích thước dữ liệu.

## 17. Độ phức tạp thời gian và bộ nhớ

Với n phần tử, union by size kết hợp path compression:

| Thao tác | Chi phí |
| --- | --- |
| Khởi tạo n singleton | O(n) |
| find | O(α(n)) amortized |
| union | O(α(n)) amortized nếu combine O(1) |
| component_size / sum / min / max | O(α(n)) amortized do find |
| component_count | O(1) |
| Bộ nhớ DSU cơ bản | O(n) |
| Mỗi aggregate cố định O(1) mỗi root | Vẫn O(n) tổng bộ nhớ |

Nếu combine metadata tốn C thời gian, union có chi phí O(α(n)+C) amortized. Nếu metadata là set có thể chứa tổng cộng n phần tử và merge bằng small-to-large, cần phân tích riêng chi phí đó.

Path compression và union by size cho bảo đảm amortized gần hằng số; không nên viết O(1) worst-case cho một find riêng lẻ. Một đường parent đơn lẻ có thể dài O(log n) khi chỉ dùng union by size trước khi compression.

## 18. Bài tập tự luyện và gợi ý

**Bài 1.** Ban đầu có 6 phần tử singleton. Sau 4 lần union thành công, có bao nhiêu component?

*Gợi ý:* Mỗi union thành công giảm component_count đúng 1; kết quả là 6-4 = 2.

**Bài 2.** Hai component có size lần lượt 3 và 5. Nếu root của nhóm 3 thắng do code chọn sai, metadata size phải bằng bao nhiêu và điều gì không tối ưu?

*Gợi ý:* Size mới vẫn phải là 8, nhưng gắn cây lớn dưới cây nhỏ làm mất bảo đảm union by size và có thể tăng chiều cao.

**Bài 3.** Vì sao union(a,b) phải gọi find trước khi cập nhật size?

*Gợi ý:* size chỉ có nghĩa tại root. a và b có thể là non-root; cần xác định đại diện thực của hai component.

**Bài 4.** Hai nhóm có (sum,count) là (20,2) và (180,9). Trung bình nhóm mới là bao nhiêu?

*Gợi ý:* Tổng 200, count 11, average = 200/11; không lấy trung bình đơn giản của 10 và 20 vì hai nhóm có kích thước khác nhau.

**Bài 5.** Nếu find nén đường đi, có cần cập nhật sum[root] không? Vì sao?

*Gợi ý:* Không. Path compression chỉ đổi parent pointer, không đổi tập thành viên.

**Bài 6.** Hai phần tử đã cùng root nhưng union vẫn cộng sum. Có thể xảy ra lỗi gì?

*Gợi ý:* Tổng component bị cộng lặp dù không có phần tử mới; size và component_count cũng có thể sai nếu cập nhật vô điều kiện.

**Bài 7.** Có thể kết hợp min/max của hai component bằng O(1) không? Cần lưu gì?

*Gợi ý:* Có, lưu min và max tại root; merge bằng min(minA,minB) và max(maxA,maxB).

**Bài 8.** Vì sao chỉ lưu distinct_count của từng component không đủ để tính distinct_count khi merge?

*Gợi ý:* Hai nhóm có thể có nhãn trùng nhau; cần biết giao hoặc lưu cấu trúc tập hợp để hợp chính xác.

**Bài 9.** Một ứng dụng cần xóa cạnh và có thể làm một component tách đôi. DSU thông thường có phù hợp không?

*Gợi ý:* Không. DSU chuẩn chỉ hỗ trợ merge; cần thuật toán dynamic connectivity hoặc offline rollback phù hợp.

**Bài 10.** Nếu một DSU lưu subtree_size tại mọi node, node non-root có cần metadata mới nhất không?

*Gợi ý:* Không nếu API chỉ truy vấn component qua root. Metadata có ý nghĩa tại root; non-root có thể giữ giá trị cũ.

## 19. Ghi nhớ trọng tâm

- DSU biểu diễn mỗi nhóm bằng một cây parent; **root là đại diện component**.
- Với mọi root r, **size[r]** phải bằng số phần tử có find(x)=r; chỉ đọc metadata sau khi tìm root.
- Union by size gắn root của nhóm nhỏ dưới root của nhóm lớn, rồi cộng size tại root thắng.
- Aggregate như sum, min, max, xor, gcd hoặc bộ đếm có thể duy trì nếu có hàm combine đúng và chi phí phù hợp.
- Khi hai phần tử đã cùng root, union không thay đổi size, aggregate hay component_count.
- Path compression chỉ thay đổi đường parent, không thay đổi thành viên; không cần kết hợp lại aggregate.
- Average nên được suy ra từ sum/count; median hoặc distinct count thường cần metadata phong phú hơn.
- DSU chuẩn hỗ trợ merge, không hỗ trợ tách component khi xóa cạnh.
- Mọi truy vấn component nên gọi find trước; metadata non-root có thể đã cũ.
- Với combine O(1), find/union và truy vấn aggregate có amortized O(α(n)); bộ nhớ cho số lượng metadata cố định là O(n).

Khi thiết kế DSU có thông tin nhóm, hãy xem mỗi root như một bản tóm tắt của toàn component. Mỗi lần hai root khác nhau nhập lại, kết hợp hai bản tóm tắt đúng một lần; nếu root đã giống nhau hoặc chỉ có path compression, metadata không đổi. Cách tổ chức này giữ cho các truy vấn kích thước và aggregate nhanh mà vẫn bảo toàn bất biến của tập hợp rời nhau.
