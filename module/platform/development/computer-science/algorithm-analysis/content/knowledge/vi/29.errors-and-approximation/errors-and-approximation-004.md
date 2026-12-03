# Điều kiện giá trị mục tiêu để tỉ số xấp xỉ có nghĩa

Tỉ số xấp xỉ (*approximation ratio*) so sánh giá trị mục tiêu của nghiệm do thuật toán tạo ra với giá trị tối ưu. Cách đo này rất hữu ích cho bài toán tối ưu hóa, nhưng chỉ có ý nghĩa khi mẫu số khác 0 và dấu của các giá trị mục tiêu phù hợp với phép chia.

Với bài toán tối thiểu hóa, tỉ số thường là chi phí thuật toán chia cho chi phí tối ưu. Với bài toán tối đa hóa, ta đảo chiều để tỉ số vẫn ít nhất bằng 1. Nếu giá trị tối ưu bằng 0 hoặc mục tiêu có thể âm, công thức quen thuộc có thể không xác định hoặc dẫn đến kết luận sai. Vì vậy, trước khi phát biểu một bảo đảm xấp xỉ, cần kiểm tra miền giá trị của hàm mục tiêu và xử lý riêng các trường hợp biên.

## 1. Định nghĩa nghiệm và giá trị tối ưu

Gọi \(I\) là một thể hiện của bài toán và \(\mathcal F(I)\) là tập các nghiệm khả thi (*feasible solutions*). Hàm mục tiêu được ký hiệu là \(f_I(s)\), với \(s\in\mathcal F(I)\).

Với bài toán tối thiểu hóa:

\[
\boxed{
OPT(I)=\min_{s\in\mathcal F(I)}f_I(s).
}
\]

Với bài toán tối đa hóa:

\[
\boxed{
OPT(I)=\max_{s\in\mathcal F(I)}f_I(s).
}
\]

Gọi \(A(I)\) là nghiệm mà thuật toán trả về. Giá trị thuật toán đạt được là:

\[
ALG(I)=f_I(A(I)).
\]

Trước khi so sánh \(ALG(I)\) với \(OPT(I)\), cần xác nhận:

1. Thuật toán trả về một nghiệm.
2. Nghiệm đó thuộc \(\mathcal F(I)\), tức thỏa mọi ràng buộc.
3. Hàm mục tiêu được tính theo cùng một quy ước cho nghiệm thuật toán và nghiệm tối ưu.

Một nghiệm không khả thi không thể được xem là nghiệm xấp xỉ chỉ vì giá trị số của nó nhỏ hoặc lớn.

## 2. Tỉ số xấp xỉ cho bài toán tối thiểu hóa

Với bài toán tối thiểu hóa, mọi nghiệm khả thi đều có chi phí ít nhất bằng tối ưu:

\[
ALG(I)\ge OPT(I).
\]

Nếu các giá trị mục tiêu không âm và \(OPT(I)>0\), tỉ số xấp xỉ được định nghĩa:

\[
\boxed{
\rho_A(I)=\frac{ALG(I)}{OPT(I)}.
}
\]

Thuật toán là \(\rho\)-approximation nếu với mọi thể hiện thuộc miền xét:

\[
\boxed{
ALG(I)\le\rho\cdot OPT(I),
\qquad \rho\ge1.
}
\]

Ví dụ, nếu nghiệm tối ưu có chi phí 100 và thuật toán trả về nghiệm có chi phí 120:

\[
\rho_A(I)=\frac{120}{100}=1.2.
\]

Thuật toán có tỉ số 1.2 trên thể hiện đó, nghĩa là chi phí của nghiệm tìm được không vượt quá 1.2 lần chi phí tối ưu.

## 3. Tỉ số xấp xỉ cho bài toán tối đa hóa

Với bài toán tối đa hóa, nghiệm khả thi không thể có giá trị lớn hơn tối ưu:

\[
ALG(I)\le OPT(I).
\]

Khi \(OPT(I)>0\) và \(ALG(I)>0\), có thể định nghĩa:

\[
\boxed{
\rho_A(I)=\frac{OPT(I)}{ALG(I)}.
}
\]

Thuật toán là \(\rho\)-approximation nếu:

\[
\boxed{
ALG(I)\ge\frac{OPT(I)}{\rho},
\qquad \rho\ge1.
}
\]

Ví dụ, nếu giá trị tối ưu là 200 và thuật toán đạt 160:

\[
\rho_A(I)=\frac{200}{160}=1.25.
\]

Nghiệm của thuật toán đạt ít nhất \(1/1.25=80\%\) giá trị tối ưu.

Một cách phát biểu tương đương thường dùng là:

\[
ALG(I)\ge(1-\varepsilon)OPT(I)
\]

với \(0\le\varepsilon<1\). Khi đó tỉ số xấp xỉ không vượt quá:

\[
\rho=\frac{1}{1-\varepsilon}.
\]

## 4. Vì sao mẫu số phải khác 0?

Tỉ số là phép chia. Nếu \(OPT(I)=0\), các biểu thức:

\[
\frac{ALG(I)}{OPT(I)}
\qquad\text{hoặc}\qquad
\frac{OPT(I)}{ALG(I)}
\]

có thể không xác định.

### Bài toán tối thiểu hóa có tối ưu bằng 0

Giả sử mọi chi phí đều không âm và:

\[
OPT(I)=0.
\]

Nếu viết bảo đảm nhân:

\[
ALG(I)\le\rho\cdot OPT(I),
\]

thì bất đẳng thức trở thành:

\[
ALG(I)\le0.
\]

Vì \(ALG(I)\ge0\), thuật toán buộc phải trả về nghiệm có chi phí đúng bằng 0. Đây là yêu cầu mạnh hơn nhiều so với một tỉ số thông thường; công thức tỉ số vẫn không xác định vì mẫu số bằng 0.

Ví dụ, trong bài toán đường đi ngắn nhất với trọng số cạnh không âm, có thể tồn tại đường đi có tổng trọng số 0. Nếu \(OPT=0\) nhưng thuật toán trả về đường đi chi phí 1, không thể nói thuật toán có tỉ số 2 vì:

\[
\frac{1}{0}
\]

không xác định. Nếu muốn bảo đảm nhân trên cả miền đầu vào, thuật toán phải tìm được đường đi chi phí 0 mỗi khi tối ưu bằng 0.

### Bài toán tối đa hóa có tối ưu bằng 0

Với bài toán tối đa hóa, nếu \(OPT=0\) và mọi giá trị khả thi đều không âm, mọi nghiệm khả thi đều có giá trị 0. Khi đó điều kiện:

\[
ALG\ge\frac{OPT}{\rho}
\]

trở thành \(ALG\ge0\), luôn đúng nhưng không đo được chất lượng tương đối. Tỉ số không cung cấp thông tin hữu ích về mức xấp xỉ.

Vì vậy, khi miền bài toán có thể chứa \(OPT=0\), cần:

- Xử lý riêng các thể hiện có tối ưu bằng 0.
- Chứng minh thuật toán nhận biết và trả về nghiệm tối ưu trong trường hợp đó, nếu mục tiêu yêu cầu bảo đảm nhân.
- Hoặc dùng một bảo đảm cộng hay một thước đo sai số khác phù hợp.

## 5. Vì sao giá trị mục tiêu âm gây vấn đề?

Tỉ số xấp xỉ chuẩn dựa trên giả thiết giá trị mục tiêu có dấu phù hợp, thường là không âm. Nếu mục tiêu có thể âm, phép chia có thể đảo chiều ý nghĩa “tốt hơn” và “xấu hơn”.

Xét bài toán tối thiểu hóa có:

\[
OPT=-10,\qquad ALG=-5.
\]

Nghiệm thuật toán tệ hơn vì \(-5>-10\), tức chi phí cao hơn. Nhưng tỉ số thông thường là:

\[
\frac{ALG}{OPT}=\frac{-5}{-10}=0.5.
\]

Con số nhỏ hơn 1 lại có vẻ như thuật toán tốt hơn tối ưu, trái với ý nghĩa cần đo.

Với bài toán tối đa hóa có giá trị âm, vấn đề tương tự xuất hiện. Nếu:

\[
OPT=-5,\qquad ALG=-10,
\]

nghiệm thuật toán kém hơn, nhưng:

\[
\frac{OPT}{ALG}=\frac{-5}{-10}=0.5.
\]

Do đó, khi hàm mục tiêu có thể âm, không nên dùng trực tiếp tỉ số chuẩn. Có thể dùng khoảng cách cộng:

- Tối thiểu hóa: \(ALG-OPT\ge0\).
- Tối đa hóa: \(OPT-ALG\ge0\).

Hoặc dùng một chuẩn hóa khác có ý nghĩa đối với bài toán, nhưng phải định nghĩa rõ và chứng minh bảo đảm theo chuẩn hóa đó.

## 6. Sai số cộng và sai số tương đối

Khi \(OPT=0\) hoặc mục tiêu có thể âm, sai số cộng thường dễ diễn giải hơn tỉ số nhân.

Với bài toán tối thiểu hóa:

\[
\boxed{ALG(I)-OPT(I)\le\delta.}
\]

Với bài toán tối đa hóa:

\[
\boxed{OPT(I)-ALG(I)\le\delta.}
\]

Ở đây \(\delta\ge0\) là mức sai số tuyệt đối cho phép. Bảo đảm cộng vẫn có nghĩa khi tối ưu bằng 0 và không cần chia cho giá trị mục tiêu.

Nếu muốn đo sai số tương đối, có thể dùng:

\[
\frac{|ALG(I)-OPT(I)|}{|OPT(I)|},
\]

nhưng biểu thức này vẫn không xác định khi \(OPT(I)=0\). Một cách chuẩn hóa có ngưỡng là:

\[
\frac{|ALG(I)-OPT(I)|}
{\max(1,|OPT(I)|)}.
\]

Đại lượng này luôn xác định, nhưng nó là một thước đo sai số đã chuẩn hóa; không được tự động gọi là tỉ số xấp xỉ chuẩn của bài toán.

### Kết hợp sai số cộng và nhân

Một bảo đảm kết hợp có thể có dạng:

Với bài toán tối thiểu hóa:

\[
ALG(I)\le\rho OPT(I)+\delta.
\]

Với bài toán tối đa hóa:

\[
ALG(I)\ge\frac{OPT(I)}{\rho}-\delta.
\]

Số hạng \(\delta\) kiểm soát sai số tuyệt đối, còn \(\rho\) kiểm soát phần sai số tỷ lệ với giá trị tối ưu. Cần nêu rõ miền đầu vào, dấu của hàm mục tiêu và ý nghĩa các hằng số.

## 7. Tỉ số không bất biến khi cộng hằng số vào mục tiêu

Nhân mọi giá trị mục tiêu với một hằng số dương không làm thay đổi tỉ số:

\[
\frac{\lambda ALG}{\lambda OPT}
=\frac{ALG}{OPT},
\qquad \lambda>0.
\]

Nhưng cộng một hằng số vào mọi giá trị mục tiêu có thể thay đổi tỉ số.

Ví dụ, với bài toán tối thiểu hóa:

\[
OPT=10,\qquad ALG=12.
\]

Tỉ số ban đầu:

\[
\frac{12}{10}=1.2.
\]

Nếu cộng 100 vào mọi giá trị mục tiêu, nghiệm tối ưu có giá trị 110 và nghiệm thuật toán có giá trị 112:

\[
\frac{112}{110}\approx1.018.
\]

Tỉ số giảm đáng kể dù thứ tự các nghiệm và khoảng cách tuyệt đối giữa hai giá trị không thay đổi. Điều đó cho thấy tỉ số phụ thuộc vào mốc 0 của hàm mục tiêu.

Vì vậy, không nên tự ý cộng một hằng số để tránh trường hợp \(OPT=0\) rồi tuyên bố vẫn giữ nguyên bảo đảm xấp xỉ. Phép biến đổi mục tiêu phải được chứng minh là bảo toàn loại bảo đảm đang sử dụng.

## 8. Ví dụ: chọn bảo đảm phù hợp

Xét một bài toán tối thiểu hóa có chi phí không âm. Ta gặp ba loại thể hiện:

| Thể hiện | \(OPT\) | \(ALG\) | Tỉ số \(ALG/OPT\) | Cách diễn giải |
|---|---:|---:|---:|---|
| A | 100 | 120 | 1.2 | Tỉ số có nghĩa; nghiệm không quá 1.2 lần tối ưu |
| B | 0 | 0 | Không xác định | Thuật toán tìm đúng giá trị 0; cần phát biểu riêng |
| C | 0 | 5 | Không xác định | Không đạt bảo đảm nhân với bất kỳ \(\rho\) hữu hạn nào |

Nếu thuật toán chỉ bảo đảm:

\[
ALG\le OPT+5,
\]

thì thể hiện C thỏa sai số cộng 5, còn thể hiện B có sai số 0. Bảo đảm cộng có thể phù hợp hơn khi giá trị tối ưu nhỏ hoặc bằng 0.

## 9. Liên hệ với PTAS và FPTAS

Một lược đồ xấp xỉ thời gian đa thức (*PTAS*) cho bài toán tối thiểu hóa thường nhận tham số \(\varepsilon>0\) và trả nghiệm thỏa:

\[
ALG(I)\le(1+\varepsilon)OPT(I).
\]

Với bài toán tối đa hóa:

\[
ALG(I)\ge(1-\varepsilon)OPT(I).
\]

Các phát biểu này thường giả định giá trị tối ưu không âm và xử lý riêng trường hợp tối ưu bằng 0. Nếu \(OPT=0\), bảo đảm nhân cho bài toán tối thiểu hóa yêu cầu \(ALG=0\); nếu không, công thức tỉ số không xác định.

Một FPTAS (*fully polynomial-time approximation scheme*) còn yêu cầu thời gian chạy đa thức theo cả kích thước đầu vào và \(1/\varepsilon\). Điều kiện về miền giá trị mục tiêu vẫn quan trọng: một lược đồ xấp xỉ phải nêu cách xử lý các thể hiện có tối ưu bằng 0 hoặc giá trị mục tiêu ngoài miền không âm.

## 10. Bảng kiểm trước khi phát biểu tỉ số xấp xỉ

Trước khi viết “thuật toán là \(\rho\)-approximation”, hãy kiểm tra:

1. Bài toán là tối thiểu hóa hay tối đa hóa?
2. Thuật toán luôn trả về nghiệm khả thi không?
3. Giá trị mục tiêu có luôn không âm không?
4. Có thể có \(OPT=0\) không?
5. Nếu \(OPT=0\), thuật toán có bắt buộc phải đạt đúng 0 không?
6. Có giá trị mục tiêu âm không?
7. Mẫu số của tỉ số có luôn dương trên miền đầu vào đang xét không?
8. Bảo đảm là nhân, cộng hay kết hợp cả hai?
9. Có phép biến đổi mục tiêu nào làm thay đổi mốc 0 hoặc tỉ số không?
10. Các trường hợp biên có được phát biểu riêng không?

Nếu câu trả lời cho điều kiện mẫu số dương là Không, cần chọn một định nghĩa khác hoặc thu hẹp miền áp dụng và nêu rõ ngoại lệ.

## 11. Những lỗi thường gặp

- **Dùng cùng công thức cho tối thiểu hóa và tối đa hóa:** chiều của tỉ số phải đảo để tỉ số xấp xỉ ít nhất bằng 1.
- **Chia cho \(OPT=0\):** tỉ số không xác định; phải xử lý riêng hoặc dùng sai số cộng.
- **Dùng tỉ số với mục tiêu âm:** dấu âm có thể làm một nghiệm tệ trông như có tỉ số tốt.
- **Bỏ qua tính khả thi:** giá trị mục tiêu tốt không bù được việc nghiệm vi phạm ràng buộc.
- **Cộng hằng số để tránh mẫu số 0:** phép tịnh tiến có thể thay đổi tỉ số và không tự bảo toàn bảo đảm.
- **Nhầm sai số cộng với sai số tương đối:** hai bảo đảm có ý nghĩa khác nhau khi giá trị tối ưu nhỏ.
- **Gọi mọi chuẩn hóa là tỉ số xấp xỉ:** phải nêu rõ mẫu số và chứng minh thước đo phản ánh chất lượng nghiệm.
- **Bỏ qua thể hiện biên trong PTAS/FPTAS:** bảo đảm nhân vẫn cần xử lý đúng trường hợp tối ưu bằng 0.

Tỉ số xấp xỉ chỉ có ý nghĩa khi hàm mục tiêu và miền giá trị cho phép phép chia phản ánh đúng chất lượng nghiệm. Với bài toán tối thiểu hóa, thường cần giá trị mục tiêu không âm và \(OPT>0\); với bài toán tối đa hóa, cần quy ước tương ứng để mẫu số dương. Khi tối ưu bằng 0 hoặc mục tiêu có thể âm, nên xử lý riêng hoặc dùng sai số cộng hay một thước đo chuẩn hóa được định nghĩa rõ. Nêu điều kiện giá trị mục tiêu là một phần của chứng minh xấp xỉ, không phải chi tiết phụ.
