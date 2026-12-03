# Chặn xác suất hợp các biến cố mà không cần giả định độc lập

Trong phân tích thuật toán ngẫu nhiên, ta thường cần bảo đảm rằng nhiều sự cố không xảy ra cùng lúc: không có truy vấn nào vượt ngưỡng lỗi, không có vòng lặp nào chọn phải trường hợp xấu, hoặc không có bước nào của một quy trình bị thất bại. Ngay cả khi các biến cố phụ thuộc nhau, ta vẫn có thể chặn xác suất xảy ra ít nhất một biến cố bằng tổng xác suất riêng của chúng.

Bất đẳng thức hợp (union bound), còn gọi là bất đẳng thức Boole, phát biểu rằng:

\[
\Pr\left[\bigcup_{i=1}^{n}A_i\right]
\le \sum_{i=1}^{n}\Pr[A_i].
\]

Điểm quan trọng là bất đẳng thức này không yêu cầu các biến cố \(A_i\) độc lập. Nó chỉ dùng tính chất xác suất của hợp và có thể áp dụng cho các biến cố chồng lấn hoặc phụ thuộc tùy ý.

Sau bài học, người học có thể:

- Phát biểu và chứng minh bất đẳng thức hợp cho một số hữu hạn biến cố.
- Giải thích vì sao không cần giả định độc lập.
- Chuyển cận xác suất từng biến cố thành cận cho khả năng có ít nhất một sự cố.
- Dùng union bound để phân bổ ngân sách lỗi cho nhiều bước hoặc nhiều truy vấn.
- Nhận biết khi cận hợp quá lỏng và cân nhắc các thông tin bổ sung về quan hệ giữa biến cố.
- Áp dụng bất đẳng thức cho họ biến cố đếm được và cho các bước phụ thuộc theo lịch sử.

## 1. Hợp của các biến cố biểu diễn điều gì?

Một biến cố là một tập các kết quả có thể xảy ra trong không gian mẫu. Với các biến cố \(A_1,A_2,\ldots,A_n\), hợp:

\[
A_1\cup A_2\cup\cdots\cup A_n
\]

xảy ra khi có ít nhất một biến cố trong số đó xảy ra.

Ví dụ, một hệ thống có 100 yêu cầu. Gọi \(A_i\) là biến cố yêu cầu thứ \(i\) trả về kết quả lỗi. Biến cố:

\[
\bigcup_{i=1}^{100}A_i
\]

là sự kiện có ít nhất một yêu cầu lỗi.

Ta thường biết hoặc chứng minh được một cận riêng:

\[
\Pr[A_i]\le \delta_i.
\]

Union bound cho ngay:

\[
\Pr[\text{có ít nhất một lỗi}]
\le \sum_{i=1}^{100}\delta_i.
\]

Không cần biết hai yêu cầu lỗi có độc lập hay không, cũng không cần biết xác suất chúng cùng lỗi.

## 2. Phát biểu bất đẳng thức hợp

Với mọi biến cố \(A_1,\ldots,A_n\) trong cùng một không gian xác suất:

\[
\boxed{
\Pr\left[\bigcup_{i=1}^{n}A_i\right]
\le \sum_{i=1}^{n}\Pr[A_i]
}
\]

Vì xác suất không vượt quá 1, có thể viết cận hữu ích hơn:

\[
\Pr\left[\bigcup_{i=1}^{n}A_i\right]
\le \min\left(1,\sum_{i=1}^{n}\Pr[A_i]\right).
\]

Nếu mọi biến cố có cùng cận \(\Pr[A_i]\le p\), thì:

\[
\Pr\left[\bigcup_{i=1}^{n}A_i\right]\le np.
\]

Khi \(np\) lớn hơn 1, cận này không cung cấp thông tin tốt hơn xác suất tối đa 1. Khi tổng các xác suất nhỏ, nó cho một bảo đảm có ý nghĩa.

## 3. Chứng minh bằng tính chất của hợp

Với hai biến cố:

\[
\Pr[A\cup B]
=\Pr[A]+\Pr[B]-\Pr[A\cap B].
\]

Vì \(\Pr[A\cap B]\ge 0\), suy ra:

\[
\Pr[A\cup B]\le \Pr[A]+\Pr[B].
\]

Áp dụng lặp lại cho \(n\) biến cố, ta thu được union bound.

Một chứng minh tổng quát hơn dùng biến chỉ thị. Đặt:

\[
I_i=
\begin{cases}
1, & \text{nếu } A_i \text{ xảy ra},\\
0, & \text{nếu } A_i \text{ không xảy ra}.
\end{cases}
\]

Nếu ít nhất một biến cố xảy ra thì tổng các biến chỉ thị ít nhất bằng 1. Do đó, với mọi kết quả trong không gian mẫu:

\[
\mathbf{1}_{\cup_i A_i}\le \sum_{i=1}^{n}I_i.
\]

Lấy kỳ vọng hai vế:

\[
\begin{aligned}
\Pr\left[\bigcup_{i=1}^{n}A_i\right]
&=\mathbb{E}\left[\mathbf{1}_{\cup_i A_i}\right]\\
&\le \mathbb{E}\left[\sum_{i=1}^{n}I_i\right]\\
&=\sum_{i=1}^{n}\mathbb{E}[I_i]\\
&=\sum_{i=1}^{n}\Pr[A_i].
\end{aligned}
\]

Chứng minh chỉ dùng tính tuyến tính của kỳ vọng, không dùng giả định độc lập giữa các \(I_i\) hay các \(A_i\).

## 4. Vì sao không cần độc lập?

Độc lập là điều kiện mô tả cách các biến cố kết hợp với nhau. Union bound không cần mô tả quan hệ đó. Nó chỉ dựa trên quan sát rằng nếu hợp xảy ra thì ít nhất một biến cố riêng phải xảy ra.

Hai biến cố có thể:

- Độc lập.
- Phụ thuộc dương, nghĩa là một biến cố xảy ra có thể làm biến cố kia dễ xảy ra hơn.
- Phụ thuộc âm, nghĩa là một biến cố xảy ra có thể làm biến cố kia khó xảy ra hơn.
- Chồng lấn hoàn toàn hoặc không giao nhau.

Trong mọi trường hợp, cận:

\[
\Pr[A\cup B]\le \Pr[A]+\Pr[B]
\]

vẫn đúng.

### Ví dụ hai biến cố hoàn toàn trùng nhau

Nếu \(A_1=A_2=A\) và \(\Pr[A]=0{,}1\), thì:

\[
\Pr[A_1\cup A_2]=0{,}1
\le 0{,}1+0{,}1=0{,}2.
\]

Hai biến cố phụ thuộc hoàn toàn, nhưng union bound vẫn đúng. Cận không chặt vì cùng một sự kiện bị tính hai lần.

### Ví dụ hai biến cố rời nhau

Nếu \(A_1\cap A_2=\varnothing\), thì:

\[
\Pr[A_1\cup A_2]
=\Pr[A_1]+\Pr[A_2].
\]

Trong trường hợp rời nhau, union bound đạt dấu bằng. Độc lập không phải điều kiện để có dấu bằng; tính rời nhau mới là điều kiện liên quan ở ví dụ này.

## 5. Ví dụ tính cận cho nhiều biến cố

Giả sử một thuật toán thực hiện 20 bước ngẫu nhiên. Với bước thứ \(i\), biến cố \(A_i\) là bước đó tạo ra một kết quả không hợp lệ. Ta biết:

\[
\Pr[A_i]\le 0{,}002
\]

cho mọi \(i\).

Xác suất có ít nhất một bước không hợp lệ được chặn bởi:

\[
\Pr\left[\bigcup_{i=1}^{20}A_i\right]
\le 20\times 0{,}002=0{,}04.
\]

Do đó, xác suất tất cả 20 bước đều hợp lệ ít nhất là:

\[
1-0{,}04=0{,}96.
\]

Kết luận này vẫn đúng nếu lỗi ở bước sau phụ thuộc vào trạng thái được tạo bởi các bước trước, miễn là các cận xác suất riêng đã được chứng minh trong đúng mô hình.

## 6. Chặn xác suất tất cả bước đều thành công

Đặt \(A_i\) là biến cố bước \(i\) thất bại. Biến cố có ít nhất một thất bại là \(\cup_i A_i\). Biến cố tất cả bước đều thành công là phần bù:

\[
\left(\bigcup_{i=1}^{n}A_i\right)^c.
\]

Theo quy tắc xác suất phần bù:

\[
\begin{aligned}
\Pr[\text{mọi bước thành công}]
&=1-\Pr\left[\bigcup_{i=1}^{n}A_i\right]\\
&\ge 1-\sum_{i=1}^{n}\Pr[A_i].
\end{aligned}
\]

Nếu \(\Pr[A_i]\le\delta_i\), ta có:

\[
\Pr[\text{mọi bước thành công}]
\ge 1-\sum_{i=1}^{n}\delta_i.
\]

Nếu vế phải âm, ta chỉ có thể dùng cận tầm thường 0. Vì vậy, cận dưới đầy đủ là:

\[
\Pr[\text{mọi bước thành công}]
\ge \max\left(0,1-\sum_{i=1}^{n}\delta_i\right).
\]

## 7. Phân bổ ngân sách lỗi

Giả sử toàn bộ hệ thống cần xác suất có bất kỳ lỗi nào không vượt quá \(\delta\). Có \(n\) thành phần, và lỗi ở thành phần \(i\) là biến cố \(A_i\). Một cách đơn giản là phân bổ ngân sách đều:

\[
\delta_i=\frac{\delta}{n}.
\]

Nếu chứng minh được \(\Pr[A_i]\le\delta/n\) cho từng thành phần, union bound cho:

\[
\Pr\left[\bigcup_{i=1}^{n}A_i\right]
\le \sum_{i=1}^{n}\frac{\delta}{n}
=\delta.
\]

Không bắt buộc phải chia đều. Có thể chọn các ngân sách khác nhau:

\[
\sum_{i=1}^{n}\delta_i\le\delta.
\]

Thành phần quan trọng hơn hoặc khó kiểm soát hơn có thể được cấp ngân sách lớn hơn, miễn tổng vẫn không vượt giới hạn toàn hệ thống.

### Ví dụ hệ thống nhiều truy vấn

Một dịch vụ cần trả lời \(q=1.000\) truy vấn. Muốn xác suất có ít nhất một câu trả lời sai không vượt \(10^{-3}\), có thể yêu cầu mỗi truy vấn có xác suất sai không quá:

\[
\delta_i=\frac{10^{-3}}{1000}=10^{-6}.
\]

Khi đó:

\[
\Pr[\text{có truy vấn sai}]
\le 1000\times10^{-6}=10^{-3}.
\]

Không cần giả định lỗi giữa các truy vấn độc lập. Điều kiện là mỗi cận riêng phải đúng cho truy vấn tương ứng trong mô hình sử dụng.

## 8. Biến cố phụ thuộc và quy trình thích nghi

Trong thuật toán, các bước sau thường phụ thuộc trạng thái do bước trước tạo ra. Ví dụ, một thuật toán ngẫu nhiên chọn pivot tiếp theo dựa trên đoạn con còn lại. Union bound vẫn áp dụng nếu ta có cận xác suất cho từng biến cố trong cùng không gian xác suất.

Với một biến cố \(A_i\) phụ thuộc lịch sử \(H_{i-1}\), nếu chứng minh được:

\[
\Pr[A_i\mid H_{i-1}]\le\delta_i
\]

cho mọi lịch sử có thể xảy ra, thì lấy kỳ vọng có điều kiện:

\[
\begin{aligned}
\Pr[A_i]
&=\mathbb{E}\left[\Pr[A_i\mid H_{i-1}]\right]\\
&\le\mathbb{E}[\delta_i]\\
&=\delta_i.
\end{aligned}
\]

Sau đó áp dụng union bound:

\[
\Pr\left[\bigcup_i A_i\right]\le\sum_i\delta_i.
\]

Điều này hữu ích trong phân tích các thuật toán thích nghi, nơi lựa chọn ở bước sau phụ thuộc vào kết quả trước. Cần cẩn thận: một cận xác suất đúng trung bình trên một số lịch sử không nhất thiết là cận có điều kiện đúng với mọi lịch sử. Phải chứng minh đúng dạng điều kiện đang sử dụng.

## 9. Union bound cho họ biến cố đếm được

Với một dãy biến cố đếm được \(A_1,A_2,\ldots\), bất đẳng thức vẫn đúng:

\[
\Pr\left[\bigcup_{i=1}^{\infty}A_i\right]
\le \sum_{i=1}^{\infty}\Pr[A_i].
\]

Vế phải là chuỗi tổng không âm, có thể hội tụ hoặc phân kỳ. Nếu tổng hội tụ và nhỏ, ta thu được cận hữu ích. Nếu tổng vô hạn, cận chỉ cho kết quả tầm thường.

Ví dụ, giả sử xác suất sự cố ở vòng \(i\) bị chặn bởi:

\[
\Pr[A_i]\le\frac{\delta}{2^i},\qquad i\ge1.
\]

Khi đó:

\[
\Pr\left[\bigcup_{i=1}^{\infty}A_i\right]
\le\sum_{i=1}^{\infty}\frac{\delta}{2^i}
=\delta.
\]

Ta đã phân bổ ngân sách lỗi giảm dần theo thời gian, nhưng tổng xác suất có sự cố trong vô hạn vòng vẫn không vượt \(\delta\).

## 10. Union bound và xác suất có ít nhất một lỗi

Có thể nhìn union bound qua số lỗi. Đặt:

\[
X=\sum_{i=1}^{n}\mathbf{1}_{A_i},
\]

trong đó \(X\) là số biến cố xảy ra. Khi có ít nhất một biến cố, \(X\ge1\). Vì \(X\) không âm:

\[
\Pr[X\ge1]\le\mathbb{E}[X].
\]

Mặt khác:

\[
\mathbb{E}[X]
=\sum_{i=1}^{n}\mathbb{E}[\mathbf{1}_{A_i}]
=\sum_{i=1}^{n}\Pr[A_i].
\]

Kết hợp hai biểu thức:

\[
\Pr\left[\bigcup_i A_i\right]
=\Pr[X\ge1]
\le\sum_i\Pr[A_i].
\]

Đây cũng là một cách nhìn union bound như một trường hợp của bất đẳng thức Markov áp dụng cho số biến cố xảy ra. Không cần độc lập vì tính tuyến tính của kỳ vọng không đòi hỏi các biến chỉ thị độc lập.

## 11. Khi nào union bound chặt và khi nào lỏng?

Union bound có thể chặt nếu các biến cố ít chồng lấn, đặc biệt khi chúng đôi một rời nhau. Nếu nhiều biến cố thường xảy ra cùng nhau, tổng xác suất riêng có thể đếm lặp cùng một vùng kết quả và tạo ra cận lỏng.

Ví dụ, nếu \(A_1=A_2=\cdots=A_n=A\) và \(\Pr[A]=p\), xác suất hợp thực tế là \(p\), trong khi union bound cho \(np\). Khi \(np>1\), ta chỉ còn cận tầm thường 1.

Nếu biết thêm quan hệ giữa các biến cố, có thể cải thiện cận:

- Dùng công thức chính xác cho hai biến cố nếu biết xác suất giao.
- Dùng bao hàm–loại trừ để thêm các xác suất giao đôi, giao ba và các bậc cao hơn.
- Gom các biến cố trùng hoặc suy ra biến cố này bao hàm biến cố khác.
- Dùng cấu trúc phụ thuộc hoặc các bất đẳng thức xác suất chuyên biệt nếu có giả định bổ sung.

Không nên tự thay union bound bằng tích xác suất phần bù nếu chưa chứng minh độc lập. Công thức:

\[
\Pr\left[\bigcap_i A_i^c\right]
=\prod_i(1-\Pr[A_i])
\]

chỉ đúng trong điều kiện các biến cố \(A_i\) độc lập (hoặc có cấu trúc độc lập phù hợp). Union bound không cần điều kiện đó.

## 12. So sánh với bao hàm–loại trừ

Với hai biến cố:

\[
\Pr[A\cup B]
=\Pr[A]+\Pr[B]-\Pr[A\cap B].
\]

Với ba biến cố:

\[
\begin{aligned}
\Pr[A\cup B\cup C]
={}&\Pr[A]+\Pr[B]+\Pr[C]\\
&-\Pr[A\cap B]-\Pr[A\cap C]-\Pr[B\cap C]\\
&+\Pr[A\cap B\cap C].
\end{aligned}
\]

Bao hàm–loại trừ có thể cho xác suất chính xác, nhưng cần biết nhiều xác suất giao. Khi số biến cố lớn, số hạng cần tính tăng rất nhanh. Union bound bỏ qua các số hạng giao và chỉ giữ tổng xác suất riêng, nên dễ áp dụng hơn nhưng có thể lỏng hơn.

Trong phân tích thuật toán, thường dễ chứng minh \(\Pr[A_i]\le\delta_i\) hơn là tính chính xác xác suất mọi tổ hợp sự cố. Vì vậy union bound là công cụ cơ bản để ghép nhiều bảo đảm xác suất riêng thành một bảo đảm toàn cục.

## 13. Ví dụ trong phân tích thuật toán

### Nhiều bước có khả năng thất bại

Một thuật toán thực hiện \(n\) vòng, mỗi vòng có xác suất thất bại không vượt \(\delta/n\). Các vòng có thể phụ thuộc nhau vì trạng thái của vòng sau dùng kết quả vòng trước. Union bound vẫn cho xác suất có ít nhất một thất bại không vượt \(\delta\).

### Nhiều cấu trúc dữ liệu

Một chương trình duy trì \(k\) bảng băm ngẫu nhiên. Gọi \(A_i\) là biến cố bảng thứ \(i\) có độ dài chuỗi va chạm vượt ngưỡng. Nếu mỗi xác suất bị chặn bởi \(\delta_i\), xác suất có ít nhất một bảng vượt ngưỡng không quá tổng \(\sum_i\delta_i\).

### Nhiều cặp cần kiểm tra

Một thuật toán so sánh \(n\) phần tử theo từng cặp. Có tối đa \(n(n-1)/2\) cặp. Nếu mỗi cặp có xác suất xảy ra một loại sai lệch không quá \(p\), xác suất có ít nhất một cặp sai lệch bị chặn bởi:

\[
\binom{n}{2}p.
\]

Nếu cần tổng xác suất không vượt \(\delta\), có thể đặt:

\[
p\le\frac{\delta}{\binom{n}{2}}.
\]

Số lượng biến cố có thể tăng theo \(n^2\), vì thế ngân sách xác suất cho từng cặp phải giảm tương ứng.

## 14. Quy trình áp dụng union bound

Khi cần chặn xác suất ít nhất một sự cố, hãy thực hiện:

1. **Định nghĩa sự kiện xấu toàn cục.** Viết rõ điều gì được coi là thất bại của hệ thống hoặc thuật toán.
2. **Tách thành các biến cố con.** Chọn \(A_i\) sao cho sự cố toàn cục là hợp của chúng hoặc được bao hàm trong hợp đó.
3. **Kiểm tra tính bao phủ.** Chứng minh rằng nếu sự cố toàn cục xảy ra thì ít nhất một \(A_i\) xảy ra.
4. **Chặn từng xác suất.** Tìm \(\delta_i\) sao cho \(\Pr[A_i]\le\delta_i\).
5. **Cộng các ngân sách.** Dùng \(\Pr[\cup_i A_i]\le\sum_i\delta_i\).
6. **Lấy phần bù nếu cần.** Suy ra xác suất tất cả điều kiện mong muốn cùng đúng ít nhất \(1-\sum_i\delta_i\).
7. **Kiểm tra độ hữu ích.** Nếu tổng vượt 1 hoặc quá lớn, cận có thể tầm thường; hãy tìm thông tin về giao, tính rời nhau hoặc cấu trúc phụ thuộc.
8. **Nêu rõ giả định.** Không thêm giả định độc lập nếu chứng minh không cần, và không dùng cận có điều kiện khi chỉ chứng minh được cận vô điều kiện.

## 15. Những lỗi thường gặp

**Cho rằng phải có độc lập mới dùng được union bound.** Đây là bất đẳng thức không cần độc lập. Nó đúng cho mọi họ biến cố trong cùng không gian xác suất.

**Coi tổng xác suất riêng là xác suất hợp chính xác.** Tổng chỉ là cận trên nói chung. Dấu bằng có thể xảy ra với các biến cố đôi một rời nhau, nhưng không phải mọi trường hợp.

**Quên giới hạn xác suất tối đa bằng 1.** Nếu tổng xác suất riêng lớn hơn 1, cận hợp không cung cấp thông tin tốt hơn 1.

**Dùng tích xác suất phần bù khi chưa có độc lập.** Công thức tích đòi hỏi điều kiện độc lập phù hợp. Union bound chỉ cần cận riêng.

**Chọn các biến cố con không bao phủ hết lỗi toàn cục.** Trước khi cộng xác suất, phải chứng minh mọi trường hợp lỗi đều nằm trong ít nhất một biến cố đã định nghĩa.

**Dùng cận xác suất vô điều kiện cho một bước thích nghi mà không kiểm tra lịch sử.** Nếu chứng minh dựa trên trạng thái trước đó, cần xác định cận có điều kiện đúng với mọi lịch sử liên quan rồi mới lấy kỳ vọng.

**Không phân bổ ngân sách theo số biến cố.** Khi số truy vấn hoặc số bước tăng, tổng xác suất có thể tăng theo. Muốn giữ một bảo đảm toàn cục, cần chia ngân sách sao cho tổng không vượt \(\delta\).

**Nhầm xác suất mọi bước thành công với xác suất từng bước thành công.** Cận riêng cho mỗi bước không tự động là cận cho toàn bộ quy trình; cần áp dụng union bound cho biến cố thất bại hợp.

## 16. Bài tập tự kiểm tra

### Bài 1. Ba biến cố phụ thuộc

Cho ba biến cố có xác suất lần lượt là 0,1; 0,2 và 0,05. Không biết quan hệ phụ thuộc giữa chúng. Hãy chặn xác suất có ít nhất một biến cố xảy ra.

**Gợi ý:** Cộng ba xác suất rồi lấy min với 1.

### Bài 2. Nhiều vòng thuật toán

Một thuật toán có 50 vòng. Mỗi vòng có xác suất lỗi không vượt \(10^{-4}\). Hãy chặn xác suất có ít nhất một vòng lỗi và suy ra cận dưới cho xác suất tất cả vòng đều đúng.

**Gợi ý:** Áp dụng union bound rồi lấy xác suất phần bù.

### Bài 3. Phân bổ ngân sách

Một hệ thống có 4 thành phần cần xác suất lỗi toàn cục không vượt \(0{,}01\). Hãy đưa ra một cách phân bổ ngân sách đều và một cách phân bổ không đều nhưng vẫn hợp lệ.

**Gợi ý:** Chỉ cần tổng các \(\delta_i\) không vượt \(0{,}01\).

### Bài 4. Biến cố trùng nhau

Giả sử \(A_1=A_2=A_3\) và xác suất của biến cố chung là 0,2. Tính xác suất hợp chính xác và cận union bound. Vì sao cận bị lỏng?

**Gợi ý:** Cùng một vùng kết quả bị tính ba lần trong tổng xác suất riêng.

### Bài 5. Quy trình thích nghi

Ở bước \(i\), thuật toán chọn hành động dựa trên toàn bộ lịch sử trước đó. Nếu với mọi lịch sử, xác suất bước \(i\) thất bại không vượt \(\delta_i\), hãy giải thích vì sao xác suất có ít nhất một bước thất bại vẫn không vượt \(\sum_i\delta_i\).

**Gợi ý:** Dùng kỳ vọng của xác suất có điều kiện để suy ra cận vô điều kiện cho từng bước, rồi áp dụng union bound.

## 17. Kết luận

Bất đẳng thức hợp cho phép chặn xác suất xảy ra ít nhất một trong nhiều biến cố bằng tổng xác suất riêng. Nó không yêu cầu các biến cố độc lập, vì chứng minh chỉ dựa trên tính chất của hợp hoặc biến chỉ thị và tính tuyến tính của kỳ vọng.

Trong phân tích thuật toán, công cụ này giúp ghép nhiều cận lỗi cục bộ thành một bảo đảm toàn cục: phân bổ ngân sách \(\delta_i\), chứng minh từng biến cố có xác suất không vượt ngân sách rồi cộng chúng lại. Cận có thể lỏng khi các biến cố chồng lấn nhiều, nhưng là lựa chọn đơn giản và an toàn khi quan hệ phụ thuộc khó mô tả. Luôn xác định đúng tập biến cố bao phủ lỗi, nêu rõ nguồn xác suất và kiểm tra tổng ngân sách trước khi kết luận.
