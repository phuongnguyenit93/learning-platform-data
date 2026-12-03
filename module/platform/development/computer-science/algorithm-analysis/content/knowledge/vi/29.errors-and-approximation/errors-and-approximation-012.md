# Phân biệt xấp xỉ nghiệm, xấp xỉ số học và xấp xỉ một hàm chi phí

Từ “xấp xỉ” xuất hiện trong nhiều phần của khoa học máy tính, nhưng không phải lúc nào cũng nói về cùng một việc. Một thuật toán tối ưu xấp xỉ có thể trả về một lời giải khả thi nhưng chưa chắc tối ưu. Một phương pháp số có thể tính gần đúng giá trị toán học vì máy chỉ lưu hữu hạn bit. Một mô hình phân tích có thể dùng hàm chi phí đơn giản để dự đoán số phép toán hoặc thời gian chạy. Ba trường hợp này có đối tượng, sai số và cách chứng minh khác nhau.

Phân biệt đúng giúp tránh những kết luận sai như: “thuật toán có sai số 1%” nhưng không nói sai số của lời giải, giá trị số hay dự đoán thời gian; hoặc dùng cận \(O(n\log n)\) như thể đó là thời gian chạy chính xác. Mỗi phát biểu xấp xỉ cần nêu rõ đại lượng thật, đại lượng thay thế, cách đo sai lệch và điều kiện mà bảo đảm có hiệu lực.

## 1. Ba đối tượng xấp xỉ khác nhau

Có thể bắt đầu bằng ba câu hỏi:

1. **Xấp xỉ nghiệm:** lời giải tìm được tốt đến mức nào so với lời giải tối ưu của bài toán?
2. **Xấp xỉ số học:** giá trị số được tính gần giá trị toán học chính xác đến mức nào?
3. **Xấp xỉ hàm chi phí:** mô hình dùng để dự đoán tài nguyên có gần chi phí thực tế hoặc số phép toán thật đến mức nào?

| Loại xấp xỉ | Đối tượng thật | Đối tượng gần đúng | Cách đánh giá thường dùng |
|---|---|---|---|
| Xấp xỉ nghiệm | Giá trị tối ưu hoặc nghiệm tối ưu | Lời giải khả thi do thuật toán tạo ra | Tỷ lệ xấp xỉ, sai số cộng |
| Xấp xỉ số học | Giá trị toán học chính xác | Giá trị dấu phẩy động, phân số rút gọn hoặc giá trị tính gần đúng | Sai số tuyệt đối, tương đối, ULP, khoảng sai số |
| Xấp xỉ hàm chi phí | Số phép toán hoặc tài nguyên thực tế | Hàm phân tích, mô hình hồi quy hoặc hàm tiệm cận | Sai số dự đoán, cận trên/dưới, độ phù hợp mô hình |

Ba loại có thể xuất hiện cùng lúc trong một hệ thống. Ví dụ, một thuật toán xấp xỉ tìm đường đi có thể dùng phép tính dấu phẩy động để đánh giá trọng số và dùng mô hình \(O(E\log V)\) để phân tích chi phí. Khi đó cần tách riêng chất lượng đường đi, sai số số học và sai số của mô hình thời gian.

## 2. Xấp xỉ nghiệm trong bài toán tối ưu

Trong bài toán tối ưu, ta có một tập lời giải khả thi \(\mathcal{F}\) và một hàm mục tiêu \(f(x)\). Với bài toán tối thiểu hóa:

\[
\operatorname{OPT}=\min_{x\in\mathcal{F}}f(x)
\]

Thuật toán xấp xỉ trả về một lời giải khả thi \(\widehat x\in\mathcal{F}\), với giá trị:

\[
\operatorname{ALG}=f(\widehat x)
\]

Nếu không thể tìm nghiệm tối ưu trong thời gian hoặc tài nguyên cho phép, mục tiêu là bảo đảm \(f(\widehat x)\) gần \(\operatorname{OPT}\) theo một tiêu chí đã định.

### Tỷ lệ xấp xỉ cho bài toán tối thiểu hóa

Một thuật toán có tỷ lệ xấp xỉ \(\rho\geq1\) nếu với mọi đầu vào hợp lệ:

\[
\boxed{\operatorname{ALG}\leq\rho\operatorname{OPT}}
\]

Ví dụ, \(\rho=2\) có nghĩa chi phí lời giải thuật toán trả về không vượt quá hai lần chi phí tối ưu.

### Tỷ lệ xấp xỉ cho bài toán tối đa hóa

Với bài toán tối đa hóa, thuật toán không nên trả về giá trị thấp hơn OPT. Một quy ước thường dùng là:

\[
\boxed{\operatorname{ALG}\geq\frac{\operatorname{OPT}}{\rho}}
\]

Ở đây \(\rho\geq1\). Tỷ lệ càng gần 1 thì bảo đảm càng tốt.

Phải xác định bài toán tối thiểu hóa hay tối đa hóa trước khi viết tỷ lệ; nếu dùng cùng một bất đẳng thức cho cả hai loại, chiều bảo đảm có thể bị đảo sai.

## 3. Xấp xỉ cộng và xấp xỉ nhân

Không phải bài toán nào cũng dùng tỷ lệ nhân. Một thuật toán có thể được đánh giá bằng sai số cộng:

\[
f(\widehat x)\leq\operatorname{OPT}+\varepsilon
\]

cho bài toán tối thiểu hóa, trong đó \(\varepsilon\) là ngân sách sai số tuyệt đối.

Một bảo đảm nhân có dạng:

\[
f(\widehat x)\leq(1+\varepsilon)\operatorname{OPT}
\]

Hai dạng có ý nghĩa khác nhau. Sai số cộng phù hợp khi chênh lệch tuyệt đối có ý nghĩa trong thang đo. Sai số nhân phù hợp khi chất lượng được đánh giá theo tỷ lệ.

Nếu \(\operatorname{OPT}\) rất lớn, sai số cộng cố định có thể rất nhỏ tương đối. Nếu \(\operatorname{OPT}\) gần 0, tỷ lệ nhân có thể không ổn định hoặc không hữu ích; khi đó cần dùng sai số cộng hoặc một thước đo khác.

## 4. Ví dụ: xấp xỉ bài toán Vertex Cover

Cho đồ thị vô hướng \(G=(V,E)\). Vertex Cover là tập đỉnh \(C\subseteq V\) sao cho mỗi cạnh có ít nhất một đầu mút nằm trong \(C\). Mục tiêu là tìm tập phủ có số đỉnh nhỏ nhất.

Một thuật toán 2-xấp xỉ đơn giản:

1. Khởi tạo \(C=\varnothing\).
2. Chọn một cạnh chưa được phủ \((u,v)\).
3. Thêm cả \(u\) và \(v\) vào \(C\).
4. Xóa hoặc đánh dấu mọi cạnh đã được phủ.
5. Lặp đến khi không còn cạnh chưa được phủ.

Tập \(C\) là khả thi vì mỗi cạnh được chọn đã có hai đầu mút trong tập, còn mọi cạnh bị loại ở bước sau đều kề với một đỉnh đã được thêm vào.

Các cạnh được chọn trong quá trình lặp đôi một không kề nhau; chúng tạo thành một matching \(M\). Mọi vertex cover phải chọn ít nhất một đầu mút cho mỗi cạnh trong matching, nên:

\[
|C^*|\geq|M|
\]

Thuật toán thêm hai đầu mút cho mỗi cạnh được chọn, do đó:

\[
|C|=2|M|\leq2|C^*|
\]

Vậy thuật toán là 2-xấp xỉ cho bài toán tối thiểu hóa Vertex Cover.

Điều cần nhấn mạnh: bảo đảm nói về kích thước tập phủ so với tập phủ tối ưu. Nó không nói mỗi đỉnh được chọn có “sai số 2”, cũng không phải sai số làm tròn số học.

## 5. Ví dụ: xấp xỉ cho bài toán người bán hàng (TSP)

Với TSP metric, khoảng cách thỏa bất đẳng thức tam giác. Một thuật toán 2-xấp xỉ kinh điển:

1. Tính cây khung nhỏ nhất (MST).
2. Đi theo thứ tự DFS của cây, tạo một hành trình đóng.
3. Khi gặp một đỉnh đã thăm, bỏ qua lần xuất hiện lặp và đi trực tiếp đến đỉnh tiếp theo chưa thăm.

Trọng số MST không lớn hơn chi phí chu trình TSP tối ưu vì bỏ một cạnh khỏi chu trình tối ưu tạo thành một cây khung:

\[
w(\mathrm{MST})\leq\operatorname{OPT}
\]

Nếu đi theo một vòng Euler trên cây được nhân đôi, tổng trọng số là:

\[
2w(\mathrm{MST})\leq2\operatorname{OPT}
\]

Bất đẳng thức tam giác bảo đảm shortcut qua các đỉnh đã thăm không làm tăng tổng chi phí. Vì vậy, hành trình thu được có chi phí không vượt \(2\operatorname{OPT}\).

Điều kiện metric là thiết yếu cho bước shortcut. Với TSP tổng quát không có bất đẳng thức tam giác, lập luận này không bảo đảm cùng tỷ lệ.

## 6. PTAS và FPTAS

Một PTAS (Polynomial-Time Approximation Scheme) là một họ thuật toán, nhận tham số \(\varepsilon>0\), sao cho với mỗi \(\varepsilon\) cố định, thuật toán trả lời với bảo đảm xấp xỉ \(1+\varepsilon\) (cho bài toán tối thiểu hóa) trong thời gian đa thức theo kích thước đầu vào.

Một FPTAS (Fully Polynomial-Time Approximation Scheme) còn yêu cầu thời gian đa thức theo cả kích thước đầu vào và \(1/\varepsilon\). Do đó, FPTAS cho phép yêu cầu độ chính xác cao hơn bằng cách giảm \(\varepsilon\), nhưng chi phí có thể tăng khi \(1/\varepsilon\) tăng.

Hai khái niệm này nói về chất lượng lời giải và thời gian chạy của thuật toán xấp xỉ. Chúng không phải là độ chính xác dấu phẩy động \(p\)-bit. Tham số \(\varepsilon\) kiểm soát khoảng cách tới nghiệm tối ưu; tham số \(p\) kiểm soát độ phân giải biểu diễn số trong phép tính.

## 7. Xấp xỉ số học

Trong tính toán số, ta muốn tính một giá trị toán học \(x\) nhưng máy chỉ có thể lưu một tập hữu hạn giá trị. Thuật toán trả về \(\widehat x\), gần với \(x\).

Hai thước đo cơ bản:

\[
e_{\mathrm{abs}}=|\widehat x-x|
\]

\[
e_{\mathrm{rel}}=\frac{|\widehat x-x|}{|x|}
\quad(x\ne0)
\]

Sai số tuyệt đối đo chênh lệch theo đơn vị của đại lượng. Sai số tương đối đo chênh lệch so với độ lớn của giá trị đúng.

Ví dụ, nếu \(x=1000\) và \(\widehat x=999\), sai số tuyệt đối là 1 và sai số tương đối là 0,1%. Nếu \(x=0{,}001\) và \(\widehat x=0{,}002\), sai số tuyệt đối cũng là 0,001 nhưng sai số tương đối là 100%. Vì vậy, cùng sai số tuyệt đối không có nghĩa chất lượng tương đối giống nhau.

## 8. Làm tròn và cắt cụt

Một số thực có thể có vô hạn chữ số nhị phân. Khi chỉ giữ \(p\) bit, ta cần lượng tử hóa:

- **Làm tròn (rounding):** chọn số biểu diễn gần nhất theo quy tắc làm tròn.
- **Cắt cụt (truncation):** bỏ phần bit hoặc chữ số vượt quá độ chính xác cho phép.

Với số fixed-point có \(p\) bit sau dấu nhị phân, bước lượng tử là:

\[
\Delta=2^{-p}
\]

Làm tròn đến giá trị gần nhất cho sai số tuyệt đối không vượt:

\[
|\widehat x-x|\leq\frac{\Delta}{2}
=2^{-(p+1)}
\]

Cắt cụt có thể tạo sai số gần \(\Delta\) theo hướng phụ thuộc dấu và quy tắc biểu diễn. Làm tròn thường có cận sai số đơn lẻ nhỏ hơn, nhưng không có nghĩa tổng sai số qua nhiều phép toán luôn nhỏ nhất trong mọi thuật toán.

## 9. Sai số tích lũy qua nhiều phép toán

Mô hình làm tròn số dấu phẩy động thường viết:

\[
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),
\qquad|\delta|\leq u
\]

trong đó \(u\) là unit roundoff và \(\circ\) là phép toán cơ bản. Với \(k\) phép toán liên tiếp, một cận thường dùng là:

\[
\prod_{i=1}^{k}(1+\delta_i)=1+\theta_k,
\qquad|\theta_k|\leq\gamma_k
\]

với:

\[
\gamma_k=\frac{ku}{1-ku},\qquad ku<1
\]

Khi \(ku\) nhỏ, \(\gamma_k\) xấp xỉ \(ku\). Cận này mô tả mức tích lũy sai số tương đối trong một số chuỗi phép toán dưới giả định mô hình làm tròn.

Tuy nhiên, sai số đầu ra còn phụ thuộc cách thuật toán kết hợp các phép toán và độ nhạy của bài toán. Một phép trừ hai số gần nhau có thể làm sai số tương đối của kết quả tăng mạnh do triệt tiêu số học.

## 10. Conditioning và stability

Hai khái niệm thường bị nhầm:

- **Conditioning (điều kiện bài toán):** độ nhạy của đáp án chính xác khi đầu vào bị nhiễu.
- **Stability (độ ổn định thuật toán):** mức độ thuật toán khuếch đại hoặc kiểm soát sai số phát sinh trong quá trình tính.

Một bài toán có điều kiện xấu có thể nhạy với sai số đầu vào ngay cả khi dùng thuật toán ổn định. Một thuật toán không ổn định có thể tạo sai số lớn ngay cả trên bài toán có điều kiện tốt.

Ví dụ, với \(f(x)=1/x\), số điều kiện tương đối cục bộ có độ lớn:

\[
\kappa_{\mathrm{rel}}(x)
=\left|\frac{x f'(x)}{f(x)}\right|=1
\]

trên miền \(x\ne0\). Bài toán có điều kiện tương đối tốt ở đây. Nhưng nếu thuật toán tính một biểu thức bằng cách trừ hai số gần bằng nhau, cách triển khai vẫn có thể mất nhiều chữ số có nghĩa.

Tăng độ chính xác \(p\) giúp giảm sai số làm tròn, nhưng không thay thế việc chọn thuật toán ổn định hoặc phân tích điều kiện bài toán.

## 11. Xấp xỉ một hàm chi phí

Trong phân tích thuật toán, ta thường không biết hoặc không cần biểu thức chính xác của chi phí thực. Ta dùng một hàm \(\widetilde C(n)\) để mô tả hoặc dự đoán chi phí \(C(n)\).

Ví dụ:

- Đếm số phép so sánh bằng một biểu thức theo \(n\).
- Dùng \(an\log n+bn+c\) để khớp dữ liệu benchmark.
- Dùng \(O(n\log n)\) để mô tả tốc độ tăng tiệm cận.
- Dùng một mô hình I/O theo số khối truyền.

Đây là xấp xỉ **chi phí**, không phải xấp xỉ nghiệm hay xấp xỉ số học. Đại lượng thay thế có thể là số phép toán, thời gian CPU, dung lượng bộ nhớ, số lần I/O hoặc năng lượng.

Một mô hình chi phí cần chỉ rõ:

1. Đại lượng thật \(C(n)\) được đo hoặc định nghĩa như thế nào.
2. Hàm thay thế \(\widetilde C(n)\) được xây dựng từ phân tích hay dữ liệu đo.
3. Sai lệch giữa hai hàm được đánh giá bằng tiêu chí nào.
4. Mô hình có hiệu lực trên miền kích thước và môi trường nào.

## 12. Big-O không phải là hàm dự đoán thời gian chính xác

Nếu:

\[
C(n)=O(n\log n)
\]

thì tồn tại hằng số \(c,n_0>0\) sao cho:

\[
C(n)\leq c n\log n
\quad\text{với mọi }n\geq n_0
\]

Big-O là cận trên tiệm cận, không cho biết thời gian chính xác ở một kích thước đầu vào cụ thể. Nó không nói hằng số \(c\), chi phí khởi tạo hoặc tác động của cache.

Nếu:

\[
C(n)=\Theta(n\log n)
\]

thì \(C(n)\) và \(n\log n\) cùng bậc tăng trưởng, nhưng vẫn không bằng nhau về giá trị.

Để dự đoán thời gian chạy, có thể cần mô hình có hằng số:

\[
\widetilde C(n)=an\log_2n+bn+c
\]

Các hệ số có thể được ước lượng từ benchmark. Mô hình này hữu ích cho dự đoán trong miền dữ liệu đã đo, nhưng phải kiểm tra sai số và tránh ngoại suy xa khỏi miền hiệu chỉnh.

## 13. Xấp xỉ hàm chi phí bằng dữ liệu thực nghiệm

Giả sử đo thời gian chạy ở các kích thước \(n_1,\ldots,n_k\), thu được \(t_1,\ldots,t_k\). Ta có thể chọn một họ hàm:

\[
\widetilde C(n;\theta)
\]

với tham số \(\theta\), rồi tìm tham số làm giảm sai lệch giữa dự đoán và số đo.

Ví dụ, nếu giả thuyết thuật toán có thời gian gần \(an\log n+bn+c\), ta ước lượng \(a,b,c\) từ dữ liệu. Sau đó đánh giá:

- Sai số tuyệt đối: \(|t_i-\widetilde C(n_i)|\).
- Sai số tương đối: \(|t_i-\widetilde C(n_i)|/t_i\), nếu \(t_i>0\).
- Sai số trung bình hoặc RMSE trên tập kiểm tra.
- Độ ổn định của tham số khi thay đổi tập benchmark.

Không nên chỉ đo và khớp trên cùng một tập dữ liệu rồi kết luận mô hình dự đoán tốt. Nên tách dữ liệu hiệu chỉnh và dữ liệu kiểm tra, hoặc dùng cross-validation khi phù hợp.

Thời gian chạy thực tế còn chịu ảnh hưởng của CPU, compiler, hệ điều hành, cache, phân bổ bộ nhớ, tải nền và cách sinh đầu vào. Vì vậy, mô hình đo được chỉ có hiệu lực trong điều kiện đã nêu.

## 14. Xấp xỉ một hàm bằng hàm đơn giản hơn trong phân tích

Một số phép xấp xỉ giúp biến tổng hoặc truy hồi phức tạp thành biểu thức dễ phân tích.

Ví dụ, với tổng:

\[
\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2)
\]

Ta có thể dùng tích phân để ước lượng:

\[
\sum_{i=1}^{n}i
\approx\int_0^n x\,dx
=\frac{n^2}{2}
\]

Biểu thức tích phân là xấp xỉ giá trị tổng, còn \(\Theta(n^2)\) là mô tả bậc tăng trưởng. Hai phát biểu có mục đích khác nhau.

Khi thay tổng bằng tích phân, cần kiểm soát sai số hoặc dùng bất đẳng thức tích phân để chứng minh cận. Nếu chỉ cần bậc tiệm cận, có thể không cần sai số tuyệt đối chính xác; nếu cần dự đoán số phép toán ở \(n\) cụ thể, phần sai lệch và các hằng số có thể quan trọng.

## 15. Hàm mục tiêu thay thế (surrogate objective)

Trong tối ưu hóa, đôi khi hàm mục tiêu thật khó tính hoặc không khả vi. Ta có thể tối ưu một hàm thay thế \(\widetilde f(x)\) dễ xử lý hơn.

Ví dụ:

- Dùng hàm trơn để xấp xỉ hàm có điểm gãy.
- Dùng hàm lồi thay thế để tìm một nghiệm có thể phân tích.
- Dùng loss surrogate trong học máy để tối ưu thay cho lỗi phân loại trực tiếp.
- Dùng chi phí ước lượng để chọn kế hoạch truy vấn hoặc lịch thực thi.

Điều quan trọng là tối ưu \(\widetilde f\) không tự động bảo đảm tối ưu \(f\). Cần có quan hệ giữa hai hàm, chẳng hạn:

\[
|f(x)-\widetilde f(x)|\leq\varepsilon
\]

trên miền khả thi, hoặc một cận nhân:

\[
\widetilde f(x)\leq\alpha f(x)
\]

với điều kiện phù hợp. Nếu không có quan hệ sai số, nghiệm tối ưu của hàm thay thế có thể rất kém theo mục tiêu thật.

## 16. Kết hợp nhiều loại xấp xỉ trong một pipeline

Một hệ thống có thể chứa nhiều lớp xấp xỉ:

1. Thuật toán dùng heuristic để tạo lời giải khả thi gần tối ưu.
2. Các phép toán dấu phẩy động làm giá trị mục tiêu được tính gần đúng.
3. Mô hình hồi quy dự đoán thời gian chạy để chọn cấu hình.

Khi đó, sai lệch tổng thể có thể đến từ:

- Khoảng cách giữa lời giải heuristic và tối ưu.
- Sai số số học khi đánh giá lời giải.
- Sai số mô hình khi dự đoán chi phí.

Không thể cộng ba loại sai số một cách tùy tiện vì chúng có đơn vị khác nhau. Sai số nghiệm có thể đo bằng chi phí mục tiêu; sai số số học có thể đo bằng đơn vị giá trị hoặc tỷ lệ; sai số chi phí có thể đo bằng giây hoặc số phép toán.

Muốn có bảo đảm đầu cuối, phải chuyển đổi các sai số về cùng đại lượng và chứng minh cách chúng tác động lên kết quả cuối.

## 17. Ví dụ tổng hợp: chọn tuyến đường

Giả sử cần tìm tuyến đường có tổng thời gian nhỏ nhất trong mạng đường:

- **Xấp xỉ nghiệm:** thuật toán có thể trả về tuyến khả thi với thời gian không vượt \(\rho\) lần tuyến tối ưu.
- **Xấp xỉ số học:** thời gian từng đoạn đường có thể được lưu dưới dạng số thực và cộng với sai số làm tròn.
- **Xấp xỉ hàm chi phí:** mô hình có thể dự đoán thời gian chạy của thuật toán theo số đỉnh \(V\) và cạnh \(E\), chẳng hạn \(\widetilde C(V,E)=aE\log V+bV\).

Ba câu hỏi riêng biệt:

1. Tuyến đường tìm được có gần tuyến tối ưu không?
2. Tổng thời gian tuyến đường được tính có sai số bao nhiêu?
3. Mô hình dự đoán thời gian chạy của bộ tìm đường có chính xác trên kích thước mạng này không?

Một tuyến đường có thể gần tối ưu nhưng tổng thời gian bị tính sai do dữ liệu số học; hoặc tuyến đường được tính chính xác nhưng thuật toán tìm kiếm có thời gian chạy cao hơn dự đoán. Không nên gộp chúng thành một con số “độ chính xác” duy nhất.

## 18. Những lỗi thường gặp

**Nhầm xấp xỉ nghiệm với sai số số học.** Một lời giải có thể chưa tối ưu dù mọi phép tính đều chính xác; ngược lại, nghiệm tối ưu theo mô hình có thể bị đánh giá sai do làm tròn.

**Nhầm Big-O với dự đoán thời gian.** Big-O mô tả cận tăng trưởng, không cho thời gian cụ thể hay hằng số.

**Dùng tỷ lệ xấp xỉ sai chiều.** Bài toán tối thiểu hóa và tối đa hóa có bất đẳng thức bảo đảm khác nhau.

**Không kiểm tra tính khả thi.** Một nghiệm có giá trị mục tiêu thấp nhưng vi phạm ràng buộc không phải lời giải khả thi của bài toán gốc.

**Chỉ nêu \(\varepsilon\) mà không nói đại lượng được kiểm soát.** \(\varepsilon\) có thể là sai số cộng, sai số tương đối, khoảng cách mục tiêu hoặc tham số PTAS.

**Coi sai số từng phép toán là sai số đầu ra.** Sai số có thể tích lũy hoặc bị khuếch đại bởi điều kiện bài toán.

**Tối ưu hàm surrogate mà không chứng minh liên hệ với hàm thật.** Nghiệm tốt cho hàm thay thế chưa chắc tốt cho mục tiêu gốc.

**Khớp mô hình chi phí trên dữ liệu huấn luyện rồi báo sai số đó như khả năng dự đoán.** Cần đánh giá trên dữ liệu kiểm tra và nêu miền áp dụng.

**Cộng các sai số khác đơn vị.** Cần quy đổi và chứng minh quan hệ trước khi tổng hợp.

**Ngoại suy mô hình benchmark quá xa.** Hằng số, cache, bộ nhớ và I/O có thể làm mô hình thay đổi khi kích thước tăng.

## 19. Quy trình chọn và đánh giá một phép xấp xỉ

1. **Xác định mục tiêu:** cần gần nghiệm tối ưu, gần giá trị số chính xác hay dự đoán chi phí?
2. **Định nghĩa đại lượng thật:** \(\operatorname{OPT}\), giá trị toán học \(x\), hoặc chi phí thực \(C(n)\).
3. **Định nghĩa đại lượng thay thế:** \(\operatorname{ALG}\), \(\widehat x\), hoặc \(\widetilde C(n)\).
4. **Chọn thước đo:** tỷ lệ nhân, sai số cộng, sai số tương đối, ULP, RMSE hoặc cận xác suất.
5. **Nêu giả định:** tính khả thi, phân phối đầu vào, độ chính xác máy, miền tham số và môi trường đo.
6. **Chứng minh hoặc đo sai lệch:** dùng approximation ratio, error bound, interval, benchmark hoặc kiểm định ngoài mẫu.
7. **Phân tích chi phí:** xác định thời gian và bộ nhớ cần để đạt mức xấp xỉ yêu cầu.
8. **Kiểm tra trường hợp biên:** OPT gần 0, giá trị gần triệt tiêu, miền đầu vào ngoài mẫu hoặc ràng buộc bị vi phạm.
9. **Tách các nguồn sai số:** không gộp các đại lượng khác đơn vị khi chưa có phép chuyển đổi.
10. **Báo cáo giới hạn:** nêu rõ bảo đảm là worst-case, kỳ vọng, thực nghiệm hay chỉ là mô hình dự đoán.

## 20. Bài tập tự kiểm tra

**Bài 1.** Một thuật toán cho bài toán tối thiểu hóa trả về lời giải khả thi có chi phí 120, trong khi OPT bằng 100. Tỷ lệ xấp xỉ thực tế trên đầu vào này là bao nhiêu?

Đáp án:

\[
\frac{\operatorname{ALG}}{\operatorname{OPT}}
=\frac{120}{100}=1{,}2
\]

Đây là tỷ lệ quan sát trên một đầu vào, chưa phải chứng minh thuật toán 1,2-approximation cho mọi đầu vào.

**Bài 2.** Giá trị chính xác là \(x=50\), kết quả tính được là \(\widehat x=49{,}5\). Sai số tuyệt đối và tương đối là bao nhiêu?

Đáp án:

\[
e_{\mathrm{abs}}=0{,}5,\qquad
e_{\mathrm{rel}}=\frac{0{,}5}{50}=0{,}01=1\%
\]

**Bài 3.** Nếu thời gian thực tế \(C(n)\) thuộc \(O(n\log n)\), có thể dự đoán thời gian chính xác tại \(n=10^6\) không?

Đáp án: Không. Big-O không cho hằng số, chi phí khởi tạo hoặc tác động phần cứng; cần mô hình định lượng hoặc đo thực nghiệm.

**Bài 4.** Với bài toán tối đa hóa, một bảo đảm \(\rho\)-approximation thường viết thế nào?

Đáp án:

\[
\operatorname{ALG}\geq\frac{\operatorname{OPT}}{\rho}
\]

với \(\rho\geq1\), theo quy ước tỷ lệ xấp xỉ phổ biến.

**Bài 5.** Vì sao tối ưu hàm surrogate không tự động tối ưu hàm mục tiêu gốc?

Đáp án: Vì nghiệm tối ưu của hàm thay thế có thể khác nghiệm tối ưu của hàm thật. Cần chứng minh một quan hệ sai số hoặc cận giữa hai hàm trên miền khả thi.

**Bài 6.** Một pipeline có sai số nghiệm tính bằng chi phí mục tiêu, sai số số học tính bằng đơn vị giá trị và sai số mô hình tính bằng giây. Có thể cộng trực tiếp ba số này không?

Đáp án: Không. Chúng có đơn vị và ý nghĩa khác nhau; cần chuyển đổi chúng về cùng đại lượng và chứng minh cách sai số truyền đến đầu ra.

## 21. Kết luận

Xấp xỉ nghiệm, xấp xỉ số học và xấp xỉ hàm chi phí là ba khái niệm khác nhau. Xấp xỉ nghiệm đo chất lượng lời giải so với tối ưu; xấp xỉ số học đo chênh lệch giữa giá trị tính được và giá trị toán học; xấp xỉ hàm chi phí đo mức độ mô hình dự đoán tài nguyên gần chi phí thật.

Mỗi loại cần một thước đo và một bảo đảm riêng: tỷ lệ hoặc sai số cộng cho lời giải tối ưu, sai số tuyệt đối/tương đối và phân tích ổn định cho phép tính số, sai số dự đoán hoặc cận cho mô hình chi phí. Khi một pipeline sử dụng nhiều loại xấp xỉ, phải giữ riêng các nguồn sai lệch và chỉ kết hợp chúng sau khi quy đổi về cùng đại lượng. Một kết luận đáng tin cậy luôn nêu rõ đại lượng thật, đại lượng thay thế, giả định, miền áp dụng và cách kiểm chứng sai số.
