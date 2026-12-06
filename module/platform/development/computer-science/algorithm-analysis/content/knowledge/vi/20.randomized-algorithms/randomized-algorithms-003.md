# Monte Carlo: giới hạn tài nguyên và xác suất sai

*Chương: Thuật toán ngẫu nhiên*

Một thuật toán ngẫu nhiên có thể dùng các bit ngẫu nhiên để chọn mẫu, chọn pivot, lấy dấu vân tay hoặc quyết định nhánh xử lý. Kết quả của một lần chạy vì thế có thể khác nhau dù đầu vào giống nhau. Với thuật toán **Monte Carlo**, ta đặt một giới hạn tài nguyên rõ ràng, chẳng hạn số vòng lặp, số phép kiểm tra hoặc thời gian chạy, rồi chấp nhận rằng kết quả có thể sai với một xác suất được kiểm soát.

Một bảo đảm Monte Carlo thường có dạng: với mọi đầu vào hợp lệ kích thước \(n\), thuật toán dùng không quá \(R(n,\delta)\) tài nguyên và xác suất trả lời sai không vượt \(\delta\). Giới hạn tài nguyên và xác suất sai là hai phần riêng của đặc tả. Tăng số lần lấy mẫu thường làm xác suất sai giảm, nhưng đồng thời làm thời gian và đôi khi cả bộ nhớ tăng.

Một số thuật toán có **sai số một phía**: một loại kết luận luôn đúng, còn loại kia có thể sai với xác suất nhỏ. Thuật toán khác có **sai số hai phía**, trong đó cả kết quả dương và âm đều có thể sai. Khi các lần thử độc lập, ta có thể khuếch đại độ tin cậy bằng cách lặp lại và kết hợp kết quả. Công thức hợp xác suất (union bound) giúp phân bổ ngân sách sai số khi một chương trình gọi nhiều phép thử ngẫu nhiên.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Chủ đề Monte Carlo nối phân tích xác suất với giới hạn thời gian, bộ nhớ và mức tin cậy của kết quả.

## 1. Đặc trưng của thuật toán Monte Carlo

Thuật toán Monte Carlo có ba thành phần:

1. **Đầu vào:** dữ liệu mà thuật toán cần giải quyết.
2. **Nguồn ngẫu nhiên:** bit ngẫu nhiên, phép lấy mẫu hoặc lựa chọn ngẫu nhiên nội bộ.
3. **Ngân sách tài nguyên:** giới hạn số vòng, số phép kiểm tra, số mẫu, thời gian hoặc bộ nhớ.

Sau khi dùng hết ngân sách, thuật toán phải trả về kết quả theo quy tắc đã định. Kết quả có thể sai, nhưng xác suất sai phải được chặn.

Một đặc tả điển hình là:

\[
\Pr_R[A(x;R)\ne f(x)]\le\delta
\]

và:

\[
\operatorname{Resource}(A,x,R)\le B(n,\delta)
\]

với mọi đầu vào hợp lệ \(x\) có kích thước \(n\) và mọi chuỗi bit ngẫu nhiên \(R\) được phép. Ở đây:

- \(f(x)\) là đáp án đúng.
- \(A(x;R)\) là kết quả thuật toán khi dùng ngẫu nhiên \(R\).
- \(\delta\) là xác suất sai tối đa.
- \(B(n,\delta)\) là ngân sách tài nguyên.

Trong một số tài liệu, thời gian của Monte Carlo được mô tả là thời gian đa thức với xác suất sai bị chặn. Khi triển khai hệ thống, nên ghi rõ cận tài nguyên là worst-case trên mọi lựa chọn ngẫu nhiên hay chỉ là kỳ vọng. Một cận thời gian kỳ vọng không tự động tạo ra deadline cứng.

## 2. Giới hạn tài nguyên và xác suất sai là hai trục độc lập

Giả sử một thuật toán có thể lấy thêm mẫu để tăng độ tin cậy. Gọi \(r\) là số mẫu:

- Tăng \(r\) thường làm xác suất sai giảm.
- Thời gian thường tăng theo \(r\).
- Bộ nhớ có thể tăng theo \(r\) nếu lưu toàn bộ mẫu; nếu xử lý tuần tự và bỏ mẫu cũ, bộ nhớ có thể không đổi theo \(r\).

Ta có thể biểu diễn yêu cầu thiết kế bằng một cặp:

\[
(\text{ngân sách tài nguyên},\ \text{xác suất sai tối đa}).
\]

Ví dụ, một phép kiểm tra có thể yêu cầu:

\[
\Pr(\text{sai})\le10^{-6}
\]

và không dùng quá \(r\) lần đánh giá một biểu thức. Muốn chứng minh đặc tả, cần chỉ ra cả số lần đánh giá lẫn xác suất sai tương ứng.

Không nên chỉ nói “thuật toán rất đáng tin cậy” hoặc “chạy nhanh”. Hãy nêu giá trị \(\delta\), cách chọn số vòng và cận thời gian/bộ nhớ.

## 3. Sai số một phía và sai số hai phía

Giả sử bài toán quyết định có đáp án đúng là YES hoặc NO.

### 3.1. Sai số một phía

Với sai số một phía, một trong hai loại đầu vào luôn được xử lý đúng:

- **Không có false positive:** nếu thuật toán trả YES thì đáp án chắc chắn là YES; khi đáp án NO, thuật toán có thể trả YES nhầm với xác suất nhỏ.
- **Không có false negative:** nếu thuật toán trả NO thì đáp án chắc chắn là NO; khi đáp án YES, thuật toán có thể trả NO nhầm với xác suất nhỏ.

Tên gọi “một phía” chỉ rằng lỗi chỉ có thể xảy ra theo một hướng.

Ví dụ kiểm tra đồng nhất đa thức bằng cách lấy mẫu có thể có tính chất: nếu tìm được điểm mà đa thức khác 0, ta chắc chắn đa thức không phải đa thức 0; nếu mọi điểm lấy mẫu đều cho 0, ta có thể kết luận nhầm rằng đa thức đồng nhất bằng 0.

### 3.2. Sai số hai phía

Với sai số hai phía, thuật toán có thể trả lời sai trong cả hai trường hợp:

- Đầu vào YES có thể bị trả NO.
- Đầu vào NO có thể bị trả YES.

Ta thường đặt một cận chung:

\[
\Pr(\text{sai}\mid x)\le\varepsilon
\]

cho mọi đầu vào \(x\), hoặc nêu hai cận riêng cho false positive và false negative.

Khi lặp độc lập và lấy đa số, sai số hai phía có thể giảm nhanh. Tuy nhiên, phép kết hợp phải phù hợp với ngữ nghĩa của từng lần thử và phải có giả thiết độc lập.

## 4. Xác suất sai có điều kiện theo đầu vào

Một bảo đảm mạnh thường yêu cầu:

\[
\boxed{
\forall x\in\mathcal X_n,\quad
\Pr_R[A(x;R)\ne f(x)]\le\delta.
}
\]

Nghĩa là với từng đầu vào hợp lệ kích thước \(n\), xác suất sai theo ngẫu nhiên nội bộ đều không vượt \(\delta\).

Điều này khác với phát biểu trung bình theo một phân phối đầu vào \(X\):

\[
\Pr_{X,R}[A(X;R)\ne f(X)]\le\delta.
\]

Phát biểu thứ hai có thể che khuất một nhóm đầu vào khó nếu nhóm đó hiếm trong phân phối. Khi đặc tả thuật toán, cần nói rõ cận xác suất đúng cho mọi đầu vào cố định hay chỉ đúng trung bình theo một phân phối.

## 5. Khuếch đại độ tin cậy bằng lặp độc lập

Giả sử một phép thử có xác suất sai không vượt \(\varepsilon\), với \(0<\varepsilon<1\). Ta thực hiện \(r\) lần độc lập bằng các lựa chọn ngẫu nhiên mới.

Nếu chỉ chấp nhận kết quả khi mọi lần thử cùng cho một dấu hiệu nhất định, hoặc chỉ sai khi mọi lần thử đều bỏ sót, xác suất sai có thể giảm theo lũy thừa:

\[
\boxed{\Pr(\text{sai sau }r\text{ lần})\le\varepsilon^r.}
\]

Ví dụ, nếu mỗi lần có xác suất bỏ sót không quá \(1/4\), thì sau \(r\) lần độc lập:

\[
\Pr(\text{bỏ sót tất cả})\le\left(\frac14\right)^r.
\]

Để đạt xác suất sai không quá \(\delta\), chọn:

\[
\varepsilon^r\le\delta.
\]

Với \(0<\varepsilon<1\):

\[
\boxed{
r\ge\frac{\ln\delta}{\ln\varepsilon}.
}
\]

Vì \(\ln\varepsilon<0\), khi chia bất đẳng thức cần giữ đúng chiều; trong triển khai, lấy số nguyên làm tròn lên.

Lặp độc lập chỉ khuếch đại được cận theo cách trên nếu các lần thử thực sự dùng ngẫu nhiên độc lập và sự kiện sai tổng hợp có dạng đã phân tích. Lặp lại cùng một seed hoặc tái sử dụng cùng một mẫu có thể không làm giảm xác suất sai.

## 6. Kết hợp kết quả cho sai số một phía

Giả sử thuật toán có thể bỏ sót một trường hợp YES với xác suất tối đa \(\varepsilon\), nhưng không bao giờ trả YES sai khi đầu vào là NO.

Chạy \(r\) lần độc lập:

- Nếu bất kỳ lần nào phát hiện YES, trả YES.
- Chỉ trả NO nếu tất cả lần chạy đều trả NO.

Nếu đáp án thật là NO, mọi lần chạy đều trả NO nên kết quả chắc chắn đúng.

Nếu đáp án thật là YES, thuật toán chỉ sai khi cả \(r\) lần đều bỏ sót. Do độc lập:

\[
\Pr(\text{sai}\mid YES)\le\varepsilon^r.
\]

Đây là cách khuếch đại tự nhiên cho một phía lỗi kiểu “không phát hiện”.

Nếu lỗi một phía có hướng ngược lại, ta đổi quy tắc kết hợp: một kết quả NO chắc chắn có thể đủ để trả NO; chỉ trả YES khi tất cả lần thử không bác bỏ.

## 7. Kết hợp kết quả cho sai số hai phía

Giả sử mỗi lần chạy độc lập có xác suất sai không vượt \(\varepsilon<1/2\). Chạy số lần lẻ \(r\) và trả kết quả theo đa số.

Để đa số sai, phải có ít nhất \((r+1)/2\) lần chạy sai. Vì vậy:

\[
\Pr(\text{đa số sai})
\le
\sum_{j=\lceil r/2\rceil}^{r}
\binom rj\varepsilon^j(1-\varepsilon)^{r-j}.
\]

Đây là cận nhị thức khi mỗi lần thử có xác suất sai không vượt \(\varepsilon\) và độc lập.

Một cận đơn giản hơn từ bất đẳng thức Hoeffding là:

\[
\boxed{
\Pr(\text{đa số sai})
\le
\exp\left(-2r\left(\frac12-\varepsilon\right)^2\right).
}
\]

Nếu \(\varepsilon\le1/3\), ta có:

\[
\Pr(\text{đa số sai})\le e^{-r/18}.
\]

Do đó số lần lặp \(r=O(\log(1/\delta))\) đủ để giảm xác suất sai xuống \(\delta\), khi cận sai mỗi lần được chặn bởi một hằng số nhỏ hơn \(1/2\).

## 8. Ví dụ: kiểm tra đồng nhất đa thức bằng lấy mẫu

Cho đa thức nhiều biến \(P(x_1,\ldots,x_s)\) trên một trường hữu hạn \(\mathbb F\). Ta muốn kiểm tra:

\[
P\equiv0?
\]

Nếu khai triển và so sánh mọi hệ số quá tốn kém, ta có thể chọn một điểm ngẫu nhiên và đánh giá đa thức tại điểm đó.

Thuật toán:

1. Chọn độc lập mỗi tọa độ \(a_i\) đều từ tập con hữu hạn \(S\subseteq\mathbb F\).
2. Tính \(P(a_1,\ldots,a_s)\).
3. Nếu giá trị khác 0, kết luận \(P\not\equiv0\).
4. Nếu giá trị bằng 0, kết luận \(P\equiv0\) theo phép thử Monte Carlo.

Nếu \(P\equiv0\), mọi phép đánh giá đều cho 0 nên thuật toán luôn kết luận đúng.

Nếu \(P\) không phải đa thức 0 và có bậc tổng không vượt \(d\), định lý Schwartz–Zippel cho:

\[
\boxed{
\Pr[P(a_1,\ldots,a_s)=0]\le\frac d{|S|}.
}
\]

Giả sử \(d<|S|\). Thuật toán có sai số một phía: nó không thể kết luận \(P\not\equiv0\) khi \(P\equiv0\); nhưng có thể kết luận nhầm \(P\equiv0\) khi đa thức thực sự khác 0.

### 8.1. Lặp nhiều điểm

Chọn \(r\) điểm độc lập:

- Nếu có ít nhất một điểm cho giá trị khác 0, kết luận \(P\not\equiv0\).
- Chỉ kết luận \(P\equiv0\) khi cả \(r\) lần đều cho giá trị 0.

Với đa thức khác 0, xác suất tất cả lần thử đều bỏ sót bị chặn:

\[
\Pr(\text{sai})\le\left(\frac d{|S|}\right)^r.
\]

Muốn xác suất sai không vượt \(\delta\), chọn:

\[
r\ge
\frac{\ln\delta}{\ln(d/|S|)}.
\]

### 8.2. Tài nguyên

Gọi \(T_P\) là chi phí đánh giá đa thức một lần bằng biểu diễn đã chọn. Khi thực hiện \(r\) lần:

\[
T_{\mathrm{total}}=O(rT_P).
\]

Nếu xử lý từng điểm một và tái sử dụng vùng làm việc, bộ nhớ bổ sung có thể là bộ nhớ cho một điểm và một lần đánh giá, thay vì lưu tất cả \(r\) điểm.

Ta có một đánh đổi rõ ràng:

- Tăng \(r\) làm xác suất sai giảm theo lũy thừa.
- Thời gian tăng tuyến tính theo \(r\).
- Bộ nhớ có thể giữ gần như cố định nếu xử lý tuần tự.

## 9. Ví dụ số về ngân sách sai số

Giả sử một phép thử có xác suất bỏ sót không vượt:

\[
\varepsilon=\frac14.
\]

Ta muốn xác suất bỏ sót sau khi lặp không vượt:

\[
\delta=10^{-6}.
\]

Cần:

\[
\left(\frac14\right)^r\le10^{-6}.
\]

Lấy log:

\[
r\ge\frac{\ln(10^{-6})}{\ln(1/4)}
\approx9.97.
\]

Chọn \(r=10\) lần độc lập là đủ theo cận này:

\[
\left(\frac14\right)^{10}
=\frac1{1\,048\,576}
<10^{-6}.
\]

Nếu mỗi lần thử tốn \(T_0\), tổng thời gian phép thử là \(O(10T_0)\), tức vẫn là cùng bậc tiệm cận theo đầu vào nhưng có hằng số lớn hơn.

## 10. Công thức hợp xác suất (union bound)

Cho các biến cố lỗi \(E_1,\ldots,E_q\). Không cần giả định độc lập, ta luôn có:

\[
\boxed{
\Pr\left(\bigcup_{i=1}^{q}E_i\right)
\le\sum_{i=1}^{q}\Pr(E_i).
}
\]

Đây là union bound. Nó chặn xác suất có ít nhất một lỗi bằng tổng xác suất lỗi riêng.

Nếu một chương trình thực hiện \(q\) phép kiểm tra và mỗi phép có xác suất sai không vượt \(\delta/q\), thì:

\[
\Pr(\text{có ít nhất một lỗi})\le
q\cdot\frac{\delta}{q}=\delta.
\]

Union bound thường không chặt, nhưng rất dễ dùng và không cần độc lập. Khi các sự kiện lỗi phụ thuộc, vẫn có thể áp dụng.

## 11. Phân bổ ngân sách sai số cho nhiều phép gọi

Giả sử một hệ thống gọi \(q\) thuật toán con ngẫu nhiên. Phép gọi thứ \(i\) có xác suất sai không vượt \(\delta_i\). Xác suất có ít nhất một kết quả sai bị chặn bởi:

\[
\Pr(\text{có lỗi})\le\sum_{i=1}^{q}\delta_i.
\]

Để toàn hệ thống có xác suất lỗi không vượt \(\delta\), chỉ cần chọn:

\[
\boxed{\sum_{i=1}^{q}\delta_i\le\delta.}
\]

Không nhất thiết chia đều ngân sách. Nếu phép gọi thứ \(i\) có chi phí khuếch đại khác nhau, ta có thể phân bổ \(\delta_i\) theo mức quan trọng và chi phí.

Ví dụ, một phép kiểm tra quan trọng được cấp ngân sách sai số nhỏ hơn, còn phép kiểm tra phụ có thể dùng ngân sách lớn hơn. Nhưng tổng các cận vẫn phải không vượt ngân sách toàn cục.

## 12. Union bound khi các lần gọi thích nghi

Trong một chương trình tương tác, phép gọi sau có thể được chọn dựa trên kết quả phép gọi trước. Khi đó, không nên tự giả định các sự kiện lỗi độc lập.

Union bound vẫn đúng cho các biến cố bất kỳ. Tuy nhiên, để dùng cận \(\Pr(E_i)\le\delta_i\), cần bảo đảm cận đó vẫn đúng trong bối cảnh phép gọi thứ \(i\) được thực hiện.

Một cách phát biểu mạnh là:

\[
\Pr(E_i\mid H_{i-1})\le\delta_i
\]

với mọi lịch sử \(H_{i-1}\) có thể xảy ra trước phép gọi thứ \(i\). Khi đó:

\[
\Pr(E_i)
=\mathbb E[\Pr(E_i\mid H_{i-1})]
\le\delta_i.
\]

Sau đó áp dụng union bound:

\[
\Pr\left(\bigcup_iE_i\right)\le\sum_i\delta_i.
\]

Điều kiện hóa theo lịch sử giúp xử lý trường hợp lựa chọn truy vấn thích nghi, miễn là cận xác suất có điều kiện thực sự được chứng minh.

## 13. Monte Carlo và Las Vegas

Hai nhóm thuật toán ngẫu nhiên thường được phân biệt như sau:

| Đặc điểm | Monte Carlo | Las Vegas |
|---|---|---|
| Tính đúng đắn | Có thể sai với xác suất bị chặn | Kết quả luôn đúng |
| Tài nguyên | Thường có cận thời gian hoặc số vòng rõ ràng | Thời gian có thể là biến ngẫu nhiên |
| Bảo đảm chính | Xác suất sai và ngân sách tài nguyên | Kỳ vọng hoặc phân phối thời gian hoàn thành |
| Cách xử lý | Trả lời sau ngân sách, chấp nhận sai số nhỏ | Tiếp tục cho đến khi có kết quả đúng |

Ví dụ, một phép kiểm tra đa thức lấy số điểm cố định rồi đưa ra kết luận có thể là Monte Carlo: thời gian được chặn bởi số lần đánh giá, nhưng có xác suất bỏ sót.

Một thuật toán chọn ngẫu nhiên cho đến khi tìm thấy cấu trúc thỏa điều kiện, rồi xác minh cấu trúc đó trước khi trả về, có thể là Las Vegas: kết quả được xác minh là đúng, nhưng số lần thử có thể ngẫu nhiên.

Không phải mọi thuật toán ngẫu nhiên đều thuộc một trong hai dạng đơn giản này; một hệ thống có thể có cả cận sai xác suất và thời gian kỳ vọng. Khi mô tả, hãy nêu chính xác bảo đảm nào được chứng minh.

## 14. Cận tài nguyên phải bao gồm những gì?

Một ngân sách tài nguyên nên ghi rõ thành phần được tính:

- **Số vòng hoặc số mẫu:** số lần lấy mẫu, đánh giá, thử pivot hoặc kiểm tra.
- **Thời gian CPU:** số phép toán theo mô hình RAM hoặc chi phí bit.
- **Bộ nhớ:** số phần tử, số bit hoặc dung lượng vùng làm việc.
- **I/O:** số lần đọc/ghi khối hoặc byte truyền.
- **Giao tiếp:** số thông điệp và tổng dữ liệu trao đổi trong thuật toán phân tán.

Ví dụ, nếu một thuật toán thực hiện \(r\) vòng, mỗi vòng duyệt \(n\) phần tử:

\[
T(n,r)=O(rn).
\]

Nếu \(r=O(\log(1/\delta))\), ta có:

\[
T(n,\delta)=O(n\log(1/\delta)).
\]

Nếu chỉ tăng số vòng mà không lưu kết quả cũ, bộ nhớ có thể là \(O(n)\) hoặc \(O(1)\) ngoài dữ liệu tùy thuật toán. Nếu lưu tất cả mẫu, bộ nhớ có thể tăng thành \(O(rn)\). Cần phân tích đúng cách triển khai thay vì suy ra bộ nhớ từ thời gian.

## 15. Xác suất sai và độ lớn đầu vào

Xác suất sai thường phụ thuộc cả kích thước đầu vào \(n\) và tham số ngân sách \(r\):

\[
\Pr(\text{sai})\le\varepsilon(n,r).
\]

Một thuật toán có thể có:

- Sai số không đổi, chẳng hạn \(\varepsilon\le1/3\).
- Sai số giảm theo \(n\), chẳng hạn \(\varepsilon(n)=1/n^c\).
- Sai số do người dùng yêu cầu, chẳng hạn \(\delta=10^{-9}\), đạt được bằng cách tăng số lần thử.

Khi chọn tham số, cần kiểm tra cận có thực sự nhỏ hơn 1. Với Schwartz–Zippel, cận một lần là \(d/|S|\); nếu \(|S|\le d\), cận không cho bảo đảm hữu ích. Cần chọn miền lấy mẫu lớn hơn bậc đa thức hoặc dùng một trường/phương pháp phù hợp hơn.

Nếu \(\delta\) phụ thuộc \(n\), số lần lặp cũng có thể phụ thuộc \(n\). Ví dụ, để đạt \(\delta=n^{-c}\) từ một phép thử có sai số hằng số \(\varepsilon<1\), số lần lặp thường là \(O(\log n)\).

## 16. Giới hạn của xác suất sai được công bố

Một con số như \(10^{-9}\) chỉ có ý nghĩa khi biết rõ:

1. Cận áp dụng cho mọi đầu vào hay chỉ theo phân phối đầu vào.
2. Xác suất được lấy theo nguồn ngẫu nhiên nào.
3. Các lần lặp có độc lập hay không.
4. Cận áp dụng cho một lần gọi hay toàn bộ hệ thống.
5. Mô hình có xét lỗi triển khai, lỗi phần cứng và lỗi số học hay chỉ lỗi thuật toán.

Một chứng minh xác suất thuật toán không tự động bao gồm lỗi phần cứng, lỗi sinh số ngẫu nhiên, lỗi tràn số hoặc lỗi cài đặt. Nếu các yếu tố đó quan trọng, chúng cần được mô hình hóa riêng.

## 17. Thiết kế bộ sinh số ngẫu nhiên và tính độc lập

Các chứng minh khuếch đại thường yêu cầu các lần thử độc lập hoặc ít nhất có một cận xác suất có điều kiện phù hợp.

Trong chương trình thực tế:

- Dùng nguồn ngẫu nhiên phù hợp với yêu cầu bảo mật hoặc mô phỏng.
- Không tái sử dụng cùng một giá trị ngẫu nhiên khi chứng minh cần các lần thử độc lập.
- Nếu dùng bộ sinh giả ngẫu nhiên, cần phân biệt bảo đảm toán học của mô hình ngẫu nhiên lý tưởng với tính chất của bộ sinh cụ thể.
- Ghi seed trong thí nghiệm để tái lập lỗi, nhưng không dùng một seed cố định để tuyên bố xác suất sai của mọi lần chạy.

Một bộ sinh giả ngẫu nhiên tốt cho thực nghiệm không tự động thay thế giả thiết độc lập trong một chứng minh xác suất. Với ứng dụng mật mã, yêu cầu về nguồn ngẫu nhiên còn nghiêm ngặt hơn và cần mô hình an toàn phù hợp.

## 18. Cách chọn ngân sách thời gian và sai số

Một quy trình thiết kế có thể bắt đầu từ yêu cầu người dùng:

1. Xác định xác suất sai toàn cục \(\delta\).
2. Xác định số phép thử hoặc số thành phần ngẫu nhiên được gọi.
3. Chia ngân sách \(\delta\) giữa các thành phần, dùng union bound nếu phù hợp.
4. Tính số lần lặp cần thiết cho mỗi thành phần.
5. Nhân số lần lặp với chi phí một lần để suy ra thời gian.
6. Tính bộ nhớ và I/O theo cách lưu trữ mẫu.
7. Kiểm tra rằng cận tài nguyên đáp ứng giới hạn vận hành.
8. Nếu không đáp ứng, cân nhắc thuật toán khác, miền lấy mẫu lớn hơn hoặc mức sai số khác.

Ví dụ, nếu có \(q\) phép kiểm tra giống nhau và muốn xác suất toàn hệ thống sai không vượt \(\delta\), có thể cấp cho mỗi phép kiểm tra:

\[
\delta_i=\frac{\delta}{q}.
\]

Nếu mỗi lần thử có sai số \(\varepsilon\), số lần lặp cho mỗi phép kiểm tra cần thỏa:

\[
\varepsilon^r\le\frac{\delta}{q}
\]

đối với cơ chế khuếch đại một phía dạng lặp độc lập.

## 19. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ nêu xác suất sai mà không nêu số vòng | Không thể suy ra ngân sách thời gian | Ghi số lần thử và chi phí mỗi lần |
| Gọi một thuật toán có expected time là bounded-time Monte Carlo | Kỳ vọng không phải cận cho mọi lần chạy | Nêu rõ worst-case hay expected resource |
| Nhầm one-sided error với two-sided error | Quy tắc kết hợp kết quả khác nhau | Chỉ rõ false positive/false negative nào có thể xảy ra |
| Lặp lại cùng một mẫu | Các lần thử không độc lập, phép nhân xác suất có thể sai | Dùng ngẫu nhiên mới hoặc chứng minh cận có điều kiện |
| Dùng đa số khi mỗi lần sai xác suất ít nhất 1/2 | Đa số không có lợi thế thống kê | Cần cận \(\varepsilon<1/2\) |
| Quên union bound cho nhiều phép gọi | Xác suất lỗi toàn hệ thống có thể lớn hơn từng lỗi riêng | Phân bổ tổng ngân sách sai số |
| Áp dụng union bound với cận không đúng sau lịch sử thích nghi | Cận từng lần gọi có thể thay đổi theo lịch sử | Chứng minh cận xác suất có điều kiện |
| Xem xác suất lỗi thuật toán bao gồm mọi lỗi hệ thống | Chứng minh thường chỉ mô hình hóa ngẫu nhiên thuật toán | Nêu rõ phạm vi lỗi được tính |
| Không kiểm tra \(\varepsilon<1\) hoặc \(\varepsilon<1/2\) | Công thức khuếch đại có thể vô ích | Kiểm tra điều kiện trước khi chọn số vòng |
| Chỉ tối ưu thời gian mà bỏ qua bộ nhớ/I/O | Ngân sách tổng thể có thể bị vi phạm | Phân tích từng loại tài nguyên |

## 20. Quy trình phân tích một thuật toán Monte Carlo

Khi đọc hoặc thiết kế thuật toán, hãy làm theo các bước:

1. **Xác định bài toán và đáp án đúng.** Nêu điều kiện YES/NO hoặc kết quả cần trả về.
2. **Xác định nguồn ngẫu nhiên.** Đầu vào, lựa chọn nội bộ hay cả hai.
3. **Chỉ rõ loại sai số.** Một phía hay hai phía; false positive và false negative nào có thể xảy ra.
4. **Định nghĩa sự kiện lỗi.** Viết chính xác biến cố mà xác suất cần chặn.
5. **Tính xác suất một lần thử.** Dùng định lý, phân phối hoặc lập luận đếm phù hợp.
6. **Chọn cơ chế kết hợp.** OR/AND cho một phía, đa số cho hai phía khi giả thiết phù hợp.
7. **Chọn số lần lặp.** Giải bất đẳng thức để đạt \(\delta\).
8. **Chặn tài nguyên.** Tính thời gian, bộ nhớ, I/O và số lần gọi.
9. **Mở rộng lên toàn hệ thống.** Dùng union bound hoặc cận có điều kiện cho nhiều phép gọi.
10. **Kiểm tra giả thiết độc lập.** Không dùng tích xác suất nếu chưa có cơ sở.
11. **Nêu phạm vi bảo đảm.** Mọi đầu vào cố định hay trung bình theo phân phối.
12. **Đối chiếu thực nghiệm.** Đo số vòng, thời gian và tần suất lỗi trên dữ liệu thử; không xem đo đạc là thay thế chứng minh.

## 21. Bài tập tự kiểm tra

### Bài 1

Một phép thử có xác suất sai không vượt \(1/5\). Nếu lặp độc lập 3 lần và chỉ sai khi cả ba lần đều sai, xác suất sai tối đa là bao nhiêu?

**Đáp án:**

\[
\left(\frac15\right)^3=\frac1{125}.
\]

### Bài 2

Một thuật toán có sai số một phía: nếu trả YES thì kết quả chắc chắn đúng, nhưng khi đáp án thật là YES nó có thể trả NO với xác suất \(1/4\). Nếu chạy 4 lần độc lập và trả YES khi bất kỳ lần nào trả YES, xác suất bỏ sót đáp án YES tối đa là bao nhiêu?

**Đáp án:**

\[
\left(\frac14\right)^4=\frac1{256}.
\]

### Bài 3

Một thuật toán hai phía có xác suất sai mỗi lần không vượt \(1/3\). Lặp số lần lẻ và lấy đa số có thể dùng cận nào?

**Đáp án:** Hoeffding cho cận:

\[
\Pr(\text{đa số sai})\le e^{-r/18}.
\]

### Bài 4

Có 20 phép kiểm tra, mỗi phép có xác suất sai không vượt \(10^{-5}\). Dùng union bound, xác suất có ít nhất một lỗi không vượt bao nhiêu?

**Đáp án:**

\[
20\cdot10^{-5}=2\cdot10^{-4}.
\]

### Bài 5

Với Schwartz–Zippel, đa thức khác 0 có bậc tổng không quá \(d=4\), tập lấy mẫu có \(|S|=100\). Cận sai một lần là bao nhiêu?

**Đáp án:**

\[
\Pr(P(a)=0)\le\frac4{100}=0.04.
\]

### Bài 6

Nếu lặp độc lập phép thử ở Bài 5 trong 3 lần và chỉ chấp nhận đa thức đồng nhất bằng 0 khi cả ba lần đều cho giá trị 0, xác suất chấp nhận nhầm bị chặn bởi bao nhiêu?

**Đáp án:**

\[
(0.04)^3=0.000064.
\]

### Bài 7

Vì sao một thuật toán có thời gian kỳ vọng \(O(n)\) chưa chắc là thuật toán Monte Carlo có thời gian bị chặn \(O(n)\) cho mọi chuỗi bit ngẫu nhiên?

**Đáp án:** Kỳ vọng chỉ giới hạn trung bình theo ngẫu nhiên. Một số chuỗi bit vẫn có thể tạo thời gian lớn hơn nhiều. Muốn có cận tài nguyên worst-case cần chứng minh giới hạn cho mọi lựa chọn ngẫu nhiên hoặc đặt một ngân sách dừng rõ ràng.

## 22. Kết luận

Thuật toán Monte Carlo sử dụng ngẫu nhiên nhưng giới hạn tài nguyên và kiểm soát xác suất trả lời sai. Đặc tả đầy đủ cần nêu loại lỗi, xác suất lỗi tối đa, nguồn ngẫu nhiên, số lần thử và cận thời gian/bộ nhớ. Sai số một phía thường được khuếch đại bằng cách lặp và kết hợp OR/AND phù hợp; sai số hai phía có thể giảm bằng bỏ phiếu đa số khi mỗi lần thử có xác suất đúng lớn hơn \(1/2\).

Ví dụ Schwartz–Zippel cho thấy một phép kiểm tra có thể có sai số một phía \(\le d/|S|\), và lặp \(r\) điểm độc lập giảm xác suất sai xuống \((d/|S|)^r\) với chi phí thời gian tăng tuyến tính theo \(r\). Union bound giúp phân bổ ngân sách sai số cho nhiều phép gọi, kể cả khi chúng phụ thuộc, miễn cận xác suất riêng được chứng minh đúng. Luôn phân biệt Monte Carlo với Las Vegas, cận tài nguyên worst-case với thời gian kỳ vọng, và xác suất sai của thuật toán với lỗi triển khai hoặc phần cứng.
