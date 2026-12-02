# Hàm sinh mũ cho các đối tượng có nhãn

Khi các phần tử mang nhãn phân biệt, việc ghép hai cấu trúc còn đòi hỏi chọn những nhãn nào thuộc về từng thành phần. Các hệ số nhị thức và đa thức xuất hiện từ bước phân phối nhãn đó. **Hàm sinh mũ** đưa những hệ số này vào ngay quy tắc nhân chuỗi bằng cách chuẩn hóa hệ số theo giai thừa.

Trong chương **Hàm sinh**, bài này giải thích cách mã hóa số lượng cấu trúc có nhãn, diễn giải phép nhân, và xây dựng các tập thành phần không có thứ tự. Những ví dụ về phân hoạch tập hợp, ghép cặp và hoán vị giúp nối mô hình tổ hợp với đại số và thuật toán đếm.

## 1. “Có nhãn” nghĩa là gì?

Với kích thước \(n\), ta thường dùng tập nhãn cố định:

\[
[n]=\{1,2,\ldots,n\}.
\]

Mỗi nhãn xuất hiện đúng một lần trong cấu trúc đang xét. Hai phần tử khác nhãn được phân biệt, dù có cùng vai trò hoặc cùng thuộc một nhóm.

Ví dụ, chia bốn nhãn thành hai cặp không có thứ tự tạo ba cấu trúc:

\[
\{\{1,2\},\{3,4\}\},
\]

\[
\{\{1,3\},\{2,4\}\},
\]

\[
\{\{1,4\},\{2,3\}\}.
\]

Cả ba có cùng kiểu kích thước \(2+2\), nhưng vẫn khác nhau vì thành phần của các cặp khác nhau.

Gọi \(a_n\) là số cấu trúc trên một tập nhãn cố định gồm \(n\) phần tử. Ta giả định việc đổi tên nhãn tạo một song ánh giữa các cấu trúc trên hai tập nhãn cùng kích thước. Khi đó số lượng chỉ phụ thuộc \(n\), không phụ thuộc tên cụ thể của các nhãn.

Mỗi \(a_n\) phải hữu hạn trong các mô hình đếm của bài.

## 2. Định nghĩa hàm sinh mũ

Hàm sinh mũ của dãy \((a_n)_{n\ge0}\) là:

\[
\boxed{A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}.}
\]

Trong khi đó, hàm sinh thường là:

\[
A_{\mathrm{thường}}(x)=\sum_{n\ge0}a_nx^n.
\]

Cùng một dãy số có thể dùng cả hai cách mã hóa. Hàm sinh mũ đặc biệt thuận tiện khi cấu trúc được ghép bằng cách phân phối các nhãn cho thành phần.

### 2.1. Đọc hệ số cho đúng

Trong hàm sinh mũ:

\[
[x^n]A(x)=\frac{a_n}{n!}.
\]

Vì vậy:

\[
\boxed{a_n=n![x^n]A(x).}
\]

Không được đọc trực tiếp hệ số của \(x^n\) thành số cấu trúc nếu chưa nhân lại \(n!\).

Ví dụ, nếu:

\[
A(x)=1+x+\frac32x^2+\frac56x^3+\cdots,
\]

thì:

\[
a_0=1,\quad a_1=1,\quad a_2=3,\quad a_3=5.
\]

Hệ số \(5/6\) không có nghĩa là tồn tại một phần của một cấu trúc. Nó là hệ số sau chuẩn hóa; số cấu trúc trên ba nhãn là \(3!\cdot5/6=5\).

### 2.2. Vì sao gọi là hàm sinh mũ?

Chuỗi mũ có khai triển:

\[
e^x=\sum_{n\ge0}\frac{x^n}{n!}.
\]

Vì thế \(e^x\) là hàm sinh mũ của dãy \(a_n=1\) với mọi \(n\ge0\).

Trong bài này, có thể hiểu tất cả biểu thức theo nghĩa chuỗi lũy thừa hình thức trên các số hữu tỉ. Ta thao tác hệ số mà không cần gán giá trị số cho \(x\) hoặc đặt điều kiện hội tụ giải tích.

## 3. Một số lớp cấu trúc cơ bản

### 3.1. Một tập nhãn, không có cấu trúc bổ sung

Trên một tập nhãn cố định, chỉ có một cách giữ toàn bộ tập đó. Do đó:

\[
a_n=1\quad(n\ge0),
\qquad
A(x)=e^x.
\]

Điều này không đếm các tập con của một tập nền lớn hơn. Tập nhãn đang dùng đã được cố định; ở kích thước \(n\), chỉ có một cấu trúc “toàn bộ các nhãn”.

Nếu yêu cầu không rỗng:

\[
A_+(x)=e^x-1.
\]

### 3.2. Một tập có đúng r nhãn

Nếu lớp chỉ có một cấu trúc trên mỗi tập gồm đúng \(r\) nhãn và không có cấu trúc ở kích thước khác, hàm sinh mũ là:

\[
\frac{x^r}{r!}.
\]

Đặc biệt:

- Một phần tử đơn lẻ: \(x\).
- Một cặp không có thứ tự: \(x^2/2!\).

### 3.3. Thứ tự tuyến tính của các nhãn

Có \(n!\) cách xếp \(n\) nhãn thành một hàng. Hàm sinh mũ là:

\[
\sum_{n\ge0}n!\frac{x^n}{n!}
=\sum_{n\ge0}x^n
=\frac{1}{1-x}.
\]

Một biểu thức đại số có thể mang ý nghĩa khác nhau tùy cách đọc. \(1/(1-x)\) là hàm sinh thường của dãy toàn 1, đồng thời là hàm sinh mũ của dãy \(n!\).

## 4. Quy tắc nhân: phân phối nhãn cho hai thành phần

Giả sử:

\[
A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!},
\qquad
B(x)=\sum_{n\ge0}b_n\frac{x^n}{n!}.
\]

Nhân hai chuỗi:

\[
[x^n](A(x)B(x))
=\sum_{i=0}^{n}\frac{a_i b_{n-i}}{i!(n-i)!}.
\]

Nếu viết tích dưới dạng hàm sinh mũ:

\[
A(x)B(x)=\sum_{n\ge0}c_n\frac{x^n}{n!},
\]

thì:

\[
\boxed{c_n=\sum_{i=0}^{n}\binom ni a_i b_{n-i}.}
\]

Đây là tích chập có trọng số nhị thức, khác công thức \(\sum_i a_i b_{n-i}\) khi đọc các hệ số của hàm sinh thường.

### 4.1. Chứng minh bằng phân phối nhãn

Một kết quả gồm một thành phần loại A và một thành phần loại B, có vai trò riêng, dùng các tập nhãn rời nhau và dùng hết \([n]\).

Nếu thành phần A có \(i\) nhãn:

1. Chọn \(i\) nhãn cho A: \(\binom ni\) cách.
2. Xây dựng cấu trúc A trên những nhãn đó: \(a_i\) cách.
3. Xây dựng cấu trúc B trên các nhãn còn lại: \(b_{n-i}\) cách.

Cộng theo \(i\) cho đúng công thức hệ số của tích.

Giả thiết quan trọng là kết quả xác định duy nhất hai thành phần có vai trò A và B. Nếu chúng bị đồng nhất khi hoán đổi hoặc còn ràng buộc chéo, cần điều chỉnh mô hình.

### 4.2. Ví dụ: tô mỗi nhãn một trong hai màu

Một tập nhãn đỏ có hàm sinh mũ \(e^x\); một tập nhãn xanh cũng vậy. Một phép tô hai màu xác định hai tập nhãn rời nhau, cho phép một trong hai tập rỗng.

Vì thế:

\[
A(x)=e^xe^x=e^{2x}.
\]

Đọc hệ số:

\[
a_n=n![x^n]e^{2x}=2^n.
\]

Từ quy tắc nhân, đây cũng là đẳng thức:

\[
\sum_{i=0}^{n}\binom ni=2^n.
\]

Nếu yêu cầu cả hai màu đều xuất hiện, dùng:

\[
(e^x-1)^2.
\]

Với \(n\ge1\), số phép tô là \(2^n-2\), do loại hai phép tô chỉ dùng một màu. Với \(n=0\), số phép tô dùng đủ hai màu bằng 0.

### 4.3. Nhiều thành phần có vai trò riêng

Với \(r\) thành phần có thứ tự, kích thước lần lượt \(n_1,\ldots,n_r\), tổng bằng \(n\), số cách phân phối nhãn là:

\[
\binom{n}{n_1,\ldots,n_r}
=\frac{n!}{n_1!\cdots n_r!}.
\]

Hệ số của tích \(A_1(x)\cdots A_r(x)\) tự động tạo ra các hệ số đa thức này sau khi nhân lại \(n!\).

## 5. Từ các thành phần có thứ tự đến một tập thành phần

Giả sử lớp thành phần A chỉ chứa cấu trúc không rỗng:

\[
a_0=0,
\qquad
A(0)=0.
\]

Ta muốn xây dựng một cấu trúc là một **tập không có thứ tự gồm k thành phần A**, dùng các tập nhãn rời nhau và dùng hết các nhãn.

### 5.1. Đúng k thành phần

Nếu tạm sắp các thành phần vào \(k\) vị trí có thứ tự, hàm sinh mũ là:

\[
A(x)^k.
\]

Mỗi kết quả không có thứ tự có đúng \(k!\) cách liệt kê các thành phần: vì mỗi thành phần dùng một tập nhãn không rỗng riêng, hai thành phần khác nhau không thể trùng nhau cả về nhãn.

Do đó:

\[
\boxed{\text{Hàm sinh mũ của tập đúng }k\text{ thành phần}=
\frac{A(x)^k}{k!}.}
\]

Ngay cả khi các thành phần có cùng kích thước hoặc cùng dạng trừu tượng, các tập nhãn khác nhau vẫn phân biệt chúng khi tạm sắp thứ tự. Đây là cơ sở cho hệ số \(k!\), không phải một phép chia chỉ dựa vào hình thức của công thức.

### 5.2. Số thành phần tùy ý

Cộng theo \(k\ge0\):

\[
\sum_{k\ge0}\frac{A(x)^k}{k!}
=\exp(A(x)).
\]

Ta có quy tắc tập thành phần:

\[
\boxed{\operatorname{SET}(A)\longleftrightarrow \exp(A(x)),
\qquad A(0)=0.}
\]

Trường hợp \(k=0\) là tập thành phần rỗng, có kích thước 0 và đóng góp hệ số hằng 1.

### 5.3. Vì sao phải loại thành phần rỗng?

Nếu cho phép các thành phần kích thước 0 xuất hiện tùy ý, có thể tạo vô hạn cách thêm chúng mà không thay đổi tổng số nhãn. Cách đếm theo kích thước không còn hữu hạn như mô hình đang xét.

Về mặt hình thức, điều kiện \(A(0)=0\) cũng bảo đảm muốn lấy hệ số bậc \(n\) của \(\exp(A(x))\), chỉ cần xét hữu hạn lũy thừa \(A(x)^k\), cụ thể \(k\le n\).

## 6. Phân hoạch tập hợp và số Bell

Một phân hoạch tập hợp là một tập không có thứ tự gồm các khối không rỗng. Mỗi khối chỉ là một tập nhãn không rỗng, nên hàm sinh mũ của một khối là:

\[
A(x)=e^x-1.
\]

Áp dụng quy tắc tập thành phần:

\[
\boxed{B(x)=\exp(e^x-1).}
\]

Ở đây:

\[
B(x)=\sum_{n\ge0}B_n\frac{x^n}{n!},
\]

với \(B_n\) là số Bell, đếm mọi phân hoạch của tập \([n]\).

Các hệ số đầu:

\[
B(x)=1+x+2\frac{x^2}{2!}+5\frac{x^3}{3!}
+15\frac{x^4}{4!}+52\frac{x^5}{5!}+\cdots.
\]

Đặc biệt, số phân hoạch trên 4 nhãn là 15, chứ không phải \(15/4!\).

### 6.1. Đúng k khối và số Stirling loại hai

Nếu yêu cầu đúng \(k\) khối không rỗng:

\[
\boxed{
\sum_{n\ge0}S(n,k)\frac{x^n}{n!}
=\frac{(e^x-1)^k}{k!}.
}
\]

Vế phải trước hết phân phối nhãn cho \(k\) khối có thứ tự, rồi bỏ thứ tự của các khối.

Với \(k=2\):

\[
\frac{(e^x-1)^2}{2}
=\frac{e^{2x}-2e^x+1}{2}.
\]

Với \(n\ge1\):

\[
S(n,2)=\frac{2^n-2}{2}=2^{n-1}-1.
\]

Ví dụ:

\[
S(4,2)=2^3-1=7.
\]

Trường hợp \(n=0\) được đọc riêng từ hệ số hằng và cho \(S(0,2)=0\).

## 7. Ghép cặp và các thành phần kích thước bị giới hạn

### 7.1. Ghép tất cả các nhãn thành cặp

Một cặp không có thứ tự trên hai nhãn có hàm sinh mũ:

\[
P(x)=\frac{x^2}{2}.
\]

Một phép ghép cặp toàn bộ nhãn là một tập các cặp, nên:

\[
M(x)=\exp\left(\frac{x^2}{2}\right)
=\sum_{m\ge0}\frac{x^{2m}}{2^m m!}.
\]

Do đó, trên \(2m\) nhãn, số phép ghép cặp là:

\[
\boxed{M_{2m}=\frac{(2m)!}{2^m m!}.}
\]

Với số nhãn lẻ, số phép ghép cặp toàn bộ bằng 0 vì chuỗi không có hạng bậc lẻ.

Ví dụ:

\[
M_6=\frac{6!}{2^3\,3!}=15.
\]

Ở đây không có điều kiện hình học về các cặp cắt nhau. Nếu đặt các điểm lên đường tròn và cấm các dây ghép cắt nhau, đó là một bài toán có ràng buộc khác.

### 7.2. Cho phép khối đơn hoặc khối đôi

Nếu mỗi thành phần là một nhãn đứng riêng hoặc một cặp, hàm sinh mũ của thành phần là:

\[
A(x)=x+\frac{x^2}{2}.
\]

Hàm sinh mũ của toàn bộ cấu trúc là:

\[
I(x)=\exp\left(x+\frac{x^2}{2}\right).
\]

Các cấu trúc này cũng tương ứng với các hoán vị tự nghịch đảo: nhãn đứng riêng là điểm cố định, mỗi cặp là một chu trình độ dài 2.

Xét một nhãn đặc biệt trong \(n\ge2\) nhãn:

- Nếu nó đứng riêng, còn \(I_{n-1}\) cách.
- Nếu nó ghép cặp, có \(n-1\) cách chọn bạn ghép và \(I_{n-2}\) cách xử lý phần còn lại.

Vì vậy:

\[
I_n=I_{n-1}+(n-1)I_{n-2},
\qquad I_0=I_1=1.
\]

Chẳng hạn \(I_4=10\): một cách toàn khối đơn, sáu cách có một cặp, ba cách có hai cặp.

## 8. Chu trình và hoán vị

### 8.1. Một chu trình trên k nhãn

Với \(k\ge1\), số chu trình có hướng trên một tập \(k\) nhãn là:

\[
(k-1)!.
\]

Có \(k!\) thứ tự tuyến tính, nhưng mỗi chu trình có đúng \(k\) cách chọn vị trí bắt đầu khi viết vòng. Phản xạ không được đồng nhất.

Hàm sinh mũ của một chu trình không rỗng là:

\[
C(x)=\sum_{k\ge1}(k-1)!\frac{x^k}{k!}
=\sum_{k\ge1}\frac{x^k}{k}
=-\log(1-x).
\]

Biểu thức logarit được hiểu bằng chuỗi hình thức không có hệ số hằng.

### 8.2. Một hoán vị là một tập các chu trình

Mọi hoán vị phân rã duy nhất thành các chu trình rời nhau. Thứ tự liệt kê chu trình không quan trọng; các tập nhãn của chúng rời nhau.

Do đó:

\[
\operatorname{Perm}(x)
=\exp(C(x))
=\exp(-\log(1-x))
=\frac{1}{1-x}.
\]

Đọc theo hàm sinh mũ:

\[
n![x^n]\frac{1}{1-x}=n!.
\]

Kết quả khớp với số hoán vị của \(n\) nhãn.

Ví dụ này cũng cho thấy hai lớp cấu trúc có thể có cùng hàm sinh mũ nếu có cùng số lượng ở mỗi kích thước. Biểu thức đếm không tự ghi lại mọi chi tiết của cấu trúc.

## 9. Đánh dấu một nhãn bằng đạo hàm

Cho:

\[
A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}.
\]

Đạo hàm hình thức:

\[
A'(x)=\sum_{n\ge0}a_{n+1}\frac{x^n}{n!}.
\]

Vì vậy, đạo hàm dịch dãy số đếm một vị trí theo cách chuẩn hóa của hàm sinh mũ.

Nếu muốn chọn một nhãn đang có trong cấu trúc và đánh dấu nó, mỗi cấu trúc kích thước \(n\) có \(n\) lựa chọn. Hàm sinh mũ của cấu trúc được đánh dấu là:

\[
\boxed{xA'(x)=\sum_{n\ge0}na_n\frac{x^n}{n!}.}
\]

Thừa số \(x\) giữ nguyên tổng kích thước. Không được bỏ nó nếu đang đếm cấu trúc cùng kích thước với một nhãn được đánh dấu.

### Ví dụ suy ra truy hồi Bell

Từ:

\[
B(x)=\exp(e^x-1),
\]

lấy đạo hàm:

\[
B'(x)=e^xB(x).
\]

Đọc hệ số theo quy tắc nhân hàm sinh mũ:

\[
\boxed{B_{n+1}=\sum_{k=0}^{n}\binom nkB_k.}
\]

Hệ số nhị thức xuất hiện do việc phân phối \(n\) nhãn cho hai thành phần, không phải do một phép biến đổi tùy ý ở cuối.

## 10. Triển khai số đếm mà không dùng số thực

Mặc dù hàm sinh mũ có các hệ số như \(a_n/n!\), chương trình thường không cần lưu các phân số đó. Có thể suy ra truy hồi nguyên rồi tính trực tiếp dãy \(a_n\).

Ví dụ, từ truy hồi Bell ở trên:

```text
Bell[0] = 1

for n = 0..N-1:
    Bell[n + 1] = 0
    choose = 1  // C(n, 0)

    for k = 0..n:
        Bell[n + 1] += choose * Bell[k]
        if k < n:
            choose = choose * (n - k) / (k + 1)

return Bell[N]
```

Phép cập nhật `choose` dùng công thức:

\[
\binom n{k+1}=\binom nk\frac{n-k}{k+1}.
\]

Cần nhân trước rồi chia để phép chia nguyên thực hiện trên một tử số chia hết. Dùng số nguyên lớn khi các giá trị vượt giới hạn kiểu số thông thường.

Thuật toán dùng \(O(N^2)\) bước số học và \(O(N)\) ô nhớ cho các số Bell. Chi phí thực tế còn phụ thuộc độ dài các số nguyên lớn, nên số bước số học chưa phải độ phức tạp bit đầy đủ.

Một cách tính khác là dùng số Stirling và cộng theo số khối. Hàm sinh mũ giúp tìm công thức và giải thích cấu trúc; không bắt buộc chọn biểu diễn hệ số hữu tỉ trong quá trình chạy chương trình.

## 11. Bảng các mô hình cơ bản

Trong bảng sau, \(a_n\) luôn là số cấu trúc trên một tập nhãn cố định gồm \(n\) phần tử:

| Cấu trúc | Hàm sinh mũ |
|---|---|
| Một phần tử đơn lẻ | \(x\) |
| Một tập nhãn tùy ý, không có cấu trúc bổ sung | \(e^x\) |
| Một tập nhãn không rỗng | \(e^x-1\) |
| Một tập gồm đúng r nhãn | \(x^r/r!\) |
| Một thứ tự tuyến tính | \(1/(1-x)\) |
| Một chu trình không rỗng | \(-\log(1-x)\) |
| Một tập thành phần không rỗng thuộc lớp A | \(\exp(A(x))\), với \(A(0)=0\) |
| Một phân hoạch tập hợp | \(\exp(e^x-1)\) |
| Một phép ghép cặp toàn bộ nhãn | \(\exp(x^2/2)\) |

Dòng về tập thành phần cho phép có 0 thành phần; yêu cầu “không rỗng” ở đó áp dụng cho **từng thành phần**, không bắt buộc toàn bộ tập thành phần phải khác rỗng.

## 12. Những nhầm lẫn thường gặp

### 12.1. Coi chia cho n! là bỏ nhãn

Hàm sinh mũ dùng \(a_n/n!\) để chuẩn hóa đại số. Số này không nói chung là số cấu trúc không nhãn.

Ví dụ, có đúng một cấu trúc “tập của toàn bộ n nhãn”. Chia số lượng 1 cho \(n!\) cho hệ số của \(e^x\), không cho số tập không nhãn. Việc bỏ nhãn là một bài toán về lớp tương đương và đối xứng, cần lập luận riêng.

### 12.2. Quên phân phối nhãn khi nhân

Nếu \(a_n,b_n\) là số đếm có nhãn, hệ số số đếm của tích là:

\[
\sum_i\binom ni a_i b_{n-i},
\]

không phải \(\sum_i a_i b_{n-i}\).

### 12.3. Dùng quy tắc tập thành phần khi có thành phần rỗng

Quy tắc \(\exp(A(x))\) trong mô hình chuẩn yêu cầu \(A(0)=0\). Điều kiện này bảo đảm tính hữu hạn theo kích thước và cơ sở loại thứ tự của các thành phần.

### 12.4. Chia cho k! ở sai mô hình

Nếu các thành phần mang nhãn vai trò riêng, chẳng hạn máy chủ A, B và C, thứ tự hoặc vai trò của chúng được phân biệt. Khi đó không được tự bỏ vai trò bằng cách chia cho \(k!\).

Ngược lại, với một tập các khối không rỗng không có nhãn, cần loại các thứ tự liệt kê khối theo chứng minh số lần lặp đồng đều.

### 12.5. Nhầm nhãn phần tử với nhãn khối

Trong phân hoạch tập hợp, các phần tử có nhãn nhưng các khối không có nhãn. Hai mức này độc lập. Cụm từ “đối tượng có nhãn” không có nghĩa mọi nhóm được tạo ra cũng có nhãn riêng.

## 13. Bài tập tự luyện có lời giải

### Bài 1. Đọc hệ số hàm sinh mũ

Biết \([x^4]A(x)=5/8\) và \(A(x)\) là hàm sinh mũ của dãy số đếm \(a_n\). Tính \(a_4\).

**Lời giải:**

\[
a_4=4!\cdot\frac58=24\cdot\frac58=15.
\]

### Bài 2. Ba màu cho các nhãn

Có bao nhiêu cách tô 5 nhãn bằng ba màu, không bắt buộc mọi màu xuất hiện? Viết hàm sinh mũ.

**Lời giải:** mỗi màu nhận một tập nhãn có thể rỗng. Ba màu có vai trò riêng, nên:

\[
A(x)=e^xe^xe^x=e^{3x}.
\]

Số cách là:

\[
5![x^5]e^{3x}=3^5=243.
\]

### Bài 3. Đúng hai khối không có nhãn

Dùng hàm sinh mũ để tính số phân hoạch của 5 nhãn thành đúng hai khối không rỗng.

**Lời giải:**

\[
S(5,2)=5![x^5]\frac{(e^x-1)^2}{2}
=\frac{2^5-2}{2}=15.
\]

Nếu hai khối có nhãn A và B, số cách gấp \(2!\) lần, bằng 30.

### Bài 4. Ghép tám nhãn thành cặp

Tính số cách ghép 8 nhãn thành 4 cặp không có thứ tự.

**Lời giải:**

\[
8![x^8]e^{x^2/2}
=\frac{8!}{2^4\,4!}=105.
\]

Thừa số \(2^4\) loại thứ tự trong từng cặp; \(4!\) loại thứ tự liệt kê các cặp.

### Bài 5. Phân hoạch thành khối đơn hoặc đôi

Tính số cách chia 4 nhãn thành các khối có kích thước 1 hoặc 2.

**Lời giải:** có một cách toàn khối đơn, \(\binom42=6\) cách có đúng một cặp, và 3 cách có hai cặp. Tổng:

\[
1+6+3=10.
\]

Đây là \(4![x^4]\exp(x+x^2/2)\).

### Bài 6. Chọn đúng phép nhân

Một lớp có đúng một cấu trúc trên mỗi tập nhãn, lớp thứ hai cũng vậy. Nếu ghép hai thành phần có vai trò riêng dùng hết n nhãn, số cấu trúc có phải \(n+1\) không?

**Lời giải:** không. \(n+1\) chỉ đếm các cách chia **kích thước** \(i+(n-i)\), chưa chọn những nhãn nào thuộc thành phần thứ nhất.

Số đúng là:

\[
\sum_{i=0}^{n}\binom ni=2^n,
\]

khớp với tích hàm sinh mũ \(e^xe^x=e^{2x}\).

## 14. Các ý cần ghi nhớ

- Hàm sinh mũ mã hóa số đếm bằng \(A(x)=\sum a_nx^n/n!\); phải đọc lại bằng \(a_n=n![x^n]A(x)\).
- Phép nhân tự động đưa vào hệ số chọn nhãn \(\binom ni\).
- Một tập không có thứ tự gồm đúng \(k\) thành phần không rỗng có hàm sinh mũ \(A(x)^k/k!\).
- Cho phép số thành phần tùy ý dẫn đến \(\exp(A(x))\), với \(A(0)=0\).
- Phân hoạch tập hợp có hàm sinh mũ \(\exp(e^x-1)\); ghép cặp toàn bộ nhãn có hàm sinh mũ \(\exp(x^2/2)\).
- Chuẩn hóa theo giai thừa giúp đại số hóa việc phân phối nhãn; nó không tự thực hiện bài toán bỏ nhãn hoặc xử lý đối xứng.
- Khi triển khai, có thể tính các số đếm nguyên bằng truy hồi và số nguyên lớn, thay vì lưu các hệ số phân số của chuỗi.