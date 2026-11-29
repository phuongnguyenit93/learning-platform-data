# Mô hình hóa tối ưu rời rạc và giới hạn của nới lỏng liên tục

Nhiều quyết định trong khoa học máy tính có bản chất rời rạc: bật hay tắt máy chủ, chọn tập tính năng, gán một tác vụ cho một máy, chọn các cạnh của một mạng hoặc sắp thứ tự công việc. Một nghiệm có “0.4 máy chủ” hoặc “nửa tác vụ trên hai máy” không hợp lệ nếu bài toán không cho phép chia nhỏ.

Tối ưu rời rạc giữ những điều kiện đó trong miền biến. Nới lỏng liên tục tạm mở rộng miền để tạo một bài toán dễ xử lý hơn, cung cấp cận hoặc gợi ý cấu trúc. Nó có giá trị lớn, nhưng nghiệm của bài toán nới lỏng không tự trở thành quyết định hợp lệ cho bài toán gốc.

Trong chương **Tối ưu hóa**, cần phân biệt rõ mô hình, nghiệm khả thi, giá trị cận và chứng nhận tối ưu. Những khái niệm này nối tư duy tập hợp, logic, bất đẳng thức và phân tích thuật toán.

## 1. Viết đúng miền quyết định

Một bài toán cực tiểu tổng quát có dạng:

\[
\min\{f(x):x\in F\}.
\]

Trong bài toán rời rạc, `F` chứa các điều kiện nguyên, nhị phân hoặc cấu trúc tổ hợp. Ví dụ:

\[
x_i\in\{0,1\}
\]

biểu diễn có chọn đối tượng `i` hay không; còn:

\[
z_j\in\mathbb Z_{\ge0}
\]

có thể biểu diễn số lượng máy loại `j`.

Một mô hình tuyến tính hỗn hợp nguyên có thể viết:

\[
\min c^\top x
\]

với:

\[
Ax\le b,
\qquad x_i\in\mathbb Z\;(i\in I),
\]

cùng các cận và các biến còn lại liên tục. Nếu mọi biến đều nguyên, đó là mô hình nguyên tuyến tính; nếu có cả biến nguyên và biến thực, đó là mô hình hỗn hợp nguyên tuyến tính.

Tính tuyến tính của công thức không làm điều kiện nguyên biến mất. Chính miền quyết định có thể tạo ra độ khó tổ hợp.

### Đầu ra tốt và đầu ra tối ưu

Một điểm `x` là khả thi khi thỏa toàn bộ ràng buộc, kể cả điều kiện nguyên. Nó là tối ưu toàn cục nếu:

\[
\forall y\in F:\quad f(x)\le f(y).
\]

Một chương trình tìm được điểm tốt nhất sau nhiều lần thử chưa tự chứng minh lượng từ “với mọi” này. Muốn chứng nhận cần có cận hoặc một lập luận bao phủ các lựa chọn còn lại.

## 2. Ví dụ mô hình hóa: gán tác vụ và bật máy chủ

Cho:

- Tập tác vụ `I`, tập máy chủ `J`.
- `ri > 0`: nhu cầu tài nguyên của tác vụ `i`.
- `Cj`: năng lực máy chủ `j`.
- `fj ≥ 0`: chi phí bật máy `j`.
- `cij ≥ 0`: chi phí gán tác vụ `i` cho máy `j`.

Biến quyết định:

\[
x_{ij}=\begin{cases}1,&i\text{ được gán cho }j,\\0,&\text{ngược lại},\end{cases}
\qquad
 y_j=\begin{cases}1,&j\text{ được bật},\\0,&\text{ngược lại}.\end{cases}
\]

Mục tiêu:

\[
\min\sum_{j\in J}f_jy_j+
\sum_{i\in I}\sum_{j\in J}c_{ij}x_{ij}.
\]

Các ràng buộc chính:

\[
\sum_{j\in J}x_{ij}=1
\quad\forall i\in I,
\]

\[
\sum_{i\in I}r_ix_{ij}\le C_jy_j
\quad\forall j\in J,
\]

\[
x_{ij}\le y_j,
\qquad x_{ij},y_j\in\{0,1\}.
\]

Phương trình đầu yêu cầu mỗi tác vụ được gán đúng một máy. Ràng buộc năng lực giới hạn tổng tài nguyên; điều kiện liên kết yêu cầu máy nhận tác vụ phải được bật.

Với `ri > 0`, điều kiện liên kết đã được suy ra ở các nghiệm nguyên từ năng lực khi `yj = 0`, nhưng viết riêng `xij ≤ yj` có thể giúp mô hình nới lỏng chặt hơn. Một ràng buộc dư thừa trên nghiệm nguyên vẫn có thể hữu ích về tính toán.

Trước khi giải, cần xác nhận các giả thiết: tác vụ không chia nhỏ, tài nguyên cộng được, chi phí cùng thang đo và không có thêm điều kiện thời gian hay tương thích bị bỏ sót. Bộ giải tối ưu không sửa được một yêu cầu chưa được mô hình hóa.

## 3. Nới lỏng liên tục là mở rộng tập khả thi

Với biến nguyên hoặc nhị phân, một nới lỏng phổ biến là:

\[
x_i\in\{0,1\}\quad\longrightarrow\quad0\le x_i\le1,
\]

\[
z_j\in\mathbb Z_{\ge0}\quad\longrightarrow\quad z_j\ge0.
\]

Giữ các ràng buộc khác, gọi tập mới là \(F_{\mathrm{relax}}\). Ta có:

\[
F\subseteq F_{\mathrm{relax}}.
\]

Từ quan hệ tập hợp này suy ra hướng cận, không cần dựa vào trực giác:

| Bài toán | Quan hệ giá trị tối ưu |
| --- | --- |
| Cực tiểu | \(OPT_{\mathrm{relax}}\le OPT_{\mathrm{integer}}\) |
| Cực đại | \(OPT_{\mathrm{integer}}\le OPT_{\mathrm{relax}}\) |

Với cực tiểu, thêm lựa chọn không thể làm giá trị tốt nhất tăng. Với cực đại, thêm lựa chọn không thể làm giá trị tốt nhất giảm.

Nếu bài toán nới lỏng vô nghiệm, bài toán gốc cũng vô nghiệm. Nhưng nới lỏng có nghiệm không bảo đảm bài toán nguyên có nghiệm: chẳng hạn, điều kiện `x = 1/2` khả thi khi `x` thực nhưng không khả thi khi `x` nguyên.

Nếu nới lỏng không bị chặn, nó không cung cấp một cận hữu hạn hữu ích theo cách thông thường; cần phân tích tiếp thay vì tự kết luận mọi tính chất của bài toán nguyên.

## 4. Ví dụ nhỏ: phủ đỉnh trên tam giác

Có ba đỉnh `A`, `B`, `C`, và ba cạnh `AB`, `BC`, `AC`. Cần chọn ít đỉnh nhất sao cho mỗi cạnh có ít nhất một đầu mút được chọn.

Biến \(x_A,x_B,x_C\in\{0,1\}\), mô hình:

\[
\min x_A+x_B+x_C
\]

với:

\[
x_A+x_B\ge1,
\qquad x_B+x_C\ge1,
\qquad x_A+x_C\ge1.
\]

### Nghiệm nguyên

Một đỉnh không thể phủ cạnh nối hai đỉnh còn lại. Chọn bất kỳ hai đỉnh thì phủ cả ba cạnh. Do đó:

\[
OPT_{\mathrm{integer}}=2.
\]

### Nghiệm nới lỏng

Cho phép mỗi biến nằm trong `[0, 1]`. Điểm:

\[
x_A=x_B=x_C=\frac12
\]

khả thi và có chi phí `1.5`. Cộng ba bất đẳng thức:

\[
2(x_A+x_B+x_C)\ge3,
\]

nên không điểm nới lỏng nào có chi phí thấp hơn `1.5`. Vậy:

\[
OPT_{\mathrm{relax}}=1.5.
\]

Kết quả `1.5` là một cận dưới có chứng minh. Nó không phải số đỉnh có thể chọn trong bài toán gốc.

## 5. Vì sao làm tròn không phải lời giải tổng quát?

Từ nghiệm `(0.5, 0.5, 0.5)`:

- Làm tròn xuống cho `(0, 0, 0)`, vi phạm mọi cạnh.
- Làm tròn lên cho `(1, 1, 1)`, khả thi nhưng chi phí 3, lớn hơn tối ưu 2.

Làm tròn riêng từng biến có thể:

1. Vi phạm các phương trình bằng nhau.
2. Vượt ngân sách hoặc năng lực.
3. Phá điều kiện liên kết logic.
4. Cho chi phí kém hơn nhiều so với nghiệm nguyên tốt nhất.

Ví dụ, một tác vụ được phân chia thành `x_i1 = x_i2 = 0.5` trong nới lỏng. Làm tròn xuống khiến không máy nào nhận tác vụ; làm tròn lên khiến tác vụ được gán hai lần. Ngay cả chọn ngẫu nhiên một máy cũng có thể làm nhiều tác vụ dồn vào cùng máy và vượt năng lực.

Làm tròn chỉ trở thành một thuật toán có bảo đảm khi có quy tắc dựa vào cấu trúc và chứng minh được tính khả thi cùng chất lượng đầu ra.

## 6. Khi làm tròn có chứng minh: xấp xỉ phủ đỉnh

Với mô hình phủ đỉnh tổng quát, giải nới lỏng rồi chọn mọi đỉnh có \(x_v\ge1/2\).

### Tính khả thi

Mỗi cạnh `(u, v)` có:

\[
x_u+x_v\ge1.
\]

Vì vậy, ít nhất một đầu mút có giá trị không dưới `1/2`. Quy tắc chọn phủ được mọi cạnh.

### Chất lượng nghiệm

Gọi \(\widehat x_v\) là biến nhị phân sau làm tròn. Ta có:

\[
\widehat x_v\le2x_v.
\]

Cộng các bất đẳng thức:

\[
\sum_v\widehat x_v
\le2\sum_vx_v
=2OPT_{\mathrm{relax}}
\le2OPT_{\mathrm{integer}}.
\]

Thuật toán cho một nghiệm phủ đỉnh có chi phí không quá hai lần tối ưu. Trên tam giác, nó chọn cả ba đỉnh và vẫn thỏa bảo đảm đó, dù chưa tối ưu.

Đây là ví dụ nới lỏng giúp thiết kế thuật toán xấp xỉ. Bảo đảm đến từ hai chứng minh riêng: không vi phạm ràng buộc và không vượt tỷ lệ chi phí đã nêu. Không được chuyển tỷ lệ 2 này sang một bài toán khác chỉ vì cũng có biến nhị phân.

## 7. Khoảng cách nguyên và ảnh hưởng của cách viết mô hình

**Khoảng cách nguyên** đo mức chênh lệch giữa tối ưu nguyên và tối ưu nới lỏng. Với bài toán cực tiểu có giá trị nới lỏng dương, có thể xét tỷ số:

\[
\frac{OPT_{\mathrm{integer}}}{OPT_{\mathrm{relax}}}\ge1.
\]

Trên tam giác, tỷ số bằng `2/1.5 = 4/3`. Nếu giá trị nới lỏng bằng 0 hoặc mục tiêu có thể âm, tỷ số này có thể không có ý nghĩa; nên dùng chênh lệch tuyệt đối hoặc định nghĩa phù hợp.

### Nới lỏng có thể rất yếu

Xét mô hình chi phí bật một thiết bị:

\[
\min y
\]

với:

\[
x=1,
\qquad x\le My,
\qquad0\le x\le1,
\qquad y\in\{0,1\},
\]

trong đó `M ≥ 1`. Ở mọi nghiệm nguyên, `y = 1`, nên giá trị tối ưu bằng 1.

Nếu nới lỏng `0 ≤ y ≤ 1`, có thể chọn:

\[
x=1,\qquad y=\frac1M,
\]

và giá trị nới lỏng bằng `1/M`. Tỷ số khoảng cách bằng `M`, có thể lớn tùy ý.

Mô hình này rất đơn giản về logic, nhưng cho thấy chỉ bỏ điều kiện nguyên không bảo đảm có một cận sát. Một giá trị `M` lớn không thích hợp có thể tạo nới lỏng yếu và còn làm thang hệ số khó chịu về mặt số học.

### Cùng nghiệm nguyên, khác nới lỏng

Trong ví dụ, ràng buộc:

\[
x\le y
\]

là hợp lệ cho mọi nghiệm nguyên vì `x ≤ 1` và `y` là nhị phân. Thay `x ≤ My` bằng điều kiện chặt này giữ các nghiệm nguyên hợp lệ nhưng loại điểm phân số không phù hợp. Với `x = 1`, nới lỏng mới buộc `y = 1` và đạt cận đúng.

Vì vậy, chất lượng nới lỏng phụ thuộc **cách mô hình hóa**, không chỉ phụ thuộc tên bài toán. Tìm cận chặt cho biến và các bất đẳng thức hợp lệ có thể quan trọng hơn đổi một vài tham số của bộ giải.

## 8. Khi nới lỏng đã cho nghiệm nguyên

Nếu nghiệm tối ưu của nới lỏng tình cờ thỏa mọi điều kiện nguyên, nó cũng tối ưu cho bài toán gốc. Với cực tiểu:

\[
OPT_{\mathrm{relax}}\le OPT_{\mathrm{integer}}
\le f(x_{\mathrm{relax}})=OPT_{\mathrm{relax}}.
\]

Hai cận bằng nhau, nên mọi giá trị ở giữa bằng nhau.

Một số cấu trúc còn bảo đảm các đỉnh của đa diện nới lỏng là nguyên. Ví dụ, trong các mô hình tuyến tính có ma trận ràng buộc hoàn toàn đơn môđun và vế phải nguyên, với cách viết và các cận phù hợp, có thể khai thác tính nguyên của các đỉnh. Nhiều mô hình luồng và gán chuẩn có tính chất thuận lợi này.

Tuy nhiên:

- Hệ số nguyên đơn thuần không đủ cho tính nguyên của nghiệm LP.
- Thêm một ràng buộc mới có thể phá cấu trúc thuận lợi.
- Một tập nghiệm tối ưu LP có thể chứa cả các tổ hợp lồi phân số, dù có đỉnh tối ưu nguyên.

Do đó, nếu một bộ giải trả về một điểm phân số trên mặt tối ưu, không nên tự bác bỏ định lý tính nguyên của các đỉnh; cần phân biệt điểm khả thi bất kỳ với nghiệm đỉnh.

## 9. Dùng nới lỏng trong nhánh cận

Nhánh cận chia bài toán nguyên thành các bài toán con. Ở mỗi nút, giải nới lỏng để lấy cận và dùng nghiệm nguyên tốt nhất đã biết để loại những nhánh không thể cải thiện.

Với bài toán cực tiểu:

- Nghiệm nguyên khả thi có giá trị `U` là cận trên của tối ưu.
- Giá trị nới lỏng `L` là cận dưới.
- Nếu `L ≥ U`, nhánh không thể cho nghiệm tốt hơn và có thể bị loại khi chỉ cần một nghiệm tối ưu.

Nếu nghiệm nới lỏng có biến nguyên `xk = 2.4`, chia thành:

\[
x_k\le2
\qquad\text{hoặc}\qquad
x_k\ge3.
\]

Mọi giá trị nguyên của `xk` thuộc một trong hai nhánh. Đây là lý do phép chia không làm mất nghiệm nguyên cần xét.

### Một ví dụ cực đại có thể chứng minh hoàn toàn

Xét:

\[
\max 3x+2y
\]

với:

\[
2x+y\le4,
\qquad x+2y\le4,
\qquad x,y\in\mathbb Z_{\ge0}.
\]

Nghiệm nguyên `(2, 0)` có giá trị 6, nên ta có cận dưới 6 cho bài toán cực đại.

Nới lỏng có nghiệm:

\[
x=y=\frac43,
\qquad z=\frac{20}{3}.
\]

Để chứng minh đây là tối ưu LP, nhân ràng buộc thứ nhất với `4/3`, ràng buộc thứ hai với `1/3`, rồi cộng:

\[
3x+2y\le\frac{20}{3}.
\]

Điểm phân số đạt đúng cận đó. Chia theo `x`:

**Nhánh `x ≤ 1`:** từ `x + 2y ≤ 4`:

\[
3x+2y\le4+2x\le6.
\]

Nhánh không thể tốt hơn nghiệm nguyên đã có, nên có thể loại.

**Nhánh `x ≥ 2`:** từ `2x + y ≤ 4`, `y ≥ 0`, suy ra chỉ có `x = 2`, `y = 0` trong miền này. Giá trị bằng 6.

Hai nhánh bao phủ mọi nghiệm nguyên; không nhánh nào vượt 6; có nghiệm đạt 6. Vậy tối ưu nguyên là 6.

Ví dụ cũng nhắc rằng hướng cận của cực đại ngược với cực tiểu: giá trị LP ở đây là cận trên.

## 10. Bất đẳng thức cắt phải hợp lệ cho bài toán nguyên

Một bất đẳng thức cắt loại một phần nghiệm phân số nhưng giữ mọi nghiệm nguyên hợp lệ. Với tam giác phủ đỉnh:

\[
x_A+x_B+x_C\ge2
\]

là một bất đẳng thức hợp lệ vì một đỉnh không đủ phủ tam giác. Nó loại điểm `(0.5, 0.5, 0.5)`.

Không được tự làm tròn các hệ số hoặc vế phải của một bất đẳng thức theo ý muốn. Tính hợp lệ phải được suy ra từ miền nguyên và các ràng buộc đã có.

Một cắt tốt có thể làm cận sát hơn và giảm số nhánh. Nhưng thêm nhiều ràng buộc cũng tăng kích thước bài toán LP; cần cân nhắc lợi ích tính toán. Phương pháp nhánh và cắt kết hợp hai ý tưởng: chia miền và tăng độ chặt của nới lỏng.

## 11. Giới hạn tính toán không biến mất sau khi nới lỏng

Miền có `n` biến nhị phân có tới `2^n` cách gán trước khi xét ràng buộc. Tuy nhiên, không phải mọi bài toán có biến nhị phân đều khó như nhau: cấu trúc đồ thị, tính nguyên của đa diện hoặc truy hồi có thể cho thuật toán hiệu quả.

Nhiều bài toán tối ưu rời rạc tổng quát có độ khó tổ hợp cao. Việc giải LP ở một nút tương đối thuận lợi không bảo đảm cây nhánh cận có ít nút. Nếu cận yếu, thuật toán có thể phải xét rất nhiều nhánh.

Nếu không đủ thời gian để chứng minh tối ưu, vẫn có thể báo cáo:

\[
L\le OPT\le U
\]

cho bài toán cực tiểu, trong đó `L` là cận toàn cục đã chứng minh và `U` là giá trị nghiệm khả thi tốt nhất. Chênh lệch `U - L` là khoảng cách tuyệt đối đã chứng nhận.

Không dùng một cận tại nhánh đã bị bỏ dở như thể đó luôn là cận toàn cục. Cận toàn cục phải phản ánh tất cả những vùng nghiệm còn chưa được loại. Cách báo khoảng cách tương đối giữa các bộ giải có thể khác nhau; cần đọc định nghĩa trước khi so sánh số phần trăm.

## 12. Nghiệm gần nguyên vẫn cần được xác minh

Bộ giải dùng số dấu phẩy động có thể trả giá trị như `0.999999999`. Dung sai nguyên cho phép thuật toán coi nó gần 1 trong một mức xác định. Nhưng khi chuyển thành quyết định nguyên để sử dụng, cần:

1. Xác định quy tắc chuyển đổi theo dung sai của bộ giải.
2. Đánh giá lại mọi ràng buộc trên nghiệm đã chuyển đổi.
3. Tính lại hàm mục tiêu theo dữ liệu và đơn vị cần dùng.
4. Kiểm tra các liên kết logic và giới hạn tài nguyên quan trọng.

Một mô hình có `M` rất lớn có thể làm sai khác nhỏ ở biến nhị phân liên kết với sai khác tài nguyên đáng kể. Vì vậy, chọn cận chặt và thang hệ số hợp lý vừa giúp nới lỏng vừa hỗ trợ tính toán số.

Dung sai là công cụ xử lý số học hữu hạn, không phải quyền bỏ qua một ràng buộc nghiệp vụ nghiêm ngặt mà chưa đánh giá ảnh hưởng.

## 13. Quy trình mô hình hóa và đánh giá

1. **Chốt ngữ nghĩa quyết định:** đối tượng nào không được chia nhỏ, số lượng nào phải nguyên, điều kiện nào là logic.
2. **Định nghĩa biến và miền:** tránh để tên biến thay cho phát biểu toán học.
3. **Viết mục tiêu cùng ràng buộc:** kiểm tra đơn vị, điều kiện biên và trường hợp không có nghiệm.
4. **Tạo nới lỏng và xác định hướng cận:** đây là bước bắt buộc để đọc đúng kết quả LP.
5. **Tìm nghiệm nguyên khả thi:** bằng cấu trúc chuyên biệt, heuristic hoặc tìm kiếm chính xác.
6. **Đánh giá độ chặt:** xem nghiệm phân số, khoảng cách cận và các ràng buộc liên kết yếu.
7. **Làm chặt mô hình có chứng minh:** giới hạn biến, cắt hợp lệ hoặc một cách biểu diễn khác.
8. **Chọn mức bảo đảm:** nghiệm tối ưu, nghiệm có cận chất lượng hoặc nghiệm thực nghiệm chưa có chứng nhận.
9. **Xác minh đầu ra cuối cùng:** khả thi nguyên, mục tiêu và ý nghĩa thực tế.

Heuristic có thể tìm nghiệm tốt nhanh và giúp nhánh cận có cận hữu ích. Nó chỉ trở thành thuật toán xấp xỉ có bảo đảm khi có chứng minh chất lượng phù hợp, và chỉ trở thành phương pháp chính xác khi có cơ chế chứng nhận tối ưu.

## 14. Bài tập tự kiểm tra

1. Viết mô hình nhị phân chọn các tác vụ có giá trị `vi` và nhu cầu `ri` dưới ngân sách `B`. Nới lỏng liên tục của nó cho cận trên hay dưới khi tối đa hóa tổng giá trị?
2. Chứng minh giá trị LP của tam giác phủ đỉnh bằng `1.5` mà không dùng bộ giải.
3. Tạo một nghiệm phân số của bài toán gán hai tác vụ cho hai máy sao cho làm tròn từng biến độc lập vi phạm yêu cầu gán đúng một máy.
4. Trong ví dụ bật thiết bị với `M = 1000`, tính giá trị nguyên, giá trị nới lỏng và tỷ số khoảng cách. Ràng buộc nào làm nới lỏng chặt ngay lập tức?
5. Với cực tiểu, đang có nghiệm khả thi giá trị 120 và cận toàn cục 115. Có thể khẳng định điều gì về sai khác với tối ưu? Có thể gọi 120 là tối ưu chưa?
6. Giải thích vì sao hai nhánh `x ≤ floor(x*)` và `x ≥ ceil(x*)` bao phủ mọi giá trị nguyên khi `x*` không nguyên.
7. Một mô hình luồng chuẩn có nghiệm nguyên thuận lợi. Vì sao thêm một ràng buộc ngân sách tùy ý cần được phân tích lại trước khi tin rằng tính nguyên vẫn giữ?

Nới lỏng liên tục cung cấp một góc nhìn rộng hơn tập nghiệm nguyên. Giá trị của nó nằm ở cận, cấu trúc và khả năng hỗ trợ thuật toán. Để biến một kết quả phân số thành quyết định rời rạc có chất lượng, vẫn cần bảo đảm tính khả thi và một lập luận rõ ràng về khoảng cách với tối ưu.