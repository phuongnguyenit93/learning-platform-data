# Cây, rừng và các đặc trưng tương đương

Trong lý thuyết đồ thị, **cây** là một cấu trúc đơn giản nhưng có nhiều cách mô tả tương đương: một đồ thị liên thông không có chu trình; một đồ thị mà giữa hai đỉnh bất kỳ có đúng một đường đi đơn; hoặc một đồ thị liên thông có đúng một cạnh ít hơn số đỉnh. Những cách nhìn này cho phép chứng minh một đồ thị là cây bằng nhiều loại thông tin khác nhau.

Một **rừng** là đồ thị không có chu trình; mỗi thành phần liên thông của rừng là một cây. Cây mô tả quan hệ kết nối có cấu trúc phân nhánh mà không có vòng khép kín, còn rừng cho phép có nhiều thành phần tách rời.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, cây và rừng giúp mô hình hóa cấu trúc phân cấp, mạng kết nối, cây khung và các thuật toán trên đồ thị. Các đặc trưng tương đương là công cụ để lập luận về tính liên thông, phát hiện chu trình, đếm cạnh và chứng minh tính đúng đắn của thuật toán.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa đồ thị cây và rừng trong mô hình đồ thị vô hướng hữu hạn, đơn.
- Phân biệt cây, rừng, đồ thị liên thông và đồ thị có chu trình.
- Giải thích vì sao giữa hai đỉnh bất kỳ của cây có đúng một đường đi đơn.
- Sử dụng các đặc trưng tương đương để chứng minh một đồ thị là cây.
- Chứng minh cây có n đỉnh thì có đúng n−1 cạnh.
- Suy ra rừng có n đỉnh và c thành phần liên thông thì có n−c cạnh.
- Nhận biết tính liên thông tối tiểu và tính vô chu trình tối đại.
- Phân biệt cây khung với một cây bất kỳ và với rừng khung.
- Áp dụng các tính chất của cây vào duyệt đồ thị, cấu trúc dữ liệu và mô hình mạng.

## 1. Mô hình đồ thị

Ta xét đồ thị vô hướng hữu hạn và đơn:

\[
G=(V,E)
\]

trong đó:

- V là tập hữu hạn các đỉnh.
- E là tập các cạnh, mỗi cạnh nối hai đỉnh phân biệt.
- Cạnh không có hướng, nên cạnh nối u với v cũng là cạnh nối v với u.
- Không có khuyên (cạnh nối một đỉnh với chính nó) và không có nhiều cạnh song song cùng nối một cặp đỉnh.

Gọi:

\[
n=|V|,\qquad m=|E|
\]

lần lượt là số đỉnh và số cạnh.

### 1.1. Đường đi và đường đi đơn

Một đường đi từ u đến v là một dãy đỉnh liên tiếp sao cho mỗi cặp đỉnh đứng cạnh nhau trong dãy được nối bởi một cạnh.

Đường đi được gọi là **đường đi đơn** nếu không lặp lại đỉnh. Độ dài của đường đi là số cạnh được đi qua.

Ví dụ:

\[
v_1-v_2-v_3-v_4
\]

là một đường đi đơn có độ dài 3 nếu các cạnh tương ứng tồn tại.

Hai đỉnh được gọi là liên thông nếu tồn tại một đường đi nối chúng. Đồ thị liên thông nếu mọi cặp đỉnh phân biệt đều liên thông.

### 1.2. Chu trình

Một **chu trình** là một đường đi khép kín bắt đầu và kết thúc ở cùng một đỉnh, đồng thời các đỉnh khác nhau trên chu trình không bị lặp. Trong đồ thị đơn vô hướng, chu trình có ít nhất 3 cạnh.

Ví dụ:

\[
u-v-w-u
\]

là một chu trình nếu cả ba cạnh \(uv\), \(vw\), \(wu\) đều có trong đồ thị.

Đồ thị **không có chu trình** còn được gọi là đồ thị vô chu trình (acyclic).

### 1.3. Thành phần liên thông

Một thành phần liên thông là một tập đỉnh lớn nhất mà mọi cặp đỉnh trong tập đều nối được với nhau bằng đường đi. Các thành phần liên thông phân hoạch tập đỉnh của đồ thị.

Một đỉnh cô lập tạo thành một thành phần liên thông riêng có đúng một đỉnh và không có cạnh.

## 2. Định nghĩa cây và rừng

### 2.1. Cây

Một đồ thị vô hướng, đơn, hữu hạn và **liên thông, không có chu trình** được gọi là một **cây**.

Ký hiệu thường dùng là T. Nếu T có n đỉnh thì:

\[
|E(T)|=n-1
\]

Tính chất số cạnh này là hệ quả quan trọng của định nghĩa và cũng là một cách nhận biết cây khi kết hợp với tính liên thông hoặc tính vô chu trình.

Theo quy ước thông dụng, cây có ít nhất một đỉnh. Đồ thị chỉ có một đỉnh và không có cạnh là một cây: nó liên thông theo nghĩa không có cặp đỉnh phân biệt nào cần nối, đồng thời không có chu trình.

### 2.2. Rừng

Một đồ thị vô hướng, đơn, hữu hạn và **không có chu trình** được gọi là một **rừng**.

Rừng có thể liên thông hoặc không liên thông. Mỗi thành phần liên thông của rừng là một cây. Nếu rừng có n đỉnh và c thành phần liên thông, số cạnh là:

\[
\boxed{m=n-c}
\]

Nếu c = 1 và n dương, rừng chỉ có một thành phần liên thông, nên chính là cây và có n−1 cạnh.

Nếu c lớn hơn 1, rừng gồm nhiều cây tách rời. Đỉnh cô lập được xem là một cây thành phần có một đỉnh.

### 2.3. Minh họa cây và rừng

Ví dụ cây có 7 đỉnh:

~~~mermaid
graph TD
    A((A)) --- B((B))
    A --- C((C))
    B --- D((D))
    B --- E((E))
    C --- F((F))
    C --- G((G))
~~~

Đồ thị này liên thông và không có chu trình; nó có 7 đỉnh và 6 cạnh.

Ví dụ rừng có ba thành phần:

~~~mermaid
graph TD
    A((A)) --- B((B))
    A --- C((C))
    D((D)) --- E((E))
    E --- F((F))
    G((G))
~~~

Rừng này có 7 đỉnh, 4 cạnh và 3 thành phần liên thông:

\[
m=n-c=7-3=4
\]

## 3. Các đặc trưng tương đương của cây

Với một đồ thị vô hướng, đơn và hữu hạn G có n đỉnh, n ít nhất bằng 1, các mệnh đề sau tương đương:

1. G liên thông và không có chu trình.
2. Giữa mọi cặp đỉnh phân biệt có đúng một đường đi đơn.
3. G liên thông và có đúng n−1 cạnh.
4. G không có chu trình và có đúng n−1 cạnh.
5. G liên thông tối tiểu: bỏ bất kỳ cạnh nào cũng làm đồ thị mất tính liên thông.
6. G vô chu trình tối đại trên tập đỉnh V: thêm bất kỳ cạnh nào chưa có giữa hai đỉnh phân biệt cũng tạo ra chu trình.

Mỗi mệnh đề nhấn mạnh một khía cạnh khác nhau của cây. Mệnh đề 1 là định nghĩa; mệnh đề 2 nói về tính duy nhất của đường đi; mệnh đề 3 và 4 kết hợp cấu trúc với số cạnh; mệnh đề 5 và 6 mô tả tính tối tiểu và tối đại.

## 4. Chứng minh các đặc trưng tương đương

### 4.1. Cây có đúng một đường đi đơn giữa hai đỉnh

Giả sử G liên thông và không có chu trình.

Vì G liên thông, giữa hai đỉnh u và v bất kỳ có ít nhất một đường đi. Nếu một đường đi có lặp đỉnh, ta có thể bỏ đoạn khép kín giữa hai lần xuất hiện của đỉnh đó để rút gọn; lặp lại thao tác này sẽ thu được một đường đi đơn.

Ta chứng minh đường đi đơn là duy nhất. Giả sử có hai đường đi đơn khác nhau từ u đến v. Bắt đầu từ u, đi theo hai đường cho đến vị trí đầu tiên chúng tách nhau, rồi theo chúng đến điểm gặp lại đầu tiên tiếp theo. Hai đoạn đường khác nhau giữa hai điểm gặp này tạo thành một chu trình. Điều đó mâu thuẫn với giả thiết G không có chu trình.

Vậy giữa u và v có đúng một đường đi đơn.

### 4.2. Có đúng một đường đi đơn thì đồ thị là cây

Nếu giữa mọi cặp đỉnh có đúng một đường đi đơn, thì mỗi cặp đỉnh đều nối được, nên G liên thông.

Nếu G có chu trình, chọn hai đỉnh phân biệt trên chu trình. Đi theo chu trình theo hai hướng sẽ tạo hai đường đi đơn khác nhau giữa chúng. Điều này trái với tính duy nhất.

Do đó G không có chu trình. G vừa liên thông vừa không có chu trình, nên là cây.

### 4.3. Cây có n−1 cạnh

Ta chứng minh bằng quy nạp theo số đỉnh n.

**Cơ sở:** Với n = 1, cây chỉ có một đỉnh và không có cạnh:

\[
m=0=1-1
\]

**Bước quy nạp:** Giả sử mọi cây có n−1 đỉnh đều có n−2 cạnh. Xét cây T có n đỉnh.

Một cây hữu hạn có ít nhất hai đỉnh luôn có một đỉnh lá, tức đỉnh có bậc 1. Có thể thấy điều này bằng cách chọn một đường đi đơn dài nhất: đầu mút của đường đi không thể có láng giềng mới nằm ngoài đường đi, vì khi đó đường đi kéo dài được; cũng không thể nối lại một đỉnh cũ khác ngoài cạnh liền trước, vì sẽ tạo chu trình. Vì vậy đầu mút có đúng một láng giềng.

Xóa một đỉnh lá và cạnh duy nhất kề với nó. Đồ thị còn lại vẫn liên thông: mọi đường đi giữa các đỉnh còn lại không cần đi qua lá ở giữa đường, vì lá chỉ có một cạnh. Đồ thị còn lại cũng không có chu trình vì T vốn không có chu trình. Do đó phần còn lại là cây có n−1 đỉnh.

Theo giả thiết quy nạp, phần còn lại có n−2 cạnh. Khôi phục đỉnh lá và cạnh đã xóa, ta được:

\[
m=(n-2)+1=n-1
\]

Vậy mọi cây có n đỉnh đều có đúng n−1 cạnh.

### 4.4. Đồ thị liên thông có n−1 cạnh thì là cây

Trước hết, mọi đồ thị liên thông có n đỉnh đều có ít nhất n−1 cạnh. Ta có thể bắt đầu từ một đỉnh bất kỳ và lần lượt đi đến các đỉnh chưa thăm. Mỗi khi phát hiện một đỉnh mới, giữ lại một cạnh nối nó với đỉnh đã thăm. Để phát hiện đủ n đỉnh, cần đúng n−1 cạnh được chọn. Các cạnh được chọn tạo thành một cây bao trùm, nên đồ thị ban đầu có ít nhất n−1 cạnh.

Bây giờ giả sử G liên thông và có đúng n−1 cạnh. Nếu G chứa chu trình, xóa một cạnh trên chu trình. Hai đầu cạnh bị xóa vẫn nối được với nhau qua phần còn lại của chu trình, nên đồ thị vẫn liên thông. Đồ thị mới có n−2 cạnh, trái với kết quả mọi đồ thị liên thông n đỉnh phải có ít nhất n−1 cạnh.

Vậy G không có chu trình. G liên thông và không có chu trình, nên là cây.

### 4.5. Đồ thị vô chu trình có n−1 cạnh thì là cây

Giả sử G không có chu trình. Khi đó mỗi thành phần liên thông của G là một cây. Gọi các thành phần có số đỉnh lần lượt là \(n_1,\ldots,n_c\). Theo tính chất cây, thành phần thứ i có \(n_i-1\) cạnh.

Tổng số đỉnh và cạnh là:

\[
n=n_1+\cdots+n_c
\]

\[
m=(n_1-1)+\cdots+(n_c-1)=n-c
\]

Nếu \(m=n-1\), ta có:

\[
n-c=n-1\quad\Longrightarrow\quad c=1
\]

Vì chỉ có một thành phần liên thông, G liên thông. Kết hợp với giả thiết vô chu trình, G là cây.

### 4.6. Cây là đồ thị liên thông tối tiểu

Giả sử T là cây và e = uv là một cạnh của T. Vì giữa u và v có đúng một đường đi đơn, cạnh e chính là đường đi duy nhất giữa hai đầu mút. Nếu xóa e mà hai đầu vẫn nối được, ta sẽ có một đường đi khác từ u đến v trong T, mâu thuẫn với tính duy nhất.

Vì vậy, xóa bất kỳ cạnh nào của T đều làm đồ thị mất tính liên thông.

Ngược lại, giả sử G liên thông và việc xóa bất kỳ cạnh nào cũng làm G mất liên thông. Nếu G có chu trình, xóa một cạnh trên chu trình vẫn còn đường đi vòng qua các cạnh còn lại, nên G vẫn liên thông. Mâu thuẫn.

Do đó G không có chu trình và là cây.

### 4.7. Cây là đồ thị vô chu trình tối đại

Ta xét tính tối đại trên cùng một tập đỉnh V: không thể thêm cạnh mới giữa hai đỉnh phân biệt mà vẫn giữ đồ thị vô chu trình.

Giả sử T là cây. Với hai đỉnh u, v chưa được nối trực tiếp bởi cạnh, T có đúng một đường đi đơn từ u đến v. Thêm cạnh uv sẽ tạo một chu trình gồm cạnh mới và đường đi đã tồn tại. Vì vậy không thể thêm cạnh nào mà vẫn vô chu trình.

Ngược lại, giả sử G vô chu trình nhưng không liên thông. Chọn hai đỉnh thuộc hai thành phần liên thông khác nhau và thêm cạnh nối chúng. Cạnh mới nối hai thành phần, không thể tạo chu trình vì trước đó không có đường đi giữa hai đầu cạnh. Điều này cho thấy G chưa tối đại.

Vậy một đồ thị vô chu trình tối đại trên V phải liên thông; do đó nó là cây.

## 5. Bảng tóm tắt các đặc trưng tương đương

| Đặc trưng | Điều kiện phải kiểm tra | Ý nghĩa |
|---|---|---|
| Định nghĩa | Liên thông và vô chu trình | Mọi đỉnh nối được, không có vòng |
| Đường đi duy nhất | Mỗi cặp đỉnh có đúng một đường đi đơn | Không có lựa chọn đường đi thay thế |
| Số cạnh và liên thông | Liên thông, \(m=n-1\) | Kết nối đủ tất cả đỉnh với số cạnh tối thiểu |
| Số cạnh và vô chu trình | Vô chu trình, \(m=n-1\) | Không có cạnh thừa và chỉ có một thành phần |
| Liên thông tối tiểu | Xóa cạnh bất kỳ đều làm mất liên thông | Mọi cạnh đều cần thiết |
| Vô chu trình tối đại | Thêm cạnh còn thiếu nào cũng tạo chu trình | Không thể thêm cạnh mà vẫn vô chu trình |

Các điều kiện là tương đương khi áp dụng cho đồ thị vô hướng, đơn, hữu hạn có ít nhất một đỉnh. Khi chứng minh, chỉ cần xác minh một đặc trưng phù hợp với dữ kiện đề bài.

## 6. Công thức số cạnh của rừng

Một rừng có n đỉnh và c thành phần liên thông. Mỗi thành phần là một cây. Nếu thành phần thứ i có \(n_i\) đỉnh, nó có \(n_i-1\) cạnh.

Vì các thành phần không có cạnh nối với nhau:

\[
n=n_1+n_2+\cdots+n_c
\]

và:

\[
\begin{aligned}
m&=(n_1-1)+(n_2-1)+\cdots+(n_c-1)\\
&=(n_1+n_2+\cdots+n_c)-c\\
&=n-c
\end{aligned}
\]

Do đó:

\[
\boxed{m=n-c}
\]

### 6.1. Ví dụ tính số cạnh

Một rừng có 12 đỉnh và 4 thành phần liên thông. Số cạnh là:

\[
m=12-4=8
\]

Nếu nối các thành phần bằng cách thêm một cạnh giữa hai thành phần mỗi lần, sau 3 lần thêm cạnh ta có một cây trên cùng 12 đỉnh:

\[
m=8+3=11=12-1
\]

### 6.2. Suy ra số thành phần từ số đỉnh và cạnh

Với một đồ thị đã biết là rừng:

\[
\boxed{c=n-m}
\]

Ví dụ, một rừng có 20 đỉnh và 15 cạnh có:

\[
c=20-15=5
\]

thành phần liên thông.

### 6.3. Kiểm tra điều kiện rừng

Nếu biết một đồ thị có n đỉnh, m cạnh và c thành phần liên thông, đẳng thức:

\[
m=n-c
\]

là điều kiện cần và đủ để đồ thị vô hướng hữu hạn đó là rừng. Nếu đẳng thức đúng, mỗi thành phần liên thông có ít nhất số đỉnh trừ một cạnh. Tổng số cạnh đạt đúng n−c chỉ khi từng thành phần có đúng số cạnh tối thiểu đó; theo đặc trưng tương đương, mỗi thành phần là cây. Ngược lại, nếu đồ thị là rừng thì công thức đã được chứng minh ở trên.

Đặc biệt, với đồ thị có c thành phần:

- Nếu \(m<n-c\), dữ kiện không thể mô tả một đồ thị có n đỉnh và đúng c thành phần liên thông; ít nhất một số liệu đã bị đếm sai.
- Nếu \(m=n-c\), đồ thị là rừng.
- Nếu \(m>n-c\), đồ thị có ít nhất một chu trình.

Kết luận cuối dựa trên việc mỗi thành phần liên thông có ít nhất \(n_i-1\) cạnh; có thêm cạnh ngoài một cây bao trùm trong thành phần sẽ tạo chu trình.

## 7. Bậc đỉnh và lá trong cây

**Bậc** của một đỉnh là số cạnh kề với đỉnh đó. Đỉnh có bậc 1 được gọi là **lá**. Đỉnh có bậc lớn hơn 1 thường được gọi là đỉnh trong; đỉnh bậc 0 là đỉnh cô lập.

Trong cây có ít nhất hai đỉnh:

- Không có đỉnh cô lập, vì cây liên thông.
- Có ít nhất hai lá.
- Tổng bậc các đỉnh bằng hai lần số cạnh.

### 7.1. Tổng bậc trong cây

Với mọi đồ thị vô hướng:

\[
\sum_{v\in V}\deg(v)=2m
\]

Mỗi cạnh đóng góp 1 vào bậc của mỗi đầu mút, nên đóng góp tổng cộng 2.

Với cây có n đỉnh:

\[
\boxed{\sum_{v\in V}\deg(v)=2(n-1)}
\]

Đây là hệ quả kết hợp định lý bắt tay với công thức số cạnh của cây.

### 7.2. Cây có ít nhất hai lá

Xét một đường đi đơn dài nhất trong cây:

\[
v_0-v_1-\cdots-v_k
\]

Ta chứng minh \(v_0\) là lá. Nếu \(v_0\) có một láng giềng khác \(v_1\) nằm ngoài đường đi, ta có thể thêm láng giềng đó vào đầu đường đi và thu được đường đi dài hơn, trái với tính dài nhất.

Nếu \(v_0\) có láng giềng khác \(v_1\) đã nằm trên đường đi, cạnh nối đó cùng đoạn đường giữa hai đỉnh tạo thành chu trình, trái với tính vô chu trình.

Vì cây liên thông và \(v_0\) có ít nhất một láng giềng, nó chỉ có láng giềng \(v_1\), nên bậc của \(v_0\) bằng 1. Lập luận tương tự cho \(v_k\). Hai đầu mút khác nhau khi đường đi có ít nhất một cạnh, nên cây có ít nhất hai lá.

### 7.3. Ví dụ dùng tổng bậc

Một cây có 8 đỉnh có tổng bậc:

\[
2(8-1)=14
\]

Nếu biết 3 đỉnh có bậc lần lượt là 3, 2, 2 và các đỉnh còn lại có tổng bậc 7, tổng tất cả là:

\[
3+2+2+7=14
\]

Kết quả phù hợp với công thức. Tổng bậc là một phép kiểm tra nhất quán cho danh sách bậc của cây.

## 8. Cây khung và rừng khung

### 8.1. Cây khung

Một **cây khung** (spanning tree) của đồ thị liên thông G là một đồ thị con:

- Chứa tất cả đỉnh của G.
- Là cây.
- Chỉ sử dụng các cạnh vốn có trong G.

Nếu G có n đỉnh, mọi cây khung của G đều có n−1 cạnh. Các cây khung khác nhau có thể chọn những tập cạnh khác nhau nhưng cùng giữ tất cả đỉnh và tính liên thông.

Một đồ thị liên thông luôn có ít nhất một cây khung. Có thể tạo cây khung bằng cách duyệt BFS hoặc DFS và chỉ giữ cạnh lần đầu tiên phát hiện mỗi đỉnh mới.

### 8.2. Cây khung tối thiểu

Nếu mỗi cạnh có một trọng số, **cây khung tối thiểu** (minimum spanning tree, MST) là cây khung có tổng trọng số cạnh nhỏ nhất trong tất cả cây khung của đồ thị.

MST vẫn có đúng n−1 cạnh; mục tiêu tối ưu là tổng trọng số, không phải số cạnh. Các thuật toán Kruskal và Prim tìm MST trong đồ thị liên thông có trọng số.

Nếu một số cạnh có trọng số bằng nhau, có thể tồn tại nhiều cây khung tối thiểu cùng đạt tổng trọng số nhỏ nhất.

### 8.3. Rừng khung

Với đồ thị có thể không liên thông, một **rừng khung** (spanning forest) là rừng chứa tất cả đỉnh và có một cây khung cho mỗi thành phần liên thông của đồ thị ban đầu.

Nếu đồ thị ban đầu có n đỉnh và c thành phần liên thông, rừng khung có:

\[
n-c
\]

cạnh. Nó giữ nguyên các thành phần liên thông nhưng loại bỏ những cạnh thừa có thể tạo chu trình.

### 8.4. Tạo cây khung bằng cách loại cạnh trên chu trình

Nếu G liên thông và có chu trình, chọn một cạnh trên chu trình rồi xóa cạnh đó. Đồ thị vẫn liên thông vì hai đầu cạnh còn nối với nhau qua phần còn lại của chu trình.

Lặp lại cho đến khi không còn chu trình. Quá trình dừng vì đồ thị hữu hạn và mỗi lần xóa làm số cạnh giảm. Kết quả là đồ thị liên thông, vô chu trình, chứa tất cả đỉnh: một cây khung.

Điều này cũng giải thích vì sao mọi đồ thị liên thông có thể rút về một cây khung bằng cách loại bỏ cạnh thừa.

## 9. Cây có gốc và cây không gốc

Các đặc trưng tương đương ở những phần trước áp dụng cho cây vô hướng không gốc. Trong khoa học máy tính, ta thường chọn một đỉnh làm **gốc** để biểu diễn quan hệ phân cấp.

Khi một cây được chọn gốc:

- Gốc là đỉnh bắt đầu, không có cha.
- Mỗi đỉnh khác có đúng một cha: đỉnh đứng ngay trước nó trên đường đi duy nhất từ gốc.
- Các đỉnh kề phía xa gốc hơn được gọi là con.
- Tổ tiên của một đỉnh là các đỉnh nằm trên đường từ gốc đến nó.
- Hậu duệ là các đỉnh có đường đi từ gốc đi qua đỉnh đó.
- Lá trong cây có gốc thường là đỉnh không có con.

Việc chọn gốc không làm thay đổi tập đỉnh hoặc tập cạnh của cây vô hướng. Nó chỉ bổ sung hướng diễn giải từ gốc xuống các nhánh.

### 9.1. Ví dụ cây có gốc

~~~mermaid
graph TD
    R((R: gốc)) --> A((A))
    R --> B((B))
    A --> C((C))
    A --> D((D))
    B --> E((E))
~~~

Trong hình, R là gốc; A và B là con của R; C và D là con của A; E là con của B. Các đỉnh C, D, E là lá theo cách gọi trong cây có gốc.

### 9.2. Không nhầm cây có gốc với đồ thị có hướng bất kỳ

Khi biểu diễn cây có gốc bằng các cạnh hướng từ cha đến con, mỗi đỉnh khác gốc có đúng một cạnh đi vào từ cha. Tuy nhiên, các đặc trưng tương đương liên thông, vô chu trình và n−1 cạnh trong bài học này được phát biểu cho đồ thị vô hướng nền.

Đồ thị có hướng có những quy ước riêng về cây hướng ra, cây hướng vào và khả năng đi theo cung. Không nên áp dụng nguyên xi các mệnh đề của cây vô hướng cho mọi đồ thị có hướng.

## 10. Kiểm tra một đồ thị có phải cây hay không

Với đồ thị vô hướng, đơn và hữu hạn có ít nhất một đỉnh, ta có thể dùng đặc trưng:

\[
G\text{ là cây}
\iff
G\text{ liên thông và }m=n-1
\]

### 10.1. Thuật toán duyệt đồ thị

~~~text
isTree(G):
    n = number of vertices in G
    m = number of edges in G

    if n == 0:
        return false

    if m != n - 1:
        return false

    start = any vertex in G
    visited = DFS(G, start)

    return (number of visited vertices == n)
~~~

Nếu m khác n−1, đồ thị không thể là cây. Nếu m = n−1, chỉ cần kiểm tra liên thông. DFS hoặc BFS thăm được tất cả n đỉnh khi và chỉ khi đồ thị liên thông.

Với danh sách kề, DFS/BFS có thời gian \(O(n+m)\). Bước đếm cạnh có thể thực hiện khi đọc dữ liệu hoặc duyệt danh sách cạnh.

### 10.2. Kiểm tra chu trình bằng DFS

~~~text
hasCycle(u, parent):
    mark u as visited

    for each neighbor v of u:
        if v is not visited:
            if hasCycle(v, u):
                return true
        else if v != parent:
            return true

    return false
~~~

Trong đồ thị vô hướng đơn, nếu gặp một đỉnh đã thăm mà không phải cha của đỉnh hiện tại, ta đã phát hiện một cạnh nối lại phần đồ thị đã đi qua và có chu trình.

Để kiểm tra cây, cần đồng thời bảo đảm không có chu trình và chỉ có một thành phần liên thông. Nếu duyệt từ một đỉnh mà không gặp chu trình nhưng còn đỉnh chưa thăm, đồ thị là rừng có nhiều thành phần, không phải cây.

### 10.3. Kiểm tra bằng cấu trúc Disjoint Set Union

Disjoint Set Union (DSU), còn gọi là Union-Find, duy trì các tập thành phần rời nhau:

- Hàm find(u) trả về đại diện của thành phần chứa u.
- Hàm union(u, v) gộp hai thành phần nếu chúng khác nhau.

Khi xử lý một cạnh uv:

1. Nếu đại diện của u và v giống nhau, u và v đã nối với nhau bằng các cạnh trước đó. Thêm uv sẽ tạo chu trình.
2. Nếu hai đại diện khác nhau, gộp hai thành phần.

Sau khi xử lý tất cả cạnh:

- Không phát hiện cạnh tạo chu trình: đồ thị là rừng.
- Không có chu trình và chỉ còn một thành phần: đồ thị là cây.

Với DSU dùng nén đường đi và hợp nhất theo hạng hoặc kích thước, tổng chi phí cho n đỉnh và m cạnh là \(O((n+m)\alpha(n))\) theo phân tích khấu hao, trong đó \(\alpha\) là hàm nghịch đảo Ackermann và tăng rất chậm.

### 10.4. Mã giả kiểm tra cây bằng DSU

~~~text
isTreeDSU(n, edges):
    if n == 0:
        return false

    initialize DSU with n singleton sets

    for each edge (u, v) in edges:
        if find(u) == find(v):
            return false
        union(u, v)

    return number_of_components == 1
~~~

Mã giả giả định đầu vào là đồ thị vô hướng đơn và các đỉnh được đánh số hợp lệ. Nếu đồ thị có khuyên hoặc cạnh song song, cần chuẩn hóa hoặc xử lý chúng theo mô hình đồ thị đang sử dụng.

## 11. Ví dụ phân loại cây và rừng

### 11.1. Đồ thị liên thông có đúng n−1 cạnh

Xét đường đi:

\[
v_1-v_2-v_3-v_4-v_5
\]

Đồ thị có 5 đỉnh, 4 cạnh và liên thông. Vì:

\[
m=4=5-1=n-1
\]

nên đồ thị là cây. Giữa hai đỉnh bất kỳ chỉ có một đường đi đơn.

### 11.2. Có n−1 cạnh nhưng chưa chắc là cây

Xét đồ thị gồm một tam giác trên ba đỉnh A, B, C và một đỉnh cô lập D:

~~~mermaid
graph TD
    A((A)) --- B((B))
    B --- C((C))
    C --- A
    D((D))
~~~

Đồ thị có:

\[
n=4,\qquad m=3=n-1
\]

nhưng không liên thông và có chu trình. Vì vậy điều kiện “có n−1 cạnh” đứng riêng lẻ không đủ để kết luận là cây.

### 11.3. Rừng có nhiều thành phần

Giả sử một rừng có 9 đỉnh, gồm 3 thành phần:

- Thành phần thứ nhất có 4 đỉnh, nên có 3 cạnh.
- Thành phần thứ hai có 3 đỉnh, nên có 2 cạnh.
- Thành phần thứ ba có 2 đỉnh, nên có 1 cạnh.

Tổng số cạnh:

\[
m=3+2+1=6=9-3
\]

Đồ thị không liên thông nhưng không có chu trình, vì vậy nó là rừng chứ không phải cây.

### 11.4. Đồ thị liên thông có nhiều hơn n−1 cạnh

Một đồ thị liên thông có n đỉnh và ít nhất n cạnh chắc chắn chứa chu trình. Nếu nó không có chu trình thì là cây và chỉ có n−1 cạnh, mâu thuẫn.

Ví dụ, một đồ thị liên thông có 6 đỉnh và 6 cạnh không thể là cây; ít nhất một cạnh thuộc một chu trình.

## 12. Ứng dụng của cây và rừng

### 12.1. Mô hình hóa cấu trúc phân cấp

Cây có gốc dùng để biểu diễn:

- Cây thư mục và hệ thống tệp.
- Cây cú pháp trong trình biên dịch.
- Cấu trúc phân cấp tổ chức.
- Cây quyết định.
- Cây biểu thức số học.

Mỗi nút thường đại diện cho một thực thể; cạnh cha–con biểu diễn quan hệ phân cấp. Không có chu trình giúp quan hệ phân cấp không quay trở lại một tổ tiên theo đường con.

### 12.2. Mạng kết nối tối thiểu

Trong một mạng cần kết nối tất cả n địa điểm, cây khung sử dụng đúng n−1 liên kết. Nếu chỉ cần bảo đảm có đường đi giữa mọi cặp địa điểm và không cần đường dự phòng, một cây khung là cấu trúc liên kết tối thiểu về số cạnh.

Nếu mỗi liên kết có một trọng số, **cây khung tối thiểu** (minimum spanning tree, MST) là cây khung có tổng trọng số cạnh nhỏ nhất trong tất cả cây khung của đồ thị.

MST vẫn có đúng n−1 cạnh; mục tiêu tối ưu là tổng trọng số, không phải số cạnh. Các thuật toán Kruskal và Prim tìm MST trong đồ thị liên thông có trọng số. Nếu một số cạnh có trọng số bằng nhau, có thể tồn tại nhiều cây khung tối thiểu cùng đạt tổng trọng số nhỏ nhất.

### 12.3. Rừng khung

Với đồ thị có thể không liên thông, một **rừng khung** (spanning forest) là rừng chứa tất cả đỉnh và có một cây khung cho mỗi thành phần liên thông của đồ thị ban đầu.

Nếu đồ thị ban đầu có n đỉnh và c thành phần liên thông, rừng khung có:

\[
n-c
\]

cạnh. Nó giữ nguyên các thành phần liên thông nhưng loại bỏ những cạnh thừa có thể tạo chu trình.

### 12.4. Tạo cây khung bằng cách loại cạnh trên chu trình

Nếu G liên thông và có chu trình, chọn một cạnh trên chu trình rồi xóa cạnh đó. Đồ thị vẫn liên thông vì hai đầu cạnh còn nối với nhau qua phần còn lại của chu trình.

Lặp lại cho đến khi không còn chu trình. Quá trình dừng vì đồ thị hữu hạn và mỗi lần xóa làm số cạnh giảm. Kết quả là đồ thị liên thông, vô chu trình, chứa tất cả đỉnh: một cây khung.

Điều này cũng giải thích vì sao mọi đồ thị liên thông có thể rút về một cây khung bằng cách loại bỏ cạnh thừa.

### 12.5. Duyệt đồ thị và tìm đường

Trong cây, giữa hai đỉnh có đúng một đường đi đơn. Vì vậy, nếu biết cây và hai đầu mút, không cần lựa chọn giữa nhiều đường đi khác nhau.

DFS và BFS có thể tìm đường duy nhất đó. Trong cây có gốc, đường từ gốc đến một nút cũng xác định duy nhất chuỗi tổ tiên của nút.

### 12.6. Cấu trúc dữ liệu

Cây tìm kiếm nhị phân, heap, trie và cây cú pháp đều dựa trên các quan hệ cha–con hoặc nhánh con. Các cấu trúc này có thể có quy tắc bổ sung về thứ tự, cân bằng hoặc số con tối đa; chúng vẫn được xây dựng trên ý tưởng không có chu trình của cây.

Không phải mọi cây đều là cây nhị phân. Cây tổng quát cho phép một nút có số con bất kỳ; cây nhị phân giới hạn mỗi nút có tối đa hai con.

## 13. Những lỗi thường gặp

**Cho rằng đồ thị có n−1 cạnh luôn là cây.** Cần thêm điều kiện liên thông hoặc vô chu trình. Tam giác cộng một đỉnh cô lập có 4 đỉnh, 3 cạnh nhưng không phải cây.

**Nhầm rừng với cây.** Rừng chỉ yêu cầu không có chu trình; nó có thể có nhiều thành phần liên thông. Cây còn phải liên thông.

**Quên đếm đỉnh cô lập.** Một đỉnh cô lập là một thành phần liên thông và cũng là một cây một đỉnh trong rừng. Nó đóng góp 1 vào n và 0 vào m.

**Cho rằng giữa hai đỉnh của đồ thị liên thông luôn chỉ có một đường đi.** Đồ thị liên thông có thể có nhiều đường đi đơn giữa cùng hai đỉnh. Tính duy nhất chỉ được bảo đảm trong cây.

**Nhầm đường đi với đường đi đơn.** Một đường đi có thể lặp đỉnh; đường đi đơn thì không. Đặc trưng tương đương của cây nói về đúng một đường đi đơn.

**Dùng tính tối tiểu mà không nói rõ phép thử.** “Liên thông tối tiểu” nghĩa là đồ thị đang liên thông và xóa bất kỳ cạnh nào cũng làm nó mất liên thông.

**Dùng tính tối đại mà không cố định tập đỉnh.** “Vô chu trình tối đại” được xét trên cùng tập đỉnh V: không thể thêm cạnh mới giữa hai đỉnh đang có mà vẫn vô chu trình.

**Áp dụng công thức n−c cho đồ thị bất kỳ.** Công thức \(m=n-c\) đúng khi đồ thị là rừng. Với đồ thị có chu trình, số cạnh lớn hơn n−c.

**Áp dụng đặc trưng vô hướng cho đồ thị có hướng.** Cây có hướng có nhiều quy ước về gốc và hướng cạnh. Cần xác định mô hình trước khi dùng định lý.

**Quên điều kiện hữu hạn.** Các chứng minh về số cạnh n−1 và quy nạp theo số đỉnh trong bài học này giả định đồ thị hữu hạn.

**Nhầm cây khung với cây con bất kỳ.** Cây khung phải chứa tất cả đỉnh của đồ thị ban đầu và chỉ chọn một số cạnh của đồ thị đó.

**Nhầm cây khung tối thiểu với cây có ít cạnh nhất trong mọi đồ thị.** Mọi cây khung của cùng đồ thị liên thông đều có n−1 cạnh; MST tối thiểu hóa tổng trọng số cạnh.

## 14. Quy trình chứng minh một đồ thị là cây

Khi giải bài toán, hãy chọn đặc trưng phù hợp nhất với dữ kiện:

1. **Xác định mô hình.** Kiểm tra đồ thị là vô hướng, đơn, hữu hạn và có ít nhất một đỉnh.
2. **Đếm n và m.** Xác định số đỉnh và số cạnh, tránh đếm cạnh hai lần khi dùng danh sách kề.
3. **Kiểm tra liên thông.** Dùng BFS/DFS hoặc chứng minh mọi cặp đỉnh nối được.
4. **Kiểm tra chu trình.** Có thể dùng DFS, DSU hoặc lập luận cấu trúc.
5. **Chọn đặc trưng tương đương.** Nếu đã biết liên thông, chỉ cần chứng minh \(m=n-1\); nếu đã biết vô chu trình, cũng chỉ cần chứng minh \(m=n-1\).
6. **Nếu xét rừng, đếm thành phần.** Với c thành phần, kiểm tra \(m=n-c\).
7. **Kết luận đúng phạm vi.** Nêu rõ đồ thị là cây, rừng hay không thuộc hai loại đó và chỉ ra mệnh đề đã dùng.

## 15. Bài tập tự kiểm tra

### Bài 1: Định nghĩa cây

Một đồ thị vô hướng hữu hạn có liên thông và không có chu trình. Đồ thị đó được gọi là gì?

**Đáp án:** Đó là một cây.

### Bài 2: Số cạnh của cây

Một cây có 15 đỉnh. Nó có bao nhiêu cạnh?

**Đáp án:**

\[
m=n-1=15-1=14
\]

### Bài 3: Số cạnh của rừng

Một rừng có 18 đỉnh và 5 thành phần liên thông. Tính số cạnh.

**Đáp án:**

\[
m=n-c=18-5=13
\]

### Bài 4: Suy ra số thành phần

Một đồ thị được biết là rừng có 24 đỉnh và 19 cạnh. Nó có bao nhiêu thành phần liên thông?

**Đáp án:**

\[
c=n-m=24-19=5
\]

### Bài 5: Dùng đặc trưng liên thông

Một đồ thị có 9 đỉnh, liên thông và 8 cạnh. Chứng minh đồ thị là cây.

**Đáp án:** Với n = 9, ta có \(n-1=8=m\). Đồ thị liên thông và có n−1 cạnh nên là cây theo đặc trưng tương đương.

### Bài 6: Dùng đặc trưng vô chu trình

Một đồ thị có 10 đỉnh, không có chu trình và 9 cạnh. Có thể kết luận gì?

**Đáp án:** Đồ thị vô chu trình và có n−1 cạnh nên liên thông; do đó là cây.

### Bài 7: Đếm láng giềng và tổng bậc

Một cây có 11 đỉnh. Tổng bậc tất cả các đỉnh bằng bao nhiêu?

**Đáp án:**

\[
\sum_{v\in V}\deg(v)=2m=2(11-1)=20
\]

### Bài 8: Phản ví dụ cho điều kiện n−1 cạnh

Hãy mô tả một đồ thị có n−1 cạnh nhưng không phải cây.

**Đáp án:** Lấy một tam giác và thêm một đỉnh cô lập. Khi đó n = 4, m = 3 = n−1, nhưng đồ thị vừa không liên thông vừa có chu trình.

### Bài 9: Cây khung

Một đồ thị liên thông có 20 đỉnh. Mỗi cây khung của nó có bao nhiêu cạnh?

**Đáp án:** Mỗi cây khung là cây trên cùng 20 đỉnh, nên có \(20-1=19\) cạnh.

### Bài 10: Tính chất đường đi

Trong một cây, có thể tồn tại hai đường đi đơn khác nhau giữa cùng hai đỉnh u và v không?

**Đáp án:** Không. Nếu có hai đường đi đơn khác nhau, phần tách ra rồi gặp lại của chúng tạo thành chu trình, trái với định nghĩa cây.

### Bài 11: Phân loại bằng số cạnh và thành phần

Một đồ thị có 12 đỉnh và 4 thành phần liên thông. Nếu nó có 8 cạnh, có thể kết luận gì?

**Đáp án:** Vì \(m=n-c=12-4=8\), đồ thị là rừng.

### Bài 12: Phát hiện chu trình

Khi xử lý một cạnh uv bằng DSU, hai đỉnh u và v đã có cùng đại diện. Điều đó cho biết điều gì?

**Đáp án:** Đã có đường đi giữa u và v qua các cạnh được xử lý trước đó. Thêm cạnh uv tạo chu trình, nên đồ thị không còn là rừng.

## Kết luận

Cây là đồ thị vô hướng, đơn, hữu hạn, liên thông và không có chu trình; rừng là đồ thị vô chu trình, có thể gồm nhiều thành phần mà mỗi thành phần là một cây. Với cây có n đỉnh, số cạnh là n−1; với rừng có n đỉnh và c thành phần, số cạnh là n−c. Các mô tả liên thông–vô chu trình, đường đi đơn duy nhất, số cạnh kết hợp liên thông hoặc vô chu trình, liên thông tối tiểu và vô chu trình tối đại là những đặc trưng tương đương của cây. Chúng cung cấp nhiều cách chứng minh và kiểm tra cấu trúc cây trong lý thuyết đồ thị, cây khung, duyệt đồ thị và các mô hình phân cấp.
