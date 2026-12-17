# Xây dựng virtual tree cho tập đỉnh truy vấn nhỏ

Một cây có thể có hàng trăm nghìn đỉnh, nhưng mỗi truy vấn chỉ chọn vài chục đỉnh quan trọng. Nếu chạy lại một lượt quy hoạch động trên toàn cây cho mỗi truy vấn, phần lớn thời gian có thể bị dành cho các nhánh không chứa đỉnh nào được chọn.

Virtual tree, còn gọi là cây ảo hoặc cây phụ trợ, giữ lại các đỉnh truy vấn và những điểm phân nhánh cần thiết, rồi nén các đường nối giữa chúng. Cây thu được có kích thước theo số đỉnh được chọn, thay vì theo toàn bộ cây gốc.

Bài học xây dựng virtual tree bằng hai lần sắp xếp theo thứ tự DFS và một ngăn xếp tổ tiên. Ví dụ hoàn chỉnh sẽ dùng cây này để tính hai đại lượng: độ dài phần cây nối các đỉnh được chọn và tổng khoảng cách giữa mọi cặp đỉnh được chọn.

## 1. Khi nào virtual tree đáng dùng?

Giả sử cây gốc có n đỉnh và có q truy vấn. Truy vấn i đưa ra một tập S_i gồm k_i đỉnh.

Nếu duyệt toàn cây cho mỗi truy vấn, thời gian có thể là O(nq). Khi k_i nhỏ, ta muốn chi phí mỗi truy vấn gần với O(k_i), sau một lần tiền xử lý chung.

Virtual tree thường phù hợp khi:

- Cấu trúc cây không thay đổi.
- Chỉ một số đỉnh trong truy vấn mang trạng thái đặc biệt.
- Các nhánh không chứa đỉnh quan trọng có thể bị bỏ qua.
- Các chuỗi đỉnh trung gian có thể được tóm tắt bằng một thông tin trên đường.
- Quy hoạch động hoặc phép đếm chủ yếu phụ thuộc quan hệ nối giữa những đỉnh quan trọng.

Các thông tin đường có thể là độ dài, tổng trọng số, giá trị nhỏ nhất hoặc một phép chuyển trạng thái. Không có một loại trọng số cạnh ảo đúng cho mọi bài.

### 1.1. Một truy vấn nhỏ chưa tự động cho phép bỏ mọi đỉnh khác

Giả sử cần tổng khoảng cách giữa những đỉnh được chọn. Những đỉnh trung gian không được chọn vẫn có thể nằm trên đường nối chúng, nên không được bỏ toàn bộ đường.

Ta giữ tác dụng của đường đó bằng một cạnh ảo có độ dài bằng tổng trọng số đường gốc.

Ngược lại, nếu mọi đỉnh không được chọn có phần thưởng riêng và có thể tham gia tối ưu theo cách tùy ý, việc bỏ chúng mà chỉ lưu độ dài có thể làm sai bài toán.

Trước khi nén, phải chỉ ra thông tin nào cần giữ và vì sao các phần bị bỏ không còn ảnh hưởng.

### 1.2. Virtual tree không phải cây khung nhỏ nhất trên tập đỉnh

Cây gốc đã có đúng một đường đơn giữa hai đỉnh. Virtual tree rút gọn những đường đó và giữ quan hệ tổ tiên.

Nó không tạo một đồ thị đầy đủ giữa k đỉnh rồi chạy MST, cũng không chọn lại tuyến kết nối từ một tập cạnh ứng viên tùy ý.

Một cạnh ảo có thể đại diện cho nhiều cạnh gốc. Nó không có nghĩa tồn tại một cạnh trực tiếp như vậy trong dữ liệu ban đầu.

## 2. Chọn gốc và tiền xử lý cây gốc

Chọn một gốc cố định r, trong ví dụ là đỉnh 1. Cần chuẩn bị:

| Dữ liệu | Ý nghĩa |
|---|---|
| parent[u] | Cha của u trong cây gốc |
| depth[u] | Số cạnh từ r đến u |
| tin[u] | Vị trí DFS khi lần đầu đi vào u |
| tout[u] | Vị trí ngay sau toàn bộ cây con u |
| D[u] | Tổng trọng số cạnh từ r đến u |
| up[j][u] | Tổ tiên cách u 2^j bước cha |

Quy ước Euler dùng ở đây:

~~~text
timer bắt đầu từ 0
ghi tin[u] = timer khi đi vào u
tăng timer đúng một lần cho mỗi đỉnh
ghi tout[u] = timer sau khi đã xử lý hết con
~~~

Cây con u tương ứng đoạn nửa mở [tin[u], tout[u]).

Do đó:

~~~text
u là tổ tiên của v
<=> tin[u] <= tin[v] < tout[u]
~~~

Quan hệ này tính cả u là tổ tiên của chính u.

### 2.1. Thứ tự DFS khác thứ tự nhãn

Sắp đỉnh theo tin, không sắp theo nhãn đỉnh. Nhãn 2 không nhất thiết được DFS thăm trước nhãn 100, và không mô tả quan hệ tổ tiên.

Tính chất quan trọng là mọi đỉnh trong cùng một cây con nằm liên tiếp trong thứ tự DFS.

Thứ tự giữa các con có thể tùy theo danh sách kề. Không cần sắp danh sách kề để thuật toán đúng, miễn là mọi dữ liệu đều lấy từ cùng một lần DFS.

### 2.2. LCA và chi phí tiền xử lý

LCA(u,v) là tổ tiên chung có độ sâu lớn nhất của u và v. Binary lifting dùng bảng tổ tiên lũy thừa của 2 để tìm LCA trong O(log n) sau O(n log n) tiền xử lý. [CP-Algorithms — LCA bằng binary lifting](https://cp-algorithms.com/graph/lca_binary_lifting.html).

Nếu p là tổ tiên của v, tổng trọng số đường từ p xuống v là:

~~~text
D[v] - D[p]
~~~

Đối với cây không trọng số, số cạnh trên đường đó là depth[v] − depth[p].

Không dùng tổng trọng số để thay độ sâu khi thực hiện các bước nhảy LCA.

### 2.3. Chỉ tiền xử lý một lần

tin, tout, depth, bảng up và D đều được dùng lại cho mọi truy vấn khi cấu trúc và trọng số gốc tĩnh.

Đánh số lại toàn cây cho từng tập S sẽ làm mất mục tiêu giảm thời gian theo k.

## 3. Virtual tree giữ những đỉnh nào?

Với tập đỉnh được chọn S, gọi các đỉnh này là **đỉnh đánh dấu**. Trước hết xét S không rỗng và đã loại trùng.

Ta giữ:

1. Tất cả đỉnh của S.
2. Các LCA cần thiết để giữ những điểm phân nhánh giữa chúng.

Có thể định nghĩa tập giữ lại C là:

~~~text
C = S hợp với { LCA(u,v) | u,v thuộc S }
~~~

Với mỗi đỉnh v trong C, trừ đỉnh cao nhất, cha ảo của v là tổ tiên thực sự gần v nhất cũng nằm trong C.

Như vậy:

- Quan hệ cha–con ảo vẫn đi từ tổ tiên xuống hậu duệ trong cây gốc.
- Trên phần bên trong của đường cha ảo–con ảo không còn đỉnh nào của C.
- Những nhánh không dẫn đến đỉnh đánh dấu không xuất hiện.

Định nghĩa tập đỉnh phụ trợ và quan hệ cha ảo này được mô tả trong [USACO Guide — Virtual Tree](https://usaco.guide/plat/VT). Phần tiếp theo xây dựng và giải thích cụ thể bằng một ví dụ riêng.

### 3.1. Gốc ảo thường không phải gốc cây gốc

Gốc của virtual tree là LCA chung của toàn bộ tập S.

Nếu mọi đỉnh được chọn nằm trong cây con 6, gốc ảo có thể là 6 hoặc một hậu duệ của 6. Không tự thêm đỉnh 1 rồi coi mọi cạnh phía trên gốc ảo tự nhiên đều thuộc phần cây tối thiểu cần nối.

Nếu truy vấn có một điểm xuất phát cố định r và bắt buộc quan tâm đường từ r đến các đỉnh đánh dấu, có thể đưa r vào tập dùng để dựng cây. Nhưng cần phân biệt:

- r được giữ vì là đầu mút cấu trúc.
- r có được tính là một đỉnh đánh dấu trong phép đếm hay không.

Hai vai trò không nhất thiết giống nhau.

### 3.2. Đỉnh đánh dấu không nhất thiết là lá

Nếu S chứa cả một đỉnh và hậu duệ của nó, đỉnh đánh dấu có thể nằm giữa virtual tree hoặc là gốc ảo.

Ví dụ S = {2,4} và 2 là tổ tiên của 4. Virtual tree gồm 2→4, trong đó 2 cũng được đánh dấu.

Do đó trạng thái đếm phải khởi tạo theo cờ đánh dấu của **mọi đỉnh**, không chỉ theo lá của virtual tree.

### 3.3. Điểm LCA thêm vào không tự trở thành đỉnh đánh dấu

Một LCA có thể chỉ là đỉnh nối cấu trúc. Nếu bài hỏi số đỉnh truy vấn hoặc tổng khoảng cách giữa các đỉnh truy vấn, nó không được tính thêm như một phần tử của S.

Giữ hai thông tin riêng:

~~~text
đỉnh có mặt trong virtual tree?
đỉnh có được đánh dấu bởi truy vấn?
~~~

Nếu một đỉnh vừa nằm trong S vừa là LCA được thêm, nó vẫn chỉ xuất hiện một lần và được đánh dấu đúng một lần theo ngữ nghĩa tập hợp.

## 4. Ví dụ xuyên suốt trên cây chín đỉnh

Chọn gốc 1 và các cạnh có trọng số:

| Cạnh | Trọng số |
|---|---:|
| 1–2 | 3 |
| 1–3 | 2 |
| 2–4 | 4 |
| 2–5 | 1 |
| 3–6 | 5 |
| 3–7 | 6 |
| 6–8 | 2 |
| 6–9 | 3 |

~~~mermaid
graph TD
    N1["1"] -->|"3"| N2["2"]
    N1 -->|"2"| N3["3"]
    N2 -->|"4"| N4["4"]
    N2 -->|"1"| N5["5"]
    N3 -->|"5"| N6["6"]
    N3 -->|"6"| N7["7"]
    N6 -->|"2"| N8["8"]
    N6 -->|"3"| N9["9"]
~~~

Giả sử duyệt các con theo nhãn tăng dần.

~~~text
order = 1, 2, 4, 5, 3, 6, 8, 9, 7
~~~

Bảng tiền xử lý:

| u | tin[u] | tout[u] | depth[u] | D[u] |
|---:|---:|---:|---:|---:|
| 1 | 0 | 9 | 0 | 0 |
| 2 | 1 | 4 | 1 | 3 |
| 3 | 4 | 9 | 1 | 2 |
| 4 | 2 | 3 | 2 | 7 |
| 5 | 3 | 4 | 2 | 4 |
| 6 | 5 | 8 | 2 | 7 |
| 7 | 8 | 9 | 2 | 8 |
| 8 | 6 | 7 | 3 | 9 |
| 9 | 7 | 8 | 3 | 10 |

Truy vấn chọn:

~~~text
S = {4,5,8,9}
~~~

### 4.1. Những phần cần giữ

Các đỉnh đánh dấu là 4,5,8,9.

Các điểm nối cần thêm là:

~~~text
LCA(4,5) = 2
LCA(5,8) = 1
LCA(8,9) = 6
~~~

Tập C sau sắp xếp theo tin:

~~~text
1, 2, 4, 5, 6, 8, 9
~~~

Đỉnh 3 bị nén trên đường 1–3–6. Đỉnh 7 cùng cạnh đi đến nó bị bỏ vì không có đỉnh đánh dấu ở nhánh đó.

### 4.2. Các cạnh ảo

| Cha ảo | Con ảo | Đường gốc được đại diện | Độ dài |
|---:|---:|---|---:|
| 1 | 2 | 1–2 | 3 |
| 2 | 4 | 2–4 | 4 |
| 2 | 5 | 2–5 | 1 |
| 1 | 6 | 1–3–6 | 7 |
| 6 | 8 | 6–8 | 2 |
| 6 | 9 | 6–9 | 3 |

~~~mermaid
graph TD
    V1["1: nối"] -->|"3"| V2["2: nối"]
    V2 -->|"4"| V4["4: đánh dấu"]
    V2 -->|"1"| V5["5: đánh dấu"]
    V1 -->|"7"| V6["6: nối"]
    V6 -->|"2"| V8["8: đánh dấu"]
    V6 -->|"3"| V9["9: đánh dấu"]
~~~

Virtual tree có 7 đỉnh, 6 cạnh. Cạnh 1→6 không có sẵn trong cây gốc; độ dài của nó là D[6]−D[1] = 7.

### 4.3. Quan hệ và khoảng cách được bảo toàn

Đường 4–8 trên virtual tree là:

~~~text
4 -> 2 -> 1 -> 6 -> 8
~~~

Tổng 4+3+7+2 = 16, đúng bằng đường gốc:

~~~text
4 -> 2 -> 1 -> 3 -> 6 -> 8
~~~

Chỉ những đỉnh trung gian không cần giữ bị nén. Các điểm rẽ giữa những nhánh có đỉnh đánh dấu vẫn tồn tại.

## 5. Vì sao chỉ thêm LCA của các cặp kề nhau?

Định nghĩa C có vẻ cần xét O(k^2) cặp. Ta không làm như vậy.

Thuật toán:

1. Sắp S theo tin.
2. Với i từ 1 đến k−1, thêm LCA(S[i−1],S[i]).
3. Sắp lại tất cả đỉnh đã có theo tin.
4. Loại trùng.

Với k đỉnh ban đầu, chỉ có k−1 lần gọi LCA.

Đây là cách dựng bằng thứ tự DFS và các cặp kề nhau được trình bày trong [OI Wiki — Virtual Tree](https://oi-wiki.org/graph/virtual-tree/). Không cần thêm LCA của cặp cuối–đầu để có đủ tập C trong cách dựng này.

### 5.1. Một điểm nối không đánh dấu phải nối ít nhất hai nhánh có dấu

Xét x = LCA(u,v) không thuộc S.

Vì x không bằng u hoặc v, hai đỉnh u,v phải nằm trong hai cây con trực tiếp khác nhau của x. Do đó có ít nhất hai nhánh con của x chứa đỉnh đánh dấu.

Nếu chỉ một nhánh chứa dấu, LCA của mọi cặp dấu trong vùng đó sẽ nằm sâu hơn x, trừ khi chính x được chọn; trường hợp đó x đã nằm trong S.

### 5.2. Các khối đánh dấu theo nhánh nằm liên tiếp

Trong DFS, mọi đỉnh của một cây con được ghi liên tiếp. Vì vậy nếu chỉ nhìn danh sách S đã sắp, các dấu của từng nhánh con của x cũng tạo thành một khối liên tiếp.

Chọn hai nhánh con liên tiếp có dấu trong thứ tự này. Lấy:

- Đỉnh đánh dấu cuối cùng trong khối nhánh trước.
- Đỉnh đánh dấu đầu tiên trong khối nhánh sau.

Hai đỉnh đó kề nhau trong danh sách S toàn cục: không có dấu từ ngoài cây con x chen giữa, và không có khối nhánh có dấu nào nằm giữa hai khối đã chọn.

LCA của chúng chính là x. Vì thế x được thêm từ một cặp kề nhau.

### 5.3. Không cần lặp quá trình thêm LCA đến khi ổn định

Mọi LCA của một cặp đỉnh trong S đã được bao phủ bởi lập luận trên, hoặc vốn nằm trong S.

Những LCA được thêm không tạo ra một điểm nối mới nằm ngoài tập đóng này: LCA giữa các điểm nối cũng là LCA của những đỉnh đánh dấu nằm dưới các nhánh tương ứng.

Vậy chỉ một lượt qua các cặp kề của S ban đầu là đủ. Không cần sửa kích thước danh sách trong khi duyệt rồi tiếp tục thêm LCA vô hạn.

Để cài đặt rõ ràng, giữ S và mảng nodes riêng: chỉ duyệt các cặp của S, ghi kết quả vào nodes.

## 6. Vì sao virtual tree chỉ có O(k) đỉnh?

Trước khi loại trùng, có:

~~~text
k đỉnh ban đầu + (k - 1) LCA = 2k - 1 phần tử
~~~

Sau loại trùng, kích thước không thể tăng. Vì thế với k >= 1:

~~~text
|C| <= 2k - 1
~~~

Cây không rỗng có |C|−1 cạnh.

Một cách nhìn cấu trúc: mỗi đỉnh được thêm mà không có dấu cần có ít nhất hai nhánh con dẫn đến dấu; số điểm phân nhánh như vậy bị chặn bởi số lá và số dấu. Cách đếm trực tiếp số phần tử được thêm đã đủ cho cận cài đặt.

### 6.1. Dấu trùng phải được xử lý theo ngữ nghĩa truy vấn

Nếu truy vấn cho danh sách 4,4,5 nhưng có nghĩa là **tập** đỉnh, phải loại trùng trước khi đếm k. Khi đó S = {4,5}.

Nếu mỗi lần xuất hiện là một đối tượng riêng ở cùng vị trí, chỉ dựng cấu trúc theo các vị trí khác nhau rồi lưu bội số tại mỗi đỉnh. Số đỉnh ảo theo số vị trí phân biệt, nhưng tổng số đối tượng trong DP có thể lớn hơn.

Không loại trùng danh sách rồi vẫn dùng số lượng trước loại trùng làm tổng số dấu trong công thức cặp.

### 6.2. Tập rỗng và một đỉnh

Với k = 0, không có gốc ảo tự nhiên. Có thể trả cấu trúc rỗng theo hợp đồng của hàm.

Với k = 1, virtual tree có đúng đỉnh đánh dấu, không có cạnh. Nó không cần thêm gốc cây gốc.

Độ dài cây nối và tổng khoảng cách mọi cặp đều bằng 0 trong hai trường hợp này.

Cận 2k−1 chỉ phát biểu cho k >= 1; không dùng giá trị −1 để cấp phát khi tập rỗng.

## 7. Dựng cạnh bằng ngăn xếp tổ tiên

Sau khi có C đã sắp theo tin và loại trùng, gốc ảo là phần tử đầu tiên: nó là tổ tiên của mọi phần tử còn lại.

Duyệt C theo thứ tự. Duy trì một ngăn xếp là chuỗi tổ tiên từ gốc ảo đến đỉnh vừa xử lý.

Với đỉnh v mới:

~~~text
trong khi stack không rỗng
và stack.top không phải tổ tiên của v:
    pop

nếu stack còn phần tử:
    nối stack.top -> v

push v
~~~

Không cần gọi LCA thêm trong giai đoạn này; kiểm tra tổ tiên bằng tin/tout là O(1).

### 7.1. Lần vết trên ví dụ

C = [1,2,4,5,6,8,9].

| Đỉnh mới | Ngăn xếp sau khi bỏ phần không phải tổ tiên | Cạnh thêm | Ngăn xếp sau push |
|---:|---|---|---|
| 1 | [] | Không có | [1] |
| 2 | [1] | 1→2 | [1,2] |
| 4 | [1,2] | 2→4 | [1,2,4] |
| 5 | [1,2] | 2→5 | [1,2,5] |
| 6 | [1] | 1→6 | [1,6] |
| 8 | [1,6] | 6→8 | [1,6,8] |
| 9 | [1,6] | 6→9 | [1,6,9] |

Đỉnh đã bị pop vẫn là đỉnh của virtual tree. Pop chỉ kết thúc việc nó có thể làm tổ tiên đang mở cho các đỉnh về sau.

### 7.2. Vì sao đỉnh trên cùng là cha ảo gần nhất?

Mọi tổ tiên của v có tin nhỏ hơn tin[v], nên đã xuất hiện trước trong C.

Ngăn xếp chỉ giữ một chuỗi tổ tiên. Khi sang nhánh mới, các đỉnh thuộc nhánh đã hoàn tất bị bỏ. Những đỉnh còn lại đều chứa v trong cây con.

Một tổ tiên của v từng nằm trong stack không thể bị pop trước đó rồi cần xuất hiện lại: DFS không quay lại một cây con đã kết thúc. Vì vậy tổ tiên gần nhất trong C vẫn có mặt và nằm trên cùng.

Nối nó với v cho đúng cha ảo.

### 7.3. Vì sao không nối các phần tử kề nhau của C trực tiếp?

Hai đỉnh kề trong thứ tự DFS có thể thuộc hai nhánh khác nhau. Trong ví dụ, 4 và 5 kề nhau nhưng không phải quan hệ cha–con. Cha ảo của cả hai là 2.

Danh sách đã sắp giúp điều khiển một ngăn xếp quan hệ, không tự trở thành một đường thẳng.

Sau khi nối theo ngăn xếp, mỗi đỉnh trừ gốc có đúng một cha là tổ tiên thực sự, nên kết quả liên thông và không chu trình.

## 8. Cạnh ảo phải lưu thông tin gì?

Cạnh ảo p→v đại diện cho đường p xuống v trong cây gốc, không chứa đỉnh giữ lại nào ở bên trong.

Với bài khoảng cách cộng được:

~~~text
length(p,v) = D[v] - D[p]
~~~

Với cây không trọng số:

~~~text
edgeCount(p,v) = depth[v] - depth[p]
~~~

Những đường được đại diện bởi các cạnh ảo có phần cạnh rời nhau; chúng có thể gặp ở các đầu mút giữ lại. Nếu hai đường chung một đoạn rồi tách, điểm tách là một LCA cần giữ, nên chúng không thể cùng ẩn một điểm phân nhánh trong nội thất cạnh ảo.

### 8.1. Không dùng trọng số cạnh cuối cùng

Đường 1–3–6 trong ví dụ có tổng 2+5 = 7. Nếu lấy trọng số cạnh cha trực tiếp của 6 là 5, ta làm mất đoạn 1–3.

Cạnh ảo không nhất thiết nối hai đỉnh kề trong cây gốc. Mọi phép gán trọng số phải xét đúng đường bị nén.

### 8.2. Tổng, min và phép chuyển trạng thái là các trường hợp khác nhau

| Nhu cầu của bài | Thông tin có thể cần trên một cạnh ảo |
|---|---|
| Tổng độ dài đường | Tổng trọng số các cạnh bị nén |
| Số cạnh đường gốc | Chênh lệch độ sâu |
| Cắt rẻ nhất tại một vị trí trên đường | Min chi phí cạnh trên đường, nếu mô hình cho phép chọn một cạnh cắt |
| Tổng giá trị đỉnh bị bỏ | Tiền tố theo đỉnh và quy ước loại đầu mút |
| DP có trạng thái truyền qua từng cạnh | Phép hợp thành của các chuyển trạng thái trên đường |

Không lấy D[v]−D[p] để thay min hoặc max. Hai phép toán này không có phép trừ tiền tố giống tổng.

Nếu DP phụ thuộc số đỉnh trung gian, màu hoặc lựa chọn tại chúng, độ dài đơn thuần chưa chắc đủ.

### 8.3. Tránh lặp giá trị ở đầu mút

Nếu cạnh ảo lưu tổng giá trị đỉnh trên đường, phải quyết định có tính p hoặc v không. Một quy ước thuận tiện là lưu các đỉnh trên đường từ ngay dưới p đến v, tức bỏ p và gồm v.

Khi ghép nhiều cạnh đi ra từ p, giá trị p được xử lý tại trạng thái của p đúng một lần.

Không cộng các tổng đường đều gồm cả hai đầu rồi cộng thêm giá trị mọi đỉnh ảo, vì có thể tính lặp nhiều lần.

## 9. Ứng dụng thứ nhất: độ dài phần cây nối tập truy vấn

Với k >= 2, hợp các đường giữa những cặp đỉnh trong S là phần cây duy nhất cần giữ để nối S, nhỏ nhất theo quan hệ bao hàm.

Virtual tree chuẩn, không thêm gốc bên ngoài, nén chính phần cây đó. Vì các cạnh ảo đại diện cho những đoạn không chồng cạnh, độ dài của nó là:

~~~text
connectorLength = tổng length(p,v) trên mọi cạnh ảo
~~~

Trong ví dụ:

~~~text
3 + 4 + 1 + 7 + 2 + 3 = 20
~~~

Ta tính mỗi cạnh gốc cần dùng một lần, không tính số lần các cặp đi qua.

### 9.1. Vì sao mỗi cạnh được giữ thực sự cần thiết?

Bỏ một cạnh trong phần cây nối sẽ chia các đỉnh truy vấn thành hai nhóm không rỗng. Nếu một phía không có đỉnh truy vấn, nhánh đó đã không cần nằm trong hợp đường giữa các dấu.

Vì cây gốc không có đường vòng, muốn nối hai nhóm phải giữ cạnh này.

Nếu các trọng số không âm, phần cây này cũng có tổng trọng số nhỏ nhất trong các đồ thị con liên thông chứa S: thêm nhánh ngoài không thể giảm tiền.

Nếu có cạnh âm, “phần cây nối nhỏ nhất theo bao hàm” vẫn được xác định, nhưng bài tối thiểu hóa chi phí của một đồ thị con có thể muốn lấy thêm nhánh âm. Chương trình minh họa dùng trọng số không âm.

### 9.2. k = 0 và k = 1

Ta quy ước độ dài nối bằng 0:

- Không có đỉnh: không cần cạnh.
- Một đỉnh: nó đã tự kết nối, không cần cạnh.

Không tự nối đỉnh duy nhất tới gốc 1 nếu đề chỉ yêu cầu nối các đỉnh trong S.

## 10. Ứng dụng thứ hai: tổng khoảng cách mọi cặp

Cần tính:

~~~text
pairDistanceSum = tổng dist(u,v)
với các cặp không thứ tự u,v khác nhau trong S
~~~

Vét cạn k(k−1)/2 cặp và gọi LCA mất O(k^2 log n). Sau khi dựng virtual tree, có thể tính bằng đóng góp của cạnh trong O(k).

### 10.1. Đếm dấu ở dưới một cạnh

Với cạnh ảo p→v, gọi cnt[v] là số đỉnh đánh dấu trong cây con ảo v. Tổng số dấu là k.

Bỏ cạnh này chia dấu thành hai phía:

~~~text
cnt[v] đỉnh ở phía v
k - cnt[v] đỉnh ở phía còn lại
~~~

Có đúng:

~~~text
cnt[v] * (k - cnt[v])
~~~

cặp không thứ tự dùng cạnh đó trên đường nối hai đầu.

Mỗi cặp lấy một đầu ở mỗi phía nên không bị đếm hai lần trong phép nhân này.

### 10.2. Công thức đóng góp

Mỗi cạnh gốc bị nén trong cùng cạnh ảo tách S thành cùng hai nhóm. Không có dấu hoặc điểm phân nhánh giữ lại nằm bên trong.

Vì vậy toàn bộ đường bị nén đóng góp:

~~~text
length(p,v) * cnt[v] * (k - cnt[v])
~~~

Cộng trên mọi cạnh ảo:

~~~text
pairDistanceSum
= tổng length(p,v) * cnt[v] * (k - cnt[v])
~~~

Không chia 2. Công thức đã đếm mỗi cặp không thứ tự đúng một lần cho từng cạnh trên đường của nó.

Nếu đề hỏi các cặp có thứ tự với hai đầu khác nhau và khoảng cách đối xứng, kết quả gấp đôi. Đó là một yêu cầu đầu ra khác.

### 10.3. Bảng tính trên ví dụ

S = {4,5,8,9}, k = 4.

| Cạnh ảo | Độ dài | cnt ở dưới | Số cặp qua cạnh | Đóng góp |
|---|---:|---:|---:|---:|
| 1→2 | 3 | 2 | 4 | 12 |
| 2→4 | 4 | 1 | 3 | 12 |
| 2→5 | 1 | 1 | 3 | 3 |
| 1→6 | 7 | 2 | 4 | 28 |
| 6→8 | 2 | 1 | 3 | 6 |
| 6→9 | 3 | 1 | 3 | 9 |

Tổng bằng 70.

Đối chiếu sáu cặp:

~~~text
dist(4,5) = 5
dist(4,8) = 16
dist(4,9) = 17
dist(5,8) = 13
dist(5,9) = 14
dist(8,9) = 5
tổng = 70
~~~

Độ dài cây nối là 20, tổng khoảng cách cặp là 70. Hai đại lượng không được dùng thay cho nhau.

## 11. Chỉ số cục bộ giúp mỗi truy vấn chỉ tốn theo k

Mảng tiền xử lý cây gốc dùng nhãn 1..n. Virtual tree của một truy vấn chỉ cần m = |C| vị trí 0..m−1.

Lưu:

~~~text
vertex[i]      = nhãn đỉnh gốc tại vị trí ảo i
parentIndex[i] = chỉ số cha trong virtual tree, gốc là -1
edgeLength[i]  = độ dài cạnh từ cha ảo đến i
marked[i]      = đỉnh này có thuộc S không
~~~

Không nhầm parentIndex[i] với parent[vertex[i]] của cây gốc. Cha ảo có thể ở nhiều cạnh phía trên cha trực tiếp.

Vì vertex được sắp theo tin, chỉ số cha ảo luôn nhỏ hơn chỉ số con. Do đó có thể xử lý DP từ m−1 về 0 mà không cần một DFS mới.

### 11.1. DP đếm dấu từ cuối mảng

Khởi tạo:

~~~text
cnt[i] = 1 nếu marked[i], ngược lại 0
~~~

Duyệt i giảm dần, bỏ gốc:

~~~text
p = parentIndex[i]
pairSum += edgeLength[i] * cnt[i] * (k - cnt[i])
cnt[p] += cnt[i]
~~~

Mọi con có chỉ số lớn hơn cha, nên cnt[i] đã gồm đủ dấu của các con trước khi được dùng.

Một đỉnh đánh dấu ở giữa cây vẫn có đóng góp khởi tạo 1 của chính nó.

### 11.2. Không xóa n ô sau mỗi truy vấn

Nếu mỗi truy vấn tạo mảng mark[n] rồi fill lại n phần tử, tổng thời gian có thể trở về O(nq).

Hai cách thường dùng:

- Dữ liệu cục bộ theo m như chương trình dưới đây.
- Mảng toàn cục có danh sách các nhãn đã chạm hoặc dấu thời gian, chỉ đặt lại những vị trí đó.

Dùng cục bộ làm quyền sở hữu dữ liệu đơn giản: kết thúc truy vấn thì toàn bộ cây ảo cùng DP của nó được giải phóng hoặc tái sử dụng cho truy vấn tiếp theo.

Đọc đầu vào có k phần tử tất nhiên vẫn tốn O(k). “Không quét n” không có nghĩa bỏ qua chi phí đọc truy vấn.

## 12. Chương trình C++17 đầy đủ

Chương trình đọc cây tĩnh có trọng số không âm. Mỗi truy vấn cho một danh sách được hiểu là **tập đỉnh**; các nhãn lặp được loại trùng.

Với mỗi truy vấn, in:

~~~text
độ_dài_cây_nối tổng_khoảng_cách_cặp
~~~

### 12.1. Định dạng và giới hạn

~~~text
n q
n - 1 dòng:
    u v w
q dòng:
    k v1 v2 ... vk
~~~

Giả định minh họa:

- 1 <= n <= 200000.
- 0 <= q <= 200000.
- Tổng số nhãn được đọc trong mọi truy vấn không quá 200000.
- k có thể bằng 0.
- Nhãn đỉnh thuộc 1..n.
- 0 <= w <= 1000.
- Đầu vào là một cây vô hướng hợp lệ, gốc tiền xử lý là 1.

Cận trọng số 1000 được chọn để các tổng cặp của giới hạn này vẫn vừa long long. Nếu đề có cận lớn hơn, phải ước lượng lại, có thể cần kiểu rộng hơn.

### 12.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <utility>
#include <vector>

using namespace std;

struct Edge {
    int to;
    long long weight;
};

struct Frame {
    int u;
    int parent;
    int nextIndex;
};

class TreeIndex {
private:
    int n_;
    int log_;
    vector<vector<int>> up;

public:
    vector<int> tin;
    vector<int> tout;
    vector<int> depth;
    vector<long long> rootDistance;

    TreeIndex(const vector<vector<Edge>>& adj, int root)
        : n_(static_cast<int>(adj.size()) - 1),
          log_(1),
          tin(n_ + 1, -1),
          tout(n_ + 1, -1),
          depth(n_ + 1, 0),
          rootDistance(n_ + 1, 0) {
        while ((1LL << log_) <= n_) {
            ++log_;
        }

        up.assign(log_, vector<int>(n_ + 1, root));

        vector<Frame> stack;
        stack.reserve(n_);

        int timer = 0;
        tin[root] = timer++;
        up[0][root] = root;
        stack.push_back({root, root, 0});

        while (!stack.empty()) {
            Frame& frame = stack.back();
            int u = frame.u;

            if (frame.nextIndex ==
                static_cast<int>(adj[u].size())) {
                tout[u] = timer;
                stack.pop_back();
                continue;
            }

            Edge edge = adj[u][frame.nextIndex];
            ++frame.nextIndex;

            int v = edge.to;
            if (v == frame.parent) {
                continue;
            }

            depth[v] = depth[u] + 1;
            rootDistance[v] = rootDistance[u] + edge.weight;
            up[0][v] = u;

            for (int j = 1; j < log_; ++j) {
                up[j][v] = up[j - 1][up[j - 1][v]];
            }

            tin[v] = timer++;
            stack.push_back({v, u, 0});
        }
    }

    bool isAncestor(int u, int v) const {
        return tin[u] <= tin[v] && tin[v] < tout[u];
    }

    int lca(int u, int v) const {
        if (isAncestor(u, v)) {
            return u;
        }
        if (isAncestor(v, u)) {
            return v;
        }

        for (int j = log_ - 1; j >= 0; --j) {
            if (!isAncestor(up[j][u], v)) {
                u = up[j][u];
            }
        }

        return up[0][u];
    }
};

struct VirtualTree {
    vector<int> vertex;
    vector<int> parentIndex;
    vector<long long> edgeLength;
    vector<unsigned char> marked;
};

VirtualTree buildVirtualTree(vector<int> keys,
                             const TreeIndex& tree) {
    auto byEntry = [&](int a, int b) {
        return tree.tin[a] < tree.tin[b];
    };

    sort(keys.begin(), keys.end(), byEntry);
    keys.erase(unique(keys.begin(), keys.end()), keys.end());

    if (keys.empty()) {
        return {};
    }

    int k = static_cast<int>(keys.size());
    vector<int> nodes = keys;
    nodes.reserve(2 * keys.size());

    for (int i = 1; i < k; ++i) {
        nodes.push_back(tree.lca(keys[i - 1], keys[i]));
    }

    sort(nodes.begin(), nodes.end(), byEntry);
    nodes.erase(unique(nodes.begin(), nodes.end()), nodes.end());

    VirtualTree result;
    result.vertex = std::move(nodes);

    int m = static_cast<int>(result.vertex.size());
    result.parentIndex.assign(m, -1);
    result.edgeLength.assign(m, 0);
    result.marked.assign(m, 0);

    int nextKey = 0;
    for (int i = 0; i < m; ++i) {
        if (nextKey < k &&
            result.vertex[i] == keys[nextKey]) {
            result.marked[i] = 1;
            ++nextKey;
        }
    }

    vector<int> stack;
    stack.reserve(m);

    for (int i = 0; i < m; ++i) {
        int v = result.vertex[i];

        while (!stack.empty() &&
               !tree.isAncestor(result.vertex[stack.back()], v)) {
            stack.pop_back();
        }

        if (!stack.empty()) {
            int p = stack.back();
            result.parentIndex[i] = p;
            result.edgeLength[i] =
                tree.rootDistance[v]
                - tree.rootDistance[result.vertex[p]];
        }

        stack.push_back(i);
    }

    return result;
}

pair<long long, long long>
evaluate(const VirtualTree& tree) {
    int m = static_cast<int>(tree.vertex.size());

    if (m == 0) {
        return {0, 0};
    }

    vector<long long> count(m, 0);
    long long totalKeys = 0;

    for (int i = 0; i < m; ++i) {
        count[i] = tree.marked[i] ? 1LL : 0LL;
        totalKeys += count[i];
    }

    long long connectorLength = 0;
    long long pairDistanceSum = 0;

    for (int i = m - 1; i > 0; --i) {
        int p = tree.parentIndex[i];
        long long s = count[i];
        long long length = tree.edgeLength[i];

        connectorLength += length;
        pairDistanceSum += length * s * (totalKeys - s);
        count[p] += s;
    }

    return {connectorLength, pairDistanceSum};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    if (!(cin >> n >> q)) {
        return 0;
    }

    vector<vector<Edge>> adj(n + 1);

    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        long long w;
        cin >> u >> v >> w;
        adj[u].push_back({v, w});
        adj[v].push_back({u, w});
    }

    TreeIndex index(adj, 1);

    while (q--) {
        int k;
        cin >> k;

        vector<int> keys(k);
        for (int& v : keys) {
            cin >> v;
        }

        VirtualTree smallTree =
            buildVirtualTree(std::move(keys), index);

        auto answer = evaluate(smallTree);
        cout << answer.first << ' ' << answer.second << '\n';
    }

    return 0;
}
~~~

### 12.3. Vì sao mốc và bảng tổ tiên được điền đúng?

Khi vào một con v, bảng tổ tiên của cha và mọi tổ tiên phía trên đã có. Công thức điền up[j][v] truy cập đúng các dữ liệu đó.

Khi không còn láng giềng cần xét của u, DFS mới ghi tout[u]. Vì timer chỉ tăng lúc vào đỉnh, các mốc khớp đoạn nửa mở.

stack ở tiền xử lý có reserve(n), đủ độ sâu tối đa. Sau push_back, chương trình không tiếp tục sử dụng tham chiếu frame trong lượt đó.

Chỉ bỏ qua cha là đủ dưới giả định đầu vào là cây. Đoạn code không phải bộ duyệt an toàn cho một đồ thị bất kỳ có chu trình.

### 12.4. Hai ngăn xếp có vai trò khác nhau

Ngăn xếp Frame trong TreeIndex mô phỏng DFS trên toàn cây gốc và có thể sâu tới n.

Ngăn xếp chỉ số trong buildVirtualTree chỉ giữ các tổ tiên thuộc C. Nó không đi qua mọi đỉnh trung gian và có kích thước O(k).

Không thay bước dựng virtual tree bằng một DFS toàn cây gốc tại mỗi truy vấn.

### 12.5. Đánh dấu bằng phép trộn hai danh sách

keys và result.vertex cùng sắp theo tin. Mọi key nằm trong result.vertex.

Con trỏ nextKey chỉ tăng khi gặp đúng key tiếp theo. Những đỉnh LCA chen giữa không được đánh dấu. Tổng công việc O(k+m), không cần một mảng toàn cục n cờ.

Điều này xử lý cả một key đồng thời là LCA: đỉnh vẫn chỉ có một vị trí và marked bằng 1.

## 13. Đầu vào và đầu ra của ví dụ xuyên suốt

~~~text
9 6
1 2 3
1 3 2
2 4 4
2 5 1
3 6 5
3 7 6
6 8 2
6 9 3
4 4 5 8 9
2 8 9
1 5
0
3 2 4 5
4 4 4 5 5
~~~

Đầu ra dự kiến:

~~~text
20 70
5 5
0 0
0 0
5 10
5 5
~~~

Giải thích:

- {4,5,8,9}: cây nối dài 20, tổng sáu khoảng cách là 70.
- {8,9}: gốc ảo là 6, cây nối dài 2+3 = 5; chỉ có một cặp nên tổng cặp cũng 5.
- {5}: không có cạnh và không có cặp.
- Tập rỗng: theo quy ước trả 0,0.
- {2,4,5}: đỉnh 2 vừa là gốc ảo vừa là dấu; tổng cặp 4+1+5 = 10.
- Danh sách 4,4,5,5 được hiểu như tập {4,5}, không phải bốn đối tượng.

Gốc cây gốc 1 không bị thêm vào truy vấn {8,9}. Nếu thêm 1 rồi cộng mọi cạnh, độ dài cây nối sẽ bị tính thừa đoạn 1–3–6 dài 7.

## 14. Chứng minh lời giải hoàn chỉnh

Có thể tách thành bốn lớp.

### 14.1. Tập đỉnh giữ lại đủ

Mỗi đỉnh đánh dấu được giữ. Mọi LCA cần thiết không có dấu xuất hiện ở ranh giới hai khối dấu của hai nhánh DFS khác nhau, nên được thêm từ một cặp kề.

Vì vậy mọi điểm phân nhánh trong phần cây nối đều có mặt; chỉ các đường không phân nhánh có thể còn bị nén.

### 14.2. Quan hệ cha ảo đúng

Duyệt C theo tin, ngăn xếp giữ đúng các tổ tiên chưa kết thúc. Sau khi bỏ những đỉnh không chứa v, đỉnh trên cùng là tổ tiên gần nhất của v trong C.

Mỗi đỉnh ngoài gốc được nối đến đúng cha ảo, tạo thành một cây.

### 14.3. Độ dài cạnh bảo toàn đường gốc

Cha ảo p là tổ tiên của con v, nên D[v]−D[p] là tổng đúng đường bị nén.

Các đường cạnh ảo phủ phần cây nối và không chồng cạnh ở bên trong, nên cộng độ dài cho đúng tổng cây nối.

Mọi đường giữa hai dấu được thay bằng chuỗi cạnh ảo có cùng tổng độ dài, nên khoảng cách giữa các dấu được giữ nguyên.

### 14.4. DP cặp đếm đúng đóng góp

Sau khi đã xử lý mọi con, count[i] là số dấu trong cây con ảo i. Bỏ cạnh cha–i chia dấu thành count[i] và k−count[i].

Đúng các cặp có một đầu mỗi phía đi qua cạnh, nên đóng góp là độ dài nhân hai số lượng. Cộng theo cạnh bằng cộng khoảng cách theo cặp, chỉ thay đổi thứ tự tính tổng.

Do các lớp đều đúng, chương trình trả đúng hai đại lượng cho mỗi truy vấn dưới các giả định đã nêu.

## 15. Độ phức tạp và kiểu số

Gọi b là số nhãn được đọc trong một truy vấn, k là số nhãn phân biệt sau loại trùng, m là số đỉnh ảo.

- Sắp và loại trùng keys: O(b log(b+1)).
- Thêm k−1 LCA: O(k log n) với binary lifting.
- Sắp tập mở rộng: O(k log(k+1)), vì m <= 2k−1.
- Dựng cạnh bằng ngăn xếp: O(k), mỗi đỉnh vào và ra nhiều nhất một lần.
- Đánh dấu và DP: O(k).

Vì k <= b, có thể gộp thời gian mỗi truy vấn thành:

~~~text
O(1 + b log(b+1) + k log n)
~~~

Hạng 1 tính cả việc xử lý và xuất một truy vấn rỗng.

Bộ nhớ làm việc của một truy vấn là O(b+k), ngoài dữ liệu tiền xử lý O(n log n).

Nếu các truy vấn không có nhãn lặp, thường viết:

~~~text
O(k log k + k log n) thời gian mỗi truy vấn
O(k) bộ nhớ cục bộ
~~~

Nếu LCA được hỗ trợ O(1) sau một tiền xử lý thích hợp, hạng gọi LCA có thể giảm; không được áp dụng cận đó cho mã binary lifting hiện tại.

### 15.1. Phân tích trên tổng kích thước truy vấn

Gọi B = tổng số nhãn đọc được, K = tổng số nhãn phân biệt trong các truy vấn.

Tổng thời gian gồm:

~~~text
O(n log n + q
  + tổng b_i log(b_i+1)
  + K log n)
~~~

Tổng độ dài cây gốc n lớn không gây một lượt O(n) bổ sung cho mỗi truy vấn.

Nếu mỗi truy vấn thực sự chứa gần n đỉnh, virtual tree cũng có thể gần n đỉnh. Kỹ thuật không biến một lượng đầu vào lớn thành chi phí độc lập với lượng đầu vào.

### 15.2. Tổng cặp lớn hơn một khoảng cách rất nhiều

Với giới hạn minh họa:

~~~text
k <= 200000
một khoảng cách <= 199999 * 1000
số cặp <= 200000 * 199999 / 2
~~~

Cận thô cho tổng cặp nhỏ hơn 4*10^18, nằm trong miền long long có dấu 64 bit.

Độ dài cạnh ảo và count đều dùng long long. Biểu thức:

~~~cpp
length * s * (totalKeys - s)
~~~

được tính ở kiểu rộng ngay từ đầu.

Nếu w tăng lên 10^9, tổng cặp có thể vượt long long dù D[u] vẫn vừa. Phải dùng kiểu số rộng hơn hoặc đại số theo môđun đúng yêu cầu đề. Không chọn kiểu chỉ từ cận một đường.

### 15.3. Tránh cấu trúc n×n hoặc k×k

Không cần ma trận khoảng cách cho toàn cây, không cần liệt kê mọi cặp LCA, cũng không cần đồ thị đầy đủ giữa các key.

Mảng up O(n log n) và số cạnh ảo O(k) đã đủ cho ví dụ. Mục tiêu chính của virtual tree là tránh những phần bậc hai hoặc những lượt quét toàn cây không cần thiết.

## 16. Dùng virtual tree cho những DP khác

Sau khi dựng, virtual tree vẫn là một cây. Có thể chạy nhiều trạng thái DP trên nó, nhưng phải chứng minh tác dụng của các đỉnh và đường bị nén.

Một quy trình thiết kế:

1. Viết lời giải đúng trên toàn cây gốc cho một truy vấn.
2. Xác định nhánh không có đỉnh quan trọng có thể bỏ được hay không.
3. Xác định một chuỗi chỉ có một nhánh quan trọng có thể được tóm tắt bằng gì.
4. Giữ điểm đánh dấu và điểm phân nhánh.
5. Chạy lại cùng ý nghĩa DP trên cấu trúc đã nén, với phép chuyển phù hợp của cạnh ảo.

Virtual tree không tự tạo công thức DP. Nó giảm số nơi phải xử lý nếu những phần bỏ đi có tác dụng tóm tắt được.

### 16.1. Ví dụ cần giữ một điểm xuất phát cố định

Giả sử gốc 1 là nơi xuất phát và cần xử lý mọi đường từ 1 đến S. Nếu S = {8,9}, virtual tree tự nhiên có gốc 6 và bỏ đoạn 1–3–6.

Trong bài gắn với điểm xuất phát, đưa 1 vào **tập cấu trúc** trước khi dựng. Nhưng nếu đang đếm các đỉnh S, 1 không tự trở thành một đỉnh đánh dấu.

Hàm buildVirtualTree của chương trình minh họa coi mọi đầu vào keys là dấu. Vì vậy không dùng nguyên hàm rồi thêm 1 vào keys mà vẫn mong DP đếm chỉ S.

Một giao diện mở rộng có thể nhận:

~~~text
structureKeys = S hợp {điểm bắt buộc giữ}
actualMarks = S
~~~

Dựng C từ structureKeys, nhưng gắn cờ hoặc bội số từ actualMarks.

Khi thêm một điểm cố định ngoài S, cận kích thước tính theo số đỉnh đầu vào cấu trúc, không nhất thiết còn <= 2|S|−1.

### 16.2. Ví dụ cắt cạnh để cách ly dấu khỏi gốc

Xét bài riêng:

- Cạnh có chi phí xóa không âm.
- Gốc 1 không thuộc tập dấu.
- Cần xóa một số cạnh để không đỉnh dấu nào còn nối được tới 1.
- Cây gốc và chi phí tĩnh.

Trong một chuỗi không có điểm phân nhánh hoặc dấu ở giữa, chỉ cần cắt một cạnh là chặn cả chuỗi. Nếu quyết định cắt tại chuỗi đó, chi phí rẻ nhất là **min chi phí cạnh trên đường**, không phải tổng.

Ví dụ đường:

~~~text
1–2: 100
2–3: 1
3–4: 100
S = {4}
~~~

Cạnh ảo 1→4 đại diện cả đường. Tổng độ dài là 201, nhưng chỉ cần cắt cạnh 2–3 với chi phí 1.

Vì vậy cạnh ảo của bài cắt phải lưu min = 1.

### 16.3. Một trạng thái DP cho bài cắt

Dựng virtual tree có giữ gốc 1, nhưng chỉ đánh dấu các đỉnh trong S.

Định nghĩa dp[u] là chi phí nhỏ nhất để tách u khỏi mọi dấu trong cây con ảo của u, chỉ dùng các cạnh ở phía dưới u.

- Nếu u là dấu, dp[u] là bất khả thi: không thể dùng cạnh phía dưới để tách u khỏi chính nó.
- Nếu u không là dấu, xét mỗi con ảo v:
  - Hoặc cắt một cạnh trên chuỗi u–v với chi phí minPath(u,v).
  - Hoặc giữ chuỗi và xử lý phần dưới bằng dp[v].

Do các nhánh độc lập:

~~~text
dp[u] = tổng min(minPath(u,v), dp[v])
trên các con ảo v
~~~

với u không là dấu. Đáp án là dp[1].

Nếu v là dấu, nhánh buộc chọn cắt phía trên v. Khi cài đặt, có thể xử lý cờ bất khả thi bằng nhánh điều kiện thay vì cộng một INF dễ tràn.

Nếu gốc là dấu, bài không có lời giải bằng xóa cạnh mà vẫn coi gốc tồn tại. Cần trả trạng thái theo đề.

Đây là một ví dụ để thấy tại sao phải chọn đúng thông tin đường. Chương trình tổng khoảng cách ở phần 12 không tự giải bài cắt nếu chỉ giữ edgeLength là tổng.

## 17. Ngữ nghĩa tập hợp và đa tập

Một số đề gọi dữ liệu là “tập đỉnh”, một số mô tả các người hoặc vật có thể cùng ở một đỉnh. Hai cách hiểu dẫn đến DP khác nhau.

### 17.1. Tập hợp

Với danh sách:

~~~text
4,4,5,5
~~~

tập là {4,5}, k = 2. Tổng khoảng cách mọi cặp chỉ có một cặp 4–5.

Chương trình minh họa dùng cách này.

### 17.2. Nhiều đối tượng ở cùng vị trí

Nếu có hai người ở 4 và hai người ở 5, số đối tượng K = 4 dù chỉ có hai vị trí.

Dựng virtual tree theo hai vị trí phân biệt. Khởi tạo:

~~~text
cnt tại đỉnh 4 = 2
cnt tại đỉnh 5 = 2
~~~

Mỗi cạnh tách số đối tượng s và K−s, nên công thức length*s*(K−s) vẫn áp dụng cho tổng khoảng cách giữa các cặp người.

Hai người cùng một vị trí có khoảng cách 0. Các cặp khác vị trí có số lượng nhân theo bội số.

Trong ví dụ 4–5 dài 5, có 2*2 = 4 cặp đi qua đường, tổng bằng 20, khác kết quả 5 của ngữ nghĩa tập hợp.

### 17.3. Trọng số nhu cầu tại đỉnh

Nếu mỗi đỉnh quan trọng mang khối lượng c[u], công thức có thể thay số đếm bằng tổng khối lượng khi mục tiêu là tổng c[u]*c[v]*dist(u,v).

Lúc đó:

~~~text
totalMass = tổng c[u]
massSubtree[v] = tổng c[u] ở dưới v
đóng góp cạnh = length * massSubtree * (totalMass - massSubtree)
~~~

Phải kiểm tra kiểu số theo khối lượng, không dùng cận của số đỉnh.

Một đỉnh có khối lượng 0 có thể không cần giữ cho bài tổng cặp này, nhưng có thể vẫn cần nếu nó mang một ràng buộc cấu trúc khác.

## 18. Những trường hợp biên ảnh hưởng cách dựng

### 18.1. Mọi dấu nằm trên một đường tổ tiên

Nếu S gồm những đỉnh nằm trên một chuỗi, LCA của mỗi cặp là một đỉnh nằm cao hơn trong chính chuỗi.

Không cần thêm điểm phân nhánh mới ngoài S. Virtual tree là đường nối các dấu theo thứ tự tổ tiên.

Mỗi cạnh ảo có thể nén một đoạn rất dài. Đó là trường hợp virtual tree tiết kiệm nhiều nhất về số đỉnh trung gian.

### 18.2. Mọi dấu là lá của cây hình sao

Nếu chọn k lá khác nhau với k >= 2, LCA mọi cặp là gốc. Sau loại trùng, chỉ thêm một đỉnh.

Virtual tree có k+1 đỉnh. Thêm cùng LCA từ nhiều cặp kề là bình thường; bước unique loại các bản sao đó.

Nếu không loại trùng, có thể tạo cạnh tự nối hoặc tính nhiều lần một điểm phân nhánh.

### 18.3. Dấu gồm một tổ tiên và nhiều hậu duệ

Đỉnh tổ tiên vừa là key vừa là gốc hoặc nút trong virtual tree. Khởi tạo cnt bằng cờ tại đỉnh rồi cộng các con.

Không giả định mọi đỉnh có con ảo đều có cnt ban đầu bằng 0.

### 18.4. Không có dấu ở một nhánh lớn

Nhánh đó bị bỏ mà không cần đi vào trong quá trình dựng truy vấn. Việc xác định C dựa trên các key và LCA, không dựa trên một lần DFS để tìm nhánh rỗng.

Nếu code vẫn duyệt tất cả hàng nghìn đỉnh của nhánh rỗng cho từng truy vấn, nó đã làm mất lợi ích của kỹ thuật dù cây kết quả cuối cùng nhỏ.

### 18.5. Trọng số bằng 0

Cạnh ảo có thể có độ dài 0 nhưng vẫn cần về mặt quan hệ cây.

Không xóa nó chỉ vì length = 0 nếu DP còn cần biết nhóm dấu ở hai phía, cờ key hoặc cấu trúc phân nhánh.

Giá trị độ dài 0 khác với không tồn tại cạnh.

### 18.6. Trọng số âm

Cấu trúc virtual tree và tổng trọng số đường bị nén vẫn xác định được trên cây có cạnh âm.

Công thức tổng cặp theo đóng góp cạnh cũng đúng đại số cho tổng đường đơn. Tuy vậy, cách diễn giải là khoảng cách không âm hoặc chi phí mạng kết nối tối thiểu có thể không còn đúng.

Chương trình và ví dụ chính chủ động dùng trọng số không âm. Nếu đề cho số âm, phải đọc đúng hàm mục tiêu rồi kiểm tra lại cận số học.

### 18.7. Rừng hoặc cạnh động

Nếu đầu vào là rừng, LCA giữa hai thành phần không tồn tại. Có thể chia các key theo thành phần và dựng một virtual forest nếu câu hỏi cho phép; không tự nối chúng bằng đỉnh giả có ý nghĩa vật lý.

Nếu cắt hoặc nối cạnh, tin/tout và bảng LCA cũ có thể mất hiệu lực. Virtual tree của cây tĩnh không tự hỗ trợ cấu trúc gốc thay đổi.

Nếu chỉ trọng số thay đổi, quan hệ ảo có thể giữ cùng cách dựng nhưng thông tin đường phải lấy từ cấu trúc cập nhật được; D tĩnh không còn đủ.

## 19. Bộ ca kiểm thử có mục đích

Những ca dưới đây dùng định dạng chương trình ở phần 12. Kết quả dự kiến được suy ra bằng tay; bài học không khẳng định mã đã được chạy hoặc chấp nhận bởi hệ thống chấm.

### Ca A: một đỉnh, tập rỗng và dấu lặp

~~~text
1 3
0
1 1
3 1 1 1
~~~

Kỳ vọng:

~~~text
0 0
0 0
0 0
~~~

Không có dòng cạnh. Sau loại trùng, hai truy vấn cuối đều chỉ có một đỉnh.

### Ca B: cây đường, không thêm nhánh mới

~~~text
4 4
1 2 2
2 3 3
3 4 4
2 2 4
3 2 3 4
2 1 4
4 1 2 3 4
~~~

Kỳ vọng:

~~~text
7 7
7 14
9 9
9 30
~~~

Với cả bốn đỉnh, sáu khoảng cách là 2,5,9,3,7,4, tổng 30. Cây nối vẫn chỉ gồm ba cạnh tổng 9.

### Ca C: cây hình sao

~~~text
4 3
1 2 1
1 3 1
1 4 1
3 2 3 4
2 2 3
3 1 2 3
~~~

Kỳ vọng:

~~~text
3 6
2 2
2 4
~~~

Truy vấn cuối có gốc thật là một dấu. Khoảng cách cặp là 1,1,2, tổng 4.

### Ca D: mọi dấu nằm sâu trong một nhánh

~~~text
5 2
1 2 100
2 3 100
3 4 2
3 5 3
2 4 5
3 3 4 5
~~~

Kỳ vọng:

~~~text
5 5
5 10
~~~

Gốc ảo là 3 ở cả hai truy vấn. Các cạnh 1–2 và 2–3 không thuộc cây nối cần tính.

Nếu tự thêm gốc 1 rồi cộng mọi cạnh, kết quả độ dài bị thừa 200.

### Ca E: thiếu LCA kề nhau sẽ làm mất chỗ rẽ

~~~text
7 1
1 2 1
1 3 1
2 4 1
2 5 1
3 6 1
3 7 1
4 4 5 6 7
~~~

Kỳ vọng:

~~~text
6 20
~~~

Tập giữ lại là cả bảy đỉnh. Hai cặp trong cùng nhánh có khoảng cách 2; bốn cặp chéo có khoảng cách 4. Tổng 2+2+4*4 = 20.

Nếu chỉ thêm LCA của đỉnh đầu và cuối, sẽ có gốc 1 nhưng thiếu các điểm phân nhánh 2 và 3.

### Ca F: đường nén nhiều cạnh

~~~text
5 1
1 2 2
2 3 3
3 4 4
4 5 5
2 1 5
~~~

Kỳ vọng:

~~~text
14 14
~~~

Virtual tree chỉ có 1→5. Trọng số phải là 2+3+4+5, không phải riêng cạnh cuối 5.

### Ca G: cạnh bằng 0

~~~text
3 2
1 2 0
2 3 0
2 1 3
3 1 2 3
~~~

Kỳ vọng:

~~~text
0 0
0 0
~~~

Cấu trúc vẫn lần lượt có hai hoặc ba đỉnh được giữ. Tổng bằng 0 không có nghĩa truy vấn rỗng.

### Ca H: nhãn không theo thứ tự DFS

~~~text
4 1
1 4 1
4 2 1
1 3 1
2 2 3
~~~

Kỳ vọng:

~~~text
3 3
~~~

DFS theo danh sách kề này có thứ tự 1,4,2,3. Sắp theo nhãn không phải sắp theo tin; chương trình phải dùng comparator theo thời điểm vào.

### Ca I: truy vấn liên tiếp không được giữ cờ cũ

Trên cây xuyên suốt, thực hiện lần lượt các tập:

~~~text
{4,5,8,9}
{8,9}
{5}
{}
{2,4,5}
~~~

Các kết quả là:

~~~text
20 70
5 5
0 0
0 0
5 10
~~~

Nếu dùng mảng toàn cục mark hoặc dp mà không đặt lại đúng vị trí đã dùng, truy vấn nhỏ phía sau có thể bị ảnh hưởng dấu cũ.

### Ca J: hiệu năng với tổng k nhỏ

Dùng cây gốc rất lớn nhưng mỗi truy vấn chỉ chứa một hoặc hai đỉnh. Nếu tổng số nhãn truy vấn chỉ cỡ n, tổng thời gian không được có một lượt quét n ô ở mỗi truy vấn.

Ca này phát hiện:

- fill toàn bộ mảng mark hoặc dp mỗi lần.
- Tạo lại bảng LCA.
- DFS toàn cây để tìm những nhánh có dấu.
- Xóa danh sách kề ảo bằng vòng lặp trên 1..n.

Mã cục bộ trong bài không có những bước này.

## 20. Đối chiếu trên cây nhỏ

Có thể xây một lời giải chậm độc lập để kiểm tra hai đại lượng trong chương trình.

### 20.1. Tổng khoảng cách từng cặp

Sau khi loại trùng S, xét mọi cặp u<v theo thứ tự nào đó.

Duyệt cây từ u hoặc dựng đường bằng một lời giải chậm, rồi cộng trọng số đến v. Lấy tổng mọi cặp.

Với k nhỏ, chi phí O(k^2 n) vẫn chấp nhận được cho một công cụ tham chiếu. Không cần dùng lại builder virtual tree trong lời giải chậm.

### 20.2. Độ dài hợp đường

Với mỗi cặp trong S, liệt kê các ID cạnh trên đường nối và đánh dấu chúng. Cuối cùng cộng trọng số mỗi ID đã đánh dấu đúng một lần.

Nếu S có ít hơn hai đỉnh, không đánh dấu cạnh nào.

Cách này kiểm tra cây nối, khác với việc cộng mọi khoảng cách: một cạnh được nhiều cặp sử dụng vẫn chỉ cộng một lần cho connectorLength.

### 20.3. Kiểm tra trực tiếp các bất biến cấu trúc

Với virtual tree không rỗng:

- Mọi nhãn giữ lại là duy nhất.
- Có đủ mọi key sau loại trùng.
- m <= 2k−1.
- Đúng một đỉnh có parentIndex = −1.
- Mỗi đỉnh khác gốc có 0 <= parentIndex[i] < i.
- vertex[parentIndex[i]] là tổ tiên thực sự của vertex[i].
- Không có đỉnh giữ lại khác nằm ở giữa cha ảo và con ảo.
- Có đúng m−1 cạnh.
- Khoảng cách giữa mọi cặp key trên cây ảo bằng khoảng cách gốc.

Ở ca nhỏ, có thể kiểm tra điều “không có đỉnh giữa” bằng cách liệt kê toàn bộ C. Cách đó bậc hai nhưng dễ đối chiếu.

Không cần đưa các phép kiểm tra chậm này vào chương trình nộp.

### 20.4. Dữ liệu sinh nên có gì?

Ngoài cây ngẫu nhiên, dùng có chủ đích:

- Cây đường rất sâu.
- Cây hình sao.
- Cây cân bằng có nhiều điểm LCA.
- Các tập key toàn nằm trong một nhánh.
- Các tập có tổ tiên và hậu duệ cùng được chọn.
- Tập rỗng, singleton, nhiều nhãn trùng.
- Trọng số 0 và trọng số lớn theo cận.
- Nhiều truy vấn khác nhau trên cùng cây.

Sinh nhãn truy vấn ngẫu nhiên đơn thuần có thể ít gặp các trường hợp k=0 hoặc gốc ảo nằm sâu.

### 20.5. Các phép biến đổi giữ kết quả

Với ngữ nghĩa tập hợp:

- Đảo thứ tự nhãn trong truy vấn không đổi hai tổng.
- Lặp một nhãn đã có không đổi kết quả.
- Đảo thứ tự các dòng cạnh có thể đổi tin nhưng không đổi đáp án.
- Đổi gốc tiền xử lý và dựng lại toàn bộ chỉ số không đổi hai tổng.
- Nhân mọi trọng số với c không âm làm hai kết quả cùng nhân c.

Bất biến đổi gốc áp dụng cho những mục tiêu vô hướng của ví dụ. Một bài DP gắn với nguồn 1 hoặc quan hệ cha–con riêng có thể phụ thuộc gốc theo ý nghĩa đề.

## 21. Đọc lỗi chấm để xác định lớp sai

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Cây ảo thành một đường sai | Đã nối trực tiếp các đỉnh kề thay vì dùng stack tổ tiên? |
| Thiếu điểm phân nhánh | Có thêm LCA của mọi cặp kề trong S theo tin không? |
| Có đỉnh lặp hoặc cạnh tự nối | Có sort và unique sau khi thêm LCA không? |
| Sai khi key là tổ tiên của key khác | Có đánh dấu mọi key hay chỉ đánh dấu lá? |
| Sai ở tập rỗng | Có truy cập nodes[0] hoặc cấp phát từ 2k−1 âm không? |
| Sai khi k=1 | Có tự nối key đến gốc 1 không? |
| Độ dài nối bị lớn ở tập nằm sâu | Có thêm gốc không cần thiết rồi tính cả đường phía trên? |
| Tổng cặp sai nhưng cây nối đúng | cnt, tổng k, bội số hoặc việc chia 2 có sai không? |
| Cây nối đúng hình nhưng khoảng cách thiếu | Cạnh ảo có lưu cả đường nén không? |
| Sai từ truy vấn thứ hai | Cờ dấu, cạnh hoặc DP cũ còn sót? |
| Sai khi nhãn lộn xộn | Có sắp theo nhãn thay vì tin? |
| Time Limit Exceeded khi k nhỏ | Có bước O(n) cho từng truy vấn hoặc xét O(k^2) LCA? |
| Tổng lớn sai | Phép nhân đóng góp bị tính ở kiểu hẹp? |
| Runtime trên cây đường dài | DFS tiền xử lý hoặc DP đệ quy quá sâu? |
| Bài cắt cạnh sai dù khoảng cách đúng | Đang dùng tổng thay cho min trên đường ảo? |

Khi debug, xuất cây ảo nhỏ dưới dạng:

~~~text
chỉ_số_ảo nhãn_gốc cờ_dấu chỉ_số_cha độ_dài
~~~

Sau đó vẽ lại đúng các đường gốc mà từng cạnh đại diện.

Nếu cấu trúc đã đúng nhưng DP sai, không cần thay thuật toán dựng. Nếu DP có vẻ đúng trên một cây ảo tự vẽ nhưng builder thiếu LCA, cần sửa lớp cấu trúc trước.

## 22. Bài tự luyện về cấu trúc và thông tin cạnh

Các tình huống sau độc lập.

### Tình huống 1: gốc ảo nằm sâu

Cây có các cạnh:

~~~text
1–2: 4
2–3: 6
3–4: 2
3–5: 7
~~~

S = {4,5}. Hãy xác định tập giữ lại, gốc ảo, độ dài hai cạnh ảo và hai đại lượng đầu ra.

### Tình huống 2: tổ tiên cũng là dấu

Trên cây xuyên suốt, S = {2,4,5}. Hãy khởi tạo cnt và chạy DP ngược theo chỉ số ảo.

### Tình huống 3: thêm một điểm xuất phát

Vẫn S = {8,9} trên cây xuyên suốt, nhưng yêu cầu tính độ dài hợp các đường từ đỉnh 1 tới các dấu.

Có cần giữ 1 không? Nếu còn hỏi tổng khoảng cách giữa các dấu 8,9, có được đánh dấu thêm 1 trong phép đếm không?

### Tình huống 4: loại thông tin đường

Một cạnh ảo đại diện cho chuỗi có các chi phí 8,2,9. Hỏi:

- Độ dài cộng được của chuỗi.
- Chi phí nhỏ nhất nếu chỉ cần cắt một cạnh của chuỗi.
- Số cạnh của chuỗi.

Ba giá trị này có giống nhau không?

## 23. Tự đối chiếu

### Tình huống 1

LCA(4,5) = 3. Tập giữ lại C = {3,4,5}.

Hai cạnh ảo:

~~~text
3→4: 2
3→5: 7
~~~

Độ dài cây nối là 9. Chỉ có một cặp nên tổng khoảng cách cũng 9.

Đoạn 1–2–3 dài 10 không thuộc phần cây cần nối hai dấu.

### Tình huống 2

Virtual tree gồm 2→4 dài 4 và 2→5 dài 1.

Khởi tạo:

~~~text
cnt[2] = 1
cnt[4] = 1
cnt[5] = 1
k = 3
~~~

Đóng góp cặp:

~~~text
cạnh 2→4: 4 * 1 * 2 = 8
cạnh 2→5: 1 * 1 * 2 = 2
tổng = 10
~~~

Sau cộng ngược, cnt[2] = 3. Độ dài cây nối là 5.

### Tình huống 3

Cần giữ 1 làm điểm cấu trúc, vì yêu cầu liên quan đường từ 1. Cây ảo có các đỉnh 1,6,8,9, với cạnh 1→6 dài 7, 6→8 dài 2, 6→9 dài 3.

Độ dài hợp đường từ 1 tới 8 và 9 là 12.

Nếu hỏi thêm tổng khoảng cách giữa các dấu ban đầu, chỉ 8 và 9 được đánh dấu. Khi đó cạnh 1→6 có s=2 và k−s=0, nên đóng góp cặp 0. Hai cạnh dưới cho tổng cặp 5.

Nếu đánh dấu cả 1, đã đổi bài sang ba điểm và sẽ tính thêm các cặp với 1.

### Tình huống 4

~~~text
tổng chi phí trên chuỗi = 8 + 2 + 9 = 19
min chi phí cắt một cạnh = 2
số cạnh = 3
~~~

Cùng cấu trúc đường nén nhưng ba loại thông tin khác nhau. Tên “trọng số cạnh ảo” cần đi kèm định nghĩa cụ thể.

## 24. Bản ghi lời giải nên có gì?

Một lời giải dùng virtual tree nên làm rõ:

1. Những đỉnh nào quan trọng trong truy vấn và có cần điểm cố định nào khác.
2. Ngữ nghĩa tập hợp, đa tập hoặc khối lượng tại mỗi đỉnh.
3. Dữ liệu tiền xử lý: thứ tự DFS, tổ tiên, LCA và thông tin đường.
4. Cách thêm đủ LCA bằng các cặp kề nhau.
5. Cách nối cha ảo gần nhất bằng ngăn xếp.
6. Thông tin mỗi cạnh ảo đại diện cho đường gốc.
7. Vì sao phần bị bỏ không ảnh hưởng mục tiêu.
8. Trạng thái DP và cách tính đáp án.
9. Thời gian theo tổng kích thước truy vấn, không chỉ theo n,q.
10. Cách tránh đặt lại mảng toàn cây và kiểu số của các đóng góp.

Không cần tối ưu ngay bằng cách dựng một lượt khó kiểm soát nếu cách hai lần sắp xếp đã đáp ứng giới hạn. Hãy giữ các lớp “chọn đỉnh”, “dựng cạnh”, “tóm tắt đường” và “DP” đủ rõ để mỗi lớp có thể được kiểm tra.

## 25. Tài liệu đọc thêm

- [USACO Guide — Virtual Tree](https://usaco.guide/plat/VT): định nghĩa cây phụ trợ và hướng ứng dụng vào DP theo tập đỉnh nhỏ.
- [OI Wiki — Virtual Tree](https://oi-wiki.org/graph/virtual-tree/): các cách dựng theo thứ tự DFS và ngăn xếp.
- [CP-Algorithms — LCA bằng binary lifting](https://cp-algorithms.com/graph/lca_binary_lifting.html): tiền xử lý tổ tiên và truy vấn LCA.

Virtual tree giữ các đỉnh truy vấn, giữ chỗ phân nhánh và nén những đường trung gian bằng thông tin đủ cho bài. Sau một lần tiền xử lý cây gốc, mỗi truy vấn có thể được xử lý trên một cấu trúc chỉ lớn theo số đỉnh thực sự liên quan.
