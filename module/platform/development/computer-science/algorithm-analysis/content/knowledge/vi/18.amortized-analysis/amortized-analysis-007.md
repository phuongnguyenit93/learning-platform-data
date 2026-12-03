# Mảng động tăng theo cấp số nhân và chi phí sao chép tích lũy

Mảng động cho phép chương trình thêm phần tử mà không cần biết trước chính xác số lượng phần tử sẽ lưu. Khi vùng nhớ hiện tại còn chỗ, thao tác thêm chỉ ghi phần tử vào ô kế tiếp. Khi mảng đã đầy, cấu trúc phải cấp phát vùng nhớ lớn hơn và sao chép các phần tử cũ sang vùng mới.

Một lần thêm có thể phải sao chép rất nhiều phần tử, nhưng nếu sức chứa tăng theo cấp số nhân, tổng số phần tử được sao chép sau một chuỗi dài thao tác vẫn chỉ tỷ lệ với số lần thêm. Đây là ví dụ điển hình của phân tích khấu hao: một thao tác riêng lẻ có thể đắt, trong khi chi phí trung bình được phân bổ trên cả chuỗi thao tác có cận hằng số.

## 1. Mô hình mảng động

Mảng động thường duy trì hai thông tin:

- **Kích thước n:** số phần tử đang được lưu.
- **Sức chứa C:** số ô đã cấp phát trong vùng nhớ.

Luôn có \(0 \leq n \leq C\). Các phần tử nằm liên tiếp trong vùng nhớ, từ vị trí 0 đến n - 1. Khi n < C, mảng còn ít nhất một ô trống để thêm phần tử.

Thao tác append(x) có hai trường hợp:

1. Nếu n < C, ghi x vào ô thứ n rồi tăng n lên một đơn vị.
2. Nếu n = C, cấp phát vùng nhớ mới có sức chứa lớn hơn, sao chép n phần tử cũ, ghi x vào ô kế tiếp rồi cập nhật kích thước và sức chứa.

Ta dùng mô hình chi phí đơn giản: mỗi lần ghi một phần tử hoặc sao chép một phần tử tốn một đơn vị. Chi phí cấp phát vùng nhớ có thể được xem là hằng số quản lý; nếu môi trường phải khởi tạo toàn bộ ô nhớ mới, chi phí khởi tạo tỷ lệ với sức chứa mới và vẫn được xử lý bằng cùng phép cộng cấp số nhân.

## 2. Vì sao tăng theo cấp số nhân?

Một chiến lược phổ biến là nhân đôi sức chứa mỗi khi mảng đầy:

\[
C_{\text{mới}} = 2C_{\text{cũ}}
\]

Bắt đầu với sức chứa 1, các mức sức chứa lần lượt là:

\[
1,\ 2,\ 4,\ 8,\ 16,\ 32,\ \ldots
\]

Mỗi lần tăng sức chứa, thuật toán sao chép toàn bộ phần tử hiện có. Số phần tử được sao chép trong từng lần tăng vì thế tăng dần theo dãy:

\[
1,\ 2,\ 4,\ 8,\ \ldots
\]

Thoạt nhìn, những lần sao chép lớn có thể khiến thao tác append có vẻ đắt. Chẳng hạn, khi mảng đang chứa 8 phần tử và sức chứa là 8, lần thêm tiếp theo phải sao chép cả 8 phần tử. Nhưng lần tăng sức chứa kế tiếp chỉ xảy ra sau khi đã thêm được nhiều phần tử mới vào 16 ô. Những lần sao chép lớn cách nhau ngày càng xa.

Điều cần phân tích là tổng số phần tử được sao chép sau m lần append, chứ không chỉ chi phí của lần append đắt nhất.

## 3. Ví dụ: tám lần thêm phần tử

Giả sử mảng ban đầu rỗng, có sức chứa 1 và tăng gấp đôi khi đầy. Bảng sau ghi số phần tử phải sao chép ở mỗi lần append:

| Lần thêm | Kích thước trước thao tác | Sức chứa trước thao tác | Số phần tử sao chép | Sức chứa sau thao tác |
|---:|---:|---:|---:|---:|
| 1 | 0 | 1 | 0 | 1 |
| 2 | 1 | 1 | 1 | 2 |
| 3 | 2 | 2 | 2 | 4 |
| 4 | 3 | 4 | 0 | 4 |
| 5 | 4 | 4 | 4 | 8 |
| 6 | 5 | 8 | 0 | 8 |
| 7 | 6 | 8 | 0 | 8 |
| 8 | 7 | 8 | 0 | 8 |

Sau tám lần thêm:

- Có 8 lần ghi phần tử mới.
- Có \(1+2+4=7\) lần sao chép phần tử cũ.
- Tổng chi phí theo mô hình là \(8+7=15\).

Một lần append có thể tốn nhiều hơn hẳn các lần còn lại. Tuy nhiên, tổng số lần sao chép sau tám lần thêm vẫn cùng bậc với 8.

## 4. Chứng minh tổng số lần sao chép là tuyến tính

Giả sử thực hiện m lần append, bắt đầu từ mảng rỗng có sức chứa 1. Các lần sao chép chỉ xảy ra khi sức chứa cũ lần lượt là:

\[
1,\ 2,\ 4,\ 8,\ \ldots,\ 2^k
\]

Nếu lần tăng sức chứa cuối cùng sao chép \(2^k\) phần tử, tổng số phần tử được sao chép không vượt quá:

\[
S = 1 + 2 + 4 + \cdots + 2^k
\]

Đây là tổng cấp số nhân. Ta có:

\[
S = 2^{k+1}-1
\]

Do lần tăng cuối cùng chỉ xảy ra khi đã có \(2^k\) phần tử, sau lần tăng đó số lần append đã thực hiện lớn hơn \(2^k\). Vì vậy \(2^k < m\), suy ra:

\[
S = 2^{k+1}-1 < 2m
\]

Nếu chuỗi thao tác chưa cần tăng sức chứa, tổng sao chép bằng 0 và bất đẳng thức vẫn đúng.

Mỗi lần append còn ghi đúng một phần tử mới, nên tổng số lần ghi là m. Tổng chi phí là:

\[
T(m) = m + S < m + 2m = 3m
\]

Mặt khác, mọi lần append đều phải ghi phần tử mới, nên \(T(m) \geq m\). Do đó:

\[
T(m) = \Theta(m)
\]

Chi phí khấu hao trên mỗi lần thêm là:

\[
\frac{T(m)}{m} = \Theta(1)
\]

Vậy mảng động tăng gấp đôi có tổng chi phí O(m) cho m lần append và chi phí khấu hao O(1) trên mỗi lần append.

## 5. Một thao tác riêng lẻ và cả chuỗi thao tác

Cần phân biệt hai phát biểu:

- **Trường hợp xấu nhất của một lần append:** nếu mảng đầy và đang chứa n phần tử, thao tác phải sao chép n phần tử, nên chi phí là O(n).
- **Chi phí khấu hao của append:** trên mọi chuỗi m lần thêm bắt đầu từ trạng thái đã nêu, tổng chi phí là O(m), nên chi phí phân bổ trên mỗi lần thêm là O(1).

Không có mâu thuẫn giữa hai kết quả. Cận O(n) mô tả một lần gọi cụ thể trong trạng thái đầy. Cận O(1) khấu hao mô tả chi phí trung bình được phân bổ trên cả chuỗi thao tác.

Chi phí khấu hao không phải là thời gian kỳ vọng theo xác suất. Chứng minh tổng cấp số nhân đúng với mọi chuỗi append trong mô hình tăng gấp đôi, không cần giả định ngẫu nhiên về dữ liệu hoặc thời điểm gọi hàm.

## 6. Phương pháp tổng hợp

Phương pháp tổng hợp cộng trực tiếp chi phí của toàn bộ chuỗi thao tác. Với m lần append:

\[
T(m) = \text{số lần ghi mới} + \text{số lần sao chép}
\]

Ta đã biết số lần ghi mới là m và tổng số lần sao chép nhỏ hơn 2m. Do đó:

\[
T(m) < 3m
\]

Cận này chứng minh tổng chi phí tuyến tính. Chia cho m cho ta cận khấu hao không quá một hằng số.

Ưu điểm của phương pháp tổng hợp là lập luận ngắn gọn, trực tiếp. Nó đặc biệt phù hợp khi có thể đếm tổng số lần một sự kiện đắt xảy ra bằng một tổng cấp số nhân hoặc một phép đếm đơn giản khác.

Phương pháp này thường chỉ cho biết cận tổng. Nếu cần giải thích tại sao chi phí được phân bổ hợp lý cho từng thao tác hoặc muốn mở rộng sang cấu trúc phức tạp hơn, ta có thể dùng phương pháp ghi sổ hoặc phương pháp thế năng.

## 7. Phương pháp ghi sổ

Phương pháp ghi sổ gán cho mỗi thao tác một khoản phí khấu hao. Khoản phí này trả chi phí thực tế của thao tác hiện tại; phần dư được lưu thành tín dụng để thanh toán cho thao tác đắt trong tương lai.

Với mảng tăng gấp đôi, có thể thu 3 đơn vị phí cho mỗi lần append:

- 1 đơn vị trả cho việc ghi phần tử mới.
- 2 đơn vị còn lại được giữ làm tín dụng.

Khi mảng đầy và phải sao chép, các tín dụng đã tích lũy từ những lần thêm trước có thể thanh toán chi phí sao chép. Trước một lần tăng sức chứa từ C lên 2C, kể từ lần tăng trước đã có đủ số lần thêm mới để tích lũy ít nhất C tín dụng dành cho việc sao chép C phần tử hiện có. Ở lần tăng đầu tiên, tín dụng từ lần thêm đầu tiên cũng đủ trả cho việc sao chép phần tử duy nhất.

Vì mỗi lần append chỉ bị thu 3 đơn vị, tổng khoản phí được thu sau m lần append là 3m. Tín dụng luôn đủ thanh toán chi phí thực tế, nên:

\[
T(m) \leq 3m
\]

Đây là một cách nhìn kế toán: các thao tác rẻ đóng góp một phần chi phí để trả cho những lần sao chép đắt xuất hiện không thường xuyên.

Khi xây dựng một lập luận ghi sổ, cần chứng minh tín dụng không bao giờ âm. Nếu một lần tăng sức chứa không có đủ tín dụng để trả cho các bản sao, mức phí khấu hao đã chọn chưa đủ hoặc cách phân bổ tín dụng cần được điều chỉnh.

## 8. Phương pháp thế năng

Phương pháp thế năng gán cho trạng thái hiện tại của cấu trúc một giá trị thế năng \(\Phi\). Thao tác rẻ có thể làm thế năng tăng; thao tác đắt có thể sử dụng phần thế năng đã tích lũy.

Với mảng tăng gấp đôi, gọi n là số phần tử và C là sức chứa. Khi bắt đầu với sức chứa 1, có thể chọn:

\[
\Phi(n,C)=2n-C+1
\]

Trên các trạng thái có thể đạt được bằng chuỗi append từ trạng thái ban đầu này, \(\Phi\) luôn không âm. Ban đầu n = 0, C = 1 nên \(\Phi=0\).

Chi phí khấu hao của một thao tác được định nghĩa:

\[
\widehat{c_i}=c_i+\Phi_i-\Phi_{i-1}
\]

Trong đó cᵢ là chi phí thực tế, còn \(\Phi_{i-1}\) và \(\Phi_i\) là thế năng trước và sau thao tác.

**Trường hợp không cần tăng sức chứa.** Chi phí thực tế là 1 để ghi phần tử mới. Kích thước tăng một, sức chứa giữ nguyên, nên thế năng tăng 2:

\[
\widehat{c_i}=1+2=3
\]

**Trường hợp phải tăng gấp đôi.** Trước thao tác, n = C. Chi phí thực tế gồm C lần sao chép và 1 lần ghi mới, tức C + 1. Sau thao tác, kích thước là C + 1 và sức chứa là 2C. Thế năng trước và sau lần lượt là:

\[
\Phi_{\text{trước}}=2C-C+1=C+1
\]

\[
\Phi_{\text{sau}}=2(C+1)-2C+1=3
\]

Do đó:

\[
\widehat{c_i}=(C+1)+3-(C+1)=3
\]

Trong cả hai trường hợp, chi phí khấu hao của một lần append không vượt quá 3.

Cộng chi phí khấu hao trên m thao tác:

\[
\sum_{i=1}^{m}\widehat{c_i}
=
\sum_{i=1}^{m}c_i+\Phi_m-\Phi_0
\]

Vì \(\Phi_0=0\) và \(\Phi_m\geq0\), ta có:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\widehat{c_i}
\leq 3m
\]

Vậy tổng chi phí thực tế không vượt quá 3m. Phương pháp thế năng đưa ra cùng cận với phương pháp tổng hợp, nhưng cung cấp một đại lượng trạng thái để theo dõi phần chi phí đã tích lũy.

## 9. Tổng quát hóa: hệ số tăng sức chứa bất kỳ

Không nhất thiết phải nhân đôi sức chứa. Giả sử mỗi lần đầy, sức chứa được nhân với một hệ số cố định \(\alpha > 1\):

\[
C_{\text{mới}}=\alpha C_{\text{cũ}}
\]

Bỏ qua sai số làm tròn số nguyên, các mức sức chứa có dạng:

\[
C_0,\ \alpha C_0,\ \alpha^2 C_0,\ \ldots,\ \alpha^k C_0
\]

Tổng số phần tử phải sao chép bị chặn bởi tổng cấp số nhân:

\[
S
\leq C_0+\alpha C_0+\cdots+\alpha^{k-1}C_0
\]

\[
S
<
\frac{\alpha}{\alpha-1}m
\]

Với \(\alpha\) là hằng số lớn hơn 1, hệ số \(\alpha/(\alpha-1)\) là hằng số. Vì vậy tổng chi phí m lần append vẫn là O(m), và chi phí khấu hao mỗi lần vẫn là O(1).

Hệ số tăng ảnh hưởng đến hằng số và lượng bộ nhớ trống:

| Hệ số tăng | Tổng quát về số lần sao chép | Dung lượng trống sau khi tăng |
|---|---|---|
| 2 | Ít lần tăng hơn, tổng sao chép có cận nhỏ hơn 2m | Có thể còn gần một nửa sức chứa |
| 1,5 | Tăng thường xuyên hơn, hệ số sao chép lớn hơn | Phần trống thường ít hơn so với tăng gấp đôi |
| 1,25 | Tăng thường xuyên hơn nữa | Ít lãng phí dung lượng hơn, nhưng sao chép tích lũy nhiều hơn |

Các con số cụ thể phụ thuộc vào quy tắc làm tròn sức chứa và thời điểm cấp phát. Điều quan trọng là hệ số tăng phải lớn hơn 1 và không tiến sát 1 theo cách phụ thuộc vào n nếu muốn giữ cận khấu hao O(1) với hằng số độc lập kích thước đầu vào.

## 10. Điều gì xảy ra nếu chỉ tăng thêm một lượng cố định?

Giả sử mỗi lần mảng đầy, cấu trúc chỉ tăng thêm k ô, trong đó k là hằng số. Các sức chứa sẽ là:

\[
k,\ 2k,\ 3k,\ \ldots
\]

Khi thêm m phần tử, các lần tăng sức chứa có thể sao chép khoảng:

\[
k+2k+3k+\cdots+qk
\]

với q có bậc \(\Theta(m/k)\). Tổng này là:

\[
k\frac{q(q+1)}{2}=\Theta(m^2)
\]

Khi k cố định, tổng chi phí sao chép là Θ(m²). Chi phí khấu hao trên mỗi lần append khi đó là Θ(m), tăng theo kích thước chuỗi.

So sánh hai chiến lược:

- Tăng theo cấp số nhân: tổng chi phí append là O(m).
- Tăng thêm một lượng cố định: tổng chi phí append có thể là Θ(m²).

Đây là lý do mảng động thường tăng theo một tỷ lệ cố định thay vì chỉ mở rộng thêm một số ô cố định.

## 11. Chi phí bộ nhớ và đánh đổi thực tế

Tăng gấp đôi giúp giảm số lần sao chép nhưng có thể để lại vùng nhớ chưa sử dụng. Với chiến lược chỉ append và không thu nhỏ, sau khi tăng sức chứa thành C, kích thước n lớn hơn một nửa C. Vì vậy sức chứa luôn có cận O(n), và bộ nhớ của mảng vẫn là O(n).

Có ba đại lượng cần xem xét:

- **Thời gian cập nhật:** hệ số tăng lớn thường làm giảm tần suất sao chép.
- **Bộ nhớ trống:** hệ số tăng lớn có thể để lại nhiều ô chưa dùng sau một lần cấp phát.
- **Đỉnh bộ nhớ khi sao chép:** trong lúc tăng sức chứa, vùng cũ và vùng mới có thể cùng tồn tại. Nếu vùng mới có sức chứa 2C, nhu cầu bộ nhớ tạm thời có thể xấp xỉ 3C ô trước khi vùng cũ được giải phóng.

Trong môi trường bị giới hạn bộ nhớ, đỉnh sử dụng bộ nhớ có thể quan trọng như dung lượng cuối cùng. Một hệ số tăng nhỏ hơn có thể tiết kiệm vùng trống nhưng làm tăng số lần sao chép và tổng công việc.

Nếu chương trình biết trước số phần tử gần đúng, thao tác reserve hoặc cấp phát trước có thể tránh nhiều lần tăng sức chứa. Chi phí cấp phát ban đầu vẫn có thể là O(n), nhưng sau đó m lần thêm trong sức chứa đã dự trù không cần sao chép. Khi đánh giá toàn bộ chương trình, cần tính cả chi phí reserve và số phần tử thực tế được thêm.

## 12. Xóa phần tử và thu nhỏ mảng

Kết quả O(1) khấu hao ở trên xét chuỗi append và chiến lược tăng sức chứa. Nếu cấu trúc còn hỗ trợ xóa và thu nhỏ vùng nhớ, cần phân tích chính sách thu nhỏ riêng.

Nếu mảng tăng gấp đôi khi đầy và giảm một nửa ngay khi kích thước giảm xuống dưới một nửa sức chứa, một chuỗi thao tác xen kẽ thêm và xóa có thể khiến cấu trúc liên tục tăng rồi giảm sức chứa. Mỗi lần thay đổi có thể sao chép nhiều phần tử, dẫn đến chi phí cao.

Một chính sách phổ biến là chỉ thu nhỏ khi mức sử dụng giảm xuống dưới một phần tư sức chứa, sau đó giảm sức chứa còn một nửa. Khoảng cách giữa ngưỡng tăng và ngưỡng giảm tạo ra vùng đệm, tránh việc hai thao tác liên tiếp làm cấu trúc liên tục đổi kích thước.

Phân tích đầy đủ cho cả append và delete cần xây dựng lại lập luận tổng hợp hoặc thế năng với các ngưỡng tăng/giảm cụ thể. Không thể tự động áp dụng nguyên kết luận của mô hình append-only cho mọi chính sách xóa.

## 13. Những lỗi phân tích thường gặp

- **Dùng cận của một lần append cho cả chuỗi:** một lần thêm có thể tốn O(n), nhưng tổng chi phí m lần thêm chỉ O(m) trong chiến lược tăng theo cấp số nhân.
- **Chỉ đếm số lần cấp phát:** chi phí chính của lần tăng sức chứa thường là sao chép các phần tử hiện có; phải cộng số phần tử được sao chép.
- **Cộng sai tổng cấp số nhân:** \(1+2+\cdots+2^k\) nhỏ hơn \(2^{k+1}\), không phải \(k\cdot2^k\).
- **Nhầm khấu hao với kỳ vọng:** khấu hao là cận tổng cho chuỗi thao tác, không yêu cầu phân phối xác suất.
- **Bỏ qua hệ số tăng:** nếu hệ số tăng phụ thuộc kích thước đầu vào và tiến sát 1, hằng số trong cận sao chép có thể không còn độc lập với n.
- **Bỏ qua bộ nhớ tạm:** trong lúc sao chép, vùng nhớ cũ và mới có thể cùng tồn tại.
- **Áp dụng kết quả append-only cho thao tác xóa:** nếu có thu nhỏ, cần phân tích cả ngưỡng tăng và giảm để tránh đổi kích thước liên tục.

## 14. Quy trình phân tích một mảng động

Khi đánh giá một cách triển khai mảng động, hãy lần lượt trả lời:

1. Sức chứa ban đầu là bao nhiêu và mảng tăng theo quy tắc nào?
2. Một lần append khi còn chỗ tốn bao nhiêu thao tác?
3. Khi đầy, có bao nhiêu phần tử phải sao chép và sức chứa mới là bao nhiêu?
4. Các sức chứa tại những lần tăng tạo thành dãy nào?
5. Tổng số phần tử được sao chép sau m lần thêm là bao nhiêu?
6. Tổng số lần ghi phần tử mới và chi phí cấp phát có ảnh hưởng thế nào?
7. Cận tổng có tuyến tính theo m không?
8. Chi phí khấu hao trên mỗi lần append là bao nhiêu?
9. Bộ nhớ trống và bộ nhớ tạm khi tăng sức chứa có nằm trong giới hạn không?
10. Nếu có thao tác xóa, chính sách thu nhỏ có tránh tăng giảm liên tục không?

Một bảng phép đếm giúp trình bày rõ kết quả:

| Thành phần | Tổng sau m lần append |
|---|---:|
| Ghi phần tử mới | m |
| Sao chép phần tử khi tăng gấp đôi | nhỏ hơn 2m |
| Tổng chi phí theo mô hình đơn vị | nhỏ hơn 3m |
| Chi phí khấu hao mỗi lần | O(1) |
| Bộ nhớ cuối cùng | O(m) |

## 15. Ghi nhớ

Mảng động tăng theo cấp số nhân có thể thực hiện một lần append với chi phí O(n) khi phải cấp phát vùng nhớ mới và sao chép n phần tử. Tuy nhiên, các lần sao chép xảy ra ở sức chứa 1, 2, 4, 8 và tiếp tục nhân đôi. Tổng số phần tử được sao chép sau m lần thêm nhỏ hơn 2m.

Cộng thêm m lần ghi phần tử mới, tổng chi phí nhỏ hơn 3m. Vì vậy, chi phí khấu hao của append là O(1), dù một số lần gọi riêng lẻ vẫn tốn O(n). Kết luận này là bảo đảm cho toàn bộ chuỗi thao tác trong mô hình tăng sức chứa đã nêu, và có thể được chứng minh bằng phương pháp tổng hợp, ghi sổ hoặc thế năng.
