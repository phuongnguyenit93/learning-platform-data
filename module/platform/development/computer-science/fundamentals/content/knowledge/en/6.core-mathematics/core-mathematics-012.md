# Đồ thị, đỉnh, cạnh, đường đi và quan hệ kết nối

Hãy tưởng tượng một nền tảng học tập có các bài “Logic”, “Thuật toán”, “Cấu trúc dữ liệu”, “Cơ sở dữ liệu”. Một số bài phải học trước các bài khác. Cùng lúc, hệ thống cần tìm những học viên kết nối với nhau trong nhóm học tập, hoặc xác định máy chủ nào còn liên lạc được khi một đường truyền bị ngắt. Các bài toán này trông khác nhau, nhưng đều có thể mô hình hóa bằng **đồ thị**: tập các đối tượng và tập các mối quan hệ giữa chúng.

Đồ thị (*graph*) xuất hiện trong toán học rời rạc, thuật toán tìm kiếm, định tuyến mạng, hệ điều hành, cơ sở dữ liệu, quản lý phụ thuộc và nhiều bài toán thực tế. Bài học thuộc chương **Toán học cốt lõi** của **COMPUTER_SCIENCE_FUNDAMENTALS**, nơi xây dựng nền tảng khoa học máy tính thông qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp.

Điểm quan trọng nhất: **có cạnh nối hai đối tượng** là một thông tin cục bộ; **có đường đi giữa hai đối tượng** là kết luận về một chuỗi quan hệ. Phân biệt hai điều này là nền tảng để suy luận về khả năng kết nối của cả hệ thống.

## 1. Sau bài học, bạn làm được gì?

1. Phát biểu đồ thị bằng đỉnh, cạnh và mô tả rõ **ý nghĩa** của mỗi cạnh trong bài toán.
2. Phân biệt đồ thị **vô hướng**, **có hướng**, **có trọng số**, đồ thị đơn và đa đồ thị.
3. Xác định đỉnh kề, bậc đỉnh, đường đi, đường đi đơn, chu trình, tính đạt tới và khoảng cách.
4. Nhận diện thành phần liên thông, tính liên thông của đồ thị vô hướng, **liên thông mạnh/yếu** của đồ thị có hướng.
5. Biểu diễn đồ thị bằng danh sách cạnh, danh sách kề hoặc ma trận kề và so sánh chi phí.
6. Giải thích nguyên tắc BFS, DFS, tìm đường ngắn nhất theo số cạnh và phát hiện thành phần liên thông.
7. Lập mô hình đồ thị cho một bài toán thực tế và chỉ ra các giả định ảnh hưởng đến kết quả.

## 2. Định nghĩa hình thức: đồ thị gồm những gì?

Một đồ thị ký hiệu là **`G = (V, E)`** với:

- **`V`** (*vertices*): tập các **đỉnh**, mỗi đỉnh đại diện cho một đối tượng, trạng thái hoặc thực thể.
- **`E`** (*edges*): tập các **cạnh**, mỗi cạnh thể hiện một quan hệ hoặc liên kết giữa các đỉnh.

Ví dụ, đối với mạng học viên, một đỉnh có thể là một mã học viên, một cạnh thể hiện “hai học viên cùng nhóm học”. Trong đồ thị môn học, một đỉnh có thể là một bài học, còn một cạnh có hướng thể hiện “bài trước là điều kiện tiên quyết của bài sau”.

### 2.1. Ví dụ xuyên suốt: mạng kết nối bảy máy

Xét mạng có bảy thiết bị ký hiệu `A, B, C, D, E, F, G`. Quan hệ “có liên kết trực tiếp” là **hai chiều**. Ta có:

```text
V = {A, B, C, D, E, F, G}
E = {{A,B}, {A,C}, {B,C}, {C,D}, {D,E}, {E,F}}
```

Vì đồ thị **vô hướng**, cạnh `{A,B}` giống `{B,A}`. Mỗi cạnh chỉ được tính một lần.

```mermaid
graph LR
    A((A)) --- B((B))
    A --- C((C))
    B --- C
    C --- D((D))
    D --- E((E))
    E --- F((F))
    G((G))
```

Hình có bảy đỉnh và sáu cạnh. Đỉnh `G` không có liên kết trực tiếp nào, nhưng vẫn **là một đỉnh của đồ thị**. Nếu chỉ lưu các cạnh và quên khai báo tập đỉnh, ta dễ làm mất những đỉnh cô lập.

Một số điều có thể đọc ngay:

- `A` và `B` là hai đỉnh **kề nhau** (*adjacent*) vì có cạnh trực tiếp.
- `A` và `D` không có cạnh trực tiếp, nhưng có **đường đi** `A → C → D`.
- `A` và `F` có đường đi `A → C → D → E → F`.
- `G` không có đường đi tới một đỉnh khác trong ví dụ này.
- `A, B, C` tạo thành một **chu trình**: `A → B → C → A`.

### 2.2. Đỉnh và cạnh không tự có ý nghĩa nghiệp vụ

Đặt tên “A” hay “B” không khiến chúng trở thành máy chủ, người dùng hoặc bài học. Ý nghĩa chỉ xuất hiện khi **người thiết kế gán cách diễn giải**:

| Bài toán | Đỉnh đại diện | Cạnh đại diện | Hướng của cạnh |
| --- | --- | --- | --- |
| Nhóm bạn học | Một học viên | Hai người là bạn với nhau | Thường vô hướng nếu tình bạn là quan hệ hai chiều |
| Theo dõi tài khoản | Một tài khoản | A theo dõi B | Có hướng: A → B |
| Đường giao thông | Một nút giao | Có đoạn đường nối hai nút | Một hoặc hai chiều tùy quy định |
| Tiên quyết bài học | Một bài học | Học A trước khi được học B | Có hướng: A → B |
| Mạng máy tính | Một thiết bị định tuyến | Có liên kết giao tiếp | Phụ thuộc mô hình; đôi khi các chiều có chi phí khác nhau |
| Phụ thuộc phần mềm | Một gói thư viện | Gói A cần gói B | Có hướng; phải ghi rõ quy ước hướng |

**Mô hình sai thì thuật toán đúng vẫn cho quyết định sai.** Trước khi chạy thuật toán, phải xác định quan hệ cạnh có đối xứng hay không, có thể bị trùng không và có thay đổi theo thời gian không.

## 3. Đồ thị vô hướng và có hướng

### 3.1. Đồ thị vô hướng (*undirected graph*)

Mỗi cạnh nối hai đỉnh mà không có chiều đi riêng. Cạnh được viết như một cặp **không xét thứ tự** `{u,v}`. Nếu `{A,B} ∈ E` thì A kề B và B cũng kề A.

Ví dụ mạng trên là đồ thị vô hướng. Đường đi `A → C → D` cũng có thể đi ngược thành `D → C → A` nếu không có ràng buộc khác. Tính kề **không** đồng nghĩa mọi thiết bị thực tế đều giao tiếp thành công: kết nối vật lý có thể bị chặn bởi chính sách hoặc lỗi tạm thời. Mô hình chỉ phản ánh những quan hệ ta đã cho vào E.

### 3.2. Đồ thị có hướng (*directed graph / digraph*)

Mỗi cạnh là một **cặp có thứ tự** `(u,v)`, thường vẽ `u → v`. Khi có cạnh `A → B`, **không** tự suy ra cạnh `B → A`.

Ví dụ đồ thị tiên quyết:

```mermaid
flowchart LR
    Logic["Logic"] --> Algorithms["Thuật toán"]
    Programming["Lập trình"] --> Algorithms
    Algorithms --> DataStructures["Cấu trúc dữ liệu"]
    DataStructures --> Databases["Ứng dụng dữ liệu"]
```

Ta quy ước `X → Y` nghĩa là **phải hoàn thành X trước khi bắt đầu Y**. Theo quy ước này, “Logic” và “Lập trình” đều là các điều kiện tiên quyết cho “Thuật toán”, còn “Ứng dụng dữ liệu” phụ thuộc gián tiếp vào chúng qua những cạnh khác.

Nếu chọn quy ước cạnh “Y phụ thuộc vào X”, chiều có thể được viết ngược lại trong một hệ thống khác. **Luôn mô tả hướng cạnh bằng một câu** trước khi dùng thuật toán.

### 3.3. Đồ thị hỗn hợp, vòng khuyên và đa cạnh

Cách định nghĩa `E` còn phụ thuộc loại đồ thị:

- **Đồ thị đơn vô hướng** (*simple undirected graph*): không có cạnh từ đỉnh về chính nó và không có hai cạnh trùng nối cùng một cặp đỉnh.
- **Vòng khuyên** (*self-loop*): cạnh từ một đỉnh tới chính nó, chẳng hạn `(A,A)`. Nó có thể được cho phép trong một số mô hình.
- **Đa đồ thị** (*multigraph*): cho phép nhiều cạnh nối cùng một cặp đỉnh, ví dụ hai tuyến xe buýt độc lập cùng nối hai trạm.
- **Đồ thị có hướng** có thể chứa cạnh `A → B` và `B → A` như **hai cạnh riêng**.

Trong phần ví dụ mạng bảy thiết bị, ta dùng **đồ thị đơn vô hướng**. Điều này giúp định nghĩa bậc, số cạnh, danh sách kề và BFS nhất quán. Nếu bài toán có nhiều tuyến đường giữa hai điểm, một `set` chỉ lưu cặp đỉnh có thể **làm mất thông tin** về từng tuyến; khi đó cần cấu trúc lưu mã cạnh và thuộc tính riêng.

## 4. Các khái niệm cục bộ: kề, cạnh tới và bậc đỉnh

Với đồ thị vô hướng, hai đỉnh `u` và `v` là **kề nhau** nếu có cạnh `{u,v}`. Cạnh đó gọi là cạnh **liên thuộc** (*incident*) với cả hai đỉnh.

**Bậc đỉnh** (*degree*), ký hiệu `deg(v)`, là số cạnh liên thuộc với đỉnh v. Với một vòng khuyên trong đồ thị vô hướng, vòng khuyên đóng góp **2** vào bậc theo quy ước chuẩn.

Đối với ví dụ mạng bảy thiết bị:

| Đỉnh | Các đỉnh kề | Bậc |
| --- | --- | --- |
| A | B, C | 2 |
| B | A, C | 2 |
| C | A, B, D | 3 |
| D | C, E | 2 |
| E | D, F | 2 |
| F | E | 1 |
| G | Không có | 0 |

**Đỉnh cô lập** (*isolated vertex*) có bậc 0, như G. **Đỉnh lá** hay **đỉnh treo** trong đồ thị đơn vô hướng có bậc 1, như F.

### 4.1. Định lý bắt tay (*handshaking lemma*)

Trong một đồ thị vô hướng hữu hạn, **tổng bậc các đỉnh bằng hai lần số cạnh**:

```text
Σ deg(v) = 2m, với m là số cạnh và v duyệt qua các đỉnh.
```

Giải thích: mỗi cạnh vô hướng có hai đầu; khi cộng bậc tại tất cả đỉnh, mỗi cạnh được tính hai lần. Với đồ thị ví dụ:

```text
2 + 2 + 3 + 2 + 2 + 1 + 0 = 12 = 2 × 6
```

Một hệ quả: **số đỉnh có bậc lẻ trong đồ thị vô hướng hữu hạn luôn chẵn**. Ở ví dụ, C có bậc 3 và F có bậc 1, đúng là hai đỉnh bậc lẻ.

### 4.2. Bán bậc trong và bán bậc ngoài

Trong đồ thị có hướng:

- **Bán bậc ra** `outdeg(v)`: số cạnh đi **ra** từ v.
- **Bán bậc vào** `indeg(v)`: số cạnh đi **vào** v.

Nếu đồ thị có các cạnh `A → B`, `A → C`, `C → B` thì:

| Đỉnh | Bán bậc ra | Bán bậc vào |
| --- | --- | --- |
| A | 2 | 0 |
| B | 0 | 2 |
| C | 1 | 1 |

Tổng mọi bán bậc ra bằng tổng mọi bán bậc vào, và đều bằng **số cạnh có hướng**:

```text
Σ outdeg(v) = Σ indeg(v) = m
```

Quan hệ này hữu ích khi kiểm tra dữ liệu đồ thị được nhập từ tệp hoặc cơ sở dữ liệu: nếu số cạnh đếm theo đầu vào không khớp tổng đầu ra thì có thể đã ghi thiếu hoặc ghi trùng.

## 5. Đường đi: từ quan hệ trực tiếp đến khả năng kết nối

**Bước đi** (*walk*) trong đồ thị là một dãy đỉnh mà mỗi cặp đỉnh liên tiếp có cạnh phù hợp. Với đồ thị có hướng, cạnh phải đi **đúng chiều**.

Ví dụ:

```text
A → B → C → D
```

Trong đồ thị vô hướng ở phần 2, dãy này hợp lệ vì các cạnh A–B, B–C và C–D đều tồn tại.

Các thuật ngữ có khác biệt:

| Khái niệm | Quy tắc | Ví dụ từ đồ thị mạng |
| --- | --- | --- |
| **Walk** (bước đi) | Đỉnh và cạnh có thể lặp, miễn các bước hợp lệ. | `A → B → A → C` |
| **Trail** (đường đi không lặp cạnh) | Không sử dụng một cạnh quá một lần; có thể lặp đỉnh. | `A → B → C → A` |
| **Simple path** (đường đi đơn) | Không lặp đỉnh; ngoại lệ tên gọi chu trình được xét riêng. | `A → C → D → E → F` |
| **Cycle** (chu trình) | Bắt đầu và kết thúc ở cùng đỉnh; không lặp các đỉnh ở giữa trong chu trình đơn. | `A → B → C → A` |

Trong tài liệu thuật toán, từ “path” đôi khi được dùng cho *walk*, đôi khi hàm ý *simple path*. Để tránh hiểu khác nhau, bài này nói rõ **đường đi đơn** khi yêu cầu không lặp đỉnh. Một số tài liệu dùng “đường đi” cho trail; điều quan trọng là nhất quán về điều kiện lặp cạnh và lặp đỉnh.

### 5.1. Độ dài đường đi

Trong **đồ thị không trọng số**, độ dài một đường đi thường là **số cạnh** đã đi qua:

```text
A → C → D → E → F
```

Đường này gồm **4 cạnh** và **5 đỉnh**. Không được nhầm “số đỉnh trên đường” với “số cạnh của đường”.

Đường đi từ một đỉnh đến **chính nó** có thể có độ dài 0 (đường đi tầm thường gồm một đỉnh). Điều này khác với một chu trình độ dài dương trở về chính đỉnh đó.

Trong đồ thị có trọng số, **chi phí đường đi** thường bằng tổng trọng số các cạnh; nó không nhất thiết bằng số cạnh. Chẳng hạn, một tuyến đi qua hai đoạn đường có tổng thời gian nhỏ hơn tuyến chỉ qua một đoạn nhưng rất tắc.

### 5.2. Tính đạt tới (*reachability*)

Đỉnh `v` được gọi là **đạt tới được từ `u`** nếu tồn tại một đường đi hợp lệ từ u đến v.

Trong đồ thị mạng vô hướng:

- F đạt tới được từ A, vì `A → C → D → E → F`.
- G không đạt tới được từ A, vì không tồn tại chuỗi cạnh nối từ A sang G.

Trong đồ thị **có hướng**, “u đạt tới được v” không nhất thiết suy ra “v đạt tới được u”. Đây là một khác biệt quan trọng với đồ thị vô hướng.

### 5.3. Khoảng cách và đường đi ngắn nhất

**Khoảng cách** `d(u,v)` trong đồ thị không trọng số thường được định nghĩa là **số cạnh ít nhất** của một đường đi từ u tới v. Nếu không có đường đi, quy ước toán học thường lấy `d(u,v)=∞`; trong lập trình có thể trả `None` hoặc một trạng thái “không đạt tới”.

Với đồ thị mạng:

```text
d(A, A) = 0
d(A, B) = 1
d(A, D) = 2       qua A → C → D
d(A, F) = 4       qua A → C → D → E → F
d(A, G) = ∞       không có đường đi
```

Có thể có **nhiều đường ngắn nhất** cùng độ dài. Đề bài phải nói rõ cần *một* đường bất kỳ hay *tất cả* các đường ngắn nhất; liệt kê tất cả có thể tốn nhiều tài nguyên hơn đáng kể so với tìm một đường.

## 6. Liên thông của đồ thị vô hướng

Một đồ thị vô hướng là **liên thông** (*connected*) nếu **mọi cặp đỉnh** đều có đường đi nối với nhau. Nếu tồn tại hai đỉnh không có đường đi, đồ thị **không liên thông**.

Ví dụ mạng gồm bảy đỉnh không liên thông vì G cô lập. Ta có hai **thành phần liên thông** (*connected components*):

```text
Thành phần 1: {A, B, C, D, E, F}
Thành phần 2: {G}
```

Mỗi thành phần là một nhóm đỉnh **liên thông cực đại**: mọi cặp đỉnh trong nhóm có đường đi; không thể thêm một đỉnh bên ngoài mà vẫn giữ tính liên thông đó. Các thành phần **không giao nhau**, và hợp của chúng là toàn bộ tập đỉnh.

### 6.1. Khi gỡ một cạnh

Trong ví dụ, cạnh C–D là một **cầu** (*bridge*): nếu xóa cạnh đó, thành phần {A,B,C,D,E,F} tách thành {A,B,C} và {D,E,F}. Toàn bộ đồ thị khi đó có **ba** thành phần:

```text
{A, B, C}   {D, E, F}   {G}
```

Cạnh A–B **không** là cầu vì sau khi xóa nó vẫn có đường đi A–C–B. Kết nối dự phòng làm giảm khả năng một lỗi đơn lẻ chia tách mạng.

**Đỉnh khớp** (*articulation point*) là đỉnh mà việc xóa nó **cùng các cạnh liên thuộc** làm tăng số thành phần liên thông. Trong ví dụ, C là đỉnh khớp: xóa C sẽ tách {A,B} khỏi {D,E,F}, trong khi G vốn đã cô lập. Khái niệm cầu và đỉnh khớp thường dùng khi đánh giá điểm dễ bị gián đoạn trong mạng.

### 6.2. Cây và rừng

**Cây vô hướng** (*tree*) là đồ thị vô hướng **liên thông và không có chu trình**. Nếu một cây có `n ≥ 1` đỉnh, nó có đúng **`n - 1` cạnh**, và giữa mọi hai đỉnh tồn tại đúng một đường đi đơn.

**Rừng** (*forest*) là đồ thị vô hướng **không có chu trình**, mỗi thành phần liên thông của nó là một cây.

Đồ thị mạng ban đầu **không phải cây** vì có chu trình A–B–C–A và có đỉnh cô lập G. Nếu chỉ xét thành phần A–F và xóa cạnh A–B, phần còn lại liên thông, không còn chu trình và có 6 đỉnh, 5 cạnh: đó là một cây.

Một **cây khung** (*spanning tree*) của một đồ thị vô hướng liên thông là cây chứa **toàn bộ đỉnh** của đồ thị đó và chỉ dùng các cạnh vốn có. Một đồ thị không liên thông không có cây khung cho tất cả đỉnh; nó có thể có **rừng khung** (*spanning forest*).

## 7. Liên thông yếu, liên thông mạnh trong đồ thị có hướng

Không nên áp dụng nguyên xi khái niệm “liên thông” của đồ thị vô hướng cho đồ thị có hướng.

- **Đạt tới có hướng:** v đạt tới được từ u nếu có đường đi theo chiều mũi tên từ u đến v.
- **Liên thông mạnh** (*strongly connected*): với **mọi** cặp đỉnh u, v, có cả đường u → v **và** v → u.
- **Liên thông yếu** (*weakly connected*): nếu bỏ hướng của tất cả cạnh thì đồ thị thu được là liên thông.

Xét đồ thị:

```mermaid
flowchart LR
    A((A)) --> B((B))
    B --> C((C))
    C --> A
    C --> D((D))
    D --> E((E))
    E --> D
```

Ta có thể đi từ A tới E theo A→B→C→D→E, nhưng **không thể** đi từ E về A vì không có cạnh hướng từ nhóm D,E về nhóm A,B,C.

Các **thành phần liên thông mạnh** (*strongly connected components*, SCC) là:

```text
{A, B, C}
{D, E}
```

Nếu bỏ hướng, cả năm đỉnh liên thông: đây là một thành phần liên thông yếu. Một SCC là nhóm đỉnh cực đại mà mọi cặp đỉnh trong nhóm đều đạt tới được **theo cả hai chiều**.

Khi nói “mọi máy có thể liên lạc”, phải xác định yêu cầu là **có đường đi một chiều**, **đường đi hai chiều**, hay chỉ **có liên kết nếu bỏ hướng**. Trong hệ thống thực, các hướng có thể khác nhau do phân quyền hoặc cấu hình mạng.

## 8. Mô hình đồ thị có trọng số

Đồ thị có trọng số (*weighted graph*) gán cho mỗi cạnh một giá trị, chẳng hạn **độ dài**, **chi phí**, **thời gian**, **băng thông** hoặc **độ rủi ro**. Ký hiệu tổng quát:

```text
G = (V, E, w)
w: E → một miền giá trị
```

Chẳng hạn đường có trọng số:

```mermaid
graph LR
    A((A)) ---|2| B((B))
    A ---|5| C((C))
    B ---|1| C
    B ---|6| D((D))
    C ---|2| D
```

Từ A đến D có một số đường:

| Đường | Tổng trọng số | Số cạnh |
| --- | --- | --- |
| A → B → D | 2 + 6 = 8 | 2 |
| A → C → D | 5 + 2 = 7 | 2 |
| A → B → C → D | 2 + 1 + 2 = **5** | 3 |

Nếu mục tiêu là **ít cạnh nhất**, đường hai cạnh có thể tối ưu. Nếu mục tiêu là **trọng số nhỏ nhất**, đường ba cạnh A→B→C→D là tối ưu trong đồ thị này.

**Không phải mọi trọng số đều cộng được**: một đường truyền có băng thông tổng thể thường bị giới hạn bởi **nút thắt** (cạnh nhỏ nhất trên đường), không phải tổng băng thông. Phải xác định hàm chi phí cần tối ưu trước khi chọn thuật toán.

### 8.1. Chọn thuật toán đường đi theo đặc điểm bài toán

| Bài toán | Công cụ phổ biến | Điều kiện hoặc lưu ý |
| --- | --- | --- |
| Ngắn nhất theo **số cạnh**, mọi cạnh cùng chi phí | **BFS** | Đồ thị không trọng số hoặc coi mọi cạnh có chi phí bằng 1. |
| Ngắn nhất theo **tổng trọng số không âm** | **Dijkstra** | Không dùng Dijkstra tiêu chuẩn khi có trọng số âm. |
| Ngắn nhất với **trọng số âm** | **Bellman–Ford** | Có thể phát hiện chu trình âm đạt tới được làm bài toán không có độ dài tối ưu hữu hạn cho các đích bị ảnh hưởng. |
| Liên thông hoặc đạt tới | **BFS / DFS** | Tuân thủ hướng cạnh; không đòi hỏi trọng số. |
| Liên thông mạnh trong đồ thị có hướng | **Tarjan / Kosaraju** | Dùng chiều cạnh; không thể chỉ đếm thành phần vô hướng. |
| Đường đi tối thiểu để kết nối tất cả đỉnh trong đồ thị vô hướng có trọng số | **Cây khung nhỏ nhất** (Prim/Kruskal) | Mục tiêu khác với tìm đường ngắn nhất giữa hai đỉnh. |

Chọn thuật toán dựa vào **mục tiêu và giả định**. Tìm đường ngắn nhất trên bản đồ còn cần xét đường một chiều, tốc độ thay đổi theo thời gian và điều kiện giao thông; đồ thị tĩnh có trọng số cố định chỉ là một mô hình đơn giản hóa.

## 9. Ba cách lưu đồ thị trong chương trình

Các thuật toán cần một **cấu trúc dữ liệu** để lưu `G = (V,E)`. Ba cách thông dụng:

### 9.1. Danh sách cạnh (*edge list*)

Lưu mỗi cạnh một lần:

```text
Vertices: A, B, C, D, E, F, G
Edges:
(A,B)
(A,C)
(B,C)
(C,D)
(D,E)
(E,F)
```

**Ưu:** đơn giản, thích hợp nhập/xuất dữ liệu hoặc thuật toán cần duyệt toàn bộ cạnh. **Nhược:** tìm tất cả hàng xóm của một đỉnh có thể phải quét danh sách cạnh. Cần lưu **tập đỉnh riêng** để không mất G.

### 9.2. Danh sách kề (*adjacency list*)

Với mỗi đỉnh, lưu danh sách những đỉnh kề:

```text
A: B, C
B: A, C
C: A, B, D
D: C, E
E: D, F
F: E
G: (rỗng)
```

Trong đồ thị vô hướng, cạnh A–B được nhắc ở **cả hai danh sách kề**, nhưng vẫn chỉ tính là **một cạnh**. Tổng số phần tử hàng xóm là `2m` nếu không có vòng khuyên và dùng quy ước đơn vô hướng.

Danh sách kề thường hiệu quả khi đồ thị **thưa**, tức số cạnh tương đối nhỏ so với số cặp đỉnh có thể nối.

### 9.3. Ma trận kề (*adjacency matrix*)

Với `n` đỉnh được đánh chỉ số, tạo ma trận `n × n`. Ô `M[i][j] = 1` nếu có cạnh từ đỉnh i đến j, ngược lại bằng 0. Ở đồ thị vô hướng, `M` đối xứng.

Với thứ tự `A,B,C,D,E,F,G`:

```text
       A B C D E F G
    A  0 1 1 0 0 0 0
    B  1 0 1 0 0 0 0
    C  1 1 0 1 0 0 0
    D  0 0 1 0 1 0 0
    E  0 0 0 1 0 1 0
    F  0 0 0 0 1 0 0
    G  0 0 0 0 0 0 0
```

Ma trận cho phép kiểm tra có cạnh giữa hai đỉnh trong **`O(1)`** bằng một phép truy cập ô (giả định lập chỉ số trực tiếp). Đổi lại, cần `O(n²)` ô dù phần lớn bằng 0.

### 9.4. So sánh chi phí

Đặt `n = |V|`, `m = |E|`. Bảng là các ước lượng thông thường:

| Phép / đặc điểm | Danh sách cạnh | Danh sách kề | Ma trận kề |
| --- | --- | --- | --- |
| Dung lượng | `O(n+m)` nếu lưu cả tập đỉnh | `O(n+m)` | `O(n²)` |
| Liệt kê hàng xóm của u | `O(m)` | `O(deg(u))` | `O(n)` |
| Kiểm tra cạnh (u,v) | `O(m)` nếu quét | `O(deg(u))` nếu dùng danh sách; trung bình gần `O(1)` nếu dùng tập băm | `O(1)` |
| Phù hợp | Nhập/xuất cạnh, một số thuật toán theo cạnh | Đồ thị thưa, BFS/DFS | Đồ thị dày, cần kiểm tra cạnh nhiều lần |

Ma trận trọng số có thể lưu giá trị trọng số tại ô `M[i][j]` và dùng một ký hiệu riêng cho “không có cạnh”; **không thể luôn dùng 0 làm ký hiệu vắng cạnh** nếu trọng số 0 là hợp lệ.

Ngoài ra, cần xác định có cho phép vòng khuyên, nhiều cạnh, đỉnh cô lập hay không. Một ma trận Boolean chỉ cho biết **có ít nhất một cạnh**, nên không lưu được từng cạnh song song nếu bài toán yêu cầu thông tin chi tiết.

## 10. BFS: duyệt đồ thị theo từng lớp khoảng cách

**BFS — Breadth-First Search** (*tìm kiếm theo chiều rộng*) xuất phát từ một đỉnh, thăm các đỉnh **cách 1 cạnh**, sau đó **cách 2 cạnh**, rồi tiếp tục. Cấu trúc dữ liệu chủ yếu là **hàng đợi FIFO** (*first in, first out*).

Với đồ thị A–G và đỉnh bắt đầu A:

| Khoảng cách từ A | Các đỉnh |
| --- | --- |
| 0 | A |
| 1 | B, C |
| 2 | D |
| 3 | E |
| 4 | F |
| Không đạt tới | G |

### 10.1. Trình tự BFS

1. Đánh dấu A đã biết, đặt khoảng cách `distance[A] = 0`, đưa A vào hàng đợi.
2. Lấy một đỉnh u ra khỏi đầu hàng đợi.
3. Với mỗi đỉnh kề v chưa thấy, ghi `distance[v] = distance[u] + 1`, ghi **cha** của v là u, đánh dấu v và đưa v vào cuối hàng đợi.
4. Lặp cho đến khi hàng đợi rỗng.

**Đánh dấu khi đưa vào hàng đợi** để một đỉnh không bị thêm đi thêm lại bởi nhiều cạnh. Các cạnh tạo chu trình không làm BFS lặp vô hạn vì đỉnh đã thăm sẽ bị bỏ qua.

### 10.2. Vì sao BFS tìm được đường ngắn nhất theo số cạnh?

Hàng đợi FIFO bảo đảm các đỉnh ở lớp khoảng cách `k` được xử lý trước khi có thể xử lý đỉnh ở lớp `k+1`. Khi v được phát hiện lần đầu qua u, đường đi qua u có `distance[u] + 1` cạnh; nếu tồn tại đường ít cạnh hơn, BFS đã phải phát hiện v ở một lớp trước đó. Vì vậy, lần khám phá đầu tiên cho khoảng cách tối thiểu **khi mọi cạnh có cùng chi phí đơn vị**.

Lập luận này **không** chứng minh BFS tìm đường có **tổng trọng số thấp nhất** khi trọng số khác nhau.

## 11. DFS: đi sâu theo một nhánh rồi quay lui

**DFS — Depth-First Search** (*tìm kiếm theo chiều sâu*) đi tiếp theo một nhánh chưa thăm tới khi không còn mở rộng được, rồi **quay lui** để thử nhánh khác. DFS có thể dùng:

- **Ngăn xếp** (*stack*) để triển khai lặp.
- **Đệ quy** với ngăn xếp gọi hàm, nếu độ sâu phù hợp giới hạn chương trình.

DFS hữu ích cho:

- Xét đỉnh nào **đạt tới** từ nguồn.
- Phát hiện chu trình khi có trạng thái thăm phù hợp.
- Tìm thành phần liên thông của đồ thị vô hướng.
- Phục vụ sắp xếp topo và tính SCC trên đồ thị có hướng.

DFS **không bảo đảm** đường đi đầu tiên tìm thấy là đường ít cạnh nhất. Với đồ thị mạng, nếu đi A→B→C→D→E→F trước, DFS có thể trả đường A–B–C–D–E–F dài **5 cạnh**, trong khi đường ngắn hơn A–C–D–E–F chỉ có **4 cạnh**.

### 11.1. BFS và DFS chọn theo nhiệm vụ

| Nhiệm vụ | BFS | DFS |
| --- | --- | --- |
| Kiểm tra có đường đi từ u đến v | Có | Có |
| Tìm đường ngắn nhất theo số cạnh | **Có** (đồ thị không trọng số) | Không bảo đảm |
| Duyệt toàn bộ một thành phần | Có | Có |
| Tính thành phần liên thông vô hướng | Có | Có |
| Phân tích chu trình, thứ tự hoàn tất | Có thể dùng biến thể | Thường thuận tiện |
| Bộ nhớ tại một thời điểm | Hàng đợi các đỉnh phía trước | Ngăn xếp các đỉnh theo nhánh |

Cả hai thường có thời gian **`O(n+m)`** trên danh sách kề khi duyệt đủ các đỉnh/cạnh liên quan. Bộ nhớ phụ có thể tới **`O(n)`** cho trạng thái đã thăm và hàng đợi/ngăn xếp. Lựa chọn còn phụ thuộc độ rộng/độ sâu và cách lưu dữ liệu cụ thể.

## 12. Python: từ danh sách kề đến đường đi và thành phần liên thông

Các ví dụ sau dùng **Python 3.10+** và mô hình đồ thị đơn vô hướng. Mỗi đỉnh được khai báo trong từ điển, kể cả G cô lập; các danh sách kề hai chiều được lưu đối xứng.

```python
from collections import deque

Graph = dict[str, tuple[str, ...]]

GRAPH: Graph = {
    "A": ("B", "C"),
    "B": ("A", "C"),
    "C": ("A", "B", "D"),
    "D": ("C", "E"),
    "E": ("D", "F"),
    "F": ("E",),
    "G": (),
}


def bfs(graph: Graph, source: str) -> tuple[
    dict[str, int], dict[str, str | None]
]:
    """Khoảng cách theo số cạnh và cha trong cây BFS từ source."""
    if source not in graph:
        raise ValueError("Đỉnh xuất phát không tồn tại")

    distance = {source: 0}
    parent: dict[str, str | None] = {source: None}
    queue = deque([source])

    while queue:
        u = queue.popleft()
        for v in graph[u]:
            if v in distance:
                continue
            distance[v] = distance[u] + 1
            parent[v] = u
            queue.append(v)

    return distance, parent


def shortest_path(
    graph: Graph, source: str, target: str
) -> list[str] | None:
    """Một đường ít cạnh nhất, hoặc None nếu không đạt tới."""
    if target not in graph:
        raise ValueError("Đỉnh đích không tồn tại")
    distance, parent = bfs(graph, source)
    if target not in distance:
        return None

    path: list[str] = []
    current: str | None = target
    while current is not None:
        path.append(current)
        current = parent[current]
    path.reverse()
    return path


assert bfs(GRAPH, "A")[0] == {
    "A": 0, "B": 1, "C": 1, "D": 2, "E": 3, "F": 4
}
assert shortest_path(GRAPH, "A", "F") == [
    "A", "C", "D", "E", "F"
]
assert shortest_path(GRAPH, "A", "G") is None
assert shortest_path(GRAPH, "G", "G") == ["G"]
```

Hàm `bfs` lưu thông tin cha tại thời điểm khám phá đỉnh. Bằng cách đi ngược từ đích qua các `parent`, `shortest_path` dựng lại đường đi tới nguồn. Trong ví dụ, có thể có thứ tự khám phá khác nếu thứ tự danh sách kề khác, nhưng **độ dài ngắn nhất** vẫn đúng. Nếu có nhiều đường ngắn nhất, muốn trả đường cụ thể ổn định phải quy định thứ tự duyệt.

### 12.1. Tính các thành phần liên thông

Ta có thể chạy BFS từ từng đỉnh chưa xuất hiện trong thành phần đã tìm:

```python
def connected_components(graph: Graph) -> list[set[str]]:
    """Các thành phần liên thông của đồ thị vô hướng hợp lệ."""
    visited: set[str] = set()
    components: list[set[str]] = []

    for source in graph:
        if source in visited:
            continue
        distance, _ = bfs(graph, source)
        component = set(distance)
        components.append(component)
        visited.update(component)

    return components


assert connected_components(GRAPH) == [
    {"A", "B", "C", "D", "E", "F"},
    {"G"},
]
```

Hàm trên đúng cho **đồ thị vô hướng được mô tả nhất quán**. Với đồ thị có hướng, nếu chỉ chạy một BFS từ mỗi nguồn rồi gom các đỉnh đạt tới, kết quả có thể **không** là thành phần liên thông mạnh hoặc yếu. Khi đó phải dùng đúng định nghĩa và thuật toán tương ứng.

### 12.2. Tự kiểm dữ liệu biểu diễn

Trong đồ thị đơn vô hướng, dữ liệu phải giữ ít nhất các bất biến:

1. Mọi đỉnh được nhắc trong danh sách kề phải có mặt trong tập `V`.
2. Không có đỉnh lặp trong cùng một danh sách hàng xóm.
3. Nếu v thuộc danh sách kề của u, thì u phải thuộc danh sách kề của v.
4. Không có self-loop nếu mô hình đã quyết định dùng đồ thị **đơn**.

Một hàm kiểm tra có thể giúp phát hiện lỗi ngay khi nhập:

```python
def validate_simple_undirected(graph: Graph) -> None:
    for u, neighbors in graph.items():
        if len(neighbors) != len(set(neighbors)):
            raise ValueError(f"Hàng xóm của {u} bị lặp")
        if u in neighbors:
            raise ValueError(f"Không cho phép vòng khuyên tại {u}")
        for v in neighbors:
            if v not in graph:
                raise ValueError(f"Đỉnh {v} chưa được khai báo")
            if u not in graph[v]:
                raise ValueError(f"Cạnh {u}-{v} không đối xứng")


validate_simple_undirected(GRAPH)
assert sum(len(neighbors) for neighbors in GRAPH.values()) == 12
assert sum(len(neighbors) for neighbors in GRAPH.values()) // 2 == 6
```

Với mô hình có hướng, **không được** yêu cầu đối xứng; với đa đồ thị, không thể tự động loại mọi cạnh song song. Kiểm tra đúng sai phụ thuộc vào loại đồ thị đã được đặc tả.

## 13. Độ phức tạp: khi nào đồ thị trở nên lớn?

Đặt:

- `n`: số đỉnh.
- `m`: số cạnh.
- `deg(u)`: bậc đỉnh u trong đồ thị vô hướng.

Khi lưu bằng danh sách kề, BFS và DFS thông thường duyệt mỗi đỉnh nhiều nhất một lần và xét từng cạnh số lần hằng số. Do đó:

**Thời gian: `O(n + m)`; bộ nhớ phụ để đánh dấu và hàng đợi/ngăn xếp: `O(n)`.**

Lưu ý các phát biểu có phạm vi:

- Nếu chỉ chạy từ một nguồn, thuật toán chỉ khám phá **thành phần đạt tới từ nguồn**. Độ phức tạp có thể được diễn đạt theo số đỉnh/cạnh của phần được thăm; `O(n+m)` là chặn trên cho toàn đồ thị.
- Nếu dùng **ma trận kề** và phải quét `n` cột để tìm hàng xóm cho mỗi đỉnh đã thăm, một lượt BFS/DFS toàn đồ thị có thể tốn `O(n²)`.
- Nếu mã nguồn **sắp xếp hàng xóm ở mỗi bước**, còn phát sinh chi phí sắp xếp; không nên gán `O(n+m)` cho mọi biến thể mà không xét các thao tác bổ sung.
- Với DFS **đệ quy**, độ sâu có thể đạt `O(n)`, gây vượt giới hạn ngăn xếp lời gọi của ngôn ngữ/runtime ở đồ thị rất sâu.

### 13.1. Số cạnh tối đa và tính thưa/dày

Trong đồ thị **đơn vô hướng** có `n` đỉnh và không có vòng khuyên, mỗi cặp đỉnh phân biệt có tối đa một cạnh. Số cạnh tối đa là:

```text
m_max = n(n - 1) / 2
```

Trong đồ thị **đơn có hướng**, nếu không có vòng khuyên, số cạnh tối đa là:

```text
m_max = n(n - 1)
```

Vì vậy, `m` có thể tăng theo `n²`. Với đồ thị thưa (m gần n), danh sách kề thường tiết kiệm bộ nhớ hơn ma trận. Với đồ thị dày, ma trận kề có thể hợp lý khi thường xuyên kiểm tra cạnh giữa các cặp đỉnh.

### 13.2. Tại sao không liệt kê mọi đường đi?

Trong đồ thị có chu trình, số **walk** từ u đến v có thể vô hạn nếu cho phép lặp cạnh và đỉnh không giới hạn. Ngay cả nếu chỉ xét **đường đi đơn**, số lượng đường trong một đồ thị dày cũng có thể tăng rất nhanh. Vì vậy, các bài toán như “có đường đi không?” hoặc “đường ít cạnh nhất?” thường nên dùng BFS/DFS thay vì sinh tất cả đường đi rồi lọc.

Phân biệt rõ mục tiêu:

| Câu hỏi | Điều cần tìm | Ví dụ công cụ |
| --- | --- | --- |
| Có đi từ u đến v được không? | Một giá trị đúng/sai hoặc một đường | BFS/DFS |
| Ít cạnh nhất? | Khoảng cách và một đường | BFS |
| Tổng chi phí nhỏ nhất? | Đường theo trọng số | Dijkstra nếu trọng số không âm |
| Đồ thị chia mấy nhóm kết nối? | Thành phần liên thông | BFS/DFS nhiều nguồn |
| Nếu hỏng một liên kết, mạng còn thông không? | Cầu / phân tích kết nối | DFS với thời điểm thăm, hoặc thử xóa cạnh ở đồ thị nhỏ |

## 14. Đồ thị phụ thuộc và thứ tự thực hiện

Trong phát triển phần mềm và học tập, đồ thị có hướng thường mô tả phụ thuộc:

```text
X → Y: phải hoàn thành X trước khi có thể bắt đầu Y
```

Một **chu trình** trong quan hệ “phải hoàn thành trước” có thể tạo mâu thuẫn:

```text
A → B → C → A
```

Muốn học A phải hoàn thành C; muốn hoàn thành C phải học B; muốn học B phải hoàn thành A. Nếu không có ngoại lệ đặc biệt, không thể có trình tự học tuyến tính thỏa cả ba yêu cầu.

**DAG** (*directed acyclic graph*) là **đồ thị có hướng không có chu trình**. Trong DAG có thể tìm **thứ tự topo** (*topological ordering*): một thứ tự các đỉnh sao cho với mọi cạnh `u → v`, u đứng trước v.

Ví dụ:

```mermaid
flowchart LR
    L["Logic"] --> A["Thuật toán"]
    P["Lập trình"] --> A
    A --> D["Cấu trúc dữ liệu"]
    D --> B["Bài toán ứng dụng"]
```

Thứ tự “Logic, Lập trình, Thuật toán, Cấu trúc dữ liệu, Bài toán ứng dụng” là một thứ tự topo hợp lệ. “Lập trình, Logic, Thuật toán, ...” cũng hợp lệ vì không có cạnh yêu cầu Logic đứng trước Lập trình.

### 14.1. Sắp xếp topo khác BFS

BFS sắp thứ tự theo **khoảng cách từ một đỉnh nguồn**, còn thứ tự topo chỉ bảo đảm **mọi cạnh hướng từ trước tới sau**. Không thể dùng thứ tự BFS thay thế vô điều kiện cho topo, đặc biệt khi có nhiều điểm bắt đầu hoặc cạnh nối giữa các lớp.

Một cách tìm thứ tự topo là **thuật toán Kahn**:

1. Tính bán bậc vào của từng đỉnh.
2. Đưa các đỉnh có bán bậc vào 0 vào hàng đợi.
3. Lần lượt lấy một đỉnh ra, ghi vào thứ tự; với mỗi cạnh đi ra, giảm bán bậc vào của đỉnh đích.
4. Khi một đỉnh mới có bán bậc vào 0, đưa vào hàng đợi.
5. Nếu thứ tự gồm đủ `n` đỉnh thì có một thứ tự topo; nếu còn đỉnh chưa lấy thì đồ thị có chu trình.

Với danh sách kề, Kahn thường chạy `O(n+m)`. Đây là công cụ quan trọng cho lịch build, môn tiên quyết và lập lịch nhiệm vụ phụ thuộc.

## 15. Đồ thị trong mạng, hệ điều hành và cơ sở dữ liệu

### 15.1. Mạng máy tính

Các bộ định tuyến có thể là đỉnh; liên kết là cạnh. Kiểm tra **đạt tới** giúp trả lời “có chuỗi kết nối nào tới đích?”. Thuật toán đường ngắn nhất có thể hỗ trợ tìm tuyến theo số chặng hoặc một trọng số định tuyến.

Tuy vậy, kết nối mạng thật không chỉ là cạnh tồn tại. Các chính sách định tuyến, băng thông, độ trễ, hỏng liên kết, thay đổi theo thời gian và đường đi một chiều có thể khiến mô hình đơn giản không phản ánh đầy đủ. Đặc tả phải cho biết **thời điểm chụp trạng thái** và **ý nghĩa của trọng số**.

### 15.2. Hệ điều hành và phụ thuộc tài nguyên

Đồ thị có thể mô tả các tiến trình và tài nguyên. Trong một **wait-for graph**, cạnh `P_i → P_j` có thể biểu diễn “tiến trình i đang chờ tài nguyên do tiến trình j giữ”. Một chu trình có thể báo hiệu **nguy cơ hoặc tình trạng deadlock**, nhưng suy luận chính xác phụ thuộc mô hình cấp phát tài nguyên, số lượng phiên bản tài nguyên và loại cạnh.

Với mô hình wait-for phù hợp, khi mỗi loại tài nguyên có một phiên bản và không có cơ chế phá chu trình, chu trình thường đặc trưng cho deadlock. Không thể áp dụng kết luận đó bừa bãi cho mọi hệ thống cấp phát tài nguyên. Việc mô hình hóa đúng là điều kiện tiên quyết trước khi kiểm tra chu trình.

### 15.3. Cơ sở dữ liệu quan hệ

Một bảng cạnh có thể lưu các cặp nguồn/đích:

```sql
CREATE TABLE links (
    source_id VARCHAR(50) NOT NULL,
    target_id VARCHAR(50) NOT NULL,
    PRIMARY KEY (source_id, target_id)
);
```

Ví dụ này lưu **đồ thị có hướng đơn** theo cặp `(source_id,target_id)`. Khóa chính ngăn ghi trùng chính xác cùng một cạnh có hướng, nhưng **không tự ngăn vòng khuyên** hay bảo đảm các ID đã tồn tại trong bảng đỉnh. Để quản lý đầy đủ, cần bảng đỉnh, khóa ngoại và quy tắc kiểm tra phù hợp.

Trong các hệ quản trị hỗ trợ **truy vấn đệ quy** (*recursive CTE*), có thể khám phá các đỉnh đạt tới theo nhiều bước. Với tập dữ liệu lớn, cách lưu, chỉ mục và chiến lược truy vấn sẽ ảnh hưởng đáng kể đến hiệu năng.

**Đồ thị trong bộ nhớ không đồng nghĩa với đồ thị của toàn hệ thống.** Nếu dữ liệu thay đổi đồng thời, BFS chạy trên một bản chụp nhất quán có thể cho kết luận khác với BFS chạy khi từng cạnh bị chỉnh sửa trong lúc duyệt. Khi báo cáo “A kết nối được với F”, nên xác định kết quả áp dụng tại phiên bản/trạng thái nào.

## 16. Quy trình mô hình hóa một bài toán thành đồ thị

Trước khi chọn BFS, DFS hay Dijkstra, hãy đi qua các bước:

1. **Xác định mục tiêu:** cần tìm tính đạt tới, đường ngắn nhất, thành phần kết nối, chu trình hay thứ tự phụ thuộc?
2. **Chọn đỉnh:** đối tượng nào cần quan tâm? Có đỉnh cô lập phải lưu riêng không?
3. **Định nghĩa cạnh bằng một câu chính xác:** “có đường nối”, “theo dõi”, “phải hoàn thành trước”, “đang chờ”, v.v.
4. **Xác định hướng và trọng số:** cạnh một chiều hay hai chiều? Trọng số nghĩa là gì và có cộng được không?
5. **Nêu giới hạn mô hình:** có vòng khuyên, đa cạnh, dữ liệu thiếu, giới hạn thời điểm, thay đổi đồng thời?
6. **Chọn cấu trúc dữ liệu:** danh sách cạnh, danh sách kề, ma trận kề hoặc cơ chế lưu trữ ngoài bộ nhớ.
7. **Chọn thuật toán theo mục tiêu và giả định:** BFS nếu số cạnh; Dijkstra nếu tổng trọng số không âm; DFS nếu duyệt/liên thông; topo nếu phụ thuộc DAG.
8. **Kiểm thử trường hợp biên:** một đỉnh, không có cạnh, đỉnh cô lập, chu trình, hai chiều, không đạt tới, nhiều đường cùng độ dài.

Có thể ghi hợp đồng bài toán như sau:

```text
Đồ thị G:
  - Đỉnh V: tập ID thiết bị duy nhất
  - Cạnh E: liên kết hai chiều đang hoạt động
  - Không có self-loop, không có cạnh trùng
  - Các đỉnh cô lập vẫn có mặt trong V

Yêu cầu:
  - Nhận hai ID nguồn và đích
  - Nếu ID không tồn tại: báo lỗi dữ liệu
  - Nếu có đường đi: trả một đường ít cạnh nhất
  - Nếu không có: trả trạng thái "không đạt tới"
  - Nếu nguồn bằng đích: đường gồm một đỉnh, độ dài 0

Giả định:
  - Đồ thị không đổi trong suốt lượt tính toán
  - Mỗi cạnh có chi phí 1
```

Khi có hợp đồng này, BFS là lựa chọn phù hợp và việc kiểm thử có kết quả dự kiến rõ ràng.

## 17. Những sai lầm thường gặp

| Ngộ nhận | Vì sao sai | Cách kiểm tra |
| --- | --- | --- |
| Có đường đi A→B thì A và B phải có cạnh trực tiếp. | Đường đi có thể qua các đỉnh trung gian. | Tách “kề” khỏi “đạt tới”. |
| Đồ thị có hướng có cạnh A→B thì luôn đi ngược được. | Chiều cạnh có ý nghĩa. | Tìm riêng đường B→A. |
| BFS luôn cho đường có tổng trọng số nhỏ nhất. | BFS tối ưu số cạnh nếu các cạnh cùng chi phí; không tối ưu tổng trọng số tùy ý. | So sánh một đường hai cạnh đắt với đường ba cạnh rẻ. |
| DFS không lặp vô hạn dù không có tập đã thăm. | Có chu trình, DFS thiếu đánh dấu có thể lặp vô hạn. | Đánh dấu ngay khi phát hiện/đi vào đỉnh. |
| Mọi đồ thị không liên thông đều có đỉnh cô lập. | Có thể có hai nhóm, mỗi nhóm nhiều đỉnh, nhưng không có cạnh nối giữa hai nhóm. | Tính thành phần liên thông. |
| Có đường từ u tới v trong digraph thì thuộc cùng SCC. | SCC đòi hỏi cả chiều ngược. | Kiểm tra u→v và v→u. |
| Cạnh được lưu hai lần trong danh sách kề vô hướng nên đồ thị có gấp đôi số cạnh. | Mỗi cạnh xuất hiện ở hai danh sách nhưng là một cạnh toán học. | Tổng bậc chia đôi trong đồ thị đơn vô hướng. |
| Đồ thị chỉ chứa các đỉnh xuất hiện trong cạnh. | Đỉnh cô lập có thể có bậc 0. | Duy trì tập V riêng hoặc khóa rỗng. |
| Cây bất kỳ có n đỉnh thì có n−1 cạnh. | Chỉ đúng với cây liên thông không chu trình. | Kiểm tra **cả** liên thông lẫn vô chu trình. |
| Một thứ tự BFS cũng là thứ tự topo. | Mục tiêu và quy tắc sắp khác nhau. | Kiểm tra mọi cạnh u→v đều đi từ trước tới sau. |
| Ma trận kề luôn tốt hơn vì kiểm tra cạnh O(1). | Có chi phí bộ nhớ O(n²) và quét hàng xóm O(n). | Xét n, m và dạng truy vấn thường gặp. |

## 18. Bài tập vận dụng có đáp án tham khảo

### Bài 1 — Đếm đỉnh, cạnh và bậc

**Đề:** Với đồ thị mạng ở phần 2, hãy nêu `|V|`, `|E|`, `deg(C)`, `deg(G)`, tổng bậc và số đỉnh bậc lẻ.

**Đáp án:** `|V|=7`, `|E|=6`, `deg(C)=3`, `deg(G)=0`, tổng bậc `12=2×6`. Hai đỉnh bậc lẻ là C (bậc 3) và F (bậc 1).

### Bài 2 — Phân biệt cạnh và đường đi

**Đề:** Trong đồ thị mạng, giữa A và F có cạnh trực tiếp không? Có đường đi không? Độ dài ngắn nhất là bao nhiêu?

**Đáp án:** Không có cạnh A–F. Có đường `A → C → D → E → F` gồm 4 cạnh, và đây là đường ít cạnh nhất.

### Bài 3 — Phân tích thay đổi kết nối

**Đề:** Xóa cạnh C–D. Đồ thị có bao nhiêu thành phần liên thông? G có thay đổi kết nối không?

**Đáp án:** Có ba thành phần: `{A,B,C}`, `{D,E,F}` và `{G}`. G vẫn là đỉnh cô lập. C–D là cầu của đồ thị ban đầu.

### Bài 4 — Có hướng và liên thông mạnh

**Đề:** Cho `E={(A,B),(B,C),(C,A),(C,D),(D,E),(E,D)}`. A có đạt tới E không? E có đạt tới A không? Liệt kê các SCC.

**Đáp án:** A đạt tới E qua A→B→C→D→E. E không đạt tới A. Hai SCC là `{A,B,C}` và `{D,E}`.

### Bài 5 — Đường ngắn nhất có trọng số

**Đề:** Trong đồ thị có các cạnh vô hướng A–B (2), A–C (5), B–C (1), C–D (2), B–D (6), tìm đường tổng trọng số nhỏ nhất từ A tới D.

**Đáp án:** `A → B → C → D`, tổng `2+1+2=5`. Đường này có 3 cạnh, nhiều hơn một số đường khác nhưng chi phí thấp hơn.

### Bài 6 — Chọn cách lưu trữ

**Đề:** Mạng gồm 100.000 đỉnh và 150.000 cạnh vô hướng. Nên ưu tiên danh sách kề hay ma trận kề khi cần chạy BFS từ nhiều nguồn?

**Đáp án tham khảo:** Thường ưu tiên **danh sách kề**, vì đồ thị thưa và lưu `O(n+m)` thông tin, trong khi ma trận cần khoảng `n² = 10^10` ô, chưa tính cách mã hóa và chi phí hệ thống. BFS dùng danh sách kề có thời gian `O(n+m)` cho một lượt duyệt toàn bộ phần liên quan.

### Bài 7 — Đồ thị tiên quyết

**Đề:** Có các quan hệ L→A, P→A, A→D, D→B. Nêu một thứ tự topo và trả lời vì sao B không thể đứng trước D.

**Đáp án:** `L, P, A, D, B` là một thứ tự topo hợp lệ. B phải đứng sau D vì có cạnh D→B biểu thị D là điều kiện tiên quyết của B. `P, L, A, D, B` cũng hợp lệ.

### Bài 8 — Phát hiện mô hình sai

**Đề:** Hệ thống mạng xã hội lưu “A theo dõi B” dưới dạng cạnh vô hướng. Khi tìm người có thể nhận bài đăng của A, hệ thống coi B và A có quan hệ ngược nhau. Mô hình đã mất thông tin gì?

**Đáp án:** Quan hệ **có hướng**; “A theo dõi B” không tự cho biết “B theo dõi A”. Cần cạnh có hướng với quy ước rõ, và thuật toán đạt tới phải tuân theo chiều.

### Bài 9 — Phân biệt đường đi và chu trình

**Đề:** Dãy A→B→C→A có phải đường đi đơn không? Có phải chu trình không? Nếu cho phép đi lặp cạnh, có thể tạo walk dài bao nhiêu?

**Đáp án:** Dãy là **chu trình đơn** dài 3, không gọi là đường đi đơn có các đỉnh phân biệt vì đỉnh A lặp ở hai đầu. Nếu có thể lặp cạnh và đi quanh chu trình nhiều lần, số walk hữu hạn theo từng độ dài nhưng có thể tạo walk **dài tùy ý**, không có giới hạn độ dài trên nếu không đặt ràng buộc.

### Bài 10 — Trường hợp biên

**Đề:** Một đồ thị vô hướng có một đỉnh X và không có cạnh. Nó có liên thông không? Có phải cây không? Đường từ X tới X dài bao nhiêu?

**Đáp án:** Theo quy ước đồ thị hữu hạn thông dụng, đồ thị **liên thông** vì mọi cặp đỉnh đều có đường đi (cặp duy nhất là X với chính nó), **là một cây** với 1 đỉnh và 0 cạnh, và đường tầm thường X→X có độ dài 0.

## 19. Ghi nhớ và bảng tra cứu

| Khái niệm | Ý nghĩa cần nhớ |
| --- | --- |
| `G=(V,E)` | V là tập đỉnh; E là tập cạnh. |
| Kề nhau | Có **cạnh trực tiếp** giữa hai đỉnh. |
| Đạt tới | Có **chuỗi cạnh tạo đường đi** theo đúng hướng. |
| Bậc vô hướng | Số cạnh liên thuộc; tổng bậc bằng `2m`. |
| Bán bậc vào / ra | Số cạnh đi vào / đi ra của đỉnh có hướng. |
| Đường đi đơn | Không lặp đỉnh. |
| Khoảng cách không trọng số | Số cạnh ít nhất của một đường đi. |
| Liên thông vô hướng | Mọi cặp đỉnh có đường đi. |
| Thành phần liên thông | Nhóm liên thông cực đại. |
| Liên thông mạnh | Mọi cặp có đường theo **cả hai chiều**. |
| Liên thông yếu | Bỏ hướng thì liên thông. |
| BFS | Duyệt theo lớp, tìm đường ít cạnh nhất. |
| DFS | Đi sâu rồi quay lui, phục vụ đạt tới và cấu trúc đồ thị. |
| DAG | Đồ thị có hướng không chu trình; cho phép thứ tự topo. |
| Cây | Vô hướng, liên thông, không chu trình; có `n−1` cạnh khi `n≥1`. |

Trước khi xử lý một đồ thị, hãy kiểm tra bốn câu hỏi: **Đỉnh là gì? Cạnh có ý nghĩa gì? Có hướng/trọng số không? Kết quả muốn tìm là kết nối, khoảng cách hay thứ tự?** Trả lời đúng bốn câu này sẽ tránh được nhiều lỗi trước khi viết thuật toán.

## 20. Kết luận

Đồ thị biến những mối quan hệ rời rạc thành một mô hình có thể phân tích: **đỉnh** mô tả đối tượng, **cạnh** mô tả liên kết trực tiếp, còn **đường đi** giúp suy luận về khả năng đạt tới và kết nối gián tiếp. Từ đó, ta xác định bậc đỉnh, thành phần liên thông, chu trình, cầu, cây và khoảng cách.

Trong chương trình, **BFS** thường thích hợp để tìm đường ngắn nhất theo số cạnh, **DFS** thuận tiện cho duyệt và phân tích cấu trúc; dữ liệu có trọng số hoặc có hướng có thể cần thuật toán khác. Sự lựa chọn đúng bắt đầu từ **đặc tả mô hình và mục tiêu**, tiếp tục bằng **cấu trúc lưu trữ và phân tích độ phức tạp**, rồi mới đến cài đặt và kiểm thử. Đây là nền tảng để giải các bài toán học tập, mạng, hệ điều hành, cơ sở dữ liệu và những hệ thống kết nối phức tạp hơn.
