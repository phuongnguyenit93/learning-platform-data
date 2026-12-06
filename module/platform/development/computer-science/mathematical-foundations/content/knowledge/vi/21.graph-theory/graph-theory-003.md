# Đồ thị đơn, đa đồ thị và khuyên

Lý thuyết đồ thị mô hình hóa các đối tượng và mối liên hệ giữa chúng. Trong mô hình này, **đỉnh** biểu diễn đối tượng, còn **cạnh** biểu diễn quan hệ giữa các đối tượng. Khi xây dựng mô hình, ta phải xác định hai đối tượng có được nối bởi nhiều cạnh khác nhau hay không và một đối tượng có thể nối với chính nó hay không. Hai khả năng đó dẫn đến sự phân biệt giữa đồ thị đơn, đa đồ thị và đồ thị có khuyên.

Các lựa chọn mô hình ảnh hưởng trực tiếp đến cách đếm cạnh, tính bậc đỉnh, lưu trữ dữ liệu và thiết kế thuật toán. Nếu gộp nhiều cạnh song song thành một cạnh hoặc bỏ qua khuyên, thông tin của bài toán có thể bị mất. Ngược lại, cho phép những cạnh mà miền ứng dụng không có cũng khiến mô hình không chính xác.

Bài học thuộc chương **Lý thuyết đồ thị** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Module xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; người học rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học.

Sau bài học, người học có thể:

- Mô tả đồ thị bằng tập đỉnh và tập cạnh.
- Phân biệt đồ thị đơn, đa đồ thị và đồ thị có khuyên.
- Nhận diện cạnh song song và khuyên trong một mô hình.
- Tính bậc đỉnh, kể cả khi có khuyên và cạnh lặp.
- Vận dụng định lý bắt tay để kiểm tra tổng bậc và số cạnh.
- Biểu diễn đồ thị bằng danh sách cạnh, danh sách kề, ma trận kề và ma trận liên thuộc.
- Chọn kiểu đồ thị và cách biểu diễn phù hợp với dữ liệu của bài toán.
- Tránh các lỗi mô hình hóa khi chuyển mạng thực tế thành cấu trúc đồ thị.

## 1. Đồ thị gồm đỉnh và cạnh

Một đồ thị vô hướng được mô tả bởi:

\[
G=(V,E),
\]

trong đó:

- \(V\) là tập các **đỉnh** (vertices).
- \(E\) là tập hoặc họ các **cạnh** (edges), mỗi cạnh nối hai đầu mút là các đỉnh trong \(V\).

Ví dụ, nếu:

\[
V=\{A,B,C,D\}
\]

và:

\[
E=\{\{A,B\},\{B,C\},\{C,D\}\},
\]

thì đồ thị có bốn đỉnh và ba cạnh. Có thể hình dung các đỉnh là bốn máy tính và cạnh là kết nối trực tiếp giữa hai máy.

Với đồ thị vô hướng, cạnh nối \(u\) và \(v\) thường được ký hiệu \(\{u,v\}\), vì thứ tự hai đầu mút không quan trọng:

\[
\{u,v\}=\{v,u\}.
\]

Trong phần lớn bài học này, đồ thị là hữu hạn và vô hướng. Khi một ứng dụng có hướng truyền dữ liệu, ta cần dùng đồ thị có hướng; trường hợp đó sẽ được phân biệt ở phần cuối.

### 1.1. Hai đỉnh kề nhau

Hai đỉnh \(u\) và \(v\) được gọi là **kề nhau** nếu có ít nhất một cạnh nối chúng. Khi đó, cạnh ấy được gọi là cạnh liên thuộc với cả \(u\) và \(v\).

Trong đồ thị đơn, giữa hai đỉnh khác nhau chỉ có tối đa một cạnh. Trong đa đồ thị, có thể có nhiều cạnh cùng nối \(u\) và \(v\). Vì thế, khái niệm kề nhau chỉ trả lời câu hỏi có cạnh nối hay không; nó không cho biết có bao nhiêu cạnh nối hai đỉnh.

### 1.2. Khuyên

Một **khuyên** (loop) là cạnh có hai đầu mút trùng nhau. Khuyên tại đỉnh \(v\) được ký hiệu:

\[
\{v,v\}
\]

hoặc ngắn gọn là \((v,v)\), tùy cách mô tả cạnh.

Ví dụ, trong mạng phụ thuộc dịch vụ, một khuyên có thể biểu diễn dịch vụ gọi lại chính nó. Trong mô hình chuyển trạng thái, khuyên có thể biểu diễn một thao tác khiến hệ thống giữ nguyên trạng thái.

Khuyên khác với cạnh nối hai đỉnh khác nhau: nó chỉ có một đỉnh làm đầu mút theo nghĩa tập hợp đỉnh, nhưng có hai đầu mút cạnh cùng gắn vào đỉnh đó. Sự khác biệt này quan trọng khi tính bậc.

## 2. Đồ thị đơn

Một **đồ thị đơn** (simple graph) là đồ thị vô hướng thỏa mãn hai điều kiện:

1. Không có khuyên.
2. Không có hai cạnh khác nhau cùng nối một cặp đỉnh.

Với đồ thị đơn, mỗi cạnh nối hai đỉnh phân biệt và một cặp đỉnh chỉ xuất hiện tối đa một lần.

Có thể định nghĩa chính xác:

\[
G=(V,E),\qquad
E\subseteq\{\{u,v\}\mid u,v\in V,\ u\ne v\}.
\]

Vì \(E\) là tập hợp các cặp không thứ tự, một cạnh không bị lặp.

### 2.1. Ví dụ đồ thị đơn

Cho:

\[
V=\{A,B,C,D\}
\]

và:

\[
E=\{\{A,B\},\{A,C\},\{B,C\},\{C,D\}\}.
\]

Đồ thị có bốn cạnh. Không có cạnh nào nối một đỉnh với chính nó, và không có cặp đỉnh nào được nối bởi hơn một cạnh.

Trong mô hình mạng xã hội đơn giản, mỗi người là một đỉnh và cạnh biểu diễn quan hệ bạn bè. Nếu quan hệ được xem là đối xứng và chỉ quan tâm có là bạn hay không, một cặp người chỉ cần một cạnh.

### 2.2. Số cạnh tối đa của đồ thị đơn

Với \(n\) đỉnh, mỗi cạnh có thể nối một cặp đỉnh phân biệt. Số cặp đỉnh không thứ tự là:

\[
\binom n2=\frac{n(n-1)}2.
\]

Do đó, đồ thị đơn có \(n\) đỉnh có số cạnh \(m\) thỏa:

\[
\boxed{0\leq m\leq\binom n2.}
\]

Đồ thị đơn có đủ tất cả các cặp đỉnh được gọi là **đồ thị đầy đủ**, ký hiệu \(K_n\). Nó có:

\[
|E(K_n)|=\binom n2.
\]

Ví dụ, \(K_4\) có:

\[
\binom42=6
\]

cạnh. Mỗi đỉnh kề với ba đỉnh còn lại, nên bậc của mỗi đỉnh bằng 3.

### 2.3. Số đồ thị đơn có nhãn

Trên tập đỉnh cố định gồm \(n\) đỉnh, có \(\binom n2\) cặp đỉnh tiềm năng. Với mỗi cặp, ta có hai lựa chọn độc lập: có cạnh hoặc không có cạnh.

Theo quy tắc nhân, số đồ thị đơn vô hướng có nhãn là:

\[
\boxed{2^{\binom n2}.}
\]

Công thức đếm các đồ thị khác nhau trên cùng tập đỉnh đã được gắn nhãn. Nếu không phân biệt tên đỉnh và xem các đồ thị đẳng cấu là một, bài toán đếm sẽ khác.

## 3. Đa đồ thị và cạnh song song

Một **đa đồ thị** (multigraph) cho phép có nhiều cạnh khác nhau cùng nối một cặp đỉnh. Những cạnh đó gọi là **cạnh song song** (parallel edges).

Ví dụ, nếu hai máy chủ có hai kết nối vật lý độc lập, ta có thể biểu diễn bằng hai cạnh song song giữa hai đỉnh máy chủ. Nếu chỉ lưu một cạnh, mô hình sẽ mất thông tin về số kết nối.

Để mô tả chính xác, ta có thể gán cho mỗi cạnh một định danh riêng:

\[
e_1=(A,B),\qquad e_2=(A,B).
\]

Dù hai cạnh có cùng đầu mút, \(e_1\) và \(e_2\) là hai cạnh khác nhau vì chúng đại diện cho hai kết nối riêng.

### 3.1. Đa đồ thị không khuyên

Một quy ước thường dùng trong một số giáo trình là **đa đồ thị** cho phép cạnh song song nhưng không cho phép khuyên. Khi đó, giữa hai đỉnh phân biệt có thể có nhiều cạnh, nhưng mọi cạnh đều có hai đầu mút khác nhau.

Ví dụ:

\[
V=\{A,B,C\},
\]

\[
E=\{e_1=(A,B),e_2=(A,B),e_3=(B,C)\}.
\]

Có ba cạnh, trong đó \(e_1,e_2\) song song. Đồ thị không có khuyên.

### 3.2. Cách gọi đa đồ thị có thể khác nhau giữa tài liệu

Thuật ngữ không hoàn toàn thống nhất giữa các sách:

- Có tài liệu dùng *multigraph* cho đồ thị cho phép cạnh song song nhưng không có khuyên.
- Có tài liệu cho phép cả cạnh song song lẫn khuyên trong *multigraph*.
- Một số tài liệu gọi đồ thị cho phép cả hai là **giả đồ thị** (*pseudograph*).

Trong bài học này, để tránh nhập nhằng, ta dùng quy ước:

| Loại đồ thị | Cạnh song song | Khuyên |
|---|---:|---:|
| Đồ thị đơn | Không | Không |
| Đa đồ thị theo quy ước bài học | Có | Không |
| Giả đồ thị | Có | Có |

Khi đọc một tài liệu hoặc API, hãy kiểm tra định nghĩa mà tài liệu đó sử dụng thay vì chỉ dựa vào tên gọi.

### 3.3. Biểu diễn cạnh song song

Nếu chỉ ghi tập hợp các cặp đỉnh:

\[
\{\{A,B\},\{A,B\}\},
\]

hai phần tử trùng nhau sẽ bị hợp nhất vì tập hợp không chứa phần tử lặp. Do đó, đa đồ thị cần biểu diễn cạnh bằng định danh riêng, một danh sách có thể chứa lặp, hoặc một hàm đếm bội số.

Có thể dùng hàm bội số:

\[
m(u,v)=\text{số cạnh nối }u\text{ và }v.
\]

Với đa đồ thị không khuyên:

\[
m(u,u)=0,\qquad u\in V.
\]

Nếu \(m(A,B)=2\), điều đó có nghĩa có hai cạnh song song nối \(A\) và \(B\).

## 4. Đồ thị có khuyên và giả đồ thị

Một đồ thị cho phép khuyên có cạnh nối một đỉnh với chính nó. Nếu đồng thời cho phép cạnh song song, ta có giả đồ thị theo quy ước trong bài học này.

Ví dụ:

\[
V=\{A,B,C\}
\]

và các cạnh:

- \(e_1\) nối \(A\) với \(B\).
- \(e_2\) cũng nối \(A\) với \(B\).
- \(e_3\) nối \(B\) với \(C\).
- \(e_4\) là khuyên tại \(C\).

Đây là giả đồ thị vì có cạnh song song và có khuyên.

### 4.1. Khuyên có thể mô hình hóa điều gì?

Khuyên hữu ích khi quan hệ tự tham chiếu có ý nghĩa:

- Một trạng thái trong máy trạng thái có thao tác chuyển nhưng vẫn giữ nguyên trạng thái.
- Một dịch vụ gửi yêu cầu đến chính nó.
- Một nút trong sơ đồ phụ thuộc có quan hệ phụ thuộc trực tiếp với chính nó.
- Một đỉnh trong mạng tương tác có liên kết tự thân.

Tuy nhiên, không nên thêm khuyên chỉ vì dữ liệu có một bản ghi trùng tên. Phải xác định đó có thực sự là một quan hệ từ đối tượng đến chính nó hay chỉ là lỗi dữ liệu.

### 4.2. Mô tả bằng hàm bội số

Với giả đồ thị vô hướng, ta có thể dùng:

\[
m:V\times V\to\mathbb{N}_0
\]

với:

\[
m(u,v)=m(v,u).
\]

- Nếu \(u\ne v\), \(m(u,v)\) là số cạnh song song nối \(u\) và \(v\).
- Nếu \(u=v\), \(m(v,v)\) là số khuyên tại \(v\).

Đây là một mô hình toán học gọn, nhưng khi tính bậc và xây dựng ma trận kề phải nêu rõ cách tính khuyên.

## 5. Bậc của đỉnh

Trong đồ thị vô hướng, **bậc** của một đỉnh \(v\), ký hiệu \(\deg(v)\), là số đầu mút cạnh gắn với \(v\), tính theo số lần xuất hiện của đầu mút.

- Mỗi cạnh nối hai đỉnh khác nhau đóng góp 1 vào bậc của mỗi đầu mút.
- Mỗi khuyên đóng góp 2 vào bậc của đỉnh nơi khuyên gắn vào.
- Các cạnh song song được tính riêng từng cạnh.

Vì thế, bậc trong đa đồ thị và giả đồ thị phải tính cả bội số cạnh và số lần đầu mút xuất hiện.

### 5.1. Ví dụ tính bậc có cạnh song song và khuyên

Xét giả đồ thị có:

- Hai cạnh song song nối \(A\) và \(B\).
- Một cạnh nối \(B\) và \(C\).
- Một khuyên tại \(C\).

Khi đó:

\[
\deg(A)=2,
\]

vì có hai cạnh nối \(A\) với \(B\).

Đỉnh \(B\) có hai cạnh nối với \(A\) và một cạnh nối với \(C\):

\[
\deg(B)=3.
\]

Đỉnh \(C\) có một cạnh nối với \(B\), cộng thêm hai đầu mút của khuyên:

\[
\deg(C)=1+2=3.
\]

Tổng bậc:

\[
\deg(A)+\deg(B)+\deg(C)=2+3+3=8.
\]

Đồ thị có bốn cạnh, nên hai lần số cạnh là \(2\cdot4=8\). Kết quả phù hợp với định lý bắt tay.

### 5.2. Đỉnh cô lập và đỉnh treo

- **Đỉnh cô lập** là đỉnh có bậc bằng 0.
- **Đỉnh treo** (pendant vertex) là đỉnh có bậc bằng 1.

Trong đồ thị đơn, một đỉnh cô lập không có cạnh liên thuộc. Trong đa đồ thị, một đỉnh có nhiều cạnh song song thường có bậc lớn hơn 1. Trong giả đồ thị, chỉ một khuyên đã làm bậc đỉnh tăng thêm 2, nên đỉnh có khuyên không thể là đỉnh cô lập hoặc đỉnh treo theo định nghĩa bậc thông thường.

### 5.3. Định lý bắt tay

Với mọi đồ thị vô hướng hữu hạn, kể cả đa đồ thị và giả đồ thị nếu khuyên được tính bậc bằng 2:

\[
\boxed{
\sum_{v\in V}\deg(v)=2|E|.
}
\]

Ở đây \(|E|\) đếm từng cạnh riêng biệt, bao gồm mọi cạnh song song và mọi khuyên.

**Chứng minh.** Mỗi cạnh nối hai đỉnh khác nhau đóng góp 1 vào bậc của mỗi đầu mút, tổng cộng 2. Mỗi khuyên có hai đầu mút cùng gắn vào một đỉnh nên đóng góp 2 vào bậc đỉnh đó. Vì mọi cạnh đều đóng góp đúng 2 vào tổng bậc, tổng bậc bằng \(2|E|\).

Hệ quả quan trọng: tổng bậc của mọi đỉnh trong đồ thị vô hướng luôn là số chẵn.

### 5.4. Kiểm tra tính hợp lý của một dãy bậc

Nếu một đồ thị có các bậc được liệt kê là:

\[
2,3,3,
\]

tổng bậc bằng 8. Theo định lý bắt tay, số cạnh phải là:

\[
|E|=\frac82=4.
\]

Nếu một bảng dữ liệu ghi tổng bậc bằng 9 cho đồ thị vô hướng, ít nhất một trong các thông tin về bậc hoặc loại cạnh đang bị sai, hoặc quy ước tính bậc chưa nhất quán.

Định lý bắt tay là điều kiện cần để kiểm tra dữ liệu. Một dãy số có tổng chẵn chưa chắc đã là dãy bậc của một đồ thị thuộc loại đang xét.

## 6. Ma trận kề

Ma trận kề biểu diễn quan hệ giữa từng cặp đỉnh. Chọn thứ tự đỉnh \(v_1,\ldots,v_n\), ma trận kề \(A=[a_{ij}]\) có kích thước \(n\times n\).

### 6.1. Ma trận kề của đồ thị đơn

Với đồ thị đơn vô hướng:

\[
a_{ij}=
\begin{cases}
1,&\text{nếu có cạnh nối }v_i\text{ và }v_j,\\
0,&\text{nếu không có cạnh.}
\end{cases}
\]

Ma trận có các tính chất:

- Đối xứng: \(a_{ij}=a_{ji}\).
- Đường chéo chính bằng 0 vì không có khuyên.
- Mỗi phần tử chỉ là 0 hoặc 1 vì không có cạnh song song.

Ví dụ, đồ thị có đỉnh \(A,B,C\) và cạnh \(AB,BC\) có ma trận kề theo thứ tự \(A,B,C\):

\[
A=
\begin{bmatrix}
0&1&0\\
1&0&1\\
0&1&0
\end{bmatrix}.
\]

Tổng các phần tử trên hàng \(i\) bằng bậc của đỉnh \(v_i\).

### 6.2. Ma trận kề của đa đồ thị

Với đa đồ thị không khuyên, có thể đặt:

\[
a_{ij}=m(v_i,v_j),
\]

là số cạnh nối \(v_i\) với \(v_j\).

Ma trận vẫn đối xứng, đường chéo chính bằng 0, nhưng các phần tử có thể là số nguyên lớn hơn 1.

Ví dụ, nếu có hai cạnh nối \(A,B\) và ba cạnh nối \(B,C\):

\[
A=
\begin{bmatrix}
0&2&0\\
2&0&3\\
0&3&0
\end{bmatrix}.
\]

Tổng hàng tương ứng lần lượt là 2, 5 và 3, chính là các bậc của \(A,B,C\).

### 6.3. Ma trận kề khi có khuyên

Với giả đồ thị, cần quy ước cách ghi phần tử đường chéo. Trong bài học này, ta dùng quy ước:

\[
a_{ii}=2m(v_i,v_i),
\]

nghĩa là đường chéo ghi hai lần số khuyên tại đỉnh đó. Với \(i\ne j\), \(a_{ij}=m(v_i,v_j)\).

Quy ước này bảo đảm tổng hàng vẫn bằng bậc đỉnh:

\[
\deg(v_i)=\sum_{j=1}^{n}a_{ij}.
\]

Ví dụ, giả đồ thị có hai cạnh \(AB\), một cạnh \(BC\) và một khuyên tại \(C\) có ma trận:

\[
A=
\begin{bmatrix}
0&2&0\\
2&0&1\\
0&1&2
\end{bmatrix}.
\]

Tổng hàng là:

\[
\deg(A)=2,\quad\deg(B)=3,\quad\deg(C)=3.
\]

Một số tài liệu ghi số khuyên trên đường chéo một lần thay vì hai lần. Khi dùng quy ước đó, tổng hàng không trực tiếp bằng bậc đỉnh nếu không cộng thêm số khuyên một lần nữa. Vì vậy, phải đọc rõ quy ước ma trận trước khi suy ra bậc.

## 7. Danh sách cạnh và danh sách kề

Ma trận kề thuận tiện khi đồ thị dày hoặc cần kiểm tra nhanh quan hệ giữa hai đỉnh. Với đồ thị thưa hoặc có nhiều cạnh song song, danh sách thường tiết kiệm bộ nhớ hơn.

### 7.1. Danh sách cạnh

Danh sách cạnh lưu từng cạnh riêng biệt cùng hai đầu mút. Ví dụ:

~~~text
Vertices: A, B, C

Edges:
e1: A -- B
e2: A -- B
e3: B -- C
e4: C -- C
~~~

Danh sách này biểu diễn rõ hai cạnh song song \(e_1,e_2\) và khuyên \(e_4\) tại \(C\).

Với đa đồ thị, không được loại bỏ các dòng có cùng hai đầu mút nếu chúng đại diện cho những cạnh khác nhau.

### 7.2. Danh sách kề

Danh sách kề ghi các đỉnh kề với mỗi đỉnh. Để giữ được bội số cạnh, có thể liệt kê đỉnh kề lặp lại hoặc lưu cặp gồm đỉnh kề và số cạnh.

Ví dụ, với hai cạnh \(AB\), một cạnh \(BC\) và một khuyên tại \(C\), có thể ghi:

~~~text
A: B, B
B: A, A, C
C: B, C, C
~~~

Trong cách biểu diễn trên, khuyên tại \(C\) xuất hiện hai lần trong danh sách kề của \(C\), phù hợp với hai đầu mút của khuyên và cách tính bậc. Một triển khai khác có thể lưu mỗi cạnh bằng định danh và xử lý khuyên riêng; điều quan trọng là quy ước lưu trữ và phép tính bậc phải thống nhất.

### 7.3. So sánh chi phí lưu trữ

Gọi \(n=|V|\) là số đỉnh và \(m=|E|\) là số cạnh, trong đó \(m\) tính cả cạnh song song và khuyên.

| Biểu diễn | Bộ nhớ điển hình | Phù hợp khi |
|---|---:|---|
| Ma trận kề | \(O(n^2)\) | Đồ thị dày, cần kiểm tra cạnh nhanh |
| Danh sách cạnh | \(O(n+m)\) | Duyệt từng cạnh, giữ định danh cạnh |
| Danh sách kề | \(O(n+m)\) | Đồ thị thưa, duyệt các đỉnh kề |
| Ma trận liên thuộc | \(O(nm)\) | Phân tích quan hệ giữa đỉnh và cạnh |

Với đồ thị đơn, \(m\leq n(n-1)/2\). Với đa đồ thị không giới hạn bội số cạnh, \(m\) có thể lớn hơn nhiều so với \(n^2\), nên danh sách cạnh hoặc danh sách kề thường phù hợp hơn ma trận.

## 8. Ma trận liên thuộc

Ma trận liên thuộc biểu diễn mối quan hệ giữa đỉnh và cạnh. Với \(n\) đỉnh và \(m\) cạnh, ma trận có \(n\) hàng và \(m\) cột.

Trong đồ thị vô hướng:

- Một cạnh nối hai đỉnh khác nhau có hai giá trị 1 ở hai hàng đầu mút.
- Một khuyên có hai đầu mút cùng ở một đỉnh, nên theo quy ước liên thuộc đếm đầu mút, cột của khuyên có giá trị 2 ở hàng của đỉnh đó.
- Cạnh song song có các cột riêng, dù đầu mút giống nhau.

Ví dụ, đồ thị có các cạnh \(e_1=AB\), \(e_2=AB\), \(e_3=BC\), \(e_4=CC\). Ma trận liên thuộc là:

\[
M=
\begin{array}{c|cccc}
 &e_1&e_2&e_3&e_4\\
\hline
A&1&1&0&0\\
B&1&1&1&0\\
C&0&0&1&2
\end{array}.
\]

Tổng các phần tử trên hàng \(A,B,C\) lần lượt là 2, 3, 3, đúng bằng bậc của các đỉnh.

Ma trận liên thuộc giữ được danh tính từng cạnh song song. Đây là ưu điểm khi một ứng dụng cần phân biệt hai kết nối có cùng đầu mút nhưng có thuộc tính khác nhau.

## 9. Phân biệt ba loại đồ thị qua cùng một tập đỉnh

Xét \(V=\{A,B,C\}\).

| Loại | Các cạnh | Số cạnh | Bậc \((A,B,C)\) |
|---|---|---:|---|
| Đồ thị đơn | \(AB,BC\) | 2 | \((1,2,1)\) |
| Đa đồ thị không khuyên | \(AB,AB,BC\) | 3 | \((2,3,1)\) |
| Giả đồ thị | \(AB,AB,BC,CC\) | 4 | \((2,3,3)\) |

Trong dòng cuối, \(CC\) là một khuyên tại \(C\), đóng góp 2 vào bậc \(C\).

Số cạnh ở bảng luôn đếm từng cạnh riêng biệt. Không được chỉ đếm số cặp đỉnh khác nhau có kết nối, vì cách đó sẽ làm mất bội số cạnh.

### 9.1. Cùng dữ liệu, khác mô hình

Giả sử một hệ thống ghi nhận hai lần kết nối giữa máy chủ \(A\) và máy chủ \(B\).

- Nếu câu hỏi chỉ quan tâm hai máy có kết nối hay không, đồ thị đơn là đủ.
- Nếu cần biết có hai kênh kết nối độc lập, đa đồ thị giữ được thông tin.
- Nếu hệ thống có một kết nối tự thân từ máy chủ \(C\) về chính nó, cần mô hình cho phép khuyên.

Một mô hình tốt giữ đúng thông tin mà bài toán cần, đồng thời tránh thêm cấu trúc không có ý nghĩa trong miền ứng dụng.

## 10. Đồ thị có hướng và khuyên

Trong đồ thị có hướng, mỗi cạnh có hướng từ đỉnh nguồn đến đỉnh đích, thường gọi là cung hoặc cung có hướng:

\[
(u,v).
\]

Một khuyên có hướng tại \(v\) là cung \((v,v)\).

Đối với đồ thị có hướng:

- Bậc vào \(\deg^-(v)\) là số cung đi vào \(v\).
- Bậc ra \(\deg^+(v)\) là số cung đi ra \(v\).
- Một khuyên tại \(v\) đóng góp 1 vào bậc vào và 1 vào bậc ra.

Vì vậy tổng bậc vào và tổng bậc ra đều bằng số cung:

\[
\sum_{v\in V}\deg^-(v)=|E|,
\qquad
\sum_{v\in V}\deg^+(v)=|E|.
\]

Không áp dụng công thức tổng bậc vô hướng \(2|E|\) cho riêng bậc vào hoặc bậc ra của đồ thị có hướng. Nếu cộng cả bậc vào và bậc ra, mỗi cung được tính hai lần.

Ví dụ, trong mạng theo dõi yêu cầu dịch vụ, cung \(A\to B\) có thể biểu diễn \(A\) gọi \(B\). Hai cung \(A\to B\) và \(B\to A\) là hai hướng khác nhau; một khuyên \(A\to A\) biểu diễn lời gọi tự thân.

## 11. Ứng dụng và lựa chọn mô hình

### 11.1. Mạng máy tính

Đỉnh biểu diễn thiết bị, cạnh biểu diễn kết nối.

- Đồ thị đơn phù hợp nếu chỉ quan tâm có kết nối giữa hai thiết bị hay không.
- Đa đồ thị phù hợp nếu cần phân biệt nhiều đường truyền vật lý giữa cùng hai thiết bị.
- Khuyên có thể biểu diễn một kết nối nội bộ hoặc kiểm thử vòng lặp, nếu quan hệ đó có ý nghĩa trong hệ thống.

### 11.2. Mạng giao thông

Đỉnh có thể là giao lộ, cạnh là tuyến đường.

Hai giao lộ có thể nối bởi nhiều tuyến đường khác nhau. Nếu chỉ cần biết có tuyến trực tiếp, đồ thị đơn có thể đủ. Nếu cần phân biệt các tuyến đường, chi phí, chiều dài hoặc giới hạn tải, ta cần giữ các cạnh riêng hoặc dùng đồ thị có trọng số với định danh cạnh.

Khuyên chỉ phù hợp khi có tuyến xuất phát và kết thúc tại cùng một nút mà mô hình cần ghi nhận.

### 11.3. Mạng tương tác và phụ thuộc

Đỉnh biểu diễn dịch vụ, mô-đun hoặc thành phần. Cạnh biểu diễn lời gọi, phụ thuộc hay tương tác.

- Nhiều lời gọi giữa cùng hai thành phần có thể được gộp nếu chỉ quan tâm có phụ thuộc.
- Nếu cần đếm số loại kết nối hoặc số lời gọi, cạnh song song có ý nghĩa.
- Một thành phần phụ thuộc vào chính nó có thể được biểu diễn bằng khuyên.

Nếu quan hệ có hướng, phải dùng cung có hướng thay vì cạnh vô hướng.

### 11.4. Mô hình hóa dữ liệu

Trước khi chọn loại đồ thị, hãy trả lời:

1. Hai đối tượng có thể có nhiều quan hệ độc lập cùng loại không?
2. Một đối tượng có thể có quan hệ với chính nó không?
3. Quan hệ có đối xứng không?
4. Có cần lưu thuộc tính riêng cho từng quan hệ không?
5. Bài toán cần đếm số quan hệ, số cặp đối tượng có quan hệ, hay chỉ kiểm tra quan hệ tồn tại?

Câu trả lời quyết định nên dùng đồ thị đơn, đa đồ thị, giả đồ thị, đồ thị có hướng hay đồ thị có trọng số. Có thể kết hợp các đặc điểm: chẳng hạn một đa đồ thị có hướng có thể chứa nhiều cung cùng hướng và khuyên có hướng.

## 12. Quy trình kiểm tra một mô hình đồ thị

Khi xây dựng hoặc đọc dữ liệu đồ thị, thực hiện lần lượt:

1. **Liệt kê tập đỉnh.** Xác định mỗi đối tượng có một định danh duy nhất.
2. **Liệt kê từng cạnh.** Ghi hai đầu mút và định danh nếu cần phân biệt các cạnh.
3. **Kiểm tra khuyên.** Cạnh nào có hai đầu mút trùng nhau?
4. **Kiểm tra cạnh song song.** Có nhiều cạnh khác nhau cùng nối một cặp đỉnh không?
5. **Chọn loại đồ thị.** Dựa trên việc mô hình có cho phép khuyên, cạnh song song và hướng hay không.
6. **Tính bậc.** Cạnh thường đóng góp 1 tại mỗi đầu mút; khuyên vô hướng đóng góp 2 tại đỉnh của nó.
7. **Kiểm tra định lý bắt tay.** Với đồ thị vô hướng, tổng bậc phải bằng hai lần số cạnh.
8. **Chọn biểu diễn.** Dùng ma trận kề, danh sách kề, danh sách cạnh hoặc ma trận liên thuộc tùy thao tác chính.
9. **Kiểm tra tính nhất quán.** Đối chiếu số cạnh, ma trận và danh sách kề; bảo đảm không làm mất cạnh song song hoặc khuyên.

### 12.1. Ví dụ kiểm tra một dữ liệu đồ thị

Cho ba đỉnh \(A,B,C\) và các bản ghi cạnh:

~~~text
e1: A -- B
e2: A -- B
e3: B -- C
e4: C -- C
~~~

Ta xác định:

- Có hai cạnh song song giữa \(A\) và \(B\).
- Có một khuyên tại \(C\).
- Mô hình là giả đồ thị theo quy ước của bài học.
- Số cạnh là 4.
- Bậc các đỉnh là \(2,3,3\).
- Tổng bậc là 8, bằng \(2\cdot4\).

Nếu một chương trình trả về bậc \(C=2\), chương trình có thể đã bỏ qua cạnh \(BC\) hoặc chỉ tính khuyên một lần. Nếu tổng bậc không bằng 8, cần kiểm tra cách lưu cạnh song song và quy ước tính khuyên.

## 13. Những nhầm lẫn thường gặp

**Nhầm đồ thị đơn với đồ thị bất kỳ.** Đồ thị đơn không có khuyên và không có cạnh song song. Một mô hình có một trong hai đặc điểm đó không phải đồ thị đơn.

**Gộp cạnh song song thành một cạnh.** Điều này làm mất thông tin về số kết nối nếu bài toán cần phân biệt từng cạnh.

**Cho rằng hai cạnh cùng đầu mút là cùng một cạnh.** Trong đa đồ thị, mỗi cạnh có thể có định danh riêng và được tính riêng.

**Tính khuyên đóng góp 1 vào bậc.** Trong đồ thị vô hướng, khuyên có hai đầu mút gắn vào cùng đỉnh nên đóng góp 2.

**Đếm số cặp đỉnh thay cho số cạnh.** Một cặp đỉnh có thể có nhiều cạnh song song; số cặp có kết nối không nhất thiết bằng số cạnh.

**Dùng tập hợp các cặp đỉnh để lưu đa đồ thị.** Tập hợp loại bỏ phần tử trùng, nên không giữ được bội số cạnh. Hãy dùng danh sách cạnh có định danh hoặc hàm bội số.

**Dùng ma trận kề mà không nêu quy ước đường chéo.** Khi có khuyên, giá trị đường chéo có thể được ghi một lần hoặc hai lần. Phải xác định quy ước trước khi tính bậc từ tổng hàng.

**Áp dụng giới hạn \(\binom n2\) cho đa đồ thị.** Giới hạn này chỉ đúng với đồ thị đơn vô hướng. Nếu cho phép cạnh song song, số cạnh không bị giới hạn bởi số cặp đỉnh.

**Dùng định lý bắt tay cho đồ thị có hướng theo cách sai.** Với đồ thị có hướng, tổng bậc vào bằng số cung và tổng bậc ra cũng bằng số cung.

**Bỏ qua hướng của quan hệ.** Quan hệ “A gọi B” không nhất thiết đồng nghĩa “B gọi A”. Nếu hướng có ý nghĩa, cần đồ thị có hướng.

**Dùng khuyên để biểu diễn bản ghi trùng.** Bản ghi trùng có thể là dữ liệu lặp hoặc lỗi nhập liệu; chỉ dùng khuyên khi quan hệ tự thân thực sự có ý nghĩa.

## 14. Bài tập tự kiểm tra

**Bài 1 — Nhận diện loại đồ thị.** Một đồ thị vô hướng có các cạnh \(AB,BC,CD\). Đồ thị có phải đồ thị đơn không? Giải thích.

**Bài 2 — Cạnh song song.** Một mạng có hai kết nối độc lập giữa máy chủ \(A\) và \(B\), cùng một kết nối giữa \(B\) và \(C\). Nếu cần giữ thông tin từng kết nối, nên dùng loại đồ thị nào?

**Bài 3 — Nhận diện khuyên.** Một cạnh có hai đầu mút đều là \(C\). Cạnh đó được gọi là gì? Đồ thị có cạnh đó có phải đồ thị đơn không?

**Bài 4 — Tính bậc.** Một giả đồ thị có hai cạnh nối \(A,B\), một cạnh nối \(B,C\) và một khuyên tại \(C\). Tính bậc của \(A,B,C\).

**Bài 5 — Định lý bắt tay.** Với đồ thị ở bài 4, kiểm tra tổng bậc có bằng hai lần số cạnh không.

**Bài 6 — Số cạnh tối đa.** Đồ thị đơn có 7 đỉnh có tối đa bao nhiêu cạnh? Loại đồ thị nào đạt số cạnh tối đa?

**Bài 7 — Số đồ thị đơn.** Trên tập 4 đỉnh có nhãn cố định, có bao nhiêu đồ thị đơn vô hướng khác nhau?

**Bài 8 — Ma trận kề.** Viết ma trận kề của đồ thị đơn có thứ tự đỉnh \(A,B,C\) và cạnh \(AB,BC\).

**Bài 9 — Ma trận kề có bội số.** Một đa đồ thị không khuyên có hai cạnh nối \(A,B\), ba cạnh nối \(B,C\), không có cạnh nối \(A,C\). Viết ma trận kề theo thứ tự \(A,B,C\) và tính bậc từng đỉnh.

**Bài 10 — Khuyên trên đường chéo.** Theo quy ước của bài học, một khuyên tại \(C\) được ghi giá trị nào ở ô đường chéo \(a_{CC}\) của ma trận kề? Vì sao?

**Bài 11 — Dữ liệu danh sách cạnh.** Cho các cạnh \(e_1=AB,e_2=AB,e_3=BC,e_4=CC\). Xác định loại đồ thị, số cạnh và tổng bậc.

**Bài 12 — Chọn mô hình.** Nêu loại đồ thị phù hợp cho từng trường hợp:
- Mạng bạn bè đối xứng, chỉ cần biết hai người có kết nối hay không.
- Hai máy chủ có thể có nhiều đường truyền độc lập.
- Một dịch vụ có thể gọi chính nó.
- Quan hệ gọi dịch vụ có hướng và có thể gọi lặp nhiều lần.

**Đáp án gợi ý:**

1. Có. Không có khuyên và mỗi cặp đỉnh chỉ có tối đa một cạnh.
2. Đa đồ thị không khuyên; hai cạnh \(AB\) được lưu riêng.
3. Đó là khuyên tại \(C\). Đồ thị không phải đồ thị đơn.
4. \(\deg(A)=2\), \(\deg(B)=3\), \(\deg(C)=3\), vì khuyên đóng góp 2.
5. Tổng bậc \(2+3+3=8\). Có 4 cạnh nên \(2|E|=8\), hai vế bằng nhau.
6. \(\binom72=21\) cạnh; đồ thị đầy đủ \(K_7\) đạt cực đại.
7. Có \(2^{\binom42}=2^6=64\) đồ thị đơn.
8. \(\begin{bmatrix}0&1&0\\1&0&1\\0&1&0\end{bmatrix}\).
9. \(\begin{bmatrix}0&2&0\\2&0&3\\0&3&0\end{bmatrix}\); bậc lần lượt là 2, 5, 3.
10. Ghi 2, vì khuyên có hai đầu mút cùng gắn vào \(C\), và quy ước này làm tổng hàng bằng bậc.
11. Giả đồ thị; có 4 cạnh; bậc là \((2,3,3)\), tổng bậc 8.
12. Lần lượt: đồ thị đơn; đa đồ thị; giả đồ thị hoặc đồ thị có khuyên theo quy ước tài liệu; đa đồ thị có hướng cho các lời gọi có hướng và lặp.

## 15. Kết luận học tập

Đồ thị đơn chỉ cho phép tối đa một cạnh giữa hai đỉnh phân biệt và không có khuyên. Đa đồ thị giữ được nhiều cạnh song song giữa cùng một cặp đỉnh. Giả đồ thị theo quy ước của bài học cho phép cả cạnh song song lẫn khuyên. Do thuật ngữ có thể khác nhau giữa các tài liệu, luôn cần kiểm tra định nghĩa được sử dụng.

Trong đồ thị vô hướng, mỗi cạnh đóng góp hai vào tổng bậc: cạnh thường đóng góp một ở mỗi đầu mút, còn khuyên đóng góp hai tại cùng một đỉnh. Vì vậy định lý bắt tay vẫn đúng khi có cạnh song song và khuyên, miễn là mỗi khuyên được tính hai vào bậc.

Ma trận kề, danh sách cạnh, danh sách kề và ma trận liên thuộc đều có thể biểu diễn đồ thị, nhưng cách lưu phải giữ đúng bội số cạnh và quy ước khuyên. Khi mô hình hóa một mạng thực tế, hãy quyết định trước quan hệ có hướng hay không, có cho phép cạnh song song hay không và có ý nghĩa khi một đỉnh nối với chính nó hay không. Những quyết định đó giúp dữ liệu, phép đếm và thuật toán nhất quán.
