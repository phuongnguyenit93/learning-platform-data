# Cận dưới cho một thuật toán khác với cận dưới cho mọi thuật toán

Khi nói một thuật toán có cận dưới `Ω(n²)`, ta đang mô tả chi phí của một thuật toán cụ thể theo một cách phân tích đã chọn. Khi nói bài toán sắp xếp có cận dưới `Ω(n log n)` trong mô hình so sánh, ta đưa ra một kết luận mạnh hơn: mọi thuật toán đúng thuộc mô hình đó đều cần ít nhất bấy nhiêu phép so sánh trong trường hợp xấu nhất.

Hai phát biểu đều dùng ký hiệu Omega, nhưng lượng hóa trên các đối tượng khác nhau. Cận dưới của một thuật toán được chứng minh bằng cách đếm công việc mà chính thuật toán đó thực hiện. Cận dưới của bài toán phải chứng minh rằng không thuật toán đúng nào trong mô hình đang xét có thể làm ít công việc hơn trên mọi đầu vào.

Bài học này xây dựng sự khác biệt đó bằng định nghĩa hình thức, ví dụ insertion sort, tìm kiếm, tìm cực đại và sắp xếp bằng so sánh. Ta cũng trình bày các kỹ thuật chứng minh như decision tree, adversary và lập luận thông tin, đồng thời giải thích vì sao mọi cận dưới đều phải gắn với một mô hình tính toán cụ thể.

## 1. Cận dưới nói điều gì?

Phân tích thuật toán thường tìm ba loại cận:

- **Cận trên:** thuật toán không cần nhiều hơn một lượng công việc theo hàm đã cho, thường ký hiệu `O(g(n))`.
- **Cận dưới:** thuật toán hoặc bài toán cần ít nhất một lượng công việc theo hàm đã cho, ký hiệu `Ω(g(n))`.
- **Cận chặt:** cận trên và cận dưới cùng bậc, ký hiệu `Θ(g(n))`.

Với một hàm không âm `f(n)`, phát biểu:

\[
f(n)\in\Omega(g(n))
\]

có nghĩa là tồn tại các hằng số `c>0` và `n₀` sao cho:

\[
f(n)\ge c\,g(n)\qquad\text{với mọi }n\ge n_0.
\]

Omega mô tả tốc độ tăng tiệm cận. Nó không nhất thiết là cận chặt: `n²∈Ω(n)` đúng, nhưng `Ω(n)` yếu hơn nhiều so với `Θ(n²)`.

Trước khi viết một cận dưới, cần xác định rõ `f(n)` đang biểu diễn điều gì: thời gian của một thuật toán, số phép so sánh, số lần truy cập bộ nhớ, số bit đọc, hay chi phí tối ưu của cả bài toán.

## 2. Cận dưới của một thuật toán cụ thể

Giả sử `A` là một thuật toán đã được xác định. Ký hiệu `T_A(x)` là chi phí thuật toán `A` trên đầu vào `x`.

Nếu xét trường hợp xấu nhất trên các đầu vào có kích thước `n`, đặt:

\[
W_A(n)=\max_{|x|=n}T_A(x).
\]

Tương tự, trường hợp tốt nhất của thuật toán có thể ký hiệu:

\[
B_A(n)=\min_{|x|=n}T_A(x).
\]

Với average-case, cần một phân phối `D_n` và dùng kỳ vọng `E_{x∼D_n}[T_A(x)]`; không có phân phối thì không có một hàm average-case duy nhất.

Phát biểu:

\[
W_A(n)\in\Omega(g(n))
\]

chỉ nói rằng thuật toán `A` có một lượng công việc tối thiểu theo bậc `g(n)` trong trường hợp xấu nhất.

Ta có thể chứng minh cận này bằng cách:

- Đếm số vòng lặp mà mã chắc chắn thực hiện.
- Chỉ ra một họ đầu vào khiến thuật toán phải đi qua nhiều bước.
- Đếm số phép so sánh, phép gán hoặc lần truy cập dữ liệu.
- Phân tích một truy hồi mô tả chính thuật toán đó.

### Ví dụ: insertion sort có worst-case Ω(n²)

Insertion sort chèn từng phần tử vào đoạn đầu đã được sắp xếp. Trên đầu vào giảm dần gồm `n` phần tử phân biệt, lần chèn thứ `i` phải dịch chuyển và so sánh với khoảng `i` phần tử trước đó.

Số phép dịch chuyển có dạng:

\[
1+2+\cdots+(n-1)
=\frac{n(n-1)}2
=\Theta(n^2).
\]

Do đó, riêng thuật toán insertion sort có:

\[
W_{insertion}(n)\in\Omega(n^2).
\]

Đây là cận dưới cho insertion sort trong trường hợp xấu nhất. Nó chưa nói rằng mọi thuật toán sắp xếp đều cần `Ω(n²)`.

## 3. Cận dưới của một bài toán

Một bài toán có nhiều thuật toán giải khác nhau. Gọi `A_M` là tập các thuật toán đúng giải bài toán trong mô hình tính toán `M`.

Định nghĩa chi phí tối ưu trong trường hợp xấu nhất:

\[
OPT_M(n)=\inf_{A\in A_M}W_A(n).
\]

Một cận dưới của bài toán có dạng:

\[
\boxed{OPT_M(n)\in\Omega(f(n)).}
\]

Nói cách khác, tồn tại `c>0` và `n₀` sao cho mọi thuật toán đúng trong mô hình `M` đều có trường hợp xấu nhất cần ít nhất `c f(n)` đơn vị chi phí khi `n≥n₀`.

Điểm quan trọng là cận phải áp dụng cho **mọi thuật toán đúng thuộc mô hình đã nêu**, chứ không chỉ cho một cách cài đặt.

### Tại sao kết luận này mạnh hơn?

Nếu một thuật toán cụ thể có `Ω(n²)`, ta vẫn có thể tìm thuật toán khác chạy `O(n log n)`. Cận `Ω(n²)` của thuật toán đầu không cản trở thuật toán thứ hai.

Nếu bài toán có cận dưới `Ω(n log n)` trong mô hình so sánh, không thuật toán so sánh nào có thể đạt `o(n log n)` trong trường hợp xấu nhất. Đây là giới hạn của cả lớp thuật toán, không phải giới hạn của riêng một cách cài đặt.

## 4. Cùng ký hiệu Omega nhưng khác lượng hóa

| Phát biểu | Đối tượng được xét | Điều phải chứng minh |
| --- | --- | --- |
| `W_A(n)∈Ω(g(n))` | Một thuật toán `A` | Chính `A` cần ít nhất bậc `g(n)` trong trường hợp xấu nhất |
| `OPT_M(n)∈Ω(f(n))` | Một bài toán trong mô hình `M` | Mọi thuật toán đúng thuộc `M` đều bị chặn dưới bởi bậc `f(n)` |
| `T_A(x)∈Ω(g(|x|))` trên một họ đầu vào | Một thuật toán trên họ đầu vào cụ thể | Mỗi đầu vào trong họ được nêu buộc `A` làm ít nhất lượng công việc đó |
| `Best_A(n)∈Ω(g(n))` | Trường hợp tốt nhất của `A` | Ngay cả đầu vào thuận lợi nhất cũng cần ít nhất bậc `g(n)` |

Không được bỏ mất điều kiện worst-case, average-case hoặc best-case khi diễn giải cận. Cận dưới cho một trường hợp cụ thể không tự động là cận dưới cho mọi đầu vào.

## 5. Ví dụ đối chiếu: insertion sort và bài toán sắp xếp

Ta đã thấy insertion sort có worst-case `Θ(n²)`. Nhưng trong mô hình so sánh, bài toán sắp xếp có cận dưới worst-case `Ω(n log n)`.

Merge sort hoặc heap sort đạt `O(n log n)` trong trường hợp xấu nhất. Vì vậy, cận dưới của bài toán và cận trên của các thuật toán này khớp nhau về bậc:

\[
OPT_{comparison-sort}(n)\in\Omega(n\log n),
\]

và tồn tại thuật toán `A` sao cho:

\[
W_A(n)\in O(n\log n).
\]

Suy ra chi phí tối ưu của sắp xếp so sánh là:

\[
\boxed{OPT_{comparison-sort}(n)\in\Theta(n\log n).}
\]

Điều này không biến cận dưới `Ω(n log n)` thành `Ω(n²)`. Insertion sort có thể kém tối ưu trên đầu vào xấu, trong khi bài toán vẫn có thuật toán đạt bậc `n log n`.

## 6. Vì sao cận dưới phải nêu mô hình tính toán?

Một cận dưới luôn được chứng minh dựa trên những thao tác mà mô hình cho phép và chi phí gán cho chúng.

Ví dụ, cận dưới `Ω(n log n)` của sắp xếp áp dụng cho **mô hình sắp xếp bằng so sánh** với các khóa phân biệt. Mô hình giả sử thuật toán học thứ tự các khóa thông qua các phép so sánh hai khóa; mỗi phép so sánh có số kết quả hữu hạn (thường là hai khi các khóa phân biệt).

Nếu khóa là số nguyên trong miền nhỏ, thuật toán có thể dùng bảng đếm hoặc khai thác biểu diễn chữ số. Counting sort có thời gian `O(n+U)` với miền khóa có kích thước `U`, và radix sort có thể đạt cận tuyến tính theo số chữ số hoặc số lượt xử lý. Chúng không mâu thuẫn với cận `Ω(n log n)` vì chúng không thuộc mô hình chỉ dùng so sánh theo cùng cách.

Một cận dưới có ý nghĩa khi phát biểu đủ:

- Bài toán nào đang được giải?
- Đầu vào được biểu diễn như thế nào?
- Những phép toán nào được cho phép?
- Chi phí của mỗi phép toán là gì?
- Cận xét theo worst-case, average-case hay xác suất của thuật toán ngẫu nhiên?

Không có mô hình, câu “mọi thuật toán đều cần `Ω(f(n))`” thường quá rộng và dễ sai.

## 7. Decision tree: biến thuật toán thành cây quyết định

Một kỹ thuật phổ biến để chứng minh cận dưới là mô hình cây quyết định (decision tree). Trong mô hình so sánh, mỗi nút trong cây là một phép so sánh; các nhánh là kết quả có thể xảy ra; mỗi lá tương ứng với một kết quả mà thuật toán phải xác định.

Nếu mỗi phép so sánh có tối đa `b` kết quả, cây có độ sâu `h` có nhiều nhất:

\[
b^h
\]

lá ở độ sâu không vượt quá `h`.

Nếu bài toán yêu cầu phân biệt ít nhất `L` trường hợp đầu vào khác nhau, cây phải có ít nhất `L` lá. Do đó:

\[
b^h\ge L
\quad\Longrightarrow\quad
h\ge\log_b L.
\]

Nếu một phép so sánh có hai kết quả trên đầu vào phân biệt, ta dùng `b=2`. Số trường hợp cần phân biệt càng lớn thì số phép so sánh trong trường hợp xấu nhất càng phải lớn.

Decision tree không đếm số dòng mã. Nó đếm lượng thông tin mà thuật toán cần thu được để phân biệt các trường hợp cho ra đáp án khác nhau.

## 8. Cận dưới Ω(n log n) cho sắp xếp bằng so sánh

Giả sử có `n` khóa phân biệt. Có:

\[
n!
\]

thứ tự đầu vào khác nhau, tương ứng với `n!` hoán vị.

Một thuật toán sắp xếp đúng bằng so sánh phải phân biệt tất cả các hoán vị này: mỗi hoán vị có thứ tự khác nhau và thuật toán phải xác định đúng thứ tự tăng dần. Vì vậy, cây quyết định phải có ít nhất `n!` lá.

Với cây nhị phân có độ sâu xấu nhất `h`:

\[
2^h\ge n!.
\]

Lấy logarit cơ số `2`:

\[
h\ge\log_2(n!).
\]

Dùng xấp xỉ Stirling:

\[
n!\approx\sqrt{2\pi n}\left(\frac ne\right)^n,
\]

nên:

\[
\log_2(n!)=\Theta(n\log n).
\]

Do đó, mọi thuật toán sắp xếp bằng so sánh đều cần:

\[
\boxed{\Omega(n\log n)}
\]

phép so sánh trong trường hợp xấu nhất.

### Phạm vi của chứng minh

Chứng minh dùng các giả định:

- Các khóa phân biệt.
- Thuật toán chỉ học thứ tự thông qua phép so sánh.
- Mỗi phép so sánh có tối đa hai kết quả cần phân biệt.
- Thuật toán phải sắp xếp đúng với mọi hoán vị đầu vào.

Nếu cho phép khai thác miền khóa nguyên nhỏ hoặc thông tin bổ sung về đầu vào, mô hình thay đổi và cận này không còn áp dụng trực tiếp.

## 9. Cận dưới cho tìm phần tử lớn nhất: ít nhất n−1 phép so sánh

Cho `n` phần tử phân biệt, cần tìm phần tử lớn nhất bằng các phép so sánh.

Ban đầu, mọi phần tử đều có thể là cực đại. Một phép so sánh giữa hai phần tử cho biết phần tử nhỏ hơn không thể là cực đại; nó loại được tối đa một ứng viên.

Để còn đúng một ứng viên có thể là cực đại, phải loại `n-1` ứng viên. Vì mỗi phép so sánh loại được nhiều nhất một ứng viên:

\[
\boxed{\text{số phép so sánh}\ge n-1.}
\]

Thuật toán quét mảng giữ phần tử lớn nhất hiện thời và so sánh nó với từng phần tử còn lại, dùng đúng `n-1` phép so sánh. Do đó, cận dưới và cận trên khớp nhau:

\[
OPT_{max}(n)=\Theta(n).
\]

Đây là cận dưới của bài toán tìm cực đại trong mô hình so sánh, vì lập luận loại ứng viên áp dụng cho mọi thuật toán đúng thuộc mô hình đó.

## 10. Cận dưới cho tìm kiếm trong mảng chưa sắp xếp

Cho mảng không có thứ tự gồm `n` phần tử và cần xác định một khóa `x` có xuất hiện hay không.

Xét trường hợp `x` không xuất hiện. Nếu thuật toán chưa kiểm tra một vị trí nào đó, một đối thủ có thể đặt `x` tại vị trí chưa kiểm tra mà vẫn giữ nguyên mọi kết quả quan sát được. Thuật toán sẽ không phân biệt được đầu vào không chứa `x` với đầu vào có `x` ở vị trí đó.

Vì phải đúng trên cả hai đầu vào, thuật toán tất định trong trường hợp xấu nhất phải kiểm tra mọi vị trí:

\[
\boxed{\Omega(n).}
\]

Tìm kiếm tuyến tính dùng tối đa `n` phép so sánh, nên đạt cận chặt `Θ(n)` trong worst-case.

Nếu mảng đã được sắp xếp, bài toán có thêm cấu trúc. Binary search đạt `O(log n)` và cận dưới theo mô hình so sánh cũng là `Ω(log n)` cho tìm kiếm chính xác trong worst-case, vì phải phân biệt `n` vị trí hoặc các khoảng chèn tương ứng. Không được chuyển cận `Ω(n)` của mảng chưa sắp xếp sang mảng đã sắp xếp.

## 11. Adversary method: đối thủ giữ lại các khả năng

Phương pháp đối thủ (adversary method) chứng minh cận dưới bằng cách tưởng tượng một đối thủ trả lời các truy vấn của thuật toán sao cho vẫn còn nhiều đầu vào hợp lệ phù hợp với mọi quan sát trước đó.

Đối thủ không nhất thiết phải biết trước toàn bộ đầu vào. Nó chỉ cần duy trì một tập các khả năng chưa bị loại bỏ và trả lời nhất quán.

Quy trình chung:

1. Xác định thông tin thuật toán có thể hỏi hoặc quan sát.
2. Duy trì tập đầu vào còn phù hợp với các câu trả lời trước đó.
3. Với mỗi truy vấn, chọn câu trả lời làm giảm ít nhất khả năng chưa phân biệt, nhưng vẫn nhất quán với một đầu vào hợp lệ.
4. Chỉ khi thuật toán đã thực hiện đủ truy vấn thì đối thủ mới không thể giữ lại hai đầu vào cho đáp án khác nhau.
5. Đếm số truy vấn bắt buộc.

### Ví dụ tìm kiếm chưa sắp xếp

Đối thủ trả lời “không phải `x`” cho mọi vị trí được kiểm tra. Trước khi kiểm tra đủ `n` vị trí, vẫn còn một vị trí chưa biết có thể chứa `x`. Thuật toán chưa thể trả lời chắc chắn.

### Ví dụ tìm cực đại

Đối thủ luôn cho phép phần tử thắng một phép so sánh tiếp tục là ứng viên cực đại, còn phần tử thua bị loại. Cần `n-1` lần loại ứng viên trước khi chỉ còn một phần tử.

Adversary method đặc biệt hữu ích khi đếm số truy vấn, phép so sánh hoặc bước tương tác mà thuật toán buộc phải thực hiện.

## 12. Lập luận thông tin và số trường hợp cần phân biệt

Một thuật toán chỉ có thể đưa ra đáp án đúng sau khi thu thập đủ thông tin để phân biệt các trường hợp dẫn đến đáp án khác nhau.

Nếu mỗi phép quan sát có tối đa `b` kết quả, sau `k` phép quan sát có nhiều nhất `b^k` chuỗi kết quả. Nếu cần phân biệt `L` trường hợp, phải có:

\[
b^k\ge L
\quad\Longrightarrow\quad
k\ge\log_b L.
\]

Đây là nguyên lý đếm thông tin. Decision tree là cách biểu diễn trực quan của nguyên lý đó.

Lưu ý: số trường hợp cần phân biệt phải được xác định đúng theo bài toán. Không phải mọi đầu vào khác nhau đều cần một lá khác nhau; nếu nhiều đầu vào có cùng đáp án và thuật toán có thể gộp chúng một cách đúng đắn, không được đếm thừa số lá.

## 13. Cận dưới do phải đọc đầu vào

Một số bài toán có cận dưới xuất phát từ lượng dữ liệu mà thuật toán buộc phải kiểm tra.

Ví dụ, muốn xác định chính xác phần tử lớn nhất của một mảng không có thông tin bổ sung, thuật toán không thể bỏ qua một phần tử chưa đọc: phần tử đó có thể lớn hơn tất cả phần tử đã thấy. Vì vậy, trong mô hình truy cập từng phần tử, phải đọc ít nhất `n` giá trị trong trường hợp xấu nhất.

Nếu đầu vào có `n` bản ghi và mỗi bản ghi chứa `b` bit mà mọi bit đều có thể ảnh hưởng đến kết quả, một mô hình bit có thể cần đọc lượng dữ liệu tỷ lệ với tổng độ dài đầu vào:

\[
\Omega(nb)\text{ bit truy cập}.
\]

Cận này phụ thuộc bài toán và cách mã hóa. Nếu đầu vào đã được nén hoặc có chỉ mục tóm tắt được phép dùng, lượng thông tin cần đọc có thể khác. Phải nêu rõ mô hình đầu vào trước khi khẳng định cận đọc dữ liệu.

## 14. Cận dưới do kích thước đầu ra

Nếu bài toán yêu cầu xuất ra `k` phần tử hoặc `L` ký tự, chỉ riêng việc ghi kết quả đã cần ít nhất lượng công việc tỷ lệ với kích thước đầu ra trong mô hình ghi từng đơn vị:

\[
\Omega(k)\quad\text{hoặc}\quad\Omega(L).
\]

Ví dụ, in toàn bộ một mảng có `n` phần tử cần `Ω(n)` thao tác ghi phần tử. Thuật toán không thể xuất một kết quả có kích thước tuyến tính trong thời gian tiệm cận nhỏ hơn tuyến tính nếu mỗi đơn vị đầu ra phải được ghi riêng.

Đây là cận dưới hiển nhiên nhưng hữu ích: nó thường cho biết một thuật toán đã tối ưu đến mức nào khi thời gian chạy cùng bậc với kích thước đầu ra.

## 15. Cận dưới cho worst-case và average-case không giống nhau

Một cận dưới worst-case yêu cầu tồn tại đầu vào bất lợi khiến thuật toán phải tốn nhiều công việc. Một cận dưới average-case cần xác định phân phối xác suất trên đầu vào.

Với thuật toán `A`, có thể định nghĩa:

\[
W_A(n)=\max_{|x|=n}T_A(x)
\]

và với phân phối `D_n`:

\[
Avg_{A,D}(n)=\mathbb E_{x\sim D_n}[T_A(x)].
\]

Một cận dưới cho `W_A(n)` không tự động là cận dưới cho `Avg_{A,D}(n)` với mọi phân phối. Ngược lại, một cận average-case dưới phân phối cụ thể không nhất thiết nói được điều gì về từng đầu vào.

Khi chứng minh cận dưới cho mọi thuật toán, phải nói rõ đang chặn:

- Worst-case của mọi thuật toán tất định.
- Expected cost của mọi thuật toán ngẫu nhiên trên đầu vào cố định.
- Average-case theo một phân phối đầu vào cụ thể.
- Xác suất cao (high probability) đối với lựa chọn ngẫu nhiên.

Đây là những loại bảo đảm khác nhau, với cách lượng hóa và kỹ thuật chứng minh khác nhau.

## 16. Cận dưới cho thuật toán ngẫu nhiên

Với thuật toán ngẫu nhiên, thời gian chạy phụ thuộc vào đầu vào `x` và lựa chọn ngẫu nhiên `R`:

\[
T_A(x;R).
\]

Một cận dưới có thể nói về kỳ vọng trên ngẫu nhiên nội bộ với đầu vào cố định:

\[
\mathbb E_R[T_A(x;R)]\ge f(n),
\]

hoặc về kỳ vọng worst-case trên đầu vào:

\[
\max_{|x|=n}\mathbb E_R[T_A(x;R)]\ge f(n).
\]

Một cách chứng minh phổ biến là chọn một phân phối đầu vào khó và chứng minh mọi thuật toán tất định có chi phí kỳ vọng lớn dưới phân phối đó; nguyên lý minimax của Yao có thể chuyển kết quả này thành cận dưới cho thuật toán ngẫu nhiên trong các điều kiện phù hợp.

Không nên dùng kết luận của thuật toán tất định để tự động suy ra cận cho thuật toán ngẫu nhiên. Cần mô hình hóa nguồn ngẫu nhiên và đại lượng kỳ vọng hoặc xác suất đang được chặn.

## 17. Cận dưới theo mô hình khác nhau

Một bài toán có thể có cận dưới khác nhau tùy mô hình:

| Mô hình | Đơn vị chi phí thường xét | Ví dụ cận dưới |
| --- | --- | --- |
| Comparison model | Số phép so sánh | Sorting `Ω(n log n)` |
| RAM model | Phép toán trên từ máy có độ rộng cố định | Đọc hoặc duyệt `n` phần tử cần `Ω(n)` khi mọi phần tử liên quan |
| Bit complexity | Phép toán trên bit | Đọc `L` bit đầu vào cần `Ω(L)` lần truy cập bit trong mô hình đọc tuần tự |
| I/O model | Số khối truyền giữa bộ nhớ ngoài và trong | Phụ thuộc số bản ghi, kích thước khối và dung lượng bộ nhớ |
| Query model | Số truy vấn tới oracle hoặc cấu trúc ngoài | Cận từ adversary hoặc số trường hợp cần phân biệt |

Khi thay đổi mô hình, đơn vị chi phí thay đổi. Ví dụ, một phép cộng số nguyên độ rộng cố định thường được xem là `O(1)` trong RAM model, nhưng phép cộng hai số nguyên có `b` bit có chi phí phụ thuộc `b` trong bit model.

## 18. Dùng cận dưới để đánh giá tính tối ưu

Muốn chứng minh một thuật toán tối ưu tiệm cận trong mô hình `M`, ta thường cần hai phần:

1. **Cận dưới bài toán:** mọi thuật toán đúng trong `M` cần `Ω(f(n))`.
2. **Cận trên thuật toán:** chỉ ra một thuật toán cụ thể chạy trong `O(f(n))`.

Khi cả hai cùng đúng:

\[
OPT_M(n)\in\Theta(f(n)).
\]

Ví dụ sắp xếp bằng so sánh:

- Decision tree chứng minh cận dưới `Ω(n log n)`.
- Merge sort có cận trên `O(n log n)`.
- Vì vậy, merge sort là tối ưu tiệm cận trong mô hình so sánh theo worst-case.

Kết luận tối ưu này không nhất thiết nói thuật toán nhanh nhất trong mọi môi trường thực tế. Hằng số, bộ nhớ, cache, cấu trúc đầu vào và mô hình phần cứng vẫn ảnh hưởng hiệu năng.

## 19. Khi cận dưới yếu hơn cận trên

Nếu ta chỉ chứng minh được:

\[
OPT_M(n)\in\Omega(n)
\]

nhưng thuật toán tốt nhất đang biết có thời gian `O(n log n)`, thì khoảng cách giữa hai cận chưa được khép lại. Có thể:

- Cận dưới hiện tại còn yếu.
- Thuật toán hiện tại chưa tối ưu.
- Hoặc cần thêm giả định/mô hình để xác định đúng độ phức tạp.

Không được kết luận bài toán có độ phức tạp `Θ(n)` chỉ vì đã tìm được một cận dưới `Ω(n)`. Muốn có `Θ(n)`, cần thêm cận trên `O(n)`.

## 20. Quy trình xây dựng một chứng minh cận dưới

Khi cần chứng minh một bài toán không thể giải nhanh hơn một mức nào đó, hãy thực hiện:

1. Phát biểu chính xác bài toán và kích thước đầu vào `n`.
2. Xác định mô hình tính toán và các phép toán được phép.
3. Chọn đại lượng chi phí: so sánh, truy vấn, bit, I/O hay thời gian RAM.
4. Xác định loại bảo đảm: worst-case, average-case, expected hoặc high probability.
5. Xác định các trường hợp đầu vào cần phân biệt để trả lời đúng.
6. Chọn kỹ thuật: decision tree, adversary, đếm thông tin, đọc đầu vào, kích thước đầu ra hoặc reduction.
7. Chứng minh mọi thuật toán đúng trong mô hình đều phải thực hiện lượng công việc tối thiểu đó.
8. Chuyển kết quả thành ký hiệu `Ω(f(n))` với hằng số và ngưỡng kích thước phù hợp.
9. So sánh cận dưới với cận trên của thuật toán tốt nhất đang biết.
10. Chỉ kết luận `Θ(f(n))` khi hai cận khớp nhau.

```mermaid
flowchart TD
    A[Phát biểu bài toán và kích thước n] --> B[Chọn mô hình tính toán]
    B --> C[Chọn đơn vị chi phí và loại bảo đảm]
    C --> D[Xác định các trường hợp phải phân biệt]
    D --> E{Kỹ thuật chứng minh}
    E --> F[Decision tree / đếm thông tin]
    E --> G[Adversary / truy vấn]
    E --> H[Đọc đầu vào / kích thước đầu ra]
    F --> I[Chứng minh mọi thuật toán đúng bị chặn dưới]
    G --> I
    H --> I
    I --> J[Viết cận Omega]
    J --> K[So sánh với cận trên]
    K --> L{Hai cận cùng bậc?}
    L -->|Có| M[Kết luận Theta trong mô hình]
    L -->|Chưa| N[Cận dưới hoặc cận trên chưa khép]
```

## 21. Những lỗi thường gặp

- **Nhầm cận dưới của thuật toán với cận dưới của bài toán:** `Ω(n²)` của insertion sort không chứng minh sorting cần `Ω(n²)`.
- **Quên lượng hóa “mọi thuật toán”:** cận bài toán phải áp dụng cho tất cả thuật toán đúng trong mô hình.
- **Không nêu mô hình tính toán:** cận comparison sorting không áp dụng trực tiếp cho mọi thuật toán khai thác miền khóa nguyên.
- **Nhầm worst-case với average-case:** một họ đầu vào xấu không tự chứng minh cận kỳ vọng theo mọi phân phối.
- **Dùng `Ω` như cận chặt:** `Ω(f(n))` chỉ là cận dưới; cần `O(f(n))` để kết luận `Θ(f(n))`.
- **Đếm mọi đầu vào thành lá:** chỉ các trường hợp phải phân biệt để trả lời đúng mới cần được đếm.
- **Dùng decision tree sai số nhánh:** phải xác định một phép quan sát có bao nhiêu kết quả có thể xảy ra.
- **Bỏ qua giả định khóa phân biệt:** chứng minh sorting bằng `n!` hoán vị dùng đầu vào có khóa phân biệt.
- **Áp dụng cận tất định cho thuật toán ngẫu nhiên:** phải nêu kỳ vọng hoặc xác suất trên ngẫu nhiên nội bộ.
- **Không tính chi phí đọc và ghi:** cận dưới có thể xuất phát từ kích thước đầu vào hoặc đầu ra, không chỉ từ phép tính số học.
- **Kết luận không thể nhanh hơn trong mọi mô hình:** mọi kết luận cận dưới đều có phạm vi mô hình cụ thể.

## 22. Danh sách kiểm tra

Trước khi công bố một cận dưới, hãy tự hỏi:

- Cận đang nói về một thuật toán cụ thể hay toàn bộ bài toán?
- Nếu là cận thuật toán, thuật toán và trường hợp phân tích đã được xác định chưa?
- Nếu là cận bài toán, đã chứng minh cho mọi thuật toán đúng trong mô hình chưa?
- Mô hình tính toán và đơn vị chi phí đã được nêu rõ chưa?
- Đang xét worst-case, average-case, expected hay high probability?
- Đã xác định đúng số trường hợp phải phân biệt chưa?
- Decision tree có đủ lá và số nhánh phù hợp không?
- Adversary có duy trì các đầu vào nhất quán với câu trả lời không?
- Các giả định về khóa phân biệt, miền giá trị và biểu diễn có được ghi rõ không?
- Đã phân biệt cận `Ω` với cận chặt `Θ` chưa?
- Cận trên của thuật toán tốt nhất đã khớp với cận dưới chưa?

Cận dưới của một thuật toán mô tả lượng công việc mà chính thuật toán đó buộc phải thực hiện. Cận dưới của bài toán mạnh hơn: nó chứng minh rằng mọi thuật toán đúng trong một mô hình tính toán cụ thể đều cần ít nhất lượng công việc đã nêu. Decision tree, adversary và lập luận về thông tin giúp chứng minh những giới hạn này. Khi cận dưới của bài toán khớp với cận trên của một thuật toán, ta có thể kết luận thuật toán đó tối ưu tiệm cận trong mô hình đang xét.
