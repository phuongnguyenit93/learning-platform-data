# Cây có thứ tự, cây không thứ tự và rừng

**Cây** (*tree*) biểu diễn quan hệ phân cấp: mỗi nút có thể có các nút con và, trừ nút gốc, có một nút cha. Ví dụ, thư mục có thư mục con, tổ chức có các bộ phận cấp dưới, hay cú pháp chương trình có những biểu thức thành phần. Tuy nhiên, khi thiết kế cây, câu hỏi “nút nào là con của nút nào?” **chưa đủ**. Ta còn phải biết **thứ tự giữa các nút con có ý nghĩa hay không**, và dữ liệu gồm **một cây** hay **nhiều cây tách biệt**.

Bài này thuộc chương **Cây cơ bản** của mô-đun cấu trúc dữ liệu. Trọng tâm là phân biệt **cây có thứ tự** (*ordered tree*), **cây không thứ tự** (*unordered tree*) và **rừng** (*forest*), rồi liên hệ mô hình với bất biến, biểu diễn bộ nhớ, phép duyệt và độ phức tạp. Các khái niệm này là nền tảng trước khi học cây nhị phân, cây tìm kiếm, heap, trie và nhiều cấu trúc dựa trên quan hệ cha–con.

Sau bài học, bạn có thể:

1. Xác định khi nào thứ tự anh em là một phần của cấu trúc dữ liệu, khi nào không.
2. Mô tả rừng dưới dạng nhiều cây tách biệt và kiểm tra các bất biến về nút, cạnh, cha và gốc.
3. Biểu diễn cây có thứ tự bằng danh sách con, cây không thứ tự bằng một tập con, hoặc dùng **con đầu tiên – anh em kế tiếp** (*first-child/next-sibling*).
4. Duyệt cây và rừng, tính độ sâu/chiều cao, ghép hoặc tách cây mà không tạo chu trình hay nhiều cha.
5. Phân tích sự khác nhau về thứ tự kết quả, tính đúng đắn và chi phí thời gian/bộ nhớ.

## 1. Ôn mô hình cây có gốc

Trong bài này, trừ khi nói khác đi, “cây” là **cây có gốc** (*rooted tree*). Một cây có gốc hữu hạn gồm một tập nút không rỗng `V`, một nút đặc biệt `root` và các liên kết **cha → con**. Mỗi nút khác gốc có **đúng một cha**; từ gốc đi theo các cạnh xuống dưới sẽ tới được mọi nút; không có chu trình.

Ví dụ:

```text
                    A               ← gốc
                  /   \
                 B     C             ← các con của A
                / \     \
               D   E     F           ← lá

Các cạnh cha → con:
A → B, A → C, B → D, B → E, C → F.
```

Các khái niệm:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Gốc (root)** | Nút không có cha | A |
| **Cha (parent)** | Nút trực tiếp phía trên | B là cha của D |
| **Con (child)** | Nút trực tiếp phía dưới | D và E là con của B |
| **Anh em (siblings)** | Các nút có cùng cha | B và C |
| **Lá (leaf)** | Nút không có con | D, E, F |
| **Bậc ra của nút** | Số con trực tiếp của nút | A có 2 con; C có 1 |
| **Độ sâu (depth)** | Số cạnh từ gốc tới nút | depth(A)=0; depth(F)=2 |
| **Chiều cao (height)** | Số cạnh trên đường dài nhất từ nút tới lá hậu duệ | height(A)=2; height(D)=0 |
| **Cây con (subtree)** | Một nút cùng toàn bộ hậu duệ của nó | Cây con gốc B gồm B, D, E |

**Quy ước chiều cao:** ở đây chiều cao được đếm bằng **số cạnh**, nên một cây chỉ có một nút có chiều cao 0. Một số tài liệu đếm theo **số nút trên đường đi**, khi đó kết quả sẽ lớn hơn 1; khi làm bài cần ghi rõ quy ước.

Với cây có n nút, số cạnh luôn là:

\[
\boxed{|E|=n-1.}
\]

Vì mỗi nút không phải gốc có đúng một cạnh từ cha đi vào, và chỉ có một gốc, số cạnh đúng bằng n−1. Tính chất này cùng điều kiện liên thông/không chu trình giúp kiểm tra xem dữ liệu có thực sự là cây hay không.

### Có gốc khác với cây vô hướng

Trong lý thuyết đồ thị, một **cây vô hướng** là đồ thị vô hướng liên thông, không có chu trình. Tự nó **chưa chọn gốc**, nên chưa có khái niệm cha hay con. Chỉ sau khi chọn một đỉnh làm gốc, ta mới định hướng quan hệ từ cha xuống con.

Trong bài này, **cây có thứ tự và không thứ tự** chủ yếu được xét như **hai biến thể của cây có gốc**. Đừng nhầm “không thứ tự” với “không có gốc”: một cây không thứ tự vẫn có thể có gốc A, cha B và hậu duệ D rõ ràng.

## 2. Cây có thứ tự: vị trí giữa các con là dữ liệu

Một **cây có thứ tự** (*ordered rooted tree*, còn gọi là *plane tree* trong nhiều ngữ cảnh) là cây có gốc mà **danh sách các con của mỗi nút có thứ tự từ đầu tới cuối**. Hai cây chỉ khác vị trí anh em vẫn có thể là **hai cây có thứ tự khác nhau**.

Xét cùng các nút A, B, C, D, E, F:

```text
Cây T1:                              Cây T2:

         A                                    A
       /   \                                /   \
      B     C                              C     B
     / \     \                            /     / \
    D   E     F                          F     E   D

T1:
children(A) = [B, C]
children(B) = [D, E]
children(C) = [F]

T2:
children(A) = [C, B]
children(B) = [E, D]
children(C) = [F]
```

Hai cây trên có **cùng quan hệ cha–con**: A vẫn là cha của B và C; B vẫn là cha của D và E; C vẫn là cha của F. Nhưng T1 và T2 **khác nhau nếu thứ tự con có ý nghĩa**, vì con thứ nhất của A và của B không giống nhau.

Ta có thể định nghĩa cây có thứ tự bằng đệ quy:

> Một cây có thứ tự gồm một **gốc** và một **dãy có thứ tự** gồm không hoặc nhiều cây con có thứ tự.

Điều này có nghĩa **con thứ i** là một khái niệm hợp lệ. Các thao tác như “chèn con mới vào vị trí 2”, “đưa C lên trước B” hoặc “lấy con cuối cùng” đều có ngữ nghĩa xác định.

### Ví dụ ứng dụng

- **Cây cú pháp (AST):** trong biểu thức `a - b`, toán hạng trái và phải có vai trò khác nhau. Đảo chúng có thể đổi ý nghĩa biểu thức.
- **DOM của HTML:** thứ tự các phần tử con có thể ảnh hưởng thứ tự hiển thị và thứ tự đọc.
- **Dàn ý tài liệu:** mục 1, mục 2, mục 3 cần xuất hiện theo một trình tự.
- **Menu nhiều cấp:** vị trí mục con trên giao diện là một phần thông tin.

**Lưu ý:** “có thứ tự” ở đây nghĩa là **có vị trí trong danh sách anh em**, không nhất thiết là các giá trị khóa đã được **sắp tăng dần**.

## 3. Cây không thứ tự: chỉ cần tập các con

Một **cây không thứ tự** (*unordered rooted tree*) vẫn có gốc, quan hệ cha–con, nút lá và cây con. Điểm khác biệt là **không coi vị trí tương đối giữa các con của cùng một cha là thuộc tính ngữ nghĩa**.

Với gốc A và hai con B, C, ta chỉ quan tâm:

\[
\operatorname{children}(A)=\{B,C\}.
\]

Hai cách vẽ:

```text
        A                         A
       / \                       / \
      B   C                     C   B
```

được coi là **cùng một cấu trúc cây không thứ tự** nếu các nút, nhãn và quan hệ cha–con tương ứng không thay đổi. Ngược lại, trong một cây có thứ tự, `[B,C]` và `[C,B]` là hai dãy con khác nhau.

### Điều “không thứ tự” KHÔNG có nghĩa

- **Không có nghĩa là không có cấu trúc:** B và C vẫn có cha là A.
- **Không có nghĩa được bỏ qua quan hệ tổ tiên:** chuyển B từ dưới A sang dưới một nút khác sẽ đổi cây.
- **Không có nghĩa giá trị khóa không so sánh được:** nút vẫn có thể mang số hoặc chuỗi; chỉ là **không dùng thứ tự anh em làm thuộc tính logic**.
- **Không có nghĩa thứ tự duyệt trên máy là ngẫu nhiên hoàn toàn:** triển khai vẫn phải có một cách lưu các con; tuy nhiên thứ tự đó **không được xem là cam kết của mô hình**.

Ví dụ ứng dụng:

- **Cây phân cấp nhóm công việc** mà việc liệt kê các nhóm con trước/sau không thay đổi quan hệ tổ chức.
- **Cây phân loại chủ đề** khi thứ tự hiển thị không phải dữ liệu được quản lý.
- **Cây phân cấp quyền** khi quyền của một nhóm không phụ thuộc nhóm anh em đứng trước hay sau.

Một triển khai dùng `set` để lưu các con có thể hỗ trợ kiểm tra một nút có là con trực tiếp hay không tương đối nhanh trung bình, nhưng **không tự động bảo đảm tính đúng đắn của cây**: vẫn phải cấm một nút có hai cha và cấm tạo chu trình.

### Cây có thứ tự khác với cây tìm kiếm nhị phân

Đây là hai thuộc tính khác nhau:

| Khái niệm | Ràng buộc chính |
| --- | --- |
| **Cây có thứ tự (ordered tree)** | Các **vị trí con** được phân biệt: con thứ nhất, thứ hai, ... |
| **Cây tìm kiếm nhị phân (BST)** | Có quy tắc **so sánh khóa** giữa cây con trái, nút gốc và cây con phải |
| **Cây nhị phân** | Mỗi nút có tối đa hai vị trí **trái/phải**; thiếu con trái khác thiếu con phải |

BST thường dùng cây nhị phân với con trái/phải, nhưng **không phải mọi cây có thứ tự đều là BST**. Một cây có mười con được xếp theo thứ tự nhập liệu là cây có thứ tự hợp lệ, dù các giá trị không tăng dần. Cũng không thể suy từ chữ “ordered” rằng tìm theo khóa luôn O(log n): chiều cao và tính chất cân bằng là các vấn đề riêng.

## 4. Rừng: nhiều cây tách biệt

**Rừng** (*forest*) là một tập hợp các cây **không chia sẻ nút**, không có cạnh nối giữa các thành phần. Trong đồ thị vô hướng, định nghĩa tương đương là **đồ thị không có chu trình**; mỗi thành phần liên thông là một cây.

Với rừng các **cây có gốc**, ta xét mỗi thành phần đã chọn một gốc:

```text
          Cây 1              Cây 2          Cây 3

            A                  G               K
          /   \                |
         B     C               H
        / \     \
       D   E     F

Các gốc của rừng: [A, G, K]
Các thành phần:   {A,B,C,D,E,F}, {G,H}, {K}
```

**Cây một nút** như K vẫn là một cây hợp lệ trong rừng. **Rừng rỗng** (không có cây, không có nút) cũng thường được chấp nhận, dù ở mục 1 ta quy ước cây có gốc phải có ít nhất một nút.

Nếu một rừng có `n` nút và `r` cây (thành phần) không rỗng, tổng số cạnh là:

\[
\boxed{|E|=n-r.}
\]

Chứng minh: nếu cây thứ j có `n_j` nút thì nó có `n_j-1` cạnh. Cộng trên r cây:

\[
|E|=\sum_{j=1}^{r}(n_j-1)
=\left(\sum_{j=1}^{r}n_j\right)-r
=n-r.
\]

Ví dụ rừng trên có `n=6+2+1=9` nút và `r=3` gốc, nên `|E|=9-3=6` cạnh. Thật vậy, cây A có 5 cạnh, cây G có 1 cạnh, cây K có 0 cạnh.

### Rừng có thứ tự và rừng không thứ tự

Khi **các cây con bên trong mỗi cây có thứ tự**, ta vẫn cần làm rõ **các cây gốc trong rừng có thứ tự hay không**:

- **Rừng có thứ tự:** một **dãy** cây có gốc được xếp theo thứ tự, chẳng hạn `[T_A,T_G,T_K]`.
- **Rừng không thứ tự:** một **tập** các thành phần cây có gốc; đổi vị trí liệt kê các thành phần không đổi ngữ nghĩa.

Hai mức thứ tự này có thể được đặc tả độc lập. Chẳng hạn một hệ thống có nhiều dự án (không quan tâm thứ tự dự án) nhưng các bước trong từng dự án (quan tâm thứ tự công việc con). Khi thiết kế API, cần nói rõ thứ tự anh em **và** thứ tự các cây gốc có ý nghĩa hay không.

### Chọn gốc cho rừng vô hướng

Một đồ thị vô hướng không chu trình có thể có nhiều thành phần; đó là **rừng vô hướng**. Muốn biểu diễn theo dạng `parent/children`, phải **chọn một gốc cho mỗi thành phần**. Chọn gốc khác có thể làm thay đổi hướng quan hệ cha–con, dù các cạnh vô hướng ban đầu không đổi.

Vì vậy, đừng suy rằng một rừng vô hướng có một danh sách root duy nhất được xác định tự động. Danh sách gốc là một phần bổ sung của **mô hình rừng có gốc**.

## 5. Phân biệt các cấu trúc qua ví dụ

Xét dữ liệu gồm:

```text
           A                 H
         /   \               |
        B     C              I
       / \   / \
      D   E F   G
```

Ta có **một rừng gồm hai cây**, nếu A và H là hai gốc độc lập. Trong cây gốc A:

| Câu hỏi | Với cây có thứ tự, chẳng hạn [B,C] và [D,E] | Với cây không thứ tự |
| --- | --- | --- |
| B có là con của A không? | Có | Có |
| Con đầu tiên của A là ai? | B | Không phải thông tin logic được quy định |
| Đổi vị trí B và C có đổi cây? | Có, nếu vị trí con được lưu | Không, nếu quan hệ cha–con và nhãn giữ nguyên |
| Xóa cạnh A→B còn một cây không? | Không, còn hai thành phần nếu không nối lại | Giống như cây có thứ tự |
| Rừng có bao nhiêu thành phần? | 2 | 2 |
| Duyệt DFS có thứ tự cố định không? | Có thể cố định theo thứ tự children | Phải chọn một thứ tự phụ để thực thi |

**Điểm mấu chốt:** thứ tự anh em **không làm đổi số nút, số cạnh hay quan hệ tổ tiên**. Nó ảnh hưởng **ngữ nghĩa vị trí**, chuỗi duyệt, cách so sánh hai cây có thứ tự và cách tuần tự hóa cấu trúc.

## 6. Bất biến cấu trúc của cây và rừng

Dù dùng mảng hay con trỏ, một biểu diễn cây có gốc hoặc rừng có gốc phải giữ các quy tắc sau:

| Bất biến | Ý nghĩa | Nếu vi phạm |
| --- | --- | --- |
| **Mỗi cây đúng một gốc** | Gốc không có cha; mọi nút khác có đúng một cha | Có thể xuất hiện nút mồ côi hoặc nhiều gốc trong cùng thành phần |
| **Mỗi nút không phải gốc có một cha** | Không có hai đường độc lập từ gốc tới cùng nút | Cấu trúc không còn là cây thuần túy |
| **Không có chu trình** | Không thể đi từ nút về chính nó theo liên kết cha→con | Duyệt có thể lặp vô hạn |
| **Các thành phần rừng rời nhau** | Một nút không nằm đồng thời trong hai cây | Cấu trúc là DAG hoặc đồ thị chia sẻ nút, không còn rừng |
| **Thứ tự con nhất quán** | Với cây có thứ tự, mỗi danh sách children xác định vị trí duy nhất | Đổi thứ tự làm đổi dữ liệu logic |
| **Thông tin cha và con khớp nhau** | Nếu lưu cả parent và children, hai phía phải đồng bộ | Duyệt từ gốc và truy ngược parent cho kết quả mâu thuẫn |
| **Root set chính xác** | Mọi nút không có cha thuộc đúng một gốc của rừng | Bỏ sót thành phần hoặc ghi trùng gốc |

Ví dụ ba cấu hình sai:

```text
Sai 1 — Một nút có hai cha:       Sai 2 — Có chu trình:
A → C ← B                         A → B → C
                                   ↑       |
                                   └───────┘

Sai 3 — Cùng nút xuất hiện ở hai cây:
root A → X ← root B
```

Các cấu trúc trên có thể có ý nghĩa dưới dạng **đồ thị** hoặc **DAG**, nhưng không thỏa định nghĩa **rừng các cây có gốc** đang học. Nếu một tổ chức cho phép nhân viên có hai người quản lý trực tiếp, mô hình một nút một cha có thể không phù hợp; cần cân nhắc đồ thị có hướng.

### Cận cạnh là điều kiện cần nhưng chưa đủ

Một cấu trúc n nút, r “gốc dự kiến” và n−r cạnh **không tự động là rừng có gốc**. Vẫn cần kiểm tra tính không chu trình, tính liên thông của từng thành phần và số cha. Ví dụ, có thể tồn tại một chu trình ở một nhóm và một nút cô lập khác mà tổng số cạnh vẫn tình cờ bằng n−r theo giá trị r được báo cáo sai.

**Cách kiểm tra thực tế:** bắt đầu từ từng gốc, duyệt các nút với tập `visited`; nếu gặp một nút đã thăm trong một nhánh/nhóm không được phép, hoặc phát hiện parent không khớp, báo cấu trúc không hợp lệ. Cuối cùng, mọi nút trong miền được quản lý phải được thăm đúng một lần.

## 7. Các cách biểu diễn trong bộ nhớ

Một mô hình cây có thể có nhiều cách lưu vật lý. Chọn biểu diễn phải dựa trên các câu hỏi: có cần biết cha nhanh không, có cần chèn con theo vị trí không, có cần tìm con theo nhãn không, và thứ tự con có thuộc hợp đồng logic hay không?

### 7.1. Mỗi nút chứa một danh sách con

Đây là cách tự nhiên cho **cây có thứ tự**:

```text
Node:
    value
    children = [child_0, child_1, ..., child_(d-1)]
```

Với cây ở mục 1:

```text
A.children = [B, C]
B.children = [D, E]
C.children = [F]
D.children = E.children = F.children = []
```

Nếu `children` là **mảng động**, lấy con thứ i mất O(1) sau kiểm tra biên; thêm cuối thường O(1) **khấu hao**; chèn vào giữa d phần tử có thể phải dịch O(d). Nếu dùng **danh sách liên kết** để lưu anh em, chèn sau nút anh em đã biết có thể O(1) nhưng lấy con thứ i phải duyệt O(i).

Một **cây không thứ tự** vẫn có thể lưu các con trong list vì dễ lập trình. Khi đó, **vị trí trong list chỉ là chi tiết cài đặt**, không được đem ra làm tiêu chí bình đẳng hoặc quy định kết quả nếu hợp đồng không cam kết thứ tự.

### 7.2. Mỗi nút chứa một tập các con

Nếu thứ tự anh em không quan trọng, có thể dùng:

```text
Node:
    value
    children = {child_A, child_B, ...}
```

Tập hợp ngăn cùng một **định danh nút** xuất hiện hai lần trong nhóm con của **một cha**, nhưng không tự ngăn nút ấy thuộc tập con của **hai cha khác nhau**. Cấu trúc vẫn phải quản lý tính sở hữu và kiểm tra chu trình.

| Danh sách con | Tập các con |
| --- | --- |
| Phân biệt con thứ nhất, thứ hai, ... | Không cam kết con thứ i |
| Có thể chứa cùng tham chiếu hai lần nếu không kiểm tra | Loại trùng theo quy tắc bằng nhau/băm của phần tử |
| Duyệt theo thứ tự list | Duyệt theo thứ tự nội bộ của set, không nên coi đó là ngữ nghĩa |
| Chèn tại vị trí xác định được | Thêm/xóa thành viên, không có vị trí thứ tự |

**Cẩn thận với cách định nghĩa bằng nhau:** trong Python, nếu nút được hash/so sánh theo `value`, hai nút khác nhau cùng nhãn có thể bị xem là một phần tử trong set. Nếu cần phân biệt **định danh nút**, hãy dùng đối tượng có equality theo identity, ID duy nhất hoặc một mô hình định danh tường minh.

### 7.3. Con đầu tiên – anh em kế tiếp

Biểu diễn **first-child/next-sibling** chỉ cần **hai liên kết** tại mỗi nút:

- `first_child` trỏ tới con đầu tiên, hoặc null nếu không có con.
- `next_sibling` trỏ tới nút anh em kế tiếp, hoặc null nếu là nút con cuối cùng.

```text
Cây logic có thứ tự:

        A
      / | \
     B  C  D
    / \
   E   F

Các liên kết:
A.first_child = B
B.next_sibling = C
C.next_sibling = D
D.next_sibling = null

B.first_child = E
E.next_sibling = F
F.next_sibling = null
```

Để duyệt các con của A, bắt đầu ở `A.first_child` rồi đi theo `next_sibling` cho đến null. Với nút có d con, lấy **con thứ i** trong biểu diễn này thường phải đi qua O(i) liên kết anh em, khác với mảng con có truy cập chỉ số O(1).

Biểu diễn first-child/next-sibling giúp chuyển **cây tổng quát có thứ tự** sang hình thức có tối đa hai liên kết ra từ mỗi nút. Nhưng đó **không có nghĩa** cây tổng quát ban đầu trở thành **cây tìm kiếm nhị phân**: con trái/phải trong cách mã hóa này mang ý nghĩa “con đầu” và “anh em tiếp”, không phải quy tắc so sánh khóa.

**Rừng có thứ tự** cũng có thể được mã hóa bằng một chuỗi `next_sibling` giữa các gốc. Ví dụ `A.next_sibling=G`, `G.next_sibling=K` biểu diễn dãy các cây gốc `[A,G,K]`. Khi làm vậy, phải phân biệt rõ **sibling của một nút trong cây** và **liên kết nối các gốc rừng** theo ngữ cảnh.

Với cây không thứ tự, ta vẫn *có thể* chọn một thứ tự lưu tùy ý rồi mã hóa bằng two-pointer, nhưng thứ tự ấy **không trở thành thuộc tính ngữ nghĩa** của cây gốc.

### 7.4. Mảng cha và danh sách kề

Khi mỗi nút có một ID từ 0 tới n−1, có thể lưu:

```text
parent[i] = ID nút cha của i
parent[i] = -1 nếu i là gốc của một cây
```

Ví dụ rừng:

```text
ID:          0  1  2  3  4  5  6
Nhãn:        A  B  C  D  E  F  G
parent:     -1  0  0  1  1  2 -1

Cây A: A→{B,C}, B→{D,E}, C→{F}
Cây G: chỉ có G
```

Ưu điểm là tìm cha của nút i **O(1)** nếu parent được lưu theo chỉ số, và tìm gốc rừng bằng cách liệt kê các mục parent = −1. Nhưng mảng parent **không lưu sẵn thứ tự giữa các anh em**. Muốn tìm mọi con của A bằng cách quét toàn bộ mảng sẽ mất O(n) nếu chưa dựng chỉ mục ngược `children[A]`.

Đối với **rừng vô hướng** trước khi chọn gốc, ta thường có **danh sách kề** của một đồ thị không chu trình. Chọn một gốc mỗi thành phần và duyệt DFS/BFS để tạo parent sẽ biến nó thành rừng có gốc; thứ tự duyệt phụ thuộc danh sách kề và quy tắc xử lý các đỉnh.

### 7.5. So sánh biểu diễn

| Biểu diễn | Có giữ thứ tự anh em tự nhiên? | Tìm con thứ i | Tìm cha | Bộ nhớ metadata |
| --- | --- | --- | --- | --- |
| Nút + **mảng động children** | Có | O(1) khi có nút cha | Phải lưu thêm parent hoặc tìm từ gốc | Tổng tham chiếu con O(n), cộng sức chứa dự phòng |
| Nút + **set children** | Không mặc định | Không có phép toán con thứ i theo ngữ nghĩa | Cần parent riêng nếu muốn nhanh | O(n) tham chiếu/phần tử, thường thêm overhead băm |
| **First-child/next-sibling** | Có theo chuỗi anh em | O(i) | Cần parent riêng hoặc tìm | Hai liên kết mỗi nút, O(n) |
| **Parent array** | Không tự lưu | Cần dựng chỉ mục children hoặc quét O(n) | O(1) | Một mục parent mỗi nút, O(n) |
| **Danh sách kề vô hướng** | Thứ tự kề tùy biểu diễn | Không phải danh sách con trước khi chọn gốc | Không xác định khi chưa chọn gốc | O(n+e), với rừng e=n-r |

Tất cả các cách trên đều có thể lưu tổng cộng O(n) thông tin liên kết cho **một rừng hợp lệ** nếu không lãng phí quá mức, vì số cạnh là n−r. Tuy nhiên, chi phí cấp phát từng nút, hash set, capacity dự phòng và payload có thể khiến lượng bộ nhớ thực tế rất khác nhau.

## 8. Duyệt cây có thứ tự và rừng

**Duyệt** (*traversal*) là thăm các nút theo một quy tắc. Nếu cây có thứ tự, thứ tự con tạo ra một thứ tự kết quả xác định. Nếu cây không thứ tự, ta vẫn có thể chạy DFS/BFS, nhưng kết quả liệt kê phụ thuộc **thứ tự thực thi được chọn**; hai lần duyệt đúng có thể cho thứ tự liệt kê khác nhau.

Với cây:

```text
          A
        /   \
       B     C
      / \     \
     D   E     F
```

và giả định các con đọc từ trái sang phải:

| Cách duyệt | Quy tắc | Kết quả |
| --- | --- | --- |
| **DFS tiền thứ tự** (*preorder*) | Thăm nút trước rồi lần lượt từng cây con | A, B, D, E, C, F |
| **DFS hậu thứ tự** (*postorder*) | Thăm hết các cây con trước rồi thăm nút | D, E, B, F, C, A |
| **BFS theo mức** (*level-order*) | Thăm theo khoảng cách tính từ gốc | A, B, C, D, E, F |

**Không có định nghĩa inorder mặc định cho cây tổng quát có số con bất kỳ.** Duyệt *inorder* quen thuộc áp dụng trực tiếp cho **cây nhị phân** khi phân biệt hai vị trí trái/phải. Một bài toán cây n-nhánh có thể tự định nghĩa biến thể riêng, nhưng phải mô tả rõ.

### Duyệt một rừng

Với rừng có thứ tự `[T_A,T_G,T_K]`, có hai quy tắc BFS cần phân biệt:

1. **Duyệt riêng từng cây:** BFS trên T_A đến hết, rồi T_G, rồi T_K.
2. **BFS đa nguồn:** đưa tất cả gốc vào queue ngay từ đầu, thăm các gốc trước rồi mới tới các nút độ sâu 1 của từng cây.

Hai cách đều hợp lệ nếu được đặc tả rõ, nhưng có thể cho **thứ tự khác nhau**. Với DFS tiền thứ tự của một rừng có thứ tự, thường duyệt **hết cây thứ nhất**, rồi tới cây tiếp theo.

### Mã Python: tạo rừng và duyệt theo thứ tự con

Đoạn mã sau dùng `dataclass(eq=False)` để **hai đối tượng nút khác nhau vẫn được phân biệt theo identity**, kể cả khi có cùng nhãn. `children` là list: thứ tự phần tử trong list chính là thứ tự anh em.

```python
from collections import deque
from dataclasses import dataclass, field


@dataclass(eq=False)
class Node:
    label: str
    children: list["Node"] = field(default_factory=list)


# Cây thứ nhất: A(B(D,E), C(F))
d, e, f = Node("D"), Node("E"), Node("F")
b = Node("B", [d, e])
c = Node("C", [f])
a = Node("A", [b, c])

# Cây thứ hai và thứ ba.
h = Node("H")
g = Node("G", [h])
k = Node("K")
forest = [a, g, k]


def preorder_forest(roots):
    result = []
    for root in roots:  # Duyệt hết từng cây theo thứ tự gốc.
        stack = [root]
        while stack:
            node = stack.pop()
            result.append(node.label)
            # Stack LIFO: đưa con cuối vào trước để lấy con đầu trước.
            stack.extend(reversed(node.children))
    return result


def postorder_forest(roots):
    result = []
    for root in roots:
        stack = [(root, False)]
        while stack:
            node, expanded = stack.pop()
            if expanded:
                result.append(node.label)
            else:
                stack.append((node, True))
                for child in reversed(node.children):
                    stack.append((child, False))
    return result


def bfs_each_tree(roots):
    result = []
    for root in roots:
        pending = deque([root])
        while pending:
            node = pending.popleft()
            result.append(node.label)
            pending.extend(node.children)
    return result


def bfs_all_roots(roots):
    result = []
    pending = deque(roots)  # BFS đa nguồn, khác với BFS từng cây.
    while pending:
        node = pending.popleft()
        result.append(node.label)
        pending.extend(node.children)
    return result


print(preorder_forest(forest))
# ['A', 'B', 'D', 'E', 'C', 'F', 'G', 'H', 'K']

print(postorder_forest(forest))
# ['D', 'E', 'B', 'F', 'C', 'A', 'H', 'G', 'K']

print(bfs_each_tree(forest))
# ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'K']

print(bfs_all_roots(forest))
# ['A', 'G', 'K', 'B', 'C', 'H', 'D', 'E', 'F']
```

Với **rừng hợp lệ** có n nút, mỗi thuật toán trên thăm mỗi nút đúng một lần, nên có thời gian **O(n)**. Vì mỗi cây có n−1 cạnh và rừng có n−r cạnh, tổng số lượt xét con vẫn tuyến tính.

**Bộ nhớ phụ:** DFS dùng stack, có thể giữ O(n) tham chiếu trong trường hợp xấu; với DFS đệ quy, độ sâu lời gọi là O(h) theo chiều cao h. BFS dùng queue có thể giữ số nút của một mức (hoặc các gốc và mức đang xử lý), trường hợp xấu cũng O(n). Danh sách `result` lưu n nhãn, vì thế nếu tính **cả đầu ra**, mọi ví dụ trả list đều sử dụng thêm O(n) bộ nhớ.

### Kiểm tra chu trình khi dữ liệu chưa đáng tin

Các hàm duyệt trên **giả định đầu vào đã là rừng hợp lệ**. Nếu có chu trình hoặc một nút được tham chiếu ở nhiều cây, chúng có thể lặp lại nút hoặc không dừng. Khi nhận dữ liệu từ bên ngoài, hãy kiểm tra cấu trúc trước:

```python
def validate_forest(roots):
    seen = set()
    for root in roots:
        stack = [root]
        while stack:
            node = stack.pop()
            if node in seen:
                raise ValueError(
                    "Một nút bị lặp, có nhiều cha/gốc hoặc có chu trình"
                )
            seen.add(node)
            stack.extend(node.children)
    return len(seen)


print(validate_forest(forest))  # 9
```

Hàm kiểm tra này bảo đảm **không có nút lặp trong các đường đi từ tập gốc được cung cấp**, và kết thúc nếu cấu trúc là đồ thị hữu hạn có thể truy cập. Nó không tự phát hiện các nút **nằm ngoài mọi cây được liệt kê** khi chương trình còn lưu chúng ở một tập quản lý riêng. Muốn xác minh toàn bộ miền nút, phải so sánh số nút/ID đã thăm với tập nút dự kiến.

## 9. Thêm, tách, ghép cây và rừng

Thao tác cấu trúc thường thay đổi **liên kết cha–con**. Vì rừng không được có chu trình hoặc nút hai cha, mọi phép ghép/tách phải nêu rõ **điều kiện hợp lệ**.

### 9.1. Ghép nhiều cây dưới một gốc mới

Cho rừng có thứ tự `[T_A,T_G,T_K]`, tạo một nút mới R rồi đặt:

```text
          R
        / | \
       A  G  K
       |  |  |
    cây A G  K
```

Khi đó ta có **một cây có gốc R**, và `children(R)=[A,G,K]` theo thứ tự đã chọn. Với n nút ban đầu và r cây, cây mới có `n+1` nút và `(n+1)-1=n` cạnh: ta đã thêm **r cạnh** từ R đến r gốc cũ, đúng với `(n-r)+r=n`.

Mã minh họa:

```python
new_root = Node("R", list(forest))  # Sao chép danh sách gốc.
combined = [new_root]
print(preorder_forest(combined))
# ['R', 'A', 'B', 'D', 'E', 'C', 'F', 'G', 'H', 'K']
```

**Điều kiện:** nút R phải mới, không đang nằm trong các cây; các thành phần đầu vào không chia sẻ nút. Nếu không, thao tác có thể tạo chu trình hoặc nút có nhiều cha. Việc tạo danh sách `r` con để gắn vào R cần O(r) vị trí; **không phải sao chép toàn bộ n nút** nếu chỉ nối tham chiếu.

### 9.2. Bỏ gốc để thu được rừng

Nếu bỏ **nút gốc A** của một cây mà **giữ nguyên các cây con**, các con trực tiếp của A trở thành **các gốc mới** của một rừng:

```text
Trước:                         Sau khi loại A:

       A                           B          C
      / \                         / \          \
     B   C                       D   E          F
    / \   \
   D   E   F

Rừng có hai cây gốc B và C.
```

Nếu A có d con, thao tác này tạo d cây con. Trên một rừng có thêm các thành phần khác, bỏ gốc A của một thành phần sẽ **thay thành phần ấy bằng d cây con**. Số thành phần mới là `r-1+d` khi bỏ gốc của một thành phần trong rừng r cây.

Với **rừng có thứ tự**, các gốc mới thường giữ thứ tự ban đầu `children(A)`. Với rừng không thứ tự, thứ tự liệt kê B và C không mang ý nghĩa.

### 9.3. Cắt một cây con khỏi cha

Nếu muốn tách cây con gốc B khỏi cây A:

```text
Trước: A(B(D,E), C(F))

Sau khi bỏ liên kết A → B:

Thành phần 1: A(C(F))
Thành phần 2: B(D,E)
```

Một cây trở thành **hai cây**; các nút trong cây con B **không mất** và vẫn giữ quan hệ cha–con nội bộ. Nếu lưu `parent`, phải đặt `parent(B)=null`. Nếu lưu `children(A)` là list, cần xóa đúng vị trí B để không để tham chiếu cũ.

**Chi phí gỡ liên kết** phụ thuộc biểu diễn: nếu có cha A và vị trí B trong list, sửa phần tử có thể tốn O(degree(A)) do dịch các anh em sau B; nếu dùng danh sách liên kết và đã giữ nút đứng trước, gỡ có thể O(1). Nếu cần **tìm B** từ gốc mà không có chỉ mục, có thể phải duyệt O(n) trước khi gỡ.

### 9.4. Gắn một cây con dưới cha mới

Muốn chuyển cả cây con gốc B sang làm con của G:

1. Xác định B là gốc của cây cần di chuyển hoặc gỡ B khỏi cha cũ.
2. Kiểm tra G **không nằm trong cây con B**; nếu G là hậu duệ của B, gắn B dưới G sẽ tạo chu trình.
3. Kiểm tra B không đồng thời còn là con của một cha khác.
4. Thêm B vào nhóm con của G (với cây có thứ tự cần chọn **vị trí chèn**).
5. Nếu lưu parent/root set hoặc cache kích thước/chiều cao, cập nhật metadata liên quan.

Kiểm tra “G có là hậu duệ của B không?” có thể cần duyệt cây con B **O(k)** với k là số nút của cây con, nếu không duy trì chỉ mục tổ tiên. Vì vậy, **một lệnh gán con trỏ O(1) không đồng nghĩa toàn bộ thao tác di chuyển hợp lệ có chi phí O(1)**.

### 9.5. Xóa một nút bên trong cây có nhiều cách hiểu

Với nút B có hai con D, E, “xóa B” có thể mang nhiều ngữ nghĩa:

- **Xóa toàn bộ cây con B:** B, D, E cùng biến mất khỏi cấu trúc.
- **Xóa riêng B, đưa D và E thành con của A:** phải định nghĩa vị trí chèn D, E vào nhóm con của A nếu là cây có thứ tự.
- **Xóa riêng B, tách D và E thành các thành phần độc lập:** số cây của rừng thay đổi.

Không được cài đặt một trong ba lựa chọn mà không công bố rõ đặc tả, vì chúng giữ lại những nút khác nhau và ảnh hưởng khác nhau đến số thành phần, thứ tự và bộ nhớ.

## 10. So sánh hai cây và tuần tự hóa

Khi lưu hoặc truyền dữ liệu cây, “hai cây bằng nhau” là một câu hỏi cần có **đặc tả**. Có ít nhất ba cách hiểu thường gặp:

1. **Cùng đối tượng nút:** hai biến trỏ tới đúng một nút trong bộ nhớ. Đây là khái niệm **định danh** (*identity*).
2. **Cùng nhãn và cùng quan hệ cha–con:** có thể là hai bộ đối tượng khác nhau nhưng biểu diễn cùng phân cấp có nhãn.
3. **Cùng hình dạng cây, bỏ qua nhãn:** chỉ xét cấu trúc phân nhánh.

Trong **cây có thứ tự**, khi so sánh theo cấu trúc, **con thứ i** phải tương ứng với **con thứ i**. Trong **cây không thứ tự**, các nhóm con có thể được **ghép cặp theo một phép hoán vị** phù hợp, miễn giữ nguyên gốc, nhãn (nếu được xét) và cấu trúc cây con.

### Ví dụ đổi vị trí nhưng không đổi quan hệ cha–con

```text
Cây P:               Cây Q:

    A                     A
   / \                   / \
  B   C                 C   B
  |                         |
  D                         D

P.children(A) = [B,C]
Q.children(A) = [C,B]
```

Nếu xét **cây có thứ tự có nhãn**, P và Q **khác nhau** vì vị trí của B, C đã đổi. Nếu xét **cây không thứ tự có nhãn**, chúng **tương đương về cấu trúc**: A vẫn là cha B, C và B vẫn là cha D.

**Không nên chỉ so sánh tập nhãn.** Ví dụ cây A→B→C và cây A có hai con B,C đều có tập nhãn {A,B,C}, nhưng quan hệ cha–con khác nhau nên không cùng cây không thứ tự.

### Mã Python: chữ ký cấu trúc có xét nhãn

Với các nhãn chuỗi có thể so sánh, ta có thể xây một **chữ ký đệ quy** (*canonical representation*) từ cấu trúc cây:

```python
def canonical(node, ordered=True):
    child_forms = [canonical(ch, ordered) for ch in node.children]
    if not ordered:
        child_forms.sort()  # Không quan tâm thứ tự anh em.
    return (node.label, tuple(child_forms))


p = Node("A", [
    Node("B", [Node("D")]),
    Node("C"),
])
q = Node("A", [
    Node("C"),
    Node("B", [Node("D")]),
])

print(canonical(p, ordered=True) ==
      canonical(q, ordered=True))     # False
print(canonical(p, ordered=False) ==
      canonical(q, ordered=False))    # True
```

Hàm trên là **minh họa cho cây hữu hạn, không có chu trình và nhãn là chuỗi**, không phải bộ thuật toán tối ưu cho dữ liệu rất lớn. Với cây sâu, đệ quy có thể vượt giới hạn lời gọi; sắp xếp các chữ ký lồng nhau có chi phí so sánh đáng kể. Nếu chỉ muốn so sánh **hình dạng, bỏ nhãn**, có thể tạo chữ ký chỉ chứa cấu trúc con mà không lưu `node.label`.

Với **rừng không thứ tự**, còn phải bỏ qua thứ tự giữa các cây gốc. Một cách xây chữ ký logic là tính chữ ký không thứ tự cho từng cây rồi **sắp xếp tập các chữ ký gốc**; nếu có hai thành phần giống hệt nhau, cần giữ **cả hai lần xuất hiện**, không biến thành một set khử trùng.

### Tuần tự hóa cây có thứ tự

Một cách viết ngắn cho cây ở mục 1 là:

```text
A(B(D,E),C(F))
```

Khi truyền dữ liệu thực tế, cần tránh nhầm dấu phân cách trong nhãn và phải giữ cấu trúc bằng một định dạng rõ ràng. Ví dụ biểu diễn JSON lồng nhau cho cây có thứ tự:

```python
import json


def to_nested(node):
    return [
        node.label,
        [to_nested(child) for child in node.children],
    ]


encoded = json.dumps(
    [to_nested(root) for root in forest],
    ensure_ascii=False,
)
print(encoded)
# [["A", [["B", [["D", []], ["E", []]]], ["C", [["F", []]]]]],
#  ["G", [["H", []]]], ["K", []]]
```

**Định dạng này lưu thứ tự các cây gốc và thứ tự con**. Nếu đối tượng logic là một **rừng không thứ tự**, cùng dữ liệu có thể được ghi ra với một thứ tự list khác nhưng vẫn đại diện cùng rừng. Muốn file xuất ra **ổn định giữa các lần chạy**, cần quy tắc chuẩn hóa (ví dụ dựa vào nhãn/ID hoặc chữ ký cấu trúc), không dựa tùy tiện vào thứ tự duyệt của set.

Một vấn đề khác là **trùng nhãn**: hai nút có thể đều có nhãn “B”. Tuần tự hóa theo `label` vẫn thể hiện hai vị trí nút riêng trong cây lồng nhau, nhưng nếu muốn tham chiếu nút chính xác từ nơi khác, có thể cần **ID ổn định**. Nhãn hiển thị và định danh nút không nên bị đồng nhất một cách vô thức.

## 11. Phân tích thời gian và bộ nhớ

Đặt:

- `n`: tổng số nút trong cây hoặc rừng;
- `r`: số cây thành phần;
- `d`: số con của nút đang thao tác;
- `h`: chiều cao cây liên quan, tính theo số cạnh.

Đối với rừng hợp lệ, số cạnh `e=n-r`. Vì vậy, việc đi qua toàn bộ các nút và liên kết cha–con thường mất O(n) thời gian.

| Thao tác | Biểu diễn/giả định | Thời gian điển hình | Bộ nhớ phụ |
| --- | --- | --- | --- |
| Lấy gốc của một cây đã biết | Giữ tham chiếu root | **O(1)** | O(1) |
| Lấy con thứ i | `children` là mảng động và i hợp lệ | **O(1)** | O(1) |
| Lấy con thứ i | `first_child/next_sibling` | **O(i)** | O(1) |
| Thêm con cuối | Mảng động con còn chỗ hoặc tăng hình học | **O(1) khấu hao** | Có thể O(d) tạm thời khi mở rộng |
| Chèn con tại vị trí i | Mảng động cần dịch các con phía sau | **O(d)** trường hợp xấu | O(1) ngoài buffer |
| Kiểm tra một con trực tiếp | Hash set con, hash tốt | **O(1) trung bình/kỳ vọng** | O(1) |
| Tìm nút theo nhãn không có chỉ mục | Duyệt tất cả nút khi cần | **O(n)** trường hợp xấu | Theo kiểu duyệt |
| Duyệt DFS hoặc BFS toàn rừng | Rừng hợp lệ, mỗi cạnh xét một lần | **O(n)** | O(n) trường hợp xấu |
| Tính số nút của toàn rừng | Không lưu metadata | **O(n)** | Có thể O(n) |
| Đếm số cây thành phần | Đã giữ danh sách `roots` | **O(1)** nếu có sẵn length | O(1) |
| Ghép r cây dưới gốc mới | Tạo danh sách r tham chiếu con | **O(r)** | O(r) cho danh sách con |
| Tách cây con khi đã biết cha và vị trí | Gỡ một mục của mảng children | **O(d)** trường hợp xấu | O(1) ngoài buffer |
| Kiểm tra chuyển cây con không tạo chu trình | Không có chỉ mục tổ tiên | Có thể **O(k)** trên k nút cây con | Theo kiểu duyệt |

**Không nhầm O(1) sửa liên kết với O(1) toàn thao tác.** Nếu phải đi tìm cha, xác minh nút thuộc cây, phát hiện hậu duệ hoặc cập nhật các bộ đếm kích thước ở mọi tổ tiên, tổng chi phí có thể lớn hơn nhiều.

### Kích thước cây con và chiều cao

Một nút có thể lưu metadata `subtree_size` và `height`:

\[
\operatorname{subtree\_size}(v)
=1+\sum_{c\in children(v)}\operatorname{subtree\_size}(c).
\]

\[
\operatorname{height}(v)=
\begin{cases}
0, & \text{nếu }v\text{ không có con},\\
1+\max_{c\in children(v)}\operatorname{height}(c), & \text{ngược lại}.
\end{cases}
\]

Đối với một rừng, tổng số nút là tổng `subtree_size` ở các gốc; chiều cao lớn nhất của các thành phần là `max(height(root))` nếu rừng không rỗng. Với rừng rỗng, cần định nghĩa riêng giá trị chiều cao (thường không xác định hoặc dùng quy ước của ứng dụng).

**Đổi thứ tự các con không thay đổi kích thước hay chiều cao.** Nhưng thêm/cắt cây con có thể làm những metadata này thay đổi dọc theo đường tổ tiên; nếu cache chúng, phải cập nhật để tránh trả dữ liệu sai.

### Bộ nhớ biểu diễn

Một rừng có n nút và r cây có n−r liên kết cha–con. Biểu diễn `children` dùng danh sách ở mỗi nút lưu tổng cộng **n−r tham chiếu con**, cộng n đối tượng nút và metadata của từng danh sách. Do đó, lượng bộ nhớ mô hình thường là **O(n)** khi không tính payload có kích thước tùy ý, và khi phần capacity dự phòng được kiểm soát hợp lý.

Biểu diễn `first_child/next_sibling` dùng nhiều nhất hai tham chiếu liên kết tại mỗi nút, cũng O(n). Biểu diễn `parent[]` dùng n mục cha và một danh sách gốc. Một tập con dạng hash set có thể thêm nhiều bộ nhớ quản lý bảng băm; hiệu năng thực tế phụ thuộc số con mỗi nút và cách cấp phát.

**Không nên nói mọi biểu diễn cây đều O(1) bộ nhớ** chỉ vì một nút có ít con. Tổng số nút n vẫn có thể rất lớn, và dữ liệu ở các nút có thể chiếm nhiều byte hơn các liên kết.

## 12. Ứng dụng, lựa chọn cấu trúc và sai lầm thường gặp

### 12.1. Khi nào thứ tự anh em thực sự quan trọng?

| Ứng dụng | Dạng mô hình thường thích hợp | Lý do |
| --- | --- | --- |
| **Cây DOM / cấu trúc giao diện** | Cây có thứ tự | Thứ tự phần tử con có thể ảnh hưởng hiển thị, tương tác và accessibility |
| **Cây cú pháp biểu thức** | Cây có vị trí con xác định | Toán hạng trái/phải hoặc thứ tự đối số có thể làm thay đổi ý nghĩa |
| **Menu nhiều cấp** | Cây có thứ tự khi cần thứ tự hiển thị | Cần đưa mục lên/xuống và chèn theo vị trí |
| **Phân cấp nhóm/phòng ban** | Cây không thứ tự nếu thứ tự đồng cấp không quan trọng | Quan hệ cấp trên/cấp dưới mới là dữ liệu chủ đạo |
| **Thư mục và nhiều ổ đĩa** | Rừng có gốc; thứ tự con tùy hợp đồng | Có thể có nhiều gốc, mỗi thư mục có các mục con |
| **Danh sách kề của đồ thị** | Không tự động là cây | Một đỉnh có thể có nhiều đường tới và có chu trình |
| **Cấu trúc của heap nhị phân** | Cây nhị phân có vị trí trái/phải | Còn phải thỏa tính chất heap và điều kiện hình dạng riêng |

**Lưu ý về thư mục:** một hệ thống tệp có liên kết tượng trưng (*symbolic link*), hard link hoặc mount có thể tạo ra đồ thị tham chiếu phức tạp hơn cây đơn thuần. Mô hình rừng phù hợp nếu ta chỉ xét **cấu trúc phân cấp sở hữu/đường dẫn theo một quy ước đã chọn**, không tùy tiện lần theo mọi loại liên kết rồi giả định không có chu trình.

### 12.2. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng set nhưng yêu cầu con thứ i | Không có khái niệm vị trí thứ i đáng tin cậy | Dùng list hoặc xác định một thứ tự bổ sung |
| Dùng list nhưng so sánh hai cây không thứ tự theo vị trí | Coi hai cây tương đương thành khác nhau | So sánh theo quan hệ/canonicalization không phụ thuộc hoán vị con |
| Cho cùng một đối tượng Node vào children của hai cha | Tạo nhiều cha, phá mô hình cây | Chuyển quyền sở hữu, sao chép nút/cây hoặc dùng đồ thị nếu chủ ý chia sẻ |
| Gắn một nút làm con của hậu duệ nó | Tạo chu trình | Kiểm tra quan hệ tổ tiên trước khi nối |
| Quên loại nút gốc cũ khỏi roots khi gắn dưới cha | Danh sách gốc không còn đúng | Cập nhật root set cùng liên kết cha–con |
| Nhầm BST với cây có thứ tự | Áp đặt so sánh khóa khi không có yêu cầu | Tách ràng buộc vị trí con khỏi ràng buộc khóa |
| Đếm một rừng r cây như một cây đơn | Dùng nhầm n−1 cạnh | Rừng có n−r cạnh |
| Duyệt không có quy tắc trên unordered tree nhưng đòi output cố định | Kiểm thử thất bại vì thứ tự liệt kê khác nhau | Chọn thứ tự sắp xếp rõ hoặc so sánh kết quả không phụ thuộc thứ tự |
| Dùng inorder cho cây n-nhánh mà không định nghĩa | Kết quả không rõ nghĩa | Dùng preorder/postorder/BFS hoặc đặc tả inorder mở rộng |
| Tự động bỏ mọi nút lá khi xóa cha | Mất nhiều dữ liệu hơn đặc tả | Nêu rõ xóa cả subtree, thay cha hay tách thành rừng |
| Cho rằng tên/nhãn nút là định danh duy nhất | Gộp nhầm hai nút cùng nhãn | Dùng ID hoặc identity riêng khi cần |

### 12.3. Cây nhị phân là trường hợp cần phân biệt vị trí trái/phải

Một nút trong **cây nhị phân** có tối đa hai vị trí con: `left` và `right`. Hai cấu hình:

```text
   A              A
  /                \
 B                  B
```

**khác nhau** trong mô hình cây nhị phân: B nằm bên trái ở cấu hình thứ nhất và bên phải ở cấu hình thứ hai. Chỉ có “danh sách con gồm một phần tử B” là chưa đủ để phân biệt nếu không lưu **vị trí trái/phải** hoặc các ô trống.

Điều này làm rõ một điểm tinh tế: **cây nhị phân có thứ tự không chỉ có hai con khi đủ cả hai**, mà còn phân biệt **thiếu con trái** với **thiếu con phải**. Khi chuyển sang first-child/next-sibling, cần hiểu rằng **hai con trỏ mã hóa hai quan hệ khác**, không đơn giản thay thế tùy tiện các trường left/right của một cây nhị phân nghiệp vụ.

### 12.4. Checklist chọn mô hình

Trước khi quyết định dùng ordered tree, unordered tree hay forest, hãy trả lời:

1. **Có bao nhiêu gốc?** Một gốc duy nhất hay nhiều thành phần độc lập?
2. **Gốc đã được xác định chưa?** Nếu dữ liệu là đồ thị vô hướng không chu trình, phải chọn gốc cho mỗi thành phần khi cần parent/children.
3. **Vị trí anh em có mang ý nghĩa không?** Có cần đổi chỗ, chèn trước/sau, xuất file giữ thứ tự?
4. **Một nút có được nhiều cha không?** Nếu có, bài toán là DAG/đồ thị, không phải cây cơ bản.
5. **Cần thao tác nào nhanh nhất?** Lấy con thứ i, kiểm tra con trực tiếp, tìm cha, duyệt toàn bộ, cắt/ghép subtree?
6. **Nhãn và ID có khác nhau không?** Hai nút cùng nhãn có thể phải tồn tại độc lập.
7. **Khi xóa một nút, điều gì xảy ra với các con?** Xóa cả cây con, đưa con lên cha, hay tách các cây con thành rừng?
8. **Khi kết quả cần ổn định giữa các lần chạy, thứ tự được định nghĩa thế nào?** Không nên dựa vào thứ tự lặp vô tình của hash set.

## 13. Bài tập tự kiểm tra

### Bài 1 — Cùng quan hệ cha–con, khác thứ tự?

Cho cây P có gốc A, `children(A)=[B,C]`, `children(B)=[D]`. Cây Q có gốc A, `children(A)=[C,B]`, `children(B)=[D]`. Các nút cùng nhãn biểu diễn những vị trí tương ứng và không có con khác.

**Câu hỏi:** P và Q có được xem là cùng cây có thứ tự không? Cùng cây không thứ tự có nhãn không?

**Đáp án:** **Không cùng cây có thứ tự**, vì con thứ nhất của A khác nhau. **Cùng cây không thứ tự có nhãn**, vì vẫn có các quan hệ A→B, A→C và B→D.

### Bài 2 — Tính số cạnh của rừng

Một rừng vô hướng có 14 đỉnh và 4 thành phần liên thông, mỗi thành phần là cây. Rừng có bao nhiêu cạnh? Nếu một đồ thị không chu trình có 12 đỉnh và 9 cạnh thì có bao nhiêu thành phần?

**Đáp án:** Với `n=14, r=4`, có `e=n-r=10` cạnh. Với `n=12, e=9`, số thành phần là `r=n-e=3`. Công thức chỉ áp dụng khi dữ liệu thực sự là **rừng không có chu trình**.

### Bài 3 — Cha, gốc và độ sâu

Cho mảng cha:

```text
ID:       0  1  2  3  4  5  6
parent:  -1  0  0  1  1  2 -1
```

Hãy xác định các gốc, các con của nút 0, độ sâu nút 5 (đếm bằng số cạnh), số cây và số cạnh.

**Đáp án:** Gốc là **0 và 6**; con trực tiếp của 0 gồm **1 và 2**; đường đi tới 5 là 0→2→5 nên depth(5)=2. Có `n=7, r=2` nên `e=7-2=5` cạnh. **Mảng cha không tự lưu thứ tự** giữa con 1 và con 2.

### Bài 4 — Duyệt một cây có thứ tự

Cho cây:

```text
      A
    /   \
   B     C
  / \     \
 D   E     F
```

Hãy viết kết quả **preorder**, **postorder** và **BFS theo mức**, với thứ tự con từ trái sang phải.

**Đáp án:**

- Preorder: **A, B, D, E, C, F**.
- Postorder: **D, E, B, F, C, A**.
- BFS: **A, B, C, D, E, F**.

Nếu đây là cây không thứ tự và không có quy ước sắp con bổ sung, ba dãy trên chỉ là **một trong những thứ tự duyệt hợp lệ**, không nhất thiết là thứ tự duy nhất phải xuất ra.

### Bài 5 — BFS toàn rừng có một hay nhiều cách?

Rừng có thứ tự `[T_A,T_G]`, trong đó T_A có gốc A, hai con B,C và B có con D; T_G có gốc G và con H. Kết quả BFS nếu **duyệt hết từng cây** khác BFS nếu **cho tất cả gốc vào queue ban đầu** thế nào?

**Đáp án:**

- BFS từng cây: **A, B, C, D, G, H**.
- BFS đa nguồn: **A, G, B, C, H, D**.

Cả hai phù hợp với một **đặc tả tương ứng**. Tên “BFS trên rừng” một mình chưa đủ để suy ra một thứ tự xuất duy nhất.

### Bài 6 — First-child/next-sibling

Nút A có ba con có thứ tự `[B,C,D]`. Nút B có hai con `[E,F]`. Hãy viết các liên kết `first_child` và `next_sibling` cần thiết.

**Đáp án:**

```text
A.first_child = B
B.next_sibling = C
C.next_sibling = D
D.next_sibling = null

B.first_child = E
E.next_sibling = F
F.next_sibling = null
```

Các nút C, D, E, F không có con nên `first_child=null` ở những nút ấy. Nút A không có anh em trong cây độc lập nên `A.next_sibling=null`.

### Bài 7 — Bỏ gốc, đếm lại số thành phần

Rừng có ba thành phần gốc `[A,G,K]`, trong đó A có hai con trực tiếp B và C. Nếu **bỏ riêng nút A** và giữ nguyên hai cây con gốc B, C, các gốc mới là gì? Số thành phần thay đổi ra sao?

**Đáp án:** Với rừng có thứ tự, danh sách gốc mới có thể là **[B,C,G,K]** theo quy tắc thay A bằng các con của A. Số thành phần từ 3 tăng thành `3-1+2=4`. Các nút hậu duệ của B, C vẫn tồn tại.

### Bài 8 — Cắt một cây con

Cây `A(B(D,E),C(F))` được biểu diễn bằng các list con. Nếu cắt toàn bộ cây con gốc B ra khỏi A và giữ nguyên mọi nút, cấu trúc mới là gì? Có phải xóa ba nút B, D, E không?

**Đáp án:** Ta có **rừng hai cây**: `A(C(F))` và `B(D,E)`. Không có nút nào bị hủy nếu thao tác là **tách subtree**; chỉ bỏ cạnh A→B. Nếu có `parent(B)`, phải đặt nó về null và cập nhật danh sách gốc.

### Bài 9 — Nhận diện DAG thay vì cây

Hai gốc A và B đều có một liên kết tới **cùng một đối tượng nút X**. Cấu trúc này có là rừng có gốc hợp lệ không? Nếu nhãn X giống nhau nhưng là **hai đối tượng nút độc lập**, kết luận có thay đổi không?

**Đáp án:** Khi cùng một đối tượng X thuộc cả hai thành phần, **không phải rừng**, vì X có hai cha và hai cây chia sẻ nút. Nếu thực sự có **hai đối tượng X khác nhau**, mỗi nút chỉ thuộc một cây, cấu trúc có thể là rừng hợp lệ. **Giá trị nhãn trùng không đồng nghĩa nút trùng định danh**.

### Bài 10 — Không nhầm ordered tree với BST

Một nút chứa giá trị 50 và có ba con có thứ tự `[80,10,30]`. Cây đó có phải cây có thứ tự hợp lệ không? Có thể kết luận là cây tìm kiếm nhị phân không?

**Đáp án:** **Có**, một cây có thứ tự tổng quát có thể có ba con theo bất kỳ thứ tự nào đã quy định. **Không thể coi nó là BST**, vì BST có tối đa hai vị trí con trái/phải và phải thỏa ràng buộc so sánh khóa.

### Bài 11 — Chiều cao và thứ tự anh em

Cây có gốc A, hai con B,C; B có hai lá D,E; C không có con. Chiều cao của A bằng bao nhiêu nếu tính theo số cạnh? Nếu đổi `children(A)=[B,C]` thành `[C,B]` thì chiều cao có đổi không?

**Đáp án:** Đường dài nhất từ A tới D hoặc E có **2 cạnh**, nên height(A)=2. Đổi thứ tự anh em **không làm đổi chiều cao**, số nút, số cạnh hoặc quan hệ cha–con.

### Bài 12 — Chọn biểu diễn theo phép toán

Một trình soạn thảo tài liệu phải thường xuyên truy cập **mục con thứ i** của một phần và chèn mục mới vào vị trí bất kỳ; thứ tự các mục phải được lưu. Trong ba lựa chọn `children` dạng mảng động, `children` dạng hash set và first-child/next-sibling, lựa chọn nào hợp lý làm điểm khởi đầu?

**Gợi ý đáp án:** **Mảng động các con** là lựa chọn tự nhiên vì giữ thứ tự và truy cập theo chỉ số O(1). Chèn ở giữa có thể phải dịch O(d) phần tử, nhưng hash set không có vị trí thứ i, còn first-child/next-sibling thường phải duyệt O(i) để tới con theo chỉ số. Khi d rất lớn và chèn giữa liên tục, có thể cân nhắc cấu trúc lưu dãy con chuyên dụng hơn.

### Bài 13 — Rừng rỗng và nút đơn lẻ

Một rừng không có nút thì số cây, số cạnh là bao nhiêu? Nếu thêm một nút K không có con thành một cây độc lập, các đại lượng thay đổi thế nào?

**Đáp án:** Với rừng rỗng, `n=0, r=0, e=0` và công thức `e=n-r` vẫn đúng. Sau khi thêm K: `n=1, r=1, e=0`. K vừa là **gốc**, vừa là **lá**, chiều cao cây K bằng 0 theo quy ước đếm cạnh.

---

**Ghi nhớ:** **Cây có thứ tự** coi vị trí giữa các nút con là dữ liệu; **cây không thứ tự** chỉ cần quan hệ cha–con, không coi phép hoán vị anh em là thay đổi cấu trúc logic. **Rừng** gồm nhiều cây tách biệt, có thể có hoặc không có gốc và thứ tự giữa các thành phần theo đặc tả. Với rừng có n nút và r thành phần, **số cạnh là n−r**. Khi triển khai, hãy chọn biểu diễn phù hợp với thao tác, duy trì **một cha cho mỗi nút không phải gốc**, **không chu trình**, **không chia sẻ nút giữa các cây**, và nói rõ **thứ tự anh em có ý nghĩa hay không** trước khi duyệt, so sánh, ghép hoặc tách cây.
