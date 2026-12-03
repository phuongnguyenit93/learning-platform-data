# So sánh \(n^{\log n}\), \(2^n\) và \(n!\)

Khi đánh giá thuật toán, ta cần biết thời gian hoặc bộ nhớ tăng nhanh đến đâu khi kích thước đầu vào \(n\) lớn dần. Những biểu thức như \(n^{\log n}\), \(2^n\) và \(n!\) đều tăng nhanh, nhưng chúng không tăng cùng tốc độ. Thứ tự tăng trưởng giúp ta nhận ra thuật toán nào có thể mở rộng đến đầu vào lớn, thuật toán nào chỉ phù hợp với kích thước nhỏ và vì sao việc liệt kê mọi khả năng thường trở nên rất tốn kém.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích tốc độ tăng là một phần của việc đánh giá thời gian, bộ nhớ và khả năng mở rộng. Ta cần kết hợp ký pháp tiệm cận với mô hình chi phí, cấu trúc bài toán và yêu cầu đầu ra. Bài này tập trung so sánh ba hàm \(n^{\log n}\), \(2^n\) và \(n!\), giải thích thứ tự của chúng bằng logarit và công thức Stirling, rồi liên hệ với các dạng thuật toán thường gặp.

Sau bài học, người học có thể:

- Nhận biết \(n^{\log n}\) là tốc độ tăng siêu đa thức nhưng dưới hàm mũ.
- Giải thích vì sao \(n^{\log n}\) tăng chậm hơn \(2^n\) khi \(n\) đủ lớn.
- Giải thích vì sao \(2^n\) tăng chậm hơn \(n!\) khi \(n\) đủ lớn.
- Dùng logarit để so sánh các hàm tăng rất nhanh.
- Nhận biết vai trò của cơ số logarit và tránh kết luận mơ hồ khi chưa nêu quy ước.
- Liên hệ các tốc độ tăng với tìm kiếm, liệt kê tập con, hoán vị và chi phí đầu ra.

## 1. Ba hàm cần so sánh

Trước tiên, ta xác định ý nghĩa của từng biểu thức.

| Hàm | Dạng tăng trưởng | Trực giác |
|---|---|---|
| \(n^{\log n}\) | Siêu đa thức, dưới hàm mũ | Cơ số và số mũ đều phụ thuộc kích thước đầu vào |
| \(2^n\) | Hàm mũ | Mỗi khi tăng \(n\) thêm 1, giá trị được nhân đôi |
| \(n!\) | Giai thừa | Nhân liên tiếp các số nguyên từ 1 đến \(n\) |

Trong bài này, khi viết \(\log n\) trong số mũ, ta hiểu đó là logarit với một cơ số cố định \(b>1\), tức:

\[
n^{\log_b n}.
\]

Trong nhiều tài liệu thuật toán, quy ước thường dùng là \(b=2\), khi đó biểu thức là \(n^{\log_2 n}\). Cần nêu cơ số khi muốn so sánh chính xác các biểu thức dạng này, vì đổi cơ số logarit làm thay đổi một hằng số trong số mũ, và hằng số đó không thể được bỏ qua như một hệ số nhân bên ngoài.

Ba hàm đều được xét với \(n\) là số nguyên dương và \(n\) tiến tới vô hạn. Thứ tự tiệm cận mô tả hành vi dài hạn; ở đầu vào nhỏ, giá trị cụ thể có thể chưa phản ánh thứ tự đó.

## 2. \(n^{\log n}\): nhanh hơn mọi đa thức cố định

Một đa thức bậc \(k\) có dạng tăng trưởng \(n^k\), trong đó \(k\) là hằng số. Với \(n^{\log_b n}\), số mũ \(\log_b n\) tăng dần theo \(n\), nên nó không phải một đa thức có bậc cố định.

Ta có thể chứng minh rằng với mọi hằng số \(k>0\):

\[
n^k=o(n^{\log_b n}).
\]

Để thấy điều này, xét tỷ số:

\[
\frac{n^k}{n^{\log_b n}}
=n^{k-\log_b n}.
\]

Khi \(n\) đủ lớn, \(\log_b n\) lớn hơn \(k\) và tiếp tục tăng không giới hạn. Do đó số mũ \(k-\log_b n\) giảm về các giá trị âm có độ lớn tăng dần, khiến tỷ số tiến về 0.

Vì vậy, \(n^{\log_b n}\) tăng nhanh hơn mọi đa thức \(n^k\) với \(k\) cố định. Ta gọi đây là tốc độ tăng **siêu đa thức** (superpolynomial).

Có thể viết lại bằng hàm mũ và logarit tự nhiên:

\[
n^{\log_b n}
=\exp\left((\ln n)(\log_b n)\right)
=\exp\left(\frac{(\ln n)^2}{\ln b}\right).
\]

Công thức này cho thấy logarit của hàm là một biểu thức bậc hai theo \(\ln n\). Nó tăng nhanh hơn \(k\ln n\) với mọi \(k\) cố định, nhưng chậm hơn một hàm tuyến tính theo \(n\). Đó là trực giác quan trọng để so sánh nó với đa thức và hàm mũ.

### Vì sao cần chú ý cơ số logarit?

Với hai cơ số cố định \(b,c>1\):

\[
n^{\log_b n}
=\exp\left(\frac{(\ln n)^2}{\ln b}\right),
\qquad
n^{\log_c n}
=\exp\left(\frac{(\ln n)^2}{\ln c}\right).
\]

Nếu \(b\ne c\), tỷ số của hai hàm có thể tăng hoặc giảm không bị chặn; nói chung chúng không thuộc cùng một lớp \(\Theta\). Vì thế, quy tắc “đổi cơ số logarit chỉ tạo ra hệ số hằng số” chỉ áp dụng trực tiếp cho một logarit đứng riêng, hoặc khi logarit xuất hiện như một thừa số nhân. Khi logarit nằm trong số mũ của \(n\), thay đổi cơ số làm thay đổi hệ số của \((\ln n)^2\) trong số mũ của hàm mũ tương đương.

Trong phần còn lại, ta giữ cố định cơ số \(b\). Kết luận so sánh với \(2^n\) và \(n!\) đúng với mọi cơ số cố định \(b>1\).

## 3. \(2^n\): tăng theo cấp số nhân

Hàm \(2^n\) là hàm mũ cơ số 2. Ta có:

\[
2^{n+1}=2\cdot2^n.
\]

Mỗi khi đầu vào tăng thêm một đơn vị, giá trị hàm tăng gấp đôi. Nếu đầu vào tăng thêm \(k\) đơn vị, giá trị tăng gấp \(2^k\) lần.

Hàm mũ xuất hiện tự nhiên khi mỗi bước có hai lựa chọn độc lập. Chẳng hạn, một tập có \(n\) phần tử có \(2^n\) tập con, vì mỗi phần tử hoặc được chọn hoặc không được chọn. Một thuật toán duyệt tất cả các tập con phải xử lý số khả năng tăng theo cấp số nhân.

So với đa thức cố định, hàm mũ tăng nhanh hơn:

\[
n^k=o(2^n)
\]

với mọi hằng số \(k>0\). Tuy nhiên, hàm mũ vẫn tăng chậm hơn giai thừa \(n!\) khi \(n\) đủ lớn.

## 4. \(n!\): tăng nhanh hơn mọi hàm mũ cơ số cố định

Giai thừa được định nghĩa:

\[
n!=1\cdot2\cdot3\cdots n.
\]

Do có nhiều thừa số tăng dần, giai thừa cuối cùng vượt mọi hàm mũ \(c^n\) với cơ số \(c>1\) cố định:

\[
c^n=o(n!).
\]

Một cách nhìn đơn giản là xét các thừa số ở nửa cuối tích. Với \(n\) đủ lớn, có ít nhất \(n/2\) thừa số cuối, và mỗi thừa số đó đều ít nhất bằng \(n/2\). Vì vậy:

\[
n!\ge\left(\frac n2\right)^{n/2}.
\]

Khi \(n\) tăng, cơ số \(n/2\) cũng tăng, nên:

\[
\frac{(n/2)^{n/2}}{c^n}
=\left(\frac{\sqrt{n/2}}{c}\right)^n\longrightarrow\infty
\]

với mọi \(c>1\) cố định. Điều đó giải thích vì sao giai thừa vượt mọi hàm mũ có cơ số cố định.

Giai thừa xuất hiện khi liệt kê mọi hoán vị của \(n\) phần tử. Ở vị trí đầu có \(n\) lựa chọn, vị trí tiếp theo có \(n-1\) lựa chọn, rồi \(n-2\), cho đến lựa chọn cuối cùng. Tổng số hoán vị là:

\[
n(n-1)(n-2)\cdots1=n!.
\]

## 5. Thứ tự tăng trưởng của ba hàm

Với cơ số logarit \(b>1\) cố định, thứ tự tăng trưởng là:

\[
n^{\log_b n}\ll2^n\ll n!.
\]

Ký hiệu \(\ll\) trong phần này có nghĩa hàm bên trái là \(o\) của hàm bên phải. Ta sẽ chứng minh từng quan hệ.

### Chứng minh \(n^{\log_b n}=o(2^n)\)

Xét tỷ số:

\[
\frac{n^{\log_b n}}{2^n}.
\]

Lấy logarit tự nhiên:

\[
\ln\left(\frac{n^{\log_b n}}{2^n}\right)
=\frac{(\ln n)^2}{\ln b}-n\ln2.
\]

Ta biết:

\[
(\ln n)^2=o(n).
\]

Do đó, số hạng thứ nhất tăng chậm hơn số hạng tuyến tính \(n\ln2\). Hiệu ở vế phải tiến về âm vô hạn, nên tỷ số ban đầu tiến về 0:

\[
\boxed{n^{\log_b n}=o(2^n)}.
\]

### Chứng minh \(2^n=o(n!)\)

Dùng công thức Stirling:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Suy ra:

\[
\frac{2^n}{n!}
\sim
\frac{1}{\sqrt{2\pi n}}
\left(\frac{2e}{n}\right)^n.
\]

Khi \(n\) tăng, \(2e/n\) tiến về 0. Vì vậy tỷ số tiến về 0:

\[
\boxed{2^n=o(n!)}.
\]

Kết hợp hai kết quả, ta được:

\[
n^{\log_b n}=o(2^n)
\quad\text{và}\quad
2^n=o(n!).
\]

Cần hiểu từng quan hệ little-o riêng biệt. Chúng cho biết khoảng cách tốc độ tăng ngày càng lớn khi \(n\) tiến tới vô hạn.

## 6. So sánh bằng logarit để tránh các con số quá lớn

Các giá trị \(2^n\) và \(n!\) nhanh chóng trở nên rất lớn. Thay vì tính trực tiếp, ta so sánh logarit của chúng. Vì logarit là hàm tăng, nếu:

\[
\ln f(n)<\ln g(n),
\]

thì \(f(n)<g(n)\) với các giá trị \(n\) đang xét.

Ba logarit cần so sánh là:

\[
\begin{aligned}
\ln(n^{\log_b n})
&=\frac{(\ln n)^2}{\ln b},\\
\ln(2^n)
&=n\ln2,\\
\ln(n!)
&=\sum_{k=1}^{n}\ln k.
\end{aligned}
\]

Dùng Stirling, ta có xấp xỉ:

\[
\ln(n!)
=n\ln n-n+O(\ln n).
\]

Vì thế, ba mức tăng của logarit có dạng:

| Hàm ban đầu | Logarit của hàm | Thành phần chi phối |
|---|---|---|
| \(n^{\log_b n}\) | \((\ln n)^2/\ln b\) | Bình phương logarit |
| \(2^n\) | \(n\ln2\) | Tuyến tính theo \(n\) |
| \(n!\) | \(n\ln n-n+O(\ln n)\) | \(n\ln n\) |

Ta có thứ tự:

\[
(\ln n)^2\ll n\ll n\ln n.
\]

Đây là cách nhìn ngắn gọn để hiểu thứ tự của ba hàm ban đầu sau khi lấy logarit.

## 7. Giá trị ở đầu vào hữu hạn có thể gây bất ngờ

Thứ tự tiệm cận chỉ mô tả hành vi khi \(n\) đủ lớn. Ở một số đầu vào nhỏ, hàm có tốc độ tăng tiệm cận chậm hơn vẫn có thể có giá trị lớn hơn.

Bảng sau dùng \(\log_2 n\) cho biểu thức \(n^{\log n}\). Các số được làm tròn:

| \(n\) | \(n^{\log_2 n}\) | \(2^n\) | \(n!\) |
|---:|---:|---:|---:|
| 10 | khoảng \(2.097\) | \(1.024\) | \(3.628.800\) |
| 16 | \(65.536\) | \(65.536\) | khoảng \(2,09\times10^{13}\) |
| 32 | khoảng \(3,36\times10^7\) | khoảng \(4,29\times10^9\) | khoảng \(2,63\times10^{35}\) |

Tại \(n=10\), \(n^{\log_2 n}\) còn lớn hơn \(2^n\). Tại \(n=16\), hai giá trị bằng nhau. Sau đó, \(2^n\) tăng nhanh hơn và cuối cùng vượt xa \(n^{\log_2 n}\). Trong khi đó, \(n!\) đã rất lớn ở các kích thước này và tiếp tục vượt xa \(2^n\).

Bảng này nhắc rằng ký pháp tiệm cận không thay thế phép đo ở kích thước đầu vào thực tế. Hệ số triển khai, chi phí khởi tạo, bộ nhớ đệm và cách biểu diễn dữ liệu có thể làm thay đổi thứ tự thời gian chạy ở quy mô nhỏ.

## 8. Liên hệ với các dạng thuật toán

Ba tốc độ tăng thường gắn với những cấu trúc bài toán khác nhau.

### \(n^{\log n}\): siêu đa thức

Nếu thuật toán có thời gian \(T(n)=n^{\log_b n}\), thời gian chạy tăng nhanh hơn mọi đa thức bậc cố định. Tuy vậy, nó vẫn tăng chậm hơn \(2^n\) về mặt tiệm cận. Đây là một mức tăng rất lớn: việc nhân đôi kích thước đầu vào có thể làm thời gian tăng mạnh, nên chỉ có thể xử lý đầu vào vừa phải tùy hằng số và môi trường.

Không nên gọi \(n^{\log n}\) là đa thức theo nghĩa thông thường, vì bậc của nó không phải hằng số. Cũng không nên gọi nó là hàm mũ \(c^n\) với cơ số cố định, vì logarit của nó chỉ tăng như \((\ln n)^2\), nhỏ hơn tuyến tính theo \(n\).

### \(2^n\): duyệt không gian lựa chọn nhị phân

Một thuật toán có \(2^n\) trạng thái hoặc ứng viên thường xuất hiện khi mỗi phần tử có hai lựa chọn. Ví dụ:

- Liệt kê mọi tập con của một tập \(n\) phần tử.
- Duyệt mọi cấu hình bật/tắt của \(n\) biến nhị phân.
- Thử mọi cách chọn hoặc không chọn từng phần tử trong một bài toán tổ hợp.

Nếu mỗi ứng viên cần thêm \(O(n)\) thời gian để xây dựng hoặc kiểm tra, tổng thời gian có thể là \(O(n2^n)\). Cần phân biệt số lượng ứng viên \(2^n\) với chi phí xử lý từng ứng viên.

### \(n!\): duyệt mọi thứ tự

Giai thừa xuất hiện khi cần thử mọi hoán vị hoặc thứ tự của \(n\) đối tượng. Ví dụ:

- Liệt kê mọi thứ tự sắp xếp của \(n\) công việc.
- Thử mọi hoán vị trong một tìm kiếm vét cạn.
- Xét tất cả các cách sắp thứ tự đỉnh hoặc đối tượng trong một mô hình tổ hợp.

Nếu mỗi hoán vị còn cần \(O(n)\) thời gian để đánh giá, tổng thời gian có thể là \(O(n\cdot n!)\). Đầu ra nếu phải ghi từng hoán vị cũng có kích thước ít nhất tỷ lệ với số hoán vị nhân độ dài mỗi hoán vị.

## 9. Tác động đến khả năng mở rộng

Giả sử máy tính có thể thực hiện \(M\) phép toán mỗi giây. Nếu thuật toán cần \(2^n\) phép toán, số phép toán tăng gấp đôi mỗi khi \(n\) tăng thêm 1. Nếu cần \(n!\) phép toán, tốc độ tăng còn nhanh hơn: từ \(n!\) sang \((n+1)!\) là nhân với \(n+1\).

Với \(n^{\log n}\), số phép toán không tăng theo một hệ số cố định khi tăng \(n\) thêm 1; cần xem công thức hoặc logarit để đánh giá. Khi đầu vào lớn, mức tăng siêu đa thức này vẫn có thể khiến thời gian chạy vượt ngân sách.

Không có một ngưỡng \(n\) duy nhất phù hợp với mọi máy và mọi bài toán. Ngưỡng thực tế phụ thuộc vào:

- Số phép toán thực tế trên mỗi trạng thái.
- Bộ nhớ cần cho trạng thái và kết quả trung gian.
- Chi phí tạo, mã hóa và ghi đầu ra.
- Khả năng cắt tỉa các nhánh không thể tạo nghiệm.
- Cấu trúc dữ liệu và các tính chất đặc biệt của đầu vào.
- Thời gian đáp ứng và giới hạn tài nguyên của ứng dụng.

Một thuật toán vét cạn có thể vẫn phù hợp nếu \(n\) nhỏ, hoặc nếu có thể cắt tỉa phần lớn không gian tìm kiếm. Ngược lại, một thuật toán có cận tiệm cận tốt vẫn có thể chậm nếu hệ số triển khai lớn hoặc truy cập bộ nhớ kém hiệu quả.

## 10. Đếm ứng viên, kích thước đầu ra và thời gian xử lý

Khi thuật toán phải liệt kê kết quả, số lượng ứng viên không phải lúc nào cũng bằng tổng thời gian. Cần tách:

- \(K(n)\): số ứng viên hoặc kết quả được tạo.
- \(C(n)\): chi phí tạo hoặc kiểm tra một ứng viên.
- \(L(n)\): tổng kích thước đầu ra nếu phải ghi tất cả kết quả.

Một mô hình đơn giản là:

\[
T(n)=T_{\text{chuẩn bị}}(n)+K(n)C(n)+T_{\text{ghi}}(L(n)).
\]

Nếu \(K(n)=2^n\) và mỗi ứng viên cần \(O(n)\) thao tác, phần xử lý ứng viên có thể là \(O(n2^n)\). Nếu cần xuất mọi hoán vị, \(K(n)=n!\), và riêng phần ghi từng hoán vị dài \(n\) đã cần lượng dữ liệu tỷ lệ với \(n\cdot n!\).

Nếu ứng dụng chỉ cần đếm số kết quả, tìm một kết quả hoặc lấy một mẫu, có thể không cần tạo toàn bộ đầu ra. Việc thay đổi yêu cầu có thể giảm mạnh chi phí, nhưng cần nêu rõ kết quả trả về có còn đầy đủ hay không.

## 11. Các lỗi thường gặp

**Gọi \(n^{\log n}\) là đa thức.** Bậc \(\log n\) thay đổi theo đầu vào, nên hàm này tăng nhanh hơn mọi đa thức có bậc cố định.

**Gọi \(n^{\log n}\) là hàm mũ \(2^n\).** Hai hàm có thứ tự tăng trưởng khác nhau. Với cơ số logarit cố định, \(n^{\log n}=o(2^n)\).

**Cho rằng đổi cơ số logarit luôn không ảnh hưởng.** Đổi cơ số trong một thừa số \(\log n\) chỉ nhân với hằng số; đổi cơ số trong số mũ của \(n^{\log_b n}\) thay đổi hệ số của \((\ln n)^2\), nên có thể thay đổi lớp \(\Theta\).

**Dùng giá trị nhỏ để kết luận thứ tự tiệm cận.** Hai hàm có thể đổi thứ tự ở một số kích thước nhỏ. Cần chứng minh giới hạn hoặc dùng một định lý so sánh.

**Quên chi phí xử lý từng ứng viên.** \(2^n\) là số cấu hình, nhưng nếu mỗi cấu hình cần \(O(n)\) thao tác thì tổng thời gian có thể là \(O(n2^n)\).

**Quên chi phí đầu ra.** Nếu cần ghi mọi hoán vị, chỉ đếm số phép so sánh trong quá trình tìm kiếm sẽ bỏ qua lượng dữ liệu phải xuất.

**Cho rằng thuật toán giai thừa luôn phải chạy hết \(n!\) trường hợp.** Một thuật toán có thể cắt tỉa nhánh, tận dụng cấu trúc hoặc giải bài toán bằng phương pháp khác. \(n!\) mô tả số hoán vị có thể có; nó không tự động là cận dưới cho mọi thuật toán giải bài toán liên quan.

## 12. Quy trình so sánh hai tốc độ tăng

Khi cần so sánh hai hàm tăng nhanh, hãy làm theo các bước:

1. **Xác định miền và biến.** \(n\) là số nguyên dương tiến tới vô hạn hay còn có tham số khác?
2. **Nêu rõ cơ số.** Đặc biệt khi logarit nằm trong số mũ, cần cố định cơ số.
3. **Lập tỷ số.** Xét \(f(n)/g(n)\) để xác định hàm nào tăng nhanh hơn.
4. **Lấy logarit nếu giá trị quá lớn.** So sánh \(\ln f(n)\) và \(\ln g(n)\) thường đơn giản hơn.
5. **Dùng giới hạn hoặc cận.** Nếu tỷ số tiến về 0, kết luận \(f=o(g)\); nếu tiến về một hằng số dương hữu hạn, hai hàm cùng lớp \(\Theta\).
6. **Diễn giải trong bài toán.** Xác định số phép toán, số ứng viên, bộ nhớ hoặc kích thước đầu ra nào đang có tốc độ tăng đó.
7. **Kiểm tra quy mô hữu hạn.** Dùng phép đo hoặc ước lượng cụ thể khi cần chọn thuật toán cho dữ liệu thực tế.

## 13. Tự kiểm tra cách hiểu

**Tình huống 1.** \(n^{\log_2 n}\) có tăng nhanh hơn \(n^5\) không? Có, vì \(\log_2 n\) cuối cùng lớn hơn 5, nên \(n^{\log_2 n}\) lớn hơn \(n^5\) từ một ngưỡng đủ lớn.

**Tình huống 2.** \(n^{\log_2 n}\) và \(2^n\), hàm nào tăng nhanh hơn? \(2^n\), vì:

\[
\ln\left(\frac{n^{\log_2 n}}{2^n}\right)
=\frac{(\ln n)^2}{\ln2}-n\ln2\to-\infty.
\]

**Tình huống 3.** Vì sao \(n!\) tăng nhanh hơn \(2^n\)? Theo Stirling, \(n!\sim\sqrt{2\pi n}(n/e)^n\), nên tỷ số \(2^n/n!\) tiến về 0.

**Tình huống 4.** Một bài toán có \(n!\) hoán vị. Nếu mỗi hoán vị cần \(O(n)\) thời gian để kiểm tra, tổng thời gian có thể là bao nhiêu? Có thể là \(O(n\cdot n!)\), nếu phải kiểm tra tất cả hoán vị và chi phí mỗi lần kiểm tra bị chặn tuyến tính.

**Tình huống 5.** Nếu chỉ cần số lượng tập con, có bắt buộc phải sinh tất cả \(2^n\) tập con không? Không. Có thể tính trực tiếp số lượng là \(2^n\). Bài toán đếm và bài toán liệt kê có yêu cầu đầu ra khác nhau.

**Tình huống 6.** Có thể bỏ qua cơ số của logarit trong \(n^{\log n}\) không? Không nếu cần phân loại chính xác theo \(\Theta\). Cần nêu cơ số cố định; đổi cơ số làm thay đổi hệ số trong số mũ.

## Kết luận

Với cơ số logarit cố định \(b>1\), thứ tự tăng trưởng của ba hàm là:

\[
n^{\log_b n}=o(2^n),\qquad 2^n=o(n!).
\]

Hàm \(n^{\log_b n}\) tăng nhanh hơn mọi đa thức cố định nhưng chậm hơn hàm mũ \(2^n\). Hàm mũ \(2^n\) tăng nhanh hơn các đa thức và chậm hơn giai thừa \(n!\). Giai thừa xuất hiện tự nhiên khi liệt kê mọi thứ tự của \(n\) đối tượng. Khi phân tích thuật toán, hãy dùng thứ tự tiệm cận để hiểu khả năng mở rộng, đồng thời tính cả chi phí xử lý từng ứng viên, bộ nhớ và lượng dữ liệu đầu ra.
