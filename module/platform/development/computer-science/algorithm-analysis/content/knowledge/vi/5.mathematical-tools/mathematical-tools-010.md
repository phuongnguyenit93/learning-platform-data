# Đổi thứ tự lấy tổng và đếm cùng một tập theo hai cách

*Chương: Công cụ toán*

Khi phân tích thuật toán, ta thường gặp các tổng có nhiều chỉ số, chẳng hạn tổng số phép toán của một vòng lặp lồng nhau hoặc tổng số phần tử được lưu trong nhiều nhóm. Một cách tính là cố định chỉ số bên ngoài rồi cộng các trường hợp bên trong. Một cách khác là nhìn cùng các trường hợp đó theo chỉ số bên trong trước. Nếu mô tả đúng miền chỉ số, hai cách tính phải cho cùng một kết quả.

Ý tưởng này có hai cách diễn đạt gần gũi:

- **Đổi thứ tự lấy tổng:** với tổng hữu hạn, ta có thể cộng theo hàng trước hoặc theo cột trước, miễn là giữ nguyên tập các hạng tử.
- **Đếm kép (double counting):** ta đếm cùng một tập đối tượng bằng hai cách phân loại khác nhau. Mỗi cách đều phải đếm mỗi đối tượng đúng một lần.

Đây là công cụ toán học hữu ích trong phân tích thời gian, bộ nhớ, đồ thị, ma trận, tổ hợp và thuật toán xử lý dữ liệu. Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi người học đánh giá tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Biết đổi thứ tự tổng và đếm kép giúp lập luận về số thao tác rõ ràng, chính xác và dễ kiểm tra hơn.

## 1. Ý tưởng cốt lõi: đếm cùng một tập theo hai góc nhìn

Giả sử một tập hữu hạn \(S\) có \(N\) phần tử. Ta muốn tính \(N\). Nếu có thể chia \(S\) thành các nhóm rời nhau \(S_1,S_2,\ldots,S_p\) sao cho mỗi phần tử thuộc đúng một nhóm, thì:

\[
|S|=\sum_{i=1}^{p}|S_i|
\]

Đây là quy tắc cộng: kích thước của một hợp rời nhau bằng tổng kích thước các phần.

Đếm kép bắt đầu khi có hai cách chia cùng một tập thành các nhóm. Nếu cách thứ nhất tạo các nhóm theo hàng, còn cách thứ hai tạo nhóm theo cột, ta có hai tổng khác hình thức nhưng cùng bằng \(|S|\).

Ví dụ, xét các ô trong bảng có \(n\) hàng và \(m\) cột:

- Đếm theo hàng: mỗi hàng có \(m\) ô, có \(n\) hàng, nên có \(nm\) ô.
- Đếm theo cột: mỗi cột có \(n\) ô, có \(m\) cột, nên cũng có \(mn\) ô.

Do đó:

\[
nm=mn
\]

Ví dụ đơn giản này là nền tảng của các lập luận phức tạp hơn. Ta không chỉ đang biến đổi ký hiệu đại số; ta đang chứng minh hai phép đếm mô tả cùng một tập đối tượng.

## 2. Đổi thứ tự một tổng hữu hạn

Với một bảng giá trị \(a_{ij}\), tổng theo hàng rồi theo cột có thể viết:

\[
\sum_{i=1}^{n}\sum_{j=1}^{m}a_{ij}
\]

Vì đây là tổng hữu hạn, ta có thể đổi thứ tự:

\[
\sum_{i=1}^{n}\sum_{j=1}^{m}a_{ij}
=
\sum_{j=1}^{m}\sum_{i=1}^{n}a_{ij}
\]

Mỗi hạng tử \(a_{ij}\) xuất hiện đúng một lần ở cả hai vế. Thứ tự cộng thay đổi, nhưng tập hạng tử không đổi.

### 2.1. Ví dụ với ma trận

Cho ma trận:

\[
A=
\begin{bmatrix}
1&2&3\\
4&5&6
\end{bmatrix}
\]

Tổng các phần tử theo hàng là:

\[
(1+2+3)+(4+5+6)=6+15=21
\]

Tổng theo cột là:

\[
(1+4)+(2+5)+(3+6)=5+7+9=21
\]

Hai phép tính đều cộng đúng sáu phần tử của ma trận.

### 2.2. Tổng có trọng số

Đổi thứ tự không chỉ áp dụng cho việc đếm số lượng. Nếu mỗi cặp chỉ số có trọng số \(a_{ij}\), ta vẫn có:

\[
\sum_i\sum_j a_{ij}=\sum_j\sum_i a_{ij}
\]

miễn là các miền tổng hữu hạn giống nhau. Ví dụ, nếu \(a_{ij}\) là lượng dữ liệu mà tác vụ \(i\) gửi cho tác vụ \(j\), ta có thể tính tổng lưu lượng bằng cách cộng theo tác vụ gửi hoặc theo tác vụ nhận.

### 2.3. Đổi thứ tự khi miền chỉ số phụ thuộc nhau

Trường hợp thú vị hơn xuất hiện khi giới hạn của chỉ số trong phụ thuộc vào chỉ số ngoài. Ví dụ:

\[
S=\sum_{i=1}^{n}\sum_{j=i}^{n}1
\]

Miền chỉ số là tất cả các cặp \((i,j)\) thỏa:

\[
1\le i\le j\le n
\]

Nếu cố định \(i\), ta có \(j=i,i+1,\ldots,n\), nên có \(n-i+1\) lựa chọn:

\[
S=\sum_{i=1}^{n}(n-i+1)
\]

Nếu cố định \(j\), điều kiện tương đương là \(i=1,2,\ldots,j\), nên có \(j\) lựa chọn:

\[
S=\sum_{j=1}^{n}j
\]

Vì vậy:

\[
\sum_{i=1}^{n}(n-i+1)
=
\sum_{j=1}^{n}j
=
\frac{n(n+1)}{2}
\]

Điểm quan trọng là phải biến đổi miền chỉ số chính xác. Không thể đổi vị trí hai dấu tổng mà vẫn giữ nguyên cận \(j=i,\ldots,n\), vì sau khi đổi thứ tự, cận của \(i\) phải được viết theo \(j\).

### 2.4. Lưu ý về tổng vô hạn

Các tổng trong phân tích thuật toán trên đầu vào hữu hạn thường có hữu hạn hạng tử, nên có thể đổi thứ tự sau khi mô tả đúng miền chỉ số. Với chuỗi vô hạn, không được tự động áp dụng quy tắc này: đổi thứ tự các hạng tử của một chuỗi hội tụ có điều kiện có thể làm thay đổi tổng hoặc khiến chuỗi không còn hội tụ theo cách dự kiến. Những điều kiện như mọi hạng tử không âm hoặc chuỗi hội tụ tuyệt đối cho phép dùng các định lý đổi thứ tự phù hợp. Khi bài toán chỉ xét dữ liệu hữu hạn, ta không cần thêm giả thiết đó.

## 3. Cách đếm kép bằng quan hệ giữa hai tập

Một khuôn mẫu tổng quát giúp viết chứng minh đếm kép.

Cho hai tập hữu hạn \(X\) và \(Y\), cùng một quan hệ \(R\subseteq X\times Y\). Một cặp \((x,y)\) thuộc \(R\) khi \(x\) có liên hệ với \(y\).

Đặt:

- \(d_X(x)\) là số phần tử \(y\in Y\) sao cho \((x,y)\in R\).
- \(d_Y(y)\) là số phần tử \(x\in X\) sao cho \((x,y)\in R\).

Ta đếm số cặp trong \(R\) bằng cách cố định phần tử thứ nhất:

\[
|R|=\sum_{x\in X}d_X(x)
\]

Ta cũng có thể cố định phần tử thứ hai:

\[
|R|=\sum_{y\in Y}d_Y(y)
\]

Suy ra đẳng thức đếm kép:

\[
\boxed{
\sum_{x\in X}d_X(x)=|R|=\sum_{y\in Y}d_Y(y)
}
\]

Mỗi cặp \((x,y)\) được đếm một lần trong tổng thứ nhất theo \(x\), và cũng được đếm một lần trong tổng thứ hai theo \(y\). Hai tổng bằng nhau vì cùng đếm tập \(R\).

### 3.1. Dùng hàm chỉ báo

Ta có thể biểu diễn quan hệ bằng hàm chỉ báo:

\[
I_R(x,y)=
\begin{cases}
1,&(x,y)\in R\\
0,&(x,y)\notin R
\end{cases}
\]

Khi đó:

\[
|R|=\sum_{x\in X}\sum_{y\in Y}I_R(x,y)
=\sum_{y\in Y}\sum_{x\in X}I_R(x,y)
\]

Hàm chỉ báo biến một điều kiện đúng/sai thành số 1/0, giúp đưa các bài toán đếm về tổng. Cách viết này đặc biệt hữu ích khi một cặp chỉ được tính nếu thỏa nhiều điều kiện.

### 3.2. Ví dụ: học viên và khóa học

Giả sử \(X\) là tập học viên, \(Y\) là tập khóa học và \((x,y)\in R\) khi học viên \(x\) đăng ký khóa học \(y\).

- Đếm theo học viên: cộng số khóa học mỗi học viên đăng ký.
- Đếm theo khóa học: cộng số học viên đăng ký mỗi khóa.

Hai tổng đều bằng tổng số lượt đăng ký. Nếu mỗi học viên đăng ký nhiều khóa và mỗi khóa có nhiều học viên, hai cách nhìn giúp kiểm tra dữ liệu từ hai phía.

Nếu một học viên đăng ký cùng một khóa nhiều lần nhưng quan hệ \(R\) chỉ lưu cặp duy nhất, số đếm là số cặp học viên-khóa học phân biệt, không phải số lượt đăng ký. Muốn đếm lượt, ta phải mô hình hóa từng lượt như một đối tượng riêng hoặc dùng trọng số. Định nghĩa tập cần đếm phải khớp với đại lượng đang hỏi.

## 4. Ví dụ kinh điển: tổng bậc của đồ thị

Xét đồ thị vô hướng hữu hạn \(G=(V,E)\), không có khuyên. Bậc \(\deg(v)\) của đỉnh \(v\) là số cạnh kề với đỉnh đó.

Ta muốn tính tổng bậc của tất cả đỉnh:

\[
\sum_{v\in V}\deg(v)
\]

Đếm theo đỉnh nghĩa là mỗi lần đếm một cạnh khi cạnh đó kề với đỉnh đang xét. Nhưng mỗi cạnh vô hướng có đúng hai đầu mút khác nhau, nên nó được tính đúng hai lần trong tổng bậc: một lần ở mỗi đầu mút.

Nếu đếm theo cạnh, mỗi cạnh đóng góp 2. Do đó:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|}
\]

Đây là **định lý bắt tay** (handshaking lemma).

### 4.1. Ví dụ cụ thể

Xét đồ thị có bốn đỉnh \(A,B,C,D\) và các cạnh:

\[
E=\{\{A,B\},\{A,C\},\{B,C\},\{C,D\}\}
\]

Bậc các đỉnh là:

| Đỉnh | Bậc |
|---|---:|
| \(A\) | 2 |
| \(B\) | 2 |
| \(C\) | 3 |
| \(D\) | 1 |

Tổng bậc là \(2+2+3+1=8\). Đồ thị có 4 cạnh, và \(2|E|=8\). Hai cách đếm trùng khớp.

### 4.2. Hệ quả

Vì tổng bậc bằng hai lần số cạnh nên tổng bậc luôn là số chẵn. Từ đó suy ra số đỉnh có bậc lẻ phải là số chẵn: tổng các bậc chẵn không ảnh hưởng tính chẵn lẻ, còn tổng một số lẻ là số chẵn chỉ khi có số lượng số hạng lẻ là chẵn.

Định lý này được dùng để kiểm tra dữ liệu đồ thị, chứng minh tính chất cấu trúc và phân tích thuật toán duyệt cạnh. Khi duyệt danh sách kề của đồ thị vô hướng, mỗi cạnh thường xuất hiện trong danh sách kề của cả hai đầu mút, nên tổng số mục trong tất cả danh sách kề là \(2E\).

Nếu đồ thị có khuyên, cần thống nhất quy ước bậc của đỉnh chứa khuyên. Theo quy ước phổ biến, một khuyên đóng góp 2 vào bậc; khi đó đẳng thức vẫn đúng nếu đếm hai đầu mút của khuyên. Trong bài học cơ bản, ta giả sử đồ thị không có khuyên để tránh nhập nhằng.

## 5. Đếm số lần lặp của vòng lặp lồng nhau

Đếm kép là cách trực tiếp để tính số lần một thân vòng lặp được thực hiện. Xét:

~~~python
for i in range(n):
    for j in range(i, n):
        xu_ly(i, j)
~~~

Giả sử \(n\) là số nguyên không âm và mỗi lần gọi **xu_ly** có chi phí hằng số.

### 5.1. Đếm theo chỉ số ngoài

Khi \(i\) cố định, \(j\) nhận các giá trị \(i,i+1,\ldots,n-1\). Có \(n-i\) giá trị. Tổng số lần thực hiện là:

\[
C(n)=\sum_{i=0}^{n-1}(n-i)
\]

Đổi biến \(r=n-i\), ta được:

\[
C(n)=\sum_{r=1}^{n}r=\frac{n(n+1)}{2}
\]

Vì thế số lần gọi **xu_ly** là \(\Theta(n^2)\).

### 5.2. Đếm theo chỉ số trong

Ta xét cùng tập cặp chỉ số:

\[
S=\{(i,j)\mid 0\le i\le j<n\}
\]

Nếu cố định \(j\), chỉ số \(i\) có thể nhận \(0,1,\ldots,j\), tức có \(j+1\) giá trị. Do đó:

\[
C(n)=\sum_{j=0}^{n-1}(j+1)
=\frac{n(n+1)}{2}
\]

Hai phép tính đều đếm mỗi cặp \((i,j)\) trong \(S\) đúng một lần. Cách thứ nhất nhóm theo hàng \(i\), cách thứ hai nhóm theo cột \(j\).

### 5.3. Vì sao phải xác định đúng miền chỉ số?

Nếu đổi thứ tự mà vô tình dùng \(i=0,\ldots,j-1\), ta đã bỏ mất các cặp \(i=j\). Nếu dùng \(i=0,\ldots,n-1\) cho mọi \(j\), ta lại đếm cả các cặp không thỏa \(i\le j\). Sai một cận có thể làm sai cả hệ số và kết luận chính xác.

Trong phân tích tiệm cận, lỗi cận nhỏ đôi khi không đổi bậc cuối cùng, nhưng vẫn làm sai công thức chính xác và có thể ảnh hưởng khi số lần lặp là đầu vào cho một phân tích khác.

## 6. Đếm các cặp và phân biệt có thứ tự

Nhiều bài toán đếm cặp có thể gây nhầm lẫn giữa cặp có thứ tự và cặp không có thứ tự.

Với \(n\) phần tử phân biệt:

- Số cặp có thứ tự \((i,j)\) với \(i\ne j\) là \(n(n-1)\).
- Số cặp không có thứ tự \(\{i,j\}\) với \(i\ne j\) là \(n(n-1)/2\).
- Số cặp có thứ tự cho phép \(i=j\) là \(n^2\).
- Số cặp không có thứ tự cho phép hai phần tử trùng nhau là \(n(n+1)/2\).

Lý do xuất hiện phép chia cho 2 trong cặp không thứ tự là mỗi cặp \(\{i,j\}\) với \(i\ne j\) có hai cách viết có thứ tự: \((i,j)\) và \((j,i)\).

### Ví dụ: các cặp chỉ số trong một vòng lặp

Vòng lặp:

~~~python
for i in range(n):
    for j in range(i + 1, n):
        xu_ly_cap(i, j)
~~~

chỉ xét \(i<j\), nên mỗi cặp không thứ tự được xử lý đúng một lần. Số lần gọi là:

\[
\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}{2}
\]

Nếu vòng trong chạy từ 0 đến \(n-1\), bỏ qua trường hợp \(i=j\) nhưng không loại trường hợp \(i>j\), mỗi cặp không thứ tự sẽ xuất hiện hai lần. Khi đó cần phân biệt mục tiêu của thuật toán là xử lý cặp có thứ tự hay không có thứ tự.

## 7. Đổi thứ tự tổng trong một miền tam giác

Một cách trực quan để đổi thứ tự tổng là vẽ miền các cặp chỉ số trên mặt phẳng nguyên.

Xét:

\[
S=\{(i,j)\mid 1\le i\le j\le n\}
\]

Với \(n=4\), các cặp là:

~~~text
(1,1) (1,2) (1,3) (1,4)
       (2,2) (2,3) (2,4)
              (3,3) (3,4)
                     (4,4)
~~~

Nếu nhóm theo \(i\), hàng thứ \(i\) có \(n-i+1\) cặp. Nếu nhóm theo \(j\), cột thứ \(j\) có \(j\) cặp.

\[
\sum_{i=1}^{n}\sum_{j=i}^{n}1
=\sum_{i=1}^{n}(n-i+1)
\]

và:

\[
\sum_{j=1}^{n}\sum_{i=1}^{j}1
=\sum_{j=1}^{n}j
\]

Cả hai bằng \(n(n+1)/2\).

### 7.1. Miền có tổng bị chặn

Xét miền:

\[
S=\{(i,j)\mid i\ge1,\ j\ge1,\ i+j\le n\}
\]

Với \(i\) cố định, \(j\) chạy từ 1 đến \(n-i\). Vì vậy:

\[
\sum_{i=1}^{n-1}\sum_{j=1}^{n-i}1
=\sum_{i=1}^{n-1}(n-i)
=\frac{n(n-1)}{2}
\]

Nếu cố định \(j\), \(i\) chạy từ 1 đến \(n-j\), nên:

\[
\sum_{j=1}^{n-1}\sum_{i=1}^{n-j}1
=\sum_{j=1}^{n-1}(n-j)
=\frac{n(n-1)}{2}
\]

Miền này đối xứng theo \(i\) và \(j\), nên hai tổng có cùng dạng. Với miền không đối xứng, cận sau khi đổi thứ tự có thể thay đổi đáng kể; hãy mô tả miền bằng bất đẳng thức trước rồi suy ra cận mới.

## 8. Ứng dụng cho tổng chi phí của thuật toán

Giả sử vòng lặp ngoài chọn một tác vụ \(i\), còn vòng lặp trong thực hiện một số công việc \(c_i\) phụ thuộc \(i\). Tổng thời gian có dạng:

\[
T(n)=\sum_{i=1}^{n}c_i
\]

Nếu \(c_i=n-i+1\), ta có:

\[
T(n)=\sum_{i=1}^{n}(n-i+1)=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

Đôi khi, tính \(c_i\) theo chỉ số ngoài khá khó. Ta có thể đổi góc nhìn và đếm số lần mỗi phần tử hoặc mỗi vị trí được truy cập. Nếu cùng một tập các thao tác được đếm đúng một lần, tổng không thay đổi.

### 8.1. Ví dụ: mỗi phần tử được so sánh với các phần tử phía sau

Một thuật toán so sánh mọi cặp vị trí:

~~~python
for i in range(n):
    for j in range(i + 1, n):
        so_sanh(a[i], a[j])
~~~

Đếm theo \(i\): phần tử ở vị trí \(i\) được so sánh với \(n-i-1\) phần tử phía sau.

\[
C(n)=\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}{2}
\]

Đếm theo \(j\): phần tử ở vị trí \(j\) được so sánh với \(j\) phần tử đứng trước.

\[
C(n)=\sum_{j=0}^{n-1}j
=\frac{n(n-1)}{2}
\]

Hai phép đếm cho cùng số phép so sánh. Cách thứ hai hữu ích nếu ta muốn phân tích công việc gắn với từng phần tử ở vị trí đích.

### 8.2. Đếm số lần một phần tử được truy cập

Giả sử một thuật toán có các vòng lặp tạo ra tập thao tác \(S\). Ta có thể đếm tổng số thao tác bằng:

- Số thao tác do từng vòng lặp ngoài sinh ra.
- Số thao tác liên quan đến từng phần tử dữ liệu.
- Số thao tác liên quan đến từng nhóm, cạnh, cặp hoặc khối dữ liệu.

Chọn góc nhìn làm cho số lượng theo mỗi nhóm dễ tính nhất. Đếm kép không làm thuật toán chạy nhanh hơn; nó giúp ta tìm được biểu thức chi phí đúng và đôi khi đơn giản hơn.

## 9. Đếm theo hàng và cột trong ma trận

Cho ma trận nhị phân \(A\) kích thước \(n\times m\), trong đó \(A_{ij}=1\) nếu hàng \(i\) có liên hệ với cột \(j\), và bằng 0 nếu không.

Tổng số số 1 có thể tính theo tổng từng hàng:

\[
R=\sum_{i=1}^{n}\sum_{j=1}^{m}A_{ij}
\]

Hoặc tính theo tổng từng cột:

\[
C=\sum_{j=1}^{m}\sum_{i=1}^{n}A_{ij}
\]

Vì cả hai đều cộng mọi ô đúng một lần:

\[
R=C
\]

Nếu \(A\) là ma trận kề của đồ thị hai phía, tổng hàng đếm số cạnh theo đỉnh ở phía thứ nhất, còn tổng cột đếm số cạnh theo đỉnh ở phía thứ hai. Hai tổng đều bằng số cạnh.

### 9.1. Dùng để kiểm tra dữ liệu

Khi nhập dữ liệu quan hệ hai phía, ta có thể xây hai mảng đếm:

- Số liên kết theo từng đối tượng phía X.
- Số liên kết theo từng đối tượng phía Y.

Tổng hai mảng phải bằng nhau nếu cả hai được xây từ cùng tập liên kết và không bỏ sót hoặc đếm trùng. Đây là một kiểm tra nhất quán hữu ích trong xử lý dữ liệu.

Nếu hai tổng khác nhau, cần kiểm tra:

- Một phía có bỏ sót liên kết không?
- Có ghi một liên kết hai lần ở một phía không?
- Hai phía có đang dùng cùng định nghĩa về một liên kết không?
- Dữ liệu có được cập nhật đồng bộ không?

## 10. Đếm kép có trọng số

Không phải mọi đối tượng đều đóng góp 1. Giả sử mỗi cặp \((x,y)\in R\) có trọng số \(w(x,y)\). Tổng trọng số là:

\[
W=\sum_{(x,y)\in R}w(x,y)
\]

Ta có thể nhóm theo \(x\):

\[
W=\sum_{x\in X}\sum_{y:(x,y)\in R}w(x,y)
\]

Hoặc nhóm theo \(y\):

\[
W=\sum_{y\in Y}\sum_{x:(x,y)\in R}w(x,y)
\]

Hai cách vẫn bằng nhau vì mỗi cặp có trọng số được cộng đúng một lần.

### Ví dụ: tổng lưu lượng

Giả sử một hệ thống có các máy gửi và nhận dữ liệu. \(w(x,y)\) là số byte máy \(x\) gửi cho máy \(y\).

- Cộng theo máy gửi cho biết tổng byte phát ra từ từng máy.
- Cộng theo máy nhận cho biết tổng byte đi vào từng máy.

Tổng byte toàn hệ thống tính theo hai phía phải bằng nhau nếu mọi thông điệp gửi đều được ghi nhận đúng một lần ở phía gửi và một lần ở phía nhận, cùng một phạm vi đo. Nếu có dữ liệu bị mất, truyền lại hoặc tính cả header ở một phía mà không tính ở phía kia, cần thống nhất đơn vị và quy ước trước khi so sánh.

## 11. Đếm kép trong đồ thị hai phía

Đồ thị hai phía \(G=(L\cup R,E)\) có hai tập đỉnh rời nhau \(L\) và \(R\), mỗi cạnh nối một đỉnh ở \(L\) với một đỉnh ở \(R\).

Mỗi cạnh có đúng một đầu mút ở \(L\) và một đầu mút ở \(R\). Vì thế:

\[
\sum_{u\in L}\deg(u)=|E|
\]

và:

\[
\sum_{v\in R}\deg(v)=|E|
\]

Suy ra:

\[
\sum_{u\in L}\deg(u)=\sum_{v\in R}\deg(v)=|E|
\]

Khác với đồ thị vô hướng tổng quát, ở đây mỗi cạnh chỉ đóng góp một lần vào tổng bậc của từng phía, và tổng của riêng một phía đã bằng số cạnh.

Ứng dụng: trong bài toán ghép cặp giữa người và công việc, nếu mỗi cặp hợp lệ là một cạnh, tổng số lựa chọn của tất cả người bằng tổng số lựa chọn của tất cả công việc. Đếm theo hai phía giúp kiểm tra cấu trúc và xây dựng cận cho số liên kết.

## 12. Dùng đếm kép để chứng minh một cận

Đếm kép thường tạo ra bất đẳng thức khi một cách đếm có thể được chặn trên hoặc chặn dưới dễ dàng.

Ví dụ, có \(n\) người và mỗi người có thể kết nối với một số người khác. Nếu mỗi người có bậc không quá \(d\), thì tổng bậc thỏa:

\[
\sum_{v\in V}\deg(v)\le nd
\]

Theo định lý bắt tay:

\[
2E\le nd
\]

nên:

\[
E\le \frac{nd}{2}
\]

Ta đã biến giới hạn cục bộ trên mỗi đỉnh thành cận trên cho tổng số cạnh. Đây là cách lập luận thường gặp trong phân tích cấu trúc dữ liệu và thuật toán đồ thị.

Một ví dụ khác: nếu mỗi phần tử của tập \(X\) liên hệ với tối đa \(k\) phần tử của \(Y\), thì:

\[
|R|=\sum_{x\in X}d_X(x)\le |X|k
\]

Nếu đồng thời mỗi phần tử của \(Y\) liên hệ với tối đa \(d\) phần tử của \(X\), ta cũng có:

\[
|R|\le |Y|d
\]

Kết hợp hai cận:

\[
|R|\le \min(|X|k,\ |Y|d)
\]

Đếm cùng một tập từ hai phía có thể cho hai cận khác nhau; lấy cận nhỏ hơn tạo ra kết quả mạnh hơn.

## 13. Đổi thứ tự tổng trong phân tích xác suất

Với biến chỉ báo, số lần một sự kiện xảy ra có thể được viết thành tổng các biến 0/1. Nếu \(I_i\) bằng 1 khi sự kiện thứ \(i\) xảy ra và bằng 0 nếu không, số sự kiện xảy ra là:

\[
X=\sum_{i=1}^{n}I_i
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[X]=\sum_{i=1}^{n}\mathbb{E}[I_i]
=\sum_{i=1}^{n}\Pr(I_i=1)
\]

Không cần các sự kiện độc lập để dùng tính tuyến tính của kỳ vọng đối với tổng hữu hạn. Điều này rất hữu ích khi phân tích số lần va chạm, số vị trí được chọn hoặc số phép toán xuất hiện trong thuật toán ngẫu nhiên.

Nếu có hai chỉ số:

\[
X=\sum_{i=1}^{n}\sum_{j=1}^{m}I_{ij}
\]

ta có thể tính kỳ vọng bằng cách cộng theo \(i\) trước hoặc \(j\) trước:

\[
\mathbb{E}[X]
=\sum_i\sum_j\mathbb{E}[I_{ij}]
=\sum_j\sum_i\mathbb{E}[I_{ij}]
\]

Với tổng hữu hạn, đổi thứ tự tổng không cần giả thiết độc lập. Điều cần chú ý là xác định đúng biến chỉ báo và xác suất của từng sự kiện.

## 14. Quy trình giải một bài toán đếm kép

Khi cần chứng minh hai tổng bằng nhau hoặc tính một số lượng theo hai cách, hãy làm theo các bước:

1. **Xác định tập đối tượng.** Viết rõ mỗi đối tượng là gì: cặp chỉ số, cạnh, liên kết, lần truy cập, ô ma trận hay sự kiện.
2. **Xác định điều kiện thuộc tập.** Mô tả chính xác bằng lời hoặc bằng ký hiệu, ví dụ \(S=\{(i,j):1\le i\le j\le n\}\).
3. **Chọn cách phân nhóm thứ nhất.** Cố định một chỉ số hoặc một đầu mút rồi đếm số đối tượng trong nhóm.
4. **Cộng số lượng các nhóm.** Nếu các nhóm rời nhau và bao phủ toàn bộ tập, tổng bằng kích thước tập.
5. **Chọn cách phân nhóm thứ hai.** Nhóm theo chiều còn lại hoặc theo thuộc tính khác.
6. **Kiểm tra mỗi đối tượng được đếm đúng một lần.** Không bỏ sót, không đếm trùng; nếu có trọng số, mỗi trọng số phải được tính nhất quán.
7. **So sánh hai biểu thức.** Vì cùng đếm một tập, hai tổng bằng nhau. Sau đó mới rút gọn hoặc dùng bất đẳng thức để suy ra cận.

Với tổng hai chỉ số, một mẹo hữu ích là viết miền chỉ số thành một tập các cặp trước. Sau đó mô tả miền bằng cách cố định từng tọa độ. Cách này giảm nguy cơ đổi sai cận của tổng trong.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách tránh |
|---|---|---|
| Đổi thứ tự tổng nhưng giữ nguyên cận cũ | Tổng mới có thể chứa hạng tử khác hoặc bỏ sót hạng tử | Viết miền chỉ số thành tập rồi suy ra cận theo chỉ số mới |
| Đếm một đối tượng ở cả hai nhóm | Kết quả bị nhân đôi | Bảo đảm các nhóm rời nhau hoặc điều chỉnh hệ số |
| Bỏ sót trường hợp biên | Sai công thức chính xác | Kiểm tra cận đầu, cận cuối và trường hợp tập rỗng |
| Nhầm cặp có thứ tự với không có thứ tự | Có thể lệch hệ số 2 | Nêu rõ \((i,j)\) hay \(\{i,j\}\), và có cho phép \(i=j\) không |
| Dùng quan hệ hai phía nhưng định nghĩa khác nhau | Hai tổng không còn đếm cùng đối tượng | Thống nhất ý nghĩa liên kết, lượt và phần tử phân biệt |
| Đếm kép nhưng không nêu tập đang đếm | Lập luận khó kiểm tra | Định nghĩa tập đối tượng trước khi viết tổng |
| Cho rằng các biến ngẫu nhiên phải độc lập mới cộng kỳ vọng | Đặt thêm giả thiết không cần thiết | Dùng tính tuyến tính của kỳ vọng cho tổng hữu hạn |
| Dùng đẳng thức đếm để kết luận cận chặt | Có thể thiếu chứng minh cận dưới | Phân biệt đẳng thức chính xác, cận trên và cận dưới |

## 16. Bài tập tự kiểm tra

### Bài 1

Một bảng có \(n\) hàng và \(m\) cột. Hãy đếm số ô theo hàng và theo cột.

**Đáp án:** Theo hàng có \(n\) nhóm, mỗi nhóm \(m\) ô, nên có \(nm\) ô. Theo cột có \(m\) nhóm, mỗi nhóm \(n\) ô, nên có \(mn\) ô. Hai cách đều đếm cùng tập ô.

### Bài 2

Tính số cặp chỉ số nguyên \((i,j)\) thỏa \(1\le i\le j\le n\) bằng cách cố định \(i\), rồi bằng cách cố định \(j\).

**Đáp án:** Cố định \(i\) có \(n-i+1\) lựa chọn cho \(j\), nên tổng là \(\sum_{i=1}^{n}(n-i+1)\). Cố định \(j\) có \(j\) lựa chọn cho \(i\), nên tổng là \(\sum_{j=1}^{n}j\). Cả hai bằng \(n(n+1)/2\).

### Bài 3

Một đồ thị vô hướng không có khuyên có 12 cạnh. Tổng bậc của tất cả đỉnh bằng bao nhiêu?

**Đáp án:** Theo định lý bắt tay, tổng bậc bằng \(2|E|=24\).

### Bài 4

Một thuật toán có vòng ngoài \(i=0,\ldots,n-1\), vòng trong \(j=i+1,\ldots,n-1\). Có bao nhiêu lần xử lý cặp?

**Đáp án:** Với mỗi \(i\), có \(n-i-1\) giá trị \(j\). Tổng là \(\sum_{i=0}^{n-1}(n-i-1)=n(n-1)/2\).

### Bài 5

Có \(n\) người, mỗi người có tối đa \(k\) liên kết với các mục trong tập \(Y\). Có thể suy ra cận trên nào cho tổng số liên kết?

**Đáp án:** Nếu \(R\) là tập liên kết, mỗi người có tối đa \(k\) liên kết nên \(|R|=\sum_{x\in X}d_X(x)\le nk\).

### Bài 6

Cho \(X=\sum_{i=1}^{n}I_i\), trong đó \(I_i\) là biến chỉ báo của sự kiện thứ \(i\). Có cần các sự kiện độc lập để viết \(\mathbb{E}[X]=\sum_i\mathbb{E}[I_i]\) không?

**Đáp án:** Không. Tính tuyến tính của kỳ vọng áp dụng cho tổng hữu hạn mà không cần giả thiết độc lập.

## 17. Kết luận

Đổi thứ tự tổng và đếm kép dựa trên một nguyên tắc: hai biểu thức bằng nhau nếu chúng đếm hoặc cộng đúng cùng một tập đối tượng, mỗi đối tượng với cùng trọng số. Khi tổng có cận phụ thuộc, phải mô tả miền chỉ số và suy ra lại cận sau khi đổi thứ tự. Khi đếm quan hệ giữa hai tập, có thể nhóm theo phần tử phía thứ nhất hoặc phía thứ hai. Khi phân tích thuật toán, ta có thể đếm số lần lặp, số cặp được xử lý, số liên kết hoặc tổng chi phí theo nhiều góc nhìn.

Một chứng minh đếm kép tốt luôn xác định rõ đối tượng, điều kiện thuộc tập và lý do mỗi đối tượng được tính đúng một lần trong từng cách đếm. Công cụ này giúp suy ra công thức chính xác, cận tiệm cận, tính chất đồ thị và các đẳng thức kỳ vọng; đồng thời làm cho lập luận phân tích thuật toán dễ kiểm tra và ít sai sót hơn.
