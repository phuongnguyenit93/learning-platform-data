# Phân biệt một hàm toán học với chương trình tính hàm đó

Trong toán học, hàm số mô tả một ánh xạ xác định đầu ra duy nhất cho mỗi đầu vào thuộc miền xác định. Trong lập trình, ta viết chương trình để nhận dữ liệu, thực hiện các bước tính toán và tạo kết quả. Hai khái niệm có liên quan chặt chẽ, nhưng không đồng nhất: hàm toán học là đặc tả về quan hệ đầu vào–đầu ra, còn chương trình là một quy trình thực thi trên máy tính.

Phân biệt hai khái niệm giúp ta đặc tả yêu cầu chính xác, kiểm tra chương trình có tính đúng đắn hay không, nhận diện trường hợp tràn số hoặc sai số làm tròn, và phân tích chi phí tính toán. Một chương trình chỉ được xem là cài đặt đúng một hàm toán học khi nó thực hiện đúng ánh xạ đã đặc tả trên miền đầu vào được quy định, với cách biểu diễn và điều kiện thực thi phù hợp.

## 1. Hàm toán học là gì?

Một hàm toán học \(f:A\rightarrow B\) là ánh xạ gán cho mỗi phần tử \(x\in A\) đúng một phần tử \(f(x)\in B\). Ba thành phần cần xác định là:

- **Miền xác định** \(A\): tập các đầu vào hợp lệ.
- **Đối miền** \(B\): tập chứa các đầu ra được phép.
- **Quy tắc ánh xạ** \(f\): quy định đầu ra tương ứng với từng đầu vào.

Ví dụ:

\[
f:\mathbb Z\rightarrow\mathbb Z,\qquad f(x)=x^2.
\]

Với mỗi số nguyên \(x\), hàm trả về đúng một số nguyên \(x^2\). Ta có \(f(3)=9\), \(f(-3)=9\), \(f(0)=0\).

Hàm toán học được xác định bởi ánh xạ đầu vào–đầu ra. Ta không cần biết phép tính được thực hiện bằng bao nhiêu phép cộng, dùng vòng lặp hay dùng bảng tra cứu. Nếu hai cách tính cho cùng đầu ra trên mọi đầu vào thuộc miền, chúng biểu diễn cùng một hàm toán học.

### 1.1. Hàm toàn phần và hàm bộ phận

Một hàm \(f:A\rightarrow B\) theo định nghĩa thông thường phải có giá trị cho mọi phần tử \(x\in A\). Khi đó, \(f\) là hàm **toàn phần** trên \(A\).

Ví dụ, phép cộng:

\[
add:\mathbb Z\times\mathbb Z\rightarrow\mathbb Z,\qquad
add(a,b)=a+b
\]

là hàm toàn phần vì tổng của hai số nguyên luôn là số nguyên.

Một quy tắc có thể không xác định trên một số đầu vào. Chẳng hạn phép chia:

\[
q(a,b)=\frac ab
\]

không xác định khi \(b=0\). Nếu miền dự kiến là \(\mathbb Z\times\mathbb Z\), đây không phải hàm toàn phần trên miền đó. Có thể mô hình hóa nó như một hàm bộ phận (partial function), hoặc giới hạn miền thành:

\[
q:(\mathbb Z\times(\mathbb Z\setminus\{0\}))\rightarrow\mathbb Q.
\]

Việc nêu miền xác định giúp phân biệt một trường hợp đầu vào không hợp lệ với một lỗi trong chương trình.

### 1.2. Một đầu vào phải có đúng một đầu ra

Một quan hệ bất kỳ có thể gán một đầu vào với nhiều đầu ra hoặc không có đầu ra. Hàm toán học không cho phép điều đó trên miền xác định: mỗi đầu vào phải có đúng một kết quả.

Ví dụ, quy tắc “với \(x\), chọn một số \(y\) sao cho \(y^2=x\)” không xác định duy nhất \(y\) khi \(x>0\), vì có hai nghiệm \(\sqrt{x}\) và \(-\sqrt{x}\). Để có một hàm, ta phải bổ sung quy ước, chẳng hạn chọn căn bậc hai không âm:

\[
sqrt:[0,\infty)\rightarrow[0,\infty),\qquad
sqrt(x)=\text{căn bậc hai không âm của }x.
\]

Chương trình cũng cần có quy tắc xử lý rõ ràng để mỗi lần thực thi với cùng đầu vào hợp lệ cho kết quả phù hợp với đặc tả.

## 2. Chương trình là một quy trình thực thi

Chương trình là một mô tả hữu hạn các lệnh mà máy tính thực hiện. Khi chạy, chương trình có thể:

- Đọc và kiểm tra đầu vào.
- Lưu dữ liệu vào biến hoặc cấu trúc dữ liệu.
- Thực hiện phép toán, rẽ nhánh và lặp.
- Gọi hàm hoặc tương tác với hệ thống khác.
- Ghi kết quả, thay đổi trạng thái hoặc phát sinh lỗi.

Ví dụ, một chương trình tính bình phương số nguyên có thể được viết:

~~~java
static long square(long x) {
    return x * x;
}
~~~

Đoạn mã mô tả cách thực hiện phép nhân trên kiểu long. Trong khi đó, hàm toán học \(f(x)=x^2\) trên \(\mathbb Z\) dùng số nguyên toán học không bị giới hạn bởi số bit. Hai mô tả chỉ trùng nhau trên những đầu vào mà phép nhân trong kiểu long biểu diễn đúng kết quả toán học.

Chương trình có thể được xem là một cách cài đặt hàm nếu đáp ứng các điều kiện phù hợp về đầu vào, đầu ra, kết thúc và tính đúng. Nhưng không phải chương trình nào cũng chỉ là phép tính một hàm thuần: chương trình có thể thay đổi trạng thái, ghi tệp, gửi yêu cầu mạng hoặc phụ thuộc vào dữ liệu bên ngoài.

## 3. Đặc tả toán học và cài đặt

Khi nói chương trình \(P\) tính hàm \(f:A\rightarrow B\), ta cần liên hệ biểu diễn dữ liệu của máy với các đối tượng toán học.

Giả sử:

- \(encode_A\) chuyển đầu vào toán học \(x\in A\) thành biểu diễn máy.
- \(P\) chạy trên biểu diễn đó và tạo ra kết quả máy \(r\).
- \(decode_B\) diễn giải kết quả máy thành một giá trị thuộc \(B\).

Điều kiện đúng về đầu ra có thể viết:

\[
decode_B(P(encode_A(x)))=f(x)
\]

với mọi đầu vào hợp lệ \(x\in A\), đồng thời chương trình phải kết thúc thành công theo hợp đồng đã đặt ra.

Trong thực tế, không phải lúc nào cũng cần định nghĩa riêng hai hàm encode/decode. Tuy nhiên, cách nhìn này giúp nhận ra rằng dữ liệu trong máy là biểu diễn của đối tượng toán học, và phép tính trên biểu diễn phải tương ứng với phép tính được đặc tả.

### 3.1. Bảng so sánh

| Khía cạnh | Hàm toán học | Chương trình tính hàm |
|---|---|---|
| Bản chất | Ánh xạ giữa các tập hợp | Quy trình gồm các lệnh thực thi |
| Đầu vào | Phần tử của miền xác định | Giá trị được mã hóa bằng kiểu dữ liệu |
| Đầu ra | Một phần tử của đối miền | Giá trị trả về, kết quả hoặc trạng thái lỗi |
| Thời gian | Không phải thành phần của định nghĩa | Có thời gian chạy và tài nguyên tiêu thụ |
| Kết thúc | Hàm toàn phần đã có giá trị cho mọi đầu vào miền | Chương trình có thể không kết thúc |
| Độ chính xác | Theo quy tắc toán học | Phụ thuộc kiểu dữ liệu và cách cài đặt |
| Tác dụng phụ | Không được mô tả bởi ánh xạ đơn thuần | Có thể thay đổi trạng thái hoặc môi trường |
| Cách kiểm chứng | Chứng minh tính chất của ánh xạ | Chứng minh chương trình phù hợp đặc tả và kiểm thử triển khai |

## 4. Ví dụ: cùng một hàm toán học, nhiều chương trình

Xét hàm:

\[
f:\mathbb N\rightarrow\mathbb N,\qquad f(n)=1+2+\cdots+n
\]

với quy ước \(\mathbb N=\{0,1,2,\ldots\}\). Ta có công thức:

\[
f(n)=\frac{n(n+1)}2.
\]

Có thể tính hàm bằng vòng lặp:

~~~java
static long sumLoop(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    long sum = 0;
    for (long i = 1; i <= n; i++) {
        sum += i;
    }
    return sum;
}
~~~

Hoặc dùng công thức đóng:

~~~java
static long sumFormula(int n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be non-negative");
    }
    long value = n;
    return value * (value + 1) / 2;
}
~~~

Trong hai ví dụ này, miền đầu vào được giới hạn ở các số nguyên từ 0 đến giá trị lớn nhất của kiểu int. Biến lặp dùng kiểu long để tránh tràn ở bước tăng sau khi \(i\) đạt giá trị int lớn nhất; biến trung gian của công thức cũng dùng long. Trên miền này, tổng lớn nhất vẫn nằm trong miền long.

Ở mức toán học, cả hai cách đều nhằm tính cùng hàm \(f\). Nhưng để kết luận hai chương trình tương đương, phải xét:

- Chúng nhận cùng miền đầu vào hay không.
- Cả hai có kết thúc trên mọi đầu vào được phép không.
- Phép tính trung gian có tràn số hay không.
- Kết quả trả về có đúng bằng \(f(n)\) không.

Vòng lặp thực hiện \(n\) lần cộng, trong khi công thức đóng dùng số phép toán cố định. Tuy nhiên, công thức đóng vẫn có thể sai nếu phép nhân \(n(n+1)\) tràn kiểu số trước khi chia cho 2. Thuật toán có ít bước hơn không tự động đồng nghĩa với việc cài đặt đúng trên mọi giá trị biểu diễn.

## 5. Miền toán học có thể lớn hơn miền kiểu dữ liệu

Trong toán học, \(\mathbb Z\) chứa vô hạn số nguyên. Một kiểu số nguyên máy tính thông thường chỉ biểu diễn một miền hữu hạn.

Ví dụ, số nguyên có dấu 64 bit thường có miền:

\[
-2^{63}\le x\le 2^{63}-1.
\]

Vì vậy, hàm toán học:

\[
f:\mathbb Z\rightarrow\mathbb Z,\qquad f(x)=x+1
\]

được xác định với mọi số nguyên. Nhưng chương trình dùng kiểu số nguyên 64 bit không thể biểu diễn kết quả \(2^{63}\) khi đầu vào là \(2^{63}-1\).

Tùy ngôn ngữ và kiểu dữ liệu, phép toán vượt miền có thể tràn theo quy tắc của kiểu, ném ngoại lệ hoặc có hành vi khác. Do đó, không thể mặc định chương trình tính chính xác phép cộng trên toàn bộ \(\mathbb Z\).

Có ba cách xử lý phổ biến:

1. Giới hạn miền đầu vào bằng tiền điều kiện để mọi kết quả đều nằm trong miền biểu diễn.
2. Dùng kiểu số có miền lớn hơn hoặc số nguyên độ dài tùy ý.
3. Định nghĩa rõ hành vi khi kết quả vượt miền, ví dụ báo lỗi hoặc trả về trạng thái thất bại.

Mỗi lựa chọn tạo ra một hợp đồng chương trình khác nhau. Phải ghi rõ hợp đồng thay vì ngầm giả định kiểu dữ liệu máy có cùng miền với đối tượng toán học.

## 6. Số thực toán học và số dấu phẩy động

Tập số thực \(\mathbb R\) chứa vô hạn giá trị, trong đó có nhiều số không thể biểu diễn chính xác bằng một chuỗi bit hữu hạn theo định dạng dấu phẩy động cố định. Chương trình thường dùng kiểu dấu phẩy động để lưu các giá trị xấp xỉ.

Ví dụ, số thập phân \(0.1\) không có biểu diễn nhị phân hữu hạn. Vì vậy, giá trị được lưu có thể gần \(0.1\), nhưng không bằng chính xác số thực \(1/10\).

Nếu hàm toán học là:

\[
f(x)=x^2,
\]

chương trình dấu phẩy động thường tính một giá trị \(\widehat f(x)\) gần với \(f(x)\), chịu ảnh hưởng của sai số biểu diễn và làm tròn ở các phép toán trung gian.

Khi đó, yêu cầu phù hợp có thể là một giới hạn sai số:

\[
|\widehat f(x)-f(x)|\le\varepsilon
\]

trên miền đầu vào đã xác định, với \(\varepsilon\) là mức sai số cho phép. Đây là đặc tả xấp xỉ, khác với yêu cầu bằng chính xác.

Vì thế, khi kiểm tra chương trình số học, không nên mặc định so sánh dấu phẩy động bằng phép bằng tuyệt đối. Cần chọn tiêu chí sai số tuyệt đối, sai số tương đối hoặc một tiêu chuẩn phù hợp với bài toán.

## 7. Chương trình có thể không kết thúc

Một hàm toàn phần \(f:A\rightarrow B\) gán một giá trị cho mọi \(x\in A\). Để chương trình thực hiện đúng hàm toàn phần đó, chương trình phải kết thúc và tạo ra kết quả tương ứng trên mọi đầu vào hợp lệ.

Ví dụ, đoạn mã sau không kết thúc với mọi đầu vào:

~~~text
compute(n):
    while true:
        doSomething()
~~~

Nó không thể cài đặt một hàm toàn phần từ đầu vào \(n\) sang một kết quả hữu hạn, vì không bao giờ trả về.

Một chương trình có thể:

- **Kết thúc thành công:** trả về một kết quả.
- **Báo lỗi:** từ chối đầu vào hoặc phát hiện tình huống không hỗ trợ.
- **Không kết thúc:** chạy vô hạn hoặc bị kẹt trong vòng lặp.
- **Bị dừng từ bên ngoài:** ví dụ hết thời gian hoặc bị hủy.

Các trường hợp này cần được phân biệt trong đặc tả. Nếu hàm toán học chỉ được định nghĩa trên miền con, chương trình có thể từ chối đầu vào ngoài miền, nhưng phải kiểm tra và báo lỗi theo cách đã quy định.

### 7.1. Tính đúng từng phần và tính đúng toàn phần

Trong logic chương trình, bộ ba Hoare:

\[
\{P\}\ C\ \{Q\}
\]

được đọc là: nếu tiền điều kiện \(P\) đúng trước khi chạy chương trình \(C\), và \(C\) kết thúc, thì hậu điều kiện \(Q\) đúng sau khi chạy.

Đây thường là cách phát biểu **tính đúng từng phần**: khi chương trình kết thúc, kết quả thỏa hậu điều kiện. Nó không tự chứng minh chương trình sẽ kết thúc.

**Tính đúng toàn phần** cần cả hai:

1. Tính đúng từng phần: nếu kết thúc thì kết quả đúng.
2. Tính kết thúc: chương trình kết thúc với mọi đầu vào thỏa tiền điều kiện.

Nếu muốn chứng minh chương trình tính hàm \(f\), ta có thể đặt:

\[
P:\ x\in A,\qquad Q:\ result=f(x).
\]

Sau đó chứng minh chương trình kết thúc và hậu điều kiện đúng. Với kiểu dữ liệu hữu hạn, cần thêm điều kiện rằng kết quả được biểu diễn chính xác hoặc thỏa tiêu chuẩn xấp xỉ đã quy định.

## 8. Tác dụng phụ và trạng thái chương trình

Một hàm toán học chỉ mô tả đầu vào và đầu ra. Cùng một đầu vào luôn có cùng một đầu ra theo ánh xạ đã định nghĩa. Một chương trình có thể còn thay đổi trạng thái bên ngoài:

- Ghi dữ liệu vào tệp.
- Cập nhật cơ sở dữ liệu.
- Thay đổi biến toàn cục.
- Gửi thông điệp qua mạng.
- Đọc đồng hồ hệ thống hoặc dữ liệu ngẫu nhiên.

Ví dụ, một thủ tục nhận số dư tài khoản rồi cập nhật số dư mới không chỉ trả về một giá trị; nó còn thay đổi trạng thái tài khoản. Mô hình toán học phù hợp hơn có thể là hàm trên trạng thái:

\[
T:S\times I\rightarrow S\times O,
\]

trong đó \(S\) là tập trạng thái, \(I\) là tập đầu vào, \(O\) là tập đầu ra. Hàm chuyển trạng thái \(T\) mô tả cả trạng thái mới và kết quả.

Nếu chương trình đọc dữ liệu ngẫu nhiên hoặc phụ thuộc vào môi trường, cùng một đầu vào tường minh có thể tạo ra nhiều kết quả. Khi đó, một hàm toán học đơn giản \(f:A\rightarrow B\) có thể chưa đủ để mô tả; ta cần bổ sung trạng thái, tham số môi trường hoặc mô hình xác suất.

### 8.1. Hàm thuần trong lập trình

Một hàm thuần (pure function) thường có hai đặc điểm:

- Kết quả chỉ phụ thuộc vào các đối số đầu vào.
- Việc gọi hàm không tạo tác dụng phụ quan sát được.

Hàm thuần gần với mô hình hàm toán học hơn, nên dễ suy luận, kiểm thử và thay thế lời gọi bằng kết quả đã tính. Tuy nhiên, một hàm thuần trong chương trình vẫn phải chịu giới hạn của kiểu dữ liệu, ngoại lệ và việc kết thúc.

## 9. Tính hiệu quả không nằm trong định nghĩa hàm

Hai chương trình có thể tính cùng một hàm toán học nhưng có chi phí rất khác nhau. Ví dụ, tính tổng \(1+\cdots+n\) bằng vòng lặp cần \(O(n)\) phép cộng; dùng công thức đóng cần số phép toán cố định, tức \(O(1)\) phép toán số học trong mô hình chi phí đơn giản.

Hàm toán học không quy định:

- Chương trình cần bao nhiêu thời gian.
- Chương trình dùng bao nhiêu bộ nhớ.
- Chương trình có dùng đệ quy hay vòng lặp.
- Chương trình có tận dụng bộ nhớ đệm hoặc tính toán song song.

Đó là các thuộc tính của thuật toán và cài đặt. Khi đánh giá chương trình, ta cần xem xét đồng thời:

1. **Tính đúng:** đầu ra có phù hợp đặc tả không?
2. **Tính kết thúc:** chương trình có dừng trên mọi đầu vào được cam kết không?
3. **Hiệu quả:** thời gian và bộ nhớ có đáp ứng yêu cầu không?
4. **Tính vận hành:** chương trình có xử lý lỗi, tài nguyên và trạng thái theo hợp đồng không?

Một chương trình chậm vẫn có thể tính đúng hàm. Một chương trình rất nhanh vẫn có thể sai nếu trả kết quả không đúng hoặc không xử lý đủ miền đầu vào.

## 10. Quy trình xác định chương trình có tính đúng một hàm hay không

Khi xem xét một cài đặt, hãy đi theo các bước:

1. **Viết đặc tả hàm:** nêu rõ \(f:A\rightarrow B\), công thức hoặc quy tắc ánh xạ.
2. **Xác định miền đầu vào thực tế:** kiểu dữ liệu cho phép giá trị nào, có tiền điều kiện hay giới hạn nào?
3. **Xác định biểu diễn:** cách mã hóa đầu vào và diễn giải đầu ra thành giá trị toán học.
4. **Đọc luồng thực thi:** xét nhánh, vòng lặp, đệ quy, ngoại lệ và tác dụng phụ.
5. **Kiểm tra kết thúc:** chứng minh hoặc xác định điều kiện để chương trình dừng.
6. **Kiểm tra hậu điều kiện:** chứng minh kết quả trả về bằng \(f(x)\), hoặc thỏa giới hạn sai số đã quy định.
7. **Kiểm tra biên:** thử đầu vào nhỏ nhất, lớn nhất, rỗng, ngoài miền và trường hợp dễ tràn hoặc chia cho 0.
8. **Phân tích hiệu quả:** đánh giá thời gian và bộ nhớ trên miền đầu vào dự kiến.

Các bước này tách biệt câu hỏi “chương trình có tính đúng hàm không?” với câu hỏi “chương trình có chạy hiệu quả không?”.

## 11. Ví dụ phân tích: hàm giá trị tuyệt đối

Xét hàm toán học:

\[
abs:\mathbb Z\rightarrow\mathbb N,\qquad
abs(x)=
\begin{cases}
x,&x\ge0,\\
-x,&x<0.
\end{cases}
\]

Một cài đặt dùng số nguyên có dấu:

~~~java
static long abs(long x) {
    return x >= 0 ? x : -x;
}
~~~

Với phần lớn giá trị long, chương trình trả về giá trị tuyệt đối mong muốn. Nhưng giá trị nhỏ nhất của kiểu số nguyên có dấu 64 bit là \(-2^{63}\), còn \(2^{63}\) không biểu diễn được bằng kiểu long. Vì vậy, phép đổi dấu giá trị nhỏ nhất không thể cho kết quả toán học chính xác trong cùng kiểu.

Để cài đặt đúng trên toàn bộ miền kiểu long, cần chọn một hợp đồng khác, ví dụ:

- Từ chối giá trị nhỏ nhất và báo tràn.
- Trả kết quả bằng một kiểu có miền lớn hơn.
- Dùng số nguyên độ dài tùy ý.

Hàm toán học abs trên \(\mathbb Z\) vẫn được định nghĩa đầy đủ. Vấn đề nằm ở giới hạn biểu diễn của chương trình.

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Xem công thức toán học là thuật toán | Công thức không mô tả thứ tự lệnh hay chi phí | Tách đặc tả hàm khỏi cách tính |
| Giả sử chương trình luôn kết thúc | Vòng lặp hoặc đệ quy có thể chạy vô hạn | Chứng minh điều kiện dừng |
| Cho rằng kiểu số nguyên giống \(\mathbb Z\) | Kiểu máy có miền hữu hạn | Xác định miền biểu diễn và xử lý tràn |
| Coi số dấu phẩy động là số thực chính xác | Giá trị thường được lưu xấp xỉ | Đặt tiêu chuẩn sai số |
| Chỉ kiểm tra một vài ví dụ | Kiểm thử không thay thế chứng minh trên toàn miền | Kết hợp kiểm thử với lập luận đúng đắn |
| Bỏ qua tiền điều kiện | Chương trình có thể nhận đầu vào ngoài miền hàm | Đặc tả và kiểm tra đầu vào |
| Bỏ qua tác dụng phụ | Chương trình có thể thay đổi trạng thái ngoài giá trị trả về | Mô hình hóa trạng thái và hiệu ứng |
| Đồng nhất tốc độ với tính đúng | Chương trình nhanh vẫn có thể sai | Kiểm tra hậu điều kiện trước khi đánh giá hiệu năng |

## 13. Bài tập tự kiểm tra

**Câu 1.** Nêu ba thành phần cần xác định khi định nghĩa một hàm toán học \(f:A\rightarrow B\).

**Câu 2.** Vì sao chương trình dùng kiểu số nguyên 64 bit không thể được xem là cài đặt phép cộng trên toàn bộ \(\mathbb Z\)?

**Câu 3.** Một chương trình có bộ ba Hoare \(\{P\}\ C\ \{Q\}\) đúng theo nghĩa đúng từng phần. Có thể kết luận chương trình luôn kết thúc không? Giải thích.

**Câu 4.** Phân biệt yêu cầu chương trình trả chính xác \(f(x)\) với yêu cầu trả xấp xỉ \(\widehat f(x)\) sao cho \(|\widehat f(x)-f(x)|\le\varepsilon\).

**Câu 5.** Vì sao chương trình cập nhật số dư tài khoản cần mô hình trạng thái thay vì chỉ mô tả bằng một hàm từ số tiền giao dịch sang số tiền?

**Câu 6.** Hai chương trình có thể khác nhau về thời gian chạy nhưng vẫn tính cùng một hàm toán học không? Nêu ví dụ.

### Gợi ý đáp án

1. Miền xác định \(A\), đối miền \(B\), và quy tắc ánh xạ \(f\).
2. Vì \(\mathbb Z\) vô hạn, còn kiểu 64 bit chỉ biểu diễn một miền hữu hạn; một số phép cộng có kết quả vượt miền.
3. Không. Đúng từng phần chỉ đảm bảo hậu điều kiện nếu chương trình kết thúc; cần chứng minh riêng tính kết thúc để có đúng toàn phần.
4. Yêu cầu chính xác đòi hỏi kết quả bằng đúng giá trị toán học; yêu cầu xấp xỉ cho phép sai khác nhưng phải nằm trong giới hạn \(\varepsilon\).
5. Vì kết quả cập nhật phụ thuộc số dư trước đó và chương trình làm thay đổi trạng thái tài khoản. Có thể mô hình hóa bằng hàm chuyển trạng thái.
6. Có. Tính tổng \(1+\cdots+n\) bằng vòng lặp và bằng công thức đóng đều tính cùng hàm, nhưng số phép toán khác nhau.

## Kết luận

Hàm toán học là đặc tả ánh xạ giữa miền xác định và đối miền; chương trình là quy trình thực thi nhằm hiện thực hóa ánh xạ đó trên các biểu diễn hữu hạn. Để kết luận chương trình tính đúng một hàm, cần xác định miền đầu vào, bảo đảm chương trình kết thúc, kiểm tra đầu ra tương ứng với đặc tả và xử lý giới hạn biểu diễn. Các yếu tố như thời gian chạy, bộ nhớ, tác dụng phụ và sai số số học thuộc về thuật toán và cài đặt. Phân biệt rõ hai mức mô tả giúp ta thiết kế, chứng minh và kiểm thử phần mềm chính xác hơn.
