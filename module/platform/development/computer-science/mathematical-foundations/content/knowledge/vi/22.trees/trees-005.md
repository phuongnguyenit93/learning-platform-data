# Độ sâu, chiều cao, lá và nút trong

Cây là cấu trúc dữ liệu và mô hình toán học dùng để biểu diễn quan hệ phân cấp. Trong một cây có gốc, mỗi nút (node) có thể có nút cha và nhiều nút con. Để mô tả vị trí của một nút, ta dùng **độ sâu**; để mô tả khoảng cách xa nhất từ nút đó xuống phần cây bên dưới, ta dùng **chiều cao**. Các nút không có nút con được gọi là **nút lá**, còn nút có ít nhất một nút con là **nút trong**.

Những khái niệm này giúp xác định hình dạng cây, phân tích độ cân bằng và ước lượng số bước mà thuật toán cần thực hiện khi đi từ gốc đến một nút hoặc duyệt xuống các nhánh.

## 1. Cây có gốc và các thuật ngữ cơ bản

Một cây có gốc là cây trong đó ta chọn một nút làm **gốc** (root). Với mỗi nút khác gốc:

- **Nút cha** (parent) là nút đứng ngay trước nó trên đường đi từ gốc.
- **Nút con** (child) là nút có nút đang xét làm cha.
- **Tổ tiên** (ancestor) của một nút là các nút nằm trên đường từ gốc đến nút đó, không tính chính nó.
- **Hậu duệ** (descendant) là các nút nằm bên dưới nút đang xét.
- **Nút anh em** (sibling) là các nút có cùng nút cha.

Trong cây có gốc, gốc không có cha; mỗi nút còn lại có đúng một cha. Đường đi từ gốc đến một nút là duy nhất. Ta dùng số cạnh trên đường đi này để xác định độ sâu.

Ví dụ, cây sau có gốc là A:

~~~text
          A
        /   \
       B     C
      / \     \
     D   E     F
              / \
             G   H
~~~

Các nút B và C là con của A. D và E là con của B; F là con của C; G và H là con của F.

## 2. Độ sâu của một nút

**Độ sâu** (depth) của nút \(v\), ký hiệu \(\operatorname{depth}(v)\), là số cạnh trên đường đi duy nhất từ gốc \(r\) đến \(v\):

\[
\operatorname{depth}(v)=\operatorname{dist}(r,v).
\]

Theo quy ước này:

- Gốc có độ sâu 0.
- Mỗi nút con có độ sâu lớn hơn nút cha đúng 1.
- Các nút có cùng độ sâu nằm trên cùng một mức (level).

Nếu \(u\) là cha của \(v\), ta có:

\[
\operatorname{depth}(v)=\operatorname{depth}(u)+1.
\]

Trong ví dụ trên:

| Nút | Đường đi từ gốc | Độ sâu |
|---|---|---:|
| A | A | 0 |
| B | A → B | 1 |
| C | A → C | 1 |
| D | A → B → D | 2 |
| E | A → B → E | 2 |
| F | A → C → F | 2 |
| G | A → C → F → G | 3 |
| H | A → C → F → H | 3 |

Độ sâu cho biết một nút cách gốc bao xa. Nó không cho biết bên dưới nút đó còn bao nhiêu tầng.

## 3. Chiều cao của một nút

**Chiều cao** (height) của nút \(v\), ký hiệu \(\operatorname{height}(v)\), là số cạnh trên đường đi dài nhất từ \(v\) xuống một nút lá thuộc cây con có gốc tại \(v\).

\[
\operatorname{height}(v)
=\max_{\ell\text{ là lá thuộc cây con của }v}
\operatorname{dist}(v,\ell).
\]

Với nút lá, không có cạnh nào phải đi xuống nữa, nên chiều cao bằng 0:

\[
\operatorname{height}(v)=0
\quad\text{nếu }v\text{ là nút lá}.
\]

Với nút có ít nhất một con, chiều cao được tính từ chiều cao lớn nhất của các nút con:

\[
\boxed{
\operatorname{height}(v)
=1+\max_{u\text{ là con của }v}\operatorname{height}(u)
}.
\]

Công thức này có ý nghĩa trực tiếp: đi từ \(v\) xuống một nút con tốn một cạnh, sau đó đi tiếp theo nhánh sâu nhất của nút con đó.

### Tính chiều cao trong ví dụ

- D, E, G và H là nút lá, nên chiều cao của chúng bằng 0.
- F có hai con G và H, đều có chiều cao 0, nên chiều cao của F bằng \(1+\max(0,0)=1\).
- B có hai con D và E, nên chiều cao của B bằng 1.
- C có con F với chiều cao 1, nên chiều cao của C bằng 2.
- A có hai con B và C, nên chiều cao của A bằng \(1+\max(1,2)=3\).

| Nút | Chiều cao | Đường đi dài nhất xuống lá |
|---|---:|---|
| A | 3 | A → C → F → G (hoặc H) |
| B | 1 | B → D (hoặc E) |
| C | 2 | C → F → G (hoặc H) |
| D | 0 | D |
| E | 0 | E |
| F | 1 | F → G (hoặc H) |
| G | 0 | G |
| H | 0 | H |

## 4. Chiều cao của cây

**Chiều cao của cây có gốc** là chiều cao của nút gốc:

\[
\boxed{\operatorname{height}(T)=\operatorname{height}(r)}.
\]

Một cách nhìn tương đương là lấy độ sâu lớn nhất trong tất cả các nút:

\[
\boxed{
\operatorname{height}(T)
=\max_{v\in V}\operatorname{depth}(v)
}.
\]

Với cây ví dụ, các nút sâu nhất là G và H, có độ sâu 3. Do đó chiều cao của cây bằng 3.

Chiều cao thường được đo bằng số cạnh. Một số tài liệu hoặc hệ thống có thể đếm số nút trên đường đi thay vì số cạnh; khi đó giá trị chiều cao sẽ lớn hơn 1. Cần nêu rõ quy ước trước khi tính toán. Trong bài học này, độ sâu của gốc và chiều cao của nút lá đều bằng 0.

## 5. Nút lá và nút trong

Trong cây có gốc:

- **Nút lá** (leaf) là nút không có nút con.
- **Nút trong** (internal node) là nút có ít nhất một nút con.

Hai loại này phân chia toàn bộ các nút của một cây hữu hạn có gốc thành hai nhóm rời nhau. Một nút không thể vừa là lá vừa là nút trong.

Trong ví dụ:

- Các nút lá: D, E, G, H.
- Các nút trong: A, B, C, F.

Gốc cũng có thể là nút lá. Điều này xảy ra khi cây chỉ có một nút và không có cạnh nào. Ngược lại, nếu cây có nhiều nút thì gốc phải có ít nhất một nút con và do đó là nút trong.

### Phân biệt với cây không có gốc

Trong cây vô hướng chưa chọn gốc, cách gọi lá thường dựa trên bậc của nút:

- Nút có bậc 1 là lá.
- Nút có bậc từ 2 trở lên là nút trong.
- Với cây chỉ có một nút, nút duy nhất có bậc 0 và thường được xem là lá theo quy ước riêng.

Khi chọn một gốc cho cây vô hướng, ta định hướng các cạnh theo quan hệ cha–con. Khi đó định nghĩa lá theo nút con được áp dụng. Vì vậy, một nút có thể có bậc 1 trong cây vô hướng nhưng trở thành nút trong của cây có gốc nếu nó là gốc và có một nút con.

## 6. Mức, độ sâu và chiều cao liên hệ với nhau

Mức của một nút thường được đánh số bằng độ sâu của nó, với gốc ở mức 0. Tất cả các nút ở mức \(d\) đều cách gốc đúng \(d\) cạnh.

Độ sâu và chiều cao đo theo hai hướng khác nhau:

| Đại lượng | Điểm bắt đầu | Hướng đo | Câu hỏi được trả lời |
|---|---|---|---|
| Độ sâu của nút | Gốc | Từ trên xuống | Nút cách gốc bao nhiêu cạnh? |
| Chiều cao của nút | Nút đang xét | Từ dưới lên | Từ nút này xuống lá xa nhất còn bao nhiêu cạnh? |
| Chiều cao cây | Gốc | Từ gốc xuống sâu nhất | Đường đi từ gốc đến lá sâu nhất dài bao nhiêu cạnh? |

Với cây hữu hạn không rỗng, mọi nút có độ sâu bằng chiều cao cây đều là lá. Nếu một nút ở độ sâu lớn nhất mà còn con, cây sẽ có nút có độ sâu lớn hơn, trái với định nghĩa chiều cao cây.

Không nên cộng độ sâu và chiều cao của một nút rồi mặc nhiên xem kết quả luôn bằng chiều cao cây. Chiều cao của nút chỉ xét các hậu duệ của nó; nhánh sâu nhất toàn cây có thể nằm ở một nhánh khác.

## 7. Một số tính chất và cận cơ bản

Với cây hữu hạn có gốc và \(n\geq1\) nút:

- Có đúng \(n-1\) cạnh.
- Mỗi nút trừ gốc có đúng một nút cha.
- Mỗi nút là nút lá hoặc nút trong.
- Chiều cao cây bằng độ sâu lớn nhất.

Nếu cây là cây nhị phân, mỗi nút có nhiều nhất hai con. Với chiều cao \(h\) tính theo số cạnh và gốc ở độ sâu 0, số nút tối đa là:

\[
1+2+2^2+\cdots+2^h
=2^{h+1}-1.
\]

Vì vậy, nếu cây nhị phân có \(n\) nút thì:

\[
n\leq2^{h+1}-1.
\]

Suy ra:

\[
h\geq\left\lceil\log_2(n+1)\right\rceil-1.
\]

Đây là cận dưới cho chiều cao của cây nhị phân có \(n\) nút. Cây có chiều cao gần cận dưới này có thể chứa nhiều nút trên mỗi mức; cây lệch có chiều cao lớn hơn nhiều.

Ví dụ, cây nhị phân có 7 nút có thể có chiều cao 2 nếu có đủ các vị trí ở ba mức 0, 1 và 2. Nếu tất cả nút chỉ nối thành một chuỗi, chiều cao sẽ là 6.

## 8. Tính độ sâu, chiều cao và phân loại nút bằng duyệt cây

Ta có thể tính các đại lượng này trong một lần duyệt cây:

1. Duyệt từ gốc xuống để gán độ sâu cho từng nút.
2. Khi quay lui từ các nút con lên cha, tính chiều cao của nút cha từ chiều cao lớn nhất của các con.
3. Nếu nút không có con, ghi nhận đó là lá; nếu có ít nhất một con, ghi nhận đó là nút trong.

Với cây có gốc được biểu diễn bằng danh sách con, mã Python sau thực hiện DFS đệ quy:

~~~python
def analyze_tree(root, children):
    depth = {}
    height = {}
    leaves = []
    internal_nodes = []

    def dfs(node, current_depth):
        depth[node] = current_depth
        node_children = children.get(node, [])

        if not node_children:
            leaves.append(node)
            height[node] = 0
            return 0

        internal_nodes.append(node)
        child_heights = [
            dfs(child, current_depth + 1)
            for child in node_children
        ]
        height[node] = 1 + max(child_heights)
        return height[node]

    tree_height = dfs(root, 0)
    return depth, height, leaves, internal_nodes, tree_height


children = {
    "A": ["B", "C"],
    "B": ["D", "E"],
    "C": ["F"],
    "F": ["G", "H"],
}

depth, height, leaves, internal_nodes, tree_height = analyze_tree(
    "A", children
)

print("Depth:", depth)
print("Height:", height)
print("Leaves:", leaves)
print("Internal nodes:", internal_nodes)
print("Tree height:", tree_height)
~~~

Thuật toán giả định đầu vào là một cây có gốc hợp lệ: mỗi nút không phải gốc có đúng một cha, không có chu trình và mọi nút cần xét đều thuộc cây bắt đầu từ gốc. Mỗi nút được thăm một lần và mỗi cạnh được xét một lần, nên thời gian chạy là \(O(n)\). Các bảng lưu độ sâu, chiều cao và phân loại nút cần \(O(n)\) bộ nhớ; ngăn xếp đệ quy dùng thêm \(O(h)\) bộ nhớ với \(h\) là chiều cao cây.

Với cây rất sâu, độ sâu đệ quy có thể vượt giới hạn của ngôn ngữ hoặc môi trường chạy. Khi đó có thể dùng DFS lặp với ngăn xếp hoặc duyệt theo thứ tự hậu tố để tính chiều cao.

## 9. Ý nghĩa trong khoa học máy tính

Độ sâu, chiều cao, lá và nút trong xuất hiện trong nhiều cấu trúc:

- **Cây thư mục:** gốc là thư mục bắt đầu; độ sâu cho biết một thư mục hoặc tệp nằm qua bao nhiêu cấp; thư mục rỗng hoặc mục không có con có thể được xem là lá theo mô hình.
- **Cây cú pháp trừu tượng (AST):** nút trong biểu diễn phép toán hoặc cấu trúc có thành phần con; nút lá thường biểu diễn tên biến và hằng. Chiều cao cho biết mức lồng nhau sâu nhất của biểu thức.
- **Cây tìm kiếm:** độ sâu của nút biểu thị số bước từ gốc để đến nút đó. Chiều cao cây ảnh hưởng đến số bước trong trường hợp xấu nhất của thao tác tìm kiếm.
- **Cây quyết định:** nút trong biểu diễn phép kiểm tra hoặc quyết định tiếp theo; nút lá biểu diễn kết quả. Độ sâu của lá cho biết số quyết định cần thực hiện trên một nhánh.
- **Cây gọi hàm:** độ sâu biểu diễn mức lồng nhau của các lời gọi; chiều cao của cây lời gọi mô tả chuỗi lồng nhau dài nhất trong mô hình đang xét.

Đối với cây tìm kiếm nhị phân, thao tác tìm kiếm thường tốn \(O(h)\) thời gian vì mỗi bước đi xuống nhiều nhất một cạnh. Cây cân bằng có chiều cao \(O(\log n)\), trong khi cây lệch có thể có chiều cao \(O(n)\). Do đó, chiều cao là đại lượng quan trọng khi đánh giá hiệu năng của cấu trúc cây.

## 10. Lỗi thường gặp

- **Nhầm độ sâu với chiều cao:** độ sâu đo từ gốc đến nút; chiều cao đo từ nút xuống lá xa nhất.
- **Bắt đầu đếm cạnh từ 1:** theo quy ước trong bài, gốc có độ sâu 0 và lá có chiều cao 0.
- **Chỉ xem nút có từ hai con trở lên là nút trong:** trong cây có gốc, chỉ cần có ít nhất một con là nút trong.
- **Cho rằng gốc luôn là nút trong:** cây chỉ có một nút có gốc đồng thời là nút lá.
- **Dùng bậc của nút thay cho số con trong cây có gốc:** nút cha–con phụ thuộc vào gốc đã chọn; bậc trong cây vô hướng không luôn bằng số con.
- **Cho rằng chiều cao của một nút luôn cộng với độ sâu bằng chiều cao cây:** nhánh sâu nhất của cây có thể nằm ngoài cây con của nút đó.
- **Quên nêu quy ước đo bằng cạnh hay nút:** hai quy ước cho kết quả lệch nhau một đơn vị.

## 11. Bài tập tự kiểm tra

**Bài 1.** Trong cây ví dụ ở đầu bài, độ sâu của F và H lần lượt là bao nhiêu?

**Đáp án:** F có độ sâu 2 theo đường đi A → C → F; H có độ sâu 3 theo đường đi A → C → F → H.

**Bài 2.** Trong cùng cây, chiều cao của B và C lần lượt là bao nhiêu?

**Đáp án:** B có chiều cao 1 vì đường đi dài nhất xuống lá là B → D hoặc B → E. C có chiều cao 2 vì đường đi dài nhất là C → F → G hoặc C → F → H.

**Bài 3.** Một cây có gốc chỉ gồm một nút. Nút đó là lá hay nút trong? Độ sâu và chiều cao của nó bằng bao nhiêu?

**Đáp án:** Nút đó là lá vì không có con; độ sâu bằng 0 và chiều cao bằng 0.

**Bài 4.** Một cây nhị phân có chiều cao 3. Số nút tối đa của cây là bao nhiêu nếu chiều cao được tính theo số cạnh?

**Đáp án:**

\[
2^{3+1}-1=15.
\]

**Bài 5.** Một cây có 12 nút. Có bao nhiêu cạnh?

**Đáp án:** Cây có \(n-1=12-1=11\) cạnh.

**Bài 6.** Một cây tìm kiếm nhị phân có chiều cao 8. Trong trường hợp xấu nhất, đường đi từ gốc đến một nút có thể đi qua tối đa bao nhiêu cạnh?

**Đáp án:** Tối đa 8 cạnh, chính là chiều cao của cây.

Khi phân tích cây, hãy xác định gốc và quy ước đo trước. Sau đó tính độ sâu từ trên xuống, tính chiều cao từ dưới lên và phân loại lá với nút trong dựa trên số con. Các đại lượng này cung cấp nền tảng để mô tả cấu trúc cây và đánh giá chi phí của thuật toán làm việc trên cây.
