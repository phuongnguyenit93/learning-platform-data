# Khuếch đại xác suất thành công bằng lặp độc lập

Thuật toán ngẫu nhiên có thể đúng với xác suất cao nhưng không bảo đảm thành công trong mọi lần chạy. Một cách phổ biến để tăng độ tin cậy là chạy thuật toán nhiều lần với các lựa chọn ngẫu nhiên độc lập rồi kết hợp kết quả.

Cách kết hợp phụ thuộc vào loại sai số. Nếu có thể kiểm chứng một kết quả thành công, chỉ cần lặp cho đến khi tìm được kết quả đã kiểm chứng hoặc hết ngân sách. Nếu thuật toán có thể trả lời sai theo cả hai hướng, có thể chạy số lần lẻ và lấy đa số. Nếu thuật toán chỉ có một phía sai, phép OR hoặc AND giữa các lần chạy có thể làm xác suất sai giảm theo hàm mũ.

Khuếch đại không miễn phí. Chạy \(r\) lần thường nhân thời gian tuần tự lên khoảng \(r\) lần; chạy song song cần thêm tài nguyên; và các công thức xác suất chỉ đúng khi những lần chạy độc lập theo mô hình đã nêu. Bài học này xây dựng các công thức, cách chọn số lần lặp, ví dụ và những điều kiện cần kiểm tra.

## 1. Mô hình xác suất của một lần chạy

Giả sử thuật toán ngẫu nhiên \(A\) nhận đầu vào cố định \(x\). Kết quả chạy phụ thuộc vào các bit ngẫu nhiên mà thuật toán sử dụng. Gọi:

\[
p=P(A\text{ thành công trên }x)
\]

và:

\[
q=1-p
\]

là xác suất thất bại trong một lần chạy.

Một bảo đảm hữu ích thường có dạng: với mọi đầu vào hợp lệ \(x\), thuật toán thành công với xác suất ít nhất \(p_0\):

\[
P(A\text{ thành công trên }x)\geq p_0
\]

Ở đây \(p_0\) là cận dưới xác suất thành công, không nhất thiết là xác suất chính xác cho mọi đầu vào. Khi khuếch đại, ta dùng cận \(p_0\) để bảo đảm kết quả đồng đều trên toàn bộ miền đầu vào.

Cần phân biệt:

- **Một lần chạy:** có xác suất thành công \(p\) và thất bại \(1-p\).
- **Nhiều lần chạy độc lập:** mỗi lần sử dụng nguồn bit ngẫu nhiên độc lập, dù cùng nhận một đầu vào.
- **Lặp lại có tương quan:** các lần chạy dùng chung trạng thái hoặc lựa chọn ngẫu nhiên phụ thuộc nhau; khi đó không thể tự động nhân các xác suất thất bại.

Đầu vào có thể được giữ cố định. Tính độc lập cần có là độc lập giữa các lựa chọn ngẫu nhiên trong các lần chạy.

## 2. Lặp độc lập và xác suất có ít nhất một lần thành công

Giả sử mỗi lần chạy thành công với xác suất ít nhất \(p\), và các lần chạy độc lập. Chạy thuật toán \(r\) lần. Sự kiện không có lần nào thành công xảy ra khi cả \(r\) lần đều thất bại.

Xác suất tất cả đều thất bại:

\[
P(\text{mọi lần đều thất bại})=(1-p)^r
\]

Do đó xác suất có ít nhất một lần thành công:

\[
\boxed{P(\text{ít nhất một lần thành công})=1-(1-p)^r}
\]

Nếu mỗi lần có xác suất thành công khác nhau \(p_i\), nhưng vẫn độc lập, công thức tổng quát là:

\[
P(\text{ít nhất một lần thành công})
=1-\prod_{i=1}^{r}(1-p_i)
\]

Nếu mọi \(p_i\geq p_0\), ta có cận dưới:

\[
P(\text{ít nhất một lần thành công})
\geq1-(1-p_0)^r
\]

Xác suất thành công tăng khi \(r\) tăng. Tuy nhiên, nếu \(p=0\), lặp bao nhiêu lần cũng không giúp ích; thuật toán cần có xác suất thành công dương trên các đầu vào đang xét.

## 3. Tính số lần lặp để đạt xác suất mục tiêu

Giả sử muốn xác suất thất bại sau khi lặp không vượt quá \(\delta\), với \(0<\delta<1\). Ta cần:

\[
(1-p)^r\leq\delta
\]

Lấy logarit hai vế:

\[
r\ln(1-p)\leq\ln\delta
\]

Vì \(\ln(1-p)<0\), khi chia hai vế phải đổi chiều bất đẳng thức:

\[
r\geq\frac{\ln\delta}{\ln(1-p)}
\]

Số lần lặp nguyên nhỏ nhất thỏa yêu cầu là:

\[
\boxed{
r=\left\lceil\frac{\ln\delta}{\ln(1-p)}\right\rceil
}
\]

Công thức này áp dụng khi \(0<p<1\). Nếu \(p=1\), một lần chạy đã chắc chắn thành công; nếu \(p=0\), không có số lần lặp hữu hạn nào tạo được bảo đảm thành công dương.

Nếu chỉ biết xác suất thành công ít nhất \(p_0\), thay \(p\) bằng \(p_0\) để có bảo đảm an toàn.

Với \(p\) nhỏ, dùng xấp xỉ \(\ln(1-p)\approx-p\), ta có:

\[
r\approx\frac{\ln(1/\delta)}{p}
\]

Điều này cho thấy số lần lặp tăng tuyến tính theo \(1/p\), nhưng chỉ tăng logarithmic theo mức độ nghiêm ngặt của xác suất thất bại mục tiêu.

### 3.1. Ví dụ tính số lần lặp

Giả sử một thuật toán có xác suất thành công ít nhất \(p=0.8\) trong mỗi lần chạy. Muốn xác suất thất bại sau cùng không quá \(0.001\):

\[
r\geq\frac{\ln(0.001)}{\ln(0.2)}
\approx4.29
\]

Vì số lần chạy phải là số nguyên:

\[
r=5
\]

Xác suất thất bại khi chạy 5 lần:

\[
0.2^5=0.00032
\]

Vì vậy xác suất có ít nhất một lần thành công là:

\[
1-0.00032=0.99968
\]

tức ít nhất \(99.968\%\).

## 4. Lặp cho đến khi có kết quả được kiểm chứng

Nếu thuật toán sinh ra một ứng viên và có bộ kiểm tra xác định ứng viên đó đúng hay không, có thể chạy lại cho đến khi tìm được ứng viên hợp lệ.

Ví dụ, thuật toán tìm một nhân chứng thỏa điều kiện \(V(x,y)\). Mỗi lần chạy sinh một \(y\); bộ kiểm tra tính \(V(x,y)\). Nếu đúng, trả về \(y\); nếu sai, chạy lại.

Pseudocode:

    function repeatUntilVerified(input, maxRuns):
        for run = 1 to maxRuns:
            candidate = randomizedCandidate(input)

            if verify(input, candidate):
                return candidate

        return FAILURE

Nếu mỗi lần sinh được ứng viên đúng với xác suất ít nhất \(p\), và bộ kiểm tra không chấp nhận ứng viên sai, xác suất không tìm được ứng viên trong \(r\) lần không vượt quá:

\[
(1-p)^r
\]

Nếu không giới hạn số lần chạy và mỗi lần độc lập với xác suất thành công ít nhất \(p>0\), số lần chạy có phân bố hình học. Số lần chạy kỳ vọng không vượt quá:

\[
\mathbb E[R]\leq\frac1p
\]

Tuy vậy, thời gian chạy worst-case không bị chặn: có thể gặp một chuỗi thất bại dài bất kỳ trước khi thành công. Trong hệ thống có deadline, cần đặt giới hạn số lần chạy và trả trạng thái chưa tìm được khi hết ngân sách.

**Điều kiện quan trọng:** phải có cách kiểm chứng kết quả thành công. Nếu thuật toán không thể tự phân biệt ứng viên đúng và sai, không thể chỉ lặp rồi dừng ở lần đầu có vẻ tốt.

## 5. Khuếch đại thuật toán Monte Carlo hai phía bằng biểu quyết đa số

Một thuật toán Monte Carlo hai phía có thể trả lời sai theo cả hai hướng. Giả sử mỗi lần chạy độc lập trả lời đúng với xác suất ít nhất:

\[
p\geq\frac12+\gamma
\]

trong đó \(\gamma>0\) là khoảng cách so với ngưỡng \(1/2\).

Chạy thuật toán \(r\) lần, với \(r\) lẻ, rồi chọn câu trả lời xuất hiện nhiều hơn một nửa số lần. Vì câu trả lời đúng có xác suất lớn hơn \(1/2\), số phiếu đúng có xu hướng vượt quá một nửa khi \(r\) tăng.

Pseudocode:

    function majorityAmplify(input, r):
        yesVotes = 0
        noVotes = 0

        repeat r times:
            answer = randomizedDecision(input)

            if answer == YES:
                yesVotes++
            else:
                noVotes++

        if yesVotes > noVotes:
            return YES
        else:
            return NO

Với \(r\) lẻ, không có hòa phiếu. Nếu \(r\) chẵn, cần quy định cách xử lý hòa; chọn \(r\) lẻ giúp phân tích đơn giản hơn.

### 5.1. Ví dụ trực quan

Giả sử mỗi lần chạy trả lời đúng với xác suất \(2/3\), độc lập. Khi chạy 1 lần, xác suất đúng là \(2/3\). Khi chạy 3 lần và lấy đa số, thuật toán chỉ sai nếu có ít nhất 2 lần trả lời sai.

Nếu xác suất sai mỗi lần là \(1/3\):

\[
\begin{aligned}
P(\text{đa số sai})
&=\binom32\left(\frac13\right)^2\left(\frac23\right)
+\binom33\left(\frac13\right)^3\\
&=\frac{7}{27}
\end{aligned}
\]

Xác suất sai giảm từ \(1/3=9/27\) xuống \(7/27\). Khi tăng số lần lặp, xác suất đa số sai tiếp tục giảm theo hàm mũ.

## 6. Cận Chernoff–Hoeffding cho biểu quyết đa số

Giả sử mỗi lần chạy độc lập và xác suất sai không vượt quá \(\varepsilon<1/2\). Đặt biến chỉ thị:

\[
X_i=
\begin{cases}
1,&\text{lần chạy thứ }i\text{ trả lời sai}\\
0,&\text{lần chạy thứ }i\text{ trả lời đúng}
\end{cases}
\]

Tổng số lần trả lời sai là:

\[
X=\sum_{i=1}^{r}X_i
\]

Kỳ vọng thỏa:

\[
\mathbb E[X]\leq r\varepsilon
\]

Với \(r\) lẻ, biểu quyết đa số sai khi \(X\geq(r+1)/2\), và do đó cũng nằm trong sự kiện \(X\geq r/2\). Bất đẳng thức Hoeffding cho:

\[
P\left(X\geq\frac r2\right)
\leq
\exp\left(-2r\left(\frac12-\varepsilon\right)^2\right)
\]

Viết lại:

\[
\boxed{
P(\text{đa số sai})
\leq
\exp\left(-\frac{r(1-2\varepsilon)^2}{2}\right)
}
\]

Muốn xác suất sai không vượt quá \(\delta\), chỉ cần chọn:

\[
\boxed{
r\geq
\frac{2\ln(1/\delta)}{(1-2\varepsilon)^2}
}
\]

Sau đó làm tròn lên thành một số nguyên lẻ.

Cận này cho thấy:

- \(\varepsilon\) càng nhỏ, số lần lặp cần thiết càng ít.
- \(\varepsilon\) càng gần \(1/2\), cần nhiều lần lặp hơn.
- Muốn giảm xác suất sai từ một hằng số xuống \(\delta\), số lần lặp tăng theo \(O(\log(1/\delta))\).

Ví dụ, nếu \(\varepsilon=1/3\) và muốn \(\delta=0.01\), cận Hoeffding yêu cầu:

\[
r\geq18\ln(100)\approx82.9
\]

Chọn \(r=83\), ta có bảo đảm xác suất sai không quá \(0.01\). Đây là cận đủ dùng, có thể lớn hơn số lần lặp tối thiểu nếu tính chính xác tổng nhị thức.

## 7. Tính xác suất đa số sai chính xác

Nếu xác suất sai mỗi lần đúng bằng \(\varepsilon\), các lần chạy độc lập và \(r\) lẻ, số lần sai có phân bố nhị thức:

\[
X\sim\operatorname{Binomial}(r,\varepsilon)
\]

Đa số sai khi có ít nhất \((r+1)/2\) lần sai. Do đó:

\[
P(\text{đa số sai})
=
\sum_{j=(r+1)/2}^{r}
\binom rj\varepsilon^j(1-\varepsilon)^{r-j}
\]

Công thức này cho xác suất chính xác dưới giả định các lần chạy có cùng xác suất sai \(\varepsilon\). Cận Hoeffding thường dễ sử dụng hơn vì chỉ cần biết xác suất sai bị chặn trên.

Không nên nhầm công thức nhị thức chính xác với cận Hoeffding. Nếu xác suất sai của mỗi lần khác nhau nhưng đều không vượt quá \(\varepsilon\), công thức nhị thức với một \(\varepsilon\) chung có thể không còn là biểu thức xác suất chính xác; cận tập trung vẫn có thể áp dụng khi các biến độc lập và bị chặn.

## 8. Khuếch đại thuật toán có sai số một phía

Một số thuật toán Monte Carlo chỉ có thể sai theo một hướng. Khi đó biểu quyết đa số không phải lúc nào cũng là cách đơn giản nhất.

### 8.1. Chỉ có thể bỏ sót đáp án đúng

Giả sử:

- Nếu đáp án đúng là NO, thuật toán luôn trả NO.
- Nếu đáp án đúng là YES, một lần chạy trả YES với xác suất ít nhất \(1-\varepsilon\), và có thể trả NO sai với xác suất tối đa \(\varepsilon\).

Chạy độc lập \(r\) lần và trả YES nếu **có ít nhất một lần** trả YES. Nếu đầu vào thực sự là NO, không lần nào có thể trả YES sai. Nếu đầu vào là YES, thuật toán chỉ thất bại khi cả \(r\) lần đều bỏ sót:

\[
P(\text{sai})\leq\varepsilon^r
\]

Đây là phép khuếch đại bằng OR.

### 8.2. Chỉ có thể chấp nhận nhầm đáp án sai

Giả sử:

- Nếu đáp án đúng là YES, thuật toán luôn trả YES.
- Nếu đáp án đúng là NO, một lần chạy có thể trả YES sai với xác suất tối đa \(\varepsilon\).

Chạy độc lập \(r\) lần và chỉ trả YES nếu **tất cả các lần** đều trả YES. Nếu đầu vào là YES, mọi lần đều trả YES. Nếu đầu vào là NO, để bị chấp nhận nhầm, cả \(r\) lần đều phải mắc cùng loại lỗi:

\[
P(\text{sai})\leq\varepsilon^r
\]

Đây là phép khuếch đại bằng AND.

Phải xác định rõ phía sai của thuật toán trước khi chọn OR hay AND. Dùng sai quy tắc kết hợp có thể làm xác suất lỗi tăng lên thay vì giảm xuống.

## 9. Khuếch đại chất lượng của một ước lượng

Không phải thuật toán ngẫu nhiên nào cũng trả lời YES/NO. Có thuật toán trả về một giá trị ước lượng, chẳng hạn trung bình, số lượng hoặc giá trị tối ưu gần đúng.

Giả sử mỗi lần chạy trả về \(\widehat{\theta}\), và:

\[
P(|\widehat{\theta}-\theta|\leq\tau)\geq\frac23
\]

Ta chạy độc lập \(r\) lần, thu được \(\widehat{\theta}_1,\ldots,\widehat{\theta}_r\), rồi lấy trung vị:

\[
\widehat{\theta}_{\mathrm{med}}
=\operatorname{median}(\widehat{\theta}_1,\ldots,\widehat{\theta}_r)
\]

Nếu hơn một nửa các ước lượng nằm trong đoạn \([\theta-\tau,\theta+\tau]\), trung vị cũng nằm trong đoạn đó. Vì xác suất một lần ước lượng nằm ngoài đoạn không quá \(1/3\), cận Hoeffding cho thấy xác suất trung vị nằm ngoài đoạn giảm theo hàm mũ theo \(r\).

Cách này hữu ích khi một số lần chạy có thể tạo ra ngoại lệ rất lớn. Trung vị ít bị ảnh hưởng bởi một vài kết quả lệch mạnh hơn so với trung bình cộng.

## 10. Lặp độc lập không đồng nghĩa dùng lại cùng seed

Các công thức khuếch đại dựa trên giả định độc lập. Nếu mọi lần chạy dùng cùng seed, cùng chuỗi bit ngẫu nhiên hoặc cùng trạng thái bộ sinh, các lần chạy có thể lặp lại đúng cùng một hành vi.

Ví dụ, nếu một lần chạy thất bại với seed \(s\), việc chạy lại cùng đầu vào và cùng seed \(s\) có thể thất bại y hệt. Xác suất thất bại sau \(r\) lần khi đó không phải \((1-p)^r\).

Để tạo các lần chạy độc lập theo mô hình:

- Dùng các luồng bit ngẫu nhiên độc lập hoặc cơ chế tách luồng có bảo đảm phù hợp.
- Không sao chép nguyên trạng trạng thái PRNG giữa các worker.
- Giữ đầu vào nhất quán nếu chứng minh giả định cùng một đầu vào.
- Tránh chia sẻ trạng thái thay đổi làm lựa chọn ngẫu nhiên giữa các lần chạy phụ thuộc nhau.
- Ghi lại seed hoặc mã định danh luồng ngẫu nhiên để tái lập thí nghiệm.

Một PRNG xác định với seed khác nhau không tự động là các biến ngẫu nhiên độc lập về mặt toán học. Trong thực nghiệm, chất lượng của bộ sinh và cách tách luồng là một phần của giả định triển khai.

## 11. Chi phí thời gian và bộ nhớ khi khuếch đại

Giả sử một lần chạy tốn thời gian \(T(n)\) và bộ nhớ phụ \(S(n)\).

### Chạy tuần tự

Nếu chạy \(r\) lần tuần tự, thời gian tối đa theo số lần chạy là:

\[
T_{\mathrm{seq}}(n)=O(rT(n))
\]

Nếu có thể tái sử dụng bộ nhớ cho từng lần chạy, bộ nhớ phụ có thể vẫn là \(O(S(n))\), cộng với phần lưu kết quả hoặc bộ đếm.

### Chạy song song

Nếu chạy đồng thời trên \(r\) worker độc lập, thời gian lý tưởng có thể gần \(O(T(n))\), nhưng tổng công việc vẫn là \(O(rT(n))\). Bộ nhớ có thể tăng đến \(O(rS(n))\), chưa kể chi phí tạo worker, đồng bộ và tổng hợp kết quả.

Nếu chỉ có \(P<r\) bộ xử lý, cần chia các lần chạy thành nhiều đợt. Thời gian lý tưởng ít nhất phụ thuộc vào:

\[
\max\left(\frac{rT(n)}{P},T(n)\right)
\]

và còn có chi phí lập lịch, truyền dữ liệu và đồng bộ.

Khuếch đại xác suất giảm rủi ro sai, nhưng tiêu thụ thêm tài nguyên. Cần chọn giữa chạy tuần tự và song song theo ngân sách thời gian, bộ nhớ và số bộ xử lý.

## 12. Ví dụ: khuếch đại kiểm tra nguyên tố có sai số một phía

Một kiểm tra nguyên tố ngẫu nhiên kiểu Miller–Rabin cho số lẻ \(N>2\) có tính chất: nếu \(N\) là số nguyên tố, nó luôn vượt qua kiểm tra; nếu \(N\) là hợp số lẻ, một cơ sở ngẫu nhiên có thể là “nhân chứng giả” và làm hợp số vượt qua một vòng kiểm tra với xác suất không quá \(1/4\), dưới cách chọn cơ sở chuẩn.

Nếu chạy \(r\) vòng với các cơ sở độc lập:

- Số nguyên tố luôn vượt qua tất cả các vòng.
- Hợp số chỉ bị kết luận nhầm là “có khả năng nguyên tố” nếu cả \(r\) vòng đều không phát hiện tính hợp số.

Do đó xác suất chấp nhận nhầm một hợp số bị chặn bởi:

\[
P(\text{false positive})\leq\left(\frac14\right)^r
\]

Với \(r=10\):

\[
\left(\frac14\right)^{10}
=\frac1{1\,048\,576}
\]

Kết luận này là bảo đảm xác suất theo lựa chọn cơ sở ngẫu nhiên, không phải chứng minh số đó chắc chắn nguyên tố. Khi một vòng phát hiện nhân chứng hợp số, có thể kết luận hợp số; khi tất cả vòng đều vượt qua, kết quả vẫn là “có khả năng nguyên tố” với xác suất sai được chặn như trên.

## 13. Chọn chiến lược khuếch đại

| Đặc điểm của thuật toán một lần chạy | Cách kết hợp | Xác suất lỗi sau r lần |
|---|---|---|
| Có thể kiểm chứng ứng viên đúng, xác suất sinh ứng viên đúng ít nhất p | Lặp và dừng khi kiểm chứng thành công | \((1-p)^r\) khi giới hạn r lần |
| Chỉ có thể trả lời sai từ YES thành NO | OR: chấp nhận YES nếu có một lần YES | \(\varepsilon^r\) |
| Chỉ có thể trả lời sai từ NO thành YES | AND: chấp nhận YES khi tất cả lần đều YES | \(\varepsilon^r\) |
| Có thể sai theo cả hai hướng, xác suất sai mỗi lần dưới \(\varepsilon<1/2\) | Lấy đa số với r lẻ | Không quá \(\exp(-r(1-2\varepsilon)^2/2)\) |
| Ước lượng số thực đúng trong sai số \(\tau\) với xác suất ít nhất \(2/3\) | Lấy trung vị của r ước lượng | Giảm theo hàm mũ theo r |

Bảng chỉ áp dụng khi các lần chạy độc lập và điều kiện về khả năng kiểm chứng hoặc loại sai số được thỏa mãn. Nếu một lần chạy có thể trả nhiều đáp án đúng khác nhau, không nên bỏ phiếu theo chuỗi đầu ra nguyên văn; cần kiểm tra tính hợp lệ hoặc biểu quyết trên một thuộc tính có ý nghĩa.

## 14. Những lỗi thường gặp

**Nhân xác suất thất bại khi các lần chạy không độc lập.** Công thức \((1-p)^r\) chỉ dùng được khi các sự kiện thất bại độc lập. Chạy lại cùng seed có thể không tạo thêm cơ hội mới.

**Dùng “ít nhất một kết quả” khi không kiểm chứng được kết quả.** Nếu thuật toán có thể trả ứng viên sai mà không có bộ xác minh, lấy ứng viên đầu tiên không bảo đảm đúng.

**Dùng đa số khi xác suất đúng không vượt quá một nửa.** Nếu mỗi lần đúng chỉ với xác suất \(1/2\), biểu quyết không cải thiện; nếu thấp hơn \(1/2\), cần biết cách đảo nhãn hoặc thay đổi thuật toán.

**Bỏ qua hướng sai của thuật toán một phía.** OR và AND có tác dụng khác nhau. Kết hợp sai có thể làm tăng xác suất lỗi.

**Dùng cận Hoeffding như xác suất chính xác.** Đây là cận trên đủ dùng; xác suất nhị thức chính xác có thể nhỏ hơn.

**Quên chi phí của số lần lặp.** Giảm xác suất sai bằng cách tăng \(r\) đồng thời tăng thời gian và có thể tăng bộ nhớ.

**Nhầm xác suất đúng của một lần chạy với xác suất đúng của cả hệ thống.** Cần xác định hệ thống lấy kết quả bằng OR, AND, đa số hay bộ xác minh.

**Cho rằng tăng số lần chạy luôn cứu được thuật toán.** Nếu xác suất thành công bằng 0 trên một đầu vào hoặc các lần chạy bị phụ thuộc hoàn toàn, lặp không tạo bảo đảm mới.

**Không xét nhiều truy vấn hoặc nhiều lần gọi.** Nếu một hệ thống thực hiện \(m\) tác vụ xác suất, cần phân bổ ngân sách lỗi cho toàn hệ thống; xác suất mỗi tác vụ nhỏ chưa chắc đủ để xác suất có ít nhất một lỗi của toàn hệ thống nhỏ.

## 15. Phân bổ ngân sách lỗi cho nhiều lần sử dụng

Giả sử một hệ thống thực hiện \(m\) phép tính ngẫu nhiên, và mỗi phép tính có xác suất lỗi không vượt quá \(\delta_i\). Theo bất đẳng thức hợp:

\[
P(\text{có ít nhất một phép tính sai})
\leq\sum_{i=1}^{m}\delta_i
\]

Nếu muốn xác suất có bất kỳ lỗi nào trong toàn hệ thống không vượt quá \(\Delta\), một lựa chọn đơn giản là cấp ngân sách đồng đều:

\[
\delta_i=\frac{\Delta}{m}
\]

Khi đó tổng xác suất lỗi không vượt quá \(\Delta\), không cần giả định các phép tính độc lập.

Điều này quan trọng khi một thuật toán được lặp nhiều lần trong một dịch vụ. Bảo đảm sai số cho một truy vấn không tự động là bảo đảm cho hàng triệu truy vấn; cần phân bổ ngân sách lỗi ở cấp hệ thống.

## 16. Quy trình khuếch đại xác suất thành công

1. **Xác định sự kiện thành công.** Nêu rõ một lần chạy được xem là đúng hoặc thành công khi nào.
2. **Xác định xác suất cơ sở.** Tìm cận dưới \(p_0\) cho xác suất thành công hoặc cận trên \(\varepsilon\) cho xác suất sai.
3. **Kiểm tra loại sai số.** Thuật toán có sai hai phía, một phía hay trả về ứng viên có thể kiểm chứng?
4. **Kiểm tra độc lập.** Xác nhận mỗi lần chạy sử dụng lựa chọn ngẫu nhiên độc lập trên cùng đầu vào cần xét.
5. **Chọn quy tắc kết hợp.** Dùng OR, AND, đa số, trung vị hoặc bộ xác minh phù hợp.
6. **Đặt mục tiêu lỗi.** Chọn xác suất lỗi tối đa \(\delta\) cho một lần gọi hoặc toàn hệ thống.
7. **Tính số lần lặp.** Dùng công thức xác suất ít nhất một thành công hoặc cận Hoeffding cho đa số.
8. **Làm tròn và xử lý hòa.** Với đa số, chọn số lần lặp lẻ; ghi rõ cách xử lý nếu vẫn dùng số chẵn.
9. **Tính chi phí tài nguyên.** Ước lượng thời gian tuần tự, thời gian song song, bộ nhớ và chi phí tổng hợp.
10. **Kiểm tra bảo đảm cuối.** Phân biệt xác suất thành công, xác suất lỗi, expected runtime và worst-case runtime.

## 17. Bài tập tự luyện

1. Một thuật toán thành công với xác suất ít nhất \(0.7\) trong mỗi lần chạy độc lập. Tính xác suất có ít nhất một lần thành công sau 4 lần.
2. Muốn xác suất thất bại không quá \(10^{-6}\), cần lặp tối thiểu bao nhiêu lần nếu xác suất thành công mỗi lần là \(0.5\)?
3. Chứng minh công thức \(r\geq\ln(\delta)/\ln(1-p)\) từ yêu cầu xác suất thất bại không vượt quá \(\delta\).
4. Một thuật toán Monte Carlo có xác suất sai tối đa \(1/4\). Hãy viết biểu thức xác suất đa số sai khi chạy 5 lần độc lập.
5. Dùng cận Hoeffding để tính số lần lặp lẻ đủ làm xác suất sai nhỏ hơn \(0.001\) nếu mỗi lần sai không quá \(1/3\).
6. Một thuật toán chỉ có thể trả lời NO sai trên đầu vào YES. Vì sao quy tắc OR làm giảm xác suất lỗi?
7. Một thuật toán chỉ có thể trả lời YES sai trên đầu vào NO. Vì sao cần quy tắc AND?
8. Một thuật toán sinh ứng viên đúng với xác suất \(p\) và có bộ kiểm tra không chấp nhận ứng viên sai. Tính số lần chạy kỳ vọng nếu lặp đến khi kiểm chứng thành công.
9. Một hệ thống thực hiện 100.000 truy vấn, muốn xác suất có bất kỳ lỗi nào dưới \(0.01\). Nếu phân bổ ngân sách đồng đều, mỗi truy vấn được phép có xác suất lỗi tối đa bao nhiêu?
10. Vì sao chạy cùng thuật toán với cùng seed nhiều lần không chứng minh được xác suất lỗi giảm theo hàm mũ?

Khuếch đại xác suất dựa trên việc tạo thêm những lần thử độc lập và kết hợp kết quả theo đúng loại sai số. Lặp cho đến khi có ứng viên được kiểm chứng, biểu quyết đa số cho sai số hai phía, và OR/AND cho sai số một phía có những công thức khác nhau. Số lần lặp cần thiết tăng logarithmic theo mức giảm xác suất lỗi, nhưng thời gian và tài nguyên tăng theo số lần thử. Mọi bảo đảm đều phải nêu rõ xác suất cơ sở, tính độc lập, quy tắc kết hợp và phạm vi đầu vào.
