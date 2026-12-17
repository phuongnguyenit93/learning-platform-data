# Kết hợp LCA với tổng tiền tố và truy vấn đường đi

Trên một cây, giữa hai đỉnh có đúng một đường đi đơn. Nếu cần trả lời nhiều câu hỏi về tổng dữ liệu trên đường đi đó, duyệt lại từng cạnh cho mỗi truy vấn có thể quá chậm.

Ta có thể chọn một gốc, lưu tổng trên đường từ gốc đến từng đỉnh, rồi dùng tổ tiên chung gần nhất — LCA — để xác định phần chung của hai đường từ gốc. Nhờ phép cộng và trừ, phần chung bị loại đi, chỉ còn đường cần hỏi.

Điểm dễ sai nhất là dữ liệu nằm trên **cạnh** hay trên **đỉnh**. Với tổng cạnh, loại phần chung hai lần là đủ. Với tổng đỉnh, phải giữ LCA đúng một lần. Bài học sẽ xây dựng hai công thức riêng, ghép với binary lifting và chỉ ra giới hạn khi có cập nhật.

## 1. Phạm vi và câu hỏi cần xác định

Giả sử đầu vào là một cây vô hướng có n đỉnh, cạnh và giá trị đã biết. Ban đầu xét các truy vấn tĩnh: cấu trúc cây, trọng số cạnh và giá trị đỉnh không đổi trong suốt các truy vấn.

Một truy vấn (u,v) có thể hỏi:

- Tổng trọng số các cạnh trên đường u–v.
- Tổng giá trị các đỉnh trên đường u–v, tính cả hai đầu.
- Số cạnh hoặc số đỉnh trên đường.
- Số đỉnh thỏa một thuộc tính, nếu có thể diễn tả bằng tổng các giá trị 0/1.

Không đồng nhất các đại lượng này chỉ vì đều dùng cùng đường đi.

| Dữ liệu | Đường u đến chính u chứa gì? | Kết quả tương ứng |
|---|---|---|
| Trọng số cạnh | Không có cạnh | Tổng 0 |
| Giá trị đỉnh | Có đỉnh u | Tổng a[u] |
| Đếm cạnh | 0 cạnh | 0 |
| Đếm đỉnh | 1 đỉnh | 1 |

Bảng nhỏ này là phép kiểm tra nhanh cho công thức, đặc biệt khi LCA trùng một đầu truy vấn.

### 1.1. Đường đi đơn là đối tượng đang xét

Trong cây, đường đi đơn giữa hai đỉnh là duy nhất. Tổng trọng số của nó vẫn được xác định nếu có cạnh âm.

Nếu cạnh được xem là độ dài vật lý, đề thường cho trọng số không âm. Nếu cho số âm, nên gọi đại lượng là “tổng trọng số đường đi”, thay vì tự khẳng định nó thỏa các tính chất khoảng cách thông thường.

Không xét việc đi qua một cạnh nhiều lần để tận dụng giá trị âm. Đó là một yêu cầu khác với đường đi đơn trên cây.

### 1.2. Vì sao gốc chỉ là công cụ tiền xử lý?

Đường u–v trong cây vô hướng không thay đổi khi đổi gốc. Tuy nhiên parent, depth, LCA và các tổng từ gốc có thể thay đổi.

Ta chọn một gốc cố định, thường là đỉnh 1, để định nghĩa các mảng. Nếu tính nhất quán, kết quả tổng đường u–v vẫn đúng với bất kỳ gốc nào.

Không chọn LCA theo trọng số hoặc giá trị đỉnh. LCA phụ thuộc cấu trúc cây có gốc.

## 2. Chuẩn bị các đại lượng từ gốc

Chọn gốc r. Với mỗi đỉnh x, lưu:

| Ký hiệu | Ý nghĩa |
|---|---|
| parent[x] | Cha của x trong cây gốc r |
| depth[x] | Số cạnh trên đường r–x |
| D[x] | Tổng trọng số cạnh trên đường r–x |
| P[x] | Tổng giá trị đỉnh trên đường r–x, tính cả r và x |
| a[x] | Giá trị riêng của đỉnh x |

Đặt:

~~~text
parent[r] = r
depth[r] = 0
D[r] = 0
P[r] = a[r]
~~~

Với cạnh từ cha x xuống con y có trọng số w:

~~~text
parent[y] = x
depth[y] = depth[x] + 1
D[y] = D[x] + w
P[y] = P[x] + a[y]
~~~

Có thể dùng DFS hoặc BFS để tính những mảng này: chỉ cần cha được xử lý trước con. Không cần thứ tự Euler liên tiếp vì ở bước này ta không hỏi đoạn cây con.

### 2.1. Depth khác tổng trọng số

Nếu cạnh từ gốc đến một đỉnh có trọng số 100, độ sâu của đỉnh đó vẫn là 1.

Trong cây có trọng số âm, D của con còn có thể nhỏ hơn D của cha. depth luôn tăng đúng 1 theo mỗi cạnh đi xuống.

Binary lifting cân bằng hai đỉnh bằng depth, không dùng D để so sánh độ sâu. Nếu thay depth bằng tổng trọng số, cạnh 0 hoặc cạnh âm dễ làm thuật toán LCA sai.

### 2.2. Tiền tố trên cây khác tiền tố theo thứ tự DFS

P[x] là tổng trên một đường từ gốc đến x. Nó không phải tổng của mọi đỉnh được DFS thăm trước x.

Ví dụ gốc 1 có hai con 2 và 3. Khi DFS đã thăm xong nhánh 2 rồi sang 3, tổng từ gốc đến 3 chỉ gồm 1 và 3, không gồm toàn bộ nhánh 2.

Vì vậy phải tính P[con] từ P[cha], không duy trì một tổng toàn cục rồi chỉ tăng mãi khi duyệt.

Nếu dùng một biến tích lũy trong DFS đệ quy, phải hoàn tác lúc quay lui; lưu mảng P bằng công thức cha–con thường rõ ràng hơn.

## 3. LCA xác định chỗ hai đường gặp nhau

LCA(u,v) là tổ tiên chung của u và v có độ sâu lớn nhất, với quy ước mỗi đỉnh là tổ tiên của chính nó.

Gọi l = LCA(u,v). Khi đó:

- Đường r–u và r–v có phần chung từ r đến l.
- Đường u–v gồm nhánh từ u lên l và nhánh từ l xuống v.
- Hai nhánh chỉ giao nhau tại đỉnh l, không có cạnh chung.

Nếu u là tổ tiên của v thì l = u. Nếu u = v thì l = u = v.

Binary lifting tiền xử lý các tổ tiên cách 1, 2, 4, 8, ... cạnh để tìm LCA trong O(log n), với bảng O(n log n). [CP-Algorithms — LCA bằng binary lifting](https://cp-algorithms.com/graph/lca_binary_lifting.html) trình bày nguyên lý và các cách thực hiện.

### 3.1. Vì sao không chỉ dùng cha trực tiếp?

Có thể nâng đỉnh sâu hơn từng bước cho đến cùng độ sâu, rồi nâng cả hai từng bước. Cách này đúng nhưng có thể mất O(n) cho một truy vấn trên cây đường.

Với q truy vấn lớn, thời gian O(nq) là không phù hợp. Binary lifting nén nhiều bước cha thành một phép nhảy theo lũy thừa của 2.

### 3.2. LCA không phải điểm giữa đường

Điểm giữa đường u–v có thể nằm sâu hơn hoặc nằm trong một cạnh. LCA là khái niệm theo gốc, không phải đỉnh chia đôi độ dài.

Cũng không chọn tổ tiên có giá trị nhãn nhỏ nhất. Đỉnh có nhãn 1 chỉ là LCA của nhiều cặp khi gốc và cấu trúc cho phép, không do nhãn của nó nhỏ.

## 4. Công thức tổng trọng số cạnh

Gọi l = LCA(u,v).

Phần cạnh r–l được tính một lần trong D[u] và một lần trong D[v], nhưng không thuộc đường u–v. Vì vậy:

~~~text
edgeSum(u,v) = D[u] + D[v] - 2 * D[l]
~~~

Có thể suy ra bằng cách tách hai nhánh:

~~~text
tổng cạnh l–u = D[u] - D[l]
tổng cạnh l–v = D[v] - D[l]
~~~

Hai nhánh không có cạnh chung, nên cộng chúng lại.

### 4.1. Trường hợp một đầu là LCA

Nếu l = u:

~~~text
D[u] + D[v] - 2*D[u] = D[v] - D[u]
~~~

Đó đúng là tổng cạnh từ u xuống v.

Nếu u = v:

~~~text
D[u] + D[u] - 2*D[u] = 0
~~~

Không cần thêm trường hợp riêng trong công thức.

### 4.2. Số cạnh và khoảng cách trên cây không trọng số

Nếu mỗi cạnh có trọng số 1, D chính là depth. Khi đó:

~~~text
edgeCount(u,v)
= depth[u] + depth[v] - 2*depth[l]
~~~

Số đỉnh trên đường là:

~~~text
vertexCount(u,v) = edgeCount(u,v) + 1
~~~

Dạng câu hỏi khoảng cách này xuất hiện trong [CSES — Distance Queries](https://cses.fi/problemset/task/1135). Với cây có trọng số bất kỳ, phải dùng D để lấy tổng trọng số và dùng depth để lấy số cạnh; hai kết quả không thay thế nhau.

### 4.3. Không thêm giá trị của LCA vào tổng cạnh

LCA là một đỉnh. Nó không có “trọng số cạnh riêng” cần cộng trở lại trong công thức cạnh.

Nếu lưu trọng số cạnh cha–con tại đỉnh con để tiện cài đặt, trọng số gắn với l khi đó là cạnh từ parent[l] đến l. Cạnh này nằm phía trên đường u–v và phải bị loại.

Đây là lý do việc gắn cạnh vào đỉnh con không biến bài tổng cạnh thành bài tổng đỉnh có cùng công thức hoàn toàn.

## 5. Công thức tổng giá trị đỉnh

P[x] tính cả r và x. Với l = LCA(u,v), xét:

~~~text
P[u] + P[v] - 2*P[l]
~~~

Phép trừ này loại:

- Hai bản sao của mọi đỉnh từ r đến trước l.
- Cả hai bản sao của l.

Nhưng đường u–v cần chứa l đúng một lần. Do đó:

~~~text
vertexSum(u,v)
= P[u] + P[v] - 2*P[l] + a[l]
~~~

Có thể tách nhánh để thấy rõ:

~~~text
P[u] - P[l]    -> các đỉnh từ dưới l đến u
P[v] - P[l]    -> các đỉnh từ dưới l đến v
+a[l]          -> thêm l đúng một lần
~~~

### 5.1. Những trường hợp kiểm tra nhanh

Với u = v, l = u:

~~~text
P[u] + P[u] - 2*P[u] + a[u] = a[u]
~~~

Với u là tổ tiên của v:

~~~text
vertexSum(u,v) = P[v] - P[u] + a[u]
~~~

Với l = r:

~~~text
vertexSum(u,v) = P[u] + P[v] - a[r]
~~~

Hai đường từ gốc đều có a[r]; chỉ cần giữ một bản.

Nếu đặt P[r] = 0 dù a[r] khác 0, công thức này không còn mô tả đúng loại tiền tố đã định nghĩa. Hãy giữ cùng một quy ước từ khởi tạo đến truy vấn.

### 5.2. Một công thức khác dùng cha của LCA

Nếu định nghĩa P của “đỉnh trước gốc” là 0, có thể viết:

~~~text
vertexSum(u,v) = P[u] + P[v] - P[l] - P[parent[l]]
~~~

vì P[l] = P[parent[l]] + a[l].

Nhưng nếu code đặt parent[r] = r để đơn giản bảng tổ tiên, không được dùng nguyên công thức này ở l = r: P[parent[r]] lúc đó là P[r], không phải 0.

Công thức có +a[l] không cần một đỉnh giả và xử lý gốc thống nhất, nên được dùng trong chương trình của bài học.

### 5.3. Bỏ hai đầu nếu đề yêu cầu

Nếu u khác v và đề chỉ tính các đỉnh nằm giữa hai đầu:

~~~text
internalVertexSum(u,v)
= vertexSum(u,v) - a[u] - a[v]
~~~

Nếu u = v, tập đỉnh nằm giữa là rỗng, nên kết quả 0. Không trừ a[u] hai lần từ một đường chỉ có một đỉnh rồi nhận −a[u].

Với hai đỉnh kề nhau, tổng các đỉnh bên trong bằng 0. Những yêu cầu bao gồm hay loại đầu mút phải được nêu trước khi sửa công thức.

## 6. Ví dụ xuyên suốt

Chọn gốc 1. Cây có bảy đỉnh với các cạnh và trọng số:

| Cạnh | Trọng số |
|---|---:|
| 1–2 | 4 |
| 1–3 | 7 |
| 2–4 | 3 |
| 2–5 | 2 |
| 3–6 | 5 |
| 6–7 | 1 |

Giá trị đỉnh:

~~~text
a[1..7] = 5, 2, 8, -1, 4, 6, 3
~~~

~~~mermaid
graph TD
    N1["1: giá trị 5"] ---|"4"| N2["2: giá trị 2"]
    N1 ---|"7"| N3["3: giá trị 8"]
    N2 ---|"3"| N4["4: giá trị -1"]
    N2 ---|"2"| N5["5: giá trị 4"]
    N3 ---|"5"| N6["6: giá trị 6"]
    N6 ---|"1"| N7["7: giá trị 3"]
~~~

### 6.1. Bảng tiền xử lý

| x | parent[x] | depth[x] | D[x] | P[x] |
|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 0 | 5 |
| 2 | 1 | 1 | 4 | 7 |
| 3 | 1 | 1 | 7 | 13 |
| 4 | 2 | 2 | 7 | 6 |
| 5 | 2 | 2 | 6 | 11 |
| 6 | 3 | 2 | 12 | 19 |
| 7 | 6 | 3 | 13 | 22 |

P[4] = 6 nhỏ hơn P[2] = 7 vì a[4] = −1. Điều đó hoàn toàn hợp lệ; không dùng P để suy độ sâu.

### 6.2. Hai đỉnh có LCA nằm trong một nhánh

Với u = 4, v = 5:

~~~text
l = 2
đường đỉnh: 4 -> 2 -> 5
~~~

Tổng cạnh:

~~~text
D[4] + D[5] - 2*D[2]
= 7 + 6 - 8
= 5
~~~

Tổng đỉnh:

~~~text
P[4] + P[5] - 2*P[2] + a[2]
= 6 + 11 - 14 + 2
= 5
~~~

Hai kết quả bằng nhau trong ví dụ này chỉ là trùng hợp: cạnh là 3 + 2, còn đỉnh là −1 + 2 + 4.

### 6.3. Hai nhánh khác nhau, LCA là gốc

Với u = 4, v = 7:

~~~text
l = 1
đường: 4 -> 2 -> 1 -> 3 -> 6 -> 7
~~~

Tổng cạnh:

~~~text
7 + 13 - 2*0 = 20
~~~

Tổng đỉnh:

~~~text
6 + 22 - 2*5 + 5 = 23
~~~

Đếm cạnh:

~~~text
2 + 3 - 2*0 = 5
~~~

Đường có sáu đỉnh, gồm đủ hai đầu và gốc.

### 6.4. Một đầu là tổ tiên và truy vấn trùng đỉnh

Với u = 3, v = 7, LCA là 3:

~~~text
edgeSum = 7 + 13 - 2*7 = 6
vertexSum = 13 + 22 - 2*13 + 8 = 17
~~~

Với u = v = 6:

~~~text
edgeSum = 0
vertexSum = 6
edgeCount = 0
~~~

Một bộ kiểm thử chỉ có các cặp khác nhánh sẽ bỏ sót những lỗi ở trường hợp một đầu chính là LCA.

## 7. Binary lifting để trả lời LCA

Lưu bảng:

~~~text
up[j][x] = tổ tiên cách x đúng 2^j bước cha
~~~

Ta quy ước tổ tiên khi đã vượt gốc vẫn là gốc bằng cách đặt parent[r] = r. Nhờ đó mọi ô bảng đều chứa một nhãn hợp lệ.

Hàng đầu:

~~~text
up[0][x] = parent[x]
~~~

Các hàng tiếp theo:

~~~text
up[j][x] = up[j-1][ up[j-1][x] ]
~~~

Một bước nhảy 2^j được ghép từ hai bước nhảy 2^(j−1).

### 7.1. Số hàng cần dùng

Chọn LOG sao cho các chỉ số hàng là 0..LOG−1 và đủ biểu diễn mọi khoảng cách tổ tiên không quá n−1.

Một cách tránh làm tròn log số thực:

~~~cpp
int LOG = 1;
while ((1LL << LOG) <= n) {
    ++LOG;
}
~~~

Với n = 1, LOG vẫn bằng 1. Bảng có hàng 0 và không cần truy cập một hàng âm.

Phép dịch dùng 1LL để tránh dùng một số nguyên 32 bit cho việc tính lũy thừa; miền n của bài cũng phải phù hợp kiểu và số bit đang dùng.

### 7.2. Nâng một đỉnh lên k bước

Phân tích k thành tổng các lũy thừa của 2. Với mỗi bit j đang bật, gán:

~~~text
x = up[j][x]
~~~

Nếu k <= depth[x] ban đầu, kết quả là đúng tổ tiên k cạnh phía trên. Nếu k lớn hơn depth, mẫu code có gốc tự trỏ sẽ dừng tại gốc, nhưng đó không có nghĩa “tổ tiên thứ k tồn tại”.

Với bài hỏi tổ tiên thứ k, phải kiểm tra yêu cầu vượt gốc riêng. Với LCA, số bước nâng để cân bằng là một chênh lệch độ sâu hợp lệ.

### 7.3. Thuật toán LCA theo độ sâu

Để tìm LCA(u,v):

1. Nếu u nông hơn v, đổi chỗ hai biến.
2. Nâng u lên depth[u] − depth[v] bước.
3. Nếu u = v, đó là LCA.
4. Duyệt j từ LOG−1 về 0:
   - Nếu up[j][u] khác up[j][v], nâng cả hai bằng bước 2^j.
   - Nếu hai tổ tiên bằng nhau, chưa nâng ở bước đó.
5. Trả up[0][u].

Sau khi cân bằng, hai đỉnh ở cùng độ sâu. Khi tổ tiên 2^j của chúng khác nhau, bước nhảy còn nằm dưới LCA và giữ nguyên LCA của cặp.

Nếu tổ tiên tương ứng bằng nhau, nâng cả hai tới đó sẽ chạm hoặc vượt LCA, làm mất khả năng xác định đúng vị trí gặp thấp nhất bằng quy tắc đang dùng.

Duyệt từ bước lớn xuống nhỏ giúp kết thúc ở hai đỉnh khác nhau ngay dưới LCA. Cha của chúng là đáp án.

### 7.4. Tại sao cần kiểm tra bằng nhau sau cân bằng?

Nếu u vốn là tổ tiên của v, sau khi cân bằng hai biến đã cùng là u. Nếu bỏ qua kiểm tra và luôn trả cha ở cuối, có thể trả lên cao hơn LCA một bước.

Ca u = v cũng được giải quyết ngay tại kiểm tra này.

### 7.5. Không thay các biến gốc dùng tính tiền tố

Hàm LCA thường thay u,v nội bộ để nâng lên. Khi trở về phần tính tổng đường đi, phải vẫn dùng hai đầu ban đầu.

Trong C++, truyền u,v bằng giá trị trong hàm lca giữ nguyên biến bên gọi. Nếu viết mọi bước trực tiếp trong vòng truy vấn, nên lưu originalU và originalV trước khi nâng.

Dùng các đỉnh đã bị nâng vào D hoặc P có thể chỉ tính được một đoạn gần LCA, bỏ mất phần dưới của đường cần hỏi.

## 8. Tiền xử lý không đệ quy

Các tổng từ gốc chỉ cần cha được xử lý trước con. Ta có thể dùng một vector làm hàng đợi:

~~~text
order = [root]

với từng vị trí đầu đọc của order:
    u = đỉnh tại vị trí đó

    với mỗi cạnh u–v:
        nếu v là cha của u:
            bỏ qua

        ghi cha, độ sâu và tiền tố của v từ u
        thêm v vào cuối order
~~~

Đây là một lượt duyệt theo chiều từ gốc xuống. Không dùng recursion, nên cây đường dài không tạo n lời gọi hàm lồng nhau.

Đầu vào được bảo đảm là cây. Vì vậy bỏ qua cha là đủ: mọi láng giềng khác của u là một con chưa được xử lý.

Nếu cần thêm tin/tout Euler cho mở rộng cập nhật, không lấy thứ tự hàng đợi này làm thứ tự Euler cây con. BFS không bảo đảm cây con liên tiếp. Lúc đó cần một lần DFS đúng thứ tự vào–ra hoặc một phương án DFS kết hợp.

### 8.1. Khi nào điền các hàng của up?

Có hai cách hợp lệ:

- Khi biết cha của con v, điền mọi up[j][v] ngay vì tổ tiên của v đã được xử lý trước.
- Tính xong up[0] cho mọi đỉnh, rồi duyệt j từ nhỏ đến lớn để điền toàn bộ hàng j.

Chương trình dưới đây dùng cách thứ hai. Khi tính hàng j, toàn bộ hàng j−1 đã có nên công thức truy cập đúng dữ liệu.

Không điền hàng j trước khi mọi ô mà nó phụ thuộc đã được khởi tạo.

## 9. Chương trình C++17 đầy đủ

Chương trình nhận cả giá trị đỉnh lẫn trọng số cạnh, rồi trả về hai tổng cho mỗi truy vấn.

### 9.1. Định dạng và giới hạn minh họa

Đầu vào:

~~~text
n q
a[1] a[2] ... a[n]
n - 1 dòng:
    u v w
q dòng:
    u v
~~~

Đầu ra: với mỗi truy vấn, in:

~~~text
tổng_trọng_số_cạnh tổng_giá_trị_đỉnh
~~~

Tổng đỉnh tính cả u và v, mỗi đỉnh đúng một lần.

Giả định:

- 1 <= n <= 200000.
- 0 <= q <= 200000.
- Nhãn đỉnh thuộc 1..n.
- |a[u]| <= 10^9 và |w| <= 10^9.
- Input là một cây vô hướng hợp lệ.
- Cạnh, trọng số và giá trị tĩnh.
- Gốc tiền xử lý là 1.

Các giới hạn này dành cho chương trình minh họa. Khi nộp bài khác, cần đọc lại kiểu dữ liệu và đúng định dạng đầu ra của đề.

### 9.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <vector>

using namespace std;

struct Edge {
    int to;
    long long weight;
};

struct PathAnswer {
    long long edgeSum;
    long long vertexSum;
    int edgeCount;
};

class TreePaths {
private:
    int n_;
    int log_;
    vector<vector<int>> up;
    vector<int> depth;
    vector<long long> edgePrefix;
    vector<long long> vertexPrefix;
    vector<long long> value;

public:
    TreePaths(const vector<vector<Edge>>& adj,
              const vector<long long>& initialValue,
              int root)
        : n_(static_cast<int>(adj.size()) - 1),
          log_(1),
          depth(n_ + 1, 0),
          edgePrefix(n_ + 1, 0),
          vertexPrefix(n_ + 1, 0),
          value(initialValue) {
        while ((1LL << log_) <= n_) {
            ++log_;
        }

        up.assign(log_, vector<int>(n_ + 1, root));

        vector<int> order;
        order.reserve(n_);
        order.push_back(root);

        up[0][root] = root;
        depth[root] = 0;
        edgePrefix[root] = 0;
        vertexPrefix[root] = value[root];

        for (size_t head = 0; head < order.size(); ++head) {
            int u = order[head];

            for (const Edge& e : adj[u]) {
                int v = e.to;

                if (v == up[0][u]) {
                    continue;
                }

                up[0][v] = u;
                depth[v] = depth[u] + 1;
                edgePrefix[v] = edgePrefix[u] + e.weight;
                vertexPrefix[v] = vertexPrefix[u] + value[v];

                order.push_back(v);
            }
        }

        for (int j = 1; j < log_; ++j) {
            for (int u = 1; u <= n_; ++u) {
                up[j][u] = up[j - 1][up[j - 1][u]];
            }
        }
    }

    int jump(int u, int steps) const {
        for (int j = 0; j < log_; ++j) {
            if ((steps >> j) & 1) {
                u = up[j][u];
            }
        }
        return u;
    }

    int lca(int u, int v) const {
        if (depth[u] < depth[v]) {
            swap(u, v);
        }

        u = jump(u, depth[u] - depth[v]);

        if (u == v) {
            return u;
        }

        for (int j = log_ - 1; j >= 0; --j) {
            if (up[j][u] != up[j][v]) {
                u = up[j][u];
                v = up[j][v];
            }
        }

        return up[0][u];
    }

    PathAnswer queryPath(int u, int v) const {
        int l = lca(u, v);

        long long sumEdges =
            edgePrefix[u] + edgePrefix[v]
            - 2LL * edgePrefix[l];

        long long sumVertices =
            vertexPrefix[u] + vertexPrefix[v]
            - 2LL * vertexPrefix[l] + value[l];

        int countEdges =
            depth[u] + depth[v] - 2 * depth[l];

        return {sumEdges, sumVertices, countEdges};
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    if (!(cin >> n >> q)) {
        return 0;
    }

    vector<long long> value(n + 1);
    for (int u = 1; u <= n; ++u) {
        cin >> value[u];
    }

    vector<vector<Edge>> adj(n + 1);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        long long w;
        cin >> u >> v >> w;
        adj[u].push_back({v, w});
        adj[v].push_back({u, w});
    }

    TreePaths paths(adj, value, 1);

    while (q--) {
        int u, v;
        cin >> u >> v;

        PathAnswer answer = paths.queryPath(u, v);
        cout << answer.edgeSum << ' '
             << answer.vertexSum << '\n';
    }

    return 0;
}
~~~

Phương thức jump ở đây được gọi với số bước không âm, không lớn hơn độ sâu đỉnh ban đầu. Đó là tiền điều kiện của việc dùng nó trong LCA; phương thức không tự báo lỗi nếu bên ngoài gọi vượt gốc.

edgeCount được trả về trong cấu trúc để có thể dùng thêm, nhưng chương trình chỉ in hai tổng theo giao diện đã định nghĩa.

### 9.3. Đầu vào và đầu ra của ví dụ xuyên suốt

~~~text
7 6
5 2 8 -1 4 6 3
1 2 4
1 3 7
2 4 3
2 5 2
3 6 5
6 7 1
4 5
4 7
3 7
1 6
6 6
2 4
~~~

Đầu ra dự kiến:

~~~text
5 5
20 23
6 17
12 19
0 6
3 1
~~~

Ở dòng cuối, đường 2–4 có cạnh trọng số 3 và hai đỉnh có tổng 2 + (−1) = 1.

### 9.4. Các giả định của lượt duyệt

Chương trình không có visited vì input là cây. Nếu thay input bằng một đồ thị có chu trình, chỉ bỏ cạnh về cha không ngăn được việc thăm lại và không xác định đúng các tổng cần hỏi.

Ngay cả khi đầu vào có đúng n−1 dòng cạnh, dữ liệu tự sinh vẫn phải được bảo đảm liên thông. Chỉ đếm dòng cạnh chưa đủ nếu có cạnh lặp, tự nối hoặc thành phần rời.

Nếu đề cho rừng, cần duyệt từng thành phần, lưu component[u] và từ chối truy vấn khác thành phần. Một bảng LCA không tự tạo đường nối giữa hai cây rời nhau.

### 9.5. Cây một đỉnh và số truy vấn bằng 0

Với n = 1, bảng up có một hàng, gốc tự trỏ, D[1] = 0 và P[1] = a[1]. Truy vấn (1,1) trả 0 và a[1].

Nếu q = 0, chương trình không in thêm dòng nào. Không in bảng tiền xử lý hoặc một tổng toàn cây nếu đề không yêu cầu.

## 10. Chứng minh đúng của lời giải

Có thể tổ chức chứng minh thành ba phần.

### 10.1. Các mảng tiền tố đúng

Gốc được khởi tạo theo định nghĩa. Mỗi con v được tính sau cha u:

~~~text
D[v] = D[u] + w(u,v)
P[v] = P[u] + a[v]
~~~

Vì đường gốc–v là đường gốc–u nối thêm đúng một cạnh và một đỉnh, các mảng đúng bằng quy nạp theo độ sâu.

### 10.2. LCA được tìm đúng

Bước cân bằng nâng đỉnh sâu hơn đúng chênh lệch độ sâu và không vượt qua LCA.

Nếu hai đỉnh trùng nhau sau cân bằng, đỉnh đó là LCA.

Nếu còn khác nhau, mỗi bước nhảy chỉ thực hiện khi hai tổ tiên cùng khoảng cách vẫn khác nhau, nên cả hai vẫn ở dưới LCA. Duyệt từ bước lớn xuống nhỏ đưa chúng tới hai đỉnh có cha chung và chưa trùng nhau. Cha chung đó là LCA thấp nhất.

### 10.3. Hai công thức khớp đúng đường đi

Hai đường gốc–u và gốc–v chung đoạn gốc–l. Các cạnh chung không nằm trên đường u–v, nên trừ 2*D[l].

Với đỉnh, trừ 2*P[l] còn loại cả l khỏi cả hai nhánh. Cộng a[l] giữ lại l đúng một lần.

Do LCA và tiền tố đều đúng, hai tổng được trả về đúng cho đường duy nhất u–v.

## 11. Phân tích thời gian, bộ nhớ và kiểu số

Lượt duyệt đầu tiên O(n). Dựng bảng có n đỉnh và O(log n) hàng mất O(n log n).

Mỗi truy vấn:

- Tìm LCA O(log n).
- Tính hai công thức và số cạnh O(1).

Tổng:

~~~text
Tiền xử lý: O(n log n)
Mỗi truy vấn: O(log n)
Toàn bộ: O((n + q) log n)
Bộ nhớ: O(n log n)
~~~

Không cần ma trận khoảng cách n×n hoặc lưu trước mọi cặp tổng đường đi.

### 11.1. Ước lượng bảng up

Với n = 200000, cách chọn LOG ở trên cho 18 hàng, chỉ số 0..17. Bảng có khoảng 3,6 triệu số nguyên, thường khoảng 14,4 MB nếu int là 4 byte, chưa tính phần quản lý vector.

Các mảng tiền tố dùng long long; danh sách kề lưu hai bản ghi cho mỗi cạnh. Khi giới hạn bộ nhớ chặt, phải tính cả phần đệm của struct Edge và chi phí từng vector.

O(n log n) mô tả tốc độ tăng, không thay cho việc ước lượng byte thực tế.

### 11.2. Tổng có thể vượt int 32 bit

Một đường có thể chứa n đỉnh hoặc n−1 cạnh. Với trị tuyệt đối giá trị không quá 10^9, tổng có thể cỡ 2*10^14.

Các biểu thức trung gian P[u]+P[v]−2P[l] cũng cần kiểu đủ rộng. Vì vậy các tiền tố và kết quả đều là long long; dùng 2LL để làm rõ phép nhân ở kiểu đó.

Nếu giới hạn lớn hơn, có thể cần kiểu rộng hơn theo môi trường biên dịch. Không chỉ nhìn cận từng giá trị đầu vào để chọn kiểu tổng.

### 11.3. Không dùng số thực để lấy số hàng

Tính LOG bằng vòng lặp lũy thừa tránh các vấn đề làm tròn gần một lũy thừa của 2 và xử lý n = 1 gọn.

Không khai báo bảng với quá ít hàng từ một hằng số chép ở bài có n nhỏ hơn. Thiếu bit cao có thể chỉ sai trên cây sâu hoặc n vượt một mốc cụ thể.

## 12. Các phép toán khác có thể dùng tiền tố

Điểm chung của tổng là có thể loại bỏ phần đã được tính vào bằng phép nghịch đảo tương ứng. Không phải phép tổng hợp nào cũng làm được.

### 12.1. XOR trên cạnh và đỉnh

Gọi XE[x] là XOR trọng số cạnh từ gốc đến x. Mỗi cạnh chung xuất hiện hai lần và tự triệt tiêu:

~~~text
edgeXor(u,v) = XE[u] xor XE[v]
~~~

Công thức này không cần LCA.

Nếu XV[x] là XOR giá trị đỉnh từ gốc đến x, tính cả hai đầu:

~~~text
vertexXor(u,v) = XV[u] xor XV[v] xor a[l]
~~~

Các đỉnh chung, gồm cả l, bị triệt tiêu; thêm a[l] giữ lại l một lần.

Không thay phép trừ 2*P[l] bằng một thao tác XOR với l theo cảm tính. Hãy đếm số lần xuất hiện của từng đối tượng.

### 12.2. Đếm đỉnh có thuộc tính

Đặt a[x] = 1 nếu x có thuộc tính cần hỏi, ngược lại bằng 0. Tổng đỉnh trên đường trở thành số đỉnh có thuộc tính.

Ví dụ đếm đỉnh đang mang màu đỏ trong dữ liệu tĩnh dùng:

~~~text
countRed(u,v)
= redPrefix[u] + redPrefix[v]
  - 2*redPrefix[l] + isRed[l]
~~~

Nếu mỗi truy vấn hỏi một màu khác nhau và số màu lớn, không thể tạo tùy ý một mảng tiền tố n×số_màu mà bỏ qua bộ nhớ. Kỹ thuật đếm đa màu cần xem lại ràng buộc.

### 12.3. Tổng theo môđun

Các công thức tổng vẫn dùng được theo môđun M, nhưng sau phép trừ cần chuẩn hóa kết quả về miền được yêu cầu.

Trong các ngôn ngữ như C++, phần dư của số âm có thể âm. Không để kết quả trung gian âm rồi in trực tiếp nếu đề muốn số từ 0 đến M−1.

Kiểu số còn phải chứa được phép cộng hoặc nhân trước khi lấy môđun, theo đúng cận của M.

### 12.4. Trung bình trên đường

Tính tổng đỉnh và số đỉnh:

~~~text
sum = vertexSum(u,v)
count = edgeCount(u,v) + 1
~~~

Sau đó mới chia theo yêu cầu: phân số chính xác, số thực hoặc phép chia môđun nếu có điều kiện phù hợp.

Không lấy trung bình của hai tiền tố rồi trừ nhau. Trung bình không cộng trừ trực tiếp giống tổng vì các mẫu số khác nhau.

## 13. Khi có cập nhật điểm: duy trì tiền tố thay vì dựng lại

Các mảng P và D trong chương trình chính là dữ liệu tĩnh. Nếu đổi một giá trị rồi chỉ sửa một ô tiền tố, các truy vấn sau có thể sai.

Tuy nhiên, với **cập nhật một đỉnh** và **truy vấn tổng đường**, chưa cần chuyển ngay sang HLD. Ta có thể giữ bảng LCA, dùng Euler để xác định cây con và một Fenwick để duy trì thay đổi của các tiền tố.

Ý tưởng dựa trên một nhận xét:

~~~text
Đổi a[s] thêm delta
-> P[x] tăng delta đúng với những x thuộc cây con s.
~~~

Vì đường gốc–x chứa s khi và chỉ khi s là tổ tiên của x.

### 13.1. Đánh số Euler cho cây con

Dùng DFS, ghi mỗi đỉnh một lần khi đi vào:

~~~text
tin[u] = vị trí của u trong thứ tự DFS
tout[u] = vị trí ngay sau toàn bộ cây con u
~~~

Cây con u tương ứng đoạn nửa mở:

~~~text
[tin[u], tout[u])
~~~

timer chỉ tăng khi ghi một đỉnh, không tăng khi đi ra. Toàn bộ mảng có n vị trí từ 0 đến n−1.

Tính chất cây con liên tiếp này được trình bày trong [USACO Guide — Euler Tour Technique](https://usaco.guide/gold/tree-euler).

Không dùng thứ tự hàng đợi trong chương trình chính làm Euler. Lượt duyệt đó tính cha và tiền tố đúng, nhưng không bảo đảm các hậu duệ liên tiếp. Nếu mở rộng chương trình theo cách này, thêm một lần DFS có thời điểm vào–ra hoặc thay lượt tiền xử lý bằng DFS phù hợp. Với cây sâu, dùng ngăn xếp tường minh nếu cần.

### 13.2. Cộng đoạn, hỏi điểm trên các tiền tố

Giữ P0[x], tổng gốc–x tại thời điểm ban đầu. Một Fenwick trên mảng hiệu lưu các lượng tăng của tiền tố theo vị trí Euler.

Để cộng delta cho mọi tiền tố ở đoạn [l,r):

~~~text
diff[l] += delta
diff[r] -= delta
~~~

Giá trị tăng tại vị trí p là tổng diff[0..p]. Vì vậy:

~~~text
currentPrefix(x)
= P0[x] + prefixDiff(tin[x] + 1)
~~~

Trong đó prefixDiff(k) lấy tổng k phần tử đầu tiên, tức diff[0..k).

Đây là Fenwick dùng cho **cộng đoạn, hỏi điểm**. Nó có ý nghĩa khác với Fenwick lưu trực tiếp giá trị đỉnh để lấy tổng cây con.

### 13.3. Mã thành phần với chỉ số Euler từ 0

Đoạn sau minh họa Fenwick hiệu, chưa phải một chương trình độc lập. Giả sử đã có tin, tout, LCA và P0 từ tiền xử lý.

~~~cpp
class RangeAddPointQuery {
private:
    int n_;
    vector<long long> bit;

    void addDifference(int pos, long long delta) {
        for (int i = pos + 1; i <= n_; i += i & -i) {
            bit[i] += delta;
        }
    }

public:
    explicit RangeAddPointQuery(int n)
        : n_(n), bit(n + 1, 0) {}

    // Add delta to every position in [l, r).
    void rangeAdd(int l, int r, long long delta) {
        if (l == r) {
            return;
        }

        addDifference(l, delta);
        if (r < n_) {
            addDifference(r, -delta);
        }
    }

    // Get the accumulated increment at position pos.
    long long pointQuery(int pos) const {
        long long result = 0;

        for (int i = pos + 1; i > 0; i -= i & -i) {
            result += bit[i];
        }

        return result;
    }
};
~~~

Khi r = n, không cần ghi dấu trừ tại n vì mọi truy vấn điểm đều có vị trí nhỏ hơn n.

Cập nhật gán đỉnh s thành x:

~~~text
delta = x - currentValue[s]
change.rangeAdd(tin[s], tout[s], delta)
currentValue[s] = x
~~~

Tiền tố hiện tại:

~~~text
getP(v) = P0[v] + change.pointQuery(tin[v])
~~~

Truy vấn tổng đỉnh đường u–v:

~~~text
l = LCA(u,v)
answer = getP(u) + getP(v) - 2*getP(l) + currentValue[l]
~~~

Phải dùng giá trị **hiện tại** của LCA. Nếu chỉ sửa các tiền tố động mà vẫn cộng a[l] ban đầu, truy vấn có LCA vừa được cập nhật sẽ sai.

### 13.4. Ví dụ cập nhật ngay tại LCA

Trong cây xuyên suốt, gán a[2] từ 2 thành 10, nên delta = 8.

Các tiền tố của 2, 4, 5 đều tăng 8:

~~~text
P mới[2] = 15
P mới[4] = 14
P mới[5] = 19
~~~

Tiền tố của 1, 3, 6, 7 không đổi.

Đường 4–5 có LCA 2. Tổng mới là:

~~~text
14 + 19 - 2*15 + 10 = 13
~~~

Đối chiếu trực tiếp:

~~~text
a[4] + a[2] + a[5] = -1 + 10 + 4 = 13
~~~

Đường 4–7 có tổng cũ 23 và chứa đỉnh 2, nên tổng mới là 31. Đường 6–7 không chứa 2, nên tổng giữ nguyên 9.

### 13.5. Vì sao phép cộng trừ vẫn đúng sau cập nhật?

Fenwick duy trì đúng mỗi tiền tố hiện tại:

- Nếu s thuộc cả đường gốc–u và gốc–v và nằm phía trên l, delta xuất hiện hai lần rồi bị trừ hai lần.
- Nếu s nằm trên một nhánh của đường u–v dưới l, delta xuất hiện đúng một lần.
- Nếu s = l, hai tiền tố đầu và phép trừ triệt tiêu delta; currentValue[l] thêm lại đúng một lần.

Công thức không phụ thuộc cách các tiền tố được lưu. Chỉ cần getP trả đúng tổng gốc–đỉnh tại thời điểm truy vấn.

### 13.6. Độ phức tạp của mở rộng

- Euler và tiền tố ban đầu: O(n).
- Bảng LCA: O(n log n).
- Một phép gán đỉnh: O(log n).
- Một truy vấn đường: O(log n), gồm LCA và ba lần đọc Fenwick.
- Bộ nhớ: O(n log n), chủ yếu là bảng up.

Cấu trúc cây cố định nên LCA, tin và tout không đổi khi chỉ sửa giá trị đỉnh.

Bài [CSES — Path Queries](https://cses.fi/problemset/task/1138) là dạng luyện tập hỏi tổng từ gốc sau cập nhật đỉnh. Với hai đầu tùy ý, kết hợp các tổng hiện tại với LCA như trên.

## 14. Khi chỉ có cập nhật trọng số một cạnh

Xét cạnh giữa cha p và con c trong cây đã chọn gốc. Nếu trọng số của cạnh tăng delta, tổng cạnh từ gốc đến x tăng delta khi và chỉ khi x thuộc cây con c.

Do đó dùng cùng một cấu trúc cộng đoạn, hỏi điểm:

~~~text
đổi trọng số cạnh (p,c):
    delta = trọng_số_mới - trọng_số_hiện_tại
    changeEdges.rangeAdd(tin[c], tout[c], delta)

getD(x):
    return D0[x] + changeEdges.pointQuery(tin[x])

edgeSum(u,v):
    l = LCA(u,v)
    return getD(u) + getD(v) - 2*getD(l)
~~~

Không cập nhật cây con của p, vì sẽ làm thay đổi cả những đường không đi qua cạnh p–c.

### 14.1. Xác định đầu con bằng parent, không bằng nhãn

Với cạnh có ID nối u và v:

~~~text
nếu parent[u] = v:
    child = u
ngược lại:
    child = v
~~~

Dưới giả định cạnh thuộc cây, một trong hai đỉnh là cha của đỉnh kia. Có thể tiền xử lý childOfEdge[id] để mỗi cập nhật không cần suy lại.

Đỉnh có nhãn lớn hơn chưa chắc là con; gốc được chọn và cấu trúc cây quyết định quan hệ đó.

### 14.2. Cập nhật cạnh không đổi giá trị đỉnh

Nếu cần hỗ trợ cả gán đỉnh lẫn gán cạnh và hỏi hai tổng, giữ hai cấu trúc thay đổi độc lập:

- changeVertices cho P.
- changeEdges cho D.

Bảng LCA và Euler được dùng chung. Mỗi cấu trúc trả đúng loại tiền tố của mình.

Ví dụ đổi cạnh 1–2 từ 4 thành 9 làm D của 2,4,5 tăng 5. Đường 4–5 không đi qua cạnh đó, nên tổng cạnh vẫn là 5: phần tăng trong hai đầu bị −2*D[l] triệt tiêu. Đường 4–7 đi qua cạnh đó, nên tổng cạnh tăng từ 20 thành 25.

## 15. Khi nào cần kỹ thuật khác?

LCA và các tiền tố động xử lý tốt những phép toán cộng có thể triệt tiêu phần chung. Không phải mọi truy vấn đường đều có tính chất này.

### 15.1. Min và max không có phép trừ tiền tố

Giả sử lưu min từ gốc đến mỗi đỉnh. Nếu một giá trị rất nhỏ nằm phía trên LCA, nó có thể chi phối cả hai tiền tố dù không thuộc đường cần hỏi.

Không có phép “trừ min chung” để khôi phục min của đường u–v.

Với dữ liệu tĩnh, có thể lưu min/max trên mỗi bước nhảy binary lifting:

~~~text
up[j][u]
aggregate[j][u] = tổng hợp của đoạn nhảy từ u lên tổ tiên 2^j bước
~~~

Khi nâng đỉnh, kết hợp các đoạn đã đi qua. Phải định nghĩa rõ có bao gồm hai đầu hay chỉ tính cạnh để không lặp LCA.

Với dữ liệu động, HLD và segment tree là một hướng phổ biến.

### 15.2. Cập nhật trên cả một đường

Nếu cần gán hoặc cộng cho mọi đỉnh trên đường u–v rồi hỏi tổng đường khác, cập nhật đó không phải một cây con đơn giản của một điểm.

Không dùng nguyên quy tắc “cộng delta vào [tin[u],tout[u])”, vì nó cập nhật hậu duệ u thay vì đường u–v.

Có thể dùng HLD để tách một đường thành O(log n) đoạn trên mảng, rồi dùng cấu trúc cập nhật đoạn. [CP-Algorithms — Heavy-light decomposition](https://cp-algorithms.com/graph/hld.html) mô tả cách chuyển truy vấn đường sang các truy vấn đoạn.

Trong một cách triển khai thông dụng với segment tree, một truy vấn hoặc cập nhật đường mất O(log^2 n). Cận cụ thể phụ thuộc phép toán và cách tổ chức cấu trúc.

### 15.3. Phép toán phụ thuộc thứ tự

Tổng và XOR không thay đổi khi đảo hướng đường đi. Ghép chuỗi, nhân ma trận hoặc một số phép biến đổi có thể phụ thuộc thứ tự.

Nếu phải tổng hợp từ u đến v theo thứ tự, đoạn u lên l và đoạn l xuống v có hướng ngược nhau. Một bảng tổng hợp đơn hướng không nhất thiết đủ.

Cần lưu cả chiều thuận và nghịch, hoặc thiết kế cách ghép có kiểm soát thứ tự. Không áp dụng phép cộng trừ tiền tố của tổng cho một phép toán không tương ứng.

### 15.4. Dữ liệu có màu hoặc nhiều loại thuộc tính

Nếu chỉ đếm một thuộc tính tĩnh, tổng 0/1 dùng được. Nếu mỗi truy vấn hỏi một màu khác nhau, không tự tạo mảng n nhân số màu khi số màu lớn.

Nếu màu thay đổi hoặc truy vấn hỏi số màu phân biệt, đó không còn là một tổng cố định đơn giản. Cần xem lại ràng buộc và chọn kỹ thuật phù hợp.

### 15.5. Thay đổi cấu trúc cây

Cắt hoặc nối cạnh có thể đổi parent, depth, LCA, các đường từ gốc và đoạn Euler. Bảng up cùng các tiền tố của cây cũ không tự cập nhật được chỉ bằng một phép cộng đoạn.

Đây là bài toán cấu trúc động, cần phân tích riêng. Đổi một **trọng số cạnh** giữ cấu trúc khác hẳn cắt hoặc thêm một **cạnh**.

## 16. Một đường không nhất thiết là một đoạn Euler

Preorder DFS biến **cây con** thành đoạn liên tiếp, nhưng đường tùy ý giữa hai đỉnh có thể không liên tiếp.

Ví dụ cây gốc 1 có các cạnh 1–2, 1–3, 2–4, 2–5. DFS duyệt tăng dần cho:

~~~text
order = 1, 2, 4, 5, 3
~~~

Đường 4–3 gồm các đỉnh 4,2,1,3. Nó không chứa đỉnh 5, nhưng đoạn mảng từ tin[4] đến tin[3] lại chứa 5 và thiếu 1,2.

Vì vậy không lấy tổng một đoạn giữa tin[u] và tin[v] để thay tổng đường.

Trong mở rộng cập nhật điểm, Euler dùng để xác định **những tiền tố bị ảnh hưởng**, tức hậu duệ của đỉnh được sửa. Truy vấn đường vẫn dùng LCA và ba tiền tố, không hỏi một đoạn giữa hai đầu.

### 16.1. Không nhầm tổng cây con với tổng đường từ gốc

Cùng một cây có thể cần cả hai loại:

| Đại lượng | Mảng và thao tác |
|---|---|
| Tổng giá trị trong cây con u | Giá trị đỉnh theo Euler, tổng [tin[u],tout[u]) |
| Tổng giá trị từ gốc đến u | P[u], hoặc P0[u] + lượng tăng tiền tố tại tin[u] |
| Tổng giá trị đường u–v | Kết hợp các tổng từ gốc qua LCA |

Một Fenwick lưu giá trị đỉnh và một Fenwick lưu hiệu thay đổi tiền tố có thể có cùng số ô, nhưng không cùng ý nghĩa.

Đọc đúng mảng mà cấu trúc đang biểu diễn trước khi viết công thức truy vấn.

## 17. Rừng, gốc và tính hợp lệ của đầu vào

### 17.1. Hai đỉnh khác thành phần không có đường

Nếu input là rừng:

1. Duyệt từ một gốc cho mỗi thành phần.
2. Lưu component[x].
3. Chỉ gọi LCA cho u,v cùng thành phần.
4. Với cặp khác thành phần, trả trạng thái theo đề.

Không cho mọi gốc trỏ về một đỉnh giả rồi coi đường qua đỉnh giả là đường có thật trong rừng. Một siêu gốc có thể giúp tổ chức tiền xử lý nhưng không bổ sung đường đi cho bài gốc.

Nếu dùng Euler trên rừng, chạy DFS từng gốc với timer chung. Mỗi cây con vẫn thành đoạn, nhưng phải giữ kiểm tra thành phần cho truy vấn đường.

### 17.2. Thay gốc tiền xử lý

Đổi gốc có thể đổi LCA của một cặp, D/P và parent, nhưng đường vô hướng và tổng trên đường không đổi nếu tính lại nhất quán.

Đây là một phép đối chiếu hữu ích: trên ca nhỏ, tiền xử lý từ gốc khác rồi hỏi cùng cặp u,v phải cho cùng tổng cạnh và tổng đỉnh.

Không thay một phần của gốc cũ bằng một phần của gốc mới. Chẳng hạn LCA theo gốc mới và P theo gốc cũ không dùng chung công thức.

### 17.3. Có n−1 cạnh chưa đủ nếu không bảo đảm liên thông

Input tự sinh có thể có cạnh lặp hoặc tự nối, làm một vùng có chu trình trong khi vùng khác cô lập.

Chương trình minh họa giả định cây hợp lệ; nó không xác thực mọi đồ thị. Khi viết bộ sinh, có thể tạo cây bằng cách cho mỗi đỉnh mới chọn một cha trong các đỉnh đã có, rồi hoán vị nhãn nếu cần.

Nếu cần xác thực, kiểm tra miền nhãn, số cạnh và tính liên thông. Không dùng kết quả của một chương trình LCA trên dữ liệu ngoài hợp đồng để đánh giá công thức đường đi.

## 18. Kiểm thử tĩnh có mục đích

Các ca sau theo định dạng chương trình ở phần 9: n,q; một dòng giá trị; n−1 dòng cạnh có trọng số; q cặp đỉnh.

Kết quả được suy ra bằng tay. Bài học không khẳng định mã đã được chạy hoặc được hệ thống chấm chấp nhận.

### Ca A: một đỉnh

~~~text
1 3
7
1 1
1 1
1 1
~~~

Không có dòng cạnh vì n−1 = 0. Kỳ vọng:

~~~text
0 7
0 7
0 7
~~~

Ca này kiểm tra LOG, gốc tự trỏ và sự khác nhau giữa đường rỗng về cạnh với đường chứa một đỉnh.

### Ca B: đường ba đỉnh có trọng số âm

~~~text
3 3
10 -2 5
1 2 4
2 3 -1
1 1
1 3
2 3
~~~

Kỳ vọng:

~~~text
0 10
3 13
-1 3
~~~

Không lấy trị tuyệt đối của tổng cạnh. Trên đường đơn, cạnh trọng số −1 đóng góp −1.

### Ca C: hai nhánh, LCA là gốc

~~~text
5 4
1 2 3 4 5
1 2 7
1 3 2
2 4 6
3 5 9
4 5
2 5
1 4
3 5
~~~

Kỳ vọng:

~~~text
24 15
18 11
13 7
9 8
~~~

Đường 2–5 là 2→1→3→5, tổng cạnh 7+2+9 = 18, tổng đỉnh 2+1+3+5 = 11.

Ca có gốc mang giá trị khác 0 giúp phát hiện P[root] bị khởi tạo sai.

### Ca D: LCA nằm trong một nhánh

~~~text
6 3
2 4 8 1 3 6
1 2 5
1 3 7
2 4 2
2 5 9
3 6 4
4 5
4 2
5 5
~~~

Kỳ vọng:

~~~text
11 8
2 5
0 3
~~~

LCA(4,5) = 2. LCA(4,2) = 2, còn truy vấn (5,5) giữ đúng một giá trị đỉnh.

### Ca E: trọng số cạnh và giá trị đỉnh khác nhau rõ rệt

~~~text
2 2
100 200
1 2 7
1 2
2 2
~~~

Kỳ vọng:

~~~text
7 300
0 200
~~~

Nếu hai cột cùng một giá trị, kiểm tra việc đọc nhầm D và P hoặc bỏ a[l].

### Ca F: tổng lớn

~~~text
3 2
1000000000 1000000000 1000000000
1 2 1000000000
2 3 1000000000
1 3
1 2
~~~

Kỳ vọng:

~~~text
2000000000 3000000000
1000000000 2000000000
~~~

Tổng đỉnh ba tỷ không nằm trong miền int có dấu 32 bit.

### Ca G: cạnh bằng 0 không có nghĩa cùng độ sâu

~~~text
3 2
5 6 7
1 2 0
2 3 0
1 3
2 3
~~~

Kỳ vọng:

~~~text
0 18
0 13
~~~

D[1], D[2], D[3] đều bằng 0, nhưng depth lần lượt là 0,1,2. LCA phải dùng depth, không dùng D.

### Ca H: cây đường sâu

Sinh n lớn với cạnh i–i+1. Hỏi (1,n), (n/2,n), (i,i), và những cặp đảo thứ tự.

Tiền xử lý dùng lượt duyệt không đệ quy; truy vấn không được đi từng bước cha dọc cả đường.

Đây là ca hiệu năng, không cần in toàn bộ n dòng trong tài liệu để diễn đạt nó.

## 19. Kiểm thử mở rộng cập nhật điểm

Những tình huống sau dành cho mở rộng Euler + Fenwick, không phải đầu vào để chạy nguyên chương trình tĩnh ở phần 9.

### 19.1. Cập nhật LCA

Trên cây xuyên suốt, gán a[2] = 10:

~~~text
vertexSum(4,5) = 13
vertexSum(4,7) = 31
vertexSum(6,7) = 9
vertexSum(2,2) = 10
~~~

Nếu quên cập nhật giá trị dùng trong +a[l], truy vấn (4,5) và (2,2) dễ sai.

### 19.2. Cập nhật gốc

Từ trạng thái ban đầu, tăng a[1] thêm 4.

- Đường 4–7 đi qua gốc nên tổng đỉnh tăng từ 23 thành 27.
- Đường 4–5 có LCA 2, không đi qua gốc nên tổng giữ 5.
- Đường 1–1 trả giá trị gốc mới là 9.

Mọi tiền tố tăng 4, nhưng biểu thức ba tiền tố và giá trị LCA vẫn loại đúng ảnh hưởng của gốc trên đường không đi qua nó.

### 19.3. Cập nhật lá và gán lặp

Gán lá 5 từ 4 thành 10, rồi từ 10 thành −2:

~~~text
delta thứ nhất = 6
delta thứ hai = -12
~~~

Không tính delta thứ hai từ giá trị ban đầu 4.

Chỉ tiền tố của lá 5 thay đổi. Một đường không chứa 5 phải giữ nguyên tổng đỉnh.

### 19.4. Cập nhật cạnh ở phía trên LCA

Đổi cạnh 1–2 từ 4 thành 9:

~~~text
edgeSum(4,5) = 5
edgeSum(4,7) = 25
edgeSum(2,2) = 0
~~~

Nếu cộng một delta cho mọi đường có một đầu trong cây con 2 mà không xét đầu còn lại, có thể cộng sai cho đường 4–5. Công thức tiền tố hiện tại xử lý sự triệt tiêu tự động.

### 19.5. Cập nhật ở đoạn có tout = n

Khi cây con nằm cuối thứ tự DFS hoặc cập nhật gốc, biên r có thể bằng n. Fenwick hiệu không được đọc hoặc ghi một phần tử mảng ngoài miền.

Phép bỏ dấu trừ tại r = n đúng vì mọi truy vấn vị trí đều nhỏ hơn n. Không vì thế đổi tout thành n−1 rồi làm mất đỉnh cuối.

## 20. Đối chiếu với lời giải chậm trên cây nhỏ

Với n nhỏ, có thể trả lời một truy vấn bằng cách:

1. Chạy BFS hoặc DFS từ u để lấy một cha tạm cho mỗi đỉnh.
2. Dừng khi tìm v hoặc duyệt hết cây.
3. Đi ngược từ v về u theo cha tạm, liệt kê từng cạnh và từng đỉnh.
4. Cộng trực tiếp để lấy hai tổng.

Độ phức tạp O(n) mỗi truy vấn đủ cho việc đối chiếu các ca nhỏ.

Không cần dùng lại LCA trong lời giải tham chiếu. Cách độc lập này giúp phát hiện cả lỗi tìm LCA lẫn lỗi công thức.

### 20.1. Sinh cặp truy vấn có chủ đích

Ngoài cặp ngẫu nhiên, hãy có:

- u = v.
- Hai đầu là cha và con.
- Một đầu là gốc.
- Một đầu là tổ tiên xa của đầu kia.
- Hai lá ở hai nhánh khác nhau.
- Hai lá chung LCA không phải gốc.
- Hai đầu đảo thứ tự.
- Nhiều truy vấn lặp cùng một cặp.

Với tổng vô hướng, query(u,v) phải bằng query(v,u).

### 20.2. Tách lỗi LCA khỏi lỗi tiền tố

Trên cây nhỏ, tìm LCA chậm bằng cách đánh dấu đường tổ tiên của u rồi đi từ v lên.

So từng thành phần:

~~~text
lca nhanh với lca chậm
D[x] với tổng cạnh trực tiếp từ gốc
P[x] với tổng đỉnh trực tiếp từ gốc
công thức đường với đường liệt kê trực tiếp
~~~

Chỉ khi một lớp sai mới cần sửa lớp đó. Không thay toàn bộ cài đặt khi đã biết LCA đúng và chỉ thiếu giá trị LCA ở tổng đỉnh.

### 20.3. Đối chiếu sau cập nhật

Với mở rộng động, lời giải chậm chỉ sửa giá trị tại đỉnh hoặc trọng số cạnh gốc, rồi liệt kê đường để cộng.

Sau mỗi cập nhật, có thể hỏi mọi cặp trên cây rất nhỏ và so với các tiền tố động. Điều này kiểm tra cả đoạn Euler bị tác động lẫn việc dùng giá trị hiện tại của LCA.

### 20.4. Các biến đổi giữ kết quả

Những phép thử bổ sung:

- Đảo thứ tự cạnh đầu vào.
- Đảo hai đầu của mọi cạnh vô hướng.
- Chọn gốc tiền xử lý khác rồi tính lại toàn bộ dữ liệu.
- Đổi nhãn đỉnh theo một hoán vị, đồng thời đổi giá trị và truy vấn tương ứng.

Các phép này có thể đổi parent, LCA hoặc thứ tự duyệt, nhưng không đổi đường vô hướng và tổng cần trả cho cặp tương ứng.

Một bộ kiểm thử vượt qua không thay thế chứng minh. Một phản ví dụ nhỏ, ngược lại, đủ chỉ ra công thức hoặc bất biến đang sai.

## 21. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Tổng đỉnh thiếu đúng a[LCA] | Quên cộng lại giá trị LCA |
| Cặp (u,u) trả 0 ở tổng đỉnh | Dùng công thức cạnh cho dữ liệu đỉnh |
| Cặp tổ tiên–hậu duệ trả LCA cao hơn một bước | Thiếu kiểm tra bằng nhau sau cân bằng |
| Sai khi cạnh bằng 0 hoặc âm | Dùng D thay depth để nâng đỉnh |
| Sai ở hai nhánh nhưng đúng trong một nhánh | LCA hoặc phần chung chưa bị loại đúng |
| Tổng lớn sai | Tiền tố, kết quả hoặc biểu thức trung gian dùng kiểu hẹp |
| Runtime trên cây đường | Đệ quy quá sâu hoặc thiếu hàng up |
| Tổng sai dù LCA đúng | Tiền tố không được tính từ cha trước con |
| Cập nhật điểm làm sai nhiều đường | Cộng vào nhầm đoạn Euler hoặc dùng tiền tố tĩnh cũ |
| Chỉ sai khi cập nhật LCA | Giá trị cộng lại ở LCA chưa phải giá trị hiện tại |
| Chỉ sai khi cập nhật gốc hoặc nhánh cuối | Biên tout = n của Fenwick hiệu |
| Đổi trọng số cạnh làm sai đường không đi qua nó | Xác định sai đầu con của cạnh |
| Cặp khác thành phần vẫn trả một số | Thiếu kiểm tra component ở biến thể rừng |
| Đáp án đúng nhưng bị chấm sai định dạng | In thêm LCA, số cạnh hoặc cột phụ ngoài yêu cầu |

Một dòng debug hữu ích:

~~~text
u v l depth[u] depth[v] D[u] D[v] D[l] P[u] P[v] P[l] a[l]
~~~

Với dữ liệu động, thay các P hoặc D bằng giá trị hiện tại mà cấu trúc thực sự trả.

Khi gặp Time Limit Exceeded, kiểm tra xem LCA có còn đi từng bước cha, tiền tố có bị dựng lại toàn bộ sau mỗi cập nhật, hoặc mỗi truy vấn có vô tình duyệt cả cây không.

## 22. Bài tự luyện về tổng đường

Các tình huống dưới đây độc lập. Hãy viết định nghĩa tiền tố và xác định LCA trước khi thay số.

### Tình huống 1: hai loại tổng

Cây gốc 1:

~~~text
1–2: 3
1–3: 4
2–4: 5
3–5: 6
~~~

Giá trị đỉnh lần lượt là 2,7,11,13,17.

Tính tổng cạnh và tổng đỉnh cho (4,5), (2,4), (1,5).

### Tình huống 2: đếm đỉnh có thuộc tính

Trên cùng cây, đánh dấu các đỉnh 1,4,5. Mỗi đỉnh được đánh dấu có giá trị chỉ báo 1, các đỉnh khác là 0.

Có bao nhiêu đỉnh được đánh dấu trên đường 4–5? Có bao nhiêu trên đường 2–4?

### Tình huống 3: thay đổi giá trị gốc

Gán giá trị gốc từ 2 thành −2. Các tổng đường 4–5 và 2–4 thay đổi ra sao?

Nếu dùng Euler + Fenwick, đoạn nào của các tiền tố cần tăng và delta bằng bao nhiêu?

### Tình huống 4: đổi trọng số cạnh

Gán cạnh 1–2 từ 3 thành 8. Đường 4–5 và đường 2–4 thay đổi tổng cạnh ra sao?

Phải cập nhật cây con của đỉnh nào theo gốc 1?

### Tình huống 5: chỉ hỏi số cạnh

Nếu đề chỉ hỏi số cạnh trên đường u–v, có cần giữ D hoặc P không? Nếu đề hỏi số đỉnh, sửa kết quả thế nào?

## 23. Tự đối chiếu

### Tình huống 1

| Cặp | LCA | Tổng cạnh | Tổng đỉnh |
|---|---:|---:|---:|
| 4,5 | 1 | 18 | 50 |
| 2,4 | 2 | 5 | 20 |
| 1,5 | 1 | 10 | 30 |

Ví dụ đường 4–5 gồm 4→2→1→3→5. Tổng cạnh 5+3+4+6 = 18; tổng đỉnh 13+7+2+11+17 = 50.

### Tình huống 2

Đường 4–5 chứa ba đỉnh đánh dấu 4,1,5, nên đáp án 3.

Đường 2–4 chỉ có đỉnh 4 được đánh dấu, nên đáp án 1.

Dùng tiền tố chỉ báo và công thức tổng đỉnh, không dùng công thức tổng cạnh.

### Tình huống 3

Delta ở gốc là −4.

- Đường 4–5 chứa gốc nên tổng đỉnh giảm từ 50 thành 46.
- Đường 2–4 không chứa gốc nên tổng đỉnh giữ 20.

Mọi tiền tố từ gốc đều giảm 4, tương ứng cộng −4 vào [0,n). Công thức LCA vẫn loại đúng phần gốc ở đường không chứa nó.

### Tình huống 4

Cạnh 1–2 tăng 5. Đường 4–5 chứa cạnh này nên tổng cạnh tăng từ 18 thành 23.

Đường 2–4 chỉ dùng cạnh 2–4 nên giữ tổng 5.

Theo gốc 1, đầu con của cạnh là 2; cập nhật đoạn Euler của cây con 2.

### Tình huống 5

Chỉ cần depth và LCA:

~~~text
số cạnh = depth[u] + depth[v] - 2*depth[l]
số đỉnh = số cạnh + 1
~~~

Không cần D hoặc P nếu không có câu hỏi khác dùng chúng. Trọng số cạnh có thể rất lớn nhưng không ảnh hưởng số cạnh trên đường.

## 24. Bản ghi lời giải nên có gì?

Một lời giải rõ ràng nên nêu đủ:

1. Gốc, parent, depth và định nghĩa LCA.
2. Dữ liệu nằm trên cạnh hay trên đỉnh.
3. Định nghĩa tiền tố từ gốc, đặc biệt D[root] = 0 và P[root] = a[root].
4. Cách tiền xử lý binary lifting và số hàng.
5. Công thức tổng đường, với l = LCA(u,v).
6. Vì sao phần chung bị loại và LCA được giữ đúng số lần.
7. Trường hợp u = v, một đầu là LCA và kiểu số cho tổng.
8. Nếu có cập nhật, cấu trúc nào duy trì đúng tiền tố hiện tại.
9. Độ phức tạp theo đúng cài đặt.

Với dữ liệu tĩnh, không cần HLD chỉ để lấy tổng. Với cập nhật điểm và tổng đường trên cấu trúc cố định, Euler cộng đoạn–hỏi điểm vẫn có thể duy trì tiền tố trong O(log n). Khi phép toán hoặc phạm vi cập nhật khác đi, phân tích lại thay vì áp dụng nguyên công thức.

## 25. Tài liệu đọc thêm

- [CP-Algorithms — LCA bằng binary lifting](https://cp-algorithms.com/graph/lca_binary_lifting.html): bảng tổ tiên và truy vấn LCA.
- [CSES — Distance Queries](https://cses.fi/problemset/task/1135): truy vấn số cạnh trên đường.
- [CSES — Path Queries](https://cses.fi/problemset/task/1138): cập nhật điểm và tổng từ gốc.
- [USACO Guide — Euler Tour Technique](https://usaco.guide/gold/tree-euler): ánh xạ cây con thành đoạn cho cập nhật ảnh hưởng các tiền tố.
- [CP-Algorithms — Heavy-light decomposition](https://cp-algorithms.com/graph/hld.html): cách xử lý các phép toán đường đi cần cấu trúc tổng quát hơn.

Tổng từ gốc và LCA tách một đường thành hai nhánh có phần chung đã biết. Việc xác định dữ liệu nằm trên cạnh hay trên đỉnh quyết định công thức, còn kiểu cập nhật quyết định cách duy trì các tiền tố.
