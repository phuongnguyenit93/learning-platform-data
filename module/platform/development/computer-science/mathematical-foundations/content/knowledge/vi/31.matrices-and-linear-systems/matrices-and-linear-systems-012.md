# Ma trận thưa, ma trận khối và ý nghĩa cấu trúc

Một ma trận không chỉ là một bảng số. Vị trí các phần tử bằng 0 có thể cho biết những đối tượng nào không tương tác; cách chia thành khối có thể cho biết những nhóm biến hoặc thành phần nào thuộc cùng một hệ con. Nếu khai thác được các cấu trúc này, chương trình có thể lưu ít dữ liệu hơn, tránh nhiều phép tính và giải thích mô hình rõ hơn.

Bài học phân biệt ma trận thưa với cách lưu thưa, xây dựng các định dạng COO và CSR, rồi trình bày phép tính theo khối và tác động của cấu trúc đến hệ tuyến tính. Các đánh giá chi phí luôn đi kèm giả thiết về biểu diễn và số phần tử được lưu.

## 1. Thưa nghĩa là gì?

Với \(A\in\mathbb R^{m\times n}\), đặt:

\[
\operatorname{nnz}(A)
=|\{(i,j):a_{ij}\ne0\}|.
\]

Đây là số phần tử khác không của ma trận. Mật độ là:

\[
\rho(A)=\frac{\operatorname{nnz}(A)}{mn}.
\]

Một ma trận được gọi là thưa khi số phần tử khác không đủ ít để việc khai thác các số 0 có ý nghĩa với bài toán và cách cài đặt. Không có một ngưỡng mật độ duy nhất thích hợp cho mọi kích thước, kiểu dữ liệu và phần cứng.

Ví dụ:

\[
A=\begin{pmatrix}
10&0&0&2&0\\
0&0&0&0&0\\
0&3&0&0&0\\
0&0&-1&0&4
\end{pmatrix}
\in\mathbb R^{4\times5}.
\]

Ta có \(\operatorname{nnz}(A)=5\) trong tổng số 20 vị trí, nên mật độ bằng \(1/4\). Với ma trận nhỏ này, chi phí lưu chỉ số có thể đáng kể. Với ma trận rất lớn có số phần tử khác không tăng tuyến tính theo số hàng, lưu toàn bộ bảng có thể tốn hơn rất nhiều.

Thưa nói về số lượng và vị trí phần tử khác không, không nói các giá trị đó nhỏ. Một ma trận chứa nhiều số rất nhỏ nhưng khác 0 vẫn là ma trận đặc theo định nghĩa chính xác.

## 2. Cấu trúc thưa xuất hiện từ đâu?

Nhiều mô hình có tương tác cục bộ: mỗi đối tượng chỉ liên hệ với một số ít đối tượng khác.

- Trong đồ thị, mỗi đỉnh có thể chỉ nối với vài đỉnh trong tổng số rất nhiều đỉnh.
- Trong mô hình mạng hay mạch, một phương trình thường chỉ chứa những biến liên quan trực tiếp.
- Trong lưới tính toán, một ô có thể chỉ tương tác với các ô lân cận.
- Trong biểu diễn đặc trưng, một đối tượng có thể chỉ kích hoạt một số ít đặc trưng.

Mỗi phần tử 0 biểu thị không có đóng góp trực tiếp theo mô hình tuyến tính đang dùng. Nó không tự có nghĩa hai đối tượng hoàn toàn không liên quan: một tác động có thể truyền qua các bước trung gian.

Ý nghĩa của 0 cũng phụ thuộc dữ liệu. Nếu trọng số cạnh bằng 0 vẫn là một cạnh hợp lệ, không thể dùng riêng giá trị 0 để phân biệt “không có cạnh” và “có cạnh trọng số 0” mà thiếu quy ước khác.

Cấu trúc ma trận phải được đọc cùng ý nghĩa hàng, cột và mô hình tạo ra nó.

## 3. Lưu đặc và lưu thưa là hai cách biểu diễn

Biểu diễn đặc lưu mọi \(mn\) giá trị, kể cả số 0. Truy cập phần tử bằng chỉ số thường đơn giản, và các phép tính có thể tận dụng những khối dữ liệu đều đặn.

Biểu diễn thưa chủ yếu lưu các vị trí có giá trị cần thiết cùng thông tin chỉ số. Đổi lại, phải trả chi phí cho chỉ số, truy tìm, sắp xếp hoặc ghép các mẫu thưa.

Vì vậy:

\[
\text{ít giá trị được lưu hơn}
\]

không tự suy ra:

\[
\text{mọi phép toán đều nhanh hơn}.
\]

Kích thước ma trận, mật độ, thứ tự chỉ số và kiểu truy cập đều ảnh hưởng hiệu quả. Một phép truy cập ngẫu nhiên có thể rẻ trong mảng đặc nhưng cần tìm kiếm trong biểu diễn thưa.

Cần phân biệt số phần tử khác không về mặt toán học với số mục được lưu. Một cấu trúc có thể tạm lưu số 0 tường minh hoặc nhiều mục cùng vị trí. Trong các ví dụ chuẩn hóa dưới đây, các mục trùng được gộp và số 0 không cần thiết được bỏ, nên độ dài mảng giá trị bằng \(\operatorname{nnz}(A)\).

## 4. Định dạng tọa độ COO

COO lưu mỗi đóng góp bằng một bộ ba:

```text
(chỉ số hàng, chỉ số cột, giá trị)
```

Dùng chỉ số bắt đầu từ 0, ma trận ví dụ có thể được lưu thành:

```text
(0, 0, 10)
(0, 3,  2)
(2, 1,  3)
(3, 2, -1)
(3, 4,  4)
```

Ngoài danh sách bộ ba, phải lưu kích thước \(4\times5\). Không thể suy ra chắc chắn kích thước chỉ từ chỉ số lớn nhất: hàng cuối hoặc cột cuối của một ma trận khác có thể hoàn toàn bằng 0.

COO thuận tiện khi các đóng góp được tạo ra dần từ nhiều thành phần. Nếu hai đóng góp cùng rơi vào vị trí \((0,0)\), chẳng hạn 7 và 3, một quy ước lắp ghép theo tổng sẽ tạo giá trị 10. Nếu chúng triệt tiêu, vị trí đó có thể trở về 0.

Phải nêu rõ cách xử lý chỉ số trùng. Không được mặc nhiên cho rằng mọi định dạng hoặc thư viện đều ghi đè hay cộng dồn giống nhau.

Sau khi thu thập, có thể sắp theo hàng rồi cột, gộp vị trí trùng và bỏ các giá trị 0 theo chính sách dữ liệu để tạo biểu diễn chuẩn hóa.

## 5. Định dạng CSR: nén theo hàng

CSR, viết tắt của compressed sparse row, thường dùng ba mảng:

- `values`: các giá trị theo thứ tự từng hàng.
- `colIndex`: chỉ số cột của từng giá trị.
- `rowPtr`: vị trí bắt đầu mỗi hàng trong hai mảng trên, kèm một mốc kết thúc cuối.

Với ma trận ví dụ:

```text
values   = [10, 2, 3, -1, 4]
colIndex = [ 0, 3, 1,  2, 4]
rowPtr   = [ 0, 2, 2,  3, 5]
```

Hàng \(i\) dùng các vị trí:

\[
\texttt{rowPtr[i]}\le p<\texttt{rowPtr[i+1]}.
\]

Cụ thể:

| Hàng theo chỉ số 0 | Đoạn lưu | Các mục |
|---:|---|---|
| 0 | \([0,2)\) | Cột 0 giá trị 10; cột 3 giá trị 2 |
| 1 | \([2,2)\) | Rỗng, cả hàng bằng 0 |
| 2 | \([2,3)\) | Cột 1 giá trị 3 |
| 3 | \([3,5)\) | Cột 2 giá trị -1; cột 4 giá trị 4 |

Hai giá trị liên tiếp bằng nhau trong `rowPtr` là cách biểu diễn một hàng rỗng, không phải lỗi cấu trúc.

Nếu có \(m\) hàng và \(s\) mục lưu, `rowPtr` có \(m+1\) phần tử; hai mảng còn lại có \(s\) phần tử. Vùng lưu là \(\Theta(m+s)\), cộng thông tin kích thước, thay vì \(\Theta(mn)\) giá trị của biểu diễn đặc.

## 6. Những bất biến cần giữ trong CSR

Một CSR hợp lệ cần ít nhất các điều kiện:

\[
\begin{aligned}
\texttt{rowPtr[0]}&=0,\\
\texttt{rowPtr[m]}&=s,\\
0\le\texttt{rowPtr[i]}&\le\texttt{rowPtr[i+1]}\le s.
\end{aligned}
\]

Mỗi chỉ số cột phải thuộc \(\{0,\ldots,n-1\}\), và độ dài `values` phải bằng độ dài `colIndex`.

Một dạng CSR chuẩn hóa còn có thể yêu cầu chỉ số cột tăng nghiêm ngặt trong mỗi hàng, không có vị trí trùng và không lưu số 0 tường minh. Những điều kiện này giúp ghép hàng và tìm kiếm dễ hơn, nhưng cần phân biệt chúng với các biến thể cấu trúc vẫn cho phép mục chưa được chuẩn hóa.

Nếu một thuật toán giả sử cột đã được sắp, dữ liệu chưa sắp có thể làm kết quả hoặc chi phí khác dự kiến. Kiểm tra bất biến là một phần của việc nối cấu trúc dữ liệu với đối tượng toán học mà nó biểu diễn.

CSR thích hợp cho duyệt hàng. Khi cần duyệt cột thường xuyên, có thể cân nhắc CSC, compressed sparse column, với vai trò hàng và cột đổi lại. Định dạng thích hợp phụ thuộc thao tác chính, không chỉ tên gọi “ma trận thưa”.

## 7. Nhân ma trận thưa với vectơ

Với \(y=Ax\), công thức vẫn là:

\[
y_i=\sum_{j=0}^{n-1}a_{ij}x_j.
\]

Các số 0 không đóng góp, nên với CSR chỉ cần duyệt các mục của hàng:

```text
CSR_MATVEC(rowPtr, colIndex, values, x):
    tạo y gồm m số 0
    với i từ 0 đến m - 1:
        với p từ rowPtr[i] đến rowPtr[i + 1] - 1:
            y[i] += values[p] * x[colIndex[p]]
    trả về y
```

Với:

\[
x=(1,2,3,4,5)^{\mathsf T},
\]

ma trận ví dụ cho:

\[
Ax=\begin{pmatrix}
10\cdot1+2\cdot4\\
0\\
3\cdot2\\
-1\cdot3+4\cdot5
\end{pmatrix}
=\begin{pmatrix}18\\0\\6\\17\end{pmatrix}.
\]

Nếu có \(s\) mục lưu và đầu ra là vectơ đặc, thời gian là \(\Theta(m+s)\) theo mô hình phép toán số hằng số. Thành phần \(m\) tính việc tạo và duyệt các hàng của đầu ra, kể cả hàng rỗng. Khi biểu diễn đã chuẩn hóa, \(s=\operatorname{nnz}(A)\).

Không cần duyệt mọi phần tử của vectơ đầu vào chỉ để thực hiện phép nhân này; chương trình truy cập những tọa độ được chỉ số cột tham chiếu đến. Nếu bổ sung một bước kiểm tra toàn bộ đầu vào, chi phí của bước đó cần được tính riêng.

## 8. Java: nhân CSR với một vectơ

Hàm dưới đây kiểm tra kích thước và các mốc hàng cơ bản, rồi thực hiện đúng phép tích lũy. Nó chấp nhận các mục cùng cột theo ngữ nghĩa cộng đóng góp; chuẩn hóa nếu cần là một bước riêng.

```java
import java.util.Arrays;

public class SparseMatVecExample {
    static double[] multiplyCsr(
            int rows,
            int columns,
            int[] rowPtr,
            int[] colIndex,
            double[] values,
            double[] x) {
        if (rows < 0 || columns < 0
                || rowPtr.length != rows + 1
                || colIndex.length != values.length
                || x.length != columns) {
            throw new IllegalArgumentException("Invalid dimensions");
        }
        int stored = values.length;
        if (rowPtr[0] != 0 || rowPtr[rows] != stored) {
            throw new IllegalArgumentException("Invalid row pointers");
        }

        double[] result = new double[rows];
        for (int i = 0; i < rows; i++) {
            int start = rowPtr[i];
            int end = rowPtr[i + 1];
            if (start < 0 || start > end || end > stored) {
                throw new IllegalArgumentException("Invalid row range");
            }
            double sum = 0.0;
            for (int p = start; p < end; p++) {
                int j = colIndex[p];
                if (j < 0 || j >= columns) {
                    throw new IllegalArgumentException(
                        "Column index out of range"
                    );
                }
                sum += values[p] * x[j];
            }
            result[i] = sum;
        }
        return result;
    }

    public static void main(String[] args) {
        int[] rowPtr = {0, 2, 2, 3, 5};
        int[] colIndex = {0, 3, 1, 2, 4};
        double[] values = {10.0, 2.0, 3.0, -1.0, 4.0};
        double[] x = {1.0, 2.0, 3.0, 4.0, 5.0};

        double[] y = multiplyCsr(
            4, 5, rowPtr, colIndex, values, x
        );
        System.out.println(Arrays.toString(y));
        // [18.0, 0.0, 6.0, 17.0]
    }
}
```

Ví dụ giả sử các mảng khác `null` và các giá trị số phù hợp với phép tính. Nó không kiểm tra từng số không hữu hạn hay bù sai số tổng. Nếu các mục trùng được cộng theo thứ tự khác, kết quả dấu phẩy động có thể khác đôi chút do làm tròn.

Việc lưu rời ba mảng cũng tạo một yêu cầu thiết kế: chúng phải được quản lý nhất quán. Chèn một giá trị mà không cập nhật chỉ số hoặc mốc hàng tương ứng sẽ làm cấu trúc không còn biểu diễn đúng ma trận.

## 9. Cộng và nhân hai ma trận thưa

Cộng hai ma trận thưa vẫn cần cùng kích thước. Nếu chỉ số cột đã sắp trong từng hàng, có thể ghép hai danh sách chỉ số:

- Cột chỉ xuất hiện một bên: giữ đóng góp của bên đó.
- Cột xuất hiện cả hai bên: cộng hai giá trị.
- Nếu tổng bằng 0 theo chính sách đang dùng: có thể bỏ mục đó.

Thời gian ghép thường ở mức \(O(m+s_A+s_B)\) khi duyệt các hàng đã sắp. Nếu dữ liệu chưa sắp hoặc có mục trùng, phải tính thêm chi phí chuẩn hóa.

Nhân hai ma trận thưa phức tạp hơn. Với \(C=AB\), một mục \(a_{ik}\ne0\) có thể kết hợp với mọi mục khác không trong hàng \(k\) của \(B\). Số tích được xét trong cách tính theo hàng liên quan đến:

\[
\sum_i\sum_{k:a_{ik}\ne0}\operatorname{nnz}(B_{k\cdot}),
\]

cộng chi phí gom các đóng góp vào cùng cột kết quả. Không có bảo đảm tổng quát rằng nó chỉ tuyến tính theo \(\operatorname{nnz}(A)+\operatorname{nnz}(B)\).

Thậm chí hai ma trận thưa có thể cho tích đặc. Lấy \(A\) cỡ \(n\times n\) chỉ có cột đầu toàn 1; \(B\) chỉ có hàng đầu toàn 1. Mỗi ma trận có \(n\) phần tử khác không, nhưng \(AB\) là ma trận toàn 1, có \(n^2\) phần tử khác không.

Số lượng đầu vào ít không bảo đảm số lượng đầu ra ít. Chi phí xuất kết quả cũng là một phần không thể bỏ qua.

## 10. Ma trận khối là một cách chia có ý nghĩa

Ma trận khối chia hàng và cột thành các nhóm, rồi xem mỗi phần chữ nhật là một khối. Ví dụ:

\[
M=\begin{pmatrix}
A&B\\
C&D
\end{pmatrix}.
\]

Nếu \(A\) có kích thước \(r\times p\), thì một cách chia hợp lệ yêu cầu:

\[
B:r\times q,\qquad
C:s\times p,\qquad
D:s\times q.
\]

Ma trận tổng thể có kích thước \((r+s)\times(p+q)\). Các khối không bắt buộc cùng cỡ hay vuông; chúng chỉ phải ghép được theo các nhóm hàng và cột đã chọn.

Việc viết thành khối không thay đổi các phần tử ma trận. Nó tạo một cách nhìn phản ánh nhóm biến, miền tính toán, loại đối tượng hoặc tác vụ. Cùng một ma trận có thể có nhiều cách chia khối, nhưng một cách chia phù hợp thường làm các quan hệ cấu trúc rõ hơn.

Ma trận khối và ma trận thưa là hai khái niệm khác nhau. Một ma trận có thể được chia khối dù mọi phần tử đều khác 0; một ma trận thưa cũng có thể không có cấu trúc khối đều đặn hữu ích.

## 11. Cộng, nhân và chuyển vị theo khối

Hai ma trận có cùng cách chia hàng và cột có thể cộng theo khối tương ứng. Nhân theo khối tuân theo quy tắc hàng nhân cột, nhưng từng phép nhân và cộng bên trong phải hợp lệ về kích thước.

Với các khối tương thích:

\[
\begin{pmatrix}A&B\\C&D\end{pmatrix}
\begin{pmatrix}E&F\\G&H\end{pmatrix}
=
\begin{pmatrix}
AE+BG&AF+BH\\
CE+DG&CF+DH
\end{pmatrix}.
\]

Không được đổi \(BG\) thành \(GB\); các khối vẫn là ma trận và phép nhân không giao hoán nói chung. Mỗi tổng trong kết quả cũng phải gồm các ma trận cùng kích thước.

Chuyển vị cần đổi vị trí khối và chuyển vị bên trong từng khối:

\[
\begin{pmatrix}A&B\\C&D\end{pmatrix}^{\mathsf T}
=
\begin{pmatrix}
A^{\mathsf T}&C^{\mathsf T}\\
B^{\mathsf T}&D^{\mathsf T}
\end{pmatrix}.
\]

Chỉ hoán đổi các khối mà giữ nguyên phần tử bên trong không phải chuyển vị đầy đủ. Quy tắc khối là cách nhóm các tổng phần tử, không phải một đại số mới bỏ qua những điều kiện ban đầu.

## 12. Hệ tuyến tính chia theo nhóm biến

Chia vectơ ẩn và vế phải thành hai nhóm:

\[
\begin{pmatrix}A&B\\C&D\end{pmatrix}
\begin{pmatrix}x\\y\end{pmatrix}
=
\begin{pmatrix}f\\g\end{pmatrix}.
\]

Biểu thức tương đương với hai phương trình vectơ:

\[
\begin{cases}
Ax+By=f,\\
Cx+Dy=g.
\end{cases}
\]

Các khối ngoài đường chéo \(B,C\) mô tả sự ghép nối giữa hai nhóm. Nếu cả hai bằng 0, hệ tách thành hai bài toán độc lập:

\[
Ax=f,\qquad Dy=g.
\]

Khi đó ma trận có dạng đường chéo khối. Với các khối vuông, toàn bộ ma trận khả nghịch khi và chỉ khi từng khối đường chéo khả nghịch. Nghịch đảo cũng là đường chéo khối, chứa các nghịch đảo tương ứng.

Nếu chỉ \(C=0\), hệ có dạng tam giác trên theo khối:

\[
\begin{cases}
Ax+By=f,\\
Dy=g.
\end{cases}
\]

Khi \(A,D\) khả nghịch, giải \(Dy=g\) trước, rồi giải \(Ax=f-By\). Hai nhóm chưa độc lập: nghiệm của nhóm \(y\) tác động đến vế phải của nhóm \(x\). Cấu trúc tam giác chỉ cho phép giải theo một thứ tự thích hợp.

Một hệ gồm nhiều khối đường chéo độc lập có thể cho phép giải song song theo từng khối. Một hệ tam giác khối thường có quan hệ phụ thuộc thứ tự giữa các bước; không thể suy ra khả năng song song hoàn toàn chỉ từ việc đã chia ma trận thành khối.

## 13. Khử một nhóm biến và phần bù Schur

Giả sử khối \(A\) vuông và khả nghịch. Từ phương trình đầu:

\[
x=A^{-1}(f-By).
\]

Thế vào phương trình thứ hai:

\[
CA^{-1}(f-By)+Dy=g,
\]

suy ra:

\[
\boxed{(D-CA^{-1}B)y=g-CA^{-1}f.}
\]

Khối:

\[
S=D-CA^{-1}B
\]

gọi là phần bù Schur của \(A\) trong ma trận đang xét. Nó biểu diễn những quan hệ còn lại giữa các biến \(y\) sau khi đã loại nhóm \(x\).

Với \(A\) khả nghịch và toàn bộ ma trận vuông, hệ có nghiệm duy nhất với mọi vế phải khi và chỉ khi \(S\) khả nghịch. Có thể thấy điều đó qua phân tích:

\[
\begin{pmatrix}A&B\\C&D\end{pmatrix}
=
\begin{pmatrix}I&0\\CA^{-1}&I\end{pmatrix}
\begin{pmatrix}A&B\\0&S\end{pmatrix}.
\]

Thừa số đầu khả nghịch; thừa số sau là tam giác khối với hai khối đường chéo \(A,S\).

Ký hiệu \(A^{-1}\) ở đây mô tả phép giải về mặt đại số. Trong chương trình, có thể giải \(AU=B\) và \(Av=f\), rồi tính \(S=D-CU\), \(g-Cv\), thay vì dựng toàn bộ nghịch đảo của \(A\).

### Ví dụ với các khối một phần tử

Xét:

\[
\begin{cases}
2x+y=5,\\
x+3y=7.
\end{cases}
\]

Ta có \(A=2,B=1,C=1,D=3\), nên:

\[
S=3-1\cdot\tfrac12\cdot1=\tfrac52,
\]

\[
g-CA^{-1}f=7-\tfrac52=\tfrac92.
\]

Vì vậy \(y=9/5\), rồi \(x=(5-y)/2=8/5\). Việc khử một ẩn quen thuộc chính là trường hợp nhỏ nhất của khử theo khối.

Công thức trên yêu cầu \(A\) khả nghịch. Một ma trận khối tổng thể vẫn có thể khả nghịch dù khối \(A\) được chọn là suy biến; chẳng hạn \(\begin{pmatrix}0&1\\1&0\end{pmatrix}\). Khi đó cần đổi cách chia, đổi thứ tự hoặc dùng một bước khử khác, không được áp dụng công thức với \(A^{-1}\) không tồn tại.

## 14. Phần tử khác không có thể xuất hiện khi khử

Xét ma trận đối xứng:

\[
M=\begin{pmatrix}
4&1&1\\
1&3&0\\
1&0&2
\end{pmatrix}.
\]

Ban đầu hai vị trí \((2,3)\), \((3,2)\) bằng 0 theo chỉ số toán học bắt đầu từ 1. Khử biến thứ nhất tương ứng với khối \(A=(4)\). Khối còn lại là:

\[
D=\begin{pmatrix}3&0\\0&2\end{pmatrix},
\qquad
C=\begin{pmatrix}1\\1\end{pmatrix},
\qquad
B=\begin{pmatrix}1&1\end{pmatrix}.
\]

Phần bù Schur:

\[
S=D-CA^{-1}B
=\begin{pmatrix}
11/4&-1/4\\
-1/4&7/4
\end{pmatrix}.
\]

Hai vị trí vốn bằng 0 nay thành \(-1/4\). Hiện tượng xuất hiện phần tử khác không mới trong quá trình phân tích hoặc khử gọi là **fill-in**.

Lý do cấu trúc là hai biến còn lại đều liên hệ với biến đã bị loại. Khi thay biến bị loại bằng biểu thức theo các biến khác, một quan hệ gián tiếp trở thành quan hệ trực tiếp trong hệ rút gọn.

Bởi vậy không thể chỉ lấy \(\operatorname{nnz}(M)\) ban đầu để kết luận lượng lưu trữ hoặc chi phí của toàn bộ quá trình giải. Các thừa số và hệ trung gian có thể chứa nhiều phần tử khác không hơn đầu vào.

Trong cách nhìn đồ thị của khử đối xứng, việc loại một đỉnh có thể tạo kết nối giữa các đỉnh lân cận còn lại. Một số giá trị có thể triệt tiêu do số học chính xác, nhưng khi dự đoán cấu trúc người ta thường xét các vị trí có khả năng phát sinh thay vì dựa vào sự triệt tiêu đặc biệt.

## 15. Thứ tự biến thay đổi cấu trúc nhìn thấy

Đổi thứ tự các hàng hoặc cột không thay đổi bản chất các phương trình nếu đồng thời theo dõi đúng thứ tự ẩn và vế phải. Ma trận hoán vị giúp viết thao tác đó một cách chính xác.

Nếu chỉ đổi thứ tự phương trình bằng \(P\), hệ trở thành:

\[
PAx=Pb.
\]

Nếu đặt \(x=Qz\), tức các tọa độ mới \(z\) biểu diễn lại các ẩn theo hoán vị cột, hệ trở thành:

\[
PAQz=Pb.
\]

Sau khi giải \(z\), phải khôi phục \(x=Qz\). Không được đổi cột rồi đọc nghiệm theo thứ tự ẩn ban đầu.

Trong một hệ đối xứng, thường đổi cả hàng và cột theo cùng một thứ tự. Với quy ước vectơ mới \(z=Px\), hệ được viết:

\[
PAP^{\mathsf T}z=Pb.
\]

Ma trận vẫn đối xứng và có cùng các giá trị được sắp lại. Số phần tử khác không của đầu vào không đổi, nhưng độ rộng dải, cách các khối hiện ra và lượng fill-in trong quá trình khử có thể đổi đáng kể.

Một thứ tự làm rõ các thành phần độc lập có thể tạo dạng đường chéo khối. Một thứ tự khác có thể trộn chúng vào toàn bộ bảng, làm cấu trúc khó nhận ra dù quan hệ thực tế không đổi.

Đổi thứ tự để giảm fill-in và chọn pivot để kiểm soát sai số là hai mục tiêu có liên quan nhưng khác nhau. Một lựa chọn tốt về mẫu thưa chưa tự bảo đảm ổn định số; thuật toán phải quản lý cả cấu trúc lẫn giá trị.

## 16. Ma trận dải và cấu trúc cục bộ

Ma trận dải có các phần tử khác không nằm gần đường chéo. Với nửa bề rộng dải dưới \(\ell\) và trên \(u\), ta có:

\[
a_{ij}=0\quad\text{khi }i-j>\ell\text{ hoặc }j-i>u.
\]

Một ma trận vuông ba đường chéo chỉ có thể khác không trên đường chéo chính và hai đường chéo kề:

\[
T=\begin{pmatrix}
a_1&c_1&0&\cdots&0\\
b_2&a_2&c_2&\ddots&\vdots\\
0&b_3&a_3&\ddots&0\\
\vdots&\ddots&\ddots&\ddots&c_{n-1}\\
0&\cdots&0&b_n&a_n
\end{pmatrix}.
\]

Với \(n\ge2\), nếu các vị trí trên cả ba đường đều khác không, có \(3n-2\) phần tử khác không. Có thể lưu bằng ba mảng độ dài tương ứng thay vì ma trận \(n\times n\).

Nhân ma trận này với vectơ tốn \(O(n)\) phép toán. Khi những pivot cần dùng khác 0, phép khử chuyên cho hệ ba đường chéo cũng chỉ cần lượng công việc và lưu trữ tuyến tính. Tuy nhiên cần xét điều kiện để tránh chia cho 0 và kiểm soát ổn định; một ma trận ba đường chéo bất kỳ không tự bảo đảm mọi cách khử không đổi hàng đều an toàn.

Ma trận dải có thể được lưu bằng các đường chéo thay vì chỉ số cho từng phần tử. Điều đó có lợi khi các dải đều đặn; nếu mẫu khác không phân tán bất quy tắc, một định dạng như CSR có thể phù hợp hơn.

Cấu trúc cục bộ thường xuất hiện khi mỗi phương trình chỉ liên hệ một biến với các biến lân cận. Nó là một giả thiết của mô hình cần được kiểm tra, không phải một tính chất mà mọi hệ tuyến tính đều có.

## 17. Nghịch đảo của một ma trận thưa có thể không thưa

Gọi \(N\) là ma trận \(n\times n\) có các phần tử bằng 1 ngay trên đường chéo chính, còn lại bằng 0. Khi đó \(N^n=0\). Đặt:

\[
A=I-N.
\]

Ma trận \(A\) chỉ có đường chéo chính và một đường chéo phía trên, nên có \(2n-1\) phần tử khác không. Nhưng:

\[
A^{-1}=I+N+N^2+\cdots+N^{n-1}.
\]

Thật vậy, nhân với \(I-N\) làm các hạng triệt tiêu liên tiếp, chỉ còn \(I-N^n=I\). Nghịch đảo là ma trận có mọi phần tử trên và trên đường chéo chính bằng 1, chứa:

\[
\frac{n(n+1)}2
\]

phần tử khác không.

Đầu vào chỉ cần lượng lưu trữ tuyến tính, trong khi nghịch đảo tường minh cần lượng lưu trữ bậc hai. Vì vậy “ma trận thưa” không đồng nghĩa “nghịch đảo thưa”.

Nếu chỉ cần giải \(Ax=b\), có thể thế ngược trực tiếp:

\[
x_n=b_n,\qquad x_i=b_i+x_{i+1}\quad(i=n-1,\ldots,1).
\]

Cách này chỉ cần \(O(n)\) phép toán. Dựng toàn bộ nghịch đảo sẽ tạo rất nhiều dữ liệu không cần thiết cho đầu ra là một vectơ nghiệm.

Đây là một ví dụ rõ về việc chọn phép toán theo mục tiêu: một công thức nghịch đảo đúng về đại số chưa phải cách cài đặt thích hợp nhất để giải hệ.

## 18. Cấu trúc khối và cấu trúc thưa có thể kết hợp

Một ma trận có thể có ít khối khác không nhưng mỗi khối đó khá đặc. Chẳng hạn mỗi đỉnh trong một mô hình có ba thành phần, và mỗi cặp đỉnh tương tác qua một khối \(3\times3\).

Một định dạng lưu thưa theo khối có thể lưu vị trí của từng khối thay vì chỉ số của từng số. Lợi ích có thể gồm giảm lượng chỉ số và cho phép thực hiện các phép tính dày đặc nhỏ trong một khối.

Đổi lại, nếu một khối được lưu đầy đủ nhưng bên trong có rất nhiều số 0, cách lưu đó có thể tốn thêm chỗ và phép tính. Kích thước khối nên phản ánh cấu trúc thực tế của nhóm biến.

Cũng có thể chia một ma trận đặc thành các ô nhỏ chỉ nhằm tăng tính cục bộ bộ nhớ khi nhân. Đây là chia khối để tổ chức thuật toán; nó không tự tạo tính thưa hoặc sự độc lập giữa các hệ con.

| Cấu trúc | Điều có thể khai thác | Điều chưa được bảo đảm |
|---|---|---|
| Nhiều phần tử 0 | Tránh lưu và tính những đóng góp 0 | Mọi truy cập đều nhanh hơn |
| Đường chéo khối | Giải độc lập theo các khối vuông | Các khối bên trong đều nhỏ hoặc thưa |
| Tam giác khối | Giải theo thứ tự nhóm biến | Các nhóm hoàn toàn độc lập |
| Dải hẹp | Lưu theo đường chéo, khai thác lân cận | Mọi phép khử đều ổn định |
| Thưa theo khối | Giảm chỉ số, khai thác phép tính trong khối | Mỗi khối được lưu đều chứa ít số 0 |

Các cấu trúc này có thể cùng xuất hiện nhưng cung cấp những cơ hội khác nhau. Cần gọi đúng tính chất đang dùng trong lập luận về thời gian, lưu trữ và khả năng giải.

## 19. Mẫu cấu trúc và giá trị số là hai lớp thông tin

Một mẫu thưa có thể mô tả những vị trí được phép khác không, còn các giá trị thực tế thay đổi theo từng lần tính. Một vị trí trong mẫu có thể tạm có giá trị 0 do tham số hiện tại hoặc do triệt tiêu.

Có thể phân biệt:

- Phân tích cấu trúc: chỉ dựa vào kích thước và các vị trí có khả năng khác không, nhằm dự đoán công việc hoặc vùng lưu.
- Tính toán số: dùng các giá trị để cộng, nhân, chọn pivot, giải và kiểm tra sai số.

Cùng một mẫu cấu trúc không đảm bảo cùng hạng, cùng tính khả nghịch hay cùng số điều kiện. Ví dụ hai ma trận \(2\times2\) có cả bốn vị trí khác không:

\[
A=\begin{pmatrix}1&1\\1&1\end{pmatrix},
\qquad
B=\begin{pmatrix}1&1\\1&2\end{pmatrix}
\]

có cùng mẫu, nhưng \(A\) suy biến còn \(B\) khả nghịch.

Tương tự, một khối bằng 0 có thể chứng minh không có tương tác trực tiếp trong phép nhân đang mô hình hóa, nhưng các khối khác vẫn có thể tạo đường liên hệ gián tiếp khi hợp thành hoặc khi khử biến.

Khi giải một chuỗi hệ có cùng mẫu nhưng khác giá trị, có thể tái sử dụng một phần công việc cấu trúc. Việc tái sử dụng cần được quản lý cẩn thận nếu chọn pivot theo giá trị làm thay đổi thứ tự hoặc vùng lưu cần thiết.

## 20. Khi nào được bỏ một giá trị rất nhỏ?

Số 0 chính xác và số rất nhỏ có vai trò khác nhau. Thay một phần tử nhỏ bằng 0 làm thay đổi ma trận, không chỉ đổi định dạng lưu.

Ví dụ:

\[
D_\varepsilon=\begin{pmatrix}1&0\\0&\varepsilon\end{pmatrix},
\qquad\varepsilon\ne0,
\]

vẫn khả nghịch. Bỏ \(\varepsilon\) thành 0 làm ma trận suy biến. Một ngưỡng tuyệt đối không xét đơn vị, thang đo và mục tiêu sai số có thể xóa một đóng góp thiết yếu.

Nếu thay \(A\) bằng \(\widetilde A=A-E\), sai lệch đầu ra với một vectơ \(x\) là:

\[
Ax-\widetilde Ax=Ex.
\]

Với chuẩn ma trận cảm sinh tương thích:

\[
\|Ex\|\le\|E\|\,\|x\|.
\]

Công thức cho một cách đặt câu hỏi đúng: tổng ảnh hưởng của những giá trị bị bỏ có nằm trong ngân sách sai số không? Chỉ biết mỗi phần tử riêng lẻ nhỏ chưa đủ đánh giá toàn bộ ảnh hưởng của nhiều phần tử cùng đóng góp.

Bỏ mục nhỏ có thể là một phép xấp xỉ được thiết kế có chủ đích. Khi dùng nó, cần nêu rõ tiêu chí, kiểm tra tác động đến mô hình và phân biệt kết quả xấp xỉ với phép tính chính xác trên ma trận gốc.

## 21. Một quy trình đọc và khai thác cấu trúc

Có thể phân tích ma trận theo các bước:

1. Xác định ý nghĩa hàng, cột, kích thước và đơn vị của dữ liệu.
2. Phân biệt số 0 do cấu trúc, số 0 do giá trị hiện tại và các giá trị được coi gần 0 theo chính sách xấp xỉ.
3. Đếm số mục cần lưu; xem xét phân bố theo hàng, cột, dải và khối.
4. Chọn định dạng theo thao tác chính: lắp ghép, duyệt hàng, duyệt cột, nhân vectơ hay giải hệ.
5. Kiểm tra các bất biến của định dạng, chỉ số trùng, hàng rỗng và cách lưu kích thước.
6. Phân tích số phần tử có thể sinh trong đầu ra và các bước trung gian, đặc biệt fill-in.
7. Nếu đổi thứ tự, ghi rõ cách biến đổi vế phải và khôi phục nghiệm.
8. Khi giải hệ, kết hợp phân tích cấu trúc với kiểm soát giá trị pivot, sai số và kiểm tra phần dư.

Khi báo chi phí, nên viết bằng những đại lượng phản ánh dữ liệu thực tế. Với nhân CSR–vectơ, đó là số hàng và số mục lưu. Với nhân hai ma trận thưa, cần xét những cặp đóng góp được kết hợp và cấu trúc đầu ra. Với giải hệ, cần xét cấu trúc các thừa số sau khử, không chỉ đầu vào.

## 22. Bài tập tự kiểm tra

### Bài 1: đọc một hàng CSR

Cho các mảng trong ví dụ:

```text
values   = [10, 2, 3, -1, 4]
colIndex = [ 0, 3, 1,  2, 4]
rowPtr   = [ 0, 2, 2,  3, 5]
```

Hàng có chỉ số 1 chứa những phần tử nào? Vì sao phải biết kích thước ma trận bên ngoài ba mảng giá trị và chỉ số cột?

**Gợi ý lời giải:** Hàng 1 dùng đoạn \([2,2)\), nên rỗng và mọi giá trị bằng 0. Kích thước cột không thể suy ra chắc chắn từ các cột đang xuất hiện, vì có thể có các cột hoàn toàn bằng 0 ở cuối.

### Bài 2: nhân với vectơ

Tính tích ma trận ví dụ với \((1,2,3,4,5)^{\mathsf T}\).

**Gợi ý lời giải:** Kết quả \((18,0,6,17)^{\mathsf T}\). Mỗi hàng chỉ cần các tọa độ được các chỉ số cột của nó tham chiếu đến.

### Bài 3: lưu thưa không bảo đảm tích thưa

Lấy \(A\) chỉ có cột đầu toàn 1 và \(B\) chỉ có hàng đầu toàn 1, đều cỡ \(n\times n\). Tính \((AB)_{ij}\).

**Gợi ý lời giải:** Chỉ số chung đầu tiên đóng góp \(1\cdot1\), các chỉ số còn lại đóng góp 0, nên mọi phần tử của tích đều bằng 1. Tích có \(n^2\) phần tử khác không dù mỗi đầu vào chỉ có \(n\).

### Bài 4: kiểm tra kích thước khối

Nếu \(A\) có kích thước \(2\times3\), \(B\) là \(2\times1\), \(C\) là \(4\times3\), \(D\) là \(4\times1\), thì ma trận \(\begin{pmatrix}A&B\\C&D\end{pmatrix}\) có kích thước nào?

**Gợi ý lời giải:** Có \(2+4=6\) hàng và \(3+1=4\) cột. Các khối không cần cùng kích thước; chỉ cần các nhóm hàng và cột ghép khớp.

### Bài 5: giải theo khối

Với hệ \(2x+y=5\), \(x+3y=7\), dùng việc loại \(x\) để tìm nghiệm.

**Gợi ý lời giải:** Phần bù Schur là \(5/2\), vế phải rút gọn là \(9/2\), nên \(y=9/5\), \(x=8/5\). Thay lại cả hai phương trình để kiểm tra.

### Bài 6: tìm fill-in

Với \(M=\begin{pmatrix}4&1&1\\1&3&0\\1&0&2\end{pmatrix}\), khử biến đầu tạo giá trị nào ở hai vị trí ngoài đường chéo của khối còn lại?

**Gợi ý lời giải:** Cả hai bằng \(0-1\cdot(1/4)\cdot1=-1/4\). Đây là hai vị trí fill-in do sự ghép nối qua biến đã bị loại.

### Bài 7: đổi cột và đọc nghiệm

Nếu đặt \(x=Qz\) rồi giải \(AQz=b\), có thể trả trực tiếp \(z\) như nghiệm theo thứ tự ẩn cũ không?

**Gợi ý lời giải:** Không. Phải khôi phục \(x=Qz\). Nếu bỏ bước này, chương trình có thể gán giá trị đúng vào sai tên ẩn.

### Bài 8: bỏ số nhỏ

Vì sao thay \(\operatorname{diag}(1,\varepsilon)\), \(\varepsilon\ne0\), bằng \(\operatorname{diag}(1,0)\) không chỉ là đổi cách lưu?

**Gợi ý lời giải:** Ma trận mới khác đối tượng toán học ban đầu và đã mất tính khả nghịch. Bỏ số nhỏ là một phép xấp xỉ cần đánh giá tác động, không phải phép nén không mất thông tin.

## 23. Những điểm cần ghi nhớ

Ma trận thưa có ít phần tử khác không theo cấu trúc của bài toán; định dạng thưa quyết định cách lưu và truy cập những phần tử đó. COO thuận tiện cho thu thập đóng góp, CSR tổ chức theo hàng, còn việc tính toán phải giữ các bất biến về chỉ số và kích thước.

Chia khối làm rõ nhóm biến và các quan hệ ghép nối. Các phép toán khối tuân theo cùng quy tắc kích thước và thứ tự nhân như phép toán ma trận thông thường. Đường chéo khối cho các hệ độc lập; tam giác khối cho thứ tự giải; phần bù Schur mô tả tác động của việc loại một nhóm biến.

Tính thưa có thể mất trong phép nhân, nghịch đảo hoặc quá trình khử do fill-in. Hiệu quả thực tế cần được phân tích theo cả cấu trúc đầu vào, đầu ra, thứ tự biến và sai số số học, thay vì suy ra chỉ từ số lượng số 0 ban đầu.
