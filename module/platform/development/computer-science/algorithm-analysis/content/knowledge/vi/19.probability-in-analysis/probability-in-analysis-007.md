# Phân bố đều, hoán vị ngẫu nhiên và lấy mẫu

Trong phân tích thuật toán, xác suất giúp mô tả những đầu vào hoặc lựa chọn ngẫu nhiên mà ta không thể xem như một trường hợp cố định. Một mô hình phổ biến là chọn đều một phần tử từ một tập hữu hạn, tạo một hoán vị ngẫu nhiên của dữ liệu hoặc lấy một mẫu ngẫu nhiên từ tập lớn hay luồng dữ liệu. Để kết quả phân tích có ý nghĩa, ta phải nói rõ không gian mẫu, xác suất của từng kết quả và cách thuật toán tạo ra lựa chọn đó.

Một phân bố đều trên tập hữu hạn \(\Omega\) gán xác suất như nhau cho mọi kết quả cơ bản:

\[
\Pr[X=x]=\frac{1}{|\Omega|}
\quad\text{với mọi }x\in\Omega.
\]

Vì vậy, xác suất của một biến cố \(A\subseteq\Omega\) là:

\[
\Pr[A]=\frac{|A|}{|\Omega|}.
\]

Đối với hoán vị, phân bố đều có nghĩa là mỗi trong \(n!\) thứ tự có xác suất \(1/n!\). Thuật toán Fisher–Yates tạo được phân bố này trong \(O(n)\) thời gian. Với lấy mẫu không hoàn lại, ta có thể dùng một phần của Fisher–Yates khi biết trước kích thước tập, hoặc dùng Reservoir Sampling khi dữ liệu đến theo luồng và chưa biết trước tổng số phần tử.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng các mô hình tiệm cận, khấu hao và xác suất. Ta sẽ phân biệt phân bố đều với việc chọn ngẫu nhiên tùy ý, chứng minh tính đúng đắn của hoán vị và lấy mẫu, kiểm tra sai lệch do bộ sinh số ngẫu nhiên, rồi dùng các tính chất xác suất để tính kỳ vọng trong phân tích thuật toán.

Sau bài học, bạn có thể:

- Xác định không gian mẫu và phân bố xác suất của một phép chọn.
- Tính xác suất biến cố trong phân bố đều hữu hạn bằng phép đếm.
- Phân biệt lấy mẫu có hoàn lại, không hoàn lại và lấy mẫu theo thứ tự.
- Giải thích vì sao hoán vị ngẫu nhiên phải cho mọi thứ tự xác suất \(1/n!\).
- Mô tả và chứng minh thuật toán Fisher–Yates.
- Dùng partial Fisher–Yates để lấy một mẫu đều có kích thước \(k\).
- Dùng Reservoir Sampling để lấy mẫu đều từ luồng dữ liệu.
- Nhận diện sai lệch do phép modulo hoặc cách xáo trộn không đúng.
- Tính kỳ vọng bằng biến chỉ thị và tính tuyến tính của kỳ vọng.
- Phân biệt phân tích trung bình trên đầu vào ngẫu nhiên với kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán.

## 1. Không gian mẫu và phân bố đều

Một phép thử ngẫu nhiên có thể tạo ra nhiều kết quả. Tập hợp tất cả kết quả cơ bản có thể xảy ra được gọi là không gian mẫu, ký hiệu \(\Omega\). Một phân bố xác suất chỉ rõ mỗi kết quả hoặc biến cố có xác suất bao nhiêu.

Trong bài học này, ta thường xét không gian mẫu hữu hạn và phân bố đều. Nếu có \(N=|\Omega|\) kết quả cơ bản, mỗi kết quả có xác suất:

\[
\Pr[\omega]=\frac{1}{N}.
\]

Với biến cố \(A\), tức một tập con của \(\Omega\):

\[
\Pr[A]=\sum_{\omega\in A}\Pr[\omega]
=\frac{|A|}{N}.
\]

Công thức đếm này chỉ đúng khi mọi kết quả cơ bản trong \(\Omega\) có xác suất như nhau.

### Ví dụ: chọn một số từ 1 đến 6

Nếu một phép chọn công bằng tạo ra một trong sáu số \(1,2,\ldots,6\), thì:

\[
\Omega=\{1,2,3,4,5,6\}
\]

và mỗi số có xác suất \(1/6\).

Biến cố “chọn được số chẵn” là:

\[
A=\{2,4,6\}.
\]

Do đó:

\[
\Pr[A]=\frac{3}{6}=\frac12.
\]

### Kết quả cơ bản và biến cố không giống nhau

Không phải mọi biến cố đều có xác suất bằng nhau. Trong ví dụ trên, biến cố “chọn số 1” có xác suất \(1/6\), còn biến cố “chọn số chẵn” có xác suất \(1/2\). Tính đều áp dụng cho các kết quả cơ bản của không gian mẫu, không có nghĩa mọi nhóm kết quả đều có xác suất bằng nhau.

Khi mô tả một thuật toán ngẫu nhiên, cần chỉ rõ kết quả cơ bản là gì. Nếu thuật toán chọn một số nguyên đều, không gian mẫu là các số nguyên trong khoảng. Nếu thuật toán chọn một hoán vị đều, không gian mẫu là tập tất cả hoán vị.

## 2. Chọn đều một số nguyên trong một khoảng

Nhiều thuật toán cần chọn một chỉ số nguyên đều trong khoảng đóng \([a,b]\). Đặt:

\[
M=b-a+1.
\]

Mục tiêu là tạo \(J\) sao cho:

\[
\Pr[J=j]=\frac1M
\quad\text{với mọi }j\in\{a,\ldots,b\}.
\]

Nếu bộ sinh số ngẫu nhiên đã cung cấp phép chọn nguyên không chệch trong khoảng, có thể dùng trực tiếp. Nếu phải xây dựng từ các bit ngẫu nhiên, cần cẩn thận với phép modulo.

### Vì sao phép modulo có thể gây sai lệch?

Giả sử ta lấy một số \(X\) đều trong \(\{0,\ldots,15\}\), rồi tính:

\[
J=X\bmod 10.
\]

Có 16 giá trị đầu vào nhưng chỉ có 10 kết quả. Các phần dư \(0,1,\ldots,5\) xuất hiện hai lần, còn \(6,7,8,9\) chỉ xuất hiện một lần. Vì thế:

\[
\Pr[J=j]=
\begin{cases}
2/16,&0\leq j\leq5,\\
1/16,&6\leq j\leq9.
\end{cases}
\]

Kết quả không đều. Nguyên nhân là 16 không chia hết cho 10.

### Rejection sampling để loại sai lệch

Một cách tạo số nguyên đều trong \([0,M-1]\) từ bit ngẫu nhiên:

1. Chọn số bit \(b=\lceil\log_2 M\rceil\).
2. Sinh số nguyên \(X\) đều trong \([0,2^b-1]\).
3. Nếu \(X\geq M\), loại kết quả và sinh lại.
4. Nếu \(X<M\), trả về \(X\).

Mỗi giá trị được chấp nhận có đúng một cách biểu diễn trong tập ứng viên, nên các kết quả \(0,\ldots,M-1\) có xác suất bằng nhau sau khi điều kiện chấp nhận được áp dụng.

~~~text
UNIFORM-INTEGER(M):
    require M >= 1
    if M == 1:
        return 0

    b = ceil(log2(M))
    repeat:
        x = RANDOM-b-BITS()
    until x < M

    return x
~~~

Để chọn trong \([a,b]\), trả về \(a+\text{UNIFORM-INTEGER}(b-a+1)\).

Nếu \(M\) là lũy thừa của 2, mọi mẫu bit đều hợp lệ và không cần loại. Với \(M\) bất kỳ, xác suất một lần thử được chấp nhận là \(M/2^b\), ít nhất \(1/2\). Vì vậy, số lần thử kỳ vọng nhỏ hơn hoặc bằng \(2\).

### Giả thiết về bộ sinh ngẫu nhiên

Các chứng minh trong bài học giả định mỗi lần gọi bộ sinh trả về kết quả đều và độc lập theo mô hình xác suất. Trong chương trình thực tế, bộ sinh giả ngẫu nhiên là một thuật toán xác định từ seed; ta thường phân tích nó như nguồn ngẫu nhiên lý tưởng khi chất lượng của bộ sinh đủ phù hợp với mục tiêu. Nếu cần bảo mật, phải dùng bộ sinh mật mã phù hợp. Nếu cần tái lập thí nghiệm, ghi lại seed và phiên bản bộ sinh.

## 3. Phân bố đều trên tập hoán vị

Cho \(n\) phần tử phân biệt:

\[
A=\{a_1,a_2,\ldots,a_n\}.
\]

Một hoán vị là một cách sắp xếp cả \(n\) phần tử. Số hoán vị là:

\[
|\mathcal{P}(A)|=n!.
\]

Một hoán vị ngẫu nhiên đều phải thỏa:

\[
\boxed{
\Pr[\pi]=\frac1{n!}
\quad\text{với mọi }\pi\in\mathcal{P}(A).
}
\]

Không chỉ cần mỗi phần tử có xác suất bằng nhau ở từng vị trí. Ta cần mọi thứ tự đầy đủ đều có xác suất như nhau.

### Vì sao tính đều quan trọng?

Một hoán vị đều có các tính chất hữu ích:

- Mỗi phần tử có xác suất \(1/n\) xuất hiện ở một vị trí cố định.
- Với hai phần tử phân biệt \(x,y\), xác suất \(x\) đứng trước \(y\) bằng \(1/2\).
- Mỗi thứ hạng của một phần tử cố định có xác suất \(1/n\).
- Không có thứ tự cụ thể nào được ưu tiên bởi cách xáo trộn.

Các tính chất này hỗ trợ phân tích kỳ vọng của thuật toán, chẳng hạn phân tích số lần so sánh, số nghịch thế hoặc vị trí trung bình của một phần tử.

### Hoán vị đều khác với chọn ngẫu nhiên một số lần tùy ý

Nếu ta chỉ thực hiện một số lần đổi chỗ ngẫu nhiên, điều đó không tự động tạo ra hoán vị đều. Cần chứng minh xác suất của từng hoán vị cuối cùng. Số thao tác ngẫu nhiên, miền chọn chỉ số và cách cập nhật mảng đều ảnh hưởng đến phân bố kết quả.

## 4. Fisher–Yates: tạo hoán vị ngẫu nhiên đều

Thuật toán Fisher–Yates xáo trộn mảng tại chỗ. Ở mỗi bước, nó chọn đều một phần tử trong phần chưa cố định rồi đưa phần tử đó vào vị trí cuối cùng của phần chưa cố định.

### Pseudocode

Dùng chỉ số từ \(0\) đến \(n-1\):

~~~text
FISHER-YATES(A):
    n = length(A)

    for i = n - 1 down to 1:
        j = RANDOM-INTEGER(0, i)
        swap(A[i], A[j])

    return A
~~~

Ở bước \(i\), chỉ số \(j\) được chọn đều trong \(\{0,1,\ldots,i\}\). Sau phép đổi chỗ, phần tử tại vị trí \(i\) được cố định; các bước sau chỉ tác động đến những vị trí nhỏ hơn.

### Ví dụ

Xét mảng:

\[
[A,B,C,D].
\]

Giả sử các lựa chọn ngẫu nhiên lần lượt là:

- \(i=3\), chọn \(j=1\): đổi \(D\) với \(B\), mảng thành \([A,D,C,B]\).
- \(i=2\), chọn \(j=0\): đổi \(C\) với \(A\), mảng thành \([C,D,A,B]\).
- \(i=1\), chọn \(j=1\): không đổi, kết quả là \([C,D,A,B]\).

Kết quả cụ thể phụ thuộc vào các lựa chọn ngẫu nhiên; thuật toán bảo đảm mỗi hoán vị có cùng xác suất.

### Chứng minh tính đều

Ở bước đầu tiên, \(i=n-1\), có \(n\) lựa chọn đều. Phần tử được chọn sẽ trở thành phần tử cuối cùng. Ở bước tiếp theo, có \(n-1\) lựa chọn đều cho vị trí kế cuối, rồi \(n-2\), tiếp tục cho đến khi còn một phần tử.

Một chuỗi lựa chọn đầy đủ có xác suất:

\[
\frac1n\cdot\frac1{n-1}\cdots\frac12
=\frac1{n!}.
\]

Mỗi chuỗi lựa chọn tạo ra đúng một hoán vị, và mỗi hoán vị tương ứng với đúng một chuỗi lựa chọn: phần tử cuối cùng xác định lựa chọn ở bước \(n-1\), phần tử kế cuối xác định lựa chọn ở bước \(n-2\), v.v.

Vì vậy, mọi hoán vị có xác suất:

\[
\boxed{\Pr[\pi]=1/n!.}
\]

### Độ phức tạp

Vòng lặp thực hiện \(n-1\) lần. Mỗi lần chỉ cần một phép sinh số nguyên, một phép đổi chỗ và một lượng công việc hằng số.

- Thời gian: \(O(n)\).
- Bộ nhớ phụ: \(O(1)\) nếu đổi chỗ tại chỗ.
- Số lần chọn ngẫu nhiên: \(n-1\).

Nếu mảng không thể sửa đổi, có thể tạo một bản sao rồi xáo trộn; khi đó cần thêm \(O(n)\) bộ nhớ cho bản sao.

## 5. Một cách xáo trộn sai thường gặp

Một cách làm dễ viết nhưng không bảo đảm phân bố đều là:

~~~text
BAD-SHUFFLE(A):
    for i = 0 to n - 1:
        j = RANDOM-INTEGER(0, n - 1)
        swap(A[i], A[j])
~~~

Ở mọi bước, thuật toán chọn chỉ số trong toàn bộ mảng, kể cả những vị trí đã xử lý trước đó. Một phần tử đã được đưa vào vị trí trước có thể bị di chuyển lại ở bước sau.

Có \(n^n\) chuỗi lựa chọn chỉ số, trong khi chỉ có \(n!\) hoán vị. Ví dụ \(n=3\), có \(3^3=27\) chuỗi lựa chọn nhưng chỉ có \(3!=6\) hoán vị. Vì 27 không chia hết cho 6, nếu mỗi chuỗi lựa chọn có xác suất bằng nhau thì không thể có cùng số chuỗi tạo ra từng hoán vị. Do đó, phân bố cuối không thể đều.

Fisher–Yates tránh vấn đề này bằng cách giảm miền lựa chọn sau mỗi bước. Mỗi vị trí được cố định đúng một lần và mọi chuỗi lựa chọn đều có cùng tích xác suất \(1/n!\).

### Lỗi khi dùng miền chọn sai

- Chọn \(j\) trong \([0,n-1]\) ở mọi bước.
- Bỏ sót một đầu mút của khoảng chọn.
- Dùng bộ sinh số nguyên có sai lệch modulo.
- Đổi chỗ với phần tử ngoài vùng chưa cố định.
- Dùng cùng một chỉ số ngẫu nhiên cho nhiều bước mà không có mô hình độc lập.

Khi kiểm tra một thuật toán xáo trộn, hãy viết rõ miền chọn ở từng bước và chứng minh xác suất của một hoán vị cụ thể.

## 6. Lấy mẫu có hoàn lại và không hoàn lại

Cho tập có \(n\) phần tử và cần lấy \(k\) lần.

### Lấy mẫu có hoàn lại

Sau mỗi lần chọn, phần tử được đưa trở lại tập. Một phần tử có thể xuất hiện nhiều lần.

Nếu mỗi lần chọn độc lập và đều, một dãy có thứ tự gồm \(k\) kết quả cụ thể có xác suất:

\[
\frac1{n^k}.
\]

Số dãy có thể có là \(n^k\).

Ví dụ, tung một xúc xắc công bằng ba lần là lấy mẫu có hoàn lại từ sáu mặt. Dãy \((2,2,5)\) có xác suất \(1/6^3\).

### Lấy mẫu không hoàn lại có thứ tự

Sau mỗi lần chọn, loại phần tử đã chọn khỏi tập. Một phần tử không thể xuất hiện lần thứ hai.

Số dãy có thứ tự là:

\[
n(n-1)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.
\]

Nếu chọn đều ở mỗi bước, mỗi dãy có thứ tự có xác suất:

\[
\frac1{n(n-1)\cdots(n-k+1)}.
\]

### Lấy mẫu không hoàn lại không xét thứ tự

Nếu chỉ quan tâm tập con gồm \(k\) phần tử, số mẫu là:

\[
\binom nk=\frac{n!}{k!(n-k)!}.
\]

Một mẫu con cụ thể có xác suất:

\[
\boxed{\Pr[S]=\frac1{\binom nk}.}
\]

Mỗi tập con có đúng \(k!\) thứ tự, nên lấy mẫu có thứ tự đều rồi bỏ thứ tự cũng tạo ra mẫu con đều.

### Ví dụ chọn 2 phần tử từ 5 phần tử

- Có hoàn lại, có thứ tự: \(5^2=25\) dãy.
- Không hoàn lại, có thứ tự: \(5\cdot4=20\) dãy.
- Không hoàn lại, không xét thứ tự: \(\binom52=10\) tập con.

Không được dùng lẫn các mẫu số này. Trước khi tính xác suất, phải xác định phần tử có thể lặp lại hay không và thứ tự có được xem là khác biệt hay không.

## 7. Partial Fisher–Yates để lấy mẫu kích thước cố định

Nếu biết trước \(n\) và chỉ cần \(k\) phần tử, không cần xáo trộn toàn bộ mảng. Ta chỉ thực hiện \(k\) bước đầu của một biến thể Fisher–Yates chọn từ phần chưa xử lý.

### Pseudocode

~~~text
SAMPLE-K-OF-N(A, k):
    require 0 <= k <= length(A)

    n = length(A)

    for i = 0 to k - 1:
        j = RANDOM-INTEGER(i, n - 1)
        swap(A[i], A[j])

    return A[0 .. k - 1]
~~~

Ở bước \(i\), có \(n-i\) phần tử chưa được chọn. Ta chọn đều một phần tử trong số đó, đưa vào vị trí \(i\), rồi không xét lại vị trí đã cố định.

### Chứng minh mẫu có thứ tự là đều

Một dãy chọn cụ thể gồm \(k\) phần tử khác nhau có xác suất:

\[
\frac1n\cdot\frac1{n-1}\cdots\frac1{n-k+1}
=\frac{(n-k)!}{n!}.
\]

Mọi dãy có thứ tự gồm \(k\) phần tử phân biệt đều có cùng xác suất. Một tập con \(S\) gồm \(k\) phần tử có đúng \(k!\) thứ tự, nên:

\[
\Pr[S]
=
k!\frac{(n-k)!}{n!}
=
\frac1{\binom nk}.
\]

Vì vậy, thuật toán trả về một tập con đều trong tất cả \(\binom nk\) tập con có kích thước \(k\).

### Độ phức tạp

- Thời gian: \(O(k)\) phép chọn và đổi chỗ.
- Bộ nhớ phụ: \(O(1)\) nếu có thể sửa mảng tại chỗ.
- Nếu phải giữ nguyên mảng đầu vào, sao chép mảng trước rồi chọn, cần \(O(n)\) bộ nhớ cho bản sao.

Khi \(k=n\), thuật toán trở thành Fisher–Yates đầy đủ. Khi \(k=0\), mẫu rỗng được trả về mà không cần phép chọn ngẫu nhiên nào.

## 8. Reservoir Sampling cho luồng dữ liệu

Trong nhiều bài toán, dữ liệu đến từng phần tử và ta không biết trước tổng số phần tử. Có thể dữ liệu quá lớn để lưu toàn bộ trong bộ nhớ. Reservoir Sampling duy trì một mẫu đều có kích thước \(k\) chỉ bằng \(O(k)\) bộ nhớ.

### Thuật toán Reservoir Sampling

Giả sử luồng có các phần tử \(x_1,x_2,\ldots,x_n\), và \(n\geq k\).

1. Đưa \(k\) phần tử đầu tiên vào mảng mẫu \(R\).
2. Với phần tử thứ \(t\), từ \(t=k+1\) trở đi, chọn đều một số nguyên \(j\) trong \([1,t]\).
3. Nếu \(j\leq k\), thay \(R[j]\) bằng \(x_t\). Nếu \(j>k\), bỏ qua \(x_t\).

~~~text
RESERVOIR-SAMPLE(stream, k):
    require k >= 0

    R = first k elements of stream
    t = k

    for each next element x:
        t = t + 1
        j = RANDOM-INTEGER(1, t)

        if j <= k:
            R[j] = x

    return R
~~~

Nếu luồng kết thúc trước khi có đủ \(k\) phần tử, thuật toán trả về toàn bộ phần tử đã nhận. Nếu \(k=0\), mẫu luôn rỗng.

### Trực giác

Khi đã đọc \(t\) phần tử, mỗi phần tử cần có xác suất \(k/t\) được giữ trong mẫu. Phần tử mới được chọn vào mẫu với xác suất:

\[
\Pr[j\leq k]=\frac{k}{t}.
\]

Một phần tử cũ đang ở một vị trí cụ thể trong reservoir bị thay thế khi \(j\) đúng bằng vị trí đó, xác suất \(1/t\). Vì vậy, xác suất nó tiếp tục được giữ là \(1-1/t\).

Nếu trước khi đọc \(x_t\), một phần tử cũ có xác suất được giữ \(k/(t-1)\), sau bước mới xác suất nó còn trong mẫu là:

\[
\frac{k}{t-1}\left(1-\frac1t\right)
=
\frac{k}{t}.
\]

Đây là trực giác về xác suất bao gồm của từng phần tử. Để chứng minh toàn bộ tập con là đều, ta xét xác suất của từng tập con.

### Chứng minh mọi tập con kích thước k là đều

Ta chứng minh quy nạp rằng sau khi đọc \(t\) phần tử, mỗi tập con kích thước \(k\) trong \(t\) phần tử đã thấy có xác suất:

\[
\frac1{\binom tk}.
\]

Khi \(t=k\), reservoir chứa đúng \(k\) phần tử đầu, và chỉ có một tập con kích thước \(k\), nên mệnh đề đúng.

Xét bước thêm phần tử thứ \(t\), với \(t>k\), và một tập con mục tiêu \(S\) gồm \(k\) phần tử trong \(t\) phần tử.

**Trường hợp 1: \(S\) không chứa phần tử mới \(x_t\).**

Reservoir trước bước này phải đúng bằng \(S\). Xác suất điều đó xảy ra là \(1/\binom{t-1}{k}\). Sau đó, \(x_t\) không được chọn vào reservoir; có \(t-k\) giá trị của \(j\) từ \(1\) đến \(t\) khiến \(j>k\). Vì vậy:

\[
\Pr[R_{\mathrm{sau}}=S]
=
\frac1{\binom{t-1}{k}}\cdot\frac{t-k}{t}
=
\frac1{\binom tk}.
\]

**Trường hợp 2: \(S\) chứa phần tử mới \(x_t\).**

Reservoir trước đó phải chứa \(k-1\) phần tử cũ thuộc \(S\) và thêm đúng một phần tử cũ \(y\) không thuộc \(S\). Có \(t-k\) lựa chọn cho \(y\). Mỗi tập reservoir trước đó có xác suất \(1/\binom{t-1}{k}\), và để tạo ra \(S\), thuật toán phải chọn đúng vị trí đang chứa \(y\), xác suất \(1/t\).

Do các trường hợp lựa chọn \(y\) rời nhau:

\[
\Pr[R_{\mathrm{sau}}=S]
=
\frac{t-k}{\binom{t-1}{k}}\cdot\frac1t
=
\frac1{\binom tk}.
\]

Cả hai trường hợp đều cho cùng xác suất. Do đó, mọi tập con kích thước \(k\) đều có xác suất \(1/\binom tk\), và quy nạp được chứng minh.

### Chi phí và giới hạn bộ nhớ

Với \(n\) phần tử trong luồng:

- Thời gian: \(O(n)\), vì mỗi phần tử được xử lý một lần.
- Bộ nhớ: \(O(k)\), vì chỉ giữ reservoir gồm tối đa \(k\) phần tử.
- Số phép chọn ngẫu nhiên: \(n-k\) sau giai đoạn khởi tạo.

Reservoir Sampling phù hợp với luồng một lượt, dữ liệu lớn hoặc không biết trước kích thước. Nếu cần mẫu có thứ tự ngẫu nhiên đều, hãy xáo trộn reservoir bằng Fisher–Yates sau khi kết thúc. Thuật toán Reservoir ở trên bảo đảm tập phần tử được chọn đều; thứ tự nội bộ của mảng reservoir không phải mục tiêu của chứng minh.

## 9. So sánh các phương pháp lấy mẫu

| Nhu cầu | Phương pháp | Thời gian | Bộ nhớ phụ |
|---|---|---:|---:|
| Xáo trộn toàn bộ mảng | Fisher–Yates | \(O(n)\) | \(O(1)\) tại chỗ |
| Chọn \(k\) phần tử khi biết \(n\) | Partial Fisher–Yates | \(O(k)\) | \(O(1)\) tại chỗ |
| Chọn \(k\) phần tử từ luồng một lượt | Reservoir Sampling | \(O(n)\) | \(O(k)\) |
| Chọn độc lập, cho phép lặp | Sinh \(k\) chỉ số đều | \(O(k)\) | \(O(k)\) nếu lưu kết quả |

### Chọn phương pháp theo điều kiện đầu vào

- Nếu cần xáo trộn tất cả phần tử, dùng Fisher–Yates.
- Nếu mảng có thể sửa đổi, biết \(n\) và chỉ cần \(k\) phần tử, partial Fisher–Yates tránh xử lý phần còn lại.
- Nếu dữ liệu là luồng và không thể quay lại, Reservoir Sampling duy trì mẫu đều với bộ nhớ cố định theo \(k\).
- Nếu cho phép một phần tử xuất hiện nhiều lần, mỗi lần chọn độc lập có thể dùng cùng một phép sinh chỉ số đều; không dùng partial Fisher–Yates vì phương pháp đó loại phần tử đã chọn.

### Đơn vị được lấy mẫu

Nếu dữ liệu có các bản ghi trùng giá trị, hãy phân biệt bản ghi với giá trị. Chọn đều \(k\) bản ghi có nghĩa mỗi bản ghi có định danh riêng là một đơn vị trong tập. Nếu gộp các bản ghi trùng thành một giá trị duy nhất trước khi lấy mẫu, phân bố trên các giá trị có thể thay đổi.

## 10. Dùng hoán vị đều để phân tích kỳ vọng

Một hoán vị đều có nhiều tính chất đối xứng. Ta có thể dùng chúng để tính xác suất của các sự kiện rồi suy ra kỳ vọng chi phí thuật toán.

### Vị trí của một phần tử cố định

Trong hoán vị đều của \(n\) phần tử, một phần tử cố định có xác suất \(1/n\) ở mỗi vị trí \(1,\ldots,n\).

Gọi \(X\) là vị trí của phần tử đó. Khi đó:

\[
\mathbb E[X]
=
\sum_{i=1}^{n}i\Pr[X=i]
=
\frac1n\sum_{i=1}^{n}i
=
\frac{n+1}{2}.
\]

Nếu tìm tuyến tính một phần tử có mặt trong mảng theo thứ tự ngẫu nhiên đều, số lần kiểm tra kỳ vọng là \((n+1)/2\), khi mọi phần tử có khả năng được tìm như nhau và việc tìm dừng ngay khi gặp phần tử cần tìm.

### Thứ tự tương đối của một cặp phần tử

Với hai phần tử phân biệt \(x,y\), trong hoán vị đều có hai khả năng đối xứng: \(x\) đứng trước \(y\), hoặc \(y\) đứng trước \(x\). Do đó:

\[
\Pr[x\text{ đứng trước }y]=\frac12.
\]

### Kỳ vọng số nghịch thế

Một nghịch thế là một cặp chỉ số \(i<j\) nhưng phần tử tại \(i\) lớn hơn phần tử tại \(j\), theo một thứ tự khóa cố định.

Với mỗi cặp giá trị phân biệt, xác suất chúng xuất hiện theo thứ tự ngược là \(1/2\). Có \(\binom n2\) cặp. Gọi \(I_{ab}\) là biến chỉ thị cho sự kiện cặp \(a,b\) tạo thành nghịch thế. Tổng số nghịch thế:

\[
X=\sum_{a<b}I_{ab}.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb E[X]
=
\sum_{a<b}\mathbb E[I_{ab}]
=
\binom n2\frac12
=
\boxed{\frac{n(n-1)}4}.
\]

Ta không cần giả định các biến chỉ thị độc lập để cộng kỳ vọng. Tính tuyến tính của kỳ vọng vẫn đúng ngay cả khi các biến có phụ thuộc.

### Ý nghĩa trong phân tích thuật toán

Nếu chi phí của thuật toán phụ thuộc số nghịch thế, số cặp theo thứ tự hoặc vị trí phần tử, một hoán vị đều giúp chuyển câu hỏi về thời gian thực thi thành phép tính xác suất và kỳ vọng. Tuy nhiên, phải kiểm tra đầu vào thực sự có phân bố hoán vị đều hay không; dữ liệu chỉ được xáo trộn bằng một thủ tục sai lệch không đáp ứng giả thiết này.

## 11. Phân tích kỳ vọng của một mẫu không hoàn lại

Lấy mẫu đều không hoàn lại cho phép tính kỳ vọng của số phần tử có một thuộc tính cụ thể mà không cần liệt kê mọi tập con.

Giả sử tập có \(N\) phần tử, trong đó có \(G\) phần tử được đánh dấu. Ta chọn đều một tập con \(S\) kích thước \(k\), không hoàn lại.

Với mỗi phần tử được đánh dấu \(x\), đặt biến chỉ thị:

\[
I_x=
\begin{cases}
1,&x\in S,\\
0,&x\notin S.
\end{cases}
\]

Do mẫu đều, xác suất một phần tử cố định được chọn là:

\[
\Pr[x\in S]=\frac{k}{N}.
\]

Gọi \(X\) là số phần tử được đánh dấu trong mẫu:

\[
X=\sum_{x\text{ được đánh dấu}}I_x.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb E[X]
=
\sum_x\mathbb E[I_x]
=
G\frac{k}{N}.
\]

Vì vậy:

\[
\boxed{\mathbb E[X]=\frac{kG}{N}.}
\]

Kết quả này đúng dù các biến chỉ thị phụ thuộc nhau do lấy mẫu không hoàn lại.

### Xác suất mẫu không chứa phần tử được đánh dấu

Có \(N-G\) phần tử không được đánh dấu. Số tập con kích thước \(k\) chỉ gồm phần tử không đánh dấu là \(\binom{N-G}{k}\), nếu \(k\leq N-G\).

Do có \(\binom Nk\) tập con kích thước \(k\) tất cả:

\[
\Pr[X=0]
=
\frac{\binom{N-G}{k}}{\binom Nk}.
\]

Nếu \(k>N-G\), xác suất này bằng \(0\), vì không thể chọn đủ \(k\) phần tử mà tránh toàn bộ \(G\) phần tử được đánh dấu.

Do đó:

\[
\Pr[X\geq1]=1-\Pr[X=0].
\]

### Ví dụ

Một tập có \(N=1000\) bản ghi, trong đó \(G=100\) bản ghi lỗi. Ta lấy mẫu đều \(k=10\) bản ghi không hoàn lại.

Số bản ghi lỗi kỳ vọng trong mẫu:

\[
\mathbb E[X]=\frac{10\cdot100}{1000}=1.
\]

Xác suất không phát hiện bản ghi lỗi nào:

\[
\Pr[X=0]=\frac{\binom{900}{10}}{\binom{1000}{10}}.
\]

Xác suất phát hiện ít nhất một bản ghi lỗi là phần bù của xác suất trên. Kết quả này có thể dùng để đánh giá khả năng phát hiện lỗi bằng kiểm tra mẫu, nhưng một mẫu nhỏ không bảo đảm tìm thấy mọi lỗi.

## 12. Lấy mẫu có hoàn lại và bài toán thu thập đủ nhãn

Một ví dụ cổ điển về lấy mẫu có hoàn lại là bài toán thu thập đủ nhãn (coupon collector).

Có \(n\) loại nhãn. Mỗi lần lấy, ta nhận một nhãn đều trong \(n\) loại và độc lập với các lần trước. Ta muốn biết cần bao nhiêu lần lấy kỳ vọng để thấy đủ cả \(n\) loại.

Khi đã thấy \(r\) loại khác nhau, còn \(n-r\) loại chưa thấy. Xác suất lần lấy tiếp theo cho một loại mới là:

\[
p_r=\frac{n-r}{n}.
\]

Số lần lấy kỳ vọng để nhận được loại mới tiếp theo là:

\[
\frac1{p_r}=\frac{n}{n-r}.
\]

Cộng thời gian chờ qua các giai đoạn \(r=0,\ldots,n-1\):

\[
\mathbb E[T]
=
\sum_{r=0}^{n-1}\frac{n}{n-r}
=
n\sum_{j=1}^{n}\frac1j.
\]

Đặt số điều hòa:

\[
H_n=\sum_{j=1}^{n}\frac1j.
\]

Ta có:

\[
\boxed{\mathbb E[T]=nH_n=\Theta(n\log n).}
\]

Dù mỗi lần lấy chỉ tốn một thao tác, số lần lấy để thấy đủ mọi loại có kỳ vọng lớn hơn tuyến tính. Phân tích này minh họa cách chia quá trình thành các giai đoạn, tính thời gian chờ kỳ vọng của mỗi giai đoạn rồi cộng lại.

### Vì sao không phải \(n\) lần?

Sau khi đã thấy nhiều loại, xác suất nhận một loại mới giảm. Khi chỉ còn một loại chưa thấy, xác suất nhận đúng loại đó ở mỗi lần lấy chỉ là \(1/n\), nên thời gian chờ kỳ vọng cho giai đoạn cuối là \(n\). Các giai đoạn trước cũng đóng góp một tổng số điều hòa.

## 13. Phân biệt phân tích trung bình và thuật toán ngẫu nhiên

Từ “kỳ vọng” có thể xuất hiện trong hai mô hình khác nhau.

### Đầu vào ngẫu nhiên, thuật toán xác định

Thuật toán không tự tung đồng xu, nhưng đầu vào \(X\) được giả định lấy từ một phân bố xác suất. Thời gian kỳ vọng là:

\[
\mathbb E_X[T(X)].
\]

Đây là phân tích trung bình theo phân bố đầu vào. Kết luận phụ thuộc vào phân bố đã giả định.

### Đầu vào cố định, thuật toán ngẫu nhiên

Đầu vào \(x\) được giữ cố định, nhưng thuật toán có các lựa chọn ngẫu nhiên \(R\). Thời gian kỳ vọng là:

\[
\mathbb E_R[T(x,R)].
\]

Đây là kỳ vọng theo ngẫu nhiên nội bộ của thuật toán. Một thuật toán có thể có thời gian kỳ vọng tốt cho từng đầu vào cố định dù không giả định dữ liệu đầu vào được chọn ngẫu nhiên.

### Đầu vào và thuật toán đều ngẫu nhiên

Nếu cả dữ liệu đầu vào \(X\) và các lựa chọn ngẫu nhiên \(R\) đều ngẫu nhiên, kỳ vọng là:

\[
\mathbb E_{X,R}[T(X,R)].
\]

Khi báo cáo kết quả, cần nói rõ kỳ vọng được lấy theo nguồn ngẫu nhiên nào.

### Kỳ vọng xấu nhất theo đầu vào

Một đại lượng thường dùng để đánh giá thuật toán ngẫu nhiên là:

\[
\max_x\mathbb E_R[T(x,R)].
\]

Ta cố định đầu vào \(x\), tính kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán, rồi lấy giá trị lớn nhất trên mọi đầu vào hợp lệ. Đại lượng này mạnh hơn việc chỉ tính trung bình trên một phân bố đầu vào thuận lợi.

Không được kết luận thời gian xấu nhất là nhỏ chỉ từ một kết quả trung bình theo dữ liệu thử nghiệm. Một thuật toán có thể nhanh trên phân bố đã chọn nhưng vẫn chậm với một đầu vào khác.

## 14. Chất lượng mẫu và các nguồn sai lệch

Một mẫu đều về mặt thuật toán vẫn có thể không đại diện cho câu hỏi nghiên cứu nếu tập nguồn hoặc đơn vị lấy mẫu được xác định sai.

### Sai lệch chọn mẫu

Nếu chỉ lấy dữ liệu từ một nhóm dễ truy cập, xác suất được chọn của các phần tử trong nhóm đó có thể cao hơn những phần tử khác. Mẫu khi ấy không còn đều trên tổng thể mục tiêu.

### Sai lệch do lọc trước

Nếu lọc dữ liệu theo một điều kiện rồi mới lấy mẫu, kết quả là mẫu đều trong tập đã lọc, không phải mẫu đều trong tập ban đầu. Điều này có thể đúng với mục tiêu, nhưng phải nói rõ tổng thể mà mẫu đại diện.

### Nhầm lẫn giữa xác suất xuất hiện và xác suất được chọn

Một giá trị có thể xuất hiện nhiều lần trong dữ liệu. Nếu lấy mẫu theo bản ghi, mỗi bản ghi có cơ hội như nhau; giá trị lặp có thể xuất hiện nhiều lần. Nếu lấy mẫu trên tập các giá trị phân biệt, ta đang giải một bài toán khác.

### Chỉ kiểm tra tần suất không chứng minh tính đều

Chạy thuật toán nhiều lần rồi thấy tần suất gần bằng nhau không phải là chứng minh. Kiểm thử thống kê có thể phát hiện một số sai lệch, nhưng chứng minh tính đều cần dựa vào cấu trúc thuật toán và xác suất của từng lựa chọn.

### Xác suất chọn không đồng nghĩa với tính độc lập

Trong lấy mẫu không hoàn lại, các lần chọn phụ thuộc nhau: sau khi một phần tử được lấy, nó không còn trong tập. Mỗi phần tử có xác suất biên \(k/N\) được đưa vào mẫu, nhưng các biến chỉ thị không độc lập. Khi tính xác suất của nhiều sự kiện đồng thời, phải dùng mô hình không hoàn lại thay vì nhân các xác suất như thể độc lập.

## 15. Bộ sinh ngẫu nhiên trong triển khai

Chứng minh Fisher–Yates và Reservoir Sampling dựa trên phép chọn nguyên đều. Nếu phép chọn này sai lệch, tính đều của thuật toán tổng thể cũng bị phá vỡ.

### Giao diện nên dùng

Tốt nhất, dùng một hàm có hợp đồng rõ ràng:

~~~text
RANDOM-INTEGER(low, high)
~~~

Hàm phải trả về từng số nguyên trong khoảng đóng với xác suất bằng nhau. Ghi rõ đầu mút có được bao gồm hay không; khác biệt giữa \([0,i]\) và \([0,i)\) làm thay đổi xác suất.

### Seed và khả năng tái lập

Khi kiểm thử hoặc đo thực nghiệm, seed cố định giúp lặp lại cùng chuỗi lựa chọn ngẫu nhiên. Khi cần đánh giá độ ổn định, nên chạy nhiều seed và báo cáo cách tổng hợp kết quả. Seed cố định không làm một phép xáo trộn trở nên đều; nó chỉ làm chuỗi giả ngẫu nhiên có thể tái lập.

### Bộ sinh giả ngẫu nhiên và mô hình lý tưởng

Phân tích lý thuyết thường giả định các lần lấy ngẫu nhiên độc lập và đều. Bộ sinh giả ngẫu nhiên trong chương trình thực tế tạo ra dãy xác định từ seed, nên chất lượng của nó là một giả thiết triển khai. Với bài toán thông thường, dùng thư viện chuẩn được thiết kế tốt; với mục tiêu bảo mật, dùng nguồn ngẫu nhiên mật mã. Không tự viết bộ sinh bit đơn giản rồi mặc định rằng mọi đầu ra độc lập và đều.

## 16. Quy trình thiết kế và kiểm tra một thuật toán lấy mẫu

Khi chọn hoặc cài đặt một thuật toán lấy mẫu, hãy trả lời lần lượt:

1. **Tập nguồn:** có bao nhiêu phần tử, phần tử có định danh riêng hay không?
2. **Kích thước mẫu:** cần lấy \(k\) phần tử hay xáo trộn cả tập?
3. **Có hoàn lại không:** phần tử đã chọn có thể được chọn lại không?
4. **Có xét thứ tự không:** kết quả là dãy hay tập con?
5. **Thông tin về kích thước:** biết trước \(n\) hay dữ liệu đến theo luồng?
6. **Phân bố mục tiêu:** mỗi dãy, mỗi tập con hay mỗi phần tử cần xác suất nào?
7. **Nguồn ngẫu nhiên:** phép chọn số nguyên có đều và độc lập theo mô hình không?
8. **Chứng minh:** mỗi kết quả mục tiêu có cùng xác suất bằng cách nào?
9. **Chi phí:** số lần đọc, số phép chọn, số lần đổi chỗ và bộ nhớ phụ là bao nhiêu?
10. **Kiểm thử:** có thể kiểm tra các trường hợp biên và phát hiện sai lệch triển khai nào?

### Bảng quyết định nhanh

| Yêu cầu | Lựa chọn phù hợp |
|---|---|
| Xáo trộn toàn bộ \(n\) phần tử | Fisher–Yates |
| Lấy \(k\) phần tử không hoàn lại, biết \(n\) | Partial Fisher–Yates |
| Lấy \(k\) phần tử không hoàn lại từ luồng | Reservoir Sampling |
| Lấy \(k\) lần độc lập, cho phép lặp | Chọn chỉ số đều ở mỗi lần |
| Muốn phân bố có trọng số | Dùng mô hình lấy mẫu có trọng số riêng, không dùng giả định đều |

## 17. Những lỗi thường gặp

**Cho rằng mọi cách chọn ngẫu nhiên đều là phân bố đều.** Phải xác định không gian mẫu và chứng minh xác suất từng kết quả.

**Nhầm xác suất của phần tử với xác suất của tập con.** Mỗi phần tử có xác suất biên bằng nhau chưa đủ để chứng minh mọi tập con có xác suất bằng nhau.

**Dùng phép modulo với miền không chia hết.** Số kết quả nguồn có thể không phân chia đều cho các phần dư; dùng rejection sampling hoặc hàm chọn nguyên không chệch.

**Xáo trộn bằng cách đổi chỗ với chỉ số bất kỳ ở mọi lượt.** Cách này không tạo hoán vị đều; dùng Fisher–Yates với miền lựa chọn thu hẹp dần.

**Dùng nhầm đầu mút.** Ở bước \(i\) của Fisher–Yates giảm dần, phải chọn \(j\) trong \([0,i]\), bao gồm cả \(i\).

**Dùng Fisher–Yates đầy đủ khi chỉ cần mẫu nhỏ.** Partial Fisher–Yates chỉ cần \(k\) bước nếu biết trước \(n\).

**Dùng thuật toán mảng cho luồng không thể quay lại.** Reservoir Sampling giữ \(O(k)\) phần tử và xử lý dữ liệu một lượt.

**Cho rằng Reservoir Sampling tạo thứ tự ngẫu nhiên đều.** Chứng minh cơ bản chỉ bảo đảm tập con đều; nếu cần thứ tự đều, xáo trộn reservoir sau cùng.

**Nhầm lấy mẫu có hoàn lại với không hoàn lại.** Số kết quả và xác suất của mỗi dãy khác nhau; phải chọn đúng mô hình.

**Coi các lần chọn không hoàn lại là độc lập.** Khi một phần tử đã được lấy, tập ứng viên thay đổi.

**Dùng tần suất thử nghiệm thay cho chứng minh.** Thống kê thực nghiệm hỗ trợ phát hiện lỗi nhưng không thay thế lập luận xác suất.

**Không nêu giả thiết về bộ sinh ngẫu nhiên.** Phân tích lý thuyết cần phép chọn đều; triển khai phải dùng bộ sinh phù hợp.

## 18. Bài tập tự kiểm tra

### Bài 1 — Phân bố đều hữu hạn

Một phép chọn đều có 12 kết quả cơ bản. Một biến cố chứa 3 kết quả. Xác suất biến cố là bao nhiêu?

**Đáp án:**

\[
\Pr[A]=\frac3{12}=\frac14.
\]

### Bài 2 — Hoán vị

Có bao nhiêu hoán vị của \(n\) phần tử phân biệt? Xác suất của mỗi hoán vị trong phân bố đều là bao nhiêu?

**Đáp án:** Có \(n!\) hoán vị và mỗi hoán vị có xác suất \(1/n!\).

### Bài 3 — Fisher–Yates

Ở bước \(i\) của Fisher–Yates giảm dần, chỉ số \(j\) được chọn trong khoảng nào?

**Đáp án:** Chọn đều \(j\in\{0,1,\ldots,i\}\), tức khoảng đóng \([0,i]\).

### Bài 4 — Chứng minh hoán vị đều

Vì sao xác suất của một chuỗi lựa chọn trong Fisher–Yates là \(1/n!\)?

**Đáp án:** Các bước có lần lượt \(n,n-1,\ldots,2\) lựa chọn đều. Tích xác suất là \(1/n\cdot1/(n-1)\cdots1/2=1/n!\), và mỗi chuỗi lựa chọn tương ứng duy nhất với một hoán vị.

### Bài 5 — Partial Fisher–Yates

Chọn \(k\) phần tử từ \(n\) phần tử không hoàn lại. Có bao nhiêu dãy có thứ tự?

**Đáp án:**

\[
n(n-1)\cdots(n-k+1)=\frac{n!}{(n-k)!}.
\]

### Bài 6 — Xác suất của tập con

Vì sao một tập con kích thước \(k\) có xác suất \(1/\binom nk\) khi partial Fisher–Yates chọn đều?

**Đáp án:** Mỗi tập con có đúng \(k!\) thứ tự, và mỗi dãy có thứ tự có xác suất \(1/(n(n-1)\cdots(n-k+1))\). Nhân hai đại lượng cho \(1/\binom nk\).

### Bài 7 — Reservoir Sampling

Khi đọc phần tử thứ \(t\), thuật toán chọn \(j\) đều trong \([1,t]\). Xác suất phần tử mới được đưa vào reservoir là bao nhiêu?

**Đáp án:** Có \(k\) giá trị \(j\) thỏa \(j\leq k\), nên xác suất là \(k/t\).

### Bài 8 — Bộ nhớ của Reservoir

Với luồng \(n\) phần tử và mẫu kích thước \(k\), thời gian và bộ nhớ của Reservoir Sampling là bao nhiêu?

**Đáp án:** Thời gian \(O(n)\), bộ nhớ \(O(k)\).

### Bài 9 — Phép modulo

Vì sao lấy số đều trong \([0,15]\) rồi lấy modulo 10 không tạo số đều trong \([0,9]\)?

**Đáp án:** Các phần dư 0 đến 5 có hai tiền ảnh, còn 6 đến 9 chỉ có một tiền ảnh; xác suất vì vậy không bằng nhau.

### Bài 10 — Kỳ vọng nghịch thế

Một hoán vị đều có \(n\) phần tử phân biệt. Kỳ vọng số nghịch thế là bao nhiêu?

**Đáp án:**

\[
\mathbb E[X]=\binom n2\frac12=\frac{n(n-1)}4.
\]

### Bài 11 — Mẫu có phần tử đánh dấu

Tập có \(N\) phần tử, \(G\) phần tử được đánh dấu. Lấy mẫu đều không hoàn lại kích thước \(k\). Số phần tử được đánh dấu kỳ vọng là bao nhiêu?

**Đáp án:**

\[
\mathbb E[X]=\frac{kG}{N}.
\]

### Bài 12 — Hai nguồn ngẫu nhiên

Phân biệt \(\mathbb E_X[T(X)]\) với \(\mathbb E_R[T(x,R)]\).

**Đáp án:** Đại lượng đầu lấy kỳ vọng theo phân bố đầu vào \(X\) của một thuật toán xác định. Đại lượng sau giữ đầu vào \(x\) cố định và lấy kỳ vọng theo lựa chọn ngẫu nhiên \(R\) của thuật toán.

## 19. Tiêu chí hoàn thành bài học

Bạn đã nắm được phân bố đều, hoán vị ngẫu nhiên và lấy mẫu khi có thể:

- Xác định không gian mẫu và xác suất của từng kết quả cơ bản.
- Tính xác suất biến cố bằng phép đếm trong phân bố đều.
- Sinh số nguyên đều trong một khoảng và giải thích sai lệch modulo.
- Phát biểu điều kiện của một hoán vị ngẫu nhiên đều.
- Mô tả và chứng minh Fisher–Yates tạo mỗi hoán vị với xác suất \(1/n!\).
- Giải thích vì sao cách đổi chỗ với chỉ số bất kỳ không bảo đảm phân bố đều.
- Phân biệt lấy mẫu có hoàn lại, không hoàn lại, có thứ tự và không xét thứ tự.
- Chứng minh partial Fisher–Yates tạo tập con đều kích thước \(k\).
- Mô tả và chứng minh Reservoir Sampling trên luồng dữ liệu.
- Tính thời gian và bộ nhớ của các thuật toán xáo trộn, lấy mẫu.
- Dùng biến chỉ thị và tính tuyến tính của kỳ vọng để phân tích mẫu.
- Phân biệt kỳ vọng theo đầu vào ngẫu nhiên và theo lựa chọn ngẫu nhiên nội bộ.

Phân bố đều là một giả thiết xác suất cụ thể, không phải nhãn chung cho mọi thủ tục có yếu tố ngẫu nhiên. Muốn dùng nó trong phân tích thuật toán, hãy xác định rõ tập kết quả, chứng minh mọi kết quả mục tiêu có cùng xác suất và kiểm tra nguồn sinh số ngẫu nhiên. Fisher–Yates phù hợp để tạo hoán vị đều; partial Fisher–Yates phù hợp khi cần một mẫu nhỏ từ tập đã biết; Reservoir Sampling phù hợp với luồng dữ liệu. Khi mô hình và thuật toán lấy mẫu đúng, các tính chất đối xứng và kỳ vọng có thể được dùng để phân tích chi phí mà không cần liệt kê mọi trường hợp riêng lẻ.
