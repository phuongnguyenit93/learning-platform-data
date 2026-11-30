# Đại diện của tập hợp và rừng cây cha

## 1. Biểu diễn nhiều tập hợp rời nhau

Giả sử ta có các phần tử A, B, C, D, E và F. Ban đầu, mỗi phần tử thuộc một tập riêng. Sau đó hệ thống nhận các yêu cầu hợp nhất tập chứa A với tập chứa B, hoặc hỏi A và D hiện có thuộc cùng một tập hay không.

Ta cần một cấu trúc hỗ trợ hai thao tác cốt lõi:

- **Find(x):** xác định tập hợp đang chứa phần tử x.
- **Union(a, b):** hợp nhất hai tập hợp đang chứa a và b.

Cấu trúc dữ liệu **Disjoint Set Union (DSU)**, còn gọi là **Union-Find**, biểu diễn mỗi tập bằng một cây. Mỗi phần tử là một nút; mỗi nút trỏ tới cha của nó. Các cây tạo thành một **rừng cây cha** (*parent forest*).

Nút gốc của mỗi cây đại diện cho toàn bộ tập hợp. Để tìm đại diện của x, ta lần theo các liên kết cha cho đến khi gặp nút tự làm cha của chính nó. Để hợp nhất hai tập, ta tìm hai gốc rồi nối một gốc vào gốc còn lại.

Trong chương **Tập hợp rời nhau** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này tập trung vào cách biểu diễn đại diện và rừng cây cha: một tập tương ứng với một cây, gốc là đại diện, và mỗi phần tử có một đường cha duy nhất dẫn tới gốc. Ta sẽ xây dựng bất biến, theo dõi ví dụ, phân tích vì sao cách nối tùy ý có thể tạo cây cao, rồi giới thiệu union by size/rank và path compression để rừng luôn hiệu quả.

**Sau bài học, bạn có thể:**

1. Giải thích vì sao DSU dùng một rừng cây để biểu diễn nhiều tập hợp rời nhau.
2. Xác định gốc và đại diện của một phần tử từ mảng parent.
3. Phát biểu các bất biến về gốc, đường cha, tính không chu trình và tính phân hoạch.
4. Mô tả cách find và union làm việc trên rừng.
5. Giải thích vì sao nối gốc tùy ý có thể tạo cây cao O(n).
6. Hiểu vai trò của union by size/rank và path compression đối với chiều cao và độ phức tạp.

## 2. Bài toán tập hợp rời nhau

Một **phân hoạch** của tập phần tử U là cách chia U thành các tập con không rỗng sao cho:

- Mỗi phần tử thuộc đúng một tập con.
- Hai tập con khác nhau không có phần tử chung.
- Hợp của tất cả tập con bằng U.

Ví dụ với:

\[
U=\{A,B,C,D,E,F\}
\]

một phân hoạch có thể là:

\[
\{\{A,B,C\},\{D,E\},\{F\}\}.
\]

Các tập con này rời nhau và bao phủ toàn bộ U.

DSU duy trì một phân hoạch thay đổi theo thời gian. Thao tác union(a, b) gộp hai khối của phân hoạch thành một khối; thao tác find(x) cho biết khối hiện tại của x thông qua đại diện.

### 2.1. Ví dụ tình huống

Một ứng dụng quản lý các thiết bị được nối với nhau:

- Ban đầu, mỗi thiết bị là một thành phần riêng.
- Khi thêm một kết nối giữa hai thiết bị, hai thành phần có thể nhập thành một.
- Khi cần kiểm tra hai thiết bị có nằm trong cùng thành phần liên thông hay không, ta so sánh đại diện của chúng.

DSU phù hợp vì thao tác chủ yếu là **hợp nhất thành phần** và **kiểm tra cùng thành phần**. Cấu trúc này không lưu toàn bộ đường đi giữa hai thiết bị; nó chỉ lưu quan hệ đại diện của các thành phần.

## 3. Đại diện của một tập hợp

Mỗi tập hợp trong DSU được gắn với đúng một **đại diện** (*representative*). Trong cách biểu diễn bằng cây cha, đại diện chính là nút gốc.

Ví dụ:

```text
       A
      / \
     B   C
        /
       D

Đại diện của A, B, C và D đều là A.
```

Ở đây:

- parent[A] = A: A là gốc.
- parent[B] = A: B trỏ trực tiếp tới A.
- parent[C] = A: C trỏ trực tiếp tới A.
- parent[D] = C: D trỏ tới C, rồi C trỏ tới A.

Vì mọi đường cha đều kết thúc ở A, các phần tử A, B, C, D thuộc cùng một tập.

### 3.1. Đại diện không nhất thiết là phần tử nhỏ nhất

Đại diện là một lựa chọn kỹ thuật để nhận diện tập hiện tại. Nó không tự động có nghĩa là:

- Phần tử được thêm đầu tiên.
- Phần tử có giá trị nhỏ nhất.
- Phần tử có ID đặc biệt.
- Phần tử được ứng dụng xem là “thủ lĩnh”.

Khi hợp nhất, thuật toán có thể chọn gốc của cây lớn hơn làm gốc mới để giữ cây thấp. Vì vậy đại diện có thể thay đổi sau một thao tác union.

Nếu ứng dụng cần một nhãn nghiệp vụ ổn định, chẳng hạn ID nhỏ nhất trong thành phần, hãy lưu nhãn đó như metadata riêng ở gốc và cập nhật khi hợp nhất. Không nên phụ thuộc vào việc gốc kỹ thuật tình cờ là phần tử nhỏ nhất.

### 3.2. So sánh đại diện để kiểm tra cùng tập

Hai phần tử thuộc cùng tập khi và chỉ khi đại diện của chúng giống nhau:

\[
\boxed{a\sim b\iff find(a)=find(b)}
\]

Phép so sánh đại diện này trả lời câu hỏi về **thành phần hiện tại**. Nó không cho biết đường nối cụ thể giữa a và b, cũng không cho biết có bao nhiêu phần tử trong tập nếu ta chưa lưu thêm metadata.

## 4. Rừng cây cha (parent forest)

Một DSU gồm nhiều cây không giao nhau. Mỗi nút có đúng một liên kết cha:

- Nút gốc trỏ tới chính nó.
- Nút không phải gốc trỏ tới một nút khác trong cùng cây.
- Không có cạnh cha tạo chu trình.
- Mọi đường lần theo cha cuối cùng đều tới một gốc.

Vì mỗi cây có đúng một gốc, các cây trong rừng tương ứng với các tập hợp rời nhau.

Ví dụ:

```text
Rừng gồm ba tập:

      A             D             F
     / \            |
    B   C           E
        /
       G

Tập 1: {A, B, C, G}
Tập 2: {D, E}
Tập 3: {F}

Các gốc A, D và F là ba đại diện.
```

Sơ đồ chỉ minh họa hướng con trỏ từ con lên cha. Khi vẽ cây, ta thường đặt cha phía trên con, nhưng trong bộ nhớ mỗi liên kết vẫn là parent[child] = parent_node.

### 4.1. Vì sao gọi là rừng?

Một cây có một gốc. DSU cần biểu diễn nhiều tập hợp, nên có thể có nhiều cây độc lập cùng tồn tại. Tập hợp tất cả các cây đó gọi là rừng.

Khi union hai tập khác nhau, ta nối hai cây thành một cây. Số cây trong rừng giảm đi một. Khi union hai phần tử đã thuộc cùng cây, rừng không thay đổi.

## 5. Biểu diễn bằng mảng parent

Nếu phần tử được đánh số từ 0 tới n-1, ta có thể dùng một mảng:

\[
parent[i]=\text{cha trực tiếp của phần tử }i.
\]

Ban đầu, mỗi phần tử là một tập riêng và tự làm gốc:

\[
parent[i]=i.
\]

Ví dụ có sáu phần tử:

```text
index:   0  1  2  3  4  5
parent: [0, 1, 2, 3, 4, 5]

Mỗi phần tử là gốc của một cây một nút.
```

Sau khi hợp nhất một số tập, mảng có thể là:

```text
index:   0  1  2  3  4  5
parent: [0, 0, 0, 3, 3, 5]

Cây gốc 0: {0, 1, 2}
Cây gốc 3: {3, 4}
Cây gốc 5: {5}
```

parent[2] = 0 có nghĩa phần tử 2 trỏ trực tiếp tới 0. Không phải mọi phần tử trong cùng tập đều bắt buộc trỏ thẳng tới gốc; một phần tử có thể trỏ qua nhiều nút trung gian.

### 5.1. Vì sao gốc trỏ tới chính nó?

Quy ước parent[root] = root giúp find có điều kiện dừng đơn giản:

```text
FIND(x):
    trong khi parent[x] != x:
        x = parent[x]
    trả x
```

Khi gặp một phần tử có cha chính nó, ta biết đã tới gốc. Không cần dùng một giá trị đặc biệt như -1, null hoặc một sentinel riêng để biểu diễn gốc.

Một implementation khác có thể dùng parent[root] = -1, nhưng phải điều chỉnh mọi phép kiểm tra cho nhất quán. Bài này dùng quy ước gốc tự trỏ.

## 6. Biểu diễn bằng dictionary cho phần tử không phải số nguyên

Nếu phần tử là tên, mã thiết bị hoặc đối tượng có định danh, ta có thể dùng dictionary:

```python
parent = {
    "router-A": "router-A",
    "router-B": "router-B",
    "router-C": "router-C",
}
```

Sau khi hợp nhất B vào A:

```python
parent["router-B"] = "router-A"
```

find("router-B") đi theo parent["router-B"] tới "router-A", rồi dừng vì A tự làm cha.

Mảng thường tiết kiệm bộ nhớ và có truy cập trực tiếp nhanh khi ID là số nguyên liên tục. Dictionary linh hoạt hơn khi phần tử có nhãn tùy ý, nhưng cần khóa hashable và có overhead của hash table.

## 7. Thao tác Find: đi theo cha tới gốc

find(x) trả về đại diện của tập chứa x. Trong rừng cây cha, thuật toán lần theo con trỏ cha:

```text
FIND(x):
    nếu parent[x] == x:
        trả x
    trả FIND(parent[x])
```

Ví dụ:

```text
parent[D] = C
parent[C] = B
parent[B] = A
parent[A] = A

FIND(D):
D → C → B → A

Kết quả: A
```

Số bước find phụ thuộc số cạnh trên đường từ nút tới gốc, tức độ sâu của nút.

### 7.1. Find không duyệt mọi phần tử trong tập

find(D) chỉ đi theo một đường cha từ D lên gốc. Nó không duyệt các nhánh khác và không cần liệt kê các phần tử cùng tập.

Vì vậy, nếu cây có một triệu nút nhưng D nằm ngay dưới gốc, find(D) chỉ cần một bước. Nếu D nằm ở cuối một chuỗi dài một triệu nút, find(D) có thể cần gần một triệu bước khi chưa có heuristic.

## 8. Thao tác Union: nối hai gốc

Để hợp nhất tập chứa a và tập chứa b:

1. Tìm gốc ra = find(a).
2. Tìm gốc rb = find(b).
3. Nếu ra == rb, hai phần tử đã cùng tập; không thay đổi rừng.
4. Nếu hai gốc khác nhau, nối một gốc làm con của gốc còn lại.

Mã giả đơn giản:

```text
UNION(a, b):
    ra = FIND(a)
    rb = FIND(b)

    nếu ra == rb:
        trả false

    parent[rb] = ra
    trả true
```

Trong cách nối tùy ý này, ta chọn ra làm gốc mới và đặt parent[rb] = ra. Có thể chọn chiều ngược lại; điều quan trọng là nối **gốc của cây này** vào **gốc của cây kia**.

### 8.1. Vì sao phải nối gốc?

Nếu gắn một nút bất kỳ của cây thứ nhất vào một nút bất kỳ của cây thứ hai, có thể:

- Tạo liên kết không còn đại diện đúng cho toàn bộ tập.
- Tạo chu trình nếu chọn sai nút.
- Làm các nút trong cây không còn cùng một gốc theo cách mong muốn.

Khi nối hai gốc, mỗi cây ban đầu có một gốc duy nhất. Đặt một gốc làm con của gốc còn lại tạo ra một cây mới với một gốc duy nhất, miễn là hai cây ban đầu khác nhau.

### 8.2. Union hai phần tử đã cùng tập

Nếu find(a) == find(b), thao tác union không thay đổi cấu trúc và không giảm số tập. Có thể trả false để báo rằng không có phép hợp nhất mới; nếu hai gốc khác nhau và đã nối, trả true.

Điều này hữu ích khi đếm số thành phần:

- Ban đầu có n tập.
- Mỗi lần union thành công làm số tập giảm một.
- Union không thành công không đổi số tập.

## 9. Theo dõi ví dụ union từng bước

Ban đầu có sáu phần tử:

```text
parent = [0, 1, 2, 3, 4, 5]

{0} {1} {2} {3} {4} {5}
```

Thực hiện union(0, 1):

```text
parent = [0, 0, 2, 3, 4, 5]

    0       2   3   4   5
    |
    1
```

Tiếp theo union(1, 2):

- find(1) = 0.
- find(2) = 2.
- Nối gốc 2 vào gốc 0.

```text
parent = [0, 0, 0, 3, 4, 5]

      0       3   4   5
     / \
    1   2
```

Tiếp theo union(3, 4):

```text
parent = [0, 0, 0, 3, 3, 5]

      0          3       5
     / \         |
    1   2        4
```

Cuối cùng union(2, 4):

- find(2) = 0.
- find(4) = 3.
- Nối gốc 3 vào gốc 0.

```text
parent = [0, 0, 0, 0, 3, 5]

          0                 5
        / | \
       1  2  3
             |
             4
```

Kết quả có hai tập: {0,1,2,3,4} và {5}. Gốc 0 đại diện cho tập thứ nhất, gốc 5 đại diện cho tập thứ hai.

## 10. Các bất biến của rừng cây cha

Một DSU hợp lệ cần giữ các bất biến sau.

### 10.1. Mỗi phần tử có đúng một cha

Với mọi phần tử x, parent[x] phải tồn tại và thuộc vũ trụ phần tử. Mỗi nút có một liên kết cha duy nhất.

### 10.2. Gốc tự trỏ

Nếu x là gốc:

\[
parent[x]=x.
\]

Gốc là điểm dừng của mọi lần tìm đại diện trong cây đó.

### 10.3. Không có chu trình

Không thể có chuỗi:

\[
A\to B\to C\to A.
\]

Nếu tồn tại chu trình, find có thể lặp vô hạn vì không bao giờ tới gốc tự trỏ.

### 10.4. Mỗi đường cha kết thúc ở đúng một gốc

Vì mỗi nút có một cha và không có chu trình, lần theo cha từ bất kỳ nút nào cuối cùng phải dừng ở một gốc. Hai nút thuộc cùng tập khi đường cha của chúng kết thúc ở cùng gốc.

### 10.5. Các cây không giao nhau

Mỗi phần tử chỉ thuộc một cây. Nếu hai cây có một nút chung thì thực ra chúng là cùng một cây và có cùng gốc.

### 10.6. Số cây bằng số tập hợp

Mỗi cây có một gốc và đại diện cho một tập. Vì thế:

\[
\boxed{\text{số tập hiện tại}=\text{số gốc trong rừng}.}
\]

Nếu lưu biến components, nó phải bằng số nút tự trỏ trong parent.

## 11. Nối tùy ý có thể tạo cây cao

Union đơn giản nối gốc rb vào gốc ra. Nếu thứ tự đối số hoặc quy tắc chọn gốc không được kiểm soát, ta có thể tạo một chuỗi dài.

Ví dụ lần lượt nối:

```text
union(1, 0)
union(2, 1)
union(3, 2)
union(4, 3)
union(5, 4)
```

Với quy tắc nối gốc thứ hai vào gốc thứ nhất trong mã giả, chuỗi lời gọi này làm mỗi gốc cũ trở thành con của phần tử mới:

```text
5  (gốc)
|
4
|
3
|
2
|
1
|
0
```

Đường từ nút 0 tới gốc có 5 cạnh. Với n phần tử, chiều cao có thể lên tới n-1.

Khi đó:

- find ở gốc mất O(1).
- find ở nút sâu nhất mất O(n).
- Một chuỗi n lần union có thể tạo cây lệch và khiến truy vấn sau đó chậm.

DSU cần thêm quy tắc chọn gốc và rút ngắn đường cha để tránh tình trạng này.

## 12. Union by size: nối cây nhỏ vào cây lớn

Một cách đơn giản để kiểm soát chiều cao là lưu **kích thước tập hợp** tại mỗi gốc:

\[
size[root]=\text{số phần tử trong cây có gốc root}.
\]

Khi hợp nhất hai cây:

1. Tìm hai gốc ra và rb.
2. So sánh size[ra] và size[rb].
3. Nối gốc của cây nhỏ hơn vào gốc của cây lớn hơn.
4. Cộng kích thước vào gốc mới.

Mã giả:

```text
UNION_BY_SIZE(a, b):
    ra = FIND(a)
    rb = FIND(b)

    nếu ra == rb:
        trả false

    nếu size[ra] < size[rb]:
        đổi ra và rb

    parent[rb] = ra
    size[ra] = size[ra] + size[rb]
    trả true
```

### 12.1. Vì sao nối cây nhỏ vào cây lớn?

Khi gốc cây nhỏ trở thành con của gốc cây lớn, độ sâu của mọi nút trong cây nhỏ tăng đúng một. Nhưng số phần tử trong cây mới ít nhất gấp đôi kích thước cây nhỏ:

\[
size_{new}\ge2\cdot size_{old}.
\]

Mỗi khi độ sâu của một phần tử tăng thêm một vì bị nối vào cây khác, kích thước thành phần chứa nó ít nhất tăng gấp đôi. Một thành phần không thể có hơn n phần tử, nên độ sâu của một nút bị chặn bởi:

\[
\boxed{height\le\lfloor\log_2 n\rfloor}
\]

theo lập luận union by size. Đây là bảo đảm chiều cao khi dùng union by size mà chưa cần path compression.

### 12.2. Size chỉ có ý nghĩa ở gốc

Sau khi rb được nối vào ra, rb không còn là gốc. Giá trị size[rb] cũ không còn được dùng để đại diện kích thước của cây hiện tại.

Một implementation có thể:

- Giữ giá trị cũ nhưng chỉ đọc size tại gốc.
- Hoặc xóa mục size[rb] khỏi dictionary để làm rõ rằng metadata chỉ thuộc về gốc.

Điều quan trọng là chỉ cập nhật và đọc kích thước của các gốc hiện tại.

## 13. Union by rank: dùng hạng thay cho kích thước

Một lựa chọn khác là lưu **rank** tại gốc. Rank là đại lượng ước lượng/giới hạn cấu trúc cây, không phải số phần tử.

Quy tắc:

- Nếu hai gốc có rank khác nhau, nối gốc rank thấp vào gốc rank cao.
- Nếu rank bằng nhau, chọn một gốc làm cha và tăng rank của gốc đó thêm một.

Mã giả:

```text
UNION_BY_RANK(a, b):
    ra = FIND(a)
    rb = FIND(b)

    nếu ra == rb:
        trả false

    nếu rank[ra] < rank[rb]:
        đổi ra và rb

    parent[rb] = ra

    nếu rank[ra] == rank[rb]:
        rank[ra] = rank[ra] + 1

    trả true
```

Rank không bằng chiều cao thật của cây sau khi có path compression. Nó là metadata phục vụ lựa chọn hướng nối và vẫn duy trì các quan hệ cần thiết cho phân tích độ phức tạp.

### 13.1. Size và rank khác nhau thế nào?

| Tiêu chí | Union by size | Union by rank |
| --- | --- | --- |
| Metadata | Số nút trong thành phần | Hạng cấu trúc |
| Quy tắc nối | Cây nhỏ vào cây lớn | Rank thấp vào rank cao |
| Khi bằng nhau | Cộng size | Tăng rank gốc mới thêm 1 |
| Ý nghĩa sau path compression | Size vẫn là số phần tử của tập | Rank không nhất thiết là chiều cao thật |
| Mục tiêu | Giữ cây thấp | Giữ cây thấp |

Cả hai đều là heuristic chuẩn và thường được kết hợp với path compression. Chỉ cần chọn một quy tắc nối; không cần dùng đồng thời size và rank nếu không có mục đích riêng.

## 14. Path compression: nén đường đi khi Find

Union by size/rank giới hạn chiều cao. Ta còn có thể làm các lần find sau nhanh hơn bằng **path compression**.

Khi tìm gốc của x, sau khi biết gốc r, ta cập nhật các nút trên đường đi để chúng trỏ thẳng tới r.

Trước:

```text
       A  (gốc)
       |
       B
       |
       C
       |
       D
```

Gọi find(D) và nén đường:

```text
       A  (gốc)
     / | \
    B  C  D
```

Sau đó, find(D) chỉ cần một bước để tới A.

### 14.1. Find đệ quy có path compression

```python
def find(parent, x):
    if parent[x] != x:
        parent[x] = find(parent, parent[x])
    return parent[x]
```

Nếu x không phải gốc, hàm tìm gốc của cha rồi gán trực tiếp cha mới của x bằng gốc đó. Giá trị trả về luôn là đại diện.

### 14.2. Path compression không đổi tập hợp

Path compression chỉ thay đổi cách đi tới gốc:

- Không thêm phần tử.
- Không xóa phần tử.
- Không đổi gốc đại diện.
- Không hợp nhất hai cây khác nhau.

Nó làm cây phẳng hơn nhưng giữ nguyên phân hoạch. Đây là ví dụ một thao tác tối ưu hóa biểu diễn mà không đổi ngữ nghĩa của cấu trúc.

### 14.3. Path halving

Một biến thể lặp gọi là **path halving** cập nhật mỗi nút trỏ tới ông của nó khi lần theo đường cha:

```python
def find_with_path_halving(parent, x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x
```

Path halving tránh đệ quy và rút ngắn đường đi dần dần. Nó cũng giữ nguyên gốc của cây.

## 15. Kết hợp union by size và path compression

Một DSU thực tế thường kết hợp:

1. find có path compression hoặc path halving.
2. union nối gốc cây nhỏ vào gốc cây lớn.

Hai heuristic bổ trợ nhau:

- Union by size/rank hạn chế cây cao ngay từ lúc hợp nhất.
- Path compression làm phẳng các đường đã được truy cập.

Với n phần tử và m thao tác, tổng thời gian của chuỗi thao tác dùng union by size/rank cùng path compression được chặn theo dạng gần:

\[
O((n+m)\alpha(n)),
\]

trong đó α(n) là hàm Ackermann nghịch đảo, tăng cực kỳ chậm. Trong thực tế, với mọi kích thước dữ liệu khả thi, giá trị này rất nhỏ nên thường xem mỗi thao tác là gần hằng số theo thời gian khấu hao.

Không nên diễn giải điều này thành “mọi lần find đều có worst-case O(1)”. Đây là bảo đảm **amortized** cho một chuỗi thao tác.

## 16. Cài đặt DSU bằng Python

Đoạn cài đặt sau dùng dictionary để hỗ trợ phần tử có nhãn bất kỳ miễn là hashable. Nó kết hợp union by size với path halving.

```python
class DisjointSet:
    def __init__(self, elements):
        self.parent = {}
        self.size = {}
        self.components = 0

        for item in elements:
            if item in self.parent:
                raise ValueError(f"Duplicate element: {item!r}")

            self.parent[item] = item
            self.size[item] = 1
            self.components += 1

    def __len__(self):
        return len(self.parent)

    def find(self, item):
        if item not in self.parent:
            raise KeyError(item)

        # Path halving: nối nút hiện tại tới ông của nó.
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]

        return item

    def union(self, a, b):
        root_a = self.find(a)
        root_b = self.find(b)

        if root_a == root_b:
            return False

        # Luôn giữ cây nhỏ hơn làm cây con.
        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        del self.size[root_b]
        self.components -= 1
        return True

    def same_set(self, a, b):
        return self.find(a) == self.find(b)

    def component_size(self, item):
        root = self.find(item)
        return self.size[root]

    def count_components(self):
        return self.components

    def validate(self):
        # Kiểm tra mọi liên kết cha đều trỏ tới phần tử đã biết.
        for item, parent in self.parent.items():
            if parent not in self.parent:
                return False

        roots = {
            item
            for item, parent in self.parent.items()
            if item == parent
        }

        if len(roots) != self.components:
            return False
        if set(self.size) != roots:
            return False

        # Đếm số phần tử thực tế kết thúc ở từng gốc,
        # đồng thời phát hiện chu trình.
        actual_sizes = {root: 0 for root in roots}

        for item in self.parent:
            current = item
            seen = set()

            while self.parent[current] != current:
                if current in seen:
                    return False
                seen.add(current)
                current = self.parent[current]

            actual_sizes[current] += 1

        return actual_sizes == self.size
```

size chỉ chứa mục của các gốc hiện tại. Khi một gốc trở thành con, mục size của nó bị xóa; size của gốc mới được cộng thêm. Phương thức validate kiểm tra gốc, số thành phần, chu trình và kích thước thực tế của mỗi cây.

## 17. Theo dõi thao tác và đại diện thay đổi

Tạo DSU với các phần tử:

```python
dsu = DisjointSet(["A", "B", "C", "D", "E"])

assert dsu.count_components() == 5
assert dsu.union("A", "B") is True
assert dsu.union("C", "D") is True
assert dsu.count_components() == 3

assert dsu.same_set("A", "B") is True
assert dsu.same_set("A", "C") is False

assert dsu.union("B", "C") is True
assert dsu.same_set("A", "D") is True
assert dsu.component_size("D") == 4
assert dsu.count_components() == 2
assert dsu.validate()
```

Sau các lần union, một kết quả có thể là:

```text
        A                  E
      /   \
     B     C
           |
           D

Tập thứ nhất: {A, B, C, D}
Tập thứ hai: {E}
```

Gốc cụ thể phụ thuộc thứ tự và quy tắc union by size. Nếu một chuỗi thao tác khác chọn gốc C thay vì A, phân hoạch vẫn giống nhau. Ta quan tâm hai phần tử có cùng gốc hay không, chứ không dựa vào tên gốc.

## 18. Khi nào cần lưu metadata ở gốc?

DSU thường chỉ cần parent, nhưng có thể lưu thêm metadata cho mỗi thành phần:

- size[root]: số phần tử.
- minimum[root]: phần tử nhỏ nhất theo một thứ tự nghiệp vụ.
- sum[root]: tổng giá trị các phần tử.
- component_label[root]: nhãn đại diện ổn định cho ứng dụng.

Khi hợp nhất hai tập, cập nhật metadata tại gốc mới:

\[
metadata[newRoot]=combine(metadata[rootA],metadata[rootB]).
\]

Ví dụ với tổng:

\[
sum[newRoot]=sum[rootA]+sum[rootB].
\]

Metadata ở gốc cũ không còn là nguồn dữ liệu chính sau khi gốc đó bị nối vào cây khác.

### 18.1. Không lưu danh sách thành viên nếu chỉ cần Find/Union

Một DSU không cần lưu danh sách tất cả phần tử của mỗi tập để trả lời cùng tập hay không. Rừng cha đã đủ.

Nếu ứng dụng thường xuyên cần liệt kê thành viên của một thành phần, có thể cần cấu trúc bổ sung hoặc duyệt toàn bộ phần tử và gom theo find(x). Không nên giả định thao tác find tự trả về danh sách thành viên.

## 19. Độ phức tạp và lựa chọn heuristic

Gọi n là số phần tử, h là chiều cao lớn nhất của rừng.

| Cách biểu diễn/heuristic | Chi phí Find | Chi phí Union | Chiều cao xấu nhất |
| --- | --- | --- | --- |
| Nối gốc tùy ý, không nén đường | O(h) | O(h) cho hai lần find và nối | O(n) |
| Union by size hoặc rank | O(log n) | O(log n) | O(log n) |
| Union by size/rank + path compression | O(α(n)) khấu hao | O(α(n)) khấu hao | Các lần find làm cây phẳng dần |

Với cách nối tùy ý, union không chỉ là một phép gán cha: nó cần tìm hai gốc trước, nên chi phí phụ thuộc chiều cao của hai cây.

### 19.1. Bộ nhớ

- Mảng parent: O(n).
- Mảng size hoặc rank: O(n).
- Dictionary cho phần tử tùy ý: O(n) cộng overhead hash table.
- Path compression chỉ sửa các liên kết cha, không tạo thêm một nút cho mỗi thao tác.

### 19.2. Khi nào DSU phù hợp?

DSU đặc biệt hiệu quả khi thao tác chủ yếu là:

- Hợp nhất hai tập.
- Kiểm tra hai phần tử có cùng thành phần.
- Đếm số thành phần.
- Lấy metadata của thành phần qua gốc.

DSU không phù hợp trực tiếp cho mọi truy vấn động. Đặc biệt, nó không hỗ trợ tách một tập thành hai tập tùy ý bằng một thao tác đơn giản; union là thao tác hợp nhất đơn điệu.

## 20. Ứng dụng: thành phần liên thông và Kruskal

### 20.1. Thành phần liên thông trong đồ thị vô hướng

Cho đồ thị vô hướng G=(V,E). Ban đầu mỗi đỉnh là một thành phần. Với mỗi cạnh (u,v), ta gọi union(u,v).

Sau khi xử lý mọi cạnh:

- Hai đỉnh có cùng find nếu chúng nằm trong cùng thành phần liên thông.
- Số thành phần là dsu.count_components().

```python
def connected_components_count(vertices, edges):
    dsu = DisjointSet(vertices)

    for u, v in edges:
        dsu.union(u, v)

    return dsu.count_components()


vertices = [0, 1, 2, 3, 4, 5]
edges = [(0, 1), (1, 2), (3, 4)]

print(connected_components_count(vertices, edges))  # 3
```

### 20.2. Thuật toán Kruskal

Kruskal xây dựng cây khung nhỏ nhất bằng cách xét cạnh theo trọng số tăng dần. DSU giúp kiểm tra cạnh có nối hai thành phần khác nhau hay tạo chu trình:

1. Sắp xếp cạnh theo trọng số tăng dần.
2. Với cạnh (u,v), nếu find(u) != find(v), chọn cạnh và union(u,v).
3. Dừng khi đã chọn |V|-1 cạnh hoặc đã xét hết cạnh.

DSU làm phần kiểm tra/hợp nhất thành phần rất nhanh; chi phí sắp xếp cạnh thường là phần nổi bật trong độ phức tạp tổng thể.

## 21. Những điều DSU không làm

DSU trả lời câu hỏi về thành phần, không lưu đầy đủ cấu trúc kết nối ban đầu.

- Nếu hai đỉnh cùng tập, DSU không cho biết đường đi cụ thể giữa chúng.
- Nếu một cạnh bị xóa khỏi đồ thị, DSU không biết có cần tách thành phần hay không.
- Nếu muốn xóa một phần tử hoặc tách một tập, không có thao tác chuẩn đơn giản tương ứng.
- Nếu muốn liệt kê các phần tử trong một tập, cần duyệt hoặc duy trì metadata/cấu trúc bổ sung.
- Nếu đại diện thay đổi sau union, không nên dùng root làm ID nghiệp vụ bền vững.

Đây là lý do phải chọn cấu trúc theo thao tác chính của bài toán. DSU xuất sắc với hợp nhất và kiểm tra liên thông, nhưng không thay thế danh sách kề, cây tìm kiếm hoặc cấu trúc động có hỗ trợ xóa/tách.

## 22. Lỗi thường gặp

### Lỗi 1 — Nghĩ mọi nút đều trỏ thẳng tới gốc

Điều này chỉ đúng sau khi đường đi được nén hoặc với một cây rất phẳng. Bất biến cơ bản chỉ yêu cầu lần theo cha cuối cùng tới gốc.

### Lỗi 2 — Dùng một phần tử bất kỳ làm cha khi Union

Phải nối gốc của hai cây. Nối tùy ý có thể tạo chu trình hoặc làm sai biểu diễn thành phần.

### Lỗi 3 — Quên trường hợp hai phần tử đã cùng tập

Nếu find(a) == find(b), union không được nối một gốc vào chính nó hoặc giảm số thành phần.

### Lỗi 4 — Cho rằng gốc là phần tử nhỏ nhất

Gốc được chọn bởi heuristic union, không nhất thiết theo thứ tự khóa. Nếu cần giá trị nhỏ nhất, lưu metadata riêng.

### Lỗi 5 — Cập nhật size ở nút không phải gốc

Size chỉ có ý nghĩa tại gốc hiện tại. Sau khi nối một gốc làm con, hãy cập nhật size ở gốc mới.

### Lỗi 6 — Đếm số tập bằng số phần tử

Ban đầu số tập bằng số phần tử. Sau mỗi union thành công, số tập giảm một; cần biến components hoặc đếm gốc.

### Lỗi 7 — Nhầm Path Compression với Union

Path compression chỉ rút ngắn đường cha trong cùng cây. Nó không hợp nhất hai tập khác nhau.

### Lỗi 8 — Nhầm rank với chiều cao thật

Sau path compression, chiều cao cây có thể giảm nhưng rank không nhất thiết giảm. Rank là metadata heuristic, không phải số cạnh hiện tại tới lá sâu nhất.

### Lỗi 9 — Cho rằng mọi Find luôn O(1)

Bảo đảm gần hằng số là amortized khi kết hợp union by size/rank với path compression. Không nên mô tả mỗi lời gọi riêng lẻ là worst-case O(1).

### Lỗi 10 — Dùng DSU cho đồ thị có xóa cạnh động

DSU chuẩn xử lý hợp nhất thành phần, nhưng không dễ tách thành phần khi xóa cạnh. Bài toán dynamic connectivity cần cấu trúc/thuật toán khác.

## 23. Kiểm tra bất biến và bài tập

Khi kiểm tra một rừng cây cha, hãy xác minh:

1. Mọi phần tử có trong miền dữ liệu đều có một mục parent.
2. Mọi giá trị parent trỏ tới phần tử hợp lệ.
3. Mọi gốc tự trỏ.
4. Không có chu trình.
5. Mọi phần tử kết thúc ở đúng một gốc.
6. Số gốc khớp số thành phần.
7. Size tại mỗi gốc khớp số phần tử thực sự thuộc cây đó.

### Bài tập tự kiểm tra

**Bài 1 — Tìm đại diện.** Với parent = [0, 0, 1, 3, 3, 4], hãy tìm đại diện của các phần tử 2, 5 và đếm số tập.

**Bài 2 — Bất biến gốc.** Nếu parent[4] = 4, điều đó cho biết gì? Có thể kết luận phần tử 4 là tập đơn phần tử không?

**Bài 3 — Union.** Với parent = [0, 0, 2, 3], thực hiện union(1, 2) theo cách nối gốc thứ hai vào gốc thứ nhất. Viết mảng parent mới.

**Bài 4 — Union trùng tập.** Nếu find(0) == find(2), union(0,2) có làm số thành phần giảm không? Vì sao?

**Bài 5 — Cây lệch.** Một cây cha có n nút tạo thành một chuỗi. find ở nút sâu nhất cần bao nhiêu bước trong trường hợp xấu?

**Bài 6 — Union by size.** Một cây có 3 phần tử, cây kia có 5 phần tử. Gốc nào nên trở thành cha? Size mới là bao nhiêu?

**Bài 7 — Lập luận gấp đôi.** Vì sao union by size bảo đảm độ sâu của một phần tử tăng không quá floor(log₂ n) lần?

**Bài 8 — Rank.** Hai gốc cùng rank được hợp nhất. Rank gốc mới thay đổi thế nào? Nếu rank khác nhau thì sao?

**Bài 9 — Path compression.** Với đường X → Y → Z → R và R là gốc, sau find(X) có path compression, cha của X và Y có thể được cập nhật thế nào?

**Bài 10 — Phân biệt thao tác.** Vì sao path compression không làm số tập giảm?

**Bài 11 — Ứng dụng.** Một đồ thị có 7 đỉnh và sau khi xử lý cạnh còn 3 thành phần liên thông. DSU có bao nhiêu gốc?

**Bài 12 — Giới hạn.** Vì sao DSU chuẩn không thể xử lý việc xóa một cạnh bất kỳ bằng cách chỉ sửa một vài liên kết parent?

### Gợi ý đáp án chọn lọc

- **Bài 1:** 2 → 1 → 0, nên đại diện là 0; 5 → 4 → 3, đại diện là 3. Có hai tập với gốc 0 và 3.
- **Bài 2:** 4 là một gốc; chưa thể kết luận tập chỉ có 4 vì các nút khác có thể trỏ tới 4.
- **Bài 3:** find(1)=0, find(2)=2; nối 2 vào 0, mảng mới [0, 0, 0, 3].
- **Bài 4:** Không; hai phần tử đã cùng tập nên union không thay đổi rừng và số thành phần.
- **Bài 5:** Tối đa n-1 liên kết cha.
- **Bài 6:** Gốc cây 3 phần tử trở thành con của gốc cây 5 phần tử; size mới là 8.
- **Bài 7:** Mỗi lần độ sâu tăng, kích thước thành phần chứa phần tử ít nhất gấp đôi; kích thước không vượt n nên số lần tăng là logarithm.
- **Bài 8:** Nếu bằng nhau, rank gốc mới tăng 1; nếu khác nhau, nối rank thấp vào rank cao và rank không đổi.
- **Bài 9:** Cả X và Y có thể được nối thẳng tới R; gốc không thay đổi.
- **Bài 10:** Path compression chỉ thay đường cha trong cùng cây; số gốc không đổi.
- **Bài 11:** Có 3 gốc.
- **Bài 12:** Một cạnh có thể là cầu hoặc không; cần biết các đường kết nối còn lại. Parent forest không lưu đủ cấu trúc cạnh để xác định việc tách thành phần.

## 24. Ghi nhớ

DSU biểu diễn một phân hoạch bằng **rừng cây cha**: mỗi phần tử có một cha, gốc tự trỏ và đại diện cho toàn bộ tập chứa nó. find(x) lần theo cha tới gốc; hai phần tử cùng tập khi có cùng đại diện. union(a,b) tìm hai gốc rồi nối một gốc làm con của gốc kia; nếu hai gốc đã giống nhau thì không thay đổi phân hoạch. Nối tùy ý có thể tạo cây cao O(n), nên DSU thực tế dùng union by size hoặc rank để giới hạn chiều cao, kết hợp path compression để rút ngắn các đường đã truy cập. Với hai heuristic, chuỗi thao tác có chi phí khấu hao gần hằng số O(α(n)); đại diện vẫn chỉ là nhãn kỹ thuật có thể thay đổi sau hợp nhất.
