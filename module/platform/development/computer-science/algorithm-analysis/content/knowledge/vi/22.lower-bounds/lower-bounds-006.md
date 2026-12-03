# Cận so sánh cho sắp xếp các khóa phân biệt từ n! hoán vị

Một thuật toán sắp xếp phải xác định thứ tự tương đối của các khóa đầu vào. Nếu thuật toán chỉ được phép so sánh hai khóa và không được khai thác thông tin khác về giá trị của chúng, mỗi phép so sánh chỉ cho biết khóa này nhỏ hơn hay lớn hơn khóa kia. Từ các kết quả so sánh, thuật toán phải phân biệt được mọi thứ tự đầu vào có thể xảy ra.

Với n khóa phân biệt, có \(n!\) thứ tự đầu vào. Một thuật toán đúng phải có đủ kết quả phân biệt để xử lý tất cả các hoán vị này. Lập luận đếm số lá của cây quyết định cho thấy chiều cao cây ít nhất là \(\log_2(n!)\), tức \(\Omega(n\log n)\). Đây là cận dưới cho mọi thuật toán sắp xếp dựa trên so sánh, không phụ thuộc vào cách cài đặt cụ thể.

## 1. Mô hình sắp xếp dựa trên so sánh

Xét n khóa phân biệt:

\[
x_1,x_2,\ldots,x_n
\]

Thuật toán chỉ được tìm hiểu thứ tự của chúng thông qua phép so sánh hai khóa, chẳng hạn kiểm tra \(x_i<x_j\). Kết quả so sánh xác định khóa nào đứng trước khóa nào trong thứ tự tăng dần.

Mô hình này cho phép thuật toán chọn cặp khóa tiếp theo dựa trên kết quả của các phép so sánh trước đó. Vì vậy, thuật toán có thể thích nghi với dữ liệu trong lúc chạy. Tuy nhiên, nó không được dùng trực tiếp biểu diễn nhị phân, chữ số, giá trị nguyên hoặc một thuộc tính khác của khóa để suy ra thứ tự mà không thông qua phép so sánh.

Do các khóa phân biệt, một phép so sánh giữa hai khóa luôn có hai kết quả khả dĩ:

- \(x_i<x_j\)
- \(x_i>x_j\)

Không có trường hợp bằng nhau. Đây là lý do cây quyết định trong mô hình này có nhiều nhất hai nhánh tại mỗi nút so sánh.

Cận dưới đang xét đếm số phép so sánh. Nếu mỗi phép so sánh có chi phí O(1), cận này cũng là cận dưới thời gian chạy. Nếu mô hình tính toán có thêm thao tác khác hoặc phép so sánh có chi phí riêng, cần diễn giải cận theo đúng đại lượng đã đếm.

## 2. Vì sao có n! thứ tự đầu vào?

Vì mọi khóa đều phân biệt, mỗi hoán vị của n khóa biểu diễn một thứ tự tương đối khác nhau. Số hoán vị là:

\[
n!=n(n-1)(n-2)\cdots2\cdot1
\]

Ví dụ với bốn khóa A, B, C, D, có:

\[
4!=24
\]

thứ tự đầu vào khác nhau.

Một thuật toán sắp xếp đúng phải xử lý được tất cả các thứ tự này. Nếu hai thứ tự đầu vào khác nhau dẫn đến cùng một chuỗi kết quả so sánh và cùng một lá trong cây quyết định, thuật toán sẽ không có đủ thông tin để phân biệt chúng. Vì hai đầu vào cần được sắp xếp theo những thứ tự khác nhau, chúng phải đi đến các lá khác nhau.

Do đó, cây quyết định của thuật toán đúng cần ít nhất n! lá có thể đạt tới.

## 3. Cây quyết định của thuật toán sắp xếp

Ta mô hình hóa một thuật toán sắp xếp bằng cây quyết định nhị phân:

- Mỗi nút trong biểu diễn một phép so sánh giữa hai khóa.
- Nhánh trái biểu diễn kết quả thứ nhất, chẳng hạn \(x_i<x_j\).
- Nhánh phải biểu diễn kết quả còn lại, chẳng hạn \(x_i>x_j\).
- Mỗi lá biểu diễn kết luận cuối cùng của thuật toán, tức thứ tự mà thuật toán xuất ra.

Ở gốc cây, thuật toán thực hiện phép so sánh đầu tiên. Kết quả của phép so sánh quyết định nhánh tiếp theo. Thuật toán tiếp tục như vậy cho đến khi đi đến một lá.

Một đường đi từ gốc đến lá tương ứng với chuỗi kết quả so sánh mà thuật toán quan sát được trên một nhóm đầu vào. Độ dài đường đi là số phép so sánh đã thực hiện cho đầu vào đó.

Vì mỗi nút có tối đa hai nhánh, cây có chiều cao h không thể có nhiều hơn \(2^h\) lá. Nếu cây phải có ít nhất n! lá, chiều cao h phải thỏa mãn:

\[
2^h\geq n!
\]

Lấy logarit cơ số 2:

\[
h\geq\log_2(n!)
\]

Vì chiều cao là số phép so sánh lớn nhất trên một đường đi, ta thu được cận dưới trường hợp xấu nhất.

## 4. Chứng minh cận dưới trường hợp xấu nhất

Giả sử một thuật toán sắp xếp dựa trên so sánh có cận trên h phép so sánh trong trường hợp xấu nhất.

Khi đó cây quyết định có chiều cao không vượt quá h. Một cây nhị phân có chiều cao h có nhiều nhất \(2^h\) lá. Mặt khác, thuật toán đúng phải phân biệt tất cả n! hoán vị, nên cây cần ít nhất n! lá.

Suy ra:

\[
2^h\geq n!
\]

và:

\[
h\geq\log_2(n!)
\]

Do đó mọi thuật toán sắp xếp dựa trên so sánh đều cần ít nhất \(\log_2(n!)\) phép so sánh trong trường hợp xấu nhất.

Cận này không phụ thuộc vào thuật toán dùng insertion sort, merge sort, heap sort hay một chiến lược khác. Nó được suy ra từ số thứ tự đầu vào mà thuật toán phải phân biệt.

## 5. Từ log(n!) đến Ω(n log n)

Để chuyển cận \(\log_2(n!)\) thành dạng quen thuộc \(\Omega(n\log n)\), ta cần ước lượng giai thừa.

Có thể dùng công thức Stirling:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n
\]

Lấy logarit cơ số 2:

\[
\log_2(n!)
=
n\log_2 n
-n\log_2 e
+\frac12\log_2(2\pi n)
+o(1)
\]

Số hạng chi phối là \(n\log_2 n\), nên:

\[
\log_2(n!)=\Theta(n\log n)
\]

Vì vậy:

\[
h\geq\log_2(n!)=\Omega(n\log n)
\]

Có thể chứng minh cận dưới mà không cần công thức Stirling. Với n đủ lớn, ít nhất n/2 thừa số cuối trong tích n! đều không nhỏ hơn n/2. Do đó:

\[
n!\geq\left(\frac n2\right)^{n/2}
\]

Lấy logarit:

\[
\log_2(n!)
\geq
\frac n2\log_2\left(\frac n2\right)
=\Omega(n\log n)
\]

Cách ước lượng này đủ để chứng minh bậc tăng trưởng cần thiết.

## 6. Ví dụ nhỏ với bốn khóa

Với bốn khóa phân biệt, có 24 hoán vị đầu vào. Một cây quyết định nhị phân có chiều cao h phải có ít nhất 24 lá:

\[
2^h\geq24
\]

Do đó:

\[
h\geq\lceil\log_2 24\rceil=5
\]

Điều này có nghĩa mọi thuật toán sắp xếp dựa trên so sánh đều cần ít nhất 5 phép so sánh ở một trường hợp nào đó khi sắp xếp bốn khóa phân biệt.

Cận này không nói mọi đầu vào đều cần 5 phép so sánh. Một số thứ tự đầu vào có thể được sắp xếp sau ít phép so sánh hơn. Nó nói rằng không thể xây dựng một thuật toán đúng có đường đi dài nhất ngắn hơn 5 cho mọi hoán vị.

Khi n lớn, số hoán vị tăng rất nhanh, khiến chiều cao cây quyết định phải tăng ít nhất theo n log n.

## 7. Cận dưới cho số phép so sánh trung bình

Cây quyết định còn cho cận dưới cho số phép so sánh trung bình khi mọi hoán vị đầu vào có xác suất như nhau.

Gọi \(d_i\) là độ sâu của lá thứ i. Nếu có L lá, độ sâu trung bình là:

\[
\overline d=\frac1L\sum_{i=1}^{L}d_i
\]

Với cây nhị phân, bất đẳng thức Kraft cho biết:

\[
\sum_{i=1}^{L}2^{-d_i}\leq1
\]

Dùng bất đẳng thức trung bình cộng lớn hơn hoặc bằng trung bình nhân:

\[
\frac1L\sum_{i=1}^{L}2^{-d_i}
\geq
\left(\prod_{i=1}^{L}2^{-d_i}\right)^{1/L}
=
2^{-\overline d}
\]

Kết hợp với bất đẳng thức Kraft:

\[
2^{-\overline d}\leq\frac1L
\]

Suy ra:

\[
\overline d\geq\log_2 L
\]

Với thuật toán sắp xếp, L ít nhất bằng n!, nên nếu đầu vào phân phối đều trên n! hoán vị:

\[
\mathbb{E}[\text{số phép so sánh}]
\geq\log_2(n!)
=\Omega(n\log n)
\]

Như vậy, ngay cả số phép so sánh trung bình theo phân phối đều cũng không thể thấp hơn bậc n log n trong mô hình này.

## 8. Phân phối đầu vào không đồng đều và entropy

Nếu các hoán vị đầu vào không có xác suất bằng nhau, cận trung bình có thể được diễn đạt bằng entropy của phân phối đầu vào.

Gọi P(\(\pi\)) là xác suất đầu vào có hoán vị \(\pi\). Entropy Shannon là:

\[
H(P)=
-\sum_{\pi}P(\pi)\log_2 P(\pi)
\]

Một cây quyết định nhị phân phân biệt các hoán vị phải có độ dài đường đi trung bình ít nhất bằng entropy:

\[
\mathbb{E}[\text{số phép so sánh}]
\geq H(P)
\]

Khi phân phối đồng đều trên n! hoán vị:

\[
P(\pi)=\frac1{n!}
\]

và:

\[
H(P)=\log_2(n!)
\]

Nếu phân phối tập trung vào một số thứ tự thường gặp, entropy có thể nhỏ hơn \(\log_2(n!)\). Khi đó cận trung bình theo phân phối cũng có thể nhỏ hơn cận trung bình đồng đều.

Điều này không làm thay đổi cận dưới trường hợp xấu nhất: nếu thuật toán vẫn phải sắp xếp đúng mọi hoán vị, cây quyết định vẫn cần đủ n! lá.

## 9. Thuật toán ngẫu nhiên có vượt qua cận dưới không?

Ngẫu nhiên hóa có thể thay đổi cách thuật toán chọn phép so sánh và phân phối số phép so sánh giữa các lần chạy. Tuy nhiên, nếu thuật toán vẫn phải sắp xếp đúng mọi đầu vào với xác suất 1 và chỉ sử dụng phép so sánh giữa các khóa, cận dưới \(\Omega(n\log n)\) vẫn áp dụng cho số phép so sánh kỳ vọng trong trường hợp xấu nhất theo đầu vào.

Có thể xem mỗi chuỗi bit ngẫu nhiên cố định là một thuật toán xác định. Với thuật toán Las Vegas luôn đúng, với hầu hết chuỗi ngẫu nhiên, cây quyết định tương ứng vẫn phải phân biệt tất cả n! hoán vị. Theo cận trung bình của cây quyết định, số phép so sánh trung bình trên phân phối đều của đầu vào ít nhất là \(\log_2(n!)\). Lấy kỳ vọng thêm theo chuỗi ngẫu nhiên vẫn giữ cận này.

Do trường hợp xấu nhất theo đầu vào không nhỏ hơn trung bình trên phân phối đều, tồn tại một đầu vào có số phép so sánh kỳ vọng ít nhất \(\log_2(n!)\).

Kết luận này áp dụng cho thuật toán sắp xếp ngẫu nhiên không lỗi. Nếu thuật toán Monte Carlo được phép xuất thứ tự sai với xác suất dương, lập luận cây quyết định chính xác ở trên không tự động áp dụng nguyên vẹn; cần một chứng minh riêng có tính đến xác suất lỗi.

## 10. Vì sao các thuật toán O(n log n) là tối ưu trong mô hình này?

Merge sort và heap sort có thời gian O(n log n) trong trường hợp xấu nhất. Cận dưới vừa chứng minh cho biết mọi thuật toán sắp xếp dựa trên so sánh đều cần \(\Omega(n\log n)\) phép so sánh ở trường hợp xấu nhất.

Kết hợp hai kết quả:

\[
T(n)=O(n\log n)
\]

và:

\[
T(n)=\Omega(n\log n)
\]

ta có:

\[
T(n)=\Theta(n\log n)
\]

Vì vậy merge sort và heap sort đạt bậc tối ưu trong mô hình so sánh. Điều này không có nghĩa không thể cải thiện hằng số, bộ nhớ phụ, tính ổn định hoặc hiệu năng trên dữ liệu đặc biệt. Nó có nghĩa không thuật toán nào trong cùng mô hình có thể cải thiện bậc tiệm cận trường hợp xấu nhất xuống thấp hơn n log n.

## 11. Vì sao counting sort và radix sort không mâu thuẫn?

Cận \(\Omega(n\log n)\) dựa trên giả định thuật toán chỉ thu thập thông tin thứ tự bằng phép so sánh. Một số thuật toán sắp xếp khai thác cấu trúc khác của khóa nên nằm ngoài mô hình.

**Counting sort** dùng giá trị khóa nguyên trong một miền nhỏ đã biết. Nó đếm số lần xuất hiện của từng giá trị, nên thời gian thường là O(n + U), với U là kích thước miền giá trị.

**Radix sort** xử lý từng chữ số hoặc nhóm bit của khóa. Thời gian phụ thuộc số lượt xử lý chữ số và chi phí mỗi lượt, không chỉ số phép so sánh.

Các thuật toán này không vượt qua cận dưới so sánh; chúng dùng thêm thông tin về biểu diễn và miền giá trị. Nếu miền khóa lớn hoặc biểu diễn không phù hợp, chi phí có thể không còn tốt.

Khi áp dụng cận dưới, phải xác định mô hình tính toán trước. Không được lấy cận của mô hình so sánh rồi áp dụng cho mọi thuật toán sắp xếp.

## 12. Các giả định quyết định phạm vi của cận dưới

Cận \(\Omega(n\log n)\) cho sắp xếp dựa trên so sánh dựa vào các giả định:

1. Có n khóa phân biệt.
2. Mọi thứ tự tương đối trong n! hoán vị đều có thể là đầu vào.
3. Thuật toán phải trả về thứ tự tăng dần đúng cho mọi đầu vào thuộc phạm vi.
4. Thông tin về thứ tự chỉ đến từ phép so sánh giữa các khóa.
5. Mỗi phép so sánh giữa hai khóa phân biệt có tối đa hai kết quả.
6. Cây quyết định phải có một lá phân biệt cho mỗi hoán vị đầu vào.

Nếu khóa có phần tử trùng nhau, số thứ tự khác nhau cần phân biệt có thể ít hơn n!, tùy số lần lặp của từng giá trị. Nếu miền giá trị bị giới hạn hoặc có thể truy cập trực tiếp chữ số, mô hình so sánh không còn mô tả đầy đủ thuật toán.

Nếu thuật toán chỉ cần tìm phần tử nhỏ nhất, kiểm tra một tính chất hoặc sắp xếp gần đúng, số kết quả cần phân biệt cũng khác. Cận dưới phải được suy ra từ bài toán cụ thể, không thể dùng n! cho mọi bài toán xử lý mảng.

## 13. Quy trình xây dựng một chứng minh cận dưới bằng cây quyết định

Khi cần chứng minh một cận dưới cho thuật toán dựa trên so sánh, hãy thực hiện:

1. **Xác định mô hình:** thuật toán được phép thực hiện những phép toán nào và mỗi phép toán cung cấp bao nhiêu kết quả.
2. **Đếm trường hợp cần phân biệt:** xác định số đầu vào hoặc cấu hình đầu vào có thể yêu cầu kết quả khác nhau.
3. **Xây dựng cây quyết định:** biểu diễn mỗi phép kiểm tra thông tin bằng một nút và các kết quả bằng nhánh.
4. **Xác định số lá tối thiểu:** chứng minh hai đầu vào cần kết quả khác nhau không thể đi đến cùng một lá.
5. **Giới hạn số lá theo chiều cao:** với cây nhị phân cao h, số lá không vượt quá \(2^h\).
6. **Suy ra chiều cao:** từ \(2^h\geq L\), kết luận \(h\geq\log_2 L\).
7. **Đổi sang bậc tiệm cận:** ước lượng logarit của số trường hợp, dùng Stirling hoặc một cận đơn giản.
8. **Nêu phạm vi:** chỉ rõ đây là cận trường hợp xấu nhất, trung bình hay kỳ vọng và các giả định đi kèm.

Đối với sắp xếp n khóa phân biệt, L = n!, cây có tối đa hai nhánh mỗi nút, nên chiều cao ít nhất \(\log_2(n!)=\Omega(n\log n)\).

## 14. Những lỗi thường gặp

- **Đếm n đầu vào thay vì n! thứ tự:** thuật toán phải phân biệt các hoán vị, không chỉ số lượng khóa.
- **Dùng ba nhánh cho khóa phân biệt:** so sánh hai khóa phân biệt chỉ có hai kết quả thứ tự.
- **Cho rằng cây có h nút nên có h lá:** giới hạn cần dùng là số lá tối đa \(2^h\) của cây nhị phân có chiều cao h.
- **Nhầm cận dưới với cận trên:** cây quyết định chứng minh mọi thuật toán cần ít nhất một số phép so sánh; nó không tự xây dựng thuật toán đạt cận.
- **Áp dụng cận so sánh cho counting sort:** thuật toán khai thác miền giá trị và nằm ngoài mô hình.
- **Suy ra cận trung bình đồng đều cho mọi phân phối:** cận entropy phụ thuộc phân phối đầu vào.
- **Bỏ qua tính đúng đắn:** nếu thuật toán được phép trả sai, số lá cần thiết và lập luận phải được điều chỉnh.
- **Kết luận không thể cải thiện gì:** cận dưới chỉ giới hạn bậc tiệm cận trong mô hình đã nêu, không cấm cải thiện hằng số hoặc bộ nhớ.

## 15. Ghi nhớ

Với n khóa phân biệt, có n! thứ tự đầu vào. Thuật toán sắp xếp dựa trên so sánh phải phân biệt tất cả các hoán vị, nên cây quyết định nhị phân cần ít nhất n! lá. Cây cao h có tối đa \(2^h\) lá, vì vậy:

\[
h\geq\log_2(n!)=\Omega(n\log n)
\]

Cận này giải thích vì sao merge sort và heap sort đạt bậc tối ưu trong mô hình so sánh. Nó cũng chỉ rõ giới hạn áp dụng: khi thuật toán khai thác miền giá trị, chữ số hoặc thông tin ngoài phép so sánh, cần dùng một mô hình và một chứng minh cận dưới khác.
