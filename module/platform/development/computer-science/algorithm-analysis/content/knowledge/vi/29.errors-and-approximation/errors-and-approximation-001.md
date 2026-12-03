# Nghiệm khả thi, giá trị tối ưu và thước đo chất lượng

Trong một bài toán tối ưu, một thuật toán trước hết phải tạo ra **nghiệm khả thi**: nghiệm thỏa tất cả ràng buộc của bài toán. Sau đó ta mới đánh giá nghiệm đó tốt đến mức nào bằng cách so sánh giá trị hàm mục tiêu với giá trị tối ưu.

Hai câu hỏi này khác nhau. Một lịch làm việc có thể không vi phạm bất kỳ ràng buộc nào nhưng vẫn có tổng thời gian hoàn thành rất lớn. Ngược lại, một lịch có giá trị mục tiêu rất thấp trên giấy nhưng vi phạm giới hạn tài nguyên thì không phải nghiệm hợp lệ. Vì vậy, thước đo chất lượng phải tách tính khả thi khỏi mức độ gần tối ưu.

Bài học này định nghĩa miền khả thi, nghiệm tối ưu và giá trị tối ưu `OPT`; giải thích chiều cận trên/cận dưới cho bài toán cực tiểu và cực đại; phân biệt sai số cộng, sai số tương đối và hệ số xấp xỉ; đồng thời trình bày cách xử lý `OPT=0`, nghiệm âm, ràng buộc số học và nhiều mục tiêu.

## 1. Mô hình hóa bài toán tối ưu

Một bài toán tối ưu thường có:

- Tập biến quyết định `x`.
- Các ràng buộc xác định nghiệm hợp lệ.
- Hàm mục tiêu `f(x)` cần cực tiểu hóa hoặc cực đại hóa.

Với bài toán cực tiểu, có thể viết:

\[
\min_{x\in\mathcal F} f(x),
\]

trong đó `𝓕` là tập các nghiệm khả thi. Tập này có thể được định nghĩa bởi:

\[
\mathcal F=\{x\in D:g_i(x)\le0,\ h_j(x)=0\}.
\]

`D` là miền của biến; `gᵢ` và `hⱼ` biểu diễn các ràng buộc bất đẳng thức và đẳng thức.

Với bài toán cực đại:

\[
\max_{x\in\mathcal F} f(x).
\]

Tập `𝓕` xác định nghiệm nào được phép; hàm `f` xác định nghiệm nào được xem là tốt hơn.

## 2. Nghiệm khả thi và nghiệm không khả thi

Một nghiệm `x` là khả thi nếu nó thuộc tập `𝓕`, nghĩa là thỏa tất cả ràng buộc.

Ví dụ bài toán ba lô:

- Có `n` vật, vật `i` có trọng lượng `wᵢ` và giá trị `vᵢ`.
- Ba lô có sức chứa `W`.
- Chọn biến `xᵢ∈{0,1}` để biểu diễn có lấy vật `i` hay không.

Ràng buộc khả thi:

\[
\sum_{i=1}^{n}w_i x_i\le W.
\]

Giá trị mục tiêu:

\[
\max\sum_{i=1}^{n}v_i x_i.
\]

Một lựa chọn vượt sức chứa `W` là không khả thi, dù tổng giá trị của nó rất cao. Một lựa chọn nằm trong sức chứa nhưng có tổng giá trị thấp là khả thi nhưng có chất lượng kém.

Do đó, cần kiểm tra tính khả thi trước khi tính hệ số xấp xỉ hoặc sai số mục tiêu.

## 3. Nghiệm tối ưu và giá trị tối ưu OPT

**Nghiệm tối ưu** là một nghiệm khả thi đạt giá trị mục tiêu tốt nhất. Ký hiệu `x*` là một nghiệm tối ưu nếu nó tồn tại.

Với bài toán cực tiểu:

\[
x^*\in\arg\min_{x\in\mathcal F}f(x),
\qquad OPT=f(x^*).
\]

Với bài toán cực đại:

\[
x^*\in\arg\max_{x\in\mathcal F}f(x),
\qquad OPT=f(x^*).
\]

`x*` là nghiệm; `OPT` là giá trị mục tiêu tại nghiệm tối ưu. Một bài toán có thể có nhiều nghiệm tối ưu khác nhau nhưng cùng giá trị `OPT`.

Trong một số bài toán, cực trị không đạt được dù cận dưới hoặc cận trên tồn tại. Khi đó cần dùng `inf` hoặc `sup` thay cho `min` hoặc `max`. Trong phần lớn ví dụ rời rạc hữu hạn, nghiệm tối ưu được đạt và ký hiệu `OPT` là phù hợp.

## 4. Vì sao phải tách feasibility và quality?

Giả sử bài toán lập tuyến đường có mục tiêu cực tiểu hóa tổng chiều dài. Một tuyến đường cần:

- Bắt đầu tại điểm nguồn.
- Kết thúc tại điểm đích.
- Chỉ đi qua các cạnh hợp lệ.
- Tuân thủ các ràng buộc như tải trọng hoặc thời gian nếu bài toán có quy định.

Một tuyến đường hợp lệ dài `120 km` là nghiệm khả thi. Nếu tuyến tối ưu dài `80 km`, nghiệm `120 km` có chất lượng kém hơn nhưng vẫn hợp lệ.

Một dãy cạnh dài `50 km` nhưng không nối liên tục từ nguồn đến đích không phải nghiệm khả thi. Không thể gọi nó là nghiệm xấp xỉ tốt chỉ vì con số mục tiêu nhỏ.

| Thuộc tính | Câu hỏi | Cách kiểm tra |
| --- | --- | --- |
| Tính khả thi | Nghiệm có thỏa ràng buộc không? | Kiểm tra miền biến và mọi ràng buộc |
| Chất lượng | Nghiệm khả thi tốt đến mức nào? | So sánh giá trị mục tiêu với `OPT` hoặc cận |
| Hiệu năng thuật toán | Tìm nghiệm tốn bao nhiêu tài nguyên? | Đo thời gian, bộ nhớ, I/O và số phép toán |

Ba thuộc tính này liên quan nhưng không thể thay thế nhau.

## 5. Chiều của cận trên và cận dưới

Một nghiệm khả thi tạo ra một cận cho giá trị tối ưu. Chiều cận phụ thuộc bài toán là cực tiểu hay cực đại.

### Bài toán cực tiểu

Vì `OPT` là giá trị nhỏ nhất trong các nghiệm khả thi, mọi nghiệm khả thi `x` đều thỏa:

\[
OPT\le f(x).
\]

Do đó, một nghiệm khả thi cung cấp **cận trên** cho `OPT`.

Một chứng minh khác, chẳng hạn relaxation hoặc lập luận tổ hợp, có thể cho **cận dưới** `L`:

\[
L\le OPT.
\]

Kết hợp hai phía:

\[
L\le OPT\le U,
\]

trong đó `U=f(x)` là giá trị của nghiệm khả thi tốt nhất đang có.

### Bài toán cực đại

Mọi nghiệm khả thi `x` thỏa:

\[
f(x)\le OPT.
\]

Vì vậy, nghiệm khả thi cung cấp **cận dưới** cho `OPT`. Một chứng minh khác có thể cung cấp cận trên `U`:

\[
L\le OPT\le U,
\]

trong đó `L=f(x)` là giá trị của nghiệm khả thi tốt nhất hiện có.

### Bảng ghi nhớ

| Bài toán | Nghiệm khả thi cho | Cận còn lại cần chứng minh |
| --- | --- | --- |
| Cực tiểu | Cận trên `U≥OPT` | Cận dưới `L≤OPT` |
| Cực đại | Cận dưới `L≤OPT` | Cận trên `U≥OPT` |

Không được đảo chiều cận khi chuyển từ bài toán cực tiểu sang cực đại.

## 6. Khoảng tối ưu và optimality gap

Nếu ta có cận dưới `L` và cận trên `U` cho cùng giá trị tối ưu:

\[
L\le OPT\le U,
\]

thì khoảng:

\[
U-L
\]

được gọi là khoảng cách giữa hai cận (optimality gap tuyệt đối).

Với bài toán cực tiểu, `U` thường là giá trị nghiệm khả thi tốt nhất đã tìm được; `L` có thể đến từ relaxation tuyến tính, dual bound hoặc một chứng minh tổ hợp.

Với bài toán cực đại, `L` thường là giá trị nghiệm khả thi tốt nhất; `U` là cận trên đã chứng minh.

Nếu `U=L`, ta đã xác định được `OPT` chính xác và nghiệm khả thi đạt giá trị đó là tối ưu.

Nếu `U-L` nhỏ, ta có thể biết nghiệm hiện tại gần tối ưu mà không cần biết chính xác `OPT`. Đây là cách nhiều solver tối ưu báo cáo chất lượng lời giải khi chưa chứng minh được tối ưu tuyệt đối.

## 7. Sai số tuyệt đối

Với nghiệm khả thi `x` có giá trị `ALG=f(x)`, sai số tuyệt đối so với tối ưu có thể được định nghĩa:

\[
\boxed{E_{abs}=|ALG-OPT|.}
\]

Với bài toán cực tiểu, do `ALG≥OPT`:

\[
E_{abs}=ALG-OPT.
\]

Với bài toán cực đại, do `ALG≤OPT`:

\[
E_{abs}=OPT-ALG.
\]

Ví dụ tuyến đường:

- Độ dài tối ưu: `OPT=80 km`.
- Tuyến khả thi tìm được: `ALG=100 km`.
- Sai số tuyệt đối: `20 km`.

Sai số tuyệt đối dễ diễn giải khi đơn vị có ý nghĩa, nhưng khó so sánh giữa các bài toán có thang giá trị rất khác nhau.

## 8. Sai số tương đối

Khi `OPT` dương, sai số tương đối cho biết khoảng cách so với quy mô của giá trị tối ưu.

Với bài toán cực tiểu:

\[
\boxed{E_{rel}=\frac{ALG-OPT}{OPT}.}
\]

Với ví dụ `OPT=80`, `ALG=100`:

\[
E_{rel}=\frac{100-80}{80}=0.25=25\%.
\]

Nghiệm có chi phí cao hơn tối ưu `25%`.

Với bài toán cực đại và `OPT>0`, một cách định nghĩa sai số tương đối là:

\[
\boxed{E_{rel}=\frac{OPT-ALG}{OPT}.}
\]

Nếu `OPT=120` và `ALG=90`, sai số tương đối là:

\[
\frac{120-90}{120}=0.25=25\%.
\]

Sai số tương đối giúp so sánh các bài toán có thang đo khác nhau, nhưng cần xử lý riêng khi `OPT=0` hoặc `OPT` gần `0`.

## 9. Hệ số xấp xỉ cho bài toán cực tiểu

Với bài toán cực tiểu có `OPT>0`, nghiệm khả thi `ALG` có hệ số xấp xỉ `ρ≥1` nếu:

\[
\boxed{ALG\le\rho\,OPT.}
\]

Ví dụ tuyến đường có `OPT=80 km` và `ALG=100 km`:

\[
\rho=\frac{ALG}{OPT}=\frac{100}{80}=1.25.
\]

Thuật toán tìm được nghiệm có chi phí không vượt `1.25` lần tối ưu, tức là một thuật toán `1.25`-approximation trên đầu vào đang xét nếu bảo đảm này đúng cho toàn bộ lớp đầu vào được tuyên bố.

Một bảo đảm `ρ=2` nghĩa là nghiệm trả về có chi phí không quá hai lần tối ưu trong trường hợp xấu nhất của lớp đầu vào đã nêu. Nó không có nghĩa mọi lần chạy đều đúng gấp đôi hay nghiệm luôn cách tối ưu đúng `100%`.

## 10. Hệ số xấp xỉ cho bài toán cực đại

Với bài toán cực đại có `OPT>0`, một quy ước phổ biến nói nghiệm `ALG` là `ρ`-approximation nếu:

\[
\boxed{ALG\ge\frac{OPT}{\rho}},\qquad\rho\ge1.
\]

Ví dụ, bài toán ba lô có `OPT=120` và thuật toán trả về nghiệm khả thi giá trị `90`:

\[
90\ge\frac{120}{4/3}.
\]

Nghiệm là `4/3`-approximation theo quy ước trên. Tương đương, tỷ lệ đạt được là:

\[
\frac{ALG}{OPT}=\frac{90}{120}=0.75.
\]

Với bài toán cực đại, tỷ lệ `ALG/OPT` càng gần `1` càng tốt; với bài toán cực tiểu, tỷ lệ `ALG/OPT` càng gần `1` từ phía trên càng tốt.

## 11. Sai số cộng và bảo đảm xấp xỉ nhân

Hai loại bảo đảm thường gặp:

**Bảo đảm cộng:**

- Cực tiểu: `ALG≤OPT+ε`.
- Cực đại: `ALG≥OPT-ε`.

**Bảo đảm nhân:**

- Cực tiểu: `ALG≤(1+ε)OPT`.
- Cực đại: `ALG≥(1-ε)OPT`.

Sai số cộng phù hợp khi độ lệch tuyệt đối có ý nghĩa, chẳng hạn sai số không quá `0.01` đơn vị. Sai số nhân phù hợp khi chất lượng cần được đánh giá tương đối theo quy mô của `OPT`.

Ví dụ, sai số cộng `10` đơn vị có thể rất nhỏ với bài toán có `OPT=10^6`, nhưng rất lớn nếu `OPT=12`. Sai số nhân `10%` thể hiện cùng mức chất lượng tương đối trên hai thang đo.

## 12. Khi OPT bằng 0 hoặc rất gần 0

Sai số tương đối và hệ số xấp xỉ nhân thường chia cho `OPT`. Nếu `OPT=0`, tỷ số không xác định.

Ví dụ, bài toán cực tiểu có thể có giá trị tối ưu bằng `0` nếu tồn tại một nghiệm không phát sinh chi phí. Một nghiệm khả thi có giá trị `1` không thể được mô tả bằng tỷ lệ `ALG/OPT`.

Trong trường hợp này, có thể dùng:

- Sai số tuyệt đối `ALG-OPT`.
- Bảo đảm cộng `ALG≤OPT+ε`.
- Một thước đo được chuẩn hóa theo cận khác đã chứng minh, nếu bài toán có cận đó.

Không nên tự thêm một hằng số nhỏ vào mẫu số mà không nêu quy ước, vì kết quả sẽ phụ thuộc hằng số được chọn.

Khi `OPT` rất gần `0`, sai số tương đối có thể rất lớn và nhạy với sai số số học. Cần báo cáo cả giá trị tuyệt đối lẫn giá trị tương đối nếu cả hai đều có ý nghĩa.

## 13. Khi giá trị mục tiêu có thể âm

Các hệ số xấp xỉ nhân tiêu chuẩn thường giả định giá trị tối ưu không âm, và thường cần dương để chia tỷ lệ.

Nếu `OPT` âm, các bất đẳng thức như `ALG≤ρ OPT` có thể đảo ý nghĩa khi nhân với `ρ≥1`. Khi đó, không được áp dụng nguyên xi định nghĩa của bài toán cực tiểu không âm.

Các lựa chọn phù hợp hơn có thể là:

- Sai số tuyệt đối `|ALG-OPT|`.
- Một thước đo tương đối được định nghĩa riêng dựa trên cận hoặc phép dịch có cơ sở.
- Phát biểu bảo đảm theo khoảng giá trị thay vì hệ số nhân.

Nếu dịch hàm mục tiêu bằng một hằng số để làm giá trị không âm, cần kiểm tra phép dịch có giữ nguyên thứ tự nghiệm và có làm thay đổi ý nghĩa của hệ số xấp xỉ hay không. Phép dịch giữ nghiệm tối ưu nhưng có thể thay đổi tỷ lệ giữa các giá trị.

## 14. Tính khả thi gần đúng và vi phạm ràng buộc

Trong thuật toán số, nghiệm có thể chỉ thỏa ràng buộc trong một sai số cho phép. Ví dụ:

\[
g_i(x)\le\varepsilon
\]

thay vì `gᵢ(x)≤0` chính xác.

Đây là **khả thi gần đúng** (approximately feasible). Nó khác với một nghiệm khả thi chính xác. Nếu bài toán yêu cầu ràng buộc cứng, một vi phạm rất nhỏ vẫn có thể làm nghiệm không hợp lệ.

Khi dùng solver số, cần ghi rõ:

- Ngưỡng dung sai của ràng buộc.
- Sai số của phép tính và cách xử lý số dấu phẩy động.
- Ràng buộc nào được phép vi phạm và mức vi phạm tối đa.
- Bảo đảm chất lượng mục tiêu được tính trên nghiệm chính xác hay nghiệm gần khả thi.

Không được gộp sai số ràng buộc vào sai số mục tiêu mà không có định lý hoặc quy tắc chuyển đổi phù hợp.

## 15. Cận từ nghiệm khả thi và relaxation

Một nghiệm khả thi thường cho một phía của `OPT`, còn relaxation có thể cho phía còn lại.

Ví dụ bài toán cực tiểu:

- Một lời giải nguyên khả thi có chi phí `U=125`, nên `OPT≤125`.
- Một relaxation cho giá trị tối ưu `L=100`, và relaxation là cận dưới, nên `100≤OPT`.

Ta có:

\[
100\le OPT\le125.
\]

Khoảng tối ưu tuyệt đối không quá `25`. Nếu `U>0`, relative gap theo incumbent có thể báo cáo:

\[
\frac{U-L}{U}=\frac{25}{125}=20\%.
\]

Giá trị `20%` là khoảng cách giữa cận dưới và nghiệm khả thi tốt nhất theo quy ước mẫu số `U`; nó không phải sai số tương đối chính xác của nghiệm nếu chưa biết `OPT`.

Với bài toán cực đại, một nghiệm khả thi tạo cận dưới và relaxation hợp lệ có thể tạo cận trên. Cách tính khoảng cách phải giữ đúng chiều cận.

## 16. Thước đo chất lượng nên chọn theo mục tiêu

| Thước đo | Dùng khi | Lưu ý |
| --- | --- | --- |
| Giá trị mục tiêu `ALG` | Cần báo cáo chi phí/lợi ích trực tiếp | Phải xác nhận nghiệm khả thi |
| Sai số tuyệt đối | Độ lệch theo đơn vị có ý nghĩa | Khó so sánh giữa thang đo khác nhau |
| Sai số tương đối | Cần so sánh theo tỷ lệ với `OPT` | Không phù hợp khi `OPT=0` |
| Hệ số xấp xỉ `ρ` | Cần bảo đảm worst-case dạng nhân | Phải nêu min/max và giả định về dấu |
| Optimality gap | Có cận trên và cận dưới cho `OPT` | Là khoảng giữa hai cận, không nhất thiết là sai số thực tế |
| Vi phạm ràng buộc | Solver cho nghiệm gần khả thi | Phải nêu dung sai |
| Pareto dominance | Có nhiều mục tiêu | Có thể không tồn tại một `OPT` vô hướng duy nhất |

Không có một thước đo phù hợp cho mọi bài toán. Thước đo phải phản ánh mục tiêu và điều kiện hợp lệ mà người dùng thực sự quan tâm.

## 17. Bài toán nhiều mục tiêu

Một bài toán có thể đồng thời tối thiểu hóa thời gian, chi phí và mức tiêu thụ năng lượng. Khi đó, nghiệm `x` có vector mục tiêu:

\[
\mathbf f(x)=(f_1(x),f_2(x),\ldots,f_d(x)).
\]

Một nghiệm trội Pareto nếu không có nghiệm khả thi khác tốt ít nhất bằng nó trên mọi mục tiêu và tốt hơn nghiêm ngặt trên ít nhất một mục tiêu.

Trong bài toán nhiều mục tiêu, có thể không tồn tại một nghiệm tối ưu duy nhất hoặc một giá trị `OPT` vô hướng. Cần xác định cách ưu tiên:

- Trọng số hóa các mục tiêu thành một hàm tổng hợp.
- Đặt giới hạn cho một số mục tiêu rồi tối ưu mục tiêu còn lại.
- Báo cáo tập nghiệm Pareto.

Một thuật toán xấp xỉ nhiều mục tiêu cần định nghĩa rõ thế nào là gần tập Pareto hoặc bảo đảm theo từng mục tiêu. Không nên dùng một hệ số xấp xỉ vô hướng nếu chưa quy định cách kết hợp các mục tiêu.

## 18. PTAS và FPTAS

Một **Polynomial-Time Approximation Scheme (PTAS)** là họ thuật toán mà với mọi `ε>0` cố định, có thể tìm nghiệm xấp xỉ với sai số nhân tùy ý nhỏ trong thời gian đa thức theo kích thước đầu vào (với `ε` được xem là hằng số của lần chạy).

Với bài toán cực tiểu, dạng bảo đảm thường là:

\[
ALG\le(1+\varepsilon)OPT.
\]

Với bài toán cực đại:

\[
ALG\ge(1-\varepsilon)OPT.
\]

Một **Fully Polynomial-Time Approximation Scheme (FPTAS)** còn yêu cầu thời gian đa thức theo cả kích thước đầu vào và `1/ε`.

PTAS cho phép chọn `ε` nhỏ tùy ý nhưng thời gian có thể tăng rất nhanh khi `ε` giảm. FPTAS kiểm soát sự phụ thuộc này bằng một đa thức theo `1/ε`.

Các định nghĩa chuẩn thường giả định điều kiện về dấu và giá trị mục tiêu phù hợp để tỷ lệ nhân có ý nghĩa. Nếu `OPT=0` hoặc mục tiêu có thể âm, cần dùng một dạng bảo đảm khác hoặc nêu giả định bổ sung.

## 19. Chất lượng nghiệm trong thực nghiệm

Khi đánh giá thuật toán trên bộ dữ liệu thử nghiệm, có thể báo cáo:

- Tỷ lệ đầu vào mà thuật toán tìm được nghiệm khả thi.
- Giá trị mục tiêu trung bình, trung vị và phân vị.
- Sai số tuyệt đối hoặc tương đối so với nghiệm tối ưu đã biết.
- Optimality gap khi có cận trên và cận dưới.
- Thời gian chạy và bộ nhớ để đạt chất lượng đó.

Nếu không biết `OPT`, không thể tính chính xác sai số tương đối thật. Có thể so sánh với một cận hoặc nghiệm tham chiếu, nhưng cần gọi đúng tên: ví dụ “gap so với cận dưới” hoặc “chênh lệch so với nghiệm tốt nhất đã biết”, không gọi đó là sai số so với tối ưu đã chứng minh.

Benchmark cho thấy chất lượng trên các mẫu đã thử; nó không tự tạo ra bảo đảm worst-case cho mọi đầu vào.

## 20. Quy trình đánh giá một nghiệm

Khi thuật toán trả về một nghiệm `x`, hãy kiểm tra theo thứ tự:

1. Xác định bài toán là cực tiểu hay cực đại.
2. Kiểm tra `x` thuộc miền biến và thỏa tất cả ràng buộc.
3. Nếu có dung sai số học, tính và báo cáo mức vi phạm riêng.
4. Tính giá trị mục tiêu `ALG=f(x)`.
5. Xác định `OPT` đã biết chính xác hay chỉ có cận `L≤OPT≤U`.
6. Chọn thước đo: sai số tuyệt đối, sai số tương đối, hệ số xấp xỉ hoặc optimality gap.
7. Kiểm tra `OPT` có bằng `0`, gần `0` hoặc âm không trước khi dùng tỷ lệ.
8. Nếu có nhiều mục tiêu, xác định cách kết hợp hoặc tiêu chí Pareto.
9. Báo cáo riêng chất lượng nghiệm và chi phí tìm nghiệm.
10. Nêu rõ bảo đảm là worst-case, expected, high-probability hay chỉ là kết quả thực nghiệm.

```mermaid
flowchart TD
    A[Nhận nghiệm x từ thuật toán] --> B{Thỏa mọi ràng buộc?}
    B -->|Không| C[Không khả thi hoặc chỉ khả thi gần đúng]
    B -->|Có| D[Tính giá trị mục tiêu ALG]
    D --> E{Đã biết OPT hoặc có cận?}
    E -->|Biết OPT| F[Chọn sai số tuyệt đối, tương đối hoặc tỷ lệ]
    E -->|Chỉ có cận L và U| G[Tính optimality gap]
    F --> H[Kiểm tra OPT bằng 0 hoặc âm]
    G --> H
    H --> I[Báo cáo chất lượng và chi phí thuật toán]
```

## 21. Những lỗi thường gặp

- **Đánh giá mục tiêu trước khi kiểm tra khả thi:** nghiệm vi phạm ràng buộc không phải lời giải hợp lệ.
- **Nhầm nghiệm tối ưu với giá trị tối ưu:** `x*` là nghiệm, `OPT` là giá trị mục tiêu.
- **Đảo chiều cận cho min và max:** nghiệm khả thi cho cận trên trong bài toán cực tiểu và cận dưới trong bài toán cực đại.
- **Gọi incumbent là OPT:** nghiệm tốt nhất hiện biết chưa chắc đã tối ưu.
- **Chia cho OPT bằng 0:** tỷ lệ không xác định; dùng sai số cộng hoặc thước đo khác.
- **Dùng hệ số nhân cho mục tiêu âm mà không định nghĩa lại:** phép nhân có thể đảo chiều bất đẳng thức.
- **Nhầm optimality gap với sai số thật:** gap là khoảng giữa hai cận; chỉ biết chính xác khi `OPT` được xác định.
- **Bỏ qua dung sai ràng buộc:** nghiệm gần khả thi không giống nghiệm khả thi chính xác.
- **Gộp nhiều mục tiêu thành một mà không nêu trọng số:** kết quả tối ưu phụ thuộc cách tổng hợp.
- **Coi benchmark là bảo đảm xấp xỉ:** kết quả trên mẫu thử không chứng minh hệ số cho mọi đầu vào.
- **Chỉ báo cáo chất lượng mà không báo cáo thời gian:** nghiệm tốt nhưng mất quá nhiều tài nguyên có thể không hữu ích.

## 22. Danh sách kiểm tra

Trước khi công bố chất lượng nghiệm, hãy tự hỏi:

- Miền nghiệm khả thi được định nghĩa rõ chưa?
- Nghiệm trả về có thỏa mọi ràng buộc không?
- Bài toán đang cực tiểu hay cực đại?
- `ALG` là giá trị của nghiệm nào và `OPT` được xác định bằng cách nào?
- Có cận trên/cận dưới nào đã được chứng minh không?
- Sai số đang dùng là cộng, tương đối hay nhân?
- `OPT` có dương để tỷ lệ có ý nghĩa không?
- Nếu mục tiêu có thể âm, thước đo đã được định nghĩa phù hợp chưa?
- Ràng buộc số học có dung sai được công bố không?
- Bài toán có nhiều mục tiêu và cần Pareto hay không?
- Kết quả là bảo đảm lý thuyết hay chỉ là số đo thực nghiệm?
- Thời gian và bộ nhớ tìm nghiệm đã được báo cáo riêng chưa?

Một nghiệm tốt phải thỏa ràng buộc trước khi được đánh giá chất lượng. Giá trị `OPT` mô tả mục tiêu tốt nhất có thể đạt, còn nghiệm khả thi do thuật toán tìm được cung cấp một giá trị `ALG`. Với bài toán cực tiểu, nghiệm khả thi cho cận trên của `OPT`; với bài toán cực đại, nó cho cận dưới. Sai số cộng, sai số tương đối, hệ số xấp xỉ và optimality gap đo những khía cạnh khác nhau. Muốn kết luận chính xác, cần nêu rõ chiều tối ưu, giả định về dấu và giá trị `OPT`, dung sai khả thi cùng mô hình bảo đảm.
