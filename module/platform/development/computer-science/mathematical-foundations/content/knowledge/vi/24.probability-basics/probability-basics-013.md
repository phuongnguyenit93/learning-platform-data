# Xây dựng mô hình xác suất từ giả thiết thay vì trực giác

Khi nghe một câu như “chọn ngẫu nhiên một người”, “gửi một gói tin” hay “chạy thuật toán với đầu vào ngẫu nhiên”, ta chưa có đủ thông tin để tính xác suất. Người được chọn có đồng khả năng không? Một gói tin có thể mất độc lập với các gói khác không? Thuật toán chọn phần tử bằng quy tắc nào? Nếu không làm rõ những giả thiết này, cùng một tình huống có thể dẫn đến nhiều kết quả xác suất khác nhau.

Một **mô hình xác suất** được xây dựng bằng cách mô tả phép thử, xác định không gian mẫu, chọn các biến cố cần quan tâm và gán xác suất phù hợp với giả thiết. Trực giác có thể gợi ý mô hình, nhưng các con số phải được suy ra từ giả thiết đã nêu. Đặc biệt, “có thể xảy ra” không đồng nghĩa với “có xác suất bằng nhau”.

Bài học thuộc chương **Xác suất cơ sở** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Việc mô hình hóa từ giả thiết là nền tảng để phân tích thuật toán ngẫu nhiên, kiểm thử, mô phỏng và độ tin cậy của hệ thống. Ta sẽ thực hành chuyển mô tả bằng lời thành một mô hình toán học có thể kiểm tra và tính toán.

Sau bài học, bạn có thể:

- Phân biệt tình huống thực tế, phép thử ngẫu nhiên, kết quả và biến cố.
- Xác định không gian mẫu với mức chi tiết phù hợp cho câu hỏi.
- Nhận biết khi nào được dùng giả thiết đồng khả năng và khi nào phải gán xác suất không đều.
- Mô hình hóa phép lấy mẫu có hoàn lại và không hoàn lại.
- Phân biệt các giả thiết độc lập với các giả thiết chỉ nói về xác suất riêng lẻ.
- Xây dựng mô hình rời rạc hoặc liên tục từ các điều kiện đã cho.
- Kiểm tra mô hình bằng tiên đề xác suất, ví dụ nhỏ và các hệ quả hợp lý.
- Trình bày rõ giả thiết nào tạo ra kết quả và điều gì thay đổi khi giả thiết thay đổi.

## 1. Mô hình xác suất trả lời câu hỏi nào?

Một mô hình xác suất mô tả sự không chắc chắn của một phép thử bằng ba thành phần:

\[
\boxed{(\Omega,\mathcal F,P)}
\]

- `Ω` là **không gian mẫu**, tập hợp các kết quả có thể xảy ra.
- `𝓕` là **họ biến cố**, gồm những tập con của Ω được phép xem là biến cố.
- `P` là **hàm xác suất**, gán cho mỗi biến cố A trong 𝓕 một số `P(A)` từ 0 đến 1 và thỏa các tiên đề xác suất.

Một mô hình không chỉ là danh sách các kết quả. Nó còn phải cho biết mỗi kết quả hoặc biến cố được gán xác suất như thế nào. Hai mô hình có thể dùng cùng một Ω nhưng có hàm xác suất khác nhau, vì các giả thiết về cơ chế sinh kết quả khác nhau.

### Bốn câu hỏi mở đầu

Trước khi tính toán, hãy trả lời:

1. **Phép thử là gì?** Ta thực hiện hành động nào và quan sát điều gì?
2. **Một kết quả đơn là gì?** Kết quả được mô tả ở mức cá thể, màu sắc, vị trí, chuỗi hay một đại lượng số?
3. **Cơ chế ngẫu nhiên hoạt động ra sao?** Các kết quả có đồng khả năng, có trọng số, hay được sinh theo một quy tắc khác?
4. **Câu hỏi cần trả lời là gì?** Ta muốn tính xác suất của biến cố nào hoặc phân phối của đại lượng ngẫu nhiên nào?

Nếu chưa trả lời được các câu hỏi này, việc thay số vào công thức thường chỉ là phỏng đoán.

## 2. Bước 1: mô tả phép thử và kết quả quan sát

Phép thử ngẫu nhiên là một quy trình có kết quả cụ thể nhưng chưa biết trước khi thực hiện. Mô tả phép thử cần đủ rõ để hai người đọc có thể xác định cùng một tập kết quả có thể xảy ra.

Ví dụ, câu “chọn một người trong nhóm” còn thiếu thông tin. Cần nêu:

- Nhóm có bao nhiêu người và từng người có được phân biệt không?
- Cơ chế chọn là bốc thăm, chọn đều từ danh sách hay theo trọng số?
- Một người có thể được chọn nhiều lần trong các lượt tiếp theo không?
- Nếu chọn nhiều người, thứ tự chọn có được ghi nhận không?

Mỗi câu trả lời có thể làm thay đổi không gian mẫu hoặc phân phối xác suất.

### Mức chi tiết của kết quả

Giả sử một hộp có 3 viên bi đỏ và 2 viên bi xanh. Ta có thể mô tả kết quả theo hai cách:

- **Theo màu:** kết quả là Đỏ hoặc Xanh.
- **Theo từng viên bi:** kết quả là một trong năm viên bi cụ thể, chẳng hạn `R₁`, `R₂`, `R₃`, `B₁`, `B₂`.

Nếu chọn đều một viên, năm viên bi cụ thể đồng khả năng, nhưng hai màu không đồng khả năng:

\[
P(\text{Đỏ})=\frac35,\qquad P(\text{Xanh})=\frac25.
\]

Vì vậy, không thể nhìn thấy hai màu rồi kết luận mỗi màu có xác suất `1/2`. Số lượng phần tử thuộc mỗi màu là khác nhau.

Mức chi tiết của Ω phải phù hợp với cơ chế chọn và câu hỏi. Nếu cần tính xác suất màu, có thể gộp các viên cùng màu thành một biến cố; nhưng không được gộp chúng rồi tự giả định hai màu có trọng số bằng nhau.

## 3. Bước 2: xác định không gian mẫu và biến cố

Không gian mẫu Ω phải chứa mọi kết quả được phép bởi mô hình. Một biến cố A là tập con của Ω gồm những kết quả thỏa điều kiện cần xét.

### Ví dụ: tung đồng xu hai lần

Nếu ghi nhận thứ tự hai lần tung, ta có:

\[
\Omega=\{HH,HT,TH,TT\},
\]

trong đó H là ngửa và T là sấp.

Biến cố “xuất hiện đúng một lần ngửa” là:

\[
A=\{HT,TH\}.
\]

Biến cố “lần đầu xuất hiện ngửa” là:

\[
B=\{HH,HT\}.
\]

Nếu chỉ ghi số lần ngửa, kết quả quan sát có thể là `{0,1,2}`. Đây là một cách mô tả gọn hơn, nhưng để tính xác suất của “lần đầu ngửa”, ta vẫn cần biết thứ tự hoặc giữ lại thông tin tương đương.

### Không gian mẫu phải bao phủ mọi kết quả

Nếu phép thử có thể tạo ra một kết quả mà Ω không chứa, mô hình không đầy đủ. Ví dụ, khi gửi một gói tin, nếu chỉ đặt Ω là `{Thành công, Thất bại}` nhưng thực tế có thêm trạng thái “hết thời gian chờ mà chưa xác định”, ta phải quyết định rõ trạng thái đó được gộp vào thất bại hay được biểu diễn riêng.

Không gian mẫu có thể được xây dựng theo nhiều mức chi tiết, nhưng mọi kết quả có thể xảy ra theo giả thiết đều phải được biểu diễn.

## 4. Bước 3: xác định cơ chế gán xác suất

Sau khi xác định Ω, ta cần mô tả cách các kết quả xảy ra. Có một số mô hình phổ biến.

### Mô hình đồng khả năng

Nếu Ω hữu hạn và mỗi kết quả đơn có cùng xác suất, thì:

\[
\boxed{P(A)=\frac{|A|}{|\Omega|}.}
\]

Đây là mô hình thường dùng khi bốc thăm công bằng, tung xúc xắc cân bằng hoặc chọn đều một phần tử từ một tập hữu hạn.

Giả thiết đồng khả năng là một phần của mô hình. Nó không tự động đúng chỉ vì ta đã liệt kê các kết quả trong Ω.

### Mô hình rời rạc có trọng số

Nếu các kết quả không đồng khả năng, gán xác suất riêng cho từng kết quả:

\[
P(\{\omega_i\})=p_i,\qquad p_i\ge0,
\]

và phải có:

\[
\sum_i p_i=1.
\]

Với biến cố A:

\[
P(A)=\sum_{\omega_i\in A}p_i.
\]

### Mô hình liên tục

Kết quả có thể là một số thực trong một khoảng. Ví dụ, nếu chọn đều một điểm X trên đoạn `[0,1]`, ta có:

\[
P(a\le X\le b)=b-a
\]

với `0≤a≤b≤1`. Trong mô hình này, một điểm đơn lẻ có xác suất 0, dù điểm đó vẫn có thể là kết quả của phép thử. Ta không dùng tỷ lệ số điểm thuận lợi trên tổng số điểm vì khoảng có vô hạn không đếm được điểm.

## 5. Ví dụ: xúc xắc cân bằng và xúc xắc có trọng số

Xét một xúc xắc có sáu mặt. Nếu giả thiết xúc xắc cân bằng và mỗi mặt có cơ hội xuất hiện như nhau, ta dùng:

\[
\Omega=\{1,2,3,4,5,6\},\qquad P(\{i\})=\frac16.
\]

Với biến cố A là “ra số chẵn”:

\[
A=\{2,4,6\},\qquad P(A)=\frac36=\frac12.
\]

Bây giờ xét một cơ chế khác: mặt 6 có xác suất `1/3`, năm mặt còn lại có xác suất bằng nhau. Khi đó:

\[
P(\{6\})=\frac13,
\]

\[
P(\{i\})=\frac{2}{15}\quad(1\le i\le5).
\]

Tổng xác suất là:

\[
\frac13+5\cdot\frac{2}{15}=1.
\]

Xác suất ra số chẵn theo mô hình thứ hai là:

\[
P(A)=P(\{2\})+P(\{4\})+P(\{6\})
=\frac{2}{15}+\frac{2}{15}+\frac13
=\frac35.
\]

Hai mô hình có cùng không gian mẫu nhưng cho xác suất khác nhau vì giả thiết về cơ chế tung khác nhau. Không thể quyết định mô hình nào đúng chỉ bằng trực giác; cần biết hoặc quy định cơ chế tạo kết quả.

## 6. Ví dụ: lấy mẫu có hoàn lại và không hoàn lại

Một hộp có 3 viên bi đỏ và 2 viên bi xanh. Ta rút hai lần và ghi nhận màu theo thứ tự.

### Có hoàn lại

Sau lần rút thứ nhất, viên bi được trả lại hộp và trộn đều trước lần rút thứ hai. Xác suất đỏ ở mỗi lượt đều là `3/5`, xác suất xanh là `2/5`. Theo cơ chế rút độc lập có hoàn lại:

\[
P(RR)=\frac35\cdot\frac35=\frac9{25}.
\]

Tương tự:

\[
P(RB)=\frac35\cdot\frac25=\frac6{25},
\]

\[
P(BR)=\frac25\cdot\frac35=\frac6{25},
\]

\[
P(BB)=\frac25\cdot\frac25=\frac4{25}.
\]

Tổng bốn xác suất là 1.

### Không hoàn lại

Sau lần rút đầu, viên bi không được trả lại hộp. Khi đã rút một viên đỏ, trong hộp còn 2 đỏ và 2 xanh; khi đã rút một viên xanh, trong hộp còn 3 đỏ và 1 xanh.

Do đó:

\[
P(RR)=\frac35\cdot\frac24=\frac3{10},
\]

\[
P(RB)=\frac35\cdot\frac24=\frac3{10},
\]

\[
P(BR)=\frac25\cdot\frac34=\frac3{10},
\]

\[
P(BB)=\frac25\cdot\frac14=\frac1{10}.
\]

Tổng xác suất cũng bằng 1. Tuy nhiên, phân phối khác mô hình có hoàn lại.

| Kết quả màu theo thứ tự | Có hoàn lại | Không hoàn lại |
|---|---:|---:|
| RR | `9/25` | `3/10` |
| RB | `6/25` | `3/10` |
| BR | `6/25` | `3/10` |
| BB | `4/25` | `1/10` |

Ví dụ này cho thấy điều kiện “rút ngẫu nhiên” chưa đủ. Ta cần nêu rõ vật được trả lại hay không, vì điều đó làm thay đổi thành phần hộp và xác suất có điều kiện ở lượt tiếp theo.

## 7. Độc lập là một giả thiết riêng

Hai biến cố A và B độc lập nếu:

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

Độc lập không đồng nghĩa với việc hai biến cố khác nhau, không xung khắc hoặc có cùng xác suất. Đây là một quan hệ xác suất cần được giả định hoặc chứng minh từ cơ chế sinh kết quả.

### Hai phép tung đồng xu độc lập

Nếu mỗi lần tung là công bằng và lần tung thứ hai không bị ảnh hưởng bởi lần thứ nhất, thì:

\[
P(HH)=\frac12\cdot\frac12=\frac14.
\]

Với n lần tung độc lập của đồng xu công bằng, mọi chuỗi cụ thể độ dài n có xác suất:

\[
\left(\frac12\right)^n.
\]

### Cùng xác suất riêng lẻ không có nghĩa là độc lập

Xét hai bit ngẫu nhiên X và Y. Có thể xây dựng hai mô hình:

- **Mô hình 1:** X và Y độc lập, mỗi bit nhận 0 hoặc 1 với xác suất `1/2`. Khi đó `P(X=1,Y=1)=1/4`.
- **Mô hình 2:** chọn một bit Z công bằng rồi đặt `X=Z`, `Y=Z`. Mỗi bit riêng lẻ vẫn có xác suất bằng `1/2` để bằng 1, nhưng `P(X=1,Y=1)=1/2`.

Hai mô hình có cùng phân phối biên của X và Y nhưng phân phối chung khác nhau. Vì thế, biết xác suất từng sự kiện riêng lẻ không đủ để suy ra xác suất giao.

### Kiểm tra độc lập trong mô hình lấy mẫu

- Lấy mẫu có hoàn lại từ một nguồn được trộn đều thường tạo ra các lượt độc lập, nếu cơ chế mỗi lần chọn không phụ thuộc lịch sử.
- Lấy mẫu không hoàn lại thường làm các lượt phụ thuộc vì thành phần còn lại thay đổi.
- Hai thành phần phần mềm có thể cùng chịu ảnh hưởng của một máy chủ, nguồn điện hoặc cấu hình chung; không nên tự giả định lỗi độc lập.
- Hai lần chạy thuật toán dùng cùng trạng thái sinh số ngẫu nhiên có thể phụ thuộc nhau.

Mô tả cơ chế cụ thể quan trọng hơn việc chỉ gắn nhãn “độc lập”.

## 8. Xây dựng mô hình cho số lần thành công

Một mô hình Bernoulli mô tả một phép thử có hai kết quả: thành công hoặc thất bại. Nếu xác suất thành công là p, thì:

\[
P(\text{thành công})=p,\qquad
P(\text{thất bại})=1-p.
\]

Nếu thực hiện n phép thử độc lập, cùng xác suất thành công p, và X là số lần thành công, thì:

\[
P(X=k)=\binom nkp^k(1-p)^{n-k}
\]

với `k=0,1,...,n`. Đây là phân phối nhị thức.

Điều kiện quan trọng nằm ngay trong mô tả: các phép thử độc lập và xác suất thành công không đổi qua các lượt. Nếu xác suất thay đổi hoặc các lượt phụ thuộc nhau, không thể dùng công thức này mà không điều chỉnh mô hình.

### Ví dụ: kiểm tra yêu cầu thành công

Giả sử mỗi yêu cầu độc lập có xác suất thành công `p=0,9`. Gửi 3 yêu cầu và gọi X là số yêu cầu thành công. Xác suất cả ba thành công là:

\[
P(X=3)=\binom33(0,9)^3(0,1)^0=0,729.
\]

Xác suất có đúng hai yêu cầu thành công là:

\[
P(X=2)=\binom32(0,9)^2(0,1)=0,243.
\]

Nếu các yêu cầu cùng bị ảnh hưởng bởi một sự cố mạng chung, giả thiết độc lập có thể không hợp lý; khi đó cần mô hình hóa sự cố chung hoặc xác suất có điều kiện.

## 9. Mô hình liên tục: chọn đều trên một đoạn

Không phải mọi phép thử đều có không gian mẫu hữu hạn. Giả sử chọn một số thực X đều trên đoạn `[0,1]`. Mật độ xác suất của X là:

\[
f_X(x)=
\begin{cases}
1,&0\le x\le1,\\
0,&\text{ngoài đoạn }[0,1].
\end{cases}
\]

Với `0≤a≤b≤1`:

\[
P(a\le X\le b)=\int_a^b1\,dx=b-a.
\]

Đặc biệt:

\[
P(X=0,5)=0.
\]

Điều đó không có nghĩa phép chọn không thể cho ra đúng 0,5. Nó có nghĩa xác suất của một điểm đơn lẻ bằng 0 trong mô hình liên tục; xác suất được gán cho các khoảng hoặc tập có độ dài dương.

Nếu phân phối không đều, mật độ không phải hằng số 1. Khi đó xác suất của một khoảng được tính bằng tích phân mật độ trên khoảng đó. Giả thiết “chọn một số trong đoạn” tự nó chưa nói rằng phân phối là đều; phải có cơ chế chọn đều hoặc giả thiết phân phối tương ứng.

## 10. Từ mô tả thực tế đến mô hình: ba ví dụ khoa học máy tính

### Ví dụ A: chọn pivot ngẫu nhiên

Một thuật toán sắp xếp chọn pivot từ mảng có n phần tử phân biệt. Nếu thuật toán chọn đều một chỉ số trong `1,...,n`, ta mô hình hóa:

\[
\Omega=\{1,2,\ldots,n\},\qquad P(\{i\})=\frac1n.
\]

Nếu pivot được chọn bằng một quy tắc khác, chẳng hạn luôn lấy phần tử đầu, mô hình đồng khả năng không còn phù hợp. Phân tích kỳ vọng của thuật toán phải dùng đúng cơ chế chọn pivot thực tế.

### Ví dụ B: lỗi của nhiều thành phần

Giả sử hệ thống có n thành phần và mỗi thành phần có xác suất lỗi q. Nếu các biến cố lỗi độc lập, xác suất không thành phần nào lỗi là:

\[
P(\text{không lỗi})=(1-q)^n.
\]

Do đó xác suất ít nhất một thành phần lỗi là:

\[
1-(1-q)^n.
\]

Nếu chỉ biết xác suất lỗi riêng lẻ mà không biết các lỗi độc lập, không thể suy ra công thức tích này. Ta vẫn có thể dùng bất đẳng thức hợp:

\[
P(\text{ít nhất một lỗi})\le nq.
\]

### Ví dụ C: đầu ra của bộ sinh số giả ngẫu nhiên

Một chương trình sinh số nguyên từ 0 đến `m−1`. Nếu thuật toán được thiết kế để mỗi giá trị có xác suất bằng `1/m`, ta có mô hình đồng đều rời rạc. Nhưng nếu bộ sinh có sai lệch hoặc trạng thái ban đầu bị cố định, đầu ra quan sát được có thể không theo mô hình đó.

Khi đánh giá thuật toán, cần phân biệt:

- Giả thiết lý thuyết: mỗi giá trị có xác suất bằng nhau.
- Cơ chế cài đặt: cách bộ sinh tạo và cập nhật trạng thái.
- Dữ liệu thực nghiệm: các tần suất quan sát được qua một số lần chạy.

Tần suất thực nghiệm có thể hỗ trợ đánh giá mô hình, nhưng không tự chứng minh mọi kết quả là đồng khả năng.

## 11. Kiểm tra một mô hình có nhất quán không

Sau khi gán xác suất, hãy kiểm tra các điều kiện cơ bản.

### Kiểm tra không âm và tổng bằng 1

Trong mô hình rời rạc hữu hạn:

\[
p_i\ge0\quad\text{và}\quad\sum_i p_i=1.
\]

Nếu có xác suất âm hoặc tổng khác 1, mô hình chưa hợp lệ.

### Kiểm tra biến cố và phép cộng

Với mọi biến cố A:

\[
0\le P(A)\le1.
\]

Nếu A và B xung khắc:

\[
P(A\cup B)=P(A)+P(B).
\]

Nếu A và B không xung khắc:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B).
\]

### Kiểm tra điều kiện độc lập

Nếu mô hình giả định A và B độc lập, hãy kiểm tra rằng phân phối chung được xây dựng sao cho:

\[
P(A\cap B)=P(A)P(B).
\]

Không thể kết luận độc lập chỉ từ việc hai sự kiện xảy ra trong hai thời điểm khác nhau hoặc liên quan đến hai đối tượng khác nhau.

### Kiểm tra trường hợp biên

Thử các trường hợp đơn giản như:

- Chỉ có một kết quả có thể xảy ra.
- Xác suất của một kết quả bằng 0 hoặc 1.
- Số lần lấy mẫu bằng 0 hoặc 1.
- Một biến cố bằng Ω hoặc bằng ∅.

Nếu công thức dẫn đến xác suất âm, lớn hơn 1 hoặc mâu thuẫn với mô tả phép thử, cần xem lại không gian mẫu hoặc giả thiết.

## 12. Phân tích độ nhạy: thay đổi giả thiết thì điều gì đổi?

Một mô hình tốt cho phép ta nhìn thấy kết luận phụ thuộc vào giả thiết nào.

Ví dụ với hai lần rút bi từ hộp 3 đỏ, 2 xanh:

- Có hoàn lại: `P(RR)=9/25=0,36`.
- Không hoàn lại: `P(RR)=3/10=0,30`.

Khác biệt không đến từ phép tính số học mà từ giả thiết về việc trả viên bi lại hộp.

Với hai bit:

- Độc lập: xác suất cả hai bằng 1 là `1/4`.
- Bit thứ hai luôn bằng bit thứ nhất: xác suất cả hai bằng 1 là `1/2`.

Hai mô hình có cùng xác suất biên `1/2` cho mỗi bit, nhưng giả thiết phụ thuộc làm thay đổi xác suất chung.

Khi báo cáo kết quả, nên nêu rõ giả thiết nào có ảnh hưởng lớn. Nếu giả thiết chưa chắc chắn, có thể phân tích nhiều kịch bản thay vì trình bày một con số như thể nó là sự thật duy nhất.

## 13. Quy trình xây dựng mô hình xác suất

Hãy dùng quy trình sau cho một bài toán mới:

1. **Viết lại tình huống:** mô tả phép thử và điều được quan sát bằng câu cụ thể.
2. **Nêu giả thiết:** cơ chế chọn, tính cân bằng, khả năng lặp, sự phụ thuộc, tham số đã biết và điều kiện cố định.
3. **Chọn đơn vị kết quả:** cá thể, màu, vị trí, chuỗi, số lần thành công hay giá trị liên tục.
4. **Xây dựng Ω:** liệt kê hoặc mô tả đầy đủ mọi kết quả được phép.
5. **Xác định 𝓕 và biến cố cần tính:** biểu diễn câu hỏi bằng tập con của Ω.
6. **Gán xác suất:** dùng đồng khả năng, trọng số rời rạc, phân phối liên tục hoặc quy tắc sinh kết quả thích hợp.
7. **Kiểm tra tiên đề:** xác suất không âm, tổng xác suất bằng 1 và tính cộng trên các biến cố rời nhau.
8. **Kiểm tra giả thiết phụ thuộc:** chỉ nhân các xác suất khi điều kiện độc lập hoặc quy tắc xác suất có điều kiện cho phép.
9. **Thử ví dụ nhỏ và trường hợp biên:** đối chiếu với liệt kê trực tiếp khi có thể.
10. **Nêu giới hạn:** ghi rõ kết luận phụ thuộc giả thiết nào và điều gì chưa được mô hình hóa.

| Câu hỏi | Giả thiết cần nói rõ | Hệ quả thường gặp |
|---|---|---|
| Các kết quả có đồng khả năng? | Cơ chế chọn đều/công bằng | Dùng tỷ lệ số kết quả thuận lợi |
| Có trả lại sau khi chọn? | Có hoặc không hoàn lại | Xác suất lượt sau có thể giữ nguyên hoặc thay đổi |
| Các lần thử độc lập? | Cơ chế một lượt không bị ảnh hưởng bởi lượt khác | Có thể nhân xác suất các kết quả kết hợp |
| Phân phối có đều? | Mật độ hoặc trọng số cụ thể | Xác suất khoảng hoặc biến cố được tính theo phân phối |
| Kết quả có phân biệt thứ tự? | Có ghi nhận trình tự hay chỉ quan tâm tập kết quả | Không gian mẫu và số trường hợp thay đổi |

## 14. Những lỗi thường gặp

- **Cho rằng mọi kết quả trong Ω đồng khả năng:** điều này chỉ đúng khi cơ chế ngẫu nhiên bảo đảm tính đồng đều.
- **Dùng số loại thay cho số đối tượng:** hai màu không đồng khả năng nếu số viên bi mỗi màu khác nhau.
- **Không nói rõ đơn vị kết quả:** một chuỗi có thứ tự khác với một tập không thứ tự; một cá thể khác với một nhóm.
- **Bỏ qua việc hoàn lại:** lấy mẫu không hoàn lại thường làm thay đổi xác suất ở các lượt sau.
- **Tự giả định độc lập:** các xác suất riêng lẻ không xác định đầy đủ phân phối chung.
- **Nhầm xác suất 0 với không thể xảy ra:** trong mô hình liên tục, một kết quả đơn có thể có xác suất 0.
- **Dùng mô hình hữu hạn cho đại lượng liên tục mà không giải thích cách rời rạc hóa:** cần xác định rõ khoảng hoặc độ phân giải nếu thay mô hình.
- **Không kiểm tra tổng xác suất:** các xác suất kết quả đơn phải cộng thành 1.
- **Bỏ sót trạng thái có thể xảy ra:** ví dụ không đưa trạng thái hết thời gian chờ vào mô hình hệ thống.
- **Trình bày kết luận mà không nêu giả thiết:** người đọc không thể biết kết quả có áp dụng cho tình huống thực tế hay không.
- **Coi tần suất quan sát là xác suất chính xác:** dữ liệu hữu hạn chỉ cung cấp bằng chứng thực nghiệm, không tự xác định toàn bộ mô hình.

## 15. Bài tập tự kiểm tra

**Bài 1 – Xác định giả thiết.** Một đề bài nói “chọn ngẫu nhiên một học viên trong lớp”. Hãy liệt kê ít nhất ba thông tin cần làm rõ trước khi gán xác suất cho việc chọn được học viên có tên bắt đầu bằng chữ A.

**Bài 2 – Mức chi tiết của Ω.** Một hộp có 4 bi đỏ và 6 bi xanh. Viết không gian mẫu theo từng viên bi và theo màu. Giải thích vì sao hai màu không đồng khả năng khi chọn đều một viên.

**Bài 3 – Xúc xắc có trọng số.** Một xúc xắc có xác suất ra mặt 6 bằng `1/3`; năm mặt còn lại có xác suất bằng nhau. Tính xác suất ra số lẻ và kiểm tra tổng xác suất sáu mặt.

**Bài 4 – Có hoàn lại.** Một hộp có 2 bi đỏ và 3 bi xanh. Rút hai lần có hoàn lại. Tính xác suất nhận được thứ tự Đỏ–Xanh và xác suất có đúng một viên đỏ.

**Bài 5 – Không hoàn lại.** Dùng cùng hộp ở Bài 4 nhưng không hoàn lại. Tính lại hai xác suất trên và giải thích vì sao kết quả thay đổi.

**Bài 6 – Độc lập.** Hai bit X,Y đều có xác suất bằng `1/2` để bằng 1. Đưa ra hai mô hình có cùng xác suất biên nhưng xác suất `P(X=1,Y=1)` khác nhau. Mô hình nào độc lập?

**Bài 7 – Phân phối nhị thức.** Một phép thử độc lập có xác suất thành công 0,8. Thực hiện 4 lần. Tính xác suất có đúng 3 lần thành công và nêu các giả thiết cần để dùng công thức nhị thức.

**Bài 8 – Mô hình liên tục.** Chọn đều một số thực X trên `[0,1]`. Tính `P(0,2≤X≤0,7)` và giải thích vì sao `P(X=0,5)=0` không có nghĩa 0,5 bị loại khỏi không gian mẫu.

**Bài 9 – Mô hình thuật toán.** Một thuật toán chọn pivot bằng cách lấy đều một chỉ số trong mảng n phần tử. Xác định Ω, xác suất mỗi kết quả đơn và biến cố “pivot thuộc nửa đầu mảng” khi n chẵn.

**Bài tập tổng hợp:** Một dịch vụ gửi ba yêu cầu. Mỗi yêu cầu riêng lẻ có xác suất thất bại q. Hãy xây dựng hai mô hình: (a) ba yêu cầu thất bại độc lập; (b) cả ba yêu cầu cùng chịu một trạng thái mạng chung khiến chúng luôn cùng thành công hoặc cùng thất bại, với xác suất thất bại biên vẫn là q. Tính xác suất cả ba thất bại trong mỗi mô hình. Giải thích vì sao cùng một xác suất biên không đủ để xác định xác suất chung, và nêu giả thiết nào cần được kiểm tra trước khi dùng công thức `(1−q)^3` cho xác suất cả ba thành công.

Một mô hình xác suất bắt đầu từ mô tả phép thử và các giả thiết về cơ chế sinh kết quả. Không gian mẫu cho biết điều gì có thể xảy ra; hàm xác suất cho biết mỗi kết quả hoặc biến cố được gán trọng số nào. Hãy kiểm tra tính đồng khả năng, việc hoàn lại, tính độc lập và mức chi tiết của kết quả trước khi tính toán, rồi nêu rõ kết luận phụ thuộc vào giả thiết nào.
