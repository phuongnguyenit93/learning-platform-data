# Thêm số hạng hiệu chỉnh để tránh phép thế không khép kín

Phương pháp thế (substitution method) giải hệ thức truy hồi bằng cách dự đoán một cận, rồi chứng minh dự đoán đó bằng quy nạp. Khó khăn thường gặp là giả thuyết ban đầu có thể đúng về mặt tiệm cận nhưng quá yếu để bước quy nạp khép kín. Khi thay giả thuyết vào truy hồi, ta có thể thu được đúng biểu thức đang muốn chứng minh cộng thêm một phần dư dương. Điều đó không nhất thiết có nghĩa cận dự đoán sai; có thể ta cần phát biểu giả thuyết chặt hơn để giữ lại một khoảng dư đủ dùng.

Một kỹ thuật hữu ích là thêm **số hạng hiệu chỉnh** vào giả thuyết quy nạp. Số hạng này thường có bậc thấp hơn số hạng chính, chẳng hạn trừ đi một hằng số hoặc một hàm tăng chậm hơn. Nó tạo ra phần dư trong bất đẳng thức để hấp thụ chi phí phát sinh khi khai triển truy hồi. Tuy nhiên, hiệu chỉnh chỉ giúp khi phần dư cần hấp thụ có bậc phù hợp. Nếu dự đoán sai bậc tăng trưởng, thêm một hằng số nhỏ sẽ không sửa được vấn đề.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, hệ thức truy hồi được dùng để phân tích thời gian và bộ nhớ của thuật toán đệ quy, chia để trị và các quá trình có cấu trúc lặp. Bài này trình bày cách nhận ra phép thế không khép kín, xây dựng giả thuyết có hiệu chỉnh, chọn hằng số và ngưỡng, đồng thời phân biệt việc tăng cường giả thuyết với việc thay đổi dự đoán độ phức tạp.

Sau bài học, người học có thể:

- Dùng phương pháp thế để chứng minh cận của một hệ thức truy hồi.
- Nhận biết khi bước quy nạp không khép kín vì còn phần dư dương.
- Bổ sung số hạng hiệu chỉnh bậc thấp vào giả thuyết quy nạp.
- Chọn hằng số và chứng minh đủ các trường hợp cơ sở.
- Phân biệt giả thuyết chưa đủ mạnh với dự đoán sai bậc tăng trưởng.
- Kiểm tra điều kiện trên kích thước đầu vào và phép làm tròn trong truy hồi.

## 1. Phương pháp thế và yêu cầu khép kín

Xét một truy hồi có dạng:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó \(a\) là số bài toán con, \(b>1\) là hệ số giảm kích thước, \(f(n)\) là chi phí ngoài các lời gọi đệ quy. Để chứng minh một cận trên, ta dự đoán một hàm \(G(n)\) sao cho:

\[
T(n)\le G(n).
\]

Sau đó dùng quy nạp. Giả sử cận đúng cho bài toán con, thay giả thuyết vào truy hồi:

\[
T(n)\le aG(n/b)+f(n).
\]

Bước quy nạp khép kín nếu ta chứng minh được:

\[
aG(n/b)+f(n)\le G(n)
\]

trên miền kích thước đang xét. Khi đó \(T(n)\le G(n)\) được suy ra từ giả thuyết.

Nếu phép thay thế chỉ cho:

\[
T(n)\le G(n)+r(n)
\]

với \(r(n)>0\), ta chưa chứng minh được \(T(n)\le G(n)\). Phần dư dương cho thấy bất đẳng thức hiện tại không đủ để đóng bước quy nạp. Cần kiểm tra xem phần dư đến từ đâu và có thể được hấp thụ bằng một số hạng hiệu chỉnh hay không.

Một điều quan trọng: phép thế thất bại không chứng minh cận \(G(n)\) sai. Nó chỉ cho biết dạng giả thuyết đang dùng chưa cung cấp đủ thông tin để hoàn tất chứng minh. Ta có thể tăng cường giả thuyết, thay đổi hằng số, thêm trường hợp cơ sở hoặc chọn một cận khác.

## 2. Ví dụ: cận tuyến tính đúng nhưng phép thế không khép kín

Xét truy hồi, với \(n\) là lũy thừa của 2:

\[
T(n)=2T(n/2)+1,\qquad T(1)=1.
\]

Ta dự đoán \(T(n)=O(n)\), nên thử chứng minh:

\[
T(n)\le cn
\]

với một hằng số \(c>0\).

**Trường hợp cơ sở.** Với \(n=1\), cần \(T(1)=1\le c\), do đó chọn \(c\ge1\).

**Bước quy nạp thử.** Giả sử:

\[
T(n/2)\le c(n/2).
\]

Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\le2c(n/2)+1\\
&=cn+1.
\end{aligned}
\]

Ta cần \(cn+1\le cn\), điều này không đúng. Phép thế không khép kín.

Không nên kết luận ngay rằng \(O(n)\) sai. Thực tế, truy hồi có nghiệm chính xác \(T(n)=2n-1\) trên các lũy thừa của 2. Vấn đề là giả thuyết \(T(n)\le cn\) không giữ lại phần dư để hấp thụ chi phí hằng số \(+1\) ở mỗi nút.

## 3. Thêm số hạng hiệu chỉnh âm hằng số

Ta tăng cường giả thuyết thành:

\[
T(n)\le cn-d,
\]

trong đó \(d>0\) là hằng số hiệu chỉnh. Số hạng \(-d\) có bậc thấp hơn \(cn\), nên cận vẫn là tuyến tính, nhưng nó tạo ra khoảng dư trong bước quy nạp.

**Trường hợp cơ sở.** Với \(n=1\), cần:

\[
1=T(1)\le c-d.
\]

**Bước quy nạp.** Giả sử:

\[
T(n/2)\le c(n/2)-d.
\]

Khi đó:

\[
\begin{aligned}
T(n)
&=2T(n/2)+1\\
&\le2\left(c\frac n2-d\right)+1\\
&=cn-2d+1.
\end{aligned}
\]

Để suy ra \(T(n)\le cn-d\), chỉ cần:

\[
cn-2d+1\le cn-d,
\]

hay:

\[
d\ge1.
\]

Chọn \(d=1\) và \(c=2\). Trường hợp cơ sở đúng vì \(1\le2-1\). Bước quy nạp cũng đúng vì \(d=1\). Do đó:

\[
T(n)\le2n-1.
\]

Thực tế, đẳng thức \(T(n)=2n-1\) đúng với truy hồi này: cơ sở \(T(1)=1\), và nếu \(T(n/2)=n-1\) thì:

\[
T(n)=2(n-1)+1=2n-1.
\]

Vì vậy \(T(n)\in\Theta(n)\). Số hạng hiệu chỉnh không thay đổi bậc tăng trưởng; nó làm cho giả thuyết quy nạp đủ chặt để bước thế khép kín.

## 4. Phần dư và cách chọn số hạng hiệu chỉnh

Có thể hệ thống hóa cách chọn hiệu chỉnh. Giả sử ta dự đoán cận trên \(G(n)\) cho truy hồi:

\[
T(n)=aT(n/b)+f(n).
\]

Định nghĩa phần dư của phép thế:

\[
\Delta(n)=aG(n/b)+f(n)-G(n).
\]

- Nếu \(\Delta(n)\le0\), cận \(G(n)\) tự khép kín.
- Nếu \(\Delta(n)>0\), giả thuyết \(G(n)\) hiện tại chưa đủ để chứng minh.
- Nếu phần dư dương có bậc thấp hơn số hạng chính, có thể bổ sung một hiệu chỉnh.
- Nếu phần dư có cùng bậc hoặc lớn hơn số hạng chính, có thể phải chọn lại dạng \(G(n)\).

Với cận được tăng cường:

\[
U(n)=G(n)-H(n),
\]

ta muốn chứng minh \(T(n)\le U(n)\). Thay giả thuyết \(T(n/b)\le G(n/b)-H(n/b)\) vào truy hồi:

\[
\begin{aligned}
T(n)
&\le a\left(G(n/b)-H(n/b)\right)+f(n)\\
&=G(n)+\Delta(n)-aH(n/b).
\end{aligned}
\]

Để biểu thức này không vượt quá \(G(n)-H(n)\), điều kiện cần kiểm tra là:

\[
\boxed{\Delta(n)\le aH(n/b)-H(n)}.
\]

Đây là tiêu chí chọn hiệu chỉnh. Ta tìm một hàm \(H(n)\) sao cho phần chênh lệch \(aH(n/b)-H(n)\) đủ lớn để hấp thụ phần dư \(\Delta(n)\), đồng thời cận mới vẫn có bậc tăng trưởng mong muốn.

### Hiệu chỉnh là hằng số

Nếu \(H(n)=d\), thì:

\[
aH(n/b)-H(n)=(a-1)d.
\]

Với truy hồi có \(a>1\), phần hiệu chỉnh tạo ra một lượng dư hằng số \((a-1)d\). Nó phù hợp khi phần dư cần hấp thụ bị chặn bởi một hằng số. Trong ví dụ trước, \(a=2\), \(\Delta(n)=1\), nên chọn \(d\ge1\).

Nếu \(a=1\), hiệu chỉnh hằng số cho phần chênh lệch bằng 0. Nó không hấp thụ được một phần dư dương. Khi đó cần chọn dạng hiệu chỉnh khác hoặc xem lại dự đoán.

### Hiệu chỉnh là một lũy thừa

Thử \(H(n)=dn^\alpha\), với \(d>0\). Khi đó:

\[
\begin{aligned}
aH(n/b)-H(n)
&=ad(n/b)^\alpha-dn^\alpha\\
&=dn^\alpha\left(\frac{a}{b^\alpha}-1\right).
\end{aligned}
\]

Nếu \(a>b^\alpha\), biểu thức trong ngoặc dương, nên hiệu chỉnh tạo được phần dư dương để hấp thụ sai lệch. Nếu \(a=b^\alpha\), phần chênh lệch bằng 0; nếu \(a<b^\alpha\), phần chênh lệch âm và không giúp đóng cận trên theo cách này.

Công thức này chỉ là hướng dẫn chọn dạng thử. Sau khi chọn \(\alpha\) và \(d\), vẫn phải kiểm tra bất đẳng thức cho mọi \(n\) trong miền quy nạp và chứng minh các trường hợp cơ sở.

## 5. Chọn hằng số và ngưỡng quy nạp

Một chứng minh bằng phép thế thường có ít nhất hai lựa chọn cần phối hợp:

- Hằng số trong số hạng chính, chẳng hạn \(c\).
- Hằng số và dạng của số hạng hiệu chỉnh, chẳng hạn \(d\) trong \(cn-d\).

Không nên chọn từng hằng số riêng rẽ mà không kiểm tra tất cả điều kiện. Ví dụ \(T(n)\le cn-d\) có thể yêu cầu đồng thời:

\[
d\ge1
\]

để đóng bước quy nạp và:

\[
c-d\ge T(1)
\]

để thỏa trường hợp cơ sở. Chọn \(d=1\), \(c=2\) thỏa cả hai.

Đôi khi bất đẳng thức chỉ đúng khi \(n\ge n_0\), vì một số số hạng phụ bị chặn bởi một hàm lớn hơn kể từ ngưỡng đó. Khi ấy ta có thể:

1. Chọn \(n_0\) đủ lớn để bất đẳng thức quy nạp đúng với mọi \(n\ge n_0\).
2. Chứng minh riêng các trường hợp cơ sở từ kích thước nhỏ đến \(n_0\).
3. Bắt đầu bước quy nạp tại ngưỡng đã chọn.

Không được bỏ qua các giá trị nhỏ hơn \(n_0\) nếu chúng thuộc miền cần chứng minh. Với truy hồi chia đôi, thường thuận tiện giả sử \(n\) là lũy thừa của 2 trong phần tính toán trước; nếu muốn kết luận cho mọi số nguyên dương, cần giải thích phép làm tròn hoặc dùng một cận bao phủ các kích thước ở giữa.

## 6. Phân biệt thiếu hiệu chỉnh và sai bậc tăng trưởng

Số hạng hiệu chỉnh giải quyết một vấn đề cụ thể: giả thuyết có bậc đúng nhưng thiếu khoảng dư để hấp thụ phần còn lại. Nó không thể sửa một dự đoán có bậc tăng trưởng quá nhỏ.

Xét:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1.
\]

Nếu thử cận tuyến tính \(T(n)\le cn\), phép thế cho:

\[
\begin{aligned}
T(n)
&\le2c(n/2)+n\\
&=cn+n.
\end{aligned}
\]

Phần dư là \(n\), cùng bậc với số hạng chính \(cn\). Thêm một hiệu chỉnh hằng số \(-d\) chỉ tạo ra một lượng dư hằng số, không đủ hấp thụ phần dư tuyến tính \(n\). Cận tuyến tính là sai về bậc; nghiệm thực tế tăng theo \(\Theta(n\log n)\).

Ta đổi dự đoán thành:

\[
T(n)\le cn\log_2 n
\]

với \(n\) là lũy thừa của 2. Ở cơ sở \(n=2\), ta có \(T(2)=2T(1)+2=4\), nên chọn \(c\ge2\). Với \(n\ge4\), giả sử:

\[
T(n/2)\le c\frac n2\log_2(n/2).
\]

Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\le cn\log_2(n/2)+n\\
&=cn\log_2 n-cn+n\\
&=cn\log_2 n-(c-1)n\\
&\le cn\log_2 n
\end{aligned}
\]

khi \(c\ge1\). Với \(c\ge2\), cả cơ sở và bước quy nạp đều đúng, nên \(T(n)=O(n\log n)\). Để có cận dưới, nhận thấy ở mỗi mức của cây đệ quy, tổng chi phí ngoài lời gọi con là \(n\); có \(\log_2 n\) mức như vậy trước khi đến lá. Do đó \(T(n)\ge n\log_2 n\), suy ra \(T(n)\in\Omega(n\log n)\). Kết hợp hai phía:

\[
T(n)\in\Theta(n\log n).
\]

Ví dụ này minh họa một quy tắc quan trọng: phần dư hằng số có thể được hấp thụ bằng hiệu chỉnh hằng số; phần dư tuyến tính thường đòi hỏi một số hạng chính lớn hơn, chẳng hạn \(n\log n\), chứ không thể giải quyết chỉ bằng cách trừ một hằng số.

## 7. Hiệu chỉnh để xử lý trường hợp cơ sở

Có khi phép thế khép kín với \(n\) đủ lớn, nhưng giả thuyết lại không đúng tại trường hợp cơ sở. Khi đó, có thể thêm một số hạng phụ để bao phủ các giá trị nhỏ.

Ví dụ, cận \(cn\log n\) bằng 0 tại \(n=1\), trong khi chi phí cơ sở có thể dương. Một dạng giả thuyết tổng quát hơn là:

\[
T(n)\le cn\log n+d
\]

hoặc:

\[
T(n)\le cn\log n+dn.
\]

Số hạng phụ có thể giúp thỏa điều kiện cơ sở. Tuy nhiên, nó chỉ hữu ích nếu sau khi thế vào truy hồi, bất đẳng thức vẫn khép kín. Không phải mọi số hạng cộng thêm đều tạo ra khoảng dư; với một số truy hồi, phần phụ có thể triệt tiêu ở hai vế và không giúp gì cho bước quy nạp.

Vì vậy, hãy kiểm tra riêng hai câu hỏi:

- Số hạng phụ có làm cho các trường hợp cơ sở đúng không?
- Số hạng phụ có tạo ra bất đẳng thức đủ mạnh ở bước quy nạp không?

Một hiệu chỉnh hợp lệ phải đáp ứng cả hai.

## 8. Quy trình tìm hiệu chỉnh

Khi phép thế không khép kín, có thể thực hiện theo quy trình sau:

1. **Ghi rõ dự đoán hiện tại.** Ví dụ \(T(n)\le cn\), và xác định đó là cận trên hay cận dưới.
2. **Thế đúng giả thuyết vào truy hồi.** Không bỏ qua chi phí tại nút hiện tại hoặc số lượng lời gọi con.
3. **Thu gọn và tìm phần dư.** Viết kết quả dưới dạng mục tiêu cộng hoặc trừ một hàm \(\Delta(n)\).
4. **Xác định bậc của phần dư.** Phần dư là hằng số, logarit, tuyến tính hay cùng bậc với số hạng chính?
5. **Chọn dạng hiệu chỉnh.** Thử hằng số, lũy thừa thấp hơn hoặc một số hạng phù hợp với cấu trúc truy hồi.
6. **Viết giả thuyết mới.** Chẳng hạn \(T(n)\le cn-d\), không chỉ nói chung chung rằng “chọn hằng số đủ lớn”.
7. **Giải điều kiện cho các hằng số.** Từ bước quy nạp và trường hợp cơ sở, lập các bất đẳng thức rồi chọn một bộ giá trị thỏa tất cả.
8. **Chọn ngưỡng quy nạp.** Nếu phép thế chỉ đúng khi \(n\ge n_0\), chứng minh riêng các trường hợp cơ sở cần thiết.
9. **Kết luận đúng phạm vi.** Nêu miền \(n\), giả định về phép chia và cận đã chứng minh.

Nếu không tìm được hiệu chỉnh có bậc thấp hơn để hấp thụ phần dư, hãy xem lại bậc tăng trưởng dự đoán. Có thể cần giải truy hồi bằng khai triển, cây đệ quy hoặc một định lý phù hợp để tìm dạng cận đúng trước khi tiếp tục phép thế.

## 9. Các lỗi thường gặp

**Cho rằng phép thế thất bại nghĩa là cận sai.** Bước quy nạp có thể thất bại vì giả thuyết quá yếu. Ví dụ \(T(n)=2T(n/2)+1\) vẫn là \(\Theta(n)\), dù giả thuyết đơn giản \(T(n)\le cn\) không khép kín khi thay trực tiếp.

**Chỉ tăng hệ số \(c\).** Trong phép thế \(cn+1\le cn\), tăng \(c\) không giải quyết phần dư \(+1\), vì cùng một \(cn\) xuất hiện ở hai vế. Cần tạo khoảng dư bằng số hạng hiệu chỉnh.

**Thêm hiệu chỉnh tùy ý.** Dạng \(H(n)\) phải tạo ra chênh lệch \(aH(n/b)-H(n)\) đủ lớn so với phần dư. Một số hạng không có tác dụng theo đại số không thể làm chứng minh khép kín.

**Dùng hiệu chỉnh nhỏ cho phần dư lớn.** Một hằng số không thể hấp thụ phần dư \(\Theta(n)\). Khi phần dư cùng bậc với số hạng chính, thường phải đổi dự đoán tăng trưởng.

**Quên trường hợp cơ sở.** Một giả thuyết có thể khép kín ở bước quy nạp nhưng sai ở \(n=1\) hoặc \(n=2\). Phải kiểm tra các giá trị đầu tiên mà truy hồi cần.

**Không nêu miền của \(n\).** Chứng minh trên lũy thừa của 2 cần được diễn giải đúng. Nếu truy hồi dùng floor hoặc ceiling, hãy xử lý phép làm tròn hoặc điều chỉnh cận để bao phủ mọi kích thước.

**Nhầm cận trên với nghiệm chính xác.** Chứng minh \(T(n)\le cn-d\) chỉ cho cận trên. Muốn kết luận \(\Theta(n)\), cần thêm cận dưới \(\Omega(n)\), trừ khi đã có một biểu thức chính xác.

## 10. Tự kiểm tra cách hiểu

**Tình huống 1.** Với \(T(n)=2T(n/2)+1\), giả thuyết \(T(n)\le cn\) cho kết quả gì khi thế vào? Nó cho \(T(n)\le cn+1\), chưa đủ để suy ra \(T(n)\le cn\). Cận có thể đúng nhưng giả thuyết chưa đủ mạnh.

**Tình huống 2.** Vì sao \(T(n)\le cn-d\) có thể khép kín cho truy hồi trên? Vì phép thế tạo ra \(cn-2d+1\), và biểu thức này không vượt quá \(cn-d\) khi \(d\ge1\).

**Tình huống 3.** Chọn \(c=2,d=1\) có thỏa cơ sở \(T(1)=1\) không? Có, vì \(1\le2-1=1\).

**Tình huống 4.** Với \(T(n)=2T(n/2)+n\), có thể sửa giả thuyết \(T(n)\le cn\) bằng cách chỉ trừ một hằng số không? Không. Phần dư là tuyến tính theo \(n\), lớn hơn một hiệu chỉnh hằng số; cần đổi dự đoán sang bậc \(n\log n\).

**Tình huống 5.** Nếu bước quy nạp đúng với mọi \(n\ge16\), có thể kết luận ngay cho mọi \(n\ge1\) không? Không. Phải kiểm tra riêng các trường hợp cơ sở trong miền từ 1 đến ngưỡng cần thiết để bắt đầu quy nạp.

**Tình huống 6.** Một cận trên đã được chứng minh bằng hiệu chỉnh có đủ để kết luận \(\Theta\) không? Chưa. Cần thêm cận dưới cùng bậc.

## Kết luận

Số hạng hiệu chỉnh giúp phép thế khép kín khi giả thuyết ban đầu có đúng bậc tăng trưởng nhưng thiếu khoảng dư để hấp thụ phần chi phí còn lại. Với truy hồi \(T(n)=2T(n/2)+1\), giả thuyết \(cn\) tạo ra phần dư \(+1\); thay bằng \(cn-d\) cho phép chọn \(d\ge1\) và hoàn tất quy nạp. Nếu phần dư có bậc lớn như \(n\), hiệu chỉnh hằng số không đủ và cần thay đổi dự đoán, chẳng hạn từ \(n\) sang \(n\log n\). Một chứng minh hoàn chỉnh phải kiểm tra đồng thời phần dư, các hằng số, trường hợp cơ sở và miền kích thước đầu vào.
