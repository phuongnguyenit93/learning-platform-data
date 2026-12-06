# Phân biệt xấp xỉ nghiệm, xấp xỉ số học và xấp xỉ một hàm chi phí

Trong phân tích thuật toán, từ “xấp xỉ” có thể nói đến những đối tượng rất khác nhau. Một thuật toán có thể trả về một nghiệm chưa tối ưu; một phép tính số có thể chỉ biểu diễn gần đúng một giá trị toán học; hoặc mô hình dùng để đánh giá các phương án có thể chỉ là một hàm chi phí gần đúng so với chi phí thật. Ba tình huống này không thể dùng chung một thước đo sai số.

Phân biệt đúng đối tượng được xấp xỉ giúp ta đặt bảo đảm chính xác: nghiệm có khả thi không và cách tối ưu bao xa; giá trị số lệch bao nhiêu so với giá trị toán học; hay hàm chi phí thay thế có thể làm sai thứ tự lựa chọn đến mức nào. Một hệ thống thực tế thường gặp cả ba tầng cùng lúc, vì vậy cần theo dõi riêng từng nguồn sai số trước khi kết hợp chúng.

Bài học thuộc chương **Sai số và xấp xỉ** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Những khía cạnh này liên hệ trực tiếp với việc chọn thuật toán xấp xỉ, đánh giá sai số số học và xây dựng mô hình chi phí có thể sử dụng được.

## 1. Ba câu hỏi khác nhau

Giả sử một hệ thống cần chọn phương án \(x\) để tối thiểu hóa chi phí. Có ba câu hỏi:

1. **Xấp xỉ nghiệm:** Phương án mà thuật toán tìm được có gần phương án tối ưu theo hàm mục tiêu đã xác định không?
2. **Xấp xỉ số học:** Giá trị mà máy tính tính ra có gần giá trị toán học chính xác của biểu thức hay không?
3. **Xấp xỉ hàm chi phí:** Hàm chi phí được dùng để đánh giá phương án có gần hàm chi phí thật mà ta quan tâm hay không?

Ba đối tượng có thể ký hiệu riêng:

- \(x^*\): nghiệm tối ưu của bài toán gốc.
- \(\hat x\): nghiệm mà thuật toán trả về.
- \(f(x)\): hàm chi phí thật hoặc hàm mục tiêu được định nghĩa.
- \(\tilde f(x)\): hàm chi phí thay thế, mô phỏng hoặc xấp xỉ \(f(x)\).
- \(\widehat{f(x)}\): giá trị số mà chương trình tính để biểu diễn \(f(x)\).

Ký hiệu dấu mũ không tự nói lên loại xấp xỉ. Phải xác định rõ đối tượng: \(\hat x\) là một phương án; \(\tilde f\) là một hàm; còn \(\widehat{f(x)}\) là một giá trị số được tính gần đúng.

| Loại xấp xỉ | Đối tượng được xấp xỉ | Câu hỏi chính | Thước đo thường dùng |
|---|---|---|---|
| Xấp xỉ nghiệm | Nghiệm tối ưu \(x^*\) | Phương án tìm được tốt đến đâu? | Tỷ lệ xấp xỉ, regret, sai số mục tiêu |
| Xấp xỉ số học | Giá trị toán học \(f(x)\) | Phép tính lệch bao nhiêu? | Sai số tuyệt đối, tương đối, residual |
| Xấp xỉ hàm chi phí | Hàm \(f\) | Hàm thay thế có mô tả đúng chi phí không? | Sai số đều, sai số tương đối, bảo toàn thứ tự |

Một tỷ lệ xấp xỉ nghiệm không chứng minh phép tính số chính xác. Một phép tính số chính xác cũng không chứng minh hàm chi phí mô hình hóa đúng thế giới thực. Tương tự, hàm chi phí gần đúng không tự bảo đảm thuật toán tìm được nghiệm tốt cho hàm đó.

## 2. Mô hình tối ưu cơ bản

Xét bài toán tối thiểu hóa:

\[
x^*\in\arg\min_{x\in\mathcal F} f(x),
\qquad
OPT=f(x^*)=\min_{x\in\mathcal F}f(x),
\]

trong đó \(\mathcal F\) là tập nghiệm khả thi và \(f\) là hàm mục tiêu.

Một thuật toán có thể tạo ra \(\hat x\). Nếu \(\hat x\in\mathcal F\), nó là nghiệm khả thi. Nếu không, dù giá trị \(f(\hat x)\) nhỏ, ta vẫn chưa có một lời giải hợp lệ cho bài toán gốc.

Nếu chương trình dùng một hàm thay thế \(\tilde f\), nó có thể giải:

\[
\tilde x\in\arg\min_{x\in\mathcal F}\tilde f(x).
\]

Sau đó, giá trị được đánh giá có thể lại được tính bằng số học hữu hạn:

\[
\widehat{f(\tilde x)}.
\]

Như vậy một quy trình có thể có ba khoảng cách:

- Khoảng cách do thuật toán tối ưu chưa hết đối với hàm đang dùng.
- Khoảng cách giữa hàm đang dùng và hàm mục tiêu thật.
- Sai số khi biểu diễn và tính toán các giá trị bằng máy.

Phân tích cần chỉ ra mỗi khoảng cách được đo ở đâu, dựa trên giả thiết nào và có thể cộng hoặc nhân với các khoảng cách khác theo công thức nào.

## 3. Xấp xỉ nghiệm: tìm phương án gần tối ưu

Xấp xỉ nghiệm xuất hiện khi bài toán tối ưu khó giải chính xác hoặc khi ta muốn lời giải nhanh trong một ngân sách thời gian, bộ nhớ hay I/O giới hạn.

Thuật toán trả về một phương án \(\hat x\) thuộc tập khả thi và ta so sánh giá trị mục tiêu của nó với \(OPT\).

Với bài toán tối thiểu hóa, một thuật toán có bảo đảm xấp xỉ hệ số \(\rho\ge1\) nếu:

\[
f(\hat x)\le\rho\cdot OPT
\]

cho mọi đầu vào thuộc phạm vi định lý.

Với bài toán tối đa hóa, một quy ước tương đương thường dùng là:

\[
f(\hat x)\ge\frac{OPT}{\rho}.
\]

Đây là bảo đảm về chất lượng phương án theo hàm mục tiêu đã chọn. Nó không nói rằng tọa độ của \(\hat x\) gần tọa độ của \(x^*\), và cũng không nói phép tính \(f(\hat x)\) không có sai số số học.

## 4. Sai số nghiệm có thể đo bằng giá trị mục tiêu

Với bài toán tối thiểu hóa, sai số mục tiêu tuyệt đối của nghiệm là:

\[
E_{\mathrm{sol}}=f(\hat x)-OPT\ge0.
\]

Nếu \(OPT>0\), sai số tương đối có thể định nghĩa:

\[
e_{\mathrm{sol}}=\frac{f(\hat x)-OPT}{OPT}.
\]

Tuy nhiên, \(OPT\) thường chưa biết. Khi có cận dưới \(LB\le OPT\) và nghiệm khả thi có chi phí \(U=f(\hat x)\), ta có:

\[
0\le E_{\mathrm{sol}}\le U-LB.
\]

Nếu \(LB>0\):

\[
\frac{U-OPT}{OPT}\le\frac{U-LB}{LB}.
\]

Khoảng chứng nhận này cho phép đánh giá nghiệm mà không cần biết tối ưu chính xác. Cận dưới phải được chứng minh hợp lệ; một ước lượng thực nghiệm không tự tạo ra bảo đảm.

## 5. Xấp xỉ nghiệm không nhất thiết gần về mặt hình học

Một nghiệm có thể có giá trị mục tiêu gần tối ưu nhưng cách xa nghiệm tối ưu về tọa độ hoặc cấu trúc.

Ví dụ, hàm:

\[
f(x)=(x^2-1)^2
\]

có hai nghiệm tối ưu \(x=-1\) và \(x=1\). Nếu một thuật toán trả về \(x=0.999\), nó gần một nghiệm tối ưu. Nhưng trong các bài toán có nhiều nghiệm tối ưu rời rạc, hai phương án rất khác nhau về cấu trúc vẫn có thể có cùng giá trị mục tiêu.

Ngược lại, hai phương án gần nhau về tọa độ chưa chắc có giá trị mục tiêu gần nhau nếu hàm mục tiêu thay đổi rất nhanh hoặc bài toán có ràng buộc nhạy.

Vì vậy, khi nói “nghiệm gần tối ưu”, thường phải nói rõ đang xét:

- Khoảng cách trong không gian nghiệm.
- Chênh lệch giá trị mục tiêu.
- Tỷ lệ so với giá trị tối ưu.
- Mức vi phạm ràng buộc.

Trong thuật toán xấp xỉ tổ hợp, bảo đảm thường nói về giá trị mục tiêu và tính khả thi, không phải khoảng cách hình học giữa các cấu trúc nghiệm.

## 6. Ví dụ: xấp xỉ nghiệm cho bài toán phủ đỉnh

Cho đồ thị vô hướng \(G=(V,E)\). Bài toán phủ đỉnh yêu cầu chọn tập \(C\subseteq V\) sao cho mỗi cạnh có ít nhất một đầu mút trong \(C\), đồng thời tối thiểu hóa \(|C|\).

Một thuật toán đơn giản:

1. Chọn một cạnh chưa được phủ.
2. Thêm cả hai đầu mút của cạnh vào \(C\).
3. Xóa khỏi danh sách xét mọi cạnh đã được phủ.
4. Lặp đến khi không còn cạnh chưa phủ.

Tập \(C\) thu được là khả thi vì mỗi cạnh đã được phủ khi kết thúc. Các cạnh được chọn trong quá trình tạo thành một matching: chúng đôi một không chung đầu mút. Mọi phủ đỉnh phải chọn ít nhất một đầu mút của mỗi cạnh matching, nên:

\[
OPT\ge |M|.
\]

Thuật toán chọn hai đầu mút cho mỗi cạnh matching, do đó:

\[
|C|=2|M|\le2OPT.
\]

Đây là bảo đảm xấp xỉ hệ số 2. Kết luận này đánh giá chất lượng nghiệm của thuật toán theo hàm mục tiêu \(|C|\); nó không phụ thuộc vào phép tính số dấu phẩy động và không dùng một hàm chi phí thay thế.

## 7. Xấp xỉ số học: tính gần đúng một giá trị toán học

Máy tính thường biểu diễn số hữu hạn bit. Nhiều số thực không thể biểu diễn chính xác trong hệ nhị phân hữu hạn, và nhiều phép toán tạo ra kết quả cần làm tròn.

Xấp xỉ số học xảy ra khi ta muốn tính một giá trị toán học \(y\), nhưng chương trình trả về \(\hat y\).

Sai số tuyệt đối:

\[
E_{\mathrm{abs}}=|\hat y-y|.
\]

Nếu \(y\ne0\), sai số tương đối:

\[
E_{\mathrm{rel}}=\frac{|\hat y-y|}{|y|}.
\]

Sai số tuyệt đối đo chênh lệch theo đơn vị gốc. Sai số tương đối đo chênh lệch so với độ lớn của giá trị thật.

Ví dụ, sai số 0.01 có thể rất nhỏ khi tính một đại lượng khoảng 1,000,000, nhưng rất lớn khi kết quả thật khoảng 0.001. Vì thế không nên chỉ báo một con số sai số mà không nêu thang đo.

## 8. Xấp xỉ số học không nhất thiết tạo ra một nghiệm xấp xỉ

Một chương trình có thể tính gần đúng tích phân, căn bậc hai, nghiệm phương trình hoặc tổng của một dãy số. Những phép tính đó có thể là một phần trong thuật toán tối ưu, nhưng tự chúng chưa phải là một thuật toán tìm nghiệm tối ưu.

Ví dụ:

- Tính gần đúng \(\pi\) là xấp xỉ một giá trị số.
- Tính gần đúng nghiệm \(z\) của phương trình \(g(z)=0\) là xấp xỉ nghiệm phương trình.
- Tìm một lịch có makespan không quá \(1.2OPT\) là xấp xỉ nghiệm của bài toán tối ưu.

Hai trường hợp đầu có thể được phân tích bằng sai số tuyệt đối, sai số tương đối hoặc residual. Trường hợp thứ ba thường cần bảo đảm xấp xỉ so với tối ưu toàn cục.

Lưu ý rằng “xấp xỉ nghiệm phương trình” và “xấp xỉ nghiệm bài toán tối ưu” cũng khác nhau: nghiệm của phương trình là một giá trị làm residual nhỏ, còn nghiệm tối ưu là một phương án đạt giá trị mục tiêu tốt nhất trong tập khả thi.

## 9. Sai số cắt cụt và sai số làm tròn

Hai nguồn sai số số học cơ bản:

**Sai số cắt cụt (truncation error):** xuất hiện khi thay một quá trình toán học vô hạn hoặc biểu thức phức tạp bằng một phép tính hữu hạn.

Ví dụ, dùng một số hữu hạn số hạng của chuỗi:

\[
e^x=\sum_{k=0}^{\infty}\frac{x^k}{k!}
\]

để tính gần đúng \(e^x\). Phần số hạng bị bỏ đi tạo ra sai số cắt cụt.

**Sai số làm tròn (rounding error):** xuất hiện khi kết quả trung gian hoặc cuối cùng được làm tròn để lưu bằng một số bit hữu hạn.

Hai nguồn này có thể cùng tồn tại. Tăng số bước hoặc số số hạng có thể giảm sai số cắt cụt nhưng lại làm tăng số phép toán, từ đó có thể tích lũy thêm sai số làm tròn.

Một thuật toán số tốt phải cân bằng độ chính xác, thời gian, bộ nhớ và độ ổn định của phép tính.

## 10. Residual, sai số tiến và sai số lùi

Khi giải hệ phương trình:

\[
Ax=b,
\]

chương trình trả về \(\hat x\). Residual là:

\[
r=b-A\hat x.
\]

Residual nhỏ cho biết \(\hat x\) gần thỏa phương trình theo phép đo ở vế phải. Tuy nhiên, residual nhỏ không luôn có nghĩa \(\hat x\) gần nghiệm chính xác \(x^*\).

**Sai số tiến (forward error)** đo chênh lệch giữa kết quả tính và nghiệm thật:

\[
E_{\mathrm{forward}}=\|\hat x-x^*\|.
\]

**Sai số lùi (backward error)** hỏi kết quả \(\hat x\) có phải nghiệm chính xác của một bài toán hơi bị nhiễu hay không. Trong hệ tuyến tính, ta tìm nhiễu \(\Delta b\) hoặc \(\Delta A\) nhỏ nhất sao cho:

\[
(A+\Delta A)\hat x=b+\Delta b.
\]

Một thuật toán ổn định thường có sai số lùi nhỏ: kết quả là nghiệm chính xác của một bài toán gần bài toán đầu vào. Nhưng để suy ra sai số tiến nhỏ, bài toán còn phải có điều kiện tốt.

## 11. Điều kiện bài toán và độ ổn định thuật toán

Số điều kiện (condition number) mô tả mức nhạy của nghiệm hoặc kết quả với thay đổi nhỏ ở đầu vào. Thuật toán ổn định mô tả cách sai số do tính toán phát sinh và lan truyền.

Hai khái niệm khác nhau:

- **Bài toán có điều kiện tốt:** đầu ra không thay đổi quá mạnh khi đầu vào thay đổi nhỏ.
- **Thuật toán ổn định:** quá trình tính toán không khuếch đại sai số một cách không cần thiết so với bài toán.

Một bài toán vốn nhạy có thể khiến sai số đầu ra lớn dù thuật toán ổn định. Ngược lại, một bài toán có điều kiện tốt vẫn có thể cho kết quả kém nếu thuật toán số không ổn định.

Ví dụ, giải hệ tuyến tính với ma trận gần suy biến có thể nhạy với nhiễu. Residual nhỏ khi đó không đảm bảo sai số nghiệm nhỏ.

Trong phân tích số, cần xét cả dữ liệu đầu vào, điều kiện bài toán và cách triển khai thuật toán.

## 12. Số dấu phẩy động và sai số tương đối đơn vị

Một mô hình thường dùng cho phép toán dấu phẩy động là:

\[
\operatorname{fl}(a\circ b)=(a\circ b)(1+\delta),
\qquad |\delta|\le u,
\]

trong đó \(\circ\) là một phép toán số học, \(u\) là sai số tương đối đơn vị (unit roundoff), và mô hình giả định kết quả không tràn, không hụt dưới miền biểu diễn đặc biệt.

Mô hình này giúp phân tích sai số tích lũy qua nhiều phép toán. Tuy nhiên, không nên áp dụng máy móc khi có:

- Tràn số (overflow).
- Hụt số (underflow).
- NaN hoặc vô cực.
- Phép trừ hai số gần nhau gây triệt tiêu.
- Chuyển đổi kiểu hoặc thứ tự đánh giá khác giả thiết.

Một phép tính có thể có sai số tương đối nhỏ ở từng bước nhưng kết quả cuối cùng vẫn không đáng tin nếu các bước khuếch đại sai số hoặc bài toán rất nhạy.

## 13. Ví dụ triệt tiêu số học

Xét biểu thức:

\[
\sqrt{x+1}-\sqrt{x}
\]

khi \(x\) rất lớn. Hai căn bậc hai gần nhau, nên phép trừ có thể làm mất nhiều chữ số có nghĩa.

Ta biến đổi đại số:

\[
\sqrt{x+1}-\sqrt{x}
=\frac{(x+1)-x}{\sqrt{x+1}+\sqrt{x}}
=\frac{1}{\sqrt{x+1}+\sqrt{x}}.
\]

Biểu thức tương đương về toán học nhưng dạng thứ hai thường ổn định hơn khi \(x\) lớn vì tránh trừ hai số gần bằng nhau.

Đây là cải thiện về cách tính số. Nó không thay đổi nghiệm của một bài toán tối ưu, cũng không thay đổi hàm mục tiêu toán học; nó làm cho giá trị được tính bằng máy gần giá trị thật hơn.

## 14. Xấp xỉ một hàm chi phí

Trong nhiều hệ thống, hàm chi phí thật \(f(x)\) khó đánh giá hoặc quá tốn kém. Ta dùng một hàm thay thế \(\tilde f(x)\) để ước lượng.

Ví dụ:

- Dùng thời gian di chuyển ước lượng thay cho thời gian đo thực tế.
- Dùng mô hình tuyến tính thay cho chi phí phi tuyến.
- Dùng số mẫu để ước lượng kỳ vọng chi phí.
- Dùng một hàm surrogate rẻ hơn để thay thế mô phỏng vật lý đắt tiền.
- Dùng chi phí xấp xỉ của đường đi để chọn tuyến trước khi đánh giá chính xác.

Ở đây, đối tượng xấp xỉ là cả một hàm:

\[
\tilde f:\mathcal F\to\mathbb R
\]

được dùng thay cho:

\[
f:\mathcal F\to\mathbb R.
\]

Sai số tại một phương án \(x\) có thể đo bằng:

\[
e(x)=|\tilde f(x)-f(x)|.
\]

Nhưng đánh giá một vài điểm không đủ để chứng minh hàm thay thế tốt trên toàn miền. Cần nói rõ sai số được kiểm soát cho mọi \(x\), theo một phân phối, hay chỉ trên tập dữ liệu quan sát.

## 15. Sai số đều của hàm chi phí

Một bảo đảm mạnh là sai số cộng đều:

\[
\boxed{
|\tilde f(x)-f(x)|\le\varepsilon
\quad\text{với mọi }x\in\mathcal F.
}
\]

Điều này nói rằng hàm thay thế sai không quá \(\varepsilon\) tại bất kỳ phương án khả thi nào.

Nếu chỉ biết:

\[
\mathbb E_{x\sim D}
[|\tilde f(x)-f(x)|]\le\varepsilon,
\]

thì đây là bảo đảm trung bình theo phân phối \(D\), không phải bảo đảm đều. Có thể tồn tại một phương án cụ thể có sai số rất lớn.

Ba loại phát biểu cần phân biệt:

1. Sai số điểm: chỉ tại một \(x\) cụ thể.
2. Sai số trung bình hoặc kỳ vọng: theo một phân phối dữ liệu.
3. Sai số đều: cho mọi \(x\) trong miền đã nêu.

Không được dùng kết quả trung bình để khẳng định bảo đảm trường hợp xấu nhất.

## 16. Hàm chi phí gần đúng có thể làm thay đổi thứ tự lựa chọn

Giả sử hai phương án \(a,b\) có chi phí thật:

\[
f(a)=100,\qquad f(b)=104.
\]

Hàm thay thế có thể ước lượng:

\[
\tilde f(a)=103,\qquad \tilde f(b)=101.
\]

Theo hàm thật, \(a\) tốt hơn \(b\). Theo hàm thay thế, thứ tự bị đảo và hệ thống chọn \(b\).

Sai số từng điểm chỉ khoảng 3, nhưng khoảng cách chi phí thật giữa hai phương án chỉ là 4. Vì thế sai số của mô hình đủ lớn để thay đổi quyết định.

Nếu khoảng cách giữa hai phương án lớn hơn nhiều so với sai số mô hình, thứ tự có thể được bảo toàn. Một điều kiện đủ là nếu:

\[
f(b)-f(a)>2\varepsilon
\]

và sai số đều không quá \(\varepsilon\), thì:

\[
\tilde f(a)<\tilde f(b).
\]

Thật vậy:

\[
\tilde f(a)\le f(a)+\varepsilon
<f(b)-\varepsilon
\le\tilde f(b).
\]

Điều kiện này hữu ích khi cần bảo đảm một mô hình thay thế không đảo thứ tự giữa các phương án có khoảng cách chi phí đủ lớn.

## 17. Hệ quả tối ưu khi sai số hàm được chặn đều

Giả sử:

\[
|\tilde f(x)-f(x)|\le\varepsilon
\quad\forall x\in\mathcal F.
\]

Gọi:

\[
x^*\in\arg\min_{x\in\mathcal F}f(x)
\]

và:

\[
\tilde x\in\arg\min_{x\in\mathcal F}\tilde f(x).
\]

Vì \(\tilde x\) tối ưu cho hàm thay thế:

\[
\tilde f(\tilde x)\le\tilde f(x^*).
\]

Từ sai số đều:

\[
f(\tilde x)
\le\tilde f(\tilde x)+\varepsilon
\le\tilde f(x^*)+\varepsilon
\le f(x^*)+2\varepsilon.
\]

Do đó:

\[
\boxed{
f(\tilde x)-f(x^*)\le2\varepsilon.
}
\]

Nghĩa là nghiệm tối ưu chính xác của hàm thay thế là nghiệm có sai số mục tiêu cộng không quá \(2\varepsilon\) đối với hàm thật.

Nếu thuật toán chỉ tìm được một nghiệm gần tối ưu cho \(\tilde f\), chẳng hạn:

\[
\tilde f(\hat x)\le
\min_{x\in\mathcal F}\tilde f(x)+\eta,
\]

thì:

\[
\boxed{
f(\hat x)-OPT_f\le2\varepsilon+\eta.
}
\]

Trong đó \(\eta\) là sai số tối ưu hóa đối với hàm thay thế. Công thức này tách rõ hai nguồn: sai số mô hình hàm \(2\varepsilon\) và sai số thuật toán \(\eta\).

## 18. Bảo đảm nhân cho hàm chi phí thay thế

Nếu chi phí không âm và hàm thay thế có bảo đảm nhân:

\[
(1-\delta)f(x)
\le\tilde f(x)
\le(1+\delta)f(x)
\]

với mọi \(x\in\mathcal F\), trong đó \(0\le\delta<1\), ta có thể suy ra bảo đảm cho nghiệm tối ưu của hàm thay thế.

Gọi \(\tilde x\) là nghiệm tối ưu của \(\tilde f\), và \(x^*\) tối ưu cho \(f\). Khi đó:

\[
(1-\delta)f(\tilde x)
\le\tilde f(\tilde x)
\le\tilde f(x^*)
\le(1+\delta)f(x^*).
\]

Suy ra:

\[
\boxed{
f(\tilde x)
\le\frac{1+\delta}{1-\delta}OPT_f.
}
\]

Nếu thuật toán chỉ giải hàm thay thế với hệ số \(\rho\ge1\):

\[
\tilde f(\hat x)
\le\rho\min_x\tilde f(x),
\]

thì:

\[
\boxed{
f(\hat x)
\le\rho\frac{1+\delta}{1-\delta}OPT_f.
}
\]

Đây là bảo đảm kết hợp giữa chất lượng thuật toán trên hàm thay thế và sai số nhân của mô hình. Điều kiện không âm và \(\delta<1\) quan trọng để phép chia và hướng bất đẳng thức có ý nghĩa.

## 19. Xấp xỉ hàm chi phí có thể không bảo toàn nghiệm

Ngay cả khi \(\tilde f(x)\) gần \(f(x)\) tại nhiều điểm, nghiệm tối ưu có thể thay đổi đáng kể nếu:

- Có nhiều phương án có chi phí gần nhau.
- Hàm có vùng phẳng rộng.
- Sai số mô hình tập trung gần vùng tối ưu.
- Ràng buộc làm miền khả thi bị chia thành các vùng rời rạc.
- Hàm thay thế có sai số lớn tại một phương án hiếm nhưng rất tốt.

Một mô hình có sai số trung bình thấp có thể vẫn chọn sai phương án tốt nhất. Nếu mục tiêu là chọn phương án tối ưu, ngoài sai số dự đoán trung bình, cần quan tâm sai số ở vùng mà thuật toán thực sự tìm kiếm và khả năng bảo toàn thứ tự giữa các ứng viên.

## 20. Xấp xỉ mô hình chi phí tài nguyên của thuật toán

“Hàm chi phí” cũng có thể chỉ hàm mô tả tài nguyên mà thuật toán sử dụng, chẳng hạn:

\[
T(n)=\text{số bước hoặc thời gian theo kích thước }n,
\]

\[
M(n)=\text{bộ nhớ theo kích thước }n.
\]

Trong phân tích thuật toán, ta có thể dùng một mô hình đơn giản để xấp xỉ chi phí thực tế. Ví dụ:

\[
T(n)=an^2+bn+c
\]

được khớp từ số đo thực nghiệm hoặc từ phép đếm thao tác.

Mô hình này có thể hữu ích để dự báo xu hướng, nhưng cần phân biệt:

- \(T(n)\) theo mô hình phép toán có thể là một biểu thức phân tích.
- Thời gian thực tế còn phụ thuộc phần cứng, bộ nhớ đệm, I/O, song song và tải hệ thống.
- Hàm khớp từ dữ liệu chỉ có độ tin cậy trong miền kích thước và môi trường đã đo.

Ký pháp \(O(n^2)\) là một phát biểu tiệm cận về tốc độ tăng của một hàm chi phí, không phải bảo đảm rằng thời gian thực tế bằng \(n^2\), cũng không phải bảo đảm xấp xỉ nghiệm.

## 21. Big-O không phải tỷ lệ xấp xỉ nghiệm

Hai phát biểu sau nói về những đại lượng khác nhau:

\[
T(n)=O(n\log n)
\]

và:

\[
f(\hat x)\le1.5OPT.
\]

Phát biểu thứ nhất mô tả tốc độ tăng của chi phí tính toán khi kích thước đầu vào tăng. Phát biểu thứ hai mô tả chất lượng nghiệm so với tối ưu.

Một thuật toán có thể:

- Chạy rất nhanh nhưng trả về nghiệm chất lượng thấp.
- Chạy lâu nhưng tìm được nghiệm tối ưu.
- Có bảo đảm xấp xỉ tốt nhưng chi phí chạy tăng nhanh.
- Có độ phức tạp đa thức nhưng vẫn không đáp ứng thời gian thực tế do hằng số hoặc chi phí I/O lớn.

Khi thiết kế hệ thống, cần báo cáo cả chất lượng nghiệm và chi phí tính toán. Không thể dùng \(O(n\log n)\) để kết luận nghiệm gần tối ưu, cũng không thể dùng hệ số xấp xỉ để kết luận thuật toán chạy nhanh.

## 22. Ba loại xấp xỉ trong cùng một quy trình

Xét một hệ thống chọn tuyến giao hàng:

1. **Xấp xỉ hàm chi phí:** hệ thống dự đoán thời gian di chuyển bằng \(\tilde f\) thay cho thời gian thực tế \(f\), do dữ liệu giao thông chưa đầy đủ.
2. **Xấp xỉ nghiệm:** thuật toán tìm một tuyến \(\hat x\) gần tối ưu đối với \(\tilde f\), thay vì giải chính xác bài toán tuyến trên mô hình đó.
3. **Xấp xỉ số học:** tổng thời gian của tuyến được tính bằng số dấu phẩy động, nên giá trị hiển thị \(\widehat{f(\hat x)}\) có thể lệch một lượng nhỏ so với tổng toán học của các trọng số.

Ba kết quả có thể khác nhau:

- Tuyến có thể tối ưu đối với mô hình \(\tilde f\), nhưng mô hình có thể dự đoán sai thời gian thật.
- Tuyến có thể chỉ gần tối ưu đối với \(\tilde f\), dù mô hình rất chính xác.
- Giá trị tổng có thể bị làm tròn, dù tuyến và mô hình đều đúng theo định nghĩa.

Nếu chỉ báo “sai số 5%”, người đọc không biết 5% là sai số mô hình, sai số tối ưu hay sai số số học. Mỗi thành phần cần một phép đo riêng.

## 23. Phân rã sai số tổng hợp

Giả sử:

- \(f\) là hàm chi phí thật.
- \(\tilde f\) là hàm thay thế.
- \(\hat x\) là phương án thuật toán trả về.
- \(x^*\) tối ưu cho \(f\).
- \(x_{\tilde f}^*\) tối ưu cho \(\tilde f\).

Ta có thể phân rã:

\[
\begin{aligned}
f(\hat x)-f(x^*)
={}&[f(\hat x)-\tilde f(\hat x)]\\
&+[\tilde f(\hat x)-\tilde f(x_{\tilde f}^*)]\\
&+[\tilde f(x_{\tilde f}^*)-\tilde f(x^*)]\\
&+[\tilde f(x^*)-f(x^*)].
\end{aligned}
\]

Vì \(x_{\tilde f}^*\) tối ưu cho \(\tilde f\), số hạng thứ ba không dương:

\[
\tilde f(x_{\tilde f}^*)-\tilde f(x^*)\le0.
\]

Nếu sai số hàm đều không quá \(\varepsilon\), và thuật toán có sai số tối ưu hóa \(\eta\):

\[
\tilde f(\hat x)-\tilde f(x_{\tilde f}^*)\le\eta,
\]

thì:

\[
f(\hat x)-f(x^*)\le2\varepsilon+\eta.
\]

Nếu phép tính số làm sai lệch mỗi lần đánh giá hàm không quá \(\nu\), và thuật toán thực sự tối ưu trên các giá trị số đó, cần đưa sai số đánh giá vào phân tích. Một cận đơn giản trong trường hợp mỗi giá trị hàm dùng để so sánh có sai số tuyệt đối không quá \(\nu\) là thêm tối đa \(2\nu\) vào khoảng cách giữa hai phương án được so sánh:

\[
f(\hat x)-OPT_f
\le2\varepsilon+\eta+2\nu,
\]

với giả thiết sai số \(\nu\) áp dụng cho mọi lần đánh giá liên quan và điều kiện khả thi không bị thay đổi bởi sai số số học.

Đây là một cận cộng minh họa cho trường hợp sai số đều. Trong hệ thống cụ thể, cần chứng minh cách các sai số đi vào phép so sánh; không được cộng các phần trăm tùy ý nếu chúng có mẫu số hoặc miền áp dụng khác nhau.

## 24. Sai số số học có thể ảnh hưởng tính khả thi

Sai số số học không chỉ làm lệch giá trị mục tiêu. Nó còn có thể khiến chương trình đánh giá sai một ràng buộc.

Ví dụ, ràng buộc:

\[
g(x)\le0
\]

có thể được kiểm tra bằng số dấu phẩy động. Nếu giá trị thật rất gần 0, sai số làm tròn có thể khiến chương trình:

- Chấp nhận một nghiệm thật sự vi phạm ràng buộc.
- Từ chối một nghiệm thực sự khả thi.

Các cách xử lý có thể gồm:

- Dùng số nguyên hoặc số hữu tỷ khi miền giá trị cho phép.
- Dùng khoảng sai số có chứng minh.
- Dùng số học khoảng (interval arithmetic) để bao giá trị thật.
- Đặt dung sai theo đơn vị và điều kiện bài toán, không chọn tùy tiện.
- Kiểm tra lại nghiệm bằng phép tính có độ chính xác cao hơn.

Dung sai không được biến một vi phạm lớn thành “hợp lệ”. Cần nêu rõ mức sai số được chấp nhận và cách kiểm tra.

## 25. Xấp xỉ số học trong thuật toán tối ưu liên tục

Các thuật toán tối ưu liên tục thường dùng gradient, phép nhân ma trận, phép giải hệ tuyến tính hoặc phép tính hàm mục tiêu. Những phép tính này đều có thể có sai số số học.

Ví dụ, phương pháp gradient descent cập nhật:

\[
x_{k+1}=x_k-\alpha\nabla f(x_k).
\]

Trong triển khai, gradient tính được có thể là:

\[
\widehat{\nabla f(x_k)}
=\nabla f(x_k)+e_k.
\]

Vector sai số \(e_k\) có thể đến từ sai số làm tròn, phép tính gần đúng hoặc dữ liệu nhiễu. Nếu sai số lớn so với gradient thật, hướng cập nhật có thể không còn là hướng giảm hàm mục tiêu.

Do đó, một thuật toán tối ưu số cần phân tích:

- Điều kiện hội tụ của phương pháp lý tưởng.
- Sai số gradient hoặc giá trị hàm.
- Độ nhạy của bước cập nhật với sai số.
- Điều kiện dừng và tiêu chuẩn residual.
- Chi phí tính gradient, bộ nhớ và truyền dữ liệu.

## 26. Xấp xỉ hàm chi phí bằng lấy mẫu

Một hàm chi phí có thể là kỳ vọng:

\[
f(x)=\mathbb E_{\omega}[C(x,\omega)],
\]

trong đó \(\omega\) biểu diễn tình huống ngẫu nhiên. Ta dùng \(m\) mẫu để ước lượng:

\[
\tilde f_m(x)=\frac1m\sum_{i=1}^{m}C(x,\omega_i).
\]

Đây là xấp xỉ hàm chi phí bằng lấy mẫu. Sai số phụ thuộc phân phối, số mẫu, độ biến thiên và cách chọn mẫu.

Nếu chỉ đánh giá một phương án cố định, có thể phân tích sai số của ước lượng tại phương án đó. Nếu tối ưu \(\tilde f_m\) trên rất nhiều phương án, cần chú ý sai số đồng thời trên cả miền tìm kiếm: thuật toán có thể chọn phương án có ước lượng tình cờ quá lạc quan.

Một tập mẫu dùng để chọn phương án và một tập kiểm tra độc lập có thể giúp đánh giá độ khái quát của mô hình. Tuy nhiên, kiểm tra thực nghiệm không tự thay thế một bảo đảm đều hoặc một định lý xác suất.

## 27. Xấp xỉ hàm chi phí bằng mô hình học máy

Một mô hình học máy có thể dự đoán thời gian, năng lượng, độ trễ hoặc chi phí tiền tệ của một phương án:

\[
\tilde f_\theta(x)
\]

với tham số \(\theta\) được học từ dữ liệu.

Sai số dự đoán trung bình thấp không bảo đảm phương án tối ưu theo mô hình cũng tốt theo chi phí thật. Khi thuật toán tối ưu chủ động tìm kiếm, nó có thể khai thác vùng mà mô hình dự đoán sai nhất.

Để sử dụng an toàn:

- Đo sai số trên dữ liệu độc lập.
- Kiểm tra vùng đầu vào mà thuật toán tối ưu thực sự tạo ra.
- Theo dõi sai số cực đại hoặc phân vị cao nếu cần bảo đảm rủi ro.
- Đánh giá lại các phương án cuối bằng mô hình chính xác hơn hoặc hệ thống thật.
- Cập nhật mô hình khi phân phối đầu vào thay đổi.

Nếu cần bảo đảm toán học, phải có cận sai số phù hợp với miền sử dụng. Một điểm số kiểm thử tốt không đồng nghĩa có bảo đảm cho mọi đầu vào.

## 28. Lựa chọn thước đo phù hợp

Không có một thước đo duy nhất phù hợp cho mọi loại xấp xỉ.

| Tình huống | Thước đo phù hợp | Điều cần ghi rõ |
|---|---|---|
| Nghiệm tối thiểu hóa | \(f(\hat x)/OPT\), \(f(\hat x)-OPT\) | OPT có biết hay chỉ có cận |
| Nghiệm tối đa hóa | \(OPT/f(\hat x)\), \(OPT-f(\hat x)\) | Quy ước tỷ lệ và dấu |
| Giá trị số | Sai số tuyệt đối/tương đối | Giá trị tham chiếu và đơn vị |
| Giải phương trình | Residual, sai số tiến/lùi | Chuẩn và điều kiện bài toán |
| Hàm thay thế | Sai số đều, trung bình, xác suất | Miền và phân phối |
| Mô hình thời gian | Sai số dự báo, cận tiệm cận | Phần cứng, kích thước, I/O |

Nếu giá trị tham chiếu bằng 0 hoặc gần 0, sai số tương đối có thể không xác định hoặc mất ổn định. Khi đó cần báo sai số tuyệt đối hoặc một chuẩn hóa có ý nghĩa.

## 29. Độ phức tạp và ngân sách cho độ chính xác

Tăng độ chính xác thường làm tăng chi phí tính toán:

- Tăng số vòng lặp của thuật toán tối ưu.
- Tăng số mẫu để ước lượng hàm.
- Tăng số chữ số chính xác trong số học.
- Dùng mô hình chi phí phức tạp hơn.
- Tính thêm cận hoặc chứng nhận.

Ta có thể mô tả bài toán thiết kế bằng một ngân sách:

\[
\text{minimize error}
\quad\text{subject to}\quad
T\le T_{\max},\ M\le M_{\max}.
\]

Hoặc ngược lại:

\[
\text{minimize }T
\quad\text{subject to}\quad
\text{error}\le\varepsilon.
\]

Đây là cách nhìn quan trọng trong hệ thống thực tế: độ chính xác, thời gian và bộ nhớ cùng là tài nguyên thiết kế.

Ví dụ, tăng số mẫu từ \(m\) lên \(4m\) có thể giảm độ lệch chuẩn của ước lượng trung bình khoảng một nửa trong điều kiện mẫu độc lập cùng phân phối và phương sai hữu hạn, nhưng chi phí lấy mẫu tăng xấp xỉ bốn lần. Cần so sánh lợi ích sai số với ngân sách.

## 30. Khi nào dùng bảo đảm trường hợp xấu nhất, kỳ vọng hoặc xác suất cao?

Với mỗi loại xấp xỉ, cần chọn đúng phạm vi bảo đảm:

- **Trường hợp xấu nhất:** sai số bị chặn cho mọi đầu vào thuộc miền.
- **Kỳ vọng:** sai số trung bình theo phân phối hoặc ngẫu nhiên của thuật toán.
- **Xác suất cao:** sai số không vượt ngưỡng với xác suất ít nhất \(1-\delta\).
- **Thực nghiệm:** sai số đo được trên một bộ dữ liệu và môi trường cụ thể.

Một thuật toán ngẫu nhiên có thể có tỷ lệ xấp xỉ trong kỳ vọng nhưng đôi khi trả về kết quả kém. Một mô hình chi phí có sai số trung bình nhỏ nhưng có thể sai lớn ở một trường hợp hiếm. Một phép tính số có thể ổn định trên miền dữ liệu đã thử nhưng thất bại khi gặp tràn số.

Không được bỏ cụm từ “trong kỳ vọng”, “với xác suất ít nhất” hoặc “trên tập kiểm thử” khi báo cáo kết quả.

## 31. Thiết kế kiểm thử cho ba loại xấp xỉ

**Đối với xấp xỉ nghiệm:**

- Kiểm tra tính khả thi của nghiệm.
- So sánh với nghiệm tối ưu nếu đầu vào nhỏ có thể giải chính xác.
- Dùng cận dưới/cận trên để tạo khoảng chứng nhận khi không biết tối ưu.
- Báo tỷ lệ xấp xỉ hoặc regret theo đúng quy ước.

**Đối với xấp xỉ số học:**

- So sánh với kết quả tham chiếu có độ chính xác cao hơn.
- Kiểm tra sai số tuyệt đối và tương đối.
- Thử giá trị rất lớn, rất nhỏ, gần 0 và trường hợp triệt tiêu.
- Kiểm tra residual, điều kiện bài toán và độ ổn định.

**Đối với xấp xỉ hàm chi phí:**

- Đo sai số tại từng điểm và trên toàn miền mẫu.
- Kiểm tra sai số cực đại, phân vị và sai số theo vùng.
- Kiểm tra thứ tự lựa chọn giữa các phương án.
- Đánh giá trên dữ liệu độc lập.
- Kiểm tra các phương án do chính bộ tối ưu sinh ra.

Một bộ kiểm thử chỉ có thể phát hiện vấn đề trên các trường hợp đã chạy. Muốn có bảo đảm tổng quát, cần chứng minh hoặc một phân tích xác suất có giả thiết rõ ràng.

## 32. Ví dụ tích hợp: chọn vị trí kho hàng

Một công ty cần chọn vị trí kho \(x\) để tối thiểu hóa tổng chi phí phục vụ khách hàng.

**Tầng hàm chi phí:** chi phí thật gồm thời gian di chuyển, giá thuê và chi phí vận hành. Vì dữ liệu giao thông biến động, hệ thống dùng hàm dự đoán \(\tilde f(x)\). Cần đánh giá sai số của dự đoán so với chi phí thật \(f(x)\).

**Tầng nghiệm:** thuật toán chọn vị trí \(\hat x\) tối ưu gần đúng cho \(\tilde f\). Cần đo độ gần tối ưu đối với hàm thay thế, ví dụ bằng một cận dưới hoặc một bảo đảm tỷ lệ.

**Tầng số học:** tổng chi phí của các khách hàng được cộng bằng số dấu phẩy động. Cần kiểm soát sai số tích lũy và cách làm tròn tiền tệ.

Một báo cáo đầy đủ có thể gồm:

| Thành phần | Kết quả cần báo |
|---|---|
| Mô hình chi phí | Sai số của \(\tilde f\) so với \(f\) |
| Thuật toán tối ưu | Sai số hoặc tỷ lệ của \(\hat x\) đối với tối ưu của \(\tilde f\) |
| Phép tính số | Sai số tổng hợp khi tính và cộng chi phí |
| Tài nguyên | Thời gian, bộ nhớ, số lần đánh giá hàm và chi phí dữ liệu |
| Phạm vi | Trường hợp xấu nhất, kỳ vọng, xác suất cao hay kiểm thử |

Nếu chỉ báo một con số “chi phí lệch 3%”, người đọc không thể biết đó là lỗi mô hình, lỗi tối ưu hay lỗi số học.

## 33. Cách lập ngân sách sai số

Một hệ thống cần tổng sai số không vượt \(\tau\) có thể chia ngân sách:

\[
\tau_{\mathrm{total}}
\ge
\tau_{\mathrm{model}}
+\tau_{\mathrm{optimization}}
+\tau_{\mathrm{numeric}},
\]

trong trường hợp đã chứng minh các thành phần là cận sai số cộng trên cùng đại lượng và cùng đơn vị.

Ví dụ:

- Sai số mô hình không quá 0.4 đơn vị.
- Sai số tối ưu hóa không quá 0.3 đơn vị.
- Sai số số học không quá 0.05 đơn vị.

Khi các cận cộng áp dụng đúng, tổng sai số được chặn bởi 0.75 đơn vị.

Không phải mọi sai số đều cộng trực tiếp. Nếu các bảo đảm là tỷ lệ nhân, phải nhân các hệ số tương ứng. Nếu một sai số đo theo phần trăm của \(f(x)\), một sai số khác đo theo đơn vị tuyệt đối, cần đổi về cùng thang đo hoặc giữ biểu thức riêng.

Với bảo đảm nhân độc lập theo chuỗi, chẳng hạn mô hình có hệ số \(\rho_m\) và thuật toán có hệ số \(\rho_a\), có thể nhận được hệ số tổng \(\rho_m\rho_a\) nếu các giả thiết và chiều bất đẳng thức phù hợp. Không được cộng hai tỷ lệ như thể chúng là sai số cộng.

## 34. Chọn phương pháp theo đối tượng cần xấp xỉ

| Mục tiêu | Phương pháp thường dùng | Chứng cứ cần có |
|---|---|---|
| Tìm nghiệm tốt nhanh | Thuật toán xấp xỉ, heuristic, local search | Tính khả thi, tỷ lệ hoặc khoảng chứng nhận |
| Tính giá trị số chính xác hơn | Số học ổn định, tăng độ chính xác, phương pháp số | Cận sai số, residual, phân tích ổn định |
| Thay hàm đắt bằng hàm rẻ | Surrogate, lấy mẫu, thư giãn, mô hình học | Sai số hàm trên miền sử dụng |
| Dự báo thời gian chạy | Đếm phép toán, khớp mô hình, đo thực nghiệm | Giả thiết mô hình và miền kích thước |
| Ra quyết định an toàn | Cận trên/dưới, số học khoảng, kiểm tra độc lập | Chứng nhận có thể kiểm tra |

Chọn phương pháp theo câu hỏi thực sự cần trả lời. Nếu vấn đề là mô hình chi phí sai, tăng số vòng lặp của bộ tối ưu không sửa được mô hình. Nếu vấn đề là phép tính số mất ổn định, tìm nghiệm tối ưu chính xác hơn trên các giá trị sai vẫn có thể dẫn đến kết quả sai.

## 35. Mẫu báo cáo phân biệt ba tầng

Một báo cáo kỹ thuật có thể dùng mẫu sau:

~~~text
Bài toán:
Tập nghiệm khả thi:
Hàm chi phí mục tiêu f:

1. Xấp xỉ hàm chi phí
   Hàm thay thế:
   Miền áp dụng:
   Loại bảo đảm: đều / kỳ vọng / xác suất / thực nghiệm
   Cận sai số:

2. Xấp xỉ nghiệm
   Nghiệm trả về:
   Kiểm tra khả thi:
   Cận trên/cận dưới:
   Sai số hoặc tỷ lệ xấp xỉ:
   Phạm vi bảo đảm:

3. Xấp xỉ số học
   Phương pháp tính:
   Độ chính xác:
   Sai số tuyệt đối/tương đối:
   Residual hoặc kiểm tra ổn định:

4. Tài nguyên
   Thời gian:
   Bộ nhớ:
   Số lần đánh giá hàm:
   Chi phí I/O:
   Môi trường đo:
~~~

Mẫu này buộc người báo cáo nêu đúng đối tượng, thước đo và phạm vi. Không nên điền một tỷ lệ chung cho cả ba tầng.

## 36. Những lỗi thường gặp

- **Gọi mọi sai khác là sai số nghiệm:** giá trị số lệch hoặc mô hình sai có thể xảy ra dù thuật toán tối ưu hoàn hảo đối với đầu vào mà nó nhận.
- **Nhầm tỷ lệ xấp xỉ với Big-O:** tỷ lệ xấp xỉ nói về chất lượng nghiệm; Big-O nói về tốc độ tăng chi phí tính toán.
- **Cho rằng residual nhỏ đồng nghĩa nghiệm chính xác:** bài toán có điều kiện xấu có thể biến residual nhỏ thành sai số tiến lớn.
- **Dùng sai số trung bình để tuyên bố sai số đều:** một mô hình có thể sai rất lớn ở vùng ít mẫu.
- **Tối ưu hàm thay thế rồi đánh giá như tối ưu hàm thật:** cần phân tích sai số giữa hai hàm.
- **Bỏ qua tính khả thi:** nghiệm có giá trị mục tiêu thấp nhưng vi phạm ràng buộc không phải nghiệm hợp lệ.
- **Cộng các tỷ lệ sai số không cùng mẫu số:** phải đổi về cùng đại lượng hoặc dùng phép kết hợp nhân thích hợp.
- **Bỏ qua sai số số học khi kiểm tra ràng buộc:** làm tròn có thể khiến nghiệm được chấp nhận hoặc loại bỏ sai.
- **Cho rằng nhiều chữ số hơn luôn tốt hơn:** độ chính xác cao hơn có thể tăng chi phí và không khắc phục mô hình sai hoặc bài toán nhạy.
- **Đánh giá surrogate chỉ trên dữ liệu huấn luyện:** mô hình có thể sai ở các phương án do bộ tối ưu chủ động tìm ra.
- **Không ghi miền áp dụng:** một bảo đảm chỉ có giá trị trong miền và điều kiện đã chứng minh.
- **Nhầm nghiệm gần về tọa độ với gần tối ưu:** khoảng cách hình học và khoảng cách giá trị mục tiêu là hai thước đo khác nhau.
- **Báo một phần trăm mà không nói nguồn:** người đọc không biết đó là sai số mô hình, sai số tối ưu hay sai số số học.

## 37. Tự kiểm tra

**Câu 1.** Ba loại xấp xỉ trong bài học khác nhau ở điểm nào?

**Đáp án:** Xấp xỉ nghiệm đánh giá phương án so với tối ưu; xấp xỉ số học đánh giá giá trị máy tính so với giá trị toán học; xấp xỉ hàm chi phí đánh giá hàm thay thế so với hàm thật.

**Câu 2.** Một thuật toán có bảo đảm \(f(\hat x)\le1.2OPT\) chứng minh điều gì?

**Đáp án:** Nó chứng minh chất lượng nghiệm tối đa kém hơn tối ưu không quá hệ số 1.2 theo hàm mục tiêu đã nêu. Nó không chứng minh mô hình chi phí đúng hoặc phép tính số không có sai số.

**Câu 3.** Sai số tuyệt đối và tương đối của một giá trị số được định nghĩa thế nào?

**Đáp án:** Sai số tuyệt đối là \(|\hat y-y|\); sai số tương đối là \(|\hat y-y|/|y|\) khi \(y\ne0\).

**Câu 4.** Vì sao residual nhỏ chưa chắc sai số nghiệm nhỏ?

**Đáp án:** Vì độ nhạy của bài toán có thể khuếch đại nhiễu. Bài toán có điều kiện xấu có thể có residual nhỏ nhưng sai số tiến lớn.

**Câu 5.** Nếu \(|\tilde f(x)-f(x)|\le\varepsilon\) đều và \(\tilde x\) tối ưu chính xác cho \(\tilde f\), ta có bảo đảm gì?

**Đáp án:** \(f(\tilde x)-OPT_f\le2\varepsilon\), với cùng tập khả thi và giả thiết sai số đều trên toàn miền.

**Câu 6.** Nếu chỉ biết sai số trung bình của hàm thay thế nhỏ, có thể kết luận sai số tại mọi phương án nhỏ không?

**Đáp án:** Không. Sai số trung bình theo phân phối không tạo ra cận đều; một số điểm hiếm vẫn có thể sai rất lớn.

**Câu 7.** Big-O và hệ số xấp xỉ nghiệm mô tả điều gì?

**Đáp án:** Big-O mô tả tốc độ tăng chi phí tính toán theo kích thước đầu vào; hệ số xấp xỉ mô tả chất lượng giá trị mục tiêu của nghiệm trả về so với tối ưu.

**Câu 8.** Khi kết hợp sai số mô hình, tối ưu hóa và số học, cần chú ý điều gì?

**Đáp án:** Chỉ cộng các cận cộng cùng đại lượng và đơn vị; với sai số nhân phải kết hợp hệ số đúng cách; luôn ghi rõ miền, mẫu số và phạm vi bảo đảm.

## Kết luận

Xấp xỉ nghiệm, xấp xỉ số học và xấp xỉ hàm chi phí là ba tầng khác nhau. Xấp xỉ nghiệm nói về chất lượng phương án so với tối ưu; xấp xỉ số học nói về sai khác giữa giá trị máy tính và giá trị toán học; xấp xỉ hàm chi phí nói về độ trung thực của mô hình thay thế so với hàm thật. Một hệ thống có thể mắc cả ba loại sai số cùng lúc. Muốn đưa ra bảo đảm đáng tin cậy, cần nêu đúng đối tượng, chọn thước đo phù hợp, xác định miền và loại bảo đảm, rồi kết hợp các sai số bằng công thức có giả thiết rõ ràng. Phân tích thời gian, bộ nhớ và I/O vẫn cần thiết vì độ chính xác luôn được tạo ra trong một ngân sách tính toán hữu hạn.
