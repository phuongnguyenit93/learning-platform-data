# Sai số dữ liệu đầu vào, sai số rời rạc hóa và sai số tính toán

Một kết quả số có thể sai dù chương trình đã thực hiện đúng công thức. Dữ liệu đo có thể khác giá trị cần biết; công thức hữu hạn chỉ xấp xỉ một bài toán liên tục; các phép toán trên máy lại làm tròn. Muốn cải thiện kết quả, cần nhận ra nguồn sai số đang chi phối thay vì chỉ tăng số chữ số hoặc số bước tính.

Trong chương **Tính toán số** của nền tảng toán học cho khoa học máy tính, bài này phân biệt ba nguồn sai số bằng một mô hình toán học chung. Ta sẽ dùng ví dụ tích phân, phép trừ và sai phân để thấy vì sao cùng một thay đổi trong chương trình có thể giảm một thành phần nhưng không tác động, hoặc làm tăng, thành phần khác.

## 1. Ba câu hỏi khác nhau về một kết quả

Giả sử cần tính quãng đường từ vận tốc theo thời gian. Có ba câu hỏi:

1. Vận tốc được cung cấp có đúng với vận tốc cần mô tả không?
2. Quy tắc lấy tổng hữu hạn có xấp xỉ tích phân đủ tốt không?
3. Máy tính có đánh giá tổng và các giá trị hàm đủ chính xác không?

Ba câu hỏi tương ứng với:

| Nguồn sai số | Phát sinh ở đâu? | Ví dụ | Hướng kiểm soát |
|---|---|---|---|
| Dữ liệu đầu vào | Trước hoặc tại lúc đưa dữ liệu vào bài toán | Cảm biến có độ lệch, tham số bị làm tròn trước khi lưu | Cải thiện đo đạc, mô tả bất định, phân tích độ nhạy |
| Rời rạc hóa | Khi thay bài toán liên tục bằng bài toán hữu hạn | Tích phân thay bằng tổng hình thang | Chọn phương pháp, bước lưới và cách chia phù hợp |
| Tính toán | Khi thực hiện thuật toán bằng số học hữu hạn | Mất số hạng nhỏ khi cộng, tràn, sai số tính hàm | Đổi công thức, cách cộng, thang số hoặc độ chính xác |

Các tên này chỉ có ý nghĩa khi đã xác định ranh giới bài toán. Nếu một tệp dữ liệu đã được làm tròn trước khi chương trình nhận vào, sai lệch đó thường được xem là sai số đầu vào của chương trình. Nếu chương trình tự làm tròn ở một bước trung gian, nó thuộc sai số tính toán của thuật toán đang xét.

## 2. Một đẳng thức phân tách tổng sai số

### 2.1. Ký hiệu từng tầng

Đặt:

- \(d\): dữ liệu đúng của bài toán toán học cần giải.
- \(\widetilde d\): dữ liệu thực sự được cung cấp.
- \(F(d)\): nghiệm hoặc đầu ra chính xác của bài toán liên tục với dữ liệu \(d\).
- \(F_h(\widetilde d)\): kết quả của phương pháp rời rạc với tham số lưới \(h\), giả sử mọi phép tính đều chính xác.
- \(\widehat F_h(\widetilde d)\): kết quả máy tính thực sự trả về.

Trong ký hiệu này, \(h\) có thể là bước thời gian, bước không gian hoặc một tham số phân giải khác. Không phải bài toán nào cũng có tầng rời rạc hóa; với một tổng hữu hạn đã được cho trực tiếp, tầng đó có thể không cần xuất hiện.

### 2.2. Thêm rồi bớt các giá trị trung gian

Ta có đẳng thức:

\[
\begin{aligned}
\widehat F_h(\widetilde d)-F(d)
={}&\underbrace{F(\widetilde d)-F(d)}_{\text{sai lệch do đầu vào}}\\
&+\underbrace{F_h(\widetilde d)-F(\widetilde d)}_{\text{sai lệch do rời rạc hóa}}\\
&+\underbrace{\widehat F_h(\widetilde d)-F_h(\widetilde d)}_{\text{sai lệch do tính toán}}.
\end{aligned}
\]

Đây không phải một xấp xỉ: các số hạng trung gian triệt tiêu đúng về đại số. Điểm quan trọng là mỗi hiệu chỉ thay đổi một tầng.

Với đầu ra vô hướng, bất đẳng thức tam giác cho:

\[
E_{\text{tổng}}
\leq E_{\text{đầu vào}}
+E_{\text{rời rạc}}
+E_{\text{tính toán}},
\]

trong đó mỗi \(E\) là độ lớn của sai lệch tương ứng. Với đầu ra là véc-tơ, có thể dùng một chuẩn đã chọn thay cho trị tuyệt đối.

Các sai lệch có dấu có thể triệt tiêu một phần, nhưng không nên dựa vào sự triệt tiêu tình cờ để cam kết độ chính xác. Tổng các giới hạn tuyệt đối thường bảo thủ hơn sai số quan sát, đổi lại có thể dùng làm bảo đảm khi các giả thiết đúng.

### 2.3. Sai số mô hình là một tầng khác

Nếu \(y_{\text{thực}}\) là đại lượng ngoài thực tế và \(F(d)\) chỉ là đầu ra của mô hình, còn có:

\[
F(d)-y_{\text{thực}}.
\]

Ví dụ, mô hình đã bỏ qua lực cản hoặc thời gian chờ có thể lệch dù dữ liệu và phép tính hoàn toàn chính xác. Bài này tập trung ba tầng số học và dữ liệu ở trên; khi áp dụng thực tế, cần nhận diện thêm tầng mô hình nếu có.

## 3. Ví dụ xuyên suốt: quãng đường từ một đường vận tốc

### 3.1. Bài toán và dữ liệu bị lệch

Xét khoảng thời gian từ 0 đến 1 giây. Vận tốc đúng trong mô hình là:

\[
v(t)=\alpha t^2,
\qquad
\alpha=1\ \text{m/s}^3.
\]

Quãng đường chính xác là:

\[
D=\int_0^{1\,\text{s}}v(t)\,dt=\frac13\ \text{m}.
\]

Giả sử dữ liệu vận tốc có độ lệch cộng không đổi:

\[
\widetilde v(t)=v(t)+\delta,
\qquad
\delta=0{,}002\ \text{m/s}.
\]

Nếu tích phân dữ liệu này chính xác, ta được:

\[
\widetilde D=\frac13+0{,}002
\quad\text{m}.
\]

Thành phần sai số đầu vào bằng \(+0{,}002\) m. Nó không đến từ lưới hay từ số dấu phẩy động.

### 3.2. Rời rạc hóa bằng hình thang

Dùng quy tắc hình thang ghép với \(N=8\), bước \(h=1/8\) giây. Với hàm bậc hai này, sai số hình thang trong số học chính xác là:

\[
\frac{1}{6N^2}\ \text{m}
=\frac{1}{384}\ \text{m}
\approx0{,}0026041667\ \text{m}.
\]

Độ lệch hằng \(\delta\) được hình thang tích phân đúng, nên không tạo thêm sai số rời rạc hóa. Tổng hình thang chính xác trên dữ liệu đã lệch là:

\[
D_8=0{,}3379375\ \text{m}.
\]

### 3.3. Thêm một bước làm tròn có chủ ý

Để minh họa riêng tầng tính toán, giả sử mọi bước trước đều chính xác và chỉ kết quả cuối được làm tròn đến bốn chữ số sau dấu phẩy:

\[
\widehat D_8=0{,}3379\ \text{m}.
\]

Sai lệch do bước làm tròn này là:

\[
0{,}3379-0{,}3379375=-0{,}0000375\ \text{m}.
\]

Trong một chương trình thực, còn có thể có làm tròn ở các bước khác; ví dụ này cố ý cô lập một phép làm tròn để thấy rõ cấu trúc.

| Tầng | Giá trị, m | Sai lệch thêm vào, m |
|---|---:|---:|
| Tích phân với dữ liệu đúng | \(1/3\) | — |
| Tích phân chính xác với dữ liệu lệch | \(1/3+0{,}002\) | +0,002 |
| Hình thang 8 khoảng, tính chính xác | 0,3379375 | +0,0026041667 |
| Làm tròn kết quả cuối | 0,3379 | −0,0000375 |

Tổng sai lệch có dấu là:

\[
\widehat D_8-D
=0{,}002+0{,}0026041667-0{,}0000375
\approx0{,}0045666667\ \text{m}.
\]

Thành phần làm tròn âm đã vô tình bù một phần hai thành phần dương. Điều này không biến làm tròn thành cách sửa dữ liệu hoặc sửa công thức tích phân.

## 4. Sai số đầu vào phụ thuộc cả chất lượng dữ liệu lẫn độ nhạy

### 4.1. Cùng một sai lệch đầu vào có thể gây tác động rất khác nhau

Với hàm một biến đủ trơn:

\[
F(d+\Delta d)-F(d)\approx F'(d)\Delta d
\]

khi \(\Delta d\) đủ nhỏ trong vùng phù hợp. Đạo hàm cho biết đầu ra nhạy với thay đổi đầu vào thế nào.

Nếu cần giới hạn thay vì xấp xỉ, có thể dùng một giới hạn trên của \(|F'|\) trên cả đoạn giữa hai dữ liệu:

\[
|F(\widetilde d)-F(d)|
\leq L|\widetilde d-d|.
\]

Một thuật toán ổn định không thể loại bỏ sự nhạy vốn có của bài toán. Nó có thể tránh thêm sai số không cần thiết trong quá trình tính.

### 4.2. Ví dụ phép trừ hai phép đo gần nhau

Giả sử hai chiều dài đúng là 1000 mm và 999 mm. Hiệu đúng bằng 1 mm. Nếu mỗi phép đo có sai số tuyệt đối không quá 0,5 mm, hiệu có thể sai lệch đến 1 mm:

\[
|(\widetilde a-\widetilde b)-(a-b)|
\leq|\widetilde a-a|+|\widetilde b-b|
\leq1\ \text{mm}.
\]

Sai số tương đối của từng đầu vào chỉ khoảng 0,05%, nhưng sai số tương đối của hiệu có thể lên đến 100% so với giá trị đúng 1 mm.

Ngay cả khi máy tính trừ hai số đã nhập hoàn toàn chính xác, độ bất định của hiệu vẫn còn. Đổi từ `double` sang một kiểu nhiều chữ số hơn không làm phép đo trở nên chính xác hơn.

### 4.3. Với tích phân, một giới hạn đầu vào đơn giản

Nếu trên toàn khoảng \([a,b]\):

\[
|\widetilde f(x)-f(x)|\leq\delta,
\]

thì:

\[
\left|\int_a^b\widetilde f(x)\,dx-
\int_a^bf(x)\,dx\right|
\leq(b-a)\delta.
\]

Giới hạn này không giảm chỉ vì tích phân số dùng nhiều nút hơn. Trong ví dụ độ lệch hằng của vận tốc, sai số đúng bằng độ dài khoảng thời gian nhân với \(\delta\).

Nếu dữ liệu có nhiễu ngẫu nhiên độc lập, trung bình hóa nhiều phép đo mới có thể giúp giảm một phần bất định dưới mô hình thích hợp. Nhưng nội suy thêm điểm từ cùng dữ liệu cũ hoặc lấy thêm mẫu có cùng độ lệch hệ thống không tự tạo lợi ích đó.

## 5. Sai số rời rạc hóa: đổi bài toán liên tục thành hữu hạn

### 5.1. Giảm bước chỉ tác động trực tiếp đến một tầng

Với quy tắc hình thang và \(f''\) liên tục trên \([a,b]\):

\[
\left|\int_a^bf(x)\,dx-T_N\right|
\leq\frac{b-a}{12}h^2
\max_{x\in[a,b]}|f''(x)|,
\qquad h=\frac{b-a}{N}.
\]

Giới hạn là \(O(h^2)\) khi khoảng và hàm cố định. Nhân đôi \(N\) làm giới hạn rời rạc hóa giảm bốn lần, nhưng không tự giảm độ lệch của cảm biến.

Trong ví dụ quãng đường, nếu tính chính xác và chỉ tăng \(N\):

\[
D_N-D=0{,}002+\frac{1}{6N^2}
\quad\text{m}.
\]

Khi \(N\to\infty\), sai lệch tiến về 0,002 m, không về 0. Công thức tích phân hội tụ đến tích phân của **dữ liệu đã được cung cấp**.

### 5.2. Bậc hội tụ có điều kiện

Phát biểu \(F_h-F=O(h^p)\) nghĩa là trong vùng thích hợp, sai số được chặn bởi một hằng số nhân với \(h^p\). Nó cần những điều kiện về tính trơn, miền và phương pháp.

Điểm gián đoạn, đạo hàm không bị chặn, cấu trúc dao động chưa được lấy mẫu hoặc điểm kỳ dị có thể làm quy luật dự kiến không áp dụng. Tiếp tục giảm \(h\) mà không kiểm tra điều kiện có thể gây tốn kém hoặc tạo cảm giác chính xác giả.

### 5.3. Hai lưới gần nhau chưa đo được sai số đầu vào

Nếu \(F_h(\widetilde d)\) và \(F_{h/2}(\widetilde d)\) gần nhau, điều đó cung cấp thông tin về sự thay đổi theo lưới với cùng dữ liệu. Nó không chứng minh \(\widetilde d\) gần \(d\).

Cả hai lưới có thể cùng tích phân một đường vận tốc bị lệch. Đối chiếu lưới là kiểm tra hữu ích, nhưng cần nói rõ nó đang kiểm tra tầng nào.

## 6. Sai số tính toán: công thức đúng vẫn có thể được đánh giá kém

### 6.1. Các phép toán trên máy không có đầy đủ tính chất của số thực

Trong số học thực:

\[
(a+b)+c=a+(b+c).
\]

Trong số dấu phẩy động, hai thứ tự có thể làm tròn khác nhau. Ví dụ Java với `double`:

```java
double a = 1e16;
double b = 1.0;
double c = -1e16;

double first = (a + b) + c;  // 0.0
double second = (a + c) + b; // 1.0
```

Tổng toán học của ba dữ liệu này là 1. Trong cách thứ nhất, số hạng 1 quá nhỏ so với độ phân giải quanh \(10^{16}\), nên bị mất ở phép cộng đầu.

Ở ví dụ này, sai lệch đang xét thuộc tầng tính toán: không cần một bài toán liên tục hay một lưới để xuất hiện nó. Thay đổi cách cộng có thể cải thiện kết quả với cùng dữ liệu.

### 6.2. Sai số biểu diễn, làm tròn, tràn và hụt số

Các hiện tượng cần phân biệt:

- Một giá trị thập phân đầu vào có thể không được biểu diễn đúng bằng hữu hạn bit nhị phân.
- Mỗi phép toán có thể làm tròn kết quả đến một số biểu diễn được.
- Giá trị quá lớn có thể gây tràn.
- Giá trị rất nhỏ có thể mất độ chính xác tương đối hoặc hụt về 0.
- Một biểu thức tính hàm có thể mất chữ số có nghĩa do các bước trung gian.

Một mô hình thường dùng cho phép toán cơ bản trong miền phù hợp là:

\[
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\varepsilon),
\qquad |\varepsilon|\leq u,
\]

trong đó \(u\) là sai số làm tròn đơn vị. Mô hình tương đối này cần các điều kiện như không có tràn và không rơi vào những trường hợp nhỏ ngoài giả định. Nó không phải mô tả vô điều kiện cho mọi phép toán và mọi giá trị.

### 6.3. Thuật toán ổn định và bài toán có điều kiện tốt là hai việc

- **Tính nhạy của bài toán:** đầu ra chính xác thay đổi bao nhiêu khi dữ liệu đổi một chút?
- **Độ ổn định của thuật toán:** quá trình tính thêm sai lệch ở mức nào so với bài toán chính xác hoặc một bài toán gần đó?

Bài toán hiệu của hai phép đo gần nhau có thể rất nhạy về sai số tương đối. Một thuật toán không thể tạo lại thông tin đã mất trong phép đo. Ngược lại, một bài toán ít nhạy vẫn có thể bị tính sai bởi một biểu thức hoặc thứ tự phép toán không phù hợp.

Các cách cải thiện tầng tính toán gồm đổi công thức đại số, đổi thang số, tổ chức phép cộng, dùng cộng bù hoặc dùng độ chính xác cao hơn khi có căn cứ. Không có một cách đơn lẻ bảo đảm giải quyết mọi tình huống.

## 7. Một bước nhỏ hơn có thể khuếch đại sai số đầu vào

Xét xấp xỉ đạo hàm bằng sai phân tiến:

\[
D_hf(x)=\frac{f(x+h)-f(x)}h,
\qquad h>0.
\]

Nếu \(|f''|\leq M_2\) trên đoạn cần thiết, sai số rời rạc hóa được chặn bởi:

\[
|D_hf(x)-f'(x)|\leq\frac{M_2h}{2}.
\]

Nhưng nếu mỗi giá trị đầu vào của hàm có sai số tuyệt đối không quá \(\delta\), thì riêng ảnh hưởng của dữ liệu trên thương sai phân có giới hạn:

\[
\left|
\frac{\widetilde f(x+h)-\widetilde f(x)}h
-\frac{f(x+h)-f(x)}h
\right|
\leq\frac{2\delta}{h}.
\]

Giảm \(h\) làm sai số rời rạc hóa giảm nhưng có thể khuếch đại sai số đầu vào. Khi thêm tầng tính toán:

\[
E_{\text{tổng}}(h)
\leq\frac{M_2h}{2}+\frac{2\delta}{h}
+E_{\text{tính toán}}(h).
\]

Đây là một lý do toán học cụ thể cho việc không chọn bước cực nhỏ một cách máy móc. Sai số làm tròn trong hiệu hai giá trị gần nhau cũng có thể tạo khó khăn tương tự, nhưng cần phân biệt nó với nhiễu đã tồn tại trong dữ liệu.

So sánh với tích phân: trong giới hạn đầu vào ở phần trước, ảnh hưởng bị chặn bởi \((b-a)\delta\), không phải \(2\delta/h\). Các phép toán khác nhau truyền sai số theo các cách khác nhau.

## 8. Phân bổ ngân sách sai số

Giả sử đầu ra cần có sai số tuyệt đối không quá \(10^{-3}\) theo đơn vị đã chọn. Một thiết kế có thể dành:

\[
E_{\text{đầu vào}}\leq3\times10^{-4},
\]

\[
E_{\text{rời rạc}}\leq4\times10^{-4},
\]

\[
E_{\text{tính toán}}\leq10^{-4}.
\]

Khi các giới hạn đều có cơ sở và cùng đơn vị:

\[
E_{\text{tổng}}\leq8\times10^{-4}<10^{-3}.
\]

Phần còn lại tạo khoảng dự phòng cho thiết kế. Các con số này là một ví dụ phân bổ, không phải tỷ lệ bắt buộc giữa ba nguồn sai số.

Nếu bất định đầu vào chưa được kiểm soát ở mức cần thiết, chỉ làm tầng tính toán chính xác hơn không tự cung cấp bảo đảm tổng. Tương tự, dùng dữ liệu tốt nhưng lưới quá thô vẫn có thể không đạt yêu cầu.

Một giới hạn trên vượt mục tiêu chưa chứng minh sai số thực tế chắc chắn vượt mục tiêu; giới hạn có thể bảo thủ. Nó chỉ cho biết bằng chứng hiện có chưa đủ để cam kết yêu cầu đó. Khi cần bảo đảm, phải làm chặt giới hạn hoặc cải thiện nguồn sai số liên quan.

## 9. Thí nghiệm đối chiếu cần giữ các tầng khác cố định

Để tìm nguồn sai số, nên thay đổi có kiểm soát:

| Thí nghiệm | Điều được thay đổi | Điều giữ cố định | Thông tin thu được |
|---|---|---|---|
| Nhiễu dữ liệu theo một khoảng đã biết | \(\widetilde d\) | Phương pháp, lưới, độ chính xác | Độ nhạy với đầu vào |
| Giảm đôi bước lưới | \(h\) | Dữ liệu và công thức tính | Hành vi rời rạc hóa, nếu tính toán đủ chính xác |
| Tăng độ chính xác số học | Cách biểu diễn và phép toán | Dữ liệu, cùng lưới | Ảnh hưởng của tầng tính toán |
| So với nghiệm chính xác của bài thử | Đã biết \(F(d)\) | Mô hình bài thử | Kiểm tra công thức và cài đặt |
| So với đo đạc độc lập | Nguồn quan sát hoặc thiết kế đo | Câu hỏi đích được xác định rõ | Mức phù hợp của dữ liệu và mô hình |

Tăng độ chính xác số học trên cùng lưới không đo được sai số rời rạc hóa so với bài toán liên tục. Giảm bước với cùng độ lệch cảm biến không đo được sai số đầu vào. Mỗi phép đối chiếu chỉ có giá trị khi biết nó đang cô lập thành phần nào.

Khi so với một giá trị tham chiếu, cần biết tham chiếu được tạo ra bằng cách nào và có sai số gì. Hai chương trình dùng cùng công thức, dữ liệu và giả thiết có thể cùng mắc một lỗi; sự thống nhất không tự chứng minh chúng khớp thực tế.

## 10. Các nhầm lẫn thường gặp

| Nhận định | Vấn đề | Cách diễn giải phù hợp |
|---|---|---|
| “In nhiều chữ số thì chính xác hơn.” | Chỉ thay cách hiển thị | Số chữ số đáng tin cần theo phân tích sai số |
| “Lưới rất mịn nên dữ liệu chắc đúng.” | Nhầm rời rạc hóa với đo đạc | Chất lượng đầu vào cần kiểm tra riêng |
| “Hai lần tinh chỉnh gần bằng nhau nên đã đúng.” | Có thể cùng lệch dữ liệu hoặc bỏ sót cấu trúc | Cần điều kiện hội tụ và kiểm tra các tầng khác |
| “Dùng số học chính xác thì không còn sai số.” | Công thức hữu hạn và dữ liệu vẫn có thể xấp xỉ | Chỉ một thành phần được cải thiện |
| “Sai số nhỏ hơn dự kiến nên mọi thành phần đều nhỏ.” | Các sai lệch có thể triệt tiêu | Xem từng nguồn và giới hạn tương ứng |
| “Nhiễu và làm tròn đều là ngẫu nhiên.” | Không có cơ sở chung cho giả định đó | Chỉ dùng mô hình xác suất khi được giải thích |

Không được cộng các độ lệch chuẩn như thể chúng là giới hạn tuyệt đối. Ngược lại, công thức cộng phương sai cũng cần điều kiện về quan hệ giữa các nguồn, chẳng hạn thông tin hiệp phương sai hoặc độc lập. Một ngân sách sai số có bảo đảm và một mô hình xác suất bất định là hai dạng lập luận cần nêu rõ.

## 11. Báo cáo kết quả cùng nguồn sai số

Một báo cáo có ích nên cho biết:

1. Đại lượng đích và đơn vị của nó.
2. Dữ liệu nào được dùng, bất định hoặc độ lệch nào đã biết.
3. Phương pháp rời rạc, bước lưới và giả thiết để dùng giới hạn sai số.
4. Cách tính số học, các kiểm tra về tràn, giá trị không hữu hạn hoặc chững kết quả.
5. Thành phần sai số nào đã được chặn, thành phần nào chỉ được ước lượng hoặc chưa được xét.
6. Kết quả đáp ứng yêu cầu nào và trong phạm vi giả thiết nào.

Ví dụ cho bài quãng đường có thể viết:

> Với dữ liệu vận tốc có độ lệch cộng 0,002 m/s trên khoảng một giây, sai lệch đầu vào của quãng đường là 0,002 m. Quy tắc hình thang 8 khoảng thêm sai lệch 1/384 m trong bài thử bậc hai này. Nếu chỉ làm tròn kết quả cuối đến bốn chữ số sau dấu phẩy, đầu ra là 0,3379 m. Kết quả này chưa đạt sai số tổng 0,001 m so với tích phân của đường vận tốc đúng; tăng riêng độ chính xác in số không giải quyết được hai thành phần đầu.

Khi chưa biết dữ liệu đúng, thường không thể điền chính xác cả ba sai lệch như trong bài thử. Khi đó cần báo giới hạn hoặc ước lượng cùng căn cứ, không biến một phép so sánh nội bộ thành kết luận chắc chắn về tổng sai số.

## 12. Bài tập tự thực hành

### Bài 1: Phân loại sai số

Một cảm biến nhiệt độ lệch +0,2 độ; chương trình lấy mẫu mỗi 10 giây để tính tích phân theo thời gian; tổng được cộng bằng số dấu phẩy động. Hãy chỉ ra ba tầng sai số và một cách kiểm tra cho từng tầng.

**Gợi ý:** hiệu chuẩn hoặc đối chiếu phép đo liên quan đến đầu vào; thay cách chia thời gian và xem điều kiện hàm liên quan đến rời rạc hóa; đối chiếu cách cộng hoặc độ chính xác trên cùng mẫu liên quan đến tính toán.

### Bài 2: Giới hạn khi tinh chỉnh lưới

Trong ví dụ quãng đường, nếu mọi phép tính chính xác và \(N\) tăng không giới hạn, đầu ra tiến về đâu? Sai số so với \(1/3\) m có về 0 không?

**Gợi ý:** đầu ra tiến về \(1/3+0{,}002\) m. Sai lệch còn lại là 0,002 m do dữ liệu, dù sai số hình thang đã về 0.

### Bài 3: Sai phân với dữ liệu có nhiễu

Mỗi giá trị hàm có sai số tuyệt đối không quá \(10^{-6}\). Riêng giới hạn sai số đầu vào của sai phân tiến bằng bao nhiêu khi \(h=10^{-2}\) và khi \(h=10^{-4}\)?

**Gợi ý:** dùng \(2\delta/h\), nhận được \(2\times10^{-4}\) và \(2\times10^{-2}\), theo đơn vị đạo hàm. Bước nhỏ hơn làm thành phần này tăng một trăm lần.

### Bài 4: Đọc một ngân sách sai số

Ba giới hạn tuyệt đối cùng đơn vị là \(2\times10^{-4}\), \(5\times10^{-4}\) và \(10^{-4}\). Có thể cam kết sai số tổng không quá \(10^{-3}\) không? Nếu thay giới hạn đầu tiên bằng \(2\times10^{-3}\), có thể kết luận sai số thực tế chắc chắn vượt \(10^{-3}\) không?

**Gợi ý:** trường hợp đầu có tổng giới hạn \(8\times10^{-4}\), nên đạt theo các giả thiết. Trường hợp sau chưa có bảo đảm đạt mục tiêu từ các giới hạn đó; một giới hạn trên lớn không tự chứng minh sai số thực tế lớn.

Phân tích sai số có ích khi nó chỉ ra điều cần thay đổi. Dữ liệu tốt hơn, lưới phù hợp hơn và phép tính ổn định hơn giải quyết những tầng khác nhau; cần kết hợp chúng theo độ chính xác mà bài toán thật sự yêu cầu.
