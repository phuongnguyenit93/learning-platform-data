# Tự thông tin và độ bất ngờ của một kết quả

## 1. Một kết quả mang lại bao nhiêu thông tin?

Giả sử một hệ thống giám sát ghi nhận trạng thái của máy chủ. Trạng thái “hoạt động bình thường” xuất hiện gần như mọi lúc, còn trạng thái “mất kết nối” rất hiếm. Khi nhận được thông báo mất kết nối, ta thường thấy nó đáng chú ý hơn một thông báo bình thường. Lý thuyết thông tin mô tả trực giác này bằng cách gán lượng thông tin lớn hơn cho kết quả có xác suất nhỏ hơn.

Đại lượng đo lượng thông tin gắn với một kết quả cụ thể được gọi là **tự thông tin** (*self-information*) hoặc **độ bất ngờ** (*surprisal*). Nó phụ thuộc vào xác suất của kết quả theo một mô hình xác suất đã xác định.

Một kết quả chắc chắn xảy ra không cung cấp thông tin mới theo thước đo này. Một kết quả hiếm có lượng tự thông tin lớn. Công thức logarithm biến quan hệ nghịch đảo giữa xác suất và độ bất ngờ thành phép tính cộng thuận tiện.

## 2. Định nghĩa tự thông tin

Cho một biến cố \(A\) có xác suất \(P(A)=p\), với \(0<p\le1\). Tự thông tin của biến cố \(A\), theo cơ số logarithm \(b>1\), được định nghĩa:

\[
\boxed{I(A)=-\log_b P(A).}
\]

Nếu xét một kết quả cụ thể \(x\) của biến ngẫu nhiên rời rạc \(X\), ta viết:

\[
\boxed{I(x)=-\log_b P(X=x).}
\]

Vì xác suất nằm trong khoảng \((0,1]\), nên \(I(A)\ge0\). Khi xác suất giảm, tự thông tin tăng.

### 2.1. Chọn cơ số logarithm và đơn vị

Đơn vị của tự thông tin phụ thuộc vào cơ số \(b\):

| Cơ số \(b\) | Đơn vị | Công thức |
|---:|---|---|
| 2 | bit | \(I(A)=-\log_2P(A)\) |
| \(e\) | nat | \(I(A)=-\ln P(A)\) |
| 10 | hartley (dit) | \(I(A)=-\log_{10}P(A)\) |

Trong khoa học máy tính và mã hóa dữ liệu, bit là đơn vị thường dùng nhất. Khi không nói rõ cơ số, các ví dụ trong bài này mặc định dùng logarithm cơ số 2.

Các đơn vị chỉ khác nhau theo hệ số đổi cơ số:

\[
I_{\mathrm{nat}}(A)=I_{\mathrm{bit}}(A)\ln 2.
\]

Đổi cơ số không thay đổi thứ tự mức độ bất ngờ giữa các kết quả; nó chỉ thay đổi thang đo.

### 2.2. Các trường hợp biên

- Nếu \(P(A)=1\), thì \(I(A)=-\log_b1=0\). Biến cố chắc chắn không tạo ra độ bất ngờ.
- Nếu \(0<P(A)<1\), tự thông tin dương.
- Nếu \(P(A)=0\), công thức có giới hạn \(I(A)\to+\infty\) khi xác suất tiến về 0. Một biến cố xác suất 0 không thể xảy ra trong mô hình rời rạc; vì vậy không có kết quả quan sát được để gán một giá trị hữu hạn theo công thức này.

Không được đưa xác suất âm hoặc lớn hơn 1 vào công thức. Nếu một mô hình gán các xác suất như vậy, bản thân mô hình đã không hợp lệ.

## 3. Tính chất của tự thông tin

### 3.1. Xác suất càng nhỏ, tự thông tin càng lớn

Hàm \(-\log_b p\) giảm theo \(p\) trên khoảng \(0<p\le1\). Do đó:

\[
P(A)<P(B)\quad\Longrightarrow\quad I(A)>I(B).
\]

Ví dụ, một cảnh báo có xác suất 1/1000 mang nhiều tự thông tin hơn một cảnh báo có xác suất 1/10. Điều này chỉ nói về mức hiếm theo mô hình xác suất; nó không tự nói cảnh báo nào quan trọng hơn về hậu quả thực tế.

### 3.2. Tự thông tin của các biến cố độc lập có tính cộng

Nếu \(A\) và \(B\) độc lập, thì

\[
P(A\cap B)=P(A)P(B).
\]

Tự thông tin của việc cả hai cùng xảy ra là

\[
\begin{aligned}
I(A\cap B)
&=-\log_b P(A\cap B)\\
&=-\log_b(P(A)P(B))\\
&=-\log_bP(A)-\log_bP(B)\\
&=I(A)+I(B).
\end{aligned}
\]

Vì vậy:

\[
\boxed{I(A\cap B)=I(A)+I(B)\quad\text{khi }A,B\text{ độc lập}.}
\]

Nếu hai biến cố phụ thuộc, không được tự động cộng hai tự thông tin riêng. Khi đó phải dùng xác suất có điều kiện:

\[
P(A\cap B)=P(A)P(B\mid A),
\]

nên

\[
\boxed{I(A\cap B)=I(A)+I(B\mid A),}
\]

trong đó \(I(B\mid A)=-\log_bP(B\mid A)\) là tự thông tin có điều kiện của \(B\) khi đã biết \(A\) xảy ra.

### 3.3. Một kết quả trong không gian đều

Nếu một phép thử có \(N\) kết quả đồng khả năng, mỗi kết quả có xác suất \(1/N\). Tự thông tin của một kết quả là

\[
I(x)=-\log_2\frac1N=\log_2N\text{ bit}.
\]

Ví dụ, một lần tung đồng xu cân đối có hai kết quả đồng khả năng nên mỗi kết quả mang 1 bit tự thông tin. Một lần tung xúc xắc cân đối có sáu kết quả nên mỗi kết quả mang \(\log_2 6\approx2,585\) bit.

## 4. Ví dụ tính tự thông tin

### 4.1. Tung đồng xu cân đối

Với đồng xu cân đối:

\[
P(\text{ngửa})=P(\text{sấp})=\frac12.
\]

Tự thông tin của mỗi kết quả là

\[
I(\text{ngửa})=-\log_2\frac12=1\text{ bit}.
\]

Hai kết quả có cùng xác suất nên có cùng tự thông tin.

### 4.2. Tung xúc xắc cân đối

Với xúc xắc sáu mặt cân đối, mỗi mặt có xác suất \(1/6\). Tự thông tin khi xuất hiện mặt 4 là

\[
I(4)=-\log_2\frac16=\log_2 6\approx2,585\text{ bit}.
\]

Nếu xét biến cố “ra số chẵn”, xác suất là \(3/6=1/2\), nên

\[
I(\text{chẵn})=-\log_2\frac12=1\text{ bit}.
\]

Chú ý rằng kết quả cụ thể “ra mặt 4” và biến cố “ra số chẵn” không phải cùng một đối tượng: mặt 4 là một kết quả, còn số chẵn là một biến cố gồm ba kết quả.

### 4.3. Một cảnh báo hiếm

Giả sử trong mô hình vận hành, xác suất một máy chủ mất kết nối trong một khoảng thời gian đã định là \(0,001\). Tự thông tin của biến cố này theo bit là

\[
\begin{aligned}
I(\text{mất kết nối})
&=-\log_2(0,001)\\
&\approx9,966\text{ bit}.
\end{aligned}
\]

Nếu biến cố “máy chủ hoạt động bình thường” có xác suất \(0,999\), tự thông tin của nó là

\[
I(\text{bình thường})=-\log_2(0,999)\approx0,00144\text{ bit}.
\]

Thông báo mất kết nối có độ bất ngờ cao hơn rất nhiều theo mô hình này. Tuy nhiên, tự thông tin không đo mức độ nghiêm trọng của sự cố; mức độ nghiêm trọng còn phụ thuộc tác động, thời gian gián đoạn và yêu cầu dịch vụ.

## 5. Tự thông tin có điều kiện

Khi đã biết một thông tin trước đó, xác suất của kết quả tiếp theo có thể thay đổi. Với hai biến cố \(A,B\), nếu \(P(A)>0\), xác suất có điều kiện là

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)}.
\]

Tự thông tin có điều kiện được định nghĩa:

\[
\boxed{I(B\mid A)=-\log_bP(B\mid A).}
\]

Tự thông tin có điều kiện đo lượng bất ngờ còn lại về \(B\) sau khi đã biết \(A\). Nếu \(A\) làm \(B\) trở nên chắc chắn, \(P(B\mid A)=1\) và \(I(B\mid A)=0\). Nếu \(A\) khiến \(B\) ít có khả năng hơn, tự thông tin có điều kiện tăng.

### Ví dụ: hai lần tung đồng xu

Tung một đồng xu cân đối hai lần. Gọi:

- \(A\): lần thứ nhất ra ngửa.
- \(B\): lần thứ hai ra ngửa.

Hai lần tung độc lập, nên

\[
P(B\mid A)=P(B)=\frac12.
\]

Do đó:

\[
I(B\mid A)=-\log_2\frac12=1\text{ bit}.
\]

Biết kết quả lần tung thứ nhất không làm thay đổi độ bất ngờ của lần tung thứ hai.

Nếu thay phép thử bằng rút hai lá bài liên tiếp không hoàn lại, kết quả lần đầu có thể làm thay đổi xác suất của lần sau. Khi đó tự thông tin có điều kiện cần được tính từ xác suất sau khi cập nhật thông tin.

## 6. Tự thông tin của một chuỗi kết quả

Giả sử ta quan sát một chuỗi kết quả \(x_1,x_2,\ldots,x_n\). Xác suất chung có thể phân tích theo quy tắc dây chuyền:

\[
P(x_1,\ldots,x_n)
=P(x_1)\prod_{i=2}^{n}P(x_i\mid x_1,\ldots,x_{i-1}).
\]

Lấy logarithm âm hai vế:

\[
\boxed{
I(x_1,\ldots,x_n)
=I(x_1)+\sum_{i=2}^{n}I(x_i\mid x_1,\ldots,x_{i-1}).
}
\]

Đây là dạng cộng tổng quát cho chuỗi kết quả, không yêu cầu các kết quả độc lập. Mỗi thành phần đóng góp lượng thông tin mới sau khi đã biết lịch sử trước đó.

Nếu \(X_1,\ldots,X_n\) độc lập, các xác suất có điều kiện bằng xác suất riêng tương ứng. Khi đó:

\[
I(x_1,\ldots,x_n)=\sum_{i=1}^{n}I(x_i).
\]

### Ví dụ: chuỗi bit độc lập

Giả sử mỗi bit được sinh độc lập, với xác suất xuất hiện 1 là \(1/4\) và xác suất xuất hiện 0 là \(3/4\). Xác suất chuỗi 101 là

\[
P(101)=\frac14\cdot\frac34\cdot\frac14
=\frac3{64}.
\]

Tự thông tin của chuỗi:

\[
\begin{aligned}
I(101)
&=-\log_2\frac3{64}\\
&=\log_2\frac{64}{3}\\
&\approx4,415\text{ bit}.
\end{aligned}
\]

Ta cũng có thể cộng tự thông tin từng bit:

\[
I(1)+I(0)+I(1)
=2+\log_2\frac43+2
\approx4,415\text{ bit}.
\]

Hai cách tính cho cùng kết quả vì các bit độc lập.

## 7. Liên hệ với mã hóa thông tin

Tự thông tin có một diễn giải quan trọng trong mã hóa: kết quả hiếm cần một mô tả dài hơn nếu ta muốn mã hóa hiệu quả nhiều kết quả có xác suất khác nhau.

Với một kết quả \(x\) có xác suất \(p(x)\), độ dài mã lý tưởng theo thước đo thông tin là

\[
\ell(x)\approx-\log_2p(x).
\]

Nếu xác suất là nghịch đảo của lũy thừa 2, chẳng hạn \(p(x)=2^{-k}\), thì tự thông tin bằng đúng \(k\) bit. Một mã nhị phân dài \(k\) bit có thể đại diện cho một trong \(2^k\) chuỗi khác nhau.

Trong thực tế, độ dài mã phải là số nguyên bit và các từ mã thường phải thỏa mãn điều kiện giải mã duy nhất, chẳng hạn tính tiền tố. Vì vậy độ dài mã của một kết quả riêng lẻ không nhất thiết bằng chính xác tự thông tin của nó. Các thuật toán mã hóa như Huffman và mã số học tìm cách đạt độ dài trung bình gần với giới hạn do entropy xác định.

Tự thông tin là lượng thông tin của một kết quả đã xảy ra; entropy là giá trị trung bình của tự thông tin trước khi biết kết quả. Hai khái niệm liên hệ chặt chẽ nhưng không đồng nhất.

## 8. Phân biệt tự thông tin và entropy

Cho biến ngẫu nhiên rời rạc \(X\) có các kết quả \(x\) với xác suất \(p(x)\). Tự thông tin của một kết quả là

\[
I(x)=-\log_2p(x).
\]

Entropy của biến \(X\) là kỳ vọng của tự thông tin:

\[
\boxed{
H(X)=E[I(X)]
=-\sum_xp(x)\log_2p(x).
}
\]

Vì vậy:

- \(I(x)\) phụ thuộc vào kết quả cụ thể đã xuất hiện.
- \(H(X)\) mô tả lượng tự thông tin trung bình trước khi quan sát kết quả.

### Ví dụ: đồng xu cân đối và đồng xu lệch

Với đồng xu cân đối, hai kết quả có xác suất \(1/2\), nên mỗi kết quả mang 1 bit và entropy bằng 1 bit.

Với đồng xu có xác suất ngửa \(0,9\), sấp \(0,1\):

\[
I(\text{ngửa})=-\log_2(0,9)\approx0,152,
\]

\[
I(\text{sấp})=-\log_2(0,1)\approx3,322.
\]

Kết quả sấp hiếm hơn nên mang nhiều tự thông tin hơn. Nhưng entropy là trung bình có trọng số:

\[
\begin{aligned}
H(X)
&=0,9(-\log_2 0,9)+0,1(-\log_2 0,1)\\
&\approx0,469\text{ bit}.
\end{aligned}
\]

Entropy nhỏ hơn 1 bit vì kết quả ngửa rất thường gặp, nên trung bình ta ít bất ngờ hơn so với đồng xu cân đối.

## 9. Tự thông tin trong phát hiện bất thường

Một ứng dụng thực tế là phát hiện các sự kiện hiếm trong log, lưu lượng mạng hoặc hành vi người dùng. Nếu mô hình xác suất gán xác suất rất thấp cho một mẫu quan sát, mẫu đó có tự thông tin cao và có thể được đưa vào danh sách cần kiểm tra.

Ví dụ, một hệ thống đăng nhập có mô hình xác suất cho vị trí, thời điểm và thiết bị. Một lần đăng nhập từ thiết bị chưa từng thấy có thể có xác suất thấp theo mô hình, do đó có tự thông tin cao. Hệ thống có thể dùng điểm này làm một tín hiệu cảnh báo.

Tuy nhiên, cần thận trọng:

1. Sự kiện hiếm không nhất thiết là sự kiện nguy hiểm. Một người dùng có thể đi công tác hoặc đổi thiết bị hợp lệ.
2. Mô hình xác suất sai hoặc dữ liệu huấn luyện không đại diện có thể khiến sự kiện bình thường bị gán xác suất quá thấp.
3. Tự thông tin chỉ đánh giá độ hiếm theo mô hình, không xác định nguyên nhân hoặc ý định.
4. Trong dữ liệu có phụ thuộc, phải dùng xác suất có điều kiện hoặc mô hình chuỗi thích hợp thay vì nhân các xác suất riêng như thể mọi sự kiện độc lập.

Một hệ thống thực tế thường kết hợp tự thông tin với ngưỡng rủi ro, quy tắc nghiệp vụ và bước xác minh bổ sung.

## 10. Những nhầm lẫn thường gặp

1. **Cho rằng xác suất nhỏ tạo ra tự thông tin nhỏ.** Công thức có dấu âm trước logarithm; xác suất càng nhỏ thì tự thông tin càng lớn.
2. **Nhầm tự thông tin với xác suất.** Xác suất nằm trong \([0,1]\), còn tự thông tin không âm và có thể lớn tùy ý khi xác suất tiến về 0.
3. **Bỏ qua cơ số logarithm.** Giá trị theo bit, nat và hartley khác nhau; cần ghi rõ đơn vị khi báo cáo.
4. **Cộng tự thông tin của các biến cố phụ thuộc.** Tính cộng trực tiếp chỉ áp dụng khi độc lập; trường hợp tổng quát cần dùng tự thông tin có điều kiện.
5. **Nhầm tự thông tin với entropy.** Tự thông tin là giá trị của một kết quả cụ thể; entropy là trung bình theo phân phối.
6. **Xem điểm bất ngờ cao là bằng chứng của lỗi.** Một sự kiện hiếm có thể hoàn toàn hợp lệ; cần kiểm tra mô hình và bối cảnh.
7. **Dùng mật độ tại một điểm như xác suất.** Với biến liên tục, xác suất của một điểm đơn lẻ thường bằng 0. Cần tính xác suất của một khoảng hoặc miền trước khi lấy logarithm.

## 11. Quy trình tính tự thông tin

Khi giải bài toán, hãy làm theo trình tự:

1. Xác định rõ đối tượng đang xét là một kết quả cụ thể hay một biến cố gồm nhiều kết quả.
2. Xác định xác suất của đối tượng theo mô hình và kiểm tra \(0<p\le1\).
3. Chọn cơ số logarithm phù hợp với đơn vị cần dùng; trong bài toán số hóa thường chọn cơ số 2.
4. Tính \(I=-\log_b p\), giữ đủ chữ số trong bước trung gian và làm tròn ở kết quả cuối.
5. Nếu xét nhiều biến cố, kiểm tra tính độc lập trước khi cộng tự thông tin; nếu phụ thuộc, dùng xác suất có điều kiện.
6. Nếu xét chuỗi, phân tích xác suất chung bằng quy tắc dây chuyền.
7. Diễn giải giá trị theo độ hiếm trong mô hình, không suy diễn trực tiếp thành mức nghiêm trọng hoặc quan hệ nhân quả.

## 12. Bài tập tự kiểm tra

**Bài 1.** Một kết quả có xác suất \(1/8\). Tự thông tin của kết quả là bao nhiêu bit?

\[
I=-\log_2\frac18=3\text{ bit}.
\]

**Bài 2.** Một biến cố có xác suất \(0,25\), biến cố khác có xác suất \(0,5\). Nếu chúng độc lập, tự thông tin của việc cả hai cùng xảy ra là bao nhiêu?

Do độc lập, xác suất giao là \(0,25\cdot0,5=0,125=1/8\). Vì vậy:

\[
I(A\cap B)=-\log_2\frac18=3\text{ bit}.
\]

Kết quả cũng bằng \(-\log_2 0,25-\log_2 0,5=2+1=3\) bit.

**Bài 3.** Một sự kiện có xác suất \(0,01\). Tính tự thông tin theo bit, làm tròn ba chữ số thập phân.

\[
I=-\log_2(0,01)\approx6,644\text{ bit}.
\]

**Bài 4.** Nếu \(P(B\mid A)=1\), tự thông tin có điều kiện của \(B\) khi biết \(A\) là bao nhiêu?

\[
I(B\mid A)=-\log_2(1)=0\text{ bit}.
\]

Khi đã biết \(A\), biến cố \(B\) là chắc chắn nên không còn bất ngờ.

**Bài 5.** Một biến cố \(A\) và \(B\) độc lập, với \(P(A)=1/4\), \(P(B)=1/8\). Tự thông tin của kết quả cả hai cùng xảy ra là bao nhiêu bit?

\[
P(A\cap B)=\frac14\cdot\frac18=\frac1{32},
\qquad I(A\cap B)=\log_2 32=5\text{ bit}.
\]

**Bài 6.** Vì sao một sự kiện có tự thông tin cao chưa chắc là sự cố bảo mật?

Tự thông tin chỉ phản ánh xác suất thấp theo mô hình. Sự kiện có thể hiếm nhưng hợp lệ, hoặc mô hình có thể chưa học đủ các hành vi bình thường. Muốn kết luận về bảo mật cần thêm ngữ cảnh, tín hiệu khác và bước xác minh.

Các bài tập lần lượt kiểm tra công thức cơ bản, tính cộng khi độc lập, đơn vị bit, tự thông tin có điều kiện và cách diễn giải điểm bất ngờ trong ứng dụng.
