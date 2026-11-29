# Định lý luồng cực đại–lát cắt cực tiểu

Một mạng truyền dữ liệu có thể chuyển tối đa bao nhiêu đơn vị thông tin từ nguồn đến đích? Nếu muốn chỉ ra điểm nghẽn của mạng, cần nhìn vào một đường đi riêng lẻ hay một nhóm cạnh? Hai câu hỏi này liên hệ chặt chẽ qua **định lý luồng cực đại–lát cắt cực tiểu**: lượng có thể chuyển lớn nhất bằng tổng dung lượng nhỏ nhất của một lát cắt ngăn nguồn khỏi đích.

Định lý cung cấp cả thuật toán lẫn cách chứng minh một kết quả đã tối ưu. Ta xây dựng một luồng khả thi để có cận dưới, rồi tìm một lát cắt có cùng giá trị để có cận trên. Khi hai cận bằng nhau, không cần thử tất cả các phương án khác.

## 1. Mô hình mạng luồng

Xét một đồ thị có hướng hữu hạn \(G=(V,E)\), với:

- Đỉnh nguồn \(s\) và đỉnh đích \(t\), trong đó \(s\ne t\).
- Mỗi cạnh \(e\) có dung lượng hữu hạn \(c(e)\ge 0\).
- Các dung lượng đo bằng cùng một đơn vị, chẳng hạn số đơn vị dữ liệu mỗi giây.

Một **luồng khả thi** gán cho mỗi cạnh \(e\) một số \(f(e)\), thỏa mãn hai nhóm điều kiện.

### 1.1. Ràng buộc dung lượng

\[
0\le f(e)\le c(e)\qquad\text{với mọi }e\in E.
\]

Luồng trên một cạnh phải theo chiều cạnh và không vượt quá dung lượng.

### 1.2. Bảo toàn luồng

Tại mọi đỉnh trung gian \(v\notin\{s,t\}\):

\[
\sum_{(u,v)\in E}f(u,v)
=
\sum_{(v,w)\in E}f(v,w).
\]

Tổng lượng đi vào bằng tổng lượng đi ra. Đỉnh trung gian không tự tạo thêm hoặc làm mất luồng.

Ký hiệu \(f(u,v)\) ở đây chỉ áp dụng cho các cạnh có trong mạng. Nếu có nhiều cạnh cùng chiều giữa một cặp đỉnh, có thể giữ chúng như các cạnh riêng biệt và tính tổng theo từng cạnh.

### 1.3. Giá trị của luồng

Giá trị luồng là lượng ròng rời khỏi nguồn:

\[
|f|=
\sum_{(s,v)\in E}f(s,v)
-
\sum_{(u,s)\in E}f(u,s).
\]

Nhờ bảo toàn luồng ở các đỉnh trung gian, giá trị này cũng bằng lượng ròng đi vào đích:

\[
|f|=
\sum_{(u,t)\in E}f(u,t)
-
\sum_{(t,v)\in E}f(t,v).
\]

Trong nhiều ví dụ, không có cạnh đi vào \(s\) hoặc đi ra khỏi \(t\), nên công thức đơn giản thành tổng lượng đi ra khỏi \(s\). Định nghĩa ròng giúp phát biểu vẫn đúng khi mạng có những cạnh đó.

Bài toán **luồng cực đại** là tìm luồng khả thi có \(|f|\) lớn nhất. Giá trị luồng không phải tổng \(f(e)\) trên mọi cạnh, vì cùng một đơn vị luồng có thể đi qua nhiều cạnh.

## 2. Một mạng ví dụ xuyên suốt

Xét mạng gồm bốn đỉnh \(s,a,b,t\), với các dung lượng:

| Cạnh | Dung lượng |
|---|---:|
| \(s\to a\) | 3 |
| \(s\to b\) | 2 |
| \(a\to b\) | 2 |
| \(a\to t\) | 2 |
| \(b\to t\) | 3 |

```mermaid
flowchart LR
    s((s)) -->|3| a((a))
    s -->|2| b((b))
    a -->|2| b
    a -->|2| t((t))
    b -->|3| t
```

Một luồng khả thi là:

\[
f(s,a)=3,\quad f(s,b)=2,\quad f(a,b)=1,
\quad f(a,t)=2,\quad f(b,t)=3.
\]

Tại \(a\), lượng vào là 3 và lượng ra là \(1+2=3\). Tại \(b\), lượng vào là \(2+1=3\) và lượng ra là 3. Mọi dung lượng đều được tôn trọng, nên đây là luồng khả thi có giá trị:

\[
|f|=3+2=5.
\]

Ta biết giá trị tối ưu ít nhất bằng 5. Nhưng muốn khẳng định 5 là lớn nhất, cần một lập luận giới hạn mọi luồng khác. Lát cắt thực hiện vai trò đó.

## 3. Lát cắt và dung lượng lát cắt

Một **lát cắt nguồn–đích** là một phân hoạch \((S,T)\) của tập đỉnh:

\[
S\cup T=V,\qquad S\cap T=\varnothing,
\qquad s\in S,\quad t\in T.
\]

Dung lượng của lát cắt là tổng dung lượng các cạnh đi **từ \(S\) sang \(T\)**:

\[
c(S,T)=
\sum_{\substack{(u,v)\in E\\u\in S,\ v\in T}}c(u,v).
\]

Các cạnh từ \(T\) về \(S\) không được cộng vào dung lượng lát cắt này. Chiều của cạnh là một phần thiết yếu của định nghĩa.

Mọi đường đi có hướng từ \(s\) đến \(t\) phải có ít nhất một bước đi từ \(S\) sang \(T\). Vì thế, nếu xóa toàn bộ cạnh theo chiều đó, không còn đường đi từ nguồn đến đích.

Trong mạng ví dụ, các lát cắt có thể liệt kê đầy đủ vì chỉ có hai đỉnh trung gian:

| \(S\) | \(T\) | Các cạnh được cộng | Dung lượng |
|---|---|---|---:|
| \(\{s\}\) | \(\{a,b,t\}\) | \(s\to a,\ s\to b\) | 5 |
| \(\{s,a\}\) | \(\{b,t\}\) | \(s\to b,\ a\to b,\ a\to t\) | 6 |
| \(\{s,b\}\) | \(\{a,t\}\) | \(s\to a,\ b\to t\) | 6 |
| \(\{s,a,b\}\) | \(\{t\}\) | \(a\to t,\ b\to t\) | 5 |

Với \(S=\{s,b\}\), cạnh \(a\to b\) đi từ \(T\) về \(S\), nên không được cộng. Mạng này có hai lát cắt cực tiểu khác nhau, đều có dung lượng 5.

“Lát cắt cực tiểu” trong bài nghĩa là lát cắt có **dung lượng nhỏ nhất trong mọi lát cắt nguồn–đích**. Nó không có nghĩa là lát cắt ít cạnh nhất, trừ những trường hợp đặc biệt như mọi dung lượng đều bằng 1.

## 4. Mọi luồng đều bị chặn trên bởi mọi lát cắt

Đặt:

\[
f(S,T)=
\sum_{\substack{(u,v)\in E\\u\in S,\ v\in T}}f(u,v),
\]

và định nghĩa tương tự cho \(f(T,S)\). Ta có đẳng thức quan trọng:

\[
\boxed{|f|=f(S,T)-f(T,S).}
\]

### 4.1. Vì sao đẳng thức đúng?

Cộng lượng ròng đi ra của mọi đỉnh trong \(S\):

- Mỗi cạnh có cả hai đầu trong \(S\) được cộng một lần tại đầu xuất phát và trừ một lần tại đầu đến; hai số triệt tiêu.
- Mỗi cạnh từ \(S\) sang \(T\) còn lại với dấu cộng.
- Mỗi cạnh từ \(T\) về \(S\) còn lại với dấu trừ.
- Mọi đỉnh trong \(S\) ngoài \(s\) có lượng ròng bằng 0 do bảo toàn luồng. Đỉnh \(t\) không thuộc \(S\).

Do đó, tổng cuối cùng chính là \(|f|\), chứng minh đẳng thức.

### 4.2. Suy ra cận trên

Vì các giá trị luồng không âm và không vượt dung lượng:

\[
|f|=f(S,T)-f(T,S)
\le f(S,T)
\le c(S,T).
\]

Vậy:

\[
\boxed{\text{Giá trị mọi luồng khả thi}
\le \text{dung lượng mọi lát cắt nguồn–đích}.}
\]

Đây là phần dễ thấy hơn của định lý. Trong ví dụ, lát cắt \(S=\{s\}\) có dung lượng 5, nên không luồng nào vượt quá 5. Ta đã có luồng đạt 5, do đó luồng đó cực đại và lát cắt đó cực tiểu.

Không cần liệt kê tất cả các lát cắt để xác nhận kết quả. **Một luồng khả thi và một lát cắt có giá trị bằng nhau đã đủ làm chứng nhận tối ưu.**

## 5. Mạng dư: biểu diễn những thay đổi còn có thể thực hiện

Nếu chỉ tìm đường đi trong mạng gốc rồi tăng luồng cho tới khi không còn đường nào, ta có thể bị mắc kẹt bởi một lựa chọn trước đó. Mạng dư giải quyết vấn đề bằng cách mô hình hóa cả tăng luồng lẫn hoàn tác luồng.

Với mỗi cạnh gốc \(e:u\to v\), tạo các khả năng sau:

| Cung dư | Dung lượng dư | Ý nghĩa khi sử dụng |
|---|---:|---|
| Cung thuận \(u\to v\) | \(c(e)-f(e)\) | Tăng luồng trên cạnh gốc \(e\) |
| Cung ngược \(v\to u\) | \(f(e)\) | Giảm luồng đã gán trên cạnh gốc \(e\) |

Chỉ giữ các cung dư có dung lượng **dương** khi tìm đường.

Cung ngược không khẳng định mạng vật lý có thêm một kết nối ngược chiều. Nó là thao tác điều chỉnh một quyết định phân bổ trước đó.

Nếu mạng gốc có cả \(u\to v\) và \(v\to u\), phải phân biệt cung thuận của cạnh này với cung ngược của cạnh kia. Một cách triển khai an toàn là gắn mỗi cung dư với cạnh gốc và hướng cập nhật tương ứng, thay vì coi tên hai đầu mút là đủ để nhận diện thao tác.

### 5.1. Đường tăng luồng

Một **đường tăng luồng** là đường đi từ \(s\) đến \(t\) trong mạng dư. Có thể chọn đường không lặp đỉnh. Nếu các dung lượng dư trên đường là \(r_1,\ldots,r_k\), đặt:

\[
\Delta=\min\{r_1,\ldots,r_k\}>0.
\]

Đây là lượng có thể tăng theo toàn bộ đường:

- Đi qua cung thuận: cộng \(\Delta\) vào luồng của cạnh gốc.
- Đi qua cung ngược: trừ \(\Delta\) khỏi luồng của cạnh gốc.

Cách chọn \(\Delta\) bảo đảm không vượt dung lượng và không tạo luồng âm. Tại các đỉnh trung gian, thay đổi lượng vào và lượng ra cân bằng nhau. Giá trị luồng tăng đúng \(\Delta\).

### 5.2. Một lần hoàn tác cần thiết trong ví dụ

Bắt đầu với luồng bằng 0, giả sử ta chọn các đường sau:

| Bước | Đường tăng trong mạng dư | \(\Delta\) | Luồng trên \((s\to a,s\to b,a\to b,a\to t,b\to t)\) | Giá trị |
|---|---|---:|---|---:|
| 0 | Chưa tăng | — | \((0,0,0,0,0)\) | 0 |
| 1 | \(s\to a\to b\to t\) | 2 | \((2,0,2,0,2)\) | 2 |
| 2 | \(s\to a\to t\) | 1 | \((3,0,2,1,2)\) | 3 |
| 3 | \(s\to b\to t\) | 1 | \((3,1,2,1,3)\) | 4 |
| 4 | \(s\to b\to a\to t\) | 1 | \((3,2,1,2,3)\) | 5 |

Sau bước 3, không còn đường tăng nếu chỉ nhìn các cạnh gốc theo chiều thuận:

- \(s\to a\) đã đầy.
- \(b\to t\) đã đầy.

Tuy vậy, mạng dư vẫn có đường \(s\to b\to a\to t\). Cung \(b\to a\) là cung ngược của cạnh gốc \(a\to b\). Bước cuối giảm \(f(a,b)\) từ 2 xuống 1, đồng thời tăng \(f(s,b)\) và \(f(a,t)\) mỗi cạnh một đơn vị.

Ta đang phân phối lại luồng: bớt một đơn vị trước đây đi vòng từ a qua b, để tận dụng khả năng còn lại của \(a\to t\) và \(s\to b\). Đây là lý do mạng dư là thành phần bắt buộc trong thuật toán tăng luồng tổng quát.

## 6. Phát biểu và chứng minh định lý

**Định lý luồng cực đại–lát cắt cực tiểu:** Trong một mạng hữu hạn có dung lượng không âm hữu hạn,

\[
\boxed{
\max_{f\text{ khả thi}}|f|
=
\min_{\substack{S\subseteq V\\s\in S,\ t\notin S}}
 c(S,V\setminus S).
}
\]

Ta chứng minh thông qua ba điều kiện tương đương đối với một luồng khả thi \(f\):

1. \(f\) là luồng cực đại.
2. Không có đường từ \(s\) đến \(t\) trong mạng dư của \(f\).
3. Có một lát cắt \((S,T)\) sao cho \(|f|=c(S,T)\).

### 6.1. Luồng cực đại không có đường tăng

Nếu còn đường tăng luồng, chọn \(\Delta>0\) theo dung lượng dư nhỏ nhất rồi cập nhật. Ta thu được luồng khả thi có giá trị \(|f|+\Delta\), lớn hơn \(|f|\).

Điều đó mâu thuẫn với tính cực đại. Vậy điều kiện 1 kéo theo điều kiện 2.

### 6.2. Không còn đường tăng thì tìm được lát cắt bằng giá trị luồng

Giả sử không còn đường từ \(s\) tới \(t\) trong mạng dư. Đặt:

\[
S=\{v\in V:\text{ có thể tới }v\text{ từ }s
\text{ bằng các cung dư dương}\},
\qquad T=V\setminus S.
\]

Ta có \(s\in S\) và \(t\notin S\), nên đây là một lát cắt nguồn–đích.

Xét các cạnh gốc băng qua lát cắt:

- Với cạnh \(u\to v\) từ \(S\) sang \(T\), phải có \(f(u,v)=c(u,v)\). Nếu chưa đầy, cung dư thuận có dung lượng dương sẽ cho phép đi từ \(u\) đến \(v\), khiến \(v\in S\), mâu thuẫn.
- Với cạnh \(u\to v\) từ \(T\) về \(S\), phải có \(f(u,v)=0\). Nếu luồng dương, cung dư ngược \(v\to u\) sẽ cho phép đi từ \(S\) tới \(u\), cũng mâu thuẫn.

Do đó:

\[
f(S,T)=c(S,T),\qquad f(T,S)=0.
\]

Thay vào đẳng thức qua lát cắt:

\[
|f|=f(S,T)-f(T,S)=c(S,T).
\]

Vậy điều kiện 2 kéo theo điều kiện 3. Chú ý phải chứng minh **cả cạnh thuận đầy lẫn cạnh ngược không mang luồng**; chỉ chứng minh vế đầu chưa đủ cho đẳng thức cuối.

### 6.3. Có lát cắt bằng giá trị luồng thì cả hai đều tối ưu

Nếu \(|f|=c(S,T)\), mọi luồng khả thi \(g\) đều thỏa:

\[
|g|\le c(S,T)=|f|.
\]

Vì thế \(f\) cực đại. Đồng thời, với mọi lát cắt \((S',T')\):

\[
c(S',T')\ge |f|=c(S,T),
\]

nên \((S,T)\) cực tiểu. Điều kiện 3 kéo theo điều kiện 1.

Ba điều kiện đã được nối thành một vòng suy luận. Với dung lượng thực, luồng cực đại vẫn tồn tại: tập luồng khả thi khác rỗng vì chứa luồng 0, được xác định bởi các đẳng thức và bất đẳng thức đóng, đồng thời bị chặn bởi các dung lượng hữu hạn. Hàm giá trị luồng liên tục nên đạt giá trị lớn nhất trên tập này. Kết hợp với ba điều kiện trên, ta thu được đẳng thức của định lý mà không cần giả sử dung lượng nguyên.

## 7. Thuật toán tăng luồng và điều kiện dừng

Chứng minh gợi ý phương pháp Ford–Fulkerson:

```text
khởi tạo f(e) = 0 với mọi cạnh gốc e

trong khi tồn tại đường P từ s đến t trong mạng dư:
    Delta = dung lượng dư nhỏ nhất trên P

    với mỗi cung dư trên P:
        nếu cung thuận của cạnh gốc e:
            f(e) += Delta
        nếu cung ngược của cạnh gốc e:
            f(e) -= Delta

S = các đỉnh đạt được từ s trong mạng dư cuối cùng
trả về f và lát cắt (S, V \ S)
```

Điểm dừng đúng là **không còn đường từ nguồn tới đích trong mạng dư**, không phải không còn đường thuận trong mạng gốc, cũng không phải một đường đang xét đã bị đầy.

### 7.1. Dung lượng nguyên và tính nguyên của luồng

Nếu mọi dung lượng là số nguyên và bắt đầu từ luồng 0:

- Mọi dung lượng dư đều nguyên.
- Mỗi \(\Delta\) là số nguyên dương, nên ít nhất bằng 1.
- Luồng tiếp tục có giá trị nguyên trên mọi cạnh.

Gọi \(F\) là giá trị luồng cực đại. Số lần tăng không vượt quá \(F\). Mỗi lần tìm đường bằng DFS hoặc BFS trong danh sách kề mất \(O(|V|+|E|)\), vì mạng dư có nhiều nhất hai cung ứng với mỗi cạnh gốc. Tính cả lần tìm đường thất bại cuối cùng và khởi tạo, cận thời gian là:

\[
O\big((|V|+|E|)(F+1)\big).
\]

Cận này phụ thuộc vào giá trị dung lượng, không chỉ số bit dùng để ghi chúng, nên phương pháp chọn đường tùy ý là một thuật toán giả đa thức trong trường hợp nguyên.

Lập luận cũng chứng minh **tính nguyên của luồng cực đại**: nếu dung lượng nguyên thì tồn tại một luồng cực đại có luồng nguyên trên từng cạnh. Điều này không có nghĩa mọi luồng cực đại đều phải nguyên.

### 7.2. Chọn đường bằng BFS: Edmonds–Karp

Edmonds–Karp luôn chọn đường tăng có số cung ít nhất bằng BFS trong mạng dư. Thuật toán có cận thời gian chuẩn:

\[
O(|V||E|^2).
\]

Cận này không phụ thuộc vào độ lớn của giá trị luồng tối ưu trong mô hình đếm phép toán số học. BFS ở đây tìm đường có **ít cạnh nhất**, không tìm đường có tổng dung lượng nhỏ nhất hay đường có nút thắt lớn nhất.

Với dung lượng thực tùy ý, đặc biệt có số vô tỉ, cách chọn đường tùy ý của Ford–Fulkerson không bảo đảm kết thúc sau hữu hạn bước. Định lý luồng cực đại–lát cắt cực tiểu vẫn đúng; cần phân biệt tính đúng của định lý với bảo đảm kết thúc của một quy tắc chọn đường cụ thể.

## 8. Trích xuất lát cắt sau khi đã có luồng cực đại

Trong ví dụ, luồng cuối cùng là:

\[
(3,2,1,2,3)
\]

theo thứ tự cạnh \((s\to a,s\to b,a\to b,a\to t,b\to t)\). Cả hai cạnh xuất phát từ \(s\) đều đầy. Không có cung dư dương nào rời khỏi \(s\), nên tập đạt được là:

\[
S=\{s\},\qquad T=\{a,b,t\}.
\]

Lát cắt thu được có dung lượng \(3+2=5\), bằng giá trị luồng. Như vậy, đầu ra có hai phần hỗ trợ kiểm tra độc lập:

1. Danh sách luồng trên từng cạnh, để kiểm tra dung lượng và bảo toàn.
2. Phân hoạch lát cắt, để tính một cận trên bằng tổng dung lượng cạnh từ \(S\) sang \(T\).

Mạng còn có lát cắt cực tiểu \(S=\{s,a,b\}\). Thuật toán không cần liệt kê tất cả các lát cắt cực tiểu; tập đạt được trong mạng dư cuối cùng cho một lát cắt đủ làm chứng nhận.

Có thể kiểm tra một chứng nhận như vậy bằng một lượt qua các cạnh, cùng một lượt qua các đỉnh: cộng lượng vào, lượng ra, kiểm tra các ràng buộc rồi so sánh \(|f|\) với \(c(S,T)\). Với danh sách kề, thời gian kiểm tra là \(O(|V|+|E|)\).

## 9. Ý nghĩa mô hình hóa và ứng dụng

### 9.1. Điểm nghẽn là một ranh giới của mạng

Một cạnh có dung lượng nhỏ không nhất thiết là điểm nghẽn toàn cục: luồng có thể đi qua một nhánh khác. Lát cắt xem xét đồng thời mọi cạnh mà luồng phải vượt qua khi rời một phía của mạng.

Tăng dung lượng một cạnh cũng không bảo đảm giá trị luồng cực đại tăng. Trong ví dụ, chỉ tăng dung lượng \(s\to a\) từ 3 lên 4 vẫn không làm vượt được 5, vì lát cắt vào đích \(\{a\to t,b\to t\}\) vẫn có tổng dung lượng 5.

Điểm này giúp tránh suy luận “nâng cấp một liên kết thì tổng năng lực chắc chắn tăng”. Định lý cho biết phải xét các lát cắt còn giới hạn mạng sau thay đổi.

### 9.2. Ghép cặp hai phía

Cho đồ thị hai phía với tập trái \(L\) và tập phải \(R\), chẳng hạn ứng viên và công việc phù hợp. Xây dựng mạng:

- Từ nguồn đến mỗi đỉnh của \(L\), dung lượng 1.
- Từ \(u\in L\) đến \(v\in R\) nếu có thể ghép chúng, dung lượng 1.
- Từ mỗi đỉnh của \(R\) đến đích, dung lượng 1.

Nhờ tính nguyên, có thể chọn một luồng cực đại nguyên. Các cạnh giữa \(L\) và \(R\) mang luồng 1 tạo thành một ghép cặp: mỗi đỉnh được dùng nhiều nhất một lần do cạnh nối với nguồn hoặc đích có dung lượng 1. Mỗi đơn vị giá trị luồng tương ứng một cặp được chọn.

Mô hình này chuyển một bài toán chọn tổ hợp thành một bài toán luồng, rồi dùng lát cắt để chứng minh không thể chọn thêm cặp nào.

### 9.3. Phạm vi của mô hình cơ bản

Bài toán ở đây có một nguồn, một đích và ràng buộc dung lượng trên cạnh. Nếu cần xét chi phí, nhiều loại hàng khác nhau hoặc giới hạn riêng trên đỉnh, phải mô hình hóa thêm. Chẳng hạn, giới hạn trên đỉnh có thể được biểu diễn bằng cách tách đỉnh thành đầu vào và đầu ra, nối hai phần bằng một cạnh có dung lượng tương ứng.

Dung lượng trên cạnh nên được hiểu là khả năng truyền trong cùng một đơn vị thời gian hoặc lượng hàng của cùng một đợt. Không trộn các đơn vị khác nhau trong phép cộng dung lượng lát cắt.

## 10. Các nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần phân biệt |
|---|---|
| Cộng luồng trên mọi cạnh để lấy giá trị luồng | Một đơn vị có thể đi qua nhiều cạnh; giá trị là lượng ròng qua nguồn hoặc đích |
| Dung lượng lát cắt cộng cả hai chiều | Chỉ cộng cạnh gốc từ phía nguồn \(S\) sang phía đích \(T\) |
| Không còn đường thuận nghĩa là đã tối ưu | Phải kiểm tra đường trong mạng dư, bao gồm cung ngược |
| Cung ngược là một cạnh vật lý mới | Nó biểu diễn việc giảm luồng trên một cạnh gốc |
| Có một cạnh đầy nghĩa là đã tìm được lát cắt cực tiểu | Cần một phân hoạch nguồn–đích và chứng minh giá trị bằng luồng |
| Lát cắt cực tiểu luôn ít cạnh nhất | Đại lượng tối thiểu là tổng dung lượng, không phải số cạnh |
| Dung lượng nguyên làm mọi luồng tối ưu đều nguyên | Chỉ bảo đảm tồn tại một luồng tối ưu nguyên |
| Luồng cực đại hoặc lát cắt cực tiểu luôn duy nhất | Có thể có nhiều nghiệm tối ưu |
| Có thể dùng nguyên công thức cho đồ thị vô hướng | Cần xác định mô hình dung lượng hai chiều trước khi chuyển thành mạng có hướng |

Luồng còn có thể chứa một phần tuần hoàn chạy quanh chu trình mà không tăng lượng ròng từ nguồn đến đích. Vì vậy, việc thấy luồng dương trên nhiều cạnh không tự nó chứng minh giá trị lớn hơn.

## 11. Bài tập tự kiểm tra

### Bài 1: Một đường duy nhất

Mạng chỉ có \(s\to x\) dung lượng 7 và \(x\to t\) dung lượng 4. Tìm luồng cực đại và một lát cắt cực tiểu.

**Lời giải:** Bảo toàn tại x buộc hai cạnh mang cùng lượng. Giá trị tối đa là 4. Chọn \(S=\{s,x\}\), \(T=\{t\}\), dung lượng lát cắt bằng 4. Cạnh \(s\to x\) không đầy nhưng luồng vẫn cực đại.

### Bài 2: Tính dung lượng theo đúng chiều

Với \(S=\{s,p\}\), \(T=\{q,t\}\), có các cạnh băng qua hai phía: \(s\to q\) dung lượng 2, \(p\to t\) dung lượng 5 và \(q\to p\) dung lượng 9. Dung lượng lát cắt là bao nhiêu?

**Lời giải:** \(c(S,T)=2+5=7\). Cạnh \(q\to p\) đi từ \(T\) về \(S\), nên không được cộng.

### Bài 3: Chứng nhận tối ưu

Một luồng khả thi có giá trị 12. Một lát cắt có dung lượng 12. Có cần chạy tiếp thuật toán tăng luồng để xác nhận cực đại không?

**Lời giải:** Không. Mọi luồng đều không vượt quá dung lượng lát cắt 12, trong khi đã có luồng đạt 12. Cả luồng và lát cắt đều tối ưu.

### Bài 4: Vì sao cần kiểm tra luồng quay về?

Giả sử trên một lát cắt, mọi cạnh từ \(S\) sang \(T\) đều đầy, tổng dung lượng của chúng là 10. Tổng luồng từ \(T\) về \(S\) là 3. Giá trị luồng là bao nhiêu, và dữ kiện này đã chứng minh lát cắt cực tiểu chưa?

**Lời giải:** \(|f|=10-3=7\). Chưa có chứng nhận bằng nhau giữa giá trị luồng và dung lượng lát cắt, nên các dữ kiện trên chưa chứng minh lát cắt cực tiểu hay luồng cực đại.

### Bài 5: Nâng cấp mạng ví dụ

Nếu chỉ tăng dung lượng \(a\to b\) từ 2 lên 100, giá trị luồng cực đại có tăng không?

**Lời giải:** Không. Lát cắt \(S=\{s\}\) vẫn có dung lượng 5; luồng giá trị 5 cũ vẫn khả thi. Cận trên và cận dưới cùng bằng 5.

### Bài 6: Nguồn không tới được đích

Nếu mạng gốc không có đường từ \(s\) tới \(t\) qua các cạnh có dung lượng dương, giá trị luồng cực đại là bao nhiêu?

**Lời giải:** Bằng 0. Luồng 0 khả thi. Lấy S là các đỉnh đạt được từ s qua cạnh có dung lượng dương; không có cạnh dung lượng dương từ S ra ngoài, nên lát cắt tương ứng có dung lượng 0. Định lý xác nhận giá trị tối ưu bằng 0.

## 12. Các điểm cần ghi nhớ

Mọi luồng khả thi cho một cận dưới của khả năng truyền tối đa, còn mọi lát cắt nguồn–đích cho một cận trên. Đẳng thức \(|f|=f(S,T)-f(T,S)\) là cầu nối giữa hai phía.

Mạng dư mô tả cả khả năng tăng trên cạnh chưa đầy và khả năng giảm một phân bổ trước đó. Khi không còn đường tăng, tập đỉnh đạt được từ nguồn trong mạng dư tạo thành một lát cắt có dung lượng đúng bằng giá trị luồng.

Định lý luồng cực đại–lát cắt cực tiểu vì vậy vừa mô tả năng lực của mạng, vừa cung cấp chứng nhận tối ưu có thể kiểm tra trực tiếp. Đây là một ví dụ tiêu biểu về việc dùng mô hình đồ thị, bất biến bảo toàn và lập luận cận trên–cận dưới để chứng minh tính đúng đắn của thuật toán.