# Biểu diễn quan hệ bằng bảng, ma trận và đồ thị

Trong khoa học máy tính, nhiều dữ liệu mô tả mối liên hệ giữa các đối tượng: người dùng theo dõi người dùng khác, môn học có điều kiện tiên quyết, thành phố được nối với nhau bằng tuyến đường, hoặc một trạng thái có thể chuyển sang trạng thái khác. Những mối liên hệ này có thể được mô hình hóa bằng **quan hệ**. Khi tập đối tượng hữu hạn, ta có thể biểu diễn cùng một quan hệ bằng danh sách các cặp, bảng, ma trận Boolean hoặc đồ thị. Mỗi cách biểu diễn làm nổi bật một khía cạnh khác nhau và hỗ trợ những phép kiểm tra, thuật toán khác nhau.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh và toán rời rạc. Biết chuyển đổi giữa các cách biểu diễn giúp mô hình hóa cấu trúc dữ liệu, phân tích tính chất quan hệ và lựa chọn cách lưu trữ phù hợp cho thuật toán.

## 1. Quan hệ là tập hợp các cặp có thứ tự

Cho hai tập hợp \(A\) và \(B\). Tích Descartes của chúng là:

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
\]

Một **quan hệ hai ngôi từ \(A\) đến \(B\)** là một tập con của tích Descartes:

\[
R\subseteq A\times B.
\]

Nếu \((a,b)\in R\), ta nói \(a\) có quan hệ \(R\) với \(b\), và có thể viết \(aRb\). Vì cặp có thứ tự nên nói chung \((a,b)\neq(b,a)\). Quan hệ \(R\) có thể chứa một số cặp, tất cả các cặp hoặc không có cặp nào.

Ví dụ, \(A=\{1,2,3\}\), \(B=\{a,b,c\}\), và:

\[
R=\{(1,a),(1,c),(2,b),(3,a)\}.
\]

Ta có \(1Ra\), \(1Rc\), \(2Rb\), \(3Ra\), nhưng \(2Ra\) không đúng vì \((2,a)\notin R\).

Khi \(A=B\), \(R\subseteq A\times A\) được gọi là quan hệ trên \(A\). Những khái niệm như phản xạ, đối xứng, phản đối xứng và bắc cầu thường được dùng để mô tả loại quan hệ này.

## 2. Biểu diễn bằng danh sách cặp và bảng

Cách trực tiếp nhất là liệt kê tất cả các cặp thuộc quan hệ. Với ví dụ trên:

| Phần tử thuộc \(A\) | Phần tử liên hệ thuộc \(B\) |
|---|---|
| \(1\) | \(a\) |
| \(1\) | \(c\) |
| \(2\) | \(b\) |
| \(3\) | \(a\) |

Mỗi dòng biểu diễn một cặp có thứ tự. Một phần tử ở cột thứ nhất có thể xuất hiện nhiều lần nếu nó liên hệ với nhiều phần tử ở tập thứ hai. Tương tự, một phần tử ở cột thứ hai có thể được nhiều phần tử khác liên hệ đến.

Một cách trình bày khác là bảng hai chiều, trong đó hàng đại diện cho phần tử của \(A\), cột đại diện cho phần tử của \(B\), và ô giao nhau đánh dấu quan hệ có tồn tại hay không:

| \(A\backslash B\) | \(a\) | \(b\) | \(c\) |
|---|---:|---:|---:|
| \(1\) | Có | Không | Có |
| \(2\) | Không | Có | Không |
| \(3\) | Có | Không | Không |

Bảng này thuận tiện khi muốn tra cứu một cặp cụ thể hoặc giải thích dữ liệu cho người đọc. Tuy nhiên, nếu số phần tử của hai tập lớn, bảng có thể có rất nhiều ô trống. Khi đó, danh sách các cặp hoặc cấu trúc lưu trữ thưa có thể tiết kiệm hơn.

## 3. Biểu diễn bằng ma trận Boolean

Giả sử hai tập hữu hạn được liệt kê theo thứ tự:

\[
A=\{a_1,a_2,\ldots,a_m\},\qquad
B=\{b_1,b_2,\ldots,b_n\}.
\]

**Ma trận quan hệ** \(M_R\) là ma trận Boolean kích thước \(m\times n\), được định nghĩa:

\[
(M_R)_{ij}=
\begin{cases}
1,&(a_i,b_j)\in R,\\
0,&(a_i,b_j)\notin R.
\end{cases}
\]

Quy ước hàng ứng với phần tử của \(A\), cột ứng với phần tử của \(B\). Giá trị \(1\) cho biết quan hệ tồn tại; giá trị \(0\) cho biết quan hệ không tồn tại.

Với:

\[
A=\{1,2,3\},\quad B=\{a,b,c\},
\]

\[
R=\{(1,a),(1,c),(2,b),(3,a)\},
\]

ma trận quan hệ là:

\[
M_R=
\begin{bmatrix}
1&0&1\\
0&1&0\\
1&0&0
\end{bmatrix}.
\]

Ví dụ, phần tử ở hàng thứ nhất, cột thứ ba là \(1\), vì \((1,c)\in R\). Phần tử ở hàng thứ hai, cột thứ nhất là \(0\), vì \((2,a)\notin R\).

### Quan hệ trên cùng một tập

Nếu \(R\) là quan hệ trên tập \(A=\{1,2,3\}\), ma trận quan hệ là ma trận vuông \(3\times3\). Xét quan hệ “nhỏ hơn hoặc bằng”:

\[
R=\{(1,1),(1,2),(1,3),(2,2),(2,3),(3,3)\}.
\]

Ma trận tương ứng:

\[
M_R=
\begin{bmatrix}
1&1&1\\
0&1&1\\
0&0&1
\end{bmatrix}.
\]

Ma trận vuông giúp quan sát một số tính chất quan hệ. Chẳng hạn, các phần tử trên đường chéo chính đều bằng \(1\), cho biết mỗi phần tử liên hệ với chính nó.

### Ưu điểm và giới hạn

- Tra cứu một cặp \((a_i,b_j)\) rất nhanh nếu ma trận đã được lưu theo chỉ số: chỉ cần đọc một ô.
- Ma trận có dạng cố định, thuận tiện cho phép toán đại số Boolean và xử lý song song.
- Nếu quan hệ thưa, phần lớn ô bằng \(0\), lưu toàn bộ ma trận có thể lãng phí bộ nhớ.
- Muốn diễn giải hàng và cột, phải giữ đúng thứ tự liệt kê phần tử của hai tập. Đổi thứ tự tập mà không đổi chỉ số sẽ làm sai ý nghĩa ma trận.

## 4. Biểu diễn bằng đồ thị

Đồ thị mô tả quan hệ bằng các đỉnh và cạnh. Cách vẽ phụ thuộc quan hệ được xác định trên một tập hay giữa hai tập.

### Quan hệ trên một tập: đồ thị có hướng

Với quan hệ \(R\subseteq A\times A\), ta tạo đồ thị có hướng:

- Mỗi phần tử của \(A\) là một đỉnh.
- Có cung từ \(a\) đến \(b\) khi và chỉ khi \((a,b)\in R\).
- Nếu \((a,a)\in R\), đỉnh \(a\) có một khuyên (cạnh đi từ đỉnh về chính nó).

Với quan hệ \(\leq\) trên \(A=\{1,2,3\}\), các cung gồm:

\[
1\to1,\ 1\to2,\ 1\to3,\ 2\to2,\ 2\to3,\ 3\to3.
\]

Các cung này cho thấy chiều của quan hệ: \(1\leq2\) không đồng nghĩa \(2\leq1\). Đồ thị có hướng giữ được thông tin thứ tự của cặp.

### Quan hệ giữa hai tập: đồ thị hai phía

Với \(R\subseteq A\times B\), có thể dùng **đồ thị hai phía**:

- Chia đỉnh thành hai nhóm rời nhau: một nhóm cho \(A\), một nhóm cho \(B\).
- Mỗi cặp \((a,b)\in R\) tạo một cạnh nối đỉnh \(a\) ở nhóm \(A\) với đỉnh \(b\) ở nhóm \(B\).

Với quan hệ sinh viên đăng ký môn học, các đỉnh phía trái là sinh viên, phía phải là môn học. Cạnh nối một sinh viên với môn học khi sinh viên đã đăng ký môn đó. Đồ thị này không cần hướng nếu chỉ mô tả việc đăng ký; nếu muốn phân biệt vai trò nguồn và đích, có thể dùng cung từ sinh viên đến môn học.

## 5. Một quan hệ qua cả ba cách biểu diễn

Xét tập:

\[
A=\{1,2,3\}
\]

và quan hệ \(R\) được định nghĩa bởi \(xRy\) khi \(x\leq y\). Ta có thể biểu diễn cùng một quan hệ theo ba cách.

**Danh sách cặp:**

\[
R=\{(1,1),(1,2),(1,3),(2,2),(2,3),(3,3)\}.
\]

**Ma trận quan hệ:**

\[
M_R=
\begin{bmatrix}
1&1&1\\
0&1&1\\
0&0&1
\end{bmatrix}.
\]

**Đồ thị có hướng:** ba đỉnh \(1,2,3\), mỗi đỉnh có khuyên; ngoài ra có cung \(1\to2\), \(1\to3\), \(2\to3\).

Từ danh sách cặp, ta điền ma trận bằng cách đặt \(1\) tại ô ứng với từng cặp và \(0\) ở những ô còn lại. Từ ma trận, ta vẽ cung cho từng ô có giá trị \(1\). Ngược lại, mỗi cung trong đồ thị cho ta một cặp của quan hệ. Ba cách biểu diễn chứa cùng thông tin; chúng chỉ khác cách tổ chức và hiển thị.

## 6. Nhận biết tính chất quan hệ từ ma trận và đồ thị

Với quan hệ \(R\) trên một tập \(A\), một số tính chất có thể quan sát trực tiếp trên ma trận vuông hoặc đồ thị có hướng.

### Phản xạ

Quan hệ \(R\) **phản xạ** nếu:

\[
\forall a\in A,\ (a,a)\in R.
\]

- Trong ma trận: mọi phần tử trên đường chéo chính đều bằng \(1\).
- Trong đồ thị: mỗi đỉnh đều có khuyên.

### Phi phản xạ

Quan hệ \(R\) **phi phản xạ** nếu:

\[
\forall a\in A,\ (a,a)\notin R.
\]

- Trong ma trận: mọi phần tử trên đường chéo chính đều bằng \(0\).
- Trong đồ thị: không có đỉnh nào có khuyên.

### Đối xứng

Quan hệ \(R\) **đối xứng** nếu:

\[
\forall a,b\in A,\ aRb\Rightarrow bRa.
\]

- Trong ma trận: \(M_R=M_R^T\), tức ma trận bằng ma trận chuyển vị.
- Trong đồ thị: mỗi cung \(a\to b\) phải có cung ngược \(b\to a\).

### Phản đối xứng

Quan hệ \(R\) **phản đối xứng** nếu:

\[
\forall a,b\in A,\ (aRb\land bRa)\Rightarrow a=b.
\]

- Trong ma trận: với hai chỉ số khác nhau \(i\neq j\), không thể đồng thời có \(M_{ij}=1\) và \(M_{ji}=1\).
- Trong đồ thị: giữa hai đỉnh khác nhau không có đồng thời hai cung ngược chiều.

Phản đối xứng không có nghĩa là không có cung ngược chiều trong mọi trường hợp; điều kiện cho phép cặp \((a,a)\) vì hai phần tử khi đó bằng nhau.

### Bắc cầu

Quan hệ \(R\) **bắc cầu** nếu:

\[
\forall a,b,c\in A,\ (aRb\land bRc)\Rightarrow aRc.
\]

- Trong đồ thị: nếu có cung \(a\to b\) và \(b\to c\), phải có cung \(a\to c\).
- Trong ma trận: nếu \(M_{ij}=1\) và \(M_{jk}=1\), thì \(M_{ik}\) phải bằng \(1\), với mọi \(i,j,k\).

Với quan hệ \(\leq\) ở ví dụ trước, ta thấy nếu \(1\to2\) và \(2\to3\) thì cũng có \(1\to3\). Ma trận và đồ thị đều thể hiện tính bắc cầu này.

### Quan hệ tương đương và quan hệ thứ tự bộ phận

Một quan hệ tương đương là quan hệ phản xạ, đối xứng và bắc cầu. Một quan hệ thứ tự bộ phận là quan hệ phản xạ, phản đối xứng và bắc cầu. Khi cần phân loại quan hệ, hãy kiểm tra đúng các tính chất trên; không thể suy ra một tính chất chỉ từ hình dạng tổng quát của đồ thị.

## 7. Các phép toán ma trận liên quan đến quan hệ

Ma trận Boolean cho phép chuyển một số phép toán quan hệ thành phép toán trên ma trận.

### Quan hệ ngược

Quan hệ ngược của \(R\subseteq A\times B\) là:

\[
R^{-1}=\{(b,a)\mid(a,b)\in R\}\subseteq B\times A.
\]

Ma trận của quan hệ ngược là ma trận chuyển vị:

\[
M_{R^{-1}}=M_R^T.
\]

Việc chuyển vị đổi vai trò hàng và cột, tương ứng với việc đảo chiều mỗi cặp.

### Hợp và giao

Nếu hai quan hệ \(R,S\) cùng có tập nguồn, tập đích và cùng thứ tự liệt kê phần tử, ma trận của hợp và giao được tính theo từng ô:

\[
\begin{aligned}
M_{R\cup S}&=M_R\lor M_S,\\
M_{R\cap S}&=M_R\land M_S.
\end{aligned}
\]

Ở đây \(\lor\) và \(\land\) là phép OR và AND Boolean trên từng cặp ô tương ứng.

### Hợp thành quan hệ

Cho \(R\subseteq A\times B\) và \(S\subseteq B\times C\). Hợp thành \(S\circ R\) được định nghĩa:

\[
S\circ R=
\{(a,c)\mid \exists b\in B:\ aRb\land bSc\}.
\]

Nếu \(M_R\) có kích thước \(m\times n\) và \(M_S\) có kích thước \(n\times p\), ma trận của hợp thành được tính bằng **tích Boolean**:

\[
(M_{S\circ R})_{ik}
=\bigvee_{j=1}^{n}
\big((M_R)_{ij}\land(M_S)_{jk}\big).
\]

Nói cách khác, ô \((i,k)\) bằng \(1\) nếu tồn tại ít nhất một chỉ số trung gian \(j\) sao cho cả hai quan hệ nối được qua \(b_j\). Phép OR thay cho phép cộng và phép AND thay cho phép nhân số học thông thường.

Với quan hệ \(R\) trên một tập, hợp thành \(R\circ R\) mô tả các cặp có một đường đi gồm hai cung. Điều này hữu ích khi nghiên cứu đường đi, khả năng đạt tới và bao đóng bắc cầu.

## 8. Ma trận kề và khả năng đạt tới

Khi quan hệ được biểu diễn bằng đồ thị có hướng trên tập \(A\), ma trận quan hệ cũng chính là **ma trận kề** của đồ thị theo quy ước hàng là đỉnh xuất phát, cột là đỉnh đích:

\[
M_{ij}=1\iff \text{có cung }a_i\to a_j.
\]

Ma trận kề hỗ trợ kiểm tra trực tiếp cung giữa hai đỉnh. Tích Boolean của ma trận với chính nó cho biết có đường đi độ dài hai giữa các cặp đỉnh hay không. Để xác định khả năng đạt tới, ta có thể lấy hợp Boolean của ma trận kề, các lũy thừa Boolean tiếp theo và tiếp tục cho đến khi không còn ô nào thay đổi. Kết quả đánh dấu các cặp đỉnh có đường đi độ dài dương nối chúng.

Trong bài toán mạng xã hội, một cung \(u\to v\) có thể biểu diễn việc \(u\) theo dõi \(v\). Quan hệ theo dõi thường không đối xứng: \(u\) theo dõi \(v\) không bắt buộc \(v\) theo dõi lại \(u\). Ma trận kề hoặc danh sách kề giúp tìm người mà một tài khoản đang theo dõi, và các thuật toán trên đồ thị có thể tìm những tài khoản có thể tiếp cận qua nhiều bước.

Với đồ thị thưa, **danh sách kề** thường tiết kiệm bộ nhớ hơn ma trận kề. Nếu có \(n\) đỉnh và \(m\) cung, danh sách kề thường cần không gian tỷ lệ \(O(n+m)\), trong khi ma trận kề cần \(O(n^2)\). Ma trận có lợi khi đồ thị dày hoặc cần kiểm tra cung rất thường xuyên.

## 9. Chọn cách biểu diễn phù hợp

| Cách biểu diễn | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|
| Danh sách cặp | Quan hệ thưa, cần liệt kê chính xác các cặp tồn tại | Tra cứu một cặp có thể phải tìm kiếm nếu không có chỉ mục |
| Bảng hai chiều | Muốn trình bày, đối chiếu hoặc tra cứu trực quan với tập nhỏ | Bảng lớn có nhiều ô trống |
| Ma trận Boolean | Tập hữu hạn có thứ tự rõ, cần kiểm tra cặp nhanh hoặc thực hiện phép toán Boolean | Cần \(m\times n\) ô; phải giữ đúng thứ tự hàng và cột |
| Đồ thị có hướng | Quan hệ trên một tập, cần nhìn luồng liên kết hoặc đường đi | Đồ thị lớn có thể khó quan sát trực tiếp |
| Đồ thị hai phía | Quan hệ giữa hai loại đối tượng khác nhau | Cần phân biệt hai nhóm đỉnh |

Không có một cách biểu diễn tốt nhất cho mọi bài toán. Việc lựa chọn phụ thuộc vào số lượng phần tử, mật độ quan hệ, thao tác cần thực hiện và nhu cầu trình bày.

## 10. Quy trình chuyển đổi giữa các biểu diễn

Khi được giao một quan hệ hữu hạn, có thể thực hiện theo trình tự:

1. Xác định tập nguồn \(A\), tập đích \(B\), và thứ tự liệt kê phần tử của mỗi tập.
2. Viết quan hệ dưới dạng tập các cặp có thứ tự.
3. Lập bảng hai chiều; đánh dấu ô tương ứng với từng cặp thuộc quan hệ.
4. Chuyển bảng thành ma trận bằng cách thay “có” bằng \(1\), “không” bằng \(0\).
5. Nếu \(A=B\), vẽ một đỉnh cho mỗi phần tử và một cung cho mỗi cặp. Nếu \(A\neq B\), cân nhắc đồ thị hai phía.
6. Kiểm tra lại một số cặp có và không thuộc quan hệ để chắc chắn chiều hàng/cột và chiều cung không bị đảo.
7. Dựa trên ma trận hoặc đồ thị để kiểm tra các tính chất cần quan tâm.

## 11. Những lỗi thường gặp

- **Đảo cặp có thứ tự:** từ \((a,b)\in R\) không thể tự suy ra \((b,a)\in R\).
- **Đổi quy ước hàng và cột giữa chừng:** nếu hàng là phần tử nguồn, cột phải là phần tử đích trong toàn bộ ma trận.
- **Quên cặp trên đường chéo:** với quan hệ trên một tập, \((a,a)\) có thể thuộc quan hệ và phải được biểu diễn bằng phần tử đường chéo hoặc khuyên.
- **Nhầm ma trận đối xứng với phản đối xứng:** ma trận đối xứng thể hiện quan hệ đối xứng; phản đối xứng yêu cầu không có hai chiều giữa hai phần tử khác nhau.
- **Coi một đường đi là một cung:** trong quan hệ bắc cầu, nếu có đường đi dài hai thì phải có cung trực tiếp giữa hai đầu; chỉ có đường đi chưa đủ để khẳng định cặp đầu cuối thuộc quan hệ.
- **Bỏ qua tập đích khi lấy phần bù hoặc lập ma trận:** với quan hệ giữa hai tập khác nhau, số hàng và cột có thể khác nhau.

## 12. Bài tập tự kiểm tra

Cho \(A=\{1,2,3\}\) và quan hệ:

\[
R=\{(1,1),(1,2),(2,1),(2,2),(3,3)\}.
\]

**Bài 1.** Viết ma trận quan hệ \(M_R\) theo thứ tự phần tử \(1,2,3\) cho cả hàng và cột.

**Bài 2.** Mô tả đồ thị có hướng của \(R\), bao gồm các khuyên và cung giữa những đỉnh khác nhau.

**Bài 3.** Quan hệ \(R\) có phản xạ không? Có đối xứng không? Có phản đối xứng không?

**Bài 4.** Quan hệ \(R\) có bắc cầu không? Kiểm tra các cặp cung nối tiếp và đối chiếu với cung trực tiếp.

**Bài 5.** Cho \(B=\{a,b\}\) và \(S=\{(1,a),(2,a),(2,b),(3,b)\}\subseteq A\times B\). Viết ma trận của \(S\) theo thứ tự hàng \(1,2,3\) và cột \(a,b\).

### Đáp án gợi ý

1. \[
M_R=
\begin{bmatrix}
1&1&0\\
1&1&0\\
0&0&1
\end{bmatrix}.
\]
2. Có khuyên tại cả ba đỉnh; giữa hai đỉnh \(1\) và \(2\) có hai cung \(1\to2\) và \(2\to1\); không có cung nối đỉnh \(3\) với hai đỉnh còn lại.
3. Phản xạ: có, vì cả ba cặp \((1,1),(2,2),(3,3)\) đều thuộc \(R\). Đối xứng: có, vì \((1,2)\) đi kèm \((2,1)\), các cặp trên đường chéo tự đảo. Phản đối xứng: không, vì \(1\neq2\) nhưng cả \(1R2\) và \(2R1\) đều đúng.
4. Có. Các cung nối tiếp khác nhau chỉ xuất hiện trong nhóm đỉnh \(1,2\); mọi cặp đầu cuối cần thiết đều có cung tương ứng, còn các khuyên không tạo ra cặp thiếu. Do đó \(R\) bắc cầu.
5. \[
M_S=
\begin{bmatrix}
1&0\\
1&1\\
0&1
\end{bmatrix}.
\]

## Kết luận

Một quan hệ là tập các cặp có thứ tự và có thể được biểu diễn bằng danh sách cặp, bảng hai chiều, ma trận Boolean hoặc đồ thị. Danh sách và bảng làm rõ từng liên kết; ma trận hỗ trợ tra cứu và phép toán Boolean; đồ thị cho thấy cấu trúc liên kết, chiều và đường đi. Với quan hệ trên một tập, đường chéo ma trận và các cung trong đồ thị giúp nhận biết phản xạ, đối xứng, phản đối xứng và bắc cầu. Chọn đúng biểu diễn giúp mô hình hóa quan hệ chính xác và triển khai thuật toán phù hợp với dữ liệu.
