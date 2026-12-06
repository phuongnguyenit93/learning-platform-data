# Ma trận thưa, ma trận khối và ý nghĩa cấu trúc

Trong nhiều bài toán khoa học máy tính, ma trận có kích thước rất lớn nhưng phần lớn phần tử bằng 0. Ví dụ, một đồ thị có hàng triệu đỉnh thường chỉ có số cạnh nhỏ hơn rất nhiều so với bình phương số đỉnh; một hệ phương trình mô tả tương tác cục bộ cũng thường chỉ liên kết mỗi biến với một số ít biến khác. Lưu trữ và tính toán như thể mọi phần tử đều khác 0 sẽ lãng phí bộ nhớ và thời gian.

Một cách tổ chức khác là khai thác cấu trúc của ma trận. **Ma trận thưa** lưu chủ yếu các phần tử khác 0. **Ma trận khối** chia ma trận thành các vùng con để biểu diễn những nhóm biến hoặc nhóm quan hệ có ý nghĩa. Hai ý tưởng này giúp nhìn thấy cấu trúc của hệ tuyến tính, thiết kế phép toán hiệu quả và lựa chọn thuật toán phù hợp.

## 1. Ma trận thưa và mật độ phần tử khác 0

Ma trận \(A\in\mathbb{R}^{m\times n}\) được gọi là **ma trận thưa** (sparse matrix) khi phần lớn phần tử của nó bằng 0. Số phần tử khác 0 được ký hiệu:

\[
\operatorname{nnz}(A)
=|\{(i,j):a_{ij}\neq0\}|.
\]

Mật độ (density) của ma trận là tỷ lệ phần tử khác 0:

\[
\boxed{
\operatorname{density}(A)
=\frac{\operatorname{nnz}(A)}{mn}
}.
\]

Độ thưa (sparsity ratio) đôi khi được định nghĩa là \(1-\operatorname{density}(A)\). Cần nêu rõ quy ước khi dùng hai thuật ngữ này.

Ví dụ:

\[
A=
\begin{bmatrix}
0&5&0&0&0\\
0&0&0&2&0\\
7&0&0&0&0\\
0&0&0&0&9
\end{bmatrix}.
\]

Ma trận có 4 hàng, 5 cột và 4 phần tử khác 0. Vì vậy:

\[
\operatorname{density}(A)=\frac{4}{4\cdot5}=0.2.
\]

Chỉ 20% phần tử khác 0; 80% còn lại là số 0. Trong trường hợp này, lưu riêng bốn giá trị khác 0 cùng thông tin vị trí của chúng có thể tiết kiệm đáng kể bộ nhớ so với lưu toàn bộ 20 phần tử.

Không có một ngưỡng mật độ cố định để phân loại mọi ma trận là thưa hay dày. Quyết định biểu diễn còn phụ thuộc kích thước ma trận, kiểu chỉ số, kiểu dữ liệu, phần cứng và phép toán thường dùng.

## 2. Vì sao cần biểu diễn ma trận thưa?

Với ma trận dày \(m\times n\), lưu trữ trực tiếp cần \(O(mn)\) ô nhớ. Một phép nhân ma trận với vectơ:

\[
\mathbf{y}=A\mathbf{x}
\]

thường cần \(O(mn)\) phép nhân và cộng.

Nếu ma trận thưa có \(z=\operatorname{nnz}(A)\) phần tử khác 0, ta chỉ cần lưu các giá trị khác 0 cùng thông tin vị trí. Với các định dạng thưa phổ biến, bộ nhớ thường có dạng \(O(z+m)\) hoặc \(O(z+n)\), tùy cách tổ chức theo hàng hay cột. Phép nhân ma trận thưa với vectơ có thể thực hiện trong \(O(z)\) thời gian vì chỉ cần duyệt các phần tử khác 0, cộng thêm chi phí khởi tạo kết quả nếu tính riêng.

Ví dụ, nếu một ma trận \(100\,000\times100\,000\) chỉ có khoảng 500\,000 phần tử khác 0, lưu dày cần \(10^{10}\) phần tử, trong khi biểu diễn thưa chỉ cần lưu khoảng 500\,000 giá trị và các chỉ số liên quan. Chênh lệch này có thể quyết định liệu bài toán có thể chạy được trên bộ nhớ hiện có hay không.

Tuy vậy, ma trận thưa không phải lúc nào cũng nhanh hơn. Nếu ma trận gần như dày, chi phí lưu chỉ số và truy cập gián tiếp có thể lớn hơn lợi ích. Các phép nhân ma trận thưa với nhau còn có thể tạo ra nhiều phần tử khác 0 mới, hiện tượng gọi là **fill-in**. Vì vậy phải xét cấu trúc và phép toán cụ thể.

## 3. Biểu diễn COO: lưu tọa độ của phần tử khác 0

Định dạng **COO** (Coordinate format) lưu mỗi phần tử khác 0 dưới dạng bộ ba:

\[
(\text{hàng},\text{cột},\text{giá trị}).
\]

Với ma trận ví dụ ở trên, ta có:

| Hàng | Cột | Giá trị |
|---:|---:|---:|
| 0 | 1 | 5 |
| 1 | 3 | 2 |
| 2 | 0 | 7 |
| 3 | 4 | 9 |

Các chỉ số trong bảng dùng quy ước bắt đầu từ 0 như trong nhiều ngôn ngữ lập trình.

COO dễ tạo từ dữ liệu đầu vào vì mỗi phần tử chỉ cần ghi vị trí và giá trị. Nó cũng thuận tiện khi ghép dữ liệu từ nhiều nguồn hoặc xây dựng ma trận theo từng phần tử.

Nhược điểm là để truy cập nhanh một hàng hoặc một cột, thường phải tìm kiếm hoặc sắp xếp các bộ ba. Nếu dữ liệu có nhiều bộ ba trùng vị trí, thư viện có thể gộp chúng bằng cách cộng các giá trị; quy tắc này cần được hiểu rõ để tránh tạo dữ liệu không như mong muốn.

## 4. Biểu diễn CSR: nén theo hàng

Định dạng **CSR** (Compressed Sparse Row) lưu ma trận theo từng hàng bằng ba mảng:

- **data**: các giá trị khác 0.
- **indices**: chỉ số cột tương ứng với từng giá trị trong data.
- **indptr**: vị trí bắt đầu và kết thúc dữ liệu của mỗi hàng trong hai mảng trên.

Với ma trận ví dụ:

\[
A=
\begin{bmatrix}
0&5&0&0&0\\
0&0&0&2&0\\
7&0&0&0&0\\
0&0&0&0&9
\end{bmatrix},
\]

ta có thể biểu diễn:

\[
\begin{aligned}
\text{data}&=[5,2,7,9],\\
\text{indices}&=[1,3,0,4],\\
\text{indptr}&=[0,1,2,3,4].
\end{aligned}
\]

Mảng indptr có độ dài \(m+1\), bắt đầu từ 0 và kết thúc tại số phần tử khác 0. Các phần tử khác 0 của hàng \(i\) nằm trong đoạn:

\[
\text{data}[\text{indptr}[i]:\text{indptr}[i+1]].
\]

Các chỉ số cột tương ứng nằm trong cùng đoạn của indices.

Nếu một hàng không có phần tử khác 0, hai giá trị liên tiếp trong indptr bằng nhau. Ví dụ này không có hàng rỗng nên mỗi hàng có đúng một phần tử khác 0.

CSR đặc biệt phù hợp với:

- Duyệt từng hàng.
- Nhân ma trận với vectơ.
- Tính tổng hoặc xử lý các phần tử khác 0 theo hàng.
- Lưu ma trận thưa dùng trong các thuật toán lặp.

Việc chèn một phần tử mới vào giữa cấu trúc CSR thường tốn kém hơn COO vì có thể phải dịch chuyển dữ liệu và cập nhật con trỏ. Do đó, CSR thường được tạo sau giai đoạn xây dựng hoặc tiền xử lý.

## 5. Biểu diễn CSC: nén theo cột

Định dạng **CSC** (Compressed Sparse Column) tổ chức dữ liệu tương tự CSR nhưng theo cột:

- **data**: các giá trị khác 0.
- **indices**: chỉ số hàng tương ứng.
- **indptr**: vị trí bắt đầu và kết thúc dữ liệu của mỗi cột.

CSC có độ dài indptr bằng \(n+1\), trong đó \(n\) là số cột. Các phần tử khác 0 của cột \(j\) nằm trong:

\[
\text{data}[\text{indptr}[j]:\text{indptr}[j+1]].
\]

CSC phù hợp khi thuật toán thường duyệt hoặc xử lý từng cột, chẳng hạn truy cập các biến ảnh hưởng đến một phương trình hoặc thực hiện phép toán theo cột.

### So sánh các định dạng

| Định dạng | Cấu trúc | Thao tác thuận lợi | Hạn chế thường gặp |
|---|---|---|---|
| COO | Danh sách bộ ba hàng, cột, giá trị | Xây dựng và ghép dữ liệu | Truy cập hàng/cột riêng lẻ không thuận tiện |
| CSR | Nén theo hàng | Duyệt hàng, nhân ma trận với vectơ | Chèn/xóa phần tử khó |
| CSC | Nén theo cột | Duyệt cột, thao tác theo cột | Chèn/xóa phần tử khó |
| Dày | Lưu mọi phần tử | Truy cập trực tiếp, phép toán dày | Lãng phí khi phần lớn phần tử bằng 0 |

Không có định dạng thưa tốt nhất cho mọi bài toán. Cần chọn theo cách dữ liệu được tạo, cách truy cập và phép toán chủ đạo.

## 6. Nhân ma trận thưa với vectơ

Với \(A\in\mathbb{R}^{m\times n}\) và \(\mathbf{x}\in\mathbb{R}^n\), tích:

\[
\mathbf{y}=A\mathbf{x}
\]

có từng thành phần:

\[
y_i=\sum_{j=1}^{n}a_{ij}x_j.
\]

Nếu \(a_{ij}=0\), hạng tử đó không đóng góp vào tổng. Vì vậy chỉ cần duyệt các phần tử khác 0 của hàng \(i\).

Với CSR, thuật toán có thể viết:

~~~python
def csr_matvec(data, indices, indptr, x):
    row_count = len(indptr) - 1
    y = [0] * row_count

    for row in range(row_count):
        total = 0
        for pos in range(indptr[row], indptr[row + 1]):
            col = indices[pos]
            total += data[pos] * x[col]
        y[row] = total

    return y
~~~

Với ma trận ví dụ và \(\mathbf{x}=(x_1,x_2,x_3,x_4,x_5)^T\), ta thu được:

\[
A\mathbf{x}
=
\begin{bmatrix}
5x_2\\
2x_4\\
7x_1\\
9x_5
\end{bmatrix}.
\]

Mỗi phần tử khác 0 được xử lý một lần, nên thời gian là \(O(z+m)\) nếu tính cả việc khởi tạo vectơ kết quả, với \(z=\operatorname{nnz}(A)\). Bộ nhớ phụ cho kết quả là \(O(m)\).

## 7. Phép toán giữa các ma trận thưa

### Cộng hai ma trận

Với hai ma trận cùng kích thước:

\[
C=A+B,\qquad c_{ij}=a_{ij}+b_{ij}.
\]

Một phần tử của C có thể khác 0 nếu ít nhất một phần tử tương ứng của A hoặc B khác 0. Vì vậy:

\[
\operatorname{nnz}(C)
\leq\operatorname{nnz}(A)+\operatorname{nnz}(B).
\]

Đẳng thức không nhất thiết xảy ra vì hai phần tử khác 0 có thể triệt tiêu nhau khi cộng. Với CSR đã được sắp xếp chỉ số cột trong từng hàng, có thể trộn các danh sách phần tử của hai hàng tương tự thao tác trộn trong thuật toán merge.

### Nhân ma trận

Với \(A\in\mathbb{R}^{m\times k}\), \(B\in\mathbb{R}^{k\times n}\):

\[
C=AB,\qquad
c_{ij}=\sum_{\ell=1}^{k}a_{i\ell}b_{\ell j}.
\]

Một phần tử \(c_{ij}\) có thể khác 0 nếu tồn tại ít nhất một chỉ số \(\ell\) sao cho cả \(a_{i\ell}\) và \(b_{\ell j}\) khác 0. Vì vậy tích của hai ma trận thưa có thể trở nên dày hơn đầu vào.

Hiện tượng này gọi là **fill-in** (phát sinh phần tử khác 0). Nó đặc biệt quan trọng trong phân tích LU, Cholesky và giải hệ tuyến tính thưa. Thứ tự khử hoặc hoán vị hàng/cột có thể ảnh hưởng đáng kể đến lượng fill-in.

Không nên mặc định phép nhân hai ma trận thưa luôn có độ phức tạp \(O(\operatorname{nnz}(A)+\operatorname{nnz}(B))\). Chi phí phụ thuộc cấu trúc chỉ số, số tích đóng góp vào từng phần tử kết quả và lượng fill-in phát sinh.

## 8. Ma trận khối là gì?

**Ma trận khối** (block matrix) là ma trận được chia thành các vùng con hình chữ nhật gọi là khối. Mỗi khối tự nó là một ma trận. Ví dụ:

\[
A=
\begin{bmatrix}
A_{11}&A_{12}\\
A_{21}&A_{22}
\end{bmatrix}.
\]

Nếu \(A\) có \(m_1+m_2\) hàng và \(n_1+n_2\) cột, kích thước các khối phải tương thích:

- \(A_{11}\) có kích thước \(m_1\times n_1\).
- \(A_{12}\) có kích thước \(m_1\times n_2\).
- \(A_{21}\) có kích thước \(m_2\times n_1\).
- \(A_{22}\) có kích thước \(m_2\times n_2\).

Việc chia khối thường phản ánh nhóm biến, nhóm phương trình, thành phần hệ thống hoặc vùng dữ liệu có quan hệ riêng.

Ví dụ, trong mô hình nhiều thành phần, vectơ ẩn có thể được chia:

\[
\mathbf{x}=
\begin{bmatrix}
\mathbf{x}_1\\
\mathbf{x}_2
\end{bmatrix},
\qquad
\mathbf{b}=
\begin{bmatrix}
\mathbf{b}_1\\
\mathbf{b}_2
\end{bmatrix}.
\]

Khi đó hệ \(A\mathbf{x}=\mathbf{b}\) trở thành:

\[
\begin{cases}
A_{11}\mathbf{x}_1+A_{12}\mathbf{x}_2=\mathbf{b}_1,\\
A_{21}\mathbf{x}_1+A_{22}\mathbf{x}_2=\mathbf{b}_2.
\end{cases}
\]

Biểu diễn khối làm rõ thành phần nào của nghiệm ảnh hưởng đến nhóm phương trình nào.

## 9. Phép cộng và nhân ma trận khối

Phép cộng ma trận khối được thực hiện theo từng khối tương ứng khi các phân hoạch hàng và cột tương thích:

\[
\begin{bmatrix}
A_{11}&A_{12}\\
A_{21}&A_{22}
\end{bmatrix}
+
\begin{bmatrix}
B_{11}&B_{12}\\
B_{21}&B_{22}
\end{bmatrix}
=
\begin{bmatrix}
A_{11}+B_{11}&A_{12}+B_{12}\\
A_{21}+B_{21}&A_{22}+B_{22}
\end{bmatrix}.
\]

Với phép nhân, cách chia khối của số cột ma trận thứ nhất phải tương thích với cách chia khối của số hàng ma trận thứ hai. Khi điều kiện đó thỏa mãn:

\[
\begin{bmatrix}
A_{11}&A_{12}\\
A_{21}&A_{22}
\end{bmatrix}
\begin{bmatrix}
B_{11}&B_{12}\\
B_{21}&B_{22}
\end{bmatrix}
=
\begin{bmatrix}
A_{11}B_{11}+A_{12}B_{21}
&
A_{11}B_{12}+A_{12}B_{22}\\
A_{21}B_{11}+A_{22}B_{21}
&
A_{21}B_{12}+A_{22}B_{22}
\end{bmatrix}.
\]

Thứ tự nhân trong mỗi tích khối rất quan trọng. Nói chung \(AB\neq BA\), kể cả khi các kích thước cho phép thực hiện cả hai phép nhân.

## 10. Ma trận khối đường chéo

Một ma trận khối có dạng:

\[
A=
\begin{bmatrix}
A_1&0&\cdots&0\\
0&A_2&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&A_r
\end{bmatrix}
\]

được gọi là **ma trận khối đường chéo** (block diagonal matrix). Các khối ngoài đường chéo đều là ma trận không có kích thước phù hợp.

Nếu mỗi khối \(A_i\) là ma trận vuông, hệ:

\[
A\mathbf{x}=\mathbf{b}
\]

có thể tách thành các hệ độc lập:

\[
A_i\mathbf{x}_i=\mathbf{b}_i,\qquad i=1,\ldots,r.
\]

Nếu mọi \(A_i\) đều khả nghịch, A khả nghịch và:

\[
A^{-1}=
\begin{bmatrix}
A_1^{-1}&0&\cdots&0\\
0&A_2^{-1}&\cdots&0\\
\vdots&\vdots&\ddots&\vdots\\
0&0&\cdots&A_r^{-1}
\end{bmatrix}.
\]

Định thức của ma trận khối đường chéo bằng tích định thức các khối đường chéo:

\[
\det(A)=\prod_{i=1}^{r}\det(A_i).
\]

Ý nghĩa cấu trúc là các nhóm biến không tương tác với nhau trong hệ đang xét. Ta có thể giải từng khối riêng, song song hóa các phép tính hoặc lưu trữ từng khối độc lập.

## 11. Ma trận khối tam giác

Ma trận khối tam giác trên có dạng:

\[
A=
\begin{bmatrix}
A_{11}&A_{12}\\
0&A_{22}
\end{bmatrix}.
\]

Hệ \(A\mathbf{x}=\mathbf{b}\) tương đương:

\[
\begin{cases}
A_{11}\mathbf{x}_1+A_{12}\mathbf{x}_2=\mathbf{b}_1,\\
A_{22}\mathbf{x}_2=\mathbf{b}_2.
\end{cases}
\]

Nếu \(A_{22}\) khả nghịch, ta giải phương trình thứ hai để tìm \(\mathbf{x}_2\), rồi thay vào phương trình thứ nhất để tìm \(\mathbf{x}_1\), với điều kiện \(A_{11}\) cũng giải được theo yêu cầu của bài toán. Đây là cấu trúc của phép thế ngược trong giải hệ tam giác.

Với ma trận khối tam giác dưới, thứ tự giải thường đi từ khối trên xuống dưới, tương ứng phép thế xuôi.

Nếu các khối đường chéo vuông, định thức ma trận khối tam giác bằng tích định thức các khối đường chéo. Ma trận khả nghịch khi và chỉ khi tất cả các khối đường chéo đều khả nghịch.

## 12. Ma trận thưa theo khối

Một ma trận có thể thưa ở cấp phần tử và đồng thời có cấu trúc theo khối. **Ma trận thưa theo khối** (block sparse matrix) có nhiều khối con bằng 0, trong khi một số khối còn lại chứa nhiều phần tử khác 0.

Ví dụ:

\[
A=
\begin{bmatrix}
A_{11}&0&0\\
A_{21}&A_{22}&0\\
0&A_{32}&A_{33}
\end{bmatrix}.
\]

Ở đây chỉ một số vị trí khối được sử dụng. Mỗi khối có thể là ma trận dày nhỏ hoặc lại là ma trận thưa.

Biểu diễn theo khối có lợi khi:

- Các biến được nhóm tự nhiên theo đối tượng hoặc thành phần.
- Các tương tác chủ yếu diễn ra trong một nhóm hoặc giữa một số nhóm lân cận.
- Phép toán trên một khối có thể tận dụng thư viện ma trận dày tối ưu.
- Cấu trúc khối được giữ ổn định qua nhiều bước tính toán.

Tuy nhiên, chọn khối quá lớn có thể lưu nhiều số 0 bên trong khối; chọn khối quá nhỏ lại làm tăng chi phí lưu chỉ số và quản lý. Kích thước khối cần phù hợp với cấu trúc dữ liệu và phần cứng.

## 13. Ý nghĩa cấu trúc trong hệ tuyến tính

Ma trận không chỉ là một bảng số. Vị trí các phần tử khác 0 cho biết biến nào tham gia vào phương trình nào; cách nhóm khối cho biết các thành phần nào có quan hệ với nhau.

### Mô hình mạng

Ma trận kề của đồ thị biểu diễn kết nối giữa các đỉnh. Với đồ thị thưa, mỗi đỉnh chỉ có một số ít hàng xóm nên ma trận kề thường thưa. Ma trận Laplace của đồ thị vô hướng cũng thường thưa và có cấu trúc đối xứng.

### Mô hình vật lý và kỹ thuật

Trong phương pháp phần tử hữu hạn, các biến ở những nút gần nhau thường tương tác trực tiếp. Ma trận hệ số vì vậy có nhiều phần tử bằng 0 và có thể có cấu trúc dải hoặc theo khối.

### Hệ nhiều thành phần

Một mô hình có thể gồm nhiều nhóm biến như trạng thái của các máy chủ, bộ điều khiển và hàng đợi. Ma trận khối cho biết thành phần nào ảnh hưởng đến thành phần nào. Khối 0 biểu thị không có liên kết trực tiếp trong mô hình tuyến tính đang xét.

### Tính toán song song

Nếu ma trận khối đường chéo hoặc có nhiều vùng độc lập, các phép toán trên từng khối có thể được thực hiện song song. Với ma trận chỉ có cấu trúc thưa tổng quát, việc phân vùng dữ liệu cần hạn chế trao đổi giữa các bộ xử lý và cân bằng khối lượng công việc.

## 14. Phân tích hệ tuyến tính bằng cấu trúc khối

Xét hệ:

\[
\begin{bmatrix}
A_{11}&0\\
0&A_{22}
\end{bmatrix}
\begin{bmatrix}
\mathbf{x}_1\\
\mathbf{x}_2
\end{bmatrix}
=
\begin{bmatrix}
\mathbf{b}_1\\
\mathbf{b}_2
\end{bmatrix}.
\]

Hệ tương đương:

\[
A_{11}\mathbf{x}_1=\mathbf{b}_1,\qquad
A_{22}\mathbf{x}_2=\mathbf{b}_2.
\]

Nếu mỗi khối có kích thước nhỏ hơn nhiều so với toàn hệ, việc giải riêng có thể tiết kiệm bộ nhớ và thời gian. Nếu các khối độc lập, chúng cũng có thể được giải đồng thời.

Ngược lại, với ma trận khối:

\[
\begin{bmatrix}
A_{11}&A_{12}\\
A_{21}&A_{22}
\end{bmatrix},
\]

các khối ngoài đường chéo mô tả tương tác giữa hai nhóm biến. Nếu chúng khác 0, không thể tự ý giải hai nhóm độc lập.

Trong một số bài toán, nếu \(A_{11}\) khả nghịch, ta có thể dùng **bổ đề Schur** để giảm hệ khối. Khối Schur của \(A_{11}\) là:

\[
S=A_{22}-A_{21}A_{11}^{-1}A_{12}.
\]

Khi các điều kiện khả nghịch cần thiết được thỏa mãn, việc giải hệ có thể được tổ chức qua khối \(A_{11}\) và \(S\). Không nên tính nghịch đảo tường minh trong triển khai số; thay vào đó dùng phép giải hệ tuyến tính với \(A_{11}\) để tính các tích cần thiết. Cách tiếp cận này xuất hiện trong khử biến, mô hình ghép và phương pháp phân rã miền.

## 15. Ví dụ Python với ma trận thưa và ma trận khối

Đoạn mã sau minh họa phép nhân CSR với vectơ bằng ba mảng dữ liệu:

~~~python
data = [5, 2, 7, 9]
indices = [1, 3, 0, 4]
indptr = [0, 1, 2, 3, 4]
x = [10, 20, 30, 40, 50]

y = [0] * (len(indptr) - 1)
for row in range(len(y)):
    for pos in range(indptr[row], indptr[row + 1]):
        y[row] += data[pos] * x[indices[pos]]

print(y)  # [100, 80, 70, 450]
~~~

Ví dụ cho thấy chỉ bốn phần tử khác 0 được duyệt. Nếu lưu ma trận dày, thuật toán phải kiểm tra cả 20 vị trí.

Ma trận khối có thể được biểu diễn bằng các ma trận con. Ví dụ:

~~~python
A11 = [[2, 0], [0, 3]]
A12 = [[0, 0], [0, 0]]
A21 = [[0, 0], [0, 0]]
A22 = [[4, 1], [1, 2]]

# A is block diagonal: solve each diagonal block separately.
b1 = [6, 9]
b2 = [9, 8]

x1 = [b1[0] / 2, b1[1] / 3]
# A22 * x2 = b2 is a separate 2-by-2 system.
~~~

Đây là minh họa cách phân tách cấu trúc, chưa phải bộ giải tổng quát. Trong ứng dụng thực tế, nên dùng thuật toán giải hệ ổn định về số học thay vì chia trực tiếp trong trường hợp tổng quát.

## 16. Quy trình chọn cách biểu diễn

Khi thiết kế cấu trúc lưu trữ và thuật toán cho ma trận, có thể thực hiện:

1. **Xác định kích thước:** ghi số hàng \(m\), số cột \(n\) và số phần tử khác 0.
2. **Đo mật độ:** tính \(\operatorname{nnz}(A)/(mn)\).
3. **Xem mẫu phân bố số 0:** phần tử khác 0 tập trung theo hàng, theo cột, theo dải hay theo khối?
4. **Xác định phép toán chủ đạo:** nhân với vectơ, duyệt hàng, duyệt cột, cộng, nhân ma trận hay giải hệ?
5. **Chọn định dạng:** COO thuận tiện khi xây dựng; CSR thuận lợi cho hàng; CSC thuận lợi cho cột; ma trận dày phù hợp khi phần lớn phần tử khác 0.
6. **Tìm cấu trúc khối:** kiểm tra các nhóm biến và nhóm phương trình có thể phân vùng tự nhiên hay không.
7. **Đo hiệu năng thực tế:** so sánh thời gian, bộ nhớ và lượng fill-in trên dữ liệu đại diện.

Không nên chọn định dạng chỉ dựa trên tỷ lệ phần tử bằng 0. Cách truy cập và các phép toán tiếp theo có thể quan trọng hơn một con số mật độ đơn lẻ.

## 17. Lỗi thường gặp

- **Cho rằng ma trận thưa chỉ cần lưu giá trị:** cần lưu cả vị trí để biết giá trị thuộc hàng và cột nào.
- **Nhầm chỉ số hàng với chỉ số cột trong COO:** mỗi bộ ba phải giữ đúng thứ tự hàng, cột, giá trị theo quy ước định dạng.
- **Nhầm CSR với CSC:** CSR nén theo hàng; CSC nén theo cột.
- **Đọc sai mảng con trỏ:** trong CSR, hàng \(i\) dùng đoạn từ indptr[i] đến trước indptr[i+1].
- **Giả định ma trận nhân ma trận vẫn thưa:** phép nhân có thể tạo fill-in và làm kết quả dày hơn.
- **Cộng khối không tương thích:** phép cộng yêu cầu từng khối tương ứng có cùng kích thước.
- **Nhân khối không đúng phân hoạch:** số cột của từng khối ở ma trận trái phải khớp số hàng của khối tương ứng ở ma trận phải.
- **Coi khối bằng 0 là không có mọi ảnh hưởng gián tiếp:** khối 0 chỉ nói không có tương tác trực tiếp trong biểu diễn hiện tại; các nhóm vẫn có thể liên hệ qua những khối khác.
- **Tự ý tách hệ có khối ngoài đường chéo khác 0:** các nhóm biến khi đó có tương tác và không thể giải độc lập nếu chưa biến đổi hệ.
- **Chọn kích thước khối chỉ theo thói quen:** cần đo trên cấu trúc và phần cứng thực tế.

## 18. Bài tập tự kiểm tra

**Bài 1.** Một ma trận có kích thước \(100\times200\) và 1.000 phần tử khác 0. Tính mật độ phần tử khác 0.

**Đáp án:**

\[
\operatorname{density}(A)
=\frac{1000}{100\cdot200}
=0.05=5\%.
\]

**Bài 2.** Trong CSR, ma trận có 3 hàng và mảng indptr là [0, 2, 2, 5]. Mỗi hàng có bao nhiêu phần tử khác 0?

**Đáp án:** Hàng 0 có \(2-0=2\) phần tử; hàng 1 có \(2-2=0\) phần tử; hàng 2 có \(5-2=3\) phần tử.

**Bài 3.** Cho:

\[
A=
\begin{bmatrix}
0&4&0\\
2&0&0\\
0&0&5
\end{bmatrix},
\qquad
\mathbf{x}=
\begin{bmatrix}1\\2\\3\end{bmatrix}.
\]

Tính \(A\mathbf{x}\).

**Đáp án:**

\[
A\mathbf{x}
=
\begin{bmatrix}
4\cdot2\\
2\cdot1\\
5\cdot3
\end{bmatrix}
=
\begin{bmatrix}8\\2\\15\end{bmatrix}.
\]

**Bài 4.** Khi nào nên chọn CSR thay vì CSC?

**Đáp án:** Khi các phép toán thường duyệt theo hàng, chẳng hạn nhân ma trận với vectơ hoặc xử lý các phần tử khác 0 của từng phương trình. Nếu chủ yếu duyệt theo cột, CSC thường thuận tiện hơn.

**Bài 5.** Cho ma trận khối đường chéo:

\[
A=
\begin{bmatrix}
A_1&0\\
0&A_2
\end{bmatrix}.
\]

Nếu \(A_1,A_2\) đều khả nghịch, hãy mô tả nghiệm của \(A\mathbf{x}=\mathbf{b}\).

**Đáp án:** Chia \(\mathbf{x}=(\mathbf{x}_1^T,\mathbf{x}_2^T)^T\) và \(\mathbf{b}=(\mathbf{b}_1^T,\mathbf{b}_2^T)^T\). Giải độc lập:

\[
A_1\mathbf{x}_1=\mathbf{b}_1,\qquad
A_2\mathbf{x}_2=\mathbf{b}_2.
\]

Nghiệm toàn hệ là ghép hai nghiệm khối.

**Bài 6.** Vì sao phép nhân hai ma trận thưa có thể tạo ra ma trận dày?

**Đáp án:** Một phần tử \(c_{ij}\) có thể khác 0 nếu tồn tại một chỉ số trung gian \(\ell\) sao cho \(a_{i\ell}\) và \(b_{\ell j}\) đều khác 0. Nhiều đường kết hợp như vậy có thể tạo ra phần tử khác 0 ở nhiều vị trí, gây fill-in.

**Bài 7.** Một ma trận khối có dạng tam giác trên. Vì sao có thể giải hệ theo thứ tự từ khối cuối về khối đầu?

**Đáp án:** Khối dưới cùng chỉ phụ thuộc vào các biến trong khối cuối. Sau khi giải khối đó, thay nghiệm vào phương trình khối phía trên để giải tiếp. Đây là nguyên lý thế ngược mở rộng lên mức khối.

Ma trận thưa khai thác việc nhiều phần tử bằng 0 để tiết kiệm lưu trữ và phép tính. Ma trận khối khai thác cách các biến và phương trình được nhóm thành những thành phần có quan hệ rõ ràng. Khi hiểu đúng cấu trúc hàng, cột và khối, ta có thể chọn biểu diễn phù hợp, giảm chi phí tính toán và tổ chức việc giải hệ tuyến tính hiệu quả hơn.
