# Lấy mẫu có hoàn lại so với không hoàn lại

Lấy mẫu là thao tác chọn một số phần tử từ một tập hữu hạn để kiểm tra, ước lượng hoặc đưa vào thuật toán. Có hai cách chọn phổ biến: **có hoàn lại** (with replacement), trong đó một phần tử được chọn vẫn có thể xuất hiện ở lần chọn sau; và **không hoàn lại** (without replacement), trong đó phần tử đã chọn bị loại khỏi các lần chọn tiếp theo.

Khác biệt này làm thay đổi cấu trúc xác suất. Khi lấy mẫu đều có hoàn lại, các lần rút độc lập và cùng phân phối; xác suất chọn một phần tử cụ thể không đổi sau mỗi lần rút. Khi lấy mẫu đều không hoàn lại, các lần rút phụ thuộc nhau vì tập phần tử còn lại nhỏ dần. Mô hình thứ nhất thường dẫn đến phân phối nhị thức, mô hình thứ hai thường dẫn đến phân phối siêu bội.

Trong phân tích thuật toán, lựa chọn mô hình ảnh hưởng đến xác suất trùng lặp, số phần tử phân biệt thu được, phương sai của ước lượng, số lần thử cần thiết và chi phí chạy thuật toán. Bài học này giả sử ta lấy mẫu ngẫu nhiên đơn đều từ một tập hữu hạn gồm \(N\) phần tử, trừ khi nêu rõ giả định khác.

Sau bài học, người học có thể:

- Phân biệt lấy mẫu có hoàn lại và không hoàn lại.
- Viết xác suất của một chuỗi rút mẫu trong hai mô hình.
- Tính xác suất có phần tử trùng và số phần tử phân biệt kỳ vọng.
- Dùng phân phối nhị thức và siêu bội để phân tích số phần tử thuộc một nhóm.
- So sánh kỳ vọng và phương sai của hai cách lấy mẫu.
- Ước lượng số lần rút cần thiết khi muốn thu được một số phần tử phân biệt.
- Chọn cách lấy mẫu phù hợp với thuật toán và ràng buộc bộ nhớ.

## 1. Mô hình tập hữu hạn và quy ước

Gọi tập dữ liệu hữu hạn là:

\[
U=\{u_1,u_2,\ldots,u_N\},
\]

trong đó \(N\ge1\). Ta thực hiện \(m\) lần lấy mẫu. Với lấy mẫu không hoàn lại, cần có \(0\le m\le N\); không thể lấy hơn \(N\) phần tử phân biệt từ tập chỉ có \(N\) phần tử.

Trong bài này, “lấy mẫu đều” có nghĩa:

- Mỗi phần tử đang có trong tập được chọn với xác suất như nhau ở lần rút kế tiếp.
- Nếu lấy không hoàn lại, mọi tập con kích thước \(m\) có xác suất được chọn bằng nhau.
- Nếu lấy có hoàn lại, mỗi lần rút độc lập và mỗi phần tử có xác suất \(1/N\).

Cần phân biệt **lần rút** với **phần tử phân biệt**. Khi có hoàn lại, cùng một phần tử có thể xuất hiện nhiều lần trong danh sách kết quả. Khi không hoàn lại, mỗi phần tử xuất hiện nhiều nhất một lần.

Ta cũng cần phân biệt mẫu có thứ tự và tập mẫu không thứ tự. Một chuỗi rút ghi lại thứ tự xuất hiện; một tập mẫu chỉ ghi những phần tử được chọn. Công thức xác suất có thể khác nhau tùy ta đang xét đối tượng nào.

## 2. Lấy mẫu có hoàn lại

Sau mỗi lần chọn, phần tử được đưa trở lại tập trước lần rút tiếp theo. Vì vậy, ở mọi lần rút, tập ứng viên vẫn có \(N\) phần tử.

Nếu chọn đều, với mỗi lần rút \(t\):

\[
P(X_t=u_i)=\frac1N.
\]

Các biến \(X_1,\ldots,X_m\) độc lập và cùng phân phối. Xác suất của một chuỗi rút cụ thể \((u_{i_1},\ldots,u_{i_m})\) là:

\[
P(X_1=u_{i_1},\ldots,X_m=u_{i_m})
=\frac1{N^m}.
\]

Một phần tử có thể xuất hiện 0, 1 hoặc nhiều lần. Ví dụ, khi rút 3 lần từ \(U=\{A,B,C\}\), chuỗi \(A,B,A\) là hợp lệ và có xác suất \(1/27\).

### Ưu điểm

- Các lần rút độc lập, thuận tiện cho việc dùng mô hình Bernoulli và phân phối nhị thức.
- Có thể lấy nhiều hơn \(N\) mẫu vì một phần tử được phép xuất hiện lại.
- Cài đặt đơn giản: mỗi lần chọn một chỉ số ngẫu nhiên trong khoảng \(0\) đến \(N-1\).
- Phù hợp với mô phỏng Monte Carlo, nơi cần các phép thử độc lập cùng phân phối.

### Hạn chế

- Có thể chọn lặp lại cùng một phần tử, nên số phần tử phân biệt thường nhỏ hơn số lần rút.
- Nếu thuật toán cần \(m\) phần tử khác nhau, phải phát hiện và xử lý trùng hoặc tiếp tục rút cho đến khi đủ.
- Khi \(m\) lớn so với \(N\), số lần rút lặp tăng đáng kể.

## 3. Lấy mẫu không hoàn lại

Sau khi một phần tử được chọn, phần tử đó bị loại khỏi tập ứng viên. Nếu đã chọn \(t\) phần tử khác nhau, lần rút tiếp theo chọn đều trong \(N-t\) phần tử còn lại.

Xác suất chọn một chuỗi có thứ tự gồm \(m\) phần tử phân biệt cụ thể là:

\[
P(X_1=u_{i_1},\ldots,X_m=u_{i_m})
=\frac1{N(N-1)\cdots(N-m+1)}.
\]

Đặt ký hiệu giai thừa giảm:

\[
(N)_m=N(N-1)\cdots(N-m+1),
\]

ta có xác suất chuỗi cụ thể bằng \(1/(N)_m\).

Nếu không quan tâm thứ tự, mỗi tập con kích thước \(m\) có xác suất:

\[
P(S)=\frac1{\binom Nm}.
\]

Không có phần tử nào xuất hiện hai lần trong cùng một mẫu.

### Vì sao các lần rút phụ thuộc nhau?

Ở lần đầu, một phần tử bất kỳ có xác suất \(1/N\) được chọn. Nếu phần tử đó đã được lấy, xác suất chọn lại nó ở lần sau bằng 0. Xác suất chọn từng phần tử còn lại tăng lên vì mẫu số giảm từ \(N\) xuống \(N-1\).

Do đó, các lần rút không độc lập. Chẳng hạn:

\[
P(X_2=u_j\mid X_1=u_i)=
\begin{cases}
0,&i=j,\\
1/(N-1),&i\ne j.
\end{cases}
\]

Không được nhân các xác suất \(1/N\) như thể tập ứng viên được khôi phục sau mỗi lần rút.

### Ưu điểm và hạn chế

Lấy mẫu không hoàn lại bảo đảm mọi phần tử trong mẫu đều khác nhau và thường phù hợp khi cần chọn một tập con đại diện từ tập hữu hạn. Tuy nhiên, các kết quả phụ thuộc nhau; công thức dành cho các phép thử độc lập không thể áp dụng trực tiếp.

## 4. So sánh xác suất của một mẫu

Giả sử \(N=5\), tập dữ liệu là \(\{A,B,C,D,E\}\), và ta lấy \(m=3\) lần.

Với lấy mẫu có hoàn lại, chuỗi \(A,B,A\) có xác suất:

\[
P(A,B,A)=\frac15\cdot\frac15\cdot\frac15=\frac1{125}.
\]

Với lấy mẫu không hoàn lại, chuỗi \(A,B,A\) không thể xảy ra vì \(A\) đã bị loại sau lần rút đầu. Một chuỗi phân biệt cụ thể như \(A,B,C\) có xác suất:

\[
P(A,B,C)=\frac15\cdot\frac14\cdot\frac13=\frac1{60}.
\]

Tập không thứ tự \(\{A,B,C\}\) có \(3!=6\) thứ tự khác nhau, nên:

\[
P(\{A,B,C\})=\frac6{60}=\frac1{10}
=\frac1{\binom53}.
\]

Bảng sau tóm tắt khác biệt:

| Đặc điểm | Có hoàn lại | Không hoàn lại |
|---|---|---|
| Số phần tử ứng viên mỗi lần | Luôn là \(N\) | Giảm sau mỗi lần rút |
| Xác suất một phần tử ở lần đầu | \(1/N\) | \(1/N\) |
| Xác suất chọn lại phần tử đã rút | \(1/N\) ở mỗi lần mới | \(0\) |
| Các lần rút | Độc lập nếu phân phối cố định | Phụ thuộc |
| Phần tử trùng | Có thể | Không thể |
| Số lần rút tối đa | Không giới hạn bởi \(N\) | \(N\) |
| Phân phối số thành công trong một nhóm | Nhị thức | Siêu bội |

Ở cột có hoàn lại, xác suất \(1/N\) là xác suất chọn lại **một phần tử cụ thể** đã xuất hiện. Nếu đã gặp \(t\) phần tử phân biệt, xác suất lần rút tiếp theo rơi vào bất kỳ phần tử nào đã gặp là \(t/N\).

## 5. Xác suất xuất hiện phần tử trùng

Với lấy mẫu có hoàn lại và chọn đều, xác suất không có phần tử trùng trong \(m\) lần rút là:

\[
P(\text{không trùng})
=\frac{N}{N}\cdot\frac{N-1}{N}\cdots
\frac{N-m+1}{N}
=\frac{(N)_m}{N^m},
\]

với \(m\le N\). Do đó:

\[
P(\text{có ít nhất một lần trùng})
=1-\frac{(N)_m}{N^m}.
\]

Với lấy mẫu không hoàn lại, xác suất có phần tử trùng bằng 0 theo định nghĩa.

Khi \(m\) nhỏ hơn nhiều so với \(\sqrt N\), có thể dùng xấp xỉ birthday:

\[
P(\text{có trùng})
\approx \frac{m(m-1)}{2N}.
\]

Xấp xỉ này hữu ích khi xác suất trùng còn nhỏ. Khi \(m\) tiến gần cỡ \(\sqrt N\), khả năng xuất hiện ít nhất một cặp trùng đã trở nên đáng kể; không nên tiếp tục dùng biểu thức tuyến tính như một xác suất chính xác khi nó không còn nhỏ.

### Số cặp trùng kỳ vọng

Xét mỗi cặp vị trí rút \((i,j)\), với \(i<j\). Trong mô hình có hoàn lại, xác suất hai vị trí chứa cùng phần tử là \(1/N\). Có \(\binom m2\) cặp vị trí, nên số cặp trùng kỳ vọng là:

\[
E[\text{số cặp trùng}]
=\binom m2\frac1N
=\frac{m(m-1)}{2N}.
\]

Đây là kỳ vọng của **số cặp vị trí bằng nhau**, không phải xác suất có ít nhất một lần trùng. Nếu một phần tử xuất hiện ba lần, nó tạo ra ba cặp trùng.

## 6. Số phần tử phân biệt kỳ vọng

Gọi \(D\) là số phần tử phân biệt xuất hiện sau \(m\) lần rút có hoàn lại.

Với mỗi phần tử \(u_i\), đặt biến chỉ báo:

\[
I_i=
\begin{cases}
1,&u_i\text{ xuất hiện ít nhất một lần},\\
0,&\text{ngược lại}.
\end{cases}
\]

Khi đó:

\[
D=\sum_{i=1}^{N}I_i.
\]

Một phần tử cụ thể không xuất hiện trong một lần rút với xác suất \(1-1/N\). Vì các lần rút độc lập, xác suất nó không xuất hiện trong cả \(m\) lần là:

\[
P(I_i=0)=\left(1-\frac1N\right)^m.
\]

Do đó:

\[
E[I_i]=P(I_i=1)
=1-\left(1-\frac1N\right)^m.
\]

Dùng tính tuyến tính của kỳ vọng:

\[
\boxed{
E[D]=N\left(1-\left(1-\frac1N\right)^m\right).
}
\]

Với lấy mẫu không hoàn lại, mọi lần rút đều là phần tử mới, nên số phần tử phân biệt luôn bằng \(m\) và kỳ vọng cũng bằng \(m\).

### Ví dụ

Có \(N=10\) phần tử và lấy \(m=3\) lần có hoàn lại:

\[
E[D]=10\left(1-\left(\frac9{10}\right)^3\right)
=2.71.
\]

Số lần rút là 3 nhưng số phần tử phân biệt kỳ vọng chỉ là 2.71. Giá trị kỳ vọng không cần là số nguyên vì nó là trung bình qua nhiều lần chạy độc lập của thí nghiệm.

Nếu lấy 3 phần tử không hoàn lại, số phần tử phân biệt luôn bằng 3.

## 7. Đếm số thành công: nhị thức và siêu bội

Giả sử trong \(N\) phần tử có \(K\) phần tử mang một thuộc tính được gọi là “thành công”. Ví dụ, \(K\) bản ghi là lỗi trong một tập dữ liệu \(N\) bản ghi. Ta lấy \(m\) mẫu và gọi \(X\) là số mẫu thành công.

### Có hoàn lại: phân phối nhị thức

Mỗi lần rút có xác suất thành công không đổi:

\[
p=\frac KN.
\]

Các lần rút độc lập, nên:

\[
X\sim\operatorname{Binomial}(m,p).
\]

Xác suất có đúng \(x\) lần thành công là:

\[
P(X=x)=\binom mx p^x(1-p)^{m-x}.
\]

Kỳ vọng và phương sai:

\[
E[X]=mp,
\]

\[
\operatorname{Var}(X)=mp(1-p).
\]

### Không hoàn lại: phân phối siêu bội

Các lần rút phụ thuộc nhau vì số phần tử thành công còn lại thay đổi. Khi đó:

\[
X\sim\operatorname{Hypergeometric}(N,K,m).
\]

Xác suất có đúng \(x\) phần tử thành công là:

\[
P(X=x)=
\frac{\binom Kx\binom{N-K}{m-x}}{\binom Nm}.
\]

Công thức chỉ có giá trị với các \(x\) hợp lệ:

\[
\max(0,m-(N-K))\le x\le\min(K,m).
\]

Kỳ vọng và phương sai:

\[
E[X]=m\frac KN=mp,
\]

\[
\operatorname{Var}(X)
=mp(1-p)\frac{N-m}{N-1},
\]

với \(N>1\).

Hai mô hình có cùng kỳ vọng số thành công, nhưng phương sai của lấy mẫu không hoàn lại nhỏ hơn hoặc bằng phương sai có hoàn lại. Hệ số:

\[
\frac{N-m}{N-1}
\]

được gọi là hệ số hiệu chỉnh quần thể hữu hạn (finite population correction) trong công thức phương sai theo quy ước này.

### Ví dụ số

Giả sử \(N=10\), trong đó \(K=4\) phần tử là lỗi, và lấy \(m=3\) mẫu. Khi đó \(p=0.4\).

Cả hai mô hình đều có:

\[
E[X]=3\cdot0.4=1.2.
\]

Có hoàn lại:

\[
\operatorname{Var}(X)=3\cdot0.4\cdot0.6=0.72.
\]

Không hoàn lại:

\[
\operatorname{Var}(X)
=0.72\cdot\frac{10-3}{10-1}
=0.56.
\]

Lấy mẫu không hoàn lại vẫn có thể cho 0, 1, 2 hoặc 3 lỗi, nhưng độ phân tán của số lỗi nhỏ hơn vì một bản ghi không thể được chọn lặp lại.

## 8. Xác suất tìm thấy ít nhất một phần tử thuộc nhóm

Với \(K\) phần tử thành công trong tập \(N\), xác suất không lấy được phần tử thành công nào khác nhau giữa hai mô hình.

Có hoàn lại:

\[
P(X=0)=\left(1-\frac KN\right)^m.
\]

Vì vậy:

\[
P(X\ge1)=1-\left(1-\frac KN\right)^m.
\]

Không hoàn lại, để không có thành công, cả \(m\) phần tử phải được chọn từ \(N-K\) phần tử không thành công:

\[
P(X=0)=\frac{\binom{N-K}{m}}{\binom Nm},
\]

nếu \(m\le N-K\); nếu \(m>N-K\), xác suất này bằng 0. Do đó:

\[
P(X\ge1)
=1-\frac{\binom{N-K}{m}}{\binom Nm}.
\]

Công thức này hữu ích khi phân tích kiểm tra lỗi, lấy mẫu kiểm toán hoặc thuật toán cần tìm ít nhất một phần tử có tính chất cụ thể.

## 9. Phương sai của trung bình mẫu

Giả sử mỗi phần tử \(u_i\) mang giá trị số \(x_i\). Trung bình của toàn bộ quần thể là:

\[
\mu=\frac1N\sum_{i=1}^{N}x_i.
\]

Sau \(m\) lần rút, trung bình mẫu là:

\[
\bar X=\frac1m\sum_{j=1}^{m}X_j.
\]

Nếu lấy mẫu có hoàn lại, các \(X_j\) độc lập và cùng phân phối đều trên quần thể. Đặt phương sai quần thể theo mẫu số \(N\):

\[
\sigma^2=\frac1N\sum_{i=1}^{N}(x_i-\mu)^2.
\]

Khi đó:

\[
E[\bar X]=\mu,\qquad
\operatorname{Var}(\bar X)=\frac{\sigma^2}{m}.
\]

Nếu lấy mẫu không hoàn lại theo mẫu ngẫu nhiên đơn đều, đặt phương sai quần thể hiệu chỉnh:

\[
S^2=\frac1{N-1}\sum_{i=1}^{N}(x_i-\mu)^2.
\]

Khi đó:

\[
E[\bar X]=\mu,
\]

\[
\operatorname{Var}(\bar X)
=\frac{S^2}{m}\left(1-\frac mN\right).
\]

Thành phần \(1-m/N\) cho thấy khi mẫu chiếm tỷ lệ lớn trong quần thể, phương sai của trung bình mẫu giảm. Nếu \(m=N\), ta đã lấy toàn bộ quần thể và trung bình mẫu bằng chính xác \(\mu\), nên phương sai bằng 0.

Công thức phương sai không hoàn lại giả định chọn ngẫu nhiên đơn đều. Nếu mẫu được chọn có trọng số, theo cụm hoặc theo một thiết kế khác, cần dùng công thức phù hợp với thiết kế đó.

## 10. Chi phí để thu được k phần tử phân biệt

Một tình huống thường gặp là thuật toán rút có hoàn lại nhưng yêu cầu cuối cùng phải có \(k\) phần tử khác nhau. Cách đơn giản là tiếp tục rút và bỏ qua phần tử đã xuất hiện.

Giả sử hiện tại đã có \(j\) phần tử phân biệt. Có \(N-j\) phần tử chưa xuất hiện, nên xác suất lần rút tiếp theo cho một phần tử mới là:

\[
p_j=\frac{N-j}{N}.
\]

Số lần rút cần chờ để có thêm một phần tử mới có phân phối hình học và kỳ vọng:

\[
E[W_j]=\frac1{p_j}=\frac N{N-j}.
\]

Để thu được \(k\) phần tử phân biệt, cộng kỳ vọng thời gian chờ ở các giai đoạn \(j=0,\ldots,k-1\):

\[
\begin{aligned}
E[T_k]
&=\sum_{j=0}^{k-1}\frac N{N-j}\\
&=N\left(\frac1N+\frac1{N-1}+\cdots+\frac1{N-k+1}\right)\\
&=N(H_N-H_{N-k}),
\end{aligned}
\]

trong đó \(H_n=\sum_{i=1}^{n}1/i\) là số điều hòa và \(H_0=0\).

Nếu \(k=N\), ta có:

\[
E[T_N]=NH_N=\Theta(N\log N).
\]

Trong khi đó, lấy mẫu không hoàn lại chỉ cần đúng \(k\) lần rút để thu được \(k\) phần tử phân biệt. Đây là khác biệt lớn về chi phí khi mục tiêu là lấy nhiều phần tử duy nhất.

Nếu \(k\) nhỏ so với \(N\), số lần rút bổ sung do trùng có thể ít. Khi \(k\) tiến gần \(N\), xác suất rút được phần tử mới giảm mạnh và chi phí kỳ vọng tăng nhanh.

## 11. Cài đặt lấy mẫu trong thuật toán

### Lấy mẫu có hoàn lại

Mỗi lần chọn độc lập một chỉ số:

    function sample_with_replacement(A, m):
        N = length(A)
        result = []

        repeat m times:
            j = random_integer(0, N - 1)
            result.append(A[j])

        return result

Nếu bộ sinh số ngẫu nhiên chọn đều, thuật toán thực hiện \(m\) lần rút và có thời gian \(O(m)\), chưa tính chi phí khởi tạo kết quả. Kết quả có thể chứa phần tử trùng.

### Lấy mẫu không hoàn lại bằng partial Fisher-Yates

Nếu có thể truy cập ngẫu nhiên và hoán đổi phần tử trong mảng, ta chỉ cần thực hiện \(k\) bước đầu của Fisher-Yates:

    function sample_without_replacement(A, k):
        N = length(A)

        if k < 0 or k > N:
            return INVALID_SIZE

        for i from 0 to k - 1:
            j = random_integer(i, N - 1)
            swap(A[i], A[j])

        return A[0 .. k - 1]

Ở bước \(i\), chọn đều một vị trí từ \(i\) đến \(N-1\), đổi phần tử đó vào vị trí \(i\), rồi không xét lại vùng đã cố định. Mỗi phần tử chỉ được chọn một lần. Thuật toán dùng \(O(k)\) lần đổi chỗ và \(O(1)\) bộ nhớ phụ nếu được phép sửa mảng đầu vào.

Nếu không được phép thay đổi dữ liệu gốc, có thể làm việc trên một bản sao, khi đó cần thêm \(O(N)\) bộ nhớ để sao chép mảng.

### Lấy mẫu không hoàn lại từ luồng: reservoir sampling

Khi dữ liệu đến theo luồng và không biết trước kích thước hoặc không thể lưu toàn bộ, reservoir sampling duy trì một mẫu gồm \(k\) phần tử:

    function reservoir_sample(stream, k):
        R = first k items from stream
        i = k

        for each x in remaining stream:
            j = random_integer(0, i)
            if j < k:
                R[j] = x
            i = i + 1

        return R

Giả sử luồng có ít nhất \(k\) phần tử. Ở lần xử lý phần tử mới thứ \(i+1\) (đánh số từ 1), thuật toán chọn một số nguyên đều trong \(0,\ldots,i\). Nếu số đó nhỏ hơn \(k\), phần tử mới thay thế một vị trí trong reservoir. Biến đếm \(i\) cho phép xử lý luồng mà không cần biết trước tổng số phần tử \(N\).

Sau khi đọc \(N\) phần tử, mọi tập con kích thước \(k\) có xác suất như nhau. Thuật toán cần \(O(N)\) thời gian để đọc luồng và \(O(k)\) bộ nhớ.

### Vì sao reservoir sampling cho mẫu đều?

Sau khi đọc \(t\) phần tử, giả sử reservoir là một tập con đều kích thước \(k\) trong \(t\) phần tử. Khi phần tử mới đến ở vị trí \(t+1\):

- Xác suất không thay thế phần tử nào là \((t+1-k)/(t+1)\).
- Mỗi phần tử mới được chọn vào reservoir với xác suất \(k/(t+1)\).
- Nếu được chọn, vị trí thay thế được chọn đều trong \(k\) vị trí.

Nhờ vậy, mọi tập con kích thước \(k\) của \(t+1\) phần tử tiếp tục có xác suất bằng nhau. Theo quy nạp, reservoir cuối cùng là mẫu ngẫu nhiên đơn đều không hoàn lại.

## 12. Chọn mô hình nào cho phân tích thuật toán?

**Dùng có hoàn lại** khi các phép thử cần độc lập, một phần tử có thể được chọn nhiều lần, hoặc thuật toán là mô phỏng lặp lại từ cùng một phân phối. Ví dụ: Monte Carlo ước lượng xác suất, lấy mẫu điểm ngẫu nhiên độc lập hoặc chạy nhiều phép thử độc lập trên một tập ứng viên cố định.

**Dùng không hoàn lại** khi cần một tập con gồm các phần tử khác nhau, muốn tránh lặp bản ghi, hoặc muốn lấy mẫu đại diện từ một quần thể hữu hạn. Ví dụ: chọn tập kiểm thử không trùng, lấy mẫu kiểm toán, tạo tập huấn luyện/đánh giá tách biệt hoặc chọn \(k\) bản ghi để kiểm tra thủ công.

Khi phân tích, hãy hỏi:

1. Thuật toán cần \(m\) lần rút hay \(m\) phần tử phân biệt?
2. Các lần rút có thật sự độc lập không?
3. Quần thể có hữu hạn và kích thước \(N\) đã biết không?
4. Mẫu có được chọn đều hay có trọng số?
5. Ta cần xác suất có ít nhất một thành công, số thành công kỳ vọng, phương sai hay thời gian để đủ phần tử khác nhau?
6. Có thể lưu toàn bộ dữ liệu và hoán đổi mảng, hay phải xử lý luồng một lượt?

Câu trả lời quyết định mô hình phân phối và công thức được phép sử dụng.

## 13. Những lỗi thường gặp

**Giả định lấy mẫu không hoàn lại là độc lập.** Sau mỗi lần rút, tập ứng viên thay đổi; xác suất có điều kiện ở lần sau phụ thuộc các phần tử đã lấy.

**Dùng phân phối nhị thức cho lấy mẫu không hoàn lại.** Số thành công trong mẫu không hoàn lại tuân theo phân phối siêu bội trong mô hình lấy mẫu đều.

**Nghĩ hai cách có kỳ vọng số thành công khác nhau.** Với cùng \(N,K,m\), cả hai đều có kỳ vọng \(mK/N\); khác biệt nằm ở phương sai và cấu trúc phụ thuộc.

**Nhầm số lần rút với số phần tử phân biệt.** Có hoàn lại có thể rút \(m\) lần nhưng nhận ít hơn \(m\) phần tử khác nhau.

**Nhầm xác suất có ít nhất một cặp trùng với số cặp trùng kỳ vọng.** Một lần xuất hiện ba bản sao tạo ba cặp trùng, nhưng chỉ là một giá trị bị lặp.

**Dùng xấp xỉ birthday khi xác suất trùng đã lớn.** Công thức \(m(m-1)/(2N)\) là xấp xỉ cho vùng xác suất nhỏ, không phải công thức chính xác cho mọi \(m\).

**Dùng công thức siêu bội cho lấy mẫu có trọng số.** Nếu các phần tử không có xác suất chọn như nhau, phải mô tả thiết kế lấy mẫu cụ thể.

**Nghĩ lấy mẫu không hoàn lại luôn nhanh hơn.** Một thuật toán rejection sampling có hoàn lại để tìm \(k\) phần tử duy nhất có thể tốn nhiều lần rút khi \(k\) gần \(N\); nhưng thuật toán lấy mẫu không hoàn lại cũng có chi phí triển khai riêng tùy dữ liệu có truy cập ngẫu nhiên hay chỉ là luồng.

**Không kiểm tra điều kiện \(m\le N\).** Lấy mẫu không hoàn lại với \(m>N\) là không khả thi.

## 14. Quy trình phân tích xác suất lấy mẫu

Khi một thuật toán có bước lấy mẫu, hãy làm theo trình tự:

1. **Xác định quần thể.** Ghi rõ \(N\), các nhóm phần tử và thuộc tính cần quan sát.
2. **Xác định quy tắc hoàn lại.** Phần tử đã lấy có thể xuất hiện lại không?
3. **Xác định phân phối.** Mỗi phần tử có xác suất như nhau hay có trọng số?
4. **Kiểm tra tính độc lập.** Có hoàn lại với phân phối cố định thường cho các lần rút độc lập; không hoàn lại tạo phụ thuộc.
5. **Chọn biến ngẫu nhiên.** Ví dụ số thành công \(X\), số phần tử phân biệt \(D\), số lần rút \(T\), hoặc trung bình mẫu \(\bar X\).
6. **Chọn công cụ xác suất.** Nhị thức, siêu bội, chỉ báo, kỳ vọng tuyến tính, phương sai hoặc phân phối hình học.
7. **Tính chi phí thuật toán.** Bao gồm số lần rút, phát hiện trùng, lưu mẫu và xử lý dữ liệu.
8. **Nêu loại kết quả.** Phân biệt xác suất chính xác, kỳ vọng, phương sai, cận xác suất và độ phức tạp kỳ vọng.
9. **Kiểm tra trường hợp biên.** \(m=0\), \(m=N\), \(m>N\), \(K=0\), \(K=N\) và \(N=1\).

## 15. Tự kiểm tra cách hiểu

**Tình huống 1.** Lấy mẫu có hoàn lại có cho phép một phần tử xuất hiện nhiều lần không? Có. Sau mỗi lần rút, phần tử được đưa lại vào tập ứng viên.

**Tình huống 2.** Vì sao các lần rút không hoàn lại phụ thuộc nhau? Vì phần tử đã chọn bị loại khỏi tập ứng viên, làm thay đổi xác suất có điều kiện ở lần rút tiếp theo.

**Tình huống 3.** Lấy \(m\) lần có hoàn lại từ \(N\) phần tử, xác suất không có phần tử trùng là bao nhiêu? \((N)_m/N^m\), với \(m\le N\).

**Tình huống 4.** Số phần tử phân biệt kỳ vọng sau \(m\) lần lấy đều có hoàn lại là bao nhiêu? \(N(1-(1-1/N)^m)\).

**Tình huống 5.** Số thành công trong mẫu có hoàn lại và không hoàn lại tuân theo phân phối nào? Lần lượt là nhị thức và siêu bội trong mô hình lấy mẫu đều.

**Tình huống 6.** Hai mô hình có cùng kỳ vọng số thành công không? Có, đều bằng \(mK/N\), nhưng phương sai không hoàn lại nhỏ hơn do hệ số hiệu chỉnh quần thể hữu hạn.

**Tình huống 7.** Nếu cần lấy \(k\) phần tử khác nhau từ luồng dữ liệu một lượt, thuật toán nào phù hợp? Reservoir sampling, dùng \(O(k)\) bộ nhớ và \(O(N)\) thời gian đọc luồng.

**Tình huống 8.** Nếu lấy có hoàn lại cho đến khi thu được \(k\) phần tử khác nhau, kỳ vọng số lần rút là bao nhiêu? \(N(H_N-H_{N-k})\).

## Kết luận

Lấy mẫu có hoàn lại giữ nguyên quần thể sau mỗi lần rút, tạo các phép thử độc lập và cho phép phần tử trùng. Lấy mẫu không hoàn lại loại phần tử đã chọn, tạo các phép rút phụ thuộc nhưng bảo đảm mẫu không có bản ghi lặp. Với cùng một quần thể và cỡ mẫu, số thành công có cùng kỳ vọng nhưng phân phối và phương sai khác nhau: nhị thức cho mô hình có hoàn lại, siêu bội cho mô hình không hoàn lại. Trong phân tích thuật toán, cần chọn đúng mô hình trước khi tính xác suất, số phần tử phân biệt hoặc chi phí kỳ vọng; nếu cần mẫu duy nhất từ mảng có thể dùng partial Fisher-Yates, còn khi xử lý luồng một lượt có thể dùng reservoir sampling.
