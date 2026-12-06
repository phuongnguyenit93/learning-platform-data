# Nguyên lý chuồng bồ câu và dạng tổng quát

Trong chương **Nguyên lý đếm**, bài học này trình bày nguyên lý chuồng bồ câu: nếu phân nhiều đối tượng vào ít ngăn hơn số đối tượng, ít nhất một ngăn phải chứa từ hai đối tượng trở lên. Dạng tổng quát cho biết số đối tượng tối thiểu chắc chắn xuất hiện trong một ngăn khi biết tổng số đối tượng và số ngăn. Đây là một công cụ chứng minh tồn tại rất mạnh: ta có thể khẳng định một sự trùng lặp hoặc một nhóm đủ lớn phải xuất hiện mà không cần xác định chính xác vị trí của nó.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Nguyên lý chuồng bồ câu giúp chứng minh va chạm trong hàm băm, sự trùng lặp dữ liệu, giới hạn của mã hóa hữu hạn và các tính chất tồn tại trong thuật toán.

Sau bài học, người học có thể:

- Phát biểu và áp dụng nguyên lý chuồng bồ câu cơ bản.
- Mô hình hóa đối tượng và ngăn bằng hai tập hợp hữu hạn.
- Dùng dạng tổng quát để xác định số đối tượng tối thiểu trong ít nhất một ngăn.
- Chứng minh kết quả bằng lập luận trung bình hoặc phản chứng.
- Chuyển một bài toán về trùng lặp thành bài toán phân phối đối tượng vào các lớp.
- Áp dụng nguyên lý vào phần dư modulo, ngày sinh, mảng hữu hạn và hàm băm.
- Phân biệt kết luận chắc chắn của nguyên lý với xác suất xảy ra va chạm.
- Nhận diện điều kiện cần để sử dụng nguyên lý một cách chính xác.

## 1. Ý tưởng của nguyên lý chuồng bồ câu

Hãy tưởng tượng có 6 con chim bồ câu cần được đặt vào 5 chiếc chuồng. Vì chỉ có 5 chuồng, không thể mỗi chuồng chứa nhiều nhất một con. Do đó phải có ít nhất một chuồng chứa từ hai con trở lên.

Trong bài toán đếm, ta thay:

- **Bồ câu:** các đối tượng cần phân loại hoặc phân phối.
- **Chuồng:** các nhóm, loại, nhãn hoặc giá trị mà mỗi đối tượng được gán vào.

Nguyên lý không phụ thuộc vào hình dạng vật lý của chuồng. Một “chuồng” có thể là một ngày trong năm, một phần dư modulo, một giá trị đầu ra của hàm băm hoặc một ô trong bảng lưu trữ.

Điểm cốt lõi là số đối tượng lớn hơn số nhóm. Khi mỗi đối tượng được gán vào đúng một nhóm, ít nhất một nhóm phải nhận nhiều hơn một đối tượng.

## 2. Phát biểu toán học của nguyên lý cơ bản

**Nguyên lý chuồng bồ câu (dạng cơ bản):** nếu phân `n+1` đối tượng vào `n` ngăn, thì có ít nhất một ngăn chứa từ hai đối tượng trở lên.

Có thể phát biểu bằng hàm. Cho `X` là tập đối tượng và `Y` là tập ngăn, với:

\[
|X|=n+1,\qquad |Y|=n.
\]

Nếu mỗi đối tượng `x∈X` được gán vào một ngăn `f(x)∈Y`, thì hàm:

\[
f:X\to Y
\]

không thể là đơn ánh. Do đó tồn tại hai đối tượng khác nhau `x₁≠x₂` sao cho:

\[
f(x_1)=f(x_2).
\]

Nói cách khác, ít nhất hai đối tượng nằm trong cùng một ngăn.

### Chứng minh bằng phản chứng

Giả sử không có ngăn nào chứa hai đối tượng. Khi đó mỗi ngăn chứa nhiều nhất một đối tượng. Với `n` ngăn, tổng số đối tượng có thể chứa không vượt quá `n`, mâu thuẫn với việc phải chứa `n+1` đối tượng.

Vậy phải có ít nhất một ngăn chứa từ hai đối tượng trở lên.

## 3. Dạng tổng quát: phân phối `N` đối tượng vào `k` ngăn

Cho `N` đối tượng được phân vào `k` ngăn, trong đó `N,k` là các số nguyên dương. Khi đó có ít nhất một ngăn chứa không ít hơn:

\[
\boxed{\left\lceil\frac Nk\right\rceil}
\]

đối tượng. Ký hiệu `⌈x⌉` là hàm trần, tức số nguyên nhỏ nhất lớn hơn hoặc bằng `x`.

Đây là **nguyên lý chuồng bồ câu tổng quát** (*generalized pigeonhole principle*).

Ví dụ, phân 25 sinh viên vào 4 nhóm. Ta có:

\[
\left\lceil\frac{25}{4}\right\rceil
=\lceil6.25\rceil=7.
\]

Vì vậy chắc chắn có ít nhất một nhóm có từ 7 sinh viên trở lên. Không nhất thiết ta biết nhóm nào, nhưng sự tồn tại của nhóm đó được bảo đảm.

### Chứng minh bằng phản chứng

Giả sử mọi ngăn đều chứa ít hơn `⌈N/k⌉` đối tượng. Vì số đối tượng trong mỗi ngăn là số nguyên, mỗi ngăn chứa nhiều nhất:

\[
\left\lceil\frac Nk\right\rceil-1
\]

đối tượng. Tổng số đối tượng khi đó không vượt quá:

\[
k\left(\left\lceil\frac Nk\right\rceil-1\right).
\]

Do `⌈N/k⌉−1 < N/k`, ta có:

\[
k\left(\left\lceil\frac Nk\right\rceil-1\right)<N.
\]

Điều này mâu thuẫn với việc đã phân đủ `N` đối tượng. Vì vậy có ít nhất một ngăn chứa từ `⌈N/k⌉` đối tượng trở lên.

## 4. Dạng tương đương theo ngưỡng `r`

Một cách phát biểu tiện dụng khác là:

Nếu phân nhiều hơn `k(r−1)` đối tượng vào `k` ngăn, thì có ít nhất một ngăn chứa từ `r` đối tượng trở lên.

Viết bằng ký hiệu:

\[
\boxed{N>k(r-1)\Rightarrow
\text{có ngăn chứa ít nhất }r\text{ đối tượng}.}
\]

Vì số lượng là số nguyên, điều kiện tương đương với:

\[
N\ge k(r-1)+1.
\]

Lý do: nếu mọi ngăn chứa nhiều nhất `r−1` đối tượng, tổng số đối tượng không thể vượt quá `k(r−1)`. Có nhiều hơn số đó thì ít nhất một ngăn phải đạt `r`.

### Ví dụ: bảo đảm có nhóm ít nhất 5 phần tử

Muốn bảo đảm một trong 4 nhóm có ít nhất 5 phần tử, ta cần:

\[
N>4(5-1)=16.
\]

Do đó cần ít nhất 17 đối tượng. Với 16 đối tượng, vẫn có thể phân đều mỗi nhóm 4 phần tử, nên chưa bảo đảm có nhóm 5 phần tử.

## 5. Phân phối cân bằng nhất và ý nghĩa của phép chia lấy dư

Viết phép chia Euclid:

\[
N=qk+s,\qquad 0\le s<k.
\]

Nếu phân phối cân bằng nhất có thể, ta có:

- `s` ngăn chứa `q+1` đối tượng.
- `k−s` ngăn còn lại chứa `q` đối tượng.

Vì vậy ngăn đông nhất chứa đúng:

\[
\left\lceil\frac Nk\right\rceil
=\begin{cases}
q,&s=0,\\
q+1,&s>0.
\end{cases}
\]

Ví dụ, 23 đối tượng vào 5 ngăn: `23=4·5+3`. Có thể phân 3 ngăn, mỗi ngăn 5 đối tượng và 2 ngăn, mỗi ngăn 4 đối tượng. Ngăn đông nhất có 5 đối tượng, đúng bằng `⌈23/5⌉`.

Nguyên lý chuồng bồ câu chỉ bảo đảm tồn tại ngăn đạt cận dưới này. Nó không khẳng định mọi cách phân phối đều cân bằng hoặc có đúng số ngăn chứa `q+1` đối tượng.

## 6. Cách nhận diện “đối tượng” và “ngăn” trong bài toán

Để áp dụng nguyên lý, bước khó nhất thường là chọn đúng hai thành phần:

1. **Đối tượng:** những thứ được đếm, chẳng hạn người, số nguyên, chuỗi, khóa dữ liệu hoặc yêu cầu.
2. **Ngăn:** các lớp mà mỗi đối tượng được gán vào, chẳng hạn ngày sinh, phần dư, giá trị băm hoặc loại trạng thái.

Ta cần một quy tắc gán mỗi đối tượng vào đúng một ngăn. Nếu một đối tượng có thể thuộc nhiều ngăn, hãy xác định một quy tắc phân loại duy nhất hoặc chuyển sang mô hình tập hợp có giao phù hợp.

Một câu hỏi hữu ích là: “Nếu không có hai đối tượng nào cùng ngăn, tối đa có thể có bao nhiêu đối tượng?” Nếu câu trả lời nhỏ hơn số đối tượng thực tế, nguyên lý chuồng bồ câu áp dụng được.

## 7. Ví dụ: ngày sinh trùng nhau

Giả sử có 367 người và xét ngày sinh theo lịch có tối đa 366 ngày khác nhau (bao gồm ngày 29 tháng 2). Xem mỗi ngày là một ngăn và mỗi người là một đối tượng.

Ta có 367 người nhưng chỉ có 366 ngày có thể làm ngày sinh. Theo nguyên lý chuồng bồ câu, ít nhất hai người có cùng ngày sinh.

Nếu chỉ xét năm không nhuận, có 365 ngày; khi đó 366 người đã đủ để bảo đảm hai người trùng ngày sinh.

Đây là kết luận **chắc chắn**, không phải một nhận định xác suất. Nguyên lý không nói xác suất trùng là bao nhiêu khi số người ít hơn số ngày; nó chỉ cho cận bảo đảm khi số đối tượng vượt số ngăn.

## 8. Ví dụ: hai số có cùng phần dư modulo `n`

Cho `n+1` số nguyên bất kỳ. Khi chia mỗi số cho `n`, phần dư chỉ có thể là một trong `n` giá trị:

\[
0,1,2,\ldots,n-1.
\]

Xem `n+1` số nguyên là các đối tượng và `n` phần dư là các ngăn. Theo nguyên lý chuồng bồ câu, tồn tại hai số khác vị trí trong danh sách có cùng phần dư modulo `n`.

Gọi hai số đó là `a` và `b`. Khi ấy:

\[
a\equiv b\pmod n,
\]

nên:

\[
n\mid(a-b).
\]

**Kết luận:** trong bất kỳ `n+1` số nguyên nào, luôn có hai số có hiệu chia hết cho `n`.

Ví dụ, với 6 số nguyên bất kỳ và `n=5`, có hai số có cùng phần dư khi chia cho 5; hiệu của chúng chia hết cho 5.

## 9. Ví dụ: phần dư và hiệu giữa hai phần tử của dãy

Cho một dãy gồm `n+1` số nguyên:

\[
a_1,a_2,\ldots,a_{n+1}.
\]

Theo kết quả phần dư modulo `n`, có hai chỉ số `i≠j` sao cho:

\[
a_i\equiv a_j\pmod n.
\]

Vì vậy hiệu `aᵢ−aⱼ` là bội của `n`. Kết quả này có thể dùng để chứng minh tồn tại hai phần tử có hiệu mang một tính chất chia hết, ngay cả khi ta không biết trước hai phần tử đó nằm ở đâu.

Một biến thể thường gặp là xét tổng tích lũy modulo `n`. Đặt:

\[
s_0=0,\qquad s_j=a_1+\cdots+a_j\pmod n.
\]

Nếu trong `s₀,s₁,...,sₙ` có một phần dư bằng 0, thì tồn tại một đoạn đầu có tổng chia hết cho `n`. Nếu không có phần dư nào bằng 0, có `n` phần dư khác 0 nhưng `n+1` giá trị tích lũy; theo nguyên lý chuồng bồ câu, có hai giá trị trùng nhau. Khi đó hiệu của hai tổng tích lũy, tức tổng của một đoạn liên tiếp, chia hết cho `n`.

Do đó trong mọi dãy `n` số nguyên, luôn tồn tại một đoạn liên tiếp không rỗng có tổng chia hết cho `n`.

## 10. Ví dụ: phần tử trùng trong mảng

Một mảng có `n+1` phần tử, mỗi phần tử là số nguyên thuộc tập:

\[
\{1,2,\ldots,n\}.
\]

Có `n+1` vị trí nhưng chỉ `n` giá trị có thể xuất hiện. Xem vị trí là đối tượng và giá trị là ngăn. Theo nguyên lý chuồng bồ câu, có ít nhất hai vị trí chứa cùng giá trị.

Vì vậy mảng chắc chắn có phần tử lặp. Kết luận này không cần biết mảng được sắp xếp hay không.

Nếu các giá trị thuộc tập có `k` phần tử và mảng có `N` phần tử, dạng tổng quát cho biết có một giá trị xuất hiện ít nhất:

\[
\left\lceil\frac Nk\right\rceil
\]

lần.

## 11. Ứng dụng trong hàm băm và không gian hữu hạn

Một hàm băm ánh xạ khóa đầu vào vào một tập giá trị băm hữu hạn:

\[
h:K\to H.
\]

Nếu tập khóa `K` có nhiều phần tử hơn tập giá trị băm `H`, tức:

\[
|K|>|H|,
\]

thì `h` không thể đơn ánh. Tồn tại hai khóa khác nhau `x≠y` sao cho:

\[
h(x)=h(y).
\]

Đây là **va chạm hàm băm** (*hash collision*). Kết luận không phụ thuộc vào cách thiết kế hàm băm; nó xuất phát từ việc miền khóa lớn hơn miền giá trị băm.

Nếu hàm băm tạo ra `b` bit đầu ra, có tối đa `2ᵇ` giá trị băm. Vì vậy, bất kỳ tập gồm `2ᵇ+1` khóa phân biệt nào cũng phải có ít nhất một cặp va chạm.

Nguyên lý này không cho biết tìm được cặp va chạm nhanh hay khó. Nó chỉ chứng minh cặp đó tồn tại. Tốc độ tìm va chạm phụ thuộc vào cấu trúc hàm băm, cách chọn khóa và thuật toán tìm kiếm.

## 12. Ứng dụng trong lưu trữ và định danh hữu hạn

Một hệ thống có thể dùng mã định danh gồm `b` bit để phân biệt các bản ghi. Vì chỉ có `2ᵇ` chuỗi bit khác nhau, nếu hệ thống cần cấp mã cho nhiều hơn `2ᵇ` đối tượng thì không thể cấp mã duy nhất cho tất cả.

Với `N` đối tượng và `M` mã có thể dùng, nếu `N>M`, phải xảy ra ít nhất một va chạm. Để bảo đảm mã duy nhất, hệ thống cần một trong các hướng:

- Tăng không gian mã để có ít nhất `N` mã khác nhau.
- Dùng mã có độ dài thay đổi hoặc một không gian định danh lớn hơn.
- Cho phép xử lý va chạm bằng cách kiểm tra và cấp mã khác.
- Kết hợp mã với một miền hoặc ngữ cảnh bổ sung nếu định danh thực tế là cặp giá trị.

Nguyên lý chuồng bồ câu cho cận dưới về số mã cần thiết, còn thiết kế cơ chế cấp mã là một vấn đề kỹ thuật riêng.

## 13. Nguyên lý chuồng bồ câu vô hạn

Một phiên bản cho tập vô hạn phát biểu: nếu một tập vô hạn được chia thành hữu hạn nhóm, thì ít nhất một nhóm phải là vô hạn.

Giả sử tập vô hạn `X` được chia thành `k` tập con:

\[
X=A_1\cup A_2\cup\cdots\cup A_k.
\]

Nếu mọi `Aᵢ` đều hữu hạn, hợp của hữu hạn tập hữu hạn cũng hữu hạn. Điều này mâu thuẫn với việc `X` vô hạn. Vì vậy ít nhất một `Aᵢ` phải vô hạn.

Ví dụ, tập số tự nhiên được chia thành các số chẵn và số lẻ. Hai nhóm đều vô hạn. Phiên bản này hữu ích khi phân loại các đối tượng vô hạn theo một số hữu hạn loại.

## 14. Nguyên lý chuồng bồ câu không phải công thức xác suất

Nguyên lý chuồng bồ câu là một định lý tất định: nếu các giả thiết về số đối tượng, số ngăn và cách gán được thỏa mãn, kết luận phải đúng.

Trong khi đó, bài toán xác suất hỏi khả năng xảy ra một sự kiện dưới một mô hình ngẫu nhiên. Ví dụ, bài toán ngày sinh thường hỏi xác suất có ít nhất hai người trùng ngày sinh khi nhóm có một số lượng người nhất định. Đó là một câu hỏi khác với câu hỏi “cần bao nhiêu người để chắc chắn có trùng?”.

Với 366 ngày có thể có, 366 người chưa đủ để nguyên lý bảo đảm trùng ngày; vẫn có thể mỗi người sinh vào một ngày khác nhau. Nhưng 367 người thì chắc chắn có ít nhất hai người trùng ngày. Xác suất trùng có thể cao ngay cả trước ngưỡng bảo đảm, nhưng để tính xác suất cần thêm giả thiết về phân phối ngày sinh.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Không xác định rõ đối tượng và ngăn | Không biết đang phân phối những gì vào những nhóm nào | Viết rõ tập đối tượng, tập ngăn và quy tắc gán |
| Dùng nguyên lý khi số đối tượng không lớn hơn số ngăn | Chưa có bảo đảm phải trùng | So sánh chính xác `N` và `k` |
| Quên hàm trần trong dạng tổng quát | Số đối tượng trong một ngăn phải là số nguyên | Dùng `⌈N/k⌉` |
| Kết luận mọi ngăn đều có ít nhất mức trung bình | Nguyên lý chỉ bảo đảm một ngăn đạt cận dưới | Dùng từ “ít nhất một ngăn” |
| Nhầm tồn tại với xác suất | Nguyên lý không mô tả phân phối ngẫu nhiên | Phân biệt bảo đảm tất định và xác suất |
| Đếm số nhãn nhưng một đối tượng thuộc nhiều nhãn | Mô hình gán một đối tượng vào đúng một ngăn không còn phù hợp | Tạo phân loại loại trừ nhau hoặc mô hình hóa bằng tập hợp khác |
| Kết luận nguyên lý cho biết cặp trùng cụ thể | Định lý chỉ bảo đảm có va chạm, không xác định vị trí | Dùng thuật toán tìm kiếm nếu cần tìm đối tượng cụ thể |
| Bỏ qua miền đầu ra hữu hạn của hàm | Có thể đánh giá sai khả năng đơn ánh | So sánh lực lượng miền xác định và miền giá trị |

## 16. Quy trình áp dụng nguyên lý chuồng bồ câu

Khi cần chứng minh một sự trùng lặp hoặc một nhóm đủ lớn phải tồn tại, hãy làm theo:

1. **Xác định đối tượng:** liệt kê chính xác những gì được phân loại hoặc phân phối.
2. **Xác định ngăn:** xác định các nhóm, lớp, nhãn hoặc giá trị có thể nhận.
3. **Xác định cách gán:** bảo đảm mỗi đối tượng được gán vào một ngăn theo quy tắc rõ ràng.
4. **Đếm số lượng:** tính `N`, số đối tượng, và `k`, số ngăn.
5. **Chọn dạng nguyên lý:** dùng dạng cơ bản nếu cần chứng minh có hai đối tượng trùng; dùng `⌈N/k⌉` hoặc ngưỡng `r` nếu cần cận số lượng trong một ngăn.
6. **Viết kết luận tồn tại:** chỉ ra nhóm nào đó phải đạt cận, dù chưa biết nhóm cụ thể.
7. **Kiểm tra giả thiết:** bảo đảm các ngăn bao phủ mọi khả năng và mỗi đối tượng có một vị trí phân loại hợp lệ.
8. **Phân biệt kết luận:** nêu rõ định lý bảo đảm tồn tại, không tự động cung cấp thuật toán tìm hoặc xác suất xuất hiện.

Trước khi kết luận, hãy tự hỏi:

- Có bao nhiêu đối tượng và bao nhiêu ngăn?
- Mỗi đối tượng có được gán vào đúng một ngăn không?
- Cận cần chứng minh là 2, `r` hay `⌈N/k⌉`?
- Nếu giả sử mọi ngăn đều nhỏ hơn cận, tổng sức chứa tối đa là bao nhiêu?
- Có thể tạo phản chứng bằng cách so sánh tổng sức chứa với `N` không?
- Kết luận có đang nói quá mức điều nguyên lý bảo đảm không?

## 17. Ghi nhớ

- Nếu có `n+1` đối tượng được phân vào `n` ngăn, ít nhất một ngăn chứa từ hai đối tượng trở lên.
- Nếu phân `N` đối tượng vào `k` ngăn, ít nhất một ngăn chứa `⌈N/k⌉` đối tượng trở lên.
- Nếu `N>k(r−1)`, ít nhất một ngăn chứa từ `r` đối tượng trở lên.
- Cận `⌈N/k⌉` là cận dưới được bảo đảm; phân phối cân bằng nhất có thể đạt cận này.
- Nguyên lý thường được dùng để chứng minh tồn tại va chạm, phần dư trùng hoặc nhóm đủ lớn.
- Nếu miền đầu vào của hàm hữu hạn lớn hơn miền đầu ra, hàm không thể đơn ánh.
- Phiên bản vô hạn: chia một tập vô hạn thành hữu hạn nhóm thì ít nhất một nhóm vô hạn.
- Nguyên lý chuồng bồ câu là kết luận tất định, khác với việc tính xác suất xảy ra trùng lặp.
